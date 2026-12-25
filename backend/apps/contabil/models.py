from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar


class PlanoConta(models.Model):
    class Natureza(models.TextChoices):
        DEVEDORA = 'D', 'Devedora'
        CREDORA = 'C', 'Credora'

    # Multiempresa (config): null = conta compartilhada entre empresas;
    # preenchida = só daquela empresa.
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='planos_conta',
    )
    codigo = models.CharField(max_length=32)
    nome = models.CharField(max_length=255)
    tipo = models.CharField(max_length=64, blank=True)
    pai = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='filhos',
    )
    # Onda 2, Modulo 11: natureza, analitica/sintetica e conta referencial
    # (plano referencial da ECD) para balancete/DRE/balanco/SPED.
    natureza = models.CharField(
        max_length=1, choices=Natureza.choices, blank=True,
    )
    analitica = models.BooleanField(default=True)
    conta_referencial = models.CharField(max_length=64, blank=True)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ['codigo']
        verbose_name = 'Plano de contas'
        verbose_name_plural = 'Plano de contas'

    def __str__(self):
        return f'{self.codigo} {self.nome}'

    @property
    def grupo(self) -> str:
        return (self.codigo or '').strip()[:1]


class Lancamento(models.Model):
    """Lancamento avulso legado (uma perna). Mantido por compatibilidade;
    o fluxo novo e LancamentoContabil com partidas (partida dobrada)."""

    class Tipo(models.TextChoices):
        DEBITO = 'D', 'Débito'
        CREDITO = 'C', 'Crédito'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='lancamentos_contabeis',
        default=empresa_padrao_pk,
    )
    conta = models.ForeignKey(PlanoConta, on_delete=models.PROTECT, related_name='lancamentos')
    data = models.DateField()
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    historico = models.CharField(max_length=512, blank=True)
    tipo = models.CharField(max_length=1, choices=Tipo.choices)

    class Meta:
        ordering = ['-data', 'id']

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Onda 2, Modulo 11 - Contabil + SPED
# ---------------------------------------------------------------------------


class LancamentoContabil(models.Model):
    """Cabecalho de lancamento em partida dobrada.

    Rascunho pode ser editado/excluido; postado entra nos relatorios e no
    SPED; correcao de postado e por estorno (lancamento inverso), nunca
    editando o original.
    """

    class Origem(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual'
        NFE_SAIDA = 'NFE_SAIDA', 'NF-e de saída'
        NFE_ENTRADA = 'NFE_ENTRADA', 'NF-e de entrada'
        FINANCEIRO = 'FINANCEIRO', 'Financeiro (baixa)'
        APURACAO = 'APURACAO', 'Apuração fiscal'
        ESTORNO = 'ESTORNO', 'Estorno'
        FOLHA_RH = 'FOLHA_RH', 'Folha / RH'
        ATIVO_FIXO = 'ATIVO_FIXO', 'Ativo fixo (depreciação)'

    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        POSTADO = 'POSTADO', 'Postado'
        ESTORNADO = 'ESTORNADO', 'Estornado'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='lancamentos_contabeis_onda2',
        default=empresa_padrao_pk,
    )
    numero = models.CharField(max_length=32, blank=True, db_index=True)
    data = models.DateField(db_index=True)
    historico = models.CharField(max_length=512)
    origem = models.CharField(
        max_length=16, choices=Origem.choices, default=Origem.MANUAL,
    )
    referencia = models.CharField(max_length=128, blank=True, db_index=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.RASCUNHO,
        db_index=True,
    )
    estorno_de = models.ForeignKey(
        'self', on_delete=models.PROTECT, null=True, blank=True,
        related_name='estornos',
    )
    motivo_estorno = models.CharField(max_length=512, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='lancamentos_contabeis_criados',
    )
    postado_em = models.DateTimeField(null=True, blank=True)
    postado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='lancamentos_contabeis_postados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'origem', 'referencia'],
                condition=~models.Q(referencia=''),
                name='uniq_lanc_contabil_origem_referencia',
            ),
        ]

    def __str__(self):
        return f'{self.numero or self.pk} {self.historico}'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)
        if not self.numero:
            self.numero = f'LC-{self.data:%Y%m}-{self.pk:05d}'
            super().save(update_fields=['numero'])

    @property
    def valor_total(self) -> Decimal:
        return sum(
            (p.valor for p in self.partidas.all() if p.tipo == 'D'),
            Decimal('0'),
        )


class PartidaContabil(models.Model):
    class Tipo(models.TextChoices):
        DEBITO = 'D', 'Débito'
        CREDITO = 'C', 'Crédito'

    lancamento = models.ForeignKey(
        LancamentoContabil, on_delete=models.CASCADE, related_name='partidas',
    )
    conta = models.ForeignKey(
        PlanoConta, on_delete=models.PROTECT, related_name='partidas_contabeis',
    )
    tipo = models.CharField(max_length=1, choices=Tipo.choices)
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    historico = models.CharField(max_length=512, blank=True)
    centro_custo = models.CharField(max_length=128, blank=True)

    class Meta:
        ordering = ['tipo', 'id']


class MapeamentoContabil(models.Model):
    """Conta de debito/credito por evento automatico, por empresa."""

    class Evento(models.TextChoices):
        VENDA_NFE = 'VENDA_NFE', 'Venda (NF-e de saída)'
        COMPRA_NFE = 'COMPRA_NFE', 'Compra (NF-e de entrada)'
        RECEBIMENTO = 'RECEBIMENTO', 'Recebimento (baixa a receber)'
        PAGAMENTO = 'PAGAMENTO', 'Pagamento (baixa a pagar)'
        IMPOSTO_APURADO = 'IMPOSTO_APURADO', 'Imposto apurado (fechamento)'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='mapeamentos_contabeis', default=empresa_padrao_pk,
    )
    evento = models.CharField(max_length=32, choices=Evento.choices)
    conta_debito = models.ForeignKey(
        PlanoConta, on_delete=models.PROTECT, related_name='mapeamentos_debito',
    )
    conta_credito = models.ForeignKey(
        PlanoConta, on_delete=models.PROTECT, related_name='mapeamentos_credito',
    )
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['evento']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'evento'],
                name='uniq_mapeamento_contabil_evento',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)


class PeriodoContabil(models.Model):
    """Fechamento mensal: periodo fechado nao aceita postagem nova."""

    class Status(models.TextChoices):
        ABERTO = 'ABERTO', 'Aberto'
        FECHADO = 'FECHADO', 'Fechado'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='periodos_contabeis', default=empresa_padrao_pk,
    )
    ano = models.PositiveIntegerField()
    mes = models.PositiveSmallIntegerField()
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ABERTO,
    )
    fechado_em = models.DateTimeField(null=True, blank=True)
    fechado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='periodos_contabeis_fechados',
    )

    class Meta:
        ordering = ['-ano', '-mes']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'ano', 'mes'],
                name='uniq_periodo_contabil_competencia',
            ),
        ]


class ObrigacaoSped(models.Model):
    """Controle de obrigacao acessoria SPED por competencia.

    O ERP gera e pre-valida o arquivo; a transmissao oficial (PVA/SEFAZ/
    Receita) continua sendo do contador - nada e transmitido daqui.
    """

    class Tipo(models.TextChoices):
        EFD_ICMS_IPI = 'EFD_ICMS_IPI', 'EFD ICMS/IPI'
        EFD_CONTRIBUICOES = 'EFD_CONTRIBUICOES', 'EFD Contribuições'
        ECD = 'ECD', 'ECD (contábil)'
        ECF = 'ECF', 'ECF (fiscal)'
        EFD_REINF = 'EFD_REINF', 'EFD-Reinf'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        GERADO = 'GERADO', 'Gerado'
        VALIDADO = 'VALIDADO', 'Validado (pré-validação interna)'
        ENTREGUE = 'ENTREGUE', 'Entregue (marcado manualmente)'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='obrigacoes_sped', default=empresa_padrao_pk,
    )
    tipo = models.CharField(max_length=32, choices=Tipo.choices)
    ano = models.PositiveIntegerField()
    mes = models.PositiveSmallIntegerField()
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDENTE,
        db_index=True,
    )
    prazo = models.DateField(null=True, blank=True)
    arquivo_nome = models.CharField(max_length=255, blank=True)
    conteudo_arquivo = models.TextField(blank=True)
    hash_arquivo = models.CharField(max_length=64, blank=True)
    linhas = models.PositiveIntegerField(default=0)
    validacao_json = models.JSONField(default=dict, blank=True)
    observacao = models.CharField(max_length=512, blank=True)
    gerado_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-ano', '-mes', 'tipo']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'tipo', 'ano', 'mes'],
                name='uniq_obrigacao_sped_competencia',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    @property
    def competencia(self) -> str:
        return f'{self.ano:04d}-{self.mes:02d}'


# Ativo fixo / patrimônio com depreciação (benchmark leva 2).
from apps.contabil.models_ativo_fixo import (  # noqa: E402,F401
    AtivoFixo,
    DepreciacaoAtivoFixo,
)
