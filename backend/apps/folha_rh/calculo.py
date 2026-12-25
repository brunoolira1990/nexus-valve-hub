"""Cálculo puro da folha (sem Django): INSS, IRRF e FGTS parametrizados.

As tabelas são dados (``TabelaLegal.faixas``/``parametros`` em JSON), nunca
constantes mágicas no cálculo: as funções recebem a tabela vigente e só
usam os padrões 2025 abaixo quando nenhuma tabela é informada (fallback
para uso isolado/testes). Percentuais são expressos em % (7.5 = 7,5%).

Aviso: cálculo gerencial. Conferir a tabela vigente antes de recolher
qualquer guia — os valores aqui não substituem eSocial/DCTFWeb oficiais.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

CENTAVO = Decimal('0.01')
ZERO = Decimal('0')


def D(valor) -> Decimal:
    """Converte int/float/str/Decimal/None para Decimal (None = 0)."""
    if valor is None:
        return ZERO
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


def moeda(valor) -> Decimal:
    """Arredonda para centavos (meio para cima, padrão de folha)."""
    return D(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Tabelas padrão 2025 (seed da TabelaLegal; vigência desde 2025-01-01)
# ---------------------------------------------------------------------------

OBSERVACAO_TABELA = 'conferir tabela vigente — cálculo gerencial'

TABELAS_PADRAO: dict[str, dict] = {
    'INSS': {
        'faixas': [
            {'ate': '1518.00', 'aliquota': '7.5'},
            {'ate': '2793.88', 'aliquota': '9'},
            {'ate': '4190.83', 'aliquota': '12'},
            {'ate': '8157.41', 'aliquota': '14'},
        ],
        'parametros': {},
    },
    'IRRF': {
        'faixas': [
            {'ate': '2428.80', 'aliquota': '0', 'deducao': '0'},
            {'ate': '2826.65', 'aliquota': '7.5', 'deducao': '182.16'},
            {'ate': '3751.05', 'aliquota': '15', 'deducao': '394.16'},
            {'ate': '4664.68', 'aliquota': '22.5', 'deducao': '675.49'},
            {'ate': None, 'aliquota': '27.5', 'deducao': '908.73'},
        ],
        'parametros': {
            'dependente': '189.59',
            'desconto_simplificado': '607.20',
        },
    },
    'FGTS': {
        'faixas': [],
        'parametros': {'aliquota': '8', 'aprendiz': '2'},
    },
    'PARAMETROS': {
        'faixas': [],
        'parametros': {
            'inss_patronal': '20',
            'rat': '2',
            'terceiros': '5.8',
            'multa_fgts': '40',
            'hora_extra': '50',
            'adicional_noturno': '20',
            'adiantamento_percentual': '40',
        },
    },
}


def _faixas_parametros(tabela, tipo: str) -> tuple[list, dict]:
    """Aceita TabelaLegal, dict {'faixas':..., 'parametros':...} ou None."""
    if tabela is None:
        padrao = TABELAS_PADRAO[tipo]
        return list(padrao['faixas']), dict(padrao['parametros'])
    if isinstance(tabela, dict):
        return list(tabela.get('faixas') or []), dict(tabela.get('parametros') or {})
    return list(getattr(tabela, 'faixas', None) or []), dict(
        getattr(tabela, 'parametros', None) or {}
    )


def parametro(tabela, nome: str, padrao='0') -> Decimal:
    _faixas, parametros = _faixas_parametros(tabela, 'PARAMETROS')
    return D(parametros.get(nome, padrao))


# ---------------------------------------------------------------------------
# INSS progressivo (por faixas, com teto na última faixa)
# ---------------------------------------------------------------------------

def inss(base, tabela=None) -> Decimal:
    """INSS do empregado: alíquota de cada faixa só sobre a fatia nela."""
    base = D(base)
    if base <= 0:
        return Decimal('0.00')
    faixas, _ = _faixas_parametros(tabela, 'INSS')
    total = ZERO
    piso = ZERO
    for faixa in faixas:
        teto = faixa.get('ate')
        teto = D(teto) if teto is not None else None
        aliquota = D(faixa.get('aliquota')) / Decimal('100')
        if teto is None:
            fatia = base - piso
        else:
            fatia = min(base, teto) - piso
        if fatia > 0:
            total += fatia * aliquota
        if teto is None or base <= teto:
            break
        piso = teto
    return moeda(total)


def teto_inss(tabela=None) -> Decimal | None:
    faixas, _ = _faixas_parametros(tabela, 'INSS')
    if not faixas:
        return None
    ultimo = faixas[-1].get('ate')
    return D(ultimo) if ultimo is not None else None


# ---------------------------------------------------------------------------
# IRRF (deduções legais x desconto simplificado, vale o menor imposto)
# ---------------------------------------------------------------------------

def _irrf_sobre_base(base_calculo: Decimal, faixas: list) -> Decimal:
    if base_calculo <= 0:
        return Decimal('0.00')
    for faixa in faixas:
        teto = faixa.get('ate')
        if teto is None or base_calculo <= D(teto):
            imposto = (
                base_calculo * D(faixa.get('aliquota')) / Decimal('100')
                - D(faixa.get('deducao'))
            )
            return moeda(max(imposto, ZERO))
    return Decimal('0.00')


def irrf(
    base,
    dependentes: int = 0,
    tabela=None,
    usar_simplificado: bool = True,
    inss_desconto=ZERO,
) -> Decimal:
    """IRRF sobre ``base`` (proventos tributáveis do mês).

    Base legal = base − INSS − dependentes × valor do dependente.
    Com ``usar_simplificado``, compara com base − desconto simplificado
    (sem INSS/dependentes) e cobra o MENOR dos dois, como manda a regra
    do desconto simplificado mensal.
    """
    base = D(base)
    if base <= 0:
        return Decimal('0.00')
    faixas, parametros = _faixas_parametros(tabela, 'IRRF')
    valor_dependente = D(parametros.get('dependente', '189.59'))
    base_legal = base - D(inss_desconto) - valor_dependente * int(dependentes or 0)
    imposto = _irrf_sobre_base(base_legal, faixas)
    if usar_simplificado:
        simplificado = D(parametros.get('desconto_simplificado', '607.20'))
        if simplificado > 0:
            imposto_simplificado = _irrf_sobre_base(base - simplificado, faixas)
            imposto = min(imposto, imposto_simplificado)
    return imposto


# ---------------------------------------------------------------------------
# FGTS
# ---------------------------------------------------------------------------

# Contratos sem FGTS/INSS/IRRF em folha (PJ/autônomo recolhem por fora;
# estágio tem bolsa, sem encargos trabalhistas).
CONTRATOS_SEM_ENCARGOS = {'PJ', 'AUTONOMO', 'ESTAGIO'}


def fgts(base, tipo_contrato: str = 'CLT', tabela=None, aprendiz: bool = False) -> Decimal:
    """FGTS do mês (depósito do empregador, não desconta do empregado)."""
    base = D(base)
    if base <= 0 or (tipo_contrato or 'CLT').upper() in CONTRATOS_SEM_ENCARGOS:
        return Decimal('0.00')
    _faixas, parametros = _faixas_parametros(tabela, 'FGTS')
    chave = 'aprendiz' if aprendiz else 'aliquota'
    aliquota = D(parametros.get(chave, '2' if aprendiz else '8'))
    return moeda(base * aliquota / Decimal('100'))


def encargos_patronais(base, tabela_parametros=None, tipo_contrato: str = 'CLT') -> Decimal:
    """INSS patronal + RAT + terceiros sobre a base (parâmetros editáveis)."""
    base = D(base)
    if base <= 0 or (tipo_contrato or 'CLT').upper() in CONTRATOS_SEM_ENCARGOS:
        return Decimal('0.00')
    _faixas, parametros = _faixas_parametros(tabela_parametros, 'PARAMETROS')
    percentual = (
        D(parametros.get('inss_patronal', '20'))
        + D(parametros.get('rat', '2'))
        + D(parametros.get('terceiros', '5.8'))
    )
    return moeda(base * percentual / Decimal('100'))
