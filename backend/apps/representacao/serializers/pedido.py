"""Serializers de Pedidos de Representação Comercial, Itens e Timeline."""

from __future__ import annotations

from rest_framework import serializers

from apps.cadastros.models import Empresa
from apps.representacao.models import (
    ItemPedidoRepresentacao,
    PedidoRepresentacao,
    PedidoRepresentacaoHistorico,
)
from apps.representacao.services.contrato_service import resolver_tomador_nfse_versao


class ItemPedidoRepresentacaoSerializer(serializers.ModelSerializer):
    produto_codigo = serializers.CharField(source='produto.codigo', read_only=True, default='')
    produto_nome = serializers.CharField(source='produto.descricao', read_only=True, default='')

    class Meta:
        model = ItemPedidoRepresentacao
        fields = [
            'id',
            'ordem',
            'produto',
            'produto_codigo',
            'produto_nome',
            'codigo_item_representada',
            'descricao',
            'ncm',
            'unidade',
            'quantidade',
            'quantidade_faturada',
            'quantidade_devolvida',
            'valor_unitario',
            'desconto_percentual',
            'valor_total',
            'aliquota_comissao_override',
            'justificativa_override_comissao',
            'observacoes',
        ]
        read_only_fields = [
            'id',
            'produto_codigo',
            'produto_nome',
            'quantidade_faturada',
            'quantidade_devolvida',
            'valor_total',
        ]

    def validate(self, attrs):
        qtd = attrs.get('quantidade')
        if qtd is None or qtd <= 0:
            raise serializers.ValidationError({'quantidade': 'A quantidade deve ser maior que zero.'})
        unit = attrs.get('valor_unitario')
        if unit is None or unit < 0:
            raise serializers.ValidationError({'valor_unitario': 'O valor unitário não pode ser negativo.'})
        desc = attrs.get('desconto_percentual')
        if desc is not None and (desc < 0 or desc > 100):
            raise serializers.ValidationError({'desconto_percentual': 'O desconto deve estar entre 0 e 100%.'})
        ov = attrs.get('aliquota_comissao_override')
        just = (attrs.get('justificativa_override_comissao') or '').strip()
        if ov is not None:
            if ov < 0 or ov > 100:
                raise serializers.ValidationError(
                    {'aliquota_comissao_override': 'A alíquota de override deve estar entre 0 e 100%.'}
                )
            if not just:
                raise serializers.ValidationError(
                    {
                        'justificativa_override_comissao': (
                            'Justificativa obrigatória ao definir override de alíquota de comissão.'
                        )
                    }
                )
        return attrs


class PedidoRepresentacaoHistoricoSerializer(serializers.ModelSerializer):
    tipo_evento_label = serializers.CharField(source='get_tipo_evento_display', read_only=True)
    ator_nome = serializers.SerializerMethodField()

    class Meta:
        model = PedidoRepresentacaoHistorico
        fields = [
            'id',
            'tipo_evento',
            'tipo_evento_label',
            'status_anterior',
            'status_novo',
            'descricao',
            'motivo',
            'dados_json',
            'ator',
            'ator_nome',
            'criado_em',
        ]
        read_only_fields = fields

    def get_ator_nome(self, obj: PedidoRepresentacaoHistorico) -> str:
        if not obj.ator_id or not obj.ator:
            return 'Sistema'
        full = obj.ator.get_full_name().strip()
        return full or obj.ator.username


class PedidoRepresentacaoListSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(source='representada.razao_social', read_only=True)
    representada_cnpj = serializers.CharField(source='representada.cnpj', read_only=True)
    cliente_nome = serializers.CharField(source='cliente.razao_social', read_only=True)
    cliente_cnpj = serializers.CharField(source='cliente.cnpj', read_only=True)
    vendedor_nome = serializers.CharField(source='vendedor.nome', read_only=True, default='')
    contrato_numero = serializers.CharField(
        source='contrato_versao.contrato.numero',
        read_only=True,
        default='',
    )
    contrato_versao_numero = serializers.IntegerField(
        source='contrato_versao.versao',
        read_only=True,
        default=None,
    )
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    pode_editar = serializers.BooleanField(read_only=True)
    total_itens = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = PedidoRepresentacao
        fields = [
            'id',
            'numero',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'representada_cnpj',
            'contrato_versao',
            'contrato_numero',
            'contrato_versao_numero',
            'cliente',
            'cliente_nome',
            'cliente_cnpj',
            'vendedor',
            'vendedor_nome',
            'colaborador_responsavel',
            'numero_pedido_cliente',
            'numero_pedido_representada',
            'data_emissao',
            'previsao_faturamento',
            'condicao_pagamento_texto',
            'valor_total_estimado',
            'valor_faturado_acumulado',
            'valor_cancelado_devolvido',
            'status',
            'status_label',
            'pode_editar',
            'total_itens',
            'motivo_cancelamento',
            'enviado_em',
            'confirmado_em',
            'cancelado_em',
            'encerrado_em',
            'observacoes',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = [
            'id',
            'valor_total_estimado',
            'valor_faturado_acumulado',
            'valor_cancelado_devolvido',
            'status',
            'status_label',
            'pode_editar',
            'total_itens',
            'motivo_cancelamento',
            'enviado_em',
            'confirmado_em',
            'cancelado_em',
            'encerrado_em',
            'criado_em',
            'atualizado_em',
        ]


class PedidoRepresentacaoDetailSerializer(PedidoRepresentacaoListSerializer):
    itens = ItemPedidoRepresentacaoSerializer(many=True, read_only=True)
    tomador_nfse_contrato = serializers.SerializerMethodField()

    class Meta(PedidoRepresentacaoListSerializer.Meta):
        fields = PedidoRepresentacaoListSerializer.Meta.fields + [
            'itens',
            'tomador_nfse_contrato',
        ]

    def get_tomador_nfse_contrato(self, obj: PedidoRepresentacao) -> dict | None:
        if not obj.contrato_versao_id or not obj.contrato_versao:
            return None
        return resolver_tomador_nfse_versao(obj.contrato_versao)


class PedidoRepresentacaoWriteSerializer(serializers.ModelSerializer):
    numero = serializers.CharField(max_length=40, required=False, allow_blank=True)
    data_emissao = serializers.DateField(required=False)
    # Multiempresa: sem empresa no payload, a view usa a empresa ativa do
    # contexto (X-Empresa-Id / ?empresa=); sem contexto, o service valida.
    empresa = serializers.PrimaryKeyRelatedField(
        queryset=Empresa.objects.all(),
        required=False,
        allow_null=True,
    )
    itens = ItemPedidoRepresentacaoSerializer(many=True, required=False)

    class Meta:
        model = PedidoRepresentacao
        fields = [
            'numero',
            'empresa',
            'representada',
            'contrato_versao',
            'cliente',
            'vendedor',
            'colaborador_responsavel',
            'numero_pedido_cliente',
            'numero_pedido_representada',
            'data_emissao',
            'previsao_faturamento',
            'condicao_pagamento_texto',
            'observacoes',
            'itens',
        ]
        # numero e gerado pelo service (sequencia por empresa); o
        # UniqueTogetherValidator automatico o tornaria obrigatorio.
        validators = []


class EnviarPedidoSerializer(serializers.Serializer):
    observacao = serializers.CharField(required=False, allow_blank=True, default='')


class ConfirmarPedidoSerializer(serializers.Serializer):
    numero_pedido_representada = serializers.CharField(max_length=80, required=False, allow_blank=True, default='')
    observacao = serializers.CharField(required=False, allow_blank=True, default='')


class CancelarPedidoSerializer(serializers.Serializer):
    motivo = serializers.CharField(min_length=3)


class EncerrarPedidoSerializer(serializers.Serializer):
    motivo = serializers.CharField(required=False, allow_blank=True, default='')
