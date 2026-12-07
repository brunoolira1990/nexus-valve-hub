from django.contrib import admin

from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    BaixaComissaoRepresentacao,
    ConfiguracaoNfseEmpresa,
    ContaReceberComissao,
    ContatoRepresentada,
    ContratoRepresentacao,
    ContratoRepresentacaoVersao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    EventoFinanceiroOperacaoRepresentacao,
    EventoFiscalDocumentoTerceiro,
    FechamentoComissao,
    FechamentoComissaoEvento,
    FechamentoComissaoItem,
    FilialRepresentadaAutorizada,
    ItemDocumentoFiscalTerceiro,
    ItemPedidoRepresentacao,
    LancamentoComissao,
    LogImportacaoXmlRepresentacao,
    LoteImportacaoXmlRepresentacao,
    NfseComissao,
    NfseComissaoEvento,
    ParametroTributarioRepresentacao,
    PedidoRepresentacao,
    PedidoRepresentacaoHistorico,
    RegraComissaoFaixa,
    SequenciaRepresentacao,
    VinculoFaturamentoHistorico,
    VinculoFaturamentoRepresentacao,
)


@admin.register(EmpresaRepresentada)
class EmpresaRepresentadaAdmin(admin.ModelAdmin):
    list_display = ('razao_social', 'cnpj', 'cidade', 'uf', 'ativo')
    search_fields = ('razao_social', 'nome_fantasia', 'cnpj')
    list_filter = ('ativo', 'uf')


@admin.register(FilialRepresentadaAutorizada)
class FilialRepresentadaAutorizadaAdmin(admin.ModelAdmin):
    list_display = ('representada', 'razao_social', 'cnpj', 'uf', 'ativo')
    search_fields = ('razao_social', 'cnpj', 'identificacao')
    list_filter = ('ativo', 'uf')


@admin.register(ContatoRepresentada)
class ContatoRepresentadaAdmin(admin.ModelAdmin):
    list_display = ('representada', 'nome', 'tipo', 'email', 'principal', 'ativo')
    list_filter = ('tipo', 'ativo', 'recebe_fechamento', 'recebe_nfse')


@admin.register(ContratoRepresentacao)
class ContratoRepresentacaoAdmin(admin.ModelAdmin):
    list_display = ('numero', 'empresa', 'representada', 'titulo', 'status', 'criado_em')
    search_fields = ('numero', 'titulo', 'representada__razao_social')
    list_filter = ('status', 'empresa')


@admin.register(ContratoRepresentacaoVersao)
class ContratoRepresentacaoVersaoAdmin(admin.ModelAdmin):
    list_display = ('contrato', 'versao', 'vigencia_inicio', 'vigencia_fim', 'tomador_nfse_modo', 'status')
    list_filter = ('status', 'tomador_nfse_modo', 'tipo_fato_gerador')


@admin.register(RegraComissaoFaixa)
class RegraComissaoFaixaAdmin(admin.ModelAdmin):
    list_display = ('contrato_versao', 'prioridade', 'descricao', 'aliquota_comissao', 'ativo')
    list_filter = ('ativo',)


@admin.register(SequenciaRepresentacao)
class SequenciaRepresentacaoAdmin(admin.ModelAdmin):
    list_display = ('tipo', 'data_referencia', 'proximo_numero')
    list_filter = ('tipo',)


@admin.register(PedidoRepresentacao)
class PedidoRepresentacaoAdmin(admin.ModelAdmin):
    list_display = ('numero', 'empresa', 'representada', 'cliente', 'data_emissao', 'valor_total_estimado', 'status')
    search_fields = ('numero', 'numero_pedido_cliente', 'numero_pedido_representada', 'cliente__razao_social')
    list_filter = ('status', 'empresa', 'representada')


@admin.register(ItemPedidoRepresentacao)
class ItemPedidoRepresentacaoAdmin(admin.ModelAdmin):
    list_display = ('pedido', 'ordem', 'descricao', 'quantidade', 'valor_unitario', 'valor_total')


@admin.register(PedidoRepresentacaoHistorico)
class PedidoRepresentacaoHistoricoAdmin(admin.ModelAdmin):
    list_display = ('pedido', 'tipo_evento', 'status_anterior', 'status_novo', 'ator', 'criado_em')
    list_filter = ('tipo_evento',)


@admin.register(LoteImportacaoXmlRepresentacao)
class LoteImportacaoXmlRepresentacaoAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'empresa',
        'representada',
        'origem',
        'total_arquivos',
        'importados',
        'duplicados',
        'pendentes_excecao',
        'erros',
        'iniciado_em',
    )
    list_filter = ('origem', 'empresa')


@admin.register(ArquivoXmlRepresentacao)
class ArquivoXmlRepresentacaoAdmin(admin.ModelAdmin):
    list_display = ('id', 'empresa', 'tipo_xml', 'nome_arquivo_original', 'chave_documento', 'tamanho_bytes', 'armazenado_em')
    list_filter = ('tipo_xml', 'empresa')
    search_fields = ('nome_arquivo_original', 'chave_documento', 'sha256')
    readonly_fields = (
        'empresa',
        'lote_importacao',
        'tipo_xml',
        'nome_arquivo_original',
        'mime_type',
        'encoding_detectado',
        'sha256',
        'tamanho_bytes',
        'chave_documento',
        'enviado_por',
        'armazenado_em',
    )

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LogImportacaoXmlRepresentacao)
class LogImportacaoXmlRepresentacaoAdmin(admin.ModelAdmin):
    list_display = ('lote', 'nome_arquivo', 'chave_identificada', 'resultado', 'usuario', 'criado_em')
    list_filter = ('resultado',)
    search_fields = ('nome_arquivo', 'chave_identificada', 'sha256')


@admin.register(DocumentoFiscalTerceiro)
class DocumentoFiscalTerceiroAdmin(admin.ModelAdmin):
    list_display = (
        'numero',
        'serie',
        'tipo_documento',
        'representada',
        'cliente',
        'v_nf',
        'status_fiscal',
        'status_validacao_operacional',
        'status_vinculacao',
    )
    list_filter = (
        'tipo_documento',
        'status_fiscal',
        'status_validacao_operacional',
        'status_vinculacao',
        'empresa',
    )
    search_fields = ('chave_acesso', 'numero', 'cnpj_emitente', 'cnpj_destinatario', 'razao_destinatario')


@admin.register(ItemDocumentoFiscalTerceiro)
class ItemDocumentoFiscalTerceiroAdmin(admin.ModelAdmin):
    list_display = ('documento', 'n_item', 'c_prod', 'x_prod', 'q_com', 'v_prod')
    search_fields = ('c_prod', 'x_prod', 'ncm')


@admin.register(VinculoFaturamentoRepresentacao)
class VinculoFaturamentoRepresentacaoAdmin(admin.ModelAdmin):
    list_display = ('documento', 'pedido', 'quantidade_vinculada', 'valor_vinculado', 'modo_vinculo', 'ativo')
    list_filter = ('modo_vinculo', 'ativo')


@admin.register(VinculoFaturamentoHistorico)
class VinculoFaturamentoHistoricoAdmin(admin.ModelAdmin):
    list_display = ('documento', 'pedido', 'acao', 'usuario', 'criado_em')
    list_filter = ('acao',)


@admin.register(EventoFiscalDocumentoTerceiro)
class EventoFiscalDocumentoTerceiroAdmin(admin.ModelAdmin):
    list_display = ('documento', 'tipo_evento_fiscal', 'codigo_tp_evento', 'protocolo_evento', 'data_evento')
    list_filter = ('tipo_evento_fiscal', 'processado_comissao')


@admin.register(EventoComercialRepresentacao)
class EventoComercialRepresentacaoAdmin(admin.ModelAdmin):
    list_display = (
        'tipo_evento_comercial',
        'representada',
        'pedido',
        'documento',
        'valor_comissao_impacto',
        'status',
        'criado_em',
    )
    list_filter = ('tipo_evento_comercial', 'status', 'empresa')


@admin.register(EventoFinanceiroOperacaoRepresentacao)
class EventoFinanceiroOperacaoRepresentacaoAdmin(admin.ModelAdmin):
    list_display = (
        'documento',
        'numero_parcela_duplicata',
        'tipo_evento_financeiro',
        'data_evento_financeiro',
        'valor_liquidado',
        'estornado',
    )
    list_filter = ('tipo_evento_financeiro', 'estornado', 'processado_comissao')


@admin.register(LancamentoComissao)
class LancamentoComissaoAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'representada',
        'tipo_lancamento',
        'competencia_referencia',
        'valor_base_calculo',
        'aliquota_aplicada',
        'valor_comissao',
        'status',
    )
    list_filter = ('tipo_lancamento', 'status', 'empresa', 'representada')
    search_fields = ('chave_idempotencia', 'documento__numero', 'pedido__numero')


@admin.register(FechamentoComissao)
class FechamentoComissaoAdmin(admin.ModelAdmin):
    list_display = (
        'numero',
        'empresa',
        'representada',
        'competencia_inicio',
        'competencia_fim',
        'valor_liquido_comissao',
        'status',
        'versao_fechamento',
    )
    list_filter = ('status', 'empresa', 'representada')
    search_fields = ('numero', 'representada__razao_social')


@admin.register(FechamentoComissaoItem)
class FechamentoComissaoItemAdmin(admin.ModelAdmin):
    list_display = ('fechamento', 'lancamento', 'valor_comissao_snapshot', 'ativo')
    list_filter = ('ativo',)


@admin.register(FechamentoComissaoEvento)
class FechamentoComissaoEventoAdmin(admin.ModelAdmin):
    list_display = ('fechamento', 'tipo_evento', 'status_anterior', 'status_novo', 'ator', 'criado_em')
    list_filter = ('tipo_evento',)


@admin.register(ParametroTributarioRepresentacao)
class ParametroTributarioRepresentacaoAdmin(admin.ModelAdmin):
    list_display = (
        'descricao',
        'empresa',
        'representada',
        'regime_tributario',
        'vigencia_inicio',
        'vigencia_fim',
        'aliquota_iss',
        'ativo',
    )
    list_filter = ('regime_tributario', 'ativo', 'empresa')
    search_fields = ('descricao', 'codigo_servico_lc116', 'codigo_nbs')


@admin.register(ConfiguracaoNfseEmpresa)
class ConfiguracaoNfseEmpresaAdmin(admin.ModelAdmin):
    list_display = (
        'empresa',
        'provedor_nfse',
        'ambiente',
        'padrao_layout',
        'codigo_municipio_ibge',
        'ativo',
    )
    list_filter = ('provedor_nfse', 'ambiente', 'ativo')


@admin.register(NfseComissao)
class NfseComissaoAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'numero_nfse',
        'numero_rps',
        'fechamento',
        'tomador_razao_social',
        'valor_servicos',
        'valor_liquido_nfse',
        'status',
    )
    list_filter = ('status', 'provedor_utilizado', 'ambiente', 'empresa')
    search_fields = ('numero_nfse', 'numero_rps', 'chave_nfse_nacional', 'tomador_cnpj')


@admin.register(NfseComissaoEvento)
class NfseComissaoEventoAdmin(admin.ModelAdmin):
    list_display = ('nfse', 'tipo_evento', 'status_anterior', 'status_novo', 'ator', 'criado_em')
    list_filter = ('tipo_evento',)


@admin.register(ContaReceberComissao)
class ContaReceberComissaoAdmin(admin.ModelAdmin):
    list_display = (
        'numero',
        'fechamento',
        'pagador_razao_social',
        'data_vencimento',
        'valor_bruto',
        'valor_retencoes',
        'valor_liquido',
        'valor_recebido',
        'valor_aberto',
        'status',
    )
    list_filter = ('status', 'pagador_modo', 'empresa', 'representada')
    search_fields = ('numero', 'pagador_razao_social', 'pagador_cnpj', 'fechamento__numero')


@admin.register(BaixaComissaoRepresentacao)
class BaixaComissaoRepresentacaoAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'conta_receber',
        'data_recebimento',
        'valor_recebido',
        'forma_pagamento_codigo',
        'estornada',
    )
    list_filter = ('estornada', 'forma_pagamento_codigo')
    search_fields = ('conta_receber__numero', 'referencia_bancaria', 'chave_idempotencia')
