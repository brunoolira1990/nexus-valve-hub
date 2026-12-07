"""Construtor canônico de payload e XML de RPS/DPS para NFS-e de Comissões."""

from __future__ import annotations

from typing import Any
import xml.etree.ElementTree as ET


def construir_payload_rps_dps(nfse, config=None) -> dict[str, Any]:
    """Monta a estrutura canônica de RPS/DPS preservando o tomador contratual explícito."""
    emp = nfse.empresa
    im_prestador = (
        (config.inscricao_municipal_prestador if config else '') or emp.im or ''
    )
    ibge_prestador = (config.codigo_municipio_ibge if config else '') or nfse.municipio_incidencia_ibge or ''
    padrao_layout = (config.padrao_layout if config else '') or 'MANUAL_EXTERNO_DPS'

    return {
        'padrao_layout': padrao_layout,
        'provedor': nfse.provedor_utilizado,
        'ambiente': nfse.ambiente,
        'identificacao_rps': {
            'numero_rps': nfse.numero_rps,
            'serie_rps': nfse.serie_rps,
            'competencia': nfse.competencia.isoformat(),
            'data_emissao_rps': nfse.data_emissao_rps.isoformat() if nfse.data_emissao_rps else None,
        },
        'referencia_fechamento': {
            'fechamento_id': nfse.fechamento_id,
            'fechamento_numero': nfse.fechamento.numero,
            'versao_fechamento': nfse.fechamento.versao_fechamento,
        },
        'prestador': {
            'razao_social': emp.razao_social,
            'cnpj': emp.cnpj,
            'inscricao_municipal': im_prestador,
            'codigo_municipio_ibge': ibge_prestador,
            'cidade': emp.cidade,
            'uf': emp.uf,
        },
        'tomador': {
            'modo_contratual': nfse.tomador_modo,
            'razao_social': nfse.tomador_razao_social,
            'cnpj': nfse.tomador_cnpj,
            'inscricao_municipal': nfse.tomador_im,
            'email': nfse.tomador_email,
            'endereco': nfse.tomador_endereco_json or {},
        },
        'servico': {
            'codigo_servico_lc116': nfse.codigo_servico_lc116,
            'codigo_tributacao_municipio': nfse.codigo_tributacao_municipio,
            'codigo_cnae': nfse.codigo_cnae,
            'codigo_nbs': nfse.codigo_nbs,
            'municipio_incidencia_ibge': nfse.municipio_incidencia_ibge or ibge_prestador,
            'discriminacao_servicos': nfse.discriminacao_servicos,
        },
        'valores': {
            'valor_servicos': str(nfse.valor_servicos),
            'valor_deducoes': str(nfse.valor_deducoes),
            'base_calculo_iss': str(nfse.base_calculo_iss),
            'aliquota_iss': str(nfse.aliquota_iss),
            'valor_iss': str(nfse.valor_iss),
            'iss_retido': nfse.iss_retido,
            'valor_irrf_retido': str(nfse.valor_irrf_retido),
            'valor_pis_retido': str(nfse.valor_pis_retido),
            'valor_cofins_retido': str(nfse.valor_cofins_retido),
            'valor_csll_retido': str(nfse.valor_csll_retido),
            'valor_inss_retido': str(nfse.valor_inss_retido),
            'total_retencoes': str(nfse.total_retencoes),
            'valor_ibs_estimado': str(nfse.valor_ibs_estimado),
            'valor_cbs_estimado': str(nfse.valor_cbs_estimado),
            'valor_liquido_nfse': str(nfse.valor_liquido_nfse),
        },
    }


def _sub(parent: ET.Element, tag: str, value: Any) -> ET.Element:
    el = ET.SubElement(parent, tag)
    el.text = '' if value is None else str(value)
    return el


def gerar_xml_rps_dps_bytes(payload: dict[str, Any]) -> bytes:
    """Serializa o payload canônico RPS/DPS em XML UTF-8 estruturado para custódia/exportação."""
    root = ET.Element(
        'DPSRepresentacao',
        attrib={
            'padrao': str(payload.get('padrao_layout') or 'MANUAL_EXTERNO_DPS'),
            'ambiente': str(payload.get('ambiente') or 'HOMOLOGACAO'),
        },
    )

    ident = ET.SubElement(root, 'IdentificacaoRPS')
    for k, v in (payload.get('identificacao_rps') or {}).items():
        _sub(ident, k, v)

    fech = ET.SubElement(root, 'ReferenciaFechamento')
    for k, v in (payload.get('referencia_fechamento') or {}).items():
        _sub(fech, k, v)

    prest = ET.SubElement(root, 'Prestador')
    for k, v in (payload.get('prestador') or {}).items():
        _sub(prest, k, v)

    tom = ET.SubElement(root, 'Tomador')
    for k, v in (payload.get('tomador') or {}).items():
        if isinstance(v, dict):
            end_el = ET.SubElement(tom, k)
            for ek, ev in v.items():
                _sub(end_el, ek, ev)
        else:
            _sub(tom, k, v)

    serv = ET.SubElement(root, 'Servico')
    for k, v in (payload.get('servico') or {}).items():
        _sub(serv, k, v)

    vals = ET.SubElement(root, 'Valores')
    for k, v in (payload.get('valores') or {}).items():
        _sub(vals, k, v)

    return ET.tostring(root, encoding='utf-8', xml_declaration=True)
