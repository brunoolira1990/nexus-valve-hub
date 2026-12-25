"""Serializers de ativo fixo / depreciação."""

from datetime import date
from decimal import Decimal

from rest_framework import serializers

from . import ativo_fixo_services as services
from .models_ativo_fixo import AtivoFixo, DepreciacaoAtivoFixo


class DepreciacaoAtivoFixoSerializer(serializers.ModelSerializer):
    competencia = serializers.CharField(read_only=True)

    class Meta:
        model = DepreciacaoAtivoFixo
        fields = '__all__'


class AtivoFixoSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )
    depreciacao_mensal = serializers.SerializerMethodField()
    valor_contabil_atual = serializers.SerializerMethodField()
    depreciacao_acumulada = serializers.SerializerMethodField()
    resultado_baixa = serializers.SerializerMethodField()
    depreciacoes = DepreciacaoAtivoFixoSerializer(many=True, read_only=True)

    class Meta:
        model = AtivoFixo
        fields = '__all__'
        read_only_fields = [
            'status', 'data_baixa', 'motivo_baixa', 'valor_alienacao',
        ]

    def _competencia_atual(self):
        hoje = date.today()
        return hoje.year, hoje.month

    def get_depreciacao_mensal(self, obj) -> str:
        return str(services.depreciacao_mensal(obj))

    def get_valor_contabil_atual(self, obj) -> str:
        ano, mes = self._competencia_atual()
        return str(services.valor_contabil_em(obj, ano=ano, mes=mes))

    def get_depreciacao_acumulada(self, obj) -> str:
        ano, mes = self._competencia_atual()
        return str(services.acumulado_ate(obj, ano=ano, mes=mes))

    def get_resultado_baixa(self, obj):
        resultado = services.resultado_baixa(obj)
        return str(resultado) if resultado is not None else None

    def validate(self, attrs):
        aquisicao = attrs.get('valor_aquisicao',
                              getattr(self.instance, 'valor_aquisicao', None))
        residual = attrs.get('valor_residual',
                             getattr(self.instance, 'valor_residual', Decimal('0')))
        if aquisicao is not None and residual is not None and residual > aquisicao:
            raise serializers.ValidationError(
                {'valor_residual': 'Maior que o valor de aquisição.'}
            )
        vida = attrs.get('vida_util_meses',
                         getattr(self.instance, 'vida_util_meses', None))
        if vida is not None and vida <= 0:
            raise serializers.ValidationError(
                {'vida_util_meses': 'Deve ser maior que zero.'}
            )
        return attrs
