"""Parser puro de XMLs de terceiros (NF-e e eventos SEFAZ) para o módulo de Representação.

Características:
- Zero efeito colateral em banco de dados e zero importação de modelos de `apps.fiscal`.
- Reutiliza apenas a função pura `extrair_tributos_item` para decompor impostos de itens.
- Suporta `finNFe` 1 (normal), 2 (complementar), 3 (ajuste) e 4 (devolução), `tpNF` 0 e 1,
  `NFref/refNFe`, `cobr/dup`, `compra/xPed`, `prod/xPed`, `ICMSTot` completo e `procEventoNFe`
  (`110111` cancelamento, `110110` carta de correção e demais eventos oficiais SEFAZ).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import xml.etree.ElementTree as ET
from typing import Any

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from apps.fiscal.services.imposto_item_xml import extrair_tributos_item


def _strip_ns(tag: str) -> str:
    if '}' in tag:
        return tag.split('}', 1)[1]
    return tag


def _find_child(elem: ET.Element | None, local_name: str) -> ET.Element | None:
    if elem is None:
        return None
    for child in elem:
        if _strip_ns(child.tag) == local_name:
            return child
    return None


def _find_children(elem: ET.Element | None, local_name: str) -> list[ET.Element]:
    if elem is None:
        return []
    return [child for child in elem if _strip_ns(child.tag) == local_name]


def _text(elem: ET.Element | None, local_name: str) -> str:
    child = _find_child(elem, local_name)
    if child is None or child.text is None:
        return ''
    return child.text.strip()


def _digits(value: str) -> str:
    return ''.join(ch for ch in (value or '') if ch.isdigit())


def _to_decimal(value: str | None) -> Decimal:
    raw = (value or '').strip().replace(',', '.')
    if not raw:
        return Decimal('0')
    try:
        return Decimal(raw)
    except Exception:
        return Decimal('0')


def _parse_dt(value: str) -> datetime | None:
    txt = (value or '').strip()
    if not txt:
        return None
    dt = parse_datetime(txt)
    if dt is not None:
        if timezone.is_naive(dt):
            return timezone.make_aware(dt, timezone.get_current_timezone())
        return dt
    d = parse_date(txt[:10])
    if d is not None:
        return timezone.make_aware(
            datetime(d.year, d.month, d.day, 0, 0, 0),
            timezone.get_current_timezone(),
        )
    return None


def _element_to_jsonable(elem: ET.Element) -> Any:
    children = list(elem)
    if not children:
        text = (elem.text or '').strip()
        if elem.attrib:
            return {'_attrib': dict(elem.attrib), '_text': text}
        return text
    out: dict[str, Any] = {}
    if elem.attrib:
        out['_attrib'] = dict(elem.attrib)
    for child in children:
        name = _strip_ns(child.tag)
        val = _element_to_jsonable(child)
        if name in out:
            if not isinstance(out[name], list):
                out[name] = [out[name]]
            out[name].append(val)
        else:
            out[name] = val
    return out


def _extrair_ibs_cbs_json(node: Any) -> tuple[Decimal, Decimal]:
    """Busca valores de IBS/CBS em estruturas da Reforma Tributária (IBSCBS / IBSCBSTot)."""
    if not isinstance(node, dict):
        return Decimal('0'), Decimal('0')
    ibs = Decimal('0')
    cbs = Decimal('0')
    stack = [node]
    while stack:
        cur = stack.pop()
        if isinstance(cur, list):
            stack.extend(cur)
            continue
        if not isinstance(cur, dict):
            continue
        for k, v in cur.items():
            kl = str(k).lower()
            if kl in ('vibs', 'vibstotal', 'vibsuf', 'vibsmun') and not isinstance(v, (dict, list)):
                ibs += _to_decimal(str(v))
            elif kl in ('vcbs', 'vcbstotal') and not isinstance(v, (dict, list)):
                cbs += _to_decimal(str(v))
            elif isinstance(v, (dict, list)):
                stack.append(v)
    return ibs, cbs


@dataclass
class ParsedItemNFeTerceiro:
    n_item: int
    c_prod: str
    x_prod: str
    ncm: str
    cfop: str
    u_com: str
    q_com: Decimal
    v_un_com: Decimal
    v_prod: Decimal
    v_desc: Decimal
    v_frete: Decimal
    v_seg: Decimal
    v_outro: Decimal
    v_ipi: Decimal
    v_icms: Decimal
    v_icms_st: Decimal
    v_pis: Decimal
    v_cofins: Decimal
    v_ibs: Decimal
    v_cbs: Decimal
    x_ped: str
    n_item_ped: str
    prod_json: dict[str, Any]
    imposto_json: dict[str, Any]


@dataclass
class ParsedNFeTerceiro:
    chave_acesso: str
    numero: str
    serie: str
    modelo: str
    data_emissao: datetime | None
    natureza_operacao: str
    finalidade_nfe: str
    tipo_nf: str
    chaves_referenciadas: list[str]
    cnpj_emitente: str
    razao_emitente: str
    cnpj_destinatario: str
    razao_destinatario: str
    numero_pedido_xml: str
    v_prod: Decimal
    v_nf: Decimal
    v_ipi: Decimal
    v_icms: Decimal
    v_icms_st: Decimal
    v_frete: Decimal
    v_seg: Decimal
    v_desc: Decimal
    v_outro: Decimal
    v_pis: Decimal
    v_cofins: Decimal
    v_ibs: Decimal
    v_cbs: Decimal
    totais_json: dict[str, Any]
    duplicatas: list[dict[str, Any]]
    prot_json: dict[str, Any]
    cstat: str
    itens: list[ParsedItemNFeTerceiro] = field(default_factory=list)


@dataclass
class ParsedEventoTerceiro:
    chave_acesso: str
    tp_evento: str
    n_seq_evento: int
    dh_evento: datetime | None
    protocolo: str
    id_evento: str
    desc_evento: str
    x_just: str
    x_correcao: str
    cstat: str
    x_motivo: str
    evento_json: dict[str, Any]


class XmlTerceiroParseError(ValueError):
    """Erro estrutural na leitura de XML de NF-e ou evento SEFAZ de terceiro."""


def _find_descendant(root: ET.Element, local_name: str) -> ET.Element | None:
    if _strip_ns(root.tag) == local_name:
        return root
    for elem in root.iter():
        if _strip_ns(elem.tag) == local_name:
            return elem
    return None


def parse_xml_bytes_root(raw_bytes: bytes) -> ET.Element:
    if not raw_bytes:
        raise XmlTerceiroParseError('Arquivo XML vazio.')
    try:
        return ET.fromstring(raw_bytes)
    except ET.ParseError as exc:
        raise XmlTerceiroParseError(f'XML malformado: {exc}') from exc


def detectar_tipo_xml_terceiro(raw_bytes: bytes) -> tuple[str, ET.Element]:
    root = parse_xml_bytes_root(raw_bytes)
    tag = _strip_ns(root.tag)
    if tag in ('procEventoNFe', 'evento', 'retEvento', 'envEvento') or _find_descendant(
        root, 'infEvento'
    ) is not None:
        return 'EVENTO', root
    if tag in ('nfeProc', 'NFe', 'infNFe') or _find_descendant(root, 'infNFe') is not None:
        return 'NFE', root
    raise XmlTerceiroParseError(
        f'Estrutura XML não reconhecida como NF-e ou Evento SEFAZ (raiz: {tag}).'
    )


def parse_nfe_terceiro_element(root: ET.Element) -> ParsedNFeTerceiro:
    inf_nfe = _find_descendant(root, 'infNFe')
    if inf_nfe is None:
        raise XmlTerceiroParseError('Tag <infNFe> não localizada no XML.')

    raw_id = (inf_nfe.attrib.get('Id') or '').strip()
    chave = _digits(raw_id)

    prot_nfe = _find_descendant(root, 'protNFe')
    inf_prot = _find_child(prot_nfe, 'infProt')
    if not chave and inf_prot is not None:
        chave = _digits(_text(inf_prot, 'chNFe'))
    if len(chave) != 44:
        raise XmlTerceiroParseError(
            f'Chave de acesso NF-e inválida ou ausente (esperados 44 dígitos, encontrados {len(chave)}).'
        )

    ide = _find_child(inf_nfe, 'ide')
    if ide is None:
        raise XmlTerceiroParseError('Tag <ide> não localizada na NF-e.')

    numero = _text(ide, 'nNF')
    serie = _text(ide, 'serie')
    modelo = _text(ide, 'mod') or '55'
    if modelo not in ('55', '65'):
        raise XmlTerceiroParseError(f'Modelo fiscal {modelo} não suportado para NF-e de terceiro.')
    data_emissao = _parse_dt(_text(ide, 'dhEmi') or _text(ide, 'dEmi'))
    natureza_operacao = _text(ide, 'natOp')[:160]
    finalidade_nfe = (_text(ide, 'finNFe') or '1')[:2]
    tipo_nf = (_text(ide, 'tpNF') or '1')[:2]

    chaves_ref: list[str] = []
    for nf_ref in _find_children(ide, 'NFref'):
        ref = _digits(_text(nf_ref, 'refNFe'))
        if len(ref) == 44 and ref not in chaves_ref:
            chaves_ref.append(ref)

    emit = _find_child(inf_nfe, 'emit')
    dest = _find_child(inf_nfe, 'dest')
    cnpj_emitente = _digits(_text(emit, 'CNPJ') or _text(emit, 'CPF'))
    razao_emitente = _text(emit, 'xNome')[:255]
    cnpj_destinatario = _digits(_text(dest, 'CNPJ') or _text(dest, 'CPF'))
    razao_destinatario = _text(dest, 'xNome')[:255]

    if not cnpj_emitente:
        raise XmlTerceiroParseError('CNPJ/CPF do emitente não localizado na tag <emit>.')

    compra = _find_child(inf_nfe, 'compra')
    numero_pedido_xml = _text(compra, 'xPed')[:80]

    total = _find_child(inf_nfe, 'total')
    icms_tot = _find_child(total, 'ICMSTot')
    totais_json = _element_to_jsonable(total) if total is not None else {}
    if not isinstance(totais_json, dict):
        totais_json = {}

    v_ibs_tot, v_cbs_tot = _extrair_ibs_cbs_json(totais_json.get('IBSCBSTot'))

    duplicatas: list[dict[str, Any]] = []
    cobr = _find_child(inf_nfe, 'cobr')
    if cobr is not None:
        for dup in _find_children(cobr, 'dup'):
            duplicatas.append(
                {
                    'nDup': _text(dup, 'nDup') or f'{len(duplicatas) + 1:03d}',
                    'dVenc': _text(dup, 'dVenc'),
                    'vDup': str(_to_decimal(_text(dup, 'vDup'))),
                }
            )

    prot_json = _element_to_jsonable(inf_prot) if inf_prot is not None else {}
    if not isinstance(prot_json, dict):
        prot_json = {}
    cstat = _text(inf_prot, 'cStat')

    itens: list[ParsedItemNFeTerceiro] = []
    for idx, det in enumerate(_find_children(inf_nfe, 'det'), start=1):
        n_item_raw = (det.attrib.get('nItem') or str(idx)).strip()
        try:
            n_item = int(n_item_raw)
        except ValueError:
            n_item = idx
        prod = _find_child(det, 'prod')
        imposto = _find_child(det, 'imposto')
        prod_json = _element_to_jsonable(prod) if prod is not None else {}
        imposto_json = _element_to_jsonable(imposto) if imposto is not None else {}
        if not isinstance(prod_json, dict):
            prod_json = {}
        if not isinstance(imposto_json, dict):
            imposto_json = {}

        tributos = extrair_tributos_item(prod_json, imposto_json)
        v_ibs_item, v_cbs_item = _extrair_ibs_cbs_json(imposto_json.get('IBSCBS'))
        x_ped_item = _text(prod, 'xPed')[:80]
        if not numero_pedido_xml and x_ped_item:
            numero_pedido_xml = x_ped_item

        itens.append(
            ParsedItemNFeTerceiro(
                n_item=n_item,
                c_prod=_text(prod, 'cProd')[:80],
                x_prod=(_text(prod, 'xProd') or f'Item {n_item}')[:255],
                ncm=_digits(_text(prod, 'NCM'))[:16],
                cfop=_digits(_text(prod, 'CFOP'))[:8],
                u_com=_text(prod, 'uCom')[:16],
                q_com=_to_decimal(_text(prod, 'qCom')),
                v_un_com=_to_decimal(_text(prod, 'vUnCom')),
                v_prod=_to_decimal(_text(prod, 'vProd')),
                v_desc=_to_decimal(_text(prod, 'vDesc')),
                v_frete=_to_decimal(_text(prod, 'vFrete')),
                v_seg=_to_decimal(_text(prod, 'vSeg')),
                v_outro=_to_decimal(_text(prod, 'vOutro')),
                v_ipi=tributos['valor_ipi'],
                v_icms=tributos['valor_icms'],
                v_icms_st=tributos['valor_icms_st'],
                v_pis=tributos['valor_pis'],
                v_cofins=tributos['valor_cofins'],
                v_ibs=v_ibs_item,
                v_cbs=v_cbs_item,
                x_ped=x_ped_item,
                n_item_ped=_text(prod, 'nItemPed')[:20],
                prod_json=prod_json,
                imposto_json=imposto_json,
            )
        )

    return ParsedNFeTerceiro(
        chave_acesso=chave,
        numero=numero[:20],
        serie=serie[:10],
        modelo=modelo[:4],
        data_emissao=data_emissao,
        natureza_operacao=natureza_operacao,
        finalidade_nfe=finalidade_nfe,
        tipo_nf=tipo_nf,
        chaves_referenciadas=chaves_ref,
        cnpj_emitente=cnpj_emitente,
        razao_emitente=razao_emitente,
        cnpj_destinatario=cnpj_destinatario,
        razao_destinatario=razao_destinatario,
        numero_pedido_xml=numero_pedido_xml,
        v_prod=_to_decimal(_text(icms_tot, 'vProd')),
        v_nf=_to_decimal(_text(icms_tot, 'vNF')),
        v_ipi=_to_decimal(_text(icms_tot, 'vIPI')),
        v_icms=_to_decimal(_text(icms_tot, 'vICMS')),
        v_icms_st=_to_decimal(_text(icms_tot, 'vST')),
        v_frete=_to_decimal(_text(icms_tot, 'vFrete')),
        v_seg=_to_decimal(_text(icms_tot, 'vSeg')),
        v_desc=_to_decimal(_text(icms_tot, 'vDesc')),
        v_outro=_to_decimal(_text(icms_tot, 'vOutro')),
        v_pis=_to_decimal(_text(icms_tot, 'vPIS')),
        v_cofins=_to_decimal(_text(icms_tot, 'vCOFINS')),
        v_ibs=v_ibs_tot,
        v_cbs=v_cbs_tot,
        totais_json=totais_json,
        duplicatas=duplicatas,
        prot_json=prot_json,
        cstat=cstat,
        itens=itens,
    )


def parse_evento_sefaz_element(root: ET.Element) -> ParsedEventoTerceiro:
    inf_ev_evento = None
    inf_ev_ret = None
    for elem in root.iter():
        tag = _strip_ns(elem.tag)
        if tag == 'evento' and inf_ev_evento is None:
            inf_ev_evento = _find_child(elem, 'infEvento')
        elif tag == 'retEvento' and inf_ev_ret is None:
            inf_ev_ret = _find_child(elem, 'infEvento')

    if inf_ev_evento is None:
        inf_ev_evento = _find_descendant(root, 'infEvento')
    if inf_ev_evento is None:
        raise XmlTerceiroParseError('Tag <infEvento> não localizada no XML de evento SEFAZ.')

    chave = _digits(_text(inf_ev_evento, 'chNFe') or _text(inf_ev_ret, 'chNFe'))
    if len(chave) != 44:
        raise XmlTerceiroParseError('Chave <chNFe> inválida ou ausente no XML de evento SEFAZ.')

    tp_evento = (_text(inf_ev_evento, 'tpEvento') or _text(inf_ev_ret, 'tpEvento'))[:12]
    seq_raw = _text(inf_ev_evento, 'nSeqEvento') or _text(inf_ev_ret, 'nSeqEvento') or '1'
    try:
        n_seq = max(1, int(seq_raw))
    except ValueError:
        n_seq = 1

    det_evento = _find_child(inf_ev_evento, 'detEvento')
    dh_evento = _parse_dt(
        _text(inf_ev_evento, 'dhEvento')
        or _text(inf_ev_ret, 'dhRegEvento')
    )
    protocolo = (_text(inf_ev_ret, 'nProt') or _text(det_evento, 'nProt'))[:64]
    id_evento = (inf_ev_evento.attrib.get('Id') or '')[:80]
    desc_evento = (_text(det_evento, 'descEvento') or _text(inf_ev_ret, 'xEvento'))[:255]
    x_just = _text(det_evento, 'xJust')
    x_correcao = _text(det_evento, 'xCorrecao')
    cstat = _text(inf_ev_ret, 'cStat')
    x_motivo = _text(inf_ev_ret, 'xMotivo')

    evento_json = _element_to_jsonable(root)
    if not isinstance(evento_json, dict):
        evento_json = {'raw': evento_json}

    return ParsedEventoTerceiro(
        chave_acesso=chave,
        tp_evento=tp_evento,
        n_seq_evento=n_seq,
        dh_evento=dh_evento,
        protocolo=protocolo,
        id_evento=id_evento,
        desc_evento=desc_evento,
        x_just=x_just,
        x_correcao=x_correcao,
        cstat=cstat,
        x_motivo=x_motivo,
        evento_json=evento_json,
    )
