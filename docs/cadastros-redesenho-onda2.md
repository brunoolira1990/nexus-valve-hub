# Redesenho de Cadastros — Onda 2

Autorizado por Bruno (2026-12-24 23:39; fila inteira 2026-12-25 "pode seguir
com todos ai" / "mao na massa"). Régua item a item: TOTVS, SAP, CIGAM,
Sankhya, Softland Metais e Sight Gestor. Sem deploy.

## Auditoria — o que já existia

- Cliente com limite de crédito, condição/dias de parcelas, transportadora e
  vendedor padrão, bloqueio, contatos múltiplos por tipo (com e-mail fiscal),
  endereços de entrega múltiplos, IE isento, SUFRAMA, dados bancários.
- Fornecedor/Transportadora com condição, prazo, placa/valor-km, bancário.
- Consulta CNPJ, consulta IE na SEFAZ e consulta CEP já integradas.
- Colaborador completo (documentos, vínculo por empresa, dependentes, acesso).
- Produto/família com múltiplas unidades (estoque/venda/compra/fiscal),
  peso por metro/peça/chapa, densidade e conversão dimensional — itens
  Softland/Gestor já cobertos; a lista só não mostrava.
- Empresa já tinha `empresa_pai` (matriz/filiais) e certificado A1.
- Listas eram básicas: sem KPI, sem filtro de status, poucas colunas;
  produto sem linha clicável.

## O que foi feito

### Backend (migration cadastros/0021, dev)

- **Cadastro compartilhado + condições por empresa** (decisão abaixo):
  `ClienteEmpresa` (limite, condição/dias, vendedor, desconto %, bloqueio
  com motivo), `FornecedorEmpresa` (condição/dias, prazo),
  `TransportadoraEmpresa` (valor/km). API `GET/POST
  /api/<cadastro>/<id>/vinculos-empresa/` (upsert por empresa, RBAC:
  usuário restrito só vincula empresa que acessa). Vínculos vêm no
  serializer (`vinculos_empresa`).
- **Inativação com motivo**: `motivo_inativacao` + `inativado_em` em
  cliente/fornecedor/transportadora/empresa; cliente ganha
  `motivo_bloqueio`; ações `POST .../inativar/` (com motivo) e
  `.../reativar/`; empresa ganha `ativo`. Criado/atualizado em
  cliente/fornecedor/transportadora.
- **Avaliação de fornecedor**: `AvaliacaoFornecedor` (qualidade/prazo/preço
  1–5, observação, quem avaliou, empresa), `GET/POST
  /api/fornecedores/<id>/avaliacoes/`, `avaliacao_media` e
  `avaliacoes_count` no serializer.
- **Resumo/KPIs**: `GET /api/<cadastro>/resumo/` (clientes, fornecedores,
  transportadoras, empresas, colaboradores): total/ativos/inativos,
  bloqueados e limite total (clientes), sem avaliação (fornecedores),
  matrizes/filiais e certificados vencendo em 30 dias (empresas).
- **Filtros** `?ativo=`, `?bloqueado=`, `?uf=` nas listas de cadastro.
- **Duplicidades**: `GET /api/clientes/duplicidades/` — mesmo CNPJ em mais
  de um tipo de cadastro (cliente × fornecedor × transportadora).
- **Histórico 360**: `GET /api/<cadastro>/<id>/historico/` — contagens de
  todos os registros ligados ao cadastro.

### Matriz / filiais (requisito Bruno 2026-12-25 04:09)

- Vínculo matriz→filiais já existia (`empresa_pai`); completado:
  `raiz_cnpj`, `sufixo_cnpj` (/0001, /0002...), `eh_matriz`, `eh_filial`,
  `filiais_count` na API; validação: filial com a **mesma raiz** da matriz,
  filial não tem filial, empresa não é filial de si mesma. Nexus segue
  matriz (sem pai) — nenhum backfill necessário.
- IE, endereço, certificado, estoque e faturamento já são por empresa
  (cada filial é uma Empresa completa no multiempresa).
- **Seletor de empresa agrupado**: matriz com suas filiais indentadas
  (sufixo e UF no rótulo) e opção **"grupo (matriz + filiais)"**.
- **Consolidado de grupo**: contexto `grupo:<id-da-matriz>` no header
  `X-Empresa-Id`/`?empresa=` filtra matriz+filiais em toda API com escopo
  (inclusive config compartilhada); RBAC por filial preservado (usuário
  restrito só soma as filiais que acessa; pedir grupo sem acesso à matriz
  = 403). Consolidado geral (`todas`) e empresa individual seguem iguais.
- Formulário de empresa: seletor só lista matrizes, com orientação de
  raiz/sufixo/IE própria.

### Frontend (padrão Onda 2/BI, sem modal, sem submenu)

- Listas de Clientes, Fornecedores, Transportadoras, Empresas,
  Colaboradores e Produtos redesenhadas: KPIs no topo, filtro de status
  (Todos/Ativos/Inativos, +Bloqueados em clientes), fantasia como linha
  secundária, cidade/UF, contato, limite/condição (cliente), prazo e
  avaliação com estrela (fornecedor), placa e valor/km (transportadora),
  matriz/filial com selo e indentação + regime e validade do certificado
  (empresas), cargo/departamento (colaboradores), unidade de
  estoque→venda e peso (produtos), status com motivo no tooltip, linhas
  clicáveis em todas (produto incluído), CNPJ mascarado.

### CNPJ alfanumérico (requisito Bruno 2026-12-25 04:24)

Validação, máscara, armazenamento e busca já aceitam o novo padrão da
Receita (14 posições: 12 alfanuméricas + 2 dígitos verificadores pelo
cálculo ASCII-48 módulo 11), sem quebrar CNPJs numéricos: backend
`apps/cadastros/utils.py` (`normalizar_cnpj`/`validar_cnpj`), frontend
`lib/cnpj.ts` + máscaras. Raiz/sufixo de matriz/filial funcionam com
letras. **Para o redesenho Fiscal**: aplicar o mesmo em NF-e/documentos
(chave de acesso, emitente/destinatário, DF-e) — não assumir só dígitos.

### Padrão de lista Onda 2 (requisito Bruno 2026-12-25 04:24 — replicar)

Bruno acha as listas do ERP feias; este é o padrão para todos os módulos:
KPIs no topo; busca + chips de filtro elegantes; linhas respiradas
(padding generoso, divisória suave, última linha sem borda); hierarquia
visual — nome em destaque com avatar de iniciais, dados secundários
discretos em segunda linha; badges de status; valores alinhados com
`tabular-nums`; hover claro com barra de destaque na linha clicável;
linha inteira clicável (ações com stopPropagation); CNPJ mascarado;
nada de tabela crua estilo planilha. Base: `ListPageShell` (summary +
filters) + `CadastroKpi`/`CadastroStatusFiltro`/`CadastroAvatar` +
`.nexus-table` em `index.css`.

## Decisões aguardando ok do Bruno

1. **Cadastros compartilhados entre empresas, condições por empresa**
   (padrão TOTVS/SAP/Sankhya): cliente/fornecedor/transportadora são
   únicos no grupo; limite/condição/desconto/bloqueio, prazo e valor/km
   podem ser definidos por empresa no vínculo. Os campos antigos do
   cadastro seguem como padrão geral quando não há vínculo. Alternativa
   (cadastro duplicado por empresa) foi descartada por gerar duplicidade.
2. **Consolidado de grupo** soma matriz+filiais; RBAC continua por filial
   (quem só acessa a filial não vê a matriz no grupo).
3. Filial obrigatoriamente com a mesma raiz de CNPJ da matriz (regra
   fiscal brasileira); empresa de outro grupo é outra matriz.
4. Avaliação de fornecedor é manual (notas 1–5); média simples das
   avaliações. Automação a partir de entregas/RNC fica para evolução.
5. Inativar não apaga: cadastro inativo sai das operações pelo filtro de
   status, com motivo registrado; excluir continua página dedicada.

## Testes de Cadastros deferidos (14 + 1 ambíguo)

Não foram enfraquecidos nem ajustados nesta entrega: o redesenho não mudou
o comportamento deliberado que eles contestam. Seguem aguardando a decisão
do Bruno registrada desde 2026-12-19 (conferir no gate desta entrega se a
contagem se mantém).

## Correção visual das listas (2026-12-25, print do Bruno em /colaboradores)

O padrão de lista tinha um furo: em telas com muitas colunas o nome
quebrava em 3 linhas, os badges de função empilhavam (7 numa linha
gigante) e a coluna Código do colaborador expunha número longo com
cara de CPF. Correção aplicada nas 6 listas (colaboradores, clientes,
fornecedores, transportadoras, empresas, produtos):

- `CadastroIdentidade`: avatar + nome em **uma linha** (trunca com
  reticências, nome completo no title) + detalhe discreto (fantasia/
  e-mail) em segunda linha; largura mínima garantida na 1ª coluna.
- Colaboradores: colunas Código e E-mail saíram; e-mail vira detalhe
  sob o nome e código longo é mascarado (`cód. •••43` — documento
  pessoal nunca inteiro em lista; código curto de matrícula aparece).
  Funções resumidas em 2 badges + `+N` (lista completa no title).
- CNPJ, cidade/UF, placa, NCM, preço e datas com `whitespace-nowrap`;
  contato/condição/material truncam; descrição do produto em no
  máximo 2 linhas. Linhas reais medidas no dev: 68–76px uniformes.
- Backend dev reiniciado: estava com código anterior ao commit
  (`--noreload`), por isso os KPIs de resumo davam 404 e apareciam "—".

## KPIs úteis e detalhe 360 (2026-12-25, print do Bruno em Clientes)

O KPI "LIMITE DE CRÉDITO R$ 100,00 soma dos clientes ativos" não dizia
nada — somar limite de crédito como valor foi removido do backend
(`limite_credito_total`) e da tela. KPI agora só com número útil:

- Clientes: ativos (+ novos no mês), bloqueados, com limite definido
  (+ sem contato).
- Fornecedores: ativos (+ novos no mês), sem avaliação, sem contato
  (+ inativos).
- Transportadoras: ativas (+ novas no mês), sem placa padrão
  (+ com valor/km), sem contato (+ inativas).
- Empresas: ativas (+ matrizes/filiais), certificado vencendo em 30
  dias, certificado vencido/sem validade.
- Colaboradores: ativos (+ novos no mês), com acesso ao sistema, sem
  e-mail (+ inativos).
- Produtos: total com filtros, sem NCM efetivo (contagem real),
  nesta página.

Detalhe rico estilo 360 no topo da edição de cliente, fornecedor,
transportadora e empresa (`GET /api/<cadastro>/<id>/visao-360/`,
`Cadastro360Panel`): KPIs do relacionamento (a receber/a pagar,
vencido, crédito usado x limite, total vendido/comprado, última
NF-e, certificado, obrigações SPED), condições por empresa, listas
recentes clicáveis (propostas, pedidos, NF-e, títulos, contatos,
filiais, usuários, lançamentos), dados/contato/endereço/bancário/
fiscal com CNPJ mascarado (alfanumérico aceito) e conta mascarada.
Documentos respeitam o RBAC de empresa do usuário. O formulário de
edição continua abaixo, seccionado como já era.
