"""Views REST para Parâmetros Tributários, Configuração de NFS-e e NFS-e de Comissões.

Onda 2, Módulo 6 (NFS-e Representação): as três ViewSets passam pela
camada única de escopo de empresa (M1, ``EmpresaEscopoMixin``:
header ``X-Empresa-Id`` / ``?empresa=`` / ``todas``) e declaram
``rbac_modulo = 'representacao'`` (M2). As permissões granulares
próprias da representação (``gerenciar_nfse`` etc.) continuam valendo
em conjunto — RBAC recorta empresa/módulo/papel, não as substitui.
"""

from __future__ import annotations

from datetime import date

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.cadastros.models import Empresa
from apps.comercial.models import Vendedor
from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.core.rbac import empresas_permitidas_ids
from apps.representacao.models import (
    ConfiguracaoNfseEmpresa,
    FechamentoComissao,
    NfseComissao,
    ParametroTributarioRepresentacao,
)
from apps.representacao.permissions import (
    PodeAcessarXmlOriginal,
    PodeGerenciarNfseRepresentacao,
    PodeParametrizarTributosRepresentacao,
)
from apps.representacao.serializers.nfse import (
    CancelarSubstituirNfseSerializer,
    ConfiguracaoNfseEmpresaSerializer,
    EditarRascunhoNfseSerializer,
    NfseComissaoDetailSerializer,
    NfseComissaoEventoSerializer,
    NfseComissaoListSerializer,
    ParametroTributarioRepresentacaoSerializer,
    PrepararNfseInputSerializer,
    RegistrarEmissaoExternaSerializer,
    SimulacaoTributariaInputSerializer,
)
from apps.representacao.services.auditoria_rep import (
    auditar_config_nfse,
    auditar_parametro_tributario,
    snapshot_config_nfse,
    snapshot_parametro_tributario,
)
from apps.representacao.services.nfse.nfse_service import (
    VENDEDOR_NAO_INFORMADO,
    NfseComissaoError,
    atualizar_rascunho_nfse,
    baixar_xml_nfse_auditado,
    cancelar_nfse_comissao,
    gerar_rps_dps_nfse,
    preparar_nfse_para_fechamento,
    registrar_emissao_externa_nfse,
    substituir_nfse_comissao,
)
from apps.representacao.services.tributacao_service import (
    TributacaoRepresentacaoError,
    calcular_tributos_servico_representacao,
    resolver_parametro_tributario,
)


def _parse_competencia(valor: str) -> tuple[int, int]:
    """Competência 'AAAA-MM' -> (ano, mês); inválida = 400."""
    partes = (valor or '').strip().split('-')
    if len(partes) != 2 or not all(p.isdigit() for p in partes):
        raise ValidationError({'competencia': 'Competência deve estar no formato AAAA-MM.'})
    ano, mes = int(partes[0]), int(partes[1])
    if not (2000 <= ano <= 2100 and 1 <= mes <= 12):
        raise ValidationError({'competencia': 'Competência deve estar no formato AAAA-MM.'})
    return ano, mes


def _empresa_acessivel(request, empresa_id) -> bool:
    """True para admin/legado (todas) ou empresa dentro dos vínculos RBAC."""
    permitidas = empresas_permitidas_ids(getattr(request, 'user', None))
    return permitidas is None or empresa_id in permitidas


def _contexto_empresa_id(request) -> int | None:
    """Empresa explícita do contexto (header/query); None = sem recorte único."""
    bruto = (
        request.headers.get('X-Empresa-Id')
        or request.query_params.get('empresa')
        or request.query_params.get('empresa_id')
        or ''
    ).strip()
    return int(bruto) if bruto.isdigit() else None


def _exigir_empresa_do_registro(request, empresa_id, rotulo: str) -> None:
    """Registro de outra empresa não entra pela porta dos fundos.

    Usuário restrito sem vínculo com a empresa do registro: 403.
    Contexto explícito de outra empresa: 400 (operação fora do escopo
    selecionado no cabeçalho).
    """
    if not _empresa_acessivel(request, empresa_id):
        raise PermissionDenied(f'Você não tem acesso à empresa deste {rotulo}.')
    contexto = _contexto_empresa_id(request)
    if contexto is not None and contexto != empresa_id:
        raise ValidationError(
            {'empresa': f'Este {rotulo} pertence a outra empresa (fora do escopo selecionado).'}
        )


def _resolver_vendedor(request, vendedor_id, empresa_id):
    """Vendedor opcional (M4) validado contra a empresa emissora da NFS-e."""
    if not vendedor_id:
        return None
    vendedor = Vendedor.objects.filter(pk=vendedor_id).first()
    if vendedor is None:
        raise ValidationError({'vendedor': 'Vendedor não encontrado.'})
    if vendedor.empresa_id and vendedor.empresa_id != empresa_id:
        raise ValidationError(
            {'vendedor': 'Vendedor pertence a outra empresa (diferente da emissora da NFS-e).'}
        )
    return vendedor


def _resolver_empresa(raw_empresa_id, request=None) -> Empresa:
    if raw_empresa_id:
        emp = Empresa.objects.filter(pk=raw_empresa_id).first()
        if emp is None:
            raise ValidationError({'empresa': 'Empresa prestadora não encontrada.'})
        if request is not None and not _empresa_acessivel(request, emp.pk):
            raise PermissionDenied('Você não tem acesso à empresa solicitada.')
        return emp
    qs = Empresa.objects.order_by('id')
    if request is not None:
        permitidas = empresas_permitidas_ids(getattr(request, 'user', None))
        if permitidas is not None:
            qs = qs.filter(pk__in=permitidas)
    emp = qs.first()
    if emp is None:
        raise ValidationError({'empresa': 'Nenhuma empresa cadastrada no sistema.'})
    return emp


class ParametroTributarioRepresentacaoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """CRUD auditado e simulação tributária de parâmetros por vigência (isolado de apps.regras_fiscais)."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    queryset = ParametroTributarioRepresentacao.objects.select_related(
        'empresa', 'representada'
    ).all()
    serializer_class = ParametroTributarioRepresentacaoSerializer
    permission_classes = [PodeParametrizarTributosRepresentacao]

    def get_queryset(self):
        # Escopo de empresa (M1/RBAC) via mixin; ?empresa=/header/todas.
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('ativo') in ('true', 'false'):
            qs = qs.filter(ativo=(params['ativo'] == 'true'))
        if params.get('regime_tributario'):
            qs = qs.filter(regime_tributario=params['regime_tributario'])
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(descricao__icontains=search)
                | Q(codigo_servico_lc116__icontains=search)
                | Q(codigo_nbs__icontains=search)
                | Q(representada__razao_social__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        ator = self.request.user if self.request.user.is_authenticated else None
        inst = serializer.save(criado_por=ator, atualizado_por=ator)
        auditar_parametro_tributario(
            usuario=self.request.user,
            parametro=inst,
            operacao='create',
            estado_anterior={},
            acao='criar_parametro_tributario',
        )

    def perform_update(self, serializer):
        antes = snapshot_parametro_tributario(serializer.instance)
        ator = self.request.user if self.request.user.is_authenticated else None
        inst = serializer.save(atualizado_por=ator)
        auditar_parametro_tributario(
            usuario=self.request.user,
            parametro=inst,
            operacao='update',
            estado_anterior=antes,
            acao='atualizar_parametro_tributario',
        )

    @action(detail=False, methods=['post'], url_path='simular')
    def simular(self, request):
        ser = SimulacaoTributariaInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        param = None
        if data.get('parametro_tributario'):
            param = ParametroTributarioRepresentacao.objects.filter(
                pk=data['parametro_tributario']
            ).first()
            if param is None:
                raise ValidationError({'parametro_tributario': 'Parâmetro tributário não encontrado.'})
            if not _empresa_acessivel(request, param.empresa_id):
                raise PermissionDenied('Você não tem acesso à empresa deste parâmetro tributário.')
        else:
            empresa = _resolver_empresa(data.get('empresa'), request=request)
            dt_ref = data.get('data_referencia') or date.today()
            param = resolver_parametro_tributario(
                empresa_id=empresa.pk,
                data_referencia=dt_ref,
                representada_id=data.get('representada'),
            )
            if param is None:
                raise ValidationError(
                    {
                        'detail': (
                            f'Nenhum parâmetro tributário vigente encontrado para {empresa.razao_social} '
                            f'em {dt_ref.isoformat()}.'
                        )
                    }
                )

        try:
            res = calcular_tributos_servico_representacao(
                parametro=param,
                valor_servicos=data['valor_servicos'],
                valor_deducoes=data.get('valor_deducoes') or 0,
                iss_retido_override=data.get('iss_retido_override'),
            )
        except TributacaoRepresentacaoError as exc:
            raise ValidationError({'detail': str(exc)})

        # Serializar Decimals para strings no payload JSON
        payload = {
            k: (str(v) if not isinstance(v, (dict, bool, int, str, type(None))) else v)
            for k, v in res.items()
        }
        return Response(payload)


class ConfiguracaoNfseEmpresaViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """Configuração de provedor (`MANUAL_EXTERNO` / adapters futuros) e controle de RPS/DPS por empresa."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    queryset = ConfiguracaoNfseEmpresa.objects.select_related('empresa').all()
    serializer_class = ConfiguracaoNfseEmpresaSerializer
    permission_classes = [PodeGerenciarNfseRepresentacao]

    def perform_create(self, serializer):
        ator = self.request.user if self.request.user.is_authenticated else None
        inst = serializer.save(atualizado_por=ator)
        auditar_config_nfse(
            usuario=self.request.user,
            config=inst,
            operacao='create',
            estado_anterior={},
            acao='criar_config_nfse',
        )

    def perform_update(self, serializer):
        antes = snapshot_config_nfse(serializer.instance)
        ator = self.request.user if self.request.user.is_authenticated else None
        inst = serializer.save(atualizado_por=ator)
        auditar_config_nfse(
            usuario=self.request.user,
            config=inst,
            operacao='update',
            estado_anterior=antes,
            acao='atualizar_config_nfse',
        )


class NfseComissaoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """Gestão completa de NFS-e de Comissões (`MANUAL_EXTERNO` + RPS/DPS + custódia XML).

    Onda 2, Módulo 6: escopo de empresa emissora (M1) + módulo
    ``representacao`` (M2) via ``EmpresaEscopoMixin``; resumo por
    competência/empresa em ``GET .../nfse/resumo/``.
    """

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    queryset = (
        NfseComissao.objects.select_related(
            'empresa',
            'representada',
            'fechamento',
            'vendedor',
            'contrato',
            'parametro_tributario',
            'configuracao_nfse',
            'nfse_substituida',
            'arquivo_xml_rps',
            'arquivo_xml_autorizado',
            'arquivo_xml_cancelamento',
        )
        .prefetch_related('eventos', 'eventos__ator')
        .all()
    )
    permission_classes = [PodeGerenciarNfseRepresentacao]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_queryset(self):
        # Escopo de empresa (M1/RBAC) via mixin; ?empresa=/header/todas.
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('fechamento'):
            qs = qs.filter(fechamento_id=params['fechamento'])
        if params.get('status'):
            qs = qs.filter(status=params['status'])
        if (params.get('vendedor') or '').isdigit():
            qs = qs.filter(vendedor_id=int(params['vendedor']))
        if (params.get('contrato') or '').isdigit():
            qs = qs.filter(contrato_id=int(params['contrato']))
        competencia = (params.get('competencia') or '').strip()
        if competencia:
            ano_mes = _parse_competencia(competencia)
            qs = qs.filter(
                competencia__year=ano_mes[0], competencia__month=ano_mes[1]
            )
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(numero_nfse__icontains=search)
                | Q(numero_rps__icontains=search)
                | Q(chave_nfse_nacional__icontains=search)
                | Q(fechamento__numero__icontains=search)
                | Q(tomador_razao_social__icontains=search)
                | Q(tomador_cnpj__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return NfseComissaoDetailSerializer
        return NfseComissaoListSerializer

    def create(self, request, *args, **kwargs):
        ser = PrepararNfseInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        fech = FechamentoComissao.objects.filter(pk=data['fechamento']).first()
        if fech is None:
            raise ValidationError({'fechamento': 'Fechamento de comissão não encontrado.'})
        _exigir_empresa_do_registro(request, fech.empresa_id, 'fechamento')

        param = None
        if data.get('parametro_tributario'):
            param = ParametroTributarioRepresentacao.objects.filter(
                pk=data['parametro_tributario']
            ).first()
            if param is None:
                raise ValidationError({'parametro_tributario': 'Parâmetro tributário não encontrado.'})
            if param.empresa_id != fech.empresa_id:
                raise ValidationError(
                    {'parametro_tributario': 'Parâmetro tributário de outra empresa.'}
                )
        vendedor = _resolver_vendedor(request, data.get('vendedor'), fech.empresa_id)

        try:
            nfse = preparar_nfse_para_fechamento(
                fechamento=fech,
                usuario=request.user,
                parametro_tributario=param,
                vendedor=vendedor,
                discriminacao_servicos=data.get('discriminacao_servicos') or '',
                valor_deducoes=data.get('valor_deducoes') or 0,
                iss_retido_override=data.get('iss_retido_override'),
                observacoes=data.get('observacoes') or '',
            )
        except (NfseComissaoError, TributacaoRepresentacaoError) as exc:
            raise ValidationError({'detail': str(exc)})

        return Response(
            NfseComissaoDetailSerializer(nfse).data,
            status=status.HTTP_201_CREATED,
        )

    def partial_update(self, request, *args, **kwargs):
        nfse = self.get_object()
        ser = EditarRascunhoNfseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        param = None
        if 'parametro_tributario' in data and data['parametro_tributario']:
            param = ParametroTributarioRepresentacao.objects.filter(
                pk=data['parametro_tributario']
            ).first()
            if param is None:
                raise ValidationError({'parametro_tributario': 'Parâmetro tributário não encontrado.'})
            if param.empresa_id != nfse.empresa_id:
                raise ValidationError(
                    {'parametro_tributario': 'Parâmetro tributário de outra empresa.'}
                )
        vendedor = VENDEDOR_NAO_INFORMADO
        if 'vendedor' in data:
            vendedor = _resolver_vendedor(request, data.get('vendedor'), nfse.empresa_id)

        try:
            atualizada = atualizar_rascunho_nfse(
                nfse=nfse,
                usuario=request.user,
                discriminacao_servicos=data.get('discriminacao_servicos'),
                valor_deducoes=data.get('valor_deducoes'),
                iss_retido_override=data.get('iss_retido_override'),
                parametro_tributario=param,
                observacoes=data.get('observacoes'),
                vendedor=vendedor,
            )
        except (NfseComissaoError, TributacaoRepresentacaoError) as exc:
            raise ValidationError({'detail': str(exc)})

        return Response(NfseComissaoDetailSerializer(atualizada).data)

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        """Resumo por competência/empresa (escopo M1/RBAC aplicado).

        ``?competencia=AAAA-MM`` recorta o mês; sem ela, agrupa todas
        as competências presentes. Valores como strings decimais.
        """
        qs = self.aplicar_escopo_empresa(NfseComissao.objects.all())
        params = request.query_params
        competencia = (params.get('competencia') or '').strip()
        if competencia:
            ano, mes = _parse_competencia(competencia)
            qs = qs.filter(competencia__year=ano, competencia__month=mes)
        if (params.get('representada') or '').isdigit():
            qs = qs.filter(representada_id=int(params['representada']))
        if (params.get('vendedor') or '').isdigit():
            qs = qs.filter(vendedor_id=int(params['vendedor']))

        def _totais(queryset):
            agg = queryset.aggregate(
                total=Count('id'),
                valor_servicos=Sum('valor_servicos'),
                base_calculo_iss=Sum('base_calculo_iss'),
                valor_iss=Sum('valor_iss'),
                total_retencoes=Sum('total_retencoes'),
                valor_liquido_nfse=Sum('valor_liquido_nfse'),
            )
            return {
                chave: (valor if chave == 'total' else str(valor or 0))
                for chave, valor in agg.items()
            }

        por_status = {
            linha['status']: linha['total']
            for linha in qs.values('status').annotate(total=Count('id'))
        }
        pendentes = sum(
            por_status.get(s, 0)
            for s in (
                NfseComissao.Status.RASCUNHO,
                NfseComissao.Status.RPS_GERADO,
                NfseComissao.Status.AGUARDANDO_EMISSAO_EXTERNA,
            )
        )
        por_empresa_competencia = []
        linhas = (
            qs.annotate(mes=TruncMonth('competencia'))
            .values('mes', 'empresa_id', 'empresa__razao_social')
            .annotate(
                total=Count('id'),
                valor_servicos=Sum('valor_servicos'),
                base_calculo_iss=Sum('base_calculo_iss'),
                valor_iss=Sum('valor_iss'),
                total_retencoes=Sum('total_retencoes'),
                valor_liquido_nfse=Sum('valor_liquido_nfse'),
            )
            .order_by('-mes', 'empresa__razao_social')
        )
        for linha in linhas:
            por_empresa_competencia.append(
                {
                    'competencia': linha['mes'].strftime('%Y-%m') if linha['mes'] else '',
                    'empresa': linha['empresa_id'],
                    'empresa_nome': linha['empresa__razao_social'],
                    'total': linha['total'],
                    'valor_servicos': str(linha['valor_servicos'] or 0),
                    'base_calculo_iss': str(linha['base_calculo_iss'] or 0),
                    'valor_iss': str(linha['valor_iss'] or 0),
                    'total_retencoes': str(linha['total_retencoes'] or 0),
                    'valor_liquido_nfse': str(linha['valor_liquido_nfse'] or 0),
                }
            )
        return Response(
            {
                'competencia': competencia or None,
                'totais': _totais(qs),
                'por_status': por_status,
                'pendentes_emissao': pendentes,
                'autorizadas': por_status.get(NfseComissao.Status.AUTORIZADA, 0),
                'canceladas': por_status.get(NfseComissao.Status.CANCELADA, 0),
                'por_empresa_competencia': por_empresa_competencia,
            }
        )

    @action(detail=True, methods=['post'], url_path='gerar-rps')
    def gerar_rps(self, request, pk=None):
        nfse = self.get_object()
        try:
            atualizada = gerar_rps_dps_nfse(nfse=nfse, usuario=request.user)
        except NfseComissaoError as exc:
            raise ValidationError({'detail': str(exc)})
        return Response(NfseComissaoDetailSerializer(atualizada).data)

    @action(detail=True, methods=['post'], url_path='registrar-externa')
    def registrar_externa(self, request, pk=None):
        nfse = self.get_object()
        ser = RegistrarEmissaoExternaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        upload = request.FILES.get('xml_autorizado') or request.FILES.get('arquivo_xml')
        xml_bytes = upload.read() if upload is not None else None
        xml_name = upload.name if upload is not None else ''

        try:
            atualizada = registrar_emissao_externa_nfse(
                nfse=nfse,
                numero_nfse=data['numero_nfse'],
                codigo_verificacao=data.get('codigo_verificacao') or '',
                chave_nfse_nacional=data.get('chave_nfse_nacional') or '',
                data_emissao_nfse=data.get('data_emissao_nfse'),
                link_consulta_externa=data.get('link_consulta_externa') or '',
                xml_autorizado_bytes=xml_bytes,
                xml_nome_arquivo=xml_name,
                observacoes=data.get('observacoes') or '',
                usuario=request.user,
            )
        except NfseComissaoError as exc:
            raise ValidationError({'detail': str(exc)})

        return Response(NfseComissaoDetailSerializer(atualizada).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        nfse = self.get_object()
        ser = CancelarSubstituirNfseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        upload = request.FILES.get('xml_cancelamento') or request.FILES.get('arquivo_xml')
        xml_bytes = upload.read() if upload is not None else None
        xml_name = upload.name if upload is not None else ''

        try:
            atualizada = cancelar_nfse_comissao(
                nfse=nfse,
                motivo=ser.validated_data['motivo'],
                xml_cancelamento_bytes=xml_bytes,
                xml_nome_arquivo=xml_name,
                usuario=request.user,
            )
        except NfseComissaoError as exc:
            raise ValidationError({'detail': str(exc)})

        return Response(NfseComissaoDetailSerializer(atualizada).data)

    @action(detail=True, methods=['post'], url_path='substituir')
    def substituir(self, request, pk=None):
        nfse = self.get_object()
        ser = CancelarSubstituirNfseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        param = None
        if data.get('parametro_tributario'):
            param = ParametroTributarioRepresentacao.objects.filter(
                pk=data['parametro_tributario']
            ).first()
            if param is not None and param.empresa_id != nfse.empresa_id:
                raise ValidationError(
                    {'parametro_tributario': 'Parâmetro tributário de outra empresa.'}
                )

        try:
            antiga, nova = substituir_nfse_comissao(
                nfse=nfse,
                motivo=data['motivo'],
                discriminacao_servicos=data.get('discriminacao_servicos') or '',
                parametro_tributario=param,
                usuario=request.user,
            )
        except NfseComissaoError as exc:
            raise ValidationError({'detail': str(exc)})

        return Response(
            {
                'nfse_substituida': NfseComissaoListSerializer(antiga).data,
                'nova_nfse': NfseComissaoDetailSerializer(nova).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['get'], url_path='timeline')
    def timeline(self, request, pk=None):
        nfse = self.get_object()
        return Response(
            NfseComissaoEventoSerializer(nfse.eventos.select_related('ator').all(), many=True).data
        )

    @action(
        detail=True,
        methods=['get'],
        url_path='download-xml',
        permission_classes=[PodeAcessarXmlOriginal],
    )
    def download_xml(self, request, pk=None):
        nfse = self.get_object()
        tipo = (request.query_params.get('tipo') or 'autorizado').strip().lower()
        try:
            raw_bytes, nome_arq, mime_type, sha256 = baixar_xml_nfse_auditado(
                nfse=nfse, tipo=tipo, usuario=request.user
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))
        except NfseComissaoError as exc:
            raise ValidationError({'detail': str(exc)})

        safe_name = nome_arq.replace('"', '').replace('\r', '').replace('\n', '')
        resp = HttpResponse(raw_bytes, content_type=mime_type or 'application/xml')
        resp['Content-Disposition'] = f'attachment; filename="{safe_name}"'
        resp['X-Content-SHA256'] = sha256
        resp['X-Content-Type-Options'] = 'nosniff'
        return resp
