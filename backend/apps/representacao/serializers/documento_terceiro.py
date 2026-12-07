"""Serializers de custódia XML, documentos fiscais de terceiros e vínculos N:M."""

from __future__ import annotations

from rest_framework import serializers

from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    DocumentoFiscalTerceiro,
    ItemDocumentoFiscalTerceiro,
    LogImportacaoXmlRepresentacao,
    LoteImportacaoXmlRepresentacao,
    VinculoFaturamentoHistorico,
    VinculoFaturamentoRepresentacao,
)


class ArquivoXmlRepresentacaoMetaSerializer(serializers.ModelSerializer):
    """Metadados seguros do XML custodiado (sem expor bytes crus em listagens JSON)."""

    enviado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = ArquivoXmlRepresentacao
        fields = [
            'id',
            'tipo_xml',
            'nome_arquivo_original',
            'mime_type',
            'encoding_detectado',
            'sha256',
            'tamanho_bytes',
            'chave_documento',
            'enviado_por',
            'enviado_por_nome',
            'armazenado_em',
        ]
        read_only_fields = fields

    def get_enviado_por_nome(self, obj) -> str:
        user = obj.enviado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class LogImportacaoXmlRepresentacaoSerializer(serializers.ModelSerializer):
    usuario_nome = serializers.SerializerMethodField()

    class Meta:
        model = LogImportacaoXmlRepresentacao
        fields = [
            'id',
            'lote',
            'arquivo_xml',
            'nome_arquivo',
            'sha256',
            'chave_identificada',
            'resultado',
            'mensagem',
            'diagnostico_json',
            'usuario',
            'usuario_nome',
            'criado_em',
        ]
        read_only_fields = fields

    def get_usuario_nome(self, obj) -> str:
        user = obj.usuario
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class LoteImportacaoXmlRepresentacaoListSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(
        source='representada.razao_social', read_only=True, default=''
    )
    importado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = LoteImportacaoXmlRepresentacao
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'origem',
            'total_arquivos',
            'importados',
            'duplicados',
            'pendentes_excecao',
            'erros',
            'observacoes',
            'importado_por',
            'importado_por_nome',
            'iniciado_em',
            'finalizado_em',
        ]
        read_only_fields = fields

    def get_importado_por_nome(self, obj) -> str:
        user = obj.importado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class LoteImportacaoXmlRepresentacaoDetailSerializer(LoteImportacaoXmlRepresentacaoListSerializer):
    logs = LogImportacaoXmlRepresentacaoSerializer(many=True, read_only=True)

    class Meta(LoteImportacaoXmlRepresentacaoListSerializer.Meta):
        fields = LoteImportacaoXmlRepresentacaoListSerializer.Meta.fields + ['logs']


class ItemDocumentoFiscalTerceiroSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemDocumentoFiscalTerceiro
        fields = [
            'id',
            'n_item',
            'c_prod',
            'x_prod',
            'ncm',
            'cfop',
            'u_com',
            'q_com',
            'v_un_com',
            'v_prod',
            'v_desc',
            'v_frete',
            'v_seg',
            'v_outro',
            'v_ipi',
            'v_icms',
            'v_icms_st',
            'v_pis',
            'v_cofins',
            'v_ibs',
            'v_cbs',
            'x_ped',
            'n_item_ped',
        ]
        read_only_fields = fields


class VinculoFaturamentoRepresentacaoSerializer(serializers.ModelSerializer):
    pedido_numero = serializers.CharField(source='pedido.numero', read_only=True)
    pedido_status = serializers.CharField(source='pedido.status', read_only=True)
    pedido_cliente_nome = serializers.CharField(source='pedido.cliente.razao_social', read_only=True)
    item_documento_n_item = serializers.IntegerField(
        source='item_documento.n_item', read_only=True, default=None
    )
    item_documento_descricao = serializers.CharField(
        source='item_documento.x_prod', read_only=True, default=''
    )
    item_pedido_descricao = serializers.CharField(
        source='item_pedido.descricao', read_only=True, default=''
    )
    vinculado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = VinculoFaturamentoRepresentacao
        fields = [
            'id',
            'documento',
            'item_documento',
            'item_documento_n_item',
            'item_documento_descricao',
            'pedido',
            'pedido_numero',
            'pedido_status',
            'pedido_cliente_nome',
            'item_pedido',
            'item_pedido_descricao',
            'quantidade_vinculada',
            'valor_vinculado',
            'modo_vinculo',
            'ativo',
            'observacoes',
            'vinculado_por',
            'vinculado_por_nome',
            'vinculado_em',
            'atualizado_em',
        ]
        read_only_fields = fields

    def get_vinculado_por_nome(self, obj) -> str:
        user = obj.vinculado_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class VinculoFaturamentoHistoricoSerializer(serializers.ModelSerializer):
    pedido_numero = serializers.CharField(source='pedido.numero', read_only=True, default='')
    usuario_nome = serializers.SerializerMethodField()

    class Meta:
        model = VinculoFaturamentoHistorico
        fields = [
            'id',
            'vinculo',
            'documento',
            'pedido',
            'pedido_numero',
            'acao',
            'estado_anterior_json',
            'estado_posterior_json',
            'motivo',
            'usuario',
            'usuario_nome',
            'criado_em',
        ]
        read_only_fields = fields

    def get_usuario_nome(self, obj) -> str:
        user = obj.usuario
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''


class DocumentoFiscalTerceiroListSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    representada_nome = serializers.CharField(
        source='representada.razao_social', read_only=True, default=''
    )
    cliente_nome = serializers.CharField(source='cliente.razao_social', read_only=True, default='')
    sha256 = serializers.CharField(source='arquivo_xml.sha256', read_only=True)
    nome_arquivo_original = serializers.CharField(
        source='arquivo_xml.nome_arquivo_original', read_only=True
    )
    apto_para_vinculacao = serializers.BooleanField(read_only=True)
    qtd_vinculos_ativos = serializers.SerializerMethodField()

    class Meta:
        model = DocumentoFiscalTerceiro
        fields = [
            'id',
            'empresa',
            'empresa_nome',
            'representada',
            'representada_nome',
            'cliente',
            'cliente_nome',
            'tipo_documento',
            'chave_acesso',
            'numero',
            'serie',
            'modelo',
            'data_emissao',
            'natureza_operacao',
            'finalidade_nfe',
            'chave_referenciada',
            'documento_referenciado',
            'cnpj_emitente',
            'razao_emitente',
            'cnpj_destinatario',
            'razao_destinatario',
            'numero_pedido_xml',
            'v_prod',
            'v_nf',
            'v_ipi',
            'v_icms',
            'v_icms_st',
            'v_frete',
            'v_desc',
            'status_fiscal',
            'status_validacao_operacional',
            'status_vinculacao',
            'valor_vinculado_total',
            'apto_para_vinculacao',
            'qtd_vinculos_ativos',
            'sha256',
            'nome_arquivo_original',
            'importado_em',
        ]
        read_only_fields = fields

    def get_qtd_vinculos_ativos(self, obj) -> int:
        return obj.vinculos_faturamento.filter(ativo=True).count()


class DocumentoFiscalTerceiroDetailSerializer(DocumentoFiscalTerceiroListSerializer):
    arquivo_xml_meta = ArquivoXmlRepresentacaoMetaSerializer(source='arquivo_xml', read_only=True)
    itens = ItemDocumentoFiscalTerceiroSerializer(many=True, read_only=True)
    vinculos_ativos = serializers.SerializerMethodField()
    excecao_autorizada_por_nome = serializers.SerializerMethodField()
    qtd_eventos_fiscais = serializers.SerializerMethodField()
    qtd_eventos_comerciais = serializers.SerializerMethodField()
    qtd_eventos_financeiros = serializers.SerializerMethodField()

    class Meta(DocumentoFiscalTerceiroListSerializer.Meta):
        fields = DocumentoFiscalTerceiroListSerializer.Meta.fields + [
            'v_seg',
            'v_outro',
            'v_pis',
            'v_cofins',
            'v_ibs',
            'v_cbs',
            'duplicatas_json',
            'prot_json',
            'validacoes_json',
            'excecao_categoria',
            'excecao_justificativa',
            'excecao_autorizada_por',
            'excecao_autorizada_por_nome',
            'excecao_autorizada_em',
            'observacoes',
            'arquivo_xml_meta',
            'itens',
            'vinculos_ativos',
            'qtd_eventos_fiscais',
            'qtd_eventos_comerciais',
            'qtd_eventos_financeiros',
        ]

    def get_vinculos_ativos(self, obj):
        qs = obj.vinculos_faturamento.filter(ativo=True).select_related(
            'pedido', 'pedido__cliente', 'item_documento', 'item_pedido', 'vinculado_por'
        )
        return VinculoFaturamentoRepresentacaoSerializer(qs, many=True).data

    def get_excecao_autorizada_por_nome(self, obj) -> str:
        user = obj.excecao_autorizada_por
        if not user:
            return ''
        return user.get_full_name() or getattr(user, 'username', '') or ''

    def get_qtd_eventos_fiscais(self, obj) -> int:
        return obj.eventos_fiscais.count()

    def get_qtd_eventos_comerciais(self, obj) -> int:
        return obj.eventos_comerciais.count()

    def get_qtd_eventos_financeiros(self, obj) -> int:
        return obj.eventos_financeiros.count()


class AutorizarExcecaoXmlSerializer(serializers.Serializer):
    categoria_excecao = serializers.CharField(max_length=64, required=False, allow_blank=True)
    justificativa = serializers.CharField(required=True, allow_blank=False)
    representada = serializers.IntegerField(required=False, allow_null=True)
    cliente = serializers.IntegerField(required=False, allow_null=True)


class VinculoFaturamentoItemWriteSerializer(serializers.Serializer):
    pedido = serializers.IntegerField(required=True)
    item_pedido = serializers.IntegerField(required=False, allow_null=True)
    item_documento = serializers.IntegerField(required=False, allow_null=True)
    quantidade_vinculada = serializers.DecimalField(
        max_digits=14, decimal_places=4, required=False, default='0'
    )
    valor_vinculado = serializers.DecimalField(max_digits=14, decimal_places=2, required=True)
    observacoes = serializers.CharField(required=False, allow_blank=True, default='')


class VincularPedidosSerializer(serializers.Serializer):
    itens = VinculoFaturamentoItemWriteSerializer(many=True, required=True)
    motivo = serializers.CharField(required=False, allow_blank=True, default='')


class CorrigirVinculosSerializer(serializers.Serializer):
    itens = VinculoFaturamentoItemWriteSerializer(many=True, required=True)
    motivo = serializers.CharField(required=True, allow_blank=False)
