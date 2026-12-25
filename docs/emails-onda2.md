# Módulo de E-mails (Onda 2) — tipo Outlook dentro do ERP

Autorizado pelo Bruno em 2026-12-24 23:30–23:36 BRT ("cria o módulo de
e-mails no ERP", completo tipo Outlook) e executado na fila de
2026-12-25. Dev do notebook, **sem deploy**. O painel avulso continua
apagado; o webmail Roundcube continua no ar até o módulo entrar em
produção.

## O que foi entregue

### Minhas caixas (cada usuário, quantas quiser)
- Cadastro de caixas próprias (Nexus, Vex, outra empresa), vinculadas a
  uma **empresa** — o seletor do cabeçalho filtra (empresa, grupo
  matriz+filiais ou "todas" = consolidado das minhas caixas).
- **Ninguém vê a caixa de outro usuário** (lista e detalhe filtram pelo
  dono; caixa alheia = 404, provado em teste).
- Senha da caixa **somente escrita**: entra, é criptografada com Fernet
  (`apps/emails/cripto.py`) e nunca volta pela API nem aparece em log.
  Chave recomendada em produção: `EMAIL_CAIXA_CHAVE`; sem ela, deriva do
  `SECRET_KEY` (trocar o SECRET_KEY invalida as senhas guardadas).
- **Assinatura por caixa** (texto e HTML opcional), cor da conta, caixa
  padrão de envio, ativar/desativar na unificada, botão **Testar**
  (IMAP + SMTP) com resultado registrado na caixa.
- Servidores padrão Nexus (`mail.nexusvalvulas.com.br`, IMAP 993 SSL,
  SMTP 587 STARTTLS); caixa Vex usa `mail.vexsteel.com.br` (mesmas
  portas) — instrução na própria tela.

### Leitura e organização
- **Caixa de entrada unificada** (todas as contas ativas, ordenada por
  data, com selo da conta) ou **por conta**, com pastas do servidor
  (entrada, enviados, rascunhos, lixeira, spam e demais pastas IMAP) e
  contador de não lidas por pasta.
- Busca por assunto/remetente/texto (IMAP SEARCH), lista compacta no
  padrão novo (avatar, remetente, assunto, trecho, anexo, estrela).
- Leitura completa: HTML em iframe isolado (`sandbox`, sem script),
  texto puro, anexos com download.
- Ações: marcar lida/não lida, estrelar, arquivar, excluir (move para a
  lixeira), mover para pasta (API pronta).

### Envio
- Novo e-mail, **responder** (com `In-Reply-To`/`References`) e
  **encaminhar**, enviando **como qualquer caixa própria**, com Cc,
  anexos (até 25 MB cada) e a assinatura da caixa aplicada.
- Cópia salva em **Enviados** via IMAP APPEND; **rascunho** salvo na
  pasta Rascunhos do servidor.
- Cliente IMAP/SMTP só com biblioteca padrão do Python
  (`apps/emails/services.py`), sem dependência nova.

### Admin do servidor (somente admin global)
- Tela para criar caixa, trocar senha, apagar (com ou sem mensagens),
  redirecionamentos e uso de espaço por caixa.
- O ERP **não** mexe direto nos arquivos do Postfix/Dovecot: chama um
  helper pequeno rodando no servidor de e-mail
  (`deploy/email-helper/mail_helper.py`, token Bearer, backup +
  escrita atômica + `postmap`, hash via `doveadm pw` SHA512-CRYPT).
- **O helper ainda não está instalado** (produção depende de ordem do
  Bruno). Sem `EMAIL_HELPER_URL`/`EMAIL_HELPER_TOKEN`, a tela mostra o
  estado e as ações retornam 503 com instrução — nada é fingido. Ler,
  enviar e assinaturas funcionam sem o helper.

### Multiempresa e RBAC
- Novo módulo RBAC `emails` (catálogo em `apps/core/rbac.py`), liberado
  para os grupos operacionais; contador externo não recebe.
- Visualizador (somente leitura) não envia nem altera, pela regra geral
  do RBAC.
- Admin do servidor: só superusuário/grupo admin (permission própria,
  provada em teste — usuário comum recebe 403).

## Telas
- `/emails` — entrada unificada/por conta, pastas, busca, leitura.
- `/emails/compor` — novo/responder/encaminhar com assinatura visível.
- `/emails/caixas` — minhas caixas e assinaturas.
- `/emails/admin` — admin do servidor via helper.
- Módulo "E-mails" na grade de aplicativos, breadcrumb, sem modal e sem
  submenu lateral. Screenshots autenticados desktop + celular conferidos
  antes do fechamento (dados de exemplo interceptados no navegador;
  nenhuma caixa real foi cadastrada no dev).

## Decisões aguardando ok do Bruno
1. **Instalar o helper** no servidor de e-mail e configurar
   `EMAIL_HELPER_URL`/`EMAIL_HELPER_TOKEN` + `EMAIL_CAIXA_CHAVE` no ERP
   de produção (junto do deploy do módulo, quando ele mandar).
2. Assinatura HTML: campo existe no backend; a tela edita a de texto
   (HTML entra em refinamento se ele quiser formatação rica).
3. Refinamentos futuros possíveis: regras/filtros automáticos, modelos
   de e-mail, agendar envio, confirmação de leitura, contatos
   frequentes/autocomplete de destinatário, notificações de e-mail novo
   no sino do ERP.

## Gates
- Backend novo + RBAC vizinho: 22 testes OK (mock de IMAP/SMTP/helper;
  nenhuma credencial real usada).
- Frontend: testes do módulo + navegação OK; suíte completa e build no
  fechamento (números no relatório da entrega).
- Migration `emails/0001_initial` aplicada no dev.
