"""Vendedor externo — Onda 2, Módulo 4.

Regras:
- Vendedor ``tipo=EXTERNO`` ativo e vinculado a um usuário: esse
  usuário enxerga só as próprias propostas/pedidos, a própria
  carteira e as próprias comissões; ao criar proposta/pedido, o
  vendedor é forçado para ele.
- Admin global (superusuário/grupo admin, M2) nunca é restringido.
- Vendedor interno ou usuário sem vínculo: comportamento legado,
  sem recorte novo (a restrição só nasce do cadastro explícito).
- Comissão: percentual do vendedor sobre o valor faturado com NF-e
  gerada (itens do faturamento menos o frete do faturamento), no
  período pela data de geração da NF-e (fallback: criação do
  faturamento).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db.models import Sum

from .models import FaturamentoPedidoVenda, Vendedor


_CACHE_ATTR = '_vendedor_externo_cache'
_CACHE_AUSENTE = object()


def vendedor_externo_do_usuario(user) -> Vendedor | None:
    """Vendedor externo ativo do usuário, ou None se sem recorte.

    Memoizado na instância do usuário (mesmo padrão do RBAC, M2): numa
    requisição real custa no máximo 1 query; signals mantêm o atributo
    quando usuário/vendedor mudam na mesma instância (testes).
    """
    if user is None or not getattr(user, 'is_authenticated', False):
        return None
    cache = getattr(user, _CACHE_ATTR, _CACHE_AUSENTE)
    if cache is not _CACHE_AUSENTE:
        return cache
    from apps.core.rbac import usuario_eh_admin_global

    if usuario_eh_admin_global(user):
        vendedor = None
    else:
        vendedor = (
            Vendedor.objects.filter(
                usuario=user, ativo=True, tipo=Vendedor.Tipo.EXTERNO,
            )
            .order_by('pk')
            .first()
        )
    try:
        setattr(user, _CACHE_ATTR, vendedor)
    except Exception:
        pass
    return vendedor


def registrar_signals_vendedor_externo() -> None:
    """Mantém o cache do vendedor externo coerente na mesma instância."""
    from django.contrib.auth import get_user_model
    from django.db.models.signals import post_delete, post_save

    User = get_user_model()

    def _usuario_criado(sender, instance, created=False, **kwargs):
        if created:
            # Usuário novo nasce sem vínculo de vendedor externo.
            try:
                setattr(instance, _CACHE_ATTR, None)
            except Exception:
                pass

    def _vendedor_mudou(sender, instance, **kwargs):
        usuario = instance._state.fields_cache.get('usuario')
        if usuario is None:
            return
        if (
            kwargs.get('signal') is post_save
            and instance.ativo
            and instance.tipo == Vendedor.Tipo.EXTERNO
        ):
            valor = instance
        else:
            # Desativado/interno/excluído: recalcula na próxima leitura
            # apenas se o cache apontava para este vendedor.
            atual = getattr(usuario, _CACHE_ATTR, _CACHE_AUSENTE)
            if atual is _CACHE_AUSENTE or getattr(atual, 'pk', None) != instance.pk:
                return
            valor = None
        try:
            setattr(usuario, _CACHE_ATTR, valor)
        except Exception:
            pass

    post_save.connect(_usuario_criado, sender=User, dispatch_uid='ve_usuario_save')
    post_save.connect(_vendedor_mudou, sender=Vendedor, dispatch_uid='ve_vendedor_save')
    post_delete.connect(_vendedor_mudou, sender=Vendedor, dispatch_uid='ve_vendedor_delete')


def restringir_ao_vendedor_externo(qs, user):
    """Filtra propostas/pedidos para o vendedor externo do usuário."""
    vendedor = vendedor_externo_do_usuario(user)
    if vendedor is None:
        return qs
    return qs.filter(vendedor_ref=vendedor)


def _dec(valor) -> Decimal:
    return Decimal(str(valor or 0)).quantize(Decimal('0.01'))


def relatorio_comissoes(
    *,
    inicio: date | None = None,
    fim: date | None = None,
    vendedor_id: int | None = None,
) -> dict:
    """Comissões por vendedor sobre faturamentos com NF-e gerada."""
    faturamentos = (
        FaturamentoPedidoVenda.objects.filter(
            status=FaturamentoPedidoVenda.Status.GERADO_NFE,
            pedido__vendedor_ref__isnull=False,
        )
        .select_related('pedido', 'pedido__cliente', 'pedido__vendedor_ref')
        .annotate(valor_itens=Sum('itens__valor_total'))
        .order_by('pedido__vendedor_ref__nome', 'nfe_saida_gerada_em', 'id')
    )
    if vendedor_id:
        faturamentos = faturamentos.filter(pedido__vendedor_ref_id=vendedor_id)

    por_vendedor: dict[int, dict] = {}
    for fat in faturamentos:
        data_ref = (
            fat.nfe_saida_gerada_em.date() if fat.nfe_saida_gerada_em
            else fat.criado_em.date()
        )
        if inicio and data_ref < inicio:
            continue
        if fim and data_ref > fim:
            continue
        vendedor = fat.pedido.vendedor_ref
        base = _dec((fat.valor_itens or Decimal('0')) - (fat.valor_frete or Decimal('0')))
        if base < 0:
            base = Decimal('0.00')
        percentual = vendedor.comissao_percentual or Decimal('0')
        comissao = _dec(base * percentual / Decimal('100'))
        linha = por_vendedor.setdefault(vendedor.pk, {
            'vendedor_id': vendedor.pk,
            'vendedor_nome': vendedor.nome,
            'tipo': vendedor.tipo,
            'comissao_percentual': str(percentual),
            'pedidos_faturados': 0,
            'base_faturada': Decimal('0.00'),
            'comissao_total': Decimal('0.00'),
            'detalhe': [],
        })
        linha['pedidos_faturados'] += 1
        linha['base_faturada'] += base
        linha['comissao_total'] += comissao
        linha['detalhe'].append({
            'faturamento_id': fat.pk,
            'pedido_id': fat.pedido_id,
            'pedido_numero': fat.pedido.numero,
            'cliente_nome': fat.pedido.cliente.razao_social if fat.pedido.cliente_id else '',
            'data': data_ref.isoformat(),
            'base': str(base),
            'comissao': str(comissao),
        })

    vendedores = []
    total_base = Decimal('0.00')
    total_comissao = Decimal('0.00')
    for linha in por_vendedor.values():
        total_base += linha['base_faturada']
        total_comissao += linha['comissao_total']
        linha['base_faturada'] = str(_dec(linha['base_faturada']))
        linha['comissao_total'] = str(_dec(linha['comissao_total']))
        vendedores.append(linha)

    return {
        'inicio': inicio.isoformat() if inicio else None,
        'fim': fim.isoformat() if fim else None,
        'vendedores': vendedores,
        'total_base_faturada': str(_dec(total_base)),
        'total_comissao': str(_dec(total_comissao)),
    }
