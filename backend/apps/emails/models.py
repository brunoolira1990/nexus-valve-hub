"""Módulo de E-mails (Onda 2) — caixas pessoais de cada usuário.

Cada usuário cadastra quantas caixas quiser (Nexus, Vex, outra empresa);
ninguém enxerga a caixa de outro usuário. A senha da caixa é guardada
CRIPTOGRAFADA (Fernet) e nunca é devolvida pela API. A caixa é vinculada
a uma empresa para respeitar o seletor multiempresa e o RBAC.
"""

from django.conf import settings
from django.db import models


class CaixaEmailUsuario(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='caixas_email',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='caixas_email',
    )
    endereco = models.EmailField()
    nome_exibicao = models.CharField(max_length=160, blank=True)
    # Login IMAP/SMTP (normalmente o próprio endereço).
    login = models.CharField(max_length=254, blank=True)
    # Senha da caixa criptografada (Fernet); nunca texto puro, nunca na API.
    senha_criptografada = models.TextField(blank=True)
    imap_host = models.CharField(max_length=255, default='mail.nexusvalvulas.com.br')
    imap_porta = models.PositiveIntegerField(default=993)
    imap_ssl = models.BooleanField(default=True)
    smtp_host = models.CharField(max_length=255, default='mail.nexusvalvulas.com.br')
    smtp_porta = models.PositiveIntegerField(default=587)
    smtp_starttls = models.BooleanField(default=True)
    smtp_ssl = models.BooleanField(default=False)
    assinatura_texto = models.TextField(blank=True)
    assinatura_html = models.TextField(blank=True)
    cor = models.CharField(max_length=16, default='#1F3552')
    padrao = models.BooleanField(default=False)
    ativa = models.BooleanField(default=True)
    ultimo_teste_em = models.DateTimeField(null=True, blank=True)
    ultimo_teste_ok = models.BooleanField(null=True, blank=True)
    ultimo_teste_mensagem = models.CharField(max_length=300, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-padrao', 'endereco']
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'endereco'],
                name='emails_caixa_unica_por_usuario',
            ),
        ]
        verbose_name = 'Caixa de e-mail do usuário'
        verbose_name_plural = 'Caixas de e-mail dos usuários'

    def __str__(self):
        return f'{self.endereco} ({self.usuario})'

    @property
    def login_efetivo(self) -> str:
        return self.login or self.endereco

    @property
    def dominio(self) -> str:
        return self.endereco.rsplit('@', 1)[-1].lower() if '@' in self.endereco else ''

    def definir_senha(self, senha: str) -> None:
        from apps.emails.cripto import criptografar

        self.senha_criptografada = criptografar(senha) if senha else ''

    def senha(self) -> str:
        from apps.emails.cripto import descriptografar

        return descriptografar(self.senha_criptografada) if self.senha_criptografada else ''

    @property
    def tem_senha(self) -> bool:
        return bool(self.senha_criptografada)
