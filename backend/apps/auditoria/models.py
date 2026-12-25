from django.conf import settings
from django.db import models


class RegistroAuditoria(models.Model):
    """Histórico append-only de alterações de campos (MVP Cliente/Produto)."""

    class Operacao(models.TextChoices):
        CREATE = 'CREATE', 'Criação'
        UPDATE = 'UPDATE', 'Atualização'

    app_label = models.CharField(max_length=64, db_index=True)
    model_name = models.CharField(max_length=64, db_index=True)
    object_id = models.PositiveBigIntegerField(db_index=True)
    operacao = models.CharField(max_length=16, choices=Operacao.choices)
    # Fase 1 da entrada de terceiros: nome máquina da ação de domínio ('conferir',
    # 'reabrir', 'aplicar_estoque', 'gerar_contas_pagar', ...). Eventos manuais
    # gravam operacao='UPDATE' + acao preenchida; diffs automáticos de
    # CREATE/UPDATE deixam acao vazio. Sem índice por ora (YAGNI — nasce com o
    # relatório de auditoria). UI (PR 2): acao != '' renderiza como EVENTO,
    # com label humano vindo de um map no frontend, não do banco.
    acao = models.CharField(max_length=40, blank=True, default='')
    alteracoes = models.JSONField(default=dict)
    # Multiempresa total: empresa do objeto auditado quando ele tem uma;
    # null = cadastro compartilhado/sem empresa (visível no consolidado).
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='registros_auditoria',
    )
    ator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='registros_auditoria',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Registro de auditoria'
        verbose_name_plural = 'Registros de auditoria'
        # Append-only: não gerar add/change/delete no auth.
        default_permissions = ('view',)
        indexes = [
            models.Index(
                fields=['app_label', 'model_name', 'object_id'],
                name='auditoria_obj_lookup_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.app_label}.{self.model_name}#{self.object_id} {self.operacao}'
