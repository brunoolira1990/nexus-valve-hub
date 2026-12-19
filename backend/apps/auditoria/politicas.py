"""Allowlists e classificação de campos para o MVP de auditoria."""

from __future__ import annotations

# Campos com valor antes/depois permitido (não sensíveis).
CLIENTE_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'razao_social',
        'nome_fantasia',
        'ie',
        'ie_isento',
        'inscricao_municipal',
        'suframa',
        'limite_credito',
        'condicao_pagamento_texto',
        'quantidade_parcelas',
        'bloqueado',
        'ativo',
        'vendedor_padrao',
        'regime_tributario',
        'cnae',
        'transportadora_padrao_id',
        'ddd',
        'tipo_conta',
    }
)

# Campos na allowlist, mas sem valor bruto (somente {sensivel, alterado}).
CLIENTE_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'cnpj',
        'email',
        'email_nf',
        'telefone',
        'telefone_alternativo',
        'celular',
        'contato_responsavel',
        'logradouro',
        'numero',
        'complemento',
        'bairro',
        'cidade',
        'uf',
        'cep',
        'observacoes',
        'informacoes_complementares_nfe',
        'integracao_texto',
        'banco',
        'agencia',
        'conta',
    }
)

CLIENTE_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        'dias_parcelas',
        'contatos',
        'enderecos_entrega',
        'endereco_fiscal',
        'transportadora_padrao',
    }
)

CLIENTE_ALLOWLIST: frozenset[str] = CLIENTE_CAMPOS_VALOR | CLIENTE_CAMPOS_MASCARADOS

# Fornecedor: mesma separação do cliente — identidade e condição de pagamento têm
# valor; documentos, contato, endereço e dados bancários ficam mascarados.
FORNECEDOR_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'razao_social',
        'nome_fantasia',
        'ie',
        'inscricao_municipal',
        'suframa',
        'condicao_pagamento_texto',
        'quantidade_parcelas',
        'prazo_entrega',
        'transportadora_padrao_id',
        'ativo',
        'ddd',
        'tipo_conta',
        'cnae',
        'regime_tributario',
    }
)

FORNECEDOR_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'cnpj',
        'email',
        'email_nf',
        'telefone',
        'telefone_alternativo',
        'celular',
        'contato_responsavel',
        'logradouro',
        'numero',
        'complemento',
        'bairro',
        'cidade',
        'uf',
        'cep',
        'observacoes',
        'integracao_texto',
        'banco',
        'agencia',
        'conta',
    }
)

FORNECEDOR_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        # Derivada de condicao_pagamento_texto no validate(); duplicaria o diff.
        'dias_parcelas',
        'transportadora_padrao',
    }
)

FORNECEDOR_ALLOWLIST: frozenset[str] = FORNECEDOR_CAMPOS_VALOR | FORNECEDOR_CAMPOS_MASCARADOS

# Transportadora: além da identidade fiscal, a tabela de frete (placa e R$ km) tem valor.
TRANSPORTADORA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'razao_social',
        'nome_fantasia',
        'ie',
        'inscricao_municipal',
        'suframa',
        'placa_padrao',
        'uf_placa',
        'valor_km',
        'ativo',
        'ddd',
        'tipo_conta',
        'cnae',
        'regime_tributario',
    }
)

TRANSPORTADORA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'cnpj',
        'email',
        'email_nf',
        'telefone',
        'celular',
        'contato',
        'logradouro',
        'numero',
        'complemento',
        'bairro',
        'cidade',
        'uf',
        'cep',
        'observacoes',
        'integracao_texto',
        'banco',
        'agencia',
        'conta',
    }
)

TRANSPORTADORA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset({'id'})

TRANSPORTADORA_ALLOWLIST: frozenset[str] = (
    TRANSPORTADORA_CAMPOS_VALOR | TRANSPORTADORA_CAMPOS_MASCARADOS
)

PRODUTO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'codigo_completo',
        'descricao',
        'complemento_descricao',
        'unidade',
        'unidade_especifica',
        'ncm',
        'ncm_especifico',
        'modo_codigo',
        'figura',
        'sufixo',
        'schedule',
        'polegada_principal',
        'polegada_secundaria',
        'material',
        'material_ref_id',
        'tipo_peca',
        'pressao_nominal',
        'norma',
        'conexao',
        'familia_id',
        'tipo_fisico',
        'tipo_controle_unidade',
        'unidade_estoque',
        'unidade_venda_padrao',
        'unidade_compra_padrao',
        'unidade_fiscal',
        'dimensao_codigo',
        'dimensao_descricao',
    }
)

PRODUTO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'preco_custo',
        'preco_venda',
    }
)

PRODUTO_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        'estoque_minimo',
        'dimensoes_json',
        'od_mm',
        'espessura_mm',
        'comprimento_mm',
        'dim_espessura_mm',
        'dim_largura_mm',
        'dim_comprimento_mm',
        'dim_altura_mm',
        'dim_furo_mm',
        'dim_aba_mm',
        'peso_por_metro_kg',
        'peso_por_peca_kg',
        'peso_por_chapa_kg',
        'densidade',
        'comprimento_padrao_barra_m',
        'unidades_venda_permitidas',
        'unidades_compra_permitidas',
        'observacoes_conversao',
        'usa_conversao_dimensional',
        'controla_composicao_fisica',
        'tipo_composicao_fisica',
        'familia',
        'rosca_conexao',
        'rosca_conexao_id',
        'schedule_ref',
        'schedule_ref_id',
        'polegada_principal_ref',
        'polegada_principal_ref_id',
        'polegada_secundaria_ref',
        'polegada_secundaria_ref_id',
        'dim_aba_polegada_ref',
        'dim_aba_polegada_ref_id',
        'dim_espessura_polegada_ref',
        'dim_espessura_polegada_ref_id',
    }
)

PRODUTO_ALLOWLIST: frozenset[str] = PRODUTO_CAMPOS_VALOR | PRODUTO_CAMPOS_MASCARADOS

# Família/figura: o molde do código e a classificação técnica herdada pelo produto.
FAMILIA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'codigo_figura',
        'descricao_base',
        'tipo_regra_codigo',
        'categoria_produto',
        'tipo_dimensional',
        'separador_base_medidas',
        'ncm_padrao_id',
        'material_base_ref_id',
        'unidade_padrao',
        'material_base',
        'pressao_base',
        'norma_base',
        'conexao_base',
        'tipo_peca',
        'material_vedacao',
        'complemento_descricao_padrao',
        'ativo',
        'tipo_fisico',
        'tipo_controle_unidade',
        'unidade_estoque_padrao',
        'unidade_venda_padrao',
        'unidade_compra_padrao',
        'unidade_fiscal_padrao',
        'usa_conversao_dimensional',
        'controla_composicao_fisica',
        'tipo_composicao_fisica',
        'exige_certificado_qualidade',
    }
)

# Nenhum campo da família é sensível: pesos e observações ficam fora por serem
# ruído dimensional (mesma política do produto), não por sigilo.
FAMILIA_CAMPOS_MASCARADOS: frozenset[str] = frozenset()

FAMILIA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        # Derivadas de tipo_regra_codigo no save(): registrar as duas coisas seria diff duplicado.
        'usa_rosca_conexao',
        'usa_schedule',
        'usa_polegada_principal',
        'usa_polegada_secundaria',
        'peso_por_metro_kg',
        'peso_por_peca_kg',
        'peso_por_chapa_kg',
        'densidade',
        'comprimento_padrao_barra_m',
        'unidades_venda_permitidas',
        'unidades_compra_permitidas',
        'observacoes_conversao',
        'ncm_padrao',
        'material_base_ref',
    }
)

FAMILIA_ALLOWLIST: frozenset[str] = FAMILIA_CAMPOS_VALOR | FAMILIA_CAMPOS_MASCARADOS

# ---------------------------------------------------------------------------
# Documentos (Sprint 3.18 — rail do chatter nas telas de documento)
#
# Critério igual para todos os seis, para a allowlist ser auditável:
#   1. SOMENTE o cabeçalho do documento. Itens são outros modelos (ItemProposta,
#      ItemPedidoCompra, ItemNFeSaida...), sem chave em MODELOS_AUDITADOS.
#   2. FK entra na forma `campo_id` (inteiro). `capturar_snapshot` resolve `x_id`
#      antes de tentar o objeto; sem isso o diff gravaria o `__str__` da instância.
#   3. Excluídos: `id`; `criado_em`/`atualizado_em` (auto_now — muda em toda save());
#      JSON/Array (payload bruto ou derivado); `xml_*` (blob, e o bloqueio semântico
#      já pegaria o substring 'xml'); campos `*_por`/`numero_reservado_por` (FK de
#      usuário, já registrados como `ator` do próprio RegistroAuditoria); e os
#      carimbos de efeito (`efeitos_*`), que o sistema escreve, não o usuário.
#   4. Mascarados: texto livre digitado pelo usuário (observações, mensagens,
#      motivos) — mesma política de `observacoes` em cliente/fornecedor.
# ---------------------------------------------------------------------------

COTACAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'data',
        'prazo_resposta',
        'status',
        'proposta_id',
        'responsavel_id',
    }
)

COTACAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacao'})

COTACAO_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        'criado_em',
        'atualizado_em',
        # Forma objeto das FKs auditadas em _id.
        'proposta',
        'responsavel',
    }
)

COTACAO_ALLOWLIST: frozenset[str] = COTACAO_CAMPOS_VALOR | COTACAO_CAMPOS_MASCARADOS

PROPOSTA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'data',
        'validade',
        'validade_dias',
        'status',
        'operacao_fiscal',
        'usar_cenario_fiscal_saida',
        'cenario_fiscal_saida_id',
        'condicao_pagamento_texto',
        'quantidade_parcelas',
        'valor_total',
        'valor_frete',
        'frete_texto',
        'prazo_entrega_texto',
        'cliente_id',
        'oportunidade_id',
        'cliente_avulso_nome',
        'empresa_emitente_id',
        'uf_origem',
        'uf_destino_avulso',
        'vendedor',
        'vendedor_ref_id',
        'homologacao_fiscal_status',
    }
)

PROPOSTA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'mensagem_comercial',
        'observacoes_proposta',
        'referencia_cliente',
        'homologacao_fiscal_observacao',
        'motivo_recuperacao',
    }
)

PROPOSTA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        # Derivadas de condicao_pagamento_texto no validate(); duplicariam o diff.
        'dias_parcelas',
        'vencimentos_previstos',
        'homologacao_fiscal_resumo',
        'homologacao_fiscal_em',
        # Carimbos da recuperação: o evento já tem PropostaComercialHistorico próprio.
        'recuperada_em',
        'recuperada_por',
        'recuperada_por_id',
        'status_anterior_recuperacao',
        'cliente',
        'oportunidade',
        'empresa_emitente',
        'vendedor_ref',
        'cenario_fiscal_saida',
    }
)

PROPOSTA_ALLOWLIST: frozenset[str] = PROPOSTA_CAMPOS_VALOR | PROPOSTA_CAMPOS_MASCARADOS

PEDIDO_VENDA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'data',
        'status',
        'condicao_pagamento_texto',
        'quantidade_parcelas',
        'valor_total',
        'valor_frete',
        'desconto_cabecalho_tipo',
        'desconto_cabecalho',
        'vendedor',
        'vendedor_ref_id',
        'prazo_entrega',
        'prazo_entrega_texto',
        'pedido_cliente_numero',
        'cliente_id',
        'empresa_emitente_id',
        'proposta_id',
    }
)

PEDIDO_VENDA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {'observacoes_comerciais', 'observacoes_internas', 'pedido_cliente_observacao'}
)

PEDIDO_VENDA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        'dias_parcelas',
        'vencimentos_previstos',
        # Snapshot do wizard de conversão (JSON): reescrito por fluxo, não pelo usuário.
        'snapshot_conversao',
        'cliente',
        'empresa_emitente',
        'vendedor_ref',
        'proposta',
    }
)

PEDIDO_VENDA_ALLOWLIST: frozenset[str] = (
    PEDIDO_VENDA_CAMPOS_VALOR | PEDIDO_VENDA_CAMPOS_MASCARADOS
)

PEDIDO_COMPRA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'data',
        'status',
        'condicao_pagamento_texto',
        'quantidade_parcelas',
        'valor_total',
        'prazo_entrega_texto',
        'data_prevista_entrega',
        'desconto_cabecalho_tipo',
        'desconto_cabecalho',
        'fornecedor_id',
    }
)

PEDIDO_COMPRA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})

PEDIDO_COMPRA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {'id', 'dias_parcelas', 'vencimentos_previstos', 'fornecedor'}
)

PEDIDO_COMPRA_ALLOWLIST: frozenset[str] = (
    PEDIDO_COMPRA_CAMPOS_VALOR | PEDIDO_COMPRA_CAMPOS_MASCARADOS
)

NFE_SAIDA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'data',
        'valor_total',
        'status',
        'status_conferencia',
        'status_emissao_sefaz',
        'fin_nfe',
        'modo_atendimento_estoque',
        'condicao_pagamento_texto',
        'quantidade_parcelas',
        'valor_frete',
        'modalidade_frete',
        'quantidade_volumes',
        'peso_bruto',
        'peso_liquido',
        'especie_volumes',
        'marca_volumes',
        'numeracao_volumes',
        'placa_veiculo',
        'uf_veiculo',
        'ind_final',
        'ind_pres',
        'ambiente_emissao',
        'serie_nfe',
        'numero_nfe',
        'chave_acesso',
        'tipo_emissao',
        'pedido_cliente_numero',
        'indicadores_fiscais_confirmados',
        'conferencia_validada_em',
        'conferencia_marcada_pronta_em',
        'cstat_autorizacao',
        'protocolo_autorizacao',
        'autorizada_em',
        'cancelada_em',
        'cliente_id',
        'fornecedor_id',
        'transportadora_id',
        'empresa_emitente_id',
        'pedido_venda_id',
        'faturamento_pedido_venda_id',
        'chave_nfe_referenciada',
    }
)

NFE_SAIDA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'observacoes_nfe',
        'informacoes_adicionais',
        'observacoes_internas',
        'informacoes_fisco',
        'pedido_cliente_observacao',
        'observacao_origem',
        'motivo_cancelamento',
        'motivo_autorizacao',
        'xmotivo_lote',
        'conferencia_ultima_mensagem',
    }
)

NFE_SAIDA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        'dias_parcelas',
        'vencimentos_finais',
        'titulos_receber',
        'codigo_numerico',
        'digito_verificador',
        'recibo_lote',
        'cstat_lote',
        'chave_acesso_preliminar',
        'serie_fiscal_preliminar',
        'numero_fiscal_preliminar',
        'xml_preliminar_gerado_em',
        'numero_reservado_em',
        'numero_reservado_por',
        'numero_reservado_por_id',
        'conferencia_validada_por',
        'conferencia_validada_por_id',
        'conferencia_marcada_pronta_por',
        'conferencia_marcada_pronta_por_id',
        'cancelada_por',
        'cancelada_por_id',
        'efeitos_autorizacao_aplicados_em',
        'efeitos_cancelamento_aplicados_em',
        'efeitos_cancelamento_por',
        'efeitos_cancelamento_por_id',
        'nfe_entrada_conferencia_origem',
        'cliente',
        'fornecedor',
        'transportadora',
        'empresa_emitente',
        'pedido_venda',
        'faturamento_pedido_venda',
    }
    # Blob de XML: listados por prefixo porque o nome é muitos e o bloqueio semântico
    # já os impediria de gravar valor; manter explícito evita surpresa ao ler a policy.
    | frozenset(
        {
            'xml_preliminar',
            'xml_assinado',
            'xml_envio',
            'xml_retorno',
            'xml_autorizado',
            'xml_retorno_lote',
            'xml_protocolo',
            'xml_nfe_gerado',
            'xml_envio_lote',
        }
    )
)

NFE_SAIDA_ALLOWLIST: frozenset[str] = NFE_SAIDA_CAMPOS_VALOR | NFE_SAIDA_CAMPOS_MASCARADOS

NFE_ENTRADA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'serie',
        'chave_acesso',
        'data',
        'valor_total',
        'tipo_origem',
        'status_operacional',
        'status_emissao_sefaz',
        'ambiente_emissao',
        'fin_nfe',
        'nat_op',
        'serie_nfe',
        'numero_nfe',
        'chave_nfe_referenciada',
        'cstat_autorizacao',
        'protocolo_autorizacao',
        'autorizada_em',
        'importado_em',
        'fornecedor_id',
        'empresa_emitente_id',
        'cliente_destinatario_id',
        'pedido_compra_id',
        'cte_id',
        'nfe_saida_origem_id',
        'nfe_saida_historica_origem_id',
    }
)

NFE_ENTRADA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {'motivo_autorizacao', 'xmotivo_lote'}
)

NFE_ENTRADA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'id',
        # Corpo do documento importado: JSON por linha, reescrito em lote na importação.
        'emit_json',
        'dest_json',
        'itens_json',
        # Contém o substring 'arquivo' do bloqueio semântico; inofensivo, mas ruído.
        'nome_arquivo',
        'codigo_numerico',
        'digito_verificador',
        'recibo_lote',
        'cstat_lote',
        'numero_reservado_em',
        'numero_reservado_por',
        'numero_reservado_por_id',
        'efeitos_devolucao_aplicados_em',
        'efeitos_devolucao_por',
        'efeitos_devolucao_por_id',
        'fornecedor',
        'empresa_emitente',
        'cliente_destinatario',
        'pedido_compra',
        'cte',
        'nfe_saida_origem',
        'nfe_saida_historica_origem',
    }
    | frozenset(
        {
            'xml_importado',
            'xml_nfe_gerado',
            'xml_assinado',
            'xml_envio',
            'xml_retorno',
            'xml_autorizado',
            'xml_retorno_lote',
            'xml_protocolo',
            'xml_envio_lote',
        }
    )
)

NFE_ENTRADA_ALLOWLIST: frozenset[str] = (
    NFE_ENTRADA_CAMPOS_VALOR | NFE_ENTRADA_CAMPOS_MASCARADOS
)

# ---------------------------------------------------------------------------
# Entrada de terceiros (Fase 1 do redesenho): os três documentos que o Chatter
# vai passar a exibir. Modelagem espelhando NFE_ENTRADA: corpo JSON e XML ficam
# fora da allowlist (são reescritos em lote na importação e inchariam o diff);
# os campos de decisão operacional (status, *_por_id, *_em) entram.
# ---------------------------------------------------------------------------

NFE_ENTRADA_HISTORICA_IMPORTADA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'chave_acesso',
        'numero',
        'serie',
        'modelo',
        'dh_emissao',
        'tp_amb',
        'tp_nf',
        'nat_op',
        'versao_layout',
        'cstat',
        'protocolo',
        'valor_produtos',
        'valor_total_nf',
        'v_frete',
        'v_seg',
        'v_desc',
        'v_outro',
        'papel_empresa_no_documento',
        'importada',
        'origem_externa',
        'historica',
        'empresa_destinataria_id',
        'fornecedor_emitente_id',
        'importado_em',
    }
)

NFE_ENTRADA_HISTORICA_IMPORTADA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {'xmotivo'}
)

NFE_ENTRADA_HISTORICA_IMPORTADA_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'emit_json',
        'dest_json',
        'totais_json',
        'reforma_e_outros_json',
        'prot_json',
        'nome_arquivo',
        'xml_conteudo',
    }
)

NFE_ENTRADA_HISTORICA_IMPORTADA_ALLOWLIST: frozenset[str] = (
    NFE_ENTRADA_HISTORICA_IMPORTADA_CAMPOS_VALOR
    | NFE_ENTRADA_HISTORICA_IMPORTADA_CAMPOS_MASCARADOS
)

NFE_ENTRADA_CONFERENCIA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'status',
        'divergencias_aceitas',
        'preparado_em',
        'estoque_aplicado_em',
        'estoque_aplicado_por_id',
        'pedido_baixa_aplicado_em',
        'pedido_baixa_aplicado_por_id',
        'data_entrada',
        'nf_entrada_historica_id',
        'pedido_compra_id',
    }
)

NFE_ENTRADA_CONFERENCIA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'observacao_divergencias',
        'estoque_aplicado_observacao',
    }
)

NFE_ENTRADA_CONFERENCIA_ALLOWLIST: frozenset[str] = (
    NFE_ENTRADA_CONFERENCIA_CAMPOS_VALOR | NFE_ENTRADA_CONFERENCIA_CAMPOS_MASCARADOS
)

CTE_HISTORICO_IMPORTADO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'chave_acesso',
        'numero',
        'serie',
        'modelo',
        'dh_emissao',
        'tp_amb',
        'nat_op',
        'cfop',
        'versao_layout',
        'cstat',
        'protocolo',
        'cancelado',
        'status_documento',
        'data_cancelamento',
        'protocolo_cancelamento',
        'valor_total_servico',
        'valor_receber',
        'icms_base',
        'icms_aliquota',
        'icms_valor',
        'modal',
        'tipo_servico',
        'municipio_inicio',
        'uf_inicio',
        'municipio_fim',
        'uf_fim',
        'papel_empresa_no_documento',
        'status_conferencia',
        'conferido_em',
        'conferido_por_id',
        'apto_operacional',
        'ignorado_operacionalmente',
        'rateado_em',
        'rateado_por_id',
        'situacao_financeira_frete',
        'situacao_financeira_em',
        'situacao_financeira_por_id',
        'transportadora_id',
        'empresa_tomadora_id',
        'empresa_destinataria_id',
        'empresa_recebedora_id',
        'fornecedor_remetente_id',
        'importado_em',
    }
)

CTE_HISTORICO_IMPORTADO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'xmotivo',
        'motivo_cancelamento',
        'observacao_conferencia',
        'divergencia_motivo',
        'situacao_financeira_obs',
    }
)

CTE_HISTORICO_IMPORTADO_CAMPOS_EXCLUIDOS: frozenset[str] = frozenset(
    {
        'emit_json',
        'rem_json',
        'dest_json',
        'exped_json',
        'receb_json',
        'tomador_json',
        'totais_json',
        'imposto_json',
        'prot_json',
        'reforma_e_outros_json',
        'componentes_frete_json',
        'chaves_nfe_vinculadas',
        'rateio_frete_json',
        'checklist_conferencia_json',
        'nome_arquivo',
        'xml_conteudo',
    }
)

CTE_HISTORICO_IMPORTADO_ALLOWLIST: frozenset[str] = (
    CTE_HISTORICO_IMPORTADO_CAMPOS_VALOR | CTE_HISTORICO_IMPORTADO_CAMPOS_MASCARADOS
)

# Representação Comercial (Etapa 1): cadastros de representadas e contratos versionados.
EMPRESA_REPRESENTADA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'razao_social',
        'nome_fantasia',
        'ie',
        'inscricao_municipal',
        'cnae',
        'regime_tributario',
        'codigo_municipio_ibge',
        'uf',
        'fornecedor_vinculado_id',
        'cliente_faturamento_id',
        'ativo',
    }
)

EMPRESA_REPRESENTADA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'cnpj',
        'logradouro',
        'numero',
        'complemento',
        'bairro',
        'cidade',
        'cep',
        'telefone',
        'telefone_alternativo',
        'email_comercial',
        'email_financeiro',
        'email_fiscal',
        'contato_responsavel',
        'observacoes',
    }
)

EMPRESA_REPRESENTADA_ALLOWLIST: frozenset[str] = (
    EMPRESA_REPRESENTADA_CAMPOS_VALOR | EMPRESA_REPRESENTADA_CAMPOS_MASCARADOS
)

CONTRATO_REPRESENTACAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'empresa_id',
        'representada_id',
        'titulo',
        'status',
    }
)

CONTRATO_REPRESENTACAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'observacoes',
    }
)

CONTRATO_REPRESENTACAO_ALLOWLIST: frozenset[str] = (
    CONTRATO_REPRESENTACAO_CAMPOS_VALOR | CONTRATO_REPRESENTACAO_CAMPOS_MASCARADOS
)

CONTRATO_REPRESENTACAO_VERSAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'contrato_id',
        'versao',
        'vigencia_inicio',
        'vigencia_fim',
        'status',
        'tomador_nfse_modo',
        'tomador_custom_razao_social',
        'tomador_custom_im',
        'tomador_custom_cliente_erp_id',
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
        'regra_estorno_devolucao',
        'regra_cancelamento_pos_fechamento',
        'exige_nfse_para_pagamento',
        'ativado_em',
        'ativado_por_id',
        'encerrado_em',
        'encerrado_por_id',
    }
)

CONTRATO_REPRESENTACAO_VERSAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'tomador_custom_cnpj',
        'tomador_custom_email_fiscal',
        'observacoes',
    }
)

CONTRATO_REPRESENTACAO_VERSAO_ALLOWLIST: frozenset[str] = (
    CONTRATO_REPRESENTACAO_VERSAO_CAMPOS_VALOR | CONTRATO_REPRESENTACAO_VERSAO_CAMPOS_MASCARADOS
)

PEDIDO_REPRESENTACAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'empresa_id',
        'representada_id',
        'contrato_versao_id',
        'cliente_id',
        'vendedor_id',
        'colaborador_responsavel_id',
        'numero_pedido_cliente',
        'numero_pedido_representada',
        'data_emissao',
        'previsao_faturamento',
        'condicao_pagamento_texto',
        'valor_total_estimado',
        'valor_faturado_acumulado',
        'valor_cancelado_devolvido',
        'status',
        'enviado_em',
        'confirmado_em',
        'cancelado_em',
        'encerrado_em',
    }
)

PEDIDO_REPRESENTACAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'motivo_cancelamento',
        'observacoes',
    }
)

PEDIDO_REPRESENTACAO_ALLOWLIST: frozenset[str] = (
    PEDIDO_REPRESENTACAO_CAMPOS_VALOR | PEDIDO_REPRESENTACAO_CAMPOS_MASCARADOS
)

# Representação Comercial (Etapa 3): documentos de terceiros e 3 domínios de eventos.
DOCUMENTO_TERCEIRO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
        'representada_id',
        'cliente_id',
        'tipo_documento',
        'chave_acesso',
        'numero',
        'serie',
        'modelo',
        'data_emissao',
        'finalidade_nfe',
        'chave_referenciada',
        'documento_referenciado_id',
        'razao_emitente',
        'razao_destinatario',
        'v_prod',
        'v_nf',
        'v_ipi',
        'v_icms',
        'v_icms_st',
        'status_fiscal',
        'status_validacao_operacional',
        'excecao_categoria',
        'excecao_autorizada_por_id',
        'excecao_autorizada_em',
        'status_vinculacao',
        'valor_vinculado_total',
    }
)

DOCUMENTO_TERCEIRO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'cnpj_emitente',
        'cnpj_destinatario',
        'excecao_justificativa',
        'observacoes',
    }
)

DOCUMENTO_TERCEIRO_ALLOWLIST: frozenset[str] = (
    DOCUMENTO_TERCEIRO_CAMPOS_VALOR | DOCUMENTO_TERCEIRO_CAMPOS_MASCARADOS
)

EVENTO_FISCAL_TERCEIRO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'documento_id',
        'documento_correlato_id',
        'tipo_evento_fiscal',
        'codigo_tp_evento',
        'protocolo_evento',
        'sequencial_evento',
        'data_evento',
        'descricao_oficial',
        'valor_impacto_fiscal',
        'processado_comissao',
    }
)

EVENTO_FISCAL_TERCEIRO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {'justificativa_sefaz'}
)

EVENTO_FISCAL_TERCEIRO_ALLOWLIST: frozenset[str] = (
    EVENTO_FISCAL_TERCEIRO_CAMPOS_VALOR | EVENTO_FISCAL_TERCEIRO_CAMPOS_MASCARADOS
)

EVENTO_COMERCIAL_REP_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
        'representada_id',
        'pedido_id',
        'documento_id',
        'vinculo_faturamento_id',
        'tipo_evento_comercial',
        'categoria_motivo',
        'valor_base_impacto',
        'valor_comissao_impacto',
        'status',
        'aprovado_por_id',
        'aprovado_em',
    }
)

EVENTO_COMERCIAL_REP_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'justificativa',
        'motivo_decisao',
    }
)

EVENTO_COMERCIAL_REP_ALLOWLIST: frozenset[str] = (
    EVENTO_COMERCIAL_REP_CAMPOS_VALOR | EVENTO_COMERCIAL_REP_CAMPOS_MASCARADOS
)

EVENTO_FINANCEIRO_REP_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
        'representada_id',
        'documento_id',
        'numero_parcela_duplicata',
        'vencimento_duplicata',
        'tipo_evento_financeiro',
        'data_evento_financeiro',
        'valor_parcela_original',
        'valor_liquidado',
        'processado_comissao',
        'estornado',
        'evento_origem_id',
    }
)

EVENTO_FINANCEIRO_REP_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'referencia_comprovante',
        'observacoes',
        'motivo_estorno',
    }
)

EVENTO_FINANCEIRO_REP_ALLOWLIST: frozenset[str] = (
    EVENTO_FINANCEIRO_REP_CAMPOS_VALOR | EVENTO_FINANCEIRO_REP_CAMPOS_MASCARADOS
)

# Representação Comercial (Etapa 4): lançamentos e fechamentos periódicos de comissão.
LANCAMENTO_COMISSAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
        'representada_id',
        'contrato_versao_id',
        'pedido_id',
        'documento_id',
        'vinculo_faturamento_id',
        'evento_fiscal_id',
        'evento_comercial_id',
        'evento_financeiro_id',
        'tipo_lancamento',
        'competencia_referencia',
        'valor_base_calculo',
        'aliquota_aplicada',
        'valor_comissao',
        'sinal',
        'status',
    }
)

LANCAMENTO_COMISSAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})

LANCAMENTO_COMISSAO_ALLOWLIST: frozenset[str] = (
    LANCAMENTO_COMISSAO_CAMPOS_VALOR | LANCAMENTO_COMISSAO_CAMPOS_MASCARADOS
)

FECHAMENTO_COMISSAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'empresa_id',
        'representada_id',
        'contrato_versao_id',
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
        'versao_fechamento',
        'aprovado_em',
        'aprovado_por_id',
        'enviado_em',
        'fechado_em',
        'fechado_por_id',
        'reaberto_em',
        'reaberto_por_id',
    }
)

FECHAMENTO_COMISSAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'motivo_contestacao',
        'motivo_reabertura',
        'observacoes',
    }
)

FECHAMENTO_COMISSAO_ALLOWLIST: frozenset[str] = (
    FECHAMENTO_COMISSAO_CAMPOS_VALOR | FECHAMENTO_COMISSAO_CAMPOS_MASCARADOS
)

# Representação Comercial (Etapa 5): parametrização tributária e NFS-e de comissões.
PARAMETRO_TRIBUTARIO_REP_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
        'representada_id',
        'descricao',
        'regime_tributario',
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
    }
)

PARAMETRO_TRIBUTARIO_REP_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})

PARAMETRO_TRIBUTARIO_REP_ALLOWLIST: frozenset[str] = (
    PARAMETRO_TRIBUTARIO_REP_CAMPOS_VALOR | PARAMETRO_TRIBUTARIO_REP_CAMPOS_MASCARADOS
)

CONFIG_NFSE_EMPRESA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
        'provedor_nfse',
        'ambiente',
        'padrao_layout',
        'codigo_municipio_ibge',
        'inscricao_municipal_prestador',
        'usa_controle_rps_dps',
        'serie_rps',
        'proximo_numero_rps',
        'ativo',
    }
)

CONFIG_NFSE_EMPRESA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {'template_discriminacao_padrao'}
)

CONFIG_NFSE_EMPRESA_ALLOWLIST: frozenset[str] = (
    CONFIG_NFSE_EMPRESA_CAMPOS_VALOR | CONFIG_NFSE_EMPRESA_CAMPOS_MASCARADOS
)

NFSE_COMISSAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
        'representada_id',
        'fechamento_id',
        'parametro_tributario_id',
        'nfse_substituida_id',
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
        'tomador_im',
        'codigo_servico_lc116',
        'codigo_nbs',
        'valor_servicos',
        'valor_deducoes',
        'base_calculo_iss',
        'aliquota_iss',
        'valor_iss',
        'iss_retido',
        'valor_irrf_retido',
        'valor_pis_retido',
        'valor_cofins_retido',
        'valor_csll_retido',
        'valor_inss_retido',
        'total_retencoes',
        'valor_ibs_estimado',
        'valor_cbs_estimado',
        'valor_liquido_nfse',
        'status',
        'cancelada_em',
        'cancelada_por_id',
    }
)

NFSE_COMISSAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'tomador_cnpj',
        'tomador_email',
        'discriminacao_servicos',
        'motivo_cancelamento',
        'observacoes',
    }
)

NFSE_COMISSAO_ALLOWLIST: frozenset[str] = (
    NFSE_COMISSAO_CAMPOS_VALOR | NFSE_COMISSAO_CAMPOS_MASCARADOS
)

CONTA_RECEBER_COMISSAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'numero',
        'empresa_id',
        'representada_id',
        'fechamento_id',
        'nfse_id',
        'numero_parcela',
        'pagador_modo',
        'pagador_razao_social',
        'pagador_cliente_erp_id',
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
        'titulo_financeiro_erp_id',
        'sincronizado_financeiro_em',
        'cancelada_em',
        'cancelada_por_id',
    }
)

CONTA_RECEBER_COMISSAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'pagador_cnpj',
        'motivo_cancelamento',
        'observacoes',
    }
)

CONTA_RECEBER_COMISSAO_ALLOWLIST: frozenset[str] = (
    CONTA_RECEBER_COMISSAO_CAMPOS_VALOR | CONTA_RECEBER_COMISSAO_CAMPOS_MASCARADOS
)

# Reforma Tributária 2027+ (Etapa 1): vigências, catálogos oficiais, alíquotas e regras estruturadas.
ALIQUOTA_ICMS_UF_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'uf',
        'alias',
        'aliquota_interna',
        'aliquota_interestadual',
        'aliquota_fcp',
        'usa_base_dupla',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
    }
)
ALIQUOTA_ICMS_UF_CAMPOS_MASCARADOS: frozenset[str] = frozenset()
ALIQUOTA_ICMS_UF_ALLOWLIST: frozenset[str] = (
    ALIQUOTA_ICMS_UF_CAMPOS_VALOR | ALIQUOTA_ICMS_UF_CAMPOS_MASCARADOS
)

CATALOGO_CST_IBS_CBS_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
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
    }
)
CATALOGO_CST_IBS_CBS_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
CATALOGO_CST_IBS_CBS_ALLOWLIST: frozenset[str] = (
    CATALOGO_CST_IBS_CBS_CAMPOS_VALOR | CATALOGO_CST_IBS_CBS_CAMPOS_MASCARADOS
)

CATALOGO_CCLASS_TRIB_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'cst_id',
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
    }
)
CATALOGO_CCLASS_TRIB_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
CATALOGO_CCLASS_TRIB_ALLOWLIST: frozenset[str] = (
    CATALOGO_CCLASS_TRIB_CAMPOS_VALOR | CATALOGO_CCLASS_TRIB_CAMPOS_MASCARADOS
)

CALENDARIO_TRANSICAO_REFORMA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'empresa_id',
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
        'ativo',
        'fundamento_legal',
    }
)
CALENDARIO_TRANSICAO_REFORMA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
CALENDARIO_TRANSICAO_REFORMA_ALLOWLIST: frozenset[str] = (
    CALENDARIO_TRANSICAO_REFORMA_CAMPOS_VALOR | CALENDARIO_TRANSICAO_REFORMA_CAMPOS_MASCARADOS
)

ALIQUOTA_IBS_CBS_VIGENCIA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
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
    }
)
ALIQUOTA_IBS_CBS_VIGENCIA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
ALIQUOTA_IBS_CBS_VIGENCIA_ALLOWLIST: frozenset[str] = (
    ALIQUOTA_IBS_CBS_VIGENCIA_CAMPOS_VALOR | ALIQUOTA_IBS_CBS_VIGENCIA_CAMPOS_MASCARADOS
)

ALIQUOTA_IS_VIGENCIA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'descricao',
        'tipo_escopo',
        'ncm',
        'produto_id',
        'modalidade_calculo',
        'aliquota_ad_valorem',
        'valor_especifico_unidade',
        'unidade_tributavel',
        'vigencia_inicio',
        'vigencia_fim',
        'ativo',
        'fundamento_legal',
    }
)
ALIQUOTA_IS_VIGENCIA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
ALIQUOTA_IS_VIGENCIA_ALLOWLIST: frozenset[str] = (
    ALIQUOTA_IS_VIGENCIA_CAMPOS_VALOR | ALIQUOTA_IS_VIGENCIA_CAMPOS_MASCARADOS
)

REGRA_REFORMA_TRIBUTARIA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'nome',
        'codigo',
        'empresa_id',
        'direcao',
        'regra_saida_id',
        'regra_entrada_id',
        'tipo_escopo',
        'ncm',
        'produto_id',
        'uf_origem',
        'uf_destino',
        'codigo_municipio_destino_ibge',
        'regime_tributario',
        'tipo_operacao',
        'cst_id',
        'classificacao_tributaria_id',
        'aliquota_is_id',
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
    }
)
REGRA_REFORMA_TRIBUTARIA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
REGRA_REFORMA_TRIBUTARIA_ALLOWLIST: frozenset[str] = (
    REGRA_REFORMA_TRIBUTARIA_CAMPOS_VALOR | REGRA_REFORMA_TRIBUTARIA_CAMPOS_MASCARADOS
)

REGRA_FISCAL_SAIDA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'cenario_id',
        'escopo_id',
        'nome',
        'codigo',
        'ativo',
        'prioridade',
        'vigencia_inicio',
        'vigencia_fim',
        'uf_origem',
        'uf_destino',
        'destinatario_contribuinte',
        'consumidor_final',
        'cfop_venda',
        'cfop_venda_st',
        'tipo_operacao',
        'cst_icms',
        'csosn',
        'aliquota_icms',
        'cst_pis',
        'aliquota_pis',
        'cst_cofins',
        'aliquota_cofins',
    }
)
REGRA_FISCAL_SAIDA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
REGRA_FISCAL_SAIDA_ALLOWLIST: frozenset[str] = (
    REGRA_FISCAL_SAIDA_CAMPOS_VALOR | REGRA_FISCAL_SAIDA_CAMPOS_MASCARADOS
)

REGRA_FISCAL_ENTRADA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'cenario_id',
        'escopo_id',
        'nome',
        'codigo',
        'ativo',
        'prioridade',
        'vigencia_inicio',
        'vigencia_fim',
        'cfop_origem',
        'cfop_entrada',
        'uf_origem',
        'uf_destino',
        'tipo_operacao_fiscal',
        'cst_icms_esperado',
        'csosn_esperado',
        'aliquota_icms',
    }
)
REGRA_FISCAL_ENTRADA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
REGRA_FISCAL_ENTRADA_ALLOWLIST: frozenset[str] = (
    REGRA_FISCAL_ENTRADA_CAMPOS_VALOR | REGRA_FISCAL_ENTRADA_CAMPOS_MASCARADOS
)

# Expedição / Logística (Fase 1B.1): dados operacionais com valor; PII de motorista e notas livres mascarados.
EXPEDICAO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'codigo',
        'tipo_operacao',
        'status',
        'cliente_id',
        'fornecedor_id',
        'transportadora_id',
        'motorista_nome',
        'placa_veiculo',
        'volumes',
        'peso_bruto',
        'peso_liquido',
        'data_prevista_retirada',
        'data_prevista_entrega',
        'data_hora_retirada_real',
        'data_hora_entrega_real',
        'pedido_venda_id',
        'pedido_compra_id',
        'faturamento_id',
        'nfe_saida_id',
        'alocacao_atendimento_id',
        'nfe_entrada_id',
        'cte_entrada_id',
        'recebedor_nome',
        'canhoto_registrado_em',
    }
)
EXPEDICAO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'motorista_documento',
        'telefone_motorista',
        'observacoes',
        'ocorrencia_descricao',
        'recebedor_documento',
        'canhoto_observacao',
    }
)
EXPEDICAO_ALLOWLIST: frozenset[str] = EXPEDICAO_CAMPOS_VALOR | EXPEDICAO_CAMPOS_MASCARADOS

# Financeiro (Etapa 5, item 4): valores, datas, status e vínculos têm valor
# antes/depois — é o dado central da auditoria financeira. Mascarados: texto
# livre digitado pelo usuário (observações, motivos, descrição), dados
# bancários da conta (agência/conta, mesma política do fornecedor) e o texto
# bruto do extrato (descrição/documento/fitid/nome do arquivo podem carregar
# nome/documento de terceiros). Excluídos: id, criado_em/atualizado_em e os
# FKs de usuário *_por (o ator já vai no próprio RegistroAuditoria).
CONTA_FINANCEIRA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'nome',
        'tipo',
        'banco',
        'saldo_inicial',
        'data_saldo_inicial',
        'ativo',
    }
)
CONTA_FINANCEIRA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'agencia',
        'conta',
        'observacoes',
    }
)
CONTA_FINANCEIRA_ALLOWLIST: frozenset[str] = (
    CONTA_FINANCEIRA_CAMPOS_VALOR | CONTA_FINANCEIRA_CAMPOS_MASCARADOS
)

CATEGORIA_FINANCEIRA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'nome',
        'tipo',
        'grupo_dre',
        'categoria_pai_id',
        'ativo',
    }
)
CATEGORIA_FINANCEIRA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
CATEGORIA_FINANCEIRA_ALLOWLIST: frozenset[str] = (
    CATEGORIA_FINANCEIRA_CAMPOS_VALOR | CATEGORIA_FINANCEIRA_CAMPOS_MASCARADOS
)

CENTRO_CUSTO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'nome',
        'ativo',
    }
)
CENTRO_CUSTO_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
CENTRO_CUSTO_ALLOWLIST: frozenset[str] = (
    CENTRO_CUSTO_CAMPOS_VALOR | CENTRO_CUSTO_CAMPOS_MASCARADOS
)

TITULO_FINANCEIRO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'tipo',
        'numero',
        'cliente_id',
        'fornecedor_id',
        'tipo_lancamento',
        'competencia',
        'tipo_tributo',
        'periodo_apuracao',
        'numero_guia',
        'codigo_receita',
        'documento_origem',
        'origem_tipo',
        'origem_id',
        'origem_numero',
        'origem_data',
        'data_emissao',
        'data_vencimento',
        'valor_original',
        'valor_aberto',
        'valor_baixado',
        'status',
        'forma_pagamento_prevista_codigo',
        'conta_financeira_prevista_id',
        'categoria_id',
        'centro_custo_id',
        'cancelado',
        'cancelado_em',
    }
)
TITULO_FINANCEIRO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'descricao',
        'origem_descricao',
        'observacoes',
        'motivo_cancelamento',
    }
)
TITULO_FINANCEIRO_ALLOWLIST: frozenset[str] = (
    TITULO_FINANCEIRO_CAMPOS_VALOR | TITULO_FINANCEIRO_CAMPOS_MASCARADOS
)

PARCELA_FINANCEIRA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'titulo_id',
        'numero_parcela',
        'data_vencimento',
        'valor_original',
        'valor_aberto',
        'valor_baixado',
        'status',
    }
)
PARCELA_FINANCEIRA_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
PARCELA_FINANCEIRA_ALLOWLIST: frozenset[str] = (
    PARCELA_FINANCEIRA_CAMPOS_VALOR | PARCELA_FINANCEIRA_CAMPOS_MASCARADOS
)

CREDITO_FINANCEIRO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'tipo',
        'cliente_id',
        'fornecedor_id',
        'valor_original',
        'valor_utilizado',
        'saldo',
        'status',
        'origem_tipo',
        'origem_numero',
        'data_credito',
        'cancelado',
        'cancelado_em',
    }
)
CREDITO_FINANCEIRO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'origem_descricao',
        'motivo',
        'observacoes',
        'motivo_cancelamento',
    }
)
CREDITO_FINANCEIRO_ALLOWLIST: frozenset[str] = (
    CREDITO_FINANCEIRO_CAMPOS_VALOR | CREDITO_FINANCEIRO_CAMPOS_MASCARADOS
)

BAIXA_FINANCEIRA_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'titulo_id',
        'parcela_id',
        'credito_id',
        'tipo_movimento',
        'forma_pagamento_codigo',
        'data_baixa',
        'valor',
        'conta_financeira_id',
        'juros',
        'multa',
        'desconto',
        'tarifa',
        'estornada',
        'estornada_em',
    }
)
BAIXA_FINANCEIRA_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'observacoes',
        'motivo_estorno',
    }
)
BAIXA_FINANCEIRA_ALLOWLIST: frozenset[str] = (
    BAIXA_FINANCEIRA_CAMPOS_VALOR | BAIXA_FINANCEIRA_CAMPOS_MASCARADOS
)

RATEIO_FINANCEIRO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'titulo_id',
        'categoria_id',
        'centro_custo_id',
        'percentual',
        'valor',
        'ordem',
    }
)
RATEIO_FINANCEIRO_CAMPOS_MASCARADOS: frozenset[str] = frozenset()
RATEIO_FINANCEIRO_ALLOWLIST: frozenset[str] = (
    RATEIO_FINANCEIRO_CAMPOS_VALOR | RATEIO_FINANCEIRO_CAMPOS_MASCARADOS
)

EXTRATO_BANCARIO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'conta_financeira_id',
        'formato',
        'status',
    }
)
EXTRATO_BANCARIO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'arquivo_nome',
        'observacoes',
    }
)
EXTRATO_BANCARIO_ALLOWLIST: frozenset[str] = (
    EXTRATO_BANCARIO_CAMPOS_VALOR | EXTRATO_BANCARIO_CAMPOS_MASCARADOS
)

LANCAMENTO_EXTRATO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'extrato_id',
        'data',
        'valor',
        'tipo',
        'status',
        'resolvido_em',
    }
)
LANCAMENTO_EXTRATO_CAMPOS_MASCARADOS: frozenset[str] = frozenset(
    {
        'descricao',
        'documento',
        'fitid',
        'motivo_resolucao',
    }
)
LANCAMENTO_EXTRATO_ALLOWLIST: frozenset[str] = (
    LANCAMENTO_EXTRATO_CAMPOS_VALOR | LANCAMENTO_EXTRATO_CAMPOS_MASCARADOS
)

CONCILIACAO_VINCULO_CAMPOS_VALOR: frozenset[str] = frozenset(
    {
        'lancamento_id',
        'baixa_id',
        'tipo',
        'categoria_id',
        'centro_custo_id',
    }
)
CONCILIACAO_VINCULO_CAMPOS_MASCARADOS: frozenset[str] = frozenset({'observacoes'})
CONCILIACAO_VINCULO_ALLOWLIST: frozenset[str] = (
    CONCILIACAO_VINCULO_CAMPOS_VALOR | CONCILIACAO_VINCULO_CAMPOS_MASCARADOS
)

# Bloqueio semântico obrigatório (nunca armazenar valor).
CAMPOS_BLOQUEADOS_SEMPRE: frozenset[str] = frozenset(
    {
        'password',
        'senha',
        'token',
        'secret',
        'certificado',
        'chave_privada',
        'private_key',
        'xml',
        'pdf',
        'arquivo',
        'credencial',
        'credential',
    }
)

STRING_MAX_LEN = 500
