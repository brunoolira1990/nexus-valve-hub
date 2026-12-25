"""Geração da chave de acesso NF-e (44 posições) — sem protocolo SEFAZ.

CNPJ do emitente pode ser alfanumérico (padrão Receita 2026): as letras
ficam na chave e o DV usa ASCII-48 módulo 11 (igual ao clássico quando a
chave é só numérica).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class ChaveAcessoError(ValueError):
    """Chave de acesso inválida ou incompleta."""


@dataclass(frozen=True)
class ChaveAcessoNFe:
    chave_43: str
    digito_verificador: str
    chave_44: str
    inf_nfe_id: str

    @property
    def formatada(self) -> str:
        c = self.chave_44
        return ' '.join(c[i : i + 4] for i in range(0, 44, 4))


def calcular_digito_verificador(chave_43: str) -> str:
    from apps.fiscal.cnpj_alfanumerico import digito_verificador_chave

    try:
        return digito_verificador_chave(chave_43)
    except ValueError as exc:
        raise ChaveAcessoError('Base da chave deve ter 43 posições.') from exc


def montar_chave_acesso_nfe(
    *,
    cuf: str,
    aamm: str,
    cnpj_emitente: str,
    modelo: str,
    serie: str,
    nnf: str,
    tp_emis: str,
    codigo_numerico: str,
) -> ChaveAcessoNFe:
    cuf_d = ''.join(c for c in str(cuf) if c.isdigit())[:2].zfill(2)
    aamm_d = ''.join(c for c in str(aamm) if c.isdigit())[:4].zfill(4)
    cnpj_d = ''.join(c for c in str(cnpj_emitente).upper() if c.isalnum())[:14].rjust(14, '0')
    mod_d = ''.join(c for c in str(modelo) if c.isdigit())[:2].zfill(2)
    ser_d = ''.join(c for c in str(serie) if c.isdigit())[:3].zfill(3)
    nnf_d = ''.join(c for c in str(nnf) if c.isdigit())[:9].zfill(9)
    tpe_d = ''.join(c for c in str(tp_emis) if c.isdigit())[:1] or '1'
    cnf_d = ''.join(c for c in str(codigo_numerico) if c.isdigit())[:8].zfill(8)

    chave_43 = f'{cuf_d}{aamm_d}{cnpj_d}{mod_d}{ser_d}{nnf_d}{tpe_d}{cnf_d}'
    dv = calcular_digito_verificador(chave_43)
    chave_44 = chave_43 + dv
    return ChaveAcessoNFe(
        chave_43=chave_43,
        digito_verificador=dv,
        chave_44=chave_44,
        inf_nfe_id=f'NFe{chave_44}',
    )


def aamm_da_emissao(dh_emi: datetime | None = None) -> str:
    dt = dh_emi or datetime.now()
    return f'{dt.year % 100:02d}{dt.month:02d}'


@dataclass(frozen=True)
class SerieNumeroChaveDfe:
    """Série e número extraídos da chave de acesso NF-e/CT-e (44 posições)."""

    serie: str
    numero: str
    modelo: str


def extrair_serie_numero_da_chave_dfe(chave: str | None) -> SerieNumeroChaveDfe | None:
    """
    Extrai série e número da chave de acesso (layout SEFAZ, modelos 55 e 57).

  Posições: … mod(20-21) | série(22-24) | nNF(25-33) | …
    """
    digits = ''.join(c for c in str(chave or '').upper() if c.isalnum())
    if len(digits) != 44:
        return None
    modelo = digits[20:22]
    if modelo not in ('55', '57'):
        return None
    try:
        serie = str(int(digits[22:25]))
        numero = str(int(digits[25:34]))
    except ValueError:
        return None
    return SerieNumeroChaveDfe(serie=serie, numero=numero, modelo=modelo)
