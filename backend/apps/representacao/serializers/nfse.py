"""Serializers de Parametrização Tributária, Configuração de NFS-e e NFS-e de Comissões."""

from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.representacao.models import (
    ConfiguracaoNfseEmpresa,
    NfseComissao,
    NfseComissaoEvento,
    ParametroTributarioRepresentacao,
)
from apps.representacao.serializers.documento_terceiro import (
    ArquivoXmlRepresentacaoMetaSerializer,
)


class ParametroTributarioRepresentacaoSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(
        source='representada.razao_social', read_only=True, default=''
    )
    regime_tributario_label = serializers.CharField(
        source='get_regime_tributario_display', read_only=True
    )

    class Meta:
        model = ParametroTributarioRepresentacao
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'descricao',
            'regime_tributario',
            'regime_tributario_label',
            'vigencia_inicio',
            'vigencia_fim',
            'ativo',
            'codigo_servico_lc116',
            'codigo_tributacao_municipio',
            'codigo_cnae',
            'codigo_nbs',
            'aliquota_iss',
            'iss_retido_padrao',
            'municipio_incidencia_ibge',
            'exigibilidade_iss',
            'aliquota_pis',
            'aliquota_cofins',
            'base_presuncao_irpj_percentual',
            'aliquota_irpj',
            'base_presuncao_csll_percentual',
            'aliquota_csll',
            'reter_irrf',
            'aliquota_irrf',
            'valor_minimo_retencao_irrf',
            'criterio_minimo_irrf',
            'reter_pcc',
            'aliquota_pis_retido',
            'aliquota_cofins_retido',
            'aliquota_csll_retido',
            'valor_minimo_retencao_pcc',
            'criterio_minimo_pcc',
            'reter_inss',
            'aliquota_inss_retido',
            'valor_minimo_retencao_inss',
            'criterio_minimo_inss',
            'habilitar_ibs_cbs_servicos',
            'cst_ibs_cbs_servico',
            'classificacao_tributaria_ibs_cbs',
            'aliquota_ibs_estadual',
            'aliquota_ibs_municipal',
            'aliquota_cbs',
            'reducao_base_ibs_cbs_percentual',
            'regras_ibs_cbs_json',
            'observacoes',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = ['id', 'criado_em', 'atualizado_em']

    def validate(self, attrs):
        instance = self.instance or ParametroTributarioRepresentacao()
        for k, v in attrs.items():
            setattr(instance, k, v)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            if hasattr(exc, 'message_dict'):
                raise serializers.ValidationError(exc.message_dict)
            raise serializers.ValidationError({'detail': exc.messages})
        return attrs


class SimulacaoTributariaInputSerializer(serializers.Serializer):
    empresa = serializers.IntegerField(required=False, allow_null=True)
    representada = serializers.IntegerField(required=False, allow_null=True)
    parametro_tributario = serializers.IntegerField(required=False, allow_null=True)
    data_referencia = serializers.DateField(required=False, allow_null=True)
    valor_servicos = serializers.DecimalField(max_digits=14, decimal_places=2, required=True)
    valor_deducoes = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default='0'
    )
    iss_retido_override = serializers.BooleanField(required=False, allow_null=True, default=None)


class ConfiguracaoNfseEmpresaSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    provedor_nfse_label = serializers.CharField(source='get_provedor_nfse_display', read_only=True)
    ambiente_label = serializers.CharField(source='get_ambiente_display', read_only=True)

    class Meta:
        model = ConfiguracaoNfseEmpresa
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'provedor_nfse',
            'provedor_nfse_label',
            'ambiente',
            'ambiente_label',
            'padrao_layout',
            'codigo_municipio_ibge',
            'inscricao_municipal_prestador',
            'usa_controle_rps_dps',
            'serie_rps',
            'proximo_numero_rps',
            'template_discriminacao_padrao',
            'parametros_provedor_json',
            'ativo',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = ['id', 'criado_em', 'atualizado_em']

    def validate(self, attrs):
        instance = self.instance or ConfiguracaoNfseEmpresa()
        for k, v in attrs.items():
            setattr(instance, k, v)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            if hasattr(exc, 'message_dict'):
                raise serializers.ValidationError(exc.message_dict)
            raise serializers.ValidationError({'detail': exc.messages})
        return attrs


class NfseComissaoEventoSerializer(serializers.ModelSerializer):
    tipo_evento_label = serializers.CharField(source='get_tipo_evento_display', read_only=True)
    ator_nome = serializers.SerializerMethodField()

    class Meta:
        model = NfseComissaoEvento
        fields = [
            'id',
            'nfse',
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


class NfseComissaoListSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(source='representada.razao_social', read_only=True)
    fechamento_numero = serializers.CharField(source='fechamento.numero', read_only=True)
    vendedor_nome = serializers.CharField(source='vendedor.nome', read_only=True, default='')
    contrato_numero = serializers.CharField(source='contrato.numero', read_only=True, default='')
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    eh_editavel = serializers.BooleanField(read_only=True)
    possui_xml_rps = serializers.SerializerMethodField()
    possui_xml_autorizado = serializers.SerializerMethodField()
    possui_xml_cancelamento = serializers.SerializerMethodField()

    class Meta:
        model = NfseComissao
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'fechamento',
            'fechamento_numero',
            'vendedor',
            'vendedor_nome',
            'contrato',
            'contrato_numero',
            'parametro_tributario',
            'nfse_substituida',
            'provedor_utilizado',
            'ambiente',
            'numero_rps',
            'serie_rps',
            'numero_nfse',
            'codigo_verificacao',
            'chave_nfse_nacional',
            'competencia',
            'data_emissao_rps',
            'data_emissao_nfse',
            'tomador_modo',
            'tomador_razao_social',
            'tomador_cnpj',
            'valor_servicos',
            'valor_iss',
            'iss_retido',
            'total_retencoes',
            'valor_ibs_estimado',
            'valor_cbs_estimado',
            'valor_liquido_nfse',
            'status',
            'status_label',
            'eh_editavel',
            'possui_xml_rps',
            'possui_xml_autorizado',
            'possui_xml_cancelamento',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = fields

    def get_possui_xml_rps(self, obj) -> bool:
        return bool(obj.arquivo_xml_rps_id)

    def get_possui_xml_autorizado(self, obj) -> bool:
        return bool(obj.arquivo_xml_autorizado_id)

    def get_possui_xml_cancelamento(self, obj) -> bool:
        return bool(obj.arquivo_xml_cancelamento_id)


class NfseComissaoDetailSerializer(NfseComissaoListSerializer):
    arquivo_xml_rps_meta = ArquivoXmlRepresentacaoMetaSerializer(
        source='arquivo_xml_rps', read_only=True
    )
    arquivo_xml_autorizado_meta = ArquivoXmlRepresentacaoMetaSerializer(
        source='arquivo_xml_autorizado', read_only=True
    )
    arquivo_xml_cancelamento_meta = ArquivoXmlRepresentacaoMetaSerializer(
        source='arquivo_xml_cancelamento', read_only=True
    )
    eventos = NfseComissaoEventoSerializer(many=True, read_only=True)

    class Meta(NfseComissaoListSerializer.Meta):
        fields = NfseComissaoListSerializer.Meta.fields + [
            'link_consulta_externa',
            'tomador_im',
            'tomador_email',
            'tomador_endereco_json',
            'codigo_servico_lc116',
            'codigo_tributacao_municipio',
            'codigo_cnae',
            'codigo_nbs',
            'municipio_incidencia_ibge',
            'discriminacao_servicos',
            'valor_deducoes',
            'base_calculo_iss',
            'aliquota_iss',
            'valor_irrf_retido',
            'valor_pis_retido',
            'valor_cofins_retido',
            'valor_csll_retido',
            'valor_inss_retido',
            'calculo_tributario_json',
            'payload_rps_json',
            'motivo_cancelamento',
            'cancelada_em',
            'observacoes',
            'arquivo_xml_rps_meta',
            'arquivo_xml_autorizado_meta',
            'arquivo_xml_cancelamento_meta',
            'eventos',
        ]


class PrepararNfseInputSerializer(serializers.Serializer):
    fechamento = serializers.IntegerField(required=True)
    vendedor = serializers.IntegerField(required=False, allow_null=True)
    parametro_tributario = serializers.IntegerField(required=False, allow_null=True)
    discriminacao_servicos = serializers.CharField(required=False, allow_blank=True, default='')
    valor_deducoes = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default='0'
    )
    iss_retido_override = serializers.BooleanField(required=False, allow_null=True, default=None)
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')


class EditarRascunhoNfseSerializer(serializers.Serializer):
    vendedor = serializers.IntegerField(required=False, allow_null=True)
    parametro_tributario = serializers.IntegerField(required=False, allow_null=True)
    discriminacao_servicos = serializers.CharField(required=False, allow_blank=False)
    valor_deducoes = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    iss_retido_override = serializers.BooleanField(required=False, allow_null=True)
    observacoes = serializers.CharField(required=False, allow_blank=True)


class RegistrarEmissaoExternaSerializer(serializers.Serializer):
    numero_nfse = serializers.CharField(max_length=40, required=True, allow_blank=False)
    codigo_verificacao = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    chave_nfse_nacional = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    data_emissao_nfse = serializers.DateTimeField(required=False, allow_null=True)
    link_consulta_externa = serializers.URLField(max_length=500, required=False, allow_blank=True, default='')
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')


class CancelarSubstituirNfseSerializer(serializers.Serializer):
    motivo = serializers.CharField(required=True, allow_blank=False)
    discriminacao_servicos = serializers.CharField(required=False, allow_blank=True, default='')
    parametro_tributario = serializers.IntegerField(required=False, allow_null=True)
