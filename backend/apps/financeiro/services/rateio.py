"""Rateio gerencial de títulos financeiros (Etapa 5, item 3).

Um título sem linhas de rateio continua usando somente ``categoria`` e
``centro_custo`` principais. Com rateio, cada linha pode informar categoria,
centro de custo ou ambos; a dimensão omitida herda a classificação principal
do título. Percentual e valor são normalizados juntos para que relatórios
possam ratear valor original, saldo aberto e baixas pela mesma proporção.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Iterable

from django.db import transaction
from django.db.models import Prefetch

from apps.auditoria.servico import (
    registrar_rateio_financeiro,
    registrar_titulo_financeiro,
    snapshot_rateio_financeiro,
    snapshot_titulo_financeiro,
)
from apps.financeiro.models import (
    CategoriaFinanceira,
    CentroCusto,
    RateioFinanceiro,
    TituloFinanceiro,
)

CENTAVO = Decimal('0.01')
PERCENTUAL_QUANT = Decimal('0.0001')
ZERO = Decimal('0')


class RateioFinanceiroError(ValueError):
    """Erro de validação do rateio, seguro para exibir ao usuário."""


def _decimal_ou_none(value: Any, campo: str, linha: int) -> Decimal | None:
    if value in (None, ''):
        return None
    try:
        return Decimal(str(value).replace(',', '.'))
    except (InvalidOperation, ValueError) as exc:
        raise RateioFinanceiroError(
            f'Linha {linha} do rateio: {campo} inválido.'
        ) from exc


def _id_ou_none(value: Any, campo: str, linha: int) -> int | None:
    if value in (None, ''):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise RateioFinanceiroError(
            f'Linha {linha} do rateio: {campo} inválido.'
        ) from exc
    if parsed <= 0:
        raise RateioFinanceiroError(f'Linha {linha} do rateio: {campo} inválido.')
    return parsed


def normalizar_rateios(
    valor_titulo: Decimal,
    linhas: Iterable[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Valida e normaliza linhas de rateio contra o valor original do título.

    Aceita percentual, valor ou ambos por linha. A soma final precisa fechar
    exatamente o valor do título (com ajuste de centavos apenas quando a
    entrada é por percentual, para absorver arredondamento).
    """
    linhas_lista = list(linhas or [])
    if not linhas_lista:
        return []

    total = Decimal(valor_titulo).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    if total <= ZERO:
        raise RateioFinanceiroError('O valor do título deve ser maior que zero para ratear.')

    normalizadas: list[dict[str, Any]] = []
    categoria_ids: set[int] = set()
    centro_ids: set[int] = set()

    for indice, linha in enumerate(linhas_lista, start=1):
        if not isinstance(linha, dict):
            raise RateioFinanceiroError(f'Linha {indice} do rateio inválida.')
        categoria_id = _id_ou_none(
            linha.get('categoria', linha.get('categoria_id')), 'categoria', indice
        )
        centro_custo_id = _id_ou_none(
            linha.get('centro_custo', linha.get('centro_custo_id')),
            'centro de custo',
            indice,
        )
        if categoria_id is None and centro_custo_id is None:
            raise RateioFinanceiroError(
                f'Linha {indice} do rateio: informe categoria ou centro de custo.'
            )
        percentual = _decimal_ou_none(linha.get('percentual'), 'percentual', indice)
        valor = _decimal_ou_none(linha.get('valor'), 'valor', indice)
        if percentual is None and valor is None:
            raise RateioFinanceiroError(
                f'Linha {indice} do rateio: informe percentual ou valor.'
            )
        if percentual is not None and not (ZERO < percentual <= Decimal('100')):
            raise RateioFinanceiroError(
                f'Linha {indice} do rateio: percentual deve ser maior que 0 e até 100.'
            )
        if valor is not None:
            valor = valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)
            if valor <= ZERO:
                raise RateioFinanceiroError(
                    f'Linha {indice} do rateio: valor deve ser maior que zero.'
                )
        if percentual is not None and valor is not None:
            esperado = (total * percentual / Decimal('100')).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            if abs(esperado - valor) > CENTAVO:
                raise RateioFinanceiroError(
                    f'Linha {indice} do rateio: percentual e valor não conferem '
                    f'({percentual}% de R$ {total} é R$ {esperado}).'
                )
        elif percentual is not None:
            valor = (total * percentual / Decimal('100')).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            if valor <= ZERO:
                raise RateioFinanceiroError(
                    f'Linha {indice} do rateio: percentual gera valor menor que um centavo.'
                )

        ordem_raw = linha.get('ordem')
        try:
            ordem = int(ordem_raw) if ordem_raw not in (None, '') else indice
        except (TypeError, ValueError):
            ordem = indice
        normalizadas.append(
            {
                'categoria_id': categoria_id,
                'centro_custo_id': centro_custo_id,
                'percentual_informado': percentual,
                'valor': valor,
                'ordem': max(ordem, 1),
                '_indice': indice,
            }
        )
        if categoria_id:
            categoria_ids.add(categoria_id)
        if centro_custo_id:
            centro_ids.add(centro_custo_id)

    if categoria_ids:
        existentes = set(
            CategoriaFinanceira.objects.filter(pk__in=categoria_ids).values_list('pk', flat=True)
        )
        faltantes = categoria_ids - existentes
        if faltantes:
            raise RateioFinanceiroError('Categoria do rateio não encontrada.')
    if centro_ids:
        existentes = set(
            CentroCusto.objects.filter(pk__in=centro_ids).values_list('pk', flat=True)
        )
        faltantes = centro_ids - existentes
        if faltantes:
            raise RateioFinanceiroError('Centro de custo do rateio não encontrado.')

    soma_valores = sum((linha['valor'] for linha in normalizadas), ZERO)
    diferenca = total - soma_valores
    todas_por_percentual = all(
        linha['percentual_informado'] is not None for linha in normalizadas
    )
    if todas_por_percentual:
        soma_percentual = sum(
            (linha['percentual_informado'] for linha in normalizadas), ZERO
        )
        if abs(soma_percentual - Decimal('100')) > Decimal('0.0001'):
            if soma_percentual < Decimal('100'):
                detalhe = f'faltam {Decimal("100") - soma_percentual}%'
            else:
                detalhe = f'excedem {soma_percentual - Decimal("100")}%'
            raise RateioFinanceiroError(
                f'A soma dos percentuais do rateio deve ser 100% ({detalhe}).'
            )
        if diferenca != ZERO:
            # Absorve somente resíduo de arredondamento na última linha.
            if abs(diferenca) > CENTAVO * len(normalizadas):
                raise RateioFinanceiroError(
                    'A soma dos valores do rateio não fecha o valor do título.'
                )
            normalizadas[-1]['valor'] += diferenca
            if normalizadas[-1]['valor'] <= ZERO:
                raise RateioFinanceiroError(
                    'A soma dos valores do rateio não fecha o valor do título.'
                )
    elif diferenca != ZERO:
        if diferenca > ZERO:
            detalhe = f'faltam R$ {diferenca.quantize(CENTAVO)}'
        else:
            detalhe = f'excedem R$ {abs(diferenca).quantize(CENTAVO)}'
        raise RateioFinanceiroError(
            f'A soma dos valores do rateio deve fechar R$ {total} ({detalhe}).'
        )

    resultado: list[dict[str, Any]] = []
    for linha in sorted(normalizadas, key=lambda item: (item['ordem'], item['_indice'])):
        percentual_canonico = (linha['valor'] / total * Decimal('100')).quantize(
            PERCENTUAL_QUANT, rounding=ROUND_HALF_UP
        )
        resultado.append(
            {
                'categoria_id': linha['categoria_id'],
                'centro_custo_id': linha['centro_custo_id'],
                'percentual': percentual_canonico,
                'valor': linha['valor'].quantize(CENTAVO, rounding=ROUND_HALF_UP),
                'ordem': linha['ordem'],
            }
        )
    return resultado


def _linhas_rateio_resumo(rateios: Iterable[RateioFinanceiro]) -> list[dict[str, Any]]:
    return [
        {
            'categoria_id': r.categoria_id,
            'centro_custo_id': r.centro_custo_id,
            'percentual': str(r.percentual),
            'valor': str(r.valor),
            'ordem': r.ordem,
        }
        for r in rateios
    ]


@transaction.atomic
def substituir_rateios(
    titulo: TituloFinanceiro,
    linhas: Iterable[dict[str, Any]] | None,
    *,
    usuario=None,
    registrar_evento_titulo: bool = True,
) -> list[RateioFinanceiro]:
    """Substitui integralmente o rateio; lista vazia remove o rateio."""
    normalizadas = normalizar_rateios(titulo.valor_original, linhas)
    anteriores = list(titulo.rateios.all().order_by('ordem', 'id'))
    titulo_antes = snapshot_titulo_financeiro(titulo)
    for rateio in anteriores:
        registrar_rateio_financeiro(
            usuario=usuario,
            rateio=rateio,
            operacao='DELETE',
            estado_anterior=snapshot_rateio_financeiro(rateio),
            estado_posterior={},
            acao='rateio_removido',
        )
    titulo.rateios.all().delete()
    criados = [
        RateioFinanceiro.objects.create(titulo=titulo, **linha)
        for linha in normalizadas
    ]
    for rateio in criados:
        registrar_rateio_financeiro(
            usuario=usuario,
            rateio=rateio,
            operacao='CREATE',
            estado_anterior={},
            acao='rateio_definido',
        )
    if criados:
        # Classificação principal = primeira linha, para listas legadas.
        primeira = criados[0]
        campos: list[str] = []
        if primeira.categoria_id and titulo.categoria_id != primeira.categoria_id:
            titulo.categoria_id = primeira.categoria_id
            campos.append('categoria')
        if primeira.centro_custo_id and titulo.centro_custo_id != primeira.centro_custo_id:
            titulo.centro_custo_id = primeira.centro_custo_id
            campos.append('centro_custo')
        if campos:
            campos.append('atualizado_em')
            titulo.save(update_fields=campos)
    # Histórico legível no título: antes/depois das linhas em _detalhes
    # (as linhas em si são substituídas e mudam de id a cada definição).
    if registrar_evento_titulo:
        registrar_titulo_financeiro(
            usuario=usuario,
            titulo=titulo,
            operacao='UPDATE',
            estado_anterior=titulo_antes,
            acao='rateio_definido' if criados else 'rateio_removido',
            anexos={
                '_detalhes': {
                    'rateio_antes': _linhas_rateio_resumo(anteriores),
                    'rateio_depois': _linhas_rateio_resumo(criados),
                }
            },
            permitir_evento_sem_diff=True,
        )
    # Evita cache antigo de prefetch em quem chamou.
    if hasattr(titulo, '_prefetched_objects_cache'):
        titulo._prefetched_objects_cache.pop('rateios', None)
    return criados


@transaction.atomic
def recalcular_rateios_para_valor(
    titulo: TituloFinanceiro,
    novo_valor: Decimal,
    *,
    usuario=None,
) -> None:
    """Mantém percentuais e recalcula valores quando o título muda de valor."""
    linhas = [
        {
            'categoria_id': rateio.categoria_id,
            'centro_custo_id': rateio.centro_custo_id,
            'percentual': rateio.percentual,
            'ordem': rateio.ordem,
        }
        for rateio in titulo.rateios.all().order_by('ordem', 'id')
    ]
    if not linhas:
        return
    normalizadas = normalizar_rateios(novo_valor, linhas)
    existentes = list(titulo.rateios.all().order_by('ordem', 'id'))
    for rateio, dados in zip(existentes, normalizadas):
        rateio_antes = snapshot_rateio_financeiro(rateio)
        rateio.percentual = dados['percentual']
        rateio.valor = dados['valor']
        rateio.save(update_fields=['percentual', 'valor', 'atualizado_em'])
        registrar_rateio_financeiro(
            usuario=usuario,
            rateio=rateio,
            operacao='UPDATE',
            estado_anterior=rateio_antes,
            acao='rateio_recalculado',
        )
    if hasattr(titulo, '_prefetched_objects_cache'):
        titulo._prefetched_objects_cache.pop('rateios', None)


def prefetch_rateios() -> Prefetch:
    return Prefetch(
        'rateios',
        queryset=RateioFinanceiro.objects.select_related(
            'categoria', 'centro_custo'
        ).order_by('ordem', 'id'),
    )


def prefetch_rateios_titulo() -> Prefetch:
    """Prefetch para querysets de BaixaFinanceira (titulo__rateios)."""
    return Prefetch(
        'titulo__rateios',
        queryset=RateioFinanceiro.objects.select_related(
            'categoria', 'centro_custo'
        ).order_by('ordem', 'id'),
    )


def fatias_rateio(
    titulo: TituloFinanceiro | None,
    valor_base: Decimal,
) -> list[dict[str, Any]]:
    """Expande um valor do título nas fatias gerenciais do rateio.

    Sem rateio retorna uma única fatia com a classificação principal, o que
    preserva exatamente os totais e agrupamentos anteriores.
    """
    valor = Decimal(valor_base or ZERO).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    if titulo is None:
        return [
            {
                'rateio_id': None,
                'categoria': None,
                'categoria_id': None,
                'categoria_nome': None,
                'grupo_dre': None,
                'centro_custo': None,
                'centro_custo_id': None,
                'centro_custo_nome': None,
                'percentual': Decimal('100'),
                'valor': valor,
                'ordem': 1,
            }
        ]

    rateios = list(titulo.rateios.all())
    if not rateios:
        categoria = titulo.categoria if titulo.categoria_id else None
        centro = titulo.centro_custo if titulo.centro_custo_id else None
        return [
            {
                'rateio_id': None,
                'categoria': categoria,
                'categoria_id': titulo.categoria_id,
                'categoria_nome': categoria.nome if categoria else None,
                'grupo_dre': categoria.grupo_dre if categoria else None,
                'centro_custo': centro,
                'centro_custo_id': titulo.centro_custo_id,
                'centro_custo_nome': centro.nome if centro else None,
                'percentual': Decimal('100'),
                'valor': valor,
                'ordem': 1,
            }
        ]

    total_titulo = Decimal(titulo.valor_original or ZERO)
    fatias: list[dict[str, Any]] = []
    acumulado = ZERO
    for indice, rateio in enumerate(rateios):
        if indice == len(rateios) - 1:
            valor_fatia = valor - acumulado
        elif total_titulo > ZERO:
            valor_fatia = (valor * rateio.valor / total_titulo).quantize(
                CENTAVO, rounding=ROUND_HALF_UP
            )
            acumulado += valor_fatia
        else:
            valor_fatia = ZERO
        categoria = rateio.categoria if rateio.categoria_id else (
            titulo.categoria if titulo.categoria_id else None
        )
        centro = rateio.centro_custo if rateio.centro_custo_id else (
            titulo.centro_custo if titulo.centro_custo_id else None
        )
        fatias.append(
            {
                'rateio_id': rateio.id,
                'categoria': categoria,
                'categoria_id': categoria.id if categoria else None,
                'categoria_nome': categoria.nome if categoria else None,
                'grupo_dre': categoria.grupo_dre if categoria else None,
                'centro_custo': centro,
                'centro_custo_id': centro.id if centro else None,
                'centro_custo_nome': centro.nome if centro else None,
                'percentual': rateio.percentual,
                'valor': valor_fatia.quantize(CENTAVO, rounding=ROUND_HALF_UP),
                'ordem': rateio.ordem,
            }
        )
    return fatias


_SEM_FILTRO = object()


def fatia_corresponde_classificacao(
    fatia: dict[str, Any],
    *,
    categoria_id: int | None = None,
    centro_custo_id: Any = _SEM_FILTRO,
    grupo_dre: str | None = None,
) -> bool:
    """Confere filtros de classificação contra uma fatia já expandida."""
    if categoria_id is not None and fatia.get('categoria_id') != categoria_id:
        return False
    if centro_custo_id is not _SEM_FILTRO and fatia.get('centro_custo_id') != centro_custo_id:
        return False
    if grupo_dre:
        grupo = (grupo_dre or '').strip().upper()
        if grupo in {'SEM_CLASSIFICACAO', 'SEM_GRUPO', 'VAZIO', 'NONE'}:
            if fatia.get('grupo_dre'):
                return False
        elif fatia.get('grupo_dre') != grupo:
            return False
    return True
