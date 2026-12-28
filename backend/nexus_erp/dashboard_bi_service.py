"""Serviços BI por módulo — KPIs, gráficos, rankings e alertas (ERP 4.0.8)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.cadastros.models import Empresa, Fornecedor
from apps.comercial.models import ItemPedidoVenda, PedidoCompra, PedidoVenda, Proposta
from apps.fiscal.central_dfe.service import resumo_central_dfe_dashboard
from apps.expedicao.models import Expedicao, StatusExpedicao, TipoOperacaoExpedicao
from apps.expedicao.services.expedicao_service import resumo_expedicoes_por_status
from apps.fiscal.models import (
    AtendimentoEstoque,
    CTeHistoricoImportado,
    EstoqueCorrida,
    ItemNFeEntradaConferencia,
    ItemNFeSaida,
    NFeEntrada,
    NFeSaida,
    NFeSefazStatusConsulta,
)
from apps.fiscal.snapshot_fiscal_helpers import (
    _dec as _snap_dec,
    get_cofins_snapshot,
    get_difal_snapshot,
    get_icms_snapshot,
    get_ipi_snapshot,
    get_pis_snapshot,
)
from apps.fiscal.nfe_saida_apresentacao import montar_apresentacao_nfe_saida
from apps.produtos.models import Produto, q_produto_sem_ncm_efetivo
from apps.qualidade.models import CertificadoQualidade

from nexus_erp.dashboard_filters import DashboardFilters, ids_empresa_filtro, periodo_anterior, periodo_dict
from nexus_erp.dashboard_operacional_resumo import (
    resumo_pendencias_produto_estoque,
    resumo_pendencias_qualidade,
)
from nexus_erp.dashboard_permissions import modulos_permitidos, permissoes_dashboard, usuario_pode_ver_dashboard_modulo

RANKING_LIMIT = 5
ULTIMOS_LIMIT = 5


def _dec(v) -> Decimal:
    if v is None:
        return Decimal('0')
    if isinstance(v, Decimal):
        return v
    return Decimal(str(v))


def _kpi(kid: str, titulo: str, valor, formato: str = 'numero', link: str | None = None, subtitulo: str = '') -> dict:
    return {
        'id': kid,
        'titulo': titulo,
        'valor': valor,
        'formato': formato,
        'link': link,
        'subtitulo': subtitulo,
    }


def _chart(cid: str, titulo: str, tipo: str, dados: list[dict], link: str | None = None) -> dict:
    return {'id': cid, 'titulo': titulo, 'tipo': tipo, 'dados': dados, 'link': link}


def _ranking(rid: str, titulo: str, itens: list[dict]) -> dict:
    return {'id': rid, 'titulo': titulo, 'itens': itens[:RANKING_LIMIT]}


def _alerta(modulo: str, severidade: str, titulo: str, mensagem: str, link: str) -> dict:
    return {
        'modulo': modulo,
        'severidade': severidade,
        'titulo': titulo,
        'mensagem': mensagem,
        'link': link,
    }


def _filtro_empresa(qs, f: DashboardFilters, campo: str = 'empresa', *, sem_empresa_eh_padrao: bool = False):
    """Escopo multiempresa do BI: empresa explícita, consolidado do
    usuário restrito (empresas permitidas) ou consolidado total.

    ``sem_empresa_eh_padrao``: registros legados sem empresa (ex.: saldo
    de estoque anterior ao M7) contam na empresa padrão (Nexus).
    """
    ids = ids_empresa_filtro(f)
    if ids is None:
        return qs
    if sem_empresa_eh_padrao:
        from apps.core.empresa_escopo import empresa_padrao_pk

        padrao = empresa_padrao_pk()
        if padrao is not None and padrao in ids:
            return qs.filter(Q(**{f'{campo}_id__in': ids}) | Q(**{f'{campo}__isnull': True}))
    return qs.filter(**{f'{campo}_id__in': ids})


def _filtro_empresa_pv(qs, f: DashboardFilters):
    return _filtro_empresa(qs, f, 'empresa_emitente')


def _filtro_empresa_nfe(qs, f: DashboardFilters):
    return _filtro_empresa(qs, f, 'empresa_emitente')


def _filtro_periodo_data(qs, f: DashboardFilters, campo: str = 'data'):
    return qs.filter(**{f'{campo}__gte': f.data_inicio, f'{campo}__lte': f.data_fim})


def _base_bi(modulo: str, f: DashboardFilters) -> dict:
    return {
        'modulo': modulo,
        'periodo': periodo_dict(f),
        'kpis': [],
        'graficos': [],
        'rankings': [],
        'alertas': [],
        'ultimos': [],
        'links': [],
    }


# ---------------------------------------------------------------------------
# Comercial
# ---------------------------------------------------------------------------

def montar_bi_comercial(f: DashboardFilters) -> dict:
    out = _base_bi('comercial', f)
    pv_qs = PedidoVenda.objects.select_related('cliente')
    pv_qs = _filtro_empresa_pv(pv_qs, f)
    prop_qs = _filtro_empresa(Proposta.objects.select_related('cliente'), f, 'empresa_emitente')

    abertos = pv_qs.filter(status__icontains='ABERTO').exclude(status__icontains='CANCEL').count()
    parciais = pv_qs.filter(
        Q(status__icontains='PARCIAL') | Q(status__icontains='EM_FATURAMENTO'),
    ).count()
    pv_periodo = _filtro_periodo_data(pv_qs, f)
    faturados = pv_periodo.filter(status__icontains='FATURADO').count()
    valor_faturado = pv_periodo.filter(status__icontains='FATURADO').aggregate(t=Sum('valor_total'))['t'] or Decimal('0')

    pv_aberto_qs = pv_qs.exclude(status__icontains='FATURADO').exclude(status__icontains='CANCEL')
    valor_aberto = _dec(pv_aberto_qs.aggregate(t=Sum('valor_total'))['t'])

    propostas_abertas = prop_qs.filter(
        Q(status__icontains='ABERT') | Q(status__icontains='PEND') | Q(status__icontains='REABERT'),
    ).exclude(status__icontains='CANCEL').count()
    propostas_convertidas = prop_qs.filter(status__icontains='CONVERT').count()

    # Indicadores do período (base da comparação com o período anterior).
    pedidos_periodo = pv_periodo.exclude(status__icontains='CANCEL').count()
    valor_pedidos_periodo = _dec(
        pv_periodo.exclude(status__icontains='CANCEL').aggregate(t=Sum('valor_total'))['t']
    )
    ticket_medio = (
        (_dec(valor_faturado) / faturados).quantize(Decimal('0.01'))
        if faturados
        else Decimal('0.00')
    )
    prop_periodo = _filtro_periodo_data(prop_qs, f)
    propostas_periodo = prop_periodo.count()
    propostas_ganhas = prop_periodo.filter(
        Q(status__icontains='CONVERT') | Q(status__icontains='APROVAD'),
    ).count()
    propostas_perdidas = prop_periodo.filter(
        Q(status__icontains='PERDID')
        | Q(status__icontains='REJEITAD')
        | Q(status__icontains='CANCELAD'),
    ).count()
    decididas = propostas_ganhas + propostas_perdidas
    taxa_conversao = (
        (Decimal(propostas_ganhas) * Decimal('100') / decididas).quantize(Decimal('0.1'))
        if decididas
        else Decimal('0.0')
    )

    out['kpis'] = [
        _kpi('valor_faturado', 'Vendas faturadas no período', str(_dec(valor_faturado)), 'moeda', '/pedidos-venda?status=FATURADO'),
        _kpi('ticket_medio', 'Ticket médio (faturado)', str(ticket_medio), 'moeda', '/pedidos-venda?status=FATURADO', subtitulo=f'{faturados} pedido(s) faturado(s)'),
        _kpi('pedidos_periodo', 'Pedidos no período', pedidos_periodo, link='/pedidos-venda', subtitulo=f'Valor dos pedidos: {valor_pedidos_periodo}'),
        _kpi('pedidos_faturados', 'Faturados no período', faturados, link='/pedidos-venda?status=FATURADO'),
        _kpi('valor_aberto', 'Valor a faturar', str(valor_aberto), 'moeda', '/pedidos-venda?status=aberto'),
        _kpi('pedidos_abertos', 'Pedidos abertos', abertos, link='/pedidos-venda?status=aberto'),
        _kpi('pedidos_parciais', 'Parcialmente faturados', parciais, link='/pedidos-venda?status=PARCIAL'),
        _kpi('propostas_periodo', 'Propostas no período', propostas_periodo, link='/propostas'),
        _kpi('propostas_abertas', 'Propostas abertas', propostas_abertas, link='/propostas?status=PENDENTE'),
        _kpi('propostas_ganhas', 'Propostas ganhas no período', propostas_ganhas, link='/propostas?status=CONVERTIDA'),
        _kpi('propostas_perdidas', 'Propostas perdidas no período', propostas_perdidas, link='/propostas?status=Rejeitada'),
        _kpi(
            'taxa_conversao',
            'Conversão de propostas',
            str(taxa_conversao),
            'percentual',
            '/propostas?status=CONVERTIDA',
            subtitulo=f'{propostas_ganhas} ganha(s) de {decididas} decidida(s)' if decididas else 'Sem propostas decididas no período',
        ),
        _kpi('propostas_convertidas', 'Propostas convertidas (total)', propostas_convertidas, link='/propostas?status=CONVERTIDA'),
    ]
    # Herói nomeado no payload: o card da home fatia 4 KPIs e, sem isto,
    # dependeria do fallback do frontend para saber qual número destacar.
    out['hero_kpi_id'] = 'valor_aberto'

    status_rows = (
        pv_qs.values('status')
        .annotate(total=Count('id'))
        .order_by('-total')[:8]
    )
    out['graficos'].append(
        _chart(
            'pedidos_por_status',
            'Pedidos por status',
            'bar',
            [{'label': (r['status'] or '—'), 'valor': r['total']} for r in status_rows],
            link='/pedidos-venda',
        ),
    )

    evolucao = (
        _filtro_periodo_data(pv_qs, f)
        .annotate(mes=TruncMonth('data'))
        .values('mes')
        .annotate(total=Count('id'))
        .order_by('mes')
    )
    out['graficos'].append(
        _chart(
            'evolucao_pedidos',
            'Evolução de pedidos',
            'line',
            [{'label': (r['mes'].strftime('%m/%Y') if r['mes'] else '—'), 'valor': r['total']} for r in evolucao],
            link='/pedidos-venda',
        ),
    )

    prop_status = (
        prop_qs.values('status')
        .annotate(total=Count('id'))
        .order_by('-total')[:6]
    )
    out['graficos'].append(
        _chart(
            'propostas_por_status',
            'Propostas por status',
            'donut',
            [{'label': (r['status'] or '—'), 'valor': r['total']} for r in prop_status],
            link='/propostas',
        ),
    )

    vendas_mes = (
        pv_periodo.filter(status__icontains='FATURADO')
        .annotate(mes=TruncMonth('data'))
        .values('mes')
        .annotate(total=Sum('valor_total'))
        .order_by('mes')
    )
    out['graficos'].append(
        _chart(
            'vendas_valor_periodo',
            'Vendas faturadas por mês (R$)',
            'bar',
            [
                {
                    'label': (r['mes'].strftime('%m/%Y') if r['mes'] else '—'),
                    'valor': float(_dec(r['total'])),
                }
                for r in vendas_mes
            ],
            link='/pedidos-venda?status=FATURADO',
        ),
    )
    out['graficos'].append(
        _chart(
            'propostas_funil_periodo',
            'Propostas do período — ganhas x perdidas',
            'donut',
            [
                {'label': 'Ganhas', 'valor': propostas_ganhas, 'link': '/propostas?status=CONVERTIDA'},
                {'label': 'Perdidas', 'valor': propostas_perdidas, 'link': '/propostas?status=Rejeitada'},
                {'label': 'Abertas (foto atual)', 'valor': propostas_abertas, 'link': '/propostas?status=PENDENTE'},
            ],
            link='/propostas',
        ),
    )

    top_clientes = (
        pv_qs.filter(cliente_id__isnull=False)
        .values('cliente__razao_social')
        .annotate(total=Sum('valor_total'))
        .order_by('-total')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_clientes',
            'Top clientes por valor',
            [
                {
                    'label': r['cliente__razao_social'] or '—',
                    'valor': str(_dec(r['total'])),
                    'link': '/pedidos-venda',
                }
                for r in top_clientes
            ],
        ),
    )

    top_produtos = (
        ItemPedidoVenda.objects.filter(pedido__in=pv_qs.values('pk'))
        .values('produto__descricao', 'produto__codigo_completo')
        .annotate(qtd=Sum('quantidade'))
        .order_by('-qtd')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_produtos',
            'Top produtos vendidos',
            [
                {
                    'label': r['produto__codigo_completo'] or r['produto__descricao'] or '—',
                    'valor': str(_dec(r['qtd'])),
                    'link': '/produtos',
                }
                for r in top_produtos
            ],
        ),
    )

    maiores_abertos = pv_qs.filter(status__icontains='ABERTO').order_by('-valor_total')[:RANKING_LIMIT]
    out['rankings'].append(
        _ranking(
            'maiores_pedidos_abertos',
            'Maiores pedidos em aberto',
            [
                {
                    'label': p.numero,
                    'valor': str(_dec(p.valor_total)),
                    'link': f'/pedidos-venda?pedido={p.pk}',
                }
                for p in maiores_abertos
            ],
        ),
    )

    for p in pv_qs.order_by('-data', '-id')[:ULTIMOS_LIMIT]:
        out['ultimos'].append(
            {
                'tipo': 'pedido_venda',
                'titulo': p.numero,
                'subtitulo': p.cliente.razao_social if p.cliente_id else '',
                'valor': str(_dec(p.valor_total)),
                'status': p.status or '',
                'data': p.data.isoformat(),
                'link': f'/pedidos-venda?pedido={p.pk}',
            },
        )

    for pr in prop_qs.order_by('-data', '-id')[:ULTIMOS_LIMIT]:
        out['ultimos'].append(
            {
                'tipo': 'proposta',
                'titulo': pr.numero,
                'subtitulo': pr.cliente.razao_social if pr.cliente_id else (pr.cliente_avulso_nome or ''),
                'valor': '',
                'status': pr.status or '',
                'data': pr.data.isoformat(),
                'link': '/propostas',
            },
        )

    if abertos:
        out['alertas'].append(
            _alerta('comercial', 'aviso', 'Pedidos abertos', f'{abertos} pedido(s) aberto(s).', '/pedidos-venda?status=aberto'),
        )
    if parciais:
        out['alertas'].append(
            _alerta(
                'comercial',
                'info',
                'Parcialmente faturados',
                f'{parciais} pedido(s) parcialmente faturado(s).',
                '/pedidos-venda?status=PARCIAL',
            ),
        )
    vencidas = prop_qs.filter(validade__lt=timezone.localdate()).exclude(status__icontains='CONVERT').count()
    if vencidas:
        out['alertas'].append(
            _alerta('comercial', 'aviso', 'Propostas vencidas', f'{vencidas} proposta(s) vencida(s).', '/propostas'),
        )

    return out


# ---------------------------------------------------------------------------
# Fiscal
# ---------------------------------------------------------------------------


def _hero_kpi_id_fiscal(
    *,
    auth_prod: int,
    rej_prod: int,
    enviada_prod: int,
    auth_homolog: int,
    rej_homolog: int,
) -> str:
    tem_producao = auth_prod > 0 or rej_prod > 0 or enviada_prod > 0
    if tem_producao:
        if rej_prod > 0 and auth_prod == 0:
            return 'nfe_rej_prod'
        return 'nfe_auth_prod'
    if rej_homolog > 0 and auth_homolog == 0:
        return 'nfe_rej_homolog'
    return 'nfe_auth_homolog'


def _impostos_nfe_periodo(nf_qs, f: DashboardFilters) -> dict[str, Decimal]:
    """Tributos das NF-e autorizadas em produção no período (snapshot fiscal).

    Mesma fonte da DRE Gerencial (snapshot do item); sem snapshot, o item
    contribui zero — nenhum valor é estimado.
    """
    totais = {
        'icms': Decimal('0'),
        'difal': Decimal('0'),
        'ipi': Decimal('0'),
        'pis': Decimal('0'),
        'cofins': Decimal('0'),
    }
    itens = ItemNFeSaida.objects.filter(
        nf__in=nf_qs.filter(
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            data__gte=f.data_inicio,
            data__lte=f.data_fim,
        ).values('pk'),
    ).only('snapshot_fiscal')
    for item in itens.iterator(chunk_size=500):
        snap = item.snapshot_fiscal if isinstance(item.snapshot_fiscal, dict) else {}
        icms_s = get_icms_snapshot(snap)
        difal_s = get_difal_snapshot(snap)
        totais['icms'] += (
            _snap_dec(icms_s.get('valor')) + _snap_dec(icms_s.get('fcp')) + _snap_dec(icms_s.get('valor_icms_st'))
        )
        totais['difal'] += _snap_dec(difal_s.get('v_icms_uf_dest')) + _snap_dec(difal_s.get('v_fcp_uf_dest'))
        totais['ipi'] += _snap_dec(get_ipi_snapshot(snap).get('valor'))
        totais['pis'] += _snap_dec(get_pis_snapshot(snap).get('valor'))
        totais['cofins'] += _snap_dec(get_cofins_snapshot(snap).get('valor'))
    totais['total'] = sum(totais.values(), Decimal('0'))
    return totais


def montar_bi_fiscal(f: DashboardFilters) -> dict:
    out = _base_bi('fiscal', f)
    nf_qs = _filtro_empresa_nfe(NFeSaida.objects.select_related('cliente'), f)
    entrada_qs = _filtro_empresa(NFeEntrada.objects.select_related('fornecedor'), f, 'empresa_destinataria')
    entrada_propria = entrada_qs.filter(
        tipo_origem__in=(
            NFeEntrada.TipoOrigem.ENTRADA_PROPRIA_IMPORTADA,
            NFeEntrada.TipoOrigem.ENTRADA_PROPRIA_EMITIDA,
        ),
    ).count()
    cte_historico = _filtro_empresa(CTeHistoricoImportado.objects.all(), f, 'empresa_tomadora').count()

    rascunhos = nf_qs.filter(status__icontains='RASCUNHO').count()
    prontas = nf_qs.filter(status_conferencia='PRONTA_PARA_EMISSAO').count()
    auth_homolog = nf_qs.filter(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO).count()
    rej_homolog = nf_qs.filter(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.REJEITADA_HOMOLOGACAO).count()
    auth_prod = nf_qs.filter(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO).count()
    rej_prod = nf_qs.filter(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.REJEITADA_PRODUCAO).count()
    enviada_prod = nf_qs.filter(
        status_emissao_sefaz__in=(
            NFeSaida.StatusEmissaoSefaz.ENVIADA_PRODUCAO,
            NFeSaida.StatusEmissaoSefaz.AGUARDANDO_PROCESSAMENTO,
        ),
    ).count()
    erro = nf_qs.filter(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO).count()
    canceladas = nf_qs.filter(status__icontains='CANCEL').count()

    dfe = resumo_central_dfe_dashboard(f.empresa_id)

    nf_periodo_qs = _filtro_periodo_data(nf_qs, f)
    emitidas_periodo = nf_periodo_qs.exclude(status__icontains='RASCUNHO').count()
    auth_prod_periodo_qs = nf_periodo_qs.filter(
        status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
    )
    auth_prod_periodo = auth_prod_periodo_qs.count()
    valor_auth_periodo = _dec(auth_prod_periodo_qs.aggregate(t=Sum('valor_total'))['t'])
    rej_periodo = nf_periodo_qs.filter(
        status_emissao_sefaz__in=(
            NFeSaida.StatusEmissaoSefaz.REJEITADA_PRODUCAO,
            NFeSaida.StatusEmissaoSefaz.REJEITADA_HOMOLOGACAO,
        ),
    ).count()
    pendentes_emissao = rascunhos + prontas + enviada_prod + erro
    impostos = _impostos_nfe_periodo(nf_qs, f)

    out['hero_kpi_id'] = _hero_kpi_id_fiscal(
        auth_prod=auth_prod,
        rej_prod=rej_prod,
        enviada_prod=enviada_prod,
        auth_homolog=auth_homolog,
        rej_homolog=rej_homolog,
    )
    out['kpis'] = [
        _kpi('nfe_emitidas_periodo', 'NF-e emitidas no período', emitidas_periodo, link='/nfe-saida'),
        _kpi('nfe_autorizadas_periodo', 'Autorizadas produção no período', auth_prod_periodo, link='/nfe-saida?status_emissao=autorizada_producao'),
        _kpi('nfe_valor_autorizado_periodo', 'Valor autorizado no período', str(valor_auth_periodo), 'moeda', '/nfe-saida?status_emissao=autorizada_producao'),
        _kpi('nfe_rejeitadas_periodo', 'Rejeitadas no período', rej_periodo, link='/nfe-saida?status_emissao=rejeitada_producao'),
        _kpi('nfe_pendentes_emissao', 'Pendentes de emissão', pendentes_emissao, link='/nfe-saida', subtitulo=f'{rascunhos} rascunho(s) · {prontas} pronta(s) · {enviada_prod} enviada(s) · {erro} erro(s)'),
        _kpi('impostos_periodo', 'Impostos NF-e produção no período', str(impostos['total'].quantize(Decimal('0.01'))), 'moeda', '/nfe-saida?status_emissao=autorizada_producao', subtitulo='ICMS/DIFAL/IPI/PIS/COFINS do snapshot fiscal'),
        _kpi('nfe_auth_prod', 'Autorizadas produção', auth_prod, link='/nfe-saida?status_emissao=autorizada_producao'),
        _kpi('nfe_rej_prod', 'Rejeitadas produção', rej_prod, link='/nfe-saida?status_emissao=rejeitada_producao'),
        _kpi('nfe_enviada_prod', 'Enviadas produção', enviada_prod, link='/nfe-saida?status_emissao=enviada_producao'),
        _kpi('nfe_auth_homolog', 'Autorizadas homologação', auth_homolog, link='/nfe-saida?status_emissao=autorizada_homologacao'),
        _kpi('nfe_rej_homolog', 'Rejeitadas homologação', rej_homolog, link='/nfe-saida?status_emissao=rejeitada_homologacao'),
        _kpi('nfe_rascunhos', 'Rascunhos', rascunhos, link='/nfe-saida?status=rascunho'),
        _kpi('nfe_prontas', 'Prontas para emissão', prontas, link='/nfe-saida'),
        _kpi('nfe_erro_tx', 'Erro transmissão', erro, link='/nfe-saida?status_emissao=erro_transmissao'),
        _kpi('nfe_canceladas', 'Canceladas', canceladas, link='/nfe-saida?status=CANCELADA'),
        _kpi('dfe_pendentes_entrada', 'DF-e pendentes de entrada', dfe['pendentes_entrada'], link='/central-dfe'),
        _kpi(
            'dfe_aguardando_manifestacao',
            'NF-e aguardando manifestação',
            dfe['aguardando_manifestacao'],
            link='/central-dfe',
        ),
        _kpi('dfe_xml_pendente', 'XML DF-e pendente', dfe['xml_pendente'], link='/central-dfe'),
        _kpi('dfe_cte_pendentes', 'CT-e pendentes', dfe['cte_pendentes'], link='/central-dfe'),
        _kpi('nfe_entrada_total', 'NF-e entrada', entrada_qs.count(), link='/nfe-entrada'),
        _kpi(
            'nfe_entrada_propria',
            'Entrada própria',
            entrada_propria,
            link='/nfe-entrada?tipo_origem=entrada_propria',
        ),
        _kpi('cte_historico_importado', 'CT-e importados', cte_historico, link='/central-dfe'),
    ]

    status_chart_homolog = [
        {'label': 'Rascunho', 'valor': rascunhos},
        {'label': 'Pronta emissão', 'valor': prontas},
        {'label': 'Auth. homolog.', 'valor': auth_homolog},
        {'label': 'Rej. homolog.', 'valor': rej_homolog},
        {'label': 'Erro transmissão', 'valor': erro},
        {'label': 'Cancelada', 'valor': canceladas},
    ]
    out['graficos'].append(_chart('nfe_saida_homologacao', 'NF-e saída — homologação', 'bar', status_chart_homolog, link='/nfe-saida'))

    status_chart_prod = [
        {'label': 'Auth. produção', 'valor': auth_prod},
        {'label': 'Rej. produção', 'valor': rej_prod},
        {'label': 'Enviada produção', 'valor': enviada_prod},
    ]
    out['graficos'].append(_chart('nfe_saida_producao', 'NF-e saída — produção', 'bar', status_chart_prod, link='/nfe-saida?status_emissao=autorizada_producao'))

    dfe_chart = [
        {'label': 'Pend. entrada', 'valor': dfe['pendentes_entrada']},
        {'label': 'Aguard. manifest.', 'valor': dfe['aguardando_manifestacao']},
        {'label': 'XML pendente', 'valor': dfe['xml_pendente']},
        {'label': 'CT-e pendente', 'valor': dfe['cte_pendentes']},
    ]
    out['graficos'].append(_chart('dfe_recebidos_alertas', 'DF-e recebidos — fila', 'donut', dfe_chart, link='/central-dfe'))
    out['graficos'].append(
        _chart(
            'impostos_por_tipo',
            'Impostos do período por tipo (R$)',
            'donut',
            [
                {'label': rotulo, 'valor': float(impostos[chave])}
                for chave, rotulo in (
                    ('icms', 'ICMS'),
                    ('difal', 'DIFAL'),
                    ('ipi', 'IPI'),
                    ('pis', 'PIS'),
                    ('cofins', 'COFINS'),
                )
            ],
            link='/nfe-saida?status_emissao=autorizada_producao',
        ),
    )

    nf_periodo = _filtro_periodo_data(nf_qs, f)
    evolucao = (
        nf_periodo.annotate(mes=TruncMonth('data'))
        .values('mes')
        .annotate(total=Count('id'))
        .order_by('mes')
    )
    out['graficos'].append(
        _chart(
            'evolucao_nfe',
            'NF-e no período',
            'line',
            [{'label': (r['mes'].strftime('%m/%Y') if r['mes'] else '—'), 'valor': r['total']} for r in evolucao],
        ),
    )

    cstat_rows = (
        nf_qs.filter(cstat_autorizacao__gt='')
        .exclude(cstat_autorizacao='100')
        .values('cstat_autorizacao')
        .annotate(total=Count('id'))
        .order_by('-total')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_cstat_rejeicao',
            'Top cStat de rejeição',
            [{'label': r['cstat_autorizacao'], 'valor': str(r['total']), 'link': '/nfe-saida?status_emissao=rejeitada_homologacao'} for r in cstat_rows],
        ),
    )

    if dfe['total']:
        out['links'].append(
            {
                'id': 'central_dfe',
                'titulo': 'DF-e Recebidos',
                'descricao': (
                    f"{dfe['total']} documento(s) na fila — "
                    f"{dfe['pendentes_entrada']} pendente(s) de entrada, "
                    f"{dfe['aguardando_manifestacao']} aguardando manifestação."
                ),
                'link': '/central-dfe',
            },
        )

    top_clientes = (
        nf_qs.filter(cliente_id__isnull=False)
        .values('cliente__razao_social')
        .annotate(total=Count('id'))
        .order_by('-total')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_clientes_nfe',
            'Clientes com mais NF-e',
            [{'label': r['cliente__razao_social'] or '—', 'valor': str(r['total']), 'link': '/nfe-saida'} for r in top_clientes],
        ),
    )

    top_forn = (
        entrada_qs.filter(fornecedor_id__isnull=False)
        .values('fornecedor__razao_social')
        .annotate(total=Count('id'))
        .order_by('-total')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_fornecedores_entrada',
            'Fornecedores com mais NF-e entrada',
            [{'label': r['fornecedor__razao_social'] or '—', 'valor': str(r['total']), 'link': '/nfe-entrada'} for r in top_forn],
        ),
    )

    for nf in nf_qs.order_by('-id')[:ULTIMOS_LIMIT]:
        ap = montar_apresentacao_nfe_saida(nf)
        out['ultimos'].append(
            {
                'tipo': 'nfe_saida',
                'titulo': ap['listagem_titulo'],
                'subtitulo': nf.cliente.razao_social if nf.cliente_id else '',
                'valor': str(_dec(nf.valor_total)),
                'status': ap['badge_principal']['label'],
                'data': nf.data.isoformat() if nf.data else '',
                'link': f'/nfe-saida?nfe={nf.pk}',
            },
        )

    sefaz = NFeSefazStatusConsulta.objects.select_related('empresa').order_by('-consultado_em').first()
    if sefaz:
        out['links'].append(
            {
                'id': 'sefaz_status',
                'titulo': 'Status SEFAZ',
                'descricao': f"{sefaz.ambiente}: cStat {sefaz.c_stat} — {sefaz.x_motivo}",
                'link': '/nfe-sefaz',
            },
        )

    hoje = timezone.localdate()
    cert_vencendo = Empresa.objects.filter(
        certificado_validade__lte=hoje + timedelta(days=30),
        certificado_validade__gte=hoje,
    ).count()
    cert_vencido = Empresa.objects.filter(certificado_validade__lt=hoje).count()
    if cert_vencido:
        out['alertas'].append(
            _alerta('fiscal', 'critico', 'Certificado vencido', f'{cert_vencido} empresa(s) com certificado vencido.', '/empresas'),
        )
    elif cert_vencendo:
        out['alertas'].append(
            _alerta('fiscal', 'aviso', 'Certificado vencendo', f'{cert_vencendo} certificado(s) vence(m) em 30 dias.', '/empresas'),
        )
    if rej_homolog:
        out['alertas'].append(
            _alerta('fiscal', 'critico', 'NF-e rejeitada (homologação)', f'{rej_homolog} NF-e rejeitada(s) em homologação.', '/nfe-saida?status_emissao=rejeitada_homologacao'),
        )
    if rej_prod:
        out['alertas'].append(
            _alerta('fiscal', 'critico', 'NF-e rejeitada (produção)', f'{rej_prod} NF-e rejeitada(s) em produção.', '/nfe-saida?status_emissao=rejeitada_producao'),
        )
    if erro:
        out['alertas'].append(
            _alerta('fiscal', 'critico', 'Erro transmissão', f'{erro} NF-e com erro de transmissão.', '/nfe-saida?status_emissao=erro_transmissao'),
        )
    if dfe['aguardando_manifestacao']:
        out['alertas'].append(
            _alerta(
                'fiscal',
                'aviso',
                'Manifestação pendente',
                f"{dfe['aguardando_manifestacao']} NF-e destinada(s) aguardando manifestação.",
                '/central-dfe',
            ),
        )
    if dfe['xml_pendente']:
        out['alertas'].append(
            _alerta(
                'fiscal',
                'aviso',
                'XML DF-e pendente',
                f"{dfe['xml_pendente']} documento(s) com XML ainda não armazenado.",
                '/central-dfe',
            ),
        )
    if dfe['pendentes_entrada']:
        out['alertas'].append(
            _alerta(
                'fiscal',
                'info',
                'DF-e pendentes de entrada',
                f"{dfe['pendentes_entrada']} documento(s) na fila de entrada.",
                '/central-dfe',
            ),
        )

    sem_ncm = Produto.objects.filter(q_produto_sem_ncm_efetivo()).count()
    if sem_ncm:
        out['alertas'].append(
            _alerta('fiscal', 'info', 'Produtos sem NCM', f'{sem_ncm} produto(s) sem NCM.', '/produtos?sem_ncm=1'),
        )

    return out


# ---------------------------------------------------------------------------
# Estoque
# ---------------------------------------------------------------------------


def montar_bi_estoque(f: DashboardFilters) -> dict:
    out = _base_bi('estoque', f)
    total_produtos = Produto.objects.count()
    operacional = resumo_pendencias_produto_estoque(ids_empresa_filtro(f))
    sem_ncm = operacional['sem_ncm']
    saldo_map = {
        row['produto_id']: _dec(row['total'])
        for row in _filtro_empresa(EstoqueCorrida.objects.all(), f, 'empresa', sem_empresa_eh_padrao=True).values('produto_id').annotate(total=Sum('saldo'))
    }
    baixo = 0
    for p in Produto.objects.filter(estoque_minimo__gt=0).only('id', 'estoque_minimo').iterator(chunk_size=500):
        saldo = saldo_map.get(p.pk, Decimal('0'))
        if saldo < _dec(p.estoque_minimo):
            baixo += 1
    negativo = sum(1 for saldo in saldo_map.values() if saldo < Decimal('0'))

    atend_pendentes = _filtro_empresa(AtendimentoEstoque.objects.filter(status='PENDENTE'), f, 'nf_saida__empresa_emitente').count()

    # Valor em estoque: saldo (EstoqueCorrida) x preco_custo/preco_venda do produto.
    valor_estoque_custo = Decimal('0')
    valor_estoque_venda = Decimal('0')
    produtos_com_saldo = [pid for pid, saldo in saldo_map.items() if saldo > 0]
    precos = {
        row['id']: row
        for row in Produto.objects.filter(id__in=produtos_com_saldo).values(
            'id', 'codigo_completo', 'descricao', 'preco_custo', 'preco_venda',
        )
    }
    valor_por_produto: list[tuple[Decimal, dict]] = []
    for pid in produtos_com_saldo:
        row = precos.get(pid)
        if not row:
            continue
        saldo = saldo_map[pid]
        custo = saldo * _dec(row['preco_custo'])
        valor_estoque_custo += custo
        valor_estoque_venda += saldo * _dec(row['preco_venda'])
        valor_por_produto.append((custo, row))
    valor_por_produto.sort(key=lambda x: -x[0])

    entradas_periodo = ItemNFeEntradaConferencia.objects.filter(
        estoque_aplicado_em__date__gte=f.data_inicio,
        estoque_aplicado_em__date__lte=f.data_fim,
    ).count()
    saidas_periodo = _filtro_empresa(
        AtendimentoEstoque.objects.filter(
            estoque_aplicado_em__date__gte=f.data_inicio,
            estoque_aplicado_em__date__lte=f.data_fim,
        ),
        f,
        'nf_saida__empresa_emitente',
    ).count()
    sem_corrida_com_saldo = operacional['sem_corrida_com_saldo']
    produtos_sem_corrida = operacional['produtos_sem_corrida']
    sem_ncm_com_saldo = operacional['sem_ncm_com_saldo']

    out['hero_kpi_id'] = 'produtos_cadastrados'
    if sem_corrida_com_saldo > 0:
        out['hero_kpi_id'] = 'sem_corrida_com_saldo'
    elif produtos_sem_corrida > 0 and total_produtos <= 50:
        out['hero_kpi_id'] = 'produtos_sem_corrida'
    elif baixo > 0:
        out['hero_kpi_id'] = 'estoque_baixo'

    out['kpis'] = [
        _kpi('valor_estoque_custo', 'Valor em estoque (custo)', str(valor_estoque_custo.quantize(Decimal('0.01'))), 'moeda', '/estoque', subtitulo='Saldo x preço de custo do produto'),
        _kpi('valor_estoque_venda', 'Valor em estoque (venda)', str(valor_estoque_venda.quantize(Decimal('0.01'))), 'moeda', '/estoque', subtitulo='Saldo x preço de venda do produto'),
        _kpi('movimentacoes_periodo', 'Movimentações no período', entradas_periodo + saidas_periodo, link='/estoque/kardex', subtitulo=f'{entradas_periodo} entrada(s) · {saidas_periodo} saída(s) aplicadas'),
        _kpi('produtos_cadastrados', 'Produtos cadastrados', total_produtos, link='/produtos'),
        _kpi('produtos_com_saldo', 'Com saldo em estoque', operacional['produtos_com_saldo'], link='/estoque'),
        _kpi('produtos_sem_corrida', 'Sem corrida cadastrada', produtos_sem_corrida, link='/produtos'),
        _kpi('sem_corrida_com_saldo', 'Saldo sem corrida do produto', sem_corrida_com_saldo, link='/produtos'),
        _kpi('produtos_sem_ncm', 'Sem NCM', sem_ncm, link='/produtos?sem_ncm=1'),
        _kpi('sem_ncm_com_saldo', 'Sem NCM com saldo', sem_ncm_com_saldo, link='/produtos?sem_ncm=1'),
        _kpi('estoque_baixo', 'Abaixo do mínimo', baixo, link='/estoque?filtro=baixo_estoque'),
        _kpi('saldo_negativo', 'Saldo negativo', negativo, link='/estoque?filtro=saldo_negativo'),
        _kpi('atendimentos_pendentes', 'Atendimentos pendentes', atend_pendentes, link='/atendimentos-estoque'),
    ]

    familias = (
        Produto.objects.filter(familia_id__isnull=False)
        .values('familia__codigo_figura')
        .annotate(total=Count('id'))
        .order_by('-total')[:8]
    )
    out['graficos'].append(
        _chart(
            'produtos_por_familia',
            'Produtos por família',
            'bar',
            [{'label': r['familia__codigo_figura'] or '—', 'valor': r['total']} for r in familias],
        ),
    )

    alertas_tipos = [
        {'label': 'Baixo estoque', 'valor': baixo},
        {'label': 'Sem corrida', 'valor': produtos_sem_corrida},
        {'label': 'Sem NCM', 'valor': sem_ncm},
        {'label': 'Saldo negativo', 'valor': negativo},
    ]
    out['graficos'].append(_chart('alertas_estoque', 'Alertas por tipo', 'donut', alertas_tipos, link='/estoque?filtro=baixo_estoque'))
    out['rankings'].append(
        _ranking(
            'maior_valor_estoque',
            'Maior valor em estoque (custo)',
            [
                {
                    'label': row['codigo_completo'] or row['descricao'],
                    'valor': str(custo.quantize(Decimal('0.01'))),
                    'link': f"/produtos?produto={row['id']}",
                }
                for custo, row in valor_por_produto[:RANKING_LIMIT]
            ],
        ),
    )

    menores = []
    for p in Produto.objects.order_by('descricao')[:200]:
        saldo = saldo_map.get(p.pk, Decimal('0'))
        if saldo <= Decimal('0'):
            continue
        menores.append((p, saldo))
    menores.sort(key=lambda x: x[1])
    out['rankings'].append(
        _ranking(
            'menor_saldo',
            'Produtos com menor saldo',
            [
                {
                    'label': p.codigo_completo or p.descricao,
                    'valor': str(saldo),
                    'link': f'/produtos?produto={p.pk}',
                }
                for p, saldo in menores[:RANKING_LIMIT]
            ],
        ),
    )

    movimentacoes: list[dict] = []
    for item in (
        ItemNFeEntradaConferencia.objects.filter(estoque_aplicado_em__isnull=False)
        .select_related('produto')
        .order_by('-estoque_aplicado_em')[:ULTIMOS_LIMIT]
    ):
        movimentacoes.append(
            {
                'tipo': 'movimentacao_entrada',
                'titulo': item.produto.codigo_completo if item.produto_id else '—',
                'subtitulo': 'Entrada de estoque aplicada',
                'valor': str(_dec(item.quantidade_estoque_aplicada)),
                'status': 'ENTRADA',
                'data': item.estoque_aplicado_em.date().isoformat(),
                'link': '/estoque/kardex',
                '_ordem': item.estoque_aplicado_em.isoformat(),
            },
        )
    for att in (
        AtendimentoEstoque.objects.filter(estoque_aplicado_em__isnull=False)
        .select_related('produto', 'nf_saida')
        .order_by('-estoque_aplicado_em')[:ULTIMOS_LIMIT]
    ):
        movimentacoes.append(
            {
                'tipo': 'movimentacao_saida',
                'titulo': att.produto.codigo_completo if att.produto_id else '—',
                'subtitulo': f"Saída de estoque · NF-e {att.nf_saida.numero}" if att.nf_saida_id else 'Saída de estoque aplicada',
                'valor': str(_dec(att.quantidade_atendida or att.quantidade_comprometida)),
                'status': 'SAIDA',
                'data': att.estoque_aplicado_em.date().isoformat(),
                'link': '/estoque/kardex',
                '_ordem': att.estoque_aplicado_em.isoformat(),
            },
        )
    movimentacoes.sort(key=lambda m: m['_ordem'], reverse=True)
    for mov in movimentacoes[:ULTIMOS_LIMIT]:
        mov.pop('_ordem', None)
        out['ultimos'].append(mov)

    for att in AtendimentoEstoque.objects.select_related('produto', 'nf_saida').order_by('-criado_em')[:ULTIMOS_LIMIT]:
        out['ultimos'].append(
            {
                'tipo': 'atendimento_estoque',
                'titulo': att.produto.codigo_completo if att.produto_id else '—',
                'subtitulo': att.nf_saida.numero if att.nf_saida_id else '',
                'valor': str(_dec(att.quantidade_comprometida)),
                'status': att.status,
                'data': att.criado_em.date().isoformat() if att.criado_em else '',
                'link': '/atendimentos-estoque',
            },
        )

    if produtos_sem_corrida:
        out['alertas'].append(
            _alerta(
                'estoque',
                'info',
                'Produtos sem corrida',
                f'{produtos_sem_corrida} produto(s) sem corrida/lote cadastrada.',
                '/produtos',
            ),
        )
    if sem_corrida_com_saldo:
        out['alertas'].append(
            _alerta(
                'estoque',
                'aviso',
                'Saldo sem corrida',
                f'{sem_corrida_com_saldo} produto(s) com saldo sem corrida/lote cadastrada.',
                '/produtos',
            ),
        )
    if sem_ncm_com_saldo:
        out['alertas'].append(
            _alerta(
                'estoque',
                'info',
                'Sem NCM com saldo',
                f'{sem_ncm_com_saldo} produto(s) com saldo e sem NCM.',
                '/produtos?sem_ncm=1',
            ),
        )
    if baixo:
        out['alertas'].append(
            _alerta('estoque', 'aviso', 'Baixo estoque', f'{baixo} produto(s) abaixo do mínimo.', '/estoque?filtro=baixo_estoque'),
        )
    if negativo:
        out['alertas'].append(
            _alerta('estoque', 'critico', 'Saldo negativo', f'{negativo} produto(s) com saldo negativo.', '/estoque?filtro=saldo_negativo'),
        )

    return out


# ---------------------------------------------------------------------------
# Compras
# ---------------------------------------------------------------------------


def montar_bi_compras(f: DashboardFilters) -> dict:
    out = _base_bi('compras', f)
    pc_qs = _filtro_empresa(PedidoCompra.objects.select_related('fornecedor'), f, 'empresa')
    pc_all = pc_qs

    abertos = pc_all.filter(status__icontains='ABERT').count()
    aprovados = pc_all.filter(status__icontains='APROV').count()
    parcial = pc_all.filter(Q(status__icontains='PARCIAL') | Q(status__icontains='RECEB_PAR')).count()
    recebidos = pc_all.filter(status__icontains='RECEB').exclude(status__icontains='PARCIAL').count()

    pc_abertos_qs = pc_all.filter(status__icontains='ABERT')
    valor_aberto = _dec(pc_abertos_qs.aggregate(t=Sum('valor_total'))['t'])

    entrada_qs = _filtro_empresa(NFeEntrada.objects.all(), f, 'empresa_destinataria')
    entrada_total = entrada_qs.count()
    entrada_propria = entrada_qs.filter(
        tipo_origem__in=(
            NFeEntrada.TipoOrigem.ENTRADA_PROPRIA_IMPORTADA,
            NFeEntrada.TipoOrigem.ENTRADA_PROPRIA_EMITIDA,
        ),
    ).count()
    cte_historico = _filtro_empresa(CTeHistoricoImportado.objects.all(), f, 'empresa_tomadora').count()

    out['kpis'] = [
        _kpi('pc_abertos', 'Pedidos abertos', abertos, link='/pedidos-compra?status=aberto'),
        _kpi('pc_aprovados', 'Aprovados', aprovados, link='/pedidos-compra?status=aprovado'),
        _kpi('pc_parcial', 'Recebido parcial', parcial, link='/pedidos-compra?status=recebido_parcial'),
        _kpi('pc_recebidos', 'Recebidos', recebidos, link='/pedidos-compra?status=recebido'),
        _kpi('valor_aberto_compras', 'Valor em aberto', str(valor_aberto), 'moeda', '/pedidos-compra?status=aberto'),
        _kpi('nfe_entrada', 'NF-e entrada', entrada_total, link='/nfe-entrada'),
        _kpi(
            'nfe_entrada_propria',
            'Entrada própria',
            entrada_propria,
            link='/nfe-entrada?tipo_origem=entrada_propria',
        ),
        _kpi('cte_historico_importado', 'CT-e importados', cte_historico, link='/central-dfe'),
    ]
    # 5º KPI da lista: com o corte antigo de 4 o card de Compras ficava sem hero.
    out['hero_kpi_id'] = 'valor_aberto_compras'

    status_rows = pc_all.values('status').annotate(total=Count('id')).order_by('-total')[:8]
    out['graficos'].append(
        _chart(
            'pc_por_status',
            'Pedidos de compra por status',
            'bar',
            [{'label': r['status'] or '—', 'valor': r['total']} for r in status_rows],
        ),
    )

    evolucao = (
        _filtro_periodo_data(_filtro_empresa(PedidoCompra.objects.all(), f, 'empresa'), f)
        .annotate(mes=TruncMonth('data'))
        .values('mes')
        .annotate(total=Count('id'))
        .order_by('mes')
    )
    out['graficos'].append(
        _chart(
            'compras_periodo',
            'Compras por período',
            'line',
            [{'label': (r['mes'].strftime('%m/%Y') if r['mes'] else '—'), 'valor': r['total']} for r in evolucao],
        ),
    )

    top_forn = (
        _filtro_empresa(PedidoCompra.objects.filter(fornecedor_id__isnull=False), f, 'empresa')
        .values('fornecedor__razao_social')
        .annotate(total=Sum('valor_total'))
        .order_by('-total')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_fornecedores',
            'Top fornecedores por valor',
            [{'label': r['fornecedor__razao_social'] or '—', 'valor': str(_dec(r['total'])), 'link': '/pedidos-compra'} for r in top_forn],
        ),
    )

    antigos = pc_all.filter(status__icontains='ABERT').order_by('data')[:RANKING_LIMIT]
    out['rankings'].append(
        _ranking(
            'pc_antigos_abertos',
            'Pedidos abertos mais antigos',
            [{'label': p.numero, 'valor': p.data.isoformat(), 'link': f'/pedidos-compra?pedido={p.pk}'} for p in antigos],
        ),
    )

    for p in _filtro_empresa(PedidoCompra.objects.select_related('fornecedor'), f, 'empresa').order_by('-data', '-id')[:ULTIMOS_LIMIT]:
        out['ultimos'].append(
            {
                'tipo': 'pedido_compra',
                'titulo': p.numero,
                'subtitulo': p.fornecedor.razao_social if p.fornecedor_id else '',
                'valor': str(_dec(p.valor_total)),
                'status': p.status or '',
                'data': p.data.isoformat(),
                'link': '/pedidos-compra',
            },
        )

    if abertos:
        out['alertas'].append(
            _alerta('compras', 'aviso', 'Pedidos em aberto', f'{abertos} pedido(s) de compra aberto(s).', '/pedidos-compra?status=aberto'),
        )

    return out


# ---------------------------------------------------------------------------
# Qualidade
# ---------------------------------------------------------------------------


def montar_bi_qualidade(f: DashboardFilters) -> dict:
    out = _base_bi('qualidade', f)
    pend = resumo_pendencias_qualidade(ids_empresa_filtro(f))
    cq_qs = _filtro_empresa(CertificadoQualidade.objects.all(), f, 'empresa')

    out['hero_kpi_id'] = 'cq_rastreabilidade_pendente' if pend['cq_rastreabilidade_pendente'] else 'cq_rascunho'

    out['kpis'] = [
        _kpi('cq_emitidos', 'Certificados emitidos', pend['cq_emitidos'], link='/certificados'),
        _kpi('cq_rascunho', 'CQ em rascunho', pend['cq_rascunho'], link='/certificados?status=rascunho'),
        _kpi(
            'cq_rastreabilidade_pendente',
            'CQ com rastreabilidade pendente',
            pend['cq_rastreabilidade_pendente'],
            link='/certificados?status=rascunho',
        ),
        _kpi(
            'itens_rastreabilidade_pendente',
            'Itens CQ pendentes',
            pend['itens_rastreabilidade_pendente'],
            link='/certificados?status=rascunho',
        ),
        _kpi('cf_rascunho', 'CF fornecedor em rascunho', pend['cf_rascunho'], link='/certificados-fornecedor'),
        _kpi('cf_registrados', 'CF fornecedor registrados', pend['cf_registrados'], link='/certificados-fornecedor'),
        _kpi('corridas_lotes', 'Corridas / lotes', pend['corridas'], link='/corridas'),
        _kpi('pendencias_total', 'Pendências totais', pend['pendencias_total']),
    ]

    cq_status = cq_qs.values('status').annotate(total=Count('id')).order_by('-total')
    out['graficos'].append(
        _chart(
            'cert_por_status',
            'Certificados CQ por status',
            'donut',
            [{'label': r['status'] or '—', 'valor': r['total']} for r in cq_status],
        ),
    )

    pendencias_chart = [
        {'label': 'CQ rascunho', 'valor': pend['cq_rascunho']},
        {'label': 'CQ rastreab. pend.', 'valor': pend['cq_rastreabilidade_pendente']},
        {'label': 'CF rascunho', 'valor': pend['cf_rascunho']},
        {'label': 'Itens pendentes', 'valor': pend['itens_rastreabilidade_pendente']},
    ]
    out['graficos'].append(_chart('pendencias_qualidade', 'Pendências de qualidade', 'donut', pendencias_chart))

    evolucao = (
        _filtro_periodo_data(cq_qs, f, 'data_emissao')
        .annotate(mes=TruncMonth('data_emissao'))
        .values('mes')
        .annotate(total=Count('id'))
        .order_by('mes')
    )
    out['graficos'].append(
        _chart(
            'cert_periodo',
            'Certificados no período',
            'line',
            [{'label': (r['mes'].strftime('%m/%Y') if r['mes'] else '—'), 'valor': r['total']} for r in evolucao],
        ),
    )

    top_prod = (
        cq_qs.filter(itens__produto_id__isnull=False)
        .values('itens__produto__descricao')
        .annotate(total=Count('id', distinct=True))
        .order_by('-total')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_produtos_cert',
            'Produtos com mais certificados',
            [{'label': r['itens__produto__descricao'] or '—', 'valor': str(r['total']), 'link': '/certificados'} for r in top_prod],
        ),
    )

    for c in cq_qs.order_by('-criado_em')[:ULTIMOS_LIMIT]:
        out['ultimos'].append(
            {
                'tipo': 'certificado_qualidade',
                'titulo': c.numero or f'CQ #{c.pk}',
                'subtitulo': c.cliente_nome_snapshot or '',
                'valor': '',
                'status': c.status,
                'data': c.data_emissao.isoformat() if c.data_emissao else '',
                'link': '/certificados',
            },
        )

    if pend['cq_rascunho']:
        out['alertas'].append(
            _alerta(
                'qualidade',
                'aviso',
                'CQ em rascunho',
                f"{pend['cq_rascunho']} certificado(s) de qualidade em rascunho.",
                '/certificados?status=rascunho',
            ),
        )
    if pend['cq_rastreabilidade_pendente']:
        out['alertas'].append(
            _alerta(
                'qualidade',
                'critico',
                'Rastreabilidade pendente',
                f"{pend['cq_rastreabilidade_pendente']} CQ com itens de rastreabilidade pendente.",
                '/certificados?status=rascunho',
            ),
        )
    if pend['cf_rascunho']:
        out['alertas'].append(
            _alerta(
                'qualidade',
                'aviso',
                'CF fornecedor em rascunho',
                f"{pend['cf_rascunho']} certificado(s) de fornecedor em rascunho.",
                '/certificados-fornecedor',
            ),
        )

    return out


# ---------------------------------------------------------------------------
# Expedição
# ---------------------------------------------------------------------------

_STATUS_EXPEDICAO_LABEL = dict(StatusExpedicao.choices)
_TIPO_OPERACAO_LABEL = dict(TipoOperacaoExpedicao.choices)


def _hero_kpi_id_expedicao(*, ocorrencia: int, em_andamento: int) -> str:
    if ocorrencia > 0:
        return 'exp_ocorrencia'
    if em_andamento > 0:
        return 'exp_em_andamento'
    return 'exp_total'


def montar_bi_expedicao(f: DashboardFilters) -> dict:
    out = _base_bi('expedicao', f)
    resumo = resumo_expedicoes_por_status(ids_empresa_filtro(f))
    em_andamento = (
        resumo['aguardando_separacao']
        + resumo['aguardando_retirada_fornecedor']
        + resumo['motorista_enviado']
        + resumo['em_transito']
    )

    out['hero_kpi_id'] = _hero_kpi_id_expedicao(
        ocorrencia=resumo['ocorrencia'],
        em_andamento=em_andamento,
    )
    out['kpis'] = [
        _kpi('exp_total', 'Total de expedições', resumo['total'], link='/expedicao'),
        _kpi('exp_em_andamento', 'Em andamento', em_andamento, link='/expedicao'),
        _kpi(
            'exp_aguardando_separacao',
            'Aguardando separação',
            resumo['aguardando_separacao'],
            link='/expedicao?status=AGUARDANDO_SEPARACAO',
        ),
        _kpi(
            'exp_aguardando_retirada',
            'Aguardando retirada',
            resumo['aguardando_retirada_fornecedor'],
            link='/expedicao?status=AGUARDANDO_RETIRADA_FORNECEDOR',
        ),
        _kpi(
            'exp_motorista_enviado',
            'Motorista enviado',
            resumo['motorista_enviado'],
            link='/expedicao?status=MOTORISTA_ENVIADO',
        ),
        _kpi('exp_em_transito', 'Em trânsito', resumo['em_transito'], link='/expedicao?status=EM_TRANSITO'),
        _kpi(
            'exp_entregue',
            'Entregues ao cliente',
            resumo['entregue_cliente'],
            link='/expedicao?status=ENTREGUE_CLIENTE',
        ),
        _kpi('exp_ocorrencia', 'Ocorrências', resumo['ocorrencia'], link='/expedicao?status=OCORRENCIA'),
        _kpi('exp_cancelado', 'Canceladas', resumo['cancelado'], link='/expedicao?status=CANCELADO'),
    ]

    status_chart = [
        {'label': _STATUS_EXPEDICAO_LABEL.get(status, status), 'valor': total}
        for status, total in sorted(resumo['por_status'].items(), key=lambda x: -x[1])
        if total > 0
    ][:10]
    out['graficos'].append(_chart('expedicoes_por_status', 'Expedições por status', 'bar', status_chart))

    tipo_rows = (
        _filtro_empresa(Expedicao.objects.all(), f, 'empresa').values('tipo_operacao')
        .annotate(total=Count('id'))
        .order_by('-total')[:8]
    )
    out['graficos'].append(
        _chart(
            'expedicoes_por_tipo',
            'Expedições por tipo de operação',
            'donut',
            [
                {
                    'label': _TIPO_OPERACAO_LABEL.get(r['tipo_operacao'], r['tipo_operacao'] or '—'),
                    'valor': r['total'],
                }
                for r in tipo_rows
            ],
        ),
    )

    exp_periodo = _filtro_empresa(Expedicao.objects.all(), f, 'empresa').filter(
        criado_em__date__gte=f.data_inicio,
        criado_em__date__lte=f.data_fim,
    )
    evolucao = (
        exp_periodo.annotate(mes=TruncMonth('criado_em'))
        .values('mes')
        .annotate(total=Count('id'))
        .order_by('mes')
    )
    out['graficos'].append(
        _chart(
            'expedicoes_periodo',
            'Expedições no período',
            'line',
            [{'label': (r['mes'].strftime('%m/%Y') if r['mes'] else '—'), 'valor': r['total']} for r in evolucao],
        ),
    )

    top_clientes = (
        _filtro_empresa(Expedicao.objects.filter(cliente_id__isnull=False), f, 'empresa')
        .values('cliente__razao_social')
        .annotate(total=Count('id'))
        .order_by('-total')[:RANKING_LIMIT]
    )
    out['rankings'].append(
        _ranking(
            'top_clientes_expedicao',
            'Clientes com mais expedições',
            [
                {
                    'label': r['cliente__razao_social'] or '—',
                    'valor': str(r['total']),
                    'link': '/expedicao',
                }
                for r in top_clientes
            ],
        ),
    )

    atrasadas = _filtro_empresa(Expedicao.objects.all(), f, 'empresa').filter(
        data_prevista_entrega__lt=timezone.localdate(),
    ).exclude(
        status__in=(
            StatusExpedicao.ENTREGUE_CLIENTE,
            StatusExpedicao.CANCELADO,
        ),
    ).count()
    if atrasadas:
        out['rankings'].append(
            _ranking(
                'expedicoes_atrasadas',
                'Entregas previstas atrasadas',
                [{'label': 'Total atrasadas', 'valor': str(atrasadas), 'link': '/expedicao'}],
            ),
        )

    for exp in _filtro_empresa(Expedicao.objects.select_related('cliente', 'fornecedor'), f, 'empresa').order_by('-criado_em')[:ULTIMOS_LIMIT]:
        out['ultimos'].append(
            {
                'tipo': 'expedicao',
                'titulo': exp.codigo,
                'subtitulo': (
                    exp.cliente.razao_social
                    if exp.cliente_id
                    else (exp.fornecedor.razao_social if exp.fornecedor_id else '')
                ),
                'valor': '',
                'status': _STATUS_EXPEDICAO_LABEL.get(exp.status, exp.status),
                'data': exp.criado_em.date().isoformat() if exp.criado_em else '',
                'link': f'/expedicao?expedicao={exp.pk}',
            },
        )

    if resumo['ocorrencia']:
        out['alertas'].append(
            _alerta(
                'expedicao',
                'critico',
                'Ocorrências em expedição',
                f"{resumo['ocorrencia']} expedição(ões) com ocorrência.",
                '/expedicao?status=OCORRENCIA',
            ),
        )
    if resumo['aguardando_separacao']:
        out['alertas'].append(
            _alerta(
                'expedicao',
                'aviso',
                'Aguardando separação',
                f"{resumo['aguardando_separacao']} expedição(ões) aguardando separação.",
                '/expedicao?status=AGUARDANDO_SEPARACAO',
            ),
        )
    if atrasadas:
        out['alertas'].append(
            _alerta(
                'expedicao',
                'aviso',
                'Entregas atrasadas',
                f'{atrasadas} expedição(ões) com data prevista vencida.',
                '/expedicao',
            ),
        )

    return out


# ---------------------------------------------------------------------------
# Financeiro (resumo operacional — ERP 4.0.14.5)
# ---------------------------------------------------------------------------

_ALERTA_FIN_LINKS = {
    'titulos_vencidos': '/financeiro',
    'vencendo_hoje': '/financeiro',
    'origem_fiscal_cancelada': '/financeiro/contas-receber?origem_fiscal_cancelada=1',
    'sem_categoria': '/financeiro/contas-receber?sem_categoria=1',
    'sem_conta_prevista': '/financeiro/contas-receber?sem_conta_prevista=1',
    'creditos_disponiveis': '/financeiro/creditos',
}

_ALERTA_FIN_TITULOS = {
    'titulos_vencidos': 'Títulos vencidos',
    'vencendo_hoje': 'Vencendo hoje',
    'origem_fiscal_cancelada': 'Origem fiscal cancelada',
    'sem_categoria': 'Sem categoria',
    'sem_conta_prevista': 'Sem conta prevista',
    'creditos_disponiveis': 'Créditos disponíveis',
}


def _fluxo_previsto_periodo(f: DashboardFilters) -> dict[str, Decimal]:
    """Entradas/saídas previstas: títulos em aberto vencendo no período."""
    from apps.financeiro.models import TituloFinanceiro
    from apps.financeiro.status import CENTAVO

    fechados = (
        TituloFinanceiro.Status.RECEBIDO,
        TituloFinanceiro.Status.PAGO,
        TituloFinanceiro.Status.CANCELADO,
    )
    base = _filtro_empresa(
        TituloFinanceiro.objects.filter(
            cancelado=False,
            valor_aberto__gt=CENTAVO,
            data_vencimento__gte=f.data_inicio,
            data_vencimento__lte=f.data_fim,
        )
        .exclude(status__in=fechados),
        f,
        'empresa',
    )
    entradas = _dec(
        base.filter(tipo=TituloFinanceiro.Tipo.RECEBER).aggregate(t=Sum('valor_aberto'))['t']
    )
    saidas = _dec(
        base.filter(tipo=TituloFinanceiro.Tipo.PAGAR).aggregate(t=Sum('valor_aberto'))['t']
    )
    return {'entradas': entradas, 'saidas': saidas, 'saldo': entradas - saidas}


def _dre_resumido_periodo(f: DashboardFilters) -> dict[str, str] | None:
    """DRE resumido do período via motor da Gestão de Resultado (leitura)."""
    from apps.financeiro.dre import relatorio_dre_gerencial

    dre = relatorio_dre_gerencial(
        {
            'data_inicio': f.data_inicio.isoformat(),
            'data_fim': f.data_fim.isoformat(),
            # DRE aceita empresa única; consolidado restrito com várias
            # empresas cai no total (limitação registrada na doc).
            'empresa_id': str(f.empresa_id) if f.empresa_id else '',
        },
    )
    linhas = {linha.get('codigo'): linha for linha in dre.get('linhas', [])}
    receita_liquida = linhas.get('RECEITA_LIQUIDA', {}).get('valor')
    resultado = linhas.get('RESULTADO_LIQUIDO', {}).get('valor')
    if receita_liquida is None and resultado is None:
        return None
    return {
        'receita_liquida': str(receita_liquida or '0.00'),
        'resultado_liquido': str(resultado or '0.00'),
    }


def montar_bi_financeiro(f: DashboardFilters) -> dict:
    from apps.financeiro.resumo import montar_resumo_financeiro

    resumo = montar_resumo_financeiro(
        periodo='personalizado',
        data_inicio=f.data_inicio.isoformat(),
        data_fim=f.data_fim.isoformat(),
        empresas_ids=ids_empresa_filtro(f),
    )
    rec = resumo['receber']
    pag = resumo['pagar']
    saldo = resumo['saldo_previsto']['em_aberto']
    periodo_curto = f.label if f.periodo != 'mes_atual' else 'no período'

    fluxo = _fluxo_previsto_periodo(f)
    dre = _dre_resumido_periodo(f)

    out = _base_bi('financeiro', f)
    out['em_preparacao'] = False
    # Já é o 1º KPI, mas o card da home só destaca o que o payload nomeia.
    out['hero_kpi_id'] = 'saldo_previsto'
    out['kpis'] = [
        _kpi('saldo_previsto', 'Saldo previsto em aberto', saldo, 'moeda', '/financeiro'),
        _kpi(
            'cr_aberto',
            'A receber em aberto',
            rec['em_aberto']['valor'],
            'moeda',
            '/financeiro/contas-receber?saldo_aberto=1',
        ),
        _kpi(
            'cp_aberto',
            'A pagar em aberto',
            pag['em_aberto']['valor'],
            'moeda',
            '/financeiro/contas-pagar?saldo_aberto=1',
        ),
        _kpi(
            'cr_vencido',
            'A receber vencido',
            rec['vencido']['valor'],
            'moeda',
            '/financeiro/contas-receber?vencimento=vencidos',
            subtitulo=f"{rec['vencido']['quantidade']} título(s)",
        ),
        _kpi(
            'cp_vencido',
            'A pagar vencido',
            pag['vencido']['valor'],
            'moeda',
            '/financeiro/contas-pagar?vencimento=vencidos',
            subtitulo=f"{pag['vencido']['quantidade']} título(s)",
        ),
        _kpi(
            'recebido_periodo',
            f'Recebido {periodo_curto}',
            rec['recebido_periodo']['valor'],
            'moeda',
            '/financeiro/contas-receber?status=recebido',
        ),
        _kpi(
            'pago_periodo',
            f'Pago {periodo_curto}',
            pag['pago_periodo']['valor'],
            'moeda',
            '/financeiro/contas-pagar?status=pago',
        ),
        _kpi(
            'fluxo_entradas_previstas',
            'Entradas previstas no período',
            str(fluxo['entradas'].quantize(Decimal('0.01'))),
            'moeda',
            '/financeiro/relatorios/fluxo-previsto',
            subtitulo='Títulos a receber vencendo no período',
        ),
        _kpi(
            'fluxo_saidas_previstas',
            'Saídas previstas no período',
            str(fluxo['saidas'].quantize(Decimal('0.01'))),
            'moeda',
            '/financeiro/relatorios/fluxo-previsto',
            subtitulo='Títulos a pagar vencendo no período',
        ),
        _kpi(
            'fluxo_saldo_previsto_periodo',
            'Saldo do fluxo previsto no período',
            str(fluxo['saldo'].quantize(Decimal('0.01'))),
            'moeda',
            '/financeiro/relatorios/fluxo-previsto',
            subtitulo='Entradas previstas − saídas previstas',
        ),
    ]
    if dre is not None:
        out['kpis'].extend(
            [
                _kpi(
                    'dre_receita_liquida',
                    'DRE — Receita líquida no período',
                    dre['receita_liquida'],
                    'moeda',
                    '/gestao-resultado',
                    subtitulo='Gestão de Resultado (competência)',
                ),
                _kpi(
                    'dre_resultado_liquido',
                    'DRE — Resultado líquido no período',
                    dre['resultado_liquido'],
                    'moeda',
                    '/gestao-resultado',
                    subtitulo='Gestão de Resultado (competência)',
                ),
            ],
        )
    out['graficos'].append(
        _chart(
            'fluxo_previsto_periodo',
            'Fluxo previsto no período (R$)',
            'bar',
            [
                {'label': 'Entradas previstas', 'valor': float(fluxo['entradas']), 'link': '/financeiro/contas-receber?saldo_aberto=1'},
                {'label': 'Saídas previstas', 'valor': float(fluxo['saidas']), 'link': '/financeiro/contas-pagar?saldo_aberto=1'},
                {'label': 'Recebido no período', 'valor': float(_dec(rec['recebido_periodo']['valor'])), 'link': '/financeiro/contas-receber?status=recebido'},
                {'label': 'Pago no período', 'valor': float(_dec(pag['pago_periodo']['valor'])), 'link': '/financeiro/contas-pagar?status=pago'},
            ],
            link='/financeiro/relatorios/fluxo-previsto',
        ),
    )
    out['links'] = [
        {
            'id': 'visao_financeiro',
            'titulo': 'Visão geral financeira',
            'descricao': 'Vencimentos, saldo previsto, alertas e resumo por conta/categoria.',
            'link': '/financeiro',
        },
        {
            'id': 'contas_receber',
            'titulo': 'Contas a Receber',
            'descricao': 'Títulos em aberto, vencidos e recebimentos.',
            'link': '/financeiro/contas-receber',
        },
        {
            'id': 'contas_pagar',
            'titulo': 'Contas a Pagar',
            'descricao': 'Títulos em aberto, vencidos e pagamentos.',
            'link': '/financeiro/contas-pagar',
        },
        {
            'id': 'gestao_resultado',
            'titulo': 'Gestão de Resultado (DRE)',
            'descricao': 'DRE gerencial, margem e resultado por período.',
            'link': '/gestao-resultado',
        },
        {
            'id': 'creditos',
            'titulo': 'Créditos',
            'descricao': 'Créditos de clientes e fornecedores disponíveis para aplicar.',
            'link': '/financeiro/creditos',
        },
    ]

    for alerta in resumo.get('alertas', []):
        codigo = alerta.get('codigo', '')
        sev = 'critico' if codigo in ('titulos_vencidos', 'origem_fiscal_cancelada') else 'aviso'
        titulo = _ALERTA_FIN_TITULOS.get(codigo, 'Financeiro')
        out['alertas'].append(
            _alerta(
                'financeiro',
                sev,
                titulo,
                alerta.get('mensagem', ''),
                _ALERTA_FIN_LINKS.get(codigo, '/financeiro'),
            ),
        )

    return out


# ---------------------------------------------------------------------------
# Home personalizada
# ---------------------------------------------------------------------------

MODULO_BUILDERS = {
    'comercial': montar_bi_comercial,
    'fiscal': montar_bi_fiscal,
    'estoque': montar_bi_estoque,
    'expedicao': montar_bi_expedicao,
    'compras': montar_bi_compras,
    'qualidade': montar_bi_qualidade,
    'financeiro': montar_bi_financeiro,
}


# KPIs de período que fazem sentido comparar com a janela anterior de mesma
# duração. KPIs de foto (aberto, saldo, cadastro) ficam fora de propósito:
# comparar foto com foto daria variação falsa.
KPI_COMPARAVEIS = frozenset(
    {
        'valor_faturado',
        'ticket_medio',
        'pedidos_periodo',
        'pedidos_faturados',
        'propostas_periodo',
        'propostas_ganhas',
        'propostas_perdidas',
        'taxa_conversao',
        'nfe_emitidas_periodo',
        'nfe_autorizadas_periodo',
        'nfe_valor_autorizado_periodo',
        'nfe_rejeitadas_periodo',
        'impostos_periodo',
        'movimentacoes_periodo',
        'recebido_periodo',
        'pago_periodo',
        'fluxo_entradas_previstas',
        'fluxo_saidas_previstas',
        'fluxo_saldo_previsto_periodo',
        'dre_receita_liquida',
        'dre_resultado_liquido',
    },
)


def com_comparacao_periodo_anterior(modulo: str, f: DashboardFilters) -> dict:
    """Painel do módulo + variação % dos KPIs de período vs janela anterior."""
    builder = MODULO_BUILDERS[modulo]
    atual = builder(f)
    anterior_f = periodo_anterior(f)
    anterior = builder(anterior_f)
    valores_anteriores = {k['id']: k['valor'] for k in anterior.get('kpis', [])}
    for kpi in atual.get('kpis', []):
        if kpi['id'] not in KPI_COMPARAVEIS or kpi['id'] not in valores_anteriores:
            continue
        valor_atual = _dec(kpi['valor'])
        valor_anterior = _dec(valores_anteriores[kpi['id']])
        kpi['valor_anterior'] = str(valor_anterior)
        if valor_anterior == 0:
            # Sem base: variação % seria infinita; o front mostra "sem base".
            kpi['variacao_pct'] = None
        else:
            variacao = (valor_atual - valor_anterior) * Decimal('100') / abs(valor_anterior)
            kpi['variacao_pct'] = str(variacao.quantize(Decimal('0.1')))
    atual['periodo_anterior'] = periodo_dict(anterior_f)
    return atual



MODULO_TITULOS = {
    'comercial': 'Comercial',
    'fiscal': 'Fiscal',
    'estoque': 'Estoque',
    'expedicao': 'Expedição',
    'compras': 'Compras',
    'qualidade': 'Qualidade',
    'financeiro': 'Financeiro',
}


def _resumir_modulo_home(bi: dict) -> dict:
    """
    Card da home: o hero abre a lista e os 3 primeiros restantes completam.

    Fatiar `kpis[:4]` a seco cortava o próprio número de destaque quando ele
    caía depois do 4º KPI — acontece em compras (5º), estoque (`estoque_baixo`
    é o 7º) e sempre que o herói dinâmico de fiscal/expedição elege um KPI de
    fim de lista. O card ficava sem hero nenhum no Dashboard.
    """
    todas = bi.get('kpis', [])
    hero_id = bi.get('hero_kpi_id')
    hero = next((k for k in todas if k['id'] == hero_id), None) if hero_id else None
    kpis = ([hero] if hero else []) + [k for k in todas if hero is None or k['id'] != hero_id][:3]
    alerta = bi.get('alertas', [None])[0] if bi.get('alertas') else None
    modulo = bi['modulo']
    # Fase 3: um painel fiscal só — card Fiscal abre o Painel Fiscal.
    link_bi = (
        '/financeiro' if modulo == 'financeiro'
        else '/fiscal/painel' if modulo == 'fiscal'
        else f'/dashboard/{modulo}'
    )
    return {
        'modulo': modulo,
        'titulo': MODULO_TITULOS.get(modulo, modulo),
        'kpis': kpis,
        'alerta_principal': alerta,
        'link_bi': link_bi,
        'hero_kpi_id': hero_id,
    }


def montar_dashboard_home(user, f: DashboardFilters) -> dict:
    permitidos = modulos_permitidos(user)
    modulos = []
    alertas: list[dict] = []

    for modulo in permitidos:
        builder = MODULO_BUILDERS[modulo]
        bi = builder(f)
        modulos.append(_resumir_modulo_home(bi))
        alertas.extend(bi.get('alertas', []))

    return {
        'periodo': periodo_dict(f),
        'permissoes': permissoes_dashboard(user),
        'modulos': modulos,
        'alertas': alertas[:10],
        'nenhum_modulo': len(modulos) == 0,
        'gerado_em': timezone.now().isoformat(),
    }
