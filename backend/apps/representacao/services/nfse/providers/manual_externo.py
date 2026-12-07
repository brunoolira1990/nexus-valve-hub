"""Adapter oficial MANUAL_EXTERNO (RPS/DPS estruturado + registro de NFS-e emitida externamente)."""

from __future__ import annotations

from typing import Any

from apps.representacao.services.nfse.base import (
    NfseProviderAdapter,
    NfseProviderNotImplementedError,
    ResultadoEmissaoExterna,
    ResultadoGeracaoRps,
)
from apps.representacao.services.nfse.rps_builder import (
    construir_payload_rps_dps,
    gerar_xml_rps_dps_bytes,
)


class ManualExternoNfseAdapter(NfseProviderAdapter):
    """
    Adapter `MANUAL_EXTERNO`:
    - Estrutura os dados da prestação de serviços e o RPS/DPS canônico (sem simular emissão automática).
    - Custodia o XML RPS/DPS gerado e aguarda o registro da NFS-e emitida no portal municipal/nacional.
    """

    codigo_provedor = 'MANUAL_EXTERNO'
    suporta_emissao_automatica = False

    def gerar_rps_dps(self, nfse, config=None) -> ResultadoGeracaoRps:
        payload = construir_payload_rps_dps(nfse, config=config)
        xml_bytes = gerar_xml_rps_dps_bytes(payload)
        rps_tag = (nfse.numero_rps or f'id{nfse.pk}').replace('/', '_')
        return ResultadoGeracaoRps(
            payload_rps=payload,
            xml_bytes=xml_bytes,
            nome_arquivo_xml=f'rps_dps_{rps_tag}.xml',
            status_sugerido='AGUARDANDO_EMISSAO_EXTERNA',
            mensagem=(
                'RPS/DPS estruturado e custodiado com sucesso. Emita a NFS-e no portal municipal/nacional '
                'e registre o número, código de verificação e XML autorizado neste registro.'
            ),
        )

    def emitir_automatico(self, nfse, config=None) -> dict[str, Any]:
        raise NfseProviderNotImplementedError(
            'O modo MANUAL_EXTERNO não realiza transmissão automática via webservice. '
            'Utilize gerar_rps_dps e depois registrar_emissao_externa com os dados da NFS-e emitida.'
        )

    def validar_registro_externo(self, nfse, dados: dict[str, Any]) -> ResultadoEmissaoExterna:
        numero_nfse = (dados.get('numero_nfse') or '').strip()
        if not numero_nfse:
            raise ValueError('Informe o número oficial da NFS-e emitida externamente.')
        return ResultadoEmissaoExterna(
            numero_nfse=numero_nfse[:40],
            codigo_verificacao=(dados.get('codigo_verificacao') or '').strip()[:64],
            chave_nfse_nacional=(dados.get('chave_nfse_nacional') or '').strip()[:64],
            link_consulta_externa=(dados.get('link_consulta_externa') or '').strip()[:500],
            mensagem=f'NFS-e externa {numero_nfse} registrada com sucesso.',
        )
