"""Serializers do Contabil + SPED (Onda 2, Modulo 11)."""

from rest_framework import serializers

from .models import (
    LancamentoContabil,
    MapeamentoContabil,
    ObrigacaoSped,
    PartidaContabil,
    PeriodoContabil,
)


def mascarar_cnpj(valor: str) -> str:
    digitos = ''.join(c for c in str(valor or '') if c.isdigit())
    if len(digitos) != 14:
        return valor or ''
    return f'{digitos[:2]}.***.***/{digitos[8:12]}-{digitos[12:]}'


class PartidaContabilSerializer(serializers.ModelSerializer):
    conta_codigo = serializers.CharField(source='conta.codigo', read_only=True)
    conta_nome = serializers.CharField(source='conta.nome', read_only=True)

    class Meta:
        model = PartidaContabil
        fields = [
            'id', 'conta', 'conta_codigo', 'conta_nome', 'tipo', 'valor',
            'historico', 'centro_custo',
        ]


class LancamentoContabilSerializer(serializers.ModelSerializer):
    origem_label = serializers.CharField(source='get_origem_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    valor_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    partidas = PartidaContabilSerializer(many=True, read_only=True)

    class Meta:
        model = LancamentoContabil
        fields = [
            'id', 'numero', 'empresa', 'data', 'historico', 'origem',
            'origem_label', 'referencia', 'status', 'status_label',
            'valor_total', 'partidas', 'estorno_de', 'motivo_estorno',
            'criado_em', 'postado_em',
        ]
        read_only_fields = fields


class MapeamentoContabilSerializer(serializers.ModelSerializer):
    evento_label = serializers.CharField(source='get_evento_display', read_only=True)
    conta_debito_codigo = serializers.CharField(
        source='conta_debito.codigo', read_only=True,
    )
    conta_debito_nome = serializers.CharField(
        source='conta_debito.nome', read_only=True,
    )
    conta_credito_codigo = serializers.CharField(
        source='conta_credito.codigo', read_only=True,
    )
    conta_credito_nome = serializers.CharField(
        source='conta_credito.nome', read_only=True,
    )

    class Meta:
        model = MapeamentoContabil
        fields = [
            'id', 'empresa', 'evento', 'evento_label', 'conta_debito',
            'conta_debito_codigo', 'conta_debito_nome', 'conta_credito',
            'conta_credito_codigo', 'conta_credito_nome', 'ativo',
        ]
        read_only_fields = ['id', 'empresa']


class ObrigacaoSpedSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    empresa_cnpj = serializers.SerializerMethodField()
    competencia = serializers.CharField(read_only=True)
    validacao = serializers.JSONField(source='validacao_json', read_only=True)

    class Meta:
        model = ObrigacaoSped
        fields = [
            'id', 'empresa', 'empresa_nome', 'empresa_cnpj', 'tipo',
            'tipo_label', 'ano', 'mes', 'competencia', 'status',
            'status_label', 'prazo', 'arquivo_nome', 'hash_arquivo',
            'linhas', 'gerado_em', 'validacao', 'observacao',
        ]
        read_only_fields = [
            'id', 'empresa', 'status', 'prazo', 'arquivo_nome',
            'hash_arquivo', 'linhas', 'gerado_em',
        ]

    def get_empresa_cnpj(self, obj):
        return mascarar_cnpj(obj.empresa.cnpj if obj.empresa_id else '')


class PeriodoContabilSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = PeriodoContabil
        fields = ['id', 'empresa', 'ano', 'mes', 'status', 'status_label', 'fechado_em']
        read_only_fields = fields
