"""Sugestão fiscal consultiva: XML original e cenário exclusivo da destinatária.

Não grava, não aplica overrides e não converte CST/CFOP. O resultado é
consultivo e expõe também o estado da decisão humana persistida (se houver).
"""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Any

from apps.comercial.pricing import normalize_ncm
from apps.fiscal.models import ItemConferenciaDecisaoFiscal, ItemNFeEntradaConferencia
from apps.fiscal.services.trava_estoque import detectar_trava_estoque
from apps.regras_fiscais.entrada_fiscal import (
    CAMPOS_EFETIVOS_FISCAIS,
    SCORE_BASE_REGRA_GERAL,
    ContextoFiscalEntrada,
    calcular_score_especificidade_regra_entrada,
    montar_contexto_fiscal_entrada,
)
from apps.regras_fiscais.models import CenarioFiscalEntradaEscopo, RegraFiscalEntrada
from apps.regras_fiscais.selecao_ddpf_v2 import selecionar_regras_ddpf_v2

# Valores da regra são expostos literalmente, sem arredondamento nem conversão.
_CAMPOS_SAIDA = (
    'cfop_entrada', 'cst_icms_esperado', 'csosn_esperado', 'cst_pis_esperado',
    'cst_cofins_esperado', 'cst_ipi_esperado', 'modalidade_bc_icms',
    'aliquota_icms', 'reducao_bc_icms', 'motivo_desoneracao_icms',
    'codigo_beneficio_icms', 'icms_st_aplicavel', 'cst_icms_st_esperado',
    'aliquota_icms_st', 'mva_st', 'reducao_bc_st', 'fcp_aplicavel',
    'aliquota_fcp', 'aliquota_fcp_st', 'reducao_bc_fcp', 'valor_fcp_unidade',
    'reforma_tributaria', 'tipo_calculo_ipi', 'aliquota_ipi', 'valor_ipi_unidade',
    'enquadramento_ipi', 'tipo_calculo_pis', 'aliquota_pis', 'reducao_base_pis',
    'valor_minimo_pis_unidade', 'aliquota_pis_st', 'tipo_calculo_cofins',
    'aliquota_cofins', 'reducao_base_cofins', 'valor_minimo_cofins_unidade',
    'aliquota_cofins_st', 'movimenta_estoque', 'exige_certificado_fornecedor',
    'permite_credito_fiscal', 'severidade',
)


def _serializar(valor: Any) -> Any:
    return str(valor) if isinstance(valor, Decimal) else valor


def _valores_regra(regra: RegraFiscalEntrada) -> dict[str, Any]:
    return {nome: _serializar(getattr(regra, nome)) for nome in _CAMPOS_SAIDA}


def calcular_hash_sugestao(sugestao: dict[str, Any] | None) -> str:
    if not sugestao:
        return ''
    payload = {
        'cenario_id': sugestao.get('cenario_id'),
        'regras_equivalentes': sorted(sugestao.get('regras_equivalentes') or []),
        'valores': sugestao.get('valores') or {},
    }
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _serializar_decisao_humana(decisao: ItemConferenciaDecisaoFiscal) -> dict[str, Any]:
    return {
        'id': decisao.pk,
        'origem': decisao.origem,
        'alterado_manualmente': decisao.alterado_manualmente,
        'regra_id': decisao.regra_id,
        'cenario_id': decisao.cenario_id,
        'valores': decisao.valores_json or {},
        'motivo': decisao.motivo or '',
        'confirmado_em': decisao.confirmado_em.isoformat() if decisao.confirmado_em else None,
        'confirmado_por_id': decisao.confirmado_por_id,
        'confirmado_por_nome': decisao.confirmado_por_nome or '',
    }


def _enriquecer_situacao_decisao(
    item: ItemNFeEntradaConferencia,
    resultado: dict[str, Any],
) -> dict[str, Any]:
    """Lê apenas via SELECT a trava de estoque e a decisão humana persistida."""
    situacao = resultado['situacao_atual']
    nf = item.conferencia.nf_entrada_historica
    trava = detectar_trava_estoque(item.conferencia_id, for_update=False)
    estoque_bloqueado = bool(trava['bloqueado'])
    situacao['estoque_bloqueado'] = estoque_bloqueado
    situacao['motivo_bloqueio_estoque'] = trava['motivo']

    decisao = ItemConferenciaDecisaoFiscal.objects.filter(item_conferencia_id=item.pk).first()
    resultado['decisao_humana'] = _serializar_decisao_humana(decisao) if decisao is not None else None

    if estoque_bloqueado:
        situacao['situacao'] = 'BLOQUEADO_ESTOQUE'
        situacao['motivo_revisao'] = ''
        return resultado

    if decisao is None:
        situacao['situacao'] = 'PENDENTE_DECISAO'
        situacao['motivo_revisao'] = ''
        return resultado

    razoes: list[str] = []
    if item.produto_id != decisao.produto_id_snapshot:
        razoes.append('Produto alterado desde sua última confirmação')
    if nf.empresa_destinataria_id != decisao.empresa_id_snapshot:
        razoes.append('Empresa destinatária alterada desde sua última confirmação')
    if (item.conferencia.finalidade_entrada or '') != (decisao.finalidade_snapshot or ''):
        razoes.append('Finalidade da entrada alterada desde sua última confirmação')
    if decisao.origem == ItemConferenciaDecisaoFiscal.Origem.SUGESTAO:
        hash_atual = calcular_hash_sugestao(resultado.get('sugestao'))
        if hash_atual != (decisao.sugestao_hash_snapshot or ''):
            razoes.append('Sugestão fiscal alterada desde sua última confirmação')

    if razoes:
        situacao['situacao'] = 'REVISAO_NECESSARIA'
        situacao['motivo_revisao'] = '; '.join(razoes)
        return resultado

    situacao['motivo_revisao'] = ''
    situacao['situacao'] = 'AJUSTADO' if decisao.alterado_manualmente else 'CONFIRMADO'
    return resultado


def _escopo_consistente(regra: RegraFiscalEntrada) -> bool:
    escopo = regra.escopo
    tipos = CenarioFiscalEntradaEscopo.TipoEscopo
    if escopo.tipo_escopo == tipos.GERAL:
        return not any((escopo.produto_id, escopo.ncm, regra.produto_id, regra.ncm, regra.ncm_prefixo))
    if escopo.tipo_escopo == tipos.PRODUTO:
        return bool(
            escopo.produto_id and escopo.produto_id == regra.produto_id
            and not escopo.ncm and not regra.ncm and not regra.ncm_prefixo
        )
    if escopo.tipo_escopo in (tipos.NCM, tipos.NCM_PREFIXO):
        return bool(
            escopo.ncm and normalize_ncm(escopo.ncm) == normalize_ncm(regra.ncm)
            and not escopo.produto_id and not regra.produto_id
            and regra.ncm_prefixo == (escopo.tipo_escopo == tipos.NCM_PREFIXO)
        )
    return False


def gerar_sugestao_fiscal_seguro(
    item: ItemNFeEntradaConferencia,
    contexto_empresa: ContextoFiscalEntrada,
) -> dict[str, Any]:
    nf = item.conferencia.nf_entrada_historica
    prod = item.item_nfe_historico.prod_json
    imposto = item.item_nfe_historico.imposto_json
    fato_xml = {'produto': prod, 'imposto': imposto}
    situacao = {
        'item_id': item.pk,
        'empresa_id': nf.empresa_destinataria_id,
        'cenario_id': None,
        'motivo': '',
        'situacao': 'PENDENTE_DECISAO',
        'motivo_revisao': '',
        'estoque_bloqueado': False,
        'motivo_bloqueio_estoque': '',
        'campos_efetivos': {
            campo.campo_modelo: _serializar(getattr(item, campo.campo_modelo))
            for campo in CAMPOS_EFETIVOS_FISCAIS
        },
    }
    resultado: dict[str, Any] = {
        'fato_xml': fato_xml,
        'sugestao': None,
        'ambiguidade': [],
        'decisao_humana': None,
        'situacao_atual': situacao,
    }

    def bloquear(motivo: str) -> dict[str, Any]:
        situacao['motivo'] = motivo
        return _enriquecer_situacao_decisao(item, resultado)

    # Reconstituir contexto a partir da própria NF: não confiar em UFs/tipo
    # fornecidos pelo chamador e nunca aceitar outra empresa.
    contexto = montar_contexto_fiscal_entrada(
        item.conferencia, contexto_empresa.empresa_id, derivar_tipo_operacao=True,
    )
    if contexto_empresa.erro_empresa or contexto.erro_empresa:
        return bloquear(contexto_empresa.erro_empresa or contexto.erro_empresa)
    selecao = selecionar_regras_ddpf_v2(nf)
    if selecao.erro:
        return bloquear(selecao.erro)
    situacao['cenario_id'] = selecao.cenario_id
    if not contexto.uf_origem or not contexto.uf_destino:
        return bloquear('UF_NAO_IDENTIFICADA')
    if not contexto.tipo_operacao_fiscal:
        return bloquear('TIPO_OPERACAO_NAO_IDENTIFICADO')
    if not item.produto_id:
        return bloquear('PRODUTO_NAO_VINCULADO')
    if not isinstance(prod, dict) or not isinstance(imposto, dict):
        return bloquear('XML_INVALIDO')
    cfop = str(prod.get('CFOP') or '').strip()
    ncm = str(prod.get('NCM') or '').strip()
    if not cfop or not ncm:
        return bloquear('CFOP_OU_NCM_XML_AUSENTE')
    if len(''.join(c for c in cfop if c.isdigit())) != 4 or len(normalize_ncm(ncm)) != 8:
        return bloquear('CFOP_OU_NCM_XML_INVALIDO')

    candidatas = []
    for regra in selecao.regras:
        if not _escopo_consistente(regra):
            continue
        # O comparador legado aceita prefixos mesmo em NCM não prefixado.
        # Exigir igualdade exata aqui antes de reutilizar seu score.
        if regra.ncm and not regra.ncm_prefixo and normalize_ncm(ncm) != normalize_ncm(regra.ncm):
            continue
        esp = calcular_score_especificidade_regra_entrada(
            regra, cfop_nf=cfop, ncm_nf=ncm, contexto=contexto, produto_id=item.produto_id,
        )
        if esp is None:
            # Regra geral realmente vazia tem score base; só é avaliada com
            # todos os dados obrigatórios presentes, nunca como fallback de contexto.
            if any((regra.cfop_origem, regra.cfop, regra.ncm, regra.uf_origem,
                    regra.uf_destino, regra.tipo_operacao_fiscal, regra.produto_id, regra.fornecedor_id)):
                continue
            score = SCORE_BASE_REGRA_GERAL
        else:
            score = esp.score
        candidatas.append((score, regra, _valores_regra(regra)))
    if not candidatas:
        return bloquear('REGRA_NAO_ENCONTRADA')
    maior = max(score for score, _, _ in candidatas)
    melhores = [(regra, valores) for score, regra, valores in candidatas if score == maior]
    concorrentes = [{'regra_id': regra.pk, 'nome': regra.nome, 'valores': valores} for regra, valores in melhores]
    if any(valores != melhores[0][1] for _, valores in melhores[1:]):
        resultado['ambiguidade'] = concorrentes
        return bloquear('REGRAS_EMPATADAS_COM_VALORES_DIFERENTES')
    resultado['sugestao'] = {
        'cenario_id': selecao.cenario_id,
        'score': maior,
        'origem': 'GENERICA' if maior == SCORE_BASE_REGRA_GERAL else 'REGRA_ESPECIFICA',
        'regras_equivalentes': [regra.pk for regra, _ in melhores],
        'valores': melhores[0][1],
    }
    return _enriquecer_situacao_decisao(item, resultado)
