"""Serializers de Contas a Receber de Comissões, Baixas e Ponte ERP (Etapa 6)."""

from __future__ import annotations

from rest_framework import serializers

from apps.financeiro.constants import FormaPagamentoCodigo, label_forma_pagamento
from apps.representacao.models import BaixaComissaoRepresentacao, ContaReceberComissao


class BaixaComissaoRepresentacaoSerializer(serializers.ModelSerializer):
    forma_pagamento_label = serializers.SerializerMethodField()
    conta_financeira_nome = serializers.CharField(
        source='conta_financeira.nome', read_only=True, default=''
    )
    registrada_por_nome = serializers.SerializerMethodField()
    estornada_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = BaixaComissaoRepresentacao
        fields = [
            'id',
            'conta_receber',
            'data_recebimento',
            'valor_recebido',
            'juros',
            'multa',
            'desconto',
            'tarifa',
            'forma_pagamento_codigo',
            'forma_pagamento_label',
            'conta_financeira',
            'conta_financeira_nome',
            'referencia_bancaria',
            'chave_idempotencia',
            'baixa_financeira_erp',
            'estornada',
            'motivo_estorno',
            'estornada_em',
            'estornada_por',
            'estornada_por_nome',
            'observacoes',
            'registrada_por',
            'registrada_por_nome',
            'criado_em',
        ]
        read_only_fields = fields

    def get_forma_pagamento_label(self, obj) -> str:
        return label_forma_pagamento(obj.forma_pagamento_codigo)

    def get_registrada_por_nome(self, obj) -> str:
        user = obj.registrada_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''

    def get_estornada_por_nome(self, obj) -> str:
        user = obj.estornada_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class ContaReceberComissaoListSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(source='representada.razao_social', read_only=True)
    fechamento_numero = serializers.CharField(source='fechamento.numero', read_only=True)
    nfse_numero = serializers.CharField(source='nfse.numero_nfse', read_only=True, default='')
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    sincronizada_erp = serializers.BooleanField(read_only=True)
    titulo_financeiro_erp_numero = serializers.CharField(
        source='titulo_financeiro_erp.numero', read_only=True, default=''
    )
    titulo_financeiro_erp_status = serializers.CharField(
        source='titulo_financeiro_erp.status', read_only=True, default=''
    )
    pagador_cliente_erp_nome = serializers.CharField(
        source='pagador_cliente_erp.razao_social', read_only=True, default=''
    )

    class Meta:
        model = ContaReceberComissao
        fields = [
            'id',
            'numero',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'fechamento',
            'fechamento_numero',
            'nfse',
            'nfse_numero',
            'numero_parcela',
            'pagador_modo',
            'pagador_razao_social',
            'pagador_cnpj',
            'pagador_cliente_erp',
            'pagador_cliente_erp_nome',
            'competencia',
            'data_emissao',
            'data_vencimento',
            'regra_vencimento_aplicada',
            'valor_bruto',
            'valor_retencoes',
            'valor_liquido',
            'valor_recebido',
            'valor_aberto',
            'status',
            'status_label',
            'sincronizada_erp',
            'titulo_financeiro_erp',
            'titulo_financeiro_erp_numero',
            'titulo_financeiro_erp_status',
            'sincronizado_financeiro_em',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = fields


class ContaReceberComissaoDetailSerializer(ContaReceberComissaoListSerializer):
    baixas = BaixaComissaoRepresentacaoSerializer(many=True, read_only=True)

    class Meta(ContaReceberComissaoListSerializer.Meta):
        fields = ContaReceberComissaoListSerializer.Meta.fields + [
            'memoria_financeira_json',
            'motivo_cancelamento',
            'cancelada_em',
            'observacoes',
            'baixas',
        ]


class GerarContaReceberComissaoInputSerializer(serializers.Serializer):
    fechamento = serializers.IntegerField(required=True)
    nfse = serializers.IntegerField(required=False, allow_null=True)
    numero_parcela = serializers.IntegerField(required=False, default=1, min_value=1)
    data_emissao = serializers.DateField(required=False, allow_null=True)
    data_vencimento = serializers.DateField(required=False, allow_null=True)
    sincronizar_financeiro_erp = serializers.BooleanField(required=False, default=False)
    cliente_erp = serializers.IntegerField(required=False, allow_null=True)
    conta_financeira_prevista = serializers.IntegerField(required=False, allow_null=True)
    categoria = serializers.IntegerField(required=False, allow_null=True)
    centro_custo = serializers.IntegerField(required=False, allow_null=True)
    forma_pagamento_prevista_codigo = serializers.ChoiceField(
        choices=FormaPagamentoCodigo.CHOICES,
        required=False,
        allow_blank=True,
        default='',
    )
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')


class SincronizarFinanceiroErpInputSerializer(serializers.Serializer):
    cliente_erp = serializers.IntegerField(required=False, allow_null=True)
    conta_financeira_prevista = serializers.IntegerField(required=False, allow_null=True)
    categoria = serializers.IntegerField(required=False, allow_null=True)
    centro_custo = serializers.IntegerField(required=False, allow_null=True)
    forma_pagamento_prevista_codigo = serializers.ChoiceField(
        choices=FormaPagamentoCodigo.CHOICES,
        required=False,
        allow_blank=True,
        default='',
    )


class RegistrarBaixaComissaoInputSerializer(serializers.Serializer):
    data_recebimento = serializers.DateField(required=True)
    valor_recebido = serializers.DecimalField(max_digits=14, decimal_places=2, required=True)
    forma_pagamento_codigo = serializers.ChoiceField(
        choices=FormaPagamentoCodigo.CHOICES,
        required=False,
        default=FormaPagamentoCodigo.TRANSFERENCIA_BANCARIA,
    )
    conta_financeira = serializers.IntegerField(required=False, allow_null=True)
    juros = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, default='0')
    multa = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, default='0')
    desconto = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, default='0')
    tarifa = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, default='0')
    referencia_bancaria = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    chave_idempotencia = serializers.CharField(max_length=160, required=False, allow_blank=True, default='')
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')


class EstornarBaixaComissaoInputSerializer(serializers.Serializer):
    baixa_id = serializers.IntegerField(required=True)
    motivo = serializers.CharField(required=True, allow_blank=False)


class CancelarContaReceberComissaoInputSerializer(serializers.Serializer):
    motivo = serializers.CharField(required=True, allow_blank=False)
