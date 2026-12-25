# RNC/RMA — Onda 2, Módulo 10

Não conformidade (RNC), plano de ação corretiva e autorização de
devolução/troca (RMA) com quarentena e inspeção, integrados ao
Multiempresa (M1), ao RBAC (M2, módulo `qualidade`, o mesmo dos
certificados CQ/CF), ao estoque avançado (M7), à expedição/canhoto
(M5) e ao pedido de venda (M8). Sem deploy: só dev. Nenhuma NF-e é
emitida aqui — faturamento continua do Bruno.

## Auditoria do que já existia (reaproveitado, não duplicado)

- **Qualidade era só certificado**: `CertificadoQualidade` (CQ),
  `CertificadoFornecedorEntrada` (CF), corridas e rastreabilidade
  (app `qualidade`, RBAC `qualidade`, hub Qualidade com os dois
  certificados). O BI já mostrava `cq_emitidos`. Não existia RNC,
  RMA, quarentena, plano de ação nem ocorrência de qualidade.
- **Devolução fiscal já existia** (NF-e de devolução de compra/venda,
  `ItemDevolucaoCompra`, abatimento de devolução no financeiro) —
  é o documento fiscal; faltava a camada operacional de qualidade
  (autorização, recebimento, inspeção, destino). Não foi tocada.
- **Saldo físico**: `EstoqueCorrida` (produto + corrida);
  **depósito/localização e trilha**: `DepositoEstoque`,
  `LocalizacaoEstoque` e `MovimentacaoEstoqueManual` no kardex (M7);
  **disponível** = saldo − reservas − compromisso de NF-e.
- **Expedição/canhoto (M5)** e **pedido/NF-e**: vínculos de
  rastreabilidade do RNC/RMA.

## O que o Módulo 10 acrescentou

Modelos novos no app `qualidade` (migration `0019_rnc_rma_onda2`,
só dev) + `EstoqueCorrida.em_quarentena` e tipos de movimentação
`ENTRADA_QUARENTENA_RMA` / `SAIDA_QUARENTENA_RMA` /
`LIBERACAO_QUARENTENA_RMA` no app `fiscal` (migration
`0093_quarentena_rma_onda2`):

- `RegistroNaoConformidade` (RNC): número `RNC-AAAA-NNNN`, empresa,
  origem (cliente/fornecedor/interno — cliente/fornecedor exigidos
  conforme a origem), produto, quantidade afetada, vínculos opcionais
  (cliente, fornecedor, pedido/item, NF-e saída/entrada, expedição,
  canhoto, certificado CQ, corrida), título/descrição, motivo,
  severidade, disposição (pendente, retrabalho, devolução, troca,
  aceite com concessão, descarte, sem ação), status (aberta → em
  análise / aguardando cliente/fornecedor / em correção →
  concluída/cancelada), responsável, prazo, causa raiz.
- `AcaoCorretiva`: plano de ação do RNC (contenção/corretiva/
  preventiva), responsável, prazo, status e **verificação de
  eficácia** (eficaz/não eficaz, quem verificou). Concluir o RNC
  exige disposição definida, nenhuma ação aberta e nenhuma ação não
  eficaz sem uma nova ação eficaz depois dela.
- `AutorizacaoDevolucao` (RMA): número `RMA-AAAA-NNNN`, tipo
  (devolução/troca do cliente, garantia/devolução ao fornecedor),
  RNC de origem opcional (herda cliente/fornecedor/pedido/NF-e/
  expedição e gera o item pela quantidade afetada), validade da
  autorização, depósito/localização de quarentena, compensação ao
  cliente (crédito/vale com valor sugerido pelo recebido, reenvio,
  reembolso, sem compensação — registro, sem NF-e) e ressarcimento
  do fornecedor (pendente/acordado/recebido/recusado + valor).
- `ItemAutorizacaoDevolucao`: autorizado → recebido (quarentena) →
  inspecionado por destino (estoque bom, retrabalho, descarte,
  devolução ao fornecedor), valor unitário snapshot (custo) para
  valor em quarentena/crédito.
- `EventoQualidade`: trilha de auditoria do RNC e do RMA (abertura,
  status, ações, eficácia, autorização, recebimento, inspeção,
  retrabalho, compensação, ressarcimento, conclusão/cancelamento).

Fluxo (serviço `qualidade/rnc_rma.py`, tudo transacional):

1. **Abrir RNC** (avulso ou com item do pedido — herda pedido,
   cliente e empresa). Tratar status, plano de ação e eficácia.
2. **Autorizar RMA** do RNC ou avulso com itens. Depósito de
   quarentena padrão `QUARENTENA` por empresa, criado sob demanda
   (mesmo padrão do fornecedor interno do M9).
3. **Receber**: entra em **quarentena** — saldo próprio
   `em_quarentena` numa corrida do item (`RMA-AAAA-NNNN-<item>`),
   com trilha no kardex. Quarentena **não** entra no disponível,
   não pode ser reservada e não é baixada pela montagem (M7/M9
   passaram a excluir `em_quarentena`). Receber acima do autorizado
   ou com autorização vencida é recusado.
4. **Inspecionar**: distribui a quarentena entre estoque bom
   (liberado para corrida própria `-OK`, no depósito destino),
   retrabalho (continua na quarentena até concluir para bom ou
   descarte), descarte e devolução ao fornecedor — cada destino
   com movimentação rastreável no kardex.
5. **Compensar/ressarcir** (registro) e **concluir**: exige tudo
   recebido, nada em quarentena/retrabalho e compensação registrada
   nos RMA de cliente. Cancelar só sem material recebido. RNC/RMA
   não são excluídos.

APIs em `/api/qualidade/rncs/` (lista com busca/filtros, `painel`,
`status`, `concluir`, `cancelar`, `acoes`, `autorizar-rma`),
`/api/qualidade/rmas/` (`receber`, `inspecionar`,
`concluir-retrabalho`, `compensacao`, `ressarcimento`, `concluir`,
`cancelar`) e `/api/qualidade/acoes-corretivas/` (`concluir`,
`cancelar`, `verificar-eficacia`), todas com escopo de empresa
(`X-Empresa-Id`) e `rbac_modulo='qualidade'`.

**Painel** (`GET /api/qualidade/rncs/painel/`): KPIs no padrão BI
(RNC abertos, alta/crítica, atrasados, concluídos no mês, tempo
médio de resolução em dias, RMA abertos, quantidade/valor em
quarentena, crédito aberto, ressarcimento pendente, ações
abertas/vencidas/aguardando eficácia), RNC por
fornecedor/cliente/produto/motivo/origem/severidade, próximos
prazos de RNC e de ações, RMA recentes.

Telas dedicadas na grade **Qualidade** (breadcrumb via shell, sem
modal, sem submenu lateral, linhas clicáveis, CNPJ mascarado):

- `/qualidade/rnc` — KPIs, próximos prazos clicáveis, indicadores
  por motivo/origem/fornecedor/produto, abrir RNC e listas de
  RNC e RMA.
- `/qualidade/rnc/:id` — tratativa (status/disposição/causa raiz),
  plano de ação com eficácia, autorizar RMA e histórico.
- `/qualidade/rma/:id` — itens com quarentena/destinos, receber,
  inspecionar, concluir retrabalho, compensação, ressarcimento e
  histórico.

## Decisões aguardando ok do Bruno

1. **Quarentena fora do disponível**: o material devolvido entra
   como saldo marcado `em_quarentena` no depósito `QUARENTENA`
   (criado sob demanda por empresa) e não pode ser vendido,
   reservado nem baixado na montagem até a inspeção liberar. No
   painel de estoque ele aparece pelo depósito de quarentena.
2. **Corrida da quarentena**: corrida própria do item
   (`RMA-AAAA-NNNN-<item>`, liberada vira `-OK`), com o fornecedor
   do ressarcimento ou o cadastro interno único
   "QUARENTENA QUALIDADE NEXUS" quando não há fornecedor (corrida
   exige fornecedor, mesmo padrão do M9).
3. **Concluir RNC é travado**: disposição obrigatória, plano sem
   ação aberta e ação não eficaz exige nova ação eficaz depois
   dela. Se preferir concluir com ação aberta, afrouxa num lugar só.
4. **Concluir RMA é travado**: tudo recebido, nada em
   quarentena/retrabalho e compensação registrada (cliente).
   Recebimento parcial não conclui — recebe o resto ou cancela
   (cancelar só sem nada recebido).
5. **Crédito sugerido** = quantidade recebida × valor unitário
   snapshot do item (custo do produto na autorização, editável no
   registro da compensação). Não gera título financeiro nem NF-e;
   se quiser virar crédito no contas a receber, é uma integração
   a mais.
6. **Formulários por ID** para cliente/fornecedor (produto tem
   busca), mesmo padrão do M7/M8/M9; seletores com busca ficam
   para quando ele pedir.
7. Retrabalho não gera ordem de montagem automática nem custo de
   retrabalho; fica registrado no item até concluir para estoque
   bom ou descarte.
