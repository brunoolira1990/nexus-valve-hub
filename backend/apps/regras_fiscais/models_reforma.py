"""Modelos da Reforma Tributária 2027+ com vigência temporal (Etapa 1 — 100% parametrizados)."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.regras_fiscais.vigencia import (
    faixas_vigencia_sobrepoem,
    validar_ordem_vigencia,
)

ZERO = Decimal('0')
CEM = Decimal('100')


def _validar_percentual_0_100(campo: str, valor: Decimal | None) -> None:
    if valor is None:
        return
    if valor < ZERO or valor > CEM:
        raise ValidationError({campo: 'O percentual deve estar entre 0 e 100.'})


def _limpar_digitos(val: str | None) -> str:
    return ''.join(ch for ch in str(val or '') if ch.isdigit())


class CatalogoCstIbsCbs(models.Model):
    """Catálogo oficial versionado de CST de IBS/CBS (sem códigos ou alíquotas fixos no código)."""

    codigo = models.CharField(max_length=8, db_index=True)
    descricao = models.CharField(max_length=255)

    tributado_integralmente = models.BooleanField(default=False)
    permite_reducao_aliquota = models.BooleanField(default=False)
    permite_diferimento = models.BooleanField(default=False)
    permite_credito_presumido = models.BooleanField(default=False)
    sujeito_monofasia = models.BooleanField(default=False)
    isento_ou_imune = models.BooleanField(default=False)
    exige_classificacao_tributaria = models.BooleanField(default=True)

    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)
    ativo = models.BooleanField(default=True, db_index=True)

    fundamento_legal = models.CharField(max_length=255, blank=True)
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='catalogo_cst_ibs_cbs_atualizados',
    )

    class Meta:
        ordering = ['codigo', '-vigencia_inicio', '-id']
        verbose_name = 'Catálogo CST IBS/CBS'
        verbose_name_plural = 'Catálogo CST IBS/CBS'
        constraints = [
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rf_cst_ibscbs_vig_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['codigo', 'ativo', 'vigencia_inicio', 'vigencia_fim'],
                name='rf_cst_ibscbs_cod_vig_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'CST {self.codigo} — {self.descricao}'

    def clean(self) -> None:
        super().clean()
        self.codigo = (self.codigo or '').strip()
        if not self.codigo:
            raise ValidationError({'codigo': 'Informe o código CST de IBS/CBS.'})
        validar_ordem_vigencia(self.vigencia_inicio, self.vigencia_fim)

        if self.ativo and self.vigencia_inicio:
            conflitos = CatalogoCstIbsCbs.objects.filter(codigo=self.codigo, ativo=True)
            if self.pk:
                conflitos = conflitos.exclude(pk=self.pk)
            for outro in conflitos:
                if faixas_vigencia_sobrepoem(
                    self.vigencia_inicio,
                    self.vigencia_fim,
                    outro.vigencia_inicio,
                    outro.vigencia_fim,
                ):
                    raise ValidationError(
                        {
                            'vigencia_inicio': (
                                f'Já existe CST {self.codigo} ativo com vigência sobreposta '
                                f'({outro.vigencia_inicio} a {outro.vigencia_fim or "aberto"}).'
                            ),
                        },
                    )


class CatalogoClassificacaoTributaria(models.Model):
    """Catálogo oficial versionado de Classificação Tributária (`cClassTrib`) vinculado ao CST."""

    cst = models.ForeignKey(
        CatalogoCstIbsCbs,
        on_delete=models.PROTECT,
        related_name='classificacoes',
    )
    codigo = models.CharField(max_length=16, db_index=True)
    descricao = models.CharField(max_length=255)

    percentual_reducao_cbs = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
        help_text='Percentual de redução de alíquota da CBS (quando parametrizado na cClassTrib).',
    )
    percentual_reducao_ibs = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
        help_text='Percentual de redução de alíquota do IBS (quando parametrizado na cClassTrib).',
    )
    permite_diferimento = models.BooleanField(default=False)
    permite_credito_presumido = models.BooleanField(default=False)
    permite_aproveitamento_credito = models.BooleanField(default=True)
    exige_imposto_seletivo = models.BooleanField(default=False)
    exige_motivo_desoneracao = models.BooleanField(default=False)

    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)
    ativo = models.BooleanField(default=True, db_index=True)

    fundamento_legal = models.CharField(max_length=255, blank=True)
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='catalogo_cclasstrib_atualizados',
    )

    class Meta:
        ordering = ['codigo', '-vigencia_inicio', '-id']
        verbose_name = 'Classificação tributária (cClassTrib)'
        verbose_name_plural = 'Classificações tributárias (cClassTrib)'
        constraints = [
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rf_cclasstrib_vig_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['codigo', 'ativo', 'vigencia_inicio', 'vigencia_fim'],
                name='rf_cclasstrib_cod_vig_idx',
            ),
            models.Index(
                fields=['cst', 'ativo'],
                name='rf_cclasstrib_cst_ativo_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.codigo} (CST {self.cst.codigo}) — {self.descricao}'

    def clean(self) -> None:
        super().clean()
        self.codigo = (self.codigo or '').strip()
        if not self.codigo:
            raise ValidationError({'codigo': 'Informe o código da classificação tributária (cClassTrib).'})
        validar_ordem_vigencia(self.vigencia_inicio, self.vigencia_fim)
        _validar_percentual_0_100('percentual_reducao_cbs', self.percentual_reducao_cbs)
        _validar_percentual_0_100('percentual_reducao_ibs', self.percentual_reducao_ibs)

        if self.cst_id:
            cst = self.cst
            if self.vigencia_inicio and cst.vigencia_inicio and self.vigencia_inicio < cst.vigencia_inicio:
                raise ValidationError(
                    {
                        'vigencia_inicio': (
                            f'A vigência da cClassTrib ({self.vigencia_inicio}) não pode iniciar '
                            f'antes da vigência do CST {cst.codigo} ({cst.vigencia_inicio}).'
                        ),
                    },
                )
            if cst.vigencia_fim is not None:
                if self.vigencia_fim is None or self.vigencia_fim > cst.vigencia_fim:
                    raise ValidationError(
                        {
                            'vigencia_fim': (
                                f'A vigência da cClassTrib não pode ultrapassar o fim da vigência '
                                f'do CST {cst.codigo} ({cst.vigencia_fim}).'
                            ),
                        },
                    )
            if (
                (self.percentual_reducao_cbs or ZERO) > ZERO
                or (self.percentual_reducao_ibs or ZERO) > ZERO
            ) and not cst.permite_reducao_aliquota:
                raise ValidationError(
                    {
                        'cst': (
                            f'O CST {cst.codigo} não permite redução de alíquota para esta cClassTrib.'
                        ),
                    },
                )
            if self.permite_diferimento and not cst.permite_diferimento:
                raise ValidationError(
                    {'permite_diferimento': f'O CST {cst.codigo} não permite diferimento.'},
                )
            if self.permite_credito_presumido and not cst.permite_credito_presumido:
                raise ValidationError(
                    {
                        'permite_credito_presumido': (
                            f'O CST {cst.codigo} não permite crédito presumido.'
                        ),
                    },
                )

        if self.ativo and self.vigencia_inicio:
            conflitos = CatalogoClassificacaoTributaria.objects.filter(
                codigo=self.codigo,
                ativo=True,
            )
            if self.pk:
                conflitos = conflitos.exclude(pk=self.pk)
            for outro in conflitos:
                if faixas_vigencia_sobrepoem(
                    self.vigencia_inicio,
                    self.vigencia_fim,
                    outro.vigencia_inicio,
                    outro.vigencia_fim,
                ):
                    raise ValidationError(
                        {
                            'vigencia_inicio': (
                                f'Já existe cClassTrib {self.codigo} ativa com vigência sobreposta '
                                f'({outro.vigencia_inicio} a {outro.vigencia_fim or "aberto"}).'
                            ),
                        },
                    )


class CalendarioTransicaoReforma(models.Model):
    """
    Calendário de transição tributária (2026–2033+) totalmente parametrizado em banco.

    Nenhum percentual/fator de transição é fixado em código: todos os fatores (0–100%)
    e flags de ativação são cadastrados por período de vigência.
    """

    class Fase(models.TextChoices):
        TESTE = 'TESTE', 'Fase de teste / calibragem'
        TRANSICAO_FEDERAL = 'TRANSICAO_FEDERAL', 'Transição federal (CBS / IS)'
        TRANSICAO_GRADUAL = 'TRANSICAO_GRADUAL', 'Transição gradual (ICMS/ISS → IBS)'
        REGIME_PLENO = 'REGIME_PLENO', 'Regime pleno IBS/CBS/IS'
        PERSONALIZADA = 'PERSONALIZADA', 'Fase personalizada'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='calendarios_transicao_reforma',
        help_text='NULL = calendário nacional/geral; preenchido = override específico da empresa.',
    )
    nome = models.CharField(max_length=120)
    fase = models.CharField(
        max_length=24,
        choices=Fase.choices,
        default=Fase.PERSONALIZADA,
        db_index=True,
    )
    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)

    # Fatores percentuais de incidência/preservação de cada tributo na vigência (0 a 100%)
    fator_pis_cofins = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    fator_icms = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    fator_iss = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    fator_ipi = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    fator_cbs = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    fator_ibs_uf = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    fator_ibs_municipal = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)

    cbs_ativa = models.BooleanField(default=False)
    ibs_ativo = models.BooleanField(default=False)
    is_ativo = models.BooleanField(default=False)
    compensavel_com_tributos_atuais = models.BooleanField(default=False)
    parametros_extras_json = models.JSONField(default=dict, blank=True)

    ativo = models.BooleanField(default=True, db_index=True)
    fundamento_legal = models.CharField(max_length=255, blank=True)
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='calendarios_transicao_reforma_atualizados',
    )

    class Meta:
        ordering = ['empresa_id', '-vigencia_inicio', '-id']
        verbose_name = 'Calendário de transição da Reforma'
        verbose_name_plural = 'Calendários de transição da Reforma'
        constraints = [
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rf_cal_transicao_vig_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['empresa', 'ativo', 'vigencia_inicio', 'vigencia_fim'],
                name='rf_cal_transicao_emp_vig_idx',
            ),
        ]

    def __str__(self) -> str:
        escopo = f'Empresa #{self.empresa_id}' if self.empresa_id else 'Nacional'
        return f'{self.nome} [{escopo}] ({self.vigencia_inicio}→{self.vigencia_fim or "aberto"})'

    def clean(self) -> None:
        super().clean()
        validar_ordem_vigencia(self.vigencia_inicio, self.vigencia_fim)
        for campo in (
            'fator_pis_cofins',
            'fator_icms',
            'fator_iss',
            'fator_ipi',
            'fator_cbs',
            'fator_ibs_uf',
            'fator_ibs_municipal',
        ):
            _validar_percentual_0_100(campo, getattr(self, campo))

        if self.ativo and self.vigencia_inicio:
            conflitos = CalendarioTransicaoReforma.objects.filter(
                empresa_id=self.empresa_id,
                ativo=True,
            )
            if self.pk:
                conflitos = conflitos.exclude(pk=self.pk)
            for outro in conflitos:
                if faixas_vigencia_sobrepoem(
                    self.vigencia_inicio,
                    self.vigencia_fim,
                    outro.vigencia_inicio,
                    outro.vigencia_fim,
                ):
                    raise ValidationError(
                        {
                            'vigencia_inicio': (
                                f'Já existe calendário de transição ativo no mesmo escopo com '
                                f'vigência sobreposta ({outro.vigencia_inicio} a '
                                f'{outro.vigencia_fim or "aberto"}).'
                            ),
                        },
                    )


class AliquotaIbsCbsVigencia(models.Model):
    """Tabela versionada de alíquotas de referência CBS (federal), IBS UF e IBS Municipal (IBGE)."""

    class Tributo(models.TextChoices):
        CBS = 'CBS', 'CBS (Federal)'
        IBS_UF = 'IBS_UF', 'IBS Estadual (UF)'
        IBS_MUNICIPAL = 'IBS_MUNICIPAL', 'IBS Municipal (IBGE)'

    class Esfera(models.TextChoices):
        FEDERAL = 'FEDERAL', 'Federal'
        ESTADUAL = 'ESTADUAL', 'Estadual'
        MUNICIPAL = 'MUNICIPAL', 'Municipal'

    tributo = models.CharField(max_length=16, choices=Tributo.choices, db_index=True)
    esfera = models.CharField(max_length=16, choices=Esfera.choices, db_index=True)
    uf = models.CharField(max_length=2, blank=True, db_index=True)
    codigo_municipio_ibge = models.CharField(max_length=7, blank=True, db_index=True)
    nome_localidade = models.CharField(max_length=120, blank=True)

    aliquota = models.DecimalField(max_digits=7, decimal_places=4)
    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)
    ativo = models.BooleanField(default=True, db_index=True)

    fundamento_legal = models.CharField(max_length=255, blank=True)
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='aliquotas_ibs_cbs_atualizadas',
    )

    class Meta:
        ordering = ['tributo', 'uf', 'codigo_municipio_ibge', '-vigencia_inicio', '-id']
        verbose_name = 'Alíquota IBS/CBS por vigência'
        verbose_name_plural = 'Alíquotas IBS/CBS por vigência'
        constraints = [
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rf_aliq_ibscbs_vig_ordem_chk',
            ),
            models.CheckConstraint(
                condition=Q(aliquota__gte=ZERO) & Q(aliquota__lte=CEM),
                name='rf_aliq_ibscbs_0_100_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['tributo', 'uf', 'codigo_municipio_ibge', 'ativo', 'vigencia_inicio'],
                name='rf_aliq_ibscbs_loc_vig_idx',
            ),
        ]

    def __str__(self) -> str:
        loc = self.codigo_municipio_ibge or self.uf or 'BR'
        return f'{self.tributo} [{loc}] {self.aliquota}% ({self.vigencia_inicio})'

    def _derivar_esfera(self) -> None:
        if self.tributo == self.Tributo.CBS:
            self.esfera = self.Esfera.FEDERAL
        elif self.tributo == self.Tributo.IBS_UF:
            self.esfera = self.Esfera.ESTADUAL
        elif self.tributo == self.Tributo.IBS_MUNICIPAL:
            self.esfera = self.Esfera.MUNICIPAL

    def clean_fields(self, exclude=None) -> None:
        self._derivar_esfera()
        super().clean_fields(exclude=exclude)

    def clean(self) -> None:
        super().clean()
        self._derivar_esfera()
        self.uf = (self.uf or '').strip().upper()
        self.codigo_municipio_ibge = _limpar_digitos(self.codigo_municipio_ibge)
        validar_ordem_vigencia(self.vigencia_inicio, self.vigencia_fim)
        _validar_percentual_0_100('aliquota', self.aliquota)

        if self.tributo == self.Tributo.CBS:
            self.esfera = self.Esfera.FEDERAL
            if self.uf or self.codigo_municipio_ibge:
                raise ValidationError(
                    {'uf': 'CBS é tributo federal e não deve informar UF ou município IBGE.'},
                )
        elif self.tributo == self.Tributo.IBS_UF:
            self.esfera = self.Esfera.ESTADUAL
            if len(self.uf) != 2:
                raise ValidationError({'uf': 'IBS Estadual exige UF com 2 letras.'})
            if self.codigo_municipio_ibge:
                raise ValidationError(
                    {'codigo_municipio_ibge': 'IBS Estadual não deve informar município IBGE.'},
                )
        elif self.tributo == self.Tributo.IBS_MUNICIPAL:
            self.esfera = self.Esfera.MUNICIPAL
            if len(self.uf) != 2:
                raise ValidationError({'uf': 'IBS Municipal exige UF com 2 letras.'})
            if len(self.codigo_municipio_ibge) != 7:
                raise ValidationError(
                    {
                        'codigo_municipio_ibge': (
                            'IBS Municipal exige código IBGE do município com 7 dígitos.'
                        ),
                    },
                )

        if self.ativo and self.vigencia_inicio:
            conflitos = AliquotaIbsCbsVigencia.objects.filter(
                tributo=self.tributo,
                uf=self.uf,
                codigo_municipio_ibge=self.codigo_municipio_ibge,
                ativo=True,
            )
            if self.pk:
                conflitos = conflitos.exclude(pk=self.pk)
            for outro in conflitos:
                if faixas_vigencia_sobrepoem(
                    self.vigencia_inicio,
                    self.vigencia_fim,
                    outro.vigencia_inicio,
                    outro.vigencia_fim,
                ):
                    raise ValidationError(
                        {
                            'vigencia_inicio': (
                                f'Já existe alíquota ativa de {self.tributo} para esta localidade '
                                f'com vigência sobreposta ({outro.vigencia_inicio} a '
                                f'{outro.vigencia_fim or "aberto"}).'
                            ),
                        },
                    )


class AliquotaImpostoSeletivoVigencia(models.Model):
    """Estrutura parametrizável de Imposto Seletivo (IS) por vigência e escopo (NCM/Produto/Geral)."""

    class TipoEscopo(models.TextChoices):
        GERAL = 'GERAL', 'Geral'
        NCM = 'NCM', 'NCM exato'
        NCM_PREFIXO = 'NCM_PREFIXO', 'NCM por prefixo'
        PRODUTO = 'PRODUTO', 'Produto específico'

    class ModalidadeCalculo(models.TextChoices):
        AD_VALOREM = 'AD_VALOREM', 'Ad valorem (%)'
        ESPECIFICA = 'ESPECIFICA', 'Específica (valor por unidade)'
        MISTA = 'MISTA', 'Mista (ad valorem + específica)'

    descricao = models.CharField(max_length=160)
    tipo_escopo = models.CharField(
        max_length=16,
        choices=TipoEscopo.choices,
        default=TipoEscopo.NCM,
        db_index=True,
    )
    ncm = models.CharField(max_length=16, blank=True, db_index=True)
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='aliquotas_imposto_seletivo',
    )

    modalidade_calculo = models.CharField(
        max_length=16,
        choices=ModalidadeCalculo.choices,
        default=ModalidadeCalculo.AD_VALOREM,
    )
    aliquota_ad_valorem = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
    )
    valor_especifico_unidade = models.DecimalField(
        max_digits=15,
        decimal_places=4,
        null=True,
        blank=True,
    )
    unidade_tributavel = models.CharField(max_length=16, blank=True)

    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)
    ativo = models.BooleanField(default=True, db_index=True)

    fundamento_legal = models.CharField(max_length=255, blank=True)
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='aliquotas_is_atualizadas',
    )

    class Meta:
        ordering = ['tipo_escopo', 'ncm', '-vigencia_inicio', '-id']
        verbose_name = 'Alíquota de Imposto Seletivo (IS)'
        verbose_name_plural = 'Alíquotas de Imposto Seletivo (IS)'
        constraints = [
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rf_aliq_is_vig_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['tipo_escopo', 'ncm', 'ativo', 'vigencia_inicio'],
                name='rf_aliq_is_esc_vig_idx',
            ),
        ]

    def __str__(self) -> str:
        alvo = self.ncm or (f'Prod #{self.produto_id}' if self.produto_id else 'GERAL')
        return f'IS [{alvo}] {self.descricao} ({self.vigencia_inicio})'

    def clean(self) -> None:
        super().clean()
        self.ncm = _limpar_digitos(self.ncm)
        validar_ordem_vigencia(self.vigencia_inicio, self.vigencia_fim)
        _validar_percentual_0_100('aliquota_ad_valorem', self.aliquota_ad_valorem)
        if self.valor_especifico_unidade is not None and self.valor_especifico_unidade < ZERO:
            raise ValidationError(
                {'valor_especifico_unidade': 'Valor específico por unidade não pode ser negativo.'},
            )

        if self.tipo_escopo == self.TipoEscopo.PRODUTO and not self.produto_id:
            raise ValidationError({'produto': 'Informe o produto para escopo PRODUTO.'})
        if self.tipo_escopo in (self.TipoEscopo.NCM, self.TipoEscopo.NCM_PREFIXO) and not self.ncm:
            raise ValidationError({'ncm': 'Informe o NCM para este escopo.'})
        if self.tipo_escopo == self.TipoEscopo.GERAL:
            self.ncm = ''
            self.produto = None

        if self.modalidade_calculo in (
            self.ModalidadeCalculo.AD_VALOREM,
            self.ModalidadeCalculo.MISTA,
        ) and self.aliquota_ad_valorem is None:
            raise ValidationError(
                {'aliquota_ad_valorem': 'Informe a alíquota ad valorem para esta modalidade.'},
            )
        if self.modalidade_calculo in (
            self.ModalidadeCalculo.ESPECIFICA,
            self.ModalidadeCalculo.MISTA,
        ) and self.valor_especifico_unidade is None:
            raise ValidationError(
                {
                    'valor_especifico_unidade': (
                        'Informe o valor específico por unidade para esta modalidade.'
                    ),
                },
            )

        if self.ativo and self.vigencia_inicio:
            conflitos = AliquotaImpostoSeletivoVigencia.objects.filter(
                tipo_escopo=self.tipo_escopo,
                ncm=self.ncm,
                produto_id=self.produto_id,
                ativo=True,
            )
            if self.pk:
                conflitos = conflitos.exclude(pk=self.pk)
            for outro in conflitos:
                if faixas_vigencia_sobrepoem(
                    self.vigencia_inicio,
                    self.vigencia_fim,
                    outro.vigencia_inicio,
                    outro.vigencia_fim,
                ):
                    raise ValidationError(
                        {
                            'vigencia_inicio': (
                                f'Já existe regra de IS ativa para este escopo com vigência '
                                f'sobreposta ({outro.vigencia_inicio} a '
                                f'{outro.vigencia_fim or "aberto"}).'
                            ),
                        },
                    )


class RegraReformaTributaria(models.Model):
    """
    Vínculo relacional estruturado de parâmetros da Reforma Tributária (IBS/CBS/IS) com vigência.

    Pode vincular-se diretamente a uma `RegraFiscalSaida` ou `RegraFiscalEntrada` existente
    OU operar por escopo próprio (NCM/Produto/UF/Município/Regime), mantendo retrocompatibilidade
    total com o `JSONField` legado `reforma_tributaria` via `para_reforma_json_compat()`.
    """

    class Direcao(models.TextChoices):
        SAIDA = 'SAIDA', 'Saída'
        ENTRADA = 'ENTRADA', 'Entrada'
        AMBAS = 'AMBAS', 'Ambas'

    class TipoEscopo(models.TextChoices):
        GERAL = 'GERAL', 'Geral'
        NCM = 'NCM', 'NCM exato'
        NCM_PREFIXO = 'NCM_PREFIXO', 'NCM por prefixo'
        PRODUTO = 'PRODUTO', 'Produto específico'

    nome = models.CharField(max_length=160)
    codigo = models.CharField(max_length=40, blank=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_reforma_tributaria',
    )
    direcao = models.CharField(
        max_length=16,
        choices=Direcao.choices,
        default=Direcao.SAIDA,
        db_index=True,
    )

    # Vínculos opcionais com regras tradicionais (retrocompatibilidade progressiva)
    regra_saida = models.ForeignKey(
        'regras_fiscais.RegraFiscalSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_reforma_estruturadas',
    )
    regra_entrada = models.ForeignKey(
        'regras_fiscais.RegraFiscalEntrada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_reforma_estruturadas',
    )

    tipo_escopo = models.CharField(
        max_length=16,
        choices=TipoEscopo.choices,
        default=TipoEscopo.GERAL,
        db_index=True,
    )
    ncm = models.CharField(max_length=16, blank=True, db_index=True)
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_reforma_tributaria',
    )
    uf_origem = models.CharField(max_length=2, blank=True)
    uf_destino = models.CharField(max_length=2, blank=True)
    codigo_municipio_destino_ibge = models.CharField(max_length=7, blank=True)
    regime_tributario = models.CharField(max_length=64, blank=True)
    tipo_operacao = models.CharField(max_length=32, blank=True)

    cst = models.ForeignKey(
        CatalogoCstIbsCbs,
        on_delete=models.PROTECT,
        related_name='regras_reforma',
    )
    classificacao_tributaria = models.ForeignKey(
        CatalogoClassificacaoTributaria,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='regras_reforma',
    )
    aliquota_is = models.ForeignKey(
        AliquotaImpostoSeletivoVigencia,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_reforma',
    )

    # Overrides opcionais (quando NULL, o motor resolve via AliquotaIbsCbsVigencia / cClassTrib)
    aliquota_cbs_override = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    aliquota_ibs_uf_override = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    aliquota_ibs_municipal_override = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
    )
    reducao_cbs_override = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    reducao_ibs_override = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    diferimento_cbs = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    diferimento_ibs = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    credito_presumido_cbs = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    credito_presumido_ibs = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)

    modo_base_ibs_cbs = models.CharField(max_length=40, blank=True)
    deduzir_icms_base = models.BooleanField(default=False)
    deduzir_pis_base = models.BooleanField(default=False)
    deduzir_cofins_base = models.BooleanField(default=False)
    deduzir_ipi_base = models.BooleanField(default=False)
    deduzir_iss_base = models.BooleanField(default=False)
    fonte_regra_base = models.CharField(max_length=32, default='pendente')

    prioridade = models.IntegerField(default=0)
    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)
    ativo = models.BooleanField(default=True, db_index=True)

    fundamento_legal = models.CharField(max_length=255, blank=True)
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_reforma_tributaria_atualizadas',
    )

    class Meta:
        ordering = ['-prioridade', '-vigencia_inicio', 'nome', 'id']
        verbose_name = 'Regra da Reforma Tributária (IBS/CBS/IS)'
        verbose_name_plural = 'Regras da Reforma Tributária (IBS/CBS/IS)'
        constraints = [
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rf_regra_reforma_vig_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['direcao', 'ativo', 'vigencia_inicio', 'vigencia_fim'],
                name='rf_regra_ref_dir_vig_idx',
            ),
            models.Index(
                fields=['tipo_escopo', 'ncm', 'ativo'],
                name='rf_regra_ref_esc_ncm_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.nome} [{self.direcao} · CST {self.cst.codigo}] ({self.vigencia_inicio})'

    def clean(self) -> None:
        super().clean()
        self.ncm = _limpar_digitos(self.ncm)
        self.uf_origem = (self.uf_origem or '').strip().upper()
        self.uf_destino = (self.uf_destino or '').strip().upper()
        self.codigo_municipio_destino_ibge = _limpar_digitos(self.codigo_municipio_destino_ibge)
        validar_ordem_vigencia(self.vigencia_inicio, self.vigencia_fim)

        if self.codigo_municipio_destino_ibge and len(self.codigo_municipio_destino_ibge) != 7:
            raise ValidationError(
                {'codigo_municipio_destino_ibge': 'Código IBGE do município deve conter 7 dígitos.'},
            )

        for campo in (
            'aliquota_cbs_override',
            'aliquota_ibs_uf_override',
            'aliquota_ibs_municipal_override',
            'reducao_cbs_override',
            'reducao_ibs_override',
            'diferimento_cbs',
            'diferimento_ibs',
            'credito_presumido_cbs',
            'credito_presumido_ibs',
        ):
            _validar_percentual_0_100(campo, getattr(self, campo))

        if self.tipo_escopo == self.TipoEscopo.PRODUTO and not self.produto_id:
            raise ValidationError({'produto': 'Informe o produto para escopo PRODUTO.'})
        if self.tipo_escopo in (self.TipoEscopo.NCM, self.TipoEscopo.NCM_PREFIXO) and not self.ncm:
            raise ValidationError({'ncm': 'Informe o NCM para este escopo.'})
        if self.tipo_escopo == self.TipoEscopo.GERAL:
            self.ncm = ''
            self.produto = None

        if self.regra_saida_id and self.regra_entrada_id:
            raise ValidationError(
                {
                    'regra_entrada': (
                        'Vincule a regra de Reforma a uma RegraFiscalSaida OU a uma '
                        'RegraFiscalEntrada, não a ambas simultaneamente.'
                    ),
                },
            )

        if self.cst_id:
            if self.cst.exige_classificacao_tributaria and not self.classificacao_tributaria_id:
                raise ValidationError(
                    {
                        'classificacao_tributaria': (
                            f'O CST {self.cst.codigo} exige classificação tributária (cClassTrib).'
                        ),
                    },
                )
            if (
                self.classificacao_tributaria_id
                and self.classificacao_tributaria.cst_id != self.cst_id
            ):
                raise ValidationError(
                    {
                        'classificacao_tributaria': (
                            'A classificação tributária informada pertence a outro CST.'
                        ),
                    },
                )
            if (
                (self.diferimento_cbs or ZERO) > ZERO or (self.diferimento_ibs or ZERO) > ZERO
            ) and not self.cst.permite_diferimento:
                raise ValidationError(
                    {'diferimento_cbs': f'O CST {self.cst.codigo} não permite diferimento.'},
                )
            if (
                (self.credito_presumido_cbs or ZERO) > ZERO
                or (self.credito_presumido_ibs or ZERO) > ZERO
            ) and not self.cst.permite_credito_presumido:
                raise ValidationError(
                    {
                        'credito_presumido_cbs': (
                            f'O CST {self.cst.codigo} não permite crédito presumido.'
                        ),
                    },
                )

        if self.ativo and self.vigencia_inicio:
            conflitos = RegraReformaTributaria.objects.filter(
                empresa_id=self.empresa_id,
                direcao=self.direcao,
                regra_saida_id=self.regra_saida_id,
                regra_entrada_id=self.regra_entrada_id,
                tipo_escopo=self.tipo_escopo,
                ncm=self.ncm,
                produto_id=self.produto_id,
                uf_origem=self.uf_origem,
                uf_destino=self.uf_destino,
                codigo_municipio_destino_ibge=self.codigo_municipio_destino_ibge,
                regime_tributario=self.regime_tributario,
                tipo_operacao=self.tipo_operacao,
                ativo=True,
            )
            if self.pk:
                conflitos = conflitos.exclude(pk=self.pk)
            for outro in conflitos:
                if faixas_vigencia_sobrepoem(
                    self.vigencia_inicio,
                    self.vigencia_fim,
                    outro.vigencia_inicio,
                    outro.vigencia_fim,
                ):
                    raise ValidationError(
                        {
                            'vigencia_inicio': (
                                f'Já existe regra de Reforma ativa para o mesmo escopo/chave com '
                                f'vigência sobreposta ({outro.vigencia_inicio} a '
                                f'{outro.vigencia_fim or "aberto"}).'
                            ),
                        },
                    )
