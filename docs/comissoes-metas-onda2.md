# Comissões e metas dos vendedores — Onda 2

Fila autorizada pelo Bruno em 2026-12-25 ("pode seguir com todos").
Desenho aprovado por ele em 2026-12-25 02:46–02:47 BRT. Dev do
notebook, sem deploy. Integra com o M4 (vendedor externo) sem
duplicar: mesmo cadastro `Vendedor`, mesma base de cálculo.

## Regras (decisão do Bruno)

- Comissão cai no **faturamento** (NF-e gerada), não no recebimento.
- Base = valor faturado **sem frete** (itens do faturamento menos o
  frete do faturamento), igual ao vendedor externo.
- Percentual por vendedor (cadastro `comissao_percentual`) ou por
  **faixa de atingimento** da meta: bateu a meta, o % sobe e vale
  para o mês inteiro. Percentuais/faixas/metas são **cadastro**,
  nunca regra fixa no código.
- **Meta mensal individual e da equipe**, por empresa/filial
  (competência = mês). Painel BI com ranking, barra de progresso,
  quanto falta para a meta e KPIs úteis (faturado sem frete,
  comissão líquida, quantos bateram a meta, meta da equipe).
- **Estorno**: NF-e cancelada estorna automaticamente na competência
  do cancelamento (idempotente por faturamento; cancelamento no
  mesmo mês do faturamento só exclui a base, sem dupla contagem).
  Devolução de venda é registrada como ajuste assinado na tela (a
  devolução não tem vínculo direto com o faturamento no ERP hoje).
- **Fechamento mensal** por vendedor×empresa congela base, meta,
  atingimento, percentual aplicado, bruta, estornos e líquida, e
  gera **título a pagar no Financeiro** (origem `COMISSAO_VENDEDOR`,
  vencimento padrão dia 10 do mês seguinte). Fechar de novo devolve
  o fechamento existente, sem duplicar título.
- **Extrato por vendedor**: faturamentos do mês (pedido, cliente,
  data, base) + ajustes/estornos, na própria linha do ranking.
- **RBAC/multiempresa**: vendedor vinculado (interno ou externo) vê
  só a própria linha/extrato/metas/faixas e não escreve; gestor/
  admin (ou equipe legada sem vínculo) vê todos e cadastra meta,
  faixa, estorno e fechamento. Escopo de empresa/grupo do seletor
  respeitado em painel, metas, fechamento e título.

## Modelo e API

- Modelos novos em `comercial` (migration `0053`): `MetaVendedor`
  (individual ou equipe, única por vendedor/empresa/competência),
  `FaixaComissaoVendedor`, `AjusteComissaoVendedor` (estorno
  assinado, único por faturamento/tipo) e
  `FechamentoComissaoVendedor` (único por
  vendedor/empresa/competência, FK para o título).
- Financeiro: nova origem `COMISSAO_VENDEDOR` (migration `0018`).
- Serviço `apps/comercial/comissoes_metas.py`; ações no
  `VendedorViewSet`: `GET painel-comissoes/`, `GET
  extrato-comissao/`, `GET/POST metas/`, `GET/POST
  faixas-comissao/`, `DELETE faixas-comissao/{id}/`, `POST
  ajuste-comissao/`, `POST fechar-comissao/`. O relatório por
  período do M4 (`GET vendedores/comissoes/`) segue como estava.
- Tela `/comercial/comissoes-metas` (hub Comercial, breadcrumb via
  shell, sem modal/submenu): filtros de competência e tipo, KPIs,
  ranking compacto com progresso, extrato expansível, cadastro de
  metas/faixas/estorno e botão de fechar o mês por linha.

## Benchmark (régua do Bruno)

TOTVS/SAP/Sankhya: comissão por faixa de meta, meta por vendedor e
equipe, fechamento com integração financeira e ranking em tempo
real — cobertos. Softland/Gestor (ferro/aço): base sem frete e
recorte por empresa/filial — cobertos. CIGAM: indicadores no painel
sem KPI vazio — KPIs só com número que decide.

## Decisões aguardando ok do Bruno

1. Percentuais, faixas e valores de meta são cadastro — nenhum
   número foi inventado; o painel nasce com o percentual atual de
   cada vendedor e sem meta até o gestor cadastrar.
2. Faixa vale para o **mês inteiro** (não só sobre o excedente da
   meta). Se preferir só no excedente, é ajuste de regra.
3. Vencimento padrão do título: **dia 10 do mês seguinte** ao
   fechamento (pode informar outra data ao fechar via API).
4. Fechamento é **idempotente e sem reabertura** pela tela: corrigir
   depois de fechado entra como ajuste na competência seguinte ou
   reabertura manual assistida. Título só é gerado se a líquida for
   positiva; líquida negativa fica registrada no fechamento para
   compensar no mês seguinte.
5. Estorno de devolução é **registro manual** (valor assinado)
   porque a devolução de venda não aponta para o faturamento de
   origem; cancelamento de NF-e é automático.
6. Ranking padrão mostra **internos**; externos entram pelo filtro
   (mesma regra de cálculo do M4).
