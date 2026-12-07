"""Serializers de Lançamentos de Comissão e Fechamentos Periódicos (Etapa 4)."""

from __future__ import annotations

from rest_framework import serializers

from apps.representacao.models import (
    FechamentoComissao,
    FechamentoComissaoEvento,
    FechamentoComissaoItem,
    LancamentoComissao,
)


class LancamentoComissaoSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(source='representada.razao_social', read_only=True)
    tipo_lancamento_label = serializers.CharField(source='get_tipo_lancamento_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    documento_numero = serializers.CharField(source='documento.numero', read_only=True, default='')
    documento_chave = serializers.CharField(source='documento.chave_acesso', read_only=True, default='')
    cliente_comprador_nome = serializers.SerializerMethodField()
    pedido_numero = serializers.CharField(source='pedido.numero', read_only=True, default='')
    contrato_numero = serializers.SerializerMethodField()
    contrato_versao_numero = serializers.IntegerField(
        source='contrato_versao.versao', read_only=True, default=None
    )
    fechamento_ativo_id = serializers.SerializerMethodField()
    fechamento_ativo_numero = serializers.SerializerMethodField()

    class Meta:
        model = LancamentoComissao
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'contrato_versao',
            'contrato_numero',
            'contrato_versao_numero',
            'pedido',
            'pedido_numero',
            'documento',
            'documento_numero',
            'documento_chave',
            'cliente_comprador_nome',
            'vinculo_faturamento',
            'evento_fiscal',
            'evento_comercial',
            'evento_financeiro',
            'tipo_lancamento',
            'tipo_lancamento_label',
            'competencia_referencia',
            'valor_base_calculo',
            'aliquota_aplicada',
            'valor_comissao',
            'sinal',
            'chave_idempotencia',
            'memoria_calculo_json',
            'status',
            'status_label',
            'observacoes',
            'fechamento_ativo_id',
            'fechamento_ativo_numero',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = fields

    def get_cliente_comprador_nome(self, obj) -> str:
        if obj.documento_id and obj.documento.cliente_id:
            return obj.documento.cliente.razao_social
        if obj.pedido_id and obj.pedido.cliente_id:
            return obj.pedido.cliente.razao_social
        return ''

    def get_contrato_numero(self, obj) -> str:
        if obj.contrato_versao_id:
            return obj.contrato_versao.contrato.numero
        return ''

    def get_fechamento_ativo_id(self, obj) -> int | None:
        item = obj.itens_fechamento.filter(ativo=True).only('fechamento_id').first()
        return item.fechamento_id if item else None

    def get_fechamento_ativo_numero(self, obj) -> str:
        item = (
            obj.itens_fechamento.filter(ativo=True)
            .select_related('fechamento')
            .only('fechamento__numero')
            .first()
        )
        return item.fechamento.numero if item else ''


class ApurarPeriodoSerializer(serializers.Serializer):
    empresa = serializers.IntegerField(required=False, allow_null=True)
    representada = serializers.IntegerField(required=True)
    competencia_inicio = serializers.DateField(required=True)
    competencia_fim = serializers.DateField(required=True)
    dry_run = serializers.BooleanField(required=False, default=False)


class AprovarRevisaoLancamentoSerializer(serializers.Serializer):
    observacao = serializers.CharField(required=False, allow_blank=True, default='')


class FechamentoComissaoItemSerializer(serializers.ModelSerializer):
    tipo_lancamento = serializers.CharField(source='lancamento.tipo_lancamento', read_only=True)
    tipo_lancamento_label = serializers.CharField(
        source='lancamento.get_tipo_lancamento_display', read_only=True
    )
    competencia_referencia = serializers.DateField(
        source='lancamento.competencia_referencia', read_only=True
    )
    documento_id = serializers.IntegerField(source='lancamento.documento_id', read_only=True)
    documento_numero = serializers.CharField(
        source='lancamento.documento.numero', read_only=True, default=''
    )
    documento_chave = serializers.CharField(
        source='lancamento.documento.chave_acesso', read_only=True, default=''
    )
    cliente_comprador_nome = serializers.SerializerMethodField()
    pedido_id = serializers.IntegerField(source='lancamento.pedido_id', read_only=True)
    pedido_numero = serializers.CharField(
        source='lancamento.pedido.numero', read_only=True, default=''
    )
    chave_idempotencia = serializers.CharField(
        source='lancamento.chave_idempotencia', read_only=True
    )
    sinal = serializers.IntegerField(source='lancamento.sinal', read_only=True)

    class Meta:
        model = FechamentoComissaoItem
        fields = [
            'id',
            'fechamento',
            'lancamento',
            'ativo',
            'tipo_lancamento',
            'tipo_lancamento_label',
            'competencia_referencia',
            'documento_id',
            'documento_numero',
            'documento_chave',
            'cliente_comprador_nome',
            'pedido_id',
            'pedido_numero',
            'sinal',
            'valor_base_snapshot',
            'aliquota_snapshot',
            'valor_comissao_snapshot',
            'memoria_snapshot_json',
            'chave_idempotencia',
            'incluido_em',
        ]
        read_only_fields = fields

    def get_cliente_comprador_nome(self, obj) -> str:
        lanc = obj.lancamento
        if lanc.documento_id and lanc.documento.cliente_id:
            return lanc.documento.cliente.razao_social
        if lanc.pedido_id and lanc.pedido.cliente_id:
            return lanc.pedido.cliente.razao_social
        return ''


class FechamentoComissaoEventoSerializer(serializers.ModelSerializer):
    tipo_evento_label = serializers.CharField(source='get_tipo_evento_display', read_only=True)
    ator_nome = serializers.SerializerMethodField()

    class Meta:
        model = FechamentoComissaoEvento
        fields = [
            'id',
            'fechamento',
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

    def get_ator_nome(self, obj) -> str:
        user = obj.ator
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class FechamentoComissaoListSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(source='representada.razao_social', read_only=True)
    representada_cnpj = serializers.CharField(source='representada.cnpj', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    esta_congelado = serializers.BooleanField(read_only=True)
    quantidade_itens = serializers.SerializerMethodField()

    class Meta:
        model = FechamentoComissao
        fields = [
            'id',
            'numero',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'representada_cnpj',
            'contrato_versao',
            'competencia_inicio',
            'competencia_fim',
            'data_corte',
            'data_vencimento_prevista',
            'total_base_calculo',
            'total_creditos',
            'total_estornos_fiscais',
            'total_ajustes_comerciais',
            'valor_liquido_comissao',
            'status',
            'status_label',
            'versao_fechamento',
            'esta_congelado',
            'quantidade_itens',
            'tomador_nfse_snapshot_json',
            'fechado_em',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = fields

    def get_quantidade_itens(self, obj) -> int:
        return obj.itens.filter(ativo=True).count()


class FechamentoComissaoDetailSerializer(FechamentoComissaoListSerializer):
    itens = serializers.SerializerMethodField()
    eventos = FechamentoComissaoEventoSerializer(many=True, read_only=True)
    aprovado_por_nome = serializers.SerializerMethodField()
    fechado_por_nome = serializers.SerializerMethodField()
    reaberto_por_nome = serializers.SerializerMethodField()

    class Meta(FechamentoComissaoListSerializer.Meta):
        fields = FechamentoComissaoListSerializer.Meta.fields + [
            'snapshot_fechamento_json',
            'motivo_contestacao',
            'motivo_reabertura',
            'observacoes',
            'aprovado_em',
            'aprovado_por',
            'aprovado_por_nome',
            'enviado_em',
            'fechado_por',
            'fechado_por_nome',
            'reaberto_em',
            'reaberto_por',
            'reaberto_por_nome',
            'itens',
            'eventos',
        ]

    def get_itens(self, obj):
        qs = obj.itens.filter(ativo=True).select_related(
            'lancamento',
            'lancamento__documento',
            'lancamento__documento__cliente',
            'lancamento__pedido',
            'lancamento__pedido__cliente',
        )
        return FechamentoComissaoItemSerializer(qs, many=True).data

    def _nome(self, user) -> str:
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''

    def get_aprovado_por_nome(self, obj) -> str:
        return self._nome(obj.aprovado_por)

    def get_fechado_por_nome(self, obj) -> str:
        return self._nome(obj.fechado_por)

    def get_reaberto_por_nome(self, obj) -> str:
        return self._nome(obj.reaberto_por)


class PreviaFechamentoInputSerializer(serializers.Serializer):
    empresa = serializers.IntegerField(required=False, allow_null=True)
    representada = serializers.IntegerField(required=True)
    competencia_inicio = serializers.DateField(required=True)
    competencia_fim = serializers.DateField(required=True)
    incluir_anteriores_em_aberto = serializers.BooleanField(required=False, default=True)


class CriarFechamentoInputSerializer(PreviaFechamentoInputSerializer):
    data_corte = serializers.DateField(required=False, allow_null=True)
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')
    apurar_automaticamente = serializers.BooleanField(required=False, default=True)


class TransicaoObservacaoSerializer(serializers.Serializer):
    observacao = serializers.CharField(required=False, allow_blank=True, default='')


class TransicaoMotivoObrigatorioSerializer(serializers.Serializer):
    motivo = serializers.CharField(required=True, allow_blank=False)
