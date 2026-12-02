"""Material de produto: rótulos de exibição e valores canônicos persistidos."""

from __future__ import annotations

from apps.produtos.descricao_norm import normalizar_descricao_produto

# Valor persistido (uppercase sem acento) → rótulo de exibição
MATERIAL_CANONICO_PARA_LABEL: dict[str, str] = {
    'ACO CARBONO': 'Aço Carbono',
    'ACO INOXIDAVEL': 'Aço Inoxidável',
    'ACO LIGA': 'Aço Liga',
    'FERRO FUNDIDO': 'Ferro Fundido',
    'BRONZE': 'Bronze',
    'LATAO': 'Latão',
}

# Rótulos aceitos no formulário (frontend MATERIAIS)
MATERIAL_LABELS_FORM: tuple[str, ...] = tuple(MATERIAL_CANONICO_PARA_LABEL.values())

_LABEL_PARA_CANONICO: dict[str, str] = {
    label.upper(): canon for canon, label in MATERIAL_CANONICO_PARA_LABEL.items()
}
_LABEL_PARA_CANONICO.update({canon: canon for canon in MATERIAL_CANONICO_PARA_LABEL})


_PREFIXOS_MATERIAL_LABEL: tuple[tuple[str, str], ...] = (
    ('ACO INOXIDAVEL', 'Aço Inoxidável'),
    ('ACO CARBONO', 'Aço Carbono'),
    ('ACO INOX', 'Aço Inox'),
    ('ACO LIGA', 'Aço Liga'),
    ('FERRO FUNDIDO', 'Ferro Fundido'),
    ('BRONZE', 'Bronze'),
    ('LATAO', 'Latão'),
)


def _formatar_sufixo_material(sufixo: str) -> str:
    """Preserva siglas/ligas técnicas (A105, 316L, WCB, CF8M, GG25) sem corrompê-las."""
    s = (sufixo or '').strip()
    if not s:
        return ''
    if not s.isupper():
        return s
    partes: list[str] = []
    for tok in s.split():
        # Siglas curtas ou códigos com dígitos/hífen/barra permanecem em caixa alta.
        if len(tok) <= 4 or any(ch.isdigit() or ch in '-/' for ch in tok):
            partes.append(tok)
        else:
            partes.append(tok.title())
    return ' '.join(partes)


def material_label_de_valor(valor: str | None) -> str:
    """Rótulo amigável para listagem/detalhe; preserva ligas específicas (ex.: A105, 316L)."""
    bruto = (valor or '').strip()
    if not bruto:
        return ''
    chave = normalizar_descricao_produto(bruto)
    if chave in MATERIAL_CANONICO_PARA_LABEL:
        return MATERIAL_CANONICO_PARA_LABEL[chave]
    for canon, label in MATERIAL_CANONICO_PARA_LABEL.items():
        if normalizar_descricao_produto(label) == chave:
            return label
    for prefixo, label in _PREFIXOS_MATERIAL_LABEL:
        if chave == prefixo:
            return label
        if chave.startswith(f'{prefixo} '):
            resto = chave[len(prefixo) :].strip()
            sufixo_fmt = _formatar_sufixo_material(resto)
            return f'{label} {sufixo_fmt}'.strip() if sufixo_fmt else label
    if bruto.isupper() and len(bruto) > 2:
        return _formatar_sufixo_material(bruto)
    return bruto


def material_valor_para_form(valor: str | None) -> str:
    """Valor inicial do select (deve coincidir com MATERIAIS do frontend)."""
    label = material_label_de_valor(valor)
    if label in MATERIAL_LABELS_FORM:
        return label
    bruto = (valor or '').strip()
    if bruto in MATERIAL_LABELS_FORM:
        return bruto
    return label or bruto


def material_canonico_de_entrada(valor: str | None) -> str:
    """Normaliza entrada da API/formulário para persistência (uppercase sem acento)."""
    bruto = (valor or '').strip()
    if not bruto:
        return ''
    chave = normalizar_descricao_produto(bruto)
    if chave in _LABEL_PARA_CANONICO:
        return _LABEL_PARA_CANONICO[chave]
    for label in MATERIAL_LABELS_FORM:
        if normalizar_descricao_produto(label) == chave:
            return _LABEL_PARA_CANONICO[label.upper()]
    return chave
