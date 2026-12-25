from rest_framework import viewsets
from django.db.models import Q

from apps.core.empresa_escopo import EmpresaEscopoMixin
from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination

from .models import Corrida
from .serializers import CorridaSerializer


class CorridaViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    # Corrida e estoque/rastreabilidade: modulo estoque-logistica.
    rbac_modulo = 'estoque-logistica'
    empresa_campo = 'empresa'
    queryset = Corrida.objects.select_related('produto', 'fornecedor', 'empresa').all()
    serializer_class = CorridaSerializer
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = super().get_queryset()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            from apps.core.document_numbering import filtrar_queryset_por_numeros_documento

            qs = filtrar_queryset_por_numeros_documento(
                qs,
                search,
                'numero',
                'nf_entrada',
                q_extra=(
                    Q(produto__descricao__icontains=search)
                    | Q(produto__codigo_completo__icontains=search)
                    | Q(fornecedor__razao_social__icontains=search)
                    | Q(material__icontains=search)
                ),
            )
        material = (self.request.query_params.get('material') or '').strip()
        if material:
            qs = qs.filter(material__icontains=material)
        return aplicar_ordering(
            qs,
            self.request.query_params.get('ordering'),
            {'numero': 'numero', 'material': 'material'},
            '-id',
        )

    def perform_create(self, serializer):
        # Empresa ativa do contexto (header X-Empresa-Id); sem contexto,
        # Nexus. Consolidado ('todas') nao cria: cai para a padrao via
        # resolver (empresa_ativa_da_requisicao devolve None no
        # consolidado; nesse caso o default do model, Nexus, vale).
        empresa = self.empresa_ativa_da_requisicao()
        if empresa is not None:
            serializer.save(empresa=empresa)
        else:
            serializer.save()
