"""Serializers de ordem de corte."""

from rest_framework import serializers

from . import ordem_corte_services as services
from .models_ordem_corte import ItemOrdemCorte, OrdemCorte


class ItemOrdemCorteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemOrdemCorte
        fields = '__all__'


class OrdemCorteSerializer(serializers.ModelSerializer):
    itens = ItemOrdemCorteSerializer(many=True, read_only=True)
    produto_descricao = serializers.CharField(
        source='produto.descricao', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )
    sobra = serializers.SerializerMethodField()

    class Meta:
        model = OrdemCorte
        fields = '__all__'
        read_only_fields = [
            'numero', 'status', 'estoque_baixado', 'concluida_em',
            'criado_por',
        ]

    def get_sobra(self, obj) -> dict:
        return {
            chave: (str(valor) if not isinstance(valor, (bool, int, str))
                    else valor)
            for chave, valor in services.calcular_sobra(obj).items()
        }

    def validate(self, attrs):
        empresa = attrs.get('empresa', getattr(self.instance, 'empresa', None))
        pedido = attrs.get(
            'pedido_venda', getattr(self.instance, 'pedido_venda', None),
        )
        if pedido and empresa and pedido.empresa_id != empresa.pk:
            raise serializers.ValidationError(
                {'pedido_venda': 'Pedido de outra empresa.'}
            )
        return attrs
