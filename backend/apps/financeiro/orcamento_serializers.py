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
        validators = []  # unicidade com nulos conferida em validate()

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

    def validate(self, attrs):
        valor = attrs.get(
            'valor_orcado', getattr(self.instance, 'valor_orcado', None),
        )
        if valor is not None and valor < 0:
            raise serializers.ValidationError(
                {'valor_orcado': 'Não pode ser negativo.'}
            )
        ano = attrs.get('ano', getattr(self.instance, 'ano', None))
        if ano is not None and not 2000 <= ano <= 2100:
            raise serializers.ValidationError({'ano': 'Ano inválido.'})
        # Duplicidade da combinação (empresa/competência/tipo/centro/conta)
        empresa = attrs.get('empresa', getattr(self.instance, 'empresa', None))
        mes = attrs.get('mes', getattr(self.instance, 'mes', None))
        tipo = attrs.get('tipo', getattr(self.instance, 'tipo', None))
        if empresa and ano and mes and tipo:
            centro = attrs.get(
                'centro_custo', getattr(self.instance, 'centro_custo', None),
            )
            categoria = attrs.get(
                'categoria', getattr(self.instance, 'categoria', None),
            )
            qs = Orcamento.objects.filter(
                empresa=empresa, ano=ano, mes=mes, tipo=tipo,
                centro_custo=centro, categoria=categoria,
            )
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    'Já existe orçamento para esta competência/tipo/'
                    'centro/conta nesta empresa.'
                )
        return attrs
