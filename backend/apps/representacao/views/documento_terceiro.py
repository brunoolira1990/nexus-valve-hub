"""Views REST de custódia XML, documentos fiscais de terceiros e vínculos de faturamento."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.cadastros.models import Cliente, Empresa
from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.representacao.models import (
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    LoteImportacaoXmlRepresentacao,
    PedidoRepresentacao,
)
from apps.representacao.permissions import (
    PodeAcessarXmlOriginal,
    PodeAutorizarExcecaoXml,
    PodeGerenciarVinculosFaturamento,
    PodeImportarXmlTerceiros,
)
from apps.representacao.serializers.documento_terceiro import (
    AutorizarExcecaoXmlSerializer,
    CorrigirVinculosSerializer,
    DocumentoFiscalTerceiroDetailSerializer,
    DocumentoFiscalTerceiroListSerializer,
    LoteImportacaoXmlRepresentacaoDetailSerializer,
    LoteImportacaoXmlRepresentacaoListSerializer,
    VincularPedidosSerializer,
    VinculoFaturamentoHistoricoSerializer,
    VinculoFaturamentoRepresentacaoSerializer,
)
from apps.representacao.services.custodia_xml_service import (
    obter_xml_original_auditado,
    verificar_integridade_arquivo_xml,
)
from apps.representacao.services.vinculo_faturamento_service import (
    corrigir_vinculos_documento,
    vincular_documento_a_pedidos,
)
from apps.representacao.services.xml_terceiro_service import (
    autorizar_excecao_xml,
    importar_xmls_terceiros,
)


def _raise_drf_validation(exc: DjangoValidationError):
    if hasattr(exc, 'message_dict'):
        raise ValidationError(exc.message_dict)
    raise ValidationError({'detail': exc.messages})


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


class DocumentoFiscalTerceiroViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    """Consulta, importação contextual, exceções auditadas, vínculos N:M e download seguro de XML."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    permission_classes = [PodeImportarXmlTerceiros]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = (
            DocumentoFiscalTerceiro.objects.select_related(
                'empresa',
                'representada',
                'cliente',
                'arquivo_xml',
                'documento_referenciado',
                'excecao_autorizada_por',
                'importado_por',
            )
            .prefetch_related('itens', 'vinculos_faturamento')
            .all()
        )
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('cliente'):
            qs = qs.filter(cliente_id=params['cliente'])
        if params.get('tipo_documento'):
            qs = qs.filter(tipo_documento=params['tipo_documento'])
        if params.get('status_fiscal'):
            qs = qs.filter(status_fiscal=params['status_fiscal'])
        if params.get('status_validacao_operacional'):
            qs = qs.filter(status_validacao_operacional=params['status_validacao_operacional'])
        if params.get('status_vinculacao'):
            qs = qs.filter(status_vinculacao=params['status_vinculacao'])
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(chave_acesso__icontains=search)
                | Q(numero__icontains=search)
                | Q(razao_emitente__icontains=search)
                | Q(razao_destinatario__icontains=search)
                | Q(cnpj_emitente__icontains=search)
                | Q(cnpj_destinatario__icontains=search)
                | Q(numero_pedido_xml__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return DocumentoFiscalTerceiroDetailSerializer
        return DocumentoFiscalTerceiroListSerializer

    @action(
        detail=False,
        methods=['post'],
        url_path='importar-xml',
        permission_classes=[PodeImportarXmlTerceiros],
    )
    def importar_xml(self, request):
        uploads = list(request.FILES.getlist('arquivos'))
        if not uploads and 'arquivo' in request.FILES:
            uploads = [request.FILES['arquivo']]
        if not uploads:
            raise ValidationError({'arquivos': 'Envie ao menos um arquivo XML (campo "arquivos" ou "arquivo").'})

        empresa = _resolver_empresa(request.data.get('empresa'))
        representada = None
        if request.data.get('representada'):
            representada = EmpresaRepresentada.objects.filter(
                pk=request.data.get('representada')
            ).first()
            if representada is None:
                raise ValidationError({'representada': 'Empresa representada não encontrada.'})

        pedido = None
        if request.data.get('pedido'):
            pedido = PedidoRepresentacao.objects.select_related('representada', 'cliente').filter(
                pk=request.data.get('pedido')
            ).first()
            if pedido is None:
                raise ValidationError({'pedido': 'Pedido de representação não encontrado.'})

        arquivos_payload = [(f.name or 'documento.xml', f.read()) for f in uploads]
        try:
            res = importar_xmls_terceiros(
                empresa=empresa,
                arquivos=arquivos_payload,
                usuario=request.user,
                representada=representada,
                pedido=pedido,
                observacoes=str(request.data.get('observacoes') or ''),
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        lote_data = LoteImportacaoXmlRepresentacaoDetailSerializer(res['lote']).data
        return Response(
            {
                'lote': lote_data,
                'resultados': res['resultados'],
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=['post'],
        url_path='autorizar-excecao',
        permission_classes=[PodeAutorizarExcecaoXml],
    )
    def autorizar_excecao(self, request, pk=None):
        documento = self.get_object()
        ser = AutorizarExcecaoXmlSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        representada = None
        if data.get('representada'):
            representada = EmpresaRepresentada.objects.filter(pk=data['representada']).first()
            if representada is None:
                raise ValidationError({'representada': 'Empresa representada não encontrada.'})

        cliente = None
        if data.get('cliente'):
            cliente = Cliente.objects.filter(pk=data['cliente']).first()
            if cliente is None:
                raise ValidationError({'cliente': 'Cliente não encontrado.'})

        try:
            atualizado = autorizar_excecao_xml(
                documento=documento,
                categoria_excecao=data.get('categoria_excecao') or '',
                justificativa=data['justificativa'],
                usuario=request.user,
                representada=representada,
                cliente=cliente,
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        return Response(DocumentoFiscalTerceiroDetailSerializer(atualizado).data)

    @action(
        detail=True,
        methods=['post'],
        url_path='vincular-pedidos',
        permission_classes=[PodeGerenciarVinculosFaturamento],
    )
    def vincular_pedidos(self, request, pk=None):
        documento = self.get_object()
        ser = VincularPedidosSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            vinculos = vincular_documento_a_pedidos(
                documento=documento,
                itens_vinculo=ser.validated_data['itens'],
                usuario=request.user,
                motivo=ser.validated_data.get('motivo') or '',
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        documento.refresh_from_db()
        return Response(
            {
                'documento': DocumentoFiscalTerceiroDetailSerializer(documento).data,
                'vinculos_criados': VinculoFaturamentoRepresentacaoSerializer(
                    vinculos, many=True
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=['post'],
        url_path='corrigir-vinculos',
        permission_classes=[PodeGerenciarVinculosFaturamento],
    )
    def corrigir_vinculos(self, request, pk=None):
        documento = self.get_object()
        ser = CorrigirVinculosSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            vinculos = corrigir_vinculos_documento(
                documento=documento,
                novos_itens_vinculo=ser.validated_data['itens'],
                motivo=ser.validated_data['motivo'],
                usuario=request.user,
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        documento.refresh_from_db()
        return Response(
            {
                'documento': DocumentoFiscalTerceiroDetailSerializer(documento).data,
                'vinculos_ativos': VinculoFaturamentoRepresentacaoSerializer(
                    vinculos, many=True
                ).data,
            }
        )

    @action(detail=True, methods=['get'], url_path='historico-vinculos')
    def historico_vinculos(self, request, pk=None):
        documento = self.get_object()
        qs = documento.historico_vinculos.select_related('pedido', 'usuario').all()
        return Response(VinculoFaturamentoHistoricoSerializer(qs, many=True).data)

    @action(
        detail=True,
        methods=['get'],
        url_path='download-xml',
        permission_classes=[PodeAcessarXmlOriginal],
    )
    def download_xml(self, request, pk=None):
        documento = self.get_object()
        motivo = (request.query_params.get('motivo') or '').strip()
        try:
            raw_bytes, nome_arquivo, mime_type = obter_xml_original_auditado(
                arquivo_xml=documento.arquivo_xml,
                usuario=request.user,
                documento=documento,
                motivo=motivo,
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        safe_name = nome_arquivo.replace('"', '').replace('\r', '').replace('\n', '')
        resp = HttpResponse(raw_bytes, content_type=mime_type or 'application/xml')
        resp['Content-Disposition'] = f'attachment; filename="{safe_name}"'
        resp['X-Content-SHA256'] = documento.arquivo_xml.sha256
        resp['X-Content-Type-Options'] = 'nosniff'
        return resp

    @action(detail=True, methods=['get'], url_path='verificar-integridade')
    def verificar_integridade(self, request, pk=None):
        documento = self.get_object()
        return Response(verificar_integridade_arquivo_xml(documento.arquivo_xml))


class LoteImportacaoXmlRepresentacaoViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    """Consulta de lotes e logs append-only de importação de XMLs de representação."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    permission_classes = [PodeImportarXmlTerceiros]

    def get_queryset(self):
        qs = (
            LoteImportacaoXmlRepresentacao.objects.select_related(
                'empresa', 'representada', 'importado_por'
            )
            .prefetch_related('logs', 'logs__usuario')
            .all()
        )
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return LoteImportacaoXmlRepresentacaoDetailSerializer
        return LoteImportacaoXmlRepresentacaoListSerializer
