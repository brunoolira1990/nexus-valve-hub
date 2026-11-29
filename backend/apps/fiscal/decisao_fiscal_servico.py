"""Serviço transacional de registro da decisão fiscal humana por item da conferência."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction

from apps.auditoria.servico import registrar_auditoria
from apps.fiscal.models import (
    ItemConferenciaDecisaoFiscal,
    ItemNFeEntradaConferencia,
    NFeEntradaConferencia,
)
from apps.fiscal.services.trava_estoque import detectar_trava_estoque
from apps.regras_fiscais.entrada_fiscal import (
    avaliar_item_entrada_fiscal,
    montar_contexto_fiscal_entrada,
)
from apps.regras_fiscais.sugestao_fiscal_segura import (
    calcular_hash_sugestao,
    gerar_sugestao_fiscal_seguro,
)

# Mapa: chave de decisão humana -> chave correspondente nos valores da sugestão da regra.
_CAMPOS_DECISAO_VS_REGRA: dict[str, str] = {
    'cfop_entrada': 'cfop_entrada',
    'cst_icms': 'cst_icms_esperado',
    'csosn': 'csosn_esperado',
    'aliquota_icms': 'aliquota_icms',
    'cst_ipi': 'cst_ipi_esperado',
    'aliquota_ipi': 'aliquota_ipi',
    'cst_pis': 'cst_pis_esperado',
    'aliquota_pis': 'aliquota_pis',
    'cst_cofins': 'cst_cofins_esperado',
    'aliquota_cofins': 'aliquota_cofins',
    'movimenta_estoque': 'movimenta_estoque',
    'exige_certificado_fornecedor': 'exige_certificado_fornecedor',
    'permite_credito_fiscal': 'permite_credito_fiscal',
}

_CAMPOS_DECIMAIS = frozenset({'aliquota_icms', 'aliquota_ipi', 'aliquota_pis', 'aliquota_cofins'})
_CAMPOS_BOOLEANOS = frozenset({'movimenta_estoque', 'exige_certificado_fornecedor', 'permite_credito_fiscal'})
_CAMPOS_PERMITIDOS = frozenset((*_CAMPOS_DECISAO_VS_REGRA.keys(), 'ncm'))


class DecisaoFiscalErro(Exception):
    def __init__(self, code: str, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status_code = status_code


def _normalizar_valor(chave: str, valor: Any) -> Any:
    if valor in (None, ''):
        return None if chave in _CAMPOS_DECIMAIS or chave in _CAMPOS_BOOLEANOS else ''
    if chave in _CAMPOS_BOOLEANOS:
        if isinstance(valor, bool):
            return valor
        if isinstance(valor, str):
            low = valor.strip().lower()
            if low in ('true', '1', 'sim'):
                return True
            if low in ('false', '0', 'nao', 'não'):
                return False
        return bool(valor)
    if chave in _CAMPOS_DECIMAIS:
        try:
            return str(Decimal(str(valor).replace(',', '.').strip()).normalize())
        except (InvalidOperation, ValueError):
            raise DecisaoFiscalErro('VALOR_INVALIDO', f'Valor numérico inválido para {chave}.')
    return str(valor).strip()


def _valores_divergem_da_referencia(valores_decididos: dict[str, Any], referencia_regra: dict[str, Any]) -> bool:
    for chave_dec, chave_regra in _CAMPOS_DECISAO_VS_REGRA.items():
        if chave_dec not in valores_decididos:
            continue
        dec_norm = _normalizar_valor(chave_dec, valores_decididos[chave_dec])
        ref_norm = _normalizar_valor(chave_dec, referencia_regra.get(chave_regra))
        if dec_norm != ref_norm:
            return True
    return False


@transaction.atomic
def registrar_decisao_fiscal_item(
    item_pk: int,
    dados: dict[str, Any],
    usuario,
) -> dict[str, Any]:
    """Valida trava global, persiste decisão humana e audita na mesma transação."""
    # Mesma ordem determinística de locks da trava de estoque e do ajuste fiscal.
    try:
        item_ref = ItemNFeEntradaConferencia.objects.only('id', 'conferencia_id').get(pk=item_pk)
    except ItemNFeEntradaConferencia.DoesNotExist as exc:
        raise DecisaoFiscalErro('ITEM_NAO_ENCONTRADO', 'Item da conferência não encontrado.', status_code=404) from exc

    conferencia = NFeEntradaConferencia.objects.select_for_update(of=('self',)).get(pk=item_ref.conferencia_id)
    trava = detectar_trava_estoque(conferencia.pk, for_update=True)
    if trava['bloqueado']:
        raise DecisaoFiscalErro(
            'ESTOQUE_JA_APLICADO',
            'Estoque já aplicado; edição requer estorno prévio.',
            status_code=409,
        )

    item = (
        ItemNFeEntradaConferencia.objects.select_related(
            'conferencia',
            'conferencia__nf_entrada_historica',
            'conferencia__nf_entrada_historica__fornecedor_emitente',
            'conferencia__nf_entrada_historica__empresa_destinataria',
            'item_nfe_historico',
            'produto',
        )
        .get(pk=item_ref.pk, conferencia_id=conferencia.pk)
    )

    valores_raw = dados.get('valores')
    if not isinstance(valores_raw, dict) or not valores_raw:
        raise DecisaoFiscalErro('VALORES_OBRIGATORIOS', 'Informe os valores fiscais decididos.')

    valores_limpos: dict[str, Any] = {}
    for chave, valor in valores_raw.items():
        if chave not in _CAMPOS_PERMITIDOS:
            continue
        valores_limpos[chave] = _normalizar_valor(chave, valor)
    if not valores_limpos:
        raise DecisaoFiscalErro('VALORES_OBRIGATORIOS', 'Nenhum campo fiscal válido informado.')

    motivo = str(dados.get('motivo') or '').strip()
    regra_id_req = dados.get('regra_id')
    if regra_id_req not in (None, ''):
        try:
            regra_id_req = int(regra_id_req)
        except (TypeError, ValueError) as exc:
            raise DecisaoFiscalErro('REGRA_INVALIDA', 'regra_id inválido.') from exc
    else:
        regra_id_req = None

    empresa_id = item.conferencia.nf_entrada_historica.empresa_destinataria_id
    contexto = montar_contexto_fiscal_entrada(item.conferencia, empresa_id)
    estado_atual = gerar_sugestao_fiscal_seguro(item, contexto)
    sugestao = estado_atual.get('sugestao')
    ambiguidade = estado_atual.get('ambiguidade') or []

    regra_id_final: int | None = regra_id_req
    cenario_id_final: int | None = estado_atual['situacao_atual'].get('cenario_id')
    alterado_manualmente = False

    if ambiguidade:
        concorrente = next((c for c in ambiguidade if c['regra_id'] == regra_id_req), None)
        if concorrente is not None:
            referencia = concorrente.get('valores') or {}
            # Preenche flags operacionais da regra escolhida se não vierem no payload.
            for flag in ('movimenta_estoque', 'exige_certificado_fornecedor', 'permite_credito_fiscal'):
                if flag not in valores_limpos and flag in referencia:
                    valores_limpos[flag] = referencia[flag]
            alterado_manualmente = _valores_divergem_da_referencia(valores_limpos, referencia)
            origem = (
                ItemConferenciaDecisaoFiscal.Origem.MANUAL
                if alterado_manualmente
                else ItemConferenciaDecisaoFiscal.Origem.RESOLUCAO_AMBIGUIDADE
            )
            regra_id_final = concorrente['regra_id']
        else:
            alterado_manualmente = True
            origem = ItemConferenciaDecisaoFiscal.Origem.MANUAL
    elif sugestao is not None:
        referencia = sugestao.get('valores') or {}
        for flag in ('movimenta_estoque', 'exige_certificado_fornecedor', 'permite_credito_fiscal'):
            if flag not in valores_limpos and flag in referencia:
                valores_limpos[flag] = referencia[flag]
        alterado_manualmente = _valores_divergem_da_referencia(valores_limpos, referencia)
        origem = (
            ItemConferenciaDecisaoFiscal.Origem.MANUAL
            if alterado_manualmente
            else ItemConferenciaDecisaoFiscal.Origem.SUGESTAO
        )
        regras_eq = sugestao.get('regras_equivalentes') or []
        if regra_id_final is None and regras_eq:
            regra_id_final = regras_eq[0]
        cenario_id_final = sugestao.get('cenario_id')
    else:
        alterado_manualmente = True
        origem = ItemConferenciaDecisaoFiscal.Origem.MANUAL

    anterior_obj = ItemConferenciaDecisaoFiscal.objects.filter(item_conferencia=item).first()
    if anterior_obj is not None and alterado_manualmente and not motivo:
        raise DecisaoFiscalErro(
            'MOTIVO_OBRIGATORIO',
            'Alteração de decisão anterior exige justificativa obrigatória.',
        )

    usuario_nome = ''
    if usuario is not None and getattr(usuario, 'pk', None):
        usuario_nome = (usuario.get_full_name() or usuario.get_username() or '').strip()

    estado_anterior = {
        'origem': anterior_obj.origem if anterior_obj else '',
        'alterado_manualmente': anterior_obj.alterado_manualmente if anterior_obj else False,
        'regra_id': anterior_obj.regra_id if anterior_obj else None,
        'motivo': anterior_obj.motivo if anterior_obj else '',
    }

    decisao, _ = ItemConferenciaDecisaoFiscal.objects.update_or_create(
        item_conferencia=item,
        defaults={
            'origem': origem,
            'alterado_manualmente': alterado_manualmente,
            'regra_id': regra_id_final,
            'cenario_id': cenario_id_final,
            'valores_json': valores_limpos,
            'motivo': motivo,
            'produto_id_snapshot': item.produto_id,
            'empresa_id_snapshot': empresa_id,
            'finalidade_snapshot': item.conferencia.finalidade_entrada or '',
            'sugestao_hash_snapshot': calcular_hash_sugestao(sugestao),
            'confirmado_por': usuario if getattr(usuario, 'pk', None) else None,
            'confirmado_por_nome': usuario_nome,
        },
    )

    registrar_auditoria(
        usuario=usuario,
        app_label='fiscal',
        model_name='itemconferenciadecisaofiscal',
        object_id=decisao.pk,
        operacao='UPDATE' if anterior_obj else 'CREATE',
        acao='decisao_fiscal_confirmada',
        estado_anterior=estado_anterior,
        estado_posterior={
            'origem': decisao.origem,
            'alterado_manualmente': decisao.alterado_manualmente,
            'regra_id': decisao.regra_id,
            'motivo': decisao.motivo,
        },
        allowlist=frozenset({'origem', 'alterado_manualmente', 'regra_id', 'motivo'}),
        mascarados=frozenset(),
    )

    payload_atualizado = gerar_sugestao_fiscal_seguro(item, contexto)
    payload_atualizado['resultado_fiscal'] = avaliar_item_entrada_fiscal(item, contexto, [])
    return payload_atualizado
