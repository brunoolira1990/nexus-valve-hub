# Ordem de Montagem — Onda 2, Módulo 9

Execução de montagem de conjuntos (válvula + conexões + flanges etc.),
integrada ao Multiempresa (M1), ao RBAC (M2, módulo
`estoque-logistica`, o mesmo do estoque avançado/expedição), à reserva
do M7 e à expedição/canhoto do M5 (o produto montado entra em estoque e
segue o fluxo normal de pedido/NF-e/expedição). Sem deploy: só dev.

## Auditoria do que já existia (reaproveitado, não duplicado)

- **BOM/receita já existia**: `ProdutoComposicao` + `ProdutoComposicaoItem`
  (app `produtos`, tipos kit/montagem roscada/soldada/terceirizada,
  quantidade por unidade, perda %, obrigatoriedade, flags
  `permite_montar`/`exige_ordem_montagem`) e `ProcessoMontagem`
  (processo cadastral — "não executa estoque nesta fase"). Tela
  `ProdutoComposicaoPanel` no produto, com aviso de composição sem
  efeito em estoque. **Faltava a execução** — é o que este módulo faz.
- **Equivalência/composição fiscal** (`FornecedorComposicaoEquivalencia`,
  composição física de barras) é outra coisa (conferência de NF-e) e
  não foi tocada.
- **Saldo físico**: `EstoqueCorrida` (produto + corrida); **reserva**:
  `ReservaEstoque` (M7, reduz disponível sem baixar); **trilha**:
  `MovimentacaoEstoqueManual` no kardex; **pedido**: `PedidoVenda`/
  `ItemPedidoVenda` com NF-e via `NFeSaida.pedido_venda`.
- Não existia: ordem de montagem/produção, apontamento, baixa de
  componente, entrada de produto montado nem custo de montagem.

## O que o Módulo 9 acrescentou

Modelos novos no app `fiscal` (migration `0092_ordem_montagem_onda2`,
só dev), ao lado do estoque avançado do M7:

- `OrdemMontagem`: número `OM-AAAA-NNNN`, empresa, produto final,
  composição (BOM) usada, origem (pedido de venda ou avulsa), pedido/
  item/cliente herdados, depósito/localização do montado, quantidade
  planejada/produzida, status (aberta → em montagem → concluída/
  cancelada), responsável, data prevista, início/conclusão/
  cancelamento, custos acumulados (componentes, mão de obra, outros,
  total e unitário montado) e corrida do produto montado.
- `ItemOrdemMontagem`: snapshot dos componentes da BOM na criação
  (quantidade por unidade, perda %, necessário já com perda, custo
  unitário snapshot do cadastro, reservado/baixado, reserva vinculada).
  Mudança posterior na BOM não altera ordem aberta.
- `ApontamentoMontagem`: início, andamento, conclusão parcial/total e
  cancelamento — quem, quando e quanto produziu.
- `ReservaEstoque.ordem_montagem` e
  `MovimentacaoEstoqueManual.ordem_montagem` + tipos
  `BAIXA_MONTAGEM`/`ENTRADA_MONTAGEM`: reserva e trilha da montagem
  reaproveitam o M7 e aparecem no kardex (natureza AJUSTE).

Fluxo (serviço `fiscal/ordem_montagem.py`, tudo transacional):

1. **Criar** avulsa (produto final + quantidade; BOM padrão ativa) ou
   **do item do pedido** (herda produto, quantidade, cliente, empresa
   e prazo). Sem BOM, aceita lista manual de componentes; sem BOM e
   sem lista, recusa orientando o cadastro.
2. **Análise de componentes**: necessário × disponível (saldo −
   reservas de outros − compromisso de NF-e) com falta por componente.
3. **Reservar componentes**: tudo ou nada via `ReservaEstoque`
   (validade = data prevista ou +30 dias); falta recusa listando o que
   falta, sem reservar parcial.
4. **Iniciar** (apontamento de início + responsável) e **apontar**
   andamento.
5. **Concluir** total ou parcial: baixa os componentes do saldo físico
   por corrida em FIFO (corrida mais antiga primeiro, nunca saldo
   negativo — falta aborta tudo), consome/reduz as reservas, dá
   **entrada do produto montado** numa corrida própria da ordem
   (`OM-AAAA-NNNN`) no depósito da ordem e acumula o custo
   (componentes pelo snapshot + mão de obra/outros informados).
   Parcial baixa proporcional e a ordem segue em montagem; a conclusão
   final fecha o necessário exato, sem resíduo de arredondamento.
6. **Cancelar**: libera as reservas; o que já foi produzido/baixado
   permanece (não estorna estoque).
7. **Rastreabilidade**: pedido ↔ ordem ↔ componentes (corridas
   baixadas) ↔ corrida do montado ↔ NF-e do pedido, numa leitura só.
   Nenhuma NF-e é emitida aqui — faturamento continua do Bruno.

APIs em `/api/ordens-montagem/` (lista com busca/filtro de status/
atrasadas, `painel`, `criar-de-pedido`, `analise-componentes`,
`rastreabilidade`, `reservar`, `iniciar`, `apontar`, `concluir`,
`cancelar`), todas com escopo de empresa (`X-Empresa-Id`) e
`rbac_modulo='estoque-logistica'`. Ordem não é excluída (cancela).

**Painel** (`GET /api/ordens-montagem/painel/`): KPIs no padrão BI
(abertas, em montagem, atrasadas, ordens com falta de componente,
valor em montagem, concluídas/produzido/custo do mês, custo unitário
médio, tempo médio de montagem), por status, top produtos montados e
próximas entregas.

Telas dedicadas na grade **Estoque & Logística** (breadcrumb via shell,
sem modal, sem submenu lateral, linhas clicáveis, CNPJ mascarado):

- `/estoque/montagem` — KPIs, próximas entregas clicáveis, nova ordem
  (avulsa ou do item do pedido) e lista com progresso de produção.
- `/estoque/montagem/:id` — componentes com disponível/falta (linha
  abre o kardex do componente), ações reservar/iniciar/apontar/
  concluir/cancelar, custos, apontamentos e rastreabilidade com as
  movimentações por corrida e NF-e do pedido.

## Decisões aguardando ok do Bruno

1. **Corrida do produto montado**: a entrada usa corrida própria da
   ordem (`OM-AAAA-NNNN`) com fornecedor interno único
   "MONTAGEM INTERNA NEXUS" (criado sob demanda, CNPJ da empresa),
   porque corrida exige fornecedor e o montado não vem de compra. Se
   preferir outro nome/cadastro, troca num lugar só.
2. **Custo não sobrescreve o cadastro**: o custo unitário montado fica
   na ordem e é comparado ao `preco_custo` do produto na tela, mas não
   atualiza o produto automaticamente. Se quiser atualizar (média ou
   último custo), é uma ação a mais.
3. **Baixa FIFO por corrida** (recebimento mais antigo primeiro), sem
   escolha manual de corrida do componente. Saldo insuficiente aborta
   a conclusão inteira (nunca saldo negativo).
4. **Reservar é tudo ou nada** e iniciar não exige reserva (dá para
   montar sem reservar; a trava é o saldo físico na conclusão). Se
   quiser exigir reserva para iniciar, muda.
5. **Conclusão parcial** permitida (produziu parte, baixa proporcional,
   ordem segue em montagem). Cancelar depois de produzir mantém o
   produzido em estoque e libera só as reservas restantes.
6. **Ordem do pedido pede o ID do item do pedido** no formulário
   (produto/cliente aparecem depois de criar); seletor com busca de
   pedido fica para quando ele pedir — mesmo padrão do M7/M8.
7. Perda % da BOM entra no necessário (ex.: 8 parafusos + 25% = 10 por
   conjunto) e é baixada junto; sobra física da perda não volta ao
   estoque automaticamente.
