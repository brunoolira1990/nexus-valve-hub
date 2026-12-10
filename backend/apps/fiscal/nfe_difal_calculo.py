"""Cálculo DIFAL/FCP destino (ICMSUFDest) para NF-e Saída — consumidor final não contribuinte."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from apps.regras_fiscais.models import RegraFiscalSaida


def _text(val) -> str:
    return (str(val) if val is not None else '').strip()


def _dec(val) -> Decimal:
    if val is None or val == '':
        return Decimal('0')
    try:
        return Decimal(str(val).replace(',', '.'))
    except Exception:
        return Decimal('0')


def _q2(val: Decimal) -> str:
    return str(val.quantize(Decimal('0.01')))


def _norm_uf(uf: str) -> str:
    return _text(uf).upper()[:2]


IND_IE_DEST_ELEGIVEL_ICMS_UF_DEST = frozenset({'2', '9'})


def operacao_permite_icms_uf_dest(
    *,
    tp_nf: str | None = '1',
    id_dest: str | None = None,
    ind_final: str | None = None,
    ind_ie_dest: str | None = None,
    exigir_ind_ie_dest_9_xml: bool = False,
) -> tuple[bool, str]:
    """Regra SEFAZ NT 2015.003 (NA01-20 / cStat 695) para o grupo ICMSUFDest.

    O grupo ICMSUFDest só pode constar no XML quando a operação for simultaneamente:
    - saída (tpNF=1),
    - interestadual (idDest=2),
    - consumidor final (indFinal=1),
    - destinatário elegível: no cálculo/conferência aceita indIEDest=2 (isento no
      cadastro) ou indIEDest=9 (não contribuinte); no XML final (exigir_ind_ie_dest_9_xml=True),
      SEFAZ exige estritamente indIEDest=9 junto a ICMSUFDest (indIEDest=2 + ICMSUFDest
      gera rejeição 695 na SEFAZ).
    """
    tp = _text(tp_nf) or '1'
    dest_op = _text(id_dest)
    final = _text(ind_final)
    ie_dest = _text(ind_ie_dest)

    if tp != '1':
        return False, f'operação não é de saída (tpNF={tp})'
    if dest_op != '2':
        return False, f'operação não é interestadual (idDest={dest_op or "não informado"})'
    if final != '1':
        return False, f'operação não é para consumidor final (indFinal={final or "0"})'
    if exigir_ind_ie_dest_9_xml:
        if ie_dest != '9':
            if ie_dest == '1':
                return False, 'destinatário é contribuinte de ICMS (indIEDest=1)'
            if ie_dest == '2':
                return (
                    False,
                    'XML com indIEDest=2 junto a ICMSUFDest (SEFAZ exige indIEDest=9 com ICMSUFDest)',
                )
            return (
                False,
                f'destinatário não é não contribuinte (indIEDest={ie_dest or "não informado"})',
            )
    elif ie_dest not in IND_IE_DEST_ELEGIVEL_ICMS_UF_DEST:
        if ie_dest == '1':
            return False, 'destinatário é contribuinte de ICMS (indIEDest=1)'
        return (
            False,
            f'destinatário não é elegível para ICMSUFDest (indIEDest={ie_dest or "não informado"})',
        )
    return True, ''


def itens_possuem_difal_xml(itens: list[dict[str, Any]] | None) -> bool:
    """Indica se ao menos um item do payload serializará grupo ICMSUFDest no XML."""
    from apps.fiscal.snapshot_fiscal_helpers import resolver_difal_snapshot_linha

    for linha in itens or []:
        if difal_emitido_no_item(resolver_difal_snapshot_linha(linha)):
            return True
    return False


def resolver_ind_ie_dest_xml(
    ind_ie_dest: str | None,
    *,
    tp_nf: str | None = '1',
    id_dest: str | None = None,
    ind_final: str | None = None,
    possui_difal: bool = False,
) -> str:
    """Resolve indIEDest no XML para evitar rejeição SEFAZ cStat 695.

    Quando a operação é saída interestadual para consumidor final com DIFAL/ICMSUFDest
    aplicado e o cadastro do destinatário tem indIEDest='2' (isento de IE), o XML
    deve sair com indIEDest='9' (não contribuinte) — nunca indIEDest='2' + ICMSUFDest.
    """
    ie_dest = _text(ind_ie_dest)
    if not possui_difal or ie_dest != '2':
        return ie_dest
    permite, _ = operacao_permite_icms_uf_dest(
        tp_nf=tp_nf,
        id_dest=id_dest,
        ind_final=ind_final,
        ind_ie_dest=ie_dest,
        exigir_ind_ie_dest_9_xml=False,
    )
    return '9' if permite else ie_dest


def operacao_permite_icms_uf_dest_dados(
    dados: dict[str, Any],
    *,
    nfe_saida: Any = None,
) -> tuple[bool, str]:
    """Avalia elegibilidade do grupo ICMSUFDest a partir do payload de serialização XML."""
    from apps.fiscal.nfe_destinatario_fiscal import eh_devolucao_ao_fornecedor
    from apps.fiscal.nfe_operacao_fiscal_indicadores import normalizar_ind_final
    from apps.fiscal.nfe_xml_higienizacao import normalizar_ie_xml

    ide = dados.get('ide') or {}
    dest = dados.get('destinatario') or {}
    tp_nf = _text(ide.get('tp_nf') or ide.get('tpNF')) or '1'
    id_dest = _text(ide.get('id_dest') or ide.get('idDest')) or '1'

    if nfe_saida is not None:
        if eh_devolucao_ao_fornecedor(nfe_saida):
            ind_final = '0'
        else:
            ind_final = normalizar_ind_final(getattr(nfe_saida, 'ind_final', None))
    else:
        raw_ind_final = ide.get('ind_final')
        if raw_ind_final is None:
            raw_ind_final = ide.get('indFinal')
        ind_final = normalizar_ind_final(raw_ind_final) if raw_ind_final is not None else '1'

    raw_ind_ie = _text(dest.get('ind_ie_dest') or dest.get('indIEDest'))
    if not raw_ind_ie:
        dest_ie = normalizar_ie_xml(dest.get('ie'))
        raw_ind_ie = '1' if dest_ie else '9'

    return operacao_permite_icms_uf_dest(
        tp_nf=tp_nf,
        id_dest=id_dest,
        ind_final=ind_final,
        ind_ie_dest=raw_ind_ie,
    )


def operacao_permite_icms_uf_dest_nf(
    nf: Any,
    *,
    perfil_nf: Any = None,
    uf_origem: str = '',
    uf_destino: str = '',
) -> tuple[bool, str]:
    """Avalia elegibilidade do grupo ICMSUFDest a partir da instância NFeSaida."""
    from apps.fiscal.nfe_destinatario_fiscal import (
        eh_devolucao_ao_fornecedor,
        resolver_perfil_destinatario_nf,
    )
    from apps.fiscal.nfe_operacao_fiscal_indicadores import normalizar_ind_final
    from apps.fiscal.nfe_saida_atualizar_impostos import _uf_destino_nf, _uf_origem_nf

    perfil = perfil_nf if perfil_nf is not None else resolver_perfil_destinatario_nf(nf)
    ufo = _norm_uf(uf_origem) or _norm_uf(_uf_origem_nf(nf))
    ufd = _norm_uf(uf_destino) or _norm_uf(_uf_destino_nf(nf))
    id_dest = '2' if (len(ufo) == 2 and len(ufd) == 2 and ufo != ufd) else '1'
    ind_final = '0' if eh_devolucao_ao_fornecedor(nf) else normalizar_ind_final(getattr(nf, 'ind_final', None))
    return operacao_permite_icms_uf_dest(
        tp_nf='1',
        id_dest=id_dest,
        ind_final=ind_final,
        ind_ie_dest=getattr(perfil, 'ind_ie_dest', ''),
    )


def deve_aplicar_difal(
    *,
    uf_origem: str,
    uf_destino: str,
    destinatario_contribuinte: str,
    consumidor_final: bool | None,
    regra: RegraFiscalSaida | None,
    ind_ie_dest: str | None = None,
    id_dest: str | None = None,
) -> bool:
    ufo = _norm_uf(uf_origem)
    ufd = _norm_uf(uf_destino)
    if len(ufo) != 2 or len(ufd) != 2 or ufo == ufd:
        return False
    if id_dest is not None and _text(id_dest) != '2':
        return False
    if destinatario_contribuinte == RegraFiscalSaida.DestinatarioContribuinte.CONTRIBUINTE:
        return False
    if ind_ie_dest is not None and _text(ind_ie_dest) not in IND_IE_DEST_ELEGIVEL_ICMS_UF_DEST:
        return False
    if consumidor_final is not True:
        return False
    if regra is None or not regra.difal_aplicavel:
        return False
    return True


@dataclass(frozen=True)
class AliquotasDifalResolvidas:
    aliquota_interestadual: Decimal
    aliquota_interna_destino: Decimal
    aliquota_fcp: Decimal
    fontes: list[str] = field(default_factory=list)
    pendencias: list[str] = field(default_factory=list)
    usa_base_dupla: bool = False


def _registro_uf_destino(uf_destino: str) -> Any:
    """Linha da UF destino na tabela de referência (alíquotas + regime de base); None se não cadastrada."""
    from apps.regras_fiscais.models import AliquotaIcmsUF

    ufd = _norm_uf(uf_destino)
    if len(ufd) != 2:
        return None
    return AliquotaIcmsUF.objects.filter(uf=ufd, ativo=True).first()


def resolver_aliquotas_difal(
    regra: RegraFiscalSaida,
    *,
    uf_destino: str,
    nome_item: str = '',
) -> AliquotasDifalResolvidas:
    """Resolve alíquotas por UF destino: override na regra > tabela de alíquotas > sem origem (pendência).

    Sem a tabela, uma regra genérica (uf_destino vazio) aplicava a mesma alíquota
    interna a todos os estados; a resolução por UF elimina essa base única.
    """
    prefixo = f'Regra fiscal #{regra.pk}'
    if nome_item:
        prefixo = f'{nome_item} — {prefixo}'
    pendencias: list[str] = []
    fontes: list[str] = []
    tab = _registro_uf_destino(uf_destino)
    ali_tab_interna = _dec(tab.aliquota_interna) if tab is not None else Decimal('0')
    ali_tab_inter = _dec(tab.aliquota_interestadual) if tab is not None else Decimal('0')

    ali_inter = _dec(regra.aliquota_icms_interestadual)
    if ali_inter > 0:
        fontes.append('interestadual:regra')
    else:
        ali_inter = ali_tab_inter
        if ali_inter > 0:
            fontes.append('interestadual:tabela_uf')
    if ali_inter <= 0:
        pendencias.append(f'{prefixo}: informe alíquota ICMS interestadual para DIFAL.')

    ali_dest = _dec(regra.aliquota_icms_interna_destino)
    if ali_dest > 0:
        fontes.append('interna_destino:regra')
    else:
        if ali_tab_interna > 0:
            ali_dest = ali_tab_interna
            fontes.append('interna_destino:tabela_uf')
        else:
            ufd = _norm_uf(uf_destino) or 'destino'
            pendencias.append(f'{prefixo}: informe alíquota ICMS interna da UF {ufd} para DIFAL.')

    usa_base_dupla = tab is not None and bool(tab.usa_base_dupla)
    if usa_base_dupla:
        fontes.append('base_dupla:tabela_uf')

    p_fcp = Decimal('0')
    if regra.fcp_aplicavel:
        p_fcp = _dec(regra.aliquota_fcp)
        if p_fcp <= 0 and tab is not None and _dec(tab.aliquota_fcp) > 0:
            p_fcp = _dec(tab.aliquota_fcp)
            fontes.append('fcp:tabela_uf')
        if p_fcp < 0:
            pendencias.append(f'{prefixo}: alíquota FCP destino inválida.')

    return AliquotasDifalResolvidas(
        aliquota_interestadual=ali_inter,
        aliquota_interna_destino=ali_dest,
        aliquota_fcp=p_fcp,
        fontes=fontes,
        pendencias=pendencias,
        usa_base_dupla=usa_base_dupla,
    )


@dataclass(frozen=True)
class MetodoBaseDIFAL:
    """Regime de base da UF resolvida (tabela AliquotaIcmsUF) na data de referência."""

    usa_base_dupla: bool | None
    vigencia_usada: date | None
    memoria: dict[str, Any] = field(default_factory=dict)
    pendencias: tuple[str, ...] = field(default_factory=tuple)


def determinar_metodo_base_difal(uf_resolvida: str, data: date) -> MetodoBaseDIFAL:
    """Método de base (única/dupla) pela legislação da UF RESOLVIDA — sem fallback geográfico.

    Sem linha vigente em ``AliquotaIcmsUF`` devolve ``usa_base_dupla=None`` e pendência;
    o chamador bloqueia a conclusão automática (R5/R6). Vigência NULL é lida como
    "vigente desde sempre" (o seed não inventa data) e perde para uma linha datada.
    """
    from django.db.models import F, Q

    from apps.regras_fiscais.models import AliquotaIcmsUF

    uf = _norm_uf(uf_resolvida)
    if len(uf) != 2:
        return MetodoBaseDIFAL(
            usa_base_dupla=None,
            vigencia_usada=None,
            memoria={'uf': uf or '', 'fonte': 'sem_uf_resolvida'},
            pendencias=('UF de destino do DIFAL não resolvida — método de base indefinido.',),
        )
    linha = (
        AliquotaIcmsUF.objects.filter(uf=uf, ativo=True)
        .filter(Q(vigencia_inicio__isnull=True) | Q(vigencia_inicio__lte=data))
        .order_by(F('vigencia_inicio').desc(nulls_last=True), '-pk')
        .first()
    )
    if linha is None:
        return MetodoBaseDIFAL(
            usa_base_dupla=None,
            vigencia_usada=None,
            memoria={'uf': uf, 'fonte': 'tabela_aliquota_uf_sem_vigencia'},
            pendencias=(
                f'Sem alíquota ICMS cadastrada e vigente para a UF {uf} em {data:%d/%m/%Y} — '
                'DIFAL não pode ser calculado (cadastre a UF na tabela de alíquotas).',
            ),
        )
    return MetodoBaseDIFAL(
        usa_base_dupla=bool(linha.usa_base_dupla),
        vigencia_usada=linha.vigencia_inicio,
        memoria={
            'uf': uf,
            'usa_base_dupla': bool(linha.usa_base_dupla),
            'vigencia_inicio': linha.vigencia_inicio.isoformat() if linha.vigencia_inicio else '',
            'aliquota_interna': _q2(_dec(linha.aliquota_interna)),
            'aliquota_interestadual': _q2(_dec(linha.aliquota_interestadual)),
            'fonte': 'tabela_aliquota_uf',
        },
    )


def validar_parametros_difal_regra(
    regra: RegraFiscalSaida,
    *,
    uf_destino: str = '',
    nome_item: str = '',
) -> list[str]:
    if not regra.difal_aplicavel:
        return []
    return resolver_aliquotas_difal(regra, uf_destino=uf_destino, nome_item=nome_item).pendencias


@dataclass(frozen=True)
class CalculoDifalBase:
    """BC do estado de destino, DIFAL e regime de base aplicados ao item."""

    base_uf_dest: Decimal
    icms_uf_dest: Decimal
    tipo_base: str


def calcular_difal_na_base(
    valor_base: Decimal,
    *,
    aliquota_interestadual: Decimal,
    aliquota_interna: Decimal,
    usa_base_dupla: bool,
) -> CalculoDifalBase:
    """DIFAL do item no regime da UF destino.

    Base única: DIFAL = BC × (interna − interestadual).
    Base dupla ("por dentro"): ICMS interestadual destacado primeiro, a BC do destino é
    recomposta dentro do próprio ICMS interno e só então se desconta o interestadual.
    """
    base = max(valor_base, Decimal('0')).quantize(Decimal('0.01'))
    divisor = Decimal('1') - aliquota_interna / Decimal('100')
    # Alíquota interna ≥ 100% só vem de erro de cadastro na tabela; cair na base única
    # mantém a emissão de pé em vez de estourar ZeroDivisionError no item.
    if usa_base_dupla and divisor > 0:
        v_icms_inter = base * aliquota_interestadual / Decimal('100')
        base_dupla = (base - v_icms_inter) / divisor
        difal = base_dupla * aliquota_interna / Decimal('100') - v_icms_inter
        return CalculoDifalBase(
            base_uf_dest=base_dupla.quantize(Decimal('0.01')),
            icms_uf_dest=max(difal, Decimal('0')).quantize(Decimal('0.01')),
            tipo_base='DUPLA',
        )

    difal_pct = max(aliquota_interna - aliquota_interestadual, Decimal('0'))
    return CalculoDifalBase(
        base_uf_dest=base,
        icms_uf_dest=(base * difal_pct / Decimal('100')).quantize(Decimal('0.01')),
        tipo_base='UNICA',
    )


def calcular_difal_item(
    valor_base: Decimal,
    regra: RegraFiscalSaida,
    *,
    aliquotas: AliquotasDifalResolvidas | None = None,
) -> dict[str, Any]:
    """Retorna snapshot DIFAL por item (valores monetários em string com 2 casas)."""
    ali_inter = (
        aliquotas.aliquota_interestadual
        if aliquotas is not None
        else _dec(regra.aliquota_icms_interestadual)
    )
    ali_dest = (
        aliquotas.aliquota_interna_destino
        if aliquotas is not None
        else _dec(regra.aliquota_icms_interna_destino)
    )
    usa_base_dupla = aliquotas.usa_base_dupla if aliquotas is not None else False
    calculo = calcular_difal_na_base(
        valor_base,
        aliquota_interestadual=ali_inter,
        aliquota_interna=ali_dest,
        usa_base_dupla=usa_base_dupla,
    )
    base = calculo.base_uf_dest
    v_icms_uf_dest = calculo.icms_uf_dest
    v_icms_uf_remet = Decimal('0')

    p_fcp = Decimal('0')
    v_fcp = Decimal('0')
    if regra.fcp_aplicavel:
        p_fcp = (
            aliquotas.aliquota_fcp
            if aliquotas is not None
            else _dec(regra.aliquota_fcp)
        )
        if p_fcp > 0:
            v_fcp = (base * p_fcp / Decimal('100')).quantize(Decimal('0.01'))

    snapshot = {
        'aplicavel': True,
        'tipo_base': calculo.tipo_base,
        'v_bc_uf_dest': _q2(base),
        'v_bc_fcp_uf_dest': _q2(base),
        'p_fcp_uf_dest': _q2(p_fcp),
        'p_icms_uf_dest': _q2(ali_dest),
        'p_icms_inter': _q2(ali_inter),
        'p_icms_inter_part': '100.00',
        'v_fcp_uf_dest': _q2(v_fcp),
        'v_icms_uf_dest': _q2(v_icms_uf_dest),
        'v_icms_uf_remet': _q2(v_icms_uf_remet),
    }
    if aliquotas is not None and aliquotas.fontes:
        snapshot['fontes_aliquota'] = ','.join(aliquotas.fontes)
    return snapshot


def difal_emitido_no_item(difal: dict[str, Any] | None) -> bool:
    """Indica se o item deve ter grupo ICMSUFDest no XML (mesma regra da serialização)."""
    if not difal:
        return False
    if difal.get('aplicavel') in (True, 'True', 'true', '1', 1):
        return True
    if _dec(difal.get('v_icms_uf_dest')) > 0:
        return True
    if _dec(difal.get('v_fcp_uf_dest')) > 0:
        return True
    return False


def valores_difal_item_xml(difal: dict[str, Any]) -> dict[str, Decimal] | None:
    """Valores do ICMSUFDest efetivamente emitidos no XML do item."""
    if not difal_emitido_no_item(difal):
        return None
    p_fcp = _dec(difal.get('p_fcp_uf_dest'))
    v_fcp_raw = _dec(difal.get('v_fcp_uf_dest'))
    v_fcp = v_fcp_raw if (p_fcp > 0 or v_fcp_raw > 0) else Decimal('0')
    return {
        'v_icms_uf_dest': _dec(difal.get('v_icms_uf_dest')),
        'v_fcp_uf_dest': v_fcp,
        'v_icms_uf_remet': _dec(difal.get('v_icms_uf_remet')),
    }


CHAVES_TOTAIS_DIFAL = ('v_fcp_uf_dest', 'v_icms_uf_dest', 'v_icms_uf_remet')


class NFeDifalXmlInconsistenteError(ValueError):
    """ICMSTot DIFAL/FCP divergente dos itens — SEFAZ rejeita (ex.: cStat 798)."""


def agregar_totais_difal(snapshots_difal: list[dict[str, Any]]) -> dict[str, str]:
    """Soma DIFAL/FCP alinhada ao que é serializado por item (evita cStat 798)."""
    v_fcp = Decimal('0')
    v_dest = Decimal('0')
    v_remet = Decimal('0')
    for raw in snapshots_difal:
        valores = valores_difal_item_xml(raw or {})
        if not valores:
            continue
        v_dest += valores['v_icms_uf_dest']
        v_fcp += valores['v_fcp_uf_dest']
        v_remet += valores['v_icms_uf_remet']
    if v_dest <= 0 and v_fcp <= 0 and v_remet <= 0:
        return {}
    out: dict[str, str] = {}
    if v_dest > 0:
        out['v_icms_uf_dest'] = _q2(v_dest)
    if v_fcp > 0:
        out['v_fcp_uf_dest'] = _q2(v_fcp)
    if v_remet > 0:
        out['v_icms_uf_remet'] = _q2(v_remet)
    return out


def coletar_snapshots_difal_de_linhas(linhas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from apps.fiscal.snapshot_fiscal_helpers import resolver_difal_snapshot_linha

    return [resolver_difal_snapshot_linha(linha) for linha in linhas]


def _attr_dec(obj: object | None, *names: str) -> Decimal:
    if obj is None:
        return Decimal('0')
    for name in names:
        val = getattr(obj, name, None)
        if val is not None:
            return _dec(val)
    return Decimal('0')


def _icms_grupo_det(det) -> object | None:
    imposto = det.imposto
    return (
        getattr(imposto, 'ICMS', None)
        or getattr(imposto, 'Icms', None)
        or getattr(imposto, 'icms', None)
    )


def _valor_nao_classe(obj: object, *attrs: str) -> object | None:
    """Retorna o primeiro atributo de instância (ignora classes aninhadas de bindings xsdata)."""
    for attr in attrs:
        val = getattr(obj, attr, None)
        if val is not None and not isinstance(val, type):
            return val
    return None


def _icms_uf_dest_det(det) -> object | None:
    imposto = det.imposto
    ufdest = _valor_nao_classe(imposto, 'ICMSUFDest', 'Icmsufdest', 'icmsufdest')
    if ufdest is not None:
        return ufdest
    icms = _icms_grupo_det(det)
    if icms is None:
        return None
    return _valor_nao_classe(icms, 'ICMSUFDest', 'Icmsufdest', 'icmsufdest')


def _valor_vfcp_uf_dest_item(ufdest: object | None) -> Decimal:
    return _attr_dec(ufdest, 'vFCPUFDest', 'vFcpufdest', 'v_fcpufdest', 'vfcpufdest')


def _valor_vicms_uf_dest_item(ufdest: object | None) -> Decimal:
    return _attr_dec(ufdest, 'vICMSUFDest', 'vIcmsufdest', 'v_icmsufdest', 'vicmsufdest')


def _valor_vicms_uf_remet_item(ufdest: object | None) -> Decimal:
    return _attr_dec(ufdest, 'vICMSUFRemet', 'vIcmsufremet', 'v_icmsufremet', 'vicmsufremet')


def agregar_totais_difal_de_det(det_list: list) -> dict[str, str]:
    """Soma DIFAL/FCP a partir dos grupos ICMSUFDest já montados nos itens do XML."""
    v_fcp = Decimal('0')
    v_dest = Decimal('0')
    v_remet = Decimal('0')
    for det in det_list or []:
        ufdest = _icms_uf_dest_det(det)
        if ufdest is None:
            continue
        v_dest += _valor_vicms_uf_dest_item(ufdest)
        v_fcp += _valor_vfcp_uf_dest_item(ufdest)
        v_remet += _valor_vicms_uf_remet_item(ufdest)
    if v_dest <= 0 and v_fcp <= 0 and v_remet <= 0:
        return {}
    out: dict[str, str] = {}
    if v_dest > 0:
        out['v_icms_uf_dest'] = _q2(v_dest)
    if v_fcp > 0:
        out['v_fcp_uf_dest'] = _q2(v_fcp)
    if v_remet > 0:
        out['v_icms_uf_remet'] = _q2(v_remet)
    return out


def _validar_snapshots_vs_det_difal(snap_tot: dict[str, str], det_tot: dict[str, str]) -> None:
    """Bloqueia XML quando snapshots têm DIFAL/FCP mas o item não serializou ICMSUFDest."""
    checks = (
        ('v_fcp_uf_dest', 'FCP UF destino'),
        ('v_icms_uf_dest', 'ICMS UF destino'),
        ('v_icms_uf_remet', 'ICMS UF remetente'),
    )
    for key, label in checks:
        snap_v = _dec(snap_tot.get(key))
        det_v = _dec(det_tot.get(key))
        if snap_v > 0 and det_v == 0:
            raise NFeDifalXmlInconsistenteError(
                f'{label} calculado nos snapshots (R$ {_q2(snap_v)}) mas ausente nos itens do XML. '
                'Atualize impostos na conferência e valide novamente.'
            )
        if snap_v != det_v:
            raise NFeDifalXmlInconsistenteError(
                f'Inconsistência {label} no XML de transmissão: '
                f'snapshots R$ {_q2(snap_v)} ≠ itens R$ {_q2(det_v)}. '
                'Atualize impostos na conferência e valide novamente.'
            )


def aplicar_totais_difal_em_dados(
    dados: dict[str, Any],
    *,
    det_list: list | None = None,
    permitir_icms_uf_dest: bool = True,
) -> None:
    """Recalcula totais DIFAL/FCP no payload antes de montar ICMSTot (XML SEFAZ)."""
    tot = dict(dados.get('totais') or {})
    for key in CHAVES_TOTAIS_DIFAL:
        tot.pop(key, None)
    if not permitir_icms_uf_dest:
        if det_list is not None:
            det_tot = agregar_totais_difal_de_det(det_list)
            if any(_dec(det_tot.get(k)) > 0 for k in CHAVES_TOTAIS_DIFAL):
                raise NFeDifalXmlInconsistenteError(
                    'Grupo ICMSUFDest informado em item de operação inelegível para DIFAL '
                    '(SEFAZ cStat 695). Atualize impostos na conferência e valide novamente.'
                )
        dados['totais'] = tot
        return
    snap_tot = agregar_totais_difal(coletar_snapshots_difal_de_linhas(dados.get('itens') or []))
    if det_list is not None:
        det_tot = agregar_totais_difal_de_det(det_list)
        _validar_snapshots_vs_det_difal(snap_tot, det_tot)
        tot.update(det_tot)
    else:
        tot.update(snap_tot)
    dados['totais'] = tot


def somar_vfcp_uf_dest_tnfe(tnfe) -> Decimal:
    total = Decimal('0')
    for det in tnfe.infNFe.det:
        total += _valor_vfcp_uf_dest_item(_icms_uf_dest_det(det))
    return total


def somar_vicms_uf_dest_tnfe(tnfe) -> Decimal:
    total = Decimal('0')
    for det in tnfe.infNFe.det:
        total += _valor_vicms_uf_dest_item(_icms_uf_dest_det(det))
    return total


def validar_consistencia_difal_tnfe(tnfe) -> None:
    """Bloqueia transmissão em divergência cStat 695 (ICMSUFDest indevido) ou cStat 798 (totais)."""
    inf_nfe = tnfe.infNFe
    icms_tot = inf_nfe.total.ICMSTot
    ide = getattr(inf_nfe, 'ide', None)
    dest = getattr(inf_nfe, 'dest', None)
    if ide is not None and dest is not None:
        permite, motivo = operacao_permite_icms_uf_dest(
            tp_nf=getattr(ide, 'tpNF', None),
            id_dest=getattr(ide, 'idDest', None),
            ind_final=getattr(ide, 'indFinal', None),
            ind_ie_dest=getattr(dest, 'indIEDest', None),
            exigir_ind_ie_dest_9_xml=True,
        )
        tem_icms_uf_dest_itens = any(
            _icms_uf_dest_det(det) is not None for det in (inf_nfe.det or [])
        )
        total_difal_nonzero = any(
            _dec(getattr(icms_tot, attr, 0)) > 0
            for attr in ('vFCPUFDest', 'vICMSUFDest', 'vICMSUFRemet')
        )
        if not permite and (tem_icms_uf_dest_itens or total_difal_nonzero):
            raise NFeDifalXmlInconsistenteError(
                'Grupo ICMSUFDest/totais DIFAL informado indevidamente no XML de transmissão '
                f'({motivo}; SEFAZ cStat 695). Atualize os impostos na conferência e valide novamente.'
            )

    soma_fcp = somar_vfcp_uf_dest_tnfe(tnfe)
    total_fcp = _dec(icms_tot.vFCPUFDest)
    if soma_fcp != total_fcp:
        raise NFeDifalXmlInconsistenteError(
            'Inconsistência FCP UF destino no XML de transmissão: '
            f'soma dos itens R$ {_q2(soma_fcp)} ≠ total ICMSTot R$ {_q2(total_fcp)} '
            '(SEFAZ cStat 798). Atualize impostos na conferência e valide novamente.'
        )
    soma_dest = somar_vicms_uf_dest_tnfe(tnfe)
    total_dest = _dec(icms_tot.vICMSUFDest)
    if soma_dest != total_dest:
        raise NFeDifalXmlInconsistenteError(
            'Inconsistência ICMS UF destino no XML de transmissão: '
            f'soma dos itens R$ {_q2(soma_dest)} ≠ total ICMSTot R$ {_q2(total_dest)}. '
            'Atualize impostos na conferência e valide novamente.'
        )


def texto_difal_inf_complementar(totais_difal: dict[str, str]) -> str:
    """Resumo redundante removido: a memória A4 (linhas_memoria_difal) já apresenta o total."""
    return ""

