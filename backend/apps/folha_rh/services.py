"""Services da Folha/RH: cálculo da folha, fechamento, integrações.

Integrações (todas idempotentes):
- Financeiro: ``TituloFinanceiro`` PAGAR por número determinístico.
- Contábil: ``LancamentoContabil`` rascunho em partida dobrada
  (origem ``FOLHA_RH``, referência ``FOLHA-<id>``).
- Obrigações: conferência JSON gerada no fechamento (nada transmitido).

Cálculo gerencial: conferir tabelas vigentes e regras de cada verba
antes de recolher guias ou pagar rescisões.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from . import calculo
from .calculo import D, moeda
from .models import (
    Beneficio,
    Ferias,
    FolhaMensal,
    Holerite,
    HoleriteItem,
    ObrigacaoRh,
    ProvisaoRh,
    RegistroPonto,
    Rubrica,
    TabelaLegal,
    VinculoEmprego,
)

ZERO = Decimal('0')
AVISO_GERENCIAL = 'Cálculo gerencial — conferir tabela vigente e regras aplicáveis.'


class FolhaError(ValueError):
    """Erro de regra da folha (vira 400 na API)."""


# ---------------------------------------------------------------------------
# Seed idempotente (tabelas legais + rubricas padrão)
# ---------------------------------------------------------------------------

RUBRICAS_PADRAO = [
    # codigo, nome, tipo, incide_inss, incide_irrf, incide_fgts
    ('SALARIO', 'Salário', 'PROVENTO', True, True, True),
    ('HORA_EXTRA', 'Hora extra', 'PROVENTO', True, True, True),
    ('ADICIONAL_NOTURNO', 'Adicional noturno', 'PROVENTO', True, True, True),
    ('FERIAS', 'Férias', 'PROVENTO', True, True, True),
    ('TERCO_FERIAS', 'Terço constitucional de férias', 'PROVENTO', True, True, True),
    ('DECIMO_TERCEIRO', '13º salário', 'PROVENTO', True, True, True),
    ('AVISO_PREVIO', 'Aviso prévio indenizado', 'PROVENTO', False, False, True),
    ('INSS', 'INSS', 'DESCONTO', False, False, False),
    ('IRRF', 'IRRF', 'DESCONTO', False, False, False),
    ('FGTS', 'FGTS (depósito — memo)', 'DESCONTO', False, False, False),
    ('VT_DESCONTO', 'Vale-transporte (desconto)', 'DESCONTO', False, False, False),
    ('VR_DESCONTO', 'Vale-refeição/alimentação (desconto)', 'DESCONTO', False, False, False),
    ('PLANO_SAUDE', 'Plano de saúde (desconto)', 'DESCONTO', False, False, False),
    ('FALTA', 'Faltas/atrasos', 'DESCONTO', True, True, True),
    ('ADIANTAMENTO', 'Adiantamento salarial', 'DESCONTO', False, False, False),
]


def garantir_tabelas_legais() -> None:
    """Cria as tabelas 2025 se ainda não existirem (seed também na migration)."""
    for tipo, dados in calculo.TABELAS_PADRAO.items():
        TabelaLegal.objects.get_or_create(
            tipo=tipo,
            vigencia_inicio=date(2025, 1, 1),
            defaults={
                'faixas': dados['faixas'],
                'parametros': dados['parametros'],
                'observacao': calculo.OBSERVACAO_TABELA,
            },
        )


def garantir_rubricas() -> None:
    for codigo, nome, tipo, inss_, irrf_, fgts_ in RUBRICAS_PADRAO:
        Rubrica.objects.get_or_create(
            codigo=codigo,
            defaults={
                'nome': nome,
                'tipo': tipo,
                'incide_inss': inss_,
                'incide_irrf': irrf_,
                'incide_fgts': fgts_,
            },
        )


def tabela_vigente(tipo: str, competencia: date) -> TabelaLegal | None:
    """Tabela do tipo vigente na competência (última iniciada até ela)."""
    garantir_tabelas_legais()
    return (
        TabelaLegal.objects.filter(tipo=tipo, vigencia_inicio__lte=competencia)
        .filter(Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=competencia))
        .order_by('-vigencia_inicio')
        .first()
    )


@dataclass
class _Tabelas:
    inss: TabelaLegal | None
    irrf: TabelaLegal | None
    fgts: TabelaLegal | None
    parametros: TabelaLegal | None

    def parametro(self, nome: str, padrao: str) -> Decimal:
        dados = (self.parametros.parametros if self.parametros else {}) or {}
        return D(dados.get(nome, padrao))


def _tabelas_da_competencia(ano: int, mes: int) -> _Tabelas:
    competencia = date(ano, mes, 1)
    return _Tabelas(
        inss=tabela_vigente(TabelaLegal.Tipo.INSS, competencia),
        irrf=tabela_vigente(TabelaLegal.Tipo.IRRF, competencia),
        fgts=tabela_vigente(TabelaLegal.Tipo.FGTS, competencia),
        parametros=tabela_vigente(TabelaLegal.Tipo.PARAMETROS, competencia),
    )


# ---------------------------------------------------------------------------
# Montagem dos itens de um holerite
# ---------------------------------------------------------------------------

@dataclass
class _Item:
    codigo: str
    descricao: str
    tipo: str  # PROVENTO | DESCONTO
    valor: Decimal
    referencia: str = ''
    incide_inss: bool = False
    incide_irrf: bool = False
    incide_fgts: bool = False


@dataclass
class _ResultadoVinculo:
    vinculo: VinculoEmprego
    itens: list[_Item] = field(default_factory=list)
    base_inss: Decimal = ZERO
    base_irrf: Decimal = ZERO
    base_fgts: Decimal = ZERO
    inss: Decimal = ZERO
    irrf: Decimal = ZERO
    fgts: Decimal = ZERO
    encargos_patronais: Decimal = ZERO

    @property
    def total_proventos(self) -> Decimal:
        return moeda(sum((i.valor for i in self.itens if i.tipo == 'PROVENTO'), ZERO))

    @property
    def total_descontos(self) -> Decimal:
        return moeda(sum((i.valor for i in self.itens if i.tipo == 'DESCONTO'), ZERO))

    @property
    def liquido(self) -> Decimal:
        return moeda(self.total_proventos - self.total_descontos)


def _nomes_rubricas() -> dict[str, str]:
    garantir_rubricas()
    return dict(Rubrica.objects.values_list('codigo', 'nome'))


def _item(nomes, codigo, tipo, valor, referencia='', **incidencias) -> _Item:
    return _Item(
        codigo=codigo,
        descricao=nomes.get(codigo, codigo),
        tipo=tipo,
        valor=moeda(valor),
        referencia=referencia,
        **incidencias,
    )


def _fechar_resultado(resultado: _ResultadoVinculo, tabelas: _Tabelas) -> _ResultadoVinculo:
    """Bases a partir das incidências + INSS/IRRF/FGTS/encargos + itens INSS/IRRF."""
    vinculo = resultado.vinculo
    sem_encargos = vinculo.tipo_contrato in calculo.CONTRATOS_SEM_ENCARGOS

    def base(atributo: str) -> Decimal:
        total = ZERO
        for item in resultado.itens:
            if getattr(item, atributo):
                # Provento soma na base; desconto incidente (falta) subtrai.
                total += item.valor if item.tipo == 'PROVENTO' else -item.valor
        return moeda(max(total, ZERO))

    resultado.base_inss = base('incide_inss')
    resultado.base_irrf = base('incide_irrf')
    resultado.base_fgts = base('incide_fgts')
    if sem_encargos:
        resultado.inss = resultado.irrf = resultado.fgts = ZERO
        resultado.encargos_patronais = ZERO
        return resultado

    resultado.inss = calculo.inss(resultado.base_inss, tabelas.inss)
    resultado.irrf = calculo.irrf(
        resultado.base_irrf,
        dependentes=vinculo.dependentes_irrf,
        tabela=tabelas.irrf,
        usar_simplificado=True,
        inss_desconto=resultado.inss,
    )
    resultado.fgts = calculo.fgts(
        resultado.base_fgts, vinculo.tipo_contrato, tabela=tabelas.fgts,
    )
    resultado.encargos_patronais = calculo.encargos_patronais(
        resultado.base_inss, tabelas.parametros, vinculo.tipo_contrato,
    )
    nomes = _nomes_rubricas()
    if resultado.inss > 0:
        resultado.itens.append(_item(
            nomes, 'INSS', 'DESCONTO', resultado.inss,
            referencia=f'base {resultado.base_inss}',
        ))
    if resultado.irrf > 0:
        resultado.itens.append(_item(
            nomes, 'IRRF', 'DESCONTO', resultado.irrf,
            referencia=f'base {resultado.base_irrf}',
        ))
    return resultado


def _meses_completos(inicio: date, fim: date) -> int:
    """Meses completos entre datas; fração >= 15 dias conta como mês (avos)."""
    if fim < inicio:
        return 0
    meses = (fim.year - inicio.year) * 12 + (fim.month - inicio.month)
    aniversario_dia = min(inicio.day, calendar.monthrange(fim.year, fim.month)[1])
    if fim.day < aniversario_dia:
        meses -= 1
        # Dias desde o último aniversário mensal.
        ano, mes = (fim.year, fim.month - 1) if fim.month > 1 else (fim.year - 1, 12)
        dia = min(inicio.day, calendar.monthrange(ano, mes)[1])
        # Fração conta dias trabalhados inclusive (>= 15 dias = 1 avo).
        if (fim - date(ano, mes, dia)).days + 1 >= 15:
            meses += 1
    elif fim.day - aniversario_dia + 1 >= 15 and fim.day != aniversario_dia:
        meses += 1
    return max(meses, 0)


def _avos_no_ano(vinculo: VinculoEmprego, ano: int, ate_mes: int) -> int:
    """Avos de 13º/férias proporcionais no ano até o mês (máx. 12)."""
    inicio = max(vinculo.data_admissao, date(ano, 1, 1))
    fim = date(ano, ate_mes, calendar.monthrange(ano, ate_mes)[1])
    if vinculo.data_demissao and vinculo.data_demissao < fim:
        fim = vinculo.data_demissao
    if fim < inicio:
        return 0
    return min(_meses_completos(inicio, fim), 12)


def _desconto_beneficio(beneficio: Beneficio, salario: Decimal) -> tuple[str, Decimal]:
    """(rubrica, desconto) do benefício ativo no mês. VT limitado a 6%."""
    codigos = {
        Beneficio.Tipo.VT: 'VT_DESCONTO',
        Beneficio.Tipo.VR: 'VR_DESCONTO',
        Beneficio.Tipo.VA: 'VR_DESCONTO',
        Beneficio.Tipo.SAUDE: 'PLANO_SAUDE',
        Beneficio.Tipo.ODONTO: 'PLANO_SAUDE',
    }
    codigo = codigos.get(beneficio.tipo, 'ADIANTAMENTO')
    if beneficio.tipo == Beneficio.Tipo.VT:
        teto = moeda(salario * Decimal('0.06'))
        if beneficio.valor_colaborador > 0:
            desconto = min(beneficio.valor_colaborador, teto)
        elif beneficio.desconto_percentual > 0:
            desconto = min(
                moeda(salario * beneficio.desconto_percentual / Decimal('100')), teto,
            )
        elif beneficio.valor_empresa > 0:
            desconto = min(beneficio.valor_empresa, teto)
        else:
            desconto = teto
        return codigo, moeda(desconto)
    if beneficio.valor_colaborador > 0:
        return codigo, moeda(beneficio.valor_colaborador)
    if beneficio.desconto_percentual > 0:
        return codigo, moeda(salario * beneficio.desconto_percentual / Decimal('100'))
    return codigo, Decimal('0.00')


def _resultado_mensal(folha, vinculo, tabelas, nomes) -> _ResultadoVinculo:
    ano, mes = folha.competencia_ano, folha.competencia_mes
    primeiro = date(ano, mes, 1)
    ultimo = date(ano, mes, calendar.monthrange(ano, mes)[1])
    salario = vinculo.salario
    resultado = _ResultadoVinculo(vinculo=vinculo)

    # Salário proporcional a admissão/demissão dentro do mês (base 30 dias).
    dias = Decimal('30')
    if vinculo.data_admissao > primeiro:
        dias = Decimal(30 - vinculo.data_admissao.day + 1)
    if vinculo.data_demissao and primeiro <= vinculo.data_demissao <= ultimo:
        dias = min(dias, Decimal(vinculo.data_demissao.day))
    dias = max(min(dias, Decimal('30')), ZERO)
    valor_salario = moeda(salario * dias / Decimal('30'))
    resultado.itens.append(_item(
        nomes, 'SALARIO', 'PROVENTO', valor_salario,
        referencia=f'{dias:.0f}/30 dias' if dias != 30 else '30 dias',
        incide_inss=True, incide_irrf=True, incide_fgts=True,
    ))

    # Ponto do mês: hora extra e faltas.
    ponto = RegistroPonto.objects.filter(
        vinculo=vinculo, data__year=ano, data__month=mes,
    ).aggregate(extras=Sum('horas_extras'), faltas=Sum('horas_falta'))
    horas_mes = vinculo.horas_mes or Decimal('220')
    valor_hora = salario / horas_mes
    extras = ponto['extras'] or ZERO
    if extras > 0:
        adicional = tabelas.parametro('hora_extra', '50')
        valor_extra = moeda(
            extras * valor_hora * (Decimal('1') + adicional / Decimal('100'))
        )
        resultado.itens.append(_item(
            nomes, 'HORA_EXTRA', 'PROVENTO', valor_extra,
            referencia=f'{extras}h (+{adicional:.0f}%)',
            incide_inss=True, incide_irrf=True, incide_fgts=True,
        ))
    faltas = ponto['faltas'] or ZERO
    if faltas > 0:
        resultado.itens.append(_item(
            nomes, 'FALTA', 'DESCONTO', moeda(faltas * valor_hora),
            referencia=f'{faltas}h',
            incide_inss=True, incide_irrf=True, incide_fgts=True,
        ))

    # Benefícios ativos na competência (desconto do colaborador).
    beneficios = Beneficio.objects.filter(vinculo=vinculo, ativo=True).filter(
        Q(inicio__isnull=True) | Q(inicio__lte=ultimo),
        Q(fim__isnull=True) | Q(fim__gte=primeiro),
    )
    for beneficio in beneficios:
        codigo, desconto = _desconto_beneficio(beneficio, salario)
        if desconto > 0:
            item = _item(
                nomes, codigo, 'DESCONTO', desconto,
                referencia=beneficio.get_tipo_display(),
            )
            if beneficio.descricao:
                item.descricao = f'{item.descricao} — {beneficio.descricao}'
            resultado.itens.append(item)
    return _fechar_resultado(resultado, tabelas)


def _resultado_decimo_terceiro(folha, vinculo, tabelas, nomes) -> _ResultadoVinculo:
    ano, mes = folha.competencia_ano, folha.competencia_mes
    avos = _avos_no_ano(vinculo, ano, mes)
    total = moeda(vinculo.salario * Decimal(avos) / Decimal('12'))
    resultado = _ResultadoVinculo(vinculo=vinculo)
    if folha.tipo == FolhaMensal.Tipo.DECIMO_TERCEIRO_1:
        # 1ª parcela: 50% sem INSS/IRRF (FGTS incide).
        resultado.itens.append(_item(
            nomes, 'DECIMO_TERCEIRO', 'PROVENTO', moeda(total / Decimal('2')),
            referencia=f'1ª parcela — {avos}/12 avos',
            incide_fgts=True,
        ))
        return _fechar_resultado(resultado, tabelas)
    # 2ª parcela: provento integral, INSS/IRRF sobre o total, abate a 1ª.
    primeira = moeda(total / Decimal('2'))
    resultado.itens.append(_item(
        nomes, 'DECIMO_TERCEIRO', 'PROVENTO', total,
        referencia=f'{avos}/12 avos',
        incide_inss=True, incide_irrf=True, incide_fgts=True,
    ))
    resultado.itens.append(_item(
        nomes, 'ADIANTAMENTO', 'DESCONTO', primeira,
        referencia='1ª parcela já paga',
        incide_fgts=True,
    ))
    return _fechar_resultado(resultado, tabelas)


def _resultado_ferias(folha, vinculo, tabelas, nomes, ferias=None) -> _ResultadoVinculo:
    if ferias is None:
        ferias = (
            Ferias.objects.filter(
                vinculo=vinculo,
                status__in=[Ferias.Status.APROVADA, Ferias.Status.PROGRAMADA],
                inicio__year=folha.competencia_ano,
                inicio__month=folha.competencia_mes,
            ).order_by('inicio').first()
        )
    dias = ferias.dias if ferias else 30
    dias_abono = ferias.dias_abono if ferias else 0
    salario = vinculo.salario
    valor_ferias = moeda(salario * Decimal(dias) / Decimal('30'))
    valor_abono = moeda(salario * Decimal(dias_abono) / Decimal('30'))
    valor_terco = moeda((valor_ferias + valor_abono) / Decimal('3'))
    resultado = _ResultadoVinculo(vinculo=vinculo)
    resultado.itens.append(_item(
        nomes, 'FERIAS', 'PROVENTO', valor_ferias,
        referencia=f'{dias} dias',
        incide_inss=True, incide_irrf=True, incide_fgts=True,
    ))
    if valor_abono > 0:
        item = _item(
            nomes, 'FERIAS', 'PROVENTO', valor_abono,
            referencia=f'abono pecuniário {dias_abono} dias',
            incide_inss=True, incide_irrf=True, incide_fgts=True,
        )
        item.descricao = 'Abono pecuniário de férias'
        resultado.itens.append(item)
    resultado.itens.append(_item(
        nomes, 'TERCO_FERIAS', 'PROVENTO', valor_terco,
        referencia='1/3 constitucional',
        incide_inss=True, incide_irrf=True, incide_fgts=True,
    ))
    return _fechar_resultado(resultado, tabelas)


def _resultado_rescisao(folha, vinculo, tabelas, nomes) -> _ResultadoVinculo:
    """Rescisão gerencial simplificada (conferir TRCT oficial)."""
    salario = vinculo.salario
    demissao = vinculo.data_demissao or date(
        folha.competencia_ano, folha.competencia_mes, 1,
    )
    tipo = vinculo.tipo_rescisao or VinculoEmprego.TipoRescisao.SEM_JUSTA_CAUSA
    resultado = _ResultadoVinculo(vinculo=vinculo)

    # Saldo de salário do mês da demissão.
    saldo = moeda(salario * Decimal(demissao.day) / Decimal('30'))
    item = _item(
        nomes, 'SALARIO', 'PROVENTO', saldo,
        referencia=f'saldo {demissao.day}/30 dias',
        incide_inss=True, incide_irrf=True, incide_fgts=True,
    )
    item.descricao = 'Saldo de salário'
    resultado.itens.append(item)

    # Aviso prévio indenizado (não no pedido/com justa causa; acordo = metade).
    if tipo in (
        VinculoEmprego.TipoRescisao.SEM_JUSTA_CAUSA,
        VinculoEmprego.TipoRescisao.ACORDO,
    ):
        aviso = moeda(salario * Decimal(vinculo.aviso_previo_dias or 30) / Decimal('30'))
        if tipo == VinculoEmprego.TipoRescisao.ACORDO:
            aviso = moeda(aviso / Decimal('2'))
        resultado.itens.append(_item(
            nomes, 'AVISO_PREVIO', 'PROVENTO', aviso,
            referencia=f'{vinculo.aviso_previo_dias} dias indenizado',
            incide_fgts=True,
        ))

    # Férias vencidas (períodos completos não gozados) + proporcionais + 1/3.
    # Com justa causa perde proporcionais/13º proporcionais (gerencial).
    saldo_ferias_info = saldo_ferias(vinculo, ate=demissao)
    dias_vencidos = saldo_ferias_info['dias_vencidos']
    if dias_vencidos > 0:
        valor = moeda(salario * Decimal(dias_vencidos) / Decimal('30'))
        item = _item(
            nomes, 'FERIAS', 'PROVENTO', valor,
            referencia=f'vencidas {dias_vencidos} dias',
        )
        item.descricao = 'Férias vencidas indenizadas'
        resultado.itens.append(item)
        resultado.itens.append(_item(
            nomes, 'TERCO_FERIAS', 'PROVENTO', moeda(valor / Decimal('3')),
            referencia='1/3 férias vencidas',
        ))
    if tipo != VinculoEmprego.TipoRescisao.COM_JUSTA_CAUSA:
        avos_ferias = saldo_ferias_info['avos_proporcionais']
        if avos_ferias > 0:
            valor = moeda(salario * Decimal(avos_ferias) / Decimal('12'))
            item = _item(
                nomes, 'FERIAS', 'PROVENTO', valor,
                referencia=f'proporcionais {avos_ferias}/12 avos',
            )
            item.descricao = 'Férias proporcionais indenizadas'
            resultado.itens.append(item)
            resultado.itens.append(_item(
                nomes, 'TERCO_FERIAS', 'PROVENTO', moeda(valor / Decimal('3')),
                referencia='1/3 férias proporcionais',
            ))
        avos_13 = _avos_no_ano(vinculo, demissao.year, demissao.month)
        if avos_13 > 0:
            resultado.itens.append(_item(
                nomes, 'DECIMO_TERCEIRO', 'PROVENTO',
                moeda(salario * Decimal(avos_13) / Decimal('12')),
                referencia=f'proporcional {avos_13}/12 avos',
                incide_inss=True, incide_irrf=True, incide_fgts=True,
            ))

    # Multa do FGTS sobre saldo estimado (salário × 8% × meses de vínculo).
    if tipo in (
        VinculoEmprego.TipoRescisao.SEM_JUSTA_CAUSA,
        VinculoEmprego.TipoRescisao.ACORDO,
    ):
        meses_vinculo = max(_meses_completos(vinculo.data_admissao, demissao), 1)
        aliquota_fgts = D((tabelas.fgts.parametros if tabelas.fgts else {}).get('aliquota', '8'))
        saldo_estimado = moeda(
            salario * aliquota_fgts / Decimal('100') * Decimal(meses_vinculo)
        )
        percentual_multa = tabelas.parametro('multa_fgts', '40')
        if tipo == VinculoEmprego.TipoRescisao.ACORDO:
            percentual_multa = percentual_multa / Decimal('2')
        multa = moeda(saldo_estimado * percentual_multa / Decimal('100'))
        item = _item(
            nomes, 'FGTS', 'PROVENTO', multa,
            referencia=(
                f'multa {percentual_multa:.0f}% s/ saldo estimado '
                f'{saldo_estimado} ({meses_vinculo} meses)'
            ),
        )
        item.descricao = 'Multa rescisória do FGTS (estimada)'
        resultado.itens.append(item)
    return _fechar_resultado(resultado, tabelas)


def _resultado_adiantamento(folha, vinculo, tabelas, nomes) -> _ResultadoVinculo:
    percentual = tabelas.parametro('adiantamento_percentual', '40')
    resultado = _ResultadoVinculo(vinculo=vinculo)
    item = _item(
        nomes, 'ADIANTAMENTO', 'PROVENTO',
        moeda(vinculo.salario * percentual / Decimal('100')),
        referencia=f'{percentual:.0f}% do salário',
    )
    item.descricao = 'Adiantamento salarial'
    resultado.itens.append(item)
    return _fechar_resultado(resultado, tabelas)


def _vinculos_da_folha(folha: FolhaMensal, vinculo_id=None):
    qs = VinculoEmprego.objects.filter(empresa=folha.empresa).select_related(
        'colaborador', 'empresa',
    )
    if vinculo_id:
        return qs.filter(pk=vinculo_id)
    if folha.tipo == FolhaMensal.Tipo.RESCISAO:
        return qs.filter(
            status=VinculoEmprego.Status.DESLIGADO,
            data_demissao__year=folha.competencia_ano,
            data_demissao__month=folha.competencia_mes,
        )
    if folha.tipo == FolhaMensal.Tipo.FERIAS:
        ids = Ferias.objects.filter(
            vinculo__empresa=folha.empresa,
            status__in=[Ferias.Status.APROVADA, Ferias.Status.PROGRAMADA],
            inicio__year=folha.competencia_ano,
            inicio__month=folha.competencia_mes,
        ).values_list('vinculo_id', flat=True)
        return qs.filter(pk__in=list(ids))
    return qs.filter(status__in=[
        VinculoEmprego.Status.ATIVO,
        VinculoEmprego.Status.FERIAS,
        VinculoEmprego.Status.AFASTADO,
    ])


@transaction.atomic
def calcular_folha(folha: FolhaMensal, vinculo_id=None) -> FolhaMensal:
    """(Re)calcula holerites da folha. Idempotente; folha fechada não recalcula."""
    if folha.status == FolhaMensal.Status.FECHADA:
        raise FolhaError('Folha fechada não pode ser recalculada.')
    tabelas = _tabelas_da_competencia(folha.competencia_ano, folha.competencia_mes)
    nomes = _nomes_rubricas()
    vinculos = list(_vinculos_da_folha(folha, vinculo_id=vinculo_id))

    folha.holerites.all().delete()
    totais = dict.fromkeys(
        ['proventos', 'descontos', 'liquido', 'inss', 'irrf', 'fgts', 'encargos'],
        ZERO,
    )
    for vinculo in vinculos:
        if folha.tipo == FolhaMensal.Tipo.MENSAL:
            resultado = _resultado_mensal(folha, vinculo, tabelas, nomes)
        elif folha.tipo in (
            FolhaMensal.Tipo.DECIMO_TERCEIRO_1, FolhaMensal.Tipo.DECIMO_TERCEIRO_2,
        ):
            resultado = _resultado_decimo_terceiro(folha, vinculo, tabelas, nomes)
        elif folha.tipo == FolhaMensal.Tipo.FERIAS:
            resultado = _resultado_ferias(folha, vinculo, tabelas, nomes)
        elif folha.tipo == FolhaMensal.Tipo.RESCISAO:
            resultado = _resultado_rescisao(folha, vinculo, tabelas, nomes)
        elif folha.tipo == FolhaMensal.Tipo.ADIANTAMENTO:
            resultado = _resultado_adiantamento(folha, vinculo, tabelas, nomes)
        else:  # pragma: no cover - tipo novo sem cálculo
            raise FolhaError(f'Tipo de folha sem cálculo: {folha.tipo}')

        holerite = Holerite.objects.create(
            folha=folha,
            vinculo=vinculo,
            salario_base=vinculo.salario,
            base_inss=resultado.base_inss,
            base_irrf=resultado.base_irrf,
            base_fgts=resultado.base_fgts,
            total_proventos=resultado.total_proventos,
            total_descontos=resultado.total_descontos,
            liquido=resultado.liquido,
            inss=resultado.inss,
            irrf=resultado.irrf,
            fgts=resultado.fgts,
            encargos_patronais=resultado.encargos_patronais,
        )
        HoleriteItem.objects.bulk_create([
            HoleriteItem(
                holerite=holerite,
                rubrica_codigo=item.codigo,
                descricao=item.descricao,
                tipo=item.tipo,
                referencia=item.referencia,
                valor=item.valor,
            )
            for item in resultado.itens
        ])
        totais['proventos'] += resultado.total_proventos
        totais['descontos'] += resultado.total_descontos
        totais['liquido'] += resultado.liquido
        totais['inss'] += resultado.inss
        totais['irrf'] += resultado.irrf
        totais['fgts'] += resultado.fgts
        totais['encargos'] += resultado.encargos_patronais

    folha.total_proventos = moeda(totais['proventos'])
    folha.total_descontos = moeda(totais['descontos'])
    folha.total_liquido = moeda(totais['liquido'])
    folha.total_inss = moeda(totais['inss'])
    folha.total_irrf = moeda(totais['irrf'])
    folha.total_fgts = moeda(totais['fgts'])
    folha.total_encargos_patronais = moeda(totais['encargos'])
    folha.custo_total = moeda(
        folha.total_proventos + folha.total_fgts + folha.total_encargos_patronais
    )
    folha.status = FolhaMensal.Status.CALCULADA
    folha.save()
    if folha.tipo == FolhaMensal.Tipo.MENSAL:
        atualizar_provisoes(folha.empresa, folha.competencia_ano, folha.competencia_mes)
    return folha


@transaction.atomic
def atualizar_provisoes(empresa, ano: int, mes: int) -> list[ProvisaoRh]:
    """Provisão do mês: férias 1/12 + 1/3, 13º 1/12, encargos sobre ambas."""
    tabelas = _tabelas_da_competencia(ano, mes)
    vinculos = VinculoEmprego.objects.filter(
        empresa=empresa,
        status__in=[
            VinculoEmprego.Status.ATIVO,
            VinculoEmprego.Status.FERIAS,
            VinculoEmprego.Status.AFASTADO,
        ],
    ).exclude(tipo_contrato__in=list(calculo.CONTRATOS_SEM_ENCARGOS)).select_related('colaborador')
    detalhe_ferias, detalhe_13 = [], []
    total_ferias = total_13 = ZERO
    for vinculo in vinculos:
        ferias = moeda(vinculo.salario / Decimal('12') * Decimal('4') / Decimal('3'))
        decimo = moeda(vinculo.salario / Decimal('12'))
        total_ferias += ferias
        total_13 += decimo
        detalhe_ferias.append({
            'vinculo_id': vinculo.id,
            'colaborador': vinculo.colaborador.nome,
            'salario': str(vinculo.salario),
            'valor': str(ferias),
        })
        detalhe_13.append({
            'vinculo_id': vinculo.id,
            'colaborador': vinculo.colaborador.nome,
            'salario': str(vinculo.salario),
            'valor': str(decimo),
        })
    percentual_encargos = (
        tabelas.parametro('inss_patronal', '20')
        + tabelas.parametro('rat', '2')
        + tabelas.parametro('terceiros', '5.8')
        + D((tabelas.fgts.parametros if tabelas.fgts else {}).get('aliquota', '8'))
    )
    total_encargos = moeda(
        (total_ferias + total_13) * percentual_encargos / Decimal('100')
    )
    provisoes = []
    for tipo, valor, detalhe in (
        (ProvisaoRh.Tipo.FERIAS, moeda(total_ferias), {'vinculos': detalhe_ferias}),
        (ProvisaoRh.Tipo.DECIMO_TERCEIRO, moeda(total_13), {'vinculos': detalhe_13}),
        (
            ProvisaoRh.Tipo.ENCARGOS,
            total_encargos,
            {'percentual': str(percentual_encargos), 'base': str(moeda(total_ferias + total_13))},
        ),
    ):
        provisao, _criada = ProvisaoRh.objects.update_or_create(
            empresa=empresa, competencia_ano=ano, competencia_mes=mes, tipo=tipo,
            defaults={'valor': valor, 'detalhe': detalhe},
        )
        provisoes.append(provisao)
    return provisoes


# ---------------------------------------------------------------------------
# Fechamento + obrigações de conferência
# ---------------------------------------------------------------------------

def _mes_seguinte(ano: int, mes: int, dia: int) -> date:
    ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return date(ano, mes, min(dia, calendar.monthrange(ano, mes)[1]))


def _evento_conferencia(folha: FolhaMensal) -> dict:
    return {
        'competencia': folha.competencia,
        'empresa_id': folha.empresa_id,
        'folha_id': folha.id,
        'tipo_folha': folha.tipo,
        'totais': {
            'proventos': str(folha.total_proventos),
            'descontos': str(folha.total_descontos),
            'liquido': str(folha.total_liquido),
            'inss': str(folha.total_inss),
            'irrf': str(folha.total_irrf),
            'fgts': str(folha.total_fgts),
            'encargos_patronais': str(folha.total_encargos_patronais),
            'custo_total': str(folha.custo_total),
        },
        'vinculos': [
            {
                'vinculo_id': h.vinculo_id,
                'matricula': h.vinculo.matricula,
                'colaborador': h.vinculo.colaborador.nome,
                'base_inss': str(h.base_inss),
                'base_irrf': str(h.base_irrf),
                'base_fgts': str(h.base_fgts),
                'inss': str(h.inss),
                'irrf': str(h.irrf),
                'fgts': str(h.fgts),
                'liquido': str(h.liquido),
            }
            for h in folha.holerites.select_related('vinculo__colaborador')
        ],
        'aviso': 'Evento de conferência interna — nada foi transmitido. ' + AVISO_GERENCIAL,
    }


@transaction.atomic
def fechar_folha(folha: FolhaMensal, usuario=None) -> FolhaMensal:
    """Fecha a folha calculada e gera as obrigações da competência."""
    if folha.status == FolhaMensal.Status.FECHADA:
        return folha
    if folha.status != FolhaMensal.Status.CALCULADA:
        raise FolhaError('Calcule a folha antes de fechar.')
    folha.status = FolhaMensal.Status.FECHADA
    folha.fechada_em = timezone.now()
    folha.fechada_por = usuario if getattr(usuario, 'pk', None) else None
    folha.save(update_fields=['status', 'fechada_em', 'fechada_por', 'atualizado_em'])

    ano, mes = folha.competencia_ano, folha.competencia_mes
    evento = _evento_conferencia(folha)
    prazos = {
        ObrigacaoRh.Tipo.ESOCIAL_S1200: _mes_seguinte(ano, mes, 15),
        ObrigacaoRh.Tipo.ESOCIAL_S1210: _mes_seguinte(ano, mes, 15),
        ObrigacaoRh.Tipo.FGTS_DIGITAL: _mes_seguinte(ano, mes, 20),
        ObrigacaoRh.Tipo.DCTFWEB: _mes_seguinte(ano, mes, 15),
        ObrigacaoRh.Tipo.REINF_R4010: _mes_seguinte(ano, mes, 15),
    }
    # S-2299 só quando há desligamento na competência (prazo: demissão + 10 dias).
    desligamentos = VinculoEmprego.objects.filter(
        empresa=folha.empresa,
        data_demissao__year=ano,
        data_demissao__month=mes,
    )
    if folha.tipo == FolhaMensal.Tipo.RESCISAO or desligamentos.exists():
        ultima = desligamentos.order_by('-data_demissao').values_list(
            'data_demissao', flat=True,
        ).first()
        prazos[ObrigacaoRh.Tipo.ESOCIAL_S2299] = (
            (ultima + timedelta(days=10)) if ultima else _mes_seguinte(ano, mes, 15)
        )
    for tipo, prazo in prazos.items():
        obrigacao, criada = ObrigacaoRh.objects.get_or_create(
            empresa=folha.empresa, competencia_ano=ano, competencia_mes=mes,
            tipo=tipo,
            defaults={
                'prazo': prazo,
                'status': ObrigacaoRh.Status.GERADA,
                'evento_conferencia': evento,
                'observacao': 'Gerada no fechamento da folha — conferência, sem transmissão.',
            },
        )
        if not criada and obrigacao.status in (
            ObrigacaoRh.Status.PENDENTE, ObrigacaoRh.Status.GERADA,
        ):
            obrigacao.prazo = prazo
            obrigacao.evento_conferencia = evento
            obrigacao.status = ObrigacaoRh.Status.GERADA
            obrigacao.save(update_fields=[
                'prazo', 'evento_conferencia', 'status', 'atualizado_em',
            ])
    return folha


# ---------------------------------------------------------------------------
# Integração financeiro
# ---------------------------------------------------------------------------

def _exigir_fechada(folha: FolhaMensal, acao: str) -> None:
    if folha.status != FolhaMensal.Status.FECHADA:
        raise FolhaError(f'Feche a folha antes de {acao}.')


def gerar_titulos(folha: FolhaMensal, usuario=None) -> dict:
    """Títulos PAGAR idempotentes por número (líquido + guias)."""
    _exigir_fechada(folha, 'gerar títulos')
    from apps.financeiro.models import TituloFinanceiro

    ano, mes = folha.competencia_ano, folha.competencia_mes
    competencia = date(ano, mes, 1)
    vencimento_liquido = folha.data_pagamento or _mes_seguinte(ano, mes, 5)
    vencimento_guia = _mes_seguinte(ano, mes, 20)
    # Mensal usa o número canônico; férias/rescisão incluem tipo+folha para
    # não colidir com outra folha da mesma competência.
    prefixo = f'FOLHA-{ano}{mes:02d}-{folha.empresa_id}'
    if folha.tipo != FolhaMensal.Tipo.MENSAL:
        prefixo = f'{prefixo}-{folha.tipo}-{folha.id}'
    rotulo = f'Folha {folha.get_tipo_display()} {mes:02d}/{ano}'
    definicoes = [
        # sufixo, valor, vencimento, origem, tipo_lancamento, tipo_tributo, descrição
        ('LIQ', folha.total_liquido, vencimento_liquido,
         TituloFinanceiro.OrigemTipo.FOLHA_PAGAMENTO, 'DESPESA_OPERACIONAL', '',
         f'{rotulo} — líquido a pagar aos colaboradores'),
        ('INSS', folha.total_inss, vencimento_guia,
         TituloFinanceiro.OrigemTipo.ENCARGO_RH, 'TRIBUTO_IMPOSTO', 'INSS',
         f'{rotulo} — INSS dos empregados (guia)'),
        ('IRRF', folha.total_irrf, vencimento_guia,
         TituloFinanceiro.OrigemTipo.ENCARGO_RH, 'TRIBUTO_IMPOSTO', 'IR',
         f'{rotulo} — IRRF retido (guia)'),
        ('FGTS', folha.total_fgts, vencimento_guia,
         TituloFinanceiro.OrigemTipo.ENCARGO_RH, 'TRIBUTO_IMPOSTO', 'FGTS',
         f'{rotulo} — FGTS (guia)'),
        ('ENCARGOS', folha.total_encargos_patronais, vencimento_guia,
         TituloFinanceiro.OrigemTipo.ENCARGO_RH, 'TRIBUTO_IMPOSTO', 'INSS',
         f'{rotulo} — encargos patronais INSS/RAT/terceiros (guia)'),
    ]
    titulos, criados = [], 0
    with transaction.atomic():
        for sufixo, valor, vencimento, origem, tipo_lanc, tributo, descricao in definicoes:
            if valor <= 0:
                continue
            numero = f'{prefixo}-{sufixo}'
            titulo, criado = TituloFinanceiro.objects.get_or_create(
                empresa=folha.empresa,
                numero=numero,
                defaults={
                    'tipo': TituloFinanceiro.Tipo.PAGAR,
                    'descricao': descricao,
                    'competencia': competencia,
                    'tipo_lancamento': tipo_lanc,
                    'tipo_tributo': tributo,
                    'documento_origem': numero,
                    'origem_tipo': origem,
                    'origem_id': folha.id,
                    'origem_descricao': rotulo,
                    'origem_numero': numero,
                    'origem_data': competencia,
                    'data_emissao': timezone.localdate(),
                    'data_vencimento': vencimento,
                    'valor_original': valor,
                    'valor_aberto': valor,
                    'status': TituloFinanceiro.Status.EM_ABERTO,
                    'observacoes': AVISO_GERENCIAL,
                    'criado_por': usuario if getattr(usuario, 'pk', None) else None,
                },
            )
            if criado:
                criados += 1
            elif not titulo.cancelado and titulo.valor_baixado == 0:
                # Re-geração atualiza valor/vencimento de título ainda aberto.
                titulo.valor_original = valor
                titulo.valor_aberto = valor
                titulo.data_vencimento = vencimento
                titulo.descricao = descricao
                titulo.save(update_fields=[
                    'valor_original', 'valor_aberto', 'data_vencimento',
                    'descricao', 'atualizado_em',
                ])
            titulos.append({
                'id': titulo.id,
                'numero': titulo.numero,
                'descricao': titulo.descricao,
                'valor': str(titulo.valor_original),
                'data_vencimento': titulo.data_vencimento.isoformat(),
                'status': titulo.status,
                'criado': criado,
            })
    return {'titulos': titulos, 'criados': criados, 'total': len(titulos)}


# ---------------------------------------------------------------------------
# Integração contábil
# ---------------------------------------------------------------------------

# Contas padrão da folha (criadas analíticas se não existirem, no padrão do
# seed do M11; busca antes por código e depois por nome aproximado).
CONTAS_FOLHA = {
    'despesa_salarios': ('4.2.04.001', 'Despesas com Salários', 'D', ('salário', 'salario')),
    'despesa_encargos': ('4.2.04.002', 'Encargos Sociais sobre Folha', 'D', ('encargos sociais',)),
    'salarios_pagar': ('2.1.03.001', 'Salários a Pagar', 'C', ('salários a pagar', 'salarios a pagar')),
    'inss_recolher': ('2.1.03.002', 'INSS a Recolher', 'C', ('inss a recolher',)),
    'irrf_recolher': ('2.1.03.003', 'IRRF a Recolher', 'C', ('irrf a recolher', 'ir a recolher')),
    'fgts_recolher': ('2.1.03.004', 'FGTS a Recolher', 'C', ('fgts a recolher',)),
    'descontos_repassar': ('2.1.03.005', 'Descontos de Folha a Repassar', 'C', ('descontos de folha',)),
}


def _conta_folha(empresa, chave: str):
    from apps.contabil.models import PlanoConta

    codigo, nome, natureza, termos = CONTAS_FOLHA[chave]
    escopo = Q(empresa__isnull=True) | Q(empresa=empresa)
    conta = (
        PlanoConta.objects.filter(escopo, codigo=codigo, ativa=True)
        .order_by('empresa_id').first()
    )
    if conta is None:
        busca = Q()
        for termo in termos:
            busca |= Q(nome__icontains=termo)
        conta = (
            PlanoConta.objects.filter(escopo, busca, ativa=True, analitica=True)
            .order_by('codigo').first()
        )
    if conta is None:
        conta = PlanoConta.objects.create(
            empresa=empresa, codigo=codigo, nome=nome,
            natureza=natureza, analitica=True, ativa=True,
            tipo='Despesa' if natureza == 'D' else 'Passivo',
        )
    return conta


def gerar_lancamentos(folha: FolhaMensal, usuario=None) -> dict:
    """Lançamento contábil rascunho em partida dobrada, idempotente."""
    _exigir_fechada(folha, 'gerar lançamentos contábeis')
    from apps.contabil.models import LancamentoContabil, PartidaContabil

    outros_descontos = moeda(
        folha.total_descontos - folha.total_inss - folha.total_irrf
    )
    partidas_def = [
        # chave da conta, tipo D/C, valor, histórico
        ('despesa_salarios', 'D', folha.total_proventos, 'Proventos da folha'),
        ('despesa_encargos', 'D',
         moeda(folha.total_encargos_patronais + folha.total_fgts),
         'Encargos patronais + FGTS'),
        ('salarios_pagar', 'C', folha.total_liquido, 'Líquido a pagar'),
        ('inss_recolher', 'C',
         moeda(folha.total_inss + folha.total_encargos_patronais),
         'INSS empregado + patronal a recolher'),
        ('irrf_recolher', 'C', folha.total_irrf, 'IRRF retido a recolher'),
        ('fgts_recolher', 'C', folha.total_fgts, 'FGTS a recolher'),
        ('descontos_repassar', 'C', outros_descontos,
         'Descontos de benefícios/adiantamentos a repassar'),
    ]
    partidas_def = [p for p in partidas_def if p[2] > 0]
    total_debito = sum((v for _c, t, v, _h in partidas_def if t == 'D'), ZERO)
    total_credito = sum((v for _c, t, v, _h in partidas_def if t == 'C'), ZERO)
    if total_debito != total_credito:
        raise FolhaError(
            f'Partidas não fecham: débito {total_debito} x crédito {total_credito}.'
        )
    if not partidas_def:
        raise FolhaError('Folha sem valores para lançar.')

    referencia = f'FOLHA-{folha.id}'
    data_lancamento = date(
        folha.competencia_ano, folha.competencia_mes,
        calendar.monthrange(folha.competencia_ano, folha.competencia_mes)[1],
    )
    historico = (
        f'Folha {folha.get_tipo_display()} '
        f'{folha.competencia_mes:02d}/{folha.competencia_ano} — {folha.empresa}'
    )
    with transaction.atomic():
        lancamento, criado = LancamentoContabil.objects.get_or_create(
            empresa=folha.empresa,
            origem=LancamentoContabil.Origem.FOLHA_RH,
            referencia=referencia,
            defaults={
                'data': data_lancamento,
                'historico': historico,
                'status': LancamentoContabil.Status.RASCUNHO,
                'criado_por': usuario if getattr(usuario, 'pk', None) else None,
            },
        )
        atualizado = False
        if lancamento.status == LancamentoContabil.Status.RASCUNHO:
            lancamento.data = data_lancamento
            lancamento.historico = historico
            lancamento.save(update_fields=['data', 'historico', 'atualizado_em'])
            lancamento.partidas.all().delete()
            for chave, tipo, valor, historico_partida in partidas_def:
                PartidaContabil.objects.create(
                    lancamento=lancamento,
                    conta=_conta_folha(folha.empresa, chave),
                    tipo=tipo,
                    valor=valor,
                    historico=historico_partida,
                )
            atualizado = not criado
    return {
        'lancamento_id': lancamento.id,
        'numero': lancamento.numero,
        'status': lancamento.status,
        'origem': lancamento.origem,
        'referencia': lancamento.referencia,
        'valor_total': str(moeda(total_debito)),
        'criado': criado,
        'atualizado': atualizado,
        'partidas': [
            {
                'conta_codigo': p.conta.codigo,
                'conta_nome': p.conta.nome,
                'tipo': p.tipo,
                'valor': str(p.valor),
            }
            for p in lancamento.partidas.select_related('conta')
        ],
    }


# ---------------------------------------------------------------------------
# Saldo de férias e banco de horas
# ---------------------------------------------------------------------------

def _aniversario(inicio: date, anos: int) -> date:
    try:
        return inicio.replace(year=inicio.year + anos)
    except ValueError:  # 29/02
        return inicio.replace(year=inicio.year + anos, day=28)


def saldo_ferias(vinculo: VinculoEmprego, ate: date | None = None) -> dict:
    """Períodos aquisitivos, dias gozados/programados, saldo e concessivo."""
    ate = ate or vinculo.data_demissao or timezone.localdate()
    ferias_qs = Ferias.objects.filter(vinculo=vinculo).exclude(
        status=Ferias.Status.CANCELADA,
    )
    dias_gozados = ferias_qs.filter(status=Ferias.Status.GOZADA).aggregate(
        total=Sum('dias'),
    )['total'] or 0
    dias_programados = ferias_qs.filter(
        status__in=[Ferias.Status.PROGRAMADA, Ferias.Status.APROVADA],
    ).aggregate(total=Sum('dias'))['total'] or 0

    periodos = []
    dias_direito_vencidos = 0
    avos_proporcionais = 0
    ano = 0
    while True:
        inicio_periodo = _aniversario(vinculo.data_admissao, ano)
        fim_periodo = _aniversario(vinculo.data_admissao, ano + 1) - timedelta(days=1)
        if inicio_periodo > ate:
            break
        completo = fim_periodo <= ate
        if completo:
            dias_direito = 30
            dias_direito_vencidos += 30
        else:
            avos_proporcionais = min(_meses_completos(inicio_periodo, ate), 12)
            dias_direito = round(30 * avos_proporcionais / 12)
        concessivo_fim = _aniversario(vinculo.data_admissao, ano + 2) - timedelta(days=1)
        periodos.append({
            'aquisitivo_inicio': inicio_periodo.isoformat(),
            'aquisitivo_fim': fim_periodo.isoformat(),
            'completo': completo,
            'dias_direito': dias_direito,
            'concessivo_fim': concessivo_fim.isoformat(),
            'vencimento_concessivo': concessivo_fim.isoformat(),
            'saldo_dias': dias_direito if completo else 0,
            'vencido': completo and concessivo_fim < ate,
        })
        ano += 1
        if ano > 60:  # trava de segurança
            break

    dias_vencidos = max(dias_direito_vencidos - dias_gozados - dias_programados, 0)
    saldo = max(
        dias_direito_vencidos
        + round(30 * avos_proporcionais / 12)
        - dias_gozados
        - dias_programados,
        0,
    )
    return {
        'vinculo_id': vinculo.id,
        'periodos': periodos,
        'dias_gozados': dias_gozados,
        'dias_programados': dias_programados,
        'dias_vencidos': dias_vencidos,
        'avos_proporcionais': avos_proporcionais,
        'saldo_dias': saldo,
        'saldo_total': saldo,
    }


def banco_horas(vinculo: VinculoEmprego, ano: int, mes: int) -> dict:
    registros = RegistroPonto.objects.filter(
        vinculo=vinculo, data__year=ano, data__month=mes,
    )
    totais = registros.aggregate(
        trabalhadas=Sum('horas_trabalhadas'),
        extras=Sum('horas_extras'),
        faltas=Sum('horas_falta'),
    )
    extras = totais['extras'] or ZERO
    faltas = totais['faltas'] or ZERO
    return {
        'vinculo_id': vinculo.id,
        'ano': ano,
        'mes': mes,
        'registros': registros.count(),
        'horas_trabalhadas': str(moeda(totais['trabalhadas'] or ZERO)),
        'horas_extras': str(moeda(extras)),
        'horas_falta': str(moeda(faltas)),
        'saldo_horas': str(moeda(extras - faltas)),
    }
