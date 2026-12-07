"""ViewSets de Contratos de Representação, Versões Imutáveis e Faixas de Comissão."""

from __future__ import annotations

from datetime import date

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response

from apps.auditoria.models import RegistroAuditoria
from apps.core.document_numbering import filtrar_queryset_por_numeros_documento
from apps.representacao.models import (
    ContratoRepresentacao,
    ContratoRepresentacaoVersao,
    RegraComissaoFaixa,
)
from apps.representacao.permissions import PodeGerenciarContratosRepresentacao
from apps.representacao.serializers import (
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


class ContratoRepresentacaoViewSet(AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet):
    permission_classes = [PodeGerenciarContratosRepresentacao]
    pagination_class = NexusPageNumberPagination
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
            .prefetch_related('versoes', 'versoes__faixas_comissao')
            .annotate(total_versoes=Count('versoes', distinct=True))
        )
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
        emp_id = (params.get('empresa') or '').strip()
        if emp_id.isdigit():
            qs = qs.filter(empresa_id=int(emp_id))
        st = (params.get('status') or '').strip().upper()
        if st:
            qs = qs.filter(status=st)

        return aplicar_ordering(qs, params.get('ordering'), ORDERING_CONTRATO, '-criado_em')

    def create(self, request, *args, **kwargs):
        serializer = ContratoRepresentacaoCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = serializer.validated_data
        try:
            contrato = criar_contrato_representacao(
                empresa_id=vd['empresa'].pk,
                representada_id=vd['representada'].pk,
                titulo=vd['titulo'],
                numero=vd.get('numero', ''),
                observacoes=vd.get('observacoes', ''),
                usuario=request.user,
            )
        except ContratoRepresentacaoError as exc:
            return _erro_dominio(exc)
        out = ContratoRepresentacaoDetailSerializer(contrato, context={'request': request})
        return Response(out.data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def perform_update(self, serializer):
        antes = snapshot_contrato(serializer.instance)
        instance = serializer.save(atualizado_por=self.request.user)
        auditar_contrato(
            usuario=self.request.user,
            contrato=instance,
            operacao=RegistroAuditoria.Operacao.UPDATE,
            estado_anterior=antes,
        )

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


class ContratoRepresentacaoVersaoViewSet(AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet):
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


class RegraComissaoFaixaViewSet(AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet):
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
        versao_id = (self.request.query_params.get('contrato_versao') or '').strip()
        if versao_id.isdigit():
            qs = qs.filter(contrato_versao_id=int(versao_id))
        return qs.order_by('prioridade', 'id')

    def perform_destroy(self, instance):
        if not instance.contrato_versao.eh_editavel:
            raise DRFValidationError('Não é permitido remover faixas de uma versão já ativada.')
        super().perform_destroy(instance)
