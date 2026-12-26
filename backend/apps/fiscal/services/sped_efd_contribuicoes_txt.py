"""Arquivo de conferência EFD Contribuições (PIS/COFINS) — NÃO transmitido.

Gera TXT estrutural a partir de ApuracaoFiscal FECHADA, no mesmo espírito
da prévia EFD ICMS/IPI: serve para o contador conferir débitos, créditos
e saldos de PIS/COFINS do período. Não é arquivo oficial para entrega no
PVA; nada é transmitido pelo sistema.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from apps.apuracao_fiscal.models import ApuracaoFiscal, ApuracaoItem
from apps.apuracao_fiscal.services.fechamento import ApuracaoFiscalError


def _pipe(*campos: Any) -> str:
    parts = ['' if c is None else str(c) for c in campos]
    return '|' + '|'.join(parts) + '|'


def _d(v: Any) -> str:
    try:
        return f'{Decimal(str(v or 0)).quantize(Decimal("0.01"))}'
    except Exception:
        return '0.00'


def _dec(v: Any) -> Decimal:
    try:
        return Decimal(str(v or 0))
    except Exception:
        return Decimal('0')


def _date_br(d: date | str | None) -> str:
    if d is None:
        return ''
    if isinstance(d, date):
        return d.strftime('%d%m%Y')
    s = str(d)[:10]
    try:
        y, m, day = s.split('-')
        return f'{day}{m}{y}'
    except Exception:
        return s.replace('-', '')


def _cnpj_digits(val: Any) -> str:
    return ''.join(c for c in str(val or '') if c.isdigit())[:14]


def nome_arquivo_efd_contribuicoes(apuracao: ApuracaoFiscal) -> str:
    cnpj = _cnpj_digits(apuracao.empresa.cnpj) or 'sem-cnpj'
    return (
        f'efd-contribuicoes-conferencia-{cnpj}-'
        f'{apuracao.data_inicio:%Y%m%d}-{apuracao.data_fim:%Y%m%d}.txt'
    )


def gerar_efd_contribuicoes_conferencia_txt(apuracao: ApuracaoFiscal) -> str:
    """Monta o TXT de conferência. Exige apuração FECHADA."""
    if apuracao.status != ApuracaoFiscal.Status.FECHADO:
        raise ApuracaoFiscalError(
            'EFD Contribuições de conferência só pode ser gerada para apuração FECHADA.',
            codigo='APURACAO_NAO_FECHADA_EFD_CONTRIBUICOES',
        )

    emp = apuracao.empresa
    di, df = apuracao.data_inicio, apuracao.data_fim
    cnpj = _cnpj_digits(emp.cnpj)
    nome = (emp.razao_social or '')[:100]
    uf = (emp.uf or 'SP').upper()[:2]

    pis_debito, pis_credito = _dec(apuracao.pis_debito), _dec(apuracao.pis_credito)
    cof_debito, cof_credito = _dec(apuracao.cofins_debito), _dec(apuracao.cofins_credito)
    pis_saldo = pis_debito - pis_credito
    cof_saldo = cof_debito - cof_credito

    linhas: list[str] = [
        '# EFD CONTRIBUICOES — ARQUIVO DE CONFERENCIA (NAO OFICIAL, NAO TRANSMITIDO)',
        f'# Apuracao id={apuracao.id} empresa={cnpj} periodo={di}/{df}',
        '# Conferir no PVA com o contador antes de qualquer entrega.',
    ]
    # Bloco 0 — abertura e identificação do estabelecimento
    linhas.append(_pipe('0000', '006', '0', '', '', _date_br(di), _date_br(df), nome, cnpj, uf, '', '3550308', '', ''))
    linhas.append(_pipe('0001', '0'))
    linhas.append(_pipe('0110', '2', '2', '1', '1'))
    linhas.append(_pipe('0140', '1', nome, cnpj, uf, '', '3550308', '', ''))
    linhas.append(_pipe('0990', '5'))

    # Bloco C — documentos (resumo por agrupamento persistido da apuração)
    itens = list(ApuracaoItem.objects.filter(apuracao=apuracao).order_by('id')[:500])
    bloco_c: list[str] = [_pipe('C001', '0' if itens else '1')]
    if itens:
        bloco_c.append(_pipe('C010', cnpj, '2'))
        for i, it in enumerate(itens, start=1):
            bloco_c.append(
                _pipe(
                    'C100', '1', '0', '', '55', '00', '', str(i),
                    _date_br(di), _date_br(di), _d(it.valor_produtos), '0',
                    '0.00', '0.00', _d(it.valor_produtos), '9', '0.00',
                    _d(it.valor_pis), _d(it.valor_cofins),
                )
            )
            bloco_c.append(
                _pipe(
                    'C170', str(i), (it.chave or it.cfop or f'ITEM{i}')[:60], '',
                    _d(it.quantidade_itens or 1), 'UN', _d(it.valor_produtos),
                    '0.00', '0', (it.cst_icms or '00')[:3], (it.cfop or '5102')[:4],
                    '', _d(it.base_icms), '0.00', _d(it.valor_icms),
                    (it.cst_pis or '01')[:2], _d(it.base_pis), '0.00', _d(it.valor_pis),
                    (it.cst_cofins or '01')[:2], _d(it.base_cofins), '0.00', _d(it.valor_cofins),
                )
            )
    bloco_c.append(_pipe('C990', str(len(bloco_c) + 1)))
    linhas.extend(bloco_c)

    # Bloco M — apuração PIS (M200) e COFINS (M600)
    bloco_m: list[str] = [_pipe('M001', '0')]
    bloco_m.append(
        _pipe(
            'M200', _d(pis_debito), '0.00', '0.00', '0.00', _d(pis_credito),
            '0.00', '0.00', '0.00', _d(max(pis_saldo, Decimal('0'))),
            _d(max(-pis_saldo, Decimal('0'))),
        )
    )
    bloco_m.append(
        _pipe(
            'M600', _d(cof_debito), '0.00', '0.00', '0.00', _d(cof_credito),
            '0.00', '0.00', '0.00', _d(max(cof_saldo, Decimal('0'))),
            _d(max(-cof_saldo, Decimal('0'))),
        )
    )
    bloco_m.append(_pipe('M990', str(len(bloco_m) + 1)))
    linhas.extend(bloco_m)

    # Blocos sem movimento + encerramento
    for reg in ('A001', 'D001', 'F001', 'I001', 'P001', '1001'):
        linhas.append(_pipe(reg, '1'))
        linhas.append(_pipe(reg[0] + '990' if reg != '1001' else '1990', '2'))
    linhas.append(_pipe('9001', '0'))
    total = len(linhas) + 2  # +9990 +9999 (sem contar comentários '#')
    linhas.append(_pipe('9990', str(total)))
    linhas.append(_pipe('9999', str(total)))
    return '\n'.join(linhas) + '\n'
