# Expedição redesenhada + app do motorista + canhoto assinado na tela (Onda 2)

Desenho aprovado pelo Bruno (2026-12-25 02:44–02:52): motorista sai com
pedido de compra para **coletar** ou com NF-e para **entregar na
transportadora ou no cliente** (tipo Link Monitoramento); assinatura na
tela do entregador e NF-e marcada **entregue**. Dev do notebook, sem deploy.

## Auditoria (o que já existia)
Expedição já tinha: separação/conferência de itens, romaneio PDF,
etiquetas, volumes/peso, eventos/timeline, status com máquina de
transições, multiempresa/RBAC e canhoto histórico com upload (M5).
Faltava: rota do dia do motorista, atribuição de motorista usuário,
status chegou/coletado no fluxo, assinatura na tela com foto/localização
e a NF-e marcada entregue.

## O que entrou
- **App do motorista** (`/expedicao/motorista`, celular primeiro):
  rota do dia em ordem (reordenável), coleta × entrega identificadas,
  endereço/contato/telefone, botão Navegar (Maps), **Saí / Cheguei**,
  ocorrência com descrição e conclusão assinada. Motorista vê **só a
  rota dele**; gestor vê todas e filtra por motorista.
- **Assinatura na tela** (`/expedicao/motorista/:id/assinar`): quem
  recebe assina com o dedo no celular do entregador (canvas), nome e
  documento, foto opcional da entrega, localização, data/hora. Upload
  do canhoto em papel continua como alternativa.
- **NF-e entregue**: ao assinar, `NFeSaida.entregue_em`,
  `entrega_local_tipo` (CLIENTE/TRANSPORTADORA) e recebedor são
  gravados — vale para entrega no cliente e na transportadora.
- **Coleta**: parada com pedido de compra conclui como
  `RETIRADO_FORNECEDOR`, com assinatura de quem entregou a mercadoria.
- **Painel de expedição**: KPIs úteis (paradas/coletas de hoje,
  aguardando separação, motorista na rua, chegou ao local, entregues
  hoje, canhotos pendentes, ocorrências), alerta de expedições ativas
  sem motorista e atalhos para rota/canhotos.
- **Cadastro da expedição**: motorista da rota (usuário), destino
  (cliente/transportadora/fornecedor-coleta), data e ordem da rota.
- **Canhotos**: método (tela/upload/manual), local, links para
  assinatura e foto da entrega.
- Backend: status `CHEGOU_LOCAL`, campos de rota/motorista/destino na
  expedição, assinatura/foto/geo/método/local no canhoto, API
  `/api/motorista/` (rota, opções, ação, concluir, reordenar) com
  escopo multiempresa + RBAC `estoque-logistica`; migrations
  `expedicao/0007` e `fiscal/0096` aplicadas no dev.
- Benchmark TOTVS/SAP/CIGAM/Sankhya/Softland/Gestor: romaneio,
  conferência, volumes/peso e rastreio por eventos já existiam e foram
  mantidos; mobilidade com aprovações/assinatura (Sankhya) e rota do
  motorista (Link Monitoramento) foram o complemento. Sem modal, sem
  submenu, breadcrumb, listas no padrão novo.

## Telas olhadas (screenshot autenticado, desktop + celular)
Painel de expedição (desktop 1440px), rota do motorista (desktop e
celular 390px), assinatura da entrega (celular 390px) e canhotos
(desktop), com dados reais do dev e paradas de coleta/entrega criadas
para a conferência (removidas depois, junto com o usuário temporário).
Defeitos achados e corrigidos: transição `MOTORISTA_ENVIADO →
CHEGOU_LOCAL` faltando na máquina de estados (teste pegou), breadcrumb
da rota rotulando "Detalhe da expedição" e 3 erros de tsc nas páginas
novas (assinatura de `apiErrorMessage`).

## Decisões aguardando ok do Bruno
1. Assinatura na tela é obrigatória para concluir pelo app (upload do
   canhoto em papel é a alternativa aceita); registro manual no painel
   continua sem assinatura.
2. Motorista precisa de usuário do ERP atribuído na expedição para ver
   a rota dele; sem atribuição, só gestor enxerga.
3. Localização é registrada nos eventos (saiu/chegou/concluiu), sem
   rastreamento contínuo em tempo real.
4. Entrega na transportadora marca a NF-e entregue igual à do cliente
   (com `entrega_local_tipo` diferenciando).

## Gates
- Backend novo: 8 testes (rota só do motorista, gestor filtra,
  sair/chegar/entregar assinado marca NF-e, transportadora, coleta com
  pedido de compra, sem assinatura recusado, parada de outro recusada,
  ocorrência/reordenar, KPIs do painel).
- Backend `apps.expedicao` completo: 47 testes OK.
- Frontend: vitest completo 255/257 arquivos, 1650/1652 testes; as 2
  falhas são alheias ao módulo (timeout de ContratoDetalhe, que passa
  isolado, e `dfeOrganizacao401022` esperando botão "Detalhes" já
  renomeado no redesenho Fiscal). Direcionado do módulo 12/12.
  `tsc --noEmit` 0 erros no host; build com JS único, sem
  `localhost:8000`, `baseURL:"/api"`.
