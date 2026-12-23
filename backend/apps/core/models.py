"""Modelos do app core.

RBAC (Onda 2, Módulo 2): ``UsuarioEmpresaAcesso`` é o vínculo
usuário↔empresa com papel e módulos permitidos. A lógica de acesso
(quem enxerga qual empresa/módulo) vive em ``apps.core.rbac`` e o
enforcement na camada de escopo (``apps.core.empresa_escopo``).
"""

from django.conf import settings
from django.db import models


class UsuarioEmpresaAcesso(models.Model):
    """Vínculo de acesso de um usuário a uma empresa (RBAC Onda 2).

    - ``papel``: admin (todos os módulos na empresa), gestor, operador
      ou visualizador (somente leitura).
    - ``modulos``: lista de ids de módulo permitidos (catálogo em
      ``apps.core.rbac.MODULOS``). Lista vazia = módulos do papel/grupo
      Django do usuário (ver ``rbac.modulos_do_usuario``).
    - Usuário SEM nenhum vínculo mantém o acesso legado total
      (regra de transição declarada); o primeiro vínculo criado passa
      a restringir empresas e módulos daquele usuário.
    """

    class Papel(models.TextChoices):
        ADMIN = 'admin', 'Administrador da empresa'
        GESTOR = 'gestor', 'Gestor'
        OPERADOR = 'operador', 'Operador'
        VISUALIZADOR = 'visualizador', 'Visualizador (somente leitura)'

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='acessos_empresa',
        verbose_name='usuário',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.CASCADE,
        related_name='acessos_usuario',
        verbose_name='empresa',
    )
    papel = models.CharField(
        max_length=16, choices=Papel.choices, default=Papel.OPERADOR
    )
    modulos = models.JSONField(default=list, blank=True)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'acesso de usuário à empresa'
        verbose_name_plural = 'acessos de usuários às empresas'
        ordering = ['usuario__username', 'empresa__razao_social']
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'empresa'],
                name='uniq_usuario_empresa_acesso',
            )
        ]

    def __str__(self):
        return f'{self.usuario} @ {self.empresa} ({self.papel})'
