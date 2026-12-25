"""Modelos de Pedidos de Representação Comercial, Itens e Histórico append-only."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.representacao.models.contrato import ContratoRepresentacaoVersao
from apps.representacao.models.representada import EmpresaRepresentada

CENTAVO = Decimal('0.01')
CEM = Decimal('100')


class PedidoRepresentacao(models.Model):
    """
    Pedido de intermediação comercial emitido para uma Empresa Representada.

    Totalmente segregado de `comercial.PedidoVenda`, NF-e própria e estoque.
    O campo `cliente` representa o comprador final da mercadoria, sem se confundir
    com o tomador da NFS-e de comissão (definido em `contrato_versao`).
    """

    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        ENVIADO_REPRESENTADA = 'ENVIADO_REPRESENTADA', 'Enviado à representada'
        CONFIRMADO = 'CONFIRMADO', 'Confirmado'
        PARCIALMENTE_FATURADO = 'PARCIALMENTE_FATURADO', 'Parcialmente faturado'
        FATURADO = 'FATURADO', 'Faturado'
        CANCELADO = 'CANCELADO', 'Cancelado'
        ENCERRADO = 'ENCERRADO', 'Encerrado'

    # Único por empresa prestadora (série diária por empresa).
    numero = models.CharField(max_length=40, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='pedidos_representacao',
        help_text='Empresa prestadora do serviço de representação comercial.',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.PROTECT,
        related_name='pedidos',
    )
    contrato_versao = models.ForeignKey(
        ContratoRepresentacaoVersao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='pedidos',
        help_text='Versão contratual aplicável; define regras de comissão e o tomador da NFS-e.',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.PROTECT,
        related_name='pedidos_representacao',
        help_text='Cliente final comprador da mercadoria (não se confunde com o tomador da NFS-e).',
    )
    vendedor = models.ForeignKey(
        'comercial.Vendedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pedidos_representacao',
    )
    colaborador_responsavel = models.ForeignKey(
        'cadastros.Colaborador',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pedidos_representacao',
    )
    numero_pedido_cliente = models.CharField(max_length=80, blank=True, db_index=True)
    numero_pedido_representada = models.CharField(max_length=80, blank=True, db_index=True)
    data_emissao = models.DateField(db_index=True)
    previsao_faturamento = models.DateField(null=True, blank=True)
    condicao_pagamento_texto = models.CharField(max_length=160, blank=True)

    valor_total_estimado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_faturado_acumulado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_cancelado_devolvido = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    status = models.CharField(
        max_length=28,
        choices=Status.choices,
        default=Status.RASCUNHO,
        db_index=True,
    )
    motivo_cancelamento = models.TextField(blank=True)
    enviado_em = models.DateTimeField(null=True, blank=True)
    confirmado_em = models.DateTimeField(null=True, blank=True)
    cancelado_em = models.DateTimeField(null=True, blank=True)
    encerrado_em = models.DateTimeField(null=True, blank=True)
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pedidos_representacao_criados',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pedidos_representacao_atualizados',
    )

    class Meta:
        ordering = ['-data_emissao', '-id']
        verbose_name = 'Pedido de representação'
        verbose_name_plural = 'Pedidos de representação'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'], name='rep_ped_emp_numero_uniq'
            ),
        ]
        indexes = [
            models.Index(fields=['empresa', 'representada', 'status'], name='rep_ped_emp_rep_st_idx'),
            models.Index(fields=['cliente', 'data_emissao'], name='rep_ped_cli_emi_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.numero} — {self.representada.razao_social}'

    @property
    def pode_editar(self) -> bool:
        return (
            self.status in (self.Status.RASCUNHO, self.Status.ENVIADO_REPRESENTADA)
            and (self.valor_faturado_acumulado or Decimal('0')) <= Decimal('0')
        )

    def clean(self) -> None:
        super().clean()
        if self.contrato_versao_id:
            cv = self.contrato_versao
            if cv.contrato.representada_id != self.representada_id:
                raise ValidationError(
                    {'contrato_versao': 'A versão contratual informada pertence a outra empresa representada.'}
                )
            if cv.contrato.empresa_id != self.empresa_id:
                raise ValidationError(
                    {'contrato_versao': 'A versão contratual informada pertence a outra empresa prestadora.'}
                )


class ItemPedidoRepresentacao(models.Model):
    """Linha de item de um Pedido de Representação (sem reserva ou baixa de estoque)."""

    pedido = models.ForeignKey(
        PedidoRepresentacao,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    ordem = models.PositiveIntegerField(default=1)
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_pedido_representacao',
    )
    codigo_item_representada = models.CharField(max_length=80, blank=True)
    descricao = models.CharField(max_length=255)
    ncm = models.CharField(max_length=16, blank=True)
    unidade = models.CharField(max_length=16, default='UN')
    quantidade = models.DecimalField(max_digits=14, decimal_places=4)
    quantidade_faturada = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    quantidade_devolvida = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    valor_unitario = models.DecimalField(max_digits=14, decimal_places=4)
    desconto_percentual = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal('0'))
    valor_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    aliquota_comissao_override = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
        help_text='Percentual de comissão específico para este item (exige justificativa auditada).',
    )
    justificativa_override_comissao = models.TextField(blank=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['ordem', 'id']
        verbose_name = 'Item do pedido de representação'
        verbose_name_plural = 'Itens do pedido de representação'
        constraints = [
            models.CheckConstraint(
                condition=Q(quantidade__gt=Decimal('0')),
                name='rep_item_ped_qtd_gt_zero_chk',
            ),
            models.CheckConstraint(
                condition=Q(valor_unitario__gte=Decimal('0')),
                name='rep_item_ped_vl_unit_gte_zero_chk',
            ),
            models.CheckConstraint(
                condition=Q(desconto_percentual__gte=Decimal('0'))
                & Q(desconto_percentual__lte=CEM),
                name='rep_item_ped_desc_0_100_chk',
            ),
            models.CheckConstraint(
                condition=Q(aliquota_comissao_override__isnull=True)
                | (
                    Q(aliquota_comissao_override__gte=Decimal('0'))
                    & Q(aliquota_comissao_override__lte=CEM)
                ),
                name='rep_item_ped_override_0_100_chk',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.pedido.numero} #{self.ordem} — {self.descricao[:50]}'

    def calcular_valor_total(self) -> Decimal:
        qtd = self.quantidade or Decimal('0')
        unit = self.valor_unitario or Decimal('0')
        desc = self.desconto_percentual or Decimal('0')
        fator = Decimal('1') - (desc / CEM)
        return (qtd * unit * fator).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    def clean(self) -> None:
        super().clean()
        if self.quantidade is None or self.quantidade <= 0:
            raise ValidationError({'quantidade': 'A quantidade do item deve ser maior que zero.'})
        if self.valor_unitario is None or self.valor_unitario < 0:
            raise ValidationError({'valor_unitario': 'O valor unitário não pode ser negativo.'})
        if self.desconto_percentual is not None and (
            self.desconto_percentual < 0 or self.desconto_percentual > CEM
        ):
            raise ValidationError({'desconto_percentual': 'O desconto deve estar entre 0 e 100%.'})
        if self.aliquota_comissao_override is not None:
            if self.aliquota_comissao_override < 0 or self.aliquota_comissao_override > CEM:
                raise ValidationError(
                    {'aliquota_comissao_override': 'A alíquota de override deve estar entre 0 e 100%.'}
                )
            if not (self.justificativa_override_comissao or '').strip():
                raise ValidationError(
                    {
                        'justificativa_override_comissao': (
                            'Informe uma justificativa auditável ao definir override de alíquota de comissão.'
                        )
                    }
                )

    def save(self, *args, **kwargs):
        if self.ncm:
            self.ncm = ''.join(ch for ch in str(self.ncm) if ch.isdigit())[:16]
        if self.unidade:
            self.unidade = self.unidade.strip().upper()[:16]
        self.valor_total = self.calcular_valor_total()
        super().save(*args, **kwargs)


class PedidoRepresentacaoHistorico(models.Model):
    """Trilha append-only de eventos de ciclo de vida do Pedido de Representação."""

    class TipoEvento(models.TextChoices):
        CRIACAO = 'CRIACAO', 'Criação do pedido'
        EDICAO = 'EDICAO', 'Edição do pedido'
        ENVIO_REPRESENTADA = 'ENVIO_REPRESENTADA', 'Enviado à representada'
        CONFIRMACAO = 'CONFIRMACAO', 'Confirmado pela representada'
        CANCELAMENTO = 'CANCELAMENTO', 'Cancelado'
        ENCERRAMENTO = 'ENCERRAMENTO', 'Encerrado'
        OVERRIDE_COMISSAO = 'OVERRIDE_COMISSAO', 'Override de comissão registrado'

    pedido = models.ForeignKey(
        PedidoRepresentacao,
        on_delete=models.CASCADE,
        related_name='historico',
    )
    tipo_evento = models.CharField(max_length=40, choices=TipoEvento.choices, db_index=True)
    status_anterior = models.CharField(max_length=28, blank=True)
    status_novo = models.CharField(max_length=28, blank=True)
    descricao = models.CharField(max_length=255)
    motivo = models.TextField(blank=True)
    dados_json = models.JSONField(default=dict, blank=True)
    ator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_pedido_representacao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Histórico do pedido de representação'
        verbose_name_plural = 'Histórico de pedidos de representação'

    def __str__(self) -> str:
        return f'{self.pedido.numero} [{self.tipo_evento}]'
