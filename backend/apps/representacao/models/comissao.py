"""Modelos do Motor de Comissões, Apuração e Fechamento Periódico (Etapa 4)."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.representacao.models.contrato import ContratoRepresentacaoVersao
from apps.representacao.models.documento_terceiro import (
    DocumentoFiscalTerceiro,
    VinculoFaturamentoRepresentacao,
)
from apps.representacao.models.eventos import (
    EventoComercialRepresentacao,
    EventoFinanceiroOperacaoRepresentacao,
    EventoFiscalDocumentoTerceiro,
)
from apps.representacao.models.pedido import PedidoRepresentacao
from apps.representacao.models.representada import EmpresaRepresentada


class LancamentoComissao(models.Model):
    """
    Lançamento individual e auditável de comissão (crédito, estorno fiscal ou ajuste comercial).

    Cada lançamento carrega `chave_idempotencia` única (evitando duplicidade) e
    `memoria_calculo_json` completa com a fórmula, flags, faixas e referências usadas na apuração.
    """

    class TipoLancamento(models.TextChoices):
        CREDITO_FATURAMENTO = 'CREDITO_FATURAMENTO', 'Crédito por faturamento (NF-e)'
        CREDITO_LIQUIDACAO = 'CREDITO_LIQUIDACAO', 'Crédito por liquidação de parcela'
        ESTORNO_CANCELAMENTO = 'ESTORNO_CANCELAMENTO', 'Estorno por cancelamento SEFAZ'
        ESTORNO_DEVOLUCAO = 'ESTORNO_DEVOLUCAO', 'Estorno por devolução fiscal'
        ESTORNO_LIQUIDACAO = 'ESTORNO_LIQUIDACAO', 'Estorno de liquidação financeira'
        AJUSTE_COMERCIAL_CREDITO = 'AJUSTE_COMERCIAL_CREDITO', 'Ajuste comercial (crédito)'
        AJUSTE_COMERCIAL_DEBITO = 'AJUSTE_COMERCIAL_DEBITO', 'Ajuste comercial (débito)'
        GLOSA_COMERCIAL = 'GLOSA_COMERCIAL', 'Glosa comercial'

    class Status(models.TextChoices):
        APURADO = 'APURADO', 'Apurado (disponível)'
        AGUARDANDO_REVISAO = 'AGUARDANDO_REVISAO', 'Aguardando revisão manual'
        EM_FECHAMENTO = 'EM_FECHAMENTO', 'Em fechamento'
        FECHADO = 'FECHADO', 'Fechado'
        ESTORNADO = 'ESTORNADO', 'Estornado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='lancamentos_comissao_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.PROTECT,
        related_name='lancamentos_comissao',
    )
    contrato_versao = models.ForeignKey(
        ContratoRepresentacaoVersao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='lancamentos_comissao',
    )
    pedido = models.ForeignKey(
        PedidoRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_comissao',
    )
    documento = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_comissao',
    )
    vinculo_faturamento = models.ForeignKey(
        VinculoFaturamentoRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_comissao',
    )
    evento_fiscal = models.ForeignKey(
        EventoFiscalDocumentoTerceiro,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_comissao',
    )
    evento_comercial = models.ForeignKey(
        EventoComercialRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_comissao',
    )
    evento_financeiro = models.ForeignKey(
        EventoFinanceiroOperacaoRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_comissao',
    )

    tipo_lancamento = models.CharField(
        max_length=32,
        choices=TipoLancamento.choices,
        db_index=True,
    )
    competencia_referencia = models.DateField(db_index=True)
    valor_base_calculo = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    aliquota_aplicada = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        default=Decimal('0'),
    )
    valor_comissao = models.DecimalField(max_digits=14, decimal_places=2)
    sinal = models.SmallIntegerField(default=1)
    chave_idempotencia = models.CharField(max_length=160, unique=True)
    memoria_calculo_json = models.JSONField(default=dict, blank=True)

    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.APURADO,
        db_index=True,
    )
    observacoes = models.TextField(blank=True)

    gerado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_comissao_gerados',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-competencia_referencia', '-id']
        verbose_name = 'Lançamento de comissão (representação)'
        verbose_name_plural = 'Lançamentos de comissão (representação)'
        constraints = [
            models.CheckConstraint(
                condition=Q(sinal__in=(-1, 1)),
                name='rep_lanc_com_sinal_chk',
            ),
            models.CheckConstraint(
                condition=Q(aliquota_aplicada__gte=Decimal('0'))
                & Q(aliquota_aplicada__lte=Decimal('100')),
                name='rep_lanc_com_aliq_0_100_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['empresa', 'representada', 'competencia_referencia'],
                name='rep_lanc_emp_rep_comp_idx',
            ),
            models.Index(
                fields=['representada', 'status', 'competencia_referencia'],
                name='rep_lanc_rep_st_comp_idx',
            ),
        ]

    def __str__(self) -> str:
        return (
            f'#{self.pk} {self.get_tipo_lancamento_display()} '
            f'({self.competencia_referencia}) R$ {self.valor_comissao}'
        )


class FechamentoComissao(models.Model):
    """
    Fechamento periódico de comissões por Empresa Representada.

    Ao ser fechado (`FECHADO`), congela integralmente `snapshot_fechamento_json` e
    `tomador_nfse_snapshot_json`, garantindo que alterações futuras em contratos nunca
    recalculem silenciosamente fechamentos encerrados.
    """

    class Status(models.TextChoices):
        PREVIA = 'PREVIA', 'Prévia'
        EM_CONFERENCIA = 'EM_CONFERENCIA', 'Em conferência'
        APROVADO_INTERNO = 'APROVADO_INTERNO', 'Aprovado internamente'
        ENVIADO_REPRESENTADA = 'ENVIADO_REPRESENTADA', 'Enviado à representada'
        CONTESTADO = 'CONTESTADO', 'Contestado'
        FECHADO = 'FECHADO', 'Fechado'
        REABERTO = 'REABERTO', 'Reaberto'
        CANCELADO = 'CANCELADO', 'Cancelado'

    # Único por empresa prestadora (série diária por empresa).
    numero = models.CharField(max_length=40, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='fechamentos_comissao_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.PROTECT,
        related_name='fechamentos_comissao',
    )
    contrato_versao = models.ForeignKey(
        ContratoRepresentacaoVersao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='fechamentos_comissao',
        help_text='Versão contratual de referência do fechamento (define tomador da NFS-e e calendário).',
    )

    competencia_inicio = models.DateField(db_index=True)
    competencia_fim = models.DateField(db_index=True)
    data_corte = models.DateField(null=True, blank=True)
    data_vencimento_prevista = models.DateField(null=True, blank=True)

    total_base_calculo = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    total_creditos = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    total_estornos_fiscais = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    total_ajustes_comerciais = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    valor_liquido_comissao = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )

    tomador_nfse_snapshot_json = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'Snapshot do tomador explícito da NFS-e (Empresa Representada ou tomador contratual '
            'customizado, nunca inferido do cliente final comprador da mercadoria).'
        ),
    )
    snapshot_fechamento_json = models.JSONField(
        default=dict,
        blank=True,
        help_text='Snapshot imutável consolidado no encerramento do fechamento.',
    )

    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PREVIA,
        db_index=True,
    )
    versao_fechamento = models.PositiveIntegerField(default=1)
    motivo_contestacao = models.TextField(blank=True)
    motivo_reabertura = models.TextField(blank=True)
    observacoes = models.TextField(blank=True)

    aprovado_em = models.DateTimeField(null=True, blank=True)
    aprovado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fechamentos_comissao_aprovados',
    )
    enviado_em = models.DateTimeField(null=True, blank=True)
    fechado_em = models.DateTimeField(null=True, blank=True)
    fechado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fechamentos_comissao_fechados',
    )
    reaberto_em = models.DateTimeField(null=True, blank=True)
    reaberto_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fechamentos_comissao_reabertos',
    )

    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fechamentos_comissao_criados',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fechamentos_comissao_atualizados',
    )

    class Meta:
        ordering = ['-competencia_fim', '-id']
        verbose_name = 'Fechamento de comissão (representação)'
        verbose_name_plural = 'Fechamentos de comissão (representação)'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'], name='rep_fech_emp_numero_uniq'
            ),
            models.CheckConstraint(
                condition=Q(competencia_fim__gte=F('competencia_inicio')),
                name='rep_fech_comp_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['empresa', 'representada', 'status'],
                name='rep_fech_emp_rep_st_idx',
            ),
            models.Index(
                fields=['representada', 'competencia_inicio', 'competencia_fim'],
                name='rep_fech_rep_comp_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.numero} — {self.representada.razao_social} ({self.get_status_display()})'

    @property
    def esta_congelado(self) -> bool:
        return self.status == self.Status.FECHADO

    def clean(self) -> None:
        super().clean()
        if (
            self.competencia_inicio
            and self.competencia_fim
            and self.competencia_fim < self.competencia_inicio
        ):
            raise ValidationError(
                {'competencia_fim': 'A competência final não pode ser anterior à inicial.'}
            )


class FechamentoComissaoItem(models.Model):
    """
    Vínculo entre um FechamentoComissao e um LancamentoComissao.

    A constraint parcial `rep_fech_item_lanc_ativo_uniq` impede em nível de banco de dados
    que o mesmo lançamento participe de dois fechamentos ativos simultaneamente.
    """

    fechamento = models.ForeignKey(
        FechamentoComissao,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    lancamento = models.ForeignKey(
        LancamentoComissao,
        on_delete=models.PROTECT,
        related_name='itens_fechamento',
    )
    ativo = models.BooleanField(default=True, db_index=True)

    # Snapshot da linha no fechamento (preservado no encerramento)
    valor_base_snapshot = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    aliquota_snapshot = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        default=Decimal('0'),
    )
    valor_comissao_snapshot = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    memoria_snapshot_json = models.JSONField(default=dict, blank=True)

    incluido_em = models.DateTimeField(auto_now_add=True)
    incluido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_fechamento_comissao_incluidos',
    )

    class Meta:
        ordering = ['id']
        verbose_name = 'Item de fechamento de comissão'
        verbose_name_plural = 'Itens de fechamento de comissão'
        constraints = [
            models.UniqueConstraint(
                fields=['fechamento', 'lancamento'],
                name='rep_fech_item_fech_lanc_uniq',
            ),
            models.UniqueConstraint(
                fields=['lancamento'],
                condition=Q(ativo=True),
                name='rep_fech_item_lanc_ativo_uniq',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.fechamento.numero} -> Lanc #{self.lancamento_id}'


class FechamentoComissaoEvento(models.Model):
    """Trilha append-only do ciclo de vida do Fechamento de Comissões."""

    class TipoEvento(models.TextChoices):
        CRIACAO = 'CRIACAO', 'Criação do fechamento'
        ATUALIZACAO_ITENS = 'ATUALIZACAO_ITENS', 'Atualização de lançamentos'
        CONFERENCIA = 'CONFERENCIA', 'Enviado para conferência'
        APROVACAO_INTERNA = 'APROVACAO_INTERNA', 'Aprovado internamente'
        ENVIO_REPRESENTADA = 'ENVIO_REPRESENTADA', 'Enviado à representada'
        CONTESTACAO = 'CONTESTACAO', 'Contestado'
        FECHAMENTO = 'FECHAMENTO', 'Fechamento congelado'
        REABERTURA = 'REABERTURA', 'Reabertura controlada'
        CANCELAMENTO = 'CANCELAMENTO', 'Cancelado'

    fechamento = models.ForeignKey(
        FechamentoComissao,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    tipo_evento = models.CharField(
        max_length=28,
        choices=TipoEvento.choices,
        db_index=True,
    )
    status_anterior = models.CharField(max_length=24, blank=True)
    status_novo = models.CharField(max_length=24, blank=True)
    descricao = models.CharField(max_length=255)
    motivo = models.TextField(blank=True)
    dados_json = models.JSONField(default=dict, blank=True)
    ator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_fechamento_comissao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Evento de fechamento de comissão'
        verbose_name_plural = 'Eventos de fechamento de comissão'

    def __str__(self) -> str:
        return f'{self.fechamento.numero} [{self.tipo_evento}]'


class ConciliacaoDemonstrativoRepresentada(models.Model):
    """Demonstrativo enviado pela representada, conferido × apuração (item 5)."""

    fechamento = models.ForeignKey(
        FechamentoComissao, on_delete=models.CASCADE, related_name='conciliacoes_demonstrativo'
    )
    nome_arquivo = models.CharField(max_length=255, blank=True)
    total_demonstrativo = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    total_apurado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    diferenca_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    total_divergencias = models.PositiveIntegerField(default=0)
    linhas_json = models.JSONField(default=list, blank=True)
    resumo_json = models.JSONField(default=dict, blank=True)
    importado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='conciliacoes_demonstrativo_importadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Conciliação do demonstrativo da representada'
        verbose_name_plural = 'Conciliações do demonstrativo da representada'

    def __str__(self) -> str:
        return f'Conciliação {self.fechamento.numero} ({self.total_divergencias} divergência(s))'
