"""NF-e Saída 3.5 — payload unificado de conferência pré-emissão."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from apps.core.ordenacao_itens import listar_itens_por_inclusao
from apps.fiscal.models import ItemNFeSaida, NFeSaida
from apps.fiscal.nfe_saida_bloqueio import (
    dados_complementares_editaveis,
    itens_comerciais_editaveis,
    nf_tem_xml_autorizado_resolvido,
    origem_comercial_travada,
    pode_atualizar_impostos_nfe,
)
from apps.fiscal.nfe_saida_reforma_calculo import diagnosticar_reforma_calculo
from apps.fiscal.snapshot_fiscal_helpers import (
    cfop_from_snapshot_fiscal,
    get_cofins_snapshot,
    get_icms_snapshot,
    get_ipi_snapshot,
    get_ncm_snapshot,
    get_pis_snapshot,
    get_reforma_tributaria_snapshot,
    montar_reforma_item_exibicao,
    reforma_configurada_no_snapshot,
    status_reforma_item,
)
from apps.regras_fiscais.reforma_tributaria_config import normalizar_percentual_reforma
from apps.fiscal.nfe_saida_conferencia_diagnostico import (
    alertas_fiscal_gerais,
    alertas_fiscal_item,
    diagnostico_reforma_item,
)
from apps.fiscal.nfe_saida_prontidao import montar_payload_prontidao, pode_validar_conferencia
from apps.fiscal.nfe_emissao.empresa_emitente import resolver_empresa_emitente_nfe
from apps.fiscal.nfe_emissao.numeracao import NFeNumeracaoError, obter_config_numeracao


def _dec(v) -> Decimal:
    if v is None or v == '':
        return Decimal('0')
    s = str(v).strip()
    if ',' in s:
        return normalizar_percentual_reforma(v)
    try:
        return Decimal(s)
    except Exception:
        return normalizar_percentual_reforma(v)


def _fmt_dec(v: Decimal, places: int = 2) -> str:
    q = Decimal('0.001') if places == 3 else Decimal('0.01')
    return str(v.quantize(q))


def _fmt_preco_unitario(v: Decimal) -> str:
    from apps.fiscal.nfe_preco_unitario import format_preco_unitario_nfe_api

    return format_preco_unitario_nfe_api(v)


def _text(val) -> str:
    return (str(val) if val is not None else '').strip()


def _origem_label(nf: NFeSaida) -> str:
    if nf.faturamento_pedido_venda_id:
        return 'FATURAMENTO'
    if nf.pedido_venda_id:
        return 'PEDIDO'
    return 'MANUAL'


def _descricao_item(item: ItemNFeSaida) -> str:
    snap = item.snapshot_produto or {}
    if snap.get('descricao_produto_snapshot') or snap.get('descricao'):
        return str(snap.get('descricao_produto_snapshot') or snap.get('descricao'))
    if item.produto_id:
        return item.produto.descricao
    return ''


def _complemento_descricao_item(item: ItemNFeSaida) -> str:
    snap = item.snapshot_produto or {}
    comp = _text(snap.get('complemento_descricao_snapshot') or snap.get('complemento_descricao'))
    if comp:
        return comp
    if item.produto_id and item.produto is not None:
        get_comp = getattr(item.produto, 'get_complemento_descricao_efetivo', None)
        if callable(get_comp):
            return _text(get_comp())
        return _text(getattr(item.produto, 'complemento_descricao', ''))
    return ''


def _unidade_item(item: ItemNFeSaida) -> str:
    snap_c = item.snapshot_comercial or {}
    return _text(snap_c.get('unidade_negociada') or (item.snapshot_produto or {}).get('unidade') or 'PC')


def _pedido_cliente_efetivo_item(nf: NFeSaida, item: ItemNFeSaida) -> tuple[str, str]:
    num = _text(item.pedido_cliente_numero) or _text(nf.pedido_cliente_numero)
    linha = _text(item.pedido_cliente_item)
    return num, linha


def _only_digits(value: str) -> str:
    return ''.join(c for c in (value or '') if c.isdigit())


def _uf_conferencia(nf: NFeSaida) -> tuple[str, str]:
    """Resolve UF origem (emitente) e destino (cliente OU fornecedor em devolucao)."""
    pedido = getattr(nf, 'pedido_venda', None)
    emp = getattr(nf, 'empresa_emitente', None) or None
    if emp is None and pedido and getattr(pedido, 'empresa_emitente_id', None):
        emp = getattr(pedido, 'empresa_emitente', None)
    if emp is None:
        from apps.cadastros.models import Empresa

        emp = Empresa.objects.order_by('pk').first()
    uf_origem = _text(getattr(emp, 'uf', None) if emp else '')

    # Devolucao ao fornecedor: nao ha cliente — destinatario e o fornecedor
    from apps.fiscal.nfe_destinatario_fiscal import eh_devolucao_ao_fornecedor

    if eh_devolucao_ao_fornecedor(nf):
        fornecedor = getattr(nf, 'fornecedor', None)
        uf_forn = _text(getattr(fornecedor, 'uf', None)) if fornecedor else ''
        return uf_origem[:2], uf_forn[:2]

    uf_destino = ''
    cliente = getattr(nf, 'cliente', None)
    if cliente is not None:
        from apps.cadastros.endereco_fiscal import validar_endereco_fiscal

        end = validar_endereco_fiscal(cliente, consultar_cep=False, exigir_endereco_completo=False)
        if end.consistente and not end.bloqueio_fiscal:
            uf_destino = end.uf_destino or _text(getattr(cliente, 'uf', None))
        else:
            uf_destino = _text(getattr(cliente, 'uf', None))
    return uf_origem[:2], uf_destino[:2]


def _regra_vigente_cenario_item(nf: NFeSaida, item: ItemNFeSaida) -> dict[str, Any]:
    """Regra vigente do cenário fiscal para o item (produto + rota UF + finalidade)."""
    sem_regra: dict[str, Any] = {'regra_id': None, 'regra_nome': '', 'cenario_nome': '', 'cfop_vigente': '', 'cst_vigente': '', 'encontrada': False}
    uf_origem, uf_destino = _uf_conferencia(nf)
    if not uf_origem or not uf_destino:
        return sem_regra
    from apps.fiscal.snapshot_fiscal_helpers import get_ncm_snapshot

    ncm_item = _text(get_ncm_snapshot(item.snapshot_fiscal))
    if not ncm_item and item.produto_id and item.produto:
        ncm_item = _text(
            getattr(item.produto, 'get_ncm_efetivo_codigo', lambda: None)()
            or getattr(item.produto, 'ncm', '')
        )
    if not ncm_item:
        ncm_item = _text((item.snapshot_produto or {}).get('ncm'))
    if not ncm_item or len(_only_digits(ncm_item)) < 8:
        return sem_regra
    from apps.fiscal.nfe_destinatario_fiscal import (
        resolver_perfil_destinatario_nf,
        tipo_operacao_fiscal_nfe_saida,
    )
    from apps.regras_fiscais.saida_fiscal import buscar_regra_fiscal_nfe_saida_rascunho

    perfil = resolver_perfil_destinatario_nf(nf)
    busca, regra, _filtros = buscar_regra_fiscal_nfe_saida_rascunho(
        produto_id=item.produto_id,
        ncm=ncm_item.strip(),
        uf_origem=uf_origem,
        uf_destino=uf_destino,
        cenario_id=(item.snapshot_fiscal or {}).get('cenario_fiscal_saida_id'),
        produto=item.produto if item.produto_id else None,
        destinatario_contribuinte=perfil.destinatario_contribuinte,
        consumidor_final=perfil.consumidor_final,
        tipo_operacao=tipo_operacao_fiscal_nfe_saida(nf),
    )
    if regra is None or busca.get('origem') == 'NAO_ENCONTRADA':
        return sem_regra
    return {
        'regra_id': regra.pk,
        'regra_nome': _text(regra.nome) or _text(regra.descricao_cenario) or f'Regra #{regra.pk}',
        'cenario_nome': _text(regra.cenario.nome) if regra.cenario else '',
        'cfop_vigente': _only_digits(regra.cfop_venda),
        'cst_vigente': _text(regra.cst_icms or regra.csosn),
        'encontrada': True,
    }


def _montar_item_conferencia(nf: NFeSaida, item: ItemNFeSaida, idx: int) -> dict[str, Any]:
    snap_f = item.snapshot_fiscal or {}
    snap_c = item.snapshot_comercial or {}
    qtd = _dec(item.quantidade)
    v_unit = _dec(item.valor)
    desconto = _dec(snap_c.get('desconto'))
    if snap_c.get('valor_total') not in (None, ''):
        from decimal import ROUND_HALF_UP

        v_total = _dec(snap_c['valor_total']).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        v_prod = v_total + desconto
    else:
        from decimal import ROUND_HALF_UP

        v_prod = (qtd * v_unit).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        v_total = (v_prod - desconto).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    reforma_raw = get_reforma_tributaria_snapshot(snap_f)
    reforma = montar_reforma_item_exibicao(reforma_raw, valor_produto=v_prod)
    fiscal_icms = get_icms_snapshot(snap_f)
    fiscal_ipi = get_ipi_snapshot(snap_f)
    fiscal_pis = get_pis_snapshot(snap_f)
    fiscal_cofins = get_cofins_snapshot(snap_f)
    fiscal_atual = {
        'ncm': get_ncm_snapshot(snap_f) or _text((item.snapshot_produto or {}).get('ncm')),
        'icms': fiscal_icms,
        'ipi': fiscal_ipi,
        'pis': fiscal_pis,
        'cofins': fiscal_cofins,
        'origem_regra': _text(snap_f.get('origem_regra_fiscal_saida')),
        'snapshot_fiscal': snap_f,
    }
    pc_num, pc_item = _pedido_cliente_efetivo_item(nf, item)
    regra_vigente = _regra_vigente_cenario_item(nf, item)
    return {
        'n_item': idx,
        'item_id': item.pk,
        'produto_id': item.produto_id,
        'produto_codigo': _text(
            (item.snapshot_produto or {}).get('codigo_completo_snapshot')
            or (item.snapshot_produto or {}).get('codigo_completo')
            or (item.snapshot_produto or {}).get('codigo')
            or (getattr(item.produto, 'codigo_completo', '') if item.produto_id else ''),
        ),
        'descricao': _descricao_item(item),
        'complemento_descricao': _complemento_descricao_item(item),
        'ncm': get_ncm_snapshot(snap_f) or _text((item.snapshot_produto or {}).get('ncm')),
        'cfop': cfop_from_snapshot_fiscal(snap_f),
        'unidade': _unidade_item(item),
        'quantidade': _fmt_dec(qtd, 3),
        'valor_unitario': _fmt_preco_unitario(v_unit),
        'desconto': _fmt_dec(desconto),
        'valor_total': _fmt_dec(v_total),
        'corrida_numero': item.corrida.numero if item.corrida_id else '',
        'pedido_cliente_numero': pc_num,
        'pedido_cliente_item': pc_item,
        'pedido_cliente_numero_editavel': item.pedido_cliente_numero,
        'pedido_cliente_item_editavel': item.pedido_cliente_item,
        'observacao_item': item.observacao_item,
        'informacao_adicional_item': item.informacao_adicional_item,
        'status_fiscal': 'COM_SNAPSHOT' if snap_f else 'SEM_SNAPSHOT',
        'cenario_vigente': regra_vigente,
        'status_reforma': status_reforma_item(reforma_raw),
        'comercial': {
            'codigo': _text((item.snapshot_produto or {}).get('codigo_completo')),
            'descricao': _descricao_item(item),
            'unidade': _unidade_item(item),
            'quantidade': _fmt_dec(qtd, 3),
            'valor_unitario': _fmt_preco_unitario(v_unit),
            'desconto': _fmt_dec(desconto),
            'valor_total': _fmt_dec(v_total),
            'corrida': item.corrida.numero if item.corrida_id else '',
            'item_faturamento_id': item.item_faturamento_pedido_id,
            'snapshot_comercial': snap_c,
        },
        'fiscal_atual': fiscal_atual,
        'fiscal_alertas': alertas_fiscal_item(snap_f, fiscal_atual),
        'reforma_tributaria': reforma,
        'reforma_configurada': reforma_configurada_no_snapshot(snap_f),
        'reforma_diagnostico': (
            diagnosticar_reforma_calculo(reforma_raw, valor_produto=v_prod)
            or diagnostico_reforma_item(nf, item, snap_f, reforma_raw)
        ),
    }


def _somar_totais_fiscais(itens: list[dict]) -> dict[str, str]:
    tot_icms = tot_ipi = tot_pis = tot_cofins = tot_cbs = tot_ibs_uf = tot_ibs_mun = Decimal('0')
    for row in itens:
        fa = row.get('fiscal_atual') or {}
        fr = row.get('reforma_tributaria') or {}
        tot_icms += _dec((fa.get('icms') or {}).get('valor'))
        tot_ipi += _dec((fa.get('ipi') or {}).get('valor'))
        tot_pis += _dec((fa.get('pis') or {}).get('valor'))
        tot_cofins += _dec((fa.get('cofins') or {}).get('valor'))
        tot_cbs += _dec(fr.get('valor_cbs'))
        tot_ibs_uf += _dec(fr.get('valor_ibs_estadual'))
        tot_ibs_mun += _dec(fr.get('valor_ibs_municipal'))
    return {
        'valor_icms': _fmt_dec(tot_icms),
        'valor_ipi': _fmt_dec(tot_ipi),
        'valor_pis': _fmt_dec(tot_pis),
        'valor_cofins': _fmt_dec(tot_cofins),
        'valor_cbs': _fmt_dec(tot_cbs),
        'valor_ibs_estadual': _fmt_dec(tot_ibs_uf),
        'valor_ibs_municipal': _fmt_dec(tot_ibs_mun),
        'total_ibs_cbs': _fmt_dec(tot_cbs + tot_ibs_uf + tot_ibs_mun),
        'total_tributos_atuais': _fmt_dec(tot_icms + tot_ipi + tot_pis + tot_cofins),
    }


def _resumo_reforma_geral(itens: list[dict]) -> dict[str, Any]:
    com = sum(1 for i in itens if i.get('reforma_configurada'))
    sem_cst = sum(
        1
        for i in itens
        if i.get('reforma_configurada') and not _text((i.get('reforma_tributaria') or {}).get('cst_ibs_cbs'))
    )
    sem_class = sum(
        1
        for i in itens
        if i.get('reforma_configurada')
        and not _text((i.get('reforma_tributaria') or {}).get('classificacao_tributaria'))
    )
    status = 'NAO_CONFIGURADA'
    if com:
        if sem_cst or sem_class:
            status = 'PENDENTE'
        elif any(i.get('status_reforma') == 'ATENCAO' for i in itens):
            status = 'ATENCAO'
        elif any(i.get('status_reforma') == 'SEM_CALCULO' for i in itens):
            status = 'ATENCAO'
        elif all(i.get('status_reforma') == 'OK' for i in itens if i.get('reforma_configurada')):
            status = 'OK'
        else:
            status = 'ATENCAO'
    return {
        'status': status,
        'itens_com_reforma': com,
        'itens_sem_reforma': len(itens) - com,
        'itens_sem_cst': sem_cst,
        'itens_sem_classificacao': sem_class,
    }


_STATUS_EMISSAO_RETRY = frozenset(
    {
        NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO,
        NFeSaida.StatusEmissaoSefaz.REJEITADA_HOMOLOGACAO,
        NFeSaida.StatusEmissaoSefaz.NUMERACAO_RESERVADA,
        NFeSaida.StatusEmissaoSefaz.XML_GERADO,
        NFeSaida.StatusEmissaoSefaz.XML_ASSINADO,
        NFeSaida.StatusEmissaoSefaz.ENVIADA_HOMOLOGACAO,
        'LOTE_PROCESSADO_SEM_PROTOCOLO',
        'AGUARDANDO_PROCESSAMENTO',
    },
)


def _emissao_homolog_iniciada_sem_status(nf: NFeSaida) -> bool:
    """Emissão registrada no histórico, mas sem status SEFAZ persistido (timeout/interrupção)."""
    if (nf.status_emissao_sefaz or '').strip():
        return False
    from apps.fiscal.models import NFeSaidaEvento

    return NFeSaidaEvento.objects.filter(
        nfe_saida=nf,
        tipo_evento=NFeSaidaEvento.TipoEvento.EMISSAO_HOMOLOGACAO_INICIADA,
    ).exists()


def _montar_permissoes_emissao_homolog(
    nf: NFeSaida,
    checklist: dict[str, Any] | None,
    *,
    itens_count: int,
) -> dict[str, Any]:
    from apps.fiscal.nfe_emissao.ambiente_emissao_nfe import (
        MSG_AMBIENTE_NAO_DEFINIDO,
        ambiente_emissao_nfe_definido,
    )

    ambiente_prod = nf.ambiente_emissao == NFeSaida.AmbienteEmissao.PRODUCAO
    ambiente_definido = ambiente_emissao_nfe_definido(nf)
    pronta = nf.status_conferencia == NFeSaida.StatusConferencia.PRONTA_PARA_EMISSAO
    nao_autorizada = nf.status_emissao_sefaz != NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO
    pode_tentar = pronta and nao_autorizada and not ambiente_prod and ambiente_definido
    checklist_ok = bool((checklist or {}).get('pode_emitir'))
    # modo abertura não inclui checklist — marcar pronta já validou na hora
    if not checklist_ok and checklist is None and pronta and nf.conferencia_marcada_pronta_em:
        checklist_ok = True
    pront_payload = montar_payload_prontidao(nf, validacao=checklist)
    emissao_orfa = _emissao_homolog_iniciada_sem_status(nf)
    retry_sefaz = (nf.status_emissao_sefaz or '') in _STATUS_EMISSAO_RETRY or emissao_orfa
    pode_emitir = pode_tentar and (checklist_ok or retry_sefaz)
    motivo = ''
    if not ambiente_definido:
        motivo = MSG_AMBIENTE_NAO_DEFINIDO
    elif emissao_orfa and pode_tentar:
        motivo = (
            'Emissão em homologação foi iniciada, mas não houve retorno SEFAZ registrado. '
            'Tente emitir novamente.'
        )
    elif pode_tentar and not pode_emitir:
        motivo = 'Resolva as pendências na aba Validação antes de emitir em homologação.'
    elif not pronta:
        motivo = 'Marque a NF-e como pronta para emissão na conferência.'
    elif ambiente_prod:
        motivo = 'NF-e configurada para produção SEFAZ. Use o fluxo de emissão em produção.'
    elif not nao_autorizada:
        motivo = 'NF-e já autorizada em homologação.'

    pode_marcar = pront_payload['pode_marcar_pronta'] and nao_autorizada
    motivo_marcar = ''
    if not ambiente_definido:
        pode_marcar = False
        motivo_marcar = MSG_AMBIENTE_NAO_DEFINIDO
    elif pode_marcar and ambiente_prod:
        from apps.fiscal.nfe_emissao.validacao_producao import montar_validacao_preparacao_producao

        prep = montar_validacao_preparacao_producao(nf)
        if not prep.get('pronta'):
            pode_marcar = False
            pends = prep.get('pendencias') or []
            motivo_marcar = (
                pends[0].get('mensagem') if pends else 'Checklist produção pendente.'
            )
    elif not pode_marcar:
        motivo_marcar = 'Resolva as pendências bloqueantes antes de marcar pronta.'

    return {
        'origem_comercial_travada': origem_comercial_travada(nf),
        'itens_comerciais_editaveis': itens_comerciais_editaveis(nf),
        'dados_complementares_editaveis': dados_complementares_editaveis(nf),
        'fiscal_editavel': itens_comerciais_editaveis(nf) and not origem_comercial_travada(nf),
        'pode_atualizar_impostos': pode_atualizar_impostos_nfe(nf, itens_count=itens_count),
        'pode_validar_conferencia': pode_validar_conferencia(nf) and nao_autorizada,
        'pode_marcar_pronta': pode_marcar,
        'motivo_marcar_pronta_bloqueado': motivo_marcar,
        'ambiente_emissao_definido': ambiente_definido,
        'pode_tentar_emitir_homologacao': pode_tentar,
        'pode_emitir_homologacao': pode_emitir,
        'motivo_emitir_homologacao_bloqueado': motivo,
    }


def _ultimo_evento_erro_transmissao(nf: NFeSaida) -> dict[str, Any]:
    from apps.fiscal.models import NFeSaidaEvento

    evt = (
        NFeSaidaEvento.objects.filter(
            nfe_saida=nf,
            tipo_evento=NFeSaidaEvento.TipoEvento.ERRO_TRANSMISSAO_SEFAZ,
        )
        .order_by('-pk')
        .first()
    )
    if not evt:
        return {}
    resumo = evt.resumo if isinstance(evt.resumo, dict) else {}
    return {
        'etapa_falha': resumo.get('etapa') or '',
        'mensagem_erro': evt.observacao or resumo.get('erro') or '',
    }


def _numeracao_cadastro_resumo(empresa_pk: int, ambiente: str) -> dict[str, Any] | None:
    try:
        cfg = obter_config_numeracao(empresa_pk, ambiente=ambiente)
        return {
            'modelo_documento': cfg.modelo_documento,
            'serie': cfg.serie,
            'proximo_numero': cfg.proximo_numero,
        }
    except NFeNumeracaoError:
        return None


def _montar_emissao_sefaz_payload(nf: NFeSaida) -> dict[str, Any]:
    ambiente = (nf.ambiente_emissao or '').strip()
    numeracao_homolog = None
    numeracao_producao = None
    try:
        empresa = resolver_empresa_emitente_nfe(nf)
        if ambiente == NFeSaida.AmbienteEmissao.HOMOLOGACAO:
            numeracao_homolog = _numeracao_cadastro_resumo(empresa.pk, 'homologacao')
        elif ambiente == NFeSaida.AmbienteEmissao.PRODUCAO:
            numeracao_producao = _numeracao_cadastro_resumo(empresa.pk, 'producao')
    except (NFeNumeracaoError, ValueError):
        numeracao_homolog = None
        numeracao_producao = None

    emissao_orfa = _emissao_homolog_iniciada_sem_status(nf)
    return {
        'ambiente_emissao': nf.ambiente_emissao,
        'status_conferencia': nf.status_conferencia or '',
        'serie_nfe': nf.serie_nfe,
        'numero_nfe': nf.numero_nfe,
        'chave_acesso': nf.chave_acesso,
        'status_emissao_sefaz': nf.status_emissao_sefaz,
        'emissao_iniciada_pendente': emissao_orfa,
        'mensagem_emissao_pendente': (
            'Emissão em homologação foi iniciada, mas ainda não há status SEFAZ registrado. '
            'Aguarde ou use «Tentar emitir novamente em homologação».'
            if emissao_orfa
            else ''
        ),
        'protocolo_autorizacao': nf.protocolo_autorizacao,
        'cstat_autorizacao': nf.cstat_autorizacao,
        'motivo_autorizacao': nf.motivo_autorizacao,
        'autorizada_em': nf.autorizada_em.isoformat() if nf.autorizada_em else None,
        'tem_xml_assinado': bool((nf.xml_assinado or '').strip()),
        'tem_xml_autorizado': nf_tem_xml_autorizado_resolvido(nf),
        'tem_xml_nfe_gerado': bool((nf.xml_nfe_gerado or '').strip()),
        'tem_xml_envio_lote': bool((nf.xml_envio_lote or '').strip()),
        'tem_xml_retorno': bool((nf.xml_retorno or nf.xml_retorno_lote or '').strip()),
        'numeracao_homologacao': numeracao_homolog,
        'numeracao_producao': numeracao_producao,
        'lote': {
            'cstat': nf.cstat_lote or '',
            'xmotivo': nf.xmotivo_lote or '',
            'recibo': nf.recibo_lote or '',
        },
        'nfe': {
            'cstat': nf.cstat_autorizacao or '',
            'xmotivo': nf.motivo_autorizacao or '',
            'protocolo': nf.protocolo_autorizacao or '',
            'dh_recbto': nf.autorizada_em.isoformat() if nf.autorizada_em else '',
        },
        **_ultimo_evento_erro_transmissao(nf),
        **_correcao_serie_homologacao_payload(nf),
        'autorizada_homologacao': nf.status_emissao_sefaz
        == NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
        'mensagem_status_homologacao': (
            'NF-e autorizada em homologação pela SEFAZ. Documento sem valor fiscal de produção.'
            if nf.status_emissao_sefaz == NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO
            else ''
        ),
    }


def _correcao_serie_homologacao_payload(nf: NFeSaida) -> dict[str, Any]:
    from apps.fiscal.nfe_emissao.corrigir_serie_homologacao import pode_corrigir_serie_homologacao

    pode, motivo = pode_corrigir_serie_homologacao(nf)
    return {
        'pode_corrigir_serie_homologacao': pode,
        'motivo_corrigir_serie_bloqueado': motivo if not pode else '',
        'cstat_serie_invalida': (nf.cstat_autorizacao or '') == '266',
    }


def _resumo_operacional_nfe(nf: NFeSaida) -> dict[str, Any]:
    from apps.comercial.services.resumo_atendimento_operacional import (
        obter_resumo_atendimento_operacional,
    )

    return obter_resumo_atendimento_operacional(nf, contexto='nfe_saida')


def _montar_indicadores_fiscais_conferencia(nf: NFeSaida) -> dict[str, Any]:
    from apps.fiscal.nfe_operacao_fiscal_indicadores import IND_PRES_OPCOES, montar_indicadores_fiscais_payload

    payload = montar_indicadores_fiscais_payload(nf)
    payload['ind_pres_opcoes'] = [{'valor': k, 'label': v} for k, v in IND_PRES_OPCOES.items()]
    return payload


def _montar_higienizacao_xml_conferencia(nf: NFeSaida) -> dict[str, Any]:
    from apps.fiscal.nfe_xml_higienizacao import montar_resumo_higienizacao_xml

    return montar_resumo_higienizacao_xml(nf, None)


def _montar_bloco_difal_conferencia(nf: NFeSaida, itens_rows: list[dict]) -> dict[str, Any]:
    """Bloco auditável do DIFAL: 3 UFs, destino eleito, base, alíquotas, valores e pendências."""
    from apps.fiscal.nfe_difal_calculo import agregar_totais_difal
    from apps.fiscal.nfe_difal_calculo import operacao_permite_icms_uf_dest_nf
    from apps.fiscal.nfe_difal_destino import resolver_destino_tributario
    from apps.fiscal.nfe_destinatario_fiscal import resolver_perfil_destinatario_nf
    from apps.fiscal.nfe_saida_atualizar_impostos import _uf_origem_nf
    from apps.fiscal.snapshot_fiscal_helpers import get_difal_snapshot

    perfil_dest = resolver_perfil_destinatario_nf(nf)
    resolucao = resolver_destino_tributario(nf, perfil_dest)
    permite_difal_op, motivo_sem_difal = operacao_permite_icms_uf_dest_nf(
        nf,
        perfil_nf=perfil_dest,
    )
    itens_difal: list[dict[str, Any]] = []
    pendencias_gerais: list[str] = list(resolucao.pendencias) if permite_difal_op else []
    snapshots_difal: list[dict] = []
    for row in itens_rows:
        snap_f = (row.get('fiscal_atual') or {}).get('snapshot_fiscal') or {}
        difal = get_difal_snapshot(snap_f)
        raw = snap_f.get('difal') if isinstance(snap_f.get('difal'), dict) else {}
        pendencias_item = [str(p) for p in (snap_f.get('difal_pendencias') or [])]
        avisos_item = [str(a) for a in (snap_f.get('difal_avisos') or [])]
        if not difal and not pendencias_item and not avisos_item:
            continue
        snapshots_difal.append(difal)
        pendencias_gerais.extend(p for p in pendencias_item if p not in pendencias_gerais)
        itens_difal.append(
            {
                'item_id': row.get('item_id'),
                'n_item': row.get('n_item'),
                'descricao': row.get('descricao'),
                'usa_base_dupla': bool(raw.get('usa_base_dupla')),
                'tipo_base': _text(raw.get('tipo_base')),
                'v_bc_uf_dest': difal.get('v_bc_uf_dest', ''),
                'p_icms_uf_dest': difal.get('p_icms_uf_dest', ''),
                'p_icms_inter': difal.get('p_icms_inter', ''),
                'v_icms_uf_dest': difal.get('v_icms_uf_dest', ''),
                'p_fcp_uf_dest': difal.get('p_fcp_uf_dest', ''),
                'v_fcp_uf_dest': difal.get('v_fcp_uf_dest', ''),
                'fcp_pendente': bool(raw.get('fcp_pendente')),
                'vigencia_usada': _text(raw.get('vigencia_usada')),
                'pendencias': pendencias_item,
                'avisos': avisos_item,
            }
        )
    if not permite_difal_op and any(snapshots_difal):
        aviso_695 = (
            f'DIFAL/ICMSUFDest presente no snapshot em operação inelegível ({motivo_sem_difal}; '
            'SEFAZ rejeição 695). Clique em "Atualizar impostos" antes de transmitir.'
        )
        if aviso_695 not in pendencias_gerais:
            pendencias_gerais.append(aviso_695)
    confirmado_por = nf.difal_confirmado_por if nf.difal_confirmado_por_id else None
    return {
        'aplicavel': bool(itens_difal) and permite_difal_op,
        'uf_origem': _uf_origem_nf(nf),
        'uf_destinatario': resolucao.uf_cadastral,
        'uf_entrega': resolucao.uf_entrega,
        'uf_destino': resolucao.uf,
        'fundamento': resolucao.fundamento,
        'origem_resolucao': resolucao.origem,
        'bloqueado': resolucao.bloqueado,
        'confirmado': resolucao.confirmado,
        'endereco_entrada_fisica_confirmado': bool(
            nf.difal_endereco_entrada_fisica_confirmado
        ),
        'confirmado_por': (
            (confirmado_por.get_full_name() or confirmado_por.username)
            if confirmado_por is not None
            else ''
        ),
        'confirmado_em': (
            nf.difal_confirmado_em.isoformat() if nf.difal_confirmado_em else None
        ),
        'itens': itens_difal,
        'totais': agregar_totais_difal(snapshots_difal),
        'pendencias': pendencias_gerais,
    }


def _resumo_cenario_fiscal_conferencia(itens_rows: list[dict]) -> dict[str, Any]:
    """Resumo da verificação de cada item contra a regra vigente do cenário fiscal."""
    linhas: list[dict[str, Any]] = []
    for i in itens_rows:
        reg = i.get('cenario_vigente') or {}
        fa = i.get('fiscal_atual') or {}
        snap = fa.get('snapshot_fiscal') or {}
        origem = _text(fa.get('origem_regra') or '') or 'SEM_SNAPSHOT'
        cfop_atual = _only_digits(cfop_from_snapshot_fiscal(snap)) if snap else ''
        linhas.append(
            {
                'item_id': i['item_id'],
                'descricao': i['descricao'],
                'ncm': i['ncm'],
                'origem_regra': origem,
                'regra_nome': reg.get('regra_nome') or '',
                'cenario_nome': reg.get('cenario_nome') or '',
                'cfop_atual': cfop_atual,
                'cfop_vigente': reg.get('cfop_vigente') or '',
                'cst_vigente': reg.get('cst_vigente') or '',
                'regra_encontrada': bool(reg.get('encontrada')),
                'divergente': bool(reg.get('divergente')),
            }
        )
    com_cobertura = sum(1 for l in linhas if l['regra_encontrada'])
    divergentes = [l for l in linhas if l['divergente']]
    sem_cobertura = [l for l in linhas if not l['regra_encontrada']]
    return {
        'por_item': linhas,
        'resumo': {
            'itens_verificados': len(linhas),
            'itens_com_regra_vigente': com_cobertura,
            'itens_sem_cobertura': len(sem_cobertura),
            'itens_divergentes': len(divergentes),
        },
    }


def montar_conferencia_nfe_saida(
    nf: NFeSaida,
    *,
    modo: str = 'abertura',
    validacao: dict[str, Any] | None = None,
    incluir_checklist: bool | None = None,
    incluir_resumo_operacional: bool = True,
    usuario=None,
) -> dict[str, Any]:
    """
    Monta payload da conferência NF-e.

    modo='abertura' (padrão): leve — sem checklist completo nem validação pesada.
    modo='completo': inclui checklist (reutiliza `validacao` quando informada).
    """
    from apps.fiscal.nfe_perf import medir_nfe_perf
    from apps.fiscal.nfe_saida_prontidao import montar_payload_prontidao
    from apps.fiscal.validacao_nfe_saida import (
        MODO_VALIDACAO_COMPLETO,
        MODO_VALIDACAO_LEVE,
        validar_nfe_saida_para_emissao,
    )

    modo_norm = (modo or 'abertura').strip().lower()
    abertura = modo_norm == 'abertura'
    if incluir_checklist is None:
        incluir_checklist = not abertura

    with medir_nfe_perf('montar_conferencia', nfe_id=nf.pk, modo=modo_norm) as perf:
        nf = (
            NFeSaida.objects.select_related(
                'cliente',
                'transportadora',
                'empresa_emitente',
                'pedido_venda',
                'pedido_venda__empresa_emitente',
                'faturamento_pedido_venda',
                'difal_confirmado_por',
            )
            .prefetch_related('itens__produto', 'itens__corrida', 'itens__item_faturamento_pedido')
            .get(pk=nf.pk)
        )
        perf.marcar('db_ms')
        from apps.fiscal.nfe_emissao.ambiente_emissao_nfe import garantir_ambiente_emissao_nfe_saida

        nf = garantir_ambiente_emissao_nfe_saida(nf)
        itens_rows = [
            _montar_item_conferencia(nf, item, idx)
            for idx, item in enumerate(
                listar_itens_por_inclusao(nf.itens.select_related('produto__familia').all()),
                start=1,
            )
        ]
        totais_fiscais = _somar_totais_fiscais(itens_rows)
        soma_produtos = sum((_dec(i['valor_total']) for i in itens_rows), Decimal('0'))
        pedido = nf.pedido_venda
        empresa = (
            nf.empresa_emitente
            if nf.empresa_emitente_id
            else (pedido.empresa_emitente if pedido and pedido.empresa_emitente_id else None)
        )

        checklist: dict[str, Any] | None = None
        val = validacao
        if incluir_checklist:
            if val is None:
                val = validar_nfe_saida_para_emissao(
                    nf,
                    modo=MODO_VALIDACAO_LEVE if abertura else MODO_VALIDACAO_COMPLETO,
                )
            checklist = val
        perf.marcar('checklist_ms')

        resumo_operacional = _resumo_operacional_nfe(nf) if incluir_resumo_operacional else None
        perf.marcar('resumo_ms')

        from apps.fiscal.nfe_saida_apresentacao import montar_apresentacao_nfe_saida

        prontidao = montar_payload_prontidao(nf, validacao=val if incluir_checklist else None)
        permissoes = _montar_permissoes_emissao_homolog(
            nf,
            checklist,
            itens_count=len(itens_rows),
        )
        from apps.fiscal.nfe_emissao.conferencia_producao import (
            montar_emissao_producao_conferencia,
            montar_permissoes_emissao_producao,
        )

        perm_prod = montar_permissoes_emissao_producao(nf, usuario=usuario)
        permissoes.update(perm_prod)

        from apps.fiscal.nfe_saida_duplicatas import duplicatas_nfe_para_api

        payload: dict[str, Any] = {
            'nfe': {
                'id': nf.pk,
                'numero': nf.numero,
                'status': nf.status,
                'data': nf.data.isoformat(),
                'valor_total': float(nf.valor_total),
                'quantidade_parcelas': nf.quantidade_parcelas or 0,
                'dias_parcelas': list(nf.dias_parcelas or []),
                'duplicatas_nfe': duplicatas_nfe_para_api(nf),
                'cliente_id': nf.cliente_id,
                'fin_nfe': (getattr(nf, 'fin_nfe', '1') or '1'),
                'chave_nfe_referenciada': (getattr(nf, 'chave_nfe_referenciada', '') or ''),
                'cliente_nome': (
                    nf.cliente.razao_social if nf.cliente_id
                    else (nf.fornecedor.razao_social if nf.fornecedor_id else '')
                ),
                'fornecedor_id': nf.fornecedor_id,
                'fornecedor_nome': nf.fornecedor.razao_social if nf.fornecedor_id else '',
                'pedido_venda_id': nf.pedido_venda_id,
                'pedido_venda_numero': pedido.numero if pedido else '',
                'faturamento_pedido_venda_id': nf.faturamento_pedido_venda_id,
                'origem': _origem_label(nf),
                'modo_atendimento_estoque': nf.modo_atendimento_estoque,
                'observacao_origem': nf.observacao_origem,
                'pedido_cliente_numero': nf.pedido_cliente_numero,
                'pedido_cliente_observacao': nf.pedido_cliente_observacao,
                'cliente_informacoes_complementares_nfe': (
                    (nf.cliente.informacoes_complementares_nfe or '').strip() if nf.cliente_id else ''
                ),
                'empresa_emitente_nome': empresa.razao_social if empresa else '',
                'empresa_emitente_id': empresa.pk if empresa else None,
                'ambiente_emissao': nf.ambiente_emissao or '',
                'natureza_operacao': 'Venda de mercadoria',
                'tipo_operacao': 'SAIDA',
                'finalidade_emissao': 'NORMAL',
            },
            'itens': itens_rows,
            'totais_comerciais': {
                'total_produtos': _fmt_dec(soma_produtos),
                'frete': _fmt_dec(nf.valor_frete),
                'total_nf': _fmt_dec(nf.valor_total),
                'divergencia_itens_nf': abs(soma_produtos - _dec(nf.valor_total)) > Decimal('0.02'),
            },
            'fiscal_atual': {
                'por_item': [
                    {
                        'item_id': i['item_id'],
                        'descricao': i['descricao'],
                        'ncm': i['ncm'],
                        'cfop': i['cfop'],
                        'fiscal': i['fiscal_atual'],
                        'alertas': i.get('fiscal_alertas') or [],
                    }
                    for i in itens_rows
                ],
                'totais': totais_fiscais,
                'alertas_gerais': alertas_fiscal_gerais(totais_fiscais),
            },
            'cenario_fiscal': _resumo_cenario_fiscal_conferencia(itens_rows),
            'difal': _montar_bloco_difal_conferencia(nf, itens_rows),
            'reforma_tributaria': {
                'resumo': _resumo_reforma_geral(itens_rows),
                'totais': {
                    'valor_cbs': totais_fiscais['valor_cbs'],
                    'valor_ibs_estadual': totais_fiscais['valor_ibs_estadual'],
                    'valor_ibs_municipal': totais_fiscais['valor_ibs_municipal'],
                    'total_ibs_cbs': totais_fiscais['total_ibs_cbs'],
                },
                'itens': [
                    {
                        'item_id': i['item_id'],
                        'descricao': i['descricao'],
                        'status': i['status_reforma'],
                        'dados': i['reforma_tributaria'],
                        'reforma_configurada': i.get('reforma_configurada'),
                        'diagnostico': i.get('reforma_diagnostico') or '',
                    }
                    for i in itens_rows
                ],
            },
            'transporte': {
                'transportadora_id': nf.transportadora_id,
                'transportadora_nome': nf.transportadora.razao_social if nf.transportadora_id else '',
                'transportadora_cnpj': nf.transportadora.cnpj if nf.transportadora_id else '',
                'modalidade_frete': nf.modalidade_frete or '9',
                'valor_frete': float(nf.valor_frete),
                'quantidade_volumes': nf.quantidade_volumes,
                'peso_bruto': float(nf.peso_bruto),
                'peso_liquido': float(nf.peso_liquido),
                'especie_volumes': nf.especie_volumes,
                'marca_volumes': nf.marca_volumes,
                'numeracao_volumes': nf.numeracao_volumes,
                'placa_veiculo': nf.placa_veiculo,
                'uf_veiculo': nf.uf_veiculo,
                # Grupo <entrega>/<retirada> (leiaute 4.00) — precisa voltar no payload
                # para a tela de conferência reexibir o que foi salvo.
                'entrega_xLgr': nf.entrega_xLgr,
                'entrega_nro': nf.entrega_nro,
                'entrega_xCmp': nf.entrega_xCmp,
                'entrega_xBairro': nf.entrega_xBairro,
                'entrega_xMun': nf.entrega_xMun,
                'entrega_UF': nf.entrega_UF,
                'entrega_CEP': nf.entrega_CEP,
                'entrega_cMun': nf.entrega_cMun,
                'entrega_cUF': nf.entrega_cUF,
                'entrega_xNome': nf.entrega_xNome,
                'entrega_cnpj': nf.entrega_cnpj,
                'entrega_cpf': nf.entrega_cpf,
                'retirada_xLgr': nf.retirada_xLgr,
                'retirada_nro': nf.retirada_nro,
                'retirada_xCmp': nf.retirada_xCmp,
                'retirada_xBairro': nf.retirada_xBairro,
                'retirada_xMun': nf.retirada_xMun,
                'retirada_UF': nf.retirada_UF,
                'retirada_CEP': nf.retirada_CEP,
                'retirada_cMun': nf.retirada_cMun,
                'retirada_cUF': nf.retirada_cUF,
                'retirada_xNome': nf.retirada_xNome,
                'retirada_cnpj': nf.retirada_cnpj,
                'retirada_cpf': nf.retirada_cpf,
            },
            'observacoes': {
                'observacoes_nfe': nf.observacoes_nfe,
                'informacoes_adicionais': nf.informacoes_adicionais,
                'informacoes_fisco': nf.informacoes_fisco,
                'observacoes_internas': nf.observacoes_internas,
                'observacao_origem': nf.observacao_origem,
            },
            'checklist': checklist,
            'checklist_desatualizado': abertura and not incluir_checklist,
            'prontidao': prontidao,
            'permissoes': permissoes,
            'emissao_sefaz': _montar_emissao_sefaz_payload(nf),
            'emissao_producao': montar_emissao_producao_conferencia(nf, usuario=usuario),
            'apresentacao': montar_apresentacao_nfe_saida(nf),
            'modo_carregamento': modo_norm,
            'indicadores_fiscais': _montar_indicadores_fiscais_conferencia(nf),
            'higienizacao_xml': _montar_higienizacao_xml_conferencia(nf),
        }
        if resumo_operacional is not None:
            payload['nfe']['resumo_atendimento_operacional'] = resumo_operacional
        from apps.fiscal.nfe_emissao.cancelamento_dados import montar_resumo_cancelamento_nfe_saida
        from apps.fiscal.nfe_saida_financeiro import montar_flags_financeiro_nfe

        payload['financeiro'] = montar_flags_financeiro_nfe(nf)
        payload['cancelamento'] = montar_resumo_cancelamento_nfe_saida(nf)
        return payload