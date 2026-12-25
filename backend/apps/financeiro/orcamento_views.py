"""API orçamentária: ``financeiro/orcamentos`` (módulo financeiro)."""

from __future__ import annotations

from datetime import date

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin, resolver_empresa_ativa
from nexus_erp.pagination import NexusPageNumberPagination

from . import orcamento_services as services
from .models_orcamento import Orcamento
from .orcamento_serializers import OrcamentoSerializer


class OrcamentoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'financeiro'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    queryset = Orcamento.objects.select_related(
        'empresa', 'centro_custo', 'categoria',
    )
    serializer_class = OrcamentoSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        ano = self.request.query_params.get('ano')
        mes = self.request.query_params.get('mes')
        tipo = self.request.query_params.get('tipo')
        if ano:
            qs = qs.filter(ano=ano)
        if mes:
            qs = qs.filter(mes=mes)
        if tipo:
            qs = qs.filter(tipo=tipo)
        return qs

    @action(detail=False, methods=['get'])
    def comparativo(self, request):
        """GET ?ano=&mes= — orçado x realizado da empresa ativa."""
        empresa = resolver_empresa_ativa(request, request.user)
        if empresa is None:
            raise ValidationError(
                {'empresa': 'Informe uma empresa (não consolidado).'}
            )
        hoje = date.today()
        try:
            ano = int(request.query_params.get('ano') or hoje.year)
            mes = int(request.query_params.get('mes') or hoje.month)
        except ValueError:
            raise ValidationError({'competencia': 'Ano/mês inválidos.'})
        if not 1 <= mes <= 12:
            raise ValidationError({'mes': 'Mês entre 1 e 12.'})
        return Response(services.comparativo_empresa(
            empresa_id=empresa.pk, ano=ano, mes=mes,
        ))
