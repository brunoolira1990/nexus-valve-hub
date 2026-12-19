"""Conciliação bancária manual — Etapa 5, item 1.

Importação de extrato OFX/CSV para uma conta financeira, sugestão de vínculo
contra BaixaFinanceira (por valor/data/descrição, com confirmação manual) e
resolução de pendências (vincular / ignorar / ponte).

Regra central: a conciliação só vincula/confirma. Baixa é um ato explícito —
nenhuma baixa é criada aqui, e uma baixa só pode estar vinculada a um único
lançamento de extrato (OneToOne em ConciliacaoVinculo).
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.auditoria.servico import (
    registrar_conciliacao_vinculo,
    registrar_extrato_bancario,
    registrar_lancamento_extrato,
    snapshot_conciliacao_vinculo,
    snapshot_extrato_bancario,
    snapshot_lancamento_extrato,
)
from apps.financeiro.constants import TipoMovimentoFinanceiro
from apps.financeiro.fluxo_caixa import (
    TIPOS_ENTRADA_CAIXA,
    TIPOS_SAIDA_CAIXA,
    calcular_resumo_saldo_conta,
)
from apps.financeiro.models import (
    BaixaFinanceira,
    ConciliacaoVinculo,
    ContaFinanceira,
    ExtratoBancario,
    LancamentoExtrato,
)

CENTAVO = Decimal('0.01')
TOLERANCIA_DIAS_PROVAVEL = 3
TAMANHO_MAXIMO_ARQUIVO = 5 * 1024 * 1024  # 5 MB


class ConciliacaoError(ValueError):
    pass


# ---------------------------------------------------------------------------
# Decodificação e detecção de formato
# ---------------------------------------------------------------------------

def decodificar_conteudo(conteudo_bytes: bytes) -> str:
    for encoding in ('utf-8-sig', 'utf-8', 'cp1252', 'latin-1'):
        try:
            return conteudo_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return conteudo_bytes.decode('latin-1', errors='replace')


def detectar_formato(arquivo_nome: str, texto: str) -> str:
    nome = (arquivo_nome or '').lower()
    if nome.endswith('.ofx'):
        return ExtratoBancario.Formato.OFX
    if nome.endswith('.csv'):
        return ExtratoBancario.Formato.CSV
    cabecalho = texto[:2048].upper()
    if 'OFXHEADER' in cabecalho or '<STMTTRN>' in cabecalho:
        return ExtratoBancario.Formato.OFX
    return ExtratoBancario.Formato.CSV


# ---------------------------------------------------------------------------
# Parser OFX (SGML — tags nem sempre fechadas)
# ---------------------------------------------------------------------------

_CAMPO_OFX_RE = re.compile(r'<([A-Z0-9_]+)>([^<]*)', re.IGNORECASE)
_BLOCO_OFX_RE = re.compile(r'<STMTTRN>(.*?)(?=<STMTTRN>|</BANKTRANLIST>|$)', re.DOTALL | re.IGNORECASE)


def _parse_data_ofx(valor: str) -> date:
    digitos = re.sub(r'\D', '', valor or '')[:8]
    if len(digitos) != 8:
        raise ConciliacaoError(f'Data inválida no OFX: {valor!r}')
    try:
        return datetime.strptime(digitos, '%Y%m%d').date()
    except ValueError:
        raise ConciliacaoError(f'Data inválida no OFX: {valor!r}')


def parse_ofx(texto: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Retorna (linhas, erros). Linha: data, valor, descricao, documento, fitid."""
    blocos = _BLOCO_OFX_RE.findall(texto)
    if not blocos:
        raise ConciliacaoError('Arquivo OFX sem lançamentos (<STMTTRN> não encontrado).')
    linhas: list[dict[str, Any]] = []
    erros: list[dict[str, Any]] = []
    for indice, bloco in enumerate(blocos, start=1):
        campos = {chave.upper(): valor.strip() for chave, valor in _CAMPO_OFX_RE.findall(bloco)}
        try:
            if 'DTPOSTED' not in campos:
                raise ConciliacaoError('Data (DTPOSTED) ausente.')
            if 'TRNAMT' not in campos:
                raise ConciliacaoError('Valor (TRNAMT) ausente.')
            data = _parse_data_ofx(campos['DTPOSTED'])
            valor = Decimal(campos['TRNAMT'].replace(',', '.')).quantize(CENTAVO, rounding=ROUND_HALF_UP)
            if valor == 0:
                raise ConciliacaoError('Valor zero.')
            nome = campos.get('NAME', '')
            memo = campos.get('MEMO', '')
            descricao = ' — '.join(part for part in (nome, memo) if part)
            linhas.append({
                'data': data,
                'valor': valor,
                'descricao': descricao[:255],
                'documento': campos.get('CHECKNUM', ''),
                'fitid': campos.get('FITID', ''),
            })
        except (ConciliacaoError, InvalidOperation) as exc:
            erros.append({'linha': indice, 'motivo': str(exc)})
    return linhas, erros


# ---------------------------------------------------------------------------
# Parser CSV (delimitador ; ou ,; datas dd/mm/aaaa ou aaaa-mm-dd)
# ---------------------------------------------------------------------------

_ALIASES_COLUNAS = {
    'data': {'data', 'data_postagem', 'data_lancamento', 'data_transacao', 'data_movimentacao', 'dt', 'date'},
    'valor': {'valor', 'amount', 'value', 'vlr'},
    'descricao': {'descricao', 'historico', 'memo', 'name', 'descricao_lancamento'},
    'documento': {'documento', 'doc', 'fitid', 'id', 'nsu', 'numero_documento'},
    'tipo': {'tipo', 'type', 'trntype', 'debito_credito', 'd_c'},
}


def _normalizar_cabecalho(valor: str) -> str:
    sem_acento = unicodedata.normalize('NFKD', valor or '').encode('ascii', 'ignore').decode('ascii')
    return sem_acento.strip().lower().replace(' ', '_')


def _parse_data_csv(valor: str) -> date:
    valor = (valor or '').strip()
    for formato in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%y'):
        try:
            return datetime.strptime(valor, formato).date()
        except ValueError:
            continue
    raise ConciliacaoError(f'Data inválida: {valor!r}')


def _parse_valor_br(valor: str) -> Decimal:
    texto = (valor or '').strip().replace('R$', '').replace('\xa0', '').replace(' ', '')
    if not texto:
        raise ConciliacaoError('Valor ausente.')
    if ',' in texto and '.' in texto:
        texto = texto.replace('.', '').replace(',', '.')
    elif ',' in texto:
        texto = texto.replace(',', '.')
    try:
        return Decimal(texto).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise ConciliacaoError(f'Valor inválido: {valor!r}')


def parse_csv(texto: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    linhas_brutas = [linha for linha in texto.splitlines() if linha.strip()]
    if not linhas_brutas:
        raise ConciliacaoError('Arquivo CSV vazio.')
    primeira = linhas_brutas[0]
    delimitador = ';' if primeira.count(';') >= primeira.count(',') else ','
    leitor = csv.reader(io.StringIO(texto), delimiter=delimitador)
    linhas_csv = [linha for linha in leitor if any(celula.strip() for celula in linha)]
    if not linhas_csv:
        raise ConciliacaoError('Arquivo CSV vazio.')
    cabecalho = [_normalizar_cabecalho(celula) for celula in linhas_csv[0]]
    colunas: dict[str, int] = {}
    for indice, nome in enumerate(cabecalho):
        for campo, aliases in _ALIASES_COLUNAS.items():
            if nome in aliases and campo not in colunas:
                colunas[campo] = indice
    if 'data' not in colunas or 'valor' not in colunas:
        raise ConciliacaoError(
            'Cabeçalho não reconhecido: o CSV precisa ter ao menos as colunas '
            'de data e valor (ex.: data;descricao;valor).'
        )
    linhas: list[dict[str, Any]] = []
    erros: list[dict[str, Any]] = []
    for numero, linha in enumerate(linhas_csv[1:], start=2):
        try:
            data = _parse_data_csv(linha[colunas['data']])
            valor = _parse_valor_br(linha[colunas['valor']])
            if valor == 0:
                raise ConciliacaoError('Valor zero.')
            if 'tipo' in colunas:
                tipo_raw = (linha[colunas['tipo']] or '').strip().upper()
                if tipo_raw in {'D', 'DEBITO', 'DÉBITO', 'SAIDA', 'SAÍDA', 'DEB'}:
                    valor = -abs(valor)
                elif tipo_raw in {'C', 'CREDITO', 'CRÉDITO', 'ENTRADA', 'CRE'}:
                    valor = abs(valor)
            descricao = ''
            if 'descricao' in colunas:
                descricao = (linha[colunas['descricao']] or '').strip()
            documento = ''
            if 'documento' in colunas:
                documento = (linha[colunas['documento']] or '').strip()
            linhas.append({
                'data': data,
                'valor': valor,
                'descricao': descricao[:255],
                'documento': documento[:80],
                'fitid': documento[:80] if (
                    'documento' in colunas
                    and cabecalho[colunas['documento']] in {'fitid', 'id', 'nsu'}
                ) else '',
            })
        except (ConciliacaoError, IndexError) as exc:
            erros.append({'linha': numero, 'motivo': str(exc)})
    return linhas, erros


# ---------------------------------------------------------------------------
# Importação
# ---------------------------------------------------------------------------

def _chave_dedupe(linha: dict[str, Any]) -> tuple:
    if linha.get('fitid'):
        return ('fitid', linha['fitid'])
    return ('conteudo', linha['data'], linha['valor'], linha['descricao'], linha['documento'])


def _ja_importado(conta: ContaFinanceira, linha: dict[str, Any]) -> bool:
    base = LancamentoExtrato.objects.filter(extrato__conta_financeira=conta)
    if linha.get('fitid'):
        return base.filter(fitid=linha['fitid']).exists()
    return base.filter(
        data=linha['data'],
        valor=linha['valor'],
        descricao=linha['descricao'],
        documento=linha['documento'],
    ).exists()


@transaction.atomic
def importar_extrato(
    *,
    conta: ContaFinanceira,
    arquivo_nome: str,
    conteudo_bytes: bytes,
    usuario=None,
) -> tuple[ExtratoBancario, dict[str, Any]]:
    if len(conteudo_bytes) > TAMANHO_MAXIMO_ARQUIVO:
        raise ConciliacaoError('Arquivo maior que 5 MB.')
    texto = decodificar_conteudo(conteudo_bytes)
    formato = detectar_formato(arquivo_nome, texto)
    if formato == ExtratoBancario.Formato.OFX:
        linhas, erros = parse_ofx(texto)
    else:
        linhas, erros = parse_csv(texto)
    if not linhas:
        detalhe = '; '.join(f"linha {e['linha']}: {e['motivo']}" for e in erros[:5])
        raise ConciliacaoError(
            'Nenhum lançamento válido no arquivo.' + (f' {detalhe}' if detalhe else '')
        )
    # Dedupe: contra o banco e dentro do próprio arquivo.
    novas: list[dict[str, Any]] = []
    vistos: set[tuple] = set()
    duplicados = 0
    for linha in linhas:
        chave = _chave_dedupe(linha)
        if chave in vistos or _ja_importado(conta, linha):
            duplicados += 1
            continue
        vistos.add(chave)
        novas.append(linha)
    if not novas:
        raise ConciliacaoError('Todos os lançamentos do arquivo já haviam sido importados.')
    extrato = ExtratoBancario.objects.create(
        conta_financeira=conta,
        arquivo_nome=arquivo_nome,
        formato=formato,
        criado_por=usuario,
    )
    for linha in novas:
        LancamentoExtrato.objects.create(
            extrato=extrato,
            data=linha['data'],
            valor=linha['valor'],
            descricao=linha['descricao'],
            documento=linha['documento'],
            fitid=linha['fitid'],
            tipo=LancamentoExtrato.Tipo.CREDITO if linha['valor'] > 0 else LancamentoExtrato.Tipo.DEBITO,
        )
    registrar_extrato_bancario(
        usuario=usuario,
        extrato=extrato,
        operacao='CREATE',
        estado_anterior={},
        acao='extrato_importado',
        anexos={
            '_detalhes': {
                'total_linhas': len(linhas),
                'importados': len(novas),
                'duplicados': duplicados,
                'erros': len(erros),
            }
        },
    )
    resumo = {
        'extrato_id': extrato.pk,
        'formato': formato,
        'total_linhas': len(linhas),
        'importados': len(novas),
        'duplicados': duplicados,
        'erros': erros,
    }
    return extrato, resumo


# ---------------------------------------------------------------------------
# Matching (sugestão de vínculo)
# ---------------------------------------------------------------------------

def _valor_efetivo_baixa(baixa: BaixaFinanceira) -> Decimal:
    total = (
        (baixa.valor or Decimal('0'))
        + (baixa.juros or Decimal('0'))
        + (baixa.multa or Decimal('0'))
        - (baixa.desconto or Decimal('0'))
    )
    return total.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _descricao_relacionada(lancamento: LancamentoExtrato, baixa: BaixaFinanceira) -> bool:
    texto = (lancamento.descricao or '').strip().lower()
    if not texto:
        return False
    titulo = baixa.titulo
    if titulo is None:
        return False
    candidatos: list[str] = []
    if getattr(titulo, 'numero_documento', None):
        candidatos.append(str(titulo.numero_documento))
    for pessoa in (getattr(titulo, 'cliente', None), getattr(titulo, 'fornecedor', None)):
        if pessoa is None:
            continue
        candidatos.append(str(pessoa))
        for campo in ('razao_social', 'nome_fantasia', 'nome'):
            valor = getattr(pessoa, campo, None)
            if valor:
                candidatos.append(str(valor))
    for candidato in candidatos:
        candidato = candidato.strip().lower()
        if len(candidato) >= 4 and candidato in texto:
            return True
    return False


_PONTUACAO_ORDEM = {'EXATA': 0, 'PROVAVEL': 1, 'POSSIVEL': 2}


def sugerir_vinculos(
    conta: ContaFinanceira,
    lancamento: LancamentoExtrato,
    limite: int = 3,
) -> list[dict[str, Any]]:
    """Sugestões de baixa para um lançamento pendente, ordenadas por relevância."""
    if lancamento.status != LancamentoExtrato.Status.PENDENTE:
        return []
    valor_abs = abs(lancamento.valor)
    tipos = TIPOS_ENTRADA_CAIXA if lancamento.valor > 0 else TIPOS_SAIDA_CAIXA
    candidatas = (
        BaixaFinanceira.objects
        .filter(
            conta_financeira=conta,
            estornada=False,
            tipo_movimento__in=tipos,
            vinculo_conciliacao__isnull=True,
        )
        .filter(Q(titulo__isnull=True) | Q(titulo__cancelado=False))
        .select_related('titulo', 'parcela')
    )
    sugestoes: list[dict[str, Any]] = []
    for baixa in candidatas:
        if baixa.valor == valor_abs:
            base_valor = 'valor'
        elif _valor_efetivo_baixa(baixa) == valor_abs:
            base_valor = 'valor_efetivo'
        else:
            continue
        diferenca_dias = abs((baixa.data_baixa - lancamento.data).days)
        if diferenca_dias == 0:
            pontuacao = 'EXATA'
        elif diferenca_dias <= TOLERANCIA_DIAS_PROVAVEL:
            pontuacao = 'PROVAVEL'
        else:
            pontuacao = 'POSSIVEL'
        sugestoes.append({
            'baixa': baixa,
            'pontuacao': pontuacao,
            'diferenca_dias': diferenca_dias,
            'base_valor': base_valor,
            'descricao_relacionada': _descricao_relacionada(lancamento, baixa),
        })
    sugestoes.sort(key=lambda item: (
        _PONTUACAO_ORDEM[item['pontuacao']],
        not item['descricao_relacionada'],
        item['diferenca_dias'],
        item['baixa'].pk,
    ))
    return sugestoes[:limite]


# ---------------------------------------------------------------------------
# Resolução de lançamentos
# ---------------------------------------------------------------------------

def _atualizar_status_extrato(extrato: ExtratoBancario) -> None:
    pendentes = LancamentoExtrato.objects.filter(
        extrato=extrato, status=LancamentoExtrato.Status.PENDENTE
    ).exists()
    novo_status = (
        ExtratoBancario.Status.EM_ANDAMENTO if pendentes else ExtratoBancario.Status.CONCILIADO
    )
    if extrato.status != novo_status:
        extrato.status = novo_status
        extrato.save(update_fields=['status'])


def _resolver_lancamento(lancamento: LancamentoExtrato, status: str, motivo: str, usuario=None) -> None:
    lancamento.status = status
    lancamento.motivo_resolucao = motivo or ''
    lancamento.resolvido_por = usuario
    lancamento.resolvido_em = timezone.now()
    lancamento.save(update_fields=['status', 'motivo_resolucao', 'resolvido_por', 'resolvido_em'])


def _auditar_resolucao(
    *,
    lancamento: LancamentoExtrato,
    lancamento_antes: dict,
    extrato_antes: dict,
    usuario,
    acao: str,
) -> None:
    """Registra a resolução no lançamento e, se o status mudou, no extrato."""
    registrar_lancamento_extrato(
        usuario=usuario,
        lancamento=lancamento,
        operacao='UPDATE',
        estado_anterior=lancamento_antes,
        acao=acao,
    )
    registrar_extrato_bancario(
        usuario=usuario,
        extrato=lancamento.extrato,
        operacao='UPDATE',
        estado_anterior=extrato_antes,
        acao=acao,
    )


@transaction.atomic
def vincular_lancamento(
    *,
    lancamento: LancamentoExtrato,
    baixa: BaixaFinanceira,
    usuario=None,
) -> ConciliacaoVinculo:
    lancamento = LancamentoExtrato.objects.select_for_update().get(pk=lancamento.pk)
    if lancamento.status != LancamentoExtrato.Status.PENDENTE:
        raise ConciliacaoError(
            f'Lançamento já resolvido (status atual: {lancamento.get_status_display()}).'
        )
    if baixa.estornada:
        raise ConciliacaoError('Baixa estornada não pode ser conciliada.')
    if baixa.conta_financeira_id != lancamento.extrato.conta_financeira_id:
        raise ConciliacaoError('A baixa pertence a outra conta financeira.')
    if ConciliacaoVinculo.objects.filter(baixa=baixa).exists():
        raise ConciliacaoError('Baixa já vinculada a outro lançamento de extrato.')
    tipos = TIPOS_ENTRADA_CAIXA if lancamento.valor > 0 else TIPOS_SAIDA_CAIXA
    if baixa.tipo_movimento not in tipos:
        sentido = 'entrada' if lancamento.valor > 0 else 'saída'
        raise ConciliacaoError(
            f'A baixa é {baixa.get_tipo_movimento_display()} e o lançamento é uma {sentido}.'
        )
    valor_abs = abs(lancamento.valor)
    if baixa.valor != valor_abs and _valor_efetivo_baixa(baixa) != valor_abs:
        raise ConciliacaoError(
            f'Valor do lançamento (R$ {valor_abs:.2f}) não confere com a baixa '
            f'(R$ {baixa.valor:.2f}; valor efetivo R$ {_valor_efetivo_baixa(baixa):.2f}).'
        )
    lancamento_antes = snapshot_lancamento_extrato(lancamento)
    extrato_antes = snapshot_extrato_bancario(lancamento.extrato)
    vinculo = ConciliacaoVinculo.objects.create(
        lancamento=lancamento,
        baixa=baixa,
        tipo=ConciliacaoVinculo.Tipo.BAIXA,
        criado_por=usuario,
    )
    _resolver_lancamento(lancamento, LancamentoExtrato.Status.CONCILIADO, '', usuario)
    _atualizar_status_extrato(lancamento.extrato)
    registrar_conciliacao_vinculo(
        usuario=usuario,
        vinculo=vinculo,
        operacao='CREATE',
        estado_anterior={},
        acao='conciliacao_vinculada',
    )
    _auditar_resolucao(
        lancamento=lancamento,
        lancamento_antes=lancamento_antes,
        extrato_antes=extrato_antes,
        usuario=usuario,
        acao='conciliacao_vinculada',
    )
    return vinculo


@transaction.atomic
def desvincular_lancamento(*, lancamento: LancamentoExtrato, usuario=None) -> None:
    """Reabre um lançamento resolvido (vínculo ou ponte), voltando a PENDENTE."""
    lancamento = LancamentoExtrato.objects.select_for_update().get(pk=lancamento.pk)
    vinculo = ConciliacaoVinculo.objects.filter(lancamento=lancamento).first()
    if vinculo is None and lancamento.status == LancamentoExtrato.Status.PENDENTE:
        raise ConciliacaoError('Lançamento já está pendente.')
    lancamento_antes = snapshot_lancamento_extrato(lancamento)
    extrato_antes = snapshot_extrato_bancario(lancamento.extrato)
    if vinculo is not None:
        registrar_conciliacao_vinculo(
            usuario=usuario,
            vinculo=vinculo,
            operacao='DELETE',
            estado_anterior=snapshot_conciliacao_vinculo(vinculo),
            estado_posterior={},
            acao='conciliacao_desvinculada',
        )
        vinculo.delete()
    lancamento.status = LancamentoExtrato.Status.PENDENTE
    lancamento.motivo_resolucao = ''
    lancamento.resolvido_por = None
    lancamento.resolvido_em = None
    lancamento.save(update_fields=['status', 'motivo_resolucao', 'resolvido_por', 'resolvido_em'])
    _atualizar_status_extrato(lancamento.extrato)
    _auditar_resolucao(
        lancamento=lancamento,
        lancamento_antes=lancamento_antes,
        extrato_antes=extrato_antes,
        usuario=usuario,
        acao='conciliacao_desvinculada',
    )


@transaction.atomic
def ignorar_lancamento(*, lancamento: LancamentoExtrato, motivo: str, usuario=None) -> None:
    motivo = (motivo or '').strip()
    if not motivo:
        raise ConciliacaoError('Informe o motivo para ignorar o lançamento.')
    lancamento = LancamentoExtrato.objects.select_for_update().get(pk=lancamento.pk)
    if lancamento.status != LancamentoExtrato.Status.PENDENTE:
        raise ConciliacaoError(
            f'Só é possível ignorar lançamento pendente (status atual: {lancamento.get_status_display()}).'
        )
    lancamento_antes = snapshot_lancamento_extrato(lancamento)
    extrato_antes = snapshot_extrato_bancario(lancamento.extrato)
    _resolver_lancamento(lancamento, LancamentoExtrato.Status.IGNORADO, motivo, usuario)
    _atualizar_status_extrato(lancamento.extrato)
    _auditar_resolucao(
        lancamento=lancamento,
        lancamento_antes=lancamento_antes,
        extrato_antes=extrato_antes,
        usuario=usuario,
        acao='lancamento_ignorado',
    )


@transaction.atomic
def criar_ponte(
    *,
    lancamento: LancamentoExtrato,
    tipo: str,
    motivo: str,
    categoria=None,
    centro_custo=None,
    observacoes: str = '',
    usuario=None,
) -> ConciliacaoVinculo:
    if tipo not in (ConciliacaoVinculo.Tipo.PONTE_TRANSITO, ConciliacaoVinculo.Tipo.PONTE_AJUSTE):
        raise ConciliacaoError('Tipo de ponte inválido.')
    motivo = (motivo or '').strip()
    if not motivo:
        raise ConciliacaoError('Informe o motivo da ponte.')
    lancamento = LancamentoExtrato.objects.select_for_update().get(pk=lancamento.pk)
    if lancamento.status != LancamentoExtrato.Status.PENDENTE:
        raise ConciliacaoError(
            f'Só é possível criar ponte para lançamento pendente (status atual: {lancamento.get_status_display()}).'
        )
    lancamento_antes = snapshot_lancamento_extrato(lancamento)
    extrato_antes = snapshot_extrato_bancario(lancamento.extrato)
    vinculo = ConciliacaoVinculo.objects.create(
        lancamento=lancamento,
        baixa=None,
        tipo=tipo,
        categoria=categoria,
        centro_custo=centro_custo,
        observacoes=(observacoes or '').strip(),
        criado_por=usuario,
    )
    _resolver_lancamento(lancamento, LancamentoExtrato.Status.PONTE, motivo, usuario)
    _atualizar_status_extrato(lancamento.extrato)
    registrar_conciliacao_vinculo(
        usuario=usuario,
        vinculo=vinculo,
        operacao='CREATE',
        estado_anterior={},
        acao='ponte_criada',
    )
    _auditar_resolucao(
        lancamento=lancamento,
        lancamento_antes=lancamento_antes,
        extrato_antes=extrato_antes,
        usuario=usuario,
        acao='ponte_criada',
    )
    return vinculo


# ---------------------------------------------------------------------------
# Resumo
# ---------------------------------------------------------------------------

def resumo_conciliacao(
    *,
    conta: ContaFinanceira,
    data_inicio: date,
    data_fim: date,
) -> dict[str, Any]:
    saldo = calcular_resumo_saldo_conta(conta, data_referencia=data_fim)
    linhas = LancamentoExtrato.objects.filter(
        extrato__conta_financeira=conta,
        data__gte=data_inicio,
        data__lte=data_fim,
    )
    entradas = linhas.filter(valor__gt=0).aggregate(total=Sum('valor'))['total'] or Decimal('0')
    saidas = linhas.filter(valor__lt=0).aggregate(total=Sum('valor'))['total'] or Decimal('0')
    por_status: dict[str, dict[str, Any]] = {}
    for codigo, _rotulo in LancamentoExtrato.Status.choices:
        qs = linhas.filter(status=codigo)
        por_status[codigo] = {
            'quantidade': qs.count(),
            'total': str(qs.aggregate(total=Sum('valor'))['total'] or Decimal('0')),
        }
    extrato_ids = list(linhas.values_list('extrato_id', flat=True).distinct())
    return {
        'conta': {
            'id': conta.pk,
            'nome': conta.nome,
            'banco': conta.banco,
            'agencia': conta.agencia,
            'conta': conta.conta,
            'saldo_inicial': str(conta.saldo_inicial) if conta.saldo_inicial is not None else None,
            'data_saldo_inicial': conta.data_saldo_inicial.isoformat() if conta.data_saldo_inicial else None,
        },
        'periodo': {'data_inicio': data_inicio.isoformat(), 'data_fim': data_fim.isoformat()},
        'saldo_erp': saldo,
        'extrato': {
            'entradas': str(entradas),
            'saidas': str(saidas),
            'saldo_periodo': str(entradas + saidas),
            'quantidade': linhas.count(),
        },
        'por_status': por_status,
        'diferenca_pendente': por_status[LancamentoExtrato.Status.PENDENTE]['total'],
        'extratos': extrato_ids,
    }
