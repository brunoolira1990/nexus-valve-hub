"""Views REST separadas para os 3 domínios de eventos (Fiscal, Comercial e Financeiro)."""

from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.cadastros.models import Empresa
from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.representacao.models import (
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    EventoFinanceiroOperacaoRepresentacao,
    EventoFiscalDocumentoTerceiro,
    PedidoRepresentacao,
    VinculoFaturamentoRepresentacao,
)
from apps.representacao.permissions import (
    PodeAprovarEventosComerciais,
    PodeImportarXmlTerceiros,
    PodeRegistrarEventosComerciais,
    PodeRegistrarEventosFinanceiros,
)
from apps.representacao.serializers.eventos import (
    DecisaoEventoComercialSerializer,
    EstornarEventoFinanceiroSerializer,
    EventoComercialCreateSerializer,
    EventoComercialRepresentacaoSerializer,
    EventoFinanceiroOperacaoRepresentacaoSerializer,
    EventoFiscalDocumentoTerceiroSerializer,
    RegistrarInadimplenciaParcelaSerializer,
    RegistrarLiquidacaoParcelaSerializer,
    VincularDevolucaoFiscalSerializer,
)
from apps.representacao.services.evento_comercial_service import (
    aprovar_evento_comercial,
    estornar_evento_comercial,
    registrar_evento_comercial,
    rejeitar_evento_comercial,
)
from apps.representacao.services.evento_financeiro_service import (
    estornar_evento_financeiro,
    registrar_inadimplencia_parcela,
    registrar_liquidacao_parcela,
)
from apps.representacao.services.evento_fiscal_service import (
    importar_xml_evento_sefaz,
    registrar_correlacao_nfe_fiscal,
)
from apps.representacao.services.xml_terceiro_parser import XmlTerceiroParseError


def _raise_drf_validation(exc: DjangoValidationError):
    if hasattr(exc, 'message_dict'):
        raise ValidationError(exc.message_dict)
    raise ValidationError({'detail': exc.messages})


class EventoFiscalDocumentoTerceiroViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    """Domínio 1 — Eventos Fiscais SEFAZ/NF-e (cancelamento 110111, CC-e 110110, devolução/complementar)."""

    rbac_modulo = 'representacao'
    empresa_campo = 'documento__empresa'
    serializer_class = EventoFiscalDocumentoTerceiroSerializer
    permission_classes = [PodeImportarXmlTerceiros]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = EventoFiscalDocumentoTerceiro.objects.select_related(
            'documento',
            'documento__representada',
            'documento_correlato',
            'arquivo_xml',
            'registrado_por',
        ).all()
        # Escopo multiempresa via documento__empresa + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        if params.get('documento'):
            qs = qs.filter(documento_id=params['documento'])
        if params.get('representada'):
            qs = qs.filter(documento__representada_id=params['representada'])
        if params.get('tipo_evento_fiscal'):
            qs = qs.filter(tipo_evento_fiscal=params['tipo_evento_fiscal'])
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(documento__numero__icontains=search)
                | Q(documento__chave_acesso__icontains=search)
                | Q(protocolo_evento__icontains=search)
                | Q(descricao_oficial__icontains=search)
            )
        return qs

    @action(
        detail=False,
        methods=['post'],
        url_path='importar-xml-evento',
        permission_classes=[PodeImportarXmlTerceiros],
    )
    def importar_xml_evento(self, request):
        upload = request.FILES.get('arquivo')
        if not upload:
            uploads = request.FILES.getlist('arquivos')
            upload = uploads[0] if uploads else None
        if upload is None:
            raise ValidationError({'arquivo': 'Envie o arquivo XML de evento SEFAZ (campo "arquivo").'})

        emp_id = request.data.get('empresa')
        empresa = Empresa.objects.filter(pk=emp_id).first() if emp_id else Empresa.objects.order_by('id').first()
        if empresa is None:
            raise ValidationError({'empresa': 'Empresa não encontrada.'})

        try:
            evento, criado = importar_xml_evento_sefaz(
                empresa=empresa,
                nome_arquivo=upload.name or 'evento.xml',
                conteudo_bytes=upload.read(),
                usuario=request.user,
            )
        except XmlTerceiroParseError as exc:
            raise ValidationError({'arquivo': str(exc)})
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        return Response(
            {
                'criado': criado,
                'evento': EventoFiscalDocumentoTerceiroSerializer(evento).data,
            },
            status=status.HTTP_201_CREATED if criado else status.HTTP_200_OK,
        )

    @action(
        detail=False,
        methods=['post'],
        url_path='vincular-devolucao',
        permission_classes=[PodeImportarXmlTerceiros],
    )
    def vincular_devolucao(self, request):
        ser = VincularDevolucaoFiscalSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        doc_orig = DocumentoFiscalTerceiro.objects.filter(
            pk=ser.validated_data['documento_original']
        ).first()
        doc_corr = DocumentoFiscalTerceiro.objects.filter(
            pk=ser.validated_data['documento_correlato']
        ).first()
        if doc_orig is None:
            raise ValidationError({'documento_original': 'Documento original não encontrado.'})
        if doc_corr is None:
            raise ValidationError({'documento_correlato': 'Documento correlato não encontrado.'})

        try:
            evento, criado = registrar_correlacao_nfe_fiscal(
                documento_original=doc_orig,
                documento_correlato=doc_corr,
                usuario=request.user,
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        return Response(
            {
                'criado': criado,
                'evento': EventoFiscalDocumentoTerceiroSerializer(evento).data,
            },
            status=status.HTTP_201_CREATED if criado else status.HTTP_200_OK,
        )


class EventoComercialRepresentacaoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """Domínio 2 — Eventos Comerciais (glosas, ajustes, divergências, correções e exceções)."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    serializer_class = EventoComercialRepresentacaoSerializer
    permission_classes = [PodeRegistrarEventosComerciais]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        qs = EventoComercialRepresentacao.objects.select_related(
            'empresa',
            'representada',
            'pedido',
            'documento',
            'vinculo_faturamento',
            'registrado_por',
            'aprovado_por',
        ).all()
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('pedido'):
            qs = qs.filter(pedido_id=params['pedido'])
        if params.get('documento'):
            qs = qs.filter(documento_id=params['documento'])
        if params.get('tipo_evento_comercial'):
            qs = qs.filter(tipo_evento_comercial=params['tipo_evento_comercial'])
        if params.get('status'):
            qs = qs.filter(status=params['status'])
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(justificativa__icontains=search)
                | Q(categoria_motivo__icontains=search)
                | Q(pedido__numero__icontains=search)
                | Q(documento__numero__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        ser = EventoComercialCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        documento = (
            DocumentoFiscalTerceiro.objects.filter(pk=data['documento']).first()
            if data.get('documento')
            else None
        )
        pedido = (
            PedidoRepresentacao.objects.filter(pk=data['pedido']).first()
            if data.get('pedido')
            else None
        )
        representada = (
            EmpresaRepresentada.objects.filter(pk=data['representada']).first()
            if data.get('representada')
            else None
        )
        vinculo = (
            VinculoFaturamentoRepresentacao.objects.filter(pk=data['vinculo_faturamento']).first()
            if data.get('vinculo_faturamento')
            else None
        )

        if data.get('empresa'):
            empresa = Empresa.objects.filter(pk=data['empresa']).first()
        elif documento is not None:
            empresa = documento.empresa
        elif pedido is not None:
            empresa = pedido.empresa
        else:
            empresa = Empresa.objects.order_by('id').first()
        if empresa is None:
            raise ValidationError({'empresa': 'Empresa não encontrada.'})

        try:
            evento = registrar_evento_comercial(
                empresa=empresa,
                representada=representada,
                pedido=pedido,
                documento=documento,
                vinculo_faturamento=vinculo,
                tipo_evento_comercial=data['tipo_evento_comercial'],
                categoria_motivo=data.get('categoria_motivo') or '',
                justificativa=data['justificativa'],
                valor_base_impacto=data.get('valor_base_impacto') or 0,
                valor_comissao_impacto=data.get('valor_comissao_impacto') or 0,
                exige_aprovacao=data.get('exige_aprovacao'),
                usuario=request.user,
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        return Response(
            EventoComercialRepresentacaoSerializer(evento).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=['post'],
        url_path='aprovar',
        permission_classes=[PodeAprovarEventosComerciais],
    )
    def aprovar(self, request, pk=None):
        evento = self.get_object()
        ser = DecisaoEventoComercialSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = aprovar_evento_comercial(
                evento=evento,
                usuario=request.user,
                motivo_decisao=ser.validated_data.get('motivo_decisao') or '',
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)
        return Response(EventoComercialRepresentacaoSerializer(atualizado).data)

    @action(
        detail=True,
        methods=['post'],
        url_path='rejeitar',
        permission_classes=[PodeAprovarEventosComerciais],
    )
    def rejeitar(self, request, pk=None):
        evento = self.get_object()
        ser = DecisaoEventoComercialSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = rejeitar_evento_comercial(
                evento=evento,
                usuario=request.user,
                motivo_decisao=ser.validated_data.get('motivo_decisao') or '',
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)
        return Response(EventoComercialRepresentacaoSerializer(atualizado).data)

    @action(
        detail=True,
        methods=['post'],
        url_path='estornar',
        permission_classes=[PodeAprovarEventosComerciais],
    )
    def estornar(self, request, pk=None):
        evento = self.get_object()
        ser = DecisaoEventoComercialSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = estornar_evento_comercial(
                evento=evento,
                usuario=request.user,
                motivo_decisao=ser.validated_data.get('motivo_decisao') or '',
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)
        return Response(EventoComercialRepresentacaoSerializer(atualizado).data)


class EventoFinanceiroOperacaoRepresentacaoViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    """Domínio 3 — Eventos Financeiros de Parcelas/Duplicatas (liquidação, inadimplência e estorno)."""

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    serializer_class = EventoFinanceiroOperacaoRepresentacaoSerializer
    permission_classes = [PodeRegistrarEventosFinanceiros]

    def get_queryset(self):
        qs = EventoFinanceiroOperacaoRepresentacao.objects.select_related(
            'empresa',
            'representada',
            'documento',
            'evento_origem',
            'registrado_por',
        ).all()
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        params = self.request.query_params
        if params.get('representada'):
            qs = qs.filter(representada_id=params['representada'])
        if params.get('documento'):
            qs = qs.filter(documento_id=params['documento'])
        if params.get('tipo_evento_financeiro'):
            qs = qs.filter(tipo_evento_financeiro=params['tipo_evento_financeiro'])
        if params.get('estornado') in ('true', 'false'):
            qs = qs.filter(estornado=(params['estornado'] == 'true'))
        search = (params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(documento__numero__icontains=search)
                | Q(numero_parcela_duplicata__icontains=search)
                | Q(referencia_comprovante__icontains=search)
                | Q(observacoes__icontains=search)
            )
        return qs

    @action(
        detail=False,
        methods=['post'],
        url_path='registrar-liquidacao',
        permission_classes=[PodeRegistrarEventosFinanceiros],
    )
    def registrar_liquidacao(self, request):
        ser = RegistrarLiquidacaoParcelaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        documento = DocumentoFiscalTerceiro.objects.filter(pk=data['documento']).first()
        if documento is None:
            raise ValidationError({'documento': 'Documento fiscal de terceiro não encontrado.'})

        try:
            evento, criado = registrar_liquidacao_parcela(
                documento=documento,
                numero_parcela_duplicata=data.get('numero_parcela_duplicata') or '001',
                data_evento_financeiro=data['data_evento_financeiro'],
                valor_liquidado=data['valor_liquidado'],
                valor_parcela_original=data.get('valor_parcela_original'),
                vencimento_duplicata=data.get('vencimento_duplicata'),
                referencia_comprovante=data.get('referencia_comprovante') or '',
                observacoes=data.get('observacoes') or '',
                chave_idempotencia=data.get('chave_idempotencia') or '',
                usuario=request.user,
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        return Response(
            {
                'criado': criado,
                'evento': EventoFinanceiroOperacaoRepresentacaoSerializer(evento).data,
            },
            status=status.HTTP_201_CREATED if criado else status.HTTP_200_OK,
        )

    @action(
        detail=False,
        methods=['post'],
        url_path='registrar-inadimplencia',
        permission_classes=[PodeRegistrarEventosFinanceiros],
    )
    def registrar_inadimplencia(self, request):
        ser = RegistrarInadimplenciaParcelaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        documento = DocumentoFiscalTerceiro.objects.filter(pk=data['documento']).first()
        if documento is None:
            raise ValidationError({'documento': 'Documento fiscal de terceiro não encontrado.'})

        try:
            evento, criado = registrar_inadimplencia_parcela(
                documento=documento,
                numero_parcela_duplicata=data.get('numero_parcela_duplicata') or '001',
                data_evento_financeiro=data['data_evento_financeiro'],
                valor_parcela_original=data.get('valor_parcela_original'),
                vencimento_duplicata=data.get('vencimento_duplicata'),
                observacoes=data.get('observacoes') or '',
                chave_idempotencia=data.get('chave_idempotencia') or '',
                usuario=request.user,
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)

        return Response(
            {
                'criado': criado,
                'evento': EventoFinanceiroOperacaoRepresentacaoSerializer(evento).data,
            },
            status=status.HTTP_201_CREATED if criado else status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=['post'],
        url_path='estornar',
        permission_classes=[PodeRegistrarEventosFinanceiros],
    )
    def estornar(self, request, pk=None):
        evento = self.get_object()
        ser = EstornarEventoFinanceiroSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            estorno = estornar_evento_financeiro(
                evento=evento,
                motivo_estorno=ser.validated_data['motivo_estorno'],
                data_estorno=ser.validated_data.get('data_estorno'),
                usuario=request.user,
            )
        except DjangoValidationError as exc:
            _raise_drf_validation(exc)
        return Response(
            EventoFinanceiroOperacaoRepresentacaoSerializer(estorno).data,
            status=status.HTTP_201_CREATED,
        )
