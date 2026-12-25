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
    conta_contabil_nome = serializers.CharField(
        source='conta_contabil.nome', read_only=True, default=None,
    )
    conta_despesa_depreciacao_nome = serializers.CharField(
        source='conta_despesa_depreciacao.nome', read_only=True, default=None,
    )
    conta_depreciacao_acumulada_nome = serializers.CharField(
        source='conta_depreciacao_acumulada.nome', read_only=True,
        default=None,
    )
    centro_custo_nome = serializers.CharField(
        source='centro_custo.nome', read_only=True, default=None,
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
        if aquisicao is not None and aquisicao <= 0:
            raise serializers.ValidationError(
                {'valor_aquisicao': 'Deve ser maior que zero.'}
            )
        data_aquisicao = attrs.get(
            'data_aquisicao', getattr(self.instance, 'data_aquisicao', None),
        )
        data_inicio = attrs.get(
            'data_inicio_depreciacao',
            getattr(self.instance, 'data_inicio_depreciacao', None),
        )
        if data_aquisicao and data_inicio and data_inicio < data_aquisicao:
            raise serializers.ValidationError(
                {'data_inicio_depreciacao': 'Anterior à aquisição.'}
            )
        codigo = attrs.get('codigo', getattr(self.instance, 'codigo', ''))
        if codigo is not None and not str(codigo).strip():
            raise serializers.ValidationError({'codigo': 'Informe o código.'})
        return attrs
