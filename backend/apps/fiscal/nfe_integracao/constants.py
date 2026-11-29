"""Constantes de vigência e leiaute fiscal para DANFE/NF-e."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

TZ_AMERICA_SAO_PAULO = ZoneInfo('America/Sao_Paulo')

# NT 2026.010 — novo leiaute obrigatório do DANFE a partir de 01/12/2026 00:00 (America/Sao_Paulo).
DANFE_LEIAUTE_NT2026_010_VIGENCIA = datetime(
    2026, 12, 1, 0, 0, tzinfo=TZ_AMERICA_SAO_PAULO
)
