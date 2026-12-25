"""Serviço do Painel Gerencial e Relatórios Consolidados (JSON, PDF e XLSX) — Etapa 7.

Multiempresa: todas as agregações passam pelo escopo de empresa resolvido
em ``parse_filtros_gerenciais`` (contexto explícito header/?empresa=,
consolidado ``todas`` e, para usuário restrito, só as empresas permitidas
pelo RBAC). Sem request (chamada interna/legada), vale o filtro
``?empresa=`` dos params como antes.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from typing import Any

from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from apps.core.pdf.base import build_nexus_pdf_bytes, default_page_content_width
from apps.core.pdf.formatters import p_cell
from apps.representacao.models import (
    ContaReceberComissao,
    ContratoRepresentacao,
    ContratoRepresentacaoVersao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    EventoFinanceiroOperacaoRepresentacao,
    EventoFiscalDocumentoTerceiro,
    FechamentoComissao,
    LancamentoComissao,
    NfseComissao,
    PedidoRepresentacao,
)

ZERO = Decimal('0.00')
CENTAVO = Decimal('0.01')


class RelatorioRepresentacaoError(ValueError):
    """Erro de validação de tipo ou filtros de relatório gerencial."""


def _q2(val: Decimal | str | int | float | None) -> Decimal:
    if val is None:
        return ZERO
    return Decimal(str(val)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _s2(val: Decimal | str | int | float | None) -> str:
    return str(_q2(val))


def _parse_int(val: Any) -> int | None:
    if val in (None, '', 'null', 'undefined'):
        return None
    try:
        return int(val)
    except (TypeError, ValueError) as exc:
        raise RelatorioRepresentacaoError(f'Filtro numérico inválido: {val!r}') from exc


def _parse_date(val: Any, campo: str) -> date | None:
    if val in (None, '', 'null', 'undefined'):
        return None
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError as exc:
        raise RelatorioRepresentacaoError(f'Data inválida para {campo}: {val!r} (use AAAA-MM-DD).') from exc


_VALORES_CONSOLIDADO = {'todas', 'todos', 'consolidado', 'all', '*'}


def _resolver_escopo_empresa(params: dict[str, Any], request=None) -> tuple[int | None, list[int] | None]:
    """(empresa_id único, empresa_ids do escopo); ids None = todas (consolidado admin/legado).

    Mesma regra do ``EmpresaEscopoMixin``: contexto explícito válido filtra
    a empresa pedida; consolidado/sem contexto de usuário restrito filtra
    para as permitidas; admin/legado sem contexto segue sem filtro.
    Empresa pedida sem acesso: escopo vazio (o 403 vem da RbacPermission
    da view; aqui é a segunda barreira, nunca vaza outra empresa).
    """
    from apps.core.empresa_escopo import _valor_contexto_bruto
    from apps.core.rbac import empresas_permitidas_ids, usuario_restrito

    user = getattr(request, 'user', None) if request is not None else None
    bruto = _valor_contexto_bruto(request) if request is not None else ''
    if not bruto:
        bruto = str(params.get('empresa') or params.get('empresa_id') or '').strip()
    if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
        if bruto.isdigit():
            alvo = int(bruto)
            permitidas = empresas_permitidas_ids(user) if request is not None else None
            if permitidas is not None and alvo not in permitidas:
                return alvo, []
            return alvo, [alvo]
        raise RelatorioRepresentacaoError(f'Filtro de empresa inválido: {bruto!r}')
    if request is not None and usuario_restrito(user):
        return None, empresas_permitidas_ids(user) or []
    return None, None


def _aplicar_escopo_empresa(qs, f: dict[str, Any], campo: str = 'empresa'):
    """Filtra ``qs`` pelo escopo de empresa dos filtros (campo pode ser caminho)."""
    ids = f.get('empresa_ids')
    if ids is None:
        return qs
    return qs.filter(**{f'{campo}_id__in': ids})


def parse_filtros_gerenciais(params: dict[str, Any], request=None) -> dict[str, Any]:
    data_inicio = _parse_date(params.get('data_inicio'), 'data_inicio')
    data_fim = _parse_date(params.get('data_fim'), 'data_fim')
    if data_inicio and data_fim and data_fim < data_inicio:
        raise RelatorioRepresentacaoError('`data_fim` não pode ser anterior a `data_inicio`.')

    dias_venc = _parse_int(params.get('dias_vencimento_contrato'))
    if dias_venc is not None and dias_venc < 0:
        raise RelatorioRepresentacaoError('`dias_vencimento_contrato` não pode ser negativo.')

    situacao = (params.get('situacao') or params.get('status') or '').strip()
    empresa_id, empresa_ids = _resolver_escopo_empresa(params, request)
    return {
        'empresa_id': empresa_id,
        'empresa_ids': empresa_ids,
        'representada_id': _parse_int(params.get('representada')),
        'contrato_id': _parse_int(params.get('contrato')),
        'cliente_id': _parse_int(params.get('cliente')),
        'situacao': situacao,
        'data_inicio': data_inicio,
        'data_fim': data_fim,
        'dias_vencimento_contrato': dias_venc if dias_venc is not None else 30,
    }


def _filtros_serializaveis(f: dict[str, Any]) -> dict[str, Any]:
    return {
        'empresa': f['empresa_id'],
        'representada': f['representada_id'],
        'contrato': f['contrato_id'],
        'cliente': f['cliente_id'],
        'situacao': f['situacao'] or None,
        'data_inicio': f['data_inicio'].isoformat() if f['data_inicio'] else None,
        'data_fim': f['data_fim'].isoformat() if f['data_fim'] else None,
        'dias_vencimento_contrato': f['dias_vencimento_contrato'],
    }


def _filtrar_pedidos(f: dict[str, Any]):
    qs = PedidoRepresentacao.objects.select_related(
        'empresa', 'representada', 'cliente', 'contrato_versao', 'contrato_versao__contrato'
    )
    qs = _aplicar_escopo_empresa(qs, f)
    if f['representada_id']:
        qs = qs.filter(representada_id=f['representada_id'])
    if f['contrato_id']:
        qs = qs.filter(contrato_versao__contrato_id=f['contrato_id'])
    if f['cliente_id']:
        qs = qs.filter(cliente_id=f['cliente_id'])
    if f['data_inicio']:
        qs = qs.filter(data_emissao__gte=f['data_inicio'])
    if f['data_fim']:
        qs = qs.filter(data_emissao__lte=f['data_fim'])
    if f['situacao']:
        qs = qs.filter(status=f['situacao'])
    return qs


def _filtrar_documentos(f: dict[str, Any]):
    qs = DocumentoFiscalTerceiro.objects.select_related('empresa', 'representada', 'cliente')
    qs = _aplicar_escopo_empresa(qs, f)
    if f['representada_id']:
        qs = qs.filter(representada_id=f['representada_id'])
    if f['contrato_id']:
        qs = qs.filter(
            vinculos_faturamento__pedido__contrato_versao__contrato_id=f['contrato_id'],
            vinculos_faturamento__ativo=True,
        ).distinct()
    if f['cliente_id']:
        qs = qs.filter(cliente_id=f['cliente_id'])
    if f['data_inicio']:
        qs = qs.filter(data_emissao__date__gte=f['data_inicio'])
    if f['data_fim']:
        qs = qs.filter(data_emissao__date__lte=f['data_fim'])
    if f['situacao']:
        qs = qs.filter(
            Q(status_fiscal=f['situacao'])
            | Q(status_validacao_operacional=f['situacao'])
            | Q(status_vinculacao=f['situacao'])
        )
    return qs


def _filtrar_lancamentos(f: dict[str, Any]):
    qs = LancamentoComissao.objects.select_related(
        'empresa',
        'representada',
        'contrato_versao',
        'contrato_versao__contrato',
        'pedido',
        'pedido__cliente',
        'documento',
        'documento__cliente',
    )
    qs = _aplicar_escopo_empresa(qs, f)
    if f['representada_id']:
        qs = qs.filter(representada_id=f['representada_id'])
    if f['contrato_id']:
        qs = qs.filter(contrato_versao__contrato_id=f['contrato_id'])
    if f['cliente_id']:
        qs = qs.filter(
            Q(pedido__cliente_id=f['cliente_id']) | Q(documento__cliente_id=f['cliente_id'])
        )
    if f['data_inicio']:
        qs = qs.filter(competencia_referencia__gte=f['data_inicio'])
    if f['data_fim']:
        qs = qs.filter(competencia_referencia__lte=f['data_fim'])
    if f['situacao']:
        qs = qs.filter(status=f['situacao'])
    return qs


def _filtrar_contas_receber(f: dict[str, Any]):
    qs = ContaReceberComissao.objects.select_related(
        'empresa',
        'representada',
        'fechamento',
        'fechamento__contrato_versao',
        'fechamento__contrato_versao__contrato',
        'nfse',
        'titulo_financeiro_erp',
    )
    qs = _aplicar_escopo_empresa(qs, f)
    if f['representada_id']:
        qs = qs.filter(representada_id=f['representada_id'])
    if f['contrato_id']:
        qs = qs.filter(fechamento__contrato_versao__contrato_id=f['contrato_id'])
    if f['data_inicio']:
        qs = qs.filter(data_vencimento__gte=f['data_inicio'])
    if f['data_fim']:
        qs = qs.filter(data_vencimento__lte=f['data_fim'])
    if f['situacao']:
        qs = qs.filter(status=f['situacao'])
    return qs


def _filtrar_nfses(f: dict[str, Any]):
    qs = NfseComissao.objects.select_related(
        'empresa',
        'representada',
        'fechamento',
        'fechamento__contrato_versao',
        'fechamento__contrato_versao__contrato',
    )
    qs = _aplicar_escopo_empresa(qs, f)
    if f['representada_id']:
        qs = qs.filter(representada_id=f['representada_id'])
    if f['contrato_id']:
        qs = qs.filter(fechamento__contrato_versao__contrato_id=f['contrato_id'])
    if f['data_inicio']:
        qs = qs.filter(competencia__gte=f['data_inicio'])
    if f['data_fim']:
        qs = qs.filter(competencia__lte=f['data_fim'])
    if f['situacao']:
        qs = qs.filter(status=f['situacao'])
    return qs


def montar_dashboard_representacao(params: dict[str, Any], request=None) -> dict[str, Any]:
    """Consolida indicadores gerenciais de todo o ciclo de Representação Comercial."""
    f = parse_filtros_gerenciais(params, request=request)
    hoje = timezone.localdate()
    limite_venc_ctr = hoje + timedelta(days=f['dias_vencimento_contrato'])

    # 1. Pedidos
    ped_qs = _filtrar_pedidos(f)
    ped_ativos = ped_qs.exclude(status=PedidoRepresentacao.Status.CANCELADO)
    ped_agg = ped_ativos.aggregate(
        qtd=Count('id'),
        valor_estimado=Coalesce(Sum('valor_total_estimado'), ZERO),
    )
    ped_pendentes = ped_ativos.filter(
        status__in=(
            PedidoRepresentacao.Status.ENVIADO_REPRESENTADA,
            PedidoRepresentacao.Status.CONFIRMADO,
            PedidoRepresentacao.Status.PARCIALMENTE_FATURADO,
        )
    ).count()

    # 2. Documentos de Terceiros (NF-es emitidas pela representada)
    doc_qs = _filtrar_documentos(f)
    doc_aut = doc_qs.exclude(status_fiscal=DocumentoFiscalTerceiro.StatusFiscal.CANCELADA)
    doc_agg = doc_aut.aggregate(
        qtd=Count('id'),
        v_prod=Coalesce(Sum('v_prod'), ZERO),
        v_nf=Coalesce(Sum('v_nf'), ZERO),
    )
    docs_excecao = doc_qs.filter(
        status_validacao_operacional=DocumentoFiscalTerceiro.StatusValidacaoOperacional.PENDENTE_AUTORIZACAO_EXCECAO
    ).count()
    docs_sem_vinculo = doc_aut.filter(
        status_vinculacao=DocumentoFiscalTerceiro.StatusVinculacao.PENDENTE
    ).count()

    # 3. Três domínios de eventos (estritamente separados!)
    ev_fisc_qs = EventoFiscalDocumentoTerceiro.objects.all()
    ev_com_qs = EventoComercialRepresentacao.objects.all()
    ev_fin_qs = EventoFinanceiroOperacaoRepresentacao.objects.filter(estornado=False)
    ev_fisc_qs = _aplicar_escopo_empresa(ev_fisc_qs, f, 'documento__empresa')
    ev_com_qs = _aplicar_escopo_empresa(ev_com_qs, f)
    ev_fin_qs = _aplicar_escopo_empresa(ev_fin_qs, f, 'empresa')
    if f['representada_id']:
        ev_fisc_qs = ev_fisc_qs.filter(documento__representada_id=f['representada_id'])
        ev_com_qs = ev_com_qs.filter(representada_id=f['representada_id'])
        ev_fin_qs = ev_fin_qs.filter(documento__representada_id=f['representada_id'])
    if f['data_inicio']:
        ev_fisc_qs = ev_fisc_qs.filter(data_evento__date__gte=f['data_inicio'])
        ev_com_qs = ev_com_qs.filter(criado_em__date__gte=f['data_inicio'])
        ev_fin_qs = ev_fin_qs.filter(data_evento_financeiro__gte=f['data_inicio'])
    if f['data_fim']:
        ev_fisc_qs = ev_fisc_qs.filter(data_evento__date__lte=f['data_fim'])
        ev_com_qs = ev_com_qs.filter(criado_em__date__lte=f['data_fim'])
        ev_fin_qs = ev_fin_qs.filter(data_evento_financeiro__lte=f['data_fim'])

    ev_fisc_total = ev_fisc_qs.count()
    ev_fisc_cancel = ev_fisc_qs.filter(
        tipo_evento_fiscal=EventoFiscalDocumentoTerceiro.TipoEventoFiscal.CANCELAMENTO_SEFAZ_110111
    ).count()
    ev_fisc_devol = ev_fisc_qs.filter(
        tipo_evento_fiscal=EventoFiscalDocumentoTerceiro.TipoEventoFiscal.NFE_DEVOLUCAO_VINCULADA
    ).count()

    ev_com_total = ev_com_qs.count()
    ev_com_pend = ev_com_qs.filter(
        status=EventoComercialRepresentacao.Status.PENDENTE_APROVACAO
    ).count()
    ev_com_impacto = ev_com_qs.filter(
        status=EventoComercialRepresentacao.Status.APROVADO
    ).aggregate(total=Coalesce(Sum('valor_comissao_impacto'), ZERO))['total']

    ev_fin_total = ev_fin_qs.count()
    ev_fin_inadimp = ev_fin_qs.filter(
        tipo_evento_financeiro=EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.INADIMPLENCIA_REGISTRADA
    ).count()
    ev_fin_liq_val = ev_fin_qs.filter(
        tipo_evento_financeiro__in=(
            EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_TOTAL,
            EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_PARCIAL,
        )
    ).aggregate(total=Coalesce(Sum('valor_liquidado'), ZERO))['total']

    # 4. Comissões e Fechamentos
    lanc_qs = _filtrar_lancamentos(f).exclude(status=LancamentoComissao.Status.CANCELADO)
    com_apurado = lanc_qs.filter(status=LancamentoComissao.Status.APURADO).aggregate(
        total=Coalesce(Sum('valor_comissao'), ZERO)
    )['total']
    com_revisao = lanc_qs.filter(status=LancamentoComissao.Status.AGUARDANDO_REVISAO).aggregate(
        total=Coalesce(Sum('valor_comissao'), ZERO)
    )['total']
    com_fechado = lanc_qs.filter(status=LancamentoComissao.Status.FECHADO).aggregate(
        total=Coalesce(Sum('valor_comissao'), ZERO)
    )['total']
    com_total_liquido = lanc_qs.aggregate(total=Coalesce(Sum('valor_comissao'), ZERO))['total']

    # Comissões do mês corrente (KPI do painel): competência do mês atual,
    # respeitando escopo de empresa/representada, independente do período
    # filtrado na tela — é o número que o gestor olha todo dia.
    inicio_mes = hoje.replace(day=1)
    fim_mes = (inicio_mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    lanc_mes_qs = _filtrar_lancamentos(
        {**f, 'data_inicio': inicio_mes, 'data_fim': fim_mes, 'situacao': ''}
    ).exclude(status=LancamentoComissao.Status.CANCELADO)
    com_mes_agg = lanc_mes_qs.aggregate(
        qtd=Count('id'), total=Coalesce(Sum('valor_comissao'), ZERO)
    )
    com_mes_fechado = lanc_mes_qs.filter(status=LancamentoComissao.Status.FECHADO).aggregate(
        total=Coalesce(Sum('valor_comissao'), ZERO)
    )['total']
    com_mes_apurado = lanc_mes_qs.filter(status=LancamentoComissao.Status.APURADO).aggregate(
        total=Coalesce(Sum('valor_comissao'), ZERO)
    )['total']

    fech_qs = FechamentoComissao.objects.all()
    fech_qs = _aplicar_escopo_empresa(fech_qs, f)
    if f['representada_id']:
        fech_qs = fech_qs.filter(representada_id=f['representada_id'])
    if f['contrato_id']:
        fech_qs = fech_qs.filter(contrato_versao__contrato_id=f['contrato_id'])
    if f['data_inicio']:
        fech_qs = fech_qs.filter(competencia_fim__gte=f['data_inicio'])
    if f['data_fim']:
        fech_qs = fech_qs.filter(competencia_inicio__lte=f['data_fim'])
    fech_contestados = fech_qs.filter(status=FechamentoComissao.Status.CONTESTADO).count()
    fech_fechados = fech_qs.filter(status=FechamentoComissao.Status.FECHADO).count()

    # 5. NFS-e e Tributos
    nfse_qs = _filtrar_nfses(f)
    nfse_ativas = nfse_qs.exclude(
        status__in=(NfseComissao.Status.CANCELADA, NfseComissao.Status.SUBSTITUIDA)
    )
    nfse_agg = nfse_ativas.aggregate(
        qtd=Count('id'),
        valor_servicos=Coalesce(Sum('valor_servicos'), ZERO),
        valor_iss=Coalesce(Sum('valor_iss'), ZERO),
        total_retencoes=Coalesce(Sum('total_retencoes'), ZERO),
        valor_ibs=Coalesce(Sum('valor_ibs_estimado'), ZERO),
        valor_cbs=Coalesce(Sum('valor_cbs_estimado'), ZERO),
        valor_liquido=Coalesce(Sum('valor_liquido_nfse'), ZERO),
    )
    nfse_autorizadas = nfse_ativas.filter(status=NfseComissao.Status.AUTORIZADA).count()
    nfse_pendentes = nfse_ativas.filter(
        status__in=(
            NfseComissao.Status.RASCUNHO,
            NfseComissao.Status.RPS_GERADO,
            NfseComissao.Status.AGUARDANDO_EMISSAO_EXTERNA,
        )
    ).count()

    # 6. Contas a Receber de Comissões (Sub-ledger + Ponte ERP)
    cr_qs = _filtrar_contas_receber(f).exclude(status=ContaReceberComissao.Status.CANCELADA)
    cr_agg = cr_qs.aggregate(
        qtd=Count('id'),
        bruto=Coalesce(Sum('valor_bruto'), ZERO),
        retencoes=Coalesce(Sum('valor_retencoes'), ZERO),
        liquido=Coalesce(Sum('valor_liquido'), ZERO),
        recebido=Coalesce(Sum('valor_recebido'), ZERO),
        aberto=Coalesce(Sum('valor_aberto'), ZERO),
    )
    cr_vencido = cr_qs.filter(valor_aberto__gt=CENTAVO, data_vencimento__lt=hoje).aggregate(
        total=Coalesce(Sum('valor_aberto'), ZERO)
    )['total']
    cr_vencidas_qtd = cr_qs.filter(valor_aberto__gt=CENTAVO, data_vencimento__lt=hoje).count()
    cr_sync_erp = cr_qs.filter(titulo_financeiro_erp__isnull=False).count()

    # 7. Contratos e Representadas
    ctr_qs = ContratoRepresentacao.objects.all()
    versoes_vigentes = ContratoRepresentacaoVersao.objects.filter(
        status=ContratoRepresentacaoVersao.Status.VIGENTE
    )
    ctr_qs = _aplicar_escopo_empresa(ctr_qs, f)
    versoes_vigentes = _aplicar_escopo_empresa(versoes_vigentes, f, 'contrato__empresa')
    if f['representada_id']:
        ctr_qs = ctr_qs.filter(representada_id=f['representada_id'])
        versoes_vigentes = versoes_vigentes.filter(contrato__representada_id=f['representada_id'])
    if f['contrato_id']:
        ctr_qs = ctr_qs.filter(pk=f['contrato_id'])
        versoes_vigentes = versoes_vigentes.filter(contrato_id=f['contrato_id'])

    contratos_vigentes = ctr_qs.filter(status=ContratoRepresentacao.Status.ATIVO).count()
    versoes_a_vencer = versoes_vigentes.filter(
        vigencia_fim__isnull=False,
        vigencia_fim__gte=hoje,
        vigencia_fim__lte=limite_venc_ctr,
    ).count()
    # Representada é cadastro compartilhado; com escopo de empresa, conta
    # só as que têm contrato nas empresas do escopo.
    if f.get('empresa_ids') is not None:
        representadas_ativas = (
            EmpresaRepresentada.objects.filter(
                ativo=True, contratos__empresa_id__in=f['empresa_ids']
            )
            .distinct()
            .count()
        )
    else:
        representadas_ativas = EmpresaRepresentada.objects.filter(ativo=True).count()

    # 8. Quebra consolidada por Representada (eficiente, baseada em agregações por ID)
    mapa_rep: dict[int, dict[str, Any]] = {}

    def _slot(rep_id: int, razao: str) -> dict[str, Any]:
        if rep_id not in mapa_rep:
            mapa_rep[rep_id] = {
                'representada_id': rep_id,
                'representada_nome': razao,
                'faturamento_nf': ZERO,
                'comissao_liquida': ZERO,
                'recebido': ZERO,
                'em_aberto': ZERO,
                'vencido': ZERO,
            }
        return mapa_rep[rep_id]

    for row in (
        doc_aut.filter(representada__isnull=False)
        .values('representada_id', 'representada__razao_social')
        .annotate(total=Coalesce(Sum('v_nf'), ZERO))
    ):
        _slot(row['representada_id'], row['representada__razao_social'])['faturamento_nf'] += row['total']

    for row in (
        lanc_qs.values('representada_id', 'representada__razao_social')
        .annotate(total=Coalesce(Sum('valor_comissao'), ZERO))
    ):
        _slot(row['representada_id'], row['representada__razao_social'])['comissao_liquida'] += row['total']

    for row in (
        cr_qs.values('representada_id', 'representada__razao_social')
        .annotate(
            rec=Coalesce(Sum('valor_recebido'), ZERO),
            ab=Coalesce(Sum('valor_aberto'), ZERO),
        )
    ):
        sl = _slot(row['representada_id'], row['representada__razao_social'])
        sl['recebido'] += row['rec']
        sl['em_aberto'] += row['ab']

    for row in (
        cr_qs.filter(valor_aberto__gt=CENTAVO, data_vencimento__lt=hoje)
        .values('representada_id', 'representada__razao_social')
        .annotate(venc=Coalesce(Sum('valor_aberto'), ZERO))
    ):
        _slot(row['representada_id'], row['representada__razao_social'])['vencido'] += row['venc']

    por_representada = [
        {
            'representada_id': item['representada_id'],
            'representada_nome': item['representada_nome'],
            'faturamento_nf': _s2(item['faturamento_nf']),
            'comissao_liquida': _s2(item['comissao_liquida']),
            'recebido': _s2(item['recebido']),
            'em_aberto': _s2(item['em_aberto']),
            'vencido': _s2(item['vencido']),
        }
        for item in sorted(
            mapa_rep.values(),
            key=lambda x: (x['comissao_liquida'], x['faturamento_nf']),
            reverse=True,
        )
    ]

    alertas: list[dict[str, Any]] = []
    if docs_excecao > 0:
        alertas.append(
            {
                'codigo': 'XML_PENDENTE_EXCECAO',
                'severidade': 'warning',
                'quantidade': docs_excecao,
                'mensagem': f'{docs_excecao} XML(s) de terceiros aguardando autorização de exceção.',
                'rota': '/representacao/documentos-terceiros',
            }
        )
    if ev_com_pend > 0:
        alertas.append(
            {
                'codigo': 'EVENTO_COMERCIAL_PENDENTE',
                'severidade': 'warning',
                'quantidade': ev_com_pend,
                'mensagem': f'{ev_com_pend} evento(s) comercial(is) aguardando aprovação.',
                'rota': '/representacao/eventos',
            }
        )
    if fech_contestados > 0:
        alertas.append(
            {
                'codigo': 'FECHAMENTO_CONTESTADO',
                'severidade': 'danger',
                'quantidade': fech_contestados,
                'mensagem': f'{fech_contestados} fechamento(s) de comissão contestado(s).',
                'rota': '/representacao/fechamentos',
            }
        )
    if cr_vencidas_qtd > 0:
        alertas.append(
            {
                'codigo': 'COMISSAO_VENCIDA',
                'severidade': 'danger',
                'quantidade': cr_vencidas_qtd,
                'mensagem': f'{cr_vencidas_qtd} conta(s) a receber de comissão vencida(s) (R$ {_s2(cr_vencido)}).',
                'rota': '/representacao/recebimentos',
            }
        )
    if versoes_a_vencer > 0:
        alertas.append(
            {
                'codigo': 'CONTRATO_PROXIMO_VENCIMENTO',
                'severidade': 'info',
                'quantidade': versoes_a_vencer,
                'mensagem': (
                    f'{versoes_a_vencer} versão(ões) de contrato vigente(s) vencendo nos '
                    f'próximos {f["dias_vencimento_contrato"]} dia(s).'
                ),
                'rota': '/representacao/contratos',
            }
        )

    return {
        'gerado_em': timezone.now().isoformat(),
        'filtros_aplicados': _filtros_serializaveis(f),
        'kpis': {
            'pedidos': {
                'quantidade': ped_agg['qtd'],
                'pendentes_faturamento': ped_pendentes,
                'valor_estimado': _s2(ped_agg['valor_estimado']),
            },
            'faturamento_terceiros': {
                'quantidade_documentos': doc_agg['qtd'],
                'valor_produtos': _s2(doc_agg['v_prod']),
                'valor_total_nf': _s2(doc_agg['v_nf']),
                'pendentes_excecao': docs_excecao,
                'nao_vinculados': docs_sem_vinculo,
            },
            'eventos_3_dominios': {
                'fiscais': {
                    'total': ev_fisc_total,
                    'cancelamentos_sefaz': ev_fisc_cancel,
                    'devolucoes_fiscais': ev_fisc_devol,
                },
                'comerciais': {
                    'total': ev_com_total,
                    'pendentes_aprovacao': ev_com_pend,
                    'impacto_aprovado': _s2(ev_com_impacto),
                },
                'financeiros_operacao': {
                    'total': ev_fin_total,
                    'inadimplencias': ev_fin_inadimp,
                    'valor_liquidado': _s2(ev_fin_liq_val),
                },
            },
            'comissoes': {
                'total_liquido': _s2(com_total_liquido),
                'apurado_disponivel': _s2(com_apurado),
                'aguardando_revisao': _s2(com_revisao),
                'fechado': _s2(com_fechado),
                'fechamentos_fechados': fech_fechados,
                'fechamentos_contestados': fech_contestados,
            },
            'comissoes_mes': {
                'competencia_inicio': inicio_mes.isoformat(),
                'competencia_fim': fim_mes.isoformat(),
                'quantidade_lancamentos': com_mes_agg['qtd'],
                'total': _s2(com_mes_agg['total']),
                'fechado': _s2(com_mes_fechado),
                'apurado_disponivel': _s2(com_mes_apurado),
            },
            'nfse_tributos': {
                'quantidade_ativas': nfse_agg['qtd'],
                'autorizadas': nfse_autorizadas,
                'pendentes_emissao': nfse_pendentes,
                'valor_servicos': _s2(nfse_agg['valor_servicos']),
                'valor_iss': _s2(nfse_agg['valor_iss']),
                'total_retencoes': _s2(nfse_agg['total_retencoes']),
                'valor_ibs_estimado': _s2(nfse_agg['valor_ibs']),
                'valor_cbs_estimado': _s2(nfse_agg['valor_cbs']),
                'valor_liquido_nfse': _s2(nfse_agg['valor_liquido']),
            },
            'recebimentos_comissao': {
                'quantidade_ativas': cr_agg['qtd'],
                'quantidade_sincronizadas_erp': cr_sync_erp,
                'total_bruto': _s2(cr_agg['bruto']),
                'total_retencoes': _s2(cr_agg['retencoes']),
                'total_liquido': _s2(cr_agg['liquido']),
                'total_recebido': _s2(cr_agg['recebido']),
                'total_aberto': _s2(cr_agg['aberto']),
                'total_vencido': _s2(cr_vencido),
                'quantidade_vencidas': cr_vencidas_qtd,
            },
            'contratos': {
                'representadas_ativas': representadas_ativas,
                'contratos_vigentes': contratos_vigentes,
                'versoes_proximas_vencimento': versoes_a_vencer,
                'janela_dias_vencimento': f['dias_vencimento_contrato'],
            },
        },
        'por_representada': por_representada,
        'alertas_operacionais': alertas,
    }


CATALOGO_RELATORIOS: list[dict[str, Any]] = [
    {
        'tipo': 'faturamento-pedidos',
        'titulo': 'Faturamento e Pedidos de Representação',
        'descricao': 'Pedidos intermediados, valores estimados, faturamento vinculado (NF-es de terceiros) e cliente comprador.',
    },
    {
        'tipo': 'comissoes',
        'titulo': 'Comissões por Representada, Contrato e Situação',
        'descricao': 'Lançamentos de comissão com base de cálculo, alíquota, valor líquido, fechamento e agrupamentos.',
    },
    {
        'tipo': 'xmls-eventos',
        'titulo': 'XMLs Custodiados, Divergências e Eventos (3 Domínios)',
        'descricao': 'Documentos fiscais de terceiros, pendências de exceção e eventos separados (Fiscal, Comercial e Financeiro).',
    },
    {
        'tipo': 'contratos',
        'titulo': 'Contratos Vigentes e Próximos do Vencimento',
        'descricao': 'Versões contratuais, vigências, dias restantes até o término e tomador explícito da NFS-e.',
    },
    {
        'tipo': 'recebimentos',
        'titulo': 'Recebimentos de Comissões e Inadimplência',
        'descricao': 'Contas a receber do pagador contratual, bruto/retenções/líquido, recebimentos, atraso e ponte ERP.',
    },
    {
        'tipo': 'nfse-tributos',
        'titulo': 'NFS-e de Comissões e Tributos / Retenções',
        'descricao': 'NFS-es emitidas e pendentes (MANUAL_EXTERNO), tomador contratual, ISS, retenções e IBS/CBS.',
    },
]

TIPOS_RELATORIO_VALIDOS = {item['tipo'] for item in CATALOGO_RELATORIOS}


def _construir_relatorio_faturamento_pedidos(f: dict[str, Any]) -> dict[str, Any]:
    pedidos = list(_filtrar_pedidos(f).prefetch_related('vinculos_faturamento'))
    colunas = [
        {'key': 'numero', 'label': 'Pedido'},
        {'key': 'data_emissao', 'label': 'Emissão'},
        {'key': 'representada', 'label': 'Representada'},
        {'key': 'contrato', 'label': 'Contrato'},
        {'key': 'cliente_comprador', 'label': 'Cliente Comprador'},
        {'key': 'status', 'label': 'Situação'},
        {'key': 'valor_estimado', 'label': 'Valor Estimado (R$)'},
        {'key': 'valor_faturado', 'label': 'Valor Faturado (R$)'},
        {'key': 'saldo_pendente', 'label': 'Saldo Pendente (R$)'},
    ]
    linhas = []
    tot_est = ZERO
    tot_fat = ZERO
    tot_sal = ZERO
    for p in pedidos:
        fat = sum(
            (v.valor_vinculado for v in p.vinculos_faturamento.all() if v.ativo),
            ZERO,
        )
        sal = max(ZERO, _q2(p.valor_total_estimado - fat))
        tot_est += p.valor_total_estimado
        tot_fat += fat
        tot_sal += sal
        linhas.append(
            {
                'numero': p.numero,
                'data_emissao': p.data_emissao.isoformat(),
                'representada': p.representada.razao_social,
                'contrato': p.contrato_versao.contrato.numero if p.contrato_versao_id else '—',
                'cliente_comprador': p.cliente.razao_social,
                'status': p.get_status_display(),
                'valor_estimado': _s2(p.valor_total_estimado),
                'valor_faturado': _s2(fat),
                'saldo_pendente': _s2(sal),
            }
        )
    return {
        'titulo': 'Relatório de Faturamento e Pedidos de Representação',
        'subtitulo': 'Pedidos intermediados e faturamento vinculado de terceiros (sem impacto no estoque próprio).',
        'resumo': {
            'quantidade_pedidos': len(linhas),
            'total_estimado': _s2(tot_est),
            'total_faturado': _s2(tot_fat),
            'total_saldo_pendente': _s2(tot_sal),
        },
        'colunas': colunas,
        'linhas': linhas,
        'grupos': [],
    }


def _construir_relatorio_comissoes(f: dict[str, Any]) -> dict[str, Any]:
    lancs = list(_filtrar_lancamentos(f).order_by('-competencia_referencia', '-id'))
    colunas = [
        {'key': 'competencia', 'label': 'Competência'},
        {'key': 'representada', 'label': 'Representada'},
        {'key': 'contrato', 'label': 'Contrato'},
        {'key': 'tipo', 'label': 'Tipo'},
        {'key': 'documento_pedido', 'label': 'NF / Pedido'},
        {'key': 'cliente_comprador', 'label': 'Cliente Comprador'},
        {'key': 'status', 'label': 'Situação'},
        {'key': 'valor_base', 'label': 'Base (R$)'},
        {'key': 'aliquota', 'label': 'Alíq. (%)'},
        {'key': 'valor_comissao', 'label': 'Comissão (R$)'},
    ]
    linhas = []
    por_rep_status: dict[tuple[str, str], Decimal] = {}
    tot_base = ZERO
    tot_com = ZERO
    for l in lancs:
        tot_base += l.valor_base_calculo
        tot_com += l.valor_comissao
        rep_nome = l.representada.razao_social
        st_lbl = l.get_status_display()
        por_rep_status[(rep_nome, st_lbl)] = por_rep_status.get((rep_nome, st_lbl), ZERO) + l.valor_comissao
        cli_nome = ''
        if l.documento_id and l.documento.cliente_id:
            cli_nome = l.documento.cliente.razao_social
        elif l.pedido_id and l.pedido.cliente_id:
            cli_nome = l.pedido.cliente.razao_social
        ref = ' / '.join(
            part
            for part in [
                f'NF {l.documento.numero}' if l.documento_id else '',
                l.pedido.numero if l.pedido_id else '',
            ]
            if part
        ) or '—'
        linhas.append(
            {
                'competencia': l.competencia_referencia.isoformat(),
                'representada': rep_nome,
                'contrato': l.contrato_versao.contrato.numero if l.contrato_versao_id else '—',
                'tipo': l.get_tipo_lancamento_display(),
                'documento_pedido': ref,
                'cliente_comprador': cli_nome or '—',
                'status': st_lbl,
                'valor_base': _s2(l.valor_base_calculo),
                'aliquota': str(l.aliquota_aplicada),
                'valor_comissao': _s2(l.valor_comissao),
            }
        )
    grupos = [
        {'representada': rep, 'situacao': st, 'total_comissao': _s2(val)}
        for (rep, st), val in sorted(por_rep_status.items())
    ]
    return {
        'titulo': 'Relatório de Comissões de Representação',
        'subtitulo': 'Apuração consolidada por representada, contrato, período e situação.',
        'resumo': {
            'quantidade_lancamentos': len(linhas),
            'total_base_calculo': _s2(tot_base),
            'total_comissao_liquida': _s2(tot_com),
        },
        'colunas': colunas,
        'linhas': linhas,
        'grupos': grupos,
    }


def _construir_relatorio_xmls_eventos(f: dict[str, Any]) -> dict[str, Any]:
    docs = list(_filtrar_documentos(f).order_by('-data_emissao', '-id'))
    colunas = [
        {'key': 'numero_serie', 'label': 'NF-e / Série'},
        {'key': 'data_emissao', 'label': 'Emissão'},
        {'key': 'representada', 'label': 'Representada'},
        {'key': 'cliente_comprador', 'label': 'Cliente Comprador'},
        {'key': 'valor_nf', 'label': 'Valor NF (R$)'},
        {'key': 'status_fiscal', 'label': 'Status Fiscal'},
        {'key': 'status_validacao', 'label': 'Validação Operacional'},
        {'key': 'status_vinculacao', 'label': 'Vinculação'},
    ]
    linhas = []
    tot_nf = ZERO
    qtd_exc = 0
    for d in docs:
        tot_nf += d.v_nf
        if (
            d.status_validacao_operacional
            == DocumentoFiscalTerceiro.StatusValidacaoOperacional.PENDENTE_AUTORIZACAO_EXCECAO
        ):
            qtd_exc += 1
        linhas.append(
            {
                'numero_serie': f'{d.numero}/{d.serie}',
                'data_emissao': d.data_emissao.date().isoformat() if d.data_emissao else '—',
                'representada': d.representada.razao_social if d.representada_id else d.razao_emitente,
                'cliente_comprador': d.cliente.razao_social if d.cliente_id else d.razao_destinatario,
                'valor_nf': _s2(d.v_nf),
                'status_fiscal': d.get_status_fiscal_display(),
                'status_validacao': d.get_status_validacao_operacional_display(),
                'status_vinculacao': d.get_status_vinculacao_display(),
            }
        )

    ev_fisc_qs = EventoFiscalDocumentoTerceiro.objects.all()
    ev_com_qs = EventoComercialRepresentacao.objects.all()
    ev_fin_qs = EventoFinanceiroOperacaoRepresentacao.objects.filter(estornado=False)
    if f['representada_id']:
        ev_fisc_qs = ev_fisc_qs.filter(documento__representada_id=f['representada_id'])
        ev_com_qs = ev_com_qs.filter(representada_id=f['representada_id'])
        ev_fin_qs = ev_fin_qs.filter(documento__representada_id=f['representada_id'])
    ev_fisc_qs = _aplicar_escopo_empresa(ev_fisc_qs, f, 'documento__empresa')
    ev_com_qs = _aplicar_escopo_empresa(ev_com_qs, f)
    ev_fin_qs = _aplicar_escopo_empresa(ev_fin_qs, f, 'empresa')

    grupos = [
        {'dominio': 'Eventos Fiscais (SEFAZ / Devoluções)', 'quantidade': ev_fisc_qs.count()},
        {'dominio': 'Eventos Comerciais (Glosas / Acordos / Bonificações)', 'quantidade': ev_com_qs.count()},
        {'dominio': 'Eventos Financeiros de Operação (Liquidações / Inadimplência)', 'quantidade': ev_fin_qs.count()},
    ]
    return {
        'titulo': 'Relatório de XMLs de Terceiros, Divergências e Eventos (3 Domínios)',
        'subtitulo': 'Custódia documental e separação estrita dos domínios Fiscal, Comercial e Financeiro.',
        'resumo': {
            'quantidade_documentos': len(linhas),
            'total_valor_nf': _s2(tot_nf),
            'pendentes_excecao': qtd_exc,
            'eventos_fiscais': grupos[0]['quantidade'],
            'eventos_comerciais': grupos[1]['quantidade'],
            'eventos_financeiros_operacao': grupos[2]['quantidade'],
        },
        'colunas': colunas,
        'linhas': linhas,
        'grupos': grupos,
    }


def _construir_relatorio_contratos(f: dict[str, Any]) -> dict[str, Any]:
    hoje = timezone.localdate()
    qs = ContratoRepresentacaoVersao.objects.select_related(
        'contrato', 'contrato__empresa', 'contrato__representada'
    ).order_by('vigencia_fim', '-id')
    qs = _aplicar_escopo_empresa(qs, f, 'contrato__empresa')
    if f['representada_id']:
        qs = qs.filter(contrato__representada_id=f['representada_id'])
    if f['contrato_id']:
        qs = qs.filter(contrato_id=f['contrato_id'])
    if f['situacao']:
        qs = qs.filter(status=f['situacao'])
    else:
        qs = qs.filter(status=ContratoRepresentacaoVersao.Status.VIGENTE)

    colunas = [
        {'key': 'contrato_numero', 'label': 'Contrato'},
        {'key': 'versao', 'label': 'Versão'},
        {'key': 'representada', 'label': 'Representada'},
        {'key': 'vigencia_inicio', 'label': 'Vigência Início'},
        {'key': 'vigencia_fim', 'label': 'Vigência Fim'},
        {'key': 'dias_restantes', 'label': 'Dias Restantes'},
        {'key': 'tomador_nfse_modo', 'label': 'Tomador NFS-e'},
        {'key': 'fato_gerador', 'label': 'Fato Gerador'},
        {'key': 'status', 'label': 'Situação'},
    ]
    linhas = []
    proximos = 0
    vencidos = 0
    for v in qs:
        dias_rest: int | None = None
        if v.vigencia_fim:
            dias_rest = (v.vigencia_fim - hoje).days
            if dias_rest < 0:
                vencidos += 1
            elif dias_rest <= f['dias_vencimento_contrato']:
                proximos += 1
        linhas.append(
            {
                'contrato_numero': v.contrato.numero,
                'versao': f'v{v.versao}',
                'representada': v.contrato.representada.razao_social,
                'vigencia_inicio': v.vigencia_inicio.isoformat(),
                'vigencia_fim': v.vigencia_fim.isoformat() if v.vigencia_fim else 'Indeterminada',
                'dias_restantes': str(dias_rest) if dias_rest is not None else '—',
                'tomador_nfse_modo': v.get_tomador_nfse_modo_display(),
                'fato_gerador': v.get_tipo_fato_gerador_display() if v.tipo_fato_gerador else '—',
                'status': v.get_status_display(),
            }
        )
    return {
        'titulo': 'Relatório de Contratos de Representação e Vigências',
        'subtitulo': f'Contratos vigentes e monitoramento de vencimento (janela configurada: {f["dias_vencimento_contrato"]} dias).',
        'resumo': {
            'quantidade_versoes': len(linhas),
            'proximos_vencimento': proximos,
            'vencidos': vencidos,
        },
        'colunas': colunas,
        'linhas': linhas,
        'grupos': [],
    }


def _construir_relatorio_recebimentos(f: dict[str, Any]) -> dict[str, Any]:
    hoje = timezone.localdate()
    contas = list(_filtrar_contas_receber(f).order_by('-data_vencimento', '-id'))
    colunas = [
        {'key': 'numero', 'label': 'Conta'},
        {'key': 'pagador_contratual', 'label': 'Pagador Contratual'},
        {'key': 'fechamento', 'label': 'Fechamento'},
        {'key': 'nfse', 'label': 'NFS-e'},
        {'key': 'vencimento', 'label': 'Vencimento'},
        {'key': 'dias_atraso', 'label': 'Atraso (d)'},
        {'key': 'valor_liquido', 'label': 'Líquido (R$)'},
        {'key': 'valor_recebido', 'label': 'Recebido (R$)'},
        {'key': 'valor_aberto', 'label': 'Em Aberto (R$)'},
        {'key': 'status', 'label': 'Situação'},
        {'key': 'ponte_erp', 'label': 'Ponte ERP'},
    ]
    linhas = []
    tot_liq = ZERO
    tot_rec = ZERO
    tot_ab = ZERO
    tot_venc = ZERO
    for c in contas:
        atraso = 0
        if (
            c.status != ContaReceberComissao.Status.CANCELADA
            and c.valor_aberto > CENTAVO
            and c.data_vencimento < hoje
        ):
            atraso = (hoje - c.data_vencimento).days
            tot_venc += c.valor_aberto
        if c.status != ContaReceberComissao.Status.CANCELADA:
            tot_liq += c.valor_liquido
            tot_rec += c.valor_recebido
            tot_ab += c.valor_aberto
        linhas.append(
            {
                'numero': c.numero,
                'pagador_contratual': f'{c.pagador_razao_social} ({c.pagador_cnpj})',
                'fechamento': c.fechamento.numero,
                'nfse': c.nfse.numero_nfse if c.nfse_id and c.nfse.numero_nfse else '—',
                'vencimento': c.data_vencimento.isoformat(),
                'dias_atraso': str(atraso) if atraso > 0 else '0',
                'valor_liquido': _s2(c.valor_liquido),
                'valor_recebido': _s2(c.valor_recebido),
                'valor_aberto': _s2(c.valor_aberto),
                'status': c.get_status_display(),
                'ponte_erp': c.titulo_financeiro_erp.numero if c.titulo_financeiro_erp_id else 'Sub-ledger',
            }
        )
    return {
        'titulo': 'Relatório de Recebimentos de Comissões e Inadimplência',
        'subtitulo': 'Sub-ledger de contas a receber do pagador contratual e status da ponte ERP (REP_COMISSAO).',
        'resumo': {
            'quantidade_contas': len(linhas),
            'total_liquido': _s2(tot_liq),
            'total_recebido': _s2(tot_rec),
            'total_aberto': _s2(tot_ab),
            'total_vencido': _s2(tot_venc),
        },
        'colunas': colunas,
        'linhas': linhas,
        'grupos': [],
    }


def _construir_relatorio_nfse_tributos(f: dict[str, Any]) -> dict[str, Any]:
    nfses = list(_filtrar_nfses(f).order_by('-competencia', '-id'))
    colunas = [
        {'key': 'competencia', 'label': 'Competência'},
        {'key': 'numero_nfse', 'label': 'NFS-e / RPS'},
        {'key': 'fechamento', 'label': 'Fechamento'},
        {'key': 'tomador_contratual', 'label': 'Tomador Contratual'},
        {'key': 'status', 'label': 'Situação'},
        {'key': 'valor_servicos', 'label': 'Serviços (R$)'},
        {'key': 'valor_iss', 'label': 'ISS (R$)'},
        {'key': 'total_retencoes', 'label': 'Retenções (R$)'},
        {'key': 'ibs_cbs', 'label': 'IBS/CBS Est. (R$)'},
        {'key': 'valor_liquido', 'label': 'Líquido (R$)'},
    ]
    linhas = []
    tot_serv = ZERO
    tot_iss = ZERO
    tot_ret = ZERO
    tot_ibs_cbs = ZERO
    tot_liq = ZERO
    for nf in nfses:
        ibs_cbs = _q2(nf.valor_ibs_estimado + nf.valor_cbs_estimado)
        if nf.status not in (NfseComissao.Status.CANCELADA, NfseComissao.Status.SUBSTITUIDA):
            tot_serv += nf.valor_servicos
            tot_iss += nf.valor_iss
            tot_ret += nf.total_retencoes
            tot_ibs_cbs += ibs_cbs
            tot_liq += nf.valor_liquido_nfse
        ref_nf = nf.numero_nfse or (f'RPS {nf.numero_rps}' if nf.numero_rps else f'#{nf.pk}')
        linhas.append(
            {
                'competencia': nf.competencia.isoformat(),
                'numero_nfse': ref_nf,
                'fechamento': nf.fechamento.numero,
                'tomador_contratual': f'{nf.tomador_razao_social} ({nf.tomador_cnpj})',
                'status': nf.get_status_display(),
                'valor_servicos': _s2(nf.valor_servicos),
                'valor_iss': _s2(nf.valor_iss),
                'total_retencoes': _s2(nf.total_retencoes),
                'ibs_cbs': _s2(ibs_cbs),
                'valor_liquido': _s2(nf.valor_liquido_nfse),
            }
        )
    return {
        'titulo': 'Relatório de NFS-e de Comissões e Tributos',
        'subtitulo': 'Tomador contratual explícito, ISS, retenções federais e camada preparatória de IBS/CBS.',
        'resumo': {
            'quantidade_nfse': len(linhas),
            'total_servicos': _s2(tot_serv),
            'total_iss': _s2(tot_iss),
            'total_retencoes': _s2(tot_ret),
            'total_ibs_cbs_estimado': _s2(tot_ibs_cbs),
            'total_liquido_nfse': _s2(tot_liq),
        },
        'colunas': colunas,
        'linhas': linhas,
        'grupos': [],
    }


def gerar_relatorio_representacao_dados(tipo: str, params: dict[str, Any], request=None) -> dict[str, Any]:
    tipo_norm = (tipo or '').strip().lower()
    if tipo_norm not in TIPOS_RELATORIO_VALIDOS:
        raise RelatorioRepresentacaoError(
            f'Tipo de relatório inválido: {tipo!r}. Opções: {", ".join(sorted(TIPOS_RELATORIO_VALIDOS))}.'
        )
    f = parse_filtros_gerenciais(params, request=request)
    builders = {
        'faturamento-pedidos': _construir_relatorio_faturamento_pedidos,
        'comissoes': _construir_relatorio_comissoes,
        'xmls-eventos': _construir_relatorio_xmls_eventos,
        'contratos': _construir_relatorio_contratos,
        'recebimentos': _construir_relatorio_recebimentos,
        'nfse-tributos': _construir_relatorio_nfse_tributos,
    }
    conteudo = builders[tipo_norm](f)
    return {
        'tipo': tipo_norm,
        'gerado_em': timezone.now().isoformat(),
        'filtros_aplicados': _filtros_serializaveis(f),
        **conteudo,
    }


def renderizar_relatorio_pdf(dados: dict[str, Any]) -> bytes:
    """Exporta qualquer relatório consolidado de Representação Comercial para PDF A4 (reportlab)."""
    usable_w = default_page_content_width()
    st_title = ParagraphStyle(
        'RelRepTitle', fontName='Helvetica-Bold', fontSize=12, leading=15, textColor=colors.HexColor('#1e3a5f')
    )
    st_sub = ParagraphStyle(
        'RelRepSub', fontName='Helvetica', fontSize=8.0, leading=10.5, textColor=colors.HexColor('#475569')
    )
    st_cell = ParagraphStyle(
        'RelRepCell', fontName='Helvetica', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#0f172a')
    )
    st_hdr = ParagraphStyle(
        'RelRepHdr', fontName='Helvetica-Bold', fontSize=6.8, leading=8.5, textColor=colors.white
    )
    st_note = ParagraphStyle(
        'RelRepNote', fontName='Helvetica-Oblique', fontSize=7.2, leading=9.5, textColor=colors.HexColor('#475569')
    )

    colunas = dados['colunas']
    linhas = dados['linhas']
    resumo = dados['resumo']

    def _story():
        els = []
        els.append(p_cell(dados['titulo'], st_title))
        els.append(p_cell(dados['subtitulo'], st_sub))
        els.append(Spacer(1, 2.5 * mm))

        # Tabela resumo
        res_items = list(resumo.items())
        if res_items:
            res_rows = [
                [p_cell(k.replace('_', ' ').title(), st_hdr) for k, _ in res_items],
                [p_cell(str(v), st_cell) for _, v in res_items],
            ]
            t_res = Table(res_rows, colWidths=[usable_w / len(res_items)] * len(res_items))
            t_res.setStyle(
                TableStyle(
                    [
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d5d8a')),
                        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f1f5f9')),
                        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
                        ('LEFTPADDING', (0, 0), (-1, -1), 4),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                    ]
                )
            )
            els.append(t_res)
            els.append(Spacer(1, 3 * mm))

        if linhas:
            col_w = [usable_w / len(colunas)] * len(colunas)
            rows = [[p_cell(c['label'], st_hdr) for c in colunas]]
            for ln in linhas:
                rows.append([p_cell(str(ln.get(c['key'], '—')), st_cell) for c in colunas])
            t_data = Table(rows, colWidths=col_w, repeatRows=1)
            t_data.setStyle(
                TableStyle(
                    [
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e3a5f')),
                        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
                        ('LEFTPADDING', (0, 0), (-1, -1), 3),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
                    ]
                )
            )
            els.append(t_data)
        else:
            els.append(Paragraph('Nenhum registro encontrado para os filtros informados.', st_note))

        els.append(Spacer(1, 3 * mm))
        els.append(
            Paragraph(
                'Relatório gerencial do Módulo de Representação Comercial — isolado de venda própria e estoque.',
                st_note,
            )
        )
        return els

    return build_nexus_pdf_bytes(
        meta_title=dados['titulo'],
        meta_subject=dados['subtitulo'],
        story_builder=_story,
        footer_document_kind=dados['titulo'],
        footer_usage_tag='representação comercial',
    )


def renderizar_relatorio_xlsx(dados: dict[str, Any]) -> bytes:
    """Exporta qualquer relatório consolidado de Representação Comercial para Excel (.xlsx)."""
    wb = Workbook()
    header_fill = PatternFill(start_color='1E3A5F', end_color='1E3A5F', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    bold_font = Font(bold=True)

    ws_res = wb.active
    ws_res.title = 'Resumo'
    ws_res.append(['Relatório', dados['titulo']])
    ws_res.append(['Descrição', dados['subtitulo']])
    ws_res.append(['Gerado em', dados['gerado_em']])
    ws_res.append([])
    ws_res.append(['Indicador', 'Valor'])
    for cell in ws_res[5]:
        cell.fill = header_fill
        cell.font = header_font
    for k, v in dados['resumo'].items():
        ws_res.append([k.replace('_', ' ').title(), v])
        ws_res.cell(row=ws_res.max_row, column=1).font = bold_font
    ws_res.column_dimensions['A'].width = 34
    ws_res.column_dimensions['B'].width = 48

    ws_data = wb.create_sheet('Dados')
    colunas = dados['colunas']
    ws_data.append([c['label'] for c in colunas])
    for cell in ws_data[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')

    for ln in dados['linhas']:
        ws_data.append([ln.get(c['key'], '') for c in colunas])

    for idx in range(1, len(colunas) + 1):
        col_letter = ws_data.cell(row=1, column=idx).column_letter
        ws_data.column_dimensions[col_letter].width = 22

    if dados.get('grupos'):
        ws_grp = wb.create_sheet('Agrupamentos')
        chaves = list(dados['grupos'][0].keys())
        ws_grp.append([k.replace('_', ' ').title() for k in chaves])
        for cell in ws_grp[1]:
            cell.fill = header_fill
            cell.font = header_font
        for g in dados['grupos']:
            ws_grp.append([g.get(k, '') for k in chaves])
        for idx in range(1, len(chaves) + 1):
            col_letter = ws_grp.cell(row=1, column=idx).column_letter
            ws_grp.column_dimensions[col_letter].width = 28

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
