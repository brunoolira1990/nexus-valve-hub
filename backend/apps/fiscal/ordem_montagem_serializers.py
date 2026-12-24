"""Serializers da Ordem de Montagem (Onda 2, Modulo 9)."""

from __future__ import annotations

import re
from decimal import Decimal

from rest_framework import serializers

from .models import ApontamentoMontagem, ItemOrdemMontagem, OrdemMontagem


def _nome_usuario(usuario) -> str:
    if usuario is None:
        return ''
    return usuario.get_full_name() or usuario.get_username()


def mascarar_cnpj(cnpj: str) -> str:
    digitos = re.sub(r'\D', '', cnpj or '')
    if len(digitos) != 14:
        return cnpj or ''
    return f'{digitos[:2]}.***.***/****-{digitos[-2:]}'


class ItemOrdemMontagemSerializer(serializers.ModelSerializer):
    componente_codigo = serializers.SerializerMethodField()
    componente_descricao = serializers.CharField(
        source='componente_produto.descricao', read_only=True, default='',
    )
    quantidade_faltante_baixar = serializers.SerializerMethodField()
    custo_estimado = serializers.SerializerMethodField()
    custo_baixado = serializers.SerializerMethodField()
    reserva_status = serializers.CharField(
        source='reserva.status', read_only=True, default='',
    )

    class Meta:
        model = ItemOrdemMontagem
        fields = [
            'id', 'ordem', 'componente_produto', 'componente_codigo',
            'componente_descricao', 'composicao_item',
            'quantidade_por_unidade', 'perda_percentual',
            'quantidade_necessaria', 'quantidade_reservada',
            'quantidade_baixada', 'quantidade_faltante_baixar',
            'custo_unitario_snapshot', 'custo_estimado', 'custo_baixado',
            'obrigatorio', 'reserva', 'reserva_status', 'observacao',
            'criado_em', 'atualizado_em',
        ]
        read_only_fields = fields

    def get_componente_codigo(self, obj) -> str:
        return obj.componente_produto.codigo_completo or ''

    def get_quantidade_faltante_baixar(self, obj) -> str:
        return f'{obj.quantidade_faltante_baixar:.3f}'

    def get_custo_estimado(self, obj) -> str:
        return f'{obj.custo_estimado:.2f}'

    def get_custo_baixado(self, obj) -> str:
        return f'{obj.custo_baixado:.2f}'


class ApontamentoMontagemSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    registrado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = ApontamentoMontagem
        fields = [
            'id', 'ordem', 'tipo', 'tipo_label', 'responsavel',
            'quantidade_produzida', 'observacao', 'registrado_por',
            'registrado_por_nome', 'registrado_em',
        ]
        read_only_fields = fields

    def get_registrado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.registrado_por)


class OrdemMontagemSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    origem_label = serializers.CharField(source='get_origem_display', read_only=True)
    empresa_nome = serializers.CharField(
        source='empresa.razao_social', read_only=True, default='',
    )
    produto_final_codigo = serializers.SerializerMethodField()
    produto_final_descricao = serializers.CharField(
        source='produto_final.descricao', read_only=True, default='',
    )
    produto_final_preco_custo = serializers.DecimalField(
        source='produto_final.preco_custo', max_digits=14, decimal_places=2,
        read_only=True,
    )
    composicao_nome = serializers.SerializerMethodField()
    pedido_venda_numero = serializers.CharField(
        source='pedido_venda.numero', read_only=True, default='',
    )
    cliente_nome = serializers.CharField(
        source='cliente.razao_social', read_only=True, default='',
    )
    cliente_cnpj_mascarado = serializers.SerializerMethodField()
    deposito_nome = serializers.SerializerMethodField()
    localizacao_codigo = serializers.CharField(
        source='localizacao.codigo', read_only=True, default='',
    )
    corrida_montado_numero = serializers.CharField(
        source='corrida_produto_montado.numero', read_only=True, default='',
    )
    quantidade_restante = serializers.SerializerMethodField()
    percentual_produzido = serializers.SerializerMethodField()
    custo_estimado_componentes = serializers.SerializerMethodField()
    componentes_total = serializers.SerializerMethodField()
    componentes_reservados = serializers.SerializerMethodField()
    atrasada = serializers.SerializerMethodField()
    criado_por_nome = serializers.SerializerMethodField()
    componentes = ItemOrdemMontagemSerializer(many=True, read_only=True)
    apontamentos = ApontamentoMontagemSerializer(many=True, read_only=True)

    class Meta:
        model = OrdemMontagem
        fields = [
            'id', 'numero', 'empresa', 'empresa_nome', 'produto_final',
            'produto_final_codigo', 'produto_final_descricao',
            'produto_final_preco_custo', 'composicao', 'composicao_nome',
            'origem', 'origem_label', 'pedido_venda', 'pedido_venda_numero',
            'item_pedido_venda', 'cliente', 'cliente_nome',
            'cliente_cnpj_mascarado', 'deposito', 'deposito_nome',
            'localizacao', 'localizacao_codigo',
            'quantidade_planejada', 'quantidade_produzida',
            'quantidade_restante', 'percentual_produzido', 'status',
            'status_label', 'responsavel', 'data_prevista', 'atrasada',
            'iniciada_em', 'concluida_em', 'cancelada_em',
            'motivo_cancelamento', 'custo_componentes', 'custo_mao_obra',
            'custo_outros', 'custo_total', 'custo_unitario_montado',
            'custo_estimado_componentes', 'corrida_produto_montado',
            'corrida_montado_numero', 'componentes_total',
            'componentes_reservados', 'observacao', 'criado_por',
            'criado_por_nome', 'criado_em', 'atualizado_em',
            'componentes', 'apontamentos',
        ]
        read_only_fields = [
            'id', 'numero', 'origem', 'quantidade_produzida', 'status',
            'iniciada_em', 'concluida_em', 'cancelada_em',
            'motivo_cancelamento', 'custo_componentes', 'custo_mao_obra',
            'custo_outros', 'custo_total', 'custo_unitario_montado',
            'corrida_produto_montado', 'criado_por', 'criado_em',
            'atualizado_em',
        ]

    def get_produto_final_codigo(self, obj) -> str:
        return obj.produto_final.codigo_completo or ''

    def get_composicao_nome(self, obj) -> str:
        if not obj.composicao_id:
            return 'Componentes manuais'
        return obj.composicao.nome or obj.composicao.get_tipo_composicao_display()

    def get_cliente_cnpj_mascarado(self, obj) -> str:
        return mascarar_cnpj(obj.cliente.cnpj) if obj.cliente_id else ''

    def get_deposito_nome(self, obj) -> str:
        if not obj.deposito_id:
            return ''
        return f'{obj.deposito.codigo} — {obj.deposito.nome}'

    def get_quantidade_restante(self, obj) -> str:
        return f'{obj.quantidade_restante:.3f}'

    def get_percentual_produzido(self, obj) -> str:
        return f'{obj.percentual_produzido:.2f}'

    def get_custo_estimado_componentes(self, obj) -> str:
        total = sum(
            (item.custo_estimado for item in obj.componentes.all()), Decimal('0'),
        )
        return f'{total:.2f}'

    def get_componentes_total(self, obj) -> int:
        return obj.componentes.count()

    def get_componentes_reservados(self, obj) -> int:
        return sum(
            1 for item in obj.componentes.all()
            if item.reserva_id and item.reserva.status == 'ATIVA'
        )

    def get_atrasada(self, obj) -> bool:
        from django.utils import timezone

        return bool(
            obj.data_prevista
            and obj.data_prevista < timezone.localdate()
            and obj.status in ('ABERTA', 'EM_MONTAGEM')
        )

    def get_criado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.criado_por)
