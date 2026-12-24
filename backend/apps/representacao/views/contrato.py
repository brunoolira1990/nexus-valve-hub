"""ViewSets de Contratos de Representação, Versões Imutáveis e Faixas de Comissão.

Onda 2, Módulo 6: escopo de empresa (M1) + ``rbac_modulo =
'representacao'`` (M2) nas três ViewSets, resumo profissional do
contrato, anexos do documento assinado e vínculos
contrato <-> fechamentos/comissões <-> NFS-e.
"""

from __future__ import annotations

import calendar
import mimetypes
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.auditoria.models import RegistroAuditoria
from apps.core.document_numbering import filtrar_queryset_por_numeros_documento
from apps.relatorios.http import pdf_http_response
from apps.relatorios.renderers import PdfBytesRenderer
from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.core.rbac import empresas_permitidas_ids
from apps.representacao.models import (
    AnexoContratoRepresentacao,
    ContaReceberComissao,
    ContratoRepresentacao,
    ContratoRepresentacaoVersao,
    FechamentoComissao,
    NfseComissao,
    RegraComissaoFaixa,
)
from apps.representacao.permissions import PodeGerenciarContratosRepresentacao
from apps.representacao.serializers import (
    AnexoContratoRepresentacaoSerializer,
    AtivarVersaoSerializer,
    ContratoRepresentacaoCreateSerializer,
    ContratoRepresentacaoDetailSerializer,
    ContratoRepresentacaoListSerializer,
    ContratoRepresentacaoVersaoSerializer,
    CriarNovaVersaoSerializer,
    EncerrarVersaoSerializer,
    RegraComissaoFaixaSerializer,
)
from apps.representacao.services.auditoria_rep import (
    auditar_contrato,
    auditar_versao_contrato,
    snapshot_contrato,
    snapshot_versao_contrato,
)
from apps.representacao.services.contrato_service import (
    ContratoRepresentacaoError,
    ativar_versao_contrato,
    criar_contrato_representacao,
    criar_nova_versao_contrato,
    encerrar_versao_contrato,
    resolver_tomador_nfse_versao,
    resolver_versao_vigente,
)
from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination
from nexus_erp.view_mixins import FriendlyDestroyMixin

ORDERING_CONTRATO = {
    'numero': 'numero',
    'titulo': 'titulo',
    'status': 'status',
    'criado_em': 'criado_em',
    'representada': 'representada__razao_social',
}


def _erro_dominio(exc: Exception) -> Response:
    msg = str(exc)
    return Response({'detail': msg, 'mensagem': msg}, status=status.HTTP_400_BAD_REQUEST)


class ContratoRepresentacaoViewSet(
    EmpresaEscopoMixin, AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet
):
    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    permission_classes = [PodeGerenciarContratosRepresentacao]
    pagination_class = NexusPageNumberPagination
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    destroy_entity_label = 'contrato de representação'

    def get_serializer_class(self):
        if self.action == 'create':
            return ContratoRepresentacaoCreateSerializer
        if self.action == 'retrieve':
            return ContratoRepresentacaoDetailSerializer
        return ContratoRepresentacaoListSerializer

    def get_queryset(self):
        qs = (
            ContratoRepresentacao.objects.select_related('empresa', 'representada')
            .select_related('pais').prefetch_related('versoes', 'versoes__faixas_comissao', 'anexos', 'estados')
            .annotate(total_versoes=Count('versoes', distinct=True))
        )
        # Escopo de empresa (M1/RBAC): header/?empresa=/todas.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        search = (params.get('search') or '').strip()
        if search:
            qs = filtrar_queryset_por_numeros_documento(
                qs,
                search,
                'numero',
                q_extra=(
                    Q(titulo__icontains=search)
                    | Q(representada__razao_social__icontains=search)
                    | Q(representada__nome_fantasia__icontains=search)
                ),
            )
        rep_id = (params.get('representada') or '').strip()
        if rep_id.isdigit():
            qs = qs.filter(representada_id=int(rep_id))
        st = (params.get('status') or '').strip().upper()
        if st:
            qs = qs.filter(status=st)

        return aplicar_ordering(qs, params.get('ordering'), ORDERING_CONTRATO, '-criado_em')

    def create(self, request, *args, **kwargs):
        serializer = ContratoRepresentacaoCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = serializer.validated_data
        try:
            cadastro = {
                campo: vd[campo]
                for campo in (
                    'objeto', 'territorio', 'ufs_atendidas', 'exclusividade',
                    'data_assinatura', 'renovacao_automatica',
                    'renovacao_prazo_meses', 'aviso_previo_rescisao_dias',
                    'condicoes_rescisao', 'foro',
                )
                if campo in vd
            }
            if 'pais' in vd:
                cadastro['pais'] = vd['pais']
            if 'estados' in vd:
                cadastro['estados'] = vd['estados']
            contrato = criar_contrato_representacao(
                empresa_id=vd['empresa'].pk,
                representada_id=vd['representada'].pk,
                titulo=vd['titulo'],
                numero=vd.get('numero', ''),
                observacoes=vd.get('observacoes', ''),
                usuario=request.user,
                **cadastro,
            )
        except ContratoRepresentacaoError as exc:
            return _erro_dominio(exc)
        out = ContratoRepresentacaoDetailSerializer(contrato, context={'request': request})
        return Response(out.data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def perform_update(self, serializer):
        antes = snapshot_contrato(serializer.instance)
        instance = serializer.save(atualizado_por=self.request.user)
        from apps.representacao.services.contrato_service import (
            sincronizar_territorio_contrato,
        )

        sincronizar_territorio_contrato(instance)
        auditar_contrato(
            usuario=self.request.user,
            contrato=instance,
            operacao=RegistroAuditoria.Operacao.UPDATE,
            estado_anterior=antes,
        )

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        """Indicadores profissionais dos contratos (escopo M1/RBAC).

        Contratos por status, vigentes, vencendo em 90 dias, comissão
        da competência do mês (fechamentos), a receber/vencido das
        comissões e próximo pagamento (conta aberta futura ou, sem
        conta, o próximo dia fixo de pagamento das versões vigentes).
        """
        hoje = timezone.localdate()
        contratos = self.aplicar_escopo_empresa(ContratoRepresentacao.objects.all())
        por_status = {
            linha['status']: linha['total']
            for linha in contratos.values('status').annotate(total=Count('id'))
        }
        versoes_vigentes = ContratoRepresentacaoVersao.objects.filter(
            contrato__in=contratos,
            status=ContratoRepresentacaoVersao.Status.VIGENTE,
        )
        vencendo_90d = versoes_vigentes.filter(
            vigencia_fim__isnull=False,
            vigencia_fim__gte=hoje,
            vigencia_fim__lte=hoje + timedelta(days=90),
        ).count()

        fechamentos = self.aplicar_escopo_empresa(FechamentoComissao.objects.all())
        comissao_mes = fechamentos.filter(
            competencia_fim__year=hoje.year, competencia_fim__month=hoje.month
        ).aggregate(total=Sum('valor_liquido_comissao'))['total']

        contas = self.aplicar_escopo_empresa(ContaReceberComissao.objects.all())
        abertas = contas.filter(
            status__in=(
                ContaReceberComissao.Status.EM_ABERTO,
                ContaReceberComissao.Status.VENCIDA,
                ContaReceberComissao.Status.PARCIALMENTE_RECEBIDA,
            )
        )
        a_receber = abertas.aggregate(total=Sum('valor_aberto'))['total']
        vencido = abertas.filter(data_vencimento__lt=hoje).aggregate(
            total=Sum('valor_aberto')
        )['total']
        proxima_conta = (
            abertas.filter(data_vencimento__gte=hoje)
            .order_by('data_vencimento')
            .values_list('data_vencimento', flat=True)
            .first()
        )
        dias_pagamento = sorted(
            {
                d
                for d in versoes_vigentes.values_list('dia_fixo_pagamento', flat=True)
                if d
            }
        )
        proximo_dia_fixo = None
        for dia in dias_pagamento:
            for ano, mes in ((hoje.year, hoje.month),
                             (hoje.year + (hoje.month == 12), hoje.month % 12 + 1)):
                ultimo = calendar.monthrange(ano, mes)[1]
                candidato = date(ano, mes, min(dia, ultimo))
                if candidato >= hoje and (
                    proximo_dia_fixo is None or candidato < proximo_dia_fixo
                ):
                    proximo_dia_fixo = candidato
        proximo_pagamento = proxima_conta or proximo_dia_fixo
        return Response({
            'contratos_total': sum(por_status.values()),
            'por_status': por_status,
            'contratos_vigentes': por_status.get(ContratoRepresentacao.Status.ATIVO, 0),
            'versoes_vigentes': versoes_vigentes.count(),
            'vencendo_90_dias': vencendo_90d,
            'exclusivos': contratos.filter(exclusividade=True).count(),
            'competencia_mes': hoje.strftime('%Y-%m'),
            'comissao_mes': str(comissao_mes or 0),
            'a_receber': str(a_receber or 0),
            'vencido': str(vencido or 0),
            'proximo_pagamento': (
                proximo_pagamento.isoformat() if proximo_pagamento else None
            ),
            'dias_pagamento': dias_pagamento,
        })

    @action(detail=True, methods=['get', 'post'], url_path='anexos')
    def anexos(self, request, pk=None):
        """Lista/envia documentos do contrato (assinado, aditivos)."""
        contrato = self.get_object()
        if request.method == 'GET':
            return Response(
                AnexoContratoRepresentacaoSerializer(
                    contrato.anexos.select_related('enviado_por').all(), many=True
                ).data
            )
        serializer = AnexoContratoRepresentacaoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        arquivo = serializer.validated_data['arquivo']
        anexo = serializer.save(
            contrato=contrato,
            nome_original=getattr(arquivo, 'name', '') or '',
            tamanho_bytes=int(getattr(arquivo, 'size', 0) or 0),
            content_type=getattr(arquivo, 'content_type', '') or '',
            enviado_por=request.user if request.user.is_authenticated else None,
        )
        return Response(
            AnexoContratoRepresentacaoSerializer(anexo).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=['get', 'delete'],
        url_path=r'anexos/(?P<anexo_id>[0-9]+)/arquivo',
    )
    def anexo_arquivo(self, request, pk=None, anexo_id=None):
        contrato = self.get_object()
        anexo = AnexoContratoRepresentacao.objects.filter(
            pk=anexo_id, contrato=contrato
        ).first()
        if anexo is None:
            return Response({'detail': 'Anexo não encontrado.'}, status=404)
        if request.method == 'DELETE':
            anexo.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        if not anexo.arquivo or not anexo.arquivo.name:
            return Response({'detail': 'Arquivo indisponível.'}, status=404)
        try:
            with anexo.arquivo.open('rb') as fh:
                conteudo = fh.read()
        except OSError:
            return Response({'detail': 'Arquivo indisponível no armazenamento.'}, status=404)
        nome = (anexo.nome_original or anexo.arquivo.name.rsplit('/', 1)[-1])
        nome = nome.replace('"', '').replace('\r', '').replace('\n', '')
        ctype = anexo.content_type or mimetypes.guess_type(nome)[0] or 'application/octet-stream'
        resp = HttpResponse(conteudo, content_type=ctype)
        resp['Content-Disposition'] = f'attachment; filename="{nome}"'
        resp['X-Content-Type-Options'] = 'nosniff'
        return resp

    @action(detail=True, methods=['get'], url_path='termos-juridicos')
    def termos_juridicos(self, request, pk=None):
        """Modelo de contrato (Lei 4.886/65) preenchido com os dados
        cadastrados, pronto para visualizar/imprimir/assinar."""
        from apps.representacao.services.termos_juridicos import (
            gerar_termos_juridicos_contrato,
        )

        contrato = self.get_object()
        return Response(gerar_termos_juridicos_contrato(contrato))

    @action(
        detail=True,
        methods=['get'],
        url_path='termos-juridicos/pdf',
        renderer_classes=[PdfBytesRenderer],
    )
    def termos_juridicos_pdf(self, request, pk=None):
        """PDF A4 dos termos jurídicos do contrato, para baixar/assinar."""
        from apps.representacao.services.termos_juridicos import (
            gerar_pdf_termos_juridicos_contrato,
        )

        contrato = self.get_object()
        conteudo = gerar_pdf_termos_juridicos_contrato(contrato)
        return pdf_http_response(
            conteudo,
            filename=f'contrato-{contrato.numero}-termos-juridicos.pdf',
        )

    @action(detail=True, methods=['get'], url_path='vinculos')
    def vinculos(self, request, pk=None):
        """Rastreabilidade contrato -> fechamentos/comissões -> NFS-e."""
        contrato = self.get_object()
        fechamentos = (
            FechamentoComissao.objects.filter(contrato_versao__contrato=contrato)
            .select_related('representada')
            .order_by('-competencia_fim', '-id')[:20]
        )
        nfses = (
            NfseComissao.objects.filter(
                Q(contrato=contrato)
                | Q(fechamento__contrato_versao__contrato=contrato)
            )
            .select_related('fechamento', 'representada')
            .distinct()
            .order_by('-competencia', '-id')[:20]
        )
        contas = (
            ContaReceberComissao.objects.filter(
                fechamento__contrato_versao__contrato=contrato
            )
            .order_by('-data_vencimento', '-id')[:20]
        )
        return Response({
            'contrato': contrato.id,
            'numero': contrato.numero,
            'fechamentos': [
                {
                    'id': f.id,
                    'numero': f.numero,
                    'competencia_inicio': f.competencia_inicio.isoformat(),
                    'competencia_fim': f.competencia_fim.isoformat(),
                    'valor_liquido_comissao': str(f.valor_liquido_comissao),
                    'status': f.status,
                }
                for f in fechamentos
            ],
            'nfses': [
                {
                    'id': n.id,
                    'numero_nfse': n.numero_nfse,
                    'numero_rps': n.numero_rps,
                    'competencia': n.competencia.isoformat(),
                    'valor_servicos': str(n.valor_servicos),
                    'valor_liquido_nfse': str(n.valor_liquido_nfse),
                    'status': n.status,
                    'fechamento': n.fechamento_id,
                    'fechamento_numero': n.fechamento.numero,
                }
                for n in nfses
            ],
            'contas_receber': [
                {
                    'id': c.id,
                    'numero': c.numero,
                    'data_vencimento': c.data_vencimento.isoformat(),
                    'valor_aberto': str(c.valor_aberto),
                    'status': c.status,
                }
                for c in contas
            ],
        })

    @action(detail=True, methods=['post'], url_path='nova-versao')
    def nova_versao(self, request, pk=None):
        contrato = self.get_object()
        serializer = CriarNovaVersaoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = dict(serializer.validated_data)

        vig_ini = vd.pop('vigencia_inicio')
        vig_fim = vd.pop('vigencia_fim', None)
        clonar_id = vd.pop('clonar_de_versao_id', None)
        clonar_versao = None
        if clonar_id is not None:
            clonar_versao = ContratoRepresentacaoVersao.objects.filter(
                pk=clonar_id,
                contrato=contrato,
            ).first()
            if clonar_versao is None:
                return _erro_dominio(ValueError('Versão de origem para clonagem não encontrada neste contrato.'))

        try:
            versao = criar_nova_versao_contrato(
                contrato,
                vigencia_inicio=vig_ini,
                vigencia_fim=vig_fim,
                clonar_de_versao=clonar_versao,
                dados_extras=vd,
                usuario=request.user,
            )
        except ContratoRepresentacaoError as exc:
            return _erro_dominio(exc)

        out = ContratoRepresentacaoVersaoSerializer(versao, context={'request': request})
        return Response(out.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'], url_path='vigente')
    def vigente(self, request):
        emp_id = (request.query_params.get('empresa') or '').strip()
        rep_id = (request.query_params.get('representada') or '').strip()
        ctr_id = (request.query_params.get('contrato') or '').strip()
        data_raw = (request.query_params.get('data') or '').strip()

        if not emp_id.isdigit() or not rep_id.isdigit():
            return _erro_dominio(ValueError('Informe os parâmetros numéricos `empresa` e `representada`.'))
        if data_raw:
            try:
                data_ref = date.fromisoformat(data_raw[:10])
            except ValueError:
                return _erro_dominio(ValueError('Parâmetro `data` inválido. Use o formato AAAA-MM-DD.'))
        else:
            data_ref = timezone.localdate()

        versao = resolver_versao_vigente(
            empresa_id=int(emp_id),
            representada_id=int(rep_id),
            data_referencia=data_ref,
            contrato_id=int(ctr_id) if ctr_id.isdigit() else None,
        )
        if versao is None:
            return Response(
                {'detail': 'Nenhuma versão contratual vigente encontrada para a data informada.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ContratoRepresentacaoVersaoSerializer(versao, context={'request': request}).data)


class ContratoRepresentacaoVersaoViewSet(
    EmpresaEscopoMixin, AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet
):
    rbac_modulo = 'representacao'
    empresa_campo = 'contrato__empresa'
    serializer_class = ContratoRepresentacaoVersaoSerializer
    permission_classes = [PodeGerenciarContratosRepresentacao]
    pagination_class = NexusPageNumberPagination
    http_method_names = ['get', 'post', 'patch', 'put', 'delete', 'head', 'options']
    destroy_entity_label = 'versão de contrato de representação'

    def get_queryset(self):
        qs = (
            ContratoRepresentacaoVersao.objects.select_related(
                'contrato',
                'contrato__empresa',
                'contrato__representada',
            )
            .prefetch_related('faixas_comissao', 'faixas_comissao__familia_produto', 'faixas_comissao__cliente_especifico')
        )
        qs = self.aplicar_escopo_empresa(qs)
        ctr_id = (self.request.query_params.get('contrato') or '').strip()
        if ctr_id.isdigit():
            qs = qs.filter(contrato_id=int(ctr_id))
        st = (self.request.query_params.get('status') or '').strip().upper()
        if st:
            qs = qs.filter(status=st)
        return qs.order_by('contrato_id', '-versao')

    def create(self, request, *args, **kwargs):
        return Response(
            {'detail': 'Crie versões através de POST /api/representacao/contratos/{id}/nova-versao/.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @transaction.atomic
    def perform_update(self, serializer):
        antes = snapshot_versao_contrato(serializer.instance)
        instance = serializer.save()
        auditar_versao_contrato(
            usuario=self.request.user,
            versao=instance,
            operacao=RegistroAuditoria.Operacao.UPDATE,
            estado_anterior=antes,
        )

    def perform_destroy(self, instance):
        if not instance.eh_editavel:
            raise DRFValidationError('Somente versões em rascunho podem ser excluídas.')
        super().perform_destroy(instance)

    @action(detail=True, methods=['post'], url_path='ativar')
    def ativar(self, request, pk=None):
        versao = self.get_object()
        ser = AtivarVersaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            ativada = ativar_versao_contrato(
                versao,
                encerrar_anterior_automaticamente=ser.validated_data.get('encerrar_anterior_automaticamente', False),
                usuario=request.user,
            )
        except ContratoRepresentacaoError as exc:
            return _erro_dominio(exc)
        return Response(ContratoRepresentacaoVersaoSerializer(ativada, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='encerrar')
    def encerrar(self, request, pk=None):
        versao = self.get_object()
        ser = EncerrarVersaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            encerrada = encerrar_versao_contrato(
                versao,
                data_encerramento=ser.validated_data.get('data_encerramento'),
                usuario=request.user,
            )
        except ContratoRepresentacaoError as exc:
            return _erro_dominio(exc)
        return Response(ContratoRepresentacaoVersaoSerializer(encerrada, context={'request': request}).data)

    @action(detail=True, methods=['get'], url_path='tomador-nfse')
    def tomador_nfse(self, request, pk=None):
        versao = self.get_object()
        return Response(resolver_tomador_nfse_versao(versao))


class RegraComissaoFaixaViewSet(
    EmpresaEscopoMixin, AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet
):
    rbac_modulo = 'representacao'
    empresa_campo = 'contrato_versao__contrato__empresa'
    serializer_class = RegraComissaoFaixaSerializer
    permission_classes = [PodeGerenciarContratosRepresentacao]
    pagination_class = NexusPageNumberPagination
    destroy_entity_label = 'regra/faixa de comissão'

    def get_queryset(self):
        qs = RegraComissaoFaixa.objects.select_related(
            'contrato_versao',
            'familia_produto',
            'cliente_especifico',
        ).all()
        qs = self.aplicar_escopo_empresa(qs)
        versao_id = (self.request.query_params.get('contrato_versao') or '').strip()
        if versao_id.isdigit():
            qs = qs.filter(contrato_versao_id=int(versao_id))
        return qs.order_by('prioridade', 'id')

    def perform_destroy(self, instance):
        if not instance.contrato_versao.eh_editavel:
            raise DRFValidationError('Não é permitido remover faixas de uma versão já ativada.')
        super().perform_destroy(instance)
