"""Serviço de Contas a Receber de Comissões, Conciliação e Ponte Opcional com o Financeiro ERP."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.cadastros.models import Cliente
from apps.cadastros.utils import normalizar_cnpj
from apps.financeiro.constants import FormaPagamentoCodigo, forma_requer_conta_real
from apps.financeiro.models import TituloFinanceiro
from apps.financeiro.services.baixa import (
    BaixaFinanceiraError,
    estornar_baixa_financeira,
    registrar_baixa_financeira,
)
from apps.financeiro.services.titulo import (
    cancelar_titulo_financeiro,
    criar_titulo_financeiro,
)
from apps.representacao.models import (
    BaixaComissaoRepresentacao,
    ContaReceberComissao,
    ContratoRepresentacaoVersao,
    FechamentoComissao,
    NfseComissao,
    SequenciaRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_conta_receber_comissao,
    snapshot_conta_receber_comissao,
)
from apps.representacao.services.nfse.nfse_service import (
    _resolver_tomador_contratual_fechamento,
)
from apps.representacao.services.numeracao import alocar_numero_representacao

ZERO = Decimal('0.00')
CENTAVO = Decimal('0.01')


class FinanceiroComissaoError(ValueError):
    """Erro de regra de domínio no sub-ledger financeiro de comissões."""


def _q2(val: Decimal | str | int | float) -> Decimal:
    return Decimal(str(val)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _ator(usuario):
    return usuario if getattr(usuario, 'is_authenticated', False) else None


def _ajustar_para_dia_util(data_base: date) -> date:
    """Avança sábado (+2) e domingo (+1) para o próximo dia útil (segunda-feira)."""
    wd = data_base.weekday()
    if wd == 5:
        return data_base + timedelta(days=2)
    if wd == 6:
        return data_base + timedelta(days=1)
    return data_base


def calcular_data_vencimento_contratual(
    *,
    fechamento: FechamentoComissao,
    nfse: NfseComissao | None = None,
    data_emissao: date | None = None,
) -> tuple[date | None, str]:
    """
    Calcula a data de vencimento exclusivamente a partir das regras configuradas na
    `ContratoRepresentacaoVersao` ou em `fechamento.data_vencimento_prevista`.

    Não fixa nenhum prazo, dia de corte ou calendário padrão em código: se o contrato
    não possuir regra configurada, retorna `(None, '')` para exigir data explícita.
    """
    versao = fechamento.contrato_versao
    data_ref = data_emissao or timezone.localdate()

    if versao is not None and versao.tipo_regra_vencimento:
        regra = versao.tipo_regra_vencimento
        calculada: date | None = None
        descricao = ''

        if (
            regra == ContratoRepresentacaoVersao.TipoRegraVencimento.DIAS_APOS_NFSE
            and versao.prazo_vencimento_dias is not None
        ):
            base_nf = (
                nfse.data_emissao_nfse.date()
                if nfse is not None and nfse.data_emissao_nfse is not None
                else data_ref
            )
            calculada = base_nf + timedelta(days=int(versao.prazo_vencimento_dias))
            descricao = f'DIAS_APOS_NFSE (+{versao.prazo_vencimento_dias}d a partir de {base_nf.isoformat()})'
        elif (
            regra == ContratoRepresentacaoVersao.TipoRegraVencimento.DIAS_APOS_FECHAMENTO
            and versao.prazo_vencimento_dias is not None
        ):
            base_fech = (
                fechamento.fechado_em.date()
                if fechamento.fechado_em is not None
                else fechamento.competencia_fim
            )
            calculada = base_fech + timedelta(days=int(versao.prazo_vencimento_dias))
            descricao = (
                f'DIAS_APOS_FECHAMENTO (+{versao.prazo_vencimento_dias}d a partir de {base_fech.isoformat()})'
            )
        elif (
            regra == ContratoRepresentacaoVersao.TipoRegraVencimento.DIA_FIXO_MES_SEGUINTE
            and versao.dia_fixo_pagamento
        ):
            ano = fechamento.competencia_fim.year
            mes = fechamento.competencia_fim.month + 1
            if mes > 12:
                mes = 1
                ano += 1
            ultimo_dia = calendar.monthrange(ano, mes)[1]
            dia = min(int(versao.dia_fixo_pagamento), ultimo_dia)
            calculada = date(ano, mes, dia)
            descricao = f'DIA_FIXO_MES_SEGUINTE (dia {versao.dia_fixo_pagamento})'
        elif (
            regra == ContratoRepresentacaoVersao.TipoRegraVencimento.DIA_FIXO_MES_ATUAL
            and versao.dia_fixo_pagamento
        ):
            ano = fechamento.competencia_fim.year
            mes = fechamento.competencia_fim.month
            ultimo_dia = calendar.monthrange(ano, mes)[1]
            dia = min(int(versao.dia_fixo_pagamento), ultimo_dia)
            calculada = date(ano, mes, dia)
            descricao = f'DIA_FIXO_MES_ATUAL (dia {versao.dia_fixo_pagamento})'

        if calculada is not None:
            if versao.ajustar_dia_util:
                calculada = _ajustar_para_dia_util(calculada)
                descricao += ' [ajustado dia útil]'
            return calculada, descricao

    if fechamento.data_vencimento_prevista:
        return fechamento.data_vencimento_prevista, 'DATA_VENCIMENTO_PREVISTA_FECHAMENTO'

    return None, ''


def _calcular_status_conta(
    *,
    valor_liquido: Decimal,
    valor_recebido: Decimal,
    valor_aberto: Decimal,
    data_vencimento: date,
    cancelada: bool = False,
) -> str:
    if cancelada:
        return ContaReceberComissao.Status.CANCELADA
    if valor_aberto <= CENTAVO:
        return ContaReceberComissao.Status.RECEBIDA
    if valor_recebido > CENTAVO:
        return ContaReceberComissao.Status.PARCIALMENTE_RECEBIDA
    if data_vencimento < timezone.localdate():
        return ContaReceberComissao.Status.VENCIDA
    return ContaReceberComissao.Status.EM_ABERTO


def recalcular_saldos_conta_comissao(conta: ContaReceberComissao, *, save: bool = True) -> ContaReceberComissao:
    total = ZERO
    for bx in conta.baixas.filter(estornada=False):
        total += bx.valor_recebido
    total = _q2(total)
    aberto = max(ZERO, _q2(conta.valor_liquido - total))
    conta.valor_recebido = total
    conta.valor_aberto = aberto
    conta.status = _calcular_status_conta(
        valor_liquido=conta.valor_liquido,
        valor_recebido=total,
        valor_aberto=aberto,
        data_vencimento=conta.data_vencimento,
        cancelada=conta.status == ContaReceberComissao.Status.CANCELADA,
    )
    if save:
        conta.save(update_fields=['valor_recebido', 'valor_aberto', 'status', 'atualizado_em'])
    return conta


def _resolver_cliente_erp_pagador(
    *,
    conta: ContaReceberComissao,
    cliente_erp_id: int | None = None,
) -> Cliente:
    """
    Resolve o `cadastros.Cliente` do ERP correspondente ao pagador contratual da comissão.
    Jamais permite vincular um cliente cujo CNPJ difira do pagador contratual
    (impedindo confusão com o cliente final comprador da mercadoria).
    """
    cnpj_pagador = normalizar_cnpj(conta.pagador_cnpj)

    if cliente_erp_id is not None:
        cliente = Cliente.objects.filter(pk=cliente_erp_id).first()
        if cliente is None:
            raise FinanceiroComissaoError('Cadastro de cliente ERP informado não foi encontrado.')
        cnpj_cli = normalizar_cnpj(cliente.cnpj)
        if cnpj_pagador and cnpj_cli and cnpj_cli != cnpj_pagador:
            raise FinanceiroComissaoError(
                'O cliente ERP informado possui CNPJ divergente do pagador contratual da comissão '
                '(não é permitido vincular o cliente comprador da mercadoria como pagador).'
            )
        return cliente

    if conta.pagador_cliente_erp_id:
        return conta.pagador_cliente_erp

    # Busca opcional por CNPJ idêntico ao pagador contratual
    if cnpj_pagador:
        for cand in Cliente.objects.all().only('id', 'cnpj', 'razao_social'):
            if normalizar_cnpj(cand.cnpj) == cnpj_pagador:
                return cand

    raise FinanceiroComissaoError(
        f'Não há cadastro de Cliente ERP vinculado ao pagador contratual '
        f'"{conta.pagador_razao_social}" (CNPJ {conta.pagador_cnpj}) para ativar a ponte com '
        f'TituloFinanceiro. Vincule `cliente_faturamento` na Representada ou '
        f'`tomador_custom_cliente_erp` no Contrato antes de sincronizar.'
    )


@transaction.atomic
def gerar_conta_receber_comissao(
    *,
    fechamento: FechamentoComissao,
    usuario=None,
    nfse: NfseComissao | None = None,
    numero_parcela: int = 1,
    data_emissao: date | None = None,
    data_vencimento: date | None = None,
    sincronizar_financeiro_erp: bool = False,
    cliente_erp_id: int | None = None,
    conta_financeira_prevista_id: int | None = None,
    categoria_id: int | None = None,
    centro_custo_id: int | None = None,
    forma_pagamento_prevista_codigo: str = '',
    observacoes: str = '',
) -> ContaReceberComissao:
    """Gera uma `ContaReceberComissao` no sub-ledger a partir de um fechamento encerrado."""
    fech = (
        FechamentoComissao.objects.select_for_update(of=('self',))
        .select_related(
            'empresa',
            'representada',
            'representada__cliente_faturamento',
            'contrato_versao',
            'contrato_versao__tomador_custom_cliente_erp',
        )
        .get(pk=fechamento.pk)
    )
    if fech.status != FechamentoComissao.Status.FECHADO:
        raise FinanceiroComissaoError(
            'A conta a receber de comissão só pode ser gerada a partir de um fechamento encerrado (FECHADO).'
        )
    if fech.valor_liquido_comissao <= ZERO:
        raise FinanceiroComissaoError(
            'Não é permitido gerar conta a receber para fechamento com valor líquido menor ou igual a zero.'
        )
    if numero_parcela < 1:
        raise FinanceiroComissaoError('Número da parcela deve ser maior ou igual a 1.')

    if ContaReceberComissao.objects.filter(
        fechamento=fech,
        numero_parcela=numero_parcela,
    ).exclude(status=ContaReceberComissao.Status.CANCELADA).exists():
        raise FinanceiroComissaoError(
            f'O fechamento {fech.numero} já possui uma conta a receber ativa para a parcela {numero_parcela}.'
        )

    nfse_ref = nfse
    if nfse_ref is not None:
        if nfse_ref.fechamento_id != fech.pk:
            raise FinanceiroComissaoError('A NFS-e informada não pertence ao fechamento selecionado.')
        if nfse_ref.status in (NfseComissao.Status.CANCELADA, NfseComissao.Status.SUBSTITUIDA):
            raise FinanceiroComissaoError('Não é permitido vincular uma NFS-e cancelada ou substituída.')
    else:
        nfse_ref = (
            NfseComissao.objects.filter(
                fechamento=fech,
                status=NfseComissao.Status.AUTORIZADA,
            )
            .order_by('-id')
            .first()
        )

    versao = fech.contrato_versao
    if versao is not None and versao.exige_nfse_para_pagamento:
        if nfse_ref is None or nfse_ref.status != NfseComissao.Status.AUTORIZADA:
            raise FinanceiroComissaoError(
                'A versão contratual vigente exige NFS-e de comissão AUTORIZADA antes de gerar '
                'a conta a receber para pagamento.'
            )

    dt_emissao = data_emissao or (
        nfse_ref.data_emissao_nfse.date()
        if nfse_ref is not None and nfse_ref.data_emissao_nfse is not None
        else timezone.localdate()
    )

    regra_venc = ''
    dt_venc = data_vencimento
    if dt_venc is None:
        dt_venc, regra_venc = calcular_data_vencimento_contratual(
            fechamento=fech,
            nfse=nfse_ref,
            data_emissao=dt_emissao,
        )
        if dt_venc is None:
            raise FinanceiroComissaoError(
                'Não há regra de vencimento configurada no contrato nem data prevista no fechamento. '
                'Informe explicitamente `data_vencimento`.'
            )
    else:
        regra_venc = 'INFORMADA_MANUALMENTE'

    if nfse_ref is not None:
        valor_bruto = _q2(nfse_ref.valor_servicos)
        valor_retencoes = _q2(nfse_ref.total_retencoes)
        valor_liquido = _q2(nfse_ref.valor_liquido_nfse)
    else:
        valor_bruto = _q2(fech.valor_liquido_comissao)
        valor_retencoes = ZERO
        valor_liquido = _q2(fech.valor_liquido_comissao)

    if valor_liquido <= ZERO:
        raise FinanceiroComissaoError('O valor líquido a receber deve ser maior que zero.')

    pagador = _resolver_tomador_contratual_fechamento(fech)
    pagador_modo = pagador.get('modo') or ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA
    pagador_cliente_erp = None
    if pagador_modo == ContratoRepresentacaoVersao.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO:
        if versao is not None and versao.tomador_custom_cliente_erp_id:
            pagador_cliente_erp = versao.tomador_custom_cliente_erp
    else:
        pagador_cliente_erp = fech.representada.cliente_faturamento

    ator = _ator(usuario)
    numero = alocar_numero_representacao(
        SequenciaRepresentacao.Tipo.CONTA_RECEBER,
        data_referencia=dt_emissao,
        empresa=fech.empresa_id,
    )
    status_inicial = _calcular_status_conta(
        valor_liquido=valor_liquido,
        valor_recebido=ZERO,
        valor_aberto=valor_liquido,
        data_vencimento=dt_venc,
        cancelada=False,
    )

    conta = ContaReceberComissao.objects.create(
        numero=numero,
        empresa=fech.empresa,
        representada=fech.representada,
        fechamento=fech,
        nfse=nfse_ref,
        numero_parcela=numero_parcela,
        pagador_modo=pagador_modo,
        pagador_razao_social=pagador['razao_social'],
        pagador_cnpj=normalizar_cnpj(pagador['cnpj']),
        pagador_cliente_erp=pagador_cliente_erp,
        competencia=fech.competencia_fim,
        data_emissao=dt_emissao,
        data_vencimento=dt_venc,
        regra_vencimento_aplicada=regra_venc,
        valor_bruto=valor_bruto,
        valor_retencoes=valor_retencoes,
        valor_liquido=valor_liquido,
        valor_recebido=ZERO,
        valor_aberto=valor_liquido,
        memoria_financeira_json={
            'fechamento_numero': fech.numero,
            'versao_fechamento': fech.versao_fechamento,
            'nfse_id': nfse_ref.pk if nfse_ref else None,
            'numero_nfse': nfse_ref.numero_nfse if nfse_ref else '',
            'origem_valores': 'NFSE_AUTORIZADA' if nfse_ref else 'FECHAMENTO_COMISSAO',
            'valor_bruto': str(valor_bruto),
            'valor_retencoes': str(valor_retencoes),
            'valor_liquido': str(valor_liquido),
            'pagador_modo': pagador_modo,
            'pagador_cnpj': normalizar_cnpj(pagador['cnpj']),
            'regra_vencimento': regra_venc,
        },
        status=status_inicial,
        observacoes=(observacoes or '').strip(),
        criado_por=ator,
        atualizado_por=ator,
    )

    auditar_conta_receber_comissao(
        usuario=usuario,
        conta_receber=conta,
        operacao='create',
        estado_anterior={},
        acao='gerar_conta_receber_comissao',
        anexos={'fechamento_numero': fech.numero, 'nfse_id': nfse_ref.pk if nfse_ref else None},
    )

    if sincronizar_financeiro_erp:
        conta, _, _ = sincronizar_conta_comissao_com_financeiro_erp(
            conta_receber=conta,
            cliente_erp_id=cliente_erp_id,
            conta_financeira_prevista_id=conta_financeira_prevista_id,
            categoria_id=categoria_id,
            centro_custo_id=centro_custo_id,
            forma_pagamento_prevista_codigo=forma_pagamento_prevista_codigo,
            usuario=usuario,
        )

    return conta


@transaction.atomic
def sincronizar_conta_comissao_com_financeiro_erp(
    *,
    conta_receber: ContaReceberComissao,
    usuario=None,
    cliente_erp_id: int | None = None,
    conta_financeira_prevista_id: int | None = None,
    categoria_id: int | None = None,
    centro_custo_id: int | None = None,
    forma_pagamento_prevista_codigo: str = '',
) -> tuple[ContaReceberComissao, TituloFinanceiro, bool]:
    """
    Ponte opcional, controlada e idempotente para `apps.financeiro.TituloFinanceiro`.

    - Utiliza `origem_tipo='REP_COMISSAO'` e `origem_id=conta.pk`.
    - Garante relacionamento `OneToOneField` impedindo títulos duplicados.
    - Espelha eventuais baixas ativas pré-existentes no sub-ledger sem duplicidade (`OneToOneField`).
    - Retorna `(conta, titulo_erp, criado_agora)`.
    """
    conta = (
        ContaReceberComissao.objects.select_for_update(of=('self',))
        .select_related(
            'fechamento',
            'nfse',
            'pagador_cliente_erp',
            'titulo_financeiro_erp',
        )
        .get(pk=conta_receber.pk)
    )
    if conta.status == ContaReceberComissao.Status.CANCELADA:
        raise FinanceiroComissaoError(
            'Não é permitido sincronizar uma conta a receber cancelada com o Financeiro do ERP.'
        )

    # Idempotência 1: vínculo OneToOne já existente
    if conta.titulo_financeiro_erp_id:
        titulo = conta.titulo_financeiro_erp
        _espelhar_baixas_pendentes_no_erp(
            conta=conta,
            titulo=titulo,
            conta_financeira_fallback_id=conta_financeira_prevista_id,
            usuario=usuario,
        )
        return conta, titulo, False

    antes = snapshot_conta_receber_comissao(conta)
    ator = _ator(usuario)

    # Idempotência 2: proteção defensiva por (origem_tipo, origem_id) caso já exista título ativo
    titulo_existente = (
        TituloFinanceiro.objects.filter(
            origem_tipo=TituloFinanceiro.OrigemTipo.REP_COMISSAO,
            origem_id=conta.pk,
            cancelado=False,
        )
        .order_by('id')
        .first()
    )
    criado_agora = False

    if titulo_existente is not None:
        titulo = titulo_existente
    else:
        cliente_erp = _resolver_cliente_erp_pagador(conta=conta, cliente_erp_id=cliente_erp_id)
        if conta.pagador_cliente_erp_id != cliente_erp.pk:
            conta.pagador_cliente_erp = cliente_erp

        doc_origem = (
            f'NFS-e {conta.nfse.numero_nfse}'
            if conta.nfse_id and conta.nfse.numero_nfse
            else conta.fechamento.numero
        )
        descricao = (
            f'Comissão de representação {conta.numero} — '
            f'Fechamento {conta.fechamento.numero} ({conta.pagador_razao_social})'
        )[:255]

        titulo = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=cliente_erp.pk,
            descricao=descricao,
            competencia=conta.competencia,
            documento_origem=doc_origem[:80],
            origem_tipo=TituloFinanceiro.OrigemTipo.REP_COMISSAO,
            origem_id=conta.pk,
            origem_numero=conta.numero,
            origem_descricao=descricao,
            origem_data=conta.data_emissao,
            data_emissao=conta.data_emissao,
            data_vencimento=conta.data_vencimento,
            valor_original=conta.valor_liquido,
            forma_pagamento_prevista_codigo=forma_pagamento_prevista_codigo or '',
            conta_financeira_prevista_id=conta_financeira_prevista_id,
            categoria_id=categoria_id,
            centro_custo_id=centro_custo_id,
            observacoes=(
                f'Gerado via ponte controlada de Representação Comercial ({conta.numero}). '
                f'Bruto R$ {conta.valor_bruto} | Retenções R$ {conta.valor_retencoes} | '
                f'Líquido R$ {conta.valor_liquido}.'
            ),
            usuario=ator,
        )
        criado_agora = True

    conta.titulo_financeiro_erp = titulo
    conta.sincronizado_financeiro_em = timezone.now()
    conta.sincronizado_financeiro_por = ator
    conta.atualizado_por = ator
    conta.save(
        update_fields=[
            'pagador_cliente_erp',
            'titulo_financeiro_erp',
            'sincronizado_financeiro_em',
            'sincronizado_financeiro_por',
            'atualizado_por',
            'atualizado_em',
        ]
    )

    _espelhar_baixas_pendentes_no_erp(
        conta=conta,
        titulo=titulo,
        conta_financeira_fallback_id=conta_financeira_prevista_id,
        usuario=usuario,
    )

    auditar_conta_receber_comissao(
        usuario=usuario,
        conta_receber=conta,
        operacao='update',
        estado_anterior=antes,
        acao='sincronizar_financeiro_erp',
        anexos={'titulo_financeiro_erp_id': titulo.pk, 'titulo_numero': titulo.numero},
    )
    return conta, titulo, criado_agora


def _espelhar_baixas_pendentes_no_erp(
    *,
    conta: ContaReceberComissao,
    titulo: TituloFinanceiro,
    conta_financeira_fallback_id: int | None,
    usuario=None,
) -> None:
    """Espelha baixas ativas do sub-ledger que ainda não possuem `baixa_financeira_erp`."""
    pendentes = (
        conta.baixas.select_for_update(of=('self',))
        .filter(estornada=False, baixa_financeira_erp__isnull=True)
        .order_by('data_recebimento', 'id')
    )
    ator = _ator(usuario)
    for bx in pendentes:
        cf_id = bx.conta_financeira_id or conta_financeira_fallback_id
        forma = bx.forma_pagamento_codigo or FormaPagamentoCodigo.TRANSFERENCIA_BANCARIA
        if forma_requer_conta_real(forma) and not cf_id:
            raise FinanceiroComissaoError(
                f'A baixa #{bx.pk} (R$ {bx.valor_recebido}) ainda não possui conta financeira '
                f'informada para espelhamento no ERP. Informe `conta_financeira_prevista` na '
                f'sincronização ou registre a conta financeira na baixa.'
            )
        try:
            baixa_erp = registrar_baixa_financeira(
                titulo,
                data_baixa=bx.data_recebimento,
                valor=bx.valor_recebido,
                forma_pagamento_codigo=forma,
                conta_financeira_id=cf_id,
                juros=bx.juros,
                multa=bx.multa,
                desconto=bx.desconto,
                tarifa=bx.tarifa,
                observacoes=(
                    f'Espelho automático da baixa #{bx.pk} de {conta.numero}. '
                    f'{bx.referencia_bancaria} {bx.observacoes}'
                ).strip(),
                usuario=ator,
            )
        except BaixaFinanceiraError as exc:
            raise FinanceiroComissaoError(str(exc)) from exc
        bx.baixa_financeira_erp = baixa_erp
        if not bx.conta_financeira_id and cf_id:
            bx.conta_financeira_id = cf_id
        bx.save(update_fields=['baixa_financeira_erp', 'conta_financeira', 'atualizado_em'])


@transaction.atomic
def registrar_baixa_comissao(
    *,
    conta_receber: ContaReceberComissao,
    data_recebimento: date,
    valor_recebido: Decimal,
    forma_pagamento_codigo: str = FormaPagamentoCodigo.TRANSFERENCIA_BANCARIA,
    conta_financeira_id: int | None = None,
    juros: Decimal = ZERO,
    multa: Decimal = ZERO,
    desconto: Decimal = ZERO,
    tarifa: Decimal = ZERO,
    referencia_bancaria: str = '',
    chave_idempotencia: str | None = None,
    observacoes: str = '',
    usuario=None,
) -> tuple[BaixaComissaoRepresentacao, bool]:
    """
    Registra recebimento parcial ou total na `ContaReceberComissao`.

    - Idempotente por `chave_idempotencia` quando informada.
    - Quando sincronizada com `TituloFinanceiro`, espelha a baixa em `BaixaFinanceira`
      em vínculo `OneToOneField` sem duplicidade.
    - Retorna `(baixa, criada_agora)`.
    """
    conta = (
        ContaReceberComissao.objects.select_for_update(of=('self',))
        .select_related('titulo_financeiro_erp')
        .get(pk=conta_receber.pk)
    )

    chave_limpa = (chave_idempotencia or '').strip() or None
    if chave_limpa:
        existente = BaixaComissaoRepresentacao.objects.filter(
            chave_idempotencia=chave_limpa
        ).first()
        if existente is not None:
            if existente.conta_receber_id != conta.pk:
                raise FinanceiroComissaoError(
                    'A chave de idempotência informada já foi utilizada em outra conta a receber.'
                )
            return existente, False

    if conta.status == ContaReceberComissao.Status.CANCELADA:
        raise FinanceiroComissaoError('Conta a receber cancelada não aceita novas baixas.')
    if conta.valor_aberto <= CENTAVO:
        raise FinanceiroComissaoError('Esta conta a receber já está totalmente liquidada.')

    valor = _q2(valor_recebido)
    juros_q = _q2(juros or ZERO)
    multa_q = _q2(multa or ZERO)
    desconto_q = _q2(desconto or ZERO)
    tarifa_q = _q2(tarifa or ZERO)

    if valor <= ZERO:
        raise FinanceiroComissaoError('O valor recebido deve ser maior que zero.')
    if juros_q < ZERO or multa_q < ZERO or desconto_q < ZERO or tarifa_q < ZERO:
        raise FinanceiroComissaoError('Juros, multa, desconto e tarifa não podem ser negativos.')

    max_permitido = conta.valor_aberto + juros_q + multa_q - desconto_q
    if valor > max_permitido + CENTAVO:
        raise FinanceiroComissaoError(
            f'O valor da baixa (R$ {valor}) excede o saldo em aberto (R$ {conta.valor_aberto}).'
        )

    antes = snapshot_conta_receber_comissao(conta)
    ator = _ator(usuario)
    forma = (forma_pagamento_codigo or '').strip() or FormaPagamentoCodigo.TRANSFERENCIA_BANCARIA

    baixa_erp = None
    if conta.titulo_financeiro_erp_id:
        titulo = conta.titulo_financeiro_erp
        try:
            baixa_erp = registrar_baixa_financeira(
                titulo,
                data_baixa=data_recebimento,
                valor=valor,
                forma_pagamento_codigo=forma,
                conta_financeira_id=conta_financeira_id,
                juros=juros_q,
                multa=multa_q,
                desconto=desconto_q,
                tarifa=tarifa_q,
                observacoes=(
                    f'Recebimento de comissão {conta.numero}. '
                    f'{referencia_bancaria} {observacoes}'
                ).strip(),
                usuario=ator,
            )
        except BaixaFinanceiraError as exc:
            raise FinanceiroComissaoError(str(exc)) from exc

    baixa = BaixaComissaoRepresentacao.objects.create(
        conta_receber=conta,
        data_recebimento=data_recebimento,
        valor_recebido=valor,
        juros=juros_q,
        multa=multa_q,
        desconto=desconto_q,
        tarifa=tarifa_q,
        forma_pagamento_codigo=forma,
        conta_financeira_id=conta_financeira_id,
        referencia_bancaria=(referencia_bancaria or '').strip(),
        chave_idempotencia=chave_limpa,
        baixa_financeira_erp=baixa_erp,
        observacoes=(observacoes or '').strip(),
        registrada_por=ator,
    )

    recalcular_saldos_conta_comissao(conta)
    auditar_conta_receber_comissao(
        usuario=usuario,
        conta_receber=conta,
        operacao='update',
        estado_anterior=antes,
        acao='registrar_baixa_comissao',
        anexos={
            'baixa_id': baixa.pk,
            'valor_recebido': str(valor),
            'baixa_financeira_erp_id': baixa_erp.pk if baixa_erp else None,
        },
    )
    return baixa, True


@transaction.atomic
def estornar_baixa_comissao(
    *,
    baixa: BaixaComissaoRepresentacao,
    motivo: str,
    usuario=None,
) -> BaixaComissaoRepresentacao:
    """Estorna uma baixa de comissão no sub-ledger e, se sincronizada, também no Financeiro ERP."""
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise FinanceiroComissaoError('Informe o motivo obrigatório do estorno da baixa.')

    bx = (
        BaixaComissaoRepresentacao.objects.select_for_update(of=('self',))
        .select_related('conta_receber', 'baixa_financeira_erp')
        .get(pk=baixa.pk)
    )
    if bx.estornada:
        raise FinanceiroComissaoError('Esta baixa de comissão já foi estornada.')

    conta = ContaReceberComissao.objects.select_for_update(of=('self',)).get(pk=bx.conta_receber_id)
    antes = snapshot_conta_receber_comissao(conta)
    ator = _ator(usuario)

    if bx.baixa_financeira_erp_id and not bx.baixa_financeira_erp.estornada:
        try:
            estornar_baixa_financeira(
                bx.baixa_financeira_erp,
                motivo=f'[Representação {conta.numero}] {motivo_limpo}',
                usuario=ator,
            )
        except BaixaFinanceiraError as exc:
            raise FinanceiroComissaoError(str(exc)) from exc

    bx.estornada = True
    bx.motivo_estorno = motivo_limpo
    bx.estornada_em = timezone.now()
    bx.estornada_por = ator
    bx.save(
        update_fields=[
            'estornada',
            'motivo_estorno',
            'estornada_em',
            'estornada_por',
            'atualizado_em',
        ]
    )

    recalcular_saldos_conta_comissao(conta)
    auditar_conta_receber_comissao(
        usuario=usuario,
        conta_receber=conta,
        operacao='update',
        estado_anterior=antes,
        acao='estornar_baixa_comissao',
        anexos={'baixa_id': bx.pk, 'valor_estornado': str(bx.valor_recebido)},
    )
    return bx


@transaction.atomic
def cancelar_conta_receber_comissao(
    *,
    conta_receber: ContaReceberComissao,
    motivo: str,
    usuario=None,
) -> ContaReceberComissao:
    """Cancela a conta a receber (exigindo zero baixas ativas) e cancela o título ERP vinculado."""
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise FinanceiroComissaoError('Informe o motivo obrigatório para cancelar a conta a receber.')

    conta = (
        ContaReceberComissao.objects.select_for_update(of=('self',))
        .select_related('titulo_financeiro_erp')
        .get(pk=conta_receber.pk)
    )
    if conta.status == ContaReceberComissao.Status.CANCELADA:
        raise FinanceiroComissaoError('Esta conta a receber já está cancelada.')
    if conta.baixas.filter(estornada=False).exists() or conta.valor_recebido > CENTAVO:
        raise FinanceiroComissaoError(
            'Estorne todas as baixas ativas antes de cancelar esta conta a receber.'
        )

    antes = snapshot_conta_receber_comissao(conta)
    ator = _ator(usuario)

    if conta.titulo_financeiro_erp_id and not conta.titulo_financeiro_erp.cancelado:
        cancelar_titulo_financeiro(
            conta.titulo_financeiro_erp,
            motivo=f'[Representação {conta.numero}] {motivo_limpo}',
            usuario=ator,
        )

    conta.status = ContaReceberComissao.Status.CANCELADA
    conta.motivo_cancelamento = motivo_limpo
    conta.cancelada_em = timezone.now()
    conta.cancelada_por = ator
    conta.atualizado_por = ator
    conta.save(
        update_fields=[
            'status',
            'motivo_cancelamento',
            'cancelada_em',
            'cancelada_por',
            'atualizado_por',
            'atualizado_em',
        ]
    )

    auditar_conta_receber_comissao(
        usuario=usuario,
        conta_receber=conta,
        operacao='update',
        estado_anterior=antes,
        acao='cancelar_conta_receber_comissao',
    )
    return conta


def resumo_contas_receber_comissao(queryset) -> dict[str, Any]:
    """Calcula KPIs consolidados do sub-ledger de Contas a Receber de Comissões."""
    hoje = timezone.localdate()
    ativos = queryset.exclude(status=ContaReceberComissao.Status.CANCELADA)
    total_bruto = ZERO
    total_retencoes = ZERO
    total_liquido = ZERO
    total_recebido = ZERO
    total_aberto = ZERO
    total_vencido = ZERO
    qtd_total = 0
    qtd_sincronizadas = 0

    for c in ativos:
        qtd_total += 1
        total_bruto += c.valor_bruto
        total_retencoes += c.valor_retencoes
        total_liquido += c.valor_liquido
        total_recebido += c.valor_recebido
        total_aberto += c.valor_aberto
        if c.valor_aberto > CENTAVO and c.data_vencimento < hoje:
            total_vencido += c.valor_aberto
        if c.titulo_financeiro_erp_id:
            qtd_sincronizadas += 1

    return {
        'quantidade_ativas': qtd_total,
        'quantidade_sincronizadas_erp': qtd_sincronizadas,
        'total_bruto': str(_q2(total_bruto)),
        'total_retencoes': str(_q2(total_retencoes)),
        'total_liquido': str(_q2(total_liquido)),
        'total_recebido': str(_q2(total_recebido)),
        'total_aberto': str(_q2(total_aberto)),
        'total_vencido': str(_q2(total_vencido)),
    }
