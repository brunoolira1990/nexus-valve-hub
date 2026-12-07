"""Modelos de Documentos Fiscais de Terceiros, Itens e Vínculos de Faturamento (N:M)."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.representacao.models.custodia_xml import ArquivoXmlRepresentacao
from apps.representacao.models.pedido import ItemPedidoRepresentacao, PedidoRepresentacao
from apps.representacao.models.representada import EmpresaRepresentada


class DocumentoFiscalTerceiro(models.Model):
    """
    NF-e emitida por empresa representada (ou filial autorizada) para o cliente final comprador.

    Segregação absoluta:
    - Não cria nem altera registros em `fiscal.NFeSaida`, `fiscal.NFeEntrada`,
      `fiscal.NFeSaidaHistoricaImportada` ou `fiscal.NFeEntradaHistoricaImportada`.
    - Não movimenta estoque nem financeiro legado.
    """

    class TipoDocumento(models.TextChoices):
        NFE_FATURAMENTO = 'NFE_FATURAMENTO', 'NF-e de faturamento'
        NFE_DEVOLUCAO = 'NFE_DEVOLUCAO', 'NF-e de devolução'
        NFE_COMPLEMENTAR = 'NFE_COMPLEMENTAR', 'NF-e complementar'
        NFE_AJUSTE = 'NFE_AJUSTE', 'NF-e de ajuste'

    class StatusFiscal(models.TextChoices):
        AUTORIZADA = 'AUTORIZADA', 'Autorizada'
        CANCELADA = 'CANCELADA', 'Cancelada (SEFAZ)'
        DEVOLVIDA_PARCIAL = 'DEVOLVIDA_PARCIAL', 'Devolvida parcialmente'
        DEVOLVIDA_TOTAL = 'DEVOLVIDA_TOTAL', 'Devolvida totalmente'
        DENEGADA = 'DENEGADA', 'Denegada'
        INVALIDADA = 'INVALIDADA', 'Invalidada'

    class StatusValidacaoOperacional(models.TextChoices):
        VALIDO = 'VALIDO', 'Válido operacionalmente'
        PENDENTE_AUTORIZACAO_EXCECAO = (
            'PENDENTE_AUTORIZACAO_EXCECAO',
            'Pendente de autorização de exceção',
        )
        EXCECAO_AUTORIZADA = 'EXCECAO_AUTORIZADA', 'Exceção autorizada'
        REJEITADO_OPERACIONAL = 'REJEITADO_OPERACIONAL', 'Rejeitado operacionalmente'

    class StatusVinculacao(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente de vínculo'
        PARCIAL = 'PARCIAL', 'Vinculada parcialmente'
        VINCULADA = 'VINCULADA', 'Vinculada'
        DIVERGENTE = 'DIVERGENTE', 'Divergente'
        IGNORADA = 'IGNORADA', 'Ignorada operacionalmente'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='documentos_terceiros_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='documentos_terceiros',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documentos_terceiros_representacao',
        help_text='Cliente final comprador da mercadoria identificado no destinatário do XML.',
    )
    arquivo_xml = models.OneToOneField(
        ArquivoXmlRepresentacao,
        on_delete=models.PROTECT,
        related_name='documento_terceiro',
    )

    tipo_documento = models.CharField(
        max_length=24,
        choices=TipoDocumento.choices,
        default=TipoDocumento.NFE_FATURAMENTO,
        db_index=True,
    )
    chave_acesso = models.CharField(max_length=44, db_index=True)
    numero = models.CharField(max_length=20, db_index=True)
    serie = models.CharField(max_length=10, blank=True)
    modelo = models.CharField(max_length=4, default='55')
    data_emissao = models.DateTimeField(null=True, blank=True, db_index=True)
    natureza_operacao = models.CharField(max_length=160, blank=True)
    finalidade_nfe = models.CharField(max_length=2, default='1', db_index=True)
    tipo_nf = models.CharField(max_length=2, default='1')
    chave_referenciada = models.CharField(max_length=44, blank=True, db_index=True)
    documento_referenciado = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documentos_correlatos',
    )

    cnpj_emitente = models.CharField(max_length=20, db_index=True)
    razao_emitente = models.CharField(max_length=255, blank=True)
    cnpj_destinatario = models.CharField(max_length=20, blank=True, db_index=True)
    razao_destinatario = models.CharField(max_length=255, blank=True)
    numero_pedido_xml = models.CharField(max_length=80, blank=True, db_index=True)

    # Totais extraídos fielmente do XML (sem inventar valores)
    v_prod = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_nf = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_ipi = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_icms = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_icms_st = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_frete = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_seg = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_desc = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_outro = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_pis = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_cofins = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_ibs = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_cbs = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    totais_json = models.JSONField(default=dict, blank=True)
    duplicatas_json = models.JSONField(default=list, blank=True)
    prot_json = models.JSONField(default=dict, blank=True)

    status_fiscal = models.CharField(
        max_length=24,
        choices=StatusFiscal.choices,
        default=StatusFiscal.AUTORIZADA,
        db_index=True,
    )
    status_validacao_operacional = models.CharField(
        max_length=32,
        choices=StatusValidacaoOperacional.choices,
        default=StatusValidacaoOperacional.VALIDO,
        db_index=True,
    )
    validacoes_json = models.JSONField(default=dict, blank=True)
    excecao_categoria = models.CharField(max_length=64, blank=True)
    excecao_justificativa = models.TextField(blank=True)
    excecao_autorizada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documentos_terceiros_excecoes_autorizadas',
    )
    excecao_autorizada_em = models.DateTimeField(null=True, blank=True)

    status_vinculacao = models.CharField(
        max_length=20,
        choices=StatusVinculacao.choices,
        default=StatusVinculacao.PENDENTE,
        db_index=True,
    )
    valor_vinculado_total = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
    )
    observacoes = models.TextField(blank=True)

    importado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documentos_terceiros_importados',
    )
    importado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_emissao', '-id']
        verbose_name = 'Documento fiscal de terceiro (representação)'
        verbose_name_plural = 'Documentos fiscais de terceiros (representação)'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'chave_acesso'],
                name='rep_doc_terceiro_emp_chave_uniq',
            ),
        ]
        indexes = [
            models.Index(
                fields=['empresa', 'representada', 'status_fiscal'],
                name='rep_doc_emp_rep_stf_idx',
            ),
            models.Index(
                fields=['empresa', 'status_validacao_operacional'],
                name='rep_doc_emp_stval_idx',
            ),
            models.Index(
                fields=['empresa', 'status_vinculacao'],
                name='rep_doc_emp_stvinc_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'NF-e {self.numero}/{self.serie} ({self.chave_acesso[:12]}...)'

    @property
    def apto_para_vinculacao(self) -> bool:
        return self.status_validacao_operacional in (
            self.StatusValidacaoOperacional.VALIDO,
            self.StatusValidacaoOperacional.EXCECAO_AUTORIZADA,
        )


class ItemDocumentoFiscalTerceiro(models.Model):
    """Item individual lido do XML de NF-e de terceiro."""

    documento = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    n_item = models.PositiveIntegerField()
    c_prod = models.CharField(max_length=80, blank=True)
    x_prod = models.CharField(max_length=255)
    ncm = models.CharField(max_length=16, blank=True)
    cfop = models.CharField(max_length=8, blank=True)
    u_com = models.CharField(max_length=16, blank=True)
    q_com = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    v_un_com = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    v_prod = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_desc = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_frete = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_seg = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_outro = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_ipi = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_icms = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_icms_st = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_pis = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_cofins = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_ibs = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_cbs = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    x_ped = models.CharField(max_length=80, blank=True)
    n_item_ped = models.CharField(max_length=20, blank=True)
    prod_json = models.JSONField(default=dict, blank=True)
    imposto_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['n_item', 'id']
        verbose_name = 'Item de documento fiscal de terceiro'
        verbose_name_plural = 'Itens de documentos fiscais de terceiros'
        constraints = [
            models.UniqueConstraint(
                fields=['documento', 'n_item'],
                name='rep_item_doc_terceiro_nitem_uniq',
            ),
        ]

    def __str__(self) -> str:
        return f'NF {self.documento.numero} #{self.n_item} — {self.x_prod[:50]}'


class VinculoFaturamentoRepresentacao(models.Model):
    """
    Vínculo N:M (parcial ou total) entre DocumentoFiscalTerceiro e PedidoRepresentacao.

    Suporta:
    - 1 pedido atendido por múltiplos XMLs (faturamento parcial)
    - 1 XML atendendo múltiplos pedidos (faturamento consolidado)
    - Vínculo por item ou por cabeçalho com quantidade e valor vinculados explícitos.
    """

    class ModoVinculo(models.TextChoices):
        AUTOMATICO = 'AUTOMATICO', 'Automático'
        MANUAL = 'MANUAL', 'Manual'

    documento = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.PROTECT,
        related_name='vinculos_faturamento',
    )
    item_documento = models.ForeignKey(
        ItemDocumentoFiscalTerceiro,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='vinculos_faturamento',
    )
    pedido = models.ForeignKey(
        PedidoRepresentacao,
        on_delete=models.PROTECT,
        related_name='vinculos_faturamento',
    )
    item_pedido = models.ForeignKey(
        ItemPedidoRepresentacao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='vinculos_faturamento',
    )
    quantidade_vinculada = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal('0'),
    )
    valor_vinculado = models.DecimalField(max_digits=14, decimal_places=2)
    modo_vinculo = models.CharField(
        max_length=16,
        choices=ModoVinculo.choices,
        default=ModoVinculo.MANUAL,
    )
    ativo = models.BooleanField(default=True, db_index=True)
    observacoes = models.TextField(blank=True)

    vinculado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vinculos_faturamento_representacao',
    )
    vinculado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['documento_id', 'pedido_id', 'id']
        verbose_name = 'Vínculo de faturamento (representação)'
        verbose_name_plural = 'Vínculos de faturamento (representação)'
        constraints = [
            models.CheckConstraint(
                condition=Q(valor_vinculado__gt=Decimal('0')),
                name='rep_vinc_fat_val_gt_zero_chk',
            ),
            models.CheckConstraint(
                condition=Q(quantidade_vinculada__gte=Decimal('0')),
                name='rep_vinc_fat_qtd_gte_zero_chk',
            ),
        ]
        indexes = [
            models.Index(fields=['documento', 'ativo'], name='rep_vinc_doc_ativo_idx'),
            models.Index(fields=['pedido', 'ativo'], name='rep_vinc_ped_ativo_idx'),
        ]

    def __str__(self) -> str:
        return f'NF {self.documento.numero} <-> {self.pedido.numero} (R$ {self.valor_vinculado})'

    def clean(self) -> None:
        super().clean()
        if self.item_documento_id and self.item_documento.documento_id != self.documento_id:
            raise ValidationError({'item_documento': 'O item informado não pertence a este documento fiscal.'})
        if self.item_pedido_id and self.item_pedido.pedido_id != self.pedido_id:
            raise ValidationError({'item_pedido': 'O item informado não pertence a este pedido de representação.'})
        if self.pedido.empresa_id != self.documento.empresa_id:
            raise ValidationError({'pedido': 'O pedido pertence a outra empresa prestadora.'})
        if self.valor_vinculado is None or self.valor_vinculado <= 0:
            raise ValidationError({'valor_vinculado': 'O valor vinculado deve ser maior que zero.'})
        if self.quantidade_vinculada is not None and self.quantidade_vinculada < 0:
            raise ValidationError({'quantidade_vinculada': 'A quantidade vinculada não pode ser negativa.'})


class VinculoFaturamentoHistorico(models.Model):
    """Trilha append-only de todas as criações, correções e desvinculações de faturamento."""

    class Acao(models.TextChoices):
        CRIACAO = 'CRIACAO', 'Criação de vínculo'
        ALTERACAO = 'ALTERACAO', 'Alteração de vínculo'
        CORRECAO = 'CORRECAO', 'Correção de vínculos'
        DESVINCULACAO = 'DESVINCULACAO', 'Desvinculação'

    vinculo = models.ForeignKey(
        VinculoFaturamentoRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historico',
    )
    documento = models.ForeignKey(
        DocumentoFiscalTerceiro,
        on_delete=models.PROTECT,
        related_name='historico_vinculos',
    )
    pedido = models.ForeignKey(
        PedidoRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historico_vinculos',
    )
    acao = models.CharField(max_length=20, choices=Acao.choices, db_index=True)
    estado_anterior_json = models.JSONField(default=dict, blank=True)
    estado_posterior_json = models.JSONField(default=dict, blank=True)
    motivo = models.TextField(blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historico_vinculos_representacao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Histórico de vínculo de faturamento'
        verbose_name_plural = 'Histórico de vínculos de faturamento'

    def __str__(self) -> str:
        return f'NF {self.documento.numero} [{self.acao}]'
