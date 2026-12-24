"""Ponte CRM↔Comercial — Onda 2, Módulo 8.

Eleva o que já existia (vínculo proposta↔oportunidade, sincronização de
ciclo em ``ciclo_comercial``, Conta 360°, funil) sem duplicar modelos:

- Registro de conversão (quem, quando, origem) em
  ``ConversaoCrmComercial``, idempotente por destino.
- Conversão direta lead → oportunidade e oportunidade → proposta
  (cliente e itens do escopo herdados, sem redigitar), reusando o
  serializer da proposta (defaults, recálculo, histórico, sync).
- Rastreabilidade bidirecional oportunidade → proposta → pedido → NF-e.
- Linha do tempo unificada do cliente (CRM + propostas + pedidos + NF-e).
- Recorte do vendedor externo (M4) e escopo de empresa (M1) no CRM.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.crm.models import (
    Atividade,
    ConversaoCrmComercial,
    HistoricoLead,
    HistoricoOportunidade,
    Lead,
    Oportunidade,
)

logger = logging.getLogger(__name__)

CENTAVO = Decimal('0.01')


def _dec(valor) -> Decimal:
    return Decimal(str(valor or 0)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _usuario_autenticado(usuario):
    if usuario is None or not getattr(usuario, 'is_authenticated', False):
        return None
    return usuario


# ---------------------------------------------------------------------------
# Registro de conversão
# ---------------------------------------------------------------------------

def registrar_conversao(
    *,
    tipo: str,
    lead=None,
    oportunidade=None,
    proposta=None,
    pedido_venda=None,
    usuario=None,
    valor=None,
    dados: dict | None = None,
) -> ConversaoCrmComercial | None:
    """Grava a conversão de forma idempotente e não bloqueante."""
    lead_id = getattr(lead, 'pk', None) or (
        getattr(oportunidade, 'lead_id', None) if oportunidade is not None else None
    )
    origem = ''
    if lead is not None:
        origem = getattr(lead, 'origem', '') or ''
    elif oportunidade is not None:
        origem = oportunidade.origem_efetiva
    empresa_id = (
        getattr(proposta, 'empresa_emitente_id', None)
        or getattr(pedido_venda, 'empresa_emitente_id', None)
        or getattr(oportunidade, 'empresa_id', None)
        or getattr(lead, 'empresa_id', None)
    )
    filtro_unico = {'tipo': tipo}
    if tipo == ConversaoCrmComercial.Tipo.OPORTUNIDADE_PROPOSTA and proposta is not None:
        filtro_unico['proposta_id'] = proposta.pk
    elif tipo == ConversaoCrmComercial.Tipo.PROPOSTA_PEDIDO and pedido_venda is not None:
        filtro_unico['pedido_venda_id'] = pedido_venda.pk
    elif tipo == ConversaoCrmComercial.Tipo.LEAD_OPORTUNIDADE and oportunidade is not None:
        filtro_unico['oportunidade_id'] = oportunidade.pk
    else:
        filtro_unico = None
    try:
        with transaction.atomic():
            if filtro_unico:
                existente = ConversaoCrmComercial.objects.filter(**filtro_unico).first()
                if existente is not None:
                    return existente
            return ConversaoCrmComercial.objects.create(
                tipo=tipo,
                empresa_id=empresa_id,
                lead_id=lead_id,
                oportunidade_id=getattr(oportunidade, 'pk', None),
                proposta_id=getattr(proposta, 'pk', None),
                pedido_venda_id=getattr(pedido_venda, 'pk', None),
                origem_lead=origem or '',
                usuario=_usuario_autenticado(usuario),
                valor=_dec(valor),
                dados=dados or {},
            )
    except IntegrityError:
        if filtro_unico:
            return ConversaoCrmComercial.objects.filter(**filtro_unico).first()
        return None
    except Exception:
        logger.exception('Falha não bloqueante ao registrar conversão CRM (%s).', tipo)
        return None


# ---------------------------------------------------------------------------
# Escopo: empresa (M1) + vendedor externo (M4)
# ---------------------------------------------------------------------------

def aplicar_escopo_empresa_qs(qs, request, campo='empresa'):
    """Mesma regra do EmpresaEscopoMixin, para function views/querysets soltos."""
    from apps.core.empresa_escopo import _valor_contexto_bruto, _VALORES_CONSOLIDADO
    from apps.core.rbac import empresas_permitidas_ids, usuario_restrito

    if request is None:
        return qs
    user = getattr(request, 'user', None)
    bruto = _valor_contexto_bruto(request)
    if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
        if bruto.isdigit():
            alvo = int(bruto)
            permitidas = empresas_permitidas_ids(user)
            if permitidas is not None and alvo not in permitidas:
                return qs.none()
            return qs.filter(**{f'{campo}_id': alvo})
        if not usuario_restrito(user):
            return qs
    if usuario_restrito(user):
        permitidas = empresas_permitidas_ids(user) or []
        return qs.filter(**{f'{campo}_id__in': permitidas})
    return qs


def _vendedor_externo(user):
    from apps.comercial.vendedor_externo import vendedor_externo_do_usuario

    return vendedor_externo_do_usuario(user)


def restringir_leads_ao_vendedor_externo(qs, user):
    vendedor = _vendedor_externo(user)
    if vendedor is None:
        return qs
    condicao = Q(cliente__carteira_vendedores__vendedor=vendedor,
                 cliente__carteira_vendedores__ativo=True)
    if vendedor.colaborador_id:
        condicao |= Q(responsavel_id=vendedor.colaborador_id)
    return qs.filter(condicao).distinct()


def restringir_oportunidades_ao_vendedor_externo(qs, user):
    vendedor = _vendedor_externo(user)
    if vendedor is None:
        return qs
    condicao = (
        Q(propostas__vendedor_ref=vendedor)
        | Q(cliente__carteira_vendedores__vendedor=vendedor,
            cliente__carteira_vendedores__ativo=True)
        | Q(lead__cliente__carteira_vendedores__vendedor=vendedor,
            lead__cliente__carteira_vendedores__ativo=True)
    )
    if vendedor.colaborador_id:
        condicao |= Q(responsavel_id=vendedor.colaborador_id)
    return qs.filter(condicao).distinct()


def restringir_atividades_ao_vendedor_externo(qs, user):
    vendedor = _vendedor_externo(user)
    if vendedor is None:
        return qs
    condicao = (
        Q(proposta__vendedor_ref=vendedor)
        | Q(oportunidade__propostas__vendedor_ref=vendedor)
    )
    if vendedor.colaborador_id:
        condicao |= Q(responsavel_id=vendedor.colaborador_id)
    return qs.filter(condicao).distinct()


def restringir_conversoes_ao_vendedor_externo(qs, user):
    vendedor = _vendedor_externo(user)
    if vendedor is None:
        return qs
    condicao = (
        Q(proposta__vendedor_ref=vendedor)
        | Q(pedido_venda__vendedor_ref=vendedor)
    )
    if vendedor.colaborador_id:
        condicao |= Q(oportunidade__responsavel_id=vendedor.colaborador_id)
        condicao |= Q(lead__responsavel_id=vendedor.colaborador_id)
    return qs.filter(condicao).distinct()


def cliente_visivel_ao_vendedor_externo(cliente_id: int, user) -> bool:
    vendedor = _vendedor_externo(user)
    if vendedor is None:
        return True
    from apps.comercial.models import CarteiraCliente, PedidoVenda, Proposta

    if CarteiraCliente.objects.filter(
        vendedor=vendedor, cliente_id=cliente_id, ativo=True,
    ).exists():
        return True
    if Proposta.objects.filter(vendedor_ref=vendedor, cliente_id=cliente_id).exists():
        return True
    return PedidoVenda.objects.filter(
        vendedor_ref=vendedor, cliente_id=cliente_id,
    ).exists()


# ---------------------------------------------------------------------------
# Conversões diretas
# ---------------------------------------------------------------------------

def converter_lead_em_oportunidade(lead: Lead, *, usuario=None, dados: dict | None = None,
                                   forcar: bool = False) -> tuple[Oportunidade, bool]:
    """Lead → oportunidade herdando cliente/responsável/origem/empresa.

    Devolve ``(oportunidade, criada)``. Se já houver oportunidade aberta
    do lead e ``forcar`` for falso, devolve a existente sem duplicar.
    """
    dados = dados or {}
    if not forcar:
        existente = (
            lead.oportunidades.filter(status=Oportunidade.Status.ABERTA)
            .order_by('-atualizado_em', '-id')
            .first()
        )
        if existente is not None:
            return existente, False
    titulo = (
        str(dados.get('titulo') or '').strip()
        or (lead.produto_interesse or '').strip()
        or f'Oportunidade — {lead.nome}'
    )
    with transaction.atomic():
        oportunidade = Oportunidade.objects.create(
            titulo=titulo[:255],
            lead=lead,
            cliente_id=lead.cliente_id,
            responsavel_id=lead.responsavel_id,
            empresa_id=lead.empresa_id,
            origem=lead.origem or '',
            valor_estimado=_dec(dados.get('valor_estimado')),
            probabilidade=int(dados.get('probabilidade') or 0),
            observacoes=(lead.observacoes or '').strip(),
        )
        # Reusa a sincronização existente (status do lead + históricos).
        from apps.crm.services.ciclo_comercial import (
            registrar_historico_oportunidade,
            sincronizar_criacao_oportunidade_no_crm,
        )

        sincronizar_criacao_oportunidade_no_crm(oportunidade, usuario=usuario)
        registrar_historico_oportunidade(
            oportunidade_id=oportunidade.pk,
            tipo=HistoricoOportunidade.Tipo.CRIADO,
            titulo='Oportunidade criada a partir do lead',
            descricao=f'Lead "{lead.nome}" convertido (origem: {lead.get_origem_display()}).',
            usuario=usuario,
            chave_idempotencia=f'opp:criado:{oportunidade.pk}',
            dados={'lead_id': lead.pk, 'origem': lead.origem},
        )
        registrar_conversao(
            tipo=ConversaoCrmComercial.Tipo.LEAD_OPORTUNIDADE,
            lead=lead,
            oportunidade=oportunidade,
            usuario=usuario,
            valor=oportunidade.valor_estimado,
            dados={'via': 'converter_lead'},
        )
    return oportunidade, True


def gerar_proposta_da_oportunidade(oportunidade: Oportunidade, *, usuario=None,
                                   request=None, dados: dict | None = None):
    """Oportunidade → proposta sem redigitar cliente/itens do escopo.

    Usa o ``PropostaSerializer`` (defaults comerciais, recálculo,
    histórico comercial e sincronização CRM existentes). Itens vêm do
    escopo da oportunidade; sem escopo, a proposta nasce vazia para o
    vendedor completar na tela da proposta.
    """
    from apps.comercial.serializers import PropostaSerializer
    from apps.comercial.vendedor_externo import vendedor_externo_do_usuario

    dados = dados or {}
    lead = oportunidade.lead if oportunidade.lead_id else None
    cliente_id = oportunidade.cliente_id or (lead.cliente_id if lead else None)
    hoje = timezone.localdate()
    validade_dias = dados.get('validade_dias') or 15

    itens = []
    for item in oportunidade.itens_escopo.select_related('produto').order_by('ordem', 'id'):
        # Preço estimado do escopo entra como preço manual da proposta
        # (modo 'sugerido' recalcularia pelo custo e zeraria o valor).
        itens.append({
            'produto_id': item.produto_id,
            'descricao_avulsa': '' if item.produto_id else (item.descricao_tecnica or ''),
            'quantidade': str(item.quantidade),
            'quantidade_negociada': str(item.quantidade),
            'valor_unitario': str(item.valor_unitario_estimado),
            'preco_por_unidade_negociada': str(item.valor_unitario_estimado),
            'modo_preco': 'manual',
            'preco_final': str(item.valor_unitario_estimado),
        })

    vendedor_ref_id = dados.get('vendedor_id')
    externo = vendedor_externo_do_usuario(usuario)
    if externo is not None:
        vendedor_ref_id = externo.pk
    elif not vendedor_ref_id and oportunidade.responsavel_id:
        vendedor = (
            oportunidade.responsavel.vendedores.filter(ativo=True).order_by('pk').first()
        )
        vendedor_ref_id = vendedor.pk if vendedor else None

    payload = {
        'data': hoje.isoformat(),
        'validade': (hoje + timedelta(days=int(validade_dias))).isoformat(),
        'validade_dias': int(validade_dias),
        'cliente_id': cliente_id,
        'cliente_avulso_nome': '' if cliente_id else (lead.nome if lead else oportunidade.titulo),
        'uf_destino_avulso': '' if cliente_id else ((lead.uf or '') if lead else ''),
        'oportunidade_id': oportunidade.pk,
        'empresa_emitente_id': oportunidade.empresa_id or (lead.empresa_id if lead else None),
        'vendedor_id': vendedor_ref_id,
        'observacoes_proposta': (
            f'Gerada da oportunidade "{oportunidade.titulo}"'
            + (f' (lead: {lead.nome}, origem: {lead.get_origem_display()})' if lead else '')
            + '.'
        ),
        'itens': itens,
    }
    # Empresa emitente vazia: deixa o serializer aplicar o padrão (e a
    # exigência de seleção quando há mais de uma empresa).
    if not payload['empresa_emitente_id']:
        payload.pop('empresa_emitente_id')
    if not payload['vendedor_id']:
        payload.pop('vendedor_id')

    serializer = PropostaSerializer(data=payload, context={'request': request})
    serializer.is_valid(raise_exception=True)
    proposta = serializer.save()
    # A sincronização do serializer já registra a conversão; garante o
    # registro mesmo se o caminho mudar (idempotente).
    registrar_conversao(
        tipo=ConversaoCrmComercial.Tipo.OPORTUNIDADE_PROPOSTA,
        lead=lead,
        oportunidade=oportunidade,
        proposta=proposta,
        usuario=usuario,
        valor=proposta.valor_total,
        dados={'via': 'gerar_proposta', 'itens_escopo': len(itens)},
    )
    return proposta


# ---------------------------------------------------------------------------
# Rastreabilidade e linha do tempo
# ---------------------------------------------------------------------------

def _resumo_nfe(nfe) -> dict:
    return {
        'id': nfe.pk,
        'numero': nfe.numero,
        'status': nfe.status,
        'data': nfe.data.isoformat() if nfe.data else None,
        'valor_total': float(_dec(nfe.valor_total)),
        'pedido_venda_id': nfe.pedido_venda_id,
    }


def rastreabilidade_oportunidade(oportunidade: Oportunidade) -> dict:
    """Cadeia completa lead → oportunidade → propostas → pedidos → NF-e."""
    from apps.fiscal.models import NFeSaida

    lead = oportunidade.lead if oportunidade.lead_id else None
    propostas = list(
        oportunidade.propostas.select_related('vendedor_ref', 'cliente')
        .prefetch_related('pedidos_gerados')
        .order_by('data', 'id')
    )
    pedido_ids = [pv.pk for p in propostas for pv in p.pedidos_gerados.all()]
    nfes_por_pedido: dict[int, list[dict]] = {}
    if pedido_ids:
        for nfe in NFeSaida.objects.filter(pedido_venda_id__in=pedido_ids).order_by('data', 'id'):
            nfes_por_pedido.setdefault(nfe.pedido_venda_id, []).append(_resumo_nfe(nfe))

    conversoes = list(
        ConversaoCrmComercial.objects.filter(oportunidade_id=oportunidade.pk)
        .select_related('usuario', 'proposta', 'pedido_venda')
        .order_by('criado_em', 'id')
    )
    return {
        'lead': None if lead is None else {
            'id': lead.pk,
            'nome': lead.nome,
            'status': lead.status,
            'origem': lead.origem,
            'origem_label': lead.get_origem_display(),
            'cliente_id': lead.cliente_id,
            'criado_em': lead.criado_em.isoformat() if lead.criado_em else None,
        },
        'oportunidade': {
            'id': oportunidade.pk,
            'titulo': oportunidade.titulo,
            'status': oportunidade.status,
            'etapa': oportunidade.etapa,
            'origem': oportunidade.origem_efetiva,
            'cliente_id': oportunidade.cliente_id,
            'valor_estimado': float(_dec(oportunidade.valor_estimado)),
            'criado_em': oportunidade.criado_em.isoformat() if oportunidade.criado_em else None,
        },
        'propostas': [
            {
                'id': p.pk,
                'numero': p.numero,
                'status': p.status,
                'data': p.data.isoformat() if p.data else None,
                'validade': p.validade.isoformat() if p.validade else None,
                'valor_total': float(_dec(p.valor_total)),
                'vendedor_nome': p.vendedor_ref.nome if p.vendedor_ref_id else (p.vendedor or ''),
                'pedidos': [
                    {
                        'id': pv.pk,
                        'numero': pv.numero,
                        'status': pv.status,
                        'data': pv.data.isoformat() if pv.data else None,
                        'valor_total': float(_dec(pv.valor_total)),
                        'nfes': nfes_por_pedido.get(pv.pk, []),
                    }
                    for pv in sorted(p.pedidos_gerados.all(), key=lambda x: x.pk)
                ],
            }
            for p in propostas
        ],
        'conversoes': [serializar_conversao(c) for c in conversoes],
    }


def serializar_conversao(conversao: ConversaoCrmComercial) -> dict:
    usuario_nome = ''
    if conversao.usuario_id and conversao.usuario:
        usuario_nome = (
            conversao.usuario.get_full_name().strip()
            or getattr(conversao.usuario, 'username', '')
        )
    return {
        'id': conversao.pk,
        'tipo': conversao.tipo,
        'tipo_label': conversao.get_tipo_display(),
        'empresa_id': conversao.empresa_id,
        'lead_id': conversao.lead_id,
        'lead_nome': conversao.lead.nome if conversao.lead_id and conversao.lead else '',
        'oportunidade_id': conversao.oportunidade_id,
        'oportunidade_titulo': (
            conversao.oportunidade.titulo
            if conversao.oportunidade_id and conversao.oportunidade else ''
        ),
        'proposta_id': conversao.proposta_id,
        'proposta_numero': (
            conversao.proposta.numero if conversao.proposta_id and conversao.proposta else ''
        ),
        'pedido_venda_id': conversao.pedido_venda_id,
        'pedido_venda_numero': (
            conversao.pedido_venda.numero
            if conversao.pedido_venda_id and conversao.pedido_venda else ''
        ),
        'origem_lead': conversao.origem_lead,
        'origem_lead_label': conversao.get_origem_lead_display() if conversao.origem_lead else '',
        'usuario_id': conversao.usuario_id,
        'usuario_nome': usuario_nome,
        'valor': float(_dec(conversao.valor)),
        'criado_em': conversao.criado_em.isoformat() if conversao.criado_em else None,
    }


def historico_unificado_cliente(cliente_id: int, *, limite: int = 100,
                                tipo: str = '') -> list[dict]:
    """Linha do tempo do cliente: CRM + propostas + pedidos + NF-e + conversões."""
    from apps.comercial.models import PedidoVenda, Proposta
    from apps.fiscal.models import NFeSaida

    eventos: list[dict] = []

    def adicionar(categoria, quando, titulo, descricao='', **refs):
        if quando is None:
            return
        eventos.append({
            'categoria': categoria,
            'quando': quando.isoformat() if hasattr(quando, 'isoformat') else str(quando),
            'titulo': titulo,
            'descricao': descricao or '',
            **refs,
        })

    for hist in (
        HistoricoLead.objects.filter(lead__cliente_id=cliente_id)
        .select_related('lead').order_by('-criado_em')[:limite]
    ):
        adicionar('CRM', hist.criado_em, hist.titulo, hist.descricao,
                  lead_id=hist.lead_id, lead_nome=hist.lead.nome if hist.lead else '')
    for hist in (
        HistoricoOportunidade.objects.filter(
            Q(oportunidade__cliente_id=cliente_id)
            | Q(oportunidade__lead__cliente_id=cliente_id),
        ).select_related('oportunidade').order_by('-criado_em')[:limite]
    ):
        adicionar('CRM', hist.criado_em, hist.titulo or hist.get_tipo_display(),
                  hist.descricao, oportunidade_id=hist.oportunidade_id,
                  oportunidade_titulo=hist.oportunidade.titulo if hist.oportunidade else '')
    for atv in (
        Atividade.objects.filter(
            Q(lead__cliente_id=cliente_id)
            | Q(oportunidade__cliente_id=cliente_id)
            | Q(oportunidade__lead__cliente_id=cliente_id)
            | Q(proposta__cliente_id=cliente_id),
        ).select_related('proposta', 'oportunidade', 'lead', 'responsavel')
        .order_by('-criado_em')[:limite]
    ):
        adicionar(
            'ATIVIDADE', atv.agendada_para or atv.criado_em,
            f'{atv.get_tipo_display()}: {atv.titulo}',
            atv.descricao or f'Status: {atv.get_status_display()}',
            atividade_id=atv.pk, status=atv.status,
            proposta_id=atv.proposta_id,
            proposta_numero=atv.proposta.numero if atv.proposta_id and atv.proposta else '',
            oportunidade_id=atv.oportunidade_id,
            responsavel_nome=atv.responsavel.nome if atv.responsavel_id and atv.responsavel else '',
        )
    for proposta in (
        Proposta.objects.filter(cliente_id=cliente_id)
        .select_related('oportunidade').order_by('-data', '-id')[:limite]
    ):
        quando = timezone.make_aware(
            timezone.datetime.combine(proposta.data, timezone.datetime.min.time())
        ) if proposta.data else None
        adicionar(
            'PROPOSTA', quando, f'Proposta {proposta.numero}',
            f'Status: {proposta.status or "—"} · Valor: R$ {_dec(proposta.valor_total)}',
            proposta_id=proposta.pk, proposta_numero=proposta.numero,
            oportunidade_id=proposta.oportunidade_id, status=proposta.status,
            valor=float(_dec(proposta.valor_total)),
        )
    for pedido in (
        PedidoVenda.objects.filter(cliente_id=cliente_id)
        .select_related('proposta').order_by('-data', '-id')[:limite]
    ):
        quando = timezone.make_aware(
            timezone.datetime.combine(pedido.data, timezone.datetime.min.time())
        ) if pedido.data else None
        adicionar(
            'PEDIDO', quando, f'Pedido de venda {pedido.numero}',
            (f'Da proposta {pedido.proposta.numero} · ' if pedido.proposta_id and pedido.proposta else '')
            + f'Status: {pedido.status or "—"} · Valor: R$ {_dec(pedido.valor_total)}',
            pedido_venda_id=pedido.pk, pedido_venda_numero=pedido.numero,
            proposta_id=pedido.proposta_id, status=pedido.status,
            valor=float(_dec(pedido.valor_total)),
        )
    for nfe in (
        NFeSaida.objects.filter(cliente_id=cliente_id)
        .select_related('pedido_venda').order_by('-data', '-id')[:limite]
    ):
        quando = timezone.make_aware(
            timezone.datetime.combine(nfe.data, timezone.datetime.min.time())
        ) if nfe.data else None
        adicionar(
            'NFE', quando, f'NF-e {nfe.numero}',
            f'Status: {nfe.status or "—"} · Valor: R$ {_dec(nfe.valor_total)}'
            + (f' · Pedido {nfe.pedido_venda.numero}' if nfe.pedido_venda_id and nfe.pedido_venda else ''),
            nfe_id=nfe.pk, nfe_numero=nfe.numero, status=nfe.status,
            pedido_venda_id=nfe.pedido_venda_id, valor=float(_dec(nfe.valor_total)),
        )
    for conversao in (
        ConversaoCrmComercial.objects.filter(
            Q(lead__cliente_id=cliente_id)
            | Q(oportunidade__cliente_id=cliente_id)
            | Q(proposta__cliente_id=cliente_id)
            | Q(pedido_venda__cliente_id=cliente_id),
        ).select_related('lead', 'oportunidade', 'proposta', 'pedido_venda', 'usuario')
        .order_by('-criado_em')[:limite]
    ):
        dados = serializar_conversao(conversao)
        adicionar(
            'CONVERSAO', conversao.criado_em, conversao.get_tipo_display(),
            (f'Origem: {dados["origem_lead_label"]}' if dados['origem_lead_label'] else '')
            + (f' · Por {dados["usuario_nome"]}' if dados['usuario_nome'] else ''),
            conversao_id=conversao.pk, tipo=conversao.tipo,
            oportunidade_id=conversao.oportunidade_id,
            proposta_id=conversao.proposta_id, proposta_numero=dados['proposta_numero'],
            pedido_venda_id=conversao.pedido_venda_id,
            pedido_venda_numero=dados['pedido_venda_numero'],
        )

    if tipo:
        eventos = [e for e in eventos if e['categoria'] == tipo.upper()]
    eventos.sort(key=lambda e: e['quando'], reverse=True)
    return eventos[:limite]
