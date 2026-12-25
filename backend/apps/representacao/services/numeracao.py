"""Numeração diária transacional isolada para o módulo de Representação Comercial."""

from __future__ import annotations

from datetime import date

from django.utils import timezone

from apps.comercial.sequencia_diaria_numero import alocar_numero_diario, coerce_data_referencia
from apps.core.empresa_escopo import empresa_padrao_pk_ou_criar
from apps.representacao.models import SequenciaRepresentacao

PREFIXOS_REPRESENTACAO: dict[str, str] = {
    SequenciaRepresentacao.Tipo.CONTRATO: 'CTR',
    SequenciaRepresentacao.Tipo.PEDIDO: 'PR',
    SequenciaRepresentacao.Tipo.FECHAMENTO: 'FC',
    SequenciaRepresentacao.Tipo.CONTA_RECEBER: 'CRC',
    SequenciaRepresentacao.Tipo.RPS: 'RPS',
}


def alocar_numero_representacao(
    tipo: str,
    data_referencia: date | str | None = None,
    empresa=None,
) -> str:
    """Reserva o próximo número diário PREFIXO-AAAAMMDD-NNNN com lock pessimista.

    Multiempresa: a série é por empresa prestadora. ``empresa`` aceita
    instância ou id; sem empresa, usa a padrão (Nexus) — compatibilidade
    com as chamadas legadas.
    """
    prefix = PREFIXOS_REPRESENTACAO.get(tipo)
    if not prefix:
        raise ValueError(f'Tipo de sequência de representação inválido: {tipo!r}')
    ref = coerce_data_referencia(data_referencia or timezone.localdate())
    empresa_id = getattr(empresa, 'pk', empresa) or empresa_padrao_pk_ou_criar()
    return alocar_numero_diario(
        modelo_sequencia=SequenciaRepresentacao,
        filtros={'empresa_id': empresa_id, 'tipo': tipo, 'data_referencia': ref},
        prefix=prefix,
        data=ref,
    )
