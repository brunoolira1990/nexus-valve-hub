# Multiempresa total (Onda 2 — pós Módulo 11)

Pedido do Bruno (2026-12-24): deixar tudo multiempresa de verdade para só
cadastrar a Vex Steel quando o CNPJ sair. Nenhuma empresa fictícia foi
cadastrada no dev; a prova de isolamento usa empresa de teste dentro dos
testes automatizados e uma empresa temporária criada e apagada no dev.

## Base que já existia (Módulos 1 e 2)

- Camada única `apps/core/empresa_escopo.py` (`EmpresaEscopoMixin`, header
  `X-Empresa-Id` ou `?empresa=`, `todas` = consolidado) e RBAC por empresa
  (`UsuarioEmpresaAcesso`): restrito só enxerga empresas vinculadas,
  consolidado do restrito filtra para as permitidas, empresa proibida = 403.
- Seletor de empresa no cabeçalho do frontend + interceptor que manda o
  header em toda chamada.
- Models transacionais principais já tinham empresa (proposta/pedido de
  venda/NF-e saída via `empresa_emitente`; financeiro, CRM, contábil,
  representação, estoque avançado, montagem, RNC/RMA, canhoto via `empresa`).

## Auditoria (192 models, 140 ViewSets/APIViews)

Classificação do que não tinha empresa:

- **Filhos** (item/evento/histórico): herdam do pai; escopo pelo caminho
  `pai__empresa` nas APIs quando expostos.
- **Cadastros compartilhados** (decisão): Cliente, Fornecedor,
  Transportadora, Colaborador, Produto/catálogos, País/Estado, Empresa
  Representada, regras fiscais globais (NCM×UF), alíquotas. As duas
  empresas vendem/compram dos mesmos cadastros; separar isso é o redesenho
  de Cadastros (próximo item da fila), se o Bruno quiser.
- **Configuração com empresa opcional**: CategoriaFinanceira, CentroCusto,
  PlanoConta, cenários fiscais, calendário/regra da reforma — FK empresa
  nullable; `null` = compartilhada (aparece em qualquer escopo), preenchida
  = só daquela empresa. Helper novo
  `aplicar_escopo_empresa_compartilhado` na camada única.
- **Buracos reais corrigidos** (abaixo).

## Correções

### Models que ganharam empresa (default Nexus, legado preservado)

- `comercial.PedidoCompra`, `expedicao.Expedicao` (herda da origem:
  NF-e → faturamento → pedido de venda → pedido de compra → ativa → Nexus),
  `corridas.Corrida` (conferência herda a destinatária da NF),
  `fiscal.EstoqueBarra` (idem), `qualidade.CertificadoQualidade`
  (herda a emitente da NF vinculada, inclusive no backfill),
  `auditoria.RegistroAuditoria` (nullable; infere do snapshot do objeto).
- **`fiscal.NFeEntrada.empresa_destinataria`** (novo): `empresa_emitente`
  só existe na entrada própria; a entrada normal de fornecedor não tinha
  empresa nenhuma. Destinatária é o escopo da entrada; entrada própria
  sincroniza destinatária = emitente no `save()` e no backfill; legado
  cai na Nexus.
- Config nullable: `financeiro.CategoriaFinanceira`,
  `financeiro.CentroCusto`, `contabil.PlanoConta`.

### Numeração por empresa

Sequências de proposta/pedido de venda/faturamento, pedido de compra,
certificado de qualidade e representação passam a ser por empresa
(sem empresa informada = Nexus, contador histórico continua). Uniques de
`numero` viraram `(empresa, numero)` em Proposta, PedidoVenda,
PedidoCompra, CertificadoQualidade `(empresa, numero, serie)` e nos
documentos de representação (pedido, fechamento, conta a receber,
contrato) — sem isso a segunda empresa colidiria no mesmo dia.

### APIs que ganharam escopo + RBAC

Comercial (pedido de compra, cotação de fornecedor, análise financeira),
expedição (inclusive actions de detalhe que furavam o escopo), vínculo de
colaborador, fiscal (NF-e entrada/saída histórica, CT-e, numeração,
atendimento/alocação de estoque, guia DIFAL, painel gerencial, Central
DF-e, captura DF-e, manifestação, integração SEFAZ), apuração fiscal,
regras fiscais e reforma, corridas, qualidade (CQ, CF, certificado),
representação (comissões, documentos, eventos, contas, pedidos, dashboard
e relatórios gerenciais), categorias/centros de custo, plano de contas e
balancete. Criação valida a empresa do corpo contra o RBAC (não só a do
header) nos pontos corrigidos.

Semântica de legado: registro com campo de empresa nulo onde o campo é
histórico (ex.: atendimento sem NF, cenário fiscal padrão) é tratado como
Nexus ou compartilhado, conforme o caso — nunca some para quem opera a
Nexus, nunca vaza para restrito sem Nexus.

### BI, relatórios, busca e auditoria

- BI: filtros aceitam o header do seletor (slicer do BI tem precedência),
  `todas` = consolidado, restrito sem contexto/consolidado soma só as
  permitidas e empresa proibida = 403. Todas as seções filtram:
  comercial, fiscal (entrada e CT-e inclusive), estoque (saldo sem empresa
  = Nexus), compras, qualidade, expedição e financeiro (resumo, fluxo
  previsto e DRE com empresa). Antes só comercial/fiscal filtravam e o
  header era ignorado.
- Resumo financeiro (`montar_resumo_financeiro`) ganhou `empresas_ids`.
- Relatórios gerenciais de representação filtram pelo escopo; o app
  `relatorios` é só renderizador de PDF (sem dados próprios).
- Busca global: documentos só da empresa ativa/permitidas; cadastro
  compartilhado continua global. Empresas listadas só as acessíveis.
- Auditoria central filtra por empresa ativa/permitidas (evento sem
  empresa, de cadastro compartilhado, continua visível).

## Decisões aguardando ok do Bruno

1. **Cadastros compartilhados** (cliente/fornecedor/transportadora/
   colaborador/produto/representada): manter compartilhados entre Nexus e
   Vex, ou separar por empresa no redesenho de Cadastros?
2. **`empresa_emitente` nullable** (NF-e saída/entrada/histórica e pedido
   de venda): não foi forçado non-nullable. Backfill de pedido de venda
   nulo → Nexus é seguro; NF-e saída nula é rascunho/legado. Forçar?
3. **Corrida**: unicidade `(numero, produto)` continua global; mesmo heat
   no mesmo produto em duas empresas hoje dá erro explícito na conferência
   em vez de misturar estoque. Separar a constraint por empresa?
4. **DRE do BI** aceita uma empresa; consolidado de usuário restrito com
   várias empresas permitidas mostra o total geral no KPI de DRE (os
   demais KPIs financeiros filtram certo).
5. Ações de criação de representação ainda aceitam referenciar documento
   de outra empresa pelo pk (o RBAC valida a empresa do corpo); fechar
   essa porta no padrão de `views/nfse.py` é o próximo endurecimento.
6. `preencher-origem`/`opcoes-vinculos` da expedição (prefill/autocomplete)
   seguem sem escopo.

## Migrations

auditoria 0003, comercial 0052, contabil 0006, corridas 0004, expedicao
0006, financeiro 0016, fiscal 0094 (com backfill da destinatária),
qualidade 0020 (com backfill do CQ), representacao 0010. Linhas legadas
caem na Nexus pelo default; contadores de sequência continuam.

## Troca de empresa no documento (pedido do Bruno, 2026-12-25)

Com outro CNPJ além da Vex, dá para trocar a empresa direto no mesmo
documento, sem refazer: proposta, pedido de venda e pedido de compra têm
seletor de empresa no formulário (aparece quando há mais de uma empresa
acessível). Ao trocar e salvar:

- impostos/condições recalculam pelo fluxo normal (UF de origem e cenário
  fiscal da proposta derivam da nova emitente; totais recalculados);
- RBAC: só troca para empresa que o usuário acessa;
- histórico: evento `TROCA_EMPRESA` na auditoria central;
- trava: proposta com pedido faturado, pedido de venda faturado/NF-e
  gerada e pedido de compra já recebido não trocam de empresa.

## Gates (2026-12-25, dev do notebook)

- Testes novos de multiempresa total: 36/36 OK (comercial, fiscal,
  representação, financeiro, BI/busca/auditoria) + 4 de troca de empresa.
- Vizinhos: representação+comercial 592 OK; financeiro+qualidade+
  expedição+contábil 442 OK; apuração+corridas e subconjunto fiscal
  tocado (Central DF-e, guia DIFAL, histórica, manifestação fora) OK.
- Frontend: vitest 252 arquivos/1.636 testes (1 timeout sob carga no
  ContratoDetalhePage, rerodado isolado), tsc 0, build JS único sem
  localhost:8000 e com baseURL /api.
- Falhas pré-existentes no HEAD (provadas por baseline revertendo os
  arquivos tocados, mesmo resultado): suíte fiscal de conferência/
  aplicação de estoque (pendência "Decisão fiscal humana confiável ainda
  não registrada"), regras fiscais entrada/reforma, manifestação e CT-e
  captura, 14 testes de Cadastros já deferidos aguardando decisão do
  Bruno e 2 de limpeza de dados de teste (core). Não são desta entrega;
  nenhum teste foi enfraquecido.
