# Helper de administração do servidor de e-mail

Pequeno serviço (Python 3, só biblioteca padrão) que roda **no servidor
de e-mail** e permite ao ERP gerenciar caixas sem acesso SSH nem senha
mestra: criar caixa, trocar senha, apagar, redirecionamentos e uso de
espaço. Token Bearer obrigatório; senha de caixa só entra, vira hash
SHA512-CRYPT (`doveadm pw`) e nunca é logada/devolvida. Cada escrita faz
backup `.bak-helper`, grava atômico preservando dono/modo e roda `postmap`.

**Não está implantado** — subir em produção depende de ordem do Bruno.

## Instalação (quando autorizado)

1. Copiar `mail_helper.py` para `/opt/mail-helper/mail_helper.py` no
   servidor de e-mail.
2. Criar `/etc/mail-helper.env` (modo 600, dono root) com
   `MAIL_HELPER_TOKEN=<token longo aleatório>` e, se for expor via nginx,
   manter `MAIL_HELPER_BIND=127.0.0.1` (padrão) e fazer proxy HTTPS em
   `mail.nexusvalvulas.com.br/helper/` (ou subdomínio próprio).
3. Instalar `mail-helper.service` em `/etc/systemd/system/`,
   `systemctl daemon-reload && systemctl enable --now mail-helper`.
4. No ambiente do ERP: `EMAIL_HELPER_URL=https://mail.nexusvalvulas.com.br/helper`
   e `EMAIL_HELPER_TOKEN=<mesmo token>`. Recomendado também
   `EMAIL_CAIXA_CHAVE=<chave Fernet>` para criptografar as senhas das
   caixas dos usuários (sem ela, deriva do `SECRET_KEY`).

Sem o helper configurado, a tela **E-mails → Admin do servidor** mostra o
estado e as ações retornam erro claro — o restante do módulo (ler,
enviar, assinaturas) funciona só com IMAP/SMTP das caixas cadastradas.
