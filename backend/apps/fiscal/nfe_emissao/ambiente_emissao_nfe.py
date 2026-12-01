"""Ambiente de emissão NF-e Saída — resolução e sincronização com cadastro da empresa."""

from __future__ import annotations

from apps.cadastros.models import Empresa
from apps.cadastros.nfe_ambiente import obter_nfe_ambiente_empresa
from apps.fiscal.models import NFeSaida
from apps.fiscal.nfe_saida_bloqueio import STATUS_NFE_RASCUNHO

MSG_AMBIENTE_NAO_DEFINIDO = (
    'Ambiente de emissão da NF-e não definido. Revise o ambiente fiscal antes de preparar emissão.'
)

_AMBIENTES_VALIDOS = frozenset(
    {
        NFeSaida.AmbienteEmissao.HOMOLOGACAO,
        NFeSaida.AmbienteEmissao.PRODUCAO,
    },
)


def ambiente_emissao_nfe_definido(nf: NFeSaida) -> bool:
    return (nf.ambiente_emissao or '').strip() in _AMBIENTES_VALIDOS


def _empresa_emitente_para_ambiente(nf: NFeSaida) -> Empresa | None:
    if nf.empresa_emitente_id:
        if getattr(nf, 'empresa_emitente', None):
            return nf.empresa_emitente
        return Empresa.objects.filter(pk=nf.empresa_emitente_id).first()
    pedido = getattr(nf, 'pedido_venda', None)
    if pedido and pedido.empresa_emitente_id:
        if getattr(pedido, 'empresa_emitente', None):
            return pedido.empresa_emitente
        return Empresa.objects.filter(pk=pedido.empresa_emitente_id).first()
    return None


def tp_amb_xml_de_ambiente_emissao(ambiente: str) -> str:
    """1 = produção SEFAZ, 2 = homologação."""
    return '1' if ambiente == NFeSaida.AmbienteEmissao.PRODUCAO else '2'


def resolver_ambiente_emissao_nfe(nf: NFeSaida) -> str:
    """Retorna homologacao|producao ou levanta ValueError se indefinido."""
    amb = (nf.ambiente_emissao or '').strip()
    if amb not in _AMBIENTES_VALIDOS:
        raise ValueError(MSG_AMBIENTE_NAO_DEFINIDO)
    return amb


def pode_sincronizar_ambiente_emissao_nfe(nf: NFeSaida) -> bool:
    """
    True apenas para NF-e em rascunho ainda sem numeração reservada, chave ou trâmite SEFAZ.
    Notas já numeradas, transmitidas, autorizadas ou canceladas mantêm seu ambiente histórico imutável.
    """
    if (nf.status or '').strip().upper() != STATUS_NFE_RASCUNHO:
        return False
    if (nf.numero_nfe or '').strip():
        return False
    if (nf.chave_acesso or '').strip():
        return False
    if (nf.status_emissao_sefaz or '').strip():
        return False
    return True


def garantir_ambiente_emissao_nfe_saida(nf: NFeSaida) -> NFeSaida:
    """
    Sincroniza ambiente_emissao do rascunho em aberto (sem numeração/trâmite SEFAZ)
    com Empresa.nfe_ambiente da emitente. Preserva o ambiente se já houver numeração/trâmite.
    """
    if not pode_sincronizar_ambiente_emissao_nfe(nf):
        return nf
    empresa = _empresa_emitente_para_ambiente(nf)
    if not empresa:
        return nf
    ambiente = obter_nfe_ambiente_empresa(empresa)
    if ambiente not in _AMBIENTES_VALIDOS:
        return nf
    anterior = (nf.ambiente_emissao or '').strip()
    if anterior == ambiente:
        return nf

    nf.ambiente_emissao = ambiente
    update_fields = ['ambiente_emissao']
    if (getattr(nf, 'xml_preliminar', '') or '').strip():
        nf.xml_preliminar = ''
        update_fields.append('xml_preliminar')
    if (getattr(nf, 'chave_acesso_preliminar', '') or '').strip():
        nf.chave_acesso_preliminar = ''
        update_fields.append('chave_acesso_preliminar')
    nf.save(update_fields=update_fields)

    if anterior and (nf.status_conferencia or '').strip().upper() == NFeSaida.StatusConferencia.PRONTA_PARA_EMISSAO:
        from apps.fiscal.nfe_saida_prontidao import invalidar_prontidao_nfe

        invalidar_prontidao_nfe(
            nf,
            f'Ambiente fiscal da empresa alterado de {anterior} para {ambiente}. Revalide a conferência antes de emitir.',
        )
    return nf


def sincronizar_ambiente_rascunhos_nfe_saida_empresa(empresa: Empresa) -> int:
    """
    Propaga Empresa.nfe_ambiente para todos os rascunhos NF-e Saída em aberto
    (sem numeração, chave ou status SEFAZ) vinculados à empresa emitente.
    Não altera tabelas de numeração nem notas já numeradas/autorizadas.
    """
    from django.db.models import Q

    ambiente = obter_nfe_ambiente_empresa(empresa)
    if ambiente not in _AMBIENTES_VALIDOS:
        return 0
    qs = (
        NFeSaida.objects.select_related('empresa_emitente', 'pedido_venda__empresa_emitente')
        .filter(
            Q(empresa_emitente_id=empresa.pk)
            | (Q(empresa_emitente_id__isnull=True) & Q(pedido_venda__empresa_emitente_id=empresa.pk)),
            status__iexact=STATUS_NFE_RASCUNHO,
            numero_nfe='',
            chave_acesso='',
            status_emissao_sefaz='',
        )
        .exclude(ambiente_emissao=ambiente)
    )
    atualizadas = 0
    for nf in qs:
        garantir_ambiente_emissao_nfe_saida(nf)
        atualizadas += 1
    return atualizadas
