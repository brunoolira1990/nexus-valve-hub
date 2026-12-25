"""Serializers de gestão orçamentária."""

from rest_framework import serializers

from . import orcamento_services as services
from .models_orcamento import Orcamento


class OrcamentoSerializer(serializers.ModelSerializer):
    competencia = serializers.CharField(read_only=True)
    tipo_display = serializers.CharField(
        source='get_tipo_display', read_only=True,
    )
    centro_custo_nome = serializers.CharField(
        source='centro_custo.nome', read_only=True, default=None,
    )
    categoria_nome = serializers.CharField(
        source='categoria.nome', read_only=True, default=None,
    )
    valor_realizado = serializers.SerializerMethodField()
    variacao = serializers.SerializerMethodField()
    percentual_realizado = serializers.SerializerMethodField()
    estourado = serializers.SerializerMethodField()

    class Meta:
        model = Orcamento
        fields = '__all__'

    def _comparativo(self, obj) -> dict:
        cache = getattr(obj, '_comparativo_cache', None)
        if cache is None:
            cache = services.comparativo(obj)
            obj._comparativo_cache = cache
        return cache

    def get_valor_realizado(self, obj) -> str:
        return str(self._comparativo(obj)['valor_realizado'])

    def get_variacao(self, obj) -> str:
        return str(self._comparativo(obj)['variacao'])

    def get_percentual_realizado(self, obj):
        percentual = self._comparativo(obj)['percentual_realizado']
        return str(percentual) if percentual is not None else None

    def get_estourado(self, obj) -> bool:
        return self._comparativo(obj)['estourado']

    def validate_mes(self, value):
        if not 1 <= value <= 12:
            raise serializers.ValidationError('Mês entre 1 e 12.')
        return value
