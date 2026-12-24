# Estoque avançado — Onda 2, Módulo 7

Gestão avançada sobre o estoque físico existente, integrada ao
Multiempresa (M1) e ao RBAC (M2, módulo `estoque-logistica`, o mesmo
da expedição/canhoto).

## Auditoria do que já existia (reaproveitado, não duplicado)

- **Saldo físico**: `EstoqueCorrida` (produto + corrida, app `fiscal`),
  alimentado pela conferência de NF-e de entrada e baixado pela NF-e
  de saída; `EstoqueBarra` rastreia peça individual (barra/chapa).
  Telas `/estoque` (saldos dimensionais) e `/estoque/kardex`
  (extrato derivado de entradas/saídas/estornos).
- **Compromisso de NF-e**: `AtendimentoEstoque` (antecipado, sem baixa
  física) e saldos consolidados em `/api/estoque/saldos-consolidados/`.
- **Mínimo legado**: `Produto.estoque_minimo` (usado pelo BI de estoque).
- **Expedição/canhoto (M5)**: operacional, sem efeito em saldo.
- Não existia: depósito/localização, máximo/ponto de pedido, curva
  ABC, giro/idade, inventário, reserva para pedido nem ajuste manual
  rastreável. As APIs de estoque também não tinham classificação RBAC.

## O que o Módulo 7 acrescentou

Modelos novos no app `fiscal` (migration `0091_estoque_avancado_onda2`,
só dev) — nenhum saldo novo é criado:

- `DepositoEstoque` (empresa + código único) e `LocalizacaoEstoque`
  (depósito + código único, ex.: `R1-P2-N3`).
- `EstoqueCorrida` ganhou `empresa`/`deposito`/`localizacao` anuláveis:
  é a atribuição física do saldo existente. Legado nulo = empresa
  padrão/sem depósito; os escritores atuais (conferência/NF-e) não
  precisam preencher nada.
- `ParametroEstoqueProduto` (empresa + produto): mínimo (nulo herda
  `Produto.estoque_minimo`), máximo, ponto de pedido, lead time, lote
  de compra e depósito/localização padrão.
- `ReservaEstoque`: compromisso pré-NF-e para pedido de venda (herda
  cliente/empresa do pedido), com validade e expiração automática.
  Não baixa saldo: reduz o **disponível** =
  saldo físico − reservas ativas − compromissos `AtendimentoEstoque`.
  Criar reserva acima do disponível é recusado com o detalhamento.
- `InventarioEstoque` + `ItemInventarioEstoque`: inventário rotativo
  por depósito ou geral; `gerar-itens` faz snapshot dos saldos,
  `contar` registra a contagem e a divergência, `concluir` **não**
  altera saldo e `aplicar-ajustes` (ação explícita, idempotente)
  ajusta o `EstoqueCorrida` gerando trilha.
- `MovimentacaoEstoqueManual`: trilha de entrada/saída manual,
  transferência de depósito/localização (não muda o saldo do produto)
  e ajuste de inventário. Entra no kardex como natureza `AJUSTE`
  (filtro e resumo próprios), então a rastreabilidade fica num extrato só.

APIs em `/api/estoque-avancado/` (`painel`, `depositos`,
`localizacoes`, `parametros`, `reservas`, `inventarios`,
`movimentacoes`), todas com escopo de empresa (header `X-Empresa-Id`)
e `rbac_modulo='estoque-logistica'`. As APIs antigas de estoque
(saldos, kardex, consolidados) ganharam a mesma classificação RBAC —
o saldo legado sem empresa continua visível (não é filtrado por
empresa; só o RBAC se aplica).

**Painel** (`GET /api/estoque-avancado/painel/`): KPIs (valor em
estoque custo/venda, abaixo do ponto de pedido, acima do máximo,
saldo negativo, sem giro em 12 meses, reservas ativas e valor
reservado, inventários abertos/divergências, idade média ponderada),
alertas de reposição com sugestão de compra (alvo = máximo, ou
2× o gatilho; arredonda para o lote de compra), curva ABC por valor
em estoque (A até 80%, B até 95%), giro anualizado e cobertura em
dias pelas saídas de NF-e dos últimos 90 dias, idade por faixas
(data de recebimento da corrida) e saldos agrupados por
depósito/localização/empresa.

Telas dedicadas na grade **Estoque & Logística** (breadcrumb via
shell, sem modal, sem submenu lateral, linhas clicáveis para o
kardex do produto, KPIs no padrão BI):

- `/estoque/avancado` — painel, alertas, ABC/giro/idade, parâmetros,
  depósitos/localizações e movimentação manual/transferência.
- `/estoque/reservas` — reservas com resumo, busca, filtro e
  consumir/cancelar.
- `/estoque/inventario` — inventários, contagem item a item,
  divergências, concluir e aplicar ajustes.

## Decisões aguardando ok do Bruno

1. **Saldo físico continua único por produto+corrida** (não virou
   saldo por empresa/depósito): empresa/depósito/localização são a
   atribuição do saldo. Se um dia o mesmo produto+corrida precisar
   existir em dois depósitos ao mesmo tempo, aí sim o saldo precisa
   ser quebrado por depósito (mudança maior nos escritores).
2. **Disponível** desconta reserva (pedido) e compromisso de NF-e
   (`AtendimentoEstoque`) ao mesmo tempo. Se a reserva virar NF-e
   antecipada sem consumir a reserva, desconta duas vezes — o fluxo
   esperado é consumir a reserva ao faturar.
3. **Inventário concluir não ajusta saldo**; o ajuste é o botão
   explícito "Aplicar ajustes" (uma vez só, com trilha no kardex).
4. **Sugestão de compra** mira o estoque máximo (ou 2× o ponto de
   pedido/mínimo sem máximo) e arredonda para o lote de compra.
5. **Curva ABC por valor em estoque (custo)**, não por faturamento;
   giro/cobertura pelas saídas de NF-e de 90 dias anualizadas.
6. Reserva/inventário/movimentação pedem **ID** de pedido/corrida nos
   formulários (produto tem busca); seletores completos ficam para
   quando ele pedir.
