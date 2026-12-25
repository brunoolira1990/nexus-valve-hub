# Auditoria total — pontas abertas (Bruno, 25/12/2026)

Regra do Bruno: "o sistema todo tem que se conversar, tudo rastreado, tudo
ligado" e "faça uma auditoria total, veja se tem pontas abertas".
Auditoria feita lendo o código dos dois lados (frontend + backend) e
conferindo telas renderizadas. Este documento registra o que foi achado,
o que foi fechado na mesma leva e o que ficou pendente com dono/decisão.

## Fechado nesta leva

### Formulários de cadastro (commit `0b449dd`)
- Formulários espremidos/poluídos: seções largas com respiro, campos em
  2 colunas largas, sem card dentro de card.
- Chatter espremido na lateral (rolagem horizontal, histórico vazio
  ocupando espaço): saiu da lateral dos cadastros; virou seção larga
  recolhida "Histórico e notas internas" no fim da página; cadastro novo
  não mostra nada. Documentos (cotação, contrato, pedido de
  representação, regra fiscal) mantêm o painel, sem rolagem horizontal.
- 360 recolhido por padrão (barra com KPIs principais); cards de dados
  largos, razão social/endereço em 1 linha, campo vazio não vira "—".

### Links do 360 filtrados na entidade (commit `ee0628d`)
- Bug relatado: título recente do cliente abria a lista genérica de
  contas a receber. Agora abre aquele título; "Ver todos" e KPI abrem a
  lista já filtrada (cliente/fornecedor), com chip "Filtrado por…".
- Idem fornecedor (títulos a pagar), transportadora (NF-e e CT-e, com
  filtro novo na API de NF-e saída), empresa (acessos filtrados por
  empresa/usuário, SPED da empresa mesmo com outra ativa).
- Listas de destino leem o filtro da URL: propostas, pedidos de venda,
  NF-e saída, pedidos de compra, NF-e entrada, CT-e, títulos.
- KPI do 360 clicável; "Ligado a: …" mostra as relações; vínculo por
  empresa leva ao cadastro da empresa.

### Cruzamentos do sistema (commit `a0804e1` + leva seguinte)
- Pedido de venda → "Ver proposta" abre a proposta, não a lista.
- Análise financeira → número da proposta abre a proposta.
- Atendimentos → PV e NF-e abrem o documento.
- Contrato de representação → NFS-e abre aquela NFS-e (`?nfse=`), contas
  a receber abrem o título; corrigido vazio que escondia contas.
- Título financeiro → cliente/fornecedor, NF-e de origem (saída e
  entrada) e rateio sem recarregar a página.
- NF-e de saída → cliente e pedido de venda.
- Comissões internas → pedido do extrato; fechamento de representação →
  pedido; canhoto → expedição.
- Cadastro rápido (busca de cliente/fornecedor, crédito) abre
  `/clientes/novo` / `/fornecedores/novo`, não a lista.
- CRM: "Ver agenda" da conta abre atividades daquele cliente (filtro
  novo na API).
- RH: férias/ponto/benefícios/folhas a partir do colaborador chegam com
  o vínculo filtrado e pré-selecionado.
- Editar título financeiro era botão morto ("disponível em breve"):
  agora edita descrição, vencimento, valor e observações no próprio
  detalhe e salva via API.
- Placeholder removido: aba "Atividades — Em breve" do Chatter.
- Código morto removido: `ModuloEmBreve.tsx` (não importado).
- Rota inexistente mostra "Página não encontrada" em vez de cair no
  login (mascarava link quebrado).
- `console.log` removido da Apuração Fiscal.

## Pendente — decisão do Bruno ou leva própria (priorizado)

1. **Regras fiscais sem tela de criação** — cards "Nova
   classificação/cenário (em breve)" em Regras Fiscais; criar
   classificação/cenário hoje não tem UI. Leva própria de Fiscal.
2. **EFD Contribuições** — botão permanentemente desabilitado "em
   preparação" na Apuração Fiscal. Depende de decidir gerar o arquivo.
3. **Dossiê de crédito — integrações externas** — botões desabilitados
   e sinalizados na tela (consulta externa paga?). Decisão de custo.
4. **Admin de e-mails** — criar/apagar caixa depende do helper do
   servidor (`deploy/email-helper/`), ainda não instalado; sem ele a
   tela vira aviso. Instalar com o deploy (decisão já registrada).
5. **Detalhe de cliente/fornecedor** — não existe rota de detalhe, só
   `:id/edit` (com 360 recolhido). Links de volta apontam para o
   cadastro com 360; se o Bruno quiser página de detalhe própria, é
   redesenho de Cadastros.
6. **NF-e → contas quando `financeiro_gerado=true` sem vínculo** — três
   telas caem na lista genérica; suspeita de flag sem título ligado no
   backend. Investigar com um caso real antes de mexer.
7. **Fluxos clicados ponta a ponta** — proposta→pedido→NF-e→título→
   baixa, compra→recebimento→estoque→título, expedição→canhoto,
   comissão→fechamento→título, folha→título/lançamento,
   contrato→comissão→NFS-e: auditados por código e telas; a prova
   clicando com dados de teste fica para a leva de homologação pré-deploy
   (não criar documento fiscal/financeiro de teste sem combinar).
8. **Multiempresa/RBAC** — escopo conferido nos cruzamentos acima
   (SPED/acessos); varredura completa de vazamento entre empresas fica
   com a homologação pré-deploy, com usuário restrito de teste.

## Como conferir rápido
- Cliente 14 → abrir Visão 360 → clicar num título recente: abre o
  título. KPI "A receber em aberto": lista só dele, com chip de filtro.
- Qualquer cadastro: formulário largo na primeira tela, sem Chatter na
  lateral; histórico recolhido no fim.
