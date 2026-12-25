"""Estoque avancado (Onda 2, Modulo 7): painel, disponivel e operacoes.

Le o saldo fisico existente (EstoqueCorrida) e cruza com parametro de
reposicao, reservas (pre-NF-e), compromissos de atendimento (NF-e),
curva ABC por valor em estoque, giro por saidas de NF-e e idade pela
data de recebimento da corrida. Nenhum saldo novo e criado aqui.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    AtendimentoEstoque,
    EstoqueCorrida,
    InventarioEstoque,
    ItemInventarioEstoque,
    ItemNFeSaida,
    MovimentacaoEstoqueManual,
    ParametroEstoqueProduto,
    ReservaEstoque,
    StatusInventarioEstoque,
    StatusReservaEstoque,
    TipoMovimentacaoEstoqueManual,
)

ZERO = Decimal('0')


def _dec(valor) -> Decimal:
    return Decimal(str(valor)) if valor is not None else ZERO


def _txt(valor: Decimal | None) -> str | None:
    if valor is None:
        return None
    return f'{_dec(valor):.3f}'


def _moeda(valor: Decimal) -> str:
    return f'{_dec(valor):.2f}'


def saldo_fisico_produto(produto_id: int) -> Decimal:
    # Quarentena (RMA, Modulo 10) nao e saldo vendavel: fora do disponivel.
    total = EstoqueCorrida.objects.filter(
        produto_id=produto_id, em_quarentena=False,
    ).aggregate(
        total=Sum('saldo'),
    )['total']
    return _dec(total)


def reservado_produto(produto_id: int, *, excluir_reserva_id: int | None = None) -> Decimal:
    qs = ReservaEstoque.objects.filter(
        produto_id=produto_id, status=StatusReservaEstoque.ATIVA,
    )
    if excluir_reserva_id:
        qs = qs.exclude(pk=excluir_reserva_id)
    return _dec(qs.aggregate(total=Sum('quantidade'))['total'])


def comprometido_atendimento_produto(produto_id: int) -> Decimal:
    """Compromisso antecipado de NF-e ainda nao baixado fisicamente."""
    total = ZERO
    linhas = AtendimentoEstoque.objects.filter(
        produto_id=produto_id,
        status__in=[AtendimentoEstoque.Status.PENDENTE, AtendimentoEstoque.Status.PARCIAL],
        estoque_fisico_aplicado=False,
    ).values_list('quantidade_comprometida', 'quantidade_atendida')
    for comprometida, atendida in linhas:
        total += max(_dec(comprometida) - _dec(atendida), ZERO)
    return total


def disponivel_produto(produto_id: int, *, excluir_reserva_id: int | None = None) -> dict:
    saldo = saldo_fisico_produto(produto_id)
    reservado = reservado_produto(produto_id, excluir_reserva_id=excluir_reserva_id)
    comprometido = comprometido_atendimento_produto(produto_id)
    return {
        'saldo_fisico': saldo,
        'reservado': reservado,
        'comprometido_atendimento': comprometido,
        'disponivel': saldo - reservado - comprometido,
    }


def validar_reserva(produto_id: int, quantidade: Decimal, *, excluir_reserva_id=None) -> dict:
    dados = disponivel_produto(produto_id, excluir_reserva_id=excluir_reserva_id)
    if quantidade > dados['disponivel']:
        raise ValidationError({
            'quantidade': (
                f'Reserva de {quantidade} acima do disponivel '
                f"({dados['disponivel']}: saldo {dados['saldo_fisico']}, "
                f"reservado {dados['reservado']}, "
                f"comprometido NF-e {dados['comprometido_atendimento']})."
            ),
        })
    return dados


def _saidas_por_produto(desde: date) -> dict[int, Decimal]:
    linhas = (
        ItemNFeSaida.objects.filter(
            nf__efeitos_autorizacao_aplicados_em__isnull=False,
            nf__data__gte=desde,
            quantidade__gt=0,
        )
        .values('produto_id')
        .annotate(total=Sum('quantidade'))
    )
    return {linha['produto_id']: _dec(linha['total']) for linha in linhas}


def montar_painel_estoque_avancado(*, empresa_id: int | None = None, hoje: date | None = None) -> dict:
    hoje = hoje or timezone.localdate()
    saldos = list(
        EstoqueCorrida.objects.select_related(
            'produto', 'produto__familia', 'corrida', 'empresa', 'deposito', 'localizacao',
        ).all()
    )
    parametros = {}
    if empresa_id:
        parametros = {
            p.produto_id: p
            for p in ParametroEstoqueProduto.objects.filter(
                empresa_id=empresa_id, ativo=True,
            ).select_related('deposito_padrao', 'localizacao_padrao')
        }
    reservas_ativas = list(
        ReservaEstoque.objects.filter(status=StatusReservaEstoque.ATIVA)
        .select_related('produto', 'pedido_venda', 'cliente')
    )
    if empresa_id:
        reservas_ativas = [
            r for r in reservas_ativas if r.empresa_id in (None, empresa_id)
        ]
    reservado_por_produto: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for reserva in reservas_ativas:
        reservado_por_produto[reserva.produto_id] += _dec(reserva.quantidade)

    saidas_90 = _saidas_por_produto(hoje - timedelta(days=90))
    saidas_365 = _saidas_por_produto(hoje - timedelta(days=365))

    por_produto: dict[int, dict] = {}
    por_deposito: dict[str, dict] = {}
    faixas_idade = {
        '0_90': {'rotulo': 'Até 90 dias', 'valor_custo': ZERO, 'produtos': set()},
        '91_180': {'rotulo': '91 a 180 dias', 'valor_custo': ZERO, 'produtos': set()},
        '181_365': {'rotulo': '181 a 365 dias', 'valor_custo': ZERO, 'produtos': set()},
        'acima_365': {'rotulo': 'Acima de 365 dias', 'valor_custo': ZERO, 'produtos': set()},
        'sem_data': {'rotulo': 'Sem data de recebimento', 'valor_custo': ZERO, 'produtos': set()},
    }
    idade_ponderada_soma = ZERO
    idade_ponderada_peso = ZERO

    for linha in saldos:
        produto = linha.produto
        saldo = _dec(linha.saldo)
        item = por_produto.setdefault(produto.id, {
            'produto': produto,
            'saldo': ZERO,
            'corridas': 0,
            'ultimo_recebimento': None,
        })
        item['saldo'] += saldo
        item['corridas'] += 1
        recebimento = linha.corrida.data_recebimento if linha.corrida_id else None
        if recebimento and (
            item['ultimo_recebimento'] is None or recebimento > item['ultimo_recebimento']
        ):
            item['ultimo_recebimento'] = recebimento

        deposito_nome = (
            f'{linha.deposito.codigo} — {linha.deposito.nome}'
            if linha.deposito_id else 'Sem depósito definido'
        )
        bucket = por_deposito.setdefault(deposito_nome, {
            'deposito_id': linha.deposito_id,
            'deposito': deposito_nome,
            'empresa_id': linha.empresa_id,
            'empresa': (
                linha.empresa.razao_social if linha.empresa_id else 'Empresa padrão (legado)'
            ),
            'linhas_saldo': 0,
            'produtos': set(),
            'valor_custo': ZERO,
            'localizacoes': set(),
        })
        bucket['linhas_saldo'] += 1
        bucket['produtos'].add(produto.id)
        if saldo > ZERO:
            bucket['valor_custo'] += saldo * _dec(produto.preco_custo)
        if linha.localizacao_id:
            bucket['localizacoes'].add(linha.localizacao.codigo)

        if saldo > ZERO:
            valor = saldo * _dec(produto.preco_custo)
            if recebimento:
                idade = max((hoje - recebimento).days, 0)
                idade_ponderada_soma += Decimal(idade) * valor
                idade_ponderada_peso += valor
                chave = (
                    '0_90' if idade <= 90 else
                    '91_180' if idade <= 180 else
                    '181_365' if idade <= 365 else 'acima_365'
                )
            else:
                chave = 'sem_data'
            faixas_idade[chave]['valor_custo'] += valor
            faixas_idade[chave]['produtos'].add(produto.id)

    produtos = []
    for produto_id, item in por_produto.items():
        produto = item['produto']
        saldo = item['saldo']
        parametro = parametros.get(produto_id)
        minimo = (
            _dec(parametro.estoque_minimo)
            if parametro is not None and parametro.estoque_minimo is not None
            else _dec(produto.estoque_minimo)
        )
        maximo = _dec(parametro.estoque_maximo) if parametro else ZERO
        ponto = _dec(parametro.ponto_pedido) if parametro else ZERO
        gatilho = ponto if ponto > ZERO else minimo
        reservado = reservado_por_produto.get(produto_id, ZERO)
        comprometido = comprometido_atendimento_produto(produto_id)
        disponivel = saldo - reservado - comprometido
        valor_custo = saldo * _dec(produto.preco_custo) if saldo > ZERO else ZERO
        saidas90 = saidas_90.get(produto_id, ZERO)
        giro_anual = None
        cobertura_dias = None
        if saldo > ZERO and saidas90 > ZERO:
            giro_anual = (saidas90 * Decimal('4')) / saldo
            cobertura_dias = int((saldo / (saidas90 / Decimal('90'))).to_integral_value())
        situacao = 'normal'
        if saldo < ZERO:
            situacao = 'saldo_negativo'
        elif gatilho > ZERO and disponivel <= gatilho:
            situacao = 'reposicao'
        elif maximo > ZERO and saldo > maximo:
            situacao = 'acima_maximo'
        elif saldo > ZERO and saidas_365.get(produto_id, ZERO) == ZERO:
            situacao = 'sem_giro'
        sugestao = ZERO
        if situacao == 'reposicao':
            alvo = maximo if maximo > ZERO else gatilho * 2
            sugestao = max(alvo - disponivel, ZERO)
            lote = _dec(parametro.lote_compra) if parametro else ZERO
            if lote > ZERO and sugestao > ZERO:
                multiplos = (sugestao / lote).to_integral_value(rounding=ROUND_CEILING)
                sugestao = multiplos * lote
        produtos.append({
            'produto_id': produto_id,
            'codigo': produto.codigo_completo or '',
            'descricao': produto.descricao,
            'unidade': (produto.get_unidade_estoque_efetiva() or produto.unidade or 'UN').upper(),
            'saldo_fisico': saldo,
            'reservado': reservado,
            'comprometido_atendimento': comprometido,
            'disponivel': disponivel,
            'estoque_minimo': minimo,
            'estoque_maximo': maximo,
            'ponto_pedido': ponto,
            'lead_time_dias': parametro.lead_time_dias if parametro else 0,
            'valor_custo': valor_custo,
            'valor_venda': saldo * _dec(produto.preco_venda) if saldo > ZERO else ZERO,
            'corridas': item['corridas'],
            'ultimo_recebimento': item['ultimo_recebimento'],
            'saidas_90_dias': saidas90,
            'giro_anual': giro_anual,
            'cobertura_dias': cobertura_dias,
            'situacao': situacao,
            'sugestao_compra': sugestao,
            'deposito_padrao': (
                f'{parametro.deposito_padrao.codigo} — {parametro.deposito_padrao.nome}'
                if parametro is not None and parametro.deposito_padrao_id else ''
            ),
            'localizacao_padrao': (
                parametro.localizacao_padrao.codigo
                if parametro is not None and parametro.localizacao_padrao_id else ''
            ),
        })

    # Curva ABC por valor em estoque (custo): A ate 80%, B ate 95%, C resto.
    com_valor = sorted(
        [p for p in produtos if p['valor_custo'] > ZERO],
        key=lambda p: p['valor_custo'], reverse=True,
    )
    total_valor = sum((p['valor_custo'] for p in com_valor), ZERO)
    acumulado = ZERO
    abc_resumo = {
        classe: {'classe': classe, 'produtos': 0, 'valor_custo': ZERO, 'participacao_pct': ZERO}
        for classe in ('A', 'B', 'C')
    }
    for produto in produtos:
        produto['classe_abc'] = 'C' if produto['valor_custo'] > ZERO else '—'
        produto['participacao_pct'] = ZERO
        produto['participacao_acumulada_pct'] = ZERO
    for produto in com_valor:
        participacao = (produto['valor_custo'] / total_valor * 100) if total_valor else ZERO
        acumulado += participacao
        classe = 'A' if acumulado - participacao < 80 else 'B' if acumulado - participacao < 95 else 'C'
        produto['classe_abc'] = classe
        produto['participacao_pct'] = participacao
        produto['participacao_acumulada_pct'] = acumulado
        abc_resumo[classe]['produtos'] += 1
        abc_resumo[classe]['valor_custo'] += produto['valor_custo']
        abc_resumo[classe]['participacao_pct'] += participacao

    inventarios_qs = InventarioEstoque.objects.all()
    if empresa_id:
        from django.db.models import Q

        inventarios_qs = inventarios_qs.filter(
            Q(empresa_id=empresa_id) | Q(empresa__isnull=True),
        )
    inventarios_abertos = inventarios_qs.filter(
        status__in=[StatusInventarioEstoque.ABERTO, StatusInventarioEstoque.EM_CONTAGEM],
    ).count()
    divergencias_abertas = ItemInventarioEstoque.objects.filter(
        inventario__status__in=[
            StatusInventarioEstoque.ABERTO, StatusInventarioEstoque.EM_CONTAGEM,
            StatusInventarioEstoque.CONCLUIDO,
        ],
        inventario__ajustes_aplicados_em__isnull=True,
        quantidade_contada__isnull=False,
    ).exclude(quantidade_contada=models_f_saldo_sistema()).count()

    kpis = {
        'valor_estoque_custo': _moeda(total_valor),
        'valor_estoque_venda': _moeda(sum((p['valor_venda'] for p in produtos), ZERO)),
        'produtos_com_saldo': sum(1 for p in produtos if p['saldo_fisico'] > ZERO),
        'linhas_saldo_corrida': len(saldos),
        'abaixo_ponto_pedido': sum(1 for p in produtos if p['situacao'] == 'reposicao'),
        'acima_maximo': sum(1 for p in produtos if p['situacao'] == 'acima_maximo'),
        'saldo_negativo': sum(1 for p in produtos if p['saldo_fisico'] < ZERO),
        'sem_giro_365_dias': sum(1 for p in produtos if p['situacao'] == 'sem_giro'),
        'reservas_ativas': len(reservas_ativas),
        'valor_reservado_custo': _moeda(sum(
            (_dec(r.quantidade) * _dec(r.produto.preco_custo) for r in reservas_ativas), ZERO,
        )),
        'inventarios_abertos': inventarios_abertos,
        'divergencias_pendentes': divergencias_abertas,
        'idade_media_ponderada_dias': (
            int((idade_ponderada_soma / idade_ponderada_peso).to_integral_value())
            if idade_ponderada_peso > ZERO else None
        ),
        'produtos_classe_a': abc_resumo['A']['produtos'],
    }

    def serializar_produto(p):
        return {
            'produto_id': p['produto_id'],
            'codigo': p['codigo'],
            'descricao': p['descricao'],
            'unidade': p['unidade'],
            'saldo_fisico': _txt(p['saldo_fisico']),
            'reservado': _txt(p['reservado']),
            'comprometido_atendimento': _txt(p['comprometido_atendimento']),
            'disponivel': _txt(p['disponivel']),
            'estoque_minimo': _txt(p['estoque_minimo']),
            'estoque_maximo': _txt(p['estoque_maximo']),
            'ponto_pedido': _txt(p['ponto_pedido']),
            'lead_time_dias': p['lead_time_dias'],
            'valor_custo': _moeda(p['valor_custo']),
            'classe_abc': p['classe_abc'],
            'participacao_pct': f"{p['participacao_pct']:.2f}",
            'participacao_acumulada_pct': f"{p['participacao_acumulada_pct']:.2f}",
            'corridas': p['corridas'],
            'ultimo_recebimento': (
                p['ultimo_recebimento'].isoformat() if p['ultimo_recebimento'] else None
            ),
            'saidas_90_dias': _txt(p['saidas_90_dias']),
            'giro_anual': f"{p['giro_anual']:.2f}" if p['giro_anual'] is not None else None,
            'cobertura_dias': p['cobertura_dias'],
            'situacao': p['situacao'],
            'sugestao_compra': _txt(p['sugestao_compra']),
            'deposito_padrao': p['deposito_padrao'],
            'localizacao_padrao': p['localizacao_padrao'],
        }

    alertas = sorted(
        [p for p in produtos if p['situacao'] in ('reposicao', 'saldo_negativo', 'acima_maximo')],
        key=lambda p: (p['situacao'] != 'saldo_negativo', p['disponivel'] - max(p['ponto_pedido'], p['estoque_minimo'])),
    )
    return {
        'empresa_id': empresa_id,
        'gerado_em': timezone.now().isoformat(),
        'kpis': kpis,
        'curva_abc_resumo': [
            {
                'classe': r['classe'],
                'produtos': r['produtos'],
                'valor_custo': _moeda(r['valor_custo']),
                'participacao_pct': f"{r['participacao_pct']:.2f}",
            }
            for r in abc_resumo.values()
        ],
        'idade_estoque': [
            {
                'faixa': chave,
                'rotulo': faixa['rotulo'],
                'valor_custo': _moeda(faixa['valor_custo']),
                'produtos': len(faixa['produtos']),
            }
            for chave, faixa in faixas_idade.items()
        ],
        'saldos_por_deposito': sorted(
            [
                {
                    'deposito_id': b['deposito_id'],
                    'deposito': b['deposito'],
                    'empresa_id': b['empresa_id'],
                    'empresa': b['empresa'],
                    'linhas_saldo': b['linhas_saldo'],
                    'produtos': len(b['produtos']),
                    'localizacoes': sorted(b['localizacoes'])[:8],
                    'valor_custo': _moeda(b['valor_custo']),
                }
                for b in por_deposito.values()
            ],
            key=lambda b: Decimal(b['valor_custo']), reverse=True,
        ),
        'alertas_reposicao': [serializar_produto(p) for p in alertas[:50]],
        'curva_abc': [serializar_produto(p) for p in com_valor[:100]],
        'sem_giro': [
            serializar_produto(p)
            for p in sorted(
                [p for p in produtos if p['situacao'] == 'sem_giro'],
                key=lambda p: p['valor_custo'], reverse=True,
            )[:50]
        ],
    }


def models_f_saldo_sistema():
    from django.db.models import F

    return F('saldo_sistema')


@transaction.atomic
def gerar_itens_inventario(inventario: InventarioEstoque, *, somente_com_saldo=True) -> int:
    """Snapshot dos saldos atuais como itens de contagem (idempotente)."""
    if inventario.status in (StatusInventarioEstoque.CONCLUIDO, StatusInventarioEstoque.CANCELADO):
        raise ValidationError({'status': 'Inventario encerrado nao gera itens.'})
    saldos = EstoqueCorrida.objects.select_related('produto', 'corrida', 'localizacao')
    if inventario.deposito_id:
        saldos = saldos.filter(deposito_id=inventario.deposito_id)
    if somente_com_saldo:
        saldos = saldos.exclude(saldo=ZERO)
    criados = 0
    for linha in saldos:
        _, created = ItemInventarioEstoque.objects.get_or_create(
            inventario=inventario,
            produto_id=linha.produto_id,
            corrida_id=linha.corrida_id,
            defaults={
                'localizacao_id': linha.localizacao_id,
                'saldo_sistema': linha.saldo,
            },
        )
        criados += int(created)
    if inventario.status == StatusInventarioEstoque.ABERTO and criados:
        inventario.status = StatusInventarioEstoque.EM_CONTAGEM
        inventario.save(update_fields=['status', 'atualizado_em'])
    return criados


@transaction.atomic
def concluir_inventario(inventario: InventarioEstoque) -> InventarioEstoque:
    if inventario.status == StatusInventarioEstoque.CANCELADO:
        raise ValidationError({'status': 'Inventario cancelado nao conclui.'})
    inventario.status = StatusInventarioEstoque.CONCLUIDO
    inventario.concluido_em = timezone.now()
    inventario.save(update_fields=['status', 'concluido_em', 'atualizado_em'])
    return inventario


@transaction.atomic
def aplicar_ajustes_inventario(inventario: InventarioEstoque, *, usuario=None) -> list:
    """Aplica divergencias contadas ao saldo fisico, com trilha manual."""
    if inventario.status != StatusInventarioEstoque.CONCLUIDO:
        raise ValidationError({'status': 'Conclua o inventario antes de aplicar ajustes.'})
    if inventario.ajustes_aplicados_em:
        raise ValidationError({'status': 'Ajustes deste inventario ja foram aplicados.'})
    movimentacoes = []
    itens = (
        inventario.itens.filter(quantidade_contada__isnull=False)
        .select_related('produto', 'corrida', 'localizacao')
    )
    for item in itens:
        divergencia = item.divergencia
        if not divergencia:
            continue
        if not item.corrida_id:
            raise ValidationError({
                'itens': (
                    f'Item do produto {item.produto_id} sem corrida nao ajusta '
                    'saldo fisico (saldo e por produto+corrida).'
                ),
            })
        estoque, _ = EstoqueCorrida.objects.select_for_update().get_or_create(
            produto_id=item.produto_id, corrida_id=item.corrida_id,
            defaults={'saldo': ZERO},
        )
        antes = _dec(estoque.saldo)
        estoque.saldo = _dec(item.quantidade_contada)
        if inventario.empresa_id and not estoque.empresa_id:
            estoque.empresa_id = inventario.empresa_id
        if inventario.deposito_id and not estoque.deposito_id:
            estoque.deposito_id = inventario.deposito_id
        if item.localizacao_id and not estoque.localizacao_id:
            estoque.localizacao_id = item.localizacao_id
        estoque.save()
        movimentacoes.append(MovimentacaoEstoqueManual.objects.create(
            empresa_id=inventario.empresa_id,
            produto_id=item.produto_id,
            corrida_id=item.corrida_id,
            deposito_id=estoque.deposito_id,
            localizacao_id=estoque.localizacao_id,
            inventario=inventario,
            tipo=TipoMovimentacaoEstoqueManual.AJUSTE_INVENTARIO,
            quantidade_assinada=divergencia,
            saldo_antes=antes,
            saldo_depois=estoque.saldo,
            motivo=f'Ajuste do inventario #{inventario.pk} — {inventario.titulo}',
            criado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
        ))
    inventario.ajustes_aplicados_em = timezone.now()
    inventario.ajustes_aplicados_por = (
        usuario if getattr(usuario, 'is_authenticated', False) else None
    )
    inventario.save(update_fields=[
        'ajustes_aplicados_em', 'ajustes_aplicados_por', 'atualizado_em',
    ])
    return movimentacoes


@transaction.atomic
def registrar_movimentacao_manual(
    *, produto_id: int, corrida_id: int | None, tipo: str,
    quantidade: Decimal, motivo: str = '', empresa_id=None,
    deposito_id=None, localizacao_id=None, usuario=None,
) -> MovimentacaoEstoqueManual:
    """Entrada/saida manual ou transferencia de atribuicao, com trilha."""
    if tipo not in TipoMovimentacaoEstoqueManual.values:
        raise ValidationError({'tipo': 'Tipo de movimentacao invalido.'})
    if tipo == TipoMovimentacaoEstoqueManual.AJUSTE_INVENTARIO:
        raise ValidationError({'tipo': 'Ajuste de inventario nasce do inventario.'})
    if not corrida_id:
        raise ValidationError({'corrida': 'Informe a corrida: o saldo fisico e por produto+corrida.'})
    estoque, _ = EstoqueCorrida.objects.select_for_update().get_or_create(
        produto_id=produto_id, corrida_id=corrida_id, defaults={'saldo': ZERO},
    )
    antes = _dec(estoque.saldo)
    if tipo == TipoMovimentacaoEstoqueManual.ENTRADA_MANUAL:
        if quantidade <= ZERO:
            raise ValidationError({'quantidade': 'Entrada manual exige quantidade positiva.'})
        assinada = quantidade
        estoque.saldo = antes + quantidade
    elif tipo == TipoMovimentacaoEstoqueManual.SAIDA_MANUAL:
        if quantidade <= ZERO:
            raise ValidationError({'quantidade': 'Saida manual exige quantidade positiva.'})
        assinada = -quantidade
        estoque.saldo = antes - quantidade
    else:  # TRANSFERENCIA: muda atribuicao, nao o saldo do produto.
        assinada = ZERO
    if empresa_id:
        estoque.empresa_id = empresa_id
    if deposito_id is not None:
        estoque.deposito_id = deposito_id
    if localizacao_id is not None:
        estoque.localizacao_id = localizacao_id
    estoque.save()
    return MovimentacaoEstoqueManual.objects.create(
        empresa_id=empresa_id or estoque.empresa_id,
        produto_id=produto_id,
        corrida_id=corrida_id,
        deposito_id=estoque.deposito_id,
        localizacao_id=estoque.localizacao_id,
        tipo=tipo,
        quantidade_assinada=assinada,
        saldo_antes=antes,
        saldo_depois=_dec(estoque.saldo),
        motivo=motivo,
        criado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
    )


def expirar_reservas_vencidas(*, hoje: date | None = None) -> int:
    hoje = hoje or timezone.localdate()
    return ReservaEstoque.objects.filter(
        status=StatusReservaEstoque.ATIVA, validade__lt=hoje,
    ).update(status=StatusReservaEstoque.EXPIRADA, encerrado_em=timezone.now())
