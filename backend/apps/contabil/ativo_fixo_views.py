"""API de ativo fixo: ``contabil/ativos-fixos`` (módulo contabil)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin, resolver_empresa_ativa
from nexus_erp.pagination import NexusPageNumberPagination

from . import ativo_fixo_services as services
from .ativo_fixo_serializers import AtivoFixoSerializer
from .models_ativo_fixo import AtivoFixo


def _competencia(request) -> tuple[int, int]:
    hoje = date.today()
    try:
        ano = int(request.data.get('ano') or request.query_params.get('ano')
                  or hoje.year)
        mes = int(request.data.get('mes') or request.query_params.get('mes')
                  or hoje.month)
    except (TypeError, ValueError):
        raise ValidationError({'competencia': 'Ano/mês inválidos.'})
    if not 1 <= mes <= 12:
        raise ValidationError({'mes': 'Mês entre 1 e 12.'})
    return ano, mes


class AtivoFixoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'contabil'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    queryset = AtivoFixo.objects.select_related(
        'empresa', 'conta_contabil', 'centro_custo',
    ).prefetch_related('depreciacoes')
    serializer_class = AtivoFixoSerializer

    @action(detail=True, methods=['post'], url_path='gerar-depreciacao')
    def gerar_depreciacao(self, request, pk=None):
        ativo = self.get_object()
        ano, mes = _competencia(request)
        criadas = services.gerar_depreciacoes(ativo, ano=ano, mes=mes)
        return Response({
            'ativo_id': ativo.pk,
            'competencia': f'{ano:04d}-{mes:02d}',
            'parcelas_criadas': len(criadas),
            'lancamentos_criados': sum(
                1 for parcela in criadas if parcela.lancamento_contabil_id
            ),
            'valor_contabil': str(
                services.valor_contabil_em(ativo, ano=ano, mes=mes)
            ),
        })

    @action(detail=False, methods=['post'], url_path='gerar-depreciacao-mes')
    def gerar_depreciacao_mes(self, request):
        """Gera a depreciação do mês de todos os ativos da empresa ativa."""
        empresa = resolver_empresa_ativa(request, request.user)
        if empresa is None:
            raise ValidationError(
                {'empresa': 'Informe uma empresa (não consolidado).'}
            )
        ano, mes = _competencia(request)
        return Response(services.gerar_depreciacoes_empresa(
            empresa_id=empresa.pk, ano=ano, mes=mes,
        ))

    @action(detail=True, methods=['post'])
    def baixar(self, request, pk=None):
        ativo = self.get_object()
        data_param = request.data.get('data_baixa')
        try:
            data_baixa = (
                date.fromisoformat(data_param) if data_param else date.today()
            )
            valor = Decimal(str(request.data.get('valor_alienacao') or '0'))
        except (ValueError, InvalidOperation):
            raise ValidationError('Data ou valor de alienação inválido.')
        try:
            ativo = services.baixar_ativo(
                ativo, data_baixa=data_baixa,
                motivo=request.data.get('motivo_baixa') or '',
                valor_alienacao=valor,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, 'message_dict')
                else exc.messages
            )
        return Response(self.get_serializer(ativo).data)
