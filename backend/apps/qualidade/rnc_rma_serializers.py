"""Serializers do RNC/RMA (Onda 2, Modulo 10)."""

from __future__ import annotations

import re
from decimal import Decimal

from rest_framework import serializers

from .models import (
    AcaoCorretiva,
    AutorizacaoDevolucao,
    EventoQualidade,
    ItemAutorizacaoDevolucao,
    RegistroNaoConformidade,
)


def _nome_usuario(usuario) -> str:
    if usuario is None:
        return ''
    return usuario.get_full_name() or usuario.get_username()


def mascarar_cnpj(cnpj: str) -> str:
    digitos = re.sub(r'\D', '', cnpj or '')
    if len(digitos) != 14:
        return cnpj or ''
    return f'{digitos[:2]}.***.***/****-{digitos[-2:]}'


class EventoQualidadeSerializer(serializers.ModelSerializer):
    registrado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = EventoQualidade
        fields = [
            'id', 'tipo', 'descricao', 'status_anterior', 'status_novo',
            'registrado_por_nome', 'registrado_em',
        ]
        read_only_fields = fields

    def get_registrado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.registrado_por)


class AcaoCorretivaSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    eficacia_label = serializers.CharField(
        source='get_eficacia_display', read_only=True,
    )
    rnc_numero = serializers.CharField(source='rnc.numero', read_only=True)
    vencida = serializers.SerializerMethodField()
    verificada_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = AcaoCorretiva
        fields = [
            'id', 'rnc', 'rnc_numero', 'tipo', 'tipo_label', 'descricao',
            'responsavel', 'prazo', 'status', 'status_label', 'concluida_em',
            'eficacia', 'eficacia_label', 'verificada_em',
            'verificada_por_nome', 'observacao_verificacao', 'vencida',
            'criado_em', 'atualizado_em',
        ]
        read_only_fields = fields

    def get_vencida(self, obj) -> bool:
        from django.utils import timezone

        return bool(
            obj.prazo and obj.prazo < timezone.localdate()
            and obj.status in ('ABERTA', 'EM_ANDAMENTO')
        )

    def get_verificada_por_nome(self, obj) -> str:
        return _nome_usuario(obj.verificada_por)


class RegistroNaoConformidadeSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.SerializerMethodField()
    origem_label = serializers.CharField(source='get_origem_display', read_only=True)
    motivo_label = serializers.CharField(source='get_motivo_display', read_only=True)
    severidade_label = serializers.CharField(
        source='get_severidade_display', read_only=True,
    )
    disposicao_label = serializers.CharField(
        source='get_disposicao_display', read_only=True,
    )
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    produto_codigo = serializers.SerializerMethodField()
    produto_descricao = serializers.CharField(
        source='produto.descricao', read_only=True, default='',
    )
    cliente_nome = serializers.SerializerMethodField()
    cliente_cnpj_mascarado = serializers.SerializerMethodField()
    fornecedor_nome = serializers.SerializerMethodField()
    fornecedor_cnpj_mascarado = serializers.SerializerMethodField()
    pedido_venda_numero = serializers.SerializerMethodField()
    nfe_saida_numero = serializers.SerializerMethodField()
    nfe_entrada_numero = serializers.SerializerMethodField()
    expedicao_codigo = serializers.SerializerMethodField()
    certificado_numero = serializers.SerializerMethodField()
    corrida_numero = serializers.SerializerMethodField()
    atrasado = serializers.SerializerMethodField()
    acoes_total = serializers.SerializerMethodField()
    acoes_abertas = serializers.SerializerMethodField()
    rmas_total = serializers.SerializerMethodField()
    criado_por_nome = serializers.SerializerMethodField()
    acoes = AcaoCorretivaSerializer(many=True, read_only=True)
    eventos = EventoQualidadeSerializer(many=True, read_only=True)

    class Meta:
        model = RegistroNaoConformidade
        fields = [
            'id', 'numero', 'empresa', 'empresa_nome', 'origem', 'origem_label',
            'produto', 'produto_codigo', 'produto_descricao',
            'quantidade_afetada', 'cliente', 'cliente_nome',
            'cliente_cnpj_mascarado', 'fornecedor', 'fornecedor_nome',
            'fornecedor_cnpj_mascarado', 'pedido_venda', 'pedido_venda_numero',
            'item_pedido_venda', 'nfe_saida', 'nfe_saida_numero',
            'nfe_entrada', 'nfe_entrada_numero', 'expedicao',
            'expedicao_codigo', 'canhoto', 'certificado_qualidade',
            'certificado_numero', 'corrida', 'corrida_numero', 'titulo',
            'descricao', 'motivo', 'motivo_label', 'severidade',
            'severidade_label', 'disposicao', 'disposicao_label', 'status',
            'status_label', 'responsavel', 'prazo_resolucao', 'atrasado',
            'causa_raiz', 'concluida_em', 'cancelada_em',
            'motivo_cancelamento', 'acoes_total', 'acoes_abertas',
            'rmas_total', 'criado_por_nome', 'criado_em', 'atualizado_em',
            'acoes', 'eventos',
        ]
        read_only_fields = fields

    def get_empresa_nome(self, obj) -> str:
        return obj.empresa.razao_social if obj.empresa_id else ''

    def get_produto_codigo(self, obj) -> str:
        return obj.produto.codigo_completo or ''

    def get_cliente_nome(self, obj) -> str:
        return obj.cliente.razao_social if obj.cliente_id else ''

    def get_cliente_cnpj_mascarado(self, obj) -> str:
        return mascarar_cnpj(obj.cliente.cnpj) if obj.cliente_id else ''

    def get_fornecedor_nome(self, obj) -> str:
        return obj.fornecedor.razao_social if obj.fornecedor_id else ''

    def get_fornecedor_cnpj_mascarado(self, obj) -> str:
        return mascarar_cnpj(obj.fornecedor.cnpj) if obj.fornecedor_id else ''

    def get_pedido_venda_numero(self, obj) -> str:
        return obj.pedido_venda.numero if obj.pedido_venda_id else ''

    def get_nfe_saida_numero(self, obj) -> str:
        return obj.nfe_saida.numero if obj.nfe_saida_id else ''

    def get_nfe_entrada_numero(self, obj) -> str:
        return obj.nfe_entrada.numero if obj.nfe_entrada_id else ''

    def get_expedicao_codigo(self, obj) -> str:
        return obj.expedicao.codigo if obj.expedicao_id else ''

    def get_certificado_numero(self, obj) -> str:
        return obj.certificado_qualidade.numero if obj.certificado_qualidade_id else ''

    def get_corrida_numero(self, obj) -> str:
        return obj.corrida.numero if obj.corrida_id else ''

    def get_atrasado(self, obj) -> bool:
        from django.utils import timezone

        return bool(
            obj.prazo_resolucao and obj.prazo_resolucao < timezone.localdate()
            and obj.status not in ('CONCLUIDA', 'CANCELADA')
        )

    def get_acoes_total(self, obj) -> int:
        return obj.acoes.count()

    def get_acoes_abertas(self, obj) -> int:
        return obj.acoes.filter(status__in=('ABERTA', 'EM_ANDAMENTO')).count()

    def get_rmas_total(self, obj) -> int:
        return obj.rmas.count()

    def get_criado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.criado_por)


class ItemAutorizacaoDevolucaoSerializer(serializers.ModelSerializer):
    produto_codigo = serializers.SerializerMethodField()
    produto_descricao = serializers.CharField(
        source='produto.descricao', read_only=True, default='',
    )
    corrida_origem_numero = serializers.SerializerMethodField()
    corrida_quarentena_numero = serializers.SerializerMethodField()
    quantidade_pendente_recebimento = serializers.SerializerMethodField()
    valor_em_quarentena = serializers.SerializerMethodField()
    valor_autorizado = serializers.SerializerMethodField()
    inspecionado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = ItemAutorizacaoDevolucao
        fields = [
            'id', 'rma', 'produto', 'produto_codigo', 'produto_descricao',
            'corrida_origem', 'corrida_origem_numero',
            'quantidade_autorizada', 'quantidade_recebida',
            'quantidade_pendente_recebimento', 'quantidade_em_quarentena',
            'quantidade_estoque_bom', 'quantidade_retrabalho',
            'quantidade_descartada', 'quantidade_devolvida_fornecedor',
            'valor_unitario', 'valor_autorizado', 'valor_em_quarentena',
            'corrida_quarentena', 'corrida_quarentena_numero',
            'inspecionado_em', 'inspecionado_por_nome',
            'observacao_inspecao', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = fields

    def get_produto_codigo(self, obj) -> str:
        return obj.produto.codigo_completo or ''

    def get_corrida_origem_numero(self, obj) -> str:
        return obj.corrida_origem.numero if obj.corrida_origem_id else ''

    def get_corrida_quarentena_numero(self, obj) -> str:
        return obj.corrida_quarentena.numero if obj.corrida_quarentena_id else ''

    def get_quantidade_pendente_recebimento(self, obj) -> str:
        return f'{obj.quantidade_pendente_recebimento:.3f}'

    def get_valor_em_quarentena(self, obj) -> str:
        total = (
            (obj.quantidade_em_quarentena + obj.quantidade_retrabalho)
            * obj.valor_unitario
        ).quantize(Decimal('0.01'))
        return f'{total:.2f}'

    def get_valor_autorizado(self, obj) -> str:
        total = (obj.quantidade_autorizada * obj.valor_unitario).quantize(
            Decimal('0.01'),
        )
        return f'{total:.2f}'

    def get_inspecionado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.inspecionado_por)


class AutorizacaoDevolucaoSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.SerializerMethodField()
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    compensacao_label = serializers.CharField(
        source='get_compensacao_tipo_display', read_only=True,
    )
    ressarcimento_label = serializers.CharField(
        source='get_ressarcimento_status_display', read_only=True,
    )
    rnc_numero = serializers.SerializerMethodField()
    cliente_nome = serializers.SerializerMethodField()
    cliente_cnpj_mascarado = serializers.SerializerMethodField()
    fornecedor_nome = serializers.SerializerMethodField()
    fornecedor_cnpj_mascarado = serializers.SerializerMethodField()
    pedido_venda_numero = serializers.SerializerMethodField()
    nfe_saida_numero = serializers.SerializerMethodField()
    deposito_quarentena_nome = serializers.SerializerMethodField()
    localizacao_quarentena_codigo = serializers.SerializerMethodField()
    itens_total = serializers.SerializerMethodField()
    quantidade_autorizada_total = serializers.SerializerMethodField()
    quantidade_recebida_total = serializers.SerializerMethodField()
    quantidade_em_quarentena_total = serializers.SerializerMethodField()
    valor_em_quarentena_total = serializers.SerializerMethodField()
    criado_por_nome = serializers.SerializerMethodField()
    itens = ItemAutorizacaoDevolucaoSerializer(many=True, read_only=True)
    eventos = EventoQualidadeSerializer(many=True, read_only=True)

    class Meta:
        model = AutorizacaoDevolucao
        fields = [
            'id', 'numero', 'empresa', 'empresa_nome', 'rnc', 'rnc_numero',
            'tipo', 'tipo_label', 'cliente', 'cliente_nome',
            'cliente_cnpj_mascarado', 'fornecedor', 'fornecedor_nome',
            'fornecedor_cnpj_mascarado', 'pedido_venda',
            'pedido_venda_numero', 'nfe_saida', 'nfe_saida_numero',
            'nfe_entrada', 'expedicao', 'status', 'status_label',
            'validade_autorizacao', 'deposito_quarentena',
            'deposito_quarentena_nome', 'localizacao_quarentena',
            'localizacao_quarentena_codigo', 'compensacao_tipo',
            'compensacao_label', 'valor_credito', 'compensacao_observacao',
            'compensacao_registrada_em', 'ressarcimento_status',
            'ressarcimento_label', 'valor_ressarcimento', 'responsavel',
            'observacao', 'concluida_em', 'cancelada_em',
            'motivo_cancelamento', 'itens_total',
            'quantidade_autorizada_total', 'quantidade_recebida_total',
            'quantidade_em_quarentena_total', 'valor_em_quarentena_total',
            'criado_por_nome', 'criado_em', 'atualizado_em', 'itens',
            'eventos',
        ]
        read_only_fields = fields

    def get_empresa_nome(self, obj) -> str:
        return obj.empresa.razao_social if obj.empresa_id else ''

    def get_rnc_numero(self, obj) -> str:
        return obj.rnc.numero if obj.rnc_id else ''

    def get_cliente_nome(self, obj) -> str:
        return obj.cliente.razao_social if obj.cliente_id else ''

    def get_cliente_cnpj_mascarado(self, obj) -> str:
        return mascarar_cnpj(obj.cliente.cnpj) if obj.cliente_id else ''

    def get_fornecedor_nome(self, obj) -> str:
        return obj.fornecedor.razao_social if obj.fornecedor_id else ''

    def get_fornecedor_cnpj_mascarado(self, obj) -> str:
        return mascarar_cnpj(obj.fornecedor.cnpj) if obj.fornecedor_id else ''

    def get_pedido_venda_numero(self, obj) -> str:
        return obj.pedido_venda.numero if obj.pedido_venda_id else ''

    def get_nfe_saida_numero(self, obj) -> str:
        return obj.nfe_saida.numero if obj.nfe_saida_id else ''

    def get_deposito_quarentena_nome(self, obj) -> str:
        if not obj.deposito_quarentena_id:
            return ''
        deposito = obj.deposito_quarentena
        return f'{deposito.codigo} — {deposito.nome}'

    def get_localizacao_quarentena_codigo(self, obj) -> str:
        return (
            obj.localizacao_quarentena.codigo
            if obj.localizacao_quarentena_id else ''
        )

    def get_itens_total(self, obj) -> int:
        return obj.itens.count()

    def _soma(self, obj, campo) -> Decimal:
        return sum(
            (getattr(item, campo) for item in obj.itens.all()), Decimal('0'),
        )

    def get_quantidade_autorizada_total(self, obj) -> str:
        return f'{self._soma(obj, "quantidade_autorizada"):.3f}'

    def get_quantidade_recebida_total(self, obj) -> str:
        return f'{self._soma(obj, "quantidade_recebida"):.3f}'

    def get_quantidade_em_quarentena_total(self, obj) -> str:
        total = self._soma(obj, 'quantidade_em_quarentena') + self._soma(
            obj, 'quantidade_retrabalho',
        )
        return f'{total:.3f}'

    def get_valor_em_quarentena_total(self, obj) -> str:
        total = sum(
            (
                (item.quantidade_em_quarentena + item.quantidade_retrabalho)
                * item.valor_unitario
                for item in obj.itens.all()
            ),
            Decimal('0'),
        ).quantize(Decimal('0.01'))
        return f'{total:.2f}'

    def get_criado_por_nome(self, obj) -> str:
        return _nome_usuario(obj.criado_por)
