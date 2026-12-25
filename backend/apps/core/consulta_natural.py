"""Consulta em linguagem natural ao ERP — interpretador determinístico.

Onda 2 (IA no ERP, etapa sem custo): NÃO há LLM, chave de API nem
serviço externo aqui. A pergunta em português é normalizada (sem
acento/caixa) e casada contra um catálogo fechado de intenções
frequentes; cada intenção roda uma consulta ORM comum, com o mesmo
escopo multiempresa (``empresa_escopo``) e o mesmo RBAC por módulo
(``rbac.modulos_do_usuario``) das telas. Pergunta fora do catálogo
não inventa resposta: devolve o que sabe responder (só as intenções
dos módulos que o usuário pode ver).

O desenho para um LLM futuro (chave/custo = decisão do Bruno) está em
``docs/ia-erp-onda2.md``. Se um dia entrar, ele entra ATRÁS deste
catálogo: as intenções e as consultas continuam sendo a fonte dos
números, e o modelo só interpreta/redige — nunca calcula nem acessa
o banco direto.
"""

from __future__ import annotations

import calendar
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.utils import timezone

from apps.core.empresa_escopo import (
    _grupo_id_do_contexto,
    _valor_contexto_bruto,
    empresa_padrao_pk,
    empresas_acessiveis,
    ids_grupo_empresa,
)
from apps.core.rbac import empresas_permitidas_ids, modulos_do_usuario, usuario_restrito

_VALORES_CONSOLIDADO = {'todas', 'todos', 'consolidado', 'all', '*'}
ZERO = Decimal('0')


def normalizar(texto: str | None) -> str:
    """Minúsculas, sem acento, espaços colapsados (casamento de padrão)."""
    bruto = unicodedata.normalize('NFKD', texto or '')
    sem_acento = ''.join(c for c in bruto if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', sem_acento.lower()).strip()


def _moeda(valor: Decimal) -> str:
    """R$ 1.234,56 (pt-BR, sem depender de locale do servidor)."""
    quantizado = Decimal(valor or ZERO).quantize(Decimal('0.01'))
    sinal = '-' if quantizado < 0 else ''
    inteiro, _, centavos = f'{abs(quantizado):.2f}'.partition('.')
    grupos = []
    while len(inteiro) > 3:
        grupos.append(inteiro[-3:])
        inteiro = inteiro[:-3]
    grupos.append(inteiro)
    return f'{sinal}R$ {".".join(reversed(grupos))},{centavos}'


def _dec(valor) -> Decimal:
    return Decimal(str(valor or ZERO)).quantize(Decimal('0.01'))


@dataclass(frozen=True)
class Intencao:
    id: str
    rotulo: str
    # Módulos RBAC que liberam a intenção (basta um). Sem o módulo, a
    # intenção nem aparece nas sugestões e a pergunta direta é 403.
    modulos: tuple[str, ...]
    sugestao: str  # pergunta de exemplo mostrada na tela


INTENCOES: tuple[Intencao, ...] = (
    Intencao(
        'faturamento_mes', 'Faturamento do mês', ('comercial',),
        'Qual foi o faturamento deste mês?',
    ),
    Intencao(
        'propostas_abertas', 'Propostas abertas', ('comercial',),
        'Quantas propostas estão abertas?',
    ),
    Intencao(
        'pedidos_a_faturar', 'Pedidos a faturar', ('comercial',),
        'Quais pedidos estão a faturar?',
    ),
    Intencao(
        'contas_receber_vencidas', 'Contas a receber vencidas', ('financeiro',),
        'Quanto tenho de contas a receber vencidas?',
    ),
    Intencao(
        'contas_pagar_vencidas', 'Contas a pagar vencidas', ('financeiro',),
        'Quanto tenho de contas a pagar vencidas?',
    ),
    Intencao(
        'estoque_baixo', 'Estoque baixo', ('estoque-logistica',),
        'Quais produtos estão com estoque baixo?',
    ),
    Intencao(
        'comissoes_mes', 'Comissões do mês', ('comercial', 'representacao'),
        'Quanto foi de comissões neste mês?',
    ),
)

_POR_ID = {i.id: i for i in INTENCOES}


def identificar_intencao(pergunta: str) -> Intencao | None:
    """Casa a pergunta normalizada com o catálogo (ordem = prioridade).

    A ordem importa: "comissão sobre o faturamento" é comissões, não
    faturamento; "pedidos a faturar" é pedidos, não faturamento.
    """
    texto = normalizar(pergunta)
    if not texto:
        return None
    if 'comiss' in texto:
        return _POR_ID['comissoes_mes']
    if 'receber' in texto or 'inadimpl' in texto:
        return _POR_ID['contas_receber_vencidas']
    if 'pagar' in texto and ('conta' in texto or 'vencid' in texto or 'atras' in texto):
        return _POR_ID['contas_pagar_vencidas']
    if 'estoque' in texto or 'abaixo do minimo' in texto or 'reposicao' in texto:
        return _POR_ID['estoque_baixo']
    if 'proposta' in texto:
        return _POR_ID['propostas_abertas']
    if 'pedido' in texto or 'a faturar' in texto:
        return _POR_ID['pedidos_a_faturar']
    if (
        'faturamento' in texto
        or 'faturou' in texto
        or 'faturado' in texto
        or 'vendeu' in texto
        or 'vendas do mes' in texto
        or 'venda do mes' in texto
    ):
        return _POR_ID['faturamento_mes']
    return None


def intencoes_permitidas(user) -> list[Intencao]:
    modulos = set(modulos_do_usuario(user))
    return [i for i in INTENCOES if modulos.intersection(i.modulos)]


def sugestoes_para(user) -> list[dict]:
    return [
        {'intencao': i.id, 'rotulo': i.rotulo, 'pergunta': i.sugestao}
        for i in intencoes_permitidas(user)
    ]


# ---------------------------------------------------------------------------
# Escopo multiempresa (mesma semântica de EmpresaEscopoMixin)
# ---------------------------------------------------------------------------

def ids_escopo(request, user) -> list[int] | None:
    """Ids de empresa do contexto; ``None`` = todas (admin/legado).

    - Header/query com id: só aquela empresa (o 403 de empresa sem
      acesso vem da ``RbacPermission`` na view; aqui, restrito sem
      acesso cai para lista vazia como segunda barreira).
    - ``grupo:<id>``: matriz + filiais, intersectado com as permitidas.
    - Consolidado ou sem contexto, usuário restrito: as permitidas.
    - Consolidado ou sem contexto, admin/legado: ``None`` (tudo),
      igual ao fail-safe do Módulo 1 nas demais telas.
    """
    bruto = _valor_contexto_bruto(request)
    permitidas = empresas_permitidas_ids(user)
    if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
        grupo_id = _grupo_id_do_contexto(bruto)
        if grupo_id is not None:
            ids = ids_grupo_empresa(grupo_id)
            if permitidas is not None:
                ids = [i for i in ids if i in permitidas]
            return ids
        if bruto.isdigit():
            alvo = int(bruto)
            if permitidas is not None and alvo not in permitidas:
                return []
            return [alvo]
        if not usuario_restrito(user):
            return None
    if usuario_restrito(user):
        return list(permitidas or [])
    return None


def descricao_escopo(request, user, ids: list[int] | None) -> str:
    if ids is None:
        return 'Todas as empresas (consolidado)'
    acessiveis = {e.pk: e for e in empresas_acessiveis(user)}
    nomes = [
        getattr(acessiveis[i], 'nome_fantasia', '') or acessiveis[i].razao_social
        for i in ids
        if i in acessiveis
    ]
    if len(nomes) == 1:
        return nomes[0]
    if nomes:
        return 'Empresas permitidas: ' + ', '.join(nomes)
    return 'Nenhuma empresa no escopo'


def _escopar(qs, campo: str, ids: list[int] | None, *, legado_null_da_padrao=False):
    """Filtra ``qs`` pelo escopo. ``legado_null_da_padrao``: linhas com
    empresa nula são o legado monoempresa (Nexus) e só entram quando a
    empresa padrão está no escopo — nunca vazam para outra empresa."""
    if ids is None:
        return qs
    filtro = Q(**{f'{campo}_id__in': ids})
    if legado_null_da_padrao and empresa_padrao_pk() in ids:
        filtro |= Q(**{f'{campo}__isnull': True})
    return qs.filter(filtro)


def _periodo_mes(pergunta_normalizada: str, hoje: date) -> tuple[date, date, str]:
    if any(
        trecho in pergunta_normalizada
        for trecho in ('mes passado', 'mes anterior', 'ultimo mes')
    ):
        fim_anterior = hoje.replace(day=1).toordinal() - 1
        referencia = date.fromordinal(fim_anterior)
        rotulo = 'mês passado'
    else:
        referencia = hoje
        rotulo = 'este mês'
    inicio = referencia.replace(day=1)
    fim = referencia.replace(day=calendar.monthrange(referencia.year, referencia.month)[1])
    return inicio, fim, f'{rotulo} ({inicio:%m/%Y})'


def _resposta_base(intencao, *, texto, valor, formato, link_rotulo, link_url,
                   detalhes=None, itens=None, periodo=None):
    return {
        'reconhecida': True,
        'intencao': intencao.id,
        'rotulo': intencao.rotulo,
        'resposta': texto,
        'valor_principal': {'rotulo': intencao.rotulo, 'valor': valor, 'formato': formato},
        'detalhes': detalhes or [],
        'itens': itens or [],
        'link': {'rotulo': link_rotulo, 'url': link_url},
        'periodo': periodo,
    }


def _detalhe(rotulo, valor, formato):
    return {'rotulo': rotulo, 'valor': valor, 'formato': formato}


# ---------------------------------------------------------------------------
# Consultas por intenção (somente leitura)
# ---------------------------------------------------------------------------

def _faturamento_mes(ids, pergunta, hoje):
    from apps.comercial.models import PedidoVenda

    inicio, fim, rotulo_periodo = _periodo_mes(pergunta, hoje)
    # Mesma definição do BI comercial (dashboard_bi_service): pedidos
    # marcados como faturados com data no período — um número só no ERP.
    qs = _escopar(
        PedidoVenda.objects.filter(
            data__gte=inicio, data__lte=fim, status__icontains='FATURADO',
        ).exclude(status__icontains='CANCEL'),
        'empresa_emitente', ids,
    )
    agg = qs.aggregate(total=Sum('valor_total'), quantidade=Count('id'))
    total, quantidade = _dec(agg['total']), agg['quantidade']
    return _resposta_base(
        _POR_ID['faturamento_mes'],
        texto=(
            f'O faturamento de {rotulo_periodo} é {_moeda(total)}, '
            f'em {quantidade} pedido(s) marcado(s) como faturado(s) '
            '(mesma regra do BI comercial).'
        ),
        valor=str(total), formato='moeda',
        link_rotulo='Ver pedidos faturados', link_url='/pedidos-venda?status=FATURADO',
        detalhes=[_detalhe('Pedidos faturados no período', quantidade, 'inteiro')],
        periodo={'rotulo': rotulo_periodo, 'inicio': str(inicio), 'fim': str(fim)},
    )


def _propostas_abertas(ids, pergunta, hoje):
    from apps.comercial.models import Proposta

    # Mesma definição de "abertas" do BI comercial.
    qs = _escopar(
        Proposta.objects.filter(
            Q(status__icontains='ABERT')
            | Q(status__icontains='PEND')
            | Q(status__icontains='REABERT'),
        ).exclude(status__icontains='CANCEL'),
        'empresa_emitente', ids,
    )
    agg = qs.aggregate(total=Sum('valor_total'), quantidade=Count('id'))
    total, quantidade = _dec(agg['total']), agg['quantidade']
    return _resposta_base(
        _POR_ID['propostas_abertas'],
        texto=(
            f'Há {quantidade} proposta(s) aberta(s)/pendente(s), '
            f'somando {_moeda(total)}.'
        ),
        valor=quantidade, formato='inteiro',
        link_rotulo='Ver propostas', link_url='/propostas',
        detalhes=[_detalhe('Valor total das propostas abertas', str(total), 'moeda')],
    )


def _pedidos_a_faturar(ids, pergunta, hoje):
    from apps.comercial.models import PedidoVenda

    # "Valor a faturar" do BI: pedidos ainda não faturados nem cancelados.
    qs = _escopar(
        PedidoVenda.objects.exclude(status__icontains='FATURADO')
        .exclude(status__icontains='CANCEL'),
        'empresa_emitente', ids,
    )
    agg = qs.aggregate(total=Sum('valor_total'), quantidade=Count('id'))
    total, quantidade = _dec(agg['total']), agg['quantidade']
    return _resposta_base(
        _POR_ID['pedidos_a_faturar'],
        texto=(
            f'Há {quantidade} pedido(s) ainda não faturado(s), '
            f'somando {_moeda(total)} a faturar.'
        ),
        valor=quantidade, formato='inteiro',
        link_rotulo='Ver pedidos de venda', link_url='/pedidos-venda?status=aberto',
        detalhes=[_detalhe('Valor a faturar', str(total), 'moeda')],
    )


def _contas_vencidas(ids, pergunta, hoje, *, tipo):
    from apps.financeiro.models import TituloFinanceiro

    receber = tipo == TituloFinanceiro.Tipo.RECEBER
    intencao = _POR_ID['contas_receber_vencidas' if receber else 'contas_pagar_vencidas']
    # Sem a palavra "vencida/atrasada", responde o total em aberto e
    # diz isso no texto — nunca rotula aberto como vencido.
    so_vencidas = any(t in pergunta for t in ('vencid', 'atras', 'inadimpl'))
    qs = TituloFinanceiro.objects.filter(
        tipo=tipo, valor_aberto__gt=0, cancelado=False,
    ).exclude(
        status__in=[
            TituloFinanceiro.Status.RECEBIDO,
            TituloFinanceiro.Status.PAGO,
            TituloFinanceiro.Status.CANCELADO,
        ],
    )
    if so_vencidas:
        qs = qs.filter(data_vencimento__lt=hoje)
    qs = _escopar(qs, 'empresa', ids)
    agg = qs.aggregate(total=Sum('valor_aberto'), quantidade=Count('id'))
    total, quantidade = _dec(agg['total']), agg['quantidade']
    rotulo_tipo = 'a receber' if receber else 'a pagar'
    rotulo_situacao = 'vencida(s)' if so_vencidas else 'em aberto'
    itens = [
        {
            'titulo': f'Título {t.numero}',
            'subtitulo': f'Vencimento {t.data_vencimento:%d/%m/%Y}',
            'valor': str(_dec(t.valor_aberto)),
            'formato': 'moeda',
        }
        for t in qs.order_by('data_vencimento', 'id')[:5]
    ]
    return _resposta_base(
        intencao,
        texto=(
            f'Há {quantidade} conta(s) {rotulo_tipo} {rotulo_situacao}, '
            f'somando {_moeda(total)} em aberto.'
        ),
        valor=str(total), formato='moeda',
        link_rotulo=f'Ver contas {rotulo_tipo}',
        link_url='/financeiro/contas-receber' if receber else '/financeiro/contas-pagar',
        detalhes=[_detalhe(f'Títulos {rotulo_situacao}', quantidade, 'inteiro')],
        itens=itens,
    )


def _estoque_baixo(ids, pergunta, hoje):
    from apps.fiscal.models import EstoqueCorrida, ParametroEstoqueProduto
    from apps.produtos.models import Produto

    # Gatilho = ponto de pedido ou estoque mínimo efetivo (parâmetro por
    # empresa quando existe; senão o mínimo do cadastro do produto) —
    # mesma política do painel de estoque avançado. Aqui o saldo é o
    # físico (sem quarentena); o painel também desconta reservas e
    # compromissos de NF-e no "disponível", então os dois números podem
    # diferir e o texto diz qual é este.
    parametros = {}
    params_qs = ParametroEstoqueProduto.objects.filter(ativo=True)
    params_qs = _escopar(params_qs, 'empresa', ids)
    for parametro in params_qs:
        gatilho = parametro.ponto_pedido or parametro.estoque_minimo
        if gatilho:
            # Consolidado: vale o maior gatilho entre as empresas.
            atual = parametros.get(parametro.produto_id, ZERO)
            parametros[parametro.produto_id] = max(atual, Decimal(gatilho))

    saldos_qs = _escopar(
        EstoqueCorrida.objects.filter(em_quarentena=False),
        'empresa', ids, legado_null_da_padrao=True,
    )
    saldos = {
        linha['produto_id']: Decimal(linha['total'] or ZERO)
        for linha in saldos_qs.values('produto_id').annotate(total=Sum('saldo'))
    }

    # Candidatos: parâmetro no escopo, saldo no escopo, ou nenhum saldo
    # em empresa alguma (estoque zero de verdade). Produto estocado só
    # em OUTRA empresa não é "estoque baixo" desta — sem isso, o saldo
    # filtrado zerava e ele entrava na conta da empresa errada.
    com_saldo_em_alguma_empresa = set(
        EstoqueCorrida.objects.values_list('produto_id', flat=True).distinct()
    )
    abaixo = []
    produtos = Produto.objects.filter(
        Q(estoque_minimo__gt=0) | Q(pk__in=list(parametros.keys())),
    ).only('id', 'codigo_completo', 'descricao', 'estoque_minimo')
    for produto in produtos:
        if (
            produto.pk not in parametros
            and produto.pk not in saldos
            and produto.pk in com_saldo_em_alguma_empresa
        ):
            continue
        gatilho = parametros.get(produto.pk) or Decimal(produto.estoque_minimo or ZERO)
        if gatilho <= ZERO:
            continue
        saldo = saldos.get(produto.pk, ZERO)
        if saldo <= gatilho:
            abaixo.append((produto, saldo, gatilho))
    abaixo.sort(key=lambda item: item[1] - item[2])

    itens = [
        {
            'titulo': f'{p.codigo_completo or p.pk} — {p.descricao}'[:120],
            'subtitulo': f'Saldo físico {saldo} · mínimo/ponto {gatilho}',
            'valor': str(saldo),
            'formato': 'quantidade',
        }
        for p, saldo, gatilho in abaixo[:10]
    ]
    return _resposta_base(
        _POR_ID['estoque_baixo'],
        texto=(
            f'Há {len(abaixo)} produto(s) com saldo físico no estoque '
            'mínimo/ponto de pedido ou abaixo dele.'
        ),
        valor=len(abaixo), formato='inteiro',
        link_rotulo='Ver estoque avançado', link_url='/estoque/avancado',
        itens=itens,
    )


def _comissoes_mes(ids, pergunta, hoje, modulos):
    inicio, fim, rotulo_periodo = _periodo_mes(pergunta, hoje)
    detalhes = []
    total = ZERO
    link_url = '/comercial/comissoes-metas'
    link_rotulo = 'Ver comissões e metas'

    if 'comercial' in modulos:
        from apps.comercial.models import FechamentoComissaoVendedor

        qs = _escopar(
            FechamentoComissaoVendedor.objects.filter(competencia=inicio),
            'empresa', ids,
        )
        agg = qs.aggregate(total=Sum('comissao_liquida'), quantidade=Count('id'))
        valor = _dec(agg['total'])
        total += valor
        detalhes.append(_detalhe(
            f'Vendedores (fechamentos de {inicio:%m/%Y}: {agg["quantidade"]})',
            str(valor), 'moeda',
        ))

    if 'representacao' in modulos:
        from apps.representacao.models import LancamentoComissao

        qs = _escopar(
            LancamentoComissao.objects.filter(
                competencia_referencia__gte=inicio,
                competencia_referencia__lte=fim,
            ).exclude(
                status__in=[
                    LancamentoComissao.Status.CANCELADO,
                    LancamentoComissao.Status.ESTORNADO,
                ],
            ),
            'empresa', ids,
        )
        agg = qs.aggregate(
            total=Sum(F('valor_comissao') * F('sinal')), quantidade=Count('id'),
        )
        valor = _dec(agg['total'])
        total += valor
        detalhes.append(_detalhe(
            f'Representação (lançamentos da competência: {agg["quantidade"]})',
            str(valor), 'moeda',
        ))
        if 'comercial' not in modulos:
            link_url = '/representacao/fechamentos'
            link_rotulo = 'Ver comissões da representação'

    return _resposta_base(
        _POR_ID['comissoes_mes'],
        texto=f'As comissões de {rotulo_periodo} somam {_moeda(total)}.',
        valor=str(total), formato='moeda',
        link_rotulo=link_rotulo, link_url=link_url,
        detalhes=detalhes,
        periodo={'rotulo': rotulo_periodo, 'inicio': str(inicio), 'fim': str(fim)},
    )


def responder(pergunta: str, request, user) -> dict:
    """Resposta completa da consulta (a view só trata HTTP/permissão).

    Pressupõe intenção permitida já conferida pela view quando
    reconhecida; aqui as partes por módulo (comissões) são filtradas
    de novo pelos módulos do usuário.
    """
    ids = ids_escopo(request, user)
    escopo = {'descricao': descricao_escopo(request, user, ids), 'empresa_ids': ids}
    sugestoes = sugestoes_para(user)
    intencao = identificar_intencao(pergunta)
    if intencao is None:
        nomes = ', '.join(i.rotulo.lower() for i in intencoes_permitidas(user))
        return {
            'reconhecida': False,
            'intencao': None,
            'rotulo': None,
            'resposta': (
                'Ainda não sei responder isso. Hoje eu respondo sobre: '
                f'{nomes}. Tente uma das perguntas sugeridas.'
            ),
            'valor_principal': None,
            'detalhes': [],
            'itens': [],
            'link': None,
            'periodo': None,
            'escopo': escopo,
            'sugestoes': sugestoes,
        }

    hoje = timezone.localdate()
    texto_normalizado = normalizar(pergunta)
    modulos = set(modulos_do_usuario(user))
    if intencao.id == 'faturamento_mes':
        resultado = _faturamento_mes(ids, texto_normalizado, hoje)
    elif intencao.id == 'propostas_abertas':
        resultado = _propostas_abertas(ids, texto_normalizado, hoje)
    elif intencao.id == 'pedidos_a_faturar':
        resultado = _pedidos_a_faturar(ids, texto_normalizado, hoje)
    elif intencao.id == 'contas_receber_vencidas':
        from apps.financeiro.models import TituloFinanceiro

        resultado = _contas_vencidas(
            ids, texto_normalizado, hoje, tipo=TituloFinanceiro.Tipo.RECEBER,
        )
    elif intencao.id == 'contas_pagar_vencidas':
        from apps.financeiro.models import TituloFinanceiro

        resultado = _contas_vencidas(
            ids, texto_normalizado, hoje, tipo=TituloFinanceiro.Tipo.PAGAR,
        )
    elif intencao.id == 'estoque_baixo':
        resultado = _estoque_baixo(ids, texto_normalizado, hoje)
    else:  # comissoes_mes
        resultado = _comissoes_mes(ids, texto_normalizado, hoje, modulos)

    resultado['escopo'] = escopo
    resultado['sugestoes'] = sugestoes
    return resultado
