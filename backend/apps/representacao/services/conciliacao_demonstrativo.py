"""Conciliação do demonstrativo da representada × apuração (item 5).

A representada manda o demonstrativo dela (CSV colado/importado:
referência; base; comissão). Conferimos linha a linha contra os
lançamentos do fechamento e apontamos divergências: valor diferente,
linha que só existe no demonstrativo e lançamento que a representada
não incluiu. Nada é alterado na apuração.
"""

from __future__ import annotations

import csv
import io
import re
from decimal import Decimal, InvalidOperation

TOLERANCIA = Decimal('0.01')


def _dec(valor) -> Decimal:
    if valor is None or valor == '':
        return Decimal('0')
    texto = str(valor).strip().replace('R$', '').strip()
    # Formato brasileiro 1.234,56 ou simples 1234.56
    if ',' in texto:
        texto = texto.replace('.', '').replace(',', '.')
    try:
        return Decimal(texto)
    except InvalidOperation:
        return Decimal('0')


def _chave(ref: str) -> str:
    return re.sub(r'[^A-Z0-9]', '', (ref or '').upper())


def parse_demonstrativo_csv(conteudo: str) -> list[dict]:
    """Lê CSV/TSV colado: referência, base e comissão (cabeçalho opcional)."""
    linhas = []
    texto = (conteudo or '').strip()
    if not texto:
        return linhas
    delimitador = ';' if ';' in texto.splitlines()[0] else ('\t' if '\t' in texto else ',')
    leitor = csv.reader(io.StringIO(texto), delimiter=delimitador)
    for i, cols in enumerate(leitor):
        cols = [c.strip() for c in cols]
        if not any(cols):
            continue
        if i == 0 and any(p in ' '.join(cols).lower() for p in ('refer', 'pedido', 'documento', 'comiss')):
            continue  # cabeçalho
        referencia = cols[0]
        base = _dec(cols[1]) if len(cols) > 1 else Decimal('0')
        comissao = _dec(cols[2]) if len(cols) > 2 else base
        if len(cols) == 2:
            base, comissao = Decimal('0'), _dec(cols[1])
        linhas.append(
            {'referencia': referencia, 'base': str(base), 'comissao': str(comissao)}
        )
    return linhas


def _referencias_lancamento(lanc) -> list[str]:
    refs = []
    if lanc.pedido_id and lanc.pedido:
        refs += [lanc.pedido.numero, lanc.pedido.numero_pedido_representada,
                 lanc.pedido.numero_pedido_cliente]
    if lanc.documento_id and lanc.documento:
        doc = lanc.documento
        refs += [getattr(doc, 'numero', ''), getattr(doc, 'chave_acesso', '')]
    refs.append(str(lanc.id))
    return [r for r in refs if r]


def conciliar_demonstrativo(fechamento, linhas_demonstrativo: list[dict]) -> dict:
    itens = list(
        fechamento.itens.filter(ativo=True).select_related(
            'lancamento', 'lancamento__pedido', 'lancamento__documento'
        )
    )
    por_chave: dict[str, object] = {}
    for item in itens:
        for ref in _referencias_lancamento(item.lancamento):
            por_chave.setdefault(_chave(ref), item)

    conferidas = []
    vistos = set()
    total_demonstrativo = Decimal('0')
    for linha in linhas_demonstrativo:
        ref = str(linha.get('referencia') or '')
        comissao_dem = _dec(linha.get('comissao'))
        base_dem = _dec(linha.get('base'))
        total_demonstrativo += comissao_dem
        item = por_chave.get(_chave(ref))
        if item is None:
            conferidas.append({
                'referencia': ref, 'situacao': 'SO_NO_DEMONSTRATIVO',
                'base_demonstrativo': str(base_dem),
                'comissao_demonstrativo': str(comissao_dem),
                'base_apurada': None, 'comissao_apurada': None,
                'diferenca': str(comissao_dem),
            })
            continue
        vistos.add(item.id)
        comissao_ap = Decimal(str(item.valor_comissao_snapshot)) * Decimal(
            str(item.lancamento.sinal or 1)
        )
        diferenca = comissao_dem - comissao_ap
        conferidas.append({
            'referencia': ref,
            'situacao': 'CONFERE' if abs(diferenca) <= TOLERANCIA else 'VALOR_DIFERENTE',
            'base_demonstrativo': str(base_dem),
            'comissao_demonstrativo': str(comissao_dem),
            'base_apurada': str(item.valor_base_snapshot),
            'comissao_apurada': str(comissao_ap),
            'diferenca': str(diferenca),
            'lancamento_id': item.lancamento_id,
            'pedido_id': item.lancamento.pedido_id,
        })

    for item in itens:
        if item.id in vistos:
            continue
        comissao_ap = Decimal(str(item.valor_comissao_snapshot)) * Decimal(
            str(item.lancamento.sinal or 1)
        )
        refs = _referencias_lancamento(item.lancamento)
        conferidas.append({
            'referencia': refs[0] if refs else str(item.lancamento_id),
            'situacao': 'FALTA_NO_DEMONSTRATIVO',
            'base_demonstrativo': None, 'comissao_demonstrativo': None,
            'base_apurada': str(item.valor_base_snapshot),
            'comissao_apurada': str(comissao_ap),
            'diferenca': str(-comissao_ap),
            'lancamento_id': item.lancamento_id,
            'pedido_id': item.lancamento.pedido_id,
        })

    total_apurado = Decimal(str(fechamento.valor_liquido_comissao or 0))
    divergencias = [c for c in conferidas if c['situacao'] != 'CONFERE']
    return {
        'linhas': conferidas,
        'resumo': {
            'total_demonstrativo': str(total_demonstrativo),
            'total_apurado': str(total_apurado),
            'diferenca_total': str(total_demonstrativo - total_apurado),
            'linhas_conferem': len(conferidas) - len(divergencias),
            'divergencias': len(divergencias),
            'valor_diferente': sum(1 for c in divergencias if c['situacao'] == 'VALOR_DIFERENTE'),
            'so_no_demonstrativo': sum(1 for c in divergencias if c['situacao'] == 'SO_NO_DEMONSTRATIVO'),
            'falta_no_demonstrativo': sum(1 for c in divergencias if c['situacao'] == 'FALTA_NO_DEMONSTRATIVO'),
        },
    }
