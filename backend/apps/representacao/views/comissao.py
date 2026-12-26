"""Views REST para Lançamentos de Comissão e Fechamentos Periódicos (Etapa 4)."""

from __future__ import annotations

from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.cadastros.models import Empresa
from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.representacao.models import (
    EmpresaRepresentada,
    FechamentoComissao,
    LancamentoComissao,
)
from apps.representacao.permissions import PodeFecharComissoesRepresentacao
from apps.representacao.serializers.comissao import (
    AprovarRevisaoLancamentoSerializer,
    ApurarPeriodoSerializer,
    CriarFechamentoInputSerializer,
    FechamentoComissaoDetailSerializer,
    FechamentoComissaoEventoSerializer,
    FechamentoComissaoListSerializer,
    LancamentoComissaoSerializer,
    PreviaFechamentoInputSerializer,
    TransicaoMotivoObrigatorioSerializer,
    TransicaoObservacaoSerializer,
)
from apps.representacao.services.comissao_calculator import (
    ComissaoCalculatorError,
    aprovar_lancamento_revisao,
    apurar_comissoes_periodo,
)
from apps.representacao.services.fechamento_service import (
    FechamentoComissaoError,
    aprovar_interno_fechamento,
    atualizar_itens_fechamento,
    cancelar_fechamento_comissao,
    contestar_fechamento,
    criar_fechamento_comissao,
    enviar_fechamento_conferencia,
    enviar_fechamento_representada,
    fechar_fechamento_comissao,
    gerar_previa_fechamento,
    reabrir_fechamento_comissao,
)
from apps.representacao.services.relatorios_service import (
    gerar_pdf_demonstrativo_fechamento,
    gerar_xlsx_demonstrativo_fechamento,
)


def _resolver_empresa(raw_empresa_id) -> Empresa:
    if raw_empresa_id:
        emp = Empresa.objects.filter(pk=raw_empresa_id).first()
        if emp is None:
            raise ValidationError({'empresa': 'Empresa prestadora não encontrada.'})
        return emp
    emp = Empresa.objects.order_by('id').first()
    if emp is None:
        raise ValidationError({'empresa': 'Nenhuma empresa cadastrada no sistema.'})
    return emp


def _resolver_representada(raw_rep_id) -> EmpresaRepresentada:
    rep = EmpresaRepresentada.objects.filter(pk=raw_rep_id).first()
    if rep is None:
        raise ValidationError({'representada': 'Empresa representada não encontrada.'})
    return rep


class LancamentoComissaoViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    """Consulta, apuração idempotente por período e liberação de revisão de lançamentos."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    serializer_class = LancamentoComissaoSerializer
    permission_classes = [PodeFecharComissoesRepresentacao]

    def get_queryset(self):
        qs = (
            LancamentoComissao.objects.select_related(
                'empresa',
                'representada',
                'contrato_versao',
                'contrato_versao__contrato',
                'pedido',
                'pedido__cliente',
                'documento',
                'documento__cliente',
                'vinculo_faturamento',
                'evento_fiscal',
                'evento_comercial',
                'evento_financeiro',
            )
            .prefetch_related('itens_fechamento', 'itens_fechamento__fechamento')
            .all()
        )
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('tipo_lancamento'):
            qs = qs.filter(tipo_lancamento=params['tipo_lancamento'])
        if params.get('status'):
            qs = qs.filter(status=params['status'])
        if params.get('competencia_inicio'):
            qs = qs.filter(competencia_referencia__gte=params['competencia_inicio'])
        if params.get('competencia_fim'):
            qs = qs.filter(competencia_referencia__lte=params['competencia_fim'])
        if params.get('documento'):
            qs = qs.filter(documento_id=params['documento'])
        if params.get('pedido'):
            qs = qs.filter(pedido_id=params['pedido'])
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(documento__numero__icontains=search)
                | Q(documento__chave_acesso__icontains=search)
                | Q(pedido__numero__icontains=search)
                | Q(representada__razao_social__icontains=search)
                | Q(chave_idempotencia__icontains=search)
            )
        return qs

    @action(detail=False, methods=['post'], url_path='apurar-periodo')
    def apurar_periodo(self, request):
        ser = ApurarPeriodoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        empresa = _resolver_empresa(data.get('empresa'))
        representada = _resolver_representada(data['representada'])

        try:
            res = apurar_comissoes_periodo(
                empresa=empresa,
                representada=representada,
                competencia_inicio=data['competencia_inicio'],
                competencia_fim=data['competencia_fim'],
                usuario=request.user,
                dry_run=data.get('dry_run', False),
            )
        except ComissaoCalculatorError as exc:
            raise ValidationError({'detail': str(exc)})

        if res['dry_run']:
            criados_ser = [
                {
                    'tipo_lancamento': c['tipo_lancamento'],
                    'competencia_referencia': c['competencia_referencia'].isoformat(),
                    'valor_base_calculo': str(c['valor_base_calculo']),
                    'aliquota_aplicada': str(c['aliquota_aplicada']),
                    'valor_comissao': str(c['valor_comissao']),
                    'chave_idempotencia': c['chave_idempotencia'],
                    'status': c['status'],
                    'memoria_calculo_json': c['memoria_calculo_json'],
                }
                for c in res['criados']
            ]
        else:
            criados_ser = LancamentoComissaoSerializer(res['criados'], many=True).data

        return Response(
            {
                'dry_run': res['dry_run'],
                'criados_count': len(res['criados']),
                'existentes_count': len(res['existentes']),
                'criados': criados_ser,
                'existentes': LancamentoComissaoSerializer(res['existentes'], many=True).data,
                'alertas': res['alertas'],
            },
            status=status.HTTP_201_CREATED if (not res['dry_run'] and res['criados']) else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='aprovar-revisao')
    def aprovar_revisao(self, request, pk=None):
        lanc = self.get_object()
        ser = AprovarRevisaoLancamentoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = aprovar_lancamento_revisao(
                lancamento=lanc,
                usuario=request.user,
                observacao=ser.validated_data.get('observacao') or '',
            )
        except ComissaoCalculatorError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(LancamentoComissaoSerializer(atualizado).data)


class FechamentoComissaoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """Prévia, criação, conferência, aprovação, envio, contestação, congelamento, reabertura e relatórios PDF/XLSX."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    permission_classes = [PodeFecharComissoesRepresentacao]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        qs = (
            FechamentoComissao.objects.select_related(
                'empresa',
                'representada',
                'contrato_versao',
                'contrato_versao__contrato',
                'aprovado_por',
                'fechado_por',
                'reaberto_por',
            )
            .prefetch_related('itens', 'eventos', 'eventos__ator')
            .all()
        )
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('status'):
            qs = qs.filter(status=params['status'])
        if params.get('competencia_inicio'):
            qs = qs.filter(competencia_fim__gte=params['competencia_inicio'])
        if params.get('competencia_fim'):
            qs = qs.filter(competencia_inicio__lte=params['competencia_fim'])
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(numero__icontains=search)
                | Q(representada__razao_social__icontains=search)
                | Q(representada__cnpj__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return FechamentoComissaoDetailSerializer
        return FechamentoComissaoListSerializer

    def create(self, request, *args, **kwargs):
        ser = CriarFechamentoInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        empresa = _resolver_empresa(data.get('empresa'))
        representada = _resolver_representada(data['representada'])

        try:
            fech = criar_fechamento_comissao(
                empresa=empresa,
                representada=representada,
                competencia_inicio=data['competencia_inicio'],
                competencia_fim=data['competencia_fim'],
                data_corte=data.get('data_corte'),
                observacoes=data.get('observacoes') or '',
                incluir_anteriores_em_aberto=data.get('incluir_anteriores_em_aberto', True),
                apurar_automaticamente=data.get('apurar_automaticamente', True),
                usuario=request.user,
            )
        except (FechamentoComissaoError, ComissaoCalculatorError) as exc:
            raise ValidationError({'detail': str(exc)})

        return Response(
            FechamentoComissaoDetailSerializer(fech).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['post'], url_path='previa')
    def previa(self, request):
        ser = PreviaFechamentoInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        empresa = _resolver_empresa(data.get('empresa'))
        representada = _resolver_representada(data['representada'])
        try:
            res = gerar_previa_fechamento(
                empresa=empresa,
                representada=representada,
                competencia_inicio=data['competencia_inicio'],
                competencia_fim=data['competencia_fim'],
                incluir_anteriores_em_aberto=data.get('incluir_anteriores_em_aberto', True),
                usuario=request.user,
            )
        except (FechamentoComissaoError, ComissaoCalculatorError) as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(res)

    @action(detail=True, methods=['post'], url_path='atualizar-itens')
    def atualizar_itens(self, request, pk=None):
        fech = self.get_object()
        incluir_ant = bool(request.data.get('incluir_anteriores_em_aberto', True))
        try:
            atualizado, novos = atualizar_itens_fechamento(
                fechamento=fech,
                incluir_anteriores_em_aberto=incluir_ant,
                usuario=request.user,
            )
        except (FechamentoComissaoError, ComissaoCalculatorError) as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(
            {
                'novos_itens': novos,
                'fechamento': FechamentoComissaoDetailSerializer(atualizado).data,
            }
        )

    @action(detail=True, methods=['post'], url_path='conferir')
    def conferir(self, request, pk=None):
        fech = self.get_object()
        ser = TransicaoObservacaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = enviar_fechamento_conferencia(
                fechamento=fech,
                usuario=request.user,
                observacao=ser.validated_data.get('observacao') or '',
            )
        except FechamentoComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(FechamentoComissaoDetailSerializer(atualizado).data)

    @action(detail=True, methods=['post'], url_path='aprovar')
    def aprovar(self, request, pk=None):
        fech = self.get_object()
        ser = TransicaoObservacaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = aprovar_interno_fechamento(
                fechamento=fech,
                usuario=request.user,
                observacao=ser.validated_data.get('observacao') or '',
            )
        except FechamentoComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(FechamentoComissaoDetailSerializer(atualizado).data)

    @action(detail=True, methods=['post'], url_path='enviar-representada')
    def enviar_representada(self, request, pk=None):
        fech = self.get_object()
        ser = TransicaoObservacaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = enviar_fechamento_representada(
                fechamento=fech,
                usuario=request.user,
                observacao=ser.validated_data.get('observacao') or '',
            )
        except FechamentoComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(FechamentoComissaoDetailSerializer(atualizado).data)

    @action(detail=True, methods=['post'], url_path='contestar')
    def contestar(self, request, pk=None):
        fech = self.get_object()
        ser = TransicaoMotivoObrigatorioSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = contestar_fechamento(
                fechamento=fech,
                motivo=ser.validated_data['motivo'],
                usuario=request.user,
            )
        except FechamentoComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(FechamentoComissaoDetailSerializer(atualizado).data)

    @action(detail=True, methods=['post'], url_path='fechar')
    def fechar(self, request, pk=None):
        fech = self.get_object()
        ser = TransicaoObservacaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = fechar_fechamento_comissao(
                fechamento=fech,
                usuario=request.user,
                observacao=ser.validated_data.get('observacao') or '',
            )
        except FechamentoComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(FechamentoComissaoDetailSerializer(atualizado).data)

    @action(detail=True, methods=['post'], url_path='reabrir')
    def reabrir(self, request, pk=None):
        fech = self.get_object()
        ser = TransicaoMotivoObrigatorioSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = reabrir_fechamento_comissao(
                fechamento=fech,
                motivo=ser.validated_data['motivo'],
                usuario=request.user,
            )
        except FechamentoComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(FechamentoComissaoDetailSerializer(atualizado).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        fech = self.get_object()
        ser = TransicaoMotivoObrigatorioSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = cancelar_fechamento_comissao(
                fechamento=fech,
                motivo=ser.validated_data['motivo'],
                usuario=request.user,
            )
        except FechamentoComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(FechamentoComissaoDetailSerializer(atualizado).data)

    @action(detail=True, methods=['get', 'post'], url_path='conciliar-demonstrativo')
    def conciliar_demonstrativo(self, request, pk=None):
        """Importa o demonstrativo da representada e confere × apuração.

        POST {conteudo_csv} ou {linhas: [{referencia, base, comissao}]},
        opcional nome_arquivo. GET devolve a última conciliação.
        """
        from decimal import Decimal

        from apps.representacao.models import ConciliacaoDemonstrativoRepresentada
        from apps.representacao.services.conciliacao_demonstrativo import (
            conciliar_demonstrativo as _conciliar,
            parse_demonstrativo_csv,
        )

        fech = self.get_object()
        if request.method == 'GET':
            ultima = fech.conciliacoes_demonstrativo.first()
            if ultima is None:
                return Response({'conciliacao': None})
            return Response({'conciliacao': {
                'id': ultima.id, 'nome_arquivo': ultima.nome_arquivo,
                'criado_em': ultima.criado_em.isoformat(),
                'linhas': ultima.linhas_json, 'resumo': ultima.resumo_json,
            }})
        linhas = request.data.get('linhas')
        if not linhas:
            linhas = parse_demonstrativo_csv(request.data.get('conteudo_csv') or '')
        if not linhas:
            raise ValidationError({
                'detail': 'Cole o demonstrativo (referência; base; comissão por linha) ou envie as linhas.'
            })
        resultado = _conciliar(fech, linhas)
        registro = ConciliacaoDemonstrativoRepresentada.objects.create(
            fechamento=fech,
            nome_arquivo=(request.data.get('nome_arquivo') or '')[:255],
            total_demonstrativo=Decimal(resultado['resumo']['total_demonstrativo']),
            total_apurado=Decimal(resultado['resumo']['total_apurado']),
            diferenca_total=Decimal(resultado['resumo']['diferenca_total']),
            total_divergencias=resultado['resumo']['divergencias'],
            linhas_json=resultado['linhas'],
            resumo_json=resultado['resumo'],
            importado_por=request.user if request.user.is_authenticated else None,
        )
        return Response(
            {'conciliacao': {'id': registro.id, **resultado}},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['get'], url_path='timeline')
    def timeline(self, request, pk=None):
        fech = self.get_object()
        eventos = fech.eventos.select_related('ator').all()
        return Response(FechamentoComissaoEventoSerializer(eventos, many=True).data)

    @action(detail=True, methods=['get'], url_path='pdf')
    def exportar_pdf(self, request, pk=None):
        fech = self.get_object()
        pdf_bytes = gerar_pdf_demonstrativo_fechamento(fech)
        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        resp['Content-Disposition'] = f'inline; filename="fechamento_{fech.numero}.pdf"'
        return resp

    @action(detail=True, methods=['get'], url_path='xlsx')
    def exportar_xlsx(self, request, pk=None):
        fech = self.get_object()
        xlsx_bytes = gerar_xlsx_demonstrativo_fechamento(fech)
        resp = HttpResponse(
            xlsx_bytes,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        resp['Content-Disposition'] = f'attachment; filename="fechamento_{fech.numero}.xlsx"'
        return resp
