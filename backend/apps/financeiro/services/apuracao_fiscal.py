"""Ponte Apuração Fiscal → Contas a Pagar (Etapa 5, item 2 — geração assistida/manual).

Gera UM título a pagar (ICMS) a partir de uma apuração FECHADA, com trava de
idempotência: uma apuração só gera uma vez (título não cancelado com a mesma
origem). O título gerado passa a ser conciliável pela conciliação bancária
(item 1) quando for baixado.
"""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.apuracao_fiscal.models import ApuracaoFiscal, LogsAuditoriaApuracao
from apps.auditoria.servico import registrar_titulo_financeiro, snapshot_titulo_financeiro
from apps.apuracao_fiscal.services.ajustes import resumo_ajustes
from apps.cadastros.models import Fornecedor
from apps.financeiro.models import CategoriaFinanceira, TituloFinanceiro
from apps.financeiro.services.titulo import criar_titulo_financeiro

# DEFAULT A CONFIRMAR (Bruno): vencimento do ICMS no dia 15 do mês seguinte
# ao fim do período de apuração (regra paulista usual de recolhimento). Para
# adotar outra regra (ex.: dia 10, último dia útil), trocar o valor abaixo ou
# a função `calcular_vencimento_icms_apuracao` — o resto do fluxo não muda.
DIA_VENCIMENTO_ICMS_PADRAO = 15


class ContasPagarApuracaoError(Exception):
    """Erro de regra de negócio na ponte Apuração → Contas a Pagar."""

    def __init__(self, message: str, *, codigo: str = 'CONTAS_PAGAR_APURACAO_ERRO'):
        super().__init__(message)
        self.codigo = codigo
        self.message = message


def calcular_vencimento_icms_apuracao(
    apuracao: ApuracaoFiscal,
    *,
    dia_vencimento: int = DIA_VENCIMENTO_ICMS_PADRAO,
) -> date:
    """Vencimento da guia de ICMS da apuração (DEFAULT A CONFIRMAR).

    Dia `dia_vencimento` do mês seguinte ao fim do período de apuração, com
    virada de ano (dez → jan) e trava no último dia do mês (ex.: dia 31 num
    mês de 30 dias cai no dia 30).
    """
    ano = apuracao.data_fim.year
    mes = apuracao.data_fim.month + 1
    if mes > 12:
        mes = 1
        ano += 1
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    return date(ano, mes, min(int(dia_vencimento), ultimo_dia))


def identificador_apuracao(apuracao: ApuracaoFiscal) -> str:
    """Identificador legível da apuração, usado em `origem_numero` do título."""
    return f'APURACAO-{apuracao.id} {apuracao.data_inicio:%m/%Y}'


def periodo_apuracao_texto(apuracao: ApuracaoFiscal) -> str:
    """'MM/YYYY' do período (ou 'MM/YYYY a MM/YYYY' quando cruza meses)."""
    inicio = apuracao.data_inicio.strftime('%m/%Y')
    fim = apuracao.data_fim.strftime('%m/%Y')
    return inicio if inicio == fim else f'{inicio} a {fim}'


def resolver_fornecedor_orgao(*, fornecedor_id: int | None = None) -> Fornecedor | None:
    """Fornecedor do órgão arrecadador (SEFAZ), quando houver.

    Ordem: (1) o `fornecedor_id` informado; (2) cadastro existente com
    'SEFAZ' na razão social ou no nome fantasia. Se não houver nenhum,
    retorna None — o título é gerado SEM fornecedor: o campo é opcional
    em `TituloFinanceiro` e a origem APURACAO_FISCAL + tipo_tributo ICMS
    já identificam o tributo. O recebedor pode ser vinculado depois,
    quando a SEFAZ for cadastrada com o CNPJ correto (não inventar CNPJ).
    """
    if fornecedor_id:
        try:
            return Fornecedor.objects.get(pk=fornecedor_id)
        except Fornecedor.DoesNotExist as exc:
            raise ContasPagarApuracaoError(
                'Fornecedor informado não encontrado.',
                codigo='FORNECEDOR_INVALIDO',
            ) from exc
    return (
        Fornecedor.objects.filter(
            Q(razao_social__icontains='SEFAZ') | Q(nome_fantasia__icontains='SEFAZ')
        )
        .order_by('id')
        .first()
    )


def resolver_categoria_tributos(
    *, categoria_id: int | None = None
) -> CategoriaFinanceira | None:
    """Categoria de tributos do título (default: 'Impostos e tributos').

    Sem categoria cadastrada, o título é gerado sem categoria (campo opcional).
    """
    if categoria_id:
        try:
            return CategoriaFinanceira.objects.get(pk=categoria_id)
        except CategoriaFinanceira.DoesNotExist as exc:
            raise ContasPagarApuracaoError(
                'Categoria informada não encontrada.',
                codigo='CATEGORIA_INVALIDA',
            ) from exc
    return (
        CategoriaFinanceira.objects.filter(nome__iexact='Impostos e tributos').first()
        or CategoriaFinanceira.objects.filter(nome__icontains='imposto')
        .order_by('id')
        .first()
    )


def listar_titulos_gerados_apuracao(apuracao: ApuracaoFiscal):
    """Títulos gerados a partir desta apuração (inclui cancelados)."""
    return (
        TituloFinanceiro.objects.filter(
            origem_tipo=TituloFinanceiro.OrigemTipo.APURACAO_FISCAL,
            origem_id=apuracao.id,
        )
        .select_related('fornecedor', 'categoria')
        .order_by('-id')
    )


def previa_contas_pagar(apuracao: ApuracaoFiscal) -> dict[str, Any]:
    """Prévia (somente leitura) da geração: valores, vencimento e defaults."""
    resumo = resumo_ajustes(apuracao)
    saldo_final = resumo['saldo_final']
    ja_gerado = (
        TituloFinanceiro.objects.filter(
            origem_tipo=TituloFinanceiro.OrigemTipo.APURACAO_FISCAL,
            origem_id=apuracao.id,
            cancelado=False,
        ).exists()
    )
    fornecedor_padrao = None
    fornecedor = resolver_fornecedor_orgao()
    if fornecedor is not None:
        fornecedor_padrao = {
            'id': fornecedor.id,
            'nome': (fornecedor.razao_social or fornecedor.nome_fantasia or '').strip(),
        }
    categoria_padrao = resolver_categoria_tributos()
    pode_gerar = True
    motivo_bloqueio = None
    if apuracao.status != ApuracaoFiscal.Status.FECHADO:
        pode_gerar = False
        motivo_bloqueio = 'Somente apuração FECHADA gera contas a pagar.'
    elif saldo_final <= 0:
        pode_gerar = False
        motivo_bloqueio = (
            'Saldo final zerado ou credor — não há guia de ICMS a pagar nesta apuração.'
        )
    elif ja_gerado:
        pode_gerar = False
        motivo_bloqueio = 'Contas a pagar já geradas para esta apuração.'
    return {
        'saldo_final': saldo_final,
        'saldo_icms': resumo['saldo_icms_snapshot'],
        'ajustes_liquido': resumo['ajustes_liquido'],
        'data_vencimento_prevista': calcular_vencimento_icms_apuracao(apuracao),
        'fornecedor_padrao': fornecedor_padrao,
        'categoria_padrao': (
            {'id': categoria_padrao.id, 'nome': categoria_padrao.nome}
            if categoria_padrao
            else None
        ),
        'ja_gerado': ja_gerado,
        'pode_gerar': pode_gerar,
        'motivo_bloqueio': motivo_bloqueio,
    }


@transaction.atomic
def gerar_contas_pagar_apuracao(
    apuracao_id: int,
    *,
    usuario,
    fornecedor_id: int | None = None,
    categoria_id: int | None = None,
    centro_custo_id: int | None = None,
    data_vencimento: date | None = None,
) -> tuple[TituloFinanceiro, bool]:
    """Gera o título a pagar (ICMS) da apuração FECHADA. Idempotente.

    Returns (titulo, criado): `criado=False` quando o título já existia
    (segunda tentativa não duplica). Levanta ContasPagarApuracaoError nas
    demais travas (não fechada, saldo sem valor). O fornecedor é opcional:
    sem SEFAZ cadastrada e sem fornecedor informado, o título nasce sem
    fornecedor (o recebedor pode ser vinculado depois).
    """
    try:
        apuracao = ApuracaoFiscal.objects.select_for_update().get(pk=apuracao_id)
    except ApuracaoFiscal.DoesNotExist as exc:
        raise ContasPagarApuracaoError(
            'Apuração não encontrada.', codigo='APURACAO_NAO_ENCONTRADA'
        ) from exc
    if apuracao.status != ApuracaoFiscal.Status.FECHADO:
        raise ContasPagarApuracaoError(
            'Somente apuração FECHADA gera contas a pagar.',
            codigo='APURACAO_NAO_FECHADA',
        )
    resumo = resumo_ajustes(apuracao)
    saldo_final = resumo['saldo_final']
    if saldo_final <= 0:
        raise ContasPagarApuracaoError(
            'Saldo final zerado ou credor — não há guia de ICMS a pagar nesta apuração.',
            codigo='SALDO_SEM_VALOR',
        )
    existente = (
        TituloFinanceiro.objects.filter(
            origem_tipo=TituloFinanceiro.OrigemTipo.APURACAO_FISCAL,
            origem_id=apuracao.id,
            cancelado=False,
        )
        .order_by('-id')
        .first()
    )
    if existente is not None:
        return existente, False

    fornecedor = resolver_fornecedor_orgao(fornecedor_id=fornecedor_id)
    categoria = resolver_categoria_tributos(categoria_id=categoria_id)
    vencimento = data_vencimento or calcular_vencimento_icms_apuracao(apuracao)
    competencia = date(apuracao.data_inicio.year, apuracao.data_inicio.month, 1)
    periodo = periodo_apuracao_texto(apuracao)
    titulo = criar_titulo_financeiro(
        tipo=TituloFinanceiro.Tipo.PAGAR,
        tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.TRIBUTO_IMPOSTO,
        fornecedor_id=fornecedor.id if fornecedor else None,
        tipo_tributo=TituloFinanceiro.TipoTributo.ICMS,
        competencia=competencia,
        periodo_apuracao=periodo,
        data_emissao=timezone.localdate(),
        data_vencimento=vencimento,
        valor_original=saldo_final,
        origem_tipo=TituloFinanceiro.OrigemTipo.APURACAO_FISCAL,
        origem_id=apuracao.id,
        origem_numero=identificador_apuracao(apuracao),
        origem_data=apuracao.data_fim,
        categoria_id=categoria.id if categoria else None,
        centro_custo_id=centro_custo_id,
        observacoes=(
            f'Gerado a partir da apuração fiscal #{apuracao.id} '
            f'({apuracao.data_inicio:%d/%m/%Y} a {apuracao.data_fim:%d/%m/%Y}). '
            f'Saldo ICMS R$ {resumo["saldo_icms_snapshot"]} + '
            f'ajustes R$ {resumo["ajustes_liquido"]}.'
        ),
        usuario=usuario,
    )
    # Evento na auditoria central, no histórico do título gerado (o CREATE
    # já foi registrado por criar_titulo_financeiro; aqui fica a origem).
    registrar_titulo_financeiro(
        usuario=usuario,
        titulo=titulo,
        operacao='UPDATE',
        estado_anterior=snapshot_titulo_financeiro(titulo),
        acao='contas_pagar_apuracao_geradas',
        anexos={
            '_detalhes': {
                'apuracao_id': apuracao.id,
                'periodo': periodo,
                'saldo_final': str(saldo_final),
                'vencimento': vencimento.isoformat(),
            }
        },
        permitir_evento_sem_diff=True,
    )
    LogsAuditoriaApuracao.objects.create(
        apuracao=apuracao,
        usuario=usuario if getattr(usuario, 'pk', None) else None,
        acao=LogsAuditoriaApuracao.Acao.CONTAS_PAGAR_GERADAS,
        detalhe={
            'titulo_id': titulo.id,
            'titulo_numero': titulo.numero,
            'valor': str(saldo_final),
            'vencimento': vencimento.isoformat(),
            'fornecedor_id': fornecedor.id if fornecedor else None,
        },
    )
    return titulo, True
