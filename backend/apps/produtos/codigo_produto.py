"""Montagem de código e descrição para produtos com regra por família."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apps.produtos.models import FamiliaProduto, Polegada, Produto, RoscaConexao, ScheduleEspessura


def _normalize_spaces(text: str) -> str:
    return re.sub(r'\s+', ' ', (text or '').strip())


# Limite fiscal de <xProd> no XSD NF-e 4.00 (NT 2026.010 §3).
# O truncamento [:120] em apps/fiscal/nfe_saida_xml_nfelib.py permanece como
# rede de segurança na serialização XML; esta guarda atua na origem (cadastro).
LIMITE_DESCRICAO_XPROD = 120
ALERTA_DESCRICAO_XPROD = 100


class DescricaoExcedeLimiteXProdError(ValueError):
    """Bloqueio quando a descrição final ultrapassa 120 caracteres de <xProd>."""

    def __init__(self, descricao: str, *, limite: int = LIMITE_DESCRICAO_XPROD):
        texto = (descricao or '').strip()
        self.descricao = texto
        self.tamanho = len(texto)
        self.limite = limite
        self.mensagem = (
            f'Descrição excede {limite} chars do <xProd> ({self.tamanho}/{limite}); '
            'reduza atributos ou use infAdProd.'
        )
        super().__init__(self.mensagem)


def analisar_limite_descricao_xprod(descricao: str | None) -> dict[str, object]:
    """Avalia contagem e faixa fiscal (<=100 ok, 101..120 aviso, >120 bloqueio)."""
    texto = (descricao or '').strip()
    tamanho = len(texto)
    contagem = f'{tamanho}/{LIMITE_DESCRICAO_XPROD}'
    if tamanho > LIMITE_DESCRICAO_XPROD:
        return {
            'tamanho': tamanho,
            'limite': LIMITE_DESCRICAO_XPROD,
            'contagem': contagem,
            'nivel': 'bloqueio',
            'excede_limite': True,
            'mensagem': (
                f'Descrição excede {LIMITE_DESCRICAO_XPROD} chars do <xProd> ({contagem}); '
                'reduza atributos ou use infAdProd.'
            ),
        }
    if tamanho > ALERTA_DESCRICAO_XPROD:
        return {
            'tamanho': tamanho,
            'limite': LIMITE_DESCRICAO_XPROD,
            'contagem': contagem,
            'nivel': 'aviso',
            'excede_limite': False,
            'mensagem': (
                f'Descrição próxima do limite fiscal de {LIMITE_DESCRICAO_XPROD} chars '
                f'do <xProd> ({contagem}).'
            ),
        }
    return {
        'tamanho': tamanho,
        'limite': LIMITE_DESCRICAO_XPROD,
        'contagem': contagem,
        'nivel': 'ok',
        'excede_limite': False,
        'mensagem': '',
    }


def validar_limite_descricao_xprod(descricao: str | None) -> str:
    """Bloqueia descrições >120 chars na origem (nunca trunca silenciosamente)."""
    texto = (descricao or '').strip()
    if len(texto) > LIMITE_DESCRICAO_XPROD:
        raise DescricaoExcedeLimiteXProdError(texto)
    return texto


# Normalização ortográfica centralizada aplicada no molde (após uppercase/sem acento).
_CORRECOES_ORTOGRAFICAS_MOLDE: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r'\b(?:GAVALNIZADO|GALVANISADO|GALVANIADO|GAVANIZADO)\b'), 'GALVANIZADO'),
    (re.compile(r'\b(?:GAVALNIZADA|GALVANISADA|GALVANIADA|GAVANIZADA)\b'), 'GALVANIZADA'),
    (re.compile(r'\b(?:CONCETRICA|CONCENCTRICA|CONCENTICA)\b'), 'CONCENTRICA'),
    (re.compile(r'\b(?:CONCETRICO|CONCENCTRICO|CONCENTICO)\b'), 'CONCENTRICO'),
    (re.compile(r'\b(?:EXENTRICA|EXCETRICA|ESCENTRICA|EXCENCTRICA|EXCENTICA|EXECENTRICA)\b'), 'EXCENTRICA'),
    (re.compile(r'\b(?:EXENTRICO|EXCETRICO|ESCENTRICO|EXCENCTRICO|EXCENTICO|EXECENTRICO)\b'), 'EXCENTRICO'),
    (re.compile(r'\bESTREMIDADE\b'), 'EXTREMIDADE'),
    (re.compile(r'\bESTREMIDADES\b'), 'EXTREMIDADES'),
    (re.compile(r'\bFORJADDO\b'), 'FORJADO'),
    (re.compile(r'\bNIPEL\b'), 'NIPLE'),
    (re.compile(r'\b(?:REDUCCAO|REDUCAOO)\b'), 'REDUCAO'),
    (re.compile(r'\bSEXTAVDO\b'), 'SEXTAVADO'),
    (re.compile(r'\bSEXTAVDA\b'), 'SEXTAVADA'),
    (re.compile(r'\bCARBONNO\b'), 'CARBONO'),
)

LIMITE_COMPLEMENTO_INF_AD_PROD = 500
SEPARADOR_COMPLEMENTO_MOLDE = '||'


def separar_base_e_complemento_molde(texto: str | None) -> tuple[str, str]:
    """Separa opcionalmente ``descricao_base`` em (base para <xProd>, complemento para infAdProd) via ``||``."""
    raw = (texto or '').strip()
    if not raw:
        return '', ''
    if SEPARADOR_COMPLEMENTO_MOLDE not in raw:
        return raw, ''
    base, complemento = raw.split(SEPARADOR_COMPLEMENTO_MOLDE, 1)
    return base.strip(), complemento.strip()


def corrigir_ortografia_descricao_molde(texto: str | None) -> str:
    """Normaliza caixa/acentos e aplica correções ortográficas centralizadas do molde."""
    from apps.produtos.descricao_norm import normalizar_descricao_produto

    normalizado = normalizar_descricao_produto(_normalize_spaces(texto or ''))
    if not normalizado:
        return ''
    for pattern, repl in _CORRECOES_ORTOGRAFICAS_MOLDE:
        normalizado = pattern.sub(repl, normalizado)
    return _normalize_spaces(normalizado)


# Catálogo estruturado de extremidades para regras de dois schedules (ex.: niple de redução).
EXTREMIDADES_DUPLO_SCHEDULE: dict[str, dict[str, str]] = {
    'CHANFRADA': {
        'compacto': 'CHANFRADA',
        'detalhado': 'CHANFRADA',
        'codigo_conexao': '',
    },
    'PLANA_LISA': {
        'compacto': 'PLANA/LISA',
        'detalhado': 'PLANA/LISA',
        'codigo_conexao': '',
    },
    'PLANA_LISA_ENCAIXE_SOLDA': {
        'compacto': 'PLANA/LISA SW',
        'detalhado': 'PLANA/LISA PREPARADO PARA ENCAIXE SOLDA',
        'codigo_conexao': 'S',
    },
    'ROSCADA_NPT': {
        'compacto': 'NPT',
        'detalhado': 'ROSCADA NPT',
        'codigo_conexao': 'N',
    },
    'ROSCADA_BSP': {
        'compacto': 'BSP',
        'detalhado': 'ROSCADA BSP',
        'codigo_conexao': '',
    },
}


def _normalizar_chave_extremidade(valor: object) -> str:
    raw = _normalize_spaces(str(valor or '')).upper()
    if not raw:
        return ''
    chave = re.sub(r'[^A-Z0-9]+', '_', raw).strip('_')
    if chave in EXTREMIDADES_DUPLO_SCHEDULE:
        return chave
    if 'CHANFRAD' in chave:
        return 'CHANFRADA'
    if 'ENCAIXE_SOLDA' in chave or ('PLANA' in chave and 'SW' in chave):
        return 'PLANA_LISA_ENCAIXE_SOLDA'
    if 'PLANA' in chave or 'LISA' in chave:
        return 'PLANA_LISA'
    if 'NPT' in chave:
        return 'ROSCADA_NPT'
    if 'BSP' in chave:
        return 'ROSCADA_BSP'
    return ''


def _extremidades_duplo_schedule(dimensoes: dict | None) -> tuple[str, str]:
    if not isinstance(dimensoes, dict):
        return '', ''
    ext_maior = _normalizar_chave_extremidade(dimensoes.get('extremidade_maior'))
    ext_menor = _normalizar_chave_extremidade(dimensoes.get('extremidade_menor'))
    return ext_maior, ext_menor


def tem_extremidade_duplo_schedule(dimensoes: dict | None) -> bool:
    ext_maior, ext_menor = _extremidades_duplo_schedule(dimensoes)
    return bool(ext_maior or ext_menor)


def _codigo_conexao_por_extremidades(dimensoes: dict | None) -> str:
    ext_maior, ext_menor = _extremidades_duplo_schedule(dimensoes)
    cods: list[str] = []
    for chave in (ext_maior, ext_menor):
        cod = EXTREMIDADES_DUPLO_SCHEDULE.get(chave, {}).get('codigo_conexao', '')
        if cod and cod not in cods:
            cods.append(cod)
    return ''.join(cods)


def _montar_segmento_extremidades_schedules(
    *,
    sch1_text: str,
    sch2_text: str,
    dimensoes: dict | None,
) -> tuple[str, str]:
    """Monta (forma compacta para <xProd>, forma detalhada para infAdProd/quando couber em 120 chars)."""
    ext_maior, ext_menor = _extremidades_duplo_schedule(dimensoes)
    if not ext_maior and not ext_menor:
        return '', ''

    spec_maior = EXTREMIDADES_DUPLO_SCHEDULE.get(ext_maior)
    spec_menor = EXTREMIDADES_DUPLO_SCHEDULE.get(ext_menor)

    partes_comp: list[str] = []
    partes_det: list[str] = []

    if spec_maior:
        comp_m = _normalize_spaces(f"{spec_maior['compacto']} {sch1_text}")
        det_m = _normalize_spaces(f"EXTREMIDADE MAIOR {spec_maior['detalhado']} {sch1_text}")
        partes_comp.append(comp_m)
        partes_det.append(det_m)
    elif sch1_text:
        partes_comp.append(sch1_text)
        partes_det.append(_normalize_spaces(f'EXTREMIDADE MAIOR {sch1_text}'))

    if spec_menor:
        comp_n = _normalize_spaces(f"{spec_menor['compacto']} {sch2_text}")
        det_n = _normalize_spaces(f"EXTREMIDADE MENOR {spec_menor['detalhado']} {sch2_text}")
        partes_comp.append(comp_n)
        partes_det.append(det_n)
    elif sch2_text:
        partes_comp.append(sch2_text)
        partes_det.append(_normalize_spaces(f'EXTREMIDADE MENOR {sch2_text}'))

    compacto = _normalize_spaces(' X '.join([p for p in partes_comp if p]))
    detalhado = _normalize_spaces(', '.join([p for p in partes_det if p]))
    return compacto, detalhado


def montar_complemento_descricao_sugerido(
    familia: 'FamiliaProduto | None',
    *,
    schedule: 'ScheduleEspessura | None' = None,
    schedule_secundario: 'ScheduleEspessura | None' = None,
    dimensoes: dict | None = None,
) -> str:
    """Monta complemento técnico normalizado fora do <xProd> (destino infAdProd, até 500 chars)."""
    partes: list[str] = []
    if familia is not None:
        _, comp_molde = separar_base_e_complemento_molde(getattr(familia, 'descricao_base', '') or '')
        for bruto in (
            getattr(familia, 'complemento_descricao_padrao', '') or '',
            comp_molde,
        ):
            norm = corrigir_ortografia_descricao_molde(bruto)
            if norm and norm not in partes:
                partes.append(norm)
    if tem_extremidade_duplo_schedule(dimensoes):
        sch1_text = _descricao_schedule_comercial(schedule)
        sch2_text = _descricao_schedule_secundario_comercial(schedule_secundario, dimensoes)
        _, det_ext = _montar_segmento_extremidades_schedules(
            sch1_text=sch1_text,
            sch2_text=sch2_text,
            dimensoes=dimensoes,
        )
        norm_ext = corrigir_ortografia_descricao_molde(det_ext)
        if norm_ext and norm_ext not in partes:
            partes.append(norm_ext)
    extra = corrigir_ortografia_descricao_molde(str((dimensoes or {}).get('complemento_descricao') or ''))
    if extra and extra not in partes:
        partes.append(extra)
    if not partes:
        return ''
    return _normalize_spaces('; '.join(partes))[:LIMITE_COMPLEMENTO_INF_AD_PROD]


def _codigo_schedule_secundario(
    schedule_secundario: 'ScheduleEspessura | None' = None,
    dimensoes: dict | None = None,
) -> str:
    """Extrai código curto do schedule secundário (FK prioritária; fallback em dimensoes)."""
    if schedule_secundario is not None:
        return _codigo_schedule(schedule_secundario).upper()
    raw = _normalize_spaces(str((dimensoes or {}).get('schedule_secundario') or '')).upper()
    if not raw:
        return ''
    raw = re.sub(r'^SCH(?:EDULE)?\s*', '', raw).strip()
    return re.sub(r'[^A-Z0-9]', '', raw)[:12]


def _descricao_schedule_secundario_comercial(
    schedule_secundario: 'ScheduleEspessura | None' = None,
    dimensoes: dict | None = None,
) -> str:
    """Descrição comercial do schedule secundário (ex.: 'SCH 80')."""
    if schedule_secundario is not None:
        return _descricao_schedule_comercial(schedule_secundario)
    cod2 = _codigo_schedule_secundario(None, dimensoes)
    if not cod2:
        return ''
    raw2 = _normalize_spaces(str((dimensoes or {}).get('schedule_secundario') or '')).upper()
    return raw2 if raw2.startswith('SCH') else f'SCH {cod2}'


def _descricao_schedule_combinado(
    schedule: 'ScheduleEspessura | None',
    schedule_secundario: 'ScheduleEspessura | None' = None,
    dimensoes: dict | None = None,
    *,
    permitir_secundario: bool = False,
) -> str:
    """Combina schedule principal + secundário quando a regra usa dois schedules."""
    base = _descricao_schedule_comercial(schedule)
    if not permitir_secundario:
        return base
    cod2 = _codigo_schedule_secundario(schedule_secundario, dimensoes)
    if not cod2:
        return base
    cod1 = _codigo_schedule(schedule).upper()
    if cod1 and cod1 == cod2:
        return base
    desc2 = _descricao_schedule_secundario_comercial(schedule_secundario, dimensoes)
    if not base:
        return desc2
    if cod2 in base.upper() and 'X' in base.upper():
        return base
    return f'{base} X {desc2}'


DESCRICAO_TOKEN_POLEGADA_PRINCIPAL = '[P]'
DESCRICAO_TOKEN_ESCALA = '[ESCALA]'
DESCRICAO_TOKEN_UNIDADE_ESCALA = '[UNIDADE]'
DESCRICAO_TOKEN_PONTEIRO = '[PONTEIRO]'
DESCRICAO_TOKEN_VIDRO = '[VIDRO]'
DESCRICAO_TOKEN_CLASSE = '[CLASSE]'
DESCRICAO_TOKEN_FLUIDO = '[FLUIDO]'
DESCRICAO_TOKEN_CERTIFICACAO = '[CERTIFICACAO]'

# Conjunto fechado desta etapa (Manômetro). Mantido intocado para retrocompatibilidade.
DESCRICAO_TOKENS_TECNICOS = {
    DESCRICAO_TOKEN_ESCALA: 'escala',
    DESCRICAO_TOKEN_UNIDADE_ESCALA: 'unidade_escala',
    DESCRICAO_TOKEN_PONTEIRO: 'ponteiro',
    DESCRICAO_TOKEN_VIDRO: 'vidro',
    DESCRICAO_TOKEN_CLASSE: 'classe',
    DESCRICAO_TOKEN_FLUIDO: 'fluido',
    DESCRICAO_TOKEN_CERTIFICACAO: 'certificacao',
}

# Placeholders estruturados da família (H1 — conexões, reduções e demais famílias).
DESCRICAO_TOKENS_FAMILIA = {
    '[TIPO_PECA]': 'tipo_peca',
    '[MATERIAL]': 'material',
    '[PRESSAO]': 'pressao',
    '[NORMA]': 'norma',
    '[CONEXAO]': 'conexao',
    '[ROSCA]': 'rosca',
    '[SCHEDULE]': 'schedule',
    '[SCH1]': 'sch1',
    '[SCH2]': 'sch2',
    '[P1]': 'p1',
    '[P2]': 'p2',
}

_TIPOS_PECA_GENERICOS = frozenset({'CONEXAO', 'OUTRO'})
_MODIFICADORES_GEOMETRIA_PECA = frozenset(
    {
        'CONCENTRICA',
        'CONCENTRICO',
        'EXCENTRICA',
        'EXCENTRICO',
        'FORJADO',
        'FORJADA',
        'SEXTAVADO',
        'SEXTAVADA',
        'DUPLO',
        'LONGO',
        'CURTO',
        'MACHO',
        'FEMEA',
    },
)


def familia_usa_molde_manometro_legado(familia: 'FamiliaProduto | None') -> bool:
    """Identifica famílias de manômetro cujo molde legado (test_descricao_posicionavel) é preservado."""
    if familia is None:
        return False
    from apps.produtos.models import FamiliaProduto

    if getattr(familia, 'tipo_dimensional', None) == FamiliaProduto.TipoDimensional.MANOMETRO:
        return True
    base_upper = (getattr(familia, 'descricao_base', '') or '').upper()
    return any(token in base_upper for token in DESCRICAO_TOKENS_TECNICOS)

# Frases que só fazem sentido completas. Se faltar qualquer parte, a frase
# inteira é removida para não gerar textos como "ESCALA BAR" ou "C/".
DESCRICAO_FRASES_TECNICAS_OPCIONAIS = (
    ('ESCALA [ESCALA] [UNIDADE]', ('escala', 'unidade_escala')),
    ('PONTEIRO [PONTEIRO]', ('ponteiro',)),
    ('VIDRO [VIDRO]', ('vidro',)),
    ('E CLASSE [CLASSE]', ('classe',)),
    ('C/ [FLUIDO]', ('fluido',)),
    ('E CERTIFICACAO [CERTIFICACAO]', ('certificacao',)),
)


def _valor_descricao_tecnica(dimensoes: dict | None, chave: str) -> str:
    raw = (dimensoes or {}).get(chave)
    if raw in (None, ''):
        return ''
    return _normalize_spaces(str(raw))


def _renderizar_tokens_descricao_tecnica(base: str, dimensoes: dict | None) -> str:
    valores = {chave: _valor_descricao_tecnica(dimensoes, chave) for chave in DESCRICAO_TOKENS_TECNICOS.values()}
    texto = base
    for frase, chaves in DESCRICAO_FRASES_TECNICAS_OPCIONAIS:
        if not all(valores[chave] for chave in chaves):
            texto = re.sub(re.escape(frase), ' ', texto, flags=re.IGNORECASE)
    for token, chave in DESCRICAO_TOKENS_TECNICOS.items():
        texto = texto.replace(token, valores[chave])
    return _normalize_spaces(texto)


def _descricao_fluido_manometro(valor: str) -> str:
    """Formata preenchimento sem criar frases como ``C/ SEM ...``."""
    texto = _normalize_spaces(valor)
    if not texto:
        return ''
    upper = texto.upper()
    if upper.startswith('S/'):
        return f'S/ {texto[2:].strip()}'
    if upper.startswith('SEM '):
        return f'S/ {texto[4:].strip()}'
    if upper.startswith('C/'):
        return f'C/ {texto[2:].strip()}'
    return f'C/ {texto}'


def _montar_descricao_manometro(
    base: str,
    *,
    polegada: str,
    rosca: str,
    mostrador: str,
    dimensoes: dict | None,
) -> str:
    """Regra específica de descrição; não participa do código dimensional."""
    partes: list[str] = []
    if base:
        partes.append(base)
    # A família legada já traz o mostrador na descrição base (ex.: "MANOMETRO 100MM ...");
    # só acrescentamos quando este SKU tem um diâmetro diferente do texto do molde.
    if mostrador and not _token_in_text(base.upper(), mostrador):
        partes.append(f'MOSTRADOR {mostrador}')
    if polegada:
        partes.append(polegada)
    if rosca and not _token_in_text(base.upper(), rosca):
        partes.append(rosca)

    escala = _valor_descricao_tecnica(dimensoes, 'escala')
    unidade = _valor_descricao_tecnica(dimensoes, 'unidade_escala')
    if escala and unidade:
        partes.append(f'ESCALA {escala} {unidade}')

    for chave, prefixo in (
        ('ponteiro', 'PONTEIRO'),
        ('vidro', 'VIDRO'),
        ('classe', 'E CLASSE'),
        ('fluido', ''),
        ('certificacao', 'E CERTIFICACAO'),
    ):
        valor = _valor_descricao_tecnica(dimensoes, chave)
        if not valor:
            continue
        if chave == 'fluido':
            partes.append(_descricao_fluido_manometro(valor))
        else:
            partes.append(f'{prefixo} {valor}')
    return ' '.join(partes)


def expandir_siglas_valvula_descricao_base(text: str) -> str:
    """Apenas VEM/VEB/VET no início da descrição base (planilha) → texto comercial completo."""
    raw = (text or '').strip()
    if not raw:
        return ''
    upper = raw.upper()
    # Ordem: prefixos mais longos primeiro (VET/VEB/VEM são distintos).
    prefixos = (
        ('VET ', 'VALVULA ESFERA TRIPARTIDA '),
        ('VEB ', 'VALVULA ESFERA BIPARTIDA '),
        ('VEM ', 'VALVULA ESFERA MONOBLOCO '),
    )
    for pref, repl in prefixos:
        if upper.startswith(pref):
            rest = raw[len(pref) :].lstrip()
            return _normalize_spaces(repl + rest)
    for token, repl in (
        ('VET', 'VALVULA ESFERA TRIPARTIDA'),
        ('VEB', 'VALVULA ESFERA BIPARTIDA'),
        ('VEM', 'VALVULA ESFERA MONOBLOCO'),
    ):
        if upper == token:
            return repl
    return raw


def _base_descricao_bruta(familia: 'FamiliaProduto') -> str:
    base_sem_comp, _ = separar_base_e_complemento_molde(getattr(familia, 'descricao_base', '') or '')
    raw = expandir_siglas_valvula_descricao_base(base_sem_comp)
    return corrigir_ortografia_descricao_molde(raw)


def _tem_tokens_familia(texto: str) -> bool:
    upper = (texto or '').upper()
    return any(token in upper for token in DESCRICAO_TOKENS_FAMILIA)


def _resolver_material_familia_para_molde(
    familia: 'FamiliaProduto',
    *,
    permitir_fallback_legado: bool = False,
) -> str:
    mat_ref = getattr(familia, 'material_base_ref', None) if getattr(familia, 'material_base_ref_id', None) else None
    if mat_ref is not None and (getattr(mat_ref, 'nome', '') or '').strip():
        return corrigir_ortografia_descricao_molde(mat_ref.nome)
    if permitir_fallback_legado and (getattr(familia, 'material_base', '') or '').strip():
        return corrigir_ortografia_descricao_molde(familia.material_base)
    return ''


def _material_ja_presente_no_texto(texto: str, familia: 'FamiliaProduto', mat_norm: str) -> bool:
    if not texto or not mat_norm:
        return False
    if _token_in_text(texto, mat_norm):
        return True
    mat_ref = getattr(familia, 'material_base_ref', None) if getattr(familia, 'material_base_ref_id', None) else None
    if mat_ref is not None:
        nome_curto = corrigir_ortografia_descricao_molde(getattr(mat_ref, 'nome_curto', '') or '')
        if nome_curto and _token_in_text(texto, nome_curto):
            return True
        for alias in getattr(mat_ref, 'aliases', None) or []:
            alias_norm = corrigir_ortografia_descricao_molde(str(alias))
            if alias_norm and _token_in_text(texto, alias_norm):
                return True
    # Evita duplicar "ACO CARBONO" + "ACO CARBONO A105" quando a base legada já traz a classe principal.
    palavras = mat_norm.split()
    if len(palavras) >= 2:
        prefixo2 = ' '.join(palavras[:2])
        if prefixo2 in ('ACO CARBONO', 'ACO INOX', 'FERRO FUNDIDO', 'ACO LIGA') and _token_in_text(texto, prefixo2):
            return True
    return False


def _combinar_base_e_tipo_peca(base: str, tipo_peca: str) -> str:
    if not tipo_peca:
        return base
    if not base:
        return tipo_peca
    if _token_in_text(base, tipo_peca):
        return base
    if _token_in_text(tipo_peca, base):
        return tipo_peca
    if tipo_peca in _MODIFICADORES_GEOMETRIA_PECA:
        return _normalize_spaces(f'{base} {tipo_peca}')
    return _normalize_spaces(f'{tipo_peca} {base}')


def _base_descricao_comercial(familia: 'FamiliaProduto') -> str:
    """Resolve a base do molde usando atributos estruturados da família com retrocompatibilidade.

    Ordem dos atributos fixos: [tipo_peca/geometria] [material] [pressao] [norma].
    Se descricao_base usar placeholders explícitos ([TIPO_PECA], [MATERIAL], ...), preserva
    o molde bruto para substituição posicional em montar_descricao_sugerida().
    """
    base_bruta = _base_descricao_bruta(familia)
    if _tem_tokens_familia(base_bruta) or familia_usa_molde_manometro_legado(familia):
        return base_bruta

    tipo_peca = corrigir_ortografia_descricao_molde(getattr(familia, 'tipo_peca', '') or '')
    if tipo_peca in _TIPOS_PECA_GENERICOS:
        tipo_peca = ''

    texto = _combinar_base_e_tipo_peca(base_bruta, tipo_peca)

    material = _resolver_material_familia_para_molde(familia, permitir_fallback_legado=False)
    if material and not _material_ja_presente_no_texto(texto, familia, material):
        texto = _normalize_spaces(f'{texto} {material}')

    pressao = corrigir_ortografia_descricao_molde(getattr(familia, 'pressao_base', '') or '')
    if pressao and not _token_in_text(texto, pressao):
        texto = _normalize_spaces(f'{texto} {pressao}')

    norma = corrigir_ortografia_descricao_molde(getattr(familia, 'norma_base', '') or '')
    if norma and not _token_in_text(texto, norma):
        texto = _normalize_spaces(f'{texto} {norma}')

    return texto


def _renderizar_tokens_familia(
    molde: str,
    familia: 'FamiliaProduto',
    *,
    rosca_text: str,
    schedule_text: str,
    sch1_text: str = '',
    sch2_text: str = '',
    p1_text: str,
    p2_text: str,
) -> tuple[str, set[str]]:
    """Substitui placeholders [TIPO_PECA], [MATERIAL], [PRESSAO], [NORMA], [CONEXAO], [ROSCA], [SCHEDULE], [SCH1], [SCH2], [P1], [P2]."""
    conexao_norm = corrigir_ortografia_descricao_molde(getattr(familia, 'conexao_base', '') or '')
    valores = {
        '[TIPO_PECA]': corrigir_ortografia_descricao_molde(getattr(familia, 'tipo_peca', '') or ''),
        '[MATERIAL]': _resolver_material_familia_para_molde(familia, permitir_fallback_legado=True),
        '[PRESSAO]': corrigir_ortografia_descricao_molde(getattr(familia, 'pressao_base', '') or ''),
        '[NORMA]': corrigir_ortografia_descricao_molde(getattr(familia, 'norma_base', '') or ''),
        '[CONEXAO]': conexao_norm,
        '[ROSCA]': corrigir_ortografia_descricao_molde(rosca_text) or conexao_norm,
        '[SCHEDULE]': corrigir_ortografia_descricao_molde(schedule_text),
        '[SCH1]': corrigir_ortografia_descricao_molde(sch1_text),
        '[SCH2]': corrigir_ortografia_descricao_molde(sch2_text),
        '[P1]': _normalize_spaces(p1_text),
        '[P2]': _normalize_spaces(p2_text),
    }
    consumidos: set[str] = set()
    texto = molde
    # Se o molde tem "[P1] X [P2]" mas falta uma das pontas, remove o "X" órfão.
    if '[P1]' in texto and '[P2]' in texto:
        if not valores['[P2]']:
            texto = re.sub(r'\[P1\]\s+X\s+\[P2\]', '[P1]', texto, flags=re.IGNORECASE)
            consumidos.add('p2')
        elif not valores['[P1]']:
            texto = re.sub(r'\[P1\]\s+X\s+\[P2\]', '[P2]', texto, flags=re.IGNORECASE)
            consumidos.add('p1')
    for token, chave in DESCRICAO_TOKENS_FAMILIA.items():
        if token in texto:
            consumidos.add(chave)
            texto = texto.replace(token, valores[token])
    if 'sch1' in consumidos or 'sch2' in consumidos:
        consumidos.add('schedule')
    return _normalize_spaces(texto), consumidos


def _token_in_text(text: str, token: str) -> bool:
    if not text or not token:
        return False
    escaped = re.escape(token.strip())
    return bool(re.search(rf'(^|[^A-Z0-9]){escaped}([^A-Z0-9]|$)', text.upper()))


def _descricao_rosca_comercial(rosca: RoscaConexao | None) -> str:
    if not rosca:
        return ''
    codigo = (rosca.codigo or '').strip().upper()
    if codigo == 'SW':
        return 'SW'
    desc_raw = _normalize_spaces((rosca.descricao or ''))
    desc_upper = desc_raw.upper()
    if 'PADRAO DA FAMILIA' in desc_upper or 'PADRÃO DA FAMÍLIA' in desc_upper:
        # Rosca padrão nunca deve vazar metadado interno para descrição comercial.
        return 'BSP'
    cleaned = desc_raw
    for frag in (
        '/ padrão da família',
        '/ padrao da familia',
        'padrão da família',
        'padrao da familia',
        'default',
        'sem rosca',
    ):
        cleaned = re.sub(re.escape(frag), '', cleaned, flags=re.IGNORECASE)
    cleaned = _normalize_spaces(cleaned.strip(' /-'))
    if not cleaned and not codigo:
        return 'BSP'
    return cleaned or codigo


def _descricao_schedule_comercial(schedule: ScheduleEspessura | None) -> str:
    if not schedule:
        return ''
    desc = _normalize_spaces((schedule.descricao or ''))
    cod = _normalize_spaces((schedule.codigo or schedule.codigo_schedule or ''))
    return desc or cod


def _codigo_rosca(rosca: RoscaConexao | None) -> str:
    if not rosca:
        return ''
    codigo = (rosca.codigo or '').strip()
    if codigo.upper() == 'SW':
        return 'S'
    return codigo


def _codigo_schedule(sch: ScheduleEspessura | None) -> str:
    if not sch:
        return ''
    return (sch.codigo or sch.codigo_schedule or '').strip()


def _codigo_pol(p: Polegada | None, *, width: int = 2) -> str:
    if not p:
        return ''
    c = (getattr(p, 'codigo_oficial', '') or p.codigo or '').strip()
    if not c.isdigit():
        return c
    w = width if width in (2, 3) else 2
    if len(c) <= w:
        return c.zfill(w)
    return c


def _segmento_mm_codigo(val: Decimal | None, *, width: int = 2) -> str:
    if val is None:
        return ''
    n = int(val.quantize(Decimal('1')))
    s = str(abs(n))
    if width > 1 and len(s) <= width:
        return s.zfill(width)
    return s


def _segmento_mm_preciso(val: Decimal | None, *, width: int = 3) -> str:
    """Segmento de mm que preserva a casa decimal (15 → '015', 15,5 → '015P5').

    ``_segmento_mm_codigo`` arredonda (15,5 viraria 016), o que destruiria a precisão
    do ID/OD/espessura de junta. 'P' é a mesma convenção de ``_format_dim_code_piece``.
    """
    if val is None:
        return ''
    if not val.is_finite():
        return ''
    inteiro, sep, fracao = format(abs(val), 'f').partition('.')
    segmento = inteiro.zfill(width) if len(inteiro) <= width else inteiro
    fracao = fracao.rstrip('0')
    return f'{segmento}P{fracao}' if fracao else segmento


def _prefixo_od(figura: str) -> str:
    f = (figura or '').strip()
    if not f:
        return ''
    return f if f.upper().endswith('OD') else f'{f}OD'


def _format_mm_descricao(val: Decimal | None) -> str:
    if val is None:
        return ''
    normalized = val.normalize()
    if normalized == normalized.to_integral():
        return f'{int(normalized)}MM'
    txt = format(normalized, 'f').rstrip('0').rstrip('.')
    return f'{txt.replace(".", ",")}MM'


def _format_espessura_mm_comercial(val: Decimal | None) -> str:
    """Espessura com duas casas decimais e unidade mm (ex.: 1,50 mm)."""
    if val is None:
        return ''
    q = val.quantize(Decimal('0.01'))
    txt = format(q, 'f')
    if '.' in txt:
        inteiro, dec = txt.split('.', 1)
        dec = dec.ljust(2, '0')[:2]
        return f'{inteiro},{dec} mm'
    return f'{txt},00 mm'


def _segmento_espessura_mm_codigo(val: Decimal | None, *, width: int = 4) -> str:
    """Centésimos de mm no código interno (1,50 mm → 0150)."""
    if val is None:
        return ''
    try:
        n = int((val * Decimal('100')).quantize(Decimal('1')))
    except Exception:
        return ''
    s = str(abs(n))
    if width > 1 and len(s) <= width:
        return s.zfill(width)
    return s


def _format_dim_code_piece(val: Decimal | None) -> str:
    if val is None:
        return ''
    normalized = val.normalize()
    if normalized == normalized.to_integral():
        return str(int(normalized))
    txt = format(normalized, 'f').rstrip('0').rstrip('.')
    return txt.replace('.', 'P')


def _dimensao_decimal(dimensoes: dict | None, key: str) -> Decimal | None:
    if not isinstance(dimensoes, dict):
        return None
    raw = dimensoes.get(key)
    if raw in (None, ''):
        return None
    if isinstance(raw, str):
        raw = raw.strip().replace(',', '.')
    try:
        return Decimal(str(raw))
    except Exception:
        return None


def montar_codigo_interno(
    familia: FamiliaProduto,
    *,
    rosca: RoscaConexao | None,
    schedule: ScheduleEspessura | None,
    polegada_principal: Polegada | None,
    polegada_secundaria: Polegada | None,
    od_mm: Decimal | None = None,
    espessura_mm: Decimal | None = None,
    comprimento_mm: Decimal | None = None,
    diametro_interno_mm: Decimal | None = None,
    diametro_mostrador_mm: Decimal | None = None,
    dimensoes: dict | None = None,
    schedule_secundario: ScheduleEspessura | None = None,
) -> str:
    from apps.produtos.models import FamiliaProduto

    rule = familia.tipo_regra_codigo
    if rule == FamiliaProduto.TipoRegraCodigo.MANUAL_FABRICANTE:
        return ''
    td = familia.tipo_dimensional or FamiliaProduto.TipoDimensional.SIMPLES

    fig = (familia.codigo_figura or '').strip()
    rs = _codigo_rosca(rosca)
    sch = _codigo_schedule(schedule)
    id1 = _codigo_pol(polegada_principal, width=2)
    id2 = _codigo_pol(polegada_secundaria, width=2)
    sep = (familia.separador_base_medidas or '.')[:1] or '.'

    t = FamiliaProduto.TipoRegraCodigo
    td_new = FamiliaProduto.TipoDimensional

    if td == td_new.CHAPA_MM:
        esp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'espessura_mm'))
        lar = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'largura_mm'))
        comp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'comprimento_mm'))
        return f'{fig}{sep}{esp}X{lar}X{comp}' if esp and lar and comp else ''
    if td == td_new.CHAPA_FURO_MM:
        furo = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'furo_mm'))
        esp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'espessura_mm'))
        lar = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'largura_mm'))
        comp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'comprimento_mm'))
        return f'{fig}{sep}F{furo}X{esp}X{lar}X{comp}' if furo and esp and lar and comp else ''
    if td == td_new.BARRA_CHATA_MM:
        lar = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'largura_mm'))
        esp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'espessura_mm'))
        comp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'comprimento_mm'))
        if not lar or not esp:
            return ''
        return f'{fig}{sep}{lar}X{esp}X{comp}' if comp else f'{fig}{sep}{lar}X{esp}'
    if td == td_new.METALON_MM:
        alt = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'altura_mm'))
        lar = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'largura_mm'))
        esp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'espessura_mm'))
        return f'{fig}{sep}{alt}X{lar}X{esp}' if alt and lar and esp else ''
    if td == td_new.PERFIL_RETANGULAR_MM:
        alt = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'altura_mm'))
        lar = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'largura_mm'))
        esp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'espessura_mm'))
        return f'{fig}{sep}{alt}X{lar}X{esp}' if alt and lar and esp else ''
    if td == td_new.CANTONEIRA_MM:
        aba = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'aba_mm'))
        esp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'espessura_mm'))
        comp = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'comprimento_mm'))
        if not aba or not esp:
            return ''
        return f'{fig}{sep}{aba}X{esp}X{comp}' if comp else f'{fig}{sep}{aba}X{esp}'
    if td == td_new.CANTONEIRA_POLEGADA:
        aba = _codigo_pol(polegada_principal, width=2)
        esp = _codigo_pol(polegada_secundaria, width=2)
        if not aba or not esp:
            return ''
        return f'{fig}{sep}P{aba}X{esp}'
    if td == td_new.DIMENSIONAL_LIVRE_CONTROLADO:
        dim_code = _normalize_spaces(str((dimensoes or {}).get('dimensao_codigo') or '')).upper()
        if not dim_code:
            return ''
        return f'{fig}{sep}{dim_code}'

    if td == td_new.MANOMETRO:
        # O mostrador é coluna do produto: 100 mm e 150 mm são SKUs diferentes.
        diam = _segmento_mm_codigo(diametro_mostrador_mm, width=3)
        if not diam or not id1:
            return ''
        return f'{fig}{rs}M{diam}{sep}{id1}'

    if td == td_new.JUNTA_VEDACAO:
        id_s = _segmento_mm_preciso(diametro_interno_mm)
        od_s = _segmento_mm_preciso(od_mm)
        esp_s = _segmento_mm_preciso(espessura_mm)
        if not id_s or not od_s or not esp_s:
            return ''
        return f'{fig}{sep}{id_s}X{od_s}X{esp_s}'

    if td == td_new.JUNTA_EXPANSAO:
        comp_s = _format_dim_code_piece(comprimento_mm)
        if not id1 or not comp_s:
            return ''
        return f'{fig}{sep}{id1}X{comp_s}'

    if rule == t.BASE_DN_MM:
        mm = _segmento_mm_codigo(od_mm, width=3)
        return f'{fig}{sep}{mm}' if fig and mm else ''

    if rule == t.BASE_DN_MM_REDUCAO:
        ma = _segmento_mm_codigo(od_mm, width=3)
        me = _segmento_mm_codigo(espessura_mm, width=3)
        if not fig or not ma or not me:
            return ''
        return f'{fig}{sep}{ma}{me}'

    if rule == t.BASE_BITOLA_POLEGADA:
        return f'{fig}{sep}{id1}' if id1 else ''

    if rule == t.BASE_OD_MM:
        mm = _segmento_mm_codigo(od_mm, width=3)
        return f'{fig}{sep}{mm}' if fig and mm else ''

    if rule == t.BASE_OD_MM_REDUCAO:
        ma = _segmento_mm_codigo(od_mm, width=3)
        me = _segmento_mm_codigo(espessura_mm, width=3)
        if not fig or not ma or not me:
            return ''
        return f'{fig}{sep}{ma}{me}'

    if rule == t.BASE_OD_MM_X_ROSCA:
        mm = _segmento_mm_codigo(od_mm, width=3)
        tail = ''
        if rosca:
            tail += _codigo_rosca(rosca)
        if polegada_principal:
            tail += _codigo_pol(polegada_principal, width=2)
        if not fig or not mm or not tail:
            return ''
        return f'{fig}{sep}{mm}{tail}'

    if rule == t.BASE_ESPIGAO_FLANGE_NPS:
        cod_e = _codigo_pol(polegada_principal, width=2)
        cod_f = _codigo_pol(polegada_secundaria, width=2)
        if not cod_e or not cod_f:
            return ''
        return f'{fig}{sep}E{cod_e}F{cod_f}'

    if rule == t.BASE_POLEGADA:
        return f'{fig}{sep}{id1}' if id1 else ''

    if rule == t.BASE_ROSCA_POLEGADA:
        return f'{fig}{rs}{sep}{id1}' if id1 else ''

    if rule == t.BASE_DUAS_POLEGADAS:
        if not id1 or not id2:
            return ''
        return f'{fig}{sep}{id1}{id2}'

    if rule == t.BASE_ROSCA_DUAS_POLEGADAS:
        if not id1 or not id2:
            return ''
        return f'{fig}{rs}{sep}{id1}{id2}'

    if rule == t.BASE_SCHEDULE_POLEGADA:
        if not sch or not id1:
            return ''
        return f'{fig}{sch}{sep}{id1}'

    if rule == t.BASE_SCHEDULE_DUAS_POLEGADAS:
        if not sch or not id1 or not id2:
            return ''
        return f'{fig}{sch}{sep}{id1}{id2}'

    if rule == t.BASE_ROSCA_SCHEDULE_POLEGADA:
        if rosca is None or schedule is None or not sch or not id1:
            return ''
        return f'{fig}{rs}{sch}{sep}{id1}'

    if rule == t.BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS:
        if rosca is None or schedule is None or not sch or not id1 or not id2:
            return ''
        return f'{fig}{rs}{sch}{sep}{id1}{id2}'

    if rule == t.BASE_DOIS_SCHEDULES_DUAS_POLEGADAS:
        sch2 = _codigo_schedule_secundario(schedule_secundario, dimensoes)
        if not sch or not sch2 or not id1 or not id2:
            return ''
        return f'{fig}{sch}X{sch2}{sep}{id1}{id2}'

    if rule == t.BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS:
        sch2 = _codigo_schedule_secundario(schedule_secundario, dimensoes)
        if not sch or not sch2 or not id1 or not id2:
            return ''
        if rosca is not None:
            rs_eff = rs
        elif tem_extremidade_duplo_schedule(dimensoes):
            rs_eff = _codigo_conexao_por_extremidades(dimensoes)
        else:
            return ''
        return f'{fig}{rs_eff}{sch}X{sch2}{sep}{id1}{id2}'

    if rule == t.UNDERSCORE_POLEGADA:
        id_u = _codigo_pol(polegada_principal, width=3)
        if not id_u:
            return ''
        return f'{fig}_{id_u}'

    if rule == t.BASE_OD_MM_ESPESSURA:
        od_s = _segmento_mm_codigo(od_mm, width=2)
        esp_s = _segmento_mm_codigo(espessura_mm, width=2)
        if not od_s or not esp_s:
            return ''
        return f'{_prefixo_od(fig)}{sep}{od_s}{esp_s}'

    if rule == t.BASE_OD_POLEGADA_ESPESSURA:
        id_od = _codigo_pol(polegada_principal, width=2)
        esp_s = _segmento_espessura_mm_codigo(espessura_mm, width=4)
        if not id_od or not esp_s:
            return ''
        return f'{_prefixo_od(fig)}{sep}{id_od}{esp_s}'

    return ''


def montar_descricao_sugerida(
    familia: FamiliaProduto,
    *,
    rosca: RoscaConexao | None,
    schedule: ScheduleEspessura | None,
    polegada_principal: Polegada | None,
    polegada_secundaria: Polegada | None,
    od_mm: Decimal | None = None,
    espessura_mm: Decimal | None = None,
    comprimento_mm: Decimal | None = None,
    diametro_interno_mm: Decimal | None = None,
    diametro_mostrador_mm: Decimal | None = None,
    dimensoes: dict | None = None,
    validar_limite_xprod: bool = True,
    schedule_secundario: ScheduleEspessura | None = None,
) -> str:
    from apps.produtos.descricao_norm import normalizar_descricao_produto
    from apps.produtos.dimensional_regra import familia_espigao_x_flange_nps, requisitos_efetivos_produto
    from apps.produtos.models import FamiliaProduto

    def _fin(texto: str) -> str:
        resultado = corrigir_ortografia_descricao_molde(texto)
        if validar_limite_xprod and not familia_usa_molde_manometro_legado(familia):
            validar_limite_descricao_xprod(resultado)
        return resultado

    p_desc = _normalize_spaces((polegada_principal.descricao or '').strip()) if polegada_principal else ''
    p2_desc = _normalize_spaces((polegada_secundaria.descricao or '').strip()) if polegada_secundaria else ''
    base_template = _base_descricao_comercial(familia)
    td = familia.tipo_dimensional or FamiliaProduto.TipoDimensional.SIMPLES
    legacy_tokens = (
        DESCRICAO_TOKEN_POLEGADA_PRINCIPAL in base_template
        or any(token in base_template for token in DESCRICAO_TOKENS_TECNICOS)
    )
    if td == FamiliaProduto.TipoDimensional.MANOMETRO and not legacy_tokens:
        return _fin(
            _montar_descricao_manometro(
                base_template,
                polegada=p_desc,
                rosca=_descricao_rosca_comercial(rosca),
                mostrador=_format_mm_descricao(diametro_mostrador_mm),
                dimensoes=dimensoes,
            ),
        )

    req = requisitos_efetivos_produto(familia)
    Td = FamiliaProduto.TipoDimensional
    schedule_eff = schedule if req['incluir_schedule_na_descricao'] else None
    usa_sch_sec = bool(req.get('usa_schedule_secundario')) and bool(req['incluir_schedule_na_descricao'])
    sch1_text = _descricao_schedule_comercial(schedule_eff)
    sch2_text = (
        _descricao_schedule_secundario_comercial(schedule_secundario, dimensoes)
        if usa_sch_sec
        else ''
    )

    tokens_fam_consumidos: set[str] = set()
    schedule_combinado_text = _descricao_schedule_combinado(
        schedule_eff,
        schedule_secundario,
        dimensoes,
        permitir_secundario=usa_sch_sec,
    )
    if _tem_tokens_familia(base_template):
        base_template, tokens_fam_consumidos = _renderizar_tokens_familia(
            base_template,
            familia,
            rosca_text=_descricao_rosca_comercial(rosca),
            schedule_text=schedule_combinado_text,
            sch1_text=sch1_text,
            sch2_text=sch2_text,
            p1_text=p_desc,
            p2_text=p2_desc,
        )

    p_token_consumed = DESCRICAO_TOKEN_POLEGADA_PRINCIPAL in base_template
    if p_token_consumed:
        base_template = base_template.replace(DESCRICAO_TOKEN_POLEGADA_PRINCIPAL, p_desc)
    base_template = _renderizar_tokens_descricao_tecnica(base_template, dimensoes)
    principal_desc_for_append = '' if (p_token_consumed or 'p1' in tokens_fam_consumidos) else p_desc
    secundaria_desc_for_append = '' if 'p2' in tokens_fam_consumidos else p2_desc

    if td == Td.OD_POLEGADA_X_ROSCA:
        partes_od: list[str] = []
        base = base_template
        if base:
            partes_od.append(base)
        if principal_desc_for_append:
            partes_od.append(principal_desc_for_append)
        rosca_text = _descricao_rosca_comercial(rosca)
        if rosca_text:
            partes_od.append(f'X ROSCA {rosca_text}')
        if polegada_secundaria and (polegada_secundaria.descricao or '').strip():
            partes_od.append(_normalize_spaces(polegada_secundaria.descricao))
        return _fin(' '.join(partes_od))

    if familia_espigao_x_flange_nps(familia):
        base = base_template
        d1 = principal_desc_for_append
        d2 = _normalize_spaces((polegada_secundaria.descricao or '').strip()) if polegada_secundaria else ''
        rx = re.compile(r'\s+X\s+FLANGE\s+', re.IGNORECASE)
        m = rx.search(base)
        if m and (d1 or d2):
            left = base[: m.start()].rstrip()
            right = base[m.end() :].lstrip()
            left_with = _normalize_spaces(f'{left} {d1}'.strip())
            tail = _normalize_spaces(f'{right} {d2}'.strip())
            return _fin(f'{left_with} X FLANGE {tail}')
        chunks_ef: list[str] = []
        if base:
            chunks_ef.append(base)
        if d1:
            chunks_ef.append(d1)
        if d2:
            chunks_ef.append(d2)
        return _fin(' '.join(chunks_ef))

    if td == Td.JUNTA_VEDACAO:
        medidas: list[str] = []
        id_txt = _format_mm_descricao(diametro_interno_mm)
        od_txt = _format_mm_descricao(od_mm)
        esp_txt = _format_mm_descricao(espessura_mm)
        if id_txt:
            medidas.append(f'ID {id_txt}')
        if od_txt:
            medidas.append(f'OD {od_txt}')
        if esp_txt:
            medidas.append(esp_txt)
        head_jv = ' '.join([p for p in (base_template, ' X '.join(medidas)) if p])
        return _fin(head_jv)

    if td == Td.JUNTA_EXPANSAO:
        head_je = ' '.join([p for p in (base_template, principal_desc_for_append) if p])
        comp_txt = _format_mm_descricao(comprimento_mm)
        if head_je and comp_txt:
            head_je = f'{head_je} X {comp_txt}'
        return _fin(head_je)

    if td in (Td.CHAPA_MM, Td.CHAPA_FURO_MM, Td.BARRA_CHATA_MM, Td.METALON_MM, Td.PERFIL_RETANGULAR_MM, Td.CANTONEIRA_MM):
        base = base_template
        chunks: list[str] = []
        if td == Td.CHAPA_MM:
            for k in ('espessura_mm', 'largura_mm', 'comprimento_mm'):
                x = _format_mm_descricao(_dimensao_decimal(dimensoes, k))
                if x:
                    chunks.append(x)
        elif td == Td.CHAPA_FURO_MM:
            furo = _format_mm_descricao(_dimensao_decimal(dimensoes, 'furo_mm'))
            if furo:
                chunks.append(furo)
            for k in ('espessura_mm', 'largura_mm', 'comprimento_mm'):
                x = _format_mm_descricao(_dimensao_decimal(dimensoes, k))
                if x:
                    chunks.append(x)
        elif td == Td.BARRA_CHATA_MM:
            for k in ('largura_mm', 'espessura_mm', 'comprimento_mm'):
                x = _format_mm_descricao(_dimensao_decimal(dimensoes, k))
                if x:
                    chunks.append(x)
        elif td == Td.METALON_MM:
            alt = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'altura_mm'))
            lar = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'largura_mm'))
            esp = _format_mm_descricao(_dimensao_decimal(dimensoes, 'espessura_mm'))
            if alt and lar and esp:
                chunks.append(f'{alt} X {lar} X {esp}')
        elif td == Td.PERFIL_RETANGULAR_MM:
            alt = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'altura_mm'))
            lar = _format_dim_code_piece(_dimensao_decimal(dimensoes, 'largura_mm'))
            esp = _format_mm_descricao(_dimensao_decimal(dimensoes, 'espessura_mm'))
            if alt and lar and esp:
                chunks.append(f'{alt} X {lar} X {esp}')
        elif td == Td.CANTONEIRA_MM:
            for k in ('aba_mm', 'espessura_mm', 'comprimento_mm'):
                x = _format_mm_descricao(_dimensao_decimal(dimensoes, k))
                if x:
                    chunks.append(x)
        return _fin(' '.join([base, ' X '.join(chunks)]))

    if td == Td.CANTONEIRA_POLEGADA:
        partes_cp: list[str] = []
        base = base_template
        if base:
            partes_cp.append(base)
        if principal_desc_for_append and polegada_secundaria:
            partes_cp.append(f'{principal_desc_for_append} X {_normalize_spaces(polegada_secundaria.descricao)}')
        elif polegada_secundaria and (polegada_secundaria.descricao or '').strip():
            partes_cp.append(_normalize_spaces(polegada_secundaria.descricao))
        return _fin(' '.join(partes_cp))
    if td == Td.DIMENSIONAL_LIVRE_CONTROLADO:
        base = base_template
        dim_desc = normalizar_descricao_produto(str((dimensoes or {}).get('dimensao_descricao') or ''))
        return _fin(' '.join([base, dim_desc]))

    Tr = FamiliaProduto.TipoRegraCodigo
    tr = getattr(familia, 'tipo_regra_codigo', '') or ''

    if td == Td.DN_MM:
        base = base_template
        mm = _format_mm_descricao(od_mm) if od_mm is not None else ''
        return _fin(' '.join([x for x in (base, mm) if x]))

    if td == Td.DN_MM_REDUCAO:
        base = base_template
        d1 = _format_mm_descricao(od_mm) if od_mm is not None else ''
        d2 = _format_mm_descricao(espessura_mm) if espessura_mm is not None else ''
        if d1 and d2:
            return _fin(f'{base} {d1} X {d2}'.strip())
        return _fin(' '.join([x for x in (base, d1, d2) if x]))

    if td == Td.BITOLA_POLEGADA:
        base = base_template
        pol = principal_desc_for_append
        return _fin(' '.join([x for x in (base, pol) if x]))

    if td == Td.OD_MM_REDUCAO:
        base = base_template
        d1 = _format_mm_descricao(od_mm) if od_mm is not None else ''
        d2 = _format_mm_descricao(espessura_mm) if espessura_mm is not None else ''
        if d1 and d2:
            return _fin(f'{base} {d1} X {d2}'.strip())
        return _fin(' '.join([x for x in (base, d1, d2) if x]))

    if td == Td.OD_MM_X_ROSCA:
        base = base_template
        mm = _format_mm_descricao(od_mm) if od_mm is not None else ''
        pol_txt = principal_desc_for_append
        rosca_txt = _descricao_rosca_comercial(rosca) if rosca else ''
        tail = pol_txt or rosca_txt
        if base and mm and tail:
            return _fin(f'{base} {mm} X {tail}')
        return _fin(' '.join([x for x in (base, mm, tail) if x]))

    if td == Td.OD_POLEGADA_X_ESPESSURA:
        base = base_template
        od_txt = principal_desc_for_append
        esp_txt = _format_espessura_mm_comercial(espessura_mm)
        dim = ''
        if od_txt and esp_txt:
            dim = f'OD {od_txt} x {esp_txt}'
        elif od_txt:
            dim = f'OD {od_txt}'
        elif esp_txt:
            dim = esp_txt
        return _fin(' '.join([x for x in (base, dim) if x]))

    if td in (Td.OD_MM, Td.OD_MM_X_ESPESSURA, Td.OD_MM_X_ESPESSURA_X_COMPRIMENTO):
        partes_mm: list[str] = []
        base = base_template
        if base:
            partes_mm.append(base)
        dim_chunks: list[str] = []
        if od_mm is not None:
            dim_chunks.append(_format_mm_descricao(od_mm))
        if espessura_mm is not None:
            dim_chunks.append(_format_mm_descricao(espessura_mm))
        if comprimento_mm is not None:
            dim_chunks.append(_format_mm_descricao(comprimento_mm))
        if dim_chunks:
            prefix = '' if (td == Td.OD_MM and tr == Tr.BASE_OD_MM) else 'OD '
            partes_mm.append(prefix + ' X '.join(dim_chunks))
        return _fin(' '.join(partes_mm))

    partes: list[str] = []
    base = base_template
    base_upper = base.upper()
    if base:
        partes.append(base)
    ext_compacto, ext_detalhado = (
        _montar_segmento_extremidades_schedules(
            sch1_text=sch1_text,
            sch2_text=sch2_text,
            dimensoes=dimensoes,
        )
        if usa_sch_sec and 'schedule' not in tokens_fam_consumidos
        else ('', '')
    )
    rosca_text = _descricao_rosca_comercial(rosca) if 'rosca' not in tokens_fam_consumidos else ''
    if (
        rosca_text
        and not _token_in_text(base_upper, rosca_text)
        and not _token_in_text(ext_compacto.upper(), rosca_text)
    ):
        partes.append(rosca_text)
    elif 'rosca' not in tokens_fam_consumidos and 'conexao' not in tokens_fam_consumidos and not ext_compacto:
        conexao_text = corrigir_ortografia_descricao_molde(getattr(familia, 'conexao_base', '') or '')
        if conexao_text and not _token_in_text(base_upper, conexao_text):
            partes.append(conexao_text)

    medidas_tail: list[str] = []
    if principal_desc_for_append and secundaria_desc_for_append:
        medidas_tail.append(f'{principal_desc_for_append} X {secundaria_desc_for_append}')
    else:
        if principal_desc_for_append:
            medidas_tail.append(principal_desc_for_append)
        if secundaria_desc_for_append:
            medidas_tail.append(f'X {secundaria_desc_for_append}')

    if ext_compacto:
        cand_det = corrigir_ortografia_descricao_molde(
            ' '.join([*partes, ext_detalhado, *medidas_tail]),
        )
        if ext_detalhado and len(cand_det) <= LIMITE_DESCRICAO_XPROD:
            return _fin(cand_det)
        partes.append(ext_compacto)
        partes.extend(medidas_tail)
        return _fin(' '.join(partes))

    schedule_text = schedule_combinado_text if 'schedule' not in tokens_fam_consumidos else ''
    if schedule_text and not _token_in_text(base_upper, schedule_text):
        partes.append(schedule_text)
    partes.extend(medidas_tail)
    return _fin(' '.join(partes))


def codigo_interno_valido(codigo: str) -> bool:
    if not codigo or not codigo.strip():
        return False
    if '...' in codigo or '..' in codigo:
        return False
    return True


def montar_dimensoes_efetivas_produto(
    *,
    dimensoes_json: dict | None = None,
    dim_espessura_mm=None,
    dim_largura_mm=None,
    dim_comprimento_mm=None,
    dim_altura_mm=None,
    dim_furo_mm=None,
    dim_aba_mm=None,
    dim_aba_polegada_ref=None,
    dim_espessura_polegada_ref=None,
    dimensao_codigo: str | None = None,
    dimensao_descricao: str | None = None,
    escala: str | None = None,
    unidade_escala: str | None = None,
    fluido: str | None = None,
    colunas_manometro_mandam: bool = True,
) -> dict:
    """Mescla dimensoes_json com as colunas explícitas de material dimensional e manômetro.

    Colunas de material dimensional só sobrescrevem dimensoes_json quando preenchidas
    (mantendo retrocompatibilidade com payloads/registros que gravaram apenas dimensoes_json).
    Para manômetro (`escala`, `unidade_escala`, `fluido`), as colunas do produto mandam no
    lugar das chaves legadas de dimensoes_json.
    """
    merged: dict = dict(dimensoes_json) if isinstance(dimensoes_json, dict) else {}
    for chave, valor in (
        ('espessura_mm', dim_espessura_mm),
        ('largura_mm', dim_largura_mm),
        ('comprimento_mm', dim_comprimento_mm),
        ('altura_mm', dim_altura_mm),
        ('furo_mm', dim_furo_mm),
        ('aba_mm', dim_aba_mm),
    ):
        if valor is not None:
            merged[chave] = valor
    if dim_aba_polegada_ref is not None:
        merged['aba_polegada_ref_id'] = getattr(dim_aba_polegada_ref, 'id', dim_aba_polegada_ref)
    if dim_espessura_polegada_ref is not None:
        merged['espessura_polegada_ref_id'] = getattr(
            dim_espessura_polegada_ref,
            'id',
            dim_espessura_polegada_ref,
        )
    if (dimensao_codigo or '').strip():
        merged['dimensao_codigo'] = dimensao_codigo
    if (dimensao_descricao or '').strip():
        merged['dimensao_descricao'] = dimensao_descricao

    for chave, valor in (
        ('escala', escala),
        ('unidade_escala', unidade_escala),
        ('fluido', fluido),
    ):
        if colunas_manometro_mandam or valor is not None:
            merged[chave] = valor
    return merged


def polegadas_efetivas_produto(
    familia: FamiliaProduto | None,
    *,
    polegada_principal: Polegada | None,
    polegada_secundaria: Polegada | None,
    dim_aba_polegada: Polegada | None = None,
    dim_espessura_polegada: Polegada | None = None,
) -> tuple[Polegada | None, Polegada | None]:
    """Resolve polegada principal/secundária efetiva (CANTONEIRA_POLEGADA prioriza dim_*_polegada_ref)."""
    from apps.produtos.models import FamiliaProduto

    if familia and familia.tipo_dimensional == FamiliaProduto.TipoDimensional.CANTONEIRA_POLEGADA:
        return (
            dim_aba_polegada or polegada_principal,
            dim_espessura_polegada or polegada_secundaria,
        )
    return polegada_principal, polegada_secundaria


def produto_aplicar_codigo_completo(produto: Produto) -> None:
    from apps.produtos.models import Produto

    if produto.modo_codigo == Produto.ModoCodigo.MANUAL:
        produto.codigo_completo = (produto.codigo_completo or '').strip()
        return

    if produto.modo_codigo == Produto.ModoCodigo.LEGADO or produto.familia_id is None:
        produto.codigo_completo = produto.gerar_codigo_legado()
        return

    if not produto.familia_id:
        produto.codigo_completo = produto.gerar_codigo_legado()
        return

    familia = produto.familia
    pp_eff, ps_eff = polegadas_efetivas_produto(
        familia,
        polegada_principal=produto.polegada_principal_ref,
        polegada_secundaria=produto.polegada_secundaria_ref,
        dim_aba_polegada=produto.dim_aba_polegada_ref,
        dim_espessura_polegada=produto.dim_espessura_polegada_ref,
    )
    dimensoes_eff = montar_dimensoes_efetivas_produto(
        dimensoes_json=produto.dimensoes_json,
        dim_espessura_mm=produto.dim_espessura_mm,
        dim_largura_mm=produto.dim_largura_mm,
        dim_comprimento_mm=produto.dim_comprimento_mm,
        dim_altura_mm=produto.dim_altura_mm,
        dim_furo_mm=produto.dim_furo_mm,
        dim_aba_mm=produto.dim_aba_mm,
        dim_aba_polegada_ref=produto.dim_aba_polegada_ref,
        dim_espessura_polegada_ref=produto.dim_espessura_polegada_ref,
        dimensao_codigo=produto.dimensao_codigo,
        dimensao_descricao=produto.dimensao_descricao,
        escala=produto.escala,
        unidade_escala=produto.unidade_escala,
        fluido=produto.fluido,
        colunas_manometro_mandam=True,
    )
    codigo = montar_codigo_interno(
        familia,
        rosca=produto.rosca_conexao,
        schedule=produto.schedule_ref,
        schedule_secundario=produto.schedule_secundario_ref,
        polegada_principal=pp_eff,
        polegada_secundaria=ps_eff,
        od_mm=produto.od_mm,
        espessura_mm=produto.espessura_mm,
        comprimento_mm=produto.comprimento_mm,
        diametro_interno_mm=produto.diametro_interno_mm,
        diametro_mostrador_mm=produto.diametro_mostrador_mm,
        dimensoes=dimensoes_eff,
    )
    produto.codigo_completo = codigo
