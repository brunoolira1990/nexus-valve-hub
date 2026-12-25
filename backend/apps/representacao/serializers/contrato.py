"""Serializers de Contratos de Representação, Versões e Faixas de Comissão."""

from __future__ import annotations

from rest_framework import serializers

from apps.cadastros.utils import normalizar_cnpj, validar_cnpj
from apps.representacao.models import (
    AnexoContratoRepresentacao,
    ContratoRepresentacao,
    ContratoRepresentacaoVersao,
    RegraComissaoFaixa,
)
from apps.representacao.services.contrato_service import resolver_tomador_nfse_versao


class RegraComissaoFaixaSerializer(serializers.ModelSerializer):
    familia_produto_nome = serializers.CharField(
        source='familia_produto.nome',
        read_only=True,
        default='',
    )
    cliente_especifico_nome = serializers.CharField(
        source='cliente_especifico.razao_social',
        read_only=True,
        default='',
    )

    class Meta:
        model = RegraComissaoFaixa
        fields = [
            'id',
            'contrato_versao',
            'prioridade',
            'descricao',
            'desconto_min_percentual',
            'desconto_max_percentual',
            'valor_minimo',
            'valor_maximo',
            'familia_produto',
            'familia_produto_nome',
            'ncm_prefixo',
            'uf_destino',
            'cliente_especifico',
            'cliente_especifico_nome',
            'aliquota_comissao',
            'ativo',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = [
            'id',
            'familia_produto_nome',
            'cliente_especifico_nome',
            'criado_em',
            'atualizado_em',
        ]

    def validate(self, attrs):
        versao = attrs.get('contrato_versao') or getattr(self.instance, 'contrato_versao', None)
        if versao is not None and not versao.eh_editavel:
            raise serializers.ValidationError(
                'Não é permitido criar ou alterar faixas em uma versão contratual já ativada ou encerrada.'
            )
        aliquota = attrs.get('aliquota_comissao', getattr(self.instance, 'aliquota_comissao', None))
        if aliquota is not None and (aliquota < 0 or aliquota > 100):
            raise serializers.ValidationError({'aliquota_comissao': 'A alíquota deve estar entre 0 e 100.'})

        dmin = attrs.get('desconto_min_percentual', getattr(self.instance, 'desconto_min_percentual', None))
        dmax = attrs.get('desconto_max_percentual', getattr(self.instance, 'desconto_max_percentual', None))
        if dmin is not None and dmax is not None and dmax < dmin:
            raise serializers.ValidationError(
                {'desconto_max_percentual': 'Desconto máximo não pode ser menor que o mínimo.'}
            )

        vmin = attrs.get('valor_minimo', getattr(self.instance, 'valor_minimo', None))
        vmax = attrs.get('valor_maximo', getattr(self.instance, 'valor_maximo', None))
        if vmin is not None and vmax is not None and vmax < vmin:
            raise serializers.ValidationError({'valor_maximo': 'Valor máximo não pode ser menor que o valor mínimo.'})
        return attrs


class ContratoRepresentacaoVersaoSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    tomador_nfse_modo_label = serializers.CharField(source='get_tomador_nfse_modo_display', read_only=True)
    eh_editavel = serializers.BooleanField(read_only=True)
    tomador_nfse_resolvido = serializers.SerializerMethodField()
    faixas_comissao = RegraComissaoFaixaSerializer(many=True, read_only=True)

    class Meta:
        model = ContratoRepresentacaoVersao
        fields = [
            'id',
            'contrato',
            'versao',
            'vigencia_inicio',
            'vigencia_fim',
            'status',
            'status_label',
            'eh_editavel',
            'tomador_nfse_modo',
            'tomador_nfse_modo_label',
            'tomador_custom_razao_social',
            'tomador_custom_cnpj',
            'tomador_custom_im',
            'tomador_custom_email_fiscal',
            'tomador_custom_endereco_json',
            'tomador_custom_cliente_erp',
            'tomador_nfse_resolvido',
            'tipo_fato_gerador',
            'referencia_vigencia_regra',
            'base_calculo_comissao',
            'incluir_ipi',
            'incluir_icms_st',
            'incluir_frete',
            'incluir_seguro',
            'incluir_outras_despesas',
            'abater_desconto',
            'abater_icms',
            'abater_pis_cofins',
            'abater_ibs_cbs',
            'aliquota_comissao_padrao',
            'periodicidade_fechamento',
            'dia_corte_fechamento',
            'dia_fechamento',
            'tipo_regra_vencimento',
            'prazo_vencimento_dias',
            'dia_fixo_pagamento',
            'ajustar_dia_util',
            'regra_calendario_json',
            'regra_estorno_devolucao',
            'regra_cancelamento_pos_fechamento',
            'exige_nfse_para_pagamento',
            'regras_extras_json',
            'observacoes',
            'faixas_comissao',
            'ativado_em',
            'ativado_por',
            'encerrado_em',
            'encerrado_por',
            'criado_em',
            'atualizado_em',
            'criado_por',
        ]
        read_only_fields = [
            'id',
            'contrato',
            'versao',
            'status',
            'status_label',
            'eh_editavel',
            'tomador_nfse_modo_label',
            'tomador_nfse_resolvido',
            'faixas_comissao',
            'ativado_em',
            'ativado_por',
            'encerrado_em',
            'encerrado_por',
            'criado_em',
            'atualizado_em',
            'criado_por',
        ]

    def get_tomador_nfse_resolvido(self, obj: ContratoRepresentacaoVersao) -> dict:
        return resolver_tomador_nfse_versao(obj)

    def validate(self, attrs):
        if self.instance is not None and not self.instance.eh_editavel:
            raise serializers.ValidationError(
                'Versões contratuais já ativadas ou encerradas são imutáveis. Crie uma nova versão.'
            )

        vig_ini = attrs.get('vigencia_inicio', getattr(self.instance, 'vigencia_inicio', None))
        vig_fim = attrs.get('vigencia_fim', getattr(self.instance, 'vigencia_fim', None))
        if vig_ini and vig_fim and vig_fim < vig_ini:
            raise serializers.ValidationError(
                {'vigencia_fim': 'A data final de vigência não pode ser anterior à data inicial.'}
            )

        aliq = attrs.get('aliquota_comissao_padrao', getattr(self.instance, 'aliquota_comissao_padrao', None))
        if aliq is not None and (aliq < 0 or aliq > 100):
            raise serializers.ValidationError({'aliquota_comissao_padrao': 'Alíquota deve estar entre 0 e 100.'})

        for campo_dia in ('dia_corte_fechamento', 'dia_fechamento', 'dia_fixo_pagamento'):
            val = attrs.get(campo_dia, getattr(self.instance, campo_dia, None))
            if val is not None and (val < 1 or val > 31):
                raise serializers.ValidationError({campo_dia: 'Informe um dia entre 1 e 31.'})

        modo = attrs.get(
            'tomador_nfse_modo',
            getattr(self.instance, 'tomador_nfse_modo', ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA),
        )
        cnpj_custom = attrs.get(
            'tomador_custom_cnpj',
            getattr(self.instance, 'tomador_custom_cnpj', ''),
        )
        razao_custom = attrs.get(
            'tomador_custom_razao_social',
            getattr(self.instance, 'tomador_custom_razao_social', ''),
        )
        if cnpj_custom:
            norm = normalizar_cnpj(cnpj_custom)
            if not validar_cnpj(norm):
                raise serializers.ValidationError({'tomador_custom_cnpj': 'CNPJ do tomador customizado inválido.'})
            attrs['tomador_custom_cnpj'] = norm
        if modo == ContratoRepresentacaoVersao.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO:
            if not (razao_custom or '').strip():
                raise serializers.ValidationError(
                    {'tomador_custom_razao_social': 'Informe a razão social do tomador contratual customizado.'}
                )
            if not (attrs.get('tomador_custom_cnpj') or cnpj_custom or '').strip():
                raise serializers.ValidationError(
                    {'tomador_custom_cnpj': 'Informe o CNPJ do tomador contratual customizado.'}
                )
        return attrs


class ContratoRepresentacaoListSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(source='representada.razao_social', read_only=True)
    representada_cnpj = serializers.CharField(source='representada.cnpj', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    versao_vigente_numero = serializers.SerializerMethodField()
    versao_vigente = serializers.SerializerMethodField()
    pais_nome = serializers.CharField(source='pais.nome', read_only=True, default='')
    estados_detalhe = serializers.SerializerMethodField()
    territorio_automatico = serializers.CharField(read_only=True)
    territorio_nacional = serializers.BooleanField(read_only=True)
    total_versoes = serializers.IntegerField(read_only=True, default=0)
    total_anexos = serializers.SerializerMethodField()

    class Meta:
        model = ContratoRepresentacao
        fields = [
            'id',
            'numero',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'representada_cnpj',
            'titulo',
            'objeto',
            'territorio',
            'ufs_atendidas',
            'exclusividade',
            'data_assinatura',
            'renovacao_automatica',
            'renovacao_prazo_meses',
            'aviso_previo_rescisao_dias',
            'condicoes_rescisao',
            'pais',
            'estados',
            'foro',
            'status',
            'status_label',
            'observacoes',
            'versao_vigente_numero',
            'versao_vigente',
            'pais_nome',
            'estados_detalhe',
            'territorio_automatico',
            'territorio_nacional',
            'total_versoes',
            'total_anexos',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = [
            'id',
            'empresa_nome',
            'representada_nome',
            'representada_cnpj',
            'status_label',
            'versao_vigente_numero',
            'versao_vigente',
            'pais_nome',
            'estados_detalhe',
            'territorio_automatico',
            'territorio_nacional',
            'total_versoes',
            'total_anexos',
            'criado_em',
            'atualizado_em',
        ]

    def _vigente(self, obj):
        return next(
            (v for v in obj.versoes.all() if v.status == ContratoRepresentacaoVersao.Status.VIGENTE),
            None,
        )

    def get_versao_vigente_numero(self, obj: ContratoRepresentacao) -> int | None:
        vig = self._vigente(obj)
        return vig.versao if vig else None

    def get_versao_vigente(self, obj) -> dict | None:
        vig = self._vigente(obj)
        if vig is None:
            return None
        return {
            'id': vig.id,
            'versao': vig.versao,
            'vigencia_inicio': vig.vigencia_inicio.isoformat() if vig.vigencia_inicio else None,
            'vigencia_fim': vig.vigencia_fim.isoformat() if vig.vigencia_fim else None,
            'aliquota_comissao_padrao': (
                str(vig.aliquota_comissao_padrao)
                if vig.aliquota_comissao_padrao is not None else None
            ),
            'base_calculo_comissao': vig.base_calculo_comissao,
            'periodicidade_fechamento': vig.periodicidade_fechamento,
            'tipo_regra_vencimento': vig.tipo_regra_vencimento,
            'dia_fixo_pagamento': vig.dia_fixo_pagamento,
            'exige_nfse_para_pagamento': vig.exige_nfse_para_pagamento,
        }

    def get_estados_detalhe(self, obj) -> list:
        return [
            {'id': e.id, 'sigla': e.sigla, 'nome': e.nome, 'pais': e.pais_id}
            for e in obj.estados.all()
        ]

    def get_total_anexos(self, obj) -> int:
        anexos = getattr(obj, 'anexos', None)
        if anexos is None:
            return 0
        try:
            return len(anexos.all())
        except Exception:
            return anexos.count()

    def validate(self, attrs):
        pais = attrs.get('pais', getattr(self.instance, 'pais', None))
        estados = attrs.get('estados')
        if pais is not None and estados:
            fora = [e.sigla for e in estados if e.pais_id != pais.pk]
            if fora:
                raise serializers.ValidationError(
                    {'estados': f'Estados de outro país: {", ".join(fora)}.'}
                )
        # Reusa a validação do modelo (UFs, renovação) no PATCH do cabeçalho.
        instance = self.instance or ContratoRepresentacao()
        for chave, valor in attrs.items():
            if chave == 'estados':
                continue  # M2M não se atribui direto; validado acima
            setattr(instance, chave, valor)
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            instance.clean()
        except DjangoValidationError as exc:
            if hasattr(exc, 'message_dict'):
                raise serializers.ValidationError(exc.message_dict)
            raise serializers.ValidationError({'detail': exc.messages})
        return attrs


class ContratoRepresentacaoCreateSerializer(serializers.ModelSerializer):
    numero = serializers.CharField(max_length=40, required=False, allow_blank=True)

    class Meta:
        model = ContratoRepresentacao
        fields = [
            'id',
            'numero',
            'empresa',
            'representada',
            'titulo',
            'objeto',
            'territorio',
            'ufs_atendidas',
            'exclusividade',
            'data_assinatura',
            'renovacao_automatica',
            'renovacao_prazo_meses',
            'aviso_previo_rescisao_dias',
            'condicoes_rescisao',
            'pais',
            'estados',
            'foro',
            'observacoes',
        ]
        read_only_fields = ['id']
        validators = []


class AnexoContratoRepresentacaoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    arquivo_url = serializers.SerializerMethodField()
    enviado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = AnexoContratoRepresentacao
        fields = [
            'id',
            'contrato',
            'tipo',
            'tipo_label',
            'descricao',
            'arquivo',
            'arquivo_url',
            'nome_original',
            'tamanho_bytes',
            'content_type',
            'enviado_por',
            'enviado_por_nome',
            'criado_em',
        ]
        read_only_fields = [
            'id', 'contrato', 'tipo_label', 'arquivo_url', 'nome_original',
            'tamanho_bytes', 'content_type', 'enviado_por',
            'enviado_por_nome', 'criado_em',
        ]
        extra_kwargs = {'arquivo': {'write_only': True}}

    def get_arquivo_url(self, obj) -> str:
        if obj.arquivo and obj.arquivo.name:
            return f'/api/representacao/contratos/{obj.contrato_id}/anexos/{obj.pk}/arquivo/'
        return ''

    def get_enviado_por_nome(self, obj) -> str:
        user = obj.enviado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''

    def validate_arquivo(self, arquivo):
        # Mesmo padrão do canhoto digital (M5): PDF/imagem até 10 MB.
        nome = str(getattr(arquivo, 'name', '') or '').lower()
        ext = f".{nome.rsplit('.', 1)[-1]}" if '.' in nome else ''
        if ext not in {'.pdf', '.png', '.jpg', '.jpeg', '.webp'}:
            raise serializers.ValidationError(
                'Formato inválido. Use PDF, PNG, JPG ou WEBP.'
            )
        if int(getattr(arquivo, 'size', 0) or 0) > 10 * 1024 * 1024:
            raise serializers.ValidationError('O arquivo excede o limite de 10 MB.')
        return arquivo


class ContratoRepresentacaoDetailSerializer(ContratoRepresentacaoListSerializer):
    versoes = ContratoRepresentacaoVersaoSerializer(many=True, read_only=True)
    anexos = AnexoContratoRepresentacaoSerializer(many=True, read_only=True)

    class Meta(ContratoRepresentacaoListSerializer.Meta):
        fields = ContratoRepresentacaoListSerializer.Meta.fields + ['versoes', 'anexos']


class CriarNovaVersaoSerializer(serializers.Serializer):
    vigencia_inicio = serializers.DateField()
    vigencia_fim = serializers.DateField(required=False, allow_null=True)
    clonar_de_versao_id = serializers.IntegerField(required=False, allow_null=True)
    tomador_nfse_modo = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.TomadorNfseModo.choices,
        required=False,
    )
    tomador_custom_razao_social = serializers.CharField(max_length=255, required=False, allow_blank=True)
    tomador_custom_cnpj = serializers.CharField(max_length=20, required=False, allow_blank=True)
    tomador_custom_im = serializers.CharField(max_length=32, required=False, allow_blank=True)
    tomador_custom_email_fiscal = serializers.EmailField(required=False, allow_blank=True)
    tomador_custom_endereco_json = serializers.JSONField(required=False)
    tomador_custom_cliente_erp_id = serializers.IntegerField(required=False, allow_null=True)
    tipo_fato_gerador = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.TipoFatoGerador.choices,
        required=False,
        allow_blank=True,
    )
    referencia_vigencia_regra = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.ReferenciaVigencia.choices,
        required=False,
    )
    base_calculo_comissao = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.BaseCalculoComissao.choices,
        required=False,
        allow_blank=True,
    )
    aliquota_comissao_padrao = serializers.DecimalField(
        max_digits=7,
        decimal_places=4,
        required=False,
        allow_null=True,
    )
    incluir_ipi = serializers.BooleanField(required=False)
    incluir_icms_st = serializers.BooleanField(required=False)
    incluir_frete = serializers.BooleanField(required=False)
    incluir_seguro = serializers.BooleanField(required=False)
    incluir_outras_despesas = serializers.BooleanField(required=False)
    abater_desconto = serializers.BooleanField(required=False)
    abater_icms = serializers.BooleanField(required=False)
    abater_pis_cofins = serializers.BooleanField(required=False)
    abater_ibs_cbs = serializers.BooleanField(required=False)
    periodicidade_fechamento = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.PeriodicidadeFechamento.choices,
        required=False,
        allow_blank=True,
    )
    dia_corte_fechamento = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=31)
    dia_fechamento = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=31)
    tipo_regra_vencimento = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.TipoRegraVencimento.choices,
        required=False,
        allow_blank=True,
    )
    prazo_vencimento_dias = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    dia_fixo_pagamento = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=31)
    ajustar_dia_util = serializers.BooleanField(required=False)
    regra_calendario_json = serializers.JSONField(required=False)
    regra_estorno_devolucao = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.RegraEstornoDevolucao.choices,
        required=False,
        allow_blank=True,
    )
    regra_cancelamento_pos_fechamento = serializers.ChoiceField(
        choices=ContratoRepresentacaoVersao.RegraCancelamentoPosFechamento.choices,
        required=False,
        allow_blank=True,
    )
    exige_nfse_para_pagamento = serializers.BooleanField(required=False)
    regras_extras_json = serializers.JSONField(required=False)
    observacoes = serializers.CharField(required=False, allow_blank=True)


class AtivarVersaoSerializer(serializers.Serializer):
    encerrar_anterior_automaticamente = serializers.BooleanField(required=False, default=False)


class EncerrarVersaoSerializer(serializers.Serializer):
    data_encerramento = serializers.DateField(required=False, allow_null=True)
