# NFS-e Representação — Onda 2, Módulo 6

Gestão da NFS-e de serviço da representação comercial (comissões),
integrada ao Multiempresa (M1) e ao RBAC (M2).

## O que já existia (reaproveitado, não duplicado)

A Etapa 5 da representação já tinha o fluxo interno completo, e ele
foi mantido como está:

- `NfseComissao` / `ConfiguracaoNfseEmpresa` /
  `ParametroTributarioRepresentacao` (app `representacao`): empresa
  emissora, representada, fechamento de comissão, tomador contratual
  congelado (representada ou tomador customizado — nunca o cliente
  comprador), competência, valor dos serviços, deduções, base e
  alíquota de ISS, ISS retido, retenções (IRRF/PIS/COFINS/CSLL/INSS),
  IBS/CBS estimados, líquido, discriminação e memória tributária.
- Status `RASCUNHO` → `RPS_GERADO`/`AGUARDANDO_EMISSAO_EXTERNA` →
  `AUTORIZADA` (emitida), mais `SUBSTITUIDA`/`CANCELADA`/`REJEITADA`,
  com trilha de eventos append-only e custódia imutável dos XMLs.
- Emissão **manual externa** (`MANUAL_EXTERNO`): o ERP prepara o
  RPS/DPS estruturado e o Bruno emite fora (prefeitura/portal) e
  registra número, código de verificação, chave nacional e XML.
  **Nenhuma nota real é emitida pelo sistema** e não há integração
  com prefeitura/SEFAZ — adapters futuros seguem plugáveis.
- API `/api/representacao/nfse/` (+ `gerar-rps`, `registrar-externa`,
  `cancelar`, `substituir`, `timeline`, `download-xml`),
  `nfse-configuracao/` e `parametros-tributarios/` (com `simular`).
- Tela dedicada `/representacao/nfse` na grade de Representação
  Comercial (breadcrumb via shell, sem modal, sem submenu lateral).

## O que o Módulo 6 acrescentou

- **Escopo de empresa (M1)**: as três ViewSets de NFS-e
  (`NfseComissao`, `ConfiguracaoNfseEmpresa`,
  `ParametroTributarioRepresentacao`) passaram pela camada única
  `EmpresaEscopoMixin` — header `X-Empresa-Id`, `?empresa=<id>` e
  `?empresa=todas` (consolidado). Antes o filtro era manual por
  `?empresa=`: ignorava o header do seletor, quebrava com `todas` e
  usuário restrito enxergava NFS-e de todas as empresas.
- **RBAC (M2)**: `rbac_modulo = 'representacao'` nas três ViewSets,
  em conjunto com as permissões granulares que já existiam
  (`gerenciar_nfse`, `parametrizar_tributos`). Usuário restrito sem o
  módulo recebe 403; visualizador lê mas não escreve; pedir empresa
  sem vínculo é 403; consolidado do restrito soma só as permitidas.
  Admin global e legado sem vínculo mantêm o acesso total (regra de
  transição do M2).
- **Guardas de escrita**: preparar NFS-e de fechamento de empresa sem
  vínculo = 403; fechamento de outra empresa com escopo explícito
  selecionado = 400; parâmetro tributário de outra empresa = 400
  (preparar, editar rascunho, substituir e simular).
- **Vínculo opcional com vendedor (M4)**: `NfseComissao.vendedor`
  (FK opcional, `SET_NULL`, migration `representacao/0007`), aceito
  ao preparar e ao editar o rascunho (inclusive limpar com `null`),
  validado contra a empresa emissora, exposto como
  `vendedor`/`vendedor_nome` e filtrável com `?vendedor=<id>`. A
  comissão em si continua sendo o fechamento de comissão da
  representação; o vendedor é vínculo referencial.
- **Resumo por competência/empresa**:
  `GET /api/representacao/nfse/resumo/?competencia=AAAA-MM`
  (competência opcional; aceita também `representada`/`vendedor`),
  sempre dentro do escopo: totais (quantidade, serviços, base ISS,
  ISS, retenções, líquido), contagem por status, pendentes de
  emissão, autorizadas, canceladas e linhas por
  competência × empresa emissora. A lista aceita o mesmo filtro
  `?competencia=AAAA-MM`.
- **Tela**: card "Resumo por Competência e Empresa" na página
  `/representacao/nfse` (seletor de mês + totais + tabela por
  empresa) e empresa/competência/vendedor na linha da lista.
  Sem modal, sem submenu novo — a entrada na grade já existia.

## Decisões (para o ok do Bruno)

1. NFS-e de representação continua **preparada** no ERP e emitida
   manualmente fora (`MANUAL_EXTERNO`); nenhuma emissão real nem
   integração com prefeitura neste módulo.
2. O módulo RBAC das APIs de NFS-e é `representacao` (o mesmo da
   grade), somado às permissões granulares existentes — quem tem
   vínculo restrito precisa do módulo liberado para ver a NFS-e.
3. Vendedor na NFS-e é vínculo opcional e referencial: não altera
   valor, comissão do M4 nem o fechamento; serve para rastrear de
   quem é a comissão documentada na nota.
4. Resumo agrupa pela competência da NFS-e (mês do fechamento) e
   pela empresa emissora; canceladas/substituídas entram nos totais
   do período (contadas à parte em `canceladas`/`por_status`).
5. Só as APIs de NFS-e e de contrato foram classificadas neste
   módulo; as demais APIs de representação (pedidos, fechamentos
   etc.) seguem sem `rbac_modulo`/escopo até serem classificadas.

## Contrato de representação (padrão profissional)

Pedido do Bruno em 23/12/2026: "o contrato de representação está
muito muito amador" — elevar ao padrão profissional, sem duplicar o
que já existia.

### O que já existia

- `ContratoRepresentacao` (cabeçalho: empresa prestadora,
  representada, título, status rascunho/ativo/suspenso/encerrado) +
  `ContratoRepresentacaoVersao` imutável por vigência (tomador da
  NFS-e, fato gerador, base de cálculo, alíquota/faixas de comissão,
  periodicidade, dia de fechamento/pagamento, estorno) +
  `RegraComissaoFaixa`. API e telas de lista/detalhe já existiam,
  mas sem escopo de empresa/RBAC, sem objeto/território/
  exclusividade/renovação/rescisão, sem documento assinado e com a
  lista crua (número/título/versões), sem indicadores.

### O que foi elevado

- **Cadastro completo no cabeçalho**: objeto/linhas de produto,
  território/região, UFs atendidas (validadas/normalizadas),
  exclusividade, data de assinatura, renovação automática + prazo
  em meses, aviso prévio de rescisão (dias), condições de rescisão
  e foro. Regras de cálculo continuam na versão imutável
  (comissão, base, vigência, dia de pagamento).
- **Documento assinado**: `AnexoContratoRepresentacao` (contrato
  assinado/aditivo/outro), upload PDF/PNG/JPG/WEBP até 10 MB no
  padrão do canhoto (M5), download e exclusão pela API escopada;
  seção "Documentos do Contrato" na tela de detalhe.
- **Escopo/RBAC**: contratos, versões e faixas com
  `EmpresaEscopoMixin` + `rbac_modulo = 'representacao'` (versões e
  faixas escopadas pela empresa do contrato).
- **Rastreabilidade**: `NfseComissao.contrato` (FK) preenchido ao
  preparar a NFS-e a partir do fechamento do contrato;
  `GET /contratos/{id}/vinculos/` lista fechamentos, NFS-e e contas
  a receber do contrato; tela de detalhe mostra os três com links;
  lista de NFS-e filtra por `?contrato=`.
- **Indicadores**: `GET /contratos/resumo/` (vigentes, vencendo em
  90 dias, exclusivos, comissão do mês, a receber/vencido, próximo
  pagamento) e lista de contratos com cards de KPI + colunas de
  objeto/território, comissão %/dia de pagamento e vigência.
- **Padrões profissionais na nova versão**: ao criar versão sem
  clonar, a tela pré-preenche comissão 5%, fechamento mensal,
  pagamento dia 10 do mês seguinte, base valor dos produtos e fato
  gerador faturamento — editáveis no rascunho. O modelo continua
  sem valor fixo (a ativação segue exigindo completude explícita).

### Decisões do contrato (para o ok do Bruno)

6. Termos comerciais (objeto, território, exclusividade, renovação,
   rescisão) ficam no cabeçalho do contrato; comissão/base/dia de
   pagamento/vigência ficam na versão imutável — mudar comissão
   continua exigindo nova versão.
7. Padrão 5% + dia 10 é pré-preenchimento da tela, não regra fixa
   do banco: contrato com outra comissão/dia é só editar o rascunho
   antes de ativar.
8. Anexo é documento de referência (não é assinatura eletrônica nem
   valida o conteúdo); vários anexos por contrato (assinado +
   aditivos), exclusão apaga o registro e mantém o arquivo no
   storage, como no canhoto.


### Território automático país/UFs (23/12/2026 23:13–23:14)

Causa raiz do "digito UF/território e não aparece nada": **não
existia cadastro de países/estados no ERP** — nem tabela, nem
endpoint. Só havia a constante `UFS` (siglas, sem nomes) no
frontend e a tabela de alíquotas ICMS por UF. Autocomplete não
tinha de onde buscar.

Correção, sem duplicar cadastro:

- Novo cadastro de referência em `cadastros`: `Pais` + `Estado`
  (FK país), seed por migration de dados (`cadastros/0019`) com
  Brasil + 27 UFs e códigos IBGE.
- API somente leitura `GET /api/paises/?search=` e
  `GET /api/estados/?pais=&search=` (busca por nome, sigla e
  código — "SP", "São Paulo", "Brasil" retornam), só com
  autenticação, sem recorte de empresa/módulo (dado de referência).
- Contrato: `pais` (FK) + `estados` (M2M sobre o cadastro).
  Selecionar o país na tela marca automaticamente todas as UFs
  dele = **território nacional**; desmarcar monta o **parcial**.
  Busca de país e de UF ao digitar, com seleção por checkbox.
- `territorio_automatico`/`territorio_nacional` derivados do
  vínculo; campos legados `territorio`/`ufs_atendidas` são
  sincronizados a partir dos estados (relatórios existentes não
  quebram). Nada de digitar território na mão.


### Termos jurídicos (Lei 4.886/65) e busca de território

- Modelo de contrato gerado dos dados cadastrados
  (`GET /contratos/{id}/termos-juridicos/`): qualificação das
  partes, objeto, território/UFs, exclusividade, obrigações do
  representante e da representada, comissão (percentual, base e
  dia de pagamento da versão vigente), prazo/vigência e renovação,
  rescisão/aviso prévio e indenização do art. 34 (1/12),
  confidencialidade/LGPD, foro e bloco de assinaturas/testemunhas.
- Página dedicada `/representacao/contratos/{id}/termos`
  (breadcrumb via shell, sem modal) com print CSS para
  imprimir/salvar PDF e assinar; botão "Termos jurídicos /
  imprimir" no detalhe do contrato.
- **É modelo padrão, não parecer jurídico** — aviso na tela e no
  texto; revisão do jurídico/contador antes de assinar é decisão
  do Bruno (item aguardando ok).
- Busca de território ao digitar nos dois campos: "Território /
  região" sugere país (território nacional = todas as UFs),
  região (Norte/Nordeste/Centro-Oeste/Sudeste/Sul, campo `regiao`
  do cadastro de estados, seed `cadastros/0020`) e UF individual;
  busca de UF filtra a lista de estados. Causa raiz anterior:
  campos de texto livre sem endpoint/cadastro por trás.
- **Cláusula 7ª — Não-circunvenção e proteção da carteira**
  (pedido do Bruno em 24/12/2026): a representada não pode
  contatar, negociar ou vender aos clientes atendidos/captados
  pelo representante sem aviso prévio e por escrito; se o cliente
  procurar a representada direto, ela avisa o representante
  imediatamente (máx. 1 dia útil) e repassa o atendimento. Venda
  direta a cliente protegido gera comissão integral, como se
  intermediada. Vedados desvio de pedidos e uso da carteira para
  venda direta. Vigência da proteção: durante o contrato e por
  **24 meses após o término** (clientes atendidos nos 24 meses
  anteriores) — **prazo aguardando ok do Bruno**. Descumprimento
  = justa causa para rescisão pelo representante + comissões das
  vendas diretas comprovadas + indenização do art. 34. Com a nova
  cláusula o modelo passou de 11 para 12 cláusulas.
