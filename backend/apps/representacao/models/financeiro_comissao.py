"""Modelos de Contas a Receber de Comissões e Baixas (Etapa 6 — Sub-ledger de Representação)."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.financeiro.constants import FormaPagamentoCodigo
from apps.representacao.models.comissao import FechamentoComissao
from apps.representacao.models.nfse import NfseComissao
from apps.representacao.models.representada import EmpresaRepresentada


class ContaReceberComissao(models.Model):
    """
    Sub-ledger de Contas a Receber de Comissões no módulo de Representação Comercial.

    - Sempre vinculada ao pagador contratual (Empresa Representada ou tomador contratual customizado),
      nunca ao cliente final comprador da mercadoria.
    - Mantém composição explícita de valor bruto, retenções e valor líquido.
    - Suporta ponte opcional, controlada e idempotente (`OneToOneField`) para `TituloFinanceiro`
      do ERP com `origem_tipo='REP_COMISSAO'`.
    """

    class Status(models.TextChoices):
        EM_ABERTO = 'EM_ABERTO', 'Em aberto'
        VENCIDA = 'VENCIDA', 'Vencida'
        PARCIALMENTE_RECEBIDA = 'PARCIALMENTE_RECEBIDA', 'Parcialmente recebida'
        RECEBIDA = 'RECEBIDA', 'Recebida'
        CANCELADA = 'CANCELADA', 'Cancelada'

    # Único por empresa prestadora (série diária por empresa).
    numero = models.CharField(max_length=40, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='contas_receber_comissao_rep',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.PROTECT,
        related_name='contas_receber_comissao',
    )
    fechamento = models.ForeignKey(
        FechamentoComissao,
        on_delete=models.PROTECT,
        related_name='contas_receber',
    )
    nfse = models.ForeignKey(
        NfseComissao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contas_receber',
    )
    numero_parcela = models.PositiveSmallIntegerField(default=1)

    # Pagador contratual da comissão (nunca o cliente comprador da mercadoria)
    pagador_modo = models.CharField(max_length=36, default='REPRESENTADA')
    pagador_razao_social = models.CharField(max_length=255)
    pagador_cnpj = models.CharField(max_length=20, db_index=True)
    pagador_cliente_erp = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contas_receber_comissao_rep',
        help_text=(
            'Cadastro de cliente/pagador no ERP correspondente à Representada ou ao tomador contratual '
            'customizado, utilizado exclusivamente na ponte opcional com TituloFinanceiro.'
        ),
    )

    competencia = models.DateField(db_index=True)
    data_emissao = models.DateField()
    data_vencimento = models.DateField(db_index=True)
    regra_vencimento_aplicada = models.CharField(max_length=160, blank=True)

    valor_bruto = models.DecimalField(max_digits=14, decimal_places=2)
    valor_retencoes = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    valor_liquido = models.DecimalField(max_digits=14, decimal_places=2)
    valor_recebido = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    valor_aberto = models.DecimalField(max_digits=14, decimal_places=2)
    memoria_financeira_json = models.JSONField(default=dict, blank=True)

    status = models.CharField(
        max_length=28,
        choices=Status.choices,
        default=Status.EM_ABERTO,
        db_index=True,
    )

    # Ponte opcional e idempotente com o Financeiro do ERP (sempre 1:1)
    titulo_financeiro_erp = models.OneToOneField(
        'financeiro.TituloFinanceiro',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='conta_receber_comissao_rep',
    )
    sincronizado_financeiro_em = models.DateTimeField(null=True, blank=True)
    sincronizado_financeiro_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contas_comissao_rep_sincronizadas_erp',
    )

    motivo_cancelamento = models.TextField(blank=True)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    cancelada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contas_comissao_rep_canceladas',
    )
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contas_comissao_rep_criadas',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contas_comissao_rep_atualizadas',
    )

    class Meta:
        ordering = ['-data_vencimento', '-id']
        verbose_name = 'Conta a receber de comissão (representação)'
        verbose_name_plural = 'Contas a receber de comissões (representação)'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'], name='rep_cr_emp_numero_uniq'
            ),
            models.UniqueConstraint(
                fields=['fechamento', 'numero_parcela'],
                condition=~Q(status='CANCELADA'),
                name='rep_cr_fech_parcela_ativa_uniq',
            ),
            models.CheckConstraint(
                condition=Q(valor_bruto__gt=Decimal('0')),
                name='rep_cr_valor_bruto_pos_chk',
            ),
            models.CheckConstraint(
                condition=Q(valor_liquido__gt=Decimal('0')),
                name='rep_cr_valor_liq_pos_chk',
            ),
            models.CheckConstraint(
                condition=Q(valor_retencoes__gte=Decimal('0')),
                name='rep_cr_valor_ret_nn_chk',
            ),
            models.CheckConstraint(
                condition=Q(valor_recebido__gte=Decimal('0')) & Q(valor_aberto__gte=Decimal('0')),
                name='rep_cr_saldos_nn_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['empresa', 'representada', 'status'],
                name='rep_cr_emp_rep_st_idx',
            ),
            models.Index(
                fields=['status', 'data_vencimento'],
                name='rep_cr_st_venc_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.numero} — {self.pagador_razao_social} (R$ {self.valor_liquido})'

    @property
    def sincronizada_erp(self) -> bool:
        return bool(self.titulo_financeiro_erp_id)

    def clean(self) -> None:
        super().clean()
        if self.valor_bruto is not None and self.valor_bruto <= Decimal('0'):
            raise ValidationError({'valor_bruto': 'Valor bruto deve ser maior que zero.'})
        if self.valor_liquido is not None and self.valor_liquido <= Decimal('0'):
            raise ValidationError({'valor_liquido': 'Valor líquido deve ser maior que zero.'})


class BaixaComissaoRepresentacao(models.Model):
    """
    Registro de recebimento (parcial ou total) e estorno sobre uma `ContaReceberComissao`.

    Quando a conta está sincronizada com o Financeiro do ERP, mantém vínculo `OneToOneField`
    com a respectiva `BaixaFinanceira`, impedindo baixas duplicadas entre os dois livros.
    """

    conta_receber = models.ForeignKey(
        ContaReceberComissao,
        on_delete=models.PROTECT,
        related_name='baixas',
    )
    data_recebimento = models.DateField(db_index=True)
    valor_recebido = models.DecimalField(max_digits=14, decimal_places=2)
    juros = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    multa = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    desconto = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    tarifa = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    forma_pagamento_codigo = models.CharField(
        max_length=40,
        choices=FormaPagamentoCodigo.CHOICES,
        default=FormaPagamentoCodigo.TRANSFERENCIA_BANCARIA,
    )
    conta_financeira = models.ForeignKey(
        'financeiro.ContaFinanceira',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='baixas_comissao_representacao',
    )
    referencia_bancaria = models.CharField(max_length=120, blank=True)
    chave_idempotencia = models.CharField(
        max_length=160,
        null=True,
        blank=True,
        unique=True,
        help_text='Chave opcional de idempotência para evitar duplicidade em reenvios/conciliações.',
    )

    baixa_financeira_erp = models.OneToOneField(
        'financeiro.BaixaFinanceira',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='baixa_comissao_rep',
    )

    estornada = models.BooleanField(default=False, db_index=True)
    motivo_estorno = models.TextField(blank=True)
    estornada_em = models.DateTimeField(null=True, blank=True)
    estornada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='baixas_comissao_rep_estornadas',
    )
    observacoes = models.TextField(blank=True)

    registrada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='baixas_comissao_rep_registradas',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_recebimento', '-id']
        verbose_name = 'Baixa de comissão (representação)'
        verbose_name_plural = 'Baixas de comissão (representação)'
        constraints = [
            models.CheckConstraint(
                condition=Q(valor_recebido__gt=Decimal('0')),
                name='rep_baixa_com_valor_pos_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['conta_receber', 'estornada', 'data_recebimento'],
                name='rep_baixa_cr_est_dt_idx',
            ),
        ]

    def __str__(self) -> str:
        st = ' [ESTORNADA]' if self.estornada else ''
        return f'Baixa #{self.pk} {self.conta_receber.numero} R$ {self.valor_recebido}{st}'
