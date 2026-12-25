"""Serializers de ordem de corte."""

from rest_framework import serializers

from . import ordem_corte_services as services
from .models_ordem_corte import ItemOrdemCorte, OrdemCorte


class ItemOrdemCorteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemOrdemCorte
        fields = '__all__'

    def validate(self, attrs):
        comprimento = attrs.get(
            'comprimento_mm', getattr(self.instance, 'comprimento_mm', None),
        )
        if comprimento is not None and comprimento <= 0:
            raise serializers.ValidationError(
                {'comprimento_mm': 'Deve ser maior que zero.'}
            )
        quantidade = attrs.get(
            'quantidade', getattr(self.instance, 'quantidade', None),
        )
        if quantidade is not None and quantidade <= 0:
            raise serializers.ValidationError(
                {'quantidade': 'Deve ser maior que zero.'}
            )
        ordem = attrs.get('ordem', getattr(self.instance, 'ordem', None))
        largura = attrs.get(
            'largura_mm', getattr(self.instance, 'largura_mm', None),
        )
        if (
            ordem is not None
            and ordem.tipo_material == OrdemCorte.TipoMaterial.CHAPA
            and largura is not None and largura <= 0
        ):
            raise serializers.ValidationError(
                {'largura_mm': 'Chapa exige largura da peça.'}
            )
        return attrs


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
        validators = []  # unicidade condicional do número gerado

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
        comprimento = attrs.get(
            'comprimento_original_mm',
            getattr(self.instance, 'comprimento_original_mm', None),
        )
        if comprimento is not None and comprimento <= 0:
            raise serializers.ValidationError(
                {'comprimento_original_mm': 'Informe a medida original.'}
            )
        tipo = attrs.get(
            'tipo_material', getattr(self.instance, 'tipo_material', None),
        )
        largura = attrs.get(
            'largura_original_mm',
            getattr(self.instance, 'largura_original_mm', None),
        )
        if tipo == OrdemCorte.TipoMaterial.CHAPA and largura is not None \
                and largura <= 0:
            raise serializers.ValidationError(
                {'largura_original_mm': 'Chapa exige largura original.'}
            )
        quantidade = attrs.get(
            'quantidade_original',
            getattr(self.instance, 'quantidade_original', None),
        )
        if quantidade is not None and quantidade <= 0:
            raise serializers.ValidationError(
                {'quantidade_original': 'Deve ser maior que zero.'}
            )
        return attrs
