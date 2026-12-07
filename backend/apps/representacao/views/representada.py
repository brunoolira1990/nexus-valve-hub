"""ViewSets de EmpresaRepresentada, FilialRepresentadaAutorizada e ContatoRepresentada."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Count, Q
from rest_framework import viewsets

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.utils import normalizar_cnpj
from apps.representacao.models import (
    ContatoRepresentada,
    EmpresaRepresentada,
    FilialRepresentadaAutorizada,
)
from apps.representacao.permissions import PodeGerenciarContratosRepresentacao
from apps.representacao.serializers import (
    ContatoRepresentadaSerializer,
    EmpresaRepresentadaDetailSerializer,
    EmpresaRepresentadaListSerializer,
    FilialRepresentadaAutorizadaSerializer,
)
from apps.representacao.services.auditoria_rep import (
    auditar_representada,
    snapshot_representada,
)
from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination
from nexus_erp.view_mixins import FriendlyDestroyMixin

ORDERING_REPRESENTADA = {
    'razao_social': 'razao_social',
    'nome_fantasia': 'nome_fantasia',
    'cnpj': 'cnpj',
    'cidade': 'cidade',
    'uf': 'uf',
    'ativo': 'ativo',
    'criado_em': 'criado_em',
}


class EmpresaRepresentadaViewSet(AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet):
    permission_classes = [PodeGerenciarContratosRepresentacao]
    pagination_class = NexusPageNumberPagination
    destroy_entity_label = 'empresa representada'

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return EmpresaRepresentadaDetailSerializer
        return EmpresaRepresentadaListSerializer

    def get_queryset(self):
        qs = (
            EmpresaRepresentada.objects.select_related('fornecedor_vinculado', 'cliente_faturamento')
            .annotate(
                total_filiais_autorizadas=Count('filiais_autorizadas', distinct=True),
                total_contratos=Count('contratos', distinct=True),
            )
        )
        if self.action == 'retrieve':
            qs = qs.prefetch_related('filiais_autorizadas', 'contatos')

        params = self.request.query_params
        search = (params.get('search') or '').strip()
        if search:
            cnpj_norm = normalizar_cnpj(search)
            filtro = (
                Q(razao_social__icontains=search)
                | Q(nome_fantasia__icontains=search)
                | Q(cidade__icontains=search)
                | Q(email_comercial__icontains=search)
            )
            if cnpj_norm:
                filtro |= Q(cnpj__icontains=cnpj_norm) | Q(filiais_autorizadas__cnpj__icontains=cnpj_norm)
            qs = qs.filter(filtro).distinct()

        ativo = (params.get('ativo') or '').strip().lower()
        if ativo in ('true', '1', 'sim'):
            qs = qs.filter(ativo=True)
        elif ativo in ('false', '0', 'nao', 'não'):
            qs = qs.filter(ativo=False)

        uf = (params.get('uf') or '').strip().upper()
        if uf:
            qs = qs.filter(uf=uf)

        return aplicar_ordering(qs, params.get('ordering'), ORDERING_REPRESENTADA, 'razao_social')

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        instance = serializer.save(criado_por=user, atualizado_por=user)
        auditar_representada(
            usuario=user,
            representada=instance,
            operacao=RegistroAuditoria.Operacao.CREATE,
            estado_anterior={},
        )

    @transaction.atomic
    def perform_update(self, serializer):
        user = self.request.user
        antes = snapshot_representada(serializer.instance)
        instance = serializer.save(atualizado_por=user)
        auditar_representada(
            usuario=user,
            representada=instance,
            operacao=RegistroAuditoria.Operacao.UPDATE,
            estado_anterior=antes,
        )


class FilialRepresentadaAutorizadaViewSet(AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet):
    serializer_class = FilialRepresentadaAutorizadaSerializer
    permission_classes = [PodeGerenciarContratosRepresentacao]
    pagination_class = NexusPageNumberPagination
    destroy_entity_label = 'filial autorizada da representada'

    def get_queryset(self):
        qs = FilialRepresentadaAutorizada.objects.select_related('representada').all()
        rep_id = (self.request.query_params.get('representada') or '').strip()
        if rep_id.isdigit():
            qs = qs.filter(representada_id=int(rep_id))
        ativo = (self.request.query_params.get('ativo') or '').strip().lower()
        if ativo in ('true', '1'):
            qs = qs.filter(ativo=True)
        elif ativo in ('false', '0'):
            qs = qs.filter(ativo=False)
        return qs.order_by('razao_social', 'id')

    @transaction.atomic
    def perform_create(self, serializer):
        instance = serializer.save()
        auditar_representada(
            usuario=self.request.user,
            representada=instance.representada,
            operacao=RegistroAuditoria.Operacao.UPDATE,
            estado_anterior={},
            estado_posterior={},
            acao='adicionar_filial_autorizada',
            anexos={'_filial_id': instance.pk, '_filial_razao_social': instance.razao_social},
            permitir_evento_sem_diff=True,
        )

    @transaction.atomic
    def perform_destroy(self, instance):
        rep = instance.representada
        filial_id = instance.pk
        razao = instance.razao_social
        super().perform_destroy(instance)
        auditar_representada(
            usuario=self.request.user,
            representada=rep,
            operacao=RegistroAuditoria.Operacao.UPDATE,
            estado_anterior={},
            estado_posterior={},
            acao='remover_filial_autorizada',
            anexos={'_filial_id': filial_id, '_filial_razao_social': razao},
            permitir_evento_sem_diff=True,
        )


class ContatoRepresentadaViewSet(AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet):
    serializer_class = ContatoRepresentadaSerializer
    permission_classes = [PodeGerenciarContratosRepresentacao]
    pagination_class = NexusPageNumberPagination
    destroy_entity_label = 'contato da representada'

    def get_queryset(self):
        qs = ContatoRepresentada.objects.select_related('representada').all()
        rep_id = (self.request.query_params.get('representada') or '').strip()
        if rep_id.isdigit():
            qs = qs.filter(representada_id=int(rep_id))
        tipo = (self.request.query_params.get('tipo') or '').strip().upper()
        if tipo:
            qs = qs.filter(tipo=tipo)
        return qs.order_by('tipo', '-principal', 'nome', 'id')
