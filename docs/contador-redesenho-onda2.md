# Contador — redesenho total (Onda 2)

Entrega de 2026-12-25 no dev do notebook, sem deploy. Bruno achou o
módulo "fraco" (2026-12-24): era só um formulário de exportar XMLs e
um placeholder "SPED em desenvolvimento", apesar de o Contábil/SPED
(M11) já existir.

## Auditoria do que existia

- Frontend: só `/contador/exportar-xmls` (período/tipo/ZIP) e
  `/contador/sped` como tela "em breve".
- Backend: `GET /api/contador/exportar-xmls/` sem escopo de empresa,
  sem seletor/grupo/consolidado e sem RBAC de módulo — qualquer
  usuário autenticado exportava XMLs de todas as empresas.
- Não filtrava status/ambiente: documento de homologação ou não
  autorizado com XML podia ir para o contador.
- Sem NFS-e, guias, relatórios, apuração, SPED, manifesto, hash ou
  prévia de contagens; documento sem XML sumia em silêncio.
- Sem painel de pendências, checklist, pacote de fechamento,
  histórico de envios/downloads ou perfil de contador externo.
- O M11 Contábil já tinha partida dobrada, balancete/DRE, fechamento
  de período e obrigações SPED (EFD ICMS/IPI, EFD Contribuições, ECD,
  ECF, EFD-Reinf) — integrado aqui, sem duplicar.

## Benchmark (TOTVS, SAP, CIGAM, Sankhya, Softland, Gestor)

O que os ERPs de referência entregam para o contador e faltava aqui:
painel de fechamento por competência/empresa, pacote do mês em lote
com manifesto, checklist de obrigações com prazo/responsável, acesso
externo somente leitura, histórico de entrega com prova (hash) e
relatórios importáveis (CSV). O que não servia foi removido: a tela
"SPED em breve" (aponta para o SPED real do Contábil), o exportador
sem escopo/RBAC e a exportação que incluía homologação.

## O que foi construído

Novo app Django `apps.contador` (migration `0001_initial`):

- `ItemChecklistContador`: checklist por empresa/competência
  (código, categoria, responsável interno/contador, prazo, status,
  observação, concluído em/por).
- `RegistroContador`: histórico de downloads/envios (empresa(s),
  tipo, canal, competência/período, arquivo, tamanho, total de
  arquivos, SHA-256, destinatário, observação, usuário).

APIs (todas com RBAC do módulo `contador` e escopo do seletor —
empresa, grupo matriz+filiais ou consolidado):

- `GET /api/contador/painel/?ano&mes` — KPIs, empresas e pendências
  calculadas: autorizado sem XML, guia DIFAL/FCP vencida/aberta,
  apuração ausente/não fechada, lançamento em rascunho, período
  contábil aberto, obrigação SPED pendente/vencida/não cadastrada,
  checklist vencido, manifestação DF-e pendente e certificado A1
  vencendo/vencido.
- `GET /api/contador/pacote-fechamento/resumo/` — prévia do pacote
  por empresa/tipo, com faltantes nomeados.
- `GET /api/contador/pacote-fechamento/baixar/` — ZIP do mês:
  XML NF-e saída/entrada, CT-e e NFS-e (cancelados em pasta
  separada), guias DIFAL/FCP com PDF/comprovante, CSV de documentos,
  apuração, balancete, DRE, títulos em aberto, obrigações SPED,
  checklist, arquivos SPED já gerados no M11 e `LEIA-ME.txt` com
  manifesto e faltantes. Pastas por empresa no consolidado/grupo.
- `GET /api/contador/exportar-xmls/` — exportação por período
  redesenhada (inclui NFS-e), com escopo, RBAC e histórico.
- `GET /api/contador/checklist/` — checklist padrão (10 itens,
  seed idempotente) + obrigações SPED do M11 integradas.
- `PATCH /api/contador/checklist/<id>/` — status/observação/prazo
  (escrita só para interno; visualizador é barrado).
- `GET/POST /api/contador/historico/` — downloads automáticos com
  hash e registro manual de envio (e-mail/WhatsApp/portal).

Regras de documento: só produção/autorizado entra; homologação,
rejeitado e rascunho ficam fora; cancelado vai em pasta separada;
autorizado sem XML vira pendência e linha no manifesto, nunca some.
Nada é transmitido ao Fisco — geração, download e conferência apenas;
SPED/PVA/SEFAZ continua com o contador.

Perfil do contador externo: vínculo em Administração de acessos com
papel **visualizador** e módulo **contador** (grupo Django `contador`
mapeado só para esse módulo). Ele lê painel/checklist/histórico e
baixa pacotes (GET) das empresas vinculadas; não altera checklist,
não registra envio e não vê empresa/módulo sem acesso.

Telas (sem modal, sem submenu lateral, breadcrumb, padrão de lista
de Cadastros, CNPJ mascarado e alfanumérico aceito):

- `/contador/painel` — Painel do Contador.
- `/contador/pacote-fechamento` — pacote do mês + exportar XMLs por
  período (`/contador/exportar-xmls` redireciona para cá).
- `/contador/checklist` — checklist + SPED integrado.
- `/contador/historico` — histórico e registro de envio.
- `/contador/sped` redireciona para `/contabil/sped` (M11).

Removidos: `nexus_erp/contador_views.py`,
`nexus_erp/contador_exportacao_service.py`, o teste antigo da
exportação sem escopo (cobertura refeita em `apps/contador/tests`) e
a página `ContadorExportarXmls.tsx`. Também corrigida a máscara de
CNPJ do Contábil, que apagava as letras do CNPJ alfanumérico.

## Gates

- Backend: `makemigrations --check` sem alterações. Contador +
  Cadastros Onda 2: 24 testes OK. Vizinhos (Contador + Cadastros +
  Contábil + Core): 118 testes, 116 OK e 2 falhas pré-existentes em
  `apps.core.tests.test_limpar_dados_teste_nexus`
  (`test_cliente_cli_candidato`,
  `test_produto_real_sem_material_nao_removido_por_material`),
  provadas no baseline limpo de `a441009` (worktree separado, mesmas
  2 falhas em 12 testes) e registradas aqui sem enfraquecer teste.
- Frontend: vitest completo 255 arquivos/1.647 testes — 252 arquivos
  e 1.644 testes OK; 2 falhas de navegação eram desta entrega
  (ícones repetidos no hub e rota antiga) e foram corrigidas na
  causa; 1 falha em `ContratoDetalhePage` não reproduziu isolada nem
  no baseline (3/3 OK nos dois). `tsc` 0. Build OK, JS único
  (`index-DEDdPTzC.js`, 8.644,08 kB), sem `localhost:8000`,
  `baseURL /api`.
- Telas reais autenticadas no dev olhadas por screenshot (desktop
  1440px e celular 390px, sem overflow horizontal): listas de
  clientes, fornecedores, transportadoras, empresas, colaboradores e
  produtos (linhas uniformes de 68–76px); detalhe 360 de cliente,
  fornecedor, transportadora e empresa; painel, pacote, checklist e
  histórico do Contador. A primeira olhada pegou 500 no painel/pacote
  com dados reais (`status_documento` inexistente na NF-e de entrada
  histórica) — corrigido na causa, com regressão em teste, e
  reverificado: novembro/2026 com 11 XMLs, pacote ZIP real baixado
  (20 arquivos, manifesto conferido), consolidado (12 empresas) e
  grupo respondendo, histórico registrando o download.

## Decisões aguardando ok do Bruno

1. **CNPJ mascarado no manifesto/CSV do pacote** (padrão das telas,
   com sufixo para distinguir matriz/filial). Se o contador precisar
   do CNPJ completo dentro do pacote, é uma troca de uma linha.
2. **CT-e só da empresa tomadora** (escopo atual do ERP). Ampliar
   para destinatária/recebedora muda o pacote — aguardando ok.
3. **Checklist padrão de 10 itens** com prazos relativos ao fim do
   mês (documentos dia +5, guias/financeiro +10, apuração/lançamentos
   +15, período/SPED +20, pacote +7). Ajustar itens/prazos é só
   editar a lista padrão; itens já criados não são sobrescritos.
4. **Contador externo não marca checklist nem registra envio**
   (somente leitura). Se o escritório deve dar baixa nos itens dele,
   libera-se escrita só nos itens de responsável "contador".
5. NF-e de saída histórica importada não guarda XML no ERP: entra
   como faltante nomeado no painel/manifesto até existir custódia
   desse XML.
