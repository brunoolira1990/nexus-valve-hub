"""Serializers DRF da Etapa 1 da Reforma Tributária 2027+ (vigências, catálogos, alíquotas e regras)."""

from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    RegraReformaTributaria,
)


def _validar_model_clean(serializer: serializers.ModelSerializer, attrs: dict) -> dict:
    model_cls = serializer.Meta.model
    inst = serializer.instance
    dados = {}
    if inst is not None:
        for field in model_cls._meta.concrete_fields:
            dados[field.name] = getattr(inst, field.name)
    dados.update(attrs)
    candidato = model_cls(**dados)
    if inst is not None:
        candidato.pk = inst.pk
    try:
        candidato.clean()
    except DjangoValidationError as exc:
        if hasattr(exc, 'message_dict'):
            raise serializers.ValidationError(exc.message_dict) from exc
        raise serializers.ValidationError({'detail': exc.messages}) from exc

    # Propaga normalizações feitas por clean() (ex.: UF maiúscula, NCM/IBGE só dígitos, esfera derivada)
    for campo in (
        'uf',
        'uf_origem',
        'uf_destino',
        'codigo',
        'ncm',
        'codigo_municipio_ibge',
        'codigo_municipio_destino_ibge',
        'esfera',
        'produto',
    ):
        if hasattr(candidato, campo) and (campo in attrs or campo == 'esfera'):
            attrs[campo] = getattr(candidato, campo)
    return attrs


class AliquotaIcmsUFSerializer(serializers.ModelSerializer):
    atualizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = AliquotaIcmsUF
        fields = (
            'id',
            'uf',
            'alias',
            'aliquota_interna',
            'aliquota_interestadual',
            'aliquota_fcp',
            'usa_base_dupla',
            'vigencia_inicio',
            'vigencia_fim',
            'ativo',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )
        read_only_fields = ('atualizado_em', 'atualizado_por', 'atualizado_por_nome')

    def get_atualizado_por_nome(self, obj: AliquotaIcmsUF) -> str:
        return getattr(obj.atualizado_por, 'username', '') if obj.atualizado_por_id else ''

    def validate(self, attrs):
        return _validar_model_clean(self, attrs)


class CatalogoCstIbsCbsSerializer(serializers.ModelSerializer):
    atualizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = CatalogoCstIbsCbs
        fields = (
            'id',
            'codigo',
            'descricao',
            'tributado_integralmente',
            'permite_reducao_aliquota',
            'permite_diferimento',
            'permite_credito_presumido',
            'sujeito_monofasia',
            'isento_ou_imune',
            'exige_classificacao_tributaria',
            'vigencia_inicio',
            'vigencia_fim',
            'ativo',
            'fundamento_legal',
            'observacoes',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )
        read_only_fields = ('criado_em', 'atualizado_em', 'atualizado_por', 'atualizado_por_nome')

    def get_atualizado_por_nome(self, obj: CatalogoCstIbsCbs) -> str:
        return getattr(obj.atualizado_por, 'username', '') if obj.atualizado_por_id else ''

    def validate(self, attrs):
        return _validar_model_clean(self, attrs)


class CatalogoClassificacaoTributariaSerializer(serializers.ModelSerializer):
    cst_codigo = serializers.CharField(source='cst.codigo', read_only=True)
    cst_descricao = serializers.CharField(source='cst.descricao', read_only=True)
    atualizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = CatalogoClassificacaoTributaria
        fields = (
            'id',
            'cst',
            'cst_codigo',
            'cst_descricao',
            'codigo',
            'descricao',
            'percentual_reducao_cbs',
            'percentual_reducao_ibs',
            'permite_diferimento',
            'permite_credito_presumido',
            'permite_aproveitamento_credito',
            'exige_imposto_seletivo',
            'exige_motivo_desoneracao',
            'vigencia_inicio',
            'vigencia_fim',
            'ativo',
            'fundamento_legal',
            'observacoes',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )
        read_only_fields = (
            'cst_codigo',
            'cst_descricao',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )

    def get_atualizado_por_nome(self, obj: CatalogoClassificacaoTributaria) -> str:
        return getattr(obj.atualizado_por, 'username', '') if obj.atualizado_por_id else ''

    def validate(self, attrs):
        return _validar_model_clean(self, attrs)


class CalendarioTransicaoReformaSerializer(serializers.ModelSerializer):
    atualizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = CalendarioTransicaoReforma
        fields = (
            'id',
            'empresa',
            'nome',
            'fase',
            'vigencia_inicio',
            'vigencia_fim',
            'fator_pis_cofins',
            'fator_icms',
            'fator_iss',
            'fator_ipi',
            'fator_cbs',
            'fator_ibs_uf',
            'fator_ibs_municipal',
            'cbs_ativa',
            'ibs_ativo',
            'is_ativo',
            'compensavel_com_tributos_atuais',
            'parametros_extras_json',
            'ativo',
            'fundamento_legal',
            'observacoes',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )
        read_only_fields = ('criado_em', 'atualizado_em', 'atualizado_por', 'atualizado_por_nome')

    def get_atualizado_por_nome(self, obj: CalendarioTransicaoReforma) -> str:
        return getattr(obj.atualizado_por, 'username', '') if obj.atualizado_por_id else ''

    def validate(self, attrs):
        return _validar_model_clean(self, attrs)


class AliquotaIbsCbsVigenciaSerializer(serializers.ModelSerializer):
    esfera = serializers.ChoiceField(
        choices=AliquotaIbsCbsVigencia.Esfera.choices,
        required=False,
    )
    atualizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = AliquotaIbsCbsVigencia
        fields = (
            'id',
            'tributo',
            'esfera',
            'uf',
            'codigo_municipio_ibge',
            'nome_localidade',
            'aliquota',
            'vigencia_inicio',
            'vigencia_fim',
            'ativo',
            'fundamento_legal',
            'observacoes',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )
        read_only_fields = ('criado_em', 'atualizado_em', 'atualizado_por', 'atualizado_por_nome')

    def get_atualizado_por_nome(self, obj: AliquotaIbsCbsVigencia) -> str:
        return getattr(obj.atualizado_por, 'username', '') if obj.atualizado_por_id else ''

    def validate(self, attrs):
        return _validar_model_clean(self, attrs)


class AliquotaImpostoSeletivoVigenciaSerializer(serializers.ModelSerializer):
    atualizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = AliquotaImpostoSeletivoVigencia
        fields = (
            'id',
            'descricao',
            'tipo_escopo',
            'ncm',
            'produto',
            'modalidade_calculo',
            'aliquota_ad_valorem',
            'valor_especifico_unidade',
            'unidade_tributavel',
            'vigencia_inicio',
            'vigencia_fim',
            'ativo',
            'fundamento_legal',
            'observacoes',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )
        read_only_fields = ('criado_em', 'atualizado_em', 'atualizado_por', 'atualizado_por_nome')

    def get_atualizado_por_nome(self, obj: AliquotaImpostoSeletivoVigencia) -> str:
        return getattr(obj.atualizado_por, 'username', '') if obj.atualizado_por_id else ''

    def validate(self, attrs):
        return _validar_model_clean(self, attrs)


class RegraReformaTributariaSerializer(serializers.ModelSerializer):
    cst_codigo = serializers.CharField(source='cst.codigo', read_only=True)
    classificacao_codigo = serializers.SerializerMethodField()
    atualizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = RegraReformaTributaria
        fields = (
            'id',
            'nome',
            'codigo',
            'empresa',
            'direcao',
            'regra_saida',
            'regra_entrada',
            'tipo_escopo',
            'ncm',
            'produto',
            'uf_origem',
            'uf_destino',
            'codigo_municipio_destino_ibge',
            'regime_tributario',
            'tipo_operacao',
            'cst',
            'cst_codigo',
            'classificacao_tributaria',
            'classificacao_codigo',
            'aliquota_is',
            'aliquota_cbs_override',
            'aliquota_ibs_uf_override',
            'aliquota_ibs_municipal_override',
            'reducao_cbs_override',
            'reducao_ibs_override',
            'diferimento_cbs',
            'diferimento_ibs',
            'credito_presumido_cbs',
            'credito_presumido_ibs',
            'modo_base_ibs_cbs',
            'deduzir_icms_base',
            'deduzir_pis_base',
            'deduzir_cofins_base',
            'deduzir_ipi_base',
            'deduzir_iss_base',
            'fonte_regra_base',
            'prioridade',
            'vigencia_inicio',
            'vigencia_fim',
            'ativo',
            'fundamento_legal',
            'observacoes',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )
        read_only_fields = (
            'cst_codigo',
            'classificacao_codigo',
            'criado_em',
            'atualizado_em',
            'atualizado_por',
            'atualizado_por_nome',
        )

    def get_classificacao_codigo(self, obj: RegraReformaTributaria) -> str:
        return obj.classificacao_tributaria.codigo if obj.classificacao_tributaria_id else ''

    def get_atualizado_por_nome(self, obj: RegraReformaTributaria) -> str:
        return getattr(obj.atualizado_por, 'username', '') if obj.atualizado_por_id else ''

    def validate(self, attrs):
        return _validar_model_clean(self, attrs)


class SimulacaoDualTaxItemSerializer(serializers.Serializer):
    referencia = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    produto_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    ncm = serializers.CharField(max_length=16, required=False, allow_blank=True, default='')
    quantidade = serializers.DecimalField(
        max_digits=15,
        decimal_places=4,
        required=False,
        default='1',
    )
    valor_unitario = serializers.DecimalField(
        max_digits=15,
        decimal_places=4,
        required=False,
        allow_null=True,
        default=None,
    )
    valor_produtos = serializers.DecimalField(
        max_digits=15,
        decimal_places=2,
        required=False,
        allow_null=True,
        default=None,
    )
    valor_frete = serializers.DecimalField(
        max_digits=15,
        decimal_places=2,
        required=False,
        default='0',
    )
    valor_seguro = serializers.DecimalField(
        max_digits=15,
        decimal_places=2,
        required=False,
        default='0',
    )
    valor_outras_despesas = serializers.DecimalField(
        max_digits=15,
        decimal_places=2,
        required=False,
        default='0',
    )
    valor_desconto = serializers.DecimalField(
        max_digits=15,
        decimal_places=2,
        required=False,
        default='0',
    )
    valor_iss = serializers.DecimalField(
        max_digits=15,
        decimal_places=2,
        required=False,
        default='0',
    )

    def validate(self, attrs):
        from decimal import Decimal

        qtd = Decimal(str(attrs.get('quantidade') or '1'))
        if qtd <= Decimal('0'):
            raise serializers.ValidationError({'quantidade': 'A quantidade deve ser maior que zero.'})
        attrs['quantidade'] = qtd

        v_prod = attrs.get('valor_produtos')
        v_unit = attrs.get('valor_unitario')
        if v_prod is None:
            if v_unit is None:
                raise serializers.ValidationError(
                    {'valor_produtos': 'Informe valor_produtos ou valor_unitario.'},
                )
            v_prod = (qtd * Decimal(str(v_unit))).quantize(Decimal('0.01'))
        else:
            v_prod = Decimal(str(v_prod))
        if v_prod < Decimal('0'):
            raise serializers.ValidationError({'valor_produtos': 'Valor de produtos não pode ser negativo.'})
        attrs['valor_produtos'] = v_prod

        for campo in ('valor_frete', 'valor_seguro', 'valor_outras_despesas', 'valor_desconto', 'valor_iss'):
            val = Decimal(str(attrs.get(campo) or '0'))
            if val < Decimal('0'):
                raise serializers.ValidationError({campo: f'{campo} não pode ser negativo.'})
            attrs[campo] = val

        return attrs


class SimulacaoDualTaxRequestSerializer(serializers.Serializer):
    data_operacao = serializers.DateField(required=False, allow_null=True)
    datas_comparacao = serializers.ListField(
        child=serializers.DateField(),
        required=False,
        allow_empty=True,
        max_length=12,
    )
    anos_comparacao = serializers.ListField(
        child=serializers.IntegerField(min_value=2000, max_value=2100),
        required=False,
        allow_empty=True,
        max_length=12,
    )
    direcao = serializers.ChoiceField(
        choices=('SAIDA', 'ENTRADA'),
        required=False,
        default='SAIDA',
    )
    empresa_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    cenario_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    regime_emitente = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    regime_destinatario = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    uf_origem = serializers.CharField(max_length=2, required=False, allow_blank=True, default='')
    uf_destino = serializers.CharField(max_length=2, required=False, allow_blank=True, default='')
    municipio_destino_ibge = serializers.CharField(max_length=10, required=False, allow_blank=True, default='')
    destinatario_contribuinte = serializers.CharField(max_length=24, required=False, allow_blank=True, default='')
    consumidor_final = serializers.BooleanField(required=False, allow_null=True, default=None)
    tipo_operacao = serializers.CharField(max_length=32, required=False, allow_blank=True, default='VENDA')
    fornecedor_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    cfop_origem = serializers.CharField(max_length=8, required=False, allow_blank=True, default='')
    itens = SimulacaoDualTaxItemSerializer(many=True, required=True, allow_empty=False)

    def validate_municipio_destino_ibge(self, value):
        digitos = ''.join(ch for ch in str(value or '') if ch.isdigit())
        if digitos and len(digitos) != 7:
            raise serializers.ValidationError('Código IBGE do município deve conter 7 dígitos.')
        return digitos

    def validate(self, attrs):
        from calendar import monthrange
        from datetime import date
        from django.utils import timezone

        data_op = attrs.get('data_operacao')
        datas_comp = list(attrs.get('datas_comparacao') or [])
        anos_comp = list(attrs.get('anos_comparacao') or [])

        if datas_comp and anos_comp:
            raise serializers.ValidationError(
                {'datas_comparacao': 'Informe datas_comparacao OU anos_comparacao, não ambos.'},
            )

        if anos_comp:
            ref_dia = data_op or timezone.localdate()
            datas_comp = [
                date(ano, ref_dia.month, min(ref_dia.day, monthrange(ano, ref_dia.month)[1]))
                for ano in anos_comp
            ]

        if data_op is None:
            data_op = datas_comp[0] if datas_comp else timezone.localdate()

        attrs['data_operacao'] = data_op
        attrs['datas_resolvidas'] = datas_comp or [data_op]
        return attrs

