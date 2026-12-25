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
- [ ] 7 Representação (painel) — priorizado p/ leva seguinte
- [ ] 8 Notificações — priorizado p/ leva seguinte
- [ ] 9 BI ajuste fino — priorizado p/ leva seguinte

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
