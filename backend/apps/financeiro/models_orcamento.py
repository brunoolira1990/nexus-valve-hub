"""Gestão orçamentária (benchmark): orçado x realizado por mês.

Orçamento por empresa / centro de custo / conta (categoria financeira
= conta gerencial) / tipo (receita ou despesa) / competência. Centro
ou categoria nulos = consolidado de todos (não é "sem centro").
Realizado vem dos títulos financeiros (ver ``orcamento_services``).
"""

from __future__ import annotations

from decimal import Decimal

from django.db import models
from django.db.models import Q

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar


class Orcamento(models.Model):
    class Tipo(models.TextChoices):
        RECEITA = 'RECEITA', 'Receita'
        DESPESA = 'DESPESA', 'Despesa'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='orcamentos', default=empresa_padrao_pk,
    )
    ano = models.PositiveSmallIntegerField()
    mes = models.PositiveSmallIntegerField()
    tipo = models.CharField(max_length=8, choices=Tipo.choices, db_index=True)
    centro_custo = models.ForeignKey(
        'financeiro.CentroCusto', on_delete=models.PROTECT,
        null=True, blank=True, related_name='orcamentos',
        help_text='Nulo = consolidado de todos os centros.',
    )
    categoria = models.ForeignKey(
        'financeiro.CategoriaFinanceira', on_delete=models.PROTECT,
        null=True, blank=True, related_name='orcamentos',
        help_text='Conta gerencial; nula = consolidado de todas.',
    )
    valor_orcado = models.DecimalField(max_digits=14, decimal_places=2)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-ano', '-mes', 'tipo', 'centro_custo_id', 'categoria_id']
        verbose_name = 'orçamento'
        verbose_name_plural = 'orçamentos'
        constraints = [
            models.CheckConstraint(
                condition=Q(mes__gte=1, mes__lte=12),
                name='ck_orcamento_mes',
            ),
            # Unicidade com nulos: uma constraint por combinação de nulos.
            models.UniqueConstraint(
                fields=['empresa', 'ano', 'mes', 'tipo', 'centro_custo', 'categoria'],
                condition=Q(centro_custo__isnull=False, categoria__isnull=False),
                name='uniq_orcamento_completo',
            ),
            models.UniqueConstraint(
                fields=['empresa', 'ano', 'mes', 'tipo', 'centro_custo'],
                condition=Q(centro_custo__isnull=False, categoria__isnull=True),
                name='uniq_orcamento_sem_categoria',
            ),
            models.UniqueConstraint(
                fields=['empresa', 'ano', 'mes', 'tipo', 'categoria'],
                condition=Q(centro_custo__isnull=True, categoria__isnull=False),
                name='uniq_orcamento_sem_centro',
            ),
            models.UniqueConstraint(
                fields=['empresa', 'ano', 'mes', 'tipo'],
                condition=Q(centro_custo__isnull=True, categoria__isnull=True),
                name='uniq_orcamento_consolidado',
            ),
        ]

    def __str__(self) -> str:
        return (
            f'Orçamento {self.get_tipo_display()} '
            f'{self.mes:02d}/{self.ano}: {self.valor_orcado}'
        )

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    @property
    def competencia(self) -> str:
        return f'{self.ano:04d}-{self.mes:02d}'
