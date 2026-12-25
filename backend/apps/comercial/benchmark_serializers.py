"""Serializers benchmark do Comercial."""

from rest_framework import serializers

from apps.produtos.models import FamiliaProduto, Produto

from .models_benchmark import (
    AlcadaCompra,
    AprovacaoPedidoCompra,
    HistoricoAprovacaoCompra,
    ItemTabelaPreco,
    ItemVendaTriangular,
    TabelaPreco,
    VendaTriangular,
)


class ItemTabelaPrecoSerializer(serializers.ModelSerializer):
    produto = serializers.PrimaryKeyRelatedField(
        queryset=Produto.objects.all(),
        required=False, allow_null=True,
    )
    familia = serializers.PrimaryKeyRelatedField(
        queryset=FamiliaProduto.objects.all(),
        required=False, allow_null=True,
    )
    produto_descricao = serializers.CharField(
        source='produto.descricao', read_only=True, default=None,
    )
    familia_nome = serializers.CharField(
        source='familia.descricao_base', read_only=True, default=None,
    )
    desconto_maximo_efetivo = serializers.DecimalField(
        max_digits=7, decimal_places=4, read_only=True,
    )

    class Meta:
        model = ItemTabelaPreco
        fields = '__all__'
        # Constraints condicionais (produto XOR família): o validador
        # automático exigiria os dois campos; duplicidade é conferida
        # manualmente em validate().
        validators = []

    def validate(self, attrs):
        produto = attrs.get('produto', getattr(self.instance, 'produto', None))
        familia = attrs.get('familia', getattr(self.instance, 'familia', None))
        if bool(produto) == bool(familia):
            raise serializers.ValidationError(
                'Informe produto OU família (exatamente um).'
            )
        preco = attrs.get('preco', getattr(self.instance, 'preco', None))
        if preco is not None and preco <= 0:
            raise serializers.ValidationError(
                {'preco': 'Preço deve ser maior que zero.'}
            )
        quantidade = attrs.get(
            'quantidade_minima',
            getattr(self.instance, 'quantidade_minima', None),
        )
        if quantidade is not None and quantidade < 0:
            raise serializers.ValidationError(
                {'quantidade_minima': 'Não pode ser negativa.'}
            )
        desconto = attrs.get(
            'desconto_maximo_percentual',
            getattr(self.instance, 'desconto_maximo_percentual', None),
        )
        if desconto is not None and not 0 <= desconto <= 100:
            raise serializers.ValidationError(
                {'desconto_maximo_percentual': 'Entre 0% e 100%.'}
            )
        tabela = attrs.get('tabela', getattr(self.instance, 'tabela', None))
        if tabela is not None and quantidade is not None:
            duplicado = ItemTabelaPreco.objects.filter(
                tabela=tabela, produto=produto, familia=familia,
                quantidade_minima=quantidade,
            )
            if self.instance is not None:
                duplicado = duplicado.exclude(pk=self.instance.pk)
            if duplicado.exists():
                raise serializers.ValidationError(
                    'Já existe item para este produto/família nesta '
                    'faixa de quantidade.'
                )
        return attrs


class TabelaPrecoSerializer(serializers.ModelSerializer):
    itens = ItemTabelaPrecoSerializer(many=True, read_only=True)
    empresa_nome = serializers.CharField(
        source='empresa.razao_social', read_only=True,
    )

    class Meta:
        model = TabelaPreco
        fields = '__all__'

    def validate(self, attrs):
        inicio = attrs.get('vigencia_inicio',
                           getattr(self.instance, 'vigencia_inicio', None))
        fim = attrs.get('vigencia_fim',
                        getattr(self.instance, 'vigencia_fim', None))
        if inicio and fim and fim < inicio:
            raise serializers.ValidationError(
                {'vigencia_fim': 'Anterior ao início da vigência.'}
            )
        desconto = attrs.get(
            'desconto_maximo_percentual',
            getattr(self.instance, 'desconto_maximo_percentual', None),
        )
        if desconto is not None and not 0 <= desconto <= 100:
            raise serializers.ValidationError(
                {'desconto_maximo_percentual': 'Entre 0% e 100%.'}
            )
        nome = attrs.get('nome', getattr(self.instance, 'nome', ''))
        if nome is not None and not str(nome).strip():
            raise serializers.ValidationError({'nome': 'Informe o nome.'})
        return attrs


class ItemVendaTriangularSerializer(serializers.ModelSerializer):
    produto_descricao = serializers.CharField(
        source='produto.descricao', read_only=True,
    )
    total_venda = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    total_custo = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )

    class Meta:
        model = ItemVendaTriangular
        fields = '__all__'

    def validate(self, attrs):
        quantidade = attrs.get(
            'quantidade', getattr(self.instance, 'quantidade', None),
        )
        if quantidade is not None and quantidade <= 0:
            raise serializers.ValidationError(
                {'quantidade': 'Deve ser maior que zero.'}
            )
        for campo in ('valor_unitario_venda', 'valor_unitario_custo'):
            valor = attrs.get(campo, getattr(self.instance, campo, None))
            if valor is not None and valor < 0:
                raise serializers.ValidationError(
                    {campo: 'Não pode ser negativo.'}
                )
        return attrs


class VendaTriangularSerializer(serializers.ModelSerializer):
    itens = ItemVendaTriangularSerializer(many=True, read_only=True)
    fornecedor_nome = serializers.CharField(
        source='fornecedor.razao_social', read_only=True,
    )
    cliente_nome = serializers.CharField(
        source='cliente.razao_social', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )
    margem = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )

    class Meta:
        model = VendaTriangular
        fields = '__all__'
        read_only_fields = ['numero', 'status']
        validators = []  # unicidade condicional do número gerado

    def validate(self, attrs):
        empresa = attrs.get('empresa', getattr(self.instance, 'empresa', None))
        for campo in ('pedido_venda', 'pedido_compra'):
            pedido = attrs.get(campo, getattr(self.instance, campo, None))
            if pedido and empresa and pedido.empresa_id != empresa.pk:
                raise serializers.ValidationError(
                    {campo: 'Pedido de outra empresa.'}
                )
        for campo in ('valor_venda', 'valor_custo'):
            valor = attrs.get(campo, getattr(self.instance, campo, None))
            if valor is not None and valor < 0:
                raise serializers.ValidationError(
                    {campo: 'Não pode ser negativo.'}
                )
        for campo in ('nf_venda_chave', 'nf_remessa_chave'):
            chave = (attrs.get(campo) or '').strip()
            if chave and (len(chave) != 44 or not chave.isdigit()):
                raise serializers.ValidationError(
                    {campo: 'Chave de NF-e deve ter 44 dígitos.'}
                )
        return attrs


class AlcadaCompraSerializer(serializers.ModelSerializer):
    aprovador_nome = serializers.CharField(
        source='aprovador.username', read_only=True,
    )

    class Meta:
        model = AlcadaCompra
        fields = '__all__'

    def validate(self, attrs):
        minimo = attrs.get('valor_minimo',
                           getattr(self.instance, 'valor_minimo', None))
        maximo = attrs.get('valor_maximo',
                           getattr(self.instance, 'valor_maximo', None))
        if minimo is not None and minimo < 0:
            raise serializers.ValidationError(
                {'valor_minimo': 'Não pode ser negativo.'}
            )
        if minimo is not None and maximo is not None and maximo < minimo:
            raise serializers.ValidationError(
                {'valor_maximo': 'Menor que o valor mínimo da faixa.'}
            )
        return attrs


class HistoricoAprovacaoCompraSerializer(serializers.ModelSerializer):
    usuario_nome = serializers.CharField(
        source='usuario.username', read_only=True, default=None,
    )

    class Meta:
        model = HistoricoAprovacaoCompra
        fields = '__all__'


class AprovacaoPedidoCompraSerializer(serializers.ModelSerializer):
    historico = HistoricoAprovacaoCompraSerializer(many=True, read_only=True)
    pedido_numero = serializers.CharField(
        source='pedido_compra.numero', read_only=True,
    )
    aprovador_nome = serializers.CharField(
        source='aprovador.username', read_only=True, default=None,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = AprovacaoPedidoCompra
        fields = '__all__'
        read_only_fields = [
            'empresa', 'alcada', 'aprovador', 'valor', 'status',
            'solicitado_por', 'decidido_por', 'decidido_em', 'motivo',
        ]
