"""Ativo fixo / patrimônio com depreciação linear mensal (benchmark).

Cadastro por empresa, cálculo mensal linear
``(valor_aquisicao - valor_residual) / vida_util_meses``, geração
idempotente das parcelas de depreciação por competência e baixa
(alienação/sucata/perda) com valor contábil na data. Com as contas de
despesa e de depreciação acumulada informadas, cada parcela gera o
lançamento contábil em RASCUNHO (débito despesa, crédito acumulada)
para conferência/postagem do contador.
"""

from __future__ import annotations

from decimal import Decimal

from django.db import models
from django.db.models import Q

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar

DINHEIRO = dict(max_digits=14, decimal_places=2, default=Decimal('0'))


class AtivoFixo(models.Model):
    class Status(models.TextChoices):
        ATIVO = 'ATIVO', 'Ativo'
        TOTALMENTE_DEPRECIADO = 'TOTALMENTE_DEPRECIADO', 'Totalmente depreciado'
        BAIXADO = 'BAIXADO', 'Baixado'

    class MotivoBaixa(models.TextChoices):
        ALIENACAO = 'ALIENACAO', 'Alienação / venda'
        SUCATA = 'SUCATA', 'Sucata / obsolescência'
        PERDA = 'PERDA', 'Perda / sinistro'
        DOACAO = 'DOACAO', 'Doação'
        OUTRO = 'OUTRO', 'Outro'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='ativos_fixos', default=empresa_padrao_pk,
    )
    codigo = models.CharField(max_length=32, db_index=True)
    descricao = models.CharField(max_length=255)
    categoria = models.CharField(
        max_length=80, blank=True, db_index=True,
        help_text='Ex.: máquinas, veículos, móveis, informática.',
    )
    conta_contabil = models.ForeignKey(
        'contabil.PlanoConta', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ativos_fixos',
    )
    centro_custo = models.ForeignKey(
        'financeiro.CentroCusto', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ativos_fixos',
    )
    conta_despesa_depreciacao = models.ForeignKey(
        'contabil.PlanoConta', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ativos_fixos_despesa',
        help_text='Débito do lançamento de depreciação (rascunho).',
    )
    conta_depreciacao_acumulada = models.ForeignKey(
        'contabil.PlanoConta', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ativos_fixos_acumulada',
        help_text='Crédito do lançamento de depreciação (rascunho).',
    )
    data_aquisicao = models.DateField()
    data_inicio_depreciacao = models.DateField(
        help_text='Mês inicial da depreciação (conta integral no mês).',
    )
    valor_aquisicao = models.DecimalField(max_digits=14, decimal_places=2)
    valor_residual = models.DecimalField(**DINHEIRO)
    vida_util_meses = models.PositiveIntegerField()
    status = models.CharField(
        max_length=24, choices=Status.choices,
        default=Status.ATIVO, db_index=True,
    )
    data_baixa = models.DateField(null=True, blank=True)
    motivo_baixa = models.CharField(
        max_length=16, choices=MotivoBaixa.choices, blank=True,
    )
    valor_alienacao = models.DecimalField(**DINHEIRO)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['empresa_id', 'codigo']
        verbose_name = 'ativo fixo'
        verbose_name_plural = 'ativos fixos'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'codigo'],
                name='uniq_ativo_fixo_empresa_codigo',
            ),
            models.CheckConstraint(
                condition=Q(valor_residual__lte=models.F('valor_aquisicao')),
                name='ck_ativo_fixo_residual',
            ),
            models.CheckConstraint(
                condition=Q(vida_util_meses__gt=0),
                name='ck_ativo_fixo_vida_util',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.codigo} - {self.descricao}'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    @property
    def valor_depreciavel(self) -> Decimal:
        return self.valor_aquisicao - self.valor_residual


class DepreciacaoAtivoFixo(models.Model):
    """Parcela mensal de depreciação gerada (competência ano/mês)."""

    ativo = models.ForeignKey(
        AtivoFixo, on_delete=models.CASCADE, related_name='depreciacoes',
    )
    ano = models.PositiveSmallIntegerField()
    mes = models.PositiveSmallIntegerField()
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    acumulado = models.DecimalField(max_digits=14, decimal_places=2)
    valor_contabil = models.DecimalField(max_digits=14, decimal_places=2)
    lancamento_contabil = models.ForeignKey(
        'contabil.LancamentoContabil', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='depreciacoes_ativo_fixo',
        help_text='Lançamento em rascunho gerado para esta parcela.',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ativo_id', 'ano', 'mes']
        verbose_name = 'depreciação de ativo fixo'
        verbose_name_plural = 'depreciações de ativo fixo'
        constraints = [
            models.UniqueConstraint(
                fields=['ativo', 'ano', 'mes'],
                name='uniq_depreciacao_ativo_competencia',
            ),
            models.CheckConstraint(
                condition=Q(mes__gte=1, mes__lte=12),
                name='ck_depreciacao_mes',
            ),
        ]

    @property
    def competencia(self) -> str:
        return f'{self.ano:04d}-{self.mes:02d}'
