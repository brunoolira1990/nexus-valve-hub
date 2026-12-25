"""Funções benchmark (leva 2) no Comercial.

- Tabela de preço / política comercial: vigência por empresa, itens por
  produto OU família, desconto máximo; consulta de preço para proposta
  em ``benchmark_services.consultar_preco``.
- Venda triangular (venda à ordem): registro do fluxo
  fornecedor -> cliente com as NF de remessa/venda REFERENCIADAS
  (número/chave digitados); NÃO emite NF-e.
- Alçada de compras: faixas de valor por aprovador; pedido de compra
  dentro de uma faixa exige aprovação do aprovador da faixa, com
  histórico. Distinta da alçada de PAGAMENTO do financeiro
  (``PoliticaAprovacaoPagamento``), que continua valendo para títulos.

Multiempresa: todo modelo carrega ``empresa`` direta (escopo via
``EmpresaEscopoMixin`` nas views, RBAC por módulo).
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar

DINHEIRO = dict(max_digits=14, decimal_places=2, default=Decimal('0'))
PERCENTUAL = dict(max_digits=7, decimal_places=4, default=Decimal('0'))


class _EmpresaMixin(models.Model):
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='%(class)s_registros', default=empresa_padrao_pk,
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Tabela de preço / política comercial
# ---------------------------------------------------------------------------

class TabelaPreco(_EmpresaMixin):
    """Tabela de preço com vigência; política comercial da empresa."""

    nome = models.CharField(max_length=120)
    vigencia_inicio = models.DateField()
    vigencia_fim = models.DateField(
        null=True, blank=True, help_text='Nulo = vigência aberta.',
    )
    ativa = models.BooleanField(default=True)
    desconto_maximo_percentual = models.DecimalField(
        **PERCENTUAL,
        help_text='Teto de desconto da tabela; item pode restringir mais.',
    )
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['-vigencia_inicio', 'nome']
        verbose_name = 'tabela de preço'
        verbose_name_plural = 'tabelas de preço'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'nome', 'vigencia_inicio'],
                name='uniq_tabela_preco_empresa_nome_vigencia',
            ),
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True)
                | Q(vigencia_fim__gte=models.F('vigencia_inicio')),
                name='ck_tabela_preco_vigencia',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.nome} (desde {self.vigencia_inicio:%d/%m/%Y})'

    def vigente_em(self, data) -> bool:
        return (
            self.ativa
            and self.vigencia_inicio <= data
            and (self.vigencia_fim is None or data <= self.vigencia_fim)
        )


class ItemTabelaPreco(models.Model):
    """Preço de um produto OU de uma família inteira (exatamente um)."""

    tabela = models.ForeignKey(
        TabelaPreco, on_delete=models.CASCADE, related_name='itens',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT, null=True, blank=True,
        related_name='itens_tabela_preco',
    )
    familia = models.ForeignKey(
        'produtos.FamiliaProduto', on_delete=models.PROTECT,
        null=True, blank=True, related_name='itens_tabela_preco',
    )
    preco = models.DecimalField(max_digits=14, decimal_places=4)
    quantidade_minima = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
        help_text='Faixa de quantidade: vale a maior mínima <= quantidade.',
    )
    desconto_maximo_percentual = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True,
        help_text='Nulo = herda o teto da tabela.',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['tabela_id', 'produto_id', 'familia_id', 'quantidade_minima']
        verbose_name = 'item de tabela de preço'
        verbose_name_plural = 'itens de tabela de preço'
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(produto__isnull=False, familia__isnull=True)
                    | Q(produto__isnull=True, familia__isnull=False)
                ),
                name='ck_item_tabela_preco_produto_xor_familia',
            ),
            models.UniqueConstraint(
                fields=['tabela', 'produto', 'quantidade_minima'],
                condition=Q(produto__isnull=False),
                name='uniq_item_tabela_preco_produto_qtd',
            ),
            models.UniqueConstraint(
                fields=['tabela', 'familia', 'quantidade_minima'],
                condition=Q(familia__isnull=False),
                name='uniq_item_tabela_preco_familia_qtd',
            ),
        ]

    def __str__(self) -> str:
        alvo = self.produto or self.familia
        return f'{self.tabela.nome}: {alvo} = {self.preco}'

    @property
    def desconto_maximo_efetivo(self) -> Decimal:
        if self.desconto_maximo_percentual is not None:
            return self.desconto_maximo_percentual
        return self.tabela.desconto_maximo_percentual


# ---------------------------------------------------------------------------
# Venda triangular (venda à ordem) — registro, sem emitir NF
# ---------------------------------------------------------------------------

class VendaTriangular(_EmpresaMixin):
    """Fornecedor entrega direto ao cliente; a empresa fatura a venda.

    Fluxo fiscal típico: NF de venda à ordem (empresa -> cliente) e NF
    de remessa por conta e ordem (fornecedor -> cliente), referenciando
    uma à outra. Aqui só se REGISTRA número/chave/data das duas notas;
    nenhuma NF-e é emitida por este módulo.
    """

    class Status(models.TextChoices):
        REGISTRADA = 'REGISTRADA', 'Registrada'
        NF_VENDA_REFERENCIADA = 'NF_VENDA_REFERENCIADA', 'NF de venda referenciada'
        NF_REMESSA_REFERENCIADA = 'NF_REMESSA_REFERENCIADA', 'NF de remessa referenciada'
        CONCLUIDA = 'CONCLUIDA', 'Concluída (venda + remessa)'
        CANCELADA = 'CANCELADA', 'Cancelada'

    numero = models.CharField(max_length=32, blank=True, db_index=True)
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor', on_delete=models.PROTECT,
        related_name='vendas_triangulares',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente', on_delete=models.PROTECT,
        related_name='vendas_triangulares',
    )
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='vendas_triangulares',
    )
    pedido_compra = models.ForeignKey(
        'comercial.PedidoCompra', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='vendas_triangulares',
    )
    data = models.DateField()
    status = models.CharField(
        max_length=28, choices=Status.choices,
        default=Status.REGISTRADA, db_index=True,
    )
    # NF de venda à ordem (empresa -> cliente)
    nf_venda_numero = models.CharField(max_length=20, blank=True)
    nf_venda_chave = models.CharField(max_length=44, blank=True)
    nf_venda_data = models.DateField(null=True, blank=True)
    # NF de remessa por conta e ordem (fornecedor -> cliente)
    nf_remessa_numero = models.CharField(max_length=20, blank=True)
    nf_remessa_chave = models.CharField(max_length=44, blank=True)
    nf_remessa_data = models.DateField(null=True, blank=True)
    valor_venda = models.DecimalField(**DINHEIRO)
    valor_custo = models.DecimalField(**DINHEIRO)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['-data', '-id']
        verbose_name = 'venda triangular'
        verbose_name_plural = 'vendas triangulares'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'],
                condition=~Q(numero=''),
                name='uniq_venda_triangular_empresa_numero',
            ),
        ]

    def __str__(self) -> str:
        return f'VT {self.numero or self.pk} {self.fornecedor} -> {self.cliente}'

    @property
    def margem(self) -> Decimal:
        return self.valor_venda - self.valor_custo

    def recalcular_status(self) -> str:
        if self.status == self.Status.CANCELADA:
            return self.status
        tem_venda = bool(self.nf_venda_numero or self.nf_venda_chave)
        tem_remessa = bool(self.nf_remessa_numero or self.nf_remessa_chave)
        if tem_venda and tem_remessa:
            self.status = self.Status.CONCLUIDA
        elif tem_venda:
            self.status = self.Status.NF_VENDA_REFERENCIADA
        elif tem_remessa:
            self.status = self.Status.NF_REMESSA_REFERENCIADA
        else:
            self.status = self.Status.REGISTRADA
        return self.status

    def save(self, *args, **kwargs):
        if self._state.adding and not self.numero:
            ultimo = (
                VendaTriangular.objects.filter(empresa_id=self.empresa_id)
                .order_by('-id').values_list('id', flat=True).first()
            )
            self.numero = f'VT-{(ultimo or 0) + 1:06d}'
        self.recalcular_status()
        super().save(*args, **kwargs)


class ItemVendaTriangular(models.Model):
    venda_triangular = models.ForeignKey(
        VendaTriangular, on_delete=models.CASCADE, related_name='itens',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT,
        related_name='itens_venda_triangular',
    )
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    valor_unitario_venda = models.DecimalField(**DINHEIRO)
    valor_unitario_custo = models.DecimalField(**DINHEIRO)

    class Meta:
        ordering = ['id']
        verbose_name = 'item de venda triangular'
        verbose_name_plural = 'itens de venda triangular'

    @property
    def total_venda(self) -> Decimal:
        return self.quantidade * self.valor_unitario_venda

    @property
    def total_custo(self) -> Decimal:
        return self.quantidade * self.valor_unitario_custo


# ---------------------------------------------------------------------------
# Alçada de compras
# ---------------------------------------------------------------------------

class AlcadaCompra(_EmpresaMixin):
    """Faixa de valor de pedido de compra e seu aprovador responsável.

    Pedido cujo valor cai numa faixa ativa exige aprovação do aprovador
    da faixa mais específica (maior ``valor_minimo`` <= valor). Abaixo
    da menor faixa, o pedido está liberado sem aprovação. Sem nenhuma
    faixa ativa na empresa, nada é exigido (comportamento atual).
    """

    aprovador = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='alcadas_compra',
    )
    valor_minimo = models.DecimalField(max_digits=14, decimal_places=2)
    valor_maximo = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Nulo = sem teto (faixa aberta para cima).',
    )
    ativa = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['empresa_id', 'valor_minimo']
        verbose_name = 'alçada de compras'
        verbose_name_plural = 'alçadas de compras'
        constraints = [
            models.CheckConstraint(
                condition=Q(valor_maximo__isnull=True)
                | Q(valor_maximo__gte=models.F('valor_minimo')),
                name='ck_alcada_compra_faixa',
            ),
        ]

    def __str__(self) -> str:
        teto = self.valor_maximo if self.valor_maximo is not None else '∞'
        return f'Alçada {self.valor_minimo}..{teto} -> {self.aprovador}'

    def cobre(self, valor: Decimal) -> bool:
        return self.ativa and valor >= self.valor_minimo and (
            self.valor_maximo is None or valor <= self.valor_maximo
        )


class AprovacaoPedidoCompra(_EmpresaMixin):
    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        APROVADA = 'APROVADA', 'Aprovada'
        REJEITADA = 'REJEITADA', 'Rejeitada'

    pedido_compra = models.ForeignKey(
        'comercial.PedidoCompra', on_delete=models.CASCADE,
        related_name='aprovacoes_alcada',
    )
    alcada = models.ForeignKey(
        AlcadaCompra, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='aprovacoes',
    )
    aprovador = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='aprovacoes_compra_a_decidir',
        help_text='Aprovador da faixa no momento da solicitação (snapshot).',
    )
    valor = models.DecimalField(
        max_digits=14, decimal_places=2,
        help_text='Valor total do pedido no momento da solicitação.',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices,
        default=Status.PENDENTE, db_index=True,
    )
    solicitado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='aprovacoes_compra_solicitadas',
    )
    decidido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='aprovacoes_compra_decididas',
    )
    decidido_em = models.DateTimeField(null=True, blank=True)
    motivo = models.TextField(blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'aprovação de pedido de compra'
        verbose_name_plural = 'aprovações de pedido de compra'

    def save(self, *args, **kwargs):
        if self.pedido_compra_id:
            self.empresa_id = self.pedido_compra.empresa_id
        super().save(*args, **kwargs)


class HistoricoAprovacaoCompra(models.Model):
    class Acao(models.TextChoices):
        SOLICITADA = 'SOLICITADA', 'Solicitada'
        APROVADA = 'APROVADA', 'Aprovada'
        REJEITADA = 'REJEITADA', 'Rejeitada'

    aprovacao = models.ForeignKey(
        AprovacaoPedidoCompra, on_delete=models.CASCADE,
        related_name='historico',
    )
    acao = models.CharField(max_length=12, choices=Acao.choices)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='historico_aprovacoes_compra',
    )
    observacao = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['criado_em', 'id']
        verbose_name = 'histórico de aprovação de compra'
        verbose_name_plural = 'históricos de aprovação de compra'
