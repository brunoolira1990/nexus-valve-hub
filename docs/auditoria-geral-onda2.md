# Auditoria geral dos demais módulos — Onda 2 (2026-12-25)

Regra do Bruno: "tudo que tiver fraco, vai merecer redesenho" + "olha todos
e veja qual precisa de tudo". Régua: padrão Onda 2 (listas compactas, KPIs
úteis, sem modal/submenu, breadcrumb), multiempresa/RBAC e benchmark item a
item TOTVS/SAP/CIGAM/Sankhya/Softland/Gestor.

Método: screenshot renderizado (desktop) das telas principais no dev +
leitura do código das listas/workspaces. Já redesenhados antes e fora desta
leva: multiempresa, Cadastros, Contador, Fiscal, Financeiro, Expedição+
motorista, comissões/metas, e-mails, Folha/RH, Contábil/SPED.

## Lista priorizada (fraco → forte)

| # | Módulo/tela | Diagnóstico (evidência) | Ação |
|---|---|---|---|
| 1 | **Comercial — Propostas e Pedidos de Venda (listas)** | Sem KPIs; busca diz "só número" (backend já busca cliente); número/cliente/vendedor quebram em 3 linhas; validade vencida sem alerta; "Atendimento não definido" repetido em toda linha | KPIs úteis (abertas/valor, vencendo/vencidas, convertidas no mês / a faturar, faturado no mês), busca por número ou cliente, linha compacta com nome em 1 linha + secundário, alerta de validade, atendimento só quando definido |
| 2 | **Compras — Cotações e Pedidos de Compra** | Cotações trava em "Carregando…" (carrega 200 propostas completas só p/ mapear número); filtros empilhados em largura total; sem KPIs. Pedidos: número/data quebram, ações em grade 2×2, busca só número, sem KPIs | Serializer com `proposta_numero` e fim da carga de propostas; filtros em linha; KPIs (em cotação, aguardando resposta, concluídas no mês / aprovados aguardando recebimento, atrasados, recebido no mês); linha compacta; busca número ou fornecedor |
| 3 | **Estoque — Saldos e Corridas/Lotes** | Alertas de conversão como badges de texto gigante (linha altíssima); sem KPIs; corrida/produto/fornecedor/data quebram | KPIs (produtos com saldo, saldo negativo, sem saldo; corridas: total, sem rastreabilidade, recebidas no mês), alerta resumido com detalhe discreto, linha compacta 1 linha + secundário |
| 4 | **Qualidade — Certificados (e fornecedor)** | Linhas altas, ações empilhadas (Ver PDF/Baixar), busca só número, sem KPIs | KPIs (emitidos no mês, rascunhos aguardando emissão, total), ações em linha, busca número ou cliente |
| 5 | **Catálogo — Produtos** | KPI inútil "Nesta página: 20"; preço R$ 0,00 exposto; descrição quebra | KPI útil (sem preço, sem NCM já existe), preço zero vira "—", descrição 1 linha truncada com título |
| 6 | **Administração — Acessos por empresa** | Formulário "Novo vínculo" antes da lista; sem resumo; explicação longa | Resumo no topo (usuários, com vínculo restrito, acesso total legado em alerta); formulário mantido antes da lista p/ não quebrar o fluxo de edição |
| 7 | **Representação — Painel gerencial** | Muitos KPIs zerados, jargão "Domínio 1/2/3", filtros grandes | Renomear domínios p/ linguagem do negócio, destacar o que tem número (leva seguinte se faltar tempo) |
| 8 | **Notificações** | 99+ não lidas sem agrupamento/KPI; subtítulo meta ("sem painel deslizando") | KPIs (não lidas, alta prioridade, hoje), subtítulo do negócio (leva seguinte) |
| 9 | **BI/Dashboard** | Bom; KPI duplicado nos painéis e filtro duplicado (chips + select) | Ajuste fino (leva seguinte) |
| 10 | CRM, Hub/home, Auditoria, Minha conta, Estoque avançado, Montagem, RNC/RMA | No padrão Onda 2 (screenshot conferido) | Sem redesenho; só manutenção |

## Benchmark — gaps conferidos nesta leva

- Alçadas de aprovação: financeiro já tem; compras ganha visibilidade de
  "aguardando recebimento/atrasado" (alçada de compra = leva seguinte).
- Políticas comerciais/tabela de preço, ativo fixo, orçamento, IA no ERP
  (CIGAM/Sankhya), venda triangular/estoque de terceiros (Gestor),
  ordem de corte/peso teórico×real (Softland): registrados para as próximas
  levas — não são "tela fraca", são função nova de produto.

## Execução desta leva

Um commit+push por módulo, gates por módulo, screenshot desktop+celular de
cada tela redesenhada antes de reportar (regra visual do Bruno).

- [x] 1 Comercial (listas)
- [x] 2 Compras (cotações + pedidos)
- [x] 3 Estoque (saldos + corridas)
- [x] 4 Qualidade (certificados)
- [x] 5 Catálogo (produtos)
- [x] 6 Administração (acessos)
- [x] 7 Representação (painel) — leva seguinte, commit+push, screenshot desktop+celular conferido
- [x] 8 Notificações — leva seguinte, commit+push, screenshot desktop+celular conferido
- [x] 9 BI ajuste fino — leva seguinte, commit+push, screenshot desktop+celular conferido

## Decisões aguardando ok do Bruno

1. KPI de proposta conta "pendente" como aberta (status vazio/aprovada
   também entra em aberto até converter/rejeitar).
2. Cotação manual sem proposta (sem empresa) é tratada como compartilhada
   entre empresas — antes ela sumia no recorte da empresa ativa.
3. KPI "Sem preço de venda" em Produtos hoje mostra 223/223 (preço zerado
   em todo o catálogo do dev) — número honesto, não erro de tela.
4. Itens 7–9 e funções novas de benchmark (tabela de preço, ativo fixo,
   orçamento, IA, venda triangular, ordem de corte) ficam para a próxima
   leva, nesta ordem sugerida.

## Leva seguinte (2026-12-25) — fechada

- [x] 7 Representação painel: KPIs reais (comissões do mês, contratos ativos,
  NFS-e pendentes, representadas), sem jargão "Domínio 1/2/3" (7ad315c).
- [x] 8 Notificações: agrupamento tipo/empresa/módulo, KPIs, marcar lidas
  (todas/filtradas), limpar antigas arquivando lidas +30d, empresa na
  notificação (8b45716, migration notificacoes 0003).
- [x] 9 BI: filtro de período único (chips), sem KPI duplicado na home (d015d2f).
- [x] Benchmark função nova: tabela de preço/políticas, venda triangular e
  alçada de compras (33d55e9); ativo fixo com depreciação (6c82827);
  orçamento realizado x orçado (fe64269); ordem de corte (99368f4);
  telas/rotas (573f14b). Cadastro detalhado das funções novas hoje via API;
  telas de lista entregues — formulários completos = próxima leva.
- [x] IA no ERP sem custo/credencial: "Perguntar ao ERP" determinístico
  (faturamento, propostas, pedidos, contas, estoque, comissões) com
  RBAC/multiempresa; desenho LLM futuro em docs/ia-erp-onda2.md.

### Decisões aguardando ok (leva seguinte)
1. Limpar antigas arquiva (não apaga) lidas +30 dias; antigas sem empresa
   aparecem como "Sem empresa vinculada".
2. Comissões do mês no painel de representação ignora filtro de período.
3. Alçada de compras não bloqueia o save do pedido ainda (exigência via
   serviço/endpoint); ativo fixo não gera lançamento contábil automático.
4. LLM no ERP (provedor/custo/privacidade) é decisão do Bruno — nada contratado.

## Leva formulários benchmark (2026-12-25) — fechada

Formulários completos de cadastro (criar/editar/detalhe em página
dedicada, sem modal, validações, multiempresa/RBAC, screenshot
desktop+celular conferido por tela, commit+push por item, sem deploy):

- [x] Tabela de preço/políticas comerciais: vigência, teto de desconto,
  itens por produto OU família com faixa de quantidade (5108f63).
- [x] Venda triangular: fornecedor→cliente, NF venda/remessa só
  referenciadas (nada emitido), itens com margem, cancelar (cb8629a).
- [x] Alçada de compras + **bloqueio do save do pedido**: primeiro save
  dentro da faixa registra o pedido `AGUARDANDO_APROVACAO` com
  solicitação ao aprovador; edição dentro da faixa sem aprovação é
  bloqueada (save não aplica); aprovador/admin salva; após aprovação o
  save libera até o valor aprovado; reduzir para fora da faixa libera.
  Decisão de aprovar/rejeitar reflete no status do pedido
  (`APROVADO`/`REJEITADO_ALCADA`). Testes novos em
  `test_alcada_bloqueio.py` (6ea9e47).
- [x] Ativo fixo + **lançamento contábil da depreciação em rascunho**:
  contas de despesa de depreciação e depreciação acumulada no cadastro;
  gerar depreciação cria lançamento `RASCUNHO` idempotente por
  competência (débito despesa / crédito acumulada, fim do mês,
  referência `ATIVO-{id}-{AAAAMM}`); sem as duas contas, parcela gera
  sem lançamento e a tela avisa. Migration contabil 0009 (9ee22e4).
- [x] Orçamento orçado x realizado: competência, tipo, centro/categoria
  (vazio = consolidado), comparativo no detalhe (8535556).
- [x] Ordem de corte: barra/chapa, peças, sobra/aproveitamento ao vivo,
  plano inviável bloqueia, iniciar/concluir/cancelar, ordem encerrada
  não edita/exclui (f82ca53).

### Decisões aguardando ok (formulários benchmark)
1. Alçada: o primeiro save dentro da faixa **registra** o pedido como
   `AGUARDANDO_APROVACAO` (a solicitação precisa do pedido salvo); o
   bloqueio vale para saves seguintes sem aprovação. Se o Bruno quiser
   bloquear já a criação, é mudança de fluxo registrada aqui.
2. Ativo fixo: lançamento nasce **rascunho** para conferência/postagem
   manual; contas de depreciação são por bem (cadastro), sem padrão
   global ainda.
3. LLM no ERP segue decisão do Bruno (provedor/custo/privacidade).
