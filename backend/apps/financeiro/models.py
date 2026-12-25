"""Modelos financeiros operacionais — ERP 4.0.14."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar
from apps.financeiro.constants import FormaPagamentoCodigo, TipoMovimentoFinanceiro
from apps.financeiro.status import calcular_status_titulo


class ContaFinanceira(models.Model):
    class Tipo(models.TextChoices):
        CAIXA = 'CAIXA', 'Caixa'
        BANCO = 'BANCO', 'Banco'
        CARTEIRA = 'CARTEIRA', 'Carteira'
        OUTRO = 'OUTRO', 'Outro'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='contas_financeiras',
        default=empresa_padrao_pk,
    )
    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=16, choices=Tipo.choices, default=Tipo.CAIXA)
    banco = models.CharField(max_length=120, blank=True)
    agencia = models.CharField(max_length=32, blank=True)
    conta = models.CharField(max_length=32, blank=True)
    saldo_inicial = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Saldo inicial opcional da conta na data de referência.',
    )
    data_saldo_inicial = models.DateField(
        null=True,
        blank=True,
        help_text='Data de referência a partir da qual as movimentações compõem o saldo.',
    )
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Conta financeira'
        verbose_name_plural = 'Contas financeiras'

    def __str__(self) -> str:
        return self.nome

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class CategoriaFinanceira(models.Model):
    class Tipo(models.TextChoices):
        RECEITA = 'RECEITA', 'Receita'
        DESPESA = 'DESPESA', 'Despesa'
        AMBOS = 'AMBOS', 'Ambos'

    class GrupoDRE(models.TextChoices):
        RECEITA_BRUTA = 'RECEITA_BRUTA', 'Receita bruta'
        DEDUCOES_RECEITA = 'DEDUCOES_RECEITA', 'Deduções e tributos sobre vendas'
        CUSTO_PRODUTOS_SERVICOS = 'CUSTO_PRODUTOS_SERVICOS', 'Custos de mercadorias e serviços (CMV/CSP)'
        DESPESA_COMERCIAL = 'DESPESA_COMERCIAL', 'Despesas comerciais'
        DESPESA_ADMINISTRATIVA = 'DESPESA_ADMINISTRATIVA', 'Despesas administrativas'
        DESPESA_OPERACIONAL_LOGISTICA = 'DESPESA_OPERACIONAL_LOGISTICA', 'Despesas operacionais e logísticas'
        RECEITA_FINANCEIRA = 'RECEITA_FINANCEIRA', 'Receitas financeiras'
        DESPESA_FINANCEIRA = 'DESPESA_FINANCEIRA', 'Despesas financeiras'
        OUTRAS_RECEITAS = 'OUTRAS_RECEITAS', 'Outras receitas operacionais'
        OUTRAS_DESPESAS = 'OUTRAS_DESPESAS', 'Outras despesas operacionais'
        NAO_OPERACIONAL = 'NAO_OPERACIONAL', 'Não operacional / movimentação patrimonial'

    # Multiempresa (config): null = categoria compartilhada entre empresas;
    # preenchida = só daquela empresa.
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='categorias_financeiras',
    )
    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=12, choices=Tipo.choices, default=Tipo.AMBOS)
    grupo_dre = models.CharField(
        max_length=40,
        choices=GrupoDRE.choices,
        null=True,
        blank=True,
        db_index=True,
        help_text='Classificação gerencial opcional para DRE e Gestão de Resultado.',
    )
    categoria_pai = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='filhas',
    )
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['nome']
        verbose_name_plural = 'Categorias financeiras'

    def __str__(self) -> str:
        return self.nome


class CentroCusto(models.Model):
    # Multiempresa (config): null = centro compartilhado entre empresas;
    # preenchido = só daquela empresa.
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='centros_custo',
    )
    nome = models.CharField(max_length=120)
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['nome']
        verbose_name_plural = 'Centros de custo'

    def __str__(self) -> str:
        return self.nome


class TituloFinanceiro(models.Model):
    class Tipo(models.TextChoices):
        RECEBER = 'RECEBER', 'Conta a receber'
        PAGAR = 'PAGAR', 'Conta a pagar'

    class OrigemTipo(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual'
        PEDIDO_VENDA = 'PEDIDO_VENDA', 'Pedido de Venda'
        FATURAMENTO = 'FATURAMENTO', 'Faturamento'
        NFE_SAIDA = 'NFE_SAIDA', 'NF-e Saída'
        PEDIDO_COMPRA = 'PEDIDO_COMPRA', 'Pedido de Compra'
        NFE_ENTRADA = 'NFE_ENTRADA', 'NF-e Entrada'
        CTE = 'CTE', 'CT-e'
        SERVICO = 'SERVICO', 'Serviço'
        AJUSTE = 'AJUSTE', 'Ajuste manual'
        IMPORTACAO = 'IMPORTACAO', 'Importação futura'
        APURACAO_FISCAL = 'APURACAO_FISCAL', 'Apuração fiscal (futuro)'
        GUIA_DIFAL_FCP = 'GUIA_DIFAL_FCP', 'Guia DIFAL/FCP (NF-e saída)'
        REP_COMISSAO = 'REP_COMISSAO', 'Representação comercial (comissão)'
        COMISSAO_VENDEDOR = 'COMISSAO_VENDEDOR', 'Comissão de vendedor'
        FOLHA_PAGAMENTO = 'FOLHA_PAGAMENTO', 'Folha de pagamento (líquido)'
        ENCARGO_RH = 'ENCARGO_RH', 'Encargo de RH (guia)'

    class TipoLancamentoPagar(models.TextChoices):
        FORNECEDOR = 'FORNECEDOR', 'Fornecedor'
        DESPESA_OPERACIONAL = 'DESPESA_OPERACIONAL', 'Despesa operacional'
        SERVICO = 'SERVICO', 'Serviço'
        TRIBUTO_IMPOSTO = 'TRIBUTO_IMPOSTO', 'Tributo / Imposto'
        OUTROS = 'OUTROS', 'Outros'

    class TipoTributo(models.TextChoices):
        ICMS = 'ICMS', 'ICMS'
        PIS = 'PIS', 'PIS'
        COFINS = 'COFINS', 'COFINS'
        IPI = 'IPI', 'IPI'
        ISS = 'ISS', 'ISS'
        IBS = 'IBS', 'IBS'
        CBS = 'CBS', 'CBS'
        IR = 'IR', 'IR'
        CSLL = 'CSLL', 'CSLL'
        INSS = 'INSS', 'INSS'
        FGTS = 'FGTS', 'FGTS'
        OUTROS = 'OUTROS', 'Outros'

    class Status(models.TextChoices):
        EM_ABERTO = 'EM_ABERTO', 'Em aberto'
        VENCIDO = 'VENCIDO', 'Vencido'
        PARCIALMENTE_RECEBIDO = 'PARCIALMENTE_RECEBIDO', 'Parcialmente recebido'
        RECEBIDO = 'RECEBIDO', 'Recebido'
        PARCIALMENTE_PAGO = 'PARCIALMENTE_PAGO', 'Parcialmente pago'
        PAGO = 'PAGO', 'Pago'
        CANCELADO = 'CANCELADO', 'Cancelado'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='titulos_financeiros',
        default=empresa_padrao_pk,
    )
    tipo = models.CharField(max_length=12, choices=Tipo.choices, db_index=True)
    numero = models.CharField(max_length=40, db_index=True)
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='titulos_financeiros',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='titulos_financeiros',
    )
    tipo_lancamento = models.CharField(
        max_length=24,
        choices=TipoLancamentoPagar.choices,
        blank=True,
        db_index=True,
    )
    descricao = models.CharField(max_length=255, blank=True)
    competencia = models.DateField(null=True, blank=True, help_text='Competência (ex.: primeiro dia do mês)')
    tipo_tributo = models.CharField(
        max_length=16,
        choices=TipoTributo.choices,
        blank=True,
        db_index=True,
    )
    periodo_apuracao = models.CharField(max_length=80, blank=True)
    numero_guia = models.CharField(max_length=80, blank=True)
    codigo_receita = models.CharField(max_length=40, blank=True)
    documento_origem = models.CharField(max_length=80, blank=True)
    origem_tipo = models.CharField(
        max_length=20,
        choices=OrigemTipo.choices,
        default=OrigemTipo.MANUAL,
        db_index=True,
    )
    origem_id = models.PositiveIntegerField(null=True, blank=True)
    origem_descricao = models.CharField(max_length=255, blank=True)
    origem_numero = models.CharField(max_length=80, blank=True)
    origem_data = models.DateField(null=True, blank=True)
    data_emissao = models.DateField()
    data_vencimento = models.DateField(db_index=True)
    valor_original = models.DecimalField(max_digits=14, decimal_places=2)
    valor_aberto = models.DecimalField(max_digits=14, decimal_places=2)
    valor_baixado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.EM_ABERTO, db_index=True)
    forma_pagamento_prevista_codigo = models.CharField(
        max_length=32,
        choices=FormaPagamentoCodigo.CHOICES,
        blank=True,
    )
    conta_financeira_prevista = models.ForeignKey(
        ContaFinanceira,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='titulos_previstos',
    )
    categoria = models.ForeignKey(
        CategoriaFinanceira,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='titulos',
    )
    centro_custo = models.ForeignKey(
        CentroCusto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='titulos',
    )
    observacoes = models.TextField(blank=True)
    # Boleto/Pix do título (registro manual/retorno; sem integração bancária real)
    boleto_nosso_numero = models.CharField(max_length=40, blank=True)
    boleto_linha_digitavel = models.CharField(max_length=60, blank=True)
    boleto_codigo_barras = models.CharField(max_length=60, blank=True)
    boleto_status = models.CharField(max_length=20, blank=True, db_index=True)
    pix_txid = models.CharField(max_length=40, blank=True)
    pix_copia_cola = models.TextField(blank=True)
    cancelado = models.BooleanField(default=False)
    motivo_cancelamento = models.TextField(blank=True)
    cancelado_em = models.DateTimeField(null=True, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='titulos_financeiros_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_vencimento', '-pk']
        indexes = [
            models.Index(fields=['tipo', 'status']),
            models.Index(fields=['tipo', 'data_vencimento']),
        ]

    def __str__(self) -> str:
        return f'{self.numero} ({self.get_tipo_display()})'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    def recalcular_saldos_e_status(self, *, save: bool = True) -> None:
        from apps.financeiro.services.titulo import somar_baixas_titulo

        baixado = somar_baixas_titulo(self)
        self.valor_baixado = baixado
        self.valor_aberto = max(Decimal('0'), self.valor_original - baixado)
        self.status = calcular_status_titulo(
            tipo=self.tipo,
            valor_original=self.valor_original,
            valor_aberto=self.valor_aberto,
            valor_baixado=self.valor_baixado,
            data_vencimento=self.data_vencimento,
            cancelado=self.cancelado,
        )
        if save:
            self.save(
                update_fields=[
                    'valor_baixado',
                    'valor_aberto',
                    'status',
                    'atualizado_em',
                ],
            )

    @property
    def pode_editar_livremente(self) -> bool:
        if self.cancelado:
            return False
        return self.valor_baixado <= Decimal('0.01')

    @property
    def pode_baixar(self) -> bool:
        return not self.cancelado and self.valor_aberto > Decimal('0.01')


class RateioFinanceiro(models.Model):
    """Divisão gerencial de um título entre categorias/centros de custo.

    ``percentual`` e ``valor`` são mantidos consistentes pelo serviço de rateio.
    Categoria ou centro nulos herdam a classificação principal do título nos
    relatórios; ao menos uma das duas dimensões deve ser informada por linha.
    """

    titulo = models.ForeignKey(
        TituloFinanceiro,
        on_delete=models.CASCADE,
        related_name='rateios',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='rateios_financeiros',
        default=empresa_padrao_pk,
    )

    categoria = models.ForeignKey(
        CategoriaFinanceira,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rateios',
    )
    centro_custo = models.ForeignKey(
        CentroCusto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rateios',
    )
    percentual = models.DecimalField(max_digits=7, decimal_places=4)
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    ordem = models.PositiveIntegerField(default=1)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['ordem', 'id']
        verbose_name = 'Rateio financeiro'
        verbose_name_plural = 'Rateios financeiros'
        constraints = [
            models.CheckConstraint(
                condition=Q(percentual__gt=0, percentual__lte=100),
                name='rateio_percentual_entre_0_100',
            ),
            models.CheckConstraint(
                condition=Q(valor__gt=0),
                name='rateio_valor_positivo',
            ),
            models.CheckConstraint(
                condition=Q(categoria__isnull=False) | Q(centro_custo__isnull=False),
                name='rateio_com_classificacao',
            ),
        ]

    def __str__(self) -> str:
        return f'Rateio {self.percentual}% de {self.titulo.numero}'

    def save(self, *args, **kwargs):
        if self._state.adding and self.titulo_id:
            self.empresa_id = TituloFinanceiro.objects.filter(pk=self.titulo_id).values_list('empresa_id', flat=True).first()
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

class ParcelaFinanceira(models.Model):
    titulo = models.ForeignKey(
        TituloFinanceiro,
        on_delete=models.CASCADE,
        related_name='parcelas',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='parcelas_financeiras',
        default=empresa_padrao_pk,
    )

    numero_parcela = models.PositiveSmallIntegerField()
    data_vencimento = models.DateField()
    valor_original = models.DecimalField(max_digits=14, decimal_places=2)
    valor_aberto = models.DecimalField(max_digits=14, decimal_places=2)
    valor_baixado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    status = models.CharField(max_length=32, default=TituloFinanceiro.Status.EM_ABERTO)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['numero_parcela']
        unique_together = [('titulo', 'numero_parcela')]

    def __str__(self) -> str:
        return f'{self.titulo.numero}-{self.numero_parcela:03d}'

    def save(self, *args, **kwargs):
        if self._state.adding and self.titulo_id:
            self.empresa_id = TituloFinanceiro.objects.filter(pk=self.titulo_id).values_list('empresa_id', flat=True).first()
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    def recalcular_saldos_e_status(self, *, save: bool = True) -> None:
        from apps.financeiro.services.parcela import somar_baixas_parcela

        baixado = somar_baixas_parcela(self)
        self.valor_baixado = baixado
        self.valor_aberto = max(Decimal('0'), self.valor_original - baixado)
        titulo = self.titulo
        self.status = calcular_status_titulo(
            tipo=titulo.tipo,
            valor_original=self.valor_original,
            valor_aberto=self.valor_aberto,
            valor_baixado=self.valor_baixado,
            data_vencimento=self.data_vencimento,
            cancelado=titulo.cancelado,
        )
        if save:
            self.save(update_fields=['valor_baixado', 'valor_aberto', 'status'])


class CreditoFinanceiro(models.Model):
    class Tipo(models.TextChoices):
        CLIENTE = 'CLIENTE', 'Cliente'
        FORNECEDOR = 'FORNECEDOR', 'Fornecedor'

    class Status(models.TextChoices):
        DISPONIVEL = 'DISPONIVEL', 'Disponível'
        PARCIALMENTE_UTILIZADO = 'PARCIALMENTE_UTILIZADO', 'Parcialmente utilizado'
        UTILIZADO = 'UTILIZADO', 'Utilizado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    class OrigemTipo(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual'
        DEVOLUCAO = 'DEVOLUCAO', 'Devolução'
        AJUSTE = 'AJUSTE', 'Ajuste'
        PAGAMENTO_A_MAIOR = 'PAGAMENTO_A_MAIOR', 'Pagamento a maior'
        OUTROS = 'OUTROS', 'Outros'
        NFE_DEVOLUCAO_FUTURO = 'NFE_DEVOLUCAO_FUTURO', 'NF-e de devolução (futuro)'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='creditos_financeiros',
        default=empresa_padrao_pk,
    )
    tipo = models.CharField(max_length=12, choices=Tipo.choices, db_index=True)
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='creditos_financeiros',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='creditos_financeiros',
    )
    valor_original = models.DecimalField(max_digits=14, decimal_places=2)
    valor_utilizado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    saldo = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.DISPONIVEL,
        db_index=True,
    )
    origem_tipo = models.CharField(
        max_length=24,
        choices=OrigemTipo.choices,
        default=OrigemTipo.MANUAL,
    )
    origem_descricao = models.CharField(max_length=255, blank=True)
    origem_numero = models.CharField(max_length=80, blank=True)
    data_credito = models.DateField()
    motivo = models.CharField(max_length=255)
    observacoes = models.TextField(blank=True)
    cancelado = models.BooleanField(default=False)
    motivo_cancelamento = models.TextField(blank=True)
    cancelado_em = models.DateTimeField(null=True, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='creditos_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_credito', '-pk']
        indexes = [
            models.Index(fields=['tipo', 'status']),
            models.Index(fields=['cliente']),
            models.Index(fields=['fornecedor']),
        ]

    def __str__(self) -> str:
        return f'Crédito {self.pk} — R$ {self.saldo}'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    def recalcular_saldo_e_status(self, *, save: bool = True) -> None:
        from apps.financeiro.services.credito import somar_uso_credito

        if self.cancelado:
            self.status = self.Status.CANCELADO
        else:
            usado = somar_uso_credito(self)
            self.valor_utilizado = usado
            self.saldo = max(Decimal('0'), self.valor_original - usado)
            if self.saldo <= Decimal('0.01'):
                self.status = self.Status.UTILIZADO
            elif usado > Decimal('0.01'):
                self.status = self.Status.PARCIALMENTE_UTILIZADO
            else:
                self.status = self.Status.DISPONIVEL
        if save:
            self.save(update_fields=['valor_utilizado', 'saldo', 'status', 'atualizado_em'])

    @property
    def pode_aplicar(self) -> bool:
        return not self.cancelado and self.saldo > Decimal('0.01')


class BaixaFinanceira(models.Model):
    titulo = models.ForeignKey(
        TituloFinanceiro,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='baixas',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='baixas_financeiras',
        default=empresa_padrao_pk,
    )

    parcela = models.ForeignKey(
        ParcelaFinanceira,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='baixas',
    )
    credito = models.ForeignKey(
        CreditoFinanceiro,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='movimentos',
    )
    tipo_movimento = models.CharField(
        max_length=24,
        choices=TipoMovimentoFinanceiro.CHOICES,
        default=TipoMovimentoFinanceiro.AJUSTE_MANUAL,
        db_index=True,
    )
    forma_pagamento_codigo = models.CharField(
        max_length=40,
        choices=FormaPagamentoCodigo.CHOICES,
        default=FormaPagamentoCodigo.OUTROS,
        db_index=True,
    )
    data_baixa = models.DateField()
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    conta_financeira = models.ForeignKey(
        ContaFinanceira,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='baixas',
    )
    juros = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    multa = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    desconto = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    tarifa = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    observacoes = models.TextField(blank=True)
    estornada = models.BooleanField(default=False)
    motivo_estorno = models.TextField(blank=True)
    estornada_em = models.DateTimeField(null=True, blank=True)
    estornada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='baixas_estornadas',
    )
    registrada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='baixas_registradas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data_baixa', '-pk']

    def __str__(self) -> str:
        return f'Movimento {self.valor} em {self.data_baixa}'

    def save(self, *args, **kwargs):
        if self._state.adding:
            derivada = None
            if self.titulo_id:
                derivada = TituloFinanceiro.objects.filter(pk=self.titulo_id).values_list('empresa_id', flat=True).first()
            if not derivada and self.conta_financeira_id:
                derivada = ContaFinanceira.objects.filter(pk=self.conta_financeira_id).values_list('empresa_id', flat=True).first()
            if not derivada and self.credito_id:
                derivada = CreditoFinanceiro.objects.filter(pk=self.credito_id).values_list('empresa_id', flat=True).first()
            if derivada:
                self.empresa_id = derivada
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class FinanceiroEvento(models.Model):
    class Acao(models.TextChoices):
        CRIACAO = 'CRIACAO', 'Criação'
        EDICAO = 'EDICAO', 'Edição'
        BAIXA = 'BAIXA', 'Baixa'
        BAIXA_PARCIAL = 'BAIXA_PARCIAL', 'Baixa parcial'
        ESTORNO = 'ESTORNO', 'Estorno de baixa'
        CANCELAMENTO = 'CANCELAMENTO', 'Cancelamento'
        VENCIMENTO = 'VENCIMENTO', 'Alteração de vencimento'
        VALOR = 'VALOR', 'Alteração de valor'
        ABATIMENTO_DEVOLUCAO = 'ABATIMENTO_DEVOLUCAO', 'Abatimento por devolução'
        USO_CREDITO = 'USO_CREDITO', 'Uso de crédito'

    titulo = models.ForeignKey(
        TituloFinanceiro,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    acao = models.CharField(max_length=24, choices=Acao.choices)
    descricao = models.CharField(max_length=512)
    dados_anteriores = models.JSONField(default=dict, blank=True)
    dados_novos = models.JSONField(default=dict, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em']


class ExtratoBancario(models.Model):
    """Lote de extrato bancário importado para conciliação manual (Etapa 5)."""

    class Formato(models.TextChoices):
        OFX = 'OFX', 'OFX'
        CSV = 'CSV', 'CSV'

    class Status(models.TextChoices):
        EM_ANDAMENTO = 'EM_ANDAMENTO', 'Em andamento'
        CONCILIADO = 'CONCILIADO', 'Conciliado'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='extratos_bancarios',
        default=empresa_padrao_pk,
    )
    conta_financeira = models.ForeignKey(
        ContaFinanceira,
        on_delete=models.PROTECT,
        related_name='extratos_bancarios',
    )
    arquivo_nome = models.CharField(max_length=255)
    formato = models.CharField(max_length=8, choices=Formato.choices)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.EM_ANDAMENTO,
        db_index=True,
    )
    observacoes = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extratos_bancarios_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-pk']
        verbose_name = 'Extrato bancário'
        verbose_name_plural = 'Extratos bancários'

    def __str__(self) -> str:
        return f'{self.arquivo_nome} — {self.conta_financeira}'

    def save(self, *args, **kwargs):
        if self._state.adding and self.conta_financeira_id:
            self.empresa_id = ContaFinanceira.objects.filter(pk=self.conta_financeira_id).values_list('empresa_id', flat=True).first()
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class LancamentoExtrato(models.Model):
    """Linha de extrato bancário importado. Valor com sinal: + entrada, - saída."""

    class Tipo(models.TextChoices):
        CREDITO = 'CREDITO', 'Crédito'
        DEBITO = 'DEBITO', 'Débito'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        CONCILIADO = 'CONCILIADO', 'Conciliado'
        IGNORADO = 'IGNORADO', 'Ignorado'
        PONTE = 'PONTE', 'Ponte'

    extrato = models.ForeignKey(
        ExtratoBancario,
        on_delete=models.CASCADE,
        related_name='lancamentos',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='lancamentos_extrato',
        default=empresa_padrao_pk,
    )

    data = models.DateField(db_index=True)
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    descricao = models.CharField(max_length=255, blank=True)
    documento = models.CharField(max_length=80, blank=True)
    fitid = models.CharField(max_length=80, blank=True, db_index=True)
    tipo = models.CharField(max_length=8, choices=Tipo.choices, db_index=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDENTE,
        db_index=True,
    )
    motivo_resolucao = models.TextField(blank=True)
    resolvido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lancamentos_extrato_resolvidos',
    )
    resolvido_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['data', 'pk']
        verbose_name = 'Lançamento de extrato'
        verbose_name_plural = 'Lançamentos de extrato'
        indexes = [
            models.Index(fields=['extrato', 'status']),
            models.Index(fields=['extrato', 'data']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['extrato', 'fitid'],
                condition=~Q(fitid=''),
                name='conciliacao_extrato_fitid_uniq',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.data} {self.valor} — {(self.descricao or "")[:40]}'

    def save(self, *args, **kwargs):
        if self._state.adding and self.extrato_id:
            self.empresa_id = ExtratoBancario.objects.filter(pk=self.extrato_id).values_list('empresa_id', flat=True).first()
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class ConciliacaoVinculo(models.Model):
    """Resolução de um lançamento de extrato: vínculo com baixa ou ponte manual.

    Uma baixa só pode estar vinculada a um único lançamento de extrato
    (OneToOne) — a conciliação nunca duplica baixas. Ponte não cria baixa:
    apenas registra a explicação do valor em trânsito / ajuste.
    """

    class Tipo(models.TextChoices):
        BAIXA = 'BAIXA', 'Vínculo com baixa'
        PONTE_TRANSITO = 'PONTE_TRANSITO', 'Ponte — valor em trânsito'
        PONTE_AJUSTE = 'PONTE_AJUSTE', 'Ponte — ajuste'

    lancamento = models.OneToOneField(
        LancamentoExtrato,
        on_delete=models.CASCADE,
        related_name='vinculo',
    )
    baixa = models.OneToOneField(
        BaixaFinanceira,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='vinculo_conciliacao',
    )
    tipo = models.CharField(max_length=16, choices=Tipo.choices)
    categoria = models.ForeignKey(
        CategoriaFinanceira,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vinculos_conciliacao',
    )
    centro_custo = models.ForeignKey(
        CentroCusto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vinculos_conciliacao',
    )
    observacoes = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vinculos_conciliacao_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-pk']
        verbose_name = 'Vínculo de conciliação'
        verbose_name_plural = 'Vínculos de conciliação'

    def __str__(self) -> str:
        return f'{self.get_tipo_display()} — lançamento {self.lancamento_id}'


class CreditoFinanceiroEvento(models.Model):
    class Acao(models.TextChoices):
        CRIACAO = 'CRIACAO', 'Criação'
        EDICAO = 'EDICAO', 'Edição'
        APLICACAO = 'APLICACAO', 'Crédito aplicado'
        CANCELAMENTO = 'CANCELAMENTO', 'Cancelamento'
        REEMBOLSO = 'REEMBOLSO', 'Reembolso'
        ESTORNO_APLICACAO = 'ESTORNO_APLICACAO', 'Estorno de aplicação'

    credito = models.ForeignKey(
        CreditoFinanceiro,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    acao = models.CharField(max_length=24, choices=Acao.choices)
    descricao = models.CharField(max_length=512)
    valor = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    titulo_numero = models.CharField(max_length=40, blank=True)
    baixa_id = models.PositiveIntegerField(null=True, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em']


class ConfiguracaoFinanceira(models.Model):
    """Parâmetros de cobrança por empresa (régua, juros, multa, protesto)."""

    empresa = models.OneToOneField(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='configuracao_financeira', default=empresa_padrao_pk,
    )
    multa_percentual = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('2.00'))
    juros_mes_percentual = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('1.00'))
    dias_lembrete_antes = models.PositiveSmallIntegerField(default=3)
    dias_cobranca = models.JSONField(default=list, blank=True,
                                     help_text='Dias após o vencimento para cada toque da régua. Ex.: [1, 5, 15, 30].')
    dias_protesto = models.PositiveSmallIntegerField(default=30)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuração financeira'
        verbose_name_plural = 'Configurações financeiras'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        if not self.dias_cobranca:
            self.dias_cobranca = [1, 5, 15, 30]
        super().save(*args, **kwargs)


class AcaoCobranca(models.Model):
    """Registro da régua de cobrança de um título a receber vencido."""

    class Tipo(models.TextChoices):
        LEMBRETE = 'LEMBRETE', 'Lembrete'
        COBRANCA = 'COBRANCA', 'Cobrança'
        NEGOCIACAO = 'NEGOCIACAO', 'Negociação'
        PROTESTO = 'PROTESTO', 'Protesto em cartório'
        JURIDICO = 'JURIDICO', 'Jurídico'
        OUTRO = 'OUTRO', 'Outro'

    class Canal(models.TextChoices):
        EMAIL = 'EMAIL', 'E-mail'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        TELEFONE = 'TELEFONE', 'Telefone'
        PRESENCIAL = 'PRESENCIAL', 'Presencial'
        CARTORIO = 'CARTORIO', 'Cartório'
        OUTRO = 'OUTRO', 'Outro'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='acoes_cobranca', default=empresa_padrao_pk,
    )
    titulo = models.ForeignKey(TituloFinanceiro, on_delete=models.CASCADE, related_name='acoes_cobranca')
    tipo = models.CharField(max_length=16, choices=Tipo.choices, default=Tipo.COBRANCA)
    canal = models.CharField(max_length=16, choices=Canal.choices, default=Canal.EMAIL)
    data = models.DateField()
    proxima_acao_em = models.DateField(null=True, blank=True)
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='acoes_cobranca',
    )
    observacao = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data', '-id']
        verbose_name = 'Ação de cobrança'
        verbose_name_plural = 'Ações de cobrança'

    def save(self, *args, **kwargs):
        if self.titulo_id:
            self.empresa_id = self.titulo.empresa_id
        elif not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class PoliticaAprovacaoPagamento(models.Model):
    """Alçada: pagamento acima do valor mínimo exige aprovação prévia."""

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='politicas_aprovacao_pagamento', default=empresa_padrao_pk,
    )
    valor_minimo = models.DecimalField(max_digits=14, decimal_places=2)
    ativa = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['valor_minimo']
        verbose_name = 'Política de aprovação de pagamento'
        verbose_name_plural = 'Políticas de aprovação de pagamento'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class AprovacaoPagamento(models.Model):
    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        APROVADA = 'APROVADA', 'Aprovada'
        REJEITADA = 'REJEITADA', 'Rejeitada'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='aprovacoes_pagamento', default=empresa_padrao_pk,
    )
    titulo = models.ForeignKey(TituloFinanceiro, on_delete=models.CASCADE, related_name='aprovacoes_pagamento')
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDENTE, db_index=True)
    solicitado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='aprovacoes_pagamento_solicitadas',
    )
    decidido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='aprovacoes_pagamento_decididas',
    )
    decidido_em = models.DateTimeField(null=True, blank=True)
    motivo = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em']
        verbose_name = 'Aprovação de pagamento'
        verbose_name_plural = 'Aprovações de pagamento'

    def save(self, *args, **kwargs):
        if self.titulo_id:
            self.empresa_id = self.titulo.empresa_id
        elif not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class ContratoFinanceiro(models.Model):
    """Aplicação, empréstimo ou financiamento (controle, sem integração bancária)."""

    class Tipo(models.TextChoices):
        APLICACAO = 'APLICACAO', 'Aplicação'
        EMPRESTIMO = 'EMPRESTIMO', 'Empréstimo'
        FINANCIAMENTO = 'FINANCIAMENTO', 'Financiamento'

    class Status(models.TextChoices):
        ATIVO = 'ATIVO', 'Ativo'
        ENCERRADO = 'ENCERRADO', 'Encerrado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='contratos_financeiros', default=empresa_padrao_pk,
    )
    tipo = models.CharField(max_length=16, choices=Tipo.choices)
    instituicao = models.CharField(max_length=120)
    descricao = models.CharField(max_length=255, blank=True)
    conta_financeira = models.ForeignKey(
        ContaFinanceira, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='contratos_financeiros',
    )
    valor_principal = models.DecimalField(max_digits=14, decimal_places=2)
    saldo_atual = models.DecimalField(max_digits=14, decimal_places=2)
    taxa_juros_mes_percentual = models.DecimalField(max_digits=8, decimal_places=4, default=Decimal('0'))
    data_inicio = models.DateField()
    data_vencimento = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ATIVO, db_index=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['tipo', 'instituicao']
        verbose_name = 'Contrato financeiro'
        verbose_name_plural = 'Contratos financeiros'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


# Gestão orçamentária: orçado x realizado (benchmark leva 2).
from apps.financeiro.models_orcamento import Orcamento  # noqa: E402,F401
