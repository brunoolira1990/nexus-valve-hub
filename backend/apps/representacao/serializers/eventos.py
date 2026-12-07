"""Serializers separados dos 3 domínios de eventos (Fiscal, Comercial e Financeiro)."""

from __future__ import annotations

from rest_framework import serializers

from apps.representacao.models import (
    EventoComercialRepresentacao,
    EventoFinanceiroOperacaoRepresentacao,
    EventoFiscalDocumentoTerceiro,
)


class EventoFiscalDocumentoTerceiroSerializer(serializers.ModelSerializer):
    documento_numero = serializers.CharField(source='documento.numero', read_only=True)
    documento_chave = serializers.CharField(source='documento.chave_acesso', read_only=True)
    documento_correlato_numero = serializers.CharField(
        source='documento_correlato.numero', read_only=True, default=''
    )
    documento_correlato_chave = serializers.CharField(
        source='documento_correlato.chave_acesso', read_only=True, default=''
    )
    representada_nome = serializers.CharField(
        source='documento.representada.razao_social', read_only=True, default=''
    )
    registrado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = EventoFiscalDocumentoTerceiro
        fields = [
            'id',
            'documento',
            'documento_numero',
            'documento_chave',
            'documento_correlato',
            'documento_correlato_numero',
            'documento_correlato_chave',
            'representada_nome',
            'arquivo_xml',
            'tipo_evento_fiscal',
            'codigo_tp_evento',
            'protocolo_evento',
            'id_evento',
            'sequencial_evento',
            'data_evento',
            'descricao_oficial',
            'justificativa_sefaz',
            'valor_impacto_fiscal',
            'processado_comissao',
            'registrado_por',
            'registrado_por_nome',
            'criado_em',
        ]
        read_only_fields = fields

    def get_registrado_por_nome(self, obj) -> str:
        user = obj.registrado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class VincularDevolucaoFiscalSerializer(serializers.Serializer):
    documento_original = serializers.IntegerField(required=True)
    documento_correlato = serializers.IntegerField(required=True)


class EventoComercialRepresentacaoSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(
        source='representada.razao_social', read_only=True, default=''
    )
    pedido_numero = serializers.CharField(source='pedido.numero', read_only=True, default='')
    documento_numero = serializers.CharField(source='documento.numero', read_only=True, default='')
    registrado_por_nome = serializers.SerializerMethodField()
    aprovado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = EventoComercialRepresentacao
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'pedido',
            'pedido_numero',
            'documento',
            'documento_numero',
            'vinculo_faturamento',
            'tipo_evento_comercial',
            'categoria_motivo',
            'justificativa',
            'valor_base_impacto',
            'valor_comissao_impacto',
            'dados_antes_json',
            'dados_depois_json',
            'status',
            'motivo_decisao',
            'registrado_por',
            'registrado_por_nome',
            'aprovado_por',
            'aprovado_por_nome',
            'aprovado_em',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = fields

    def get_registrado_por_nome(self, obj) -> str:
        user = obj.registrado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''

    def get_aprovado_por_nome(self, obj) -> str:
        user = obj.aprovado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class EventoComercialCreateSerializer(serializers.Serializer):
    empresa = serializers.IntegerField(required=False, allow_null=True)
    representada = serializers.IntegerField(required=False, allow_null=True)
    pedido = serializers.IntegerField(required=False, allow_null=True)
    documento = serializers.IntegerField(required=False, allow_null=True)
    vinculo_faturamento = serializers.IntegerField(required=False, allow_null=True)
    tipo_evento_comercial = serializers.ChoiceField(
        choices=EventoComercialRepresentacao.TipoEventoComercial.choices
    )
    categoria_motivo = serializers.CharField(max_length=80, required=False, allow_blank=True, default='')
    justificativa = serializers.CharField(required=True, allow_blank=False)
    valor_base_impacto = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default='0'
    )
    valor_comissao_impacto = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default='0'
    )
    exige_aprovacao = serializers.BooleanField(required=False, allow_null=True, default=None)


class DecisaoEventoComercialSerializer(serializers.Serializer):
    motivo_decisao = serializers.CharField(required=False, allow_blank=True, default='')


class EventoFinanceiroOperacaoRepresentacaoSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(
        source='representada.razao_social', read_only=True, default=''
    )
    documento_numero = serializers.CharField(source='documento.numero', read_only=True)
    documento_chave = serializers.CharField(source='documento.chave_acesso', read_only=True)
    registrado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = EventoFinanceiroOperacaoRepresentacao
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'documento',
            'documento_numero',
            'documento_chave',
            'numero_parcela_duplicata',
            'vencimento_duplicata',
            'tipo_evento_financeiro',
            'data_evento_financeiro',
            'valor_parcela_original',
            'valor_liquidado',
            'referencia_comprovante',
            'observacoes',
            'processado_comissao',
            'chave_idempotencia',
            'estornado',
            'motivo_estorno',
            'evento_origem',
            'registrado_por',
            'registrado_por_nome',
            'criado_em',
        ]
        read_only_fields = fields

    def get_registrado_por_nome(self, obj) -> str:
        user = obj.registrado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class RegistrarLiquidacaoParcelaSerializer(serializers.Serializer):
    documento = serializers.IntegerField(required=True)
    numero_parcela_duplicata = serializers.CharField(max_length=40, required=False, default='001')
    data_evento_financeiro = serializers.DateField(required=True)
    valor_liquidado = serializers.DecimalField(max_digits=14, decimal_places=2, required=True)
    valor_parcela_original = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    vencimento_duplicata = serializers.DateField(required=False, allow_null=True)
    referencia_comprovante = serializers.CharField(max_length=160, required=False, allow_blank=True, default='')
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')
    chave_idempotencia = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')


class RegistrarInadimplenciaParcelaSerializer(serializers.Serializer):
    documento = serializers.IntegerField(required=True)
    numero_parcela_duplicata = serializers.CharField(max_length=40, required=False, default='001')
    data_evento_financeiro = serializers.DateField(required=True)
    valor_parcela_original = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    vencimento_duplicata = serializers.DateField(required=False, allow_null=True)
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')
    chave_idempotencia = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')


class EstornarEventoFinanceiroSerializer(serializers.Serializer):
    motivo_estorno = serializers.CharField(required=True, allow_blank=False)
    data_estorno = serializers.DateField(required=False, allow_null=True)
