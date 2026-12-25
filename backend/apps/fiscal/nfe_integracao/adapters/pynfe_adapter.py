"""Adaptador PyNFe — comunicação SEFAZ (sem SOAP manual)."""

from __future__ import annotations

import logging
import re
from contextlib import contextmanager
from typing import Any, Iterator

from apps.fiscal.nfe_integracao.adapters.exceptions import PyNFeComunicacaoError
from apps.fiscal.nfe_integracao.adapters.status_servico_parser import (
    log_diagnostico_resposta,
    normalizar_xml_bruto,
)

logger = logging.getLogger(__name__)


_PROXY_ENV_KEYS = (
    'HTTP_PROXY',
    'HTTPS_PROXY',
    'http_proxy',
    'https_proxy',
    'ALL_PROXY',
    'all_proxy',
)


@contextmanager
def requests_sem_proxy_ambiente() -> Iterator[None]:
    """
    Evita que HTTP(S)_PROXY do host (WSL/Docker/corporativo) desvie chamadas SEFAZ
    para páginas HTML de proxy/captive portal em dev/local.
    """
    import os

    import requests

    proxy_backup = {key: os.environ.pop(key, None) for key in _PROXY_ENV_KEYS}
    original_post = requests.post
    original_session_request = requests.Session.request
    original_session_init = requests.Session.__init__

    def post_sem_proxy(*args: Any, **kwargs: Any) -> Any:
        proxies = dict(kwargs.get('proxies') or {})
        proxies.setdefault('http', None)
        proxies.setdefault('https', None)
        kwargs['proxies'] = proxies
        return original_post(*args, **kwargs)

    def session_request_sem_proxy(self: Any, method: str, url: str, **kwargs: Any) -> Any:
        proxies = dict(kwargs.get('proxies') or {})
        proxies.setdefault('http', None)
        proxies.setdefault('https', None)
        kwargs['proxies'] = proxies
        return original_session_request(self, method, url, **kwargs)

    def session_init_sem_proxy(self: Any, *args: Any, **kwargs: Any) -> None:
        original_session_init(self, *args, **kwargs)
        self.trust_env = False

    requests.post = post_sem_proxy  # type: ignore[method-assign]
    requests.Session.request = session_request_sem_proxy  # type: ignore[method-assign]
    requests.Session.__init__ = session_init_sem_proxy  # type: ignore[method-assign]
    try:
        yield
    finally:
        requests.post = original_post  # type: ignore[method-assign]
        requests.Session.request = original_session_request  # type: ignore[method-assign]
        requests.Session.__init__ = original_session_init  # type: ignore[method-assign]
        for key, value in proxy_backup.items():
            if value is not None:
                os.environ[key] = value


def resolver_url_status_servico(comunicacao: Any, *, modelo: str = 'nfe') -> str:
    """Resolve URL pública do webservice NFeStatusServico4 (sem dados sensíveis)."""
    try:
        return str(comunicacao._get_url(modelo, 'STATUS') or '')
    except Exception as exc:
        logger.debug('Falha ao resolver URL status_servico: %s', exc)
        return ''


def resolver_url_evento_manifestacao(comunicacao: Any) -> str:
    """URL do NFeRecepcaoEvento4 no Ambiente Nacional (manifestação do destinatário)."""
    try:
        return str(comunicacao._get_url_an(consulta='EVENTOS') or '')
    except Exception as exc:
        logger.debug('Falha ao resolver URL manifestação AN: %s', exc)
        return ''


def criar_comunicacao_sefaz(
    uf: str,
    caminho_certificado: str,
    senha: str,
    *,
    homologacao: bool = True,
) -> Any:
    """Instancia ComunicacaoSefaz do PyNFe."""
    try:
        from pynfe.processamento.comunicacao import ComunicacaoSefaz
    except ImportError as exc:
        raise PyNFeComunicacaoError(
            f'PyNFe indisponível ({exc}). Instale PyNFe, signxml, requests e suds-py3 '
            '(requirements.txt) e reconstrua o container: docker compose build backend.',
        ) from exc

    uf_norm = (uf or 'SP').strip().lower()
    try:
        return ComunicacaoSefaz(uf_norm, caminho_certificado, senha, homologacao=homologacao)
    except Exception as exc:
        msg = str(exc).lower()
        if 'password' in msg or 'senha' in msg or 'mac verify' in msg or 'pkcs12' in msg:
            raise PyNFeComunicacaoError(
                'Certificado digital inválido ou senha incorreta.',
            ) from exc
        raise PyNFeComunicacaoError(f'Falha ao inicializar ComunicacaoSefaz: {exc}') from exc


def status_servico_nfe(
    comunicacao: Any,
    *,
    modelo: str = 'nfe',
    timeout: int | None = 30,
) -> Any:
    """
    Consulta status do serviço NF-e (NFeStatusServico4).

    Retorna objeto Response-like do requests com .text / .content.
    """
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.status_servico(modelo, timeout=timeout)
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'WebService indisponível ou timeout ao consultar a SEFAZ.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError(
                'Erro ao conectar ao WebService da SEFAZ.',
            ) from exc
        raise PyNFeComunicacaoError(f'Erro na consulta status_servico: {exc}') from exc


def extrair_xml_resposta(resposta: Any) -> str:
    """Normaliza corpo XML da resposta PyNFe (delega ao parser 3.6.1)."""
    log_diagnostico_resposta(resposta, contexto='extrair_xml_resposta')
    return normalizar_xml_bruto(resposta)


def consulta_cadastro_contribuinte(
    comunicacao: Any,
    documento: str,
    *,
    uf: str,
    tipo: str = 'CNPJ',
    modelo: str = 'nfe',
) -> Any:
    """Consulta cadastro do contribuinte (NFeConsultaCadastro / CadConsultaCadastro4)."""
    tipo_norm = (tipo or 'CNPJ').strip().upper()
    if tipo_norm == 'CNPJ':
        doc = re.sub(r'[^0-9A-Za-z]', '', str(documento or '')).upper()
        documento_valido = bool(re.fullmatch(r'[0-9A-Z]{14}', doc))
    else:
        doc = ''.join(ch for ch in str(documento or '') if ch.isdigit())
        documento_valido = len(doc) in {11, 14}
    uf_norm = (uf or '').strip().upper()
    if not documento_valido:
        raise PyNFeComunicacaoError('CNPJ inválido para consulta cadastral SEFAZ.')
    if len(uf_norm) != 2:
        raise PyNFeComunicacaoError('UF inválida para consulta cadastral SEFAZ.')
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.consulta_cadastro(modelo, doc, tipo=tipo_norm, uf=uf_norm)
    except PyNFeComunicacaoError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'Tempo esgotado ao consultar cadastro na SEFAZ. Tente novamente em instantes.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError('Erro ao conectar ao WebService da SEFAZ.') from exc
        if 'cadastro' in msg and ('url' in msg or 'endpoint' in msg or 'not found' in msg):
            raise PyNFeComunicacaoError(
                'Consulta cadastral SEFAZ não configurada para esta UF.',
            ) from exc
        raise PyNFeComunicacaoError(f'Erro na consulta cadastro SEFAZ: {exc}') from exc


def consulta_situacao_nfe(
    comunicacao: Any,
    chave_acesso: str,
    *,
    modelo: str = 'nfe',
) -> Any:
    """Consulta situação da NF-e na SEFAZ (NFeConsultaProtocolo4 / consSitNFe)."""
    chave = (chave_acesso or '').strip()
    if len(chave) != 44 or not chave.isalnum():
        raise PyNFeComunicacaoError('Chave de acesso inválida para consulta SEFAZ.')
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.consulta_nota(modelo, chave)
    except PyNFeComunicacaoError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'Tempo esgotado ao consultar a SEFAZ. Verifique certificado/rede e tente novamente.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError('Erro ao conectar ao WebService da SEFAZ.') from exc
        raise PyNFeComunicacaoError(f'Erro na consulta situação NF-e: {exc}') from exc


def transmitir_inutilizacao_nfe(
    comunicacao: Any,
    *,
    modelo: str = 'nfe',
    cnpj: str,
    numero_inicial: int,
    numero_final: int,
    justificativa: str,
    serie: str,
    ano: int | None = None,
) -> Any:
    """Transmite inutilização de numeração à SEFAZ (NFeInutilizacao4)."""
    doc = ''.join(ch for ch in str(cnpj or '') if ch.isdigit())
    if len(doc) not in (11, 14):
        raise PyNFeComunicacaoError('CNPJ/CPF inválido para inutilização SEFAZ.')
    if numero_inicial < 1 or numero_final < numero_inicial:
        raise PyNFeComunicacaoError('Faixa de numeração inválida para inutilização SEFAZ.')
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.inutilizacao(
                modelo,
                doc,
                int(numero_inicial),
                int(numero_final),
                justificativa=justificativa,
                ano=ano,
                serie=str(serie),
            )
    except PyNFeComunicacaoError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'Tempo esgotado ao transmitir inutilização à SEFAZ. Verifique certificado/rede e tente novamente.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError('Erro ao conectar ao WebService da SEFAZ.') from exc
        raise PyNFeComunicacaoError(f'Erro na inutilização de numeração NF-e: {exc}') from exc


def transmitir_evento_nfe(
    comunicacao: Any,
    evento_assinado: Any,
    *,
    modelo: str = 'nfe',
    id_lote: int = 1,
) -> Any:
    """Transmite evento NF-e à SEFAZ (NFeRecepcaoEvento4 — CC-e, cancelamento, etc.)."""
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.evento(modelo, evento_assinado, id_lote=id_lote)
    except PyNFeComunicacaoError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'Tempo esgotado ao transmitir evento à SEFAZ. Verifique certificado/rede e tente novamente.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError('Erro ao conectar ao WebService da SEFAZ.') from exc
        raise PyNFeComunicacaoError(f'Erro na transmissão do evento NF-e: {exc}') from exc


def criar_comunicacao_evento_an(
    uf: str,
    caminho_certificado: str,
    senha: str,
    *,
    homologacao: bool = False,
) -> Any:
    """ComunicacaoSefaz para eventos do Ambiente Nacional (EPEC, manifestação).

    A PyNFe só roteia para o AN eventos com tpEvento iniciado em '2'
    (manifestação do destinatário); o EPEC (110140) cairia no serviço da UF
    de origem — justamente a SEFAZ indisponível. Aqui a resolução de URL de
    EVENTOS é forçada para o Ambiente Nacional (cOrgao=91).
    """
    comunicacao = criar_comunicacao_sefaz(
        uf,
        caminho_certificado,
        senha,
        homologacao=homologacao,
    )

    def _get_url_an_eventos(modelo, consulta, contingencia=False):
        if consulta != 'EVENTOS':
            raise PyNFeComunicacaoError(
                'Comunicação de evento AN suporta apenas o serviço EVENTOS.',
            )
        return comunicacao._get_url_an(consulta='EVENTOS')  # noqa: SLF001

    comunicacao._get_url = _get_url_an_eventos  # noqa: SLF001 — adaptador sobre a PyNFe
    return comunicacao


def criar_comunicacao_cte(
    uf: str,
    caminho_certificado: str,
    senha: str,
    *,
    homologacao: bool = False,
) -> Any:
    """Instancia ComunicacaoCTe do PyNFe."""
    try:
        from pynfe.processamento.comunicacao import ComunicacaoCTe
    except ImportError as exc:
        raise PyNFeComunicacaoError(
            f'PyNFe indisponível ({exc}). Instale PyNFe e reconstrua o container backend.',
        ) from exc

    uf_norm = (uf or 'SP').strip().lower()
    try:
        return ComunicacaoCTe(uf_norm, caminho_certificado, senha, homologacao=homologacao)
    except Exception as exc:
        msg = str(exc).lower()
        if 'password' in msg or 'senha' in msg or 'mac verify' in msg or 'pkcs12' in msg:
            raise PyNFeComunicacaoError('Certificado digital inválido ou senha incorreta.') from exc
        raise PyNFeComunicacaoError(f'Falha ao inicializar ComunicacaoCTe: {exc}') from exc


def consulta_distribuicao_dfe_nfe(
    comunicacao: Any,
    cnpj: str,
    *,
    nsu: int = 0,
) -> Any:
    """Distribuição DF-e NF-e (distNSU) via NFeDistribuicaoDFe."""
    doc = ''.join(ch for ch in str(cnpj or '') if ch.isdigit())
    if len(doc) != 14:
        raise PyNFeComunicacaoError('CNPJ inválido para distribuição DF-e NF-e.')
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.consulta_distribuicao(cnpj=doc, nsu=nsu, consulta_nsu_especifico=False)
    except PyNFeComunicacaoError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'Tempo esgotado ao consultar distribuição NF-e na SEFAZ.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError('Erro ao conectar ao WebService de distribuição NF-e.') from exc
        raise PyNFeComunicacaoError(f'Erro na distribuição DF-e NF-e: {exc}') from exc


def consulta_distribuicao_dfe_nfe_por_chave(
    comunicacao: Any,
    cnpj: str,
    chave: str,
) -> Any:
    """Distribuição DF-e NF-e por chave de acesso (consChNFe)."""
    doc = ''.join(ch for ch in str(cnpj or '') if ch.isdigit())
    ch = ''.join(ch for ch in str(chave or '').upper() if ch.isalnum())
    if len(doc) != 14:
        raise PyNFeComunicacaoError('CNPJ inválido para distribuição DF-e NF-e.')
    if len(ch) != 44:
        raise PyNFeComunicacaoError('Chave de acesso inválida para consulta DF-e.')
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.consulta_distribuicao(
                cnpj=doc,
                chave=ch,
            )
    except PyNFeComunicacaoError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'Tempo esgotado ao consultar NF-e por chave na SEFAZ.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError('Erro ao conectar ao WebService de distribuição NF-e.') from exc
        raise PyNFeComunicacaoError(f'Erro na consulta DF-e por chave: {exc}') from exc


def consulta_distribuicao_dfe_cte(
    comunicacao: Any,
    cnpj: str,
    *,
    nsu: int = 0,
) -> Any:
    """Distribuição DF-e CT-e (distNSU) via CTeDistribuicaoDFe."""
    doc = ''.join(ch for ch in str(cnpj or '') if ch.isdigit())
    if len(doc) != 14:
        raise PyNFeComunicacaoError('CNPJ inválido para distribuição DF-e CT-e.')
    try:
        with requests_sem_proxy_ambiente():
            return comunicacao.consulta_distribuicao(cnpj=doc, nsu=nsu, consulta_nsu_especifico=False)
    except PyNFeComunicacaoError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if 'timeout' in msg or 'timed out' in msg:
            raise PyNFeComunicacaoError(
                'Tempo esgotado ao consultar distribuição CT-e na SEFAZ.',
            ) from exc
        if 'connection' in msg or 'conex' in msg or 'network' in msg:
            raise PyNFeComunicacaoError('Erro ao conectar ao WebService de distribuição CT-e.') from exc
        raise PyNFeComunicacaoError(f'Erro na distribuição DF-e CT-e: {exc}') from exc


# ---------------------------------------------------------------------------
# Contingência SVC-AN / SVC-RS (tpEmis 6/7) — endpoints atuais layout 4.00.
# A PyNFe instalada traz URLs antigas (pré-4.00) e, com contingencia=True,
# roteia SP para a SVAN; por isso a comunicação SVC é explícita aqui,
# reaproveitando apenas a construção SOAP e o certificado da PyNFe.
# ---------------------------------------------------------------------------

URLS_CONTINGENCIA_SVC = {
    # tpEmis 6 — SVC-AN (Ambiente Nacional)
    '6': {
        False: {  # produção
            'AUTORIZACAO': 'https://www.sefazvirtual.fazenda.gov.br/NFeAutorizacao4/NFeAutorizacao4.asmx',
            'RECIBO': 'https://www.sefazvirtual.fazenda.gov.br/NFeRetAutorizacao4/NFeRetAutorizacao4.asmx',
            'CHAVE': 'https://www.sefazvirtual.fazenda.gov.br/NFeConsultaProtocolo4/NFeConsultaProtocolo4.asmx',
            'STATUS': 'https://www.sefazvirtual.fazenda.gov.br/NFeStatusServico4/NFeStatusServico4.asmx',
            'EVENTOS': 'https://www.sefazvirtual.fazenda.gov.br/NFeRecepcaoEvento4/NFeRecepcaoEvento4.asmx',
            'INUTILIZACAO': 'https://www.sefazvirtual.fazenda.gov.br/NFeInutilizacao4/NFeInutilizacao4.asmx',
        },
        True: {  # homologação
            'AUTORIZACAO': 'https://hom.sefazvirtual.fazenda.gov.br/NFeAutorizacao4/NFeAutorizacao4.asmx',
            'RECIBO': 'https://hom.sefazvirtual.fazenda.gov.br/NFeRetAutorizacao4/NFeRetAutorizacao4.asmx',
            'CHAVE': 'https://hom.sefazvirtual.fazenda.gov.br/NFeConsultaProtocolo4/NFeConsultaProtocolo4.asmx',
            'STATUS': 'https://hom.sefazvirtual.fazenda.gov.br/NFeStatusServico4/NFeStatusServico4.asmx',
            'EVENTOS': 'https://hom.sefazvirtual.fazenda.gov.br/NFeRecepcaoEvento4/NFeRecepcaoEvento4.asmx',
            'INUTILIZACAO': 'https://hom.sefazvirtual.fazenda.gov.br/NFeInutilizacao4/NFeInutilizacao4.asmx',
        },
    },
    # tpEmis 7 — SVC-RS (SEFAZ Virtual de Contingência do RS)
    '7': {
        False: {  # produção
            'AUTORIZACAO': 'https://nfe.svrs.rs.gov.br/ws/NfeAutorizacao/NFeAutorizacao4.asmx',
            'RECIBO': 'https://nfe.svrs.rs.gov.br/ws/NfeRetAutorizacao/NFeRetAutorizacao4.asmx',
            'CHAVE': 'https://nfe.svrs.rs.gov.br/ws/NfeConsulta/NfeConsulta4.asmx',
            'STATUS': 'https://nfe.svrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx',
            'EVENTOS': 'https://nfe.svrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx',
            'INUTILIZACAO': 'https://nfe.svrs.rs.gov.br/ws/nfeinutilizacao/nfeinutilizacao4.asmx',
        },
        True: {  # homologação
            'AUTORIZACAO': 'https://nfe-homologacao.svrs.rs.gov.br/ws/NfeAutorizacao/NFeAutorizacao4.asmx',
            'RECIBO': 'https://nfe-homologacao.svrs.rs.gov.br/ws/NfeRetAutorizacao/NFeRetAutorizacao4.asmx',
            'CHAVE': 'https://nfe-homologacao.svrs.rs.gov.br/ws/NfeConsulta/NfeConsulta4.asmx',
            'STATUS': 'https://nfe-homologacao.svrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx',
            'EVENTOS': 'https://nfe-homologacao.svrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx',
            'INUTILIZACAO': 'https://nfe-homologacao.svrs.rs.gov.br/ws/nfeinutilizacao/nfeinutilizacao4.asmx',
        },
    },
}


def criar_comunicacao_contingencia(
    uf: str,
    caminho_certificado: str,
    senha: str,
    *,
    homologacao: bool = False,
    tp_emis: str = '6',
) -> Any:
    """ComunicacaoSefaz apontando para a SVC (tpEmis 6=SVC-AN, 7=SVC-RS).

    Sobrescreve apenas a resolução de URL; SOAP, certificado A1 e parsing
    de retorno continuam os da PyNFe.
    """
    tp = ''.join(c for c in str(tp_emis).upper() if c.isalnum())[:1]
    if tp not in URLS_CONTINGENCIA_SVC:
        raise PyNFeComunicacaoError(
            f'tpEmis={tp_emis} não é contingência SVC (use 6=SVC-AN ou 7=SVC-RS).',
        )
    comunicacao = criar_comunicacao_sefaz(
        uf,
        caminho_certificado,
        senha,
        homologacao=homologacao,
    )
    urls = URLS_CONTINGENCIA_SVC[tp][bool(homologacao)]

    def _get_url_svc(modelo, consulta, contingencia=False, _urls=urls):
        if modelo != 'nfe':
            raise PyNFeComunicacaoError('Contingência SVC suportada apenas para NF-e (modelo 55).')
        url = _urls.get(consulta)
        if not url:
            raise PyNFeComunicacaoError(f'Serviço {consulta} sem URL SVC configurada.')
        comunicacao.url = url
        return url

    comunicacao._get_url = _get_url_svc  # noqa: SLF001 — adaptador sobre a PyNFe
    comunicacao.tp_emis_contingencia = tp
    return comunicacao
