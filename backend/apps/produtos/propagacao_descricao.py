"""SPEC H (H2) — Prévia e propagação explícita de descrições da Família para seus SKUs.

Regras:
- Nunca é disparada automaticamente no save da família.
- Nunca altera ``codigo_completo`` nem snapshots históricos de NF-e já emitida.
- Nunca trunca silenciosamente: se alguma descrição sugerida divergente exceder
  120 caracteres (limite fiscal de ``<xProd>``), bloqueia a aplicação inteira.
"""

from __future__ import annotations

import logging
from typing import Any

from django.db import transaction

from apps.auditoria.servico import registrar_produto, snapshot_produto
from apps.produtos.codigo_produto import (
    LIMITE_COMPLEMENTO_INF_AD_PROD,
    LIMITE_DESCRICAO_XPROD,
    DescricaoExcedeLimiteXProdError,
    analisar_limite_descricao_xprod,
    montar_complemento_descricao_sugerido,
    montar_descricao_sugerida,
    montar_dimensoes_efetivas_produto,
    polegadas_efetivas_produto,
)
from apps.produtos.models import FamiliaProduto, Produto

logger = logging.getLogger(__name__)


def _dimensoes_produto_para_molde(produto: Produto) -> dict[str, Any]:
    return montar_dimensoes_efetivas_produto(
        dimensoes_json=produto.dimensoes_json,
        dim_espessura_mm=produto.dim_espessura_mm,
        dim_largura_mm=produto.dim_largura_mm,
        dim_comprimento_mm=produto.dim_comprimento_mm,
        dim_altura_mm=produto.dim_altura_mm,
        dim_furo_mm=produto.dim_furo_mm,
        dim_aba_mm=produto.dim_aba_mm,
        dim_aba_polegada_ref=produto.dim_aba_polegada_ref,
        dim_espessura_polegada_ref=produto.dim_espessura_polegada_ref,
        dimensao_codigo=produto.dimensao_codigo,
        dimensao_descricao=produto.dimensao_descricao,
        escala=produto.escala,
        unidade_escala=produto.unidade_escala,
        fluido=produto.fluido,
        colunas_manometro_mandam=True,
    )


def _queryset_skus_familia(familia: FamiliaProduto):
    return (
        Produto.objects.select_related(
            'familia',
            'familia__material_base_ref',
            'rosca_conexao',
            'schedule_ref',
            'schedule_secundario_ref',
            'polegada_principal_ref',
            'polegada_secundaria_ref',
            'dim_aba_polegada_ref',
            'dim_espessura_polegada_ref',
        )
        .filter(familia_id=familia.pk)
        .exclude(modo_codigo=Produto.ModoCodigo.MANUAL)
        .order_by('codigo_completo', 'id')
    )


def calcular_previa_propagacao_familia(familia: FamiliaProduto) -> dict[str, Any]:
    """Calcula prévia de propagação sem gravar nada no banco."""
    # Recarrega material_base_ref se necessário para evitar query repetida ou cache desatualizado.
    familia_ref = (
        FamiliaProduto.objects.select_related('material_base_ref').filter(pk=familia.pk).first()
        or familia
    )
    itens: list[dict[str, Any]] = []
    for produto in _queryset_skus_familia(familia_ref):
        pp_eff, ps_eff = polegadas_efetivas_produto(
            familia_ref,
            polegada_principal=produto.polegada_principal_ref,
            polegada_secundaria=produto.polegada_secundaria_ref,
            dim_aba_polegada=produto.dim_aba_polegada_ref,
            dim_espessura_polegada=produto.dim_espessura_polegada_ref,
        )
        dim_molde = _dimensoes_produto_para_molde(produto)
        sugerida = montar_descricao_sugerida(
            familia_ref,
            rosca=produto.rosca_conexao,
            schedule=produto.schedule_ref,
            schedule_secundario=produto.schedule_secundario_ref,
            polegada_principal=pp_eff,
            polegada_secundaria=ps_eff,
            od_mm=produto.od_mm,
            espessura_mm=produto.espessura_mm,
            comprimento_mm=produto.comprimento_mm,
            diametro_interno_mm=produto.diametro_interno_mm,
            diametro_mostrador_mm=produto.diametro_mostrador_mm,
            dimensoes=dim_molde,
            validar_limite_xprod=False,
        )
        atual = (produto.descricao or '').strip()
        sugerida_limpa = (sugerida or '').strip()
        diverge_descricao = atual != sugerida_limpa
        analise = analisar_limite_descricao_xprod(sugerida)
        comp_sug = (
            montar_complemento_descricao_sugerido(
                familia_ref,
                schedule=produto.schedule_ref,
                schedule_secundario=produto.schedule_secundario_ref,
                dimensoes=dim_molde,
            )
            or ''
        )[:LIMITE_COMPLEMENTO_INF_AD_PROD].strip()
        comp_atual_salvo = (produto.complemento_descricao or '').strip()
        diverge_complemento = bool(comp_sug) and comp_atual_salvo != comp_sug
        diverge = diverge_descricao or diverge_complemento
        itens.append(
            {
                'produto_id': produto.pk,
                'sku': produto.codigo_completo,
                'descricao_atual': produto.descricao,
                'descricao_sugerida': sugerida,
                'complemento_atual': comp_atual_salvo,
                'complemento_sugerido': comp_sug,
                'diverge_descricao': diverge_descricao,
                'diverge_complemento': diverge_complemento,
                'diverge': diverge,
                'tamanho': analise['tamanho'],
                'limite': analise['limite'],
                'contagem': analise['contagem'],
                'status_xprod': analise['nivel'],
                'excede_limite_xprod': analise['excede_limite'],
                'alerta_xprod': analise['mensagem'],
            },
        )

    divergentes = [item for item in itens if item['diverge']]
    bloqueados = [item for item in divergentes if item['excede_limite_xprod']]
    return {
        'familia_id': familia_ref.pk,
        'codigo_figura': familia_ref.codigo_figura,
        'descricao_base': familia_ref.descricao_base,
        'molde_base_resolvido': familia_ref.montar_descricao_molde_base(),
        'confirmado': False,
        'aplicado': False,
        'total_skus': len(itens),
        'total_divergentes': len(divergentes),
        'total_bloqueados_120': len(bloqueados),
        'atualizados': 0,
        'itens': itens,
        'divergentes': divergentes,
    }


@transaction.atomic
def aplicar_propagacao_familia(
    familia: FamiliaProduto,
    *,
    usuario=None,
) -> dict[str, Any]:
    """Atualiza ``Produto.descricao`` e ``Produto.complemento_descricao`` dos SKUs divergentes (nunca altera ``codigo_completo``)."""
    previa = calcular_previa_propagacao_familia(familia)
    divergentes = previa['divergentes']
    bloqueados = [item for item in divergentes if item['excede_limite_xprod']]
    if bloqueados:
        primeiro = bloqueados[0]
        skus = ', '.join(item['sku'] or str(item['produto_id']) for item in bloqueados[:5])
        exc = DescricaoExcedeLimiteXProdError(primeiro['descricao_sugerida'], limite=LIMITE_DESCRICAO_XPROD)
        exc.mensagem = (
            f'Propagação bloqueada: {len(bloqueados)} SKU(s) excedem {LIMITE_DESCRICAO_XPROD} chars '
            f'do <xProd> ({skus}); reduza atributos ou use infAdProd.'
        )
        exc.args = (exc.mensagem,)
        raise exc

    if not divergentes:
        return {
            **previa,
            'confirmado': True,
            'aplicado': True,
            'atualizados': 0,
        }

    ids = [item['produto_id'] for item in divergentes]
    produtos_by_id = {
        p.pk: p
        for p in Produto.objects.select_for_update().filter(pk__in=ids)
    }

    atualizados = 0
    for item in divergentes:
        produto = produtos_by_id.get(item['produto_id'])
        if produto is None:
            continue
        update_kwargs: dict[str, Any] = {}
        nova_desc = item['descricao_sugerida']
        if (produto.descricao or '').strip() != (nova_desc or '').strip():
            update_kwargs['descricao'] = nova_desc
        novo_comp = (item.get('complemento_sugerido') or '')[:LIMITE_COMPLEMENTO_INF_AD_PROD].strip()
        if novo_comp and (produto.complemento_descricao or '').strip() != novo_comp:
            update_kwargs['complemento_descricao'] = novo_comp
        if not update_kwargs:
            continue
        antes = snapshot_produto(produto)
        # UPDATE direto somente em `descricao` / `complemento_descricao` garante que
        # `codigo_completo` nunca é recalculado.
        Produto.objects.filter(pk=produto.pk).update(**update_kwargs)
        for campo, valor in update_kwargs.items():
            setattr(produto, campo, valor)
        registrar_produto(
            usuario=usuario,
            produto=produto,
            operacao='UPDATE',
            estado_anterior=antes,
            estado_posterior=snapshot_produto(produto),
        )
        atualizados += 1

    usuario_label = (
        getattr(usuario, 'username', None)
        or getattr(usuario, 'email', None)
        or (str(usuario) if usuario else 'sistema')
    )
    logger.info(
        'propagacao_descricoes_familia familia_id=%s codigo_figura=%s usuario=%s atualizados=%s total_skus=%s',
        familia.pk,
        familia.codigo_figura,
        usuario_label,
        atualizados,
        previa['total_skus'],
    )

    return {
        **previa,
        'confirmado': True,
        'aplicado': True,
        'atualizados': atualizados,
        'usuario': usuario_label,
    }
