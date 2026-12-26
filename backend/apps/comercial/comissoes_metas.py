"""Comissões e metas dos vendedores — Onda 2 (fila 2026-12-25).

Desenho aprovado pelo Bruno (2026-12-25 02:46–02:47 BRT):
- Comissão cai no FATURAMENTO (NF-e gerada), não no recebimento.
- Base = valor faturado sem frete (mesma regra do vendedor externo,
  M4 — ``vendedor_externo.relatorio_comissoes`` segue como relatório
  por período; aqui é a visão mensal com meta/faixa/fechamento).
- Percentual por vendedor (cadastro) ou por faixa de atingimento da
  meta (bateu a meta, o % sobe). Metas e faixas são cadastro.
- Meta mensal individual e da equipe, por empresa/filial.
- Estorno em cancelamento de NF-e (automático, idempotente) e em
  devolução (ajuste registrado); fechamento mensal gera título a
  pagar no Financeiro; extrato por vendedor.
- Vendedor vinculado vê só o dele; gestor/admin vê todos (views).
"""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from .models import (
    AjusteComissaoVendedor,
    FaixaComissaoVendedor,
    FaturamentoPedidoVenda,
    FechamentoComissaoVendedor,
    MetaVendedor,
    Vendedor,
)


def _dec(valor) -> Decimal:
    return Decimal(str(valor or 0)).quantize(Decimal('0.01'))


def competencia_de(valor: str | date | None) -> date:
    """Normaliza 'AAAA-MM' ou data para o dia 1 da competência."""
    if valor is None or valor == '':
        hoje = timezone.localdate()
        return hoje.replace(day=1)
    if isinstance(valor, date):
        return valor.replace(day=1)
    texto = str(valor).strip()
    partes = texto.split('-')
    if len(partes) >= 2:
        return date(int(partes[0]), int(partes[1]), 1)
    raise ValueError('Competência inválida (use AAAA-MM).')


def _fim_competencia(competencia: date) -> date:
    ultimo = calendar.monthrange(competencia.year, competencia.month)[1]
    return competencia.replace(day=ultimo)


def _faturamentos_competencia(competencia: date, empresa_ids=None):
    """Faturamentos com NF-e gerada na competência (data da NF-e)."""
    qs = (
        FaturamentoPedidoVenda.objects.filter(
            status=FaturamentoPedidoVenda.Status.GERADO_NFE,
            pedido__vendedor_ref__isnull=False,
        )
        .select_related(
            'pedido', 'pedido__cliente', 'pedido__vendedor_ref',
            'pedido__empresa_emitente', 'nfe_saida',
        )
        .annotate(valor_itens=Sum('itens__valor_total'))
        .order_by('nfe_saida_gerada_em', 'id')
    )
    if empresa_ids is not None:
        qs = qs.filter(pedido__empresa_emitente_id__in=empresa_ids)
    fim = _fim_competencia(competencia)
    linhas = []
    for fat in qs:
        data_ref = (
            fat.nfe_saida_gerada_em.date() if fat.nfe_saida_gerada_em
            else fat.criado_em.date()
        )
        if competencia <= data_ref <= fim:
            linhas.append((fat, data_ref))
    return linhas


def _base_faturamento(fat) -> Decimal:
    base = _dec((fat.valor_itens or Decimal('0')) - (fat.valor_frete or Decimal('0')))
    return max(base, Decimal('0.00'))


def _nfe_cancelada(fat) -> bool:
    nfe = getattr(fat, 'nfe_saida', None)
    if nfe is None:
        return False
    if getattr(nfe, 'cancelada_em', None):
        return True
    return 'CANCEL' in (getattr(nfe, 'status', '') or '').upper()


def sincronizar_estornos_cancelamento(*, empresa_ids=None) -> int:
    """Cria o estorno de comissão de NF-e cancelada (idempotente).

    O estorno cai na competência do cancelamento (quando a comissão
    já pode ter sido fechada/paga no mês do faturamento). Se o
    cancelamento é no mesmo mês do faturamento, a base do mês já
    exclui a NF-e cancelada e nenhum estorno é criado — sem dupla
    contagem. Devolução entra como ajuste registrado (a devolução de
    venda não tem vínculo direto com o faturamento no ERP hoje).
    """
    qs = (
        FaturamentoPedidoVenda.objects.filter(
            status=FaturamentoPedidoVenda.Status.GERADO_NFE,
            pedido__vendedor_ref__isnull=False,
            nfe_saida__isnull=False,
        )
        .select_related('pedido', 'pedido__vendedor_ref', 'nfe_saida')
        .annotate(valor_itens=Sum('itens__valor_total'))
    )
    if empresa_ids is not None:
        qs = qs.filter(pedido__empresa_emitente_id__in=empresa_ids)
    criados = 0
    for fat in qs:
        if not _nfe_cancelada(fat):
            continue
        data_fat = (
            fat.nfe_saida_gerada_em.date() if fat.nfe_saida_gerada_em
            else fat.criado_em.date()
        )
        cancelada_em = getattr(fat.nfe_saida, 'cancelada_em', None)
        data_cancel = cancelada_em.date() if cancelada_em else timezone.localdate()
        if (data_cancel.year, data_cancel.month) == (data_fat.year, data_fat.month):
            continue
        if AjusteComissaoVendedor.objects.filter(
            faturamento=fat,
            tipo=AjusteComissaoVendedor.Tipo.ESTORNO_CANCELAMENTO,
        ).exists():
            continue
        vendedor = fat.pedido.vendedor_ref
        base = _base_faturamento(fat)
        percentual = _percentual_aplicado(
            vendedor=vendedor,
            empresa_id=fat.pedido.empresa_emitente_id,
            competencia=data_fat.replace(day=1),
            base=base,
        )[0]
        valor = -_dec(base * percentual / Decimal('100'))
        if valor == 0:
            continue
        AjusteComissaoVendedor.objects.create(
            vendedor=vendedor,
            empresa_id=fat.pedido.empresa_emitente_id,
            competencia=data_cancel.replace(day=1),
            tipo=AjusteComissaoVendedor.Tipo.ESTORNO_CANCELAMENTO,
            valor=valor,
            base_referencia=base,
            faturamento=fat,
            descricao=(
                f'NF-e do pedido {fat.pedido.numero} cancelada; '
                'comissão estornada.'
            ),
        )
        criados += 1
    return criados


def _meta_individual(vendedor_id, empresa_id, competencia):
    if not empresa_id:
        return None
    return MetaVendedor.objects.filter(
        vendedor_id=vendedor_id, empresa_id=empresa_id,
        competencia=competencia,
    ).first()


def _percentual_aplicado(*, vendedor, empresa_id, competencia, base):
    """(percentual, meta, atingimento) — faixa atingida ou base."""
    meta = _meta_individual(vendedor.pk, empresa_id, competencia)
    atingimento = None
    if meta and meta.valor_meta > 0:
        atingimento = _dec(base * Decimal('100') / meta.valor_meta)
        faixas = FaixaComissaoVendedor.objects.filter(
            vendedor=vendedor, ativo=True,
        ).filter(Q(empresa_id=empresa_id) | Q(empresa__isnull=True))
        aplicavel = None
        for faixa in faixas.order_by('atingimento_minimo_percentual'):
            if atingimento >= faixa.atingimento_minimo_percentual:
                # Faixa da empresa específica vence a genérica no empate.
                if (
                    aplicavel is None
                    or faixa.atingimento_minimo_percentual
                    > aplicavel.atingimento_minimo_percentual
                    or faixa.empresa_id == empresa_id
                ):
                    aplicavel = faixa
        if aplicavel is not None:
            return aplicavel.comissao_percentual, meta, atingimento
    return vendedor.comissao_percentual or Decimal('0'), meta, atingimento


def _resumo_vendedor_empresa(*, vendedor, empresa, competencia, faturamentos):
    """Resumo mensal de um vendedor numa empresa (base sem frete)."""
    base = Decimal('0.00')
    pedidos = 0
    detalhe = []
    for fat, data_ref in faturamentos:
        if fat.pedido.vendedor_ref_id != vendedor.pk:
            continue
        if empresa is not None and fat.pedido.empresa_emitente_id != empresa.pk:
            continue
        if _nfe_cancelada(fat):
            continue
        valor_base = _base_faturamento(fat)
        base += valor_base
        pedidos += 1
        detalhe.append({
            'faturamento_id': fat.pk,
            'pedido_id': fat.pedido_id,
            'pedido_numero': fat.pedido.numero,
            'cliente_nome': (
                fat.pedido.cliente.razao_social if fat.pedido.cliente_id else ''
            ),
            'empresa_id': fat.pedido.empresa_emitente_id,
            'data': data_ref.isoformat(),
            'base': str(valor_base),
        })
    empresa_id = empresa.pk if empresa is not None else None
    percentual, meta, atingimento = _percentual_aplicado(
        vendedor=vendedor, empresa_id=empresa_id,
        competencia=competencia, base=base,
    )
    bruta = _dec(base * percentual / Decimal('100'))
    ajustes_qs = AjusteComissaoVendedor.objects.filter(
        vendedor=vendedor, competencia=competencia,
    )
    if empresa_id:
        ajustes_qs = ajustes_qs.filter(empresa_id=empresa_id)
    ajustes = list(ajustes_qs.order_by('id'))
    total_ajustes = _dec(sum((a.valor for a in ajustes), Decimal('0')))
    fechamento = None
    if empresa_id:
        fechamento = FechamentoComissaoVendedor.objects.filter(
            vendedor=vendedor, empresa_id=empresa_id,
            competencia=competencia,
        ).first()
    return {
        'vendedor_id': vendedor.pk,
        'vendedor_nome': vendedor.nome,
        'tipo': vendedor.tipo,
        'empresa_id': empresa_id,
        'empresa_nome': (
            (empresa.nome_fantasia or empresa.razao_social) if empresa else ''
        ),
        'pedidos_faturados': pedidos,
        'base_faturada': str(_dec(base)),
        'meta_valor': str(meta.valor_meta) if meta else None,
        'atingimento_percentual': (
            str(atingimento) if atingimento is not None else None
        ),
        'falta_para_meta': (
            str(_dec(max(meta.valor_meta - base, Decimal('0')))) if meta else None
        ),
        'comissao_percentual_base': str(vendedor.comissao_percentual or Decimal('0')),
        'comissao_percentual_aplicado': str(percentual),
        'comissao_bruta': str(bruta),
        'total_estornos': str(total_ajustes),
        'comissao_liquida': str(_dec(bruta + total_ajustes)),
        'fechamento_id': fechamento.pk if fechamento else None,
        'fechamento_status': fechamento.status if fechamento else None,
        'titulo_financeiro_id': (
            fechamento.titulo_financeiro_id if fechamento else None
        ),
        'detalhe': detalhe,
        'ajustes': [
            {
                'id': a.pk,
                'tipo': a.tipo,
                'tipo_display': a.get_tipo_display(),
                'valor': str(a.valor),
                'base_referencia': str(a.base_referencia),
                'descricao': a.descricao,
                'faturamento_id': a.faturamento_id,
            }
            for a in ajustes
        ],
    }


def painel_comissoes(*, competencia, empresa_ids=None, vendedor_id=None,
                     tipo=None) -> dict:
    """Ranking mensal: uma linha por vendedor×empresa + meta da equipe."""
    sincronizar_estornos_cancelamento(empresa_ids=empresa_ids)
    faturamentos = _faturamentos_competencia(competencia, empresa_ids)

    vendedores_qs = Vendedor.objects.filter(ativo=True)
    if tipo:
        vendedores_qs = vendedores_qs.filter(tipo=tipo)
    if vendedor_id:
        vendedores_qs = vendedores_qs.filter(pk=vendedor_id)
    vendedores = list(vendedores_qs.order_by('nome'))

    from apps.cadastros.models import Empresa

    empresas_qs = Empresa.objects.all().order_by('pk')
    if empresa_ids is not None:
        empresas_qs = empresas_qs.filter(pk__in=empresa_ids)
    empresas = list(empresas_qs)

    linhas = []
    for vendedor in vendedores:
        # Empresas onde o vendedor faturou, tem meta ou é a dele.
        empresa_ids_vendedor = {
            fat.pedido.empresa_emitente_id
            for fat, _ in faturamentos
            if fat.pedido.vendedor_ref_id == vendedor.pk
        }
        empresa_ids_vendedor.update(
            MetaVendedor.objects.filter(
                vendedor=vendedor, competencia=competencia,
            ).values_list('empresa_id', flat=True)
        )
        if vendedor.empresa_id:
            empresa_ids_vendedor.add(vendedor.empresa_id)
        if empresa_ids is not None:
            empresa_ids_vendedor &= set(empresa_ids)
        if not empresa_ids_vendedor and len(empresas) == 1:
            empresa_ids_vendedor = {empresas[0].pk}
        for empresa in empresas:
            if empresa.pk not in empresa_ids_vendedor:
                continue
            linhas.append(_resumo_vendedor_empresa(
                vendedor=vendedor, empresa=empresa,
                competencia=competencia, faturamentos=faturamentos,
            ))

    linhas.sort(
        key=lambda l: Decimal(l['base_faturada']), reverse=True,
    )
    for posicao, linha in enumerate(linhas, start=1):
        linha['posicao'] = posicao

    total_base = _dec(sum(
        (Decimal(l['base_faturada']) for l in linhas), Decimal('0'),
    ))
    total_liquida = _dec(sum(
        (Decimal(l['comissao_liquida']) for l in linhas), Decimal('0'),
    ))
    metas_equipe = []
    for empresa in empresas:
        meta = MetaVendedor.objects.filter(
            vendedor__isnull=True, empresa=empresa, competencia=competencia,
        ).first()
        base_empresa = _dec(sum(
            (Decimal(l['base_faturada']) for l in linhas
             if l['empresa_id'] == empresa.pk),
            Decimal('0'),
        ))
        if meta is None and base_empresa == 0:
            continue
        metas_equipe.append({
            'empresa_id': empresa.pk,
            'empresa_nome': empresa.nome_fantasia or empresa.razao_social,
            'meta_valor': str(meta.valor_meta) if meta else None,
            'base_faturada': str(base_empresa),
            'atingimento_percentual': (
                str(_dec(base_empresa * Decimal('100') / meta.valor_meta))
                if meta and meta.valor_meta > 0 else None
            ),
            'falta_para_meta': (
                str(max(meta.valor_meta - base_empresa, Decimal('0')))
                if meta else None
            ),
        })

    return {
        'competencia': competencia.strftime('%Y-%m'),
        'linhas': linhas,
        'metas_equipe': metas_equipe,
        'metas_empresa': metas_equipe,
        'total_base_faturada': str(total_base),
        'total_comissao_liquida': str(total_liquida),
        'vendedores_com_meta': sum(1 for l in linhas if l['meta_valor']),
        'vendedores_bateram_meta': sum(
            1 for l in linhas
            if l['atingimento_percentual'] is not None
            and Decimal(l['atingimento_percentual']) >= 100
        ),
    }


def extrato_comissao(*, vendedor, competencia, empresa_ids=None) -> dict:
    """Extrato do vendedor na competência (todas as empresas do escopo)."""
    painel = painel_comissoes(
        competencia=competencia, empresa_ids=empresa_ids,
        vendedor_id=vendedor.pk,
    )
    return {
        'competencia': painel['competencia'],
        'vendedor_id': vendedor.pk,
        'vendedor_nome': vendedor.nome,
        'tipo': vendedor.tipo,
        'linhas': painel['linhas'],
        'total_base_faturada': painel['total_base_faturada'],
        'total_comissao_liquida': painel['total_comissao_liquida'],
    }


@transaction.atomic
def fechar_comissao(*, vendedor, empresa, competencia, usuario=None,
                    vencimento=None, observacoes=''):
    """Fecha a competência e gera o título a pagar (idempotente)."""
    existente = FechamentoComissaoVendedor.objects.filter(
        vendedor=vendedor, empresa=empresa, competencia=competencia,
    ).first()
    if existente is not None:
        return existente, False

    sincronizar_estornos_cancelamento(empresa_ids=[empresa.pk])
    faturamentos = _faturamentos_competencia(competencia, [empresa.pk])
    resumo = _resumo_vendedor_empresa(
        vendedor=vendedor, empresa=empresa, competencia=competencia,
        faturamentos=faturamentos,
    )
    liquida = Decimal(resumo['comissao_liquida'])

    titulo = None
    if liquida > 0:
        from apps.financeiro.models import TituloFinanceiro

        if vencimento is None:
            # Padrão: dia 10 do mês seguinte (cadastro/decisão no doc).
            ano = competencia.year + (competencia.month // 12)
            mes = competencia.month % 12 + 1
            vencimento = date(ano, mes, 10)
        titulo = TituloFinanceiro.objects.create(
            empresa=empresa,
            tipo=TituloFinanceiro.Tipo.PAGAR,
            numero=f"COM-{competencia:%Y%m}-{vendedor.pk}",
            descricao=(
                f'Comissão {vendedor.nome} — '
                f'competência {competencia:%m/%Y}'
            ),
            competencia=competencia,
            origem_tipo=TituloFinanceiro.OrigemTipo.COMISSAO_VENDEDOR,
            origem_descricao=f'Fechamento de comissão {competencia:%m/%Y}',
            origem_numero=f'VEND-{vendedor.pk}',
            origem_data=competencia,
            data_emissao=timezone.localdate(),
            data_vencimento=vencimento,
            valor_original=liquida,
            valor_aberto=liquida,
            criado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
        )

    fechamento = FechamentoComissaoVendedor.objects.create(
        vendedor=vendedor,
        empresa=empresa,
        competencia=competencia,
        base_faturada=Decimal(resumo['base_faturada']),
        meta_valor=(
            Decimal(resumo['meta_valor']) if resumo['meta_valor'] else None
        ),
        atingimento_percentual=(
            Decimal(resumo['atingimento_percentual'])
            if resumo['atingimento_percentual'] else None
        ),
        comissao_percentual_aplicado=Decimal(
            resumo['comissao_percentual_aplicado']
        ),
        comissao_bruta=Decimal(resumo['comissao_bruta']),
        total_estornos=Decimal(resumo['total_estornos']),
        comissao_liquida=liquida,
        titulo_financeiro=titulo,
        fechado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
        observacoes=observacoes or '',
    )
    return fechamento, True
