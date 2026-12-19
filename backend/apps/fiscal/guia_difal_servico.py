"""Serviço de guias DIFAL/FCP a partir da NF-e de saída (Etapa 4).

Fluxo assistido (sem fingir emissão automática):

1. ``montar_proposta_guias(nfe)`` — lê vICMSUFDest/vFCPUFDest do XML
   autorizado (totais ICMSTot) ou, sem XML, do snapshot fiscal dos
   itens; resolve UF de destino, indFinal/indIEDest e a configuração
   da UF (canal, portal, receitas) e propõe uma guia por tributo com
   valor > 0.
2. ``gerar_guias_difal_fcp(...)`` — cria os registros ``GuiaDifalFcp``
   + um título a pagar por guia (financeiro Etapa 5), idempotente por
   nota + tipo (guia ativa existente é devolvida, sem duplicar título).
3. ``registrar_dados_portal(...)`` — operador emite no portal da UF e
   registra número/linha digitável/código de barras + PDF da guia.
4. ``marcar_guia_paga(...)`` / ``cancelar_guia(...)`` — baixa com
   comprovante / cancelamento (cancela o título vinculado em aberto).

Tudo com auditoria central (``apps.auditoria``). A integração
automática GNRE (webservice de lote) fica preparada/documentada em
``docs/fiscal/guias-difal-fcp.md`` — exige credenciamento no Portal
GNRE + certificado, não disponível hoje. Código de barras/linha
digitável NÃO são gerados localmente: GNRE/DAR/DARE/DUA têm layout e
número de controle próprios da UF favorecida; gerar um FEBRABAN
genérico poderia produzir guia impagável ou creditada errado.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.auditoria.servico import (
    capturar_snapshot,
    registrar_auditoria,
    registrar_titulo_financeiro,
    snapshot_titulo_financeiro,
)
from apps.financeiro.models import TituloFinanceiro
from apps.financeiro.services.apuracao_fiscal import (
    resolver_categoria_tributos,
    resolver_fornecedor_orgao,
)
from apps.financeiro.services.titulo import criar_titulo_financeiro
from apps.fiscal.guia_difal_config_uf import UFS_27, config_padrao_uf
from apps.fiscal.models import ConfiguracaoGuiaDifalUf, GuiaDifalFcp, NFeSaida

GUIA_ALLOWLIST = frozenset({
    'nfe_saida_id', 'tipo', 'uf_destino', 'canal', 'regime',
    'receita_codigo', 'valor', 'vencimento', 'status', 'numero_guia',
    'linha_digitavel', 'codigo_barras', 'paga_em', 'valor_pago',
    'titulo_pagar_id', 'motivo_cancelamento',
})

STATUS_AUTORIZADA = {
    NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
    NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
}


class GuiaDifalError(Exception):
    def __init__(self, message: str, *, codigo: str = 'GUIA_DIFAL_ERRO'):
        super().__init__(message)
        self.codigo = codigo
        self.message = message


def _dec(valor: Any) -> Decimal:
    try:
        return Decimal(str(valor or '0')).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return Decimal('0.00')


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def extrair_totais_difal_xml(xml: str) -> dict[str, Decimal] | None:
    """vICMSUFDest/vFCPUFDest dos totais (ICMSTot) do XML autorizado."""
    if not (xml or '').strip():
        return None
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        return None
    for elem in raiz.iter():
        if _local(elem.tag) != 'ICMSTot':
            continue
        totais = {_local(filho.tag): (filho.text or '') for filho in elem}
        return {
            'v_icms_uf_dest': _dec(totais.get('vICMSUFDest')),
            'v_fcp_uf_dest': _dec(totais.get('vFCPUFDest')),
        }
    return None


def extrair_valores_difal(nfe: NFeSaida) -> dict[str, Any]:
    """Valores DIFAL/FCP da nota: XML autorizado > snapshot dos itens."""
    do_xml = extrair_totais_difal_xml(nfe.xml_autorizado or '')
    if do_xml and (do_xml['v_icms_uf_dest'] > 0 or do_xml['v_fcp_uf_dest'] > 0):
        return {**do_xml, 'fonte': 'XML_AUTORIZADO'}
    from apps.fiscal.nfe_difal_calculo import agregar_totais_difal
    from apps.fiscal.snapshot_fiscal_helpers import resolver_difal_snapshot_linha

    snapshots = [
        resolver_difal_snapshot_linha({'snapshot_fiscal': item.snapshot_fiscal or {}})
        for item in nfe.itens.all()
    ]
    totais = agregar_totais_difal(snapshots)
    return {
        'v_icms_uf_dest': _dec(totais.get('v_icms_uf_dest')),
        'v_fcp_uf_dest': _dec(totais.get('v_fcp_uf_dest')),
        'fonte': 'SNAPSHOT_ITENS' if totais else 'SEM_DIFAL',
    }


def resolver_uf_destino(nfe: NFeSaida) -> str:
    """UF eleita do DIFAL > entrega > cadastro do destinatário."""
    for candidata in (
        nfe.difal_uf_destino,
        nfe.entrega_UF,
        getattr(nfe.cliente, 'uf', '') if nfe.cliente_id else '',
        getattr(nfe.fornecedor, 'uf', '') if nfe.fornecedor_id else '',
    ):
        uf = (candidata or '').strip().upper()
        if uf in UFS_27:
            return uf
    return ''


def resolver_config_uf(uf: str) -> dict | None:
    """Configuração efetiva da UF: banco sobrepõe o padrão em código."""
    padrao = config_padrao_uf(uf)
    if padrao is None:
        return None
    linha = ConfiguracaoGuiaDifalUf.objects.filter(uf=padrao['uf']).first()
    if linha is None:
        return padrao
    return {
        'uf': linha.uf,
        'canal': linha.canal,
        'portal_nome': linha.portal_nome or padrao['portal_nome'],
        'portal_url': linha.portal_url or padrao['portal_url'],
        'receita_difal_operacao': linha.receita_difal_operacao,
        'receita_difal_apuracao': linha.receita_difal_apuracao,
        'receita_fcp_operacao': linha.receita_fcp_operacao,
        'receita_fcp_apuracao': linha.receita_fcp_apuracao,
        'fcp_guia_separada': linha.fcp_guia_separada,
        'receitas_confirmadas': linha.receitas_confirmadas,
        'observacoes': linha.observacoes or padrao['observacoes'],
        'fonte': linha.fonte or padrao['fonte'],
    }


def listar_configs_uf() -> list[dict]:
    """As 27 UFs com a configuração efetiva (para a tela de consulta)."""
    return [resolver_config_uf(uf) for uf in UFS_27]


def _dados_assistidos(nfe: NFeSaida, uf: str, valores: dict) -> dict:
    from apps.fiscal.nfe_destinatario_fiscal import resolver_perfil_destinatario_nf

    perfil = resolver_perfil_destinatario_nf(nfe)
    emitente = nfe.empresa_emitente
    destinatario = nfe.cliente if nfe.cliente_id else nfe.fornecedor
    return {
        'emitente': {
            'razao_social': getattr(emitente, 'razao_social', '') or '',
            'cnpj': getattr(emitente, 'cnpj', '') or '',
            'ie': getattr(emitente, 'ie', '') or '',
            'uf': getattr(emitente, 'uf', '') or '',
            'cidade': getattr(emitente, 'cidade', '') or '',
        },
        'destinatario': {
            'razao_social': getattr(destinatario, 'razao_social', '') or '',
            'nome_fantasia': getattr(destinatario, 'nome_fantasia', '') or '',
            'cnpj': getattr(destinatario, 'cnpj', '') or '',
            'ie': getattr(destinatario, 'ie', '') or '',
            'uf': uf,
            'cidade': getattr(destinatario, 'cidade', '') or '',
        },
        'nfe': {
            'id': nfe.id,
            'numero_interno': nfe.numero,
            'numero_nfe': nfe.numero_nfe or '',
            'serie_nfe': nfe.serie_nfe or '',
            'chave_acesso': nfe.chave_acesso or '',
            'data_emissao': nfe.data.isoformat() if nfe.data else '',
            'valor_total': str(nfe.valor_total),
            'ind_final': nfe.ind_final or '',
            'ind_ie_dest': perfil.ind_ie_dest,
            'ambiente_emissao': nfe.ambiente_emissao or '',
            'status_emissao_sefaz': nfe.status_emissao_sefaz or '',
        },
        'valores': {
            'v_icms_uf_dest': str(valores['v_icms_uf_dest']),
            'v_fcp_uf_dest': str(valores['v_fcp_uf_dest']),
            'fonte': valores['fonte'],
        },
    }


def montar_proposta_guias(
    nfe: NFeSaida,
    *,
    regime: str = GuiaDifalFcp.Regime.OPERACAO,
    vencimento: date | None = None,
) -> dict[str, Any]:
    """Proposta (somente leitura) das guias da nota + travas/alertas."""
    valores = extrair_valores_difal(nfe)
    uf = resolver_uf_destino(nfe)
    config = resolver_config_uf(uf) if uf else None
    vencimento_padrao = vencimento or nfe.data or timezone.localdate()
    alertas: list[str] = []
    bloqueios: list[str] = []

    if nfe.status_emissao_sefaz not in STATUS_AUTORIZADA:
        bloqueios.append(
            'NF-e ainda não autorizada na SEFAZ — guia DIFAL/FCP só a '
            'partir de nota autorizada.'
        )
    if nfe.ambiente_emissao == NFeSaida.AmbienteEmissao.HOMOLOGACAO:
        alertas.append(
            'NF-e em homologação: guia gerada aqui é só para teste do '
            'fluxo, sem validade fiscal.'
        )
    if not uf:
        bloqueios.append('UF de destino não identificada na nota/cadastro.')
    if valores['v_icms_uf_dest'] <= 0 and valores['v_fcp_uf_dest'] <= 0:
        bloqueios.append(
            'Nota sem DIFAL/FCP (vICMSUFDest/vFCPUFDest zerados no XML '
            'autorizado e no snapshot dos itens).'
        )
    if config and not config['receitas_confirmadas']:
        alertas.append(
            f"Códigos de receita de {uf} ainda a confirmar no portal "
            f"({config['portal_nome']}) antes de emitir a guia."
        )
    if config and config['fcp_guia_separada'] is None and valores['v_fcp_uf_dest'] > 0:
        alertas.append(
            'FCP proposto em guia separada; confirmar se a UF aceita '
            'guia única DIFAL+FCP (Convênio ICMS 236/2021).'
        )

    sufixo = 'operacao' if regime == GuiaDifalFcp.Regime.OPERACAO else 'apuracao'
    guias = []
    for tipo, valor in (
        (GuiaDifalFcp.Tipo.DIFAL, valores['v_icms_uf_dest']),
        (GuiaDifalFcp.Tipo.FCP, valores['v_fcp_uf_dest']),
    ):
        if valor <= 0 or config is None:
            continue
        guias.append({
            'tipo': tipo,
            'valor': valor,
            'receita_codigo': config[f'receita_{tipo.lower()}_{sufixo}'],
            'vencimento': vencimento_padrao,
        })

    existentes = {
        guia.tipo: guia
        for guia in nfe.guias_difal_fcp.exclude(
            status=GuiaDifalFcp.Status.CANCELADA
        )
    }
    return {
        'nfe_id': nfe.id,
        'uf_destino': uf,
        'config': config,
        'regime': regime,
        'valores': valores,
        'guias_propostas': guias,
        'guias_existentes': existentes,
        'dados_assistidos': _dados_assistidos(nfe, uf, valores),
        'alertas': alertas,
        'bloqueios': bloqueios,
        'pode_gerar': not bloqueios and bool(guias),
    }


def _registrar_auditoria_guia(usuario, guia, *, operacao, anterior, acao, detalhes=None):
    registrar_auditoria(
        usuario=usuario,
        app_label='fiscal',
        model_name='guiadifalfcp',
        object_id=guia.pk,
        operacao=operacao,
        estado_anterior=anterior,
        estado_posterior=capturar_snapshot(guia, GUIA_ALLOWLIST),
        allowlist=GUIA_ALLOWLIST,
        mascarados=frozenset(),
        acao=acao,
        anexos={'_detalhes': detalhes} if detalhes else None,
        permitir_evento_sem_diff=True,
    )


def _criar_titulo_guia(guia: GuiaDifalFcp, nfe: NFeSaida, *, usuario) -> TituloFinanceiro:
    fornecedor = resolver_fornecedor_orgao()
    categoria = resolver_categoria_tributos()
    rotulo = 'DIFAL' if guia.tipo == GuiaDifalFcp.Tipo.DIFAL else 'FCP/FECOEP'
    titulo = criar_titulo_financeiro(
        tipo=TituloFinanceiro.Tipo.PAGAR,
        tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.TRIBUTO_IMPOSTO,
        fornecedor_id=fornecedor.id if fornecedor else None,
        descricao=(
            f'{rotulo} {guia.uf_destino} — NF-e {nfe.numero_nfe or nfe.numero}'
            f' (guia #{guia.id})'
        ),
        tipo_tributo=TituloFinanceiro.TipoTributo.ICMS,
        competencia=date(nfe.data.year, nfe.data.month, 1) if nfe.data else None,
        periodo_apuracao=nfe.data.strftime('%m/%Y') if nfe.data else '',
        numero_guia=guia.numero_guia,
        codigo_receita=guia.receita_codigo,
        documento_origem=nfe.chave_acesso or '',
        data_emissao=timezone.localdate(),
        data_vencimento=guia.vencimento,
        valor_original=guia.valor,
        origem_tipo=TituloFinanceiro.OrigemTipo.GUIA_DIFAL_FCP,
        origem_id=guia.id,
        origem_numero=f'GUIA-{guia.tipo}-{guia.uf_destino} NF-e {nfe.numero_nfe or nfe.numero}',
        origem_data=nfe.data,
        categoria_id=categoria.id if categoria else None,
        observacoes=(
            f'Gerado da guia {rotulo} da NF-e de saída #{nfe.id} '
            f'(chave {nfe.chave_acesso or "—"}), canal {guia.canal}, '
            f'receita {guia.receita_codigo or "a confirmar"}.'
        ),
        usuario=usuario,
    )
    registrar_titulo_financeiro(
        usuario=usuario,
        titulo=titulo,
        operacao='UPDATE',
        estado_anterior=snapshot_titulo_financeiro(titulo),
        acao='titulo_guia_difal_fcp_gerado',
        anexos={'_detalhes': {
            'guia_id': guia.id, 'nfe_saida_id': nfe.id,
            'tipo': guia.tipo, 'uf_destino': guia.uf_destino,
        }},
        permitir_evento_sem_diff=True,
    )
    return titulo


@transaction.atomic
def gerar_guias_difal_fcp(
    nfe_id: int,
    *,
    usuario,
    regime: str = GuiaDifalFcp.Regime.OPERACAO,
    vencimento: date | None = None,
    valores_editados: dict[str, Any] | None = None,
    receitas_editadas: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gera guia(s) + título(s) a pagar. Idempotente por nota + tipo.

    ``valores_editados``/``receitas_editadas``: ``{'DIFAL': ..., 'FCP': ...}``
    conferidos pelo operador na página de geração (valor final pode
    divergir do XML por arredondamento do portal, ex.: DAR SEFAZ-AL).
    """
    try:
        nfe = (
            NFeSaida.objects.select_for_update(of=('self',))
            .select_related('cliente', 'fornecedor', 'empresa_emitente')
            .get(pk=nfe_id)
        )
    except NFeSaida.DoesNotExist as exc:
        raise GuiaDifalError('NF-e de saída não encontrada.', codigo='NFE_NAO_ENCONTRADA') from exc

    proposta = montar_proposta_guias(nfe, regime=regime, vencimento=vencimento)
    if proposta['bloqueios']:
        raise GuiaDifalError(proposta['bloqueios'][0], codigo='GUIA_BLOQUEADA')
    config = proposta['config']
    valores_editados = valores_editados or {}
    receitas_editadas = receitas_editadas or {}

    resultado = []
    for item in proposta['guias_propostas']:
        tipo = item['tipo']
        existente = proposta['guias_existentes'].get(tipo)
        if existente is not None:
            resultado.append({'guia': existente, 'criada': False})
            continue
        valor = _dec(valores_editados.get(tipo, item['valor']))
        if valor <= 0:
            raise GuiaDifalError(
                f'Valor da guia {tipo} deve ser maior que zero.',
                codigo='VALOR_INVALIDO',
            )
        receita = str(receitas_editadas.get(tipo, item['receita_codigo']) or '').strip()
        guia = GuiaDifalFcp.objects.create(
            nfe_saida=nfe,
            tipo=tipo,
            uf_destino=proposta['uf_destino'],
            canal=config['canal'],
            portal_nome=config['portal_nome'],
            portal_url=config['portal_url'],
            regime=regime,
            receita_codigo=receita,
            receita_confirmada=bool(config['receitas_confirmadas'] and receita),
            valor=valor,
            vencimento=item['vencimento'],
            snapshot_dados={
                **proposta['dados_assistidos'],
                'config_uf': config,
                'valor_xml': str(item['valor']),
                'valor_editado': tipo in valores_editados,
            },
            criado_por=usuario if getattr(usuario, 'pk', None) else None,
        )
        guia.titulo_pagar = _criar_titulo_guia(guia, nfe, usuario=usuario)
        guia.save(update_fields=['titulo_pagar', 'atualizado_em'])
        _registrar_auditoria_guia(
            usuario, guia, operacao='CREATE', anterior={},
            acao='guia_difal_fcp_gerada',
            detalhes={
                'nfe_saida_id': nfe.id, 'titulo_id': guia.titulo_pagar_id,
                'canal': guia.canal, 'receita_codigo': receita,
            },
        )
        resultado.append({'guia': guia, 'criada': True})
    return {'proposta': proposta, 'guias': resultado}


@transaction.atomic
def registrar_dados_portal(
    guia_id: int,
    *,
    usuario,
    numero_guia: str | None = None,
    linha_digitavel: str | None = None,
    codigo_barras: str | None = None,
    pdf_guia=None,
) -> GuiaDifalFcp:
    """Registra os dados da guia emitida no portal da UF (+ PDF)."""
    guia = GuiaDifalFcp.objects.select_for_update().get(pk=guia_id)
    if guia.status == GuiaDifalFcp.Status.CANCELADA:
        raise GuiaDifalError('Guia cancelada não recebe dados do portal.', codigo='GUIA_CANCELADA')
    anterior = capturar_snapshot(guia, GUIA_ALLOWLIST)
    if numero_guia is not None:
        guia.numero_guia = numero_guia.strip()
    if linha_digitavel is not None:
        guia.linha_digitavel = re.sub(r'\s+', ' ', linha_digitavel).strip()
    if codigo_barras is not None:
        guia.codigo_barras = re.sub(r'\D', '', codigo_barras)
    if pdf_guia is not None:
        guia.pdf_guia = pdf_guia
    if guia.numero_guia or guia.linha_digitavel or guia.pdf_guia:
        guia.emitida_no_portal_em = guia.emitida_no_portal_em or timezone.now()
    guia.save()
    if guia.titulo_pagar_id and guia.numero_guia:
        TituloFinanceiro.objects.filter(pk=guia.titulo_pagar_id).update(
            numero_guia=guia.numero_guia,
        )
    _registrar_auditoria_guia(
        usuario, guia, operacao='UPDATE', anterior=anterior,
        acao='guia_difal_fcp_dados_portal',
        detalhes={'tem_pdf': bool(guia.pdf_guia)},
    )
    return guia


@transaction.atomic
def marcar_guia_paga(
    guia_id: int,
    *,
    usuario,
    paga_em: date | None = None,
    valor_pago: Decimal | None = None,
    comprovante=None,
) -> GuiaDifalFcp:
    """Baixa a guia como paga (comprovante anexável aqui ou depois).

    Não baixa o título financeiro automaticamente: a baixa do título
    segue o fluxo do financeiro (conciliação), para não duplicar com
    extrato bancário. O vínculo guia ↔ título fica registrado.
    """
    guia = GuiaDifalFcp.objects.select_for_update().get(pk=guia_id)
    if guia.status == GuiaDifalFcp.Status.CANCELADA:
        raise GuiaDifalError('Guia cancelada não pode ser marcada como paga.', codigo='GUIA_CANCELADA')
    anterior = capturar_snapshot(guia, GUIA_ALLOWLIST)
    guia.status = GuiaDifalFcp.Status.PAGA
    guia.paga_em = paga_em or timezone.localdate()
    guia.valor_pago = _dec(valor_pago) if valor_pago is not None else guia.valor
    if comprovante is not None:
        guia.comprovante_pagamento = comprovante
    guia.save()
    _registrar_auditoria_guia(
        usuario, guia, operacao='UPDATE', anterior=anterior,
        acao='guia_difal_fcp_paga',
        detalhes={
            'paga_em': guia.paga_em.isoformat(),
            'valor_pago': str(guia.valor_pago),
            'tem_comprovante': bool(guia.comprovante_pagamento),
            'titulo_id': guia.titulo_pagar_id,
        },
    )
    return guia


@transaction.atomic
def cancelar_guia(guia_id: int, *, usuario, motivo: str = '') -> GuiaDifalFcp:
    """Cancela a guia e o título vinculado ainda em aberto."""
    guia = GuiaDifalFcp.objects.select_for_update().get(pk=guia_id)
    if guia.status == GuiaDifalFcp.Status.PAGA:
        raise GuiaDifalError('Guia paga não pode ser cancelada.', codigo='GUIA_PAGA')
    if guia.status == GuiaDifalFcp.Status.CANCELADA:
        return guia
    anterior = capturar_snapshot(guia, GUIA_ALLOWLIST)
    guia.status = GuiaDifalFcp.Status.CANCELADA
    guia.cancelada_em = timezone.now()
    guia.cancelada_por = usuario if getattr(usuario, 'pk', None) else None
    guia.motivo_cancelamento = (motivo or '').strip()
    guia.save()
    titulo = guia.titulo_pagar
    if titulo is not None and not titulo.cancelado and titulo.valor_baixado == 0:
        anterior_titulo = snapshot_titulo_financeiro(titulo)
        titulo.cancelado = True
        titulo.status = TituloFinanceiro.Status.CANCELADO
        titulo.cancelado_em = timezone.now()
        titulo.motivo_cancelamento = (
            f'Guia {guia.tipo} #{guia.id} cancelada. {guia.motivo_cancelamento}'.strip()
        )
        titulo.save(update_fields=[
            'cancelado', 'status', 'cancelado_em', 'motivo_cancelamento', 'atualizado_em',
        ])
        registrar_titulo_financeiro(
            usuario=usuario, titulo=titulo, operacao='UPDATE',
            estado_anterior=anterior_titulo,
            acao='titulo_guia_difal_fcp_cancelado',
            anexos={'_detalhes': {'guia_id': guia.id}},
            permitir_evento_sem_diff=True,
        )
    _registrar_auditoria_guia(
        usuario, guia, operacao='UPDATE', anterior=anterior,
        acao='guia_difal_fcp_cancelada',
        detalhes={'motivo': guia.motivo_cancelamento},
    )
    return guia
