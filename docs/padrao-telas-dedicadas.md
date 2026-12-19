# Padrão Nexus de telas dedicadas

Este documento é o contrato visual e de navegação do ERP a partir do Lote 0
(2026-12-11). Ele vale para telas novas e para a conversão dos módulos nos
próximos lotes.

## Regras que não têm exceção

1. **Nada de modal, drawer, dropdown de ação ou painel sobreposto.** Criar,
   editar, detalhar, confirmar, buscar, trocar de módulo, ver notificações e
   acessar a conta são páginas com URL própria.
2. **Sem submenu lateral.** A navegação é: home de módulos → hub do módulo →
   abas horizontais no topo → tela.
3. **Breadcrumb sempre visível**, inclusive no mobile, resolvido pelo contrato
   de rotas em `frontend/src/config/navigation.ts`. Nunca usar o rótulo
   genérico “Página”.
4. **Voltar previsível** em detalhe, formulário, relatório e confirmação.
5. **Ação primária previsível:** uma por tela, à direita no cabeçalho ou no
   rodapé do formulário; no mobile, o `FormShell` mantém a ação principal no
   rodapé. Ação destrutiva usa verbo real (“Excluir cliente”, “Cancelar NF-e”),
   nunca só “OK” ou “Confirmar”.
6. **URLs existentes não quebram.** Renomear rota exige redirect e lote próprio.

## Shell único

- `/apps` é a home e também a página de troca de módulo: busca de telas,
  favoritos, recentes e grade de módulos.
- `/modulos/:modulo` é o hub com funções agrupadas em cartões. Exceções
  preservadas: `/modulos/gestao-resultado` redireciona para
  `/gestao-resultado`; `/modulos/folha-rh` continua “em breve”.
- Dentro do módulo, `ModuleTabs` mostra as funções como abas horizontais no
  topo, com rolagem horizontal no mobile.
- `/busca` reúne telas do contrato de navegação e registros da busca global.
- `/novo` reúne apenas criações rápidas com rota real. Não inventar destino.
- `/notificacoes` é a central completa; o sino da barra superior só mostra a
  contagem e navega para ela.
- `/minha-conta` é a página do usuário; alterar senha é
  `/minha-conta/alterar-senha`.
- Favoritos e recentes são preferência local do navegador
  (`frontend/src/lib/navigationPreferences.ts`) e nunca bloqueiam a navegação.

A fonte única de módulos, funções, grupos, abas, descrições e breadcrumb é
`frontend/src/config/navigation.ts`. Tela nova entra primeiro nesse contrato;
depois ganha rota em `App.tsx`.

## Componentes oficiais

| Tipo de tela | Componente | Contrato mínimo |
|---|---|---|
| Lista | `ListPageShell` | título, descrição, busca, ação primária, filtros, tabela, estados e paginação |
| Detalhe/formulário | `FormShell` | Voltar, ação principal à direita, rodapé mobile, pipeline quando houver status |
| Campo | `FormField` + inputs oficiais | label ligada, obrigatório, ajuda, máscara quando aplicável, erro com `aria-invalid`/`aria-describedby` |
| Workspace de registro | `WorkspaceShell` | cabeçalho, status/meta, abas no topo, histórico sem overlay |
| Relatório | `ReportShell` | filtros, período, exportação, resumo, estados e tabela analítica |
| Confirmação | `ConfirmationPage` | registro afetado, consequência, justificativa quando exigida, erro na página, botão com verbo real |
| Estados | `LoadingState`, `EmptyState`, `ErrorState`, `PermissionState` | um único desenho para carregando, vazio, erro e sem permissão |
| Botão | `NexusButton` | variantes oficiais; `primary` para a ação principal e `destructive`/`danger` para destrutiva |

Compatibilidades antigas (`CadastroButton`, `InputField`, `SelectField`,
`TextareaField`, `WorkspaceField`, estados de lista e `EmptyState` antigo)
delegam para os componentes oficiais. Elas existem para não quebrar telas ainda
não convertidas; código novo usa o componente oficial direto.

### Telas de referência do Lote 0

- Lista: `/clientes`
- Confirmação: `/clientes/:id/excluir`
- Formulário: `/minha-conta/alterar-senha`
- Relatório: `/financeiro/relatorios/categorias`
- Shell: `/apps`, `/modulos/fiscal`, `/busca`, `/novo`, `/notificacoes`,
  `/minha-conta`

## Tokens fechados

Os valores vivem em `frontend/src/index.css`; o Tailwind expõe os nomes e
`frontend/src/design-system/tokens.ts` documenta o contrato em código.

- **Cor:** `primary` (azul Nexus) para ação principal e navegação ativa;
  `nexus-orange` como destaque raro (Novo, marcador de aba/favorito);
  `success`, `warning`, `destructive`, `info` e `preparation`, cada um com
  variante `soft`/`soft-foreground` para badges e avisos. Não usar paleta
  solta (`bg-emerald-50`, `text-amber-700` etc.) em componente oficial, shell
  ou tela convertida.
- **Tipografia:** título de hub, título de página, título de seção, corpo e
  legenda pelos tokens `--font-size-*` e classes `nexus-heading-*`,
  `nexus-label` e `nexus-caption`.
- **Espaçamento:** `--page-padding`, `--card-padding`, `--section-gap` e
  `--form-gap`.
- **Raio e sombra:** `--radius-sm/md/lg`, `--shadow-sm/md/card` e classes
  `nexus-card`.
- **Alturas de controle:** botão/input padrão 40px, pequeno 36px, grande 44px
  (`--control-height*`). Alvo de toque de ícone: 36px no mínimo, com
  `aria-label` sempre que não houver texto visível.
- **Status:** `statusToneClasses` e badges `erp-badge-*` só usam tokens
  semânticos. Status novo entra no mapa de tokens, não com cor inventada na tela.
- **Densidade:** confortável por padrão; tabela analítica de relatório pode
  declarar rolagem horizontal no mobile com `DataTable mobileMode="scroll"`.
  Lista operacional usa cartões no mobile (`mobileMode="cards"`, padrão).

## Checklist visual por tela

Antes de considerar uma tela convertida, conferir:

- [ ] A tela está no contrato `navigation.ts` com módulo, grupo, descrição e
      rota de detalhe/formulário/ação quando existir.
- [ ] Breadcrumb mostra Início → módulo → função → ação, sem “Página”, e
      continua visível no mobile.
- [ ] A aba do módulo fica ativa e o hub lista a função no grupo certo.
- [ ] Existe Voltar para a lista/hub de origem, sem depender do botão do navegador.
- [ ] Há uma única ação primária clara; ações secundárias não competem com ela.
- [ ] Nenhum modal, drawer, dropdown de ação, `confirm()`, `alert()` ou
      `prompt()` no fluxo convertido.
- [ ] Confirmação destrutiva é página dedicada, mostra o registro e a
      consequência, exige justificativa quando a regra pede e foca em Voltar.
- [ ] Lista tem busca/filtros quando aplicável, paginação e ações com nome acessível.
- [ ] Formulário usa `FormShell` + `FormField`, erro por campo e erro geral na página.
- [ ] Relatório mostra filtros, período, exportação e explicação das colunas.
- [ ] Estados carregando, vazio, erro e sem permissão usam os componentes oficiais.
- [ ] Mobile conferido: breadcrumb, abas, tabela/cartões, rodapé de ação e
      alvos de toque.
- [ ] Cores, alturas, raio, sombra e tipografia vêm dos tokens.
- [ ] URL antiga continua funcionando ou tem redirect testado.
- [ ] Salvaguardas fiscais e justificativas mínimas não foram enfraquecidas.
- [ ] Typecheck, build e vitest verdes com saída resumida no relatório do lote.

## Conversão por lotes

- Lote 0: fundação, shell, componentes oficiais e telas de referência.
- Lote 1: shell restante/Minha Conta/Chatter, Contábil, Catálogo e
  confirmações de CRM/Compras.
- Lote 2: Cadastros.
- Lote 3: Expedição e Qualidade/Certificados.
- Lote 4: Representação e Comercial.
- Lote 5: Financeiro.
- Lote 6: Fiscal em sub-lotes, com conferência por último.

Cada lote é verificado no dev antes de commit, push ou deploy.

## Pendência conhecida do FormShell

O `FormShell` atual é protegido pelo `AGENTS.md` do repo e ainda contém um
drawer mobile para o rail de histórico, o que contraria a regra sem overlay.
No Lote 0 ele não foi alterado e a tela de referência de formulário não usa
rail. A correção exige lote/decisão própria: transformar o rail mobile em
seção abaixo do formulário ou aba “Histórico”, preservando os testes e as
telas que já usam o shell.

## Lote 1 — telas convertidas (2026-12-11, dev, sem commit)

- Minha Conta: `/minha-conta/editar` (formulário dedicado; modal removido).
- Contábil: `/contabil` (plano de contas em lista), `/contabil/balancete`
  (relatório), `/contabil/contas/nova`, `/contabil/contas/:id/editar` e
  `/contabil/contas/:id/excluir` (confirmação dedicada), com abas do módulo.
- Catálogo: listas de Produtos, Materiais, Famílias e Corridas no
  `ListPageShell`; formulário de Material no `FormShell` + `FormField`;
  `/corridas/nova`, `/corridas/:id/editar` e confirmações
  `/produtos/:id/excluir`, `/materiais/:id/excluir`,
  `/familias/:id/excluir`, `/familias/:id/inativar`,
  `/familias/:id/reativar` e `/corridas/:id/excluir`. Liberação de medidas
  do produto e cadastro rápido de polegada viraram seção dedicada na
  própria página, preservando o estado do formulário.
- CRM/Compras (só confirmações): `/crm/leads/:id/excluir`,
  `/crm/oportunidades/:id/excluir`, `/crm/atividades/:id/excluir` e
  `/pedidos-compra/:id/excluir`; erros que usavam janela nativa viraram
  toast. Demais modais desses módulos ficam para os lotes próprios.

## Pendências protegidas do Lote 1

- **Chatter** (`frontend/src/components/layout/Chatter.tsx`, protegido pelo
  `AGENTS.md`): a exclusão de anexo ainda usa `Dialog` sobreposto dentro do
  próprio arquivo protegido. Converter exige tocar o arquivo protegido —
  decisão/lote próprio: transformar em seção de confirmação inline no rail
  ou página dedicada de exclusão de anexo, sem alterar a lógica de notas.
- **FormShell** (protegido): o drawer mobile do rail de histórico continua
  como descrito acima; mesma decisão pendente (seção abaixo do formulário
  ou aba “Histórico”).

## Lote 2 — Cadastros (2026-12-11, dev, sem commit)

- Empresas: lista no `ListPageShell`; `/empresas/nova` e
  `/empresas/:id/editar` em `FormShell` + `FormField` (dados, endereço,
  contato, certificado e numeração NF-e como seções da página);
  `/empresas/:id/excluir` em confirmação dedicada. Alteração de numeração
  em produção confirma em seção dedicada com verbo real e a inutilização
  usa `NFeInutilizacaoPanel` (seção, sem overlay) preservando o formulário.
  O wrapper `NFeInutilizacaoModal` continua só nos fluxos fiscais (Lote 6).
- Fornecedores e Transportadoras: listas no `ListPageShell`, exclusões em
  `/fornecedores/:id/excluir` e `/transportadoras/:id/excluir`; o modal
  "Alterar dados de contato" foi removido (o botão abre a aba Telefones e
  E-mail do próprio formulário). Transportadora ganhou `FormShell` na
  página, igual a cliente/fornecedor.
- Colaboradores: lista no `ListPageShell` com `FilterBar` (função/status,
  chips e limpar filtros); `/colaboradores/:id/excluir` em confirmação
  dedicada; criar/vincular usuário, definir perfil e desativar acesso
  viraram seção dedicada na aba Acesso (painéis, sem modal); excluir
  dependente confirma em seção dedicada com verbo real.
- Clientes: lista e exclusão já eram referência; remover contato salvo
  confirma em seção dedicada na lista de contatos (sem `confirm()`).
- O `CadastroFormShell` duplicado saiu dos formulários de cliente,
  fornecedor e transportadora (o `FormShell` é o shell único da página).

## Lote 3 — Expedição e Qualidade/Certificados (2026-12-11, dev, sem commit)

- Expedição: lista no `ListPageShell` (KPIs e filtros operacionais como
  filtros da lista); ações da lista e do detalhe viraram páginas dedicadas
  `/expedicao/:id/status` (só transições permitidas, ocorrência quando
  aplicável), `/expedicao/:id/cancelar` (motivo opcional) e
  `/expedicao/:id/excluir` (confirmação dedicada), com Voltar para a origem
  (lista ou detalhe). No detalhe, cancelar e remover item confirmam em seção
  dedicada (`InlineConfirmationSection`) preservando o formulário; status,
  romaneio, etiquetas e canhoto já eram seções/ações da própria página.
- Qualidade: listas de Certificados de Qualidade e de Fornecedor no
  `ListPageShell`; código morto de formulário embutido nas duas listas
  (nunca renderizado) removido. Detalhes ganharam Voltar no cabeçalho.
  Reemissão de CQ virou página dedicada
  `/certificados-qualidade/:id/reemitir`. Emitir e cancelar CQ e cancelar
  certificado de fornecedor confirmam em seção dedicada preservando o
  formulário, sem enfraquecer validações do servidor.
- Seções dedicadas no lugar de modal (preservando estado não salvo):
  corridas do CF (`SecaoCorridasCertificadoFornecedor`, substitui o antigo
  `ModalCorridasCertificadoFornecedor`), resultados de dados técnicos do
  fornecedor (CQ e CF), prévia de PDF do CQ e todas as confirmações que
  usavam `window.confirm` dentro dos workspaces (trocar NF-e, aplicar dados
  em rascunho/sem vínculo, substituir componentes/dados técnicos).
- `InlineConfirmationSection` (`components/pattern/`) é o componente oficial
  para confirmação que depende de estado ainda não salvo do formulário;
  ação sobre registro salvo usa `ConfirmationPage`/`ConfirmacaoRegistroPage`
  em rota própria.

## Lote 4 — Representação e Comercial (2026-12-11, dev, sem commit)

- Representação: listas de Representadas, Contratos e Pedidos de
  Representação no `ListPageShell`; exclusões em páginas dedicadas
  `/representacao/representadas/:id/excluir`,
  `/representacao/contratos/:id/excluir` e
  `/representacao/pedidos/:id/excluir`. Relatórios no `ReportShell`
  (exportação e período no cabeçalho).
- Representação, seções dedicadas preservando o formulário: remover
  filial/contato da representada, ativar/encerrar versão do contrato,
  remover faixa de comissão, confirmar/cancelar/encerrar pedido de
  representação (número na representada e motivo do cancelamento em
  campos da seção, sem `prompt()`), contestar/fechar (congelar
  snapshot)/reabrir/cancelar fechamento de comissão.
- Recebimentos de comissões: gerar conta a receber, registrar baixa,
  sincronizar com o Financeiro do ERP, estornar baixa e cancelar conta
  viraram seções dedicadas na própria página (sem Dialog), com Voltar e
  botão de verbo real. Custódia imutável de XML de terceiros (SHA-256),
  fechamento de comissão e NFS-e `MANUAL_EXTERNO` não foram alterados.
- Comercial: listas de Propostas e Pedidos de Venda no `ListPageShell`,
  sem dropdown de ações (botões com `aria-label`); exclusões em
  `/propostas/:id/excluir` e `/pedidos-venda/:id/excluir`; conversão da
  lista em `/propostas/:id/converter-pedido` (confirmação dedicada).
  Links antigos `/pedidos-venda?pedido=<id>` abrem o detalhe dedicado.
- Comercial, seções dedicadas preservando estado não salvo: gerar pedido
  (parcial, com regularização de item avulso), recuperar proposta e
  conversão assistida (cliente/itens/validação) na aba "Pedido & Venda"
  da proposta; cadastro rápido de fornecedor, alocação de atendimento e
  edição de atendimento operacional; confirmar faturamento, gerar NF-e
  rascunho, cancelar rascunho e estornar faturamento
  (`SecaoMotivoAcaoDestrutiva`, motivo obrigatório). Erros de PDF e de
  homologação fiscal viraram toast.
- Código morto removido: formulário embutido da lista de Pedidos de
  Venda (inalcançável pelas rotas) e ações mortas do workspace de
  proposta. A conversão assistida, que existia mas não tinha botão,
  ganhou entrada na aba "Pedido & Venda".
- Limites honestos: os workspaces gigantes de proposta (~3.000 linhas) e
  pedido de venda (~1.750 linhas) não foram reescritos nem migrados para
  `FormShell`/`FormField` campo a campo — as superfícies (modal, dropdown,
  `confirm`/`alert`/`prompt`) foram convertidas e o restante fica para
  refatoração própria. As telas híbridas de Representação (XMLs de
  terceiros, eventos, fechamentos, parâmetros tributários, NFS-e e
  recebimentos) já eram seções na página e continuam assim, sem
  `ListPageShell`, porque misturam formulário operacional e lista.
  O `MotivoAcaoDestrutivaModal` continua só nos fluxos Fiscal/Financeiro
  (lotes 5/6); o Comercial usa a seção dedicada equivalente.

## Lote 5 — Financeiro (2026-12-11, dev, sem commit)

- Títulos: listas de Contas a Receber/Pagar no `ListPageShell`; detalhe do
  título em página dedicada `/financeiro/titulos/:id` (parcelas, baixas,
  rateio, ações e histórico), com Voltar para a origem (lista ou relatório).
  Baixa, aplicar crédito e abater devolução em rotas próprias
  (`/financeiro/titulos/:id/baixar`, `.../aplicar-credito`,
  `.../abater-devolucao`); criar em `/financeiro/contas-receber/nova`,
  `/financeiro/contas-pagar/nova`, `.../nova-despesa` e `.../novo-tributo`,
  em `FormShell` + `FormField`. Cancelar, excluir e estornar confirmam em
  seção dedicada (`SecaoMotivoAcaoDestrutiva`, motivo obrigatório, valores do
  título na tela, verbo real); o `MotivoAcaoDestrutivaModal` sai do
  Financeiro e continua só no Fiscal (Lote 6).
- Créditos: lista no `ListPageShell`; `/financeiro/creditos/novo` (escolha do
  tipo e formulário na mesma rota dedicada), detalhe
  `/financeiro/creditos/:id`, editar `.../editar` e aplicar `.../aplicar`;
  cancelar/excluir/estornar uso em seção dedicada com motivo e valores.
- Cadastros financeiros: lista no `ListPageShell` com abas; conta, categoria
  e centro de custo criam/editam em rotas dedicadas
  (`/financeiro/cadastros/contas|.../nova`, `.../:id/editar`) em
  `FormShell` + `FormField`, e excluem em `.../:id/excluir` com
  `InlineConfirmationSection` e verbo real (sem `confirm()`; categoria e
  centro ganharam a ação de excluir que só a conta tinha).
- Histórico de auditoria: seção "Histórico"
  (`FinanceiroHistoricoAuditoria`) no detalhe do título e do crédito e na
  edição de conta/categoria/centro, lendo o endpoint existente
  `GET /api/auditoria/objetos/financeiro/<modelo>/<id>/` (modelos
  `titulofinanceiro`, `creditofinanceiro`, `contafinanceira`,
  `categoriafinanceira`, `centrocusto`), mostrando ação, quem, quando e
  valores antes/depois; campo sensível aparece como "valor protegido
  alterado" (mascaramento do backend respeitado). Estados
  carregando/vazio/erro oficiais. Não é o Chatter, que não foi tocado.
- Relatórios no `ReportShell`: contas a receber/pagar, fluxo previsto,
  fluxo de caixa, clientes, fornecedores, aging, centros de custo, Gestão de
  Resultado (DRE) e Margem & Rentabilidade (categorias já era a referência).
  Nos relatórios de contas, abrir/baixar título navega para as páginas
  dedicadas com Voltar para o relatório. Conciliação bancária conferida: já
  era página dedicada sem overlay. Tokens semânticos
  (`warning`/`success` soft) no lugar da paleta solta âmbar/esmeralda do
  módulo.
- Limites honestos: editar título continua sem endpoint no service do
  frontend (a ação já existia e avisava "em breve"; não foi inventado
  endpoint novo neste lote). Visão geral, Análises Financeiras (fila +
  decisão na mesma página) e o hub de relatórios são telas híbridas sem
  overlay e continuam sem `ListPageShell`/`ReportShell` próprios. Backend
  intocado: o histórico reusa o endpoint de auditoria da Etapa 5.

## Lote 6A — Fiscal parte 1: Regras Fiscais + Central DF-e/CT-e + Apuração (2026-12-11, dev, sem commit)

- Novo componente oficial `DedicatedSection` (`components/pattern/`): seção
  dedicada no fluxo da página, com título, descrição e Voltar, para ação que
  depende do estado da página (formulário não salvo, documento da fila).
  `InlineConfirmationSection` ganhou `loading` (desabilita Voltar e confirmar).
- Regras Fiscais: novo/editar/duplicar/copiar/escopo (Entrada, Saída, Legado
  e Cenário) viraram seções dedicadas preservando o formulário; exclusões de
  configuração/vínculo Reforma confirmam em seção com registro, consequência
  e verbo real; preset de ICMS que substitui campos confirma em seção.
  Auditoria da Reforma deixou de ser drawer e virou seção (Escopo, formulário
  de regra, Simulador e Cockpit).
- Central DF-e/CT-e: workspace do documento, manifestação, detalhe/histórico
  e detalhe CT-e viraram seções dedicadas; importar/armazenar XML (NF-e e
  CT-e) confirma em seção com consequência; ações da linha sem dropdown
  (botões inline com `aria-label`). Salvaguardas preservadas: manifestação
  sem pré-seleção, confirmação explícita e justificativa obrigatória em
  "Operação não realizada". CT-e Entrada no `ListPageShell`; gerar Contas a
  Pagar, marcar conferido e ignorar CT-e confirmam em seção; erro de DACTE
  virou toast.
- Apuração Fiscal: fechar período, reabrir período (motivo em campo da
  seção, mínimo de 5 caracteres, sem `prompt()`) e remover ajuste confirmam
  em seção dedicada com consequência e verbo real. A ponte apuração →
  contas a pagar (Etapa 5) não foi alterada.
- Limites honestos: os workspaces híbridos (Regras Entrada/Saída, Central
  DF-e, Base CT-e Importada, Apuração, Cockpit/Simulador) não foram
  reescritos nem migrados campo a campo para `FormShell`/`FormField`/
  `ListPageShell` — as superfícies (modal, sheet, drawer, dropdown,
  `confirm`/`alert`/`prompt`) foram convertidas. Modais internos de NF-e
  entrada dentro do workspace da Central DF-e (gerar contas a pagar, reabrir
  entrada, cadastrar/vincular fornecedor) ficam para o Lote 6C; ações de
  NF-e saída, para o 6B.

## Lote 6B — Fiscal parte 2: NF-e Saída (2026-12-11, dev, sem commit)

- Lista `/nfe-saida` no `ListPageShell` (busca, filtros, estados e paginação
  oficiais), ações da linha sem dropdown; excluir rascunho confirma em seção
  dedicada (`InlineConfirmationSection`) com NF-e, cliente e valor. Nova NF-e
  e prévia de XML viraram seções dedicadas preservando o formulário; o detalhe
  da NF-e deixou de ser drawer (`NFeSaidaDetalheSecao`) e erros de DANFE/XML
  viraram toast (sem `confirm()`/`alert()` na saída).
- Conferência de saída: cancelar (`NFeCancelamentoSecao`), CC-e
  (`NFeCartaCorrecaoSecao`), inutilizar (`NFeInutilizacaoPanel`), enviar
  DANFE/XML (`NFeEnvioDanfeXmlSecao`), checklist de homologação, consulta
  SEFAZ, atualizar impostos, gerar contas a receber, prévia de XML, descarte
  de rascunho (`SecaoMotivoAcaoDestrutiva`), cadastro rápido de transportadora
  e contexto mobile viraram seções dedicadas preservando o estado não salvo;
  ações pós-autorização do rodapé são botões inline (sem dropdown). Emitir
  homologação, autorização interna, modalidade 9 e gerar entrada de devolução
  confirmam em seção com consequência e verbo real. Não há duplicar/clonar na
  saída hoje.
- Salvaguardas SEFAZ preservadas sem enfraquecer: cancelamento e inutilização
  exigem justificativa mínima de 15 caracteres, ciência e digitação
  `CANCELAR`/`INUTILIZAR` em produção; CC-e exige correção mínima de 15
  caracteres, prévia e confirmação explícita de transmissão; emissão em
  produção exige ciência e digitação `PRODUCAO SEFAZ` (agora em seção
  dedicada, `NFeSaidaEmissaoProducaoPanel`); contingência (página dedicada,
  DANFE pela tela e trava contra emissão normal pendente) não foi alterada.
- Status SEFAZ (`/nfe-sefaz`) no `ReportShell`; ativar contingência em seção
  dedicada, encerrar e transmitir pendentes confirmam em seção com
  consequência e quantidade de NF-e pendentes; detalhe da consulta em seção.
- Limites honestos: o workspace gigante da conferência (~2.900 linhas) não foi
  reescrito nem migrado campo a campo para `FormShell`/`FormField` — as
  superfícies foram convertidas. Os wrappers `NFeCancelamentoModal` e
  `NFeInutilizacaoModal` e o `MotivoAcaoDestrutivaModal` restam só na NF-e de
  entrada/conferência (Lote 6C). Nenhuma rota nova foi necessária (ações
  dependem do estado da conferência/lista); breadcrumb e Voltar existentes
  foram mantidos.

## Lote 6C — Fiscal parte 3 (final): NF-e Entrada + Conferência + restantes (2026-12-11, dev, sem commit)

- Entrada Própria (`/nfe-entrada`) no `ListPageShell`; importar XML e
  emitir/editar entrada própria viraram seções dedicadas preservando o
  formulário; detalhe e revisão deixaram de ser drawer
  (`NFeEntradaDetalheSecao`, `NFeEntradaRevisaoSecao`, com o alerta de
  somente leitura da revisão preservado). Emissão SEFAZ da entrada
  própria: cancelar (`NFeCancelamentoSecao`), inutilizar
  (`NFeInutilizacaoPanel`) e confirmar emissão em produção viraram seção
  dedicada, mantendo justificativa mínima de 15 caracteres, ciência e
  digitação `CANCELAR`/`INUTILIZAR`/`PRODUCAO SEFAZ` em produção. Os
  wrappers `NFeCancelamentoModal` e `NFeInutilizacaoModal` foram
  removidos (ninguém mais usava).
- Base NF-e Entrada Importada e NF-e Importada (histórico): detalhe virou
  seção dedicada (abas preservadas no histórico de saída). São telas
  híbridas (importação + filtros + lista) e continuam sem
  `ListPageShell` próprio, como as híbridas dos lotes 4/6A.
- Conferência de entrada, superfícies ao redor do painel protegido
  (store `useConferenciaStore` e `NFeEntradaConferenciaPanel` não
  tocados): gerar contas a pagar, reabrir entrada (motivo mínimo de 10
  caracteres e desvincular alocações confirmando em seção, sem
  `confirm()`), gerar devolução ao fornecedor, resolver divergência
  (motivo curto e registro auditável), histórico/ajuste fiscal, conflito
  de regras fiscais, divisões de corrida/lote, equivalência/composição,
  cadastrar/vincular fornecedor e desvincular alocação Entrada × Venda
  viraram seções dedicadas (`DedicatedSection`/
  `InlineConfirmationSection`) preservando estado não salvo. Os wrappers
  protegidos (`FinanceiroEntradaBloco`, `ReaberturaEntradaBloco`,
  `DevolucaoEntradaBloco`, `EstoqueEntradaBloco`,
  `EquivalenciaEntradaBloco`) não foram editados; onde eles importam o
  nome antigo (`*Modal`), ele resta como alias sem overlay do componente
  em seção — renomear exige tocar os wrappers protegidos (decisão do PO).
- Restantes do sistema: Pedidos de Compra no `ListPageShell` com ações
  inline (sem dropdown); `MotivoAcaoDestrutivaModal` removido (sem uso);
  `alert()` do PDF comercial e `confirm()` do PDF de qualidade viraram
  toast com download automático do PDF; o componente `Modal` genérico,
  sem nenhum usuário, foi removido.

### Estado final da conversão (varredura 2026-12-11)

Fora de testes e dos primitivos `components/ui`, não resta superfície
viva de modal/dialog/alert-dialog/sheet/drawer/dropdown de ação nem
`confirm()`/`alert()`/`prompt()`, exceto os protegidos abaixo, que
exigem decisão do PO para converter porque vivem dentro de arquivos
protegidos:

- `Chatter.tsx`: Dialog "Excluir anexo?" (Chatter protegido).
- `FormShell.tsx`: drawer mobile do rail (`fixed inset-0`, `role=dialog`).
- `NFeEntradaConferenciaPanel.tsx`: Sheet "Contexto da Conferência"
  (sidebar mobile do painel protegido).
- `EstoqueEntradaBloco.tsx`: overlay fixo "Aplicar estoque físico"
  dentro do wrapper protegido de estoque (com ciência de alertas).

Classificados como não-superfície de ação: `PedidoCompraCombobox`
(popover de seleção/autocomplete) e os primitivos `components/ui`
(dialog/sheet/drawer/dropdown/popover), que só existem como biblioteca.

## Fidelidade rota a rota — Etapa 1 (2026-12-14, dev, sem commit)

- Abas nunca quebram linha: `ModuleTabs`, primitivo `TabsList` e a barra de
  abas da conferência de saída (a aba Histórico quebrava para a segunda
  linha) usam `flex-nowrap` + rolagem horizontal com `overflow-y-hidden`
  (sem setinhas verticais). Overrides locais com `flex-wrap` removidos
  (Produto, painel operacional, ajuste fiscal, representada).
- Contrato de navegação: `/representacao` (redirect) entrou no contrato com
  breadcrumb próprio; nenhum cartão visível de hub repete ícone dentro do
  módulo (CT-e Entrada e Visão geral do CRM ganharam ícones próprios).
  Cadastros do Financeiro continua fora das abas, como no protótipo.
- Cores: paleta solta (amber/emerald/red/blue/slate etc.) e variantes
  `dark:` mortas convertidas para os tokens semânticos
  (`warning`/`success`/`destructive`/`info`/`preparation` + `soft`) em 102
  arquivos; hex soltos viraram token. Restam paleta solta só nos protegidos
  (painel de conferência de entrada, bloco de estoque/equivalência), na
  Apuração Fiscal (guias DIFAL, etapa própria), no BI (etapa própria) e na
  demo de dev.
- Login no padrão (petrol/laranja, Archivo, labels ligadas); páginas
  placeholder mortas `Index`/`NotFound` removidas (sem rota nem import);
  título de `DedicatedSection` virou `h2` (a página mantém um único `h1`).
- Gates: typecheck 0 erros, build OK, vitest completo verde (ver relatório
  da etapa). Protegidos intocados: FormShell (gaveta mobile), Chatter,
  painel/wrappers da conferência de entrada, Auditoria, BI e DIFAL.
