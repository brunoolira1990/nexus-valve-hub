# Fiscal — redesenho total (Onda 2)

Entrega de 2026-12-25 no dev do notebook, sem deploy e sem emissão ou
transmissão real à SEFAZ. Pedido do Bruno: "redesenho total do modulo
fiscal completo, tudo" + "se precisar novas funções tbm, pode" +
regra geral de adicionar o que falta e tirar/ajustar o que não serve.

## Auditoria do que existia

O Fiscal já era o módulo mais extenso do ERP (NF-e saída/entrada,
CT-e, manifestação DF-e, apuração, guias DIFAL/FCP, regras/reforma,
numeração, carta de correção, cancelamento, SPED no Contábil M11 e
NFS-e de representação no M6), mas tinha buracos claros:

- **MDF-e não existia** (nenhum model, tela ou importação).
- **Certificado digital sem painel**: só campo no cadastro da
  empresa; `/certificados` é certificado de qualidade. Vencimento do
  A1 só aparecia como pendência no Contador.
- **Sem painel fiscal do mês**: havia BI (`/dashboard/fiscal`) e
  painel gerencial do histórico importado, mas nenhuma tela de
  pendências acionáveis (manifestação parada, guia vencida, NF-e
  rejeitada, certificado vencendo, rascunho esquecido).
- **Sem livro de documentos** do período exportável (CSV) reunindo
  saída/entrada/CT-e/MDF-e por empresa/grupo/consolidado.
- **Listas com linhas gigantes** (medido em screenshot autenticado
  antes da mudança): NF-e saída 291px, Central DF-e 292px, CT-e
  entrada 245px no desktop; 676–984px no celular. Causa: botões de
  texto empilhados na coluna de ações — mesmo defeito que o Bruno
  apontou em Colaboradores/Clientes.
- **CNPJ alfanumérico quebrado em pontos fiscais**: geração da
  chave de acesso rejeitava/removia letras do CNPJ, serializadores
  de entrega/retirada exigiam "14 dígitos numéricos" e a
  normalização de chave da manifestação removia letras. CNPJ novo
  pode ter letras e a chave de acesso carrega o CNPJ nas posições
  7–20.
- Dívida de testes pré-existente (detalhe abaixo).

## Benchmark item a item (TOTVS, SAP, CIGAM, Sankhya, Softland, Gestor)

| Item dos ERPs de referência | Situação no Nexus | Ação nesta entrega |
|---|---|---|
| Painel fiscal com pendências e vencimentos | Só BI/histórico | **Novo Painel Fiscal** com KPIs do mês e pendências clicáveis |
| MDF-e (emissão, encerramento, cancelamento) | Inexistente | **Novo módulo MDF-e** (cadastro, importação XML, vínculo NF-e/CT-e, encerrar/cancelar); transmissão SEFAZ fora, decisão do Bruno |
| Controle de certificado digital e vencimento | Campo solto na empresa | **Nova tela Certificados Digitais** com alerta 30 dias/vencido/ausente |
| Livros fiscais / relatórios do período | SPED no Contábil, sem livro simples | **Nova tela Livros e Relatórios** + CSV; atalhos apuração/SPED/contador/guias |
| Manifestação do destinatário / DF-e | Existia (Central DF-e) | Mantido; ações compactadas; bug real corrigido (abaixo) |
| NF-e saída/entrada, CT-e, CC-e, cancelamento, inutilização | Existia | Mantido; ações das listas compactadas (ícone + título/aria) |
| Apuração ICMS/IPI/PIS/COFINS, guias DIFAL/FCP | Existia | Mantido; entra no painel como pendência/KPI |
| Regras fiscais e Reforma Tributária (IBS/CBS) | Existia (cenários, simulador, reforma-2027) | Mantido; atalho no painel |
| Numeração por empresa/série/ambiente | Existia sem visão consolidada | Painel lista numerações ativas do escopo |
| Multiempresa, matriz/filiais, grupo, RBAC | Base pronta (Onda 2) | Tudo novo já nasce com escopo do seletor + RBAC `fiscal` |
| CNPJ alfanumérico (Receita) | Cadastros ok; Fiscal removia letras | Chave de acesso, DV ASCII-48, serializadores e manifestação corrigidos |
| NFS-e | M6 representação (manual externo) | Integrada via atalhos/pacote do contador; emissão continua manual do Bruno |

## O que foi construído

Backend (`apps.fiscal`, migration `0095_mdfe_redesenho_fiscal`):

- Model `Mdfe`: empresa, número/série/chave (única por empresa),
  status rascunho/autorizado/encerrado/cancelado, rota UF/município,
  placa, motorista, valor/peso da carga, chaves NF-e/CT-e vinculadas,
  protocolos, encerramento/cancelamento com motivo, XML importado.
- `apps/fiscal/cnpj_alfanumerico.py`: normalização de chave (44
  posições alfanuméricas), DV da chave com ASCII-48 (idêntico para
  chave só numérica), CNPJ da chave, formatação com letras.
  `montar_chave_acesso_nfe` e extração série/número aceitam CNPJ
  com letras; entrega/retirada aceitam 14 caracteres com letras;
  manifestação não remove mais letras da chave.
- APIs novas, todas com RBAC `fiscal` e escopo do seletor (empresa,
  grupo matriz+filiais ou consolidado `todas`):
  - `GET /api/fiscal/painel/?ano&mes` — KPIs úteis do mês (saídas
    autorizadas + valor, rejeitadas, entradas, CT-e + frete, DF-e
    aguardando manifestação, guias abertas + valor, MDF-e abertos,
    certificados em alerta), pendências clicáveis com severidade,
    apuração do período, numerações ativas e certificados.
  - `GET /api/fiscal/certificados-digitais/` — A1 por empresa:
    validade, dias restantes, situação (válido/vencendo ≤30d/
    vencido/sem certificado/sem validade). Senha/arquivo nunca
    expostos.
  - `GET /api/fiscal/livros-relatorios/?ano&mes[&formato=csv]` —
    livro de documentos (NF-e saída/entrada, CT-e, MDF-e), resumo
    por tipo e CSV `;` com BOM para o contador.
  - `/api/fiscal/mdfe/` CRUD + `resumo/`, `encerrar/` (só
    autorizado), `cancelar/` (motivo ≥15 caracteres, padrão SEFAZ),
    `importar-xml/` idempotente por empresa+chave (lê chave, série,
    número, emissão, UFs, chaves vinculadas, carga e protocolo).
    **Nada é transmitido à SEFAZ.**

Frontend (sem modal, sem submenu lateral, breadcrumb do shell,
linhas clicáveis, padrão de lista do Cadastros):

- `/fiscal/painel` — Painel Fiscal (KPIs, pendências, atalhos das
  áreas, numerações, certificados).
- `/fiscal/mdfe`, `/fiscal/mdfe/novo`, `/fiscal/mdfe/:id`,
  `/fiscal/mdfe/importar-xml` — lista com KPIs/chips/busca e
  detalhe em página dedicada (salvar, encerrar, cancelar com
  motivo, importar XML).
- `/fiscal/certificados-digitais` e `/fiscal/livros-relatorios`
  (competência, resumo por tipo, tabela, baixar CSV).
- Navegação do módulo Fiscal ganhou Painel Fiscal, MDF-e,
  Certificados Digitais e Livros e Relatórios (ícones próprios).
- **Ações compactadas** em NF-e saída, NF-e entrada, Central DF-e e
  CT-e entrada: ícone só, com `title`/`aria-label` preservando o
  nome da ação; CT-e com linha clicável. Máscara de CNPJ da Central
  DF-e aceita letras.

## Dívida de testes investigada

Rodada inicial: 51 testes, 14 falhas + 10 erros. Classificação:

1. **Defeito real — manifestação**: `extrair_corgao_xml_evento`
   recebia o evento assinado em `bytes` e quebrava com
   `AttributeError: 'bytes' object has no attribute 'iter'`.
   Corrigido na causa: as funções de `uf_chave.py` aceitam
   bytes/str/Element. O teste `test_baixar_xml_nao_gera_financeiro`
   importava modelos financeiros que não existem mais
   (`ContaPagar/ContaReceber`) e usava FK fictícia `id=99`;
   atualizado para `TituloFinanceiro` e registro histórico real —
   a asserção ficou mais forte, não mais fraca.
2. **Comportamento deliberado — trava da decisão fiscal humana**:
   estoque só aplica com decisão humana registrada e auditável
   (snapshots de produto/empresa/finalidade conferem). Os fixtures
   de conferência/barra não registravam a decisão; passaram a
   registrar (origem manual, valores e snapshots). Dois testes
   antigos esperavam bloqueio/alerta pela regra mesmo com decisão
   manual — a decisão manual é o override auditável do operador,
   então os testes agora removem a decisão e provam que sem ela
   nada aplica. **Decisão aguardando ok do Bruno** (abaixo).
3. **Defeito real menor — mensagem**: segunda aplicação dizia só
   "Estoque já aplicado."; alinhado para "Conferência já teve
   estoque físico aplicado."
4. Testes novos do redesenho tinham fixture sem cliente na NF-e de
   saída (constraint de exatamente um de cliente/fornecedor);
   corrigido o fixture.

## Gates

- Backend fiscal focado: **51/51** (redesenho 6, aplicação de
  estoque conferência/barra, manifestação, CT-e captura) — antes
  eram 14 falhas + 10 erros na mesma rodada.
- Regras fiscais: o motor de entrada voltou a expor resultado
  consultivo (regra, divergências, valores esperados) sem liberar a
  trava da decisão humana — de 45 falhas + 7 erros em 102 testes
  (entrada + sugestão segura + reforma etapa 1 + Contador) para
  **50/53** no recorte motor/especificidade. Restam: testes de API
  da conferência esperando o formato antigo (`itens` na raiz; hoje
  é `conferencia` com chegada) e 1 teste da sugestão segura
  (REVISAO_NECESSARIA x PENDENTE_DECISAO) — dívida documentada,
  sem enfraquecer teste. Reforma etapa 1 e Contador passaram na
  rodada de 102.
- Frontend: typecheck 0 erros; vitest novo + vizinhos
  (Central DF-e, navegação, guias) **27/27**; pasta fiscal +
  manifestação/entrada **23/23**.
- Build de produção: JS único (`index-*.js`), sem
  `localhost:8000`. Sem deploy.

## Telas olhadas (regra visual do Bruno)

Screenshot autenticado desktop 1440×1000 + celular 390×844, antes
e depois, sem overflow horizontal em nenhuma:

- Antes: NF-e saída, NF-e entrada, Central DF-e, CT-e entrada,
  apuração, guias, SEFAZ, dashboard fiscal, regras, painel
  histórico (10 rotas × 2).
- Depois: Painel Fiscal, MDF-e lista/novo/importar, Certificados
  Digitais, Livros e Relatórios, NF-e saída/entrada, Central DF-e,
  CT-e entrada.
- Altura de linha desktop: NF-e saída **291px → 99px**, Central
  DF-e **292px → 82px**, CT-e entrada **245px → 123px** (badges de
  classificação resumidos a 2 + nomes truncados com título).
- Painel conferido visualmente: KPIs reais do dev (49 DF-e
  aguardando manifestação, certificado vencendo em 27 dias),
  pendências clicáveis e breadcrumb Fiscal › Painel Fiscal.
- "temErro" do script em NF-e saída/entrada/CT-e é falso positivo
  do texto da tela (status "Erro transmissão"/"Rejeitada"), não
  erro de carregamento — confirmado no screenshot.

## Decisões aguardando ok do Bruno

1. **MDF-e transmissão SEFAZ**: esta fase é gestão (cadastro/XML/
   encerramento interno). Emitir/encerrar/cancelar na SEFAZ pelo
   ERP é fase seguinte, só com ordem dele (ele emite documento
   fiscal).
2. **Trava da decisão fiscal humana**: confirmar que estoque de
   entrada só aplica com decisão humana registrada e que a decisão
   manual prevalece sobre severidade/sem-regra (override auditável).
3. **Modais legados** ainda existentes em telas antigas do Fiscal
   (cancelamento/inutilização/ajustes): converter tudo para página
   dedicada é leva própria; telas novas já nascem sem modal.
4. Pendências anteriores que seguem abertas: forçar
   `empresa_emitente` não-nulo, unicidade da Corrida global x por
   empresa, 14 testes de Cadastros adiados.
