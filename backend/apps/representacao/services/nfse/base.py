"""Interface abstrata e registro plugável de adapters de NFS-e de Comissões."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class NfseProviderNotImplementedError(NotImplementedError):
    """Sinaliza provedor futuro ainda não habilitado para transmissão automática."""


@dataclass
class ResultadoGeracaoRps:
    payload_rps: dict[str, Any]
    xml_bytes: bytes
    nome_arquivo_xml: str
    status_sugerido: str
    mensagem: str


@dataclass
class ResultadoEmissaoExterna:
    numero_nfse: str
    codigo_verificacao: str
    chave_nfse_nacional: str
    link_consulta_externa: str
    mensagem: str


class NfseProviderAdapter(ABC):
    """Contrato base para adapters plugáveis de emissão/registro de NFS-e."""

    codigo_provedor: str = ''
    suporta_emissao_automatica: bool = False

    @abstractmethod
    def gerar_rps_dps(self, nfse, config=None) -> ResultadoGeracaoRps:
        """Gera estrutura canônica e XML de RPS/DPS respeitando o tomador contratual."""

    @abstractmethod
    def emitir_automatico(self, nfse, config=None) -> dict[str, Any]:
        """Transmissão automática para provedores futuros (não disponível em MANUAL_EXTERNO)."""

    @abstractmethod
    def validar_registro_externo(self, nfse, dados: dict[str, Any]) -> ResultadoEmissaoExterna:
        """Valida os dados de NFS-e emitida externamente no portal municipal/nacional."""


_ADAPTER_REGISTRY: dict[str, type[NfseProviderAdapter]] = {}


def registrar_adapter_nfse(adapter_cls: type[NfseProviderAdapter]) -> None:
    _ADAPTER_REGISTRY[adapter_cls.codigo_provedor] = adapter_cls


def obter_adapter_nfse(codigo_provedor: str) -> NfseProviderAdapter:
    # Garante registro do adapter padrão MANUAL_EXTERNO
    if 'MANUAL_EXTERNO' not in _ADAPTER_REGISTRY:
        from apps.representacao.services.nfse.providers.manual_externo import (
            ManualExternoNfseAdapter,
        )

        registrar_adapter_nfse(ManualExternoNfseAdapter)

    adapter_cls = _ADAPTER_REGISTRY.get(codigo_provedor)
    if adapter_cls is not None:
        return adapter_cls()

    raise NfseProviderNotImplementedError(
        f'O provedor de NFS-e "{codigo_provedor}" está previsto na arquitetura de adapters plugáveis, '
        f'mas ainda não possui integração automática homologada neste ambiente. '
        f'Utilize o fluxo "MANUAL_EXTERNO" (RPS/DPS estruturado + registro da NFS-e emitida externamente).'
    )
