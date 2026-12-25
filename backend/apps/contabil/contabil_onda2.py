"""Camada contabil integrada + SPED (Onda 2, Modulo 11).

Reaproveita o que ja existia: PlanoConta/Lancamento legado, apuracao fiscal
fechada e a previa EFD ICMS/IPI (apps.fiscal.services.sped_efd_icms_ipi_txt).
Constroi o que faltava: partida dobrada com postagem/estorno, mapeamento por
evento, lancamentos automaticos (NF-e e baixas financeiras), balancete com
saldo anterior, razao, DRE, balanco, fechamento de periodo, geracao ECD e
pre-validacao estrutural de arquivo SPED. Nenhuma obrigacao e transmitida.
"""

from __future__ import annotations

import calendar
import hashlib
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    Lancamento,
    LancamentoContabil,
    MapeamentoContabil,
    ObrigacaoSped,
    PartidaContabil,
    PeriodoContabil,
    PlanoConta,
)

ZERO = Decimal('0')


def _dec(valor) -> Decimal:
    try:
        return Decimal(str(valor if valor is not None else '0')).quantize(
            Decimal('0.01'),
        )
    except (InvalidOperation, ValueError):
        raise ValidationError({'valor': f'Valor inválido: {valor!r}.'})


def _periodo(ano: int, mes: int) -> tuple[date, date]:
    if not (1 <= int(mes) <= 12):
        raise ValidationError({'mes': 'Mês deve estar entre 1 e 12.'})
    ultimo = calendar.monthrange(int(ano), int(mes))[1]
    return date(int(ano), int(mes), 1), date(int(ano), int(mes), ultimo)


# ---------------------------------------------------------------------------
# Plano de contas referencial (seed idempotente)
# ---------------------------------------------------------------------------

# (codigo, nome, natureza, analitica, conta_referencial ECD sugerida)
PLANO_REFERENCIAL = [
    ('1', 'Ativo', 'D', False, ''),
    ('1.1', 'Ativo Circulante', 'D', False, ''),
    ('1.1.01', 'Caixa e Equivalentes', 'D', False, ''),
    ('1.1.01.001', 'Caixa', 'D', True, '1.01.01.01.01'),
    ('1.1.01.002', 'Bancos Conta Movimento', 'D', True, '1.01.01.02.01'),
    ('1.1.02', 'Contas a Receber', 'D', False, ''),
    ('1.1.02.001', 'Clientes', 'D', True, '1.01.02.01.01'),
    ('1.1.03', 'Estoques', 'D', False, ''),
    ('1.1.03.001', 'Mercadorias para Revenda', 'D', True, '1.01.04.01.01'),
    ('1.1.04', 'Tributos a Recuperar', 'D', False, ''),
    ('1.1.04.001', 'ICMS a Recuperar', 'D', True, '1.01.03.01.01'),
    ('1.2', 'Ativo Não Circulante', 'D', False, ''),
    ('1.2.01', 'Imobilizado', 'D', False, ''),
    ('1.2.01.001', 'Máquinas e Equipamentos', 'D', True, '1.02.03.01.01'),
    ('2', 'Passivo', 'C', False, ''),
    ('2.1', 'Passivo Circulante', 'C', False, ''),
    ('2.1.01', 'Fornecedores', 'C', False, ''),
    ('2.1.01.001', 'Fornecedores Nacionais', 'C', True, '2.01.01.01.01'),
    ('2.1.02', 'Obrigações Fiscais', 'C', False, ''),
    ('2.1.02.001', 'ICMS a Recolher', 'C', True, '2.01.03.01.01'),
    ('2.1.02.002', 'PIS/COFINS a Recolher', 'C', True, '2.01.03.01.02'),
    ('2.1.03', 'Obrigações Trabalhistas', 'C', False, ''),
    ('2.1.03.001', 'Salários a Pagar', 'C', True, '2.01.02.01.01'),
    ('2.3', 'Patrimônio Líquido', 'C', False, ''),
    ('2.3.01', 'Capital Social', 'C', False, ''),
    ('2.3.01.001', 'Capital Social', 'C', True, '2.03.01.01.01'),
    ('2.3.02', 'Resultados Acumulados', 'C', False, ''),
    ('2.3.02.001', 'Lucros ou Prejuízos Acumulados', 'C', True, '2.03.05.01.01'),
    ('3', 'Receitas', 'C', False, ''),
    ('3.1', 'Receita Bruta', 'C', False, ''),
    ('3.1.01', 'Vendas', 'C', False, ''),
    ('3.1.01.001', 'Venda de Mercadorias', 'C', True, '3.01.01.01.01'),
    ('3.1.02', 'Deduções da Receita', 'D', False, ''),
    ('3.1.02.001', 'Impostos sobre Vendas', 'D', True, '3.01.01.02.01'),
    ('3.2', 'Outras Receitas', 'C', False, ''),
    ('3.2.01', 'Receitas Financeiras', 'C', False, ''),
    ('3.2.01.001', 'Juros e Rendimentos', 'C', True, '3.01.03.01.01'),
    ('4', 'Custos e Despesas', 'D', False, ''),
    ('4.1', 'Custos', 'D', False, ''),
    ('4.1.01', 'Custo das Mercadorias', 'D', False, ''),
    ('4.1.01.001', 'Custo das Mercadorias Vendidas', 'D', True, '3.01.01.03.01'),
    ('4.2', 'Despesas Operacionais', 'D', False, ''),
    ('4.2.01', 'Despesas Administrativas', 'D', False, ''),
    ('4.2.01.001', 'Despesas Administrativas Gerais', 'D', True, '3.01.01.07.01'),
    ('4.2.02', 'Despesas Comerciais', 'D', False, ''),
    ('4.2.02.001', 'Comissões sobre Vendas', 'D', True, '3.01.01.07.02'),
    ('4.2.03', 'Despesas Financeiras', 'D', False, ''),
    ('4.2.03.001', 'Juros e Tarifas Bancárias', 'D', True, '3.01.03.02.01'),
    ('4.3', 'Tributos', 'D', False, ''),
    ('4.3.01', 'Impostos e Taxas', 'D', False, ''),
    ('4.3.01.001', 'Impostos e Taxas Diversos', 'D', True, '3.01.01.07.03'),
]

MAPEAMENTOS_PADRAO = {
    MapeamentoContabil.Evento.VENDA_NFE: ('1.1.02.001', '3.1.01.001'),
    MapeamentoContabil.Evento.COMPRA_NFE: ('1.1.03.001', '2.1.01.001'),
    MapeamentoContabil.Evento.RECEBIMENTO: ('1.1.01.002', '1.1.02.001'),
    MapeamentoContabil.Evento.PAGAMENTO: ('2.1.01.001', '1.1.01.002'),
    MapeamentoContabil.Evento.IMPOSTO_APURADO: ('3.1.02.001', '2.1.02.001'),
}


def semear_plano_referencial(empresa=None) -> dict:
    criadas = existentes = 0
    por_codigo: dict[str, PlanoConta] = {}
    for codigo, nome, natureza, analitica, referencial in PLANO_REFERENCIAL:
        pai = None
        if '.' in codigo:
            pai = por_codigo.get(codigo.rsplit('.', 1)[0])
        conta, criada = PlanoConta.objects.get_or_create(
            codigo=codigo,
            defaults={
                'nome': nome, 'natureza': natureza, 'analitica': analitica,
                'conta_referencial': referencial, 'pai': pai,
                'tipo': 'Analítica' if analitica else 'Sintética',
            },
        )
        por_codigo[codigo] = conta
        if criada:
            criadas += 1
        else:
            existentes += 1
            # Completa metadados sem sobrescrever o que o contador ajustou.
            mudou = []
            if not conta.natureza and natureza:
                conta.natureza = natureza
                mudou.append('natureza')
            if not conta.conta_referencial and referencial:
                conta.conta_referencial = referencial
                mudou.append('conta_referencial')
            if mudou:
                conta.save(update_fields=mudou)
    mapeamentos_criados = 0
    if empresa is not None:
        for evento, (cod_d, cod_c) in MAPEAMENTOS_PADRAO.items():
            _, criada = MapeamentoContabil.objects.get_or_create(
                empresa=empresa, evento=evento,
                defaults={
                    'conta_debito': por_codigo[cod_d],
                    'conta_credito': por_codigo[cod_c],
                },
            )
            mapeamentos_criados += int(criada)
    return {
        'criadas': criadas, 'existentes': existentes,
        'mapeamentos_criados': mapeamentos_criados,
    }


# ---------------------------------------------------------------------------
# Lancamentos em partida dobrada
# ---------------------------------------------------------------------------


def _periodo_fechado(empresa_id: int, data: date) -> bool:
    return PeriodoContabil.objects.filter(
        empresa_id=empresa_id, ano=data.year, mes=data.month,
        status=PeriodoContabil.Status.FECHADO,
    ).exists()


def _validar_partidas(partidas: list[dict]) -> list[tuple[PlanoConta, str, Decimal]]:
    if not partidas or len(partidas) < 2:
        raise ValidationError(
            {'partidas': 'Lançamento precisa de ao menos duas partidas.'},
        )
    resolvidas = []
    total_d = total_c = ZERO
    for item in partidas:
        conta_id = item.get('conta') or item.get('conta_id')
        tipo = str(item.get('tipo') or '').strip().upper()
        valor = _dec(item.get('valor'))
        if tipo not in ('D', 'C'):
            raise ValidationError({'partidas': 'Tipo da partida deve ser D ou C.'})
        if valor <= ZERO:
            raise ValidationError({'partidas': 'Valor da partida deve ser positivo.'})
        conta = PlanoConta.objects.filter(pk=conta_id).first()
        if conta is None:
            raise ValidationError({'partidas': f'Conta {conta_id} não encontrada.'})
        if not conta.analitica:
            raise ValidationError(
                {'partidas': f'Conta {conta.codigo} é sintética; use conta analítica.'},
            )
        if not conta.ativa:
            raise ValidationError({'partidas': f'Conta {conta.codigo} está inativa.'})
        resolvidas.append((conta, tipo, valor))
        if tipo == 'D':
            total_d += valor
        else:
            total_c += valor
    if total_d != total_c:
        raise ValidationError(
            {'partidas': f'Partidas desbalanceadas: débito {total_d} x crédito {total_c}.'},
        )
    return resolvidas


@transaction.atomic
def criar_lancamento(*, dados: dict, usuario=None, postar: bool = False) -> LancamentoContabil:
    data = dados.get('data')
    if isinstance(data, str):
        try:
            data = date.fromisoformat(data[:10])
        except ValueError:
            raise ValidationError({'data': 'Data inválida.'})
    if not data:
        raise ValidationError({'data': 'Data é obrigatória.'})
    historico = str(dados.get('historico') or '').strip()
    if not historico:
        raise ValidationError({'historico': 'Histórico é obrigatório.'})
    partidas = _validar_partidas(dados.get('partidas') or [])
    lancamento = LancamentoContabil(
        empresa_id=dados.get('empresa'),
        data=data,
        historico=historico,
        origem=dados.get('origem') or LancamentoContabil.Origem.MANUAL,
        referencia=str(dados.get('referencia') or ''),
        criado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
    )
    lancamento.save()
    PartidaContabil.objects.bulk_create([
        PartidaContabil(
            lancamento=lancamento, conta=conta, tipo=tipo, valor=valor,
            historico=str((dados.get('partidas') or [])[i].get('historico') or ''),
            centro_custo=str((dados.get('partidas') or [])[i].get('centro_custo') or ''),
        )
        for i, (conta, tipo, valor) in enumerate(partidas)
    ])
    if postar:
        postar_lancamento(lancamento, usuario=usuario)
    return lancamento


def postar_lancamento(lancamento: LancamentoContabil, *, usuario=None) -> LancamentoContabil:
    if lancamento.status == LancamentoContabil.Status.POSTADO:
        return lancamento
    if lancamento.status == LancamentoContabil.Status.ESTORNADO:
        raise ValidationError({'status': 'Lançamento estornado não pode ser postado.'})
    _validar_partidas([
        {'conta': p.conta_id, 'tipo': p.tipo, 'valor': p.valor}
        for p in lancamento.partidas.all()
    ])
    if _periodo_fechado(lancamento.empresa_id, lancamento.data):
        raise ValidationError(
            {'data': 'Período contábil fechado para esta competência.'},
        )
    lancamento.status = LancamentoContabil.Status.POSTADO
    lancamento.postado_em = timezone.now()
    lancamento.postado_por = (
        usuario if getattr(usuario, 'is_authenticated', False) else None
    )
    lancamento.save(update_fields=['status', 'postado_em', 'postado_por', 'atualizado_em'])
    return lancamento


@transaction.atomic
def estornar_lancamento(lancamento: LancamentoContabil, *, motivo: str = '', usuario=None):
    if lancamento.status != LancamentoContabil.Status.POSTADO:
        raise ValidationError({'status': 'Só lançamento postado pode ser estornado.'})
    inverso = criar_lancamento(
        dados={
            'empresa': lancamento.empresa_id,
            'data': timezone.localdate(),
            'historico': f'Estorno de {lancamento.numero}: {lancamento.historico}',
            'origem': LancamentoContabil.Origem.ESTORNO,
            'referencia': f'estorno:{lancamento.pk}',
            'partidas': [
                {
                    'conta': p.conta_id,
                    'tipo': 'C' if p.tipo == 'D' else 'D',
                    'valor': p.valor,
                }
                for p in lancamento.partidas.all()
            ],
        },
        usuario=usuario,
        postar=True,
    )
    inverso.estorno_de = lancamento
    inverso.motivo_estorno = str(motivo or '')
    inverso.save(update_fields=['estorno_de', 'motivo_estorno'])
    lancamento.status = LancamentoContabil.Status.ESTORNADO
    lancamento.motivo_estorno = str(motivo or '')
    lancamento.save(update_fields=['status', 'motivo_estorno', 'atualizado_em'])
    return inverso


# ---------------------------------------------------------------------------
# Lancamentos automaticos a partir de NF-e e baixas financeiras
# ---------------------------------------------------------------------------


def _mapeamento(empresa_id: int, evento: str):
    return (
        MapeamentoContabil.objects.filter(
            empresa_id=empresa_id, evento=evento, ativo=True,
        )
        .select_related('conta_debito', 'conta_credito')
        .first()
    )


def gerar_lancamentos_automaticos(*, empresa, ano: int, mes: int, usuario=None) -> dict:
    from apps.financeiro.models import BaixaFinanceira, TituloFinanceiro
    from apps.fiscal.models import NFeEntrada, NFeSaida

    inicio, fim = _periodo(ano, mes)
    criados = existentes = ignorados = 0
    mensagens: list[str] = []

    def lancar(evento, referencia, data, historico, valor, origem):
        nonlocal criados, existentes, ignorados
        valor = _dec(valor)
        if valor <= ZERO:
            ignorados += 1
            return
        if LancamentoContabil.objects.filter(
            empresa=empresa, origem=origem, referencia=referencia,
        ).exists():
            existentes += 1
            return
        mapa = _mapeamento(empresa.id, evento)
        if mapa is None:
            ignorados += 1
            mensagens.append(f'Sem mapeamento contábil para {evento}; {referencia} ignorado.')
            return
        criar_lancamento(
            dados={
                'empresa': empresa.id, 'data': data, 'historico': historico,
                'origem': origem, 'referencia': referencia,
                'partidas': [
                    {'conta': mapa.conta_debito_id, 'tipo': 'D', 'valor': valor},
                    {'conta': mapa.conta_credito_id, 'tipo': 'C', 'valor': valor},
                ],
            },
            usuario=usuario, postar=True,
        )
        criados += 1

    for nfe in NFeSaida.objects.filter(
        empresa_emitente=empresa, data__gte=inicio, data__lte=fim,
        status_emissao_sefaz='AUTORIZADA_PRODUCAO',
    ).select_related('cliente'):
        nome = nfe.cliente.razao_social if nfe.cliente_id else 'cliente'
        lancar(
            MapeamentoContabil.Evento.VENDA_NFE, f'nfe-saida:{nfe.pk}', nfe.data,
            f'Venda NF-e {nfe.numero_nfe or nfe.numero} - {nome}',
            nfe.valor_total, LancamentoContabil.Origem.NFE_SAIDA,
        )

    for nfe in NFeEntrada.objects.filter(
        data__gte=inicio, data__lte=fim,
        status_operacional='AUTORIZADA_PRODUCAO',
    ).select_related('fornecedor', 'empresa_emitente'):
        # Entrada de terceiro nao tem empresa_emitente propria; so contabiliza
        # na empresa ativa quando nao e entrada propria de outra empresa.
        if nfe.empresa_emitente_id and nfe.empresa_emitente_id != empresa.id:
            continue
        nome = nfe.fornecedor.razao_social if nfe.fornecedor_id else 'fornecedor'
        lancar(
            MapeamentoContabil.Evento.COMPRA_NFE, f'nfe-entrada:{nfe.pk}', nfe.data,
            f'Compra NF-e {nfe.numero} - {nome}',
            nfe.valor_total, LancamentoContabil.Origem.NFE_ENTRADA,
        )

    for baixa in BaixaFinanceira.objects.filter(
        empresa=empresa, data_baixa__gte=inicio, data_baixa__lte=fim,
        estornada=False, titulo__isnull=False,
    ).select_related('titulo'):
        titulo = baixa.titulo
        if titulo.tipo == TituloFinanceiro.Tipo.RECEBER:
            evento = MapeamentoContabil.Evento.RECEBIMENTO
            historico = f'Recebimento título {titulo.numero}'
        else:
            evento = MapeamentoContabil.Evento.PAGAMENTO
            historico = f'Pagamento título {titulo.numero}'
        lancar(
            evento, f'baixa:{baixa.pk}', baixa.data_baixa, historico,
            baixa.valor, LancamentoContabil.Origem.FINANCEIRO,
        )

    return {
        'criados': criados, 'existentes': existentes,
        'ignorados': ignorados, 'mensagens': mensagens[:20],
    }


# ---------------------------------------------------------------------------
# Relatorios: balancete, razao, DRE, balanco
# ---------------------------------------------------------------------------


def _movimentos(empresa_id: int, ate: date | None = None, desde: date | None = None):
    """Debitos/creditos por conta: partidas postadas + lancamento legado."""
    debitos: dict[int, Decimal] = defaultdict(lambda: ZERO)
    creditos: dict[int, Decimal] = defaultdict(lambda: ZERO)
    partidas = PartidaContabil.objects.filter(
        lancamento__empresa_id=empresa_id,
        lancamento__status__in=[
            LancamentoContabil.Status.POSTADO,
            LancamentoContabil.Status.ESTORNADO,
        ],
    )
    if desde:
        partidas = partidas.filter(lancamento__data__gte=desde)
    if ate:
        partidas = partidas.filter(lancamento__data__lte=ate)
    for conta_id, tipo, valor in partidas.values_list('conta_id', 'tipo', 'valor'):
        if tipo == 'D':
            debitos[conta_id] += valor
        else:
            creditos[conta_id] += valor
    legado = Lancamento.objects.filter(empresa_id=empresa_id)
    if desde:
        legado = legado.filter(data__gte=desde)
    if ate:
        legado = legado.filter(data__lte=ate)
    for conta_id, tipo, valor in legado.values_list('conta_id', 'tipo', 'valor'):
        if tipo == 'D':
            debitos[conta_id] += valor
        else:
            creditos[conta_id] += valor
    return debitos, creditos


def _saldo_natureza(conta: PlanoConta, debitos: Decimal, creditos: Decimal) -> Decimal:
    if conta.natureza == 'C' or conta.grupo in ('2', '3'):
        return creditos - debitos
    return debitos - creditos


def montar_balancete(*, empresa_id: int, ano: int, mes: int) -> dict:
    inicio, fim = _periodo(ano, mes)
    d_ant, c_ant = _movimentos(empresa_id, ate=inicio - timezone.timedelta(days=1))
    d_mes, c_mes = _movimentos(empresa_id, desde=inicio, ate=fim)
    conta_ids = set(d_ant) | set(c_ant) | set(d_mes) | set(c_mes)
    contas = {c.id: c for c in PlanoConta.objects.filter(pk__in=conta_ids)}
    linhas = []
    for cid in sorted(conta_ids, key=lambda i: contas[i].codigo if i in contas else ''):
        conta = contas.get(cid)
        if conta is None:
            continue
        anterior = _saldo_natureza(conta, d_ant[cid], c_ant[cid])
        atual = _saldo_natureza(
            conta, d_ant[cid] + d_mes[cid], c_ant[cid] + c_mes[cid],
        )
        linhas.append({
            'conta_id': conta.id, 'codigo': conta.codigo, 'nome': conta.nome,
            'natureza': conta.natureza or ('C' if conta.grupo in ('2', '3') else 'D'),
            'saldo_anterior': str(anterior), 'debitos': str(d_mes[cid]),
            'creditos': str(c_mes[cid]), 'saldo_atual': str(atual),
        })
    return {
        'competencia': f'{ano:04d}-{mes:02d}', 'linhas': linhas,
        'totais': {
            'debitos': str(sum(d_mes.values(), ZERO)),
            'creditos': str(sum(c_mes.values(), ZERO)),
        },
    }


def montar_razao(*, empresa_id: int, conta_id: int, ano: int, mes: int) -> dict:
    inicio, fim = _periodo(ano, mes)
    conta = PlanoConta.objects.filter(pk=conta_id).first()
    if conta is None:
        raise ValidationError({'conta': 'Conta não encontrada.'})
    d_ant, c_ant = _movimentos(empresa_id, ate=inicio - timezone.timedelta(days=1))
    saldo = _saldo_natureza(conta, d_ant[conta.id], c_ant[conta.id])
    linhas = []
    partidas = (
        PartidaContabil.objects.filter(
            conta=conta, lancamento__empresa_id=empresa_id,
            lancamento__data__gte=inicio, lancamento__data__lte=fim,
            lancamento__status__in=[
                LancamentoContabil.Status.POSTADO,
                LancamentoContabil.Status.ESTORNADO,
            ],
        )
        .select_related('lancamento')
        .order_by('lancamento__data', 'lancamento__id', 'id')
    )
    for p in partidas:
        efeito = p.valor if (p.tipo == 'D') == (conta.natureza != 'C') else -p.valor
        if conta.natureza == 'C':
            efeito = p.valor if p.tipo == 'C' else -p.valor
        saldo += efeito
        linhas.append({
            'data': p.lancamento.data.isoformat(),
            'numero': p.lancamento.numero,
            'historico': p.historico or p.lancamento.historico,
            'tipo': p.tipo, 'valor': str(p.valor), 'saldo': str(saldo),
        })
    return {
        'conta': {'id': conta.id, 'codigo': conta.codigo, 'nome': conta.nome},
        'competencia': f'{ano:04d}-{mes:02d}', 'linhas': linhas,
        'saldo_final': str(saldo),
    }


def _saldos_por_grupo(empresa_id: int, desde: date | None, ate: date):
    debitos, creditos = _movimentos(empresa_id, desde=desde, ate=ate)
    contas = {c.id: c for c in PlanoConta.objects.filter(pk__in=set(debitos) | set(creditos))}
    por_conta = {}
    for cid, conta in contas.items():
        por_conta[cid] = (conta, _saldo_natureza(conta, debitos[cid], creditos[cid]))
    return por_conta


def montar_dre(*, empresa_id: int, ano: int, mes: int) -> dict:
    inicio, fim = _periodo(ano, mes)
    por_conta = _saldos_por_grupo(empresa_id, inicio, fim)
    receitas, custos = [], []
    for conta, saldo in sorted(por_conta.values(), key=lambda x: x[0].codigo):
        if saldo == ZERO:
            continue
        linha = {'codigo': conta.codigo, 'nome': conta.nome, 'valor': str(saldo)}
        if conta.grupo == '3':
            # Deducoes (natureza D dentro de receita) entram negativas.
            if conta.natureza == 'D':
                linha['valor'] = str(-saldo)
            receitas.append(linha)
        elif conta.grupo == '4':
            custos.append(linha)
    total_receitas = sum((Decimal(l['valor']) for l in receitas), ZERO)
    total_custos = sum((Decimal(l['valor']) for l in custos), ZERO)
    return {
        'competencia': f'{ano:04d}-{mes:02d}',
        'receitas': receitas, 'custos_despesas': custos,
        'total_receitas': str(total_receitas),
        'total_custos_despesas': str(total_custos),
        'resultado': str(total_receitas - total_custos),
    }


def montar_balanco(*, empresa_id: int, ano: int, mes: int) -> dict:
    _, fim = _periodo(ano, mes)
    por_conta = _saldos_por_grupo(empresa_id, None, fim)
    ativo, passivo, patrimonio = [], [], []
    resultado_acumulado = ZERO
    for conta, saldo in sorted(por_conta.values(), key=lambda x: x[0].codigo):
        if conta.grupo == '3':
            resultado_acumulado += -saldo if conta.natureza == 'D' else saldo
            continue
        if conta.grupo == '4':
            resultado_acumulado -= saldo
            continue
        if saldo == ZERO:
            continue
        linha = {'codigo': conta.codigo, 'nome': conta.nome, 'valor': str(saldo)}
        if conta.grupo == '1':
            ativo.append(linha)
        elif conta.codigo.startswith('2.3'):
            patrimonio.append(linha)
        elif conta.grupo == '2':
            passivo.append(linha)
    total_ativo = sum((Decimal(l['valor']) for l in ativo), ZERO)
    total_passivo = sum((Decimal(l['valor']) for l in passivo), ZERO)
    total_pl = sum((Decimal(l['valor']) for l in patrimonio), ZERO)
    total_passivo_pl = total_passivo + total_pl + resultado_acumulado
    diferenca = total_ativo - total_passivo_pl
    return {
        'competencia': f'{ano:04d}-{mes:02d}',
        'ativo': ativo, 'passivo': passivo, 'patrimonio': patrimonio,
        'total_ativo': str(total_ativo),
        'total_passivo_pl': str(total_passivo_pl),
        'resultado_acumulado': str(resultado_acumulado),
        'diferenca': str(diferenca),
        'confere': diferenca == ZERO,
    }


# ---------------------------------------------------------------------------
# SPED: geracao ECD, reaproveitamento EFD ICMS/IPI e pre-validacao
# ---------------------------------------------------------------------------


def _pipe(*campos) -> str:
    return '|' + '|'.join('' if c is None else str(c) for c in campos) + '|'


def _valor_sped(valor: Decimal) -> str:
    return f'{Decimal(valor).quantize(Decimal("0.01")):.2f}'.replace('.', ',')


def gerar_ecd_txt(*, empresa, ano: int, mes: int) -> str:
    """ECD estrutural (bloco I) a partir dos lancamentos postados.

    Previa para conferencia do contador: layout simplificado, sem assinatura
    nem transmissao. A validacao oficial e no PVA da ECD.
    """
    inicio, fim = _periodo(ano, mes)
    cnpj = ''.join(c for c in str(empresa.cnpj or '') if c.isdigit())
    linhas = [
        _pipe('0000', 'LECD', inicio.strftime('%d%m%Y'), fim.strftime('%d%m%Y'),
              (empresa.razao_social or '')[:100], cnpj, (empresa.uf or 'SP').upper(),
              (empresa.ie or ''), '', '0', '0', '0', '0', '0', '0', '0', '0', ''),
        _pipe('0001', '0'),
        _pipe('I001', '0'),
        _pipe('I010', 'G', '9.00'),
    ]
    contas = list(PlanoConta.objects.filter(ativa=True).order_by('codigo'))
    for conta in contas:
        linhas.append(_pipe(
            'I050', inicio.strftime('%d%m%Y'),
            {'1': '01', '2': '02', '3': '04', '4': '04'}.get(conta.grupo, '05'),
            'A' if conta.analitica else 'S', conta.codigo.count('.') + 1,
            conta.codigo, conta.codigo.rsplit('.', 1)[0] if '.' in conta.codigo else '',
            conta.nome[:100],
        ))
        if conta.conta_referencial:
            linhas.append(_pipe('I051', '', '', conta.conta_referencial))
    balancete = montar_balancete(empresa_id=empresa.id, ano=ano, mes=mes)
    linhas.append(_pipe('I150', inicio.strftime('%d%m%Y'), fim.strftime('%d%m%Y')))
    for linha in balancete['linhas']:
        natureza = linha['natureza']
        linhas.append(_pipe(
            'I155', linha['codigo'], '',
            _valor_sped(abs(Decimal(linha['saldo_anterior']))),
            natureza if Decimal(linha['saldo_anterior']) >= 0 else ('C' if natureza == 'D' else 'D'),
            _valor_sped(Decimal(linha['debitos'])),
            _valor_sped(Decimal(linha['creditos'])),
            _valor_sped(abs(Decimal(linha['saldo_atual']))),
            natureza if Decimal(linha['saldo_atual']) >= 0 else ('C' if natureza == 'D' else 'D'),
        ))
    lancamentos = (
        LancamentoContabil.objects.filter(
            empresa=empresa, data__gte=inicio, data__lte=fim,
            status__in=[
                LancamentoContabil.Status.POSTADO,
                LancamentoContabil.Status.ESTORNADO,
            ],
        )
        .prefetch_related('partidas__conta')
        .order_by('data', 'id')
    )
    for lancamento in lancamentos:
        linhas.append(_pipe(
            'I200', lancamento.numero, lancamento.data.strftime('%d%m%Y'),
            _valor_sped(lancamento.valor_total), 'N',
        ))
        for partida in lancamento.partidas.all():
            linhas.append(_pipe(
                'I250', partida.conta.codigo, '', _valor_sped(partida.valor),
                partida.tipo, '', '', (partida.historico or lancamento.historico)[:255],
            ))
    linhas.append(_pipe('I990', '0'))
    # Encerramento com contadores por registro (bloco 9).
    contadores: dict[str, int] = defaultdict(int)
    for linha in linhas:
        contadores[linha.split('|')[1]] += 1
    contadores['9001'] = 1
    contadores['9900'] = len(contadores) + 2  # inclui 9900 e 9999
    contadores['9999'] = 1
    linhas.append(_pipe('9001', '0'))
    for registro in sorted(contadores):
        linhas.append(_pipe('9900', registro, contadores[registro]))
    linhas.append(_pipe('9999', len(linhas) + 1))
    return '\r\n'.join(linhas) + '\r\n'


def validar_arquivo_sped(conteudo: str) -> dict:
    """Pre-validacao estrutural interna (nao substitui o PVA)."""
    erros: list[str] = []
    avisos: list[str] = []
    linhas = [l for l in (conteudo or '').splitlines() if l.strip()]
    if not linhas:
        return {'ok': False, 'erros': ['Arquivo vazio.'], 'avisos': []}
    registros = []
    for i, linha in enumerate(linhas, start=1):
        if not (linha.startswith('|') and linha.endswith('|')):
            erros.append(f'Linha {i}: fora do formato |REG|...|.')
            continue
        registros.append(linha.split('|')[1])
    if registros and registros[0] != '0000':
        erros.append('Primeiro registro deve ser 0000 (abertura).')
    if registros and registros[-1] != '9999':
        erros.append('Ultimo registro deve ser 9999 (encerramento).')
    # Contadores 9900 x ocorrencias reais.
    contadores: dict[str, int] = defaultdict(int)
    for registro in registros:
        contadores[registro] += 1
    for linha in linhas:
        campos = linha.split('|')
        if len(campos) > 3 and campos[1] == '9900':
            registro, qtd = campos[2], campos[3]
            if qtd.isdigit() and contadores.get(registro, 0) != int(qtd):
                erros.append(
                    f'Contador 9900 de {registro}: declarado {qtd}, '
                    f'real {contadores.get(registro, 0)}.',
                )
    for linha in linhas:
        campos = linha.split('|')
        if len(campos) > 2 and campos[1] == '9999' and campos[2].isdigit():
            if int(campos[2]) != len(linhas):
                erros.append(
                    f'Registro 9999 declara {campos[2]} linhas; arquivo tem {len(linhas)}.',
                )
    if 'I200' in contadores and 'I250' not in contadores:
        erros.append('ECD com lancamentos (I200) sem partidas (I250).')
    if 'C100' in contadores:
        avisos.append('Arquivo EFD: conferir documentos no PVA antes da entrega.')
    return {'ok': not erros, 'erros': erros[:50], 'avisos': avisos}


def prazo_obrigacao(tipo: str, ano: int, mes: int) -> date:
    """Prazo usual de entrega (referencia interna; confirmar no calendario
    oficial - o contador valida)."""
    # Competencia de dezembro: ECD/ECF anuais vencem no ano seguinte.
    if tipo in (ObrigacaoSped.Tipo.ECD, ObrigacaoSped.Tipo.ECF):
        return date(ano + 1, 5 if tipo == ObrigacaoSped.Tipo.ECD else 7, 31)
    ano_prazo, mes_prazo = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    dia = 15 if tipo == ObrigacaoSped.Tipo.EFD_REINF else 20
    if tipo == ObrigacaoSped.Tipo.EFD_CONTRIBUICOES:
        dia = 15
        ano_prazo, mes_prazo = (ano + 1, 1) if mes >= 11 else (ano, mes + 2)
    ultimo = calendar.monthrange(ano_prazo, mes_prazo)[1]
    return date(ano_prazo, mes_prazo, min(dia, ultimo))


@transaction.atomic
def gerar_obrigacao_sped(obrigacao: ObrigacaoSped) -> ObrigacaoSped:
    empresa = obrigacao.empresa
    if obrigacao.tipo == ObrigacaoSped.Tipo.ECD:
        conteudo = gerar_ecd_txt(empresa=empresa, ano=obrigacao.ano, mes=obrigacao.mes)
        nome = f'ECD_{obrigacao.competencia}.txt'
    elif obrigacao.tipo == ObrigacaoSped.Tipo.EFD_ICMS_IPI:
        from apps.apuracao_fiscal.models import ApuracaoFiscal
        from apps.fiscal.services.sped_efd_icms_ipi_txt import (
            gerar_sped_efd_icms_ipi_txt,
            nome_arquivo_sped,
        )

        inicio, fim = _periodo(obrigacao.ano, obrigacao.mes)
        apuracao = (
            ApuracaoFiscal.objects.filter(
                empresa=empresa, data_inicio__lte=inicio, data_fim__gte=fim,
                status=ApuracaoFiscal.Status.FECHADO,
            )
            .order_by('-id')
            .first()
        )
        if apuracao is None:
            raise ValidationError(
                {'tipo': 'EFD ICMS/IPI exige apuração fiscal FECHADA da competência.'},
            )
        conteudo = gerar_sped_efd_icms_ipi_txt(apuracao)
        nome = nome_arquivo_sped(apuracao)
    else:
        raise ValidationError(
            {'tipo': (
                f'Geração automática de {obrigacao.get_tipo_display()} ainda não '
                'existe; a obrigação fica sob controle de prazo/status e o '
                'arquivo é gerado pelo contador.'
            )},
        )
    validacao = validar_arquivo_sped(conteudo)
    obrigacao.conteudo_arquivo = conteudo
    obrigacao.arquivo_nome = nome
    obrigacao.hash_arquivo = hashlib.sha256(conteudo.encode('utf-8')).hexdigest()
    obrigacao.linhas = len([l for l in conteudo.splitlines() if l.strip()])
    obrigacao.validacao_json = validacao
    obrigacao.gerado_em = timezone.now()
    obrigacao.status = (
        ObrigacaoSped.Status.VALIDADO if validacao['ok']
        else ObrigacaoSped.Status.GERADO
    )
    obrigacao.save()
    return obrigacao


# ---------------------------------------------------------------------------
# Painel BI
# ---------------------------------------------------------------------------


def montar_painel_contabil(*, empresa, ano: int, mes: int) -> dict:
    inicio, fim = _periodo(ano, mes)
    lancamentos = LancamentoContabil.objects.filter(
        empresa=empresa, data__gte=inicio, data__lte=fim,
    )
    postados = lancamentos.filter(status=LancamentoContabil.Status.POSTADO)
    valor_postado = sum((l.valor_total for l in postados.prefetch_related('partidas')), ZERO)
    dre = montar_dre(empresa_id=empresa.id, ano=ano, mes=mes)
    hoje = timezone.localdate()
    obrigacoes = list(
        ObrigacaoSped.objects.filter(empresa=empresa)
        .order_by('-ano', '-mes', 'tipo')[:12]
    )
    pendentes = [o for o in obrigacoes if o.status == ObrigacaoSped.Status.PENDENTE]
    vencidas = [o for o in pendentes if o.prazo and o.prazo < hoje]
    eventos = {e.value for e in MapeamentoContabil.Evento}
    mapeados = set(
        MapeamentoContabil.objects.filter(empresa=empresa, ativo=True)
        .values_list('evento', flat=True)
    )
    faltantes = sorted(eventos - mapeados)
    pendencias = []
    if faltantes:
        pendencias.append({
            'tipo': 'MAPEAMENTO',
            'titulo': f'{len(faltantes)} evento(s) sem mapeamento contábil',
            'detalhe': ', '.join(faltantes),
        })
    rascunhos = lancamentos.filter(status=LancamentoContabil.Status.RASCUNHO).count()
    if rascunhos:
        pendencias.append({
            'tipo': 'RASCUNHO',
            'titulo': f'{rascunhos} lançamento(s) em rascunho na competência',
            'detalhe': 'Poste ou exclua antes de fechar o período.',
        })
    for obrigacao in vencidas:
        pendencias.append({
            'tipo': 'SPED_VENCIDO',
            'titulo': f'{obrigacao.get_tipo_display()} {obrigacao.competencia} vencido',
            'detalhe': f'Prazo de referência {obrigacao.prazo:%d/%m/%Y}.',
        })
    if not PlanoConta.objects.exists():
        pendencias.append({
            'tipo': 'PLANO',
            'titulo': 'Plano de contas vazio',
            'detalhe': 'Semeie o plano referencial para começar.',
        })
    return {
        'competencia': f'{ano:04d}-{mes:02d}',
        'kpis': {
            'lancamentos_mes': lancamentos.count(),
            'postados': postados.count(),
            'rascunhos': rascunhos,
            'valor_postado': str(valor_postado),
            'resultado_mes': dre['resultado'],
            'obrigacoes_pendentes': len(pendentes),
            'obrigacoes_vencidas': len(vencidas),
            'mapeamentos_faltantes': len(faltantes),
        },
        'pendencias': pendencias,
        'ultimos_lancamentos': list(
            lancamentos.prefetch_related('partidas__conta').order_by('-data', '-id')[:10]
        ),
        'obrigacoes': obrigacoes,
    }
