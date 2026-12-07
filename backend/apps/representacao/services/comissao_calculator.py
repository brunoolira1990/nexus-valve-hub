"""Motor de cálculo de comissões de Representação Comercial (Etapa 4).

Princípios invioláveis:
- Zero valores fixos (sem percentual, prazo, dia de corte ou alíquota hardcoded).
- Todas as regras de base, flags, faixas, fato gerador e estorno são lidas da
  `ContratoRepresentacaoVersao` aplicável e registradas em `memoria_calculo_json`.
- Separação estrita dos 3 domínios de eventos (Fiscal, Comercial e Financeiro).
- Idempotência absoluta por `chave_idempotencia` única.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db import transaction
from django.db.models import Sum

from apps.representacao.models import (
    ContratoRepresentacaoVersao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    EventoFinanceiroOperacaoRepresentacao,
    EventoFiscalDocumentoTerceiro,
    ItemPedidoRepresentacao,
    LancamentoComissao,
    PedidoRepresentacao,
    RegraComissaoFaixa,
    VinculoFaturamentoRepresentacao,
)
from apps.representacao.services.auditoria_rep import auditar_lancamento_comissao
from apps.representacao.services.contrato_service import (
    resolver_tomador_nfse_versao,
    resolver_versao_vigente,
)

CENTAVO = Decimal('0.01')
CEM = Decimal('100')
ZERO = Decimal('0.00')


class ComissaoCalculatorError(ValueError):
    """Erro de regra de cálculo de comissão no módulo de Representação Comercial."""


def _q2(valor: Decimal) -> Decimal:
    return (valor or ZERO).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _resolver_versao_para_operacao(
    *,
    empresa_id: int,
    representada_id: int,
    documento: DocumentoFiscalTerceiro | None = None,
    pedido: PedidoRepresentacao | None = None,
    data_fallback: date | None = None,
) -> ContratoRepresentacaoVersao | None:
    """Resolve deterministicamente a versão contratual aplicável à operação."""
    if pedido is not None and pedido.contrato_versao_id:
        return pedido.contrato_versao

    data_faturamento = (
        documento.data_emissao.date()
        if (documento is not None and documento.data_emissao is not None)
        else data_fallback
    )
    data_pedido = pedido.data_emissao if pedido is not None else None

    # Primeiro tenta pela data de faturamento; se a versão vigente indicar DATA_PEDIDO, reavalia pela data do pedido
    data_ref = data_faturamento or data_pedido or date.today()
    versao = resolver_versao_vigente(
        empresa_id=empresa_id,
        representada_id=representada_id,
        data_referencia=data_ref,
    )
    if (
        versao is not None
        and versao.referencia_vigencia_regra
        == ContratoRepresentacaoVersao.ReferenciaVigencia.DATA_PEDIDO
        and data_pedido is not None
        and data_pedido != data_ref
    ):
        versao_ped = resolver_versao_vigente(
            empresa_id=empresa_id,
            representada_id=representada_id,
            data_referencia=data_pedido,
            contrato_id=versao.contrato_id,
        )
        if versao_ped is not None:
            return versao_ped
    return versao


def calcular_base_comissao_documento(
    documento: DocumentoFiscalTerceiro,
    versao: ContratoRepresentacaoVersao,
    *,
    proporcao: Decimal = Decimal('1'),
) -> tuple[Decimal, dict[str, Any]]:
    """
    Calcula a base de cálculo de comissão a partir dos totais reais do XML de terceiro
    aplicando exatamente o modo e as flags parametrizadas na versão contratual.
    """
    v_prod = documento.v_prod or ZERO
    v_nf = documento.v_nf or ZERO
    v_ipi = documento.v_ipi or ZERO
    v_icms = documento.v_icms or ZERO
    v_icms_st = documento.v_icms_st or ZERO
    v_frete = documento.v_frete or ZERO
    v_seg = documento.v_seg or ZERO
    v_desc = documento.v_desc or ZERO
    v_outro = documento.v_outro or ZERO
    v_pis = documento.v_pis or ZERO
    v_cofins = documento.v_cofins or ZERO
    v_ibs = documento.v_ibs or ZERO
    v_cbs = documento.v_cbs or ZERO

    modo = versao.base_calculo_comissao
    passos: list[dict[str, str]] = []

    if modo == ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_TOTAL_NF:
        base_doc = v_nf
        passos.append({'etapa': 'base_inicial_valor_total_nf', 'valor': str(v_nf)})
        if versao.abater_desconto and v_desc > ZERO:
            base_doc -= v_desc
            passos.append({'etapa': 'abater_desconto', 'valor': f'-{v_desc}'})
        if versao.abater_icms and v_icms > ZERO:
            base_doc -= v_icms
            passos.append({'etapa': 'abater_icms', 'valor': f'-{v_icms}'})
        if versao.abater_pis_cofins and (v_pis + v_cofins) > ZERO:
            base_doc -= v_pis + v_cofins
            passos.append({'etapa': 'abater_pis_cofins', 'valor': f'-{v_pis + v_cofins}'})
        if versao.abater_ibs_cbs and (v_ibs + v_cbs) > ZERO:
            base_doc -= v_ibs + v_cbs
            passos.append({'etapa': 'abater_ibs_cbs', 'valor': f'-{v_ibs + v_cbs}'})
    elif modo == ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_LIQUIDO_SEM_IPI:
        base_doc = v_nf - v_ipi
        passos.append({'etapa': 'base_inicial_nf_sem_ipi', 'valor': str(base_doc)})
        if versao.abater_icms and v_icms > ZERO:
            base_doc -= v_icms
            passos.append({'etapa': 'abater_icms', 'valor': f'-{v_icms}'})
        if versao.abater_pis_cofins and (v_pis + v_cofins) > ZERO:
            base_doc -= v_pis + v_cofins
            passos.append({'etapa': 'abater_pis_cofins', 'valor': f'-{v_pis + v_cofins}'})
        if versao.abater_ibs_cbs and (v_ibs + v_cbs) > ZERO:
            base_doc -= v_ibs + v_cbs
            passos.append({'etapa': 'abater_ibs_cbs', 'valor': f'-{v_ibs + v_cbs}'})
    elif modo == ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_LIQUIDO_SEM_IMPOSTOS:
        impostos_abatidos = v_icms + v_pis + v_cofins + v_ibs + v_cbs
        base_doc = v_prod - impostos_abatidos
        passos.append({'etapa': 'base_inicial_produtos', 'valor': str(v_prod)})
        passos.append({'etapa': 'abater_tributos_sobre_produtos', 'valor': f'-{impostos_abatidos}'})
        if versao.abater_desconto and v_desc > ZERO:
            base_doc -= v_desc
            passos.append({'etapa': 'abater_desconto', 'valor': f'-{v_desc}'})
        if versao.incluir_frete and v_frete > ZERO:
            base_doc += v_frete
            passos.append({'etapa': 'incluir_frete', 'valor': f'+{v_frete}'})
        if versao.incluir_seguro and v_seg > ZERO:
            base_doc += v_seg
            passos.append({'etapa': 'incluir_seguro', 'valor': f'+{v_seg}'})
        if versao.incluir_outras_despesas and v_outro > ZERO:
            base_doc += v_outro
            passos.append({'etapa': 'incluir_outras_despesas', 'valor': f'+{v_outro}'})
    else:
        # VALOR_PRODUTOS ou FORMULA_CUSTOMIZADA: parte de v_prod e aplica exatamente cada flag configurada
        base_doc = v_prod
        passos.append({'etapa': 'base_inicial_valor_produtos', 'valor': str(v_prod)})
        if versao.incluir_ipi and v_ipi > ZERO:
            base_doc += v_ipi
            passos.append({'etapa': 'incluir_ipi', 'valor': f'+{v_ipi}'})
        if versao.incluir_icms_st and v_icms_st > ZERO:
            base_doc += v_icms_st
            passos.append({'etapa': 'incluir_icms_st', 'valor': f'+{v_icms_st}'})
        if versao.incluir_frete and v_frete > ZERO:
            base_doc += v_frete
            passos.append({'etapa': 'incluir_frete', 'valor': f'+{v_frete}'})
        if versao.incluir_seguro and v_seg > ZERO:
            base_doc += v_seg
            passos.append({'etapa': 'incluir_seguro', 'valor': f'+{v_seg}'})
        if versao.incluir_outras_despesas and v_outro > ZERO:
            base_doc += v_outro
            passos.append({'etapa': 'incluir_outras_despesas', 'valor': f'+{v_outro}'})
        if versao.abater_desconto and v_desc > ZERO:
            base_doc -= v_desc
            passos.append({'etapa': 'abater_desconto', 'valor': f'-{v_desc}'})
        if versao.abater_icms and v_icms > ZERO:
            base_doc -= v_icms
            passos.append({'etapa': 'abater_icms', 'valor': f'-{v_icms}'})
        if versao.abater_pis_cofins and (v_pis + v_cofins) > ZERO:
            base_doc -= v_pis + v_cofins
            passos.append({'etapa': 'abater_pis_cofins', 'valor': f'-{v_pis + v_cofins}'})
        if versao.abater_ibs_cbs and (v_ibs + v_cbs) > ZERO:
            base_doc -= v_ibs + v_cbs
            passos.append({'etapa': 'abater_ibs_cbs', 'valor': f'-{v_ibs + v_cbs}'})

    if base_doc < ZERO:
        base_doc = ZERO

    prop = max(Decimal('0'), min(Decimal('1'), proporcao))
    base_proporcional = _q2(base_doc * prop)

    detalhe = {
        'base_calculo_modo': modo,
        'flags': {
            'incluir_ipi': versao.incluir_ipi,
            'incluir_icms_st': versao.incluir_icms_st,
            'incluir_frete': versao.incluir_frete,
            'incluir_seguro': versao.incluir_seguro,
            'incluir_outras_despesas': versao.incluir_outras_despesas,
            'abater_desconto': versao.abater_desconto,
            'abater_icms': versao.abater_icms,
            'abater_pis_cofins': versao.abater_pis_cofins,
            'abater_ibs_cbs': versao.abater_ibs_cbs,
        },
        'valores_xml': {
            'v_prod': str(v_prod),
            'v_nf': str(v_nf),
            'v_ipi': str(v_ipi),
            'v_icms': str(v_icms),
            'v_icms_st': str(v_icms_st),
            'v_frete': str(v_frete),
            'v_seg': str(v_seg),
            'v_desc': str(v_desc),
            'v_outro': str(v_outro),
            'v_pis': str(v_pis),
            'v_cofins': str(v_cofins),
            'v_ibs': str(v_ibs),
            'v_cbs': str(v_cbs),
        },
        'passos': passos,
        'base_integral_documento': str(_q2(base_doc)),
        'proporcao_aplicada': str(prop.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)),
        'base_final': str(base_proporcional),
    }
    return base_proporcional, detalhe


def _faixa_casa(
    faixa: RegraComissaoFaixa,
    *,
    cliente_id: int | None,
    uf_destino: str,
    ncms: set[str],
    familias_ids: set[int],
    base_valor: Decimal,
    desconto_pct: Decimal,
) -> bool:
    if faixa.cliente_especifico_id and faixa.cliente_especifico_id != cliente_id:
        return False
    if faixa.uf_destino and faixa.uf_destino.upper() != (uf_destino or '').upper():
        return False
    if faixa.ncm_prefixo:
        if not any(ncm.startswith(faixa.ncm_prefixo) for ncm in ncms):
            return False
    if faixa.familia_produto_id and faixa.familia_produto_id not in familias_ids:
        return False
    if faixa.valor_minimo is not None and base_valor < faixa.valor_minimo:
        return False
    if faixa.valor_maximo is not None and base_valor > faixa.valor_maximo:
        return False
    if faixa.desconto_min_percentual is not None and desconto_pct < faixa.desconto_min_percentual:
        return False
    if faixa.desconto_max_percentual is not None and desconto_pct > faixa.desconto_max_percentual:
        return False
    return True


def resolver_aliquota_comissao(
    *,
    versao: ContratoRepresentacaoVersao,
    documento: DocumentoFiscalTerceiro,
    pedido: PedidoRepresentacao | None = None,
    item_pedido: ItemPedidoRepresentacao | None = None,
    base_valor: Decimal = ZERO,
) -> tuple[Decimal, dict[str, Any]]:
    """
    Resolve a alíquota de comissão com ordem determinística:
    1) Override explícito e auditado no item do pedido de representação.
    2) Primeira `RegraComissaoFaixa` ativa da versão contratual (ordenada por prioridade).
    3) `aliquota_comissao_padrao` da versão contratual.
    """
    if item_pedido is not None and item_pedido.aliquota_comissao_override is not None:
        return item_pedido.aliquota_comissao_override, {
            'origem': 'OVERRIDE_ITEM_PEDIDO',
            'item_pedido_id': item_pedido.pk,
            'justificativa_override': item_pedido.justificativa_override_comissao,
            'aliquota': str(item_pedido.aliquota_comissao_override),
        }

    cliente = (pedido.cliente if pedido is not None else None) or documento.cliente
    cliente_id = cliente.pk if cliente is not None else None
    uf_destino = (getattr(cliente, 'uf', '') or '').strip().upper()

    ncms: set[str] = set()
    familias_ids: set[int] = set()
    desconto_pct = ZERO

    if item_pedido is not None:
        if item_pedido.ncm:
            ncms.add(item_pedido.ncm)
        if item_pedido.produto_id and item_pedido.produto and item_pedido.produto.familia_id:
            familias_ids.add(item_pedido.produto.familia_id)
        desconto_pct = item_pedido.desconto_percentual or ZERO
    elif pedido is not None:
        itens_ped = list(pedido.itens.select_related('produto').all())
        for ip in itens_ped:
            if ip.ncm:
                ncms.add(ip.ncm)
            if ip.produto_id and ip.produto and ip.produto.familia_id:
                familias_ids.add(ip.produto.familia_id)
        if itens_ped:
            desconto_pct = max((ip.desconto_percentual or ZERO) for ip in itens_ped)

    for it_doc in documento.itens.all():
        if it_doc.ncm:
            ncms.add(it_doc.ncm)

    faixas = list(versao.faixas_comissao.filter(ativo=True).order_by('prioridade', 'id'))
    for fx in faixas:
        if _faixa_casa(
            fx,
            cliente_id=cliente_id,
            uf_destino=uf_destino,
            ncms=ncms,
            familias_ids=familias_ids,
            base_valor=base_valor,
            desconto_pct=desconto_pct,
        ):
            return fx.aliquota_comissao, {
                'origem': 'FAIXA_CONTRATUAL',
                'faixa_id': fx.pk,
                'faixa_prioridade': fx.prioridade,
                'faixa_descricao': fx.descricao,
                'aliquota': str(fx.aliquota_comissao),
            }

    if versao.aliquota_comissao_padrao is not None:
        return versao.aliquota_comissao_padrao, {
            'origem': 'ALIQUOTA_PADRAO_VERSAO',
            'contrato_versao_id': versao.pk,
            'aliquota': str(versao.aliquota_comissao_padrao),
        }

    raise ComissaoCalculatorError(
        f'Nenhuma alíquota de comissão aplicável encontrada na versão v{versao.versao} '
        f'do contrato {versao.contrato.numero} (sem faixa compatível e sem alíquota padrão).'
    )


def _proporcao_vinculo_no_documento(
    documento: DocumentoFiscalTerceiro,
    vinculo: VinculoFaturamentoRepresentacao,
) -> Decimal:
    denom = documento.v_nf if (documento.v_nf and documento.v_nf > ZERO) else documento.v_prod
    if not denom or denom <= ZERO:
        return Decimal('1')
    return min(Decimal('1'), max(Decimal('0'), vinculo.valor_vinculado / denom))


def _montar_memoria_comum(
    *,
    versao: ContratoRepresentacaoVersao | None,
    documento: DocumentoFiscalTerceiro | None = None,
    pedido: PedidoRepresentacao | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    mem: dict[str, Any] = {}
    if versao is not None:
        mem['contrato'] = {
            'contrato_id': versao.contrato_id,
            'contrato_numero': versao.contrato.numero,
            'versao_id': versao.pk,
            'versao': versao.versao,
            'tipo_fato_gerador': versao.tipo_fato_gerador,
            'referencia_vigencia_regra': versao.referencia_vigencia_regra,
            'regra_estorno_devolucao': versao.regra_estorno_devolucao,
            'regra_cancelamento_pos_fechamento': versao.regra_cancelamento_pos_fechamento,
        }
        mem['tomador_nfse'] = resolver_tomador_nfse_versao(versao)
    if documento is not None:
        mem['documento'] = {
            'documento_id': documento.pk,
            'numero': documento.numero,
            'serie': documento.serie,
            'chave_acesso': documento.chave_acesso,
            'cliente_comprador_id': documento.cliente_id,
            'cliente_comprador_nome': documento.cliente.razao_social if documento.cliente_id else '',
        }
    if pedido is not None:
        mem['pedido'] = {
            'pedido_id': pedido.pk,
            'numero': pedido.numero,
        }
    if extra:
        mem.update(extra)
    return mem


def _persistir_ou_simular_lancamento(
    *,
    payload: dict[str, Any],
    dry_run: bool,
    usuario=None,
) -> tuple[LancamentoComissao | dict[str, Any], bool]:
    chave = payload['chave_idempotencia']
    existente = LancamentoComissao.objects.filter(chave_idempotencia=chave).first()
    if existente is not None:
        return existente, False

    if dry_run:
        return payload, True

    lanc = LancamentoComissao.objects.create(**payload)
    auditar_lancamento_comissao(
        usuario=usuario,
        lancamento=lanc,
        operacao='create',
        estado_anterior={},
        acao='apurar_lancamento_comissao',
    )
    return lanc, True


def apurar_comissoes_periodo(
    *,
    empresa,
    representada: EmpresaRepresentada,
    competencia_inicio: date,
    competencia_fim: date,
    usuario=None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """
    Executa a apuração idempotente de comissões para `(empresa, representada)` no período.

    Processa separadamente:
    1) Créditos por faturamento (NF-e vinculada, quando fato gerador = FATURAMENTO ou MISTO).
    2) Créditos por liquidação financeira (Domínio 3, quando fato gerador = LIQUIDACAO_CLIENTE ou MISTO)
       e respectivos estornos financeiros.
    3) Estornos fiscais oficiais (Domínio 1: Cancelamento 110111 e Devolução finNFe=4).
    4) Eventos comerciais aprovados (Domínio 2: Glosa comercial e Ajustes de crédito/débito).
    """
    if competencia_fim < competencia_inicio:
        raise ComissaoCalculatorError('A competência final não pode ser anterior à inicial.')

    ator = usuario if getattr(usuario, 'is_authenticated', False) else None
    criados: list[Any] = []
    existentes: list[LancamentoComissao] = []
    alertas: list[dict[str, Any]] = []

    def _executar():
        # ------------------------------------------------------------------
        # 1) CRÉDITOS POR FATURAMENTO (Vínculos ativos de NF-e aptas)
        # ------------------------------------------------------------------
        vinculos_qs = (
            VinculoFaturamentoRepresentacao.objects.filter(
                ativo=True,
                documento__empresa=empresa,
                documento__representada=representada,
                documento__status_validacao_operacional__in=(
                    DocumentoFiscalTerceiro.StatusValidacaoOperacional.VALIDO,
                    DocumentoFiscalTerceiro.StatusValidacaoOperacional.EXCECAO_AUTORIZADA,
                ),
                documento__tipo_documento__in=(
                    DocumentoFiscalTerceiro.TipoDocumento.NFE_FATURAMENTO,
                    DocumentoFiscalTerceiro.TipoDocumento.NFE_COMPLEMENTAR,
                ),
                documento__data_emissao__date__gte=competencia_inicio,
                documento__data_emissao__date__lte=competencia_fim,
            )
            .select_related(
                'documento',
                'documento__cliente',
                'pedido',
                'pedido__cliente',
                'pedido__contrato_versao',
                'pedido__contrato_versao__contrato',
                'pedido__contrato_versao__contrato__representada',
                'item_pedido',
                'item_pedido__produto',
            )
            .prefetch_related('documento__itens', 'pedido__itens__produto')
            .order_by('documento__data_emissao', 'id')
        )

        for vinc in vinculos_qs:
            doc = vinc.documento
            ped = vinc.pedido
            versao = _resolver_versao_para_operacao(
                empresa_id=empresa.pk,
                representada_id=representada.pk,
                documento=doc,
                pedido=ped,
                data_fallback=competencia_fim,
            )
            if versao is None:
                alertas.append(
                    {
                        'codigo': 'SEM_CONTRATO_VIGENTE',
                        'documento_id': doc.pk,
                        'documento_numero': doc.numero,
                        'mensagem': f'NF-e {doc.numero} sem versão contratual vigente na data de referência.',
                    }
                )
                continue

            if versao.tipo_fato_gerador not in (
                ContratoRepresentacaoVersao.TipoFatoGerador.FATURAMENTO,
                ContratoRepresentacaoVersao.TipoFatoGerador.MISTO,
            ):
                continue

            proporcao = _proporcao_vinculo_no_documento(doc, vinc)
            base_val, detalhe_base = calcular_base_comissao_documento(
                doc, versao, proporcao=proporcao
            )
            try:
                aliquota, detalhe_aliq = resolver_aliquota_comissao(
                    versao=versao,
                    documento=doc,
                    pedido=ped,
                    item_pedido=vinc.item_pedido,
                    base_valor=base_val,
                )
            except ComissaoCalculatorError as exc:
                alertas.append(
                    {
                        'codigo': 'SEM_ALIQUOTA_APLICAVEL',
                        'documento_id': doc.pk,
                        'mensagem': str(exc),
                    }
                )
                continue

            valor_com = _q2(base_val * (aliquota / CEM))
            data_comp = doc.data_emissao.date() if doc.data_emissao else competencia_fim
            memoria = _montar_memoria_comum(
                versao=versao,
                documento=doc,
                pedido=ped,
                extra={
                    'dominio_origem': 'FATURAMENTO',
                    'vinculo_faturamento_id': vinc.pk,
                    'calculo_base': detalhe_base,
                    'resolucao_aliquota': detalhe_aliq,
                    'formula': f'{base_val} * {aliquota}% = {valor_com}',
                },
            )
            item, eh_novo = _persistir_ou_simular_lancamento(
                payload={
                    'empresa': empresa,
                    'representada': representada,
                    'contrato_versao': versao,
                    'pedido': ped,
                    'documento': doc,
                    'vinculo_faturamento': vinc,
                    'tipo_lancamento': LancamentoComissao.TipoLancamento.CREDITO_FATURAMENTO,
                    'competencia_referencia': data_comp,
                    'valor_base_calculo': base_val,
                    'aliquota_aplicada': aliquota,
                    'valor_comissao': valor_com,
                    'sinal': 1,
                    'chave_idempotencia': f'FAT:vinc:{vinc.pk}',
                    'memoria_calculo_json': memoria,
                    'status': LancamentoComissao.Status.APURADO,
                    'gerado_por': ator,
                },
                dry_run=dry_run,
                usuario=usuario,
            )
            (criados if eh_novo else existentes).append(item)

        # ------------------------------------------------------------------
        # 2) DOMÍNIO 3 — EVENTOS FINANCEIROS (Liquidação de parcelas + Estorno)
        # ------------------------------------------------------------------
        ev_fin_qs = (
            EventoFinanceiroOperacaoRepresentacao.objects.filter(
                empresa=empresa,
                representada=representada,
                data_evento_financeiro__gte=competencia_inicio,
                data_evento_financeiro__lte=competencia_fim,
                tipo_evento_financeiro__in=(
                    EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_PARCIAL,
                    EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.LIQUIDACAO_PARCELA_TOTAL,
                    EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.ESTORNO_LIQUIDACAO,
                ),
            )
            .select_related('documento', 'documento__cliente', 'evento_origem')
            .prefetch_related('documento__itens', 'documento__vinculos_faturamento__pedido')
            .order_by('data_evento_financeiro', 'id')
        )

        for ev_fin in ev_fin_qs:
            doc = ev_fin.documento
            if not doc.apto_para_vinculacao:
                continue

            vinc_principal = (
                doc.vinculos_faturamento.filter(ativo=True)
                .select_related(
                    'pedido',
                    'pedido__cliente',
                    'pedido__contrato_versao',
                    'pedido__contrato_versao__contrato',
                    'pedido__contrato_versao__contrato__representada',
                    'item_pedido',
                    'item_pedido__produto',
                )
                .first()
            )
            ped = vinc_principal.pedido if vinc_principal else None
            versao = _resolver_versao_para_operacao(
                empresa_id=empresa.pk,
                representada_id=representada.pk,
                documento=doc,
                pedido=ped,
                data_fallback=ev_fin.data_evento_financeiro,
            )
            if versao is None:
                continue

            if versao.tipo_fato_gerador not in (
                ContratoRepresentacaoVersao.TipoFatoGerador.LIQUIDACAO_CLIENTE,
                ContratoRepresentacaoVersao.TipoFatoGerador.MISTO,
            ):
                continue

            if (
                ev_fin.tipo_evento_financeiro
                == EventoFinanceiroOperacaoRepresentacao.TipoEventoFinanceiro.ESTORNO_LIQUIDACAO
            ):
                lanc_orig = (
                    LancamentoComissao.objects.filter(evento_financeiro=ev_fin.evento_origem).first()
                    if ev_fin.evento_origem_id
                    else None
                )
                if lanc_orig is None:
                    continue
                val_est = -abs(lanc_orig.valor_comissao)
                memoria = _montar_memoria_comum(
                    versao=versao,
                    documento=doc,
                    pedido=ped,
                    extra={
                        'dominio_origem': 'EVENTO_FINANCEIRO',
                        'evento_financeiro_id': ev_fin.pk,
                        'evento_financeiro_origem_id': ev_fin.evento_origem_id,
                        'lancamento_estornado_id': lanc_orig.pk,
                        'motivo': ev_fin.observacoes,
                    },
                )
                item, eh_novo = _persistir_ou_simular_lancamento(
                    payload={
                        'empresa': empresa,
                        'representada': representada,
                        'contrato_versao': versao,
                        'pedido': ped,
                        'documento': doc,
                        'vinculo_faturamento': vinc_principal,
                        'evento_financeiro': ev_fin,
                        'tipo_lancamento': LancamentoComissao.TipoLancamento.ESTORNO_LIQUIDACAO,
                        'competencia_referencia': ev_fin.data_evento_financeiro,
                        'valor_base_calculo': -abs(lanc_orig.valor_base_calculo),
                        'aliquota_aplicada': lanc_orig.aliquota_aplicada,
                        'valor_comissao': val_est,
                        'sinal': -1,
                        'chave_idempotencia': f'FIN_EST:ev:{ev_fin.pk}',
                        'memoria_calculo_json': memoria,
                        'status': LancamentoComissao.Status.APURADO,
                        'gerado_por': ator,
                    },
                    dry_run=dry_run,
                    usuario=usuario,
                )
                (criados if eh_novo else existentes).append(item)
                if eh_novo and not dry_run and not ev_fin.processado_comissao:
                    ev_fin.processado_comissao = True
                    ev_fin.save(update_fields=['processado_comissao'])
                continue

            # Liquidação parcial ou total não estornada
            if ev_fin.estornado:
                continue

            denom = doc.v_nf if (doc.v_nf and doc.v_nf > ZERO) else doc.v_prod
            proporcao_liq = (
                min(Decimal('1'), max(Decimal('0'), ev_fin.valor_liquidado / denom))
                if (denom and denom > ZERO)
                else Decimal('1')
            )
            base_val, detalhe_base = calcular_base_comissao_documento(
                doc, versao, proporcao=proporcao_liq
            )
            try:
                aliquota, detalhe_aliq = resolver_aliquota_comissao(
                    versao=versao,
                    documento=doc,
                    pedido=ped,
                    item_pedido=vinc_principal.item_pedido if vinc_principal else None,
                    base_valor=base_val,
                )
            except ComissaoCalculatorError as exc:
                alertas.append(
                    {
                        'codigo': 'SEM_ALIQUOTA_APLICAVEL',
                        'documento_id': doc.pk,
                        'evento_financeiro_id': ev_fin.pk,
                        'mensagem': str(exc),
                    }
                )
                continue

            valor_com = _q2(base_val * (aliquota / CEM))
            memoria = _montar_memoria_comum(
                versao=versao,
                documento=doc,
                pedido=ped,
                extra={
                    'dominio_origem': 'EVENTO_FINANCEIRO',
                    'evento_financeiro_id': ev_fin.pk,
                    'numero_parcela_duplicata': ev_fin.numero_parcela_duplicata,
                    'valor_liquidado': str(ev_fin.valor_liquidado),
                    'calculo_base': detalhe_base,
                    'resolucao_aliquota': detalhe_aliq,
                    'formula': f'{base_val} * {aliquota}% = {valor_com}',
                },
            )
            item, eh_novo = _persistir_ou_simular_lancamento(
                payload={
                    'empresa': empresa,
                    'representada': representada,
                    'contrato_versao': versao,
                    'pedido': ped,
                    'documento': doc,
                    'vinculo_faturamento': vinc_principal,
                    'evento_financeiro': ev_fin,
                    'tipo_lancamento': LancamentoComissao.TipoLancamento.CREDITO_LIQUIDACAO,
                    'competencia_referencia': ev_fin.data_evento_financeiro,
                    'valor_base_calculo': base_val,
                    'aliquota_aplicada': aliquota,
                    'valor_comissao': valor_com,
                    'sinal': 1,
                    'chave_idempotencia': f'FIN:ev:{ev_fin.pk}',
                    'memoria_calculo_json': memoria,
                    'status': LancamentoComissao.Status.APURADO,
                    'gerado_por': ator,
                },
                dry_run=dry_run,
                usuario=usuario,
            )
            (criados if eh_novo else existentes).append(item)
            if eh_novo and not dry_run and not ev_fin.processado_comissao:
                ev_fin.processado_comissao = True
                ev_fin.save(update_fields=['processado_comissao'])

        # ------------------------------------------------------------------
        # 3) DOMÍNIO 1 — ESTORNOS FISCAIS (Cancelamento 110111 / Devolução finNFe=4)
        # ------------------------------------------------------------------
        ev_fisc_qs = (
            EventoFiscalDocumentoTerceiro.objects.filter(
                documento__empresa=empresa,
                documento__representada=representada,
                tipo_evento_fiscal__in=(
                    EventoFiscalDocumentoTerceiro.TipoEventoFiscal.CANCELAMENTO_SEFAZ_110111,
                    EventoFiscalDocumentoTerceiro.TipoEventoFiscal.NFE_DEVOLUCAO_VINCULADA,
                ),
            )
            .select_related('documento', 'documento__cliente', 'documento_correlato')
            .order_by('data_evento', 'id')
        )

        for ev_fisc in ev_fisc_qs:
            data_ev = (
                ev_fisc.data_evento.date()
                if ev_fisc.data_evento is not None
                else ev_fisc.criado_em.date()
            )
            if data_ev < competencia_inicio or data_ev > competencia_fim:
                continue

            doc = ev_fisc.documento
            # Considera créditos já persistidos (ou simulados nesta execução em dry_run)
            creditos_db = list(
                LancamentoComissao.objects.filter(
                    documento=doc,
                    sinal=1,
                    status__in=(
                        LancamentoComissao.Status.APURADO,
                        LancamentoComissao.Status.EM_FECHAMENTO,
                        LancamentoComissao.Status.FECHADO,
                    ),
                ).select_related('contrato_versao', 'pedido')
            )
            total_creditado = sum((c.valor_comissao for c in creditos_db), ZERO)
            total_base_creditada = sum((c.valor_base_calculo for c in creditos_db), ZERO)
            versao_ref = creditos_db[0].contrato_versao if creditos_db else None
            pedido_ref = creditos_db[0].pedido if creditos_db else None
            aliquota_ref = creditos_db[0].aliquota_aplicada if creditos_db else ZERO

            if dry_run and total_creditado <= ZERO:
                # Em dry_run, somar créditos simulados do mesmo documento
                for c_sim in criados:
                    if isinstance(c_sim, dict) and c_sim.get('documento') == doc and c_sim.get('sinal') == 1:
                        total_creditado += c_sim['valor_comissao']
                        total_base_creditada += c_sim['valor_base_calculo']
                        versao_ref = versao_ref or c_sim.get('contrato_versao')
                        pedido_ref = pedido_ref or c_sim.get('pedido')
                        aliquota_ref = c_sim.get('aliquota_aplicada', aliquota_ref)

            if total_creditado <= ZERO:
                continue

            if versao_ref is None:
                versao_ref = _resolver_versao_para_operacao(
                    empresa_id=empresa.pk,
                    representada_id=representada.pk,
                    documento=doc,
                    pedido=pedido_ref,
                    data_fallback=data_ev,
                )

            if (
                ev_fisc.tipo_evento_fiscal
                == EventoFiscalDocumentoTerceiro.TipoEventoFiscal.CANCELAMENTO_SEFAZ_110111
            ):
                tipo_lanc = LancamentoComissao.TipoLancamento.ESTORNO_CANCELAMENTO
                chave_id = f'FISC_CANC:ev:{ev_fisc.pk}'
                valor_estorno = -_q2(total_creditado)
                base_estorno = -_q2(total_base_creditada)
                status_estorno = LancamentoComissao.Status.APURADO
                regra_aplicada = (
                    versao_ref.regra_cancelamento_pos_fechamento
                    if versao_ref is not None
                    else ''
                )
                if (
                    regra_aplicada
                    == ContratoRepresentacaoVersao.RegraCancelamentoPosFechamento.MANUAL
                ):
                    status_estorno = LancamentoComissao.Status.AGUARDANDO_REVISAO
                proporcao_est = Decimal('1')
            else:
                tipo_lanc = LancamentoComissao.TipoLancamento.ESTORNO_DEVOLUCAO
                chave_id = f'FISC_DEV:ev:{ev_fisc.pk}'
                regra_aplicada = (
                    versao_ref.regra_estorno_devolucao if versao_ref is not None else ''
                )
                denom = doc.v_nf if (doc.v_nf and doc.v_nf > ZERO) else doc.v_prod
                if regra_aplicada == ContratoRepresentacaoVersao.RegraEstornoDevolucao.INTEGRAL:
                    proporcao_est = Decimal('1')
                elif denom and denom > ZERO:
                    proporcao_est = min(
                        Decimal('1'),
                        max(Decimal('0'), (ev_fisc.valor_impacto_fiscal or ZERO) / denom),
                    )
                else:
                    proporcao_est = Decimal('1')

                valor_estorno = -_q2(total_creditado * proporcao_est)
                base_estorno = -_q2(total_base_creditada * proporcao_est)
                status_estorno = (
                    LancamentoComissao.Status.AGUARDANDO_REVISAO
                    if regra_aplicada
                    == ContratoRepresentacaoVersao.RegraEstornoDevolucao.MANUAL_REVISAO
                    else LancamentoComissao.Status.APURADO
                )

            memoria = _montar_memoria_comum(
                versao=versao_ref,
                documento=doc,
                pedido=pedido_ref,
                extra={
                    'dominio_origem': 'EVENTO_FISCAL',
                    'evento_fiscal_id': ev_fisc.pk,
                    'tipo_evento_fiscal': ev_fisc.tipo_evento_fiscal,
                    'protocolo_evento': ev_fisc.protocolo_evento,
                    'regra_contratual_aplicada': regra_aplicada or 'PROPORCIONAL',
                    'total_comissao_creditada_documento': str(_q2(total_creditado)),
                    'valor_impacto_fiscal': str(ev_fisc.valor_impacto_fiscal),
                    'proporcao_estorno': str(
                        proporcao_est.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)
                    ),
                    'valor_estorno': str(valor_estorno),
                },
            )
            item, eh_novo = _persistir_ou_simular_lancamento(
                payload={
                    'empresa': empresa,
                    'representada': representada,
                    'contrato_versao': versao_ref,
                    'pedido': pedido_ref,
                    'documento': doc,
                    'evento_fiscal': ev_fisc,
                    'tipo_lancamento': tipo_lanc,
                    'competencia_referencia': data_ev,
                    'valor_base_calculo': base_estorno,
                    'aliquota_aplicada': aliquota_ref,
                    'valor_comissao': valor_estorno,
                    'sinal': -1,
                    'chave_idempotencia': chave_id,
                    'memoria_calculo_json': memoria,
                    'status': status_estorno,
                    'gerado_por': ator,
                },
                dry_run=dry_run,
                usuario=usuario,
            )
            (criados if eh_novo else existentes).append(item)
            if eh_novo and not dry_run and not ev_fisc.processado_comissao:
                ev_fisc.processado_comissao = True
                ev_fisc.save(update_fields=['processado_comissao'])

        # ------------------------------------------------------------------
        # 4) DOMÍNIO 2 — EVENTOS COMERCIAIS APROVADOS (Glosas / Ajustes)
        # ------------------------------------------------------------------
        ev_com_qs = (
            EventoComercialRepresentacao.objects.filter(
                empresa=empresa,
                representada=representada,
                status=EventoComercialRepresentacao.Status.APROVADO,
                tipo_evento_comercial__in=(
                    EventoComercialRepresentacao.TipoEventoComercial.GLOSA_COMERCIAL,
                    EventoComercialRepresentacao.TipoEventoComercial.AJUSTE_COMISSAO_CREDITO,
                    EventoComercialRepresentacao.TipoEventoComercial.AJUSTE_COMISSAO_DEBITO,
                ),
            )
            .exclude(valor_comissao_impacto=ZERO)
            .select_related('documento', 'pedido', 'pedido__contrato_versao')
            .order_by('criado_em', 'id')
        )

        for ev_com in ev_com_qs:
            data_com = (
                ev_com.aprovado_em.date()
                if ev_com.aprovado_em is not None
                else ev_com.criado_em.date()
            )
            data_doc_com = (
                ev_com.documento.data_emissao.date()
                if (ev_com.documento_id and ev_com.documento.data_emissao is not None)
                else None
            )
            no_periodo_aprov = competencia_inicio <= data_com <= competencia_fim
            no_periodo_doc = (
                data_doc_com is not None and competencia_inicio <= data_doc_com <= competencia_fim
            )
            if not (no_periodo_aprov or no_periodo_doc):
                continue
            competencia_com = data_com if no_periodo_aprov else data_doc_com

            if (
                ev_com.tipo_evento_comercial
                == EventoComercialRepresentacao.TipoEventoComercial.AJUSTE_COMISSAO_CREDITO
            ):
                tipo_lanc = LancamentoComissao.TipoLancamento.AJUSTE_COMERCIAL_CREDITO
                sinal = 1
                valor_com = abs(_q2(ev_com.valor_comissao_impacto))
            elif (
                ev_com.tipo_evento_comercial
                == EventoComercialRepresentacao.TipoEventoComercial.GLOSA_COMERCIAL
            ):
                tipo_lanc = LancamentoComissao.TipoLancamento.GLOSA_COMERCIAL
                sinal = -1
                valor_com = -abs(_q2(ev_com.valor_comissao_impacto))
            else:
                tipo_lanc = LancamentoComissao.TipoLancamento.AJUSTE_COMERCIAL_DEBITO
                sinal = -1
                valor_com = -abs(_q2(ev_com.valor_comissao_impacto))

            versao_ref = _resolver_versao_para_operacao(
                empresa_id=empresa.pk,
                representada_id=representada.pk,
                documento=ev_com.documento,
                pedido=ev_com.pedido,
                data_fallback=data_com,
            )
            memoria = _montar_memoria_comum(
                versao=versao_ref,
                documento=ev_com.documento,
                pedido=ev_com.pedido,
                extra={
                    'dominio_origem': 'EVENTO_COMERCIAL',
                    'evento_comercial_id': ev_com.pk,
                    'tipo_evento_comercial': ev_com.tipo_evento_comercial,
                    'categoria_motivo': ev_com.categoria_motivo,
                    'justificativa': ev_com.justificativa,
                    'valor_base_impacto': str(ev_com.valor_base_impacto),
                    'valor_comissao_impacto': str(valor_com),
                },
            )
            item, eh_novo = _persistir_ou_simular_lancamento(
                payload={
                    'empresa': empresa,
                    'representada': representada,
                    'contrato_versao': versao_ref,
                    'pedido': ev_com.pedido,
                    'documento': ev_com.documento,
                    'evento_comercial': ev_com,
                    'tipo_lancamento': tipo_lanc,
                    'competencia_referencia': competencia_com,
                    'valor_base_calculo': _q2(ev_com.valor_base_impacto) * Decimal(sinal),
                    'aliquota_aplicada': ZERO,
                    'valor_comissao': valor_com,
                    'sinal': sinal,
                    'chave_idempotencia': f'COM:ev:{ev_com.pk}',
                    'memoria_calculo_json': memoria,
                    'status': LancamentoComissao.Status.APURADO,
                    'observacoes': ev_com.justificativa,
                    'gerado_por': ator,
                },
                dry_run=dry_run,
                usuario=usuario,
            )
            (criados if eh_novo else existentes).append(item)

    if dry_run:
        _executar()
    else:
        with transaction.atomic():
            _executar()

    return {
        'dry_run': dry_run,
        'criados': criados,
        'existentes': existentes,
        'alertas': alertas,
    }


def aprovar_lancamento_revisao(
    *,
    lancamento: LancamentoComissao,
    usuario,
    observacao: str = '',
) -> LancamentoComissao:
    """Libera um lançamento em `AGUARDANDO_REVISAO` para `APURADO` após conferência manual."""
    with transaction.atomic():
        lanc = LancamentoComissao.objects.select_for_update().get(pk=lancamento.pk)
        if lanc.status != LancamentoComissao.Status.AGUARDANDO_REVISAO:
            raise ComissaoCalculatorError(
                'Somente lançamentos aguardando revisão manual podem ser liberados.'
            )
        antes = {'status': lanc.status, 'observacoes': lanc.observacoes}
        lanc.status = LancamentoComissao.Status.APURADO
        if observacao:
            lanc.observacoes = f'{lanc.observacoes}\n[Revisão] {observacao.strip()}'.strip()
        lanc.save(update_fields=['status', 'observacoes', 'atualizado_em'])
        auditar_lancamento_comissao(
            usuario=usuario,
            lancamento=lanc,
            operacao='update',
            estado_anterior=antes,
            acao='aprovar_revisao_lancamento',
        )
        return lanc
