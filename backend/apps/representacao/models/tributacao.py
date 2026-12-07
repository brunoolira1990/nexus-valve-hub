"""Modelos de parametrização tributária com vigência do módulo de Representação Comercial.

Totalmente segregados de `apps.regras_fiscais` e `apps.apuracao_fiscal` (venda própria de mercadorias).
Zero alíquotas, limites mínimos ou códigos tributários hardcoded no código.
"""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.representacao.models.representada import EmpresaRepresentada


class ParametroTributarioRepresentacao(models.Model):
    """
    Parâmetros tributários versionados por vigência para prestação de serviços de
    representação comercial (ISS, tributos federais, retenções na fonte e camada IBS/CBS).
    """

    class RegimeTributario(models.TextChoices):
        LUCRO_PRESUMIDO = 'LUCRO_PRESUMIDO', 'Lucro Presumido'
        LUCRO_REAL = 'LUCRO_REAL', 'Lucro Real'
        SIMPLES_NACIONAL = 'SIMPLES_NACIONAL', 'Simples Nacional'
        OUTRO = 'OUTRO', 'Outro regime'

    class CriterioMinimoRetencao(models.TextChoices):
        VALOR_RETIDO = 'VALOR_RETIDO', 'Sobre o valor da retenção apurada'
        VALOR_SERVICO = 'VALOR_SERVICO', 'Sobre o valor bruto do serviço'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='parametros_tributarios_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='parametros_tributarios',
        help_text='Opcional: se vazio, aplica-se como parâmetro geral da empresa prestadora.',
    )
    descricao = models.CharField(max_length=200)
    regime_tributario = models.CharField(
        max_length=24,
        choices=RegimeTributario.choices,
        default=RegimeTributario.LUCRO_PRESUMIDO,
        db_index=True,
    )
    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)
    ativo = models.BooleanField(default=True, db_index=True)

    # Classificação fiscal do serviço (sem valores fixos em código)
    codigo_servico_lc116 = models.CharField(max_length=16, blank=True)
    codigo_tributacao_municipio = models.CharField(max_length=32, blank=True)
    codigo_cnae = models.CharField(max_length=20, blank=True)
    codigo_nbs = models.CharField(
        max_length=16,
        blank=True,
        help_text='Nomenclatura Brasileira de Serviços (NBS) para NFS-e Nacional / IBS-CBS.',
    )

    # ISS
    aliquota_iss = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    iss_retido_padrao = models.BooleanField(default=False)
    municipio_incidencia_ibge = models.CharField(max_length=7, blank=True)
    exigibilidade_iss = models.CharField(max_length=32, blank=True)

    # Tributos federais próprios (ex.: Lucro Presumido — todos configuráveis, nunca hardcoded)
    aliquota_pis = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    aliquota_cofins = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    base_presuncao_irpj_percentual = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    aliquota_irpj = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    base_presuncao_csll_percentual = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    aliquota_csll = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)

    # Retenções federais e INSS com limites mínimos configuráveis
    reter_irrf = models.BooleanField(default=False)
    aliquota_irrf = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_minimo_retencao_irrf = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    criterio_minimo_irrf = models.CharField(
        max_length=20,
        choices=CriterioMinimoRetencao.choices,
        default=CriterioMinimoRetencao.VALOR_RETIDO,
    )

    reter_pcc = models.BooleanField(
        default=False,
        help_text='Habilita retenção na fonte de PIS/COFINS/CSLL (CSRF) conforme alíquotas e mínimo configurados.',
    )
    aliquota_pis_retido = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    aliquota_cofins_retido = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    aliquota_csll_retido = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    valor_minimo_retencao_pcc = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    criterio_minimo_pcc = models.CharField(
        max_length=20,
        choices=CriterioMinimoRetencao.choices,
        default=CriterioMinimoRetencao.VALOR_RETIDO,
    )

    reter_inss = models.BooleanField(default=False)
    aliquota_inss_retido = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    valor_minimo_retencao_inss = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    criterio_minimo_inss = models.CharField(
        max_length=20,
        choices=CriterioMinimoRetencao.choices,
        default=CriterioMinimoRetencao.VALOR_RETIDO,
    )

    # Camada preparatória Reforma Tributária (IBS / CBS sobre serviços)
    habilitar_ibs_cbs_servicos = models.BooleanField(default=False)
    cst_ibs_cbs_servico = models.CharField(max_length=16, blank=True)
    classificacao_tributaria_ibs_cbs = models.CharField(max_length=32, blank=True)
    aliquota_ibs_estadual = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    aliquota_ibs_municipal = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    aliquota_cbs = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    reducao_base_ibs_cbs_percentual = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    regras_ibs_cbs_json = models.JSONField(default=dict, blank=True)

    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='parametros_tributarios_rep_criados',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='parametros_tributarios_rep_atualizados',
    )

    class Meta:
        ordering = ['-vigencia_inicio', '-id']
        verbose_name = 'Parâmetro tributário (representação)'
        verbose_name_plural = 'Parâmetros tributários (representação)'
        constraints = [
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rep_param_trib_vigencia_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['empresa', 'representada', 'ativo', 'vigencia_inicio', 'vigencia_fim'],
                name='rep_param_trib_vig_idx',
            ),
        ]

    def __str__(self) -> str:
        escopo = self.representada.razao_social if self.representada_id else 'Geral'
        return f'{self.descricao} ({escopo} · {self.vigencia_inicio})'

    def clean(self) -> None:
        super().clean()
        if self.vigencia_fim and self.vigencia_inicio and self.vigencia_fim < self.vigencia_inicio:
            raise ValidationError(
                {'vigencia_fim': 'A data final de vigência não pode ser anterior à inicial.'}
            )
        campos_pct = (
            'aliquota_iss',
            'aliquota_pis',
            'aliquota_cofins',
            'base_presuncao_irpj_percentual',
            'aliquota_irpj',
            'base_presuncao_csll_percentual',
            'aliquota_csll',
            'aliquota_irrf',
            'aliquota_pis_retido',
            'aliquota_cofins_retido',
            'aliquota_csll_retido',
            'aliquota_inss_retido',
            'aliquota_ibs_estadual',
            'aliquota_ibs_municipal',
            'aliquota_cbs',
            'reducao_base_ibs_cbs_percentual',
        )
        for campo in campos_pct:
            val = getattr(self, campo)
            if val is not None and (val < 0 or val > 100):
                raise ValidationError({campo: 'O percentual deve estar entre 0 e 100.'})

        for campo_min in (
            'valor_minimo_retencao_irrf',
            'valor_minimo_retencao_pcc',
            'valor_minimo_retencao_inss',
        ):
            val = getattr(self, campo_min)
            if val is not None and val < 0:
                raise ValidationError({campo_min: 'O limite mínimo não pode ser negativo.'})

        if self.municipio_incidencia_ibge:
            dig = ''.join(ch for ch in str(self.municipio_incidencia_ibge) if ch.isdigit())
            if len(dig) != 7:
                raise ValidationError(
                    {'municipio_incidencia_ibge': 'Código IBGE do município deve conter 7 dígitos.'}
                )
            self.municipio_incidencia_ibge = dig

        # Validação de não sobreposição de vigência para o mesmo escopo (empresa, representada) ativo
        if self.ativo and self.empresa_id and self.vigencia_inicio:
            qs = ParametroTributarioRepresentacao.objects.filter(
                empresa_id=self.empresa_id,
                representada_id=self.representada_id,
                ativo=True,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            for outro in qs:
                fim_a = self.vigencia_fim
                fim_b = outro.vigencia_fim
                sobrepoe = (fim_a is None or fim_a >= outro.vigencia_inicio) and (
                    fim_b is None or fim_b >= self.vigencia_inicio
                )
                if sobrepoe:
                    fim_lbl = outro.vigencia_fim.isoformat() if outro.vigencia_fim else 'em aberto'
                    raise ValidationError(
                        {
                            'vigencia_inicio': (
                                f'Sobreposição de vigência com o parâmetro ativo "{outro.descricao}" '
                                f'({outro.vigencia_inicio.isoformat()} até {fim_lbl}).'
                            )
                        }
                    )
