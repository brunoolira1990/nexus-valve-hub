"""Modelos do Módulo 12 — Folha / RH (Onda 2).

Multiempresa: vínculo, folha, provisão e obrigação carregam ``empresa``
direta; férias/ponto/benefício/holerite herdam a empresa do vínculo/folha
(o escopo filtra por ``vinculo__empresa``/``folha__empresa``). Rubrica com
``empresa`` nula é compartilhada entre empresas. Tabela legal é nacional
(sem empresa), parametrizada e com vigência — nada de alíquota mágica.

Cálculo gerencial: não transmite eSocial/Reinf/FGTS Digital/DCTFWeb;
as obrigações geradas são de conferência interna.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

DINHEIRO = dict(max_digits=14, decimal_places=2, default=Decimal('0'))


class TabelaLegal(models.Model):
    """Tabela/parâmetros legais com vigência (INSS, IRRF, FGTS, parâmetros)."""

    class Tipo(models.TextChoices):
        INSS = 'INSS', 'INSS (empregado)'
        IRRF = 'IRRF', 'IRRF'
        FGTS = 'FGTS', 'FGTS'
        PARAMETROS = 'PARAMETROS', 'Parâmetros da folha'

    tipo = models.CharField(max_length=16, choices=Tipo.choices, db_index=True)
    vigencia_inicio = models.DateField()
    vigencia_fim = models.DateField(null=True, blank=True, help_text='Nulo = vigência aberta.')
    # INSS/IRRF: [{"ate": "1518.00"|null, "aliquota": "7.5", "deducao": "0"}]
    faixas = models.JSONField(default=list, blank=True)
    # FGTS/PARAMETROS/IRRF: {"dependente": "189.59", ...} percentuais em %.
    parametros = models.JSONField(default=dict, blank=True)
    observacao = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['tipo', '-vigencia_inicio']
        verbose_name = 'tabela legal'
        verbose_name_plural = 'tabelas legais'
        constraints = [
            models.UniqueConstraint(
                fields=['tipo', 'vigencia_inicio'],
                name='uniq_tabela_legal_tipo_vigencia',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.get_tipo_display()} desde {self.vigencia_inicio:%d/%m/%Y}'


class VinculoEmprego(models.Model):
    """Vínculo de trabalho de um Colaborador (cadastros) com uma Empresa."""

    class TipoContrato(models.TextChoices):
        CLT = 'CLT', 'CLT'
        PJ = 'PJ', 'PJ'
        ESTAGIO = 'ESTAGIO', 'Estágio'
        TEMPORARIO = 'TEMPORARIO', 'Temporário'
        AUTONOMO = 'AUTONOMO', 'Autônomo'

    class TipoRescisao(models.TextChoices):
        SEM_JUSTA_CAUSA = 'SEM_JUSTA_CAUSA', 'Sem justa causa'
        COM_JUSTA_CAUSA = 'COM_JUSTA_CAUSA', 'Com justa causa'
        PEDIDO = 'PEDIDO', 'Pedido de demissão'
        ACORDO = 'ACORDO', 'Acordo (art. 484-A)'
        TERMINO_CONTRATO = 'TERMINO_CONTRATO', 'Término de contrato'

    class Status(models.TextChoices):
        ATIVO = 'ATIVO', 'Ativo'
        AFASTADO = 'AFASTADO', 'Afastado'
        FERIAS = 'FERIAS', 'Em férias'
        DESLIGADO = 'DESLIGADO', 'Desligado'

    colaborador = models.ForeignKey(
        'cadastros.Colaborador', on_delete=models.PROTECT,
        related_name='vinculos_emprego',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='vinculos_emprego',
    )
    matricula = models.CharField(max_length=32, blank=True, db_index=True)
    cargo = models.CharField(max_length=120, blank=True)
    departamento = models.CharField(max_length=120, blank=True, db_index=True)
    salario = models.DecimalField(**DINHEIRO)
    tipo_contrato = models.CharField(
        max_length=16, choices=TipoContrato.choices, default=TipoContrato.CLT,
    )
    jornada_horas_semanais = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('44'),
    )
    horas_mes = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('220'),
        help_text='Divisor do salário-hora (ex.: 220 para 44h semanais).',
    )
    data_admissao = models.DateField()
    data_demissao = models.DateField(null=True, blank=True)
    motivo_demissao = models.CharField(max_length=255, blank=True)
    tipo_rescisao = models.CharField(
        max_length=24, choices=TipoRescisao.choices, blank=True,
    )
    aviso_previo_dias = models.PositiveSmallIntegerField(default=30)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ATIVO, db_index=True,
    )
    dependentes_irrf = models.PositiveSmallIntegerField(default=0)
    banco = models.CharField(max_length=80, blank=True)
    agencia = models.CharField(max_length=32, blank=True)
    conta = models.CharField(max_length=32, blank=True)
    chave_pix = models.CharField(max_length=140, blank=True)
    centro_custo = models.CharField(max_length=120, blank=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['colaborador__nome', 'id']
        verbose_name = 'vínculo de emprego'
        verbose_name_plural = 'vínculos de emprego'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'matricula'],
                condition=~Q(matricula=''),
                name='uniq_vinculo_empresa_matricula',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.colaborador} @ {self.empresa} ({self.get_status_display()})'


class Rubrica(models.Model):
    """Verba da folha (provento/desconto) e suas incidências."""

    class Tipo(models.TextChoices):
        PROVENTO = 'PROVENTO', 'Provento'
        DESCONTO = 'DESCONTO', 'Desconto'

    # Null = rubrica compartilhada entre empresas.
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        null=True, blank=True, related_name='rubricas_folha',
    )
    codigo = models.CharField(max_length=40, unique=True)
    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    incide_inss = models.BooleanField(default=True)
    incide_irrf = models.BooleanField(default=True)
    incide_fgts = models.BooleanField(default=True)
    ativa = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['tipo', 'codigo']
        verbose_name = 'rubrica'
        verbose_name_plural = 'rubricas'

    def __str__(self) -> str:
        return f'{self.codigo} — {self.nome}'


class FolhaMensal(models.Model):
    """Folha de uma competência (mensal, 13º, férias, rescisão, adiantamento)."""

    class Tipo(models.TextChoices):
        MENSAL = 'MENSAL', 'Mensal'
        DECIMO_TERCEIRO_1 = 'DECIMO_TERCEIRO_1', '13º salário — 1ª parcela'
        DECIMO_TERCEIRO_2 = 'DECIMO_TERCEIRO_2', '13º salário — 2ª parcela'
        FERIAS = 'FERIAS', 'Férias'
        RESCISAO = 'RESCISAO', 'Rescisão'
        ADIANTAMENTO = 'ADIANTAMENTO', 'Adiantamento salarial'

    class Status(models.TextChoices):
        ABERTA = 'ABERTA', 'Aberta'
        CALCULADA = 'CALCULADA', 'Calculada'
        FECHADA = 'FECHADA', 'Fechada'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT, related_name='folhas_mensais',
    )
    competencia_ano = models.PositiveIntegerField()
    competencia_mes = models.PositiveSmallIntegerField()
    tipo = models.CharField(max_length=24, choices=Tipo.choices, default=Tipo.MENSAL)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ABERTA, db_index=True,
    )
    data_pagamento = models.DateField(null=True, blank=True)
    total_proventos = models.DecimalField(**DINHEIRO)
    total_descontos = models.DecimalField(**DINHEIRO)
    total_liquido = models.DecimalField(**DINHEIRO)
    total_inss = models.DecimalField(**DINHEIRO)
    total_irrf = models.DecimalField(**DINHEIRO)
    total_fgts = models.DecimalField(**DINHEIRO)
    total_encargos_patronais = models.DecimalField(**DINHEIRO)
    # Custo do empregador = proventos + FGTS + encargos patronais.
    custo_total = models.DecimalField(**DINHEIRO)
    fechada_em = models.DateTimeField(null=True, blank=True)
    fechada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='folhas_fechadas',
    )
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-competencia_ano', '-competencia_mes', 'tipo', '-id']
        verbose_name = 'folha mensal'
        verbose_name_plural = 'folhas mensais'
        constraints = [
            # Uma folha por competência/tipo, exceto férias/rescisão
            # (várias no mesmo mês, uma por vínculo/evento).
            models.UniqueConstraint(
                fields=['empresa', 'competencia_ano', 'competencia_mes', 'tipo'],
                condition=~Q(tipo__in=['RESCISAO', 'FERIAS']),
                name='uniq_folha_empresa_competencia_tipo',
            ),
        ]

    def __str__(self) -> str:
        return (
            f'Folha {self.get_tipo_display()} '
            f'{self.competencia_mes:02d}/{self.competencia_ano} — {self.empresa}'
        )

    @property
    def competencia(self) -> str:
        return f'{self.competencia_ano}-{self.competencia_mes:02d}'


class Holerite(models.Model):
    """Recibo de pagamento de um vínculo dentro de uma folha."""

    folha = models.ForeignKey(
        FolhaMensal, on_delete=models.CASCADE, related_name='holerites',
    )
    vinculo = models.ForeignKey(
        VinculoEmprego, on_delete=models.CASCADE, related_name='holerites',
    )
    salario_base = models.DecimalField(**DINHEIRO)
    base_inss = models.DecimalField(**DINHEIRO)
    base_irrf = models.DecimalField(**DINHEIRO)
    base_fgts = models.DecimalField(**DINHEIRO)
    total_proventos = models.DecimalField(**DINHEIRO)
    total_descontos = models.DecimalField(**DINHEIRO)
    liquido = models.DecimalField(**DINHEIRO)
    inss = models.DecimalField(**DINHEIRO)
    irrf = models.DecimalField(**DINHEIRO)
    fgts = models.DecimalField(**DINHEIRO)
    encargos_patronais = models.DecimalField(**DINHEIRO)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['vinculo__colaborador__nome', 'id']
        verbose_name = 'holerite'
        verbose_name_plural = 'holerites'
        constraints = [
            models.UniqueConstraint(
                fields=['folha', 'vinculo'], name='uniq_holerite_folha_vinculo',
            ),
        ]

    def __str__(self) -> str:
        return f'Holerite {self.vinculo} — {self.folha.competencia}'


class HoleriteItem(models.Model):
    """Linha do holerite (snapshot da rubrica no momento do cálculo)."""

    holerite = models.ForeignKey(
        Holerite, on_delete=models.CASCADE, related_name='itens',
    )
    rubrica_codigo = models.CharField(max_length=40, db_index=True)
    descricao = models.CharField(max_length=160)
    tipo = models.CharField(max_length=12, choices=Rubrica.Tipo.choices)
    referencia = models.CharField(max_length=80, blank=True)
    valor = models.DecimalField(**DINHEIRO)

    class Meta:
        ordering = ['tipo', 'id']
        verbose_name = 'item de holerite'
        verbose_name_plural = 'itens de holerite'


class Ferias(models.Model):
    class Status(models.TextChoices):
        PROGRAMADA = 'PROGRAMADA', 'Programada'
        APROVADA = 'APROVADA', 'Aprovada'
        GOZADA = 'GOZADA', 'Gozada'
        CANCELADA = 'CANCELADA', 'Cancelada'

    vinculo = models.ForeignKey(
        VinculoEmprego, on_delete=models.CASCADE, related_name='ferias',
    )
    periodo_aquisitivo_inicio = models.DateField(null=True, blank=True)
    periodo_aquisitivo_fim = models.DateField(null=True, blank=True)
    inicio = models.DateField()
    fim = models.DateField()
    dias = models.PositiveSmallIntegerField(default=30)
    dias_abono = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PROGRAMADA, db_index=True,
    )
    valor_bruto = models.DecimalField(**DINHEIRO)
    valor_terco = models.DecimalField(**DINHEIRO)
    valor_liquido = models.DecimalField(**DINHEIRO)
    folha = models.ForeignKey(
        FolhaMensal, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ferias_vinculadas',
    )
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['inicio', 'id']
        verbose_name = 'férias'
        verbose_name_plural = 'férias'


class RegistroPonto(models.Model):
    class Origem(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual'
        IMPORTACAO = 'IMPORTACAO', 'Importação CSV'

    vinculo = models.ForeignKey(
        VinculoEmprego, on_delete=models.CASCADE, related_name='registros_ponto',
    )
    data = models.DateField(db_index=True)
    entrada = models.TimeField(null=True, blank=True)
    saida_almoco = models.TimeField(null=True, blank=True)
    retorno_almoco = models.TimeField(null=True, blank=True)
    saida = models.TimeField(null=True, blank=True)
    horas_trabalhadas = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0'),
    )
    horas_extras = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0'),
    )
    horas_falta = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0'),
    )
    origem = models.CharField(
        max_length=16, choices=Origem.choices, default=Origem.MANUAL,
    )
    observacao = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data', 'id']
        verbose_name = 'registro de ponto'
        verbose_name_plural = 'registros de ponto'
        constraints = [
            models.UniqueConstraint(
                fields=['vinculo', 'data'], name='uniq_ponto_vinculo_data',
            ),
        ]

    @property
    def jornada_dia(self) -> Decimal:
        """Jornada diária de referência: 8h para jornada >= 40h/semana
        (sábado compensado); senão horas semanais / 5."""
        semanal = self.vinculo.jornada_horas_semanais or Decimal('44')
        if semanal >= Decimal('40'):
            return Decimal('8')
        return (semanal / Decimal('5')).quantize(Decimal('0.01'))

    def calcular_horas(self) -> None:
        """Recalcula trabalhadas/extras/falta a partir das marcações."""
        if not self.entrada or not self.saida:
            self.horas_trabalhadas = Decimal('0')
            self.horas_extras = Decimal('0')
            self.horas_falta = Decimal('0')
            return
        base = datetime.combine(self.data, time.min)

        def instante(hora: time, referencia: datetime) -> datetime:
            momento = datetime.combine(self.data, hora)
            while momento < referencia:  # virada de meia-noite (noturno)
                momento += timedelta(days=1)
            return momento

        inicio = instante(self.entrada, base)
        fim = instante(self.saida, inicio)
        total = fim - inicio
        if self.saida_almoco and self.retorno_almoco:
            almoco_inicio = instante(self.saida_almoco, inicio)
            almoco_fim = instante(self.retorno_almoco, almoco_inicio)
            if inicio <= almoco_inicio < almoco_fim <= fim:
                total -= almoco_fim - almoco_inicio
        trabalhadas = Decimal(str(total.total_seconds())) / Decimal('3600')
        trabalhadas = trabalhadas.quantize(Decimal('0.01'))
        jornada = self.jornada_dia
        self.horas_trabalhadas = trabalhadas
        self.horas_extras = max(trabalhadas - jornada, Decimal('0'))
        self.horas_falta = max(jornada - trabalhadas, Decimal('0'))

    def save(self, *args, **kwargs):
        self.calcular_horas()
        super().save(*args, **kwargs)


class Beneficio(models.Model):
    class Tipo(models.TextChoices):
        VT = 'VT', 'Vale-transporte'
        VR = 'VR', 'Vale-refeição'
        VA = 'VA', 'Vale-alimentação'
        SAUDE = 'SAUDE', 'Plano de saúde'
        ODONTO = 'ODONTO', 'Plano odontológico'
        SEGURO_VIDA = 'SEGURO_VIDA', 'Seguro de vida'
        OUTRO = 'OUTRO', 'Outro'

    vinculo = models.ForeignKey(
        VinculoEmprego, on_delete=models.CASCADE, related_name='beneficios',
    )
    tipo = models.CharField(max_length=16, choices=Tipo.choices)
    descricao = models.CharField(max_length=160, blank=True)
    valor_empresa = models.DecimalField(**DINHEIRO)
    valor_colaborador = models.DecimalField(**DINHEIRO)
    desconto_percentual = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0'),
        help_text='Desconto como % do salário (VT limitado a 6%).',
    )
    ativo = models.BooleanField(default=True)
    inicio = models.DateField(null=True, blank=True)
    fim = models.DateField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['tipo', 'id']
        verbose_name = 'benefício'
        verbose_name_plural = 'benefícios'


class ProvisaoRh(models.Model):
    """Provisão mensal gerencial (férias, 13º e encargos sobre elas)."""

    class Tipo(models.TextChoices):
        FERIAS = 'FERIAS', 'Férias (+1/3)'
        DECIMO_TERCEIRO = 'DECIMO_TERCEIRO', '13º salário'
        ENCARGOS = 'ENCARGOS', 'Encargos sobre provisões'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT, related_name='provisoes_rh',
    )
    competencia_ano = models.PositiveIntegerField()
    competencia_mes = models.PositiveSmallIntegerField()
    tipo = models.CharField(max_length=24, choices=Tipo.choices)
    valor = models.DecimalField(**DINHEIRO)
    detalhe = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-competencia_ano', '-competencia_mes', 'tipo']
        verbose_name = 'provisão de RH'
        verbose_name_plural = 'provisões de RH'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'competencia_ano', 'competencia_mes', 'tipo'],
                name='uniq_provisao_rh_competencia_tipo',
            ),
        ]


class ObrigacaoRh(models.Model):
    """Obrigação acessória de conferência (nada é transmitido pelo ERP)."""

    class Tipo(models.TextChoices):
        ESOCIAL_S1200 = 'ESOCIAL_S1200', 'eSocial S-1200 (remuneração)'
        ESOCIAL_S1210 = 'ESOCIAL_S1210', 'eSocial S-1210 (pagamentos)'
        ESOCIAL_S2299 = 'ESOCIAL_S2299', 'eSocial S-2299 (desligamento)'
        REINF_R4010 = 'REINF_R4010', 'EFD-Reinf R-4010'
        FGTS_DIGITAL = 'FGTS_DIGITAL', 'FGTS Digital'
        DCTFWEB = 'DCTFWEB', 'DCTFWeb'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        GERADA = 'GERADA', 'Gerada (conferência)'
        CONFERIDA = 'CONFERIDA', 'Conferida'
        ENTREGUE = 'ENTREGUE', 'Entregue'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT, related_name='obrigacoes_rh',
    )
    competencia_ano = models.PositiveIntegerField()
    competencia_mes = models.PositiveSmallIntegerField()
    tipo = models.CharField(max_length=24, choices=Tipo.choices)
    prazo = models.DateField()
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDENTE, db_index=True,
    )
    evento_conferencia = models.JSONField(default=dict, blank=True)
    observacao = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['prazo', 'tipo']
        verbose_name = 'obrigação de RH'
        verbose_name_plural = 'obrigações de RH'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'competencia_ano', 'competencia_mes', 'tipo'],
                name='uniq_obrigacao_rh_competencia_tipo',
            ),
        ]
