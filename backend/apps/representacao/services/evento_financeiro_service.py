"""Serviço do Domínio 3 — Eventos Financeiros de Parcelas/Duplicatas de Terceiros."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import hashlib

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from apps.representacao.models import (
    DocumentoFiscalTerceiro,
    EventoFinanceiroOperacaoRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_evento_financeiro,
    snapshot_evento_financeiro,
)

CENTAVO = Decimal('0.01')
TOLERANCIA_CENTAVOS = Decimal('0.05')


def _gerar_chave_idempotencia(
    *,
    documento_id: int,
    numero_parcela: str,
    tipo_evento: str,
    data_evento: date,
    valor: Decimal,
    referencia: str,
) -> str:
    payload = (
        f'{documento_id}|{numero_parcela}|{tipo_evento}|'
        f'{data_evento.isoformat()}|{valor:.2f}|{referencia.strip()}'
    )
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:64]


def _resolver_parcela_duplicata(
    documento: DocumentoFiscalTerceiro,
    numero_parcela: str,
) -> tuple[Decimal | None, date | None]:
    for dup in documento.duplicatas_json or []:
        if str(dup.get('nDup') or '').strip() == numero_parcela:
            vl = None
            try:
                vl = Decimal(str(dup.get('vDup')))
            except Exception:
                vl = None
            venc = None
            raw_venc = str(dup.get('dVenc') or '').strip()
            if len(raw_venc) >= 10:
                try:
                    venc = date.fromisoformat(raw_venc[:10])
                except ValueError:
                    venc = None
            return vl, venc
    return None, None


@transaction.atomic
def registrar_liquidacao_parcela(
    *,
    documento: DocumentoFiscalTerceiro,
    numero_parcela_duplicata: str,
    data_evento_financeiro: date,
    valor_liquidado: Decimal,
    usuario,
    valor_parcela_original: Decimal | None = None,
    vencimento_duplicata: date | None = None,
    referencia_comprovante: str = '',
    observacoes: str = '',
    chave_idempotencia: str = '',
) -> tuple[EventoFinanceiroOperacaoRepresentacao, bool]:
    """
    Registra liquidação parcial ou total de parcela/duplicata de NF-e de terceiro.

    Garante idempotência via `chave_idempotencia` e impede sobre-liquidação acima do valor da parcela.
    """
    documento = DocumentoFiscalTerceiro.objects.select_for_update().get(pk=documento.pk)
    if documento.status_fiscal == DocumentoFiscalTerceiro.StatusFiscal.CANCELADA:
        raise ValidationError(
            {'documento': 'Não é permitido registrar liquidação financeira sobre NF-e cancelada.'}
        )

    parcela = (numero_parcela_duplicata or '001').strip()[:40] or '001'
    vl_liq = Decimal(str(valor_liquidado)).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    if vl_liq <= Decimal('0'):
        raise ValidationError(
            {'valor_liquidado': 'O valor liquidado deve ser maior que zero.'}
        )

    vl_dup, venc_dup = _resolver_parcela_duplicata(documento, parcela)
    vl_orig = (
        Decimal(str(valor_parcela_original)).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        if valor_parcela_original is not None and Decimal(str(valor_parcela_original)) > Decimal('0')
        else (vl_dup if vl_dup and vl_dup > Decimal('0') else documento.v_nf)
    )
    venc = vencimento_duplicata or venc_dup

    ja_liquidado = (
        EventoFinanceiroOperacaoRepresentacao.objects.filter(
            documento=documento,
            numero_parcela_duplicata=parcela,
            tipo_evento_financeiro__in=(
                EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_TOTAL,
                EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_PARCIAL,
            ),
            estornado=False,
        ).aggregate(total=Sum('valor_liquidado'))['total']
        or Decimal('0')
    )

    novo_acumulado = (ja_liquidado + vl_liq).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    if vl_orig > Decimal('0') and novo_acumulado > (vl_orig + TOLERANCIA_CENTAVOS):
        raise ValidationError(
            {
                'valor_liquidado': (
                    f'A soma das liquidações da parcela {parcela} ({novo_acumulado:.2f}) '
                    f'excede o valor original da parcela ({vl_orig:.2f}).'
                )
            }
        )

    tipo_ev = (
        EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_TOTAL
        if (vl_orig > Decimal('0') and novo_acumulado >= (vl_orig - TOLERANCIA_CENTAVOS))
        else EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_PARCIAL
    )

    chave = (chave_idempotencia or '').strip()[:120] or _gerar_chave_idempotencia(
        documento_id=documento.pk,
        numero_parcela=parcela,
        tipo_evento=tipo_ev,
        data_evento=data_evento_financeiro,
        valor=vl_liq,
        referencia=referencia_comprovante or '',
    )

    existente = EventoFinanceiroOperacaoRepresentacao.objects.filter(
        chave_idempotencia=chave
    ).first()
    if existente is not None:
        return existente, False

    evento = EventoFinanceiroOperacaoRepresentacao.objects.create(
        empresa=documento.empresa,
        representada=documento.representada,
        documento=documento,
        numero_parcela_duplicata=parcela,
        vencimento_duplicata=venc,
        tipo_evento_financeiro=tipo_ev,
        data_evento_financeiro=data_evento_financeiro,
        valor_parcela_original=vl_orig,
        valor_liquidado=vl_liq,
        referencia_comprovante=(referencia_comprovante or '').strip()[:160],
        observacoes=(observacoes or '').strip(),
        chave_idempotencia=chave,
        registrado_por=usuario,
    )

    auditar_evento_financeiro(
        usuario=usuario,
        evento=evento,
        operacao='create',
        estado_anterior={},
        acao='registrar_liquidacao_parcela',
    )
    return evento, True


@transaction.atomic
def registrar_inadimplencia_parcela(
    *,
    documento: DocumentoFiscalTerceiro,
    numero_parcela_duplicata: str,
    data_evento_financeiro: date,
    usuario,
    valor_parcela_original: Decimal | None = None,
    vencimento_duplicata: date | None = None,
    observacoes: str = '',
    chave_idempotencia: str = '',
) -> tuple[EventoFinanceiroOperacaoRepresentacao, bool]:
    documento = DocumentoFiscalTerceiro.objects.select_for_update().get(pk=documento.pk)
    parcela = (numero_parcela_duplicata or '001').strip()[:40] or '001'
    vl_dup, venc_dup = _resolver_parcela_duplicata(documento, parcela)
    vl_orig = (
        Decimal(str(valor_parcela_original)).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        if valor_parcela_original is not None and Decimal(str(valor_parcela_original)) > Decimal('0')
        else (vl_dup if vl_dup and vl_dup > Decimal('0') else documento.v_nf)
    )
    venc = vencimento_duplicata or venc_dup
    tipo_ev = EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.INADIMPLENCIA_REGISTRADA

    chave = (chave_idempotencia or '').strip()[:120] or _gerar_chave_idempotencia(
        documento_id=documento.pk,
        numero_parcela=parcela,
        tipo_evento=tipo_ev,
        data_evento=data_evento_financeiro,
        valor=vl_orig,
        referencia=observacoes or 'INADIMPLENCIA',
    )
    existente = EventoFinanceiroOperacaoRepresentacao.objects.filter(
        chave_idempotencia=chave
    ).first()
    if existente is not None:
        return existente, False

    evento = EventoFinanceiroOperacaoRepresentacao.objects.create(
        empresa=documento.empresa,
        representada=documento.representada,
        documento=documento,
        numero_parcela_duplicata=parcela,
        vencimento_duplicata=venc,
        tipo_evento_financeiro=tipo_ev,
        data_evento_financeiro=data_evento_financeiro,
        valor_parcela_original=vl_orig,
        valor_liquidado=Decimal('0'),
        observacoes=(observacoes or '').strip(),
        chave_idempotencia=chave,
        registrado_por=usuario,
    )
    auditar_evento_financeiro(
        usuario=usuario,
        evento=evento,
        operacao='create',
        estado_anterior={},
        acao='registrar_inadimplencia_parcela',
    )
    return evento, True


@transaction.atomic
def estornar_evento_financeiro(
    *,
    evento: EventoFinanceiroOperacaoRepresentacao,
    motivo_estorno: str,
    usuario,
    data_estorno: date | None = None,
) -> EventoFinanceiroOperacaoRepresentacao:
    motivo = (motivo_estorno or '').strip()
    if not motivo:
        raise ValidationError(
            {'motivo_estorno': 'Informe o motivo obrigatório para estornar o evento financeiro.'}
        )

    evento = EventoFinanceiroOperacaoRepresentacao.objects.select_for_update().get(pk=evento.pk)
    if evento.estornado:
        raise ValidationError({'estornado': 'Este evento financeiro já foi estornado.'})
    if (
        evento.tipo_evento_financeiro
        == EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.ESTORNO_LIQUIDACAO
    ):
        raise ValidationError(
            {'tipo_evento_financeiro': 'Um evento de estorno não pode ser estornado novamente.'}
        )

    snap_antes = snapshot_evento_financeiro(evento)
    evento.estornado = True
    evento.motivo_estorno = motivo
    evento.save(update_fields=['estornado', 'motivo_estorno'])

    dt_est = data_estorno or date.today()
    chave_est = _gerar_chave_idempotencia(
        documento_id=evento.documento_id,
        numero_parcela=evento.numero_parcela_duplicata,
        tipo_evento=EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.ESTORNO_LIQUIDACAO,
        data_evento=dt_est,
        valor=evento.valor_liquidado,
        referencia=f'ESTORNO:{evento.pk}',
    )
    estorno = EventoFinanceiroOperacaoRepresentacao.objects.create(
        empresa=evento.empresa,
        representada=evento.representada,
        documento=evento.documento,
        numero_parcela_duplicata=evento.numero_parcela_duplicata,
        vencimento_duplicata=evento.vencimento_duplicata,
        tipo_evento_financeiro=(
            EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.ESTORNO_LIQUIDACAO
        ),
        data_evento_financeiro=dt_est,
        valor_parcela_original=evento.valor_parcela_original,
        valor_liquidado=evento.valor_liquidado,
        referencia_comprovante=f'Estorno evento #{evento.pk}',
        observacoes=motivo,
        chave_idempotencia=chave_est,
        evento_origem=evento,
        registrado_por=usuario,
    )

    auditar_evento_financeiro(
        usuario=usuario,
        evento=evento,
        operacao='update',
        estado_anterior=snap_antes,
        acao='estornar_evento_financeiro',
        anexos={'evento_estorno_id': estorno.pk, 'motivo': motivo},
    )
    return estorno
