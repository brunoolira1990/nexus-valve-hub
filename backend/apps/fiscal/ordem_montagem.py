"""Ordem de Montagem (Onda 2, Modulo 9): servico de execucao.

Constroi sobre o que ja existia, sem duplicar:
- BOM/receita: ``produtos.ProdutoComposicao`` + itens (cadastro que
  "nao executa estoque"); a ordem snapshotta os componentes.
- Reserva: ``ReservaEstoque`` (M7) — nao baixa, reduz o disponivel.
- Saldo fisico: ``EstoqueCorrida`` (produto+corrida); baixa FIFO por
  data de recebimento da corrida, nunca deixando saldo negativo.
- Trilha: ``MovimentacaoEstoqueManual`` (BAIXA_MONTAGEM /
  ENTRADA_MONTAGEM) vinculada a ordem — entra no kardex (AJUSTE).
- Produto montado entra numa corrida propria da ordem
  (``OM-<numero>``), com fornecedor interno de montagem, para manter a
  rastreabilidade corrida a corrida dos componentes baixados.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .estoque_avancado import disponivel_produto
from .models import (
    ApontamentoMontagem,
    EstoqueCorrida,
    ItemOrdemMontagem,
    MovimentacaoEstoqueManual,
    NFeSaida,
    OrdemMontagem,
    OrigemOrdemMontagem,
    ReservaEstoque,
    StatusOrdemMontagem,
    StatusReservaEstoque,
    TipoApontamentoMontagem,
    TipoMovimentacaoEstoqueManual,
)

ZERO = Decimal('0')
QTD = Decimal('0.001')
MOEDA = Decimal('0.01')
CUSTO_UNIT = Decimal('0.0001')


def _dec(valor) -> Decimal:
    if valor is None or valor == '':
        return ZERO
    return Decimal(str(valor))


def _qtd(valor) -> Decimal:
    return _dec(valor).quantize(QTD, rounding=ROUND_HALF_UP)


def _moeda(valor) -> Decimal:
    return _dec(valor).quantize(MOEDA, rounding=ROUND_HALF_UP)


def _usuario_ou_none(usuario):
    return usuario if getattr(usuario, 'is_authenticated', False) else None


def gerar_numero_ordem(*, hoje=None) -> str:
    """OM-AAAA-NNNN sequencial no ano (unique no banco e a trava final)."""
    hoje = hoje or timezone.localdate()
    prefixo = f'OM-{hoje.year}-'
    ultimo = (
        OrdemMontagem.objects.filter(numero__startswith=prefixo)
        .order_by('-numero')
        .values_list('numero', flat=True)
        .first()
    )
    sequencia = 1
    if ultimo:
        try:
            sequencia = int(ultimo.rsplit('-', 1)[-1]) + 1
        except (ValueError, IndexError):
            sequencia = OrdemMontagem.objects.filter(
                numero__startswith=prefixo,
            ).count() + 1
    return f'{prefixo}{sequencia:04d}'


def _composicao_padrao(produto_final_id: int):
    from apps.produtos.models import ProdutoComposicao

    return (
        ProdutoComposicao.objects.filter(produto_final_id=produto_final_id, ativo=True)
        .order_by('-padrao', 'id')
        .prefetch_related('itens__componente_produto')
        .first()
    )


def _necessaria(quantidade_planejada, por_unidade, perda_percentual) -> Decimal:
    base = _dec(quantidade_planejada) * _dec(por_unidade)
    perda = _dec(perda_percentual)
    if perda > ZERO:
        base = base * (Decimal('1') + perda / Decimal('100'))
    return _qtd(base)


@transaction.atomic
def criar_ordem_montagem(
    *,
    produto_final_id: int,
    quantidade_planejada,
    empresa_id=None,
    composicao_id=None,
    componentes_manuais=None,
    pedido_venda_id=None,
    item_pedido_venda_id=None,
    cliente_id=None,
    deposito_id=None,
    localizacao_id=None,
    responsavel: str = '',
    data_prevista=None,
    observacao: str = '',
    usuario=None,
) -> OrdemMontagem:
    """Cria a ordem snapshotando a BOM (ou a lista manual de componentes)."""
    from apps.produtos.models import Produto, ProdutoComposicao

    quantidade = _qtd(quantidade_planejada)
    if quantidade <= ZERO:
        raise ValidationError({
            'quantidade_planejada': 'Quantidade planejada deve ser positiva.',
        })
    produto_final = Produto.objects.filter(pk=produto_final_id).first()
    if produto_final is None:
        raise ValidationError({'produto_final': 'Produto final nao encontrado.'})

    pedido = None
    item_pedido = None
    if item_pedido_venda_id:
        from apps.comercial.models import ItemPedidoVenda

        item_pedido = (
            ItemPedidoVenda.objects.select_related('pedido', 'pedido__cliente')
            .filter(pk=item_pedido_venda_id)
            .first()
        )
        if item_pedido is None:
            raise ValidationError({'item_pedido_venda': 'Item do pedido nao encontrado.'})
        if item_pedido.produto_id != produto_final.id:
            raise ValidationError({
                'item_pedido_venda': 'Item do pedido e de outro produto.',
            })
        pedido = item_pedido.pedido
    elif pedido_venda_id:
        from apps.comercial.models import PedidoVenda

        pedido = (
            PedidoVenda.objects.select_related('cliente')
            .filter(pk=pedido_venda_id)
            .first()
        )
        if pedido is None:
            raise ValidationError({'pedido_venda': 'Pedido de venda nao encontrado.'})
    if pedido is not None:
        if not cliente_id:
            cliente_id = pedido.cliente_id
        if not empresa_id and pedido.empresa_emitente_id:
            empresa_id = pedido.empresa_emitente_id

    composicao = None
    linhas = []  # (componente_id, por_unidade, perda, obrigatorio, composicao_item_id)
    if componentes_manuais:
        vistos = set()
        for linha in componentes_manuais:
            componente_id = linha.get('componente_produto') or linha.get('componente_produto_id')
            if not componente_id:
                raise ValidationError({'componentes': 'Informe o componente.'})
            componente_id = int(componente_id)
            if componente_id == produto_final.id:
                raise ValidationError({
                    'componentes': 'Produto final nao pode ser componente dele mesmo.',
                })
            if componente_id in vistos:
                raise ValidationError({'componentes': 'Componente repetido na lista.'})
            vistos.add(componente_id)
            por_unidade = _dec(linha.get('quantidade_por_unidade') or '1')
            if por_unidade <= ZERO:
                raise ValidationError({
                    'componentes': 'Quantidade por unidade deve ser positiva.',
                })
            linhas.append((
                componente_id, por_unidade, linha.get('perda_percentual'),
                bool(linha.get('obrigatorio', True)), None,
            ))
    else:
        if composicao_id:
            composicao = (
                ProdutoComposicao.objects.prefetch_related('itens__componente_produto')
                .filter(pk=composicao_id, ativo=True)
                .first()
            )
            if composicao is None:
                raise ValidationError({'composicao': 'Composicao nao encontrada ou inativa.'})
            if composicao.produto_final_id != produto_final.id:
                raise ValidationError({
                    'composicao': 'Composicao e de outro produto final.',
                })
        else:
            composicao = _composicao_padrao(produto_final.id)
        if composicao is None:
            raise ValidationError({
                'composicao': (
                    'Produto sem composicao (BOM) ativa. Cadastre a composicao '
                    'no produto ou informe os componentes manualmente.'
                ),
            })
        for item in composicao.itens.all():
            linhas.append((
                item.componente_produto_id,
                _dec(item.quantidade_por_unidade_final),
                item.perda_percentual,
                item.obrigatorio,
                item.id,
            ))
        if not linhas:
            raise ValidationError({'composicao': 'Composicao sem componentes.'})

    ordem = OrdemMontagem.objects.create(
        numero=gerar_numero_ordem(),
        empresa_id=empresa_id,
        produto_final_id=produto_final.id,
        composicao_id=composicao.id if composicao else None,
        origem=(
            OrigemOrdemMontagem.PEDIDO_VENDA if pedido is not None
            else OrigemOrdemMontagem.AVULSA
        ),
        pedido_venda_id=pedido.id if pedido else None,
        item_pedido_venda_id=item_pedido.id if item_pedido else None,
        cliente_id=cliente_id,
        deposito_id=deposito_id,
        localizacao_id=localizacao_id,
        quantidade_planejada=quantidade,
        responsavel=(responsavel or '').strip(),
        data_prevista=data_prevista or None,
        observacao=(observacao or '').strip(),
        criado_por=_usuario_ou_none(usuario),
    )
    custos = dict(
        Produto.objects.filter(pk__in=[linha[0] for linha in linhas])
        .values_list('id', 'preco_custo')
    )
    ItemOrdemMontagem.objects.bulk_create([
        ItemOrdemMontagem(
            ordem=ordem,
            componente_produto_id=componente_id,
            composicao_item_id=composicao_item_id,
            quantidade_por_unidade=por_unidade,
            perda_percentual=perda,
            quantidade_necessaria=_necessaria(quantidade, por_unidade, perda),
            custo_unitario_snapshot=_dec(custos.get(componente_id)).quantize(CUSTO_UNIT),
            obrigatorio=obrigatorio,
        )
        for componente_id, por_unidade, perda, obrigatorio, composicao_item_id in linhas
    ])
    return ordem


@transaction.atomic
def criar_ordem_de_item_pedido(
    *, item_pedido_venda_id: int, quantidade=None, empresa_id=None,
    deposito_id=None, responsavel: str = '', data_prevista=None, usuario=None,
) -> OrdemMontagem:
    """Ordem direto do item do pedido: herda produto, qtd, cliente, empresa."""
    from apps.comercial.models import ItemPedidoVenda

    item = (
        ItemPedidoVenda.objects.select_related('pedido')
        .filter(pk=item_pedido_venda_id)
        .first()
    )
    if item is None:
        raise ValidationError({'item_pedido_venda': 'Item do pedido nao encontrado.'})
    quantidade_planejada = _qtd(quantidade) if quantidade else _qtd(item.quantidade)
    return criar_ordem_montagem(
        produto_final_id=item.produto_id,
        quantidade_planejada=quantidade_planejada,
        empresa_id=empresa_id,
        item_pedido_venda_id=item.id,
        deposito_id=deposito_id,
        responsavel=responsavel,
        data_prevista=data_prevista or item.pedido.prazo_entrega,
        usuario=usuario,
    )


def analise_componentes(ordem: OrdemMontagem) -> list[dict]:
    """Necessario x disponivel por componente (sem reservar nada)."""
    analise = []
    for item in ordem.componentes.select_related('componente_produto', 'reserva'):
        dados = disponivel_produto(item.componente_produto_id)
        # A propria reserva da ordem nao e falta: ela ja segura o saldo.
        reserva_propria = ZERO
        if item.reserva_id and item.reserva.status == StatusReservaEstoque.ATIVA:
            reserva_propria = _dec(item.reserva.quantidade)
        disponivel_para_ordem = dados['disponivel'] + reserva_propria
        faltante = item.quantidade_faltante_baixar - disponivel_para_ordem
        analise.append({
            'item_id': item.id,
            'componente_produto_id': item.componente_produto_id,
            'codigo': item.componente_produto.codigo_completo or '',
            'descricao': item.componente_produto.descricao,
            'quantidade_necessaria': f'{item.quantidade_necessaria:.3f}',
            'quantidade_baixada': f'{item.quantidade_baixada:.3f}',
            'quantidade_reservada': f'{item.quantidade_reservada:.3f}',
            'saldo_fisico': f"{dados['saldo_fisico']:.3f}",
            'reservado_outros': f"{dados['reservado'] - reserva_propria:.3f}",
            'comprometido_atendimento': f"{dados['comprometido_atendimento']:.3f}",
            'disponivel': f'{disponivel_para_ordem:.3f}',
            'faltante': f'{max(faltante, ZERO):.3f}',
            'atende': faltante <= ZERO,
        })
    return analise


@transaction.atomic
def reservar_componentes(ordem: OrdemMontagem, *, usuario=None) -> OrdemMontagem:
    """Reserva todos os componentes (tudo ou nada) via ReservaEstoque."""
    if ordem.status in (StatusOrdemMontagem.CONCLUIDA, StatusOrdemMontagem.CANCELADA):
        raise ValidationError({'status': 'Ordem encerrada nao reserva componentes.'})
    analise = {linha['item_id']: linha for linha in analise_componentes(ordem)}
    faltas = [linha for linha in analise.values() if not linha['atende']]
    if faltas:
        detalhe = '; '.join(
            f"{linha['codigo'] or linha['descricao']}: falta {linha['faltante']}"
            for linha in faltas
        )
        raise ValidationError({
            'componentes': f'Saldo disponivel insuficiente para reservar — {detalhe}.',
        })
    validade = ordem.data_prevista or (timezone.localdate() + timedelta(days=30))
    for item in ordem.componentes.select_related('reserva'):
        a_reservar = item.quantidade_faltante_baixar
        if a_reservar <= ZERO:
            continue
        if item.reserva_id and item.reserva.status == StatusReservaEstoque.ATIVA:
            if _dec(item.reserva.quantidade) >= a_reservar:
                item.quantidade_reservada = _dec(item.reserva.quantidade)
                item.save(update_fields=['quantidade_reservada', 'atualizado_em'])
                continue
            item.reserva.quantidade = a_reservar
            item.reserva.validade = validade
            item.reserva.save(update_fields=['quantidade', 'validade', 'atualizado_em'])
        else:
            item.reserva = ReservaEstoque.objects.create(
                empresa_id=ordem.empresa_id,
                produto_id=item.componente_produto_id,
                deposito_id=ordem.deposito_id,
                pedido_venda_id=ordem.pedido_venda_id,
                item_pedido_venda_id=ordem.item_pedido_venda_id,
                cliente_id=ordem.cliente_id,
                ordem_montagem=ordem,
                quantidade=a_reservar,
                status=StatusReservaEstoque.ATIVA,
                validade=validade,
                observacao=f'Reserva de componente da {ordem.numero}',
                criado_por=_usuario_ou_none(usuario),
            )
        item.quantidade_reservada = a_reservar
        item.save(update_fields=['reserva', 'quantidade_reservada', 'atualizado_em'])
    return ordem


@transaction.atomic
def iniciar_montagem(ordem: OrdemMontagem, *, responsavel: str = '', usuario=None):
    if ordem.status != StatusOrdemMontagem.ABERTA:
        raise ValidationError({'status': 'Somente ordem aberta pode iniciar a montagem.'})
    ordem.status = StatusOrdemMontagem.EM_MONTAGEM
    ordem.iniciada_em = timezone.now()
    if responsavel.strip():
        ordem.responsavel = responsavel.strip()
    ordem.save(update_fields=['status', 'iniciada_em', 'responsavel', 'atualizado_em'])
    ApontamentoMontagem.objects.create(
        ordem=ordem,
        tipo=TipoApontamentoMontagem.INICIO,
        responsavel=ordem.responsavel,
        registrado_por=_usuario_ou_none(usuario),
    )
    return ordem


def apontar_montagem(
    ordem: OrdemMontagem, *, responsavel: str = '', observacao: str = '',
    quantidade_produzida=None, usuario=None,
):
    if ordem.status in (StatusOrdemMontagem.CONCLUIDA, StatusOrdemMontagem.CANCELADA):
        raise ValidationError({'status': 'Ordem encerrada nao recebe apontamento.'})
    return ApontamentoMontagem.objects.create(
        ordem=ordem,
        tipo=TipoApontamentoMontagem.REGISTRO,
        responsavel=(responsavel or ordem.responsavel or '').strip(),
        quantidade_produzida=(
            _qtd(quantidade_produzida) if quantidade_produzida not in (None, '') else None
        ),
        observacao=(observacao or '').strip(),
        registrado_por=_usuario_ou_none(usuario),
    )


def _fornecedor_montagem_interna(ordem: OrdemMontagem):
    """Fornecedor interno para a corrida do produto montado.

    A corrida exige fornecedor; o montado nao vem de fornecedor, entao
    usa um cadastro interno unico (criado sob demanda), rastreavel pelo
    nome. Nao mistura com fornecedor real de compra.
    """
    from apps.cadastros.models import Fornecedor

    existente = Fornecedor.objects.filter(
        razao_social='MONTAGEM INTERNA NEXUS',
    ).first()
    if existente is not None:
        return existente
    cnpj = ''
    if ordem.empresa_id and ordem.empresa and ordem.empresa.cnpj:
        cnpj = ordem.empresa.cnpj
    if cnpj and Fornecedor.objects.filter(cnpj=cnpj).exists():
        # CNPJ da empresa ja cadastrado como fornecedor: reaproveita.
        return Fornecedor.objects.filter(cnpj=cnpj).first()
    if not cnpj or Fornecedor.objects.filter(cnpj=cnpj).exists():
        cnpj = '00.000.000/0001-00'
    fornecedor, _ = Fornecedor.objects.get_or_create(
        cnpj=cnpj,
        defaults={
            'razao_social': 'MONTAGEM INTERNA NEXUS',
            'nome_fantasia': 'Montagem interna', 'uf': 'SP',
        },
    )
    return fornecedor


def _corrida_produto_montado(ordem: OrdemMontagem):
    from apps.corridas.models import Corrida

    if ordem.corrida_produto_montado_id:
        return ordem.corrida_produto_montado
    corrida, _ = Corrida.objects.get_or_create(
        numero=ordem.numero,
        produto_id=ordem.produto_final_id,
        defaults={
            'fornecedor': _fornecedor_montagem_interna(ordem),
            'data_recebimento': timezone.localdate(),
            'nf_entrada': '',
        },
    )
    ordem.corrida_produto_montado = corrida
    ordem.save(update_fields=['corrida_produto_montado', 'atualizado_em'])
    return corrida


def _baixar_componente(ordem, item, quantidade_baixa, usuario) -> Decimal:
    """Baixa FIFO por corrida; erro se o saldo fisico nao cobre."""
    restante = quantidade_baixa
    saldos = list(
        EstoqueCorrida.objects.select_for_update()
        .filter(produto_id=item.componente_produto_id, saldo__gt=ZERO, em_quarentena=False)
        .select_related('corrida')
        .order_by('corrida__data_recebimento', 'corrida_id', 'id')
    )
    saldo_total = sum((_dec(linha.saldo) for linha in saldos), ZERO)
    if saldo_total < quantidade_baixa:
        codigo = item.componente_produto.codigo_completo or item.componente_produto.descricao
        raise ValidationError({
            'componentes': (
                f'Saldo fisico insuficiente do componente {codigo}: '
                f'precisa baixar {quantidade_baixa:.3f}, saldo {saldo_total:.3f}.'
            ),
        })
    for linha in saldos:
        if restante <= ZERO:
            break
        baixar = min(_dec(linha.saldo), restante)
        antes = _dec(linha.saldo)
        linha.saldo = antes - baixar
        linha.save(update_fields=['saldo'])
        MovimentacaoEstoqueManual.objects.create(
            empresa_id=ordem.empresa_id or linha.empresa_id,
            produto_id=item.componente_produto_id,
            corrida_id=linha.corrida_id,
            deposito_id=linha.deposito_id or ordem.deposito_id,
            localizacao_id=linha.localizacao_id or ordem.localizacao_id,
            ordem_montagem=ordem,
            tipo=TipoMovimentacaoEstoqueManual.BAIXA_MONTAGEM,
            quantidade_assinada=-baixar,
            saldo_antes=antes,
            saldo_depois=_dec(linha.saldo),
            motivo=f'Baixa de componente da {ordem.numero}',
            criado_por=_usuario_ou_none(usuario),
        )
        restante -= baixar
    return quantidade_baixa


def _consumir_reserva(item, quantidade_baixa) -> None:
    if not item.reserva_id or item.reserva.status != StatusReservaEstoque.ATIVA:
        return
    reserva = item.reserva
    restante = _dec(reserva.quantidade) - quantidade_baixa
    if restante <= ZERO:
        reserva.quantidade = max(_dec(reserva.quantidade), quantidade_baixa)
        reserva.status = StatusReservaEstoque.CONSUMIDA
        reserva.encerrado_em = timezone.now()
        reserva.save(update_fields=['quantidade', 'status', 'encerrado_em', 'atualizado_em'])
        item.quantidade_reservada = ZERO
    else:
        reserva.quantidade = restante
        reserva.save(update_fields=['quantidade', 'atualizado_em'])
        item.quantidade_reservada = restante


@transaction.atomic
def concluir_montagem(
    ordem: OrdemMontagem, *, quantidade_produzida=None, custo_mao_obra=None,
    custo_outros=None, responsavel: str = '', observacao: str = '', usuario=None,
) -> OrdemMontagem:
    """Conclui (total ou parcial): baixa componentes e entra o montado.

    Sem ``quantidade_produzida``, conclui o restante planejado. Com
    quantidade menor, e conclusao parcial: baixa proporcional, entra o
    produzido e a ordem segue EM_MONTAGEM ate completar o planejado.
    """
    if ordem.status == StatusOrdemMontagem.ABERTA:
        raise ValidationError({
            'status': 'Inicie a montagem antes de concluir (apontamento de inicio).',
        })
    if ordem.status in (StatusOrdemMontagem.CONCLUIDA, StatusOrdemMontagem.CANCELADA):
        raise ValidationError({'status': 'Ordem encerrada nao conclui de novo.'})
    restante_planejado = ordem.quantidade_restante
    produzido_agora = (
        _qtd(quantidade_produzida)
        if quantidade_produzida not in (None, '')
        else restante_planejado
    )
    if produzido_agora <= ZERO:
        raise ValidationError({
            'quantidade_produzida': 'Quantidade produzida deve ser positiva.',
        })
    if produzido_agora > restante_planejado:
        raise ValidationError({
            'quantidade_produzida': (
                f'Produzido ({produzido_agora:.3f}) acima do restante '
                f'planejado ({restante_planejado:.3f}).'
            ),
        })
    proporcao = produzido_agora / _dec(ordem.quantidade_planejada)

    custo_componentes_agora = ZERO
    for item in ordem.componentes.select_related('componente_produto', 'reserva'):
        # Baixa proporcional ao produzido; na conclusao final fecha o
        # necessario exato (sem residuo de arredondamento).
        if produzido_agora == restante_planejado:
            baixa = item.quantidade_faltante_baixar
        else:
            baixa = min(
                _qtd(item.quantidade_necessaria * proporcao),
                item.quantidade_faltante_baixar,
            )
        if baixa > ZERO:
            _baixar_componente(ordem, item, baixa, usuario)
            _consumir_reserva(item, baixa)
            item.quantidade_baixada = _dec(item.quantidade_baixada) + baixa
            custo_componentes_agora += baixa * _dec(item.custo_unitario_snapshot)
        item.save(update_fields=[
            'quantidade_baixada', 'quantidade_reservada', 'atualizado_em',
        ])

    corrida = _corrida_produto_montado(ordem)
    estoque, _ = EstoqueCorrida.objects.select_for_update().get_or_create(
        produto_id=ordem.produto_final_id, corrida_id=corrida.id,
        defaults={'saldo': ZERO},
    )
    antes = _dec(estoque.saldo)
    estoque.saldo = antes + produzido_agora
    if ordem.empresa_id and not estoque.empresa_id:
        estoque.empresa_id = ordem.empresa_id
    if ordem.deposito_id and not estoque.deposito_id:
        estoque.deposito_id = ordem.deposito_id
    if ordem.localizacao_id and not estoque.localizacao_id:
        estoque.localizacao_id = ordem.localizacao_id
    estoque.save()
    MovimentacaoEstoqueManual.objects.create(
        empresa_id=ordem.empresa_id,
        produto_id=ordem.produto_final_id,
        corrida_id=corrida.id,
        deposito_id=estoque.deposito_id,
        localizacao_id=estoque.localizacao_id,
        ordem_montagem=ordem,
        tipo=TipoMovimentacaoEstoqueManual.ENTRADA_MONTAGEM,
        quantidade_assinada=produzido_agora,
        saldo_antes=antes,
        saldo_depois=_dec(estoque.saldo),
        motivo=f'Entrada do produto montado da {ordem.numero}',
        criado_por=_usuario_ou_none(usuario),
    )

    ordem.quantidade_produzida = _dec(ordem.quantidade_produzida) + produzido_agora
    ordem.custo_componentes = _moeda(
        _dec(ordem.custo_componentes) + custo_componentes_agora,
    )
    ordem.custo_mao_obra = _moeda(_dec(ordem.custo_mao_obra) + _dec(custo_mao_obra))
    ordem.custo_outros = _moeda(_dec(ordem.custo_outros) + _dec(custo_outros))
    ordem.custo_total = _moeda(
        ordem.custo_componentes + ordem.custo_mao_obra + ordem.custo_outros,
    )
    if ordem.quantidade_produzida > ZERO:
        ordem.custo_unitario_montado = (
            ordem.custo_total / ordem.quantidade_produzida
        ).quantize(CUSTO_UNIT, rounding=ROUND_HALF_UP)
    if responsavel.strip():
        ordem.responsavel = responsavel.strip()
    completa = ordem.quantidade_produzida >= _dec(ordem.quantidade_planejada)
    if completa:
        ordem.status = StatusOrdemMontagem.CONCLUIDA
        ordem.concluida_em = timezone.now()
    ordem.save()
    ApontamentoMontagem.objects.create(
        ordem=ordem,
        tipo=(
            TipoApontamentoMontagem.CONCLUSAO if completa
            else TipoApontamentoMontagem.CONCLUSAO_PARCIAL
        ),
        responsavel=ordem.responsavel,
        quantidade_produzida=produzido_agora,
        observacao=(observacao or '').strip(),
        registrado_por=_usuario_ou_none(usuario),
    )
    return ordem


@transaction.atomic
def cancelar_ordem(ordem: OrdemMontagem, *, motivo: str = '', usuario=None):
    if ordem.status in (StatusOrdemMontagem.CONCLUIDA, StatusOrdemMontagem.CANCELADA):
        raise ValidationError({'status': 'Ordem encerrada nao cancela.'})
    for item in ordem.componentes.select_related('reserva'):
        if item.reserva_id and item.reserva.status == StatusReservaEstoque.ATIVA:
            item.reserva.status = StatusReservaEstoque.CANCELADA
            item.reserva.encerrado_em = timezone.now()
            item.reserva.save(update_fields=['status', 'encerrado_em', 'atualizado_em'])
        if item.quantidade_reservada:
            item.quantidade_reservada = ZERO
            item.save(update_fields=['quantidade_reservada', 'atualizado_em'])
    ordem.status = StatusOrdemMontagem.CANCELADA
    ordem.cancelada_em = timezone.now()
    ordem.motivo_cancelamento = (motivo or '').strip()
    ordem.save(update_fields=[
        'status', 'cancelada_em', 'motivo_cancelamento', 'atualizado_em',
    ])
    ApontamentoMontagem.objects.create(
        ordem=ordem,
        tipo=TipoApontamentoMontagem.CANCELAMENTO,
        responsavel=ordem.responsavel,
        observacao=ordem.motivo_cancelamento,
        registrado_por=_usuario_ou_none(usuario),
    )
    return ordem


def rastreabilidade_ordem(ordem: OrdemMontagem) -> dict:
    """Pedido <-> ordem <-> componentes (corridas) <-> NF-e, numa leitura."""
    movimentacoes = list(
        ordem.movimentacoes_estoque.select_related('produto', 'corrida')
        .order_by('criado_em', 'id')
    )
    nfes = []
    if ordem.pedido_venda_id:
        nfes = [
            {
                'id': nf.id,
                'numero': nf.numero,
                'status': nf.status,
                'data': nf.data.isoformat() if getattr(nf, 'data', None) else None,
            }
            for nf in NFeSaida.objects.filter(
                pedido_venda_id=ordem.pedido_venda_id,
            ).order_by('-id')[:20]
        ]
    return {
        'ordem_id': ordem.id,
        'numero': ordem.numero,
        'status': ordem.status,
        'status_label': ordem.get_status_display(),
        'produto_final': {
            'id': ordem.produto_final_id,
            'codigo': ordem.produto_final.codigo_completo or '',
            'descricao': ordem.produto_final.descricao,
            'corrida_montado': (
                ordem.corrida_produto_montado.numero
                if ordem.corrida_produto_montado_id else ''
            ),
        },
        'pedido_venda': (
            {
                'id': ordem.pedido_venda_id,
                'numero': ordem.pedido_venda.numero,
                'cliente': ordem.cliente.razao_social if ordem.cliente_id else '',
                'cliente_cnpj': ordem.cliente.cnpj if ordem.cliente_id else '',
            }
            if ordem.pedido_venda_id else None
        ),
        'componentes': analise_componentes(ordem),
        'movimentacoes': [
            {
                'id': mov.id,
                'tipo': mov.tipo,
                'tipo_label': mov.get_tipo_display(),
                'produto_codigo': mov.produto.codigo_completo or '',
                'produto_descricao': mov.produto.descricao,
                'corrida_numero': mov.corrida.numero if mov.corrida_id else '',
                'quantidade_assinada': f'{mov.quantidade_assinada:.3f}',
                'motivo': mov.motivo,
                'criado_em': mov.criado_em.isoformat(),
            }
            for mov in movimentacoes
        ],
        'nfes_pedido': nfes,
    }


def montar_painel_montagem(*, empresa_id=None, hoje=None) -> dict:
    hoje = hoje or timezone.localdate()
    qs = OrdemMontagem.objects.all()
    if empresa_id:
        qs = qs.filter(empresa_id=empresa_id)
    por_status = {
        linha['status']: linha['total']
        for linha in qs.values('status').annotate(total=Count('id'))
    }
    abertas = qs.filter(status__in=[
        StatusOrdemMontagem.ABERTA, StatusOrdemMontagem.EM_MONTAGEM,
    ])
    atrasadas = abertas.filter(data_prevista__lt=hoje).count()
    concluidas_mes = qs.filter(
        status=StatusOrdemMontagem.CONCLUIDA,
        concluida_em__year=hoje.year, concluida_em__month=hoje.month,
    )
    produzido_mes = _dec(concluidas_mes.aggregate(
        total=Sum('quantidade_produzida'),
    )['total'])
    custo_mes = _dec(concluidas_mes.aggregate(total=Sum('custo_total'))['total'])

    # Valor em montagem: custo estimado dos componentes ainda nao baixados.
    valor_em_montagem = ZERO
    ordens_com_falta = 0
    for ordem in abertas.prefetch_related('componentes'):
        for item in ordem.componentes.all():
            valor_em_montagem += (
                item.quantidade_faltante_baixar * _dec(item.custo_unitario_snapshot)
            )
        if any(not linha['atende'] for linha in analise_componentes(ordem)):
            ordens_com_falta += 1

    tempos = []
    for ordem in qs.filter(
        status=StatusOrdemMontagem.CONCLUIDA,
        iniciada_em__isnull=False, concluida_em__isnull=False,
    ).order_by('-concluida_em')[:50]:
        tempos.append((ordem.concluida_em - ordem.iniciada_em).total_seconds() / 3600)
    tempo_medio_horas = (
        f'{sum(tempos) / len(tempos):.2f}' if tempos else None
    )

    por_produto: dict[int, dict] = defaultdict(
        lambda: {'ordens': 0, 'produzido': ZERO, 'custo_total': ZERO},
    )
    for ordem in qs.select_related('produto_final'):
        bucket = por_produto[ordem.produto_final_id]
        bucket['codigo'] = ordem.produto_final.codigo_completo or ''
        bucket['descricao'] = ordem.produto_final.descricao
        bucket['ordens'] += 1
        bucket['produzido'] += _dec(ordem.quantidade_produzida)
        bucket['custo_total'] += _dec(ordem.custo_total)
    top_produtos = sorted(
        por_produto.values(), key=lambda b: b['custo_total'], reverse=True,
    )[:10]

    proximas = [
        {
            'id': ordem.id,
            'numero': ordem.numero,
            'produto_codigo': ordem.produto_final.codigo_completo or '',
            'produto_descricao': ordem.produto_final.descricao,
            'cliente_nome': ordem.cliente.razao_social if ordem.cliente_id else '',
            'pedido_numero': ordem.pedido_venda.numero if ordem.pedido_venda_id else '',
            'status': ordem.status,
            'status_label': ordem.get_status_display(),
            'quantidade_restante': f'{ordem.quantidade_restante:.3f}',
            'data_prevista': (
                ordem.data_prevista.isoformat() if ordem.data_prevista else None
            ),
            'atrasada': bool(ordem.data_prevista and ordem.data_prevista < hoje),
        }
        for ordem in abertas.select_related(
            'produto_final', 'cliente', 'pedido_venda',
        ).order_by('data_prevista', 'criado_em')[:15]
    ]

    return {
        'empresa_id': empresa_id,
        'gerado_em': timezone.now().isoformat(),
        'kpis': {
            'abertas': por_status.get(StatusOrdemMontagem.ABERTA, 0),
            'em_montagem': por_status.get(StatusOrdemMontagem.EM_MONTAGEM, 0),
            'concluidas_mes': concluidas_mes.count(),
            'canceladas': por_status.get(StatusOrdemMontagem.CANCELADA, 0),
            'atrasadas': atrasadas,
            'ordens_com_falta_componente': ordens_com_falta,
            'valor_em_montagem': f'{_moeda(valor_em_montagem):.2f}',
            'produzido_mes': f'{produzido_mes:.3f}',
            'custo_montagem_mes': f'{_moeda(custo_mes):.2f}',
            'custo_unitario_medio_mes': (
                f'{(custo_mes / produzido_mes):.4f}' if produzido_mes > ZERO else None
            ),
            'tempo_medio_montagem_horas': tempo_medio_horas,
        },
        'por_status': [
            {
                'status': status,
                'status_label': StatusOrdemMontagem(status).label,
                'total': por_status.get(status, 0),
            }
            for status in StatusOrdemMontagem.values
        ],
        'top_produtos_montados': [
            {
                'codigo': bucket.get('codigo', ''),
                'descricao': bucket.get('descricao', ''),
                'ordens': bucket['ordens'],
                'produzido': f"{bucket['produzido']:.3f}",
                'custo_total': f"{_moeda(bucket['custo_total']):.2f}",
            }
            for bucket in top_produtos
        ],
        'proximas_entregas': proximas,
    }
