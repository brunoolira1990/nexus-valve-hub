# RBAC — Onda 2, Módulo 2

Quem acessa qual empresa e qual módulo. A spec/roadmap não detalham
papéis da Onda 2; o desenho reaproveita os grupos Django existentes
(`create_groups`: admin, administrador, operador, comercial, compras,
financeiro, estoque, produtos, consulta, qualidade, fiscal).

## Modelo

- `UsuarioEmpresaAcesso` (`apps/core/models.py`): vínculo
  usuário↔empresa com `papel` (admin/gestor/operador/visualizador),
  `modulos` (lista de ids; os mesmos da grade do frontend) e `ativo`.
- Lógica em `apps/core/rbac.py`; enforcement na camada única de escopo
  (`apps/core/empresa_escopo.py`) + `RbacPermission` reutilizável
  (a ViewSet declara `rbac_modulo`).

## Regras

- Superusuário e grupo `admin`/`administrador`: acesso total, sempre.
- **Transição:** usuário sem nenhum vínculo mantém o acesso legado
  total. Criar o primeiro vínculo restringe; remover o último devolve
  o acesso total. Ninguém perde acesso na migration.
- Módulos do vínculo: papel admin = todos; lista não vazia = ela;
  lista vazia = módulos dos grupos Django do usuário (ou todos, sem
  grupo).
- Visualizador: somente leitura (403 em escrita).
- Empresa sem acesso pedida por header/`?empresa=`/corpo numa API de
  dados: **403**. No contexto do app, a empresa ativa cai para uma
  permitida (não trava a abertura com escolha persistida revogada).
- Consolidado (`todas`) e listagem sem contexto, para usuário
  restrito: só as empresas dos vínculos.
- Gestão de acessos: só admin global. Papel admin de uma empresa não
  gerencia acessos.

## Superfícies

- `GET /api/app/contexto/`: `empresas` só permitidas + payload `rbac`
  (acesso_total, legado, restrito, papel, papeis_por_empresa, modulos,
  pode_gerenciar_acessos).
- CRUD: `/api/rbac/acessos/` (+ `catalogo/`, `usuarios/`), só admin.
- `rbac_modulo` aplicado em: financeiro (contas, categorias, centros,
  títulos, créditos, baixas, conciliação), comercial (propostas,
  pedidos de venda), compras (pedidos de compra), contábil (plano,
  lançamentos), fiscal (NF-e saída), cadastros (empresas, clientes,
  fornecedores, transportadoras), catálogo (produtos, famílias),
  qualidade (certificados de qualidade). Demais APIs seguem só com
  autenticação até serem classificadas por módulo.
- Frontend: seletor de empresa lista só as permitidas (contexto);
  grade de módulos e favoritos/recentes escondem módulos sem
  permissão; rota direta sem permissão mostra a página dedicada
  "Acesso negado" (sem modal, sem submenu lateral); gestão em
  `/administracao/acessos` (hub Cadastros), formulário inline.

## Decisões aguardando ok do Bruno

1. Papéis admin/gestor/operador/visualizador por empresa.
2. Transição legado-sem-vínculo = acesso total.
3. Consolidado restrito = só empresas permitidas (não é só-admin).
4. Gestão de acessos só para admin global.
