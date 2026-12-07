"""Modelos estritamente separados dos 3 domínios de eventos da Representação Comercial.

1. EventoFiscalDocumentoTerceiro: eventos oficiais SEFAZ/NF-e (cancelamento 110111, CC-e 110110,
   NF-e de devolução finNFe=4, NF-e complementar finNFe=2, denegação).
2. EventoComercialRepresentacao: ocorrências de gestão comercial (glosa, ajuste de comissão,
   divergência operacional, correção de vínculo, autorização de exceção de XML, contestação).
3. EventoFinanceiroOperacaoRepresentacao: eventos de liquidação/inadimplência de parcelas/duplicatas
   da NF-e de terceiro (liquidação parcial/total, estorno de liquidação, inadimplência).
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.representacao.models.custodia_xml import ArquivoXmlRepresentacao
from apps.representacao.models.documento_terceiro import (
    DocumentoFiscalTerceiro,
    VinculoFaturamentoRepresentacao,
)
from apps.representacao.models.pedido import PedidoRepresentacao
from apps.representacao.models.representada import EmpresaRepresentada


class EventoFiscalDocumentoTerceiro(models.Model):
    """Domínio 1 — Eventos fiscais oficiais SEFAZ/NF-e sobre documento fiscal de terceiro."""

    class TipoEventoFiscal(models.TextChoices):
        CANCELAMENTO_SEFAZ_110111 = 'CANCELAMENTO_SEFAZ_110111', 'Cancelamento SEFAZ (110111)'
        CARTA_CORRECAO_110110 = 'CARTA_CORRECAO_110110', 'Carta de Correção SEFAZ (110110)'
        NFE_DEVOLUCAO_VINCULADA = 'NFE_DEVOLUCAO_VINCULADA', 'NF-e de devolução referenciada'
        NFE_COMPLEMENTAR_VINCULADA = (
            'NFE_COMPLEMENTAR_VINCULADA',
            'NF-e complementar referenciada',
        )
        DENEGACAO_SEFAZ = 'DENEGACAO_SEFAZ', 'Denegação SEFAZ'
        OUTRO_EVENTO_SEFAZ = 'OUTRO_EVENTO_SEFAZ', 'Outro evento oficial SEFAZ'

    documento = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.PROTECT,
        related_name='eventos_fiscais',
    )
    arquivo_xml = models.ForeignKey(
        ArquivoXmlRepresentacao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='eventos_fiscais',
    )
    documento_correlato = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_fiscais_como_correlato',
        help_text='NF-e de devolução ou complementar vinculada ao documento original.',
    )
    tipo_evento_fiscal = models.CharField(
        max_length=32,
        choices=TipoEventoFiscal.choices,
        db_index=True,
    )
    codigo_tp_evento = models.CharField(max_length=12, blank=True, db_index=True)
    protocolo_evento = models.CharField(max_length=64, blank=True, db_index=True)
    id_evento = models.CharField(max_length=80, blank=True)
    sequencial_evento = models.PositiveIntegerField(default=0)
    data_evento = models.DateTimeField(null=True, blank=True, db_index=True)
    descricao_oficial = models.CharField(max_length=255, blank=True)
    justificativa_sefaz = models.TextField(blank=True)
    valor_impacto_fiscal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    evento_json = models.JSONField(default=dict, blank=True)
    processado_comissao = models.BooleanField(default=False, db_index=True)

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_fiscais_representacao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-data_evento', '-criado_em', '-id']
        verbose_name = 'Evento fiscal de documento de terceiro'
        verbose_name_plural = 'Eventos fiscais de documentos de terceiros'
        constraints = [
            models.UniqueConstraint(
                fields=['documento', 'codigo_tp_evento', 'sequencial_evento'],
                condition=Q(sequencial_evento__gt=0) & ~Q(codigo_tp_evento=''),
                name='rep_ev_fiscal_doc_tp_seq_uniq',
            ),
            models.UniqueConstraint(
                fields=['documento', 'documento_correlato', 'tipo_evento_fiscal'],
                condition=Q(documento_correlato__isnull=False),
                name='rep_ev_fiscal_doc_correlato_tipo_uniq',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.documento.numero} — {self.get_tipo_evento_fiscal_display()}'


class EventoComercialRepresentacao(models.Model):
    """Domínio 2 — Eventos comerciais (glosas, ajustes, divergências, correções e exceções XML)."""

    class TipoEventoComercial(models.TextChoices):
        GLOSA_COMERCIAL = 'GLOSA_COMERCIAL', 'Glosa comercial'
        AJUSTE_COMISSAO_CREDITO = 'AJUSTE_COMISSAO_CREDITO', 'Ajuste de comissão (crédito)'
        AJUSTE_COMISSAO_DEBITO = 'AJUSTE_COMISSAO_DEBITO', 'Ajuste de comissão (débito)'
        DIVERGENCIA_OPERACIONAL = 'DIVERGENCIA_OPERACIONAL', 'Divergência operacional'
        CORRECAO_VINCULO = 'CORRECAO_VINCULO', 'Correção de vínculo de faturamento'
        AUTORIZACAO_EXCECAO_XML = 'AUTORIZACAO_EXCECAO_XML', 'Autorização de exceção de XML'
        CONTESTACAO_REPRESENTADA = 'CONTESTACAO_REPRESENTADA', 'Contestação junto à representada'
        RESOLUCAO_DIVERGENCIA = 'RESOLUCAO_DIVERGENCIA', 'Resolução de divergência'

    class Status(models.TextChoices):
        REGISTRADO = 'REGISTRADO', 'Registrado'
        PENDENTE_APROVACAO = 'PENDENTE_APROVACAO', 'Pendente de aprovação'
        APROVADO = 'APROVADO', 'Aprovado'
        REJEITADO = 'REJEITADO', 'Rejeitado'
        ESTORNADO = 'ESTORNADO', 'Estornado'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='eventos_comerciais_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_comerciais',
    )
    pedido = models.ForeignKey(
        PedidoRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_comerciais',
    )
    documento = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_comerciais',
    )
    vinculo_faturamento = models.ForeignKey(
        VinculoFaturamentoRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_comerciais',
    )

    tipo_evento_comercial = models.CharField(
        max_length=32,
        choices=TipoEventoComercial.choices,
        db_index=True,
    )
    categoria_motivo = models.CharField(max_length=80, blank=True)
    justificativa = models.TextField()
    valor_base_impacto = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    valor_comissao_impacto = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    dados_antes_json = models.JSONField(default=dict, blank=True)
    dados_depois_json = models.JSONField(default=dict, blank=True)

    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.REGISTRADO,
        db_index=True,
    )
    motivo_decisao = models.TextField(blank=True)

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_comerciais_representacao_registrados',
    )
    aprovado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_comerciais_representacao_aprovados',
    )
    aprovado_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Evento comercial (representação)'
        verbose_name_plural = 'Eventos comerciais (representação)'
        indexes = [
            models.Index(
                fields=['empresa', 'tipo_evento_comercial', 'status'],
                name='rep_ev_com_emp_tipo_st_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.get_tipo_evento_comercial_display()} [{self.status}]'

    def clean(self) -> None:
        super().clean()
        if not (self.justificativa or '').strip():
            raise ValidationError({'justificativa': 'A justificativa é obrigatória para eventos comerciais.'})


class EventoFinanceiroOperacaoRepresentacao(models.Model):
    """Domínio 3 — Eventos financeiros das parcelas/duplicatas da operação (liquidação/inadimplência)."""

    class TipoEventoFinanceiro(models.TextChoices):
        LIQUIDACAO_PARCELA_TOTAL = 'LIQUIDACAO_PARCELA_TOTAL', 'Liquidação total de parcela'
        LIQUIDACAO_PARCELA_PARCIAL = 'LIQUIDACAO_PARCELA_PARCIAL', 'Liquidação parcial de parcela'
        ESTORNO_LIQUIDACAO = 'ESTORNO_LIQUIDACAO', 'Estorno de liquidação'
        INADIMPLENCIA_REGISTRADA = 'INADIMPLENCIA_REGISTRADA', 'Inadimplência registrada'
        RECUPERACAO_INADIMPLENCIA = 'RECUPERACAO_INADIMPLENCIA', 'Recuperação de inadimplência'
        PRORROGACAO_VENCIMENTO = 'PRORROGACAO_VENCIMENTO', 'Prorrogação de vencimento'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='eventos_financeiros_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_financeiros',
    )
    documento = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.PROTECT,
        related_name='eventos_financeiros',
    )
    numero_parcela_duplicata = models.CharField(max_length=40, default='001', db_index=True)
    vencimento_duplicata = models.DateField(null=True, blank=True)
    tipo_evento_financeiro = models.CharField(
        max_length=32,
        choices=TipoEventoFinanceiro.choices,
        db_index=True,
    )
    data_evento_financeiro = models.DateField(db_index=True)
    valor_parcela_original = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    valor_liquidado = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    referencia_comprovante = models.CharField(max_length=160, blank=True)
    observacoes = models.TextField(blank=True)
    processado_comissao = models.BooleanField(default=False, db_index=True)
    chave_idempotencia = models.CharField(max_length=120, unique=True)
    estornado = models.BooleanField(default=False, db_index=True)
    motivo_estorno = models.TextField(blank=True)
    evento_origem = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_estorno',
    )

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_financeiros_representacao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-data_evento_financeiro', '-criado_em', '-id']
        verbose_name = 'Evento financeiro de operação (representação)'
        verbose_name_plural = 'Eventos financeiros de operações (representação)'
        constraints = [
            models.CheckConstraint(
                condition=Q(valor_parcela_original__gte=Decimal('0')),
                name='rep_ev_fin_vl_orig_gte_zero_chk',
            ),
            models.CheckConstraint(
                condition=Q(valor_liquidado__gte=Decimal('0')),
                name='rep_ev_fin_vl_liq_gte_zero_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['documento', 'numero_parcela_duplicata', 'estornado'],
                name='rep_ev_fin_doc_parc_est_idx',
            ),
        ]

    def __str__(self) -> str:
        return (
            f'NF {self.documento.numero} parc {self.numero_parcela_duplicata} — '
            f'{self.get_tipo_evento_financeiro_display()}'
        )
