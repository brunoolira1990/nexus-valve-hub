# Ponte CRM↔Comercial — Onda 2, Módulo 8

Conversão rastreável do lead ao pedido, integrada ao Multiempresa (M1),
ao RBAC (M2) e ao Vendedor Externo/carteira (M4). Sem deploy: só dev.

## Auditoria do que já existia (reaproveitado, não duplicado)

- **CRM**: `Lead` (origem, UTM, cliente/responsável), `Oportunidade`
  (etapa/status, valor, probabilidade, próxima ação), itens de escopo
  técnico, stakeholders, `Atividade` (lead/oportunidade), históricos de
  lead e de oportunidade, funil (`resumo-funil`), dashboard do CRM
  (KPIs, funil de conversão, carteira por responsável, motivos de
  perda, fila prioritária) e Conta 360° (`/crm/contas/<cliente>/resumo/`).
- **Comercial**: `Proposta.oportunidade` já ligava proposta↔oportunidade
  (com validação de cliente), tela de proposta pré-carregava a
  oportunidade (`/propostas/nova?oportunidade_id=`), conversão
  proposta→pedido (total/parcial) com itens rastreados, e a
  sincronização de ciclo (`crm/services/ciclo_comercial.py`) avançava
  etapa/status e registrava históricos sem sobrescrever decisão manual.
- **Não existia**: empresa/RBAC/vendedor externo no CRM (qualquer usuário
  autenticado via tudo, de qualquer empresa); registro de conversão
  (quem/quando/origem); conversão direta lead→oportunidade e
  oportunidade→proposta com cliente/itens herdados; follow-up ligado à
  proposta; origem reportável (funil por origem, taxas entre etapas);
  NF-e e linha do tempo unificada na conta; rastreabilidade completa
  lead→oportunidade→proposta→pedido→NF-e numa leitura só.

## O que o Módulo 8 acrescentou

Migration `crm 0007_ponte_crm_comercial_onda2` (só dev, com backfill):

- `empresa` em `Lead`, `Oportunidade` e `Atividade` (legado recebe a
  empresa padrão Nexus no backfill; criação nova herda a empresa ativa
  do contexto `X-Empresa-Id`/`?empresa=`).
- `Oportunidade.origem`: snapshot da origem do lead na conversão
  (vazio herda do lead — `origem_efetiva`).
- `Atividade.proposta`: follow-up ligado à proposta (próxima ação,
  vencimento, responsável), herdando oportunidade/lead/empresa da
  proposta; a constraint aceita lead, oportunidade **ou** proposta.
- `ConversaoCrmComercial`: registro de cada salto da cadeia
  (lead→oportunidade, oportunidade→proposta, proposta→pedido) com
  quem converteu, quando, origem do lead, empresa e valor; idempotente
  por destino (constraints únicas parciais). Gravado também pelos
  caminhos antigos (sincronização de ciclo), e o backfill registra as
  conversões históricas já existentes.

APIs (todas com escopo de empresa e `rbac_modulo='crm'`; vendedor
externo só vê o dele — responsável, carteira ou proposta dele):

- `POST /api/crm/leads/<id>/converter-oportunidade/` — lead vira
  oportunidade herdando cliente/responsável/origem/empresa;
  idempotente (devolve a oportunidade aberta existente; `forcar=1`
  cria outra).
- `POST /api/crm/leads/<id>/gerar-proposta/` — lead → oportunidade →
  proposta numa ação só (cliente avulso quando o lead não tem cadastro).
- `POST /api/crm/oportunidades/<id>/gerar-proposta/` — proposta criada
  pelo serializer comercial padrão (defaults, recálculo, histórico,
  sync), com cliente herdado e itens do escopo técnico como preço
  manual estimado, sem redigitar.
- `GET /api/crm/oportunidades/<id>/rastreabilidade/` — cadeia completa
  lead → oportunidade → propostas → pedidos → NF-e + conversões.
- `GET /api/crm/contas/<cliente>/historico/` — linha do tempo unificada
  do cliente (CRM, follow-ups, propostas, pedidos, NF-e, conversões);
  a Conta 360° também ganhou NF-e, conversões, follow-ups de proposta
  e o histórico embutido.
- `GET /api/crm/conversoes/` — conversões filtráveis (tipo, origem,
  lead/oportunidade/proposta/pedido).
- `GET /api/crm/dashboard/` ganhou `taxas_conversao`
  (lead→oportunidade→proposta→pedido), `por_origem` (leads,
  oportunidades, propostas, pedidos e valores por origem),
  `followups_proposta` (pendentes/vencidos/hoje/próximos) e
  `conversoes_recentes` — e passou a respeitar empresa/RBAC/vendedor
  externo (antes ignorava os três).
- Proposta expõe `lead_id/nome`, `origem_lead(_label)`,
  `proximo_followup` e `followups_pendentes`; pedido expõe
  `oportunidade_id/titulo`, `lead_id/nome` e `origem_lead(_label)`
  (rastreabilidade reversa).

Telas dedicadas (grade CRM, breadcrumb via shell, sem modal, sem
submenu lateral, linhas clicáveis):

- `/crm/ponte` — **Ponte CRM ↔ Comercial**: KPIs de conversão no padrão
  BI, funil com barras e taxa por etapa, origem do lead em tabela
  clicável (abre leads filtrados), follow-ups de proposta e conversões
  recentes clicáveis até o documento.
- Lead: botões **Converter em oportunidade** e **Gerar proposta**
  (direto), além da nova oportunidade manual existente.
- Oportunidade: botão **Gerar com itens do escopo** (direto), origem do
  lead no resumo e cadeia de rastreabilidade
  lead → oportunidade → proposta → pedido → NF-e com quem converteu.
- Conta do cliente: CNPJ mascarado, NF-e da conta, histórico unificado
  clicável e origem nos leads vinculados.
- Atividades: vínculo com proposta na lista/detalhe (ID + número/cliente
  clicável), filtro "somente follow-up de proposta"
  (`/crm/atividades?somente_proposta=1`) e nova atividade aceitando
  `?proposta_id=`.

## Decisões aguardando ok do Bruno

1. **Converter lead é idempotente**: se já houver oportunidade aberta
   do lead, o botão abre a existente em vez de duplicar (forçar outra
   só via API `forcar=1`). Se ele preferir sempre criar nova, muda.
2. **Proposta gerada direto nasce com os itens do escopo a preço
   manual estimado** (validade 15 dias) para o vendedor ajustar na tela
   da proposta; sem itens de escopo, nasce vazia. O fluxo manual
   ("Gerar proposta" abrindo a tela pré-carregada) continua existindo.
3. **Follow-up de proposta pede o ID da proposta** no formulário da
   atividade (número/cliente aparecem depois de salvar); seletor com
   busca de proposta fica para quando ele pedir — mesmo padrão do M7.
4. **Vendedor externo no CRM** enxerga lead/oportunidade/atividade
   quando é o responsável (colaborador vinculado), quando o cliente
   está na carteira dele ou quando a proposta é dele; conta fora disso
   responde 404. Sem colaborador vinculado ao vendedor, vale
   carteira/proposta.
5. **Backfill de empresa**: registros antigos do CRM foram atribuídos
   à empresa padrão (Nexus). Se algum lead/oportunidade antigo for da
   Vex, é trocar a empresa no registro (campo `empresa_id` na API).
6. Conversões históricas do backfill não têm usuário (quem converteu
   não era registrado antes); as novas registram.
