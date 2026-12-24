"""ViewSets de EmpresaRepresentada, FilialRepresentadaAutorizada e ContatoRepresentada."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Fornecedor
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


    @action(detail=False, methods=['post'], url_path='vincular-fornecedor')
    @transaction.atomic
    def vincular_fornecedor(self, request):
        """Cria (ou reaproveita) a EmpresaRepresentada de um fornecedor já cadastrado.

        Permite selecionar, no contrato de representação, um fornecedor do
        cadastro geral sem recadastrar a empresa: a representada nasce com os
        dados copiados do fornecedor e ``fornecedor_vinculado`` apontando para
        ele. Idempotente: chamadas repetidas retornam a mesma representada
        (match por ``fornecedor_vinculado`` ou pelo CNPJ normalizado).
        """
        bruto = request.data.get('fornecedor_id') if hasattr(request.data, 'get') else None
        try:
            fornecedor_id = int(bruto)
        except (TypeError, ValueError):
            msg = 'Informe o fornecedor (fornecedor_id) para vincular como empresa representada.'
            return Response({'detail': msg, 'mensagem': msg}, status=status.HTTP_400_BAD_REQUEST)

        fornecedor = Fornecedor.objects.filter(pk=fornecedor_id).first()
        if fornecedor is None:
            msg = 'Fornecedor não encontrado.'
            return Response({'detail': msg, 'mensagem': msg}, status=status.HTTP_404_NOT_FOUND)
        if not fornecedor.ativo:
            msg = 'Fornecedor inativo não pode ser vinculado como empresa representada.'
            return Response({'detail': msg, 'mensagem': msg}, status=status.HTTP_400_BAD_REQUEST)

        cnpj_norm = normalizar_cnpj(fornecedor.cnpj)
        if not cnpj_norm:
            msg = 'Fornecedor sem CNPJ válido: complete o cadastro do fornecedor antes de vinculá-lo.'
            return Response({'detail': msg, 'mensagem': msg}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        dados_fornecedor = {
            'razao_social': fornecedor.razao_social,
            'nome_fantasia': fornecedor.nome_fantasia,
            'cnpj': cnpj_norm,
            'ie': fornecedor.ie,
            'inscricao_municipal': fornecedor.inscricao_municipal,
            'cnae': fornecedor.cnae,
            'regime_tributario': fornecedor.regime_tributario,
            'logradouro': fornecedor.logradouro,
            'numero': fornecedor.numero,
            'complemento': fornecedor.complemento,
            'bairro': fornecedor.bairro,
            'cidade': fornecedor.cidade,
            'uf': fornecedor.uf,
            'cep': fornecedor.cep,
            'telefone': fornecedor.telefone,
            'telefone_alternativo': fornecedor.telefone_alternativo,
            'email_comercial': fornecedor.email,
            'contato_responsavel': fornecedor.contato_responsavel,
        }

        existente = (
            EmpresaRepresentada.objects.select_for_update()
            .filter(Q(fornecedor_vinculado=fornecedor) | Q(cnpj=cnpj_norm))
            .order_by('id')
            .first()
        )
        if existente is None:
            instance = EmpresaRepresentada.objects.create(
                **dados_fornecedor,
                fornecedor_vinculado=fornecedor,
                ativo=True,
                criado_por=user,
                atualizado_por=user,
            )
            auditar_representada(
                usuario=user,
                representada=instance,
                operacao=RegistroAuditoria.Operacao.CREATE,
                estado_anterior={},
                acao='vincular_fornecedor',
                anexos={'_fornecedor_id': fornecedor.pk, '_fornecedor_razao_social': fornecedor.razao_social},
            )
            serializer = EmpresaRepresentadaListSerializer(instance)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        antes = snapshot_representada(existente)
        alterou = False
        if existente.fornecedor_vinculado_id != fornecedor.pk:
            existente.fornecedor_vinculado = fornecedor
            alterou = True
        if not existente.ativo:
            existente.ativo = True
            alterou = True
        # Completa campos vazios da representada com os dados do fornecedor,
        # sem sobrescrever o que já foi ajustado no cadastro de representação.
        for campo, valor in dados_fornecedor.items():
            if campo in ('razao_social', 'cnpj'):
                continue
            if valor and not (getattr(existente, campo) or '').strip():
                setattr(existente, campo, valor)
                alterou = True
        if alterou:
            existente.atualizado_por = user
            existente.save()
            auditar_representada(
                usuario=user,
                representada=existente,
                operacao=RegistroAuditoria.Operacao.UPDATE,
                estado_anterior=antes,
                acao='vincular_fornecedor',
                anexos={'_fornecedor_id': fornecedor.pk, '_fornecedor_razao_social': fornecedor.razao_social},
            )
        serializer = EmpresaRepresentadaListSerializer(existente)
        return Response(serializer.data, status=status.HTTP_200_OK)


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
