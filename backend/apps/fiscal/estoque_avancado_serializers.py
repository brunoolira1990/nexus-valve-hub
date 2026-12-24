"""Serializers do estoque avancado (Onda 2, Modulo 7)."""

from __future__ import annotations

from rest_framework import serializers

from .estoque_avancado import disponivel_produto, validar_reserva
from .models import (
    DepositoEstoque,
    InventarioEstoque,
    ItemInventarioEstoque,
    LocalizacaoEstoque,
    MovimentacaoEstoqueManual,
    ParametroEstoqueProduto,
    ReservaEstoque,
    StatusReservaEstoque,
)


def _nome_usuario(usuario) -> str:
    if usuario is None:
        return ''
    return usuario.get_full_name() or usuario.get_username()


class DepositoEstoqueSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True, default='')
    localizacoes_count = serializers.SerializerMethodField()

    class Meta:
        model = DepositoEstoque
        fields = [
            'id', 'empresa', 'empresa_nome', 'codigo', 'nome', 'endereco',
            'ativo', 'localizacoes_count', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['id', 'criado_em', 'atualizado_em']

    def get_localizacoes_count(self, obj) -> int:
        return obj.localizacoes.count()


class LocalizacaoEstoqueSerializer(serializers.ModelSerializer):
    deposito_codigo = serializers.CharField(source='deposito.codigo', read_only=True, default='')
    deposito_nome = serializers.CharField(source='deposito.nome', read_only=True, default='')
    empresa = serializers.IntegerField(source='deposito.empresa_id', read_only=True)

    class Meta:
        model = LocalizacaoEstoque
        fields = [
            'id', 'deposito', 'deposito_codigo', 'deposito_nome', 'empresa',
            'codigo', 'descricao', 'ativo', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['id', 'criado_em', 'atualizado_em']


class ParametroEstoqueProdutoSerializer(serializers.ModelSerializer):
    produto_codigo = serializers.SerializerMethodField()
    produto_descricao = serializers.CharField(source='produto.descricao', read_only=True, default='')
    produto_estoque_minimo_legado = serializers.DecimalField(
        source='produto.estoque_minimo', max_digits=14, decimal_places=3, read_only=True,
    )
    deposito_padrao_nome = serializers.SerializerMethodField()
    localizacao_padrao_codigo = serializers.CharField(
        source='localizacao_padrao.codigo', read_only=True, default='',
    )
    disponivel = serializers.SerializerMethodField()

    class Meta:
        model = ParametroEstoqueProduto
        fields = [
            'id', 'empresa', 'produto', 'produto_codigo', 'produto_descricao',
            'produto_estoque_minimo_legado', 'deposito_padrao', 'deposito_padrao_nome',
            'localizacao_padrao', 'localizacao_padrao_codigo', 'estoque_minimo',
            'estoque_maximo', 'ponto_pedido', 'lead_time_dias', 'lote_compra',
            'ativo', 'disponivel', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['id', 'criado_em', 'atualizado_em']

    def get_produto_codigo(self, obj) -> str:
        return obj.produto.codigo_completo or ''

    def get_deposito_padrao_nome(self, obj) -> str:
        if not obj.deposito_padrao_id:
            return ''
        return f'{obj.deposito_padrao.codigo} — {obj.deposito_padrao.nome}'

    def get_disponivel(self, obj) -> dict:
        dados = disponivel_produto(obj.produto_id)
        return {chave: f'{valor:.3f}' for chave, valor in dados.items()}

    def validate(self, attrs):
        minimo = attrs.get('estoque_minimo', getattr(self.instance, 'estoque_minimo', None))
        maximo = attrs.get('estoque_maximo', getattr(self.instance, 'estoque_maximo', None))
        if minimo is not None and maximo is not None and maximo < minimo:
            raise serializers.ValidationError({
                'estoque_maximo': 'Estoque maximo nao pode ser menor que o minimo.',
            })
        deposito = attrs.get('deposito_padrao', getattr(self.instance, 'deposito_padrao', None))
        localizacao = attrs.get(
            'localizacao_padrao', getattr(self.instance, 'localizacao_padrao', None),
        )
        if deposito is not None and localizacao is not None and localizacao.deposito_id != deposito.id:
            raise serializers.ValidationError({
                'localizacao_padrao': 'Localizacao nao pertence ao deposito padrao.',
            })
        return attrs


class ReservaEstoqueSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    produto_codigo = serializers.SerializerMethodField()
    produto_descricao = serializers.CharField(source='produto.descricao', read_only=True, default='')
    corrida_numero = serializers.CharField(source='corrida.numero', read_only=True, default='')
    deposito_nome = serializers.SerializerMethodField()
    pedido_venda_numero = serializers.CharField(
        source='pedido_venda.numero', read_only=True, default='',
    )
    cliente_nome = serializers.CharField(source='cliente.razao_social', read_only=True, default='')
    criado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = ReservaEstoque
        fields = [
            'id', 'empresa', 'produto', 'produto_codigo', 'produto_descricao',
            'corrida', 'corrida_numero', 'deposito', 'deposito_nome',
            'pedido_venda', 'pedido_venda_numero', 'item_pedido_venda',
            'cliente', 'cliente_nome', 'quantidade', 'status', 'status_label',
            'validade', 'observacao', 'criado_por', 'criado_por_nome',
            'criado_em', 'atualizado_em', 'encerrado_em',
        ]
        read_only_fields = ['id', 'criado_por', 'criado_em', 'atualizado_em', 'encerrado_em']

    def get_produto_codigo(self, obj) -> str:
        return obj.produto.codigo_completo or ''

    def get_deposito_nome(self, obj) -> str:
        if not obj.deposito_id:
            return ''
        return f'{obj.deposito.codigo} — {obj.deposito.nome}'

    def get_criado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.criado_por)

    def validate(self, attrs):
        produto = attrs.get('produto', getattr(self.instance, 'produto', None))
        quantidade = attrs.get('quantidade', getattr(self.instance, 'quantidade', None))
        status_valor = attrs.get('status', getattr(self.instance, 'status', StatusReservaEstoque.ATIVA))
        pedido = attrs.get('pedido_venda', getattr(self.instance, 'pedido_venda', None))
        item = attrs.get('item_pedido_venda', getattr(self.instance, 'item_pedido_venda', None))
        if item is not None:
            if produto is not None and item.produto_id != produto.id:
                raise serializers.ValidationError({
                    'item_pedido_venda': 'Item do pedido e de outro produto.',
                })
            if pedido is None:
                attrs['pedido_venda'] = item.pedido
                pedido = item.pedido
            elif item.pedido_id != pedido.id:
                raise serializers.ValidationError({
                    'item_pedido_venda': 'Item nao pertence ao pedido informado.',
                })
        if pedido is not None and not attrs.get('cliente') and not getattr(self.instance, 'cliente_id', None):
            attrs['cliente'] = pedido.cliente
            if pedido.empresa_emitente_id and not attrs.get('empresa'):
                attrs['empresa_id'] = pedido.empresa_emitente_id
        if produto is not None and quantidade is not None and status_valor == StatusReservaEstoque.ATIVA:
            validar_reserva(
                produto.id, quantidade,
                excluir_reserva_id=self.instance.pk if self.instance else None,
            )
        return attrs


class ItemInventarioEstoqueSerializer(serializers.ModelSerializer):
    produto_codigo = serializers.SerializerMethodField()
    produto_descricao = serializers.CharField(source='produto.descricao', read_only=True, default='')
    corrida_numero = serializers.CharField(source='corrida.numero', read_only=True, default='')
    localizacao_codigo = serializers.CharField(
        source='localizacao.codigo', read_only=True, default='',
    )
    divergencia = serializers.SerializerMethodField()
    contado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = ItemInventarioEstoque
        fields = [
            'id', 'inventario', 'produto', 'produto_codigo', 'produto_descricao',
            'corrida', 'corrida_numero', 'localizacao', 'localizacao_codigo',
            'saldo_sistema', 'quantidade_contada', 'divergencia', 'observacao',
            'contado_em', 'contado_por', 'contado_por_nome', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = [
            'id', 'saldo_sistema', 'contado_em', 'contado_por', 'criado_em', 'atualizado_em',
        ]

    def get_produto_codigo(self, obj) -> str:
        return obj.produto.codigo_completo or ''

    def get_divergencia(self, obj):
        divergencia = obj.divergencia
        return f'{divergencia:.3f}' if divergencia is not None else None

    def get_contado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.contado_por)


class InventarioEstoqueSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    deposito_nome = serializers.SerializerMethodField()
    itens_total = serializers.SerializerMethodField()
    itens_contados = serializers.SerializerMethodField()
    divergencias = serializers.SerializerMethodField()
    criado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = InventarioEstoque
        fields = [
            'id', 'empresa', 'deposito', 'deposito_nome', 'titulo', 'status',
            'status_label', 'data_contagem', 'responsavel', 'observacao',
            'itens_total', 'itens_contados', 'divergencias',
            'ajustes_aplicados_em', 'criado_por', 'criado_por_nome',
            'criado_em', 'atualizado_em', 'concluido_em',
        ]
        read_only_fields = [
            'id', 'ajustes_aplicados_em', 'criado_por', 'criado_em',
            'atualizado_em', 'concluido_em',
        ]

    def get_deposito_nome(self, obj) -> str:
        if not obj.deposito_id:
            return ''
        return f'{obj.deposito.codigo} — {obj.deposito.nome}'

    def get_itens_total(self, obj) -> int:
        return obj.itens.count()

    def get_itens_contados(self, obj) -> int:
        return obj.itens.filter(quantidade_contada__isnull=False).count()

    def get_divergencias(self, obj) -> int:
        return sum(
            1 for item in obj.itens.filter(quantidade_contada__isnull=False)
            if item.divergencia
        )

    def get_criado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.criado_por)


class MovimentacaoEstoqueManualSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    produto_codigo = serializers.SerializerMethodField()
    produto_descricao = serializers.CharField(source='produto.descricao', read_only=True, default='')
    corrida_numero = serializers.CharField(source='corrida.numero', read_only=True, default='')
    deposito_nome = serializers.SerializerMethodField()
    localizacao_codigo = serializers.CharField(
        source='localizacao.codigo', read_only=True, default='',
    )
    criado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = MovimentacaoEstoqueManual
        fields = [
            'id', 'empresa', 'produto', 'produto_codigo', 'produto_descricao',
            'corrida', 'corrida_numero', 'deposito', 'deposito_nome',
            'localizacao', 'localizacao_codigo', 'inventario', 'tipo', 'tipo_label',
            'quantidade_assinada', 'saldo_antes', 'saldo_depois', 'motivo',
            'criado_por', 'criado_por_nome', 'criado_em',
        ]
        read_only_fields = fields

    def get_produto_codigo(self, obj) -> str:
        return obj.produto.codigo_completo or ''

    def get_deposito_nome(self, obj) -> str:
        if not obj.deposito_id:
            return ''
        return f'{obj.deposito.codigo} — {obj.deposito.nome}'

    def get_criado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.criado_por)
