from django.contrib import admin

from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    CenarioFiscalEntrada,
    CenarioFiscalSaida,
    RegraFiscal,
    RegraFiscalEntrada,
    RegraFiscalSaida,
    RegraReformaTributaria,
)


@admin.register(AliquotaIcmsUF)
class AliquotaIcmsUFAdmin(admin.ModelAdmin):
    list_display = (
        'uf',
        'aliquota_interna',
        'aliquota_interestadual',
        'aliquota_fcp',
        'usa_base_dupla',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
    )
    list_filter = ('ativo', 'usa_base_dupla', 'uf')
    search_fields = ('uf', 'alias')


@admin.register(CatalogoCstIbsCbs)
class CatalogoCstIbsCbsAdmin(admin.ModelAdmin):
    list_display = (
        'codigo',
        'descricao',
        'tributado_integralmente',
        'permite_reducao_aliquota',
        'permite_diferimento',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
    )
    list_filter = ('ativo', 'tributado_integralmente', 'permite_reducao_aliquota')
    search_fields = ('codigo', 'descricao')


@admin.register(CatalogoClassificacaoTributaria)
class CatalogoClassificacaoTributariaAdmin(admin.ModelAdmin):
    list_display = (
        'codigo',
        'cst',
        'descricao',
        'percentual_reducao_cbs',
        'percentual_reducao_ibs',
        'exige_imposto_seletivo',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
    )
    list_filter = ('ativo', 'exige_imposto_seletivo', 'cst')
    search_fields = ('codigo', 'descricao', 'cst__codigo')


@admin.register(CalendarioTransicaoReforma)
class CalendarioTransicaoReformaAdmin(admin.ModelAdmin):
    list_display = (
        'nome',
        'empresa',
        'fase',
        'vigencia_inicio',
        'vigencia_fim',
        'cbs_ativa',
        'ibs_ativo',
        'is_ativo',
        'ativo',
    )
    list_filter = ('fase', 'ativo', 'cbs_ativa', 'ibs_ativo', 'is_ativo')
    search_fields = ('nome', 'fundamento_legal')


@admin.register(AliquotaIbsCbsVigencia)
class AliquotaIbsCbsVigenciaAdmin(admin.ModelAdmin):
    list_display = (
        'tributo',
        'esfera',
        'uf',
        'codigo_municipio_ibge',
        'aliquota',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
    )
    list_filter = ('tributo', 'esfera', 'ativo', 'uf')
    search_fields = ('uf', 'codigo_municipio_ibge', 'nome_localidade')


@admin.register(AliquotaImpostoSeletivoVigencia)
class AliquotaImpostoSeletivoVigenciaAdmin(admin.ModelAdmin):
    list_display = (
        'descricao',
        'tipo_escopo',
        'ncm',
        'produto',
        'modalidade_calculo',
        'aliquota_ad_valorem',
        'valor_especifico_unidade',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
    )
    list_filter = ('tipo_escopo', 'modalidade_calculo', 'ativo')
    search_fields = ('descricao', 'ncm')


@admin.register(RegraReformaTributaria)
class RegraReformaTributariaAdmin(admin.ModelAdmin):
    list_display = (
        'nome',
        'direcao',
        'tipo_escopo',
        'ncm',
        'uf_destino',
        'cst',
        'classificacao_tributaria',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
    )
    list_filter = ('direcao', 'tipo_escopo', 'ativo', 'cst')
    search_fields = ('nome', 'codigo', 'ncm')


admin.site.register(RegraFiscal)
admin.site.register(CenarioFiscalEntrada)
admin.site.register(RegraFiscalEntrada)
admin.site.register(CenarioFiscalSaida)
admin.site.register(RegraFiscalSaida)
