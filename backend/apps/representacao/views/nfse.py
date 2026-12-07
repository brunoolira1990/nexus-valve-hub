"""Views REST para Parâmetros Tributários, Configuração de NFS-e e NFS-e de Comissões."""

from __future__ import annotations

from datetime import date

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.cadastros.models import Empresa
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


class ParametroTributarioRepresentacaoViewSet(viewsets.ModelViewSet):
    """CRUD auditado e simulação tributária de parâmetros por vigência (isolado de apps.regras_fiscais)."""

    serializer_class = ParametroTributarioRepresentacaoSerializer
    permission_classes = [PodeParametrizarTributosRepresentacao]

    def get_queryset(self):
        qs = ParametroTributarioRepresentacao.objects.select_related(
            'empresa', 'representada'
        ).all()
        params = self.request.query_params
        if params.get('empresa'):
            qs = qs.filter(empresa_id=params['empresa'])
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
        else:
            empresa = _resolver_empresa(data.get('empresa'))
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


class ConfiguracaoNfseEmpresaViewSet(viewsets.ModelViewSet):
    """Configuração de provedor (`MANUAL_EXTERNO` / adapters futuros) e controle de RPS/DPS por empresa."""

    serializer_class = ConfiguracaoNfseEmpresaSerializer
    permission_classes = [PodeGerenciarNfseRepresentacao]

    def get_queryset(self):
        qs = ConfiguracaoNfseEmpresa.objects.select_related('empresa').all()
        if self.request.query_params.get('empresa'):
            qs = qs.filter(empresa_id=self.request.query_params['empresa'])
        return qs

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


class NfseComissaoViewSet(viewsets.ModelViewSet):
    """Gestão completa de NFS-e de Comissões (`MANUAL_EXTERNO` + RPS/DPS + custódia XML)."""

    permission_classes = [PodeGerenciarNfseRepresentacao]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_queryset(self):
        qs = (
            NfseComissao.objects.select_related(
                'empresa',
                'representada',
                'fechamento',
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
        params = self.request.query_params
        if params.get('empresa'):
            qs = qs.filter(empresa_id=params['empresa'])
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('fechamento'):
            qs = qs.filter(fechamento_id=params['fechamento'])
        if params.get('status'):
            qs = qs.filter(status=params['status'])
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

        param = None
        if data.get('parametro_tributario'):
            param = ParametroTributarioRepresentacao.objects.filter(
                pk=data['parametro_tributario']
            ).first()
            if param is None:
                raise ValidationError({'parametro_tributario': 'Parâmetro tributário não encontrado.'})

        try:
            nfse = preparar_nfse_para_fechamento(
                fechamento=fech,
                usuario=request.user,
                parametro_tributario=param,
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

        try:
            atualizada = atualizar_rascunho_nfse(
                nfse=nfse,
                usuario=request.user,
                discriminacao_servicos=data.get('discriminacao_servicos'),
                valor_deducoes=data.get('valor_deducoes'),
                iss_retido_override=data.get('iss_retido_override'),
                parametro_tributario=param,
                observacoes=data.get('observacoes'),
            )
        except (NfseComissaoError, TributacaoRepresentacaoError) as exc:
            raise ValidationError({'detail': str(exc)})

        return Response(NfseComissaoDetailSerializer(atualizada).data)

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
