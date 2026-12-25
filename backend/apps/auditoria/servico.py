"""Serviço explícito de auditoria — chamado pelos fluxos de escrita cobertos."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from django.contrib.auth.models import AbstractBaseUser

from apps.auditoria.models import RegistroAuditoria
from apps.auditoria.politicas import (
    CAMPOS_BLOQUEADOS_SEMPRE,
    CLIENTE_ALLOWLIST,
    CLIENTE_CAMPOS_MASCARADOS,
    COTACAO_ALLOWLIST,
    COTACAO_CAMPOS_MASCARADOS,
    EXPEDICAO_ALLOWLIST,
    EXPEDICAO_CAMPOS_MASCARADOS,
    FAMILIA_ALLOWLIST,
    FAMILIA_CAMPOS_MASCARADOS,
    FORNECEDOR_ALLOWLIST,
    FORNECEDOR_CAMPOS_MASCARADOS,
    NFE_ENTRADA_ALLOWLIST,
    NFE_ENTRADA_CAMPOS_MASCARADOS,
    NFE_SAIDA_ALLOWLIST,
    NFE_SAIDA_CAMPOS_MASCARADOS,
    PEDIDO_COMPRA_ALLOWLIST,
    PEDIDO_COMPRA_CAMPOS_MASCARADOS,
    PEDIDO_VENDA_ALLOWLIST,
    PEDIDO_VENDA_CAMPOS_MASCARADOS,
    PRODUTO_ALLOWLIST,
    PRODUTO_CAMPOS_MASCARADOS,
    PROPOSTA_ALLOWLIST,
    PROPOSTA_CAMPOS_MASCARADOS,
    STRING_MAX_LEN,
    TRANSPORTADORA_ALLOWLIST,
    TRANSPORTADORA_CAMPOS_MASCARADOS,
    BAIXA_FINANCEIRA_ALLOWLIST,
    BAIXA_FINANCEIRA_CAMPOS_MASCARADOS,
    CATEGORIA_FINANCEIRA_ALLOWLIST,
    CATEGORIA_FINANCEIRA_CAMPOS_MASCARADOS,
    CENTRO_CUSTO_ALLOWLIST,
    CENTRO_CUSTO_CAMPOS_MASCARADOS,
    CONCILIACAO_VINCULO_ALLOWLIST,
    CONCILIACAO_VINCULO_CAMPOS_MASCARADOS,
    CONTA_FINANCEIRA_ALLOWLIST,
    CONTA_FINANCEIRA_CAMPOS_MASCARADOS,
    CREDITO_FINANCEIRO_ALLOWLIST,
    CREDITO_FINANCEIRO_CAMPOS_MASCARADOS,
    EXTRATO_BANCARIO_ALLOWLIST,
    EXTRATO_BANCARIO_CAMPOS_MASCARADOS,
    LANCAMENTO_EXTRATO_ALLOWLIST,
    LANCAMENTO_EXTRATO_CAMPOS_MASCARADOS,
    PARCELA_FINANCEIRA_ALLOWLIST,
    PARCELA_FINANCEIRA_CAMPOS_MASCARADOS,
    RATEIO_FINANCEIRO_ALLOWLIST,
    RATEIO_FINANCEIRO_CAMPOS_MASCARADOS,
    TITULO_FINANCEIRO_ALLOWLIST,
    TITULO_FINANCEIRO_CAMPOS_MASCARADOS,
)


def _eh_bloqueado(campo: str) -> bool:
    nome = (campo or '').strip().lower()
    if nome in CAMPOS_BLOQUEADOS_SEMPRE:
        return True
    for token in CAMPOS_BLOQUEADOS_SEMPRE:
        if token in nome:
            return True
    return False


def serializar_valor_seguro(valor: Any) -> Any:
    """Serializa tipos comuns de forma previsível; limita strings."""
    if valor is None:
        return None
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, Decimal):
        return format(valor, 'f')
    if isinstance(valor, datetime):
        return valor.isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, (int, float)):
        return valor
    if isinstance(valor, (list, tuple)):
        return [serializar_valor_seguro(v) for v in valor]
    if isinstance(valor, dict):
        return {str(k): serializar_valor_seguro(v) for k, v in valor.items()}
    texto = str(valor)
    if len(texto) > STRING_MAX_LEN:
        return texto[:STRING_MAX_LEN] + '…'
    return texto


def _normalizar_comparacao(valor: Any) -> Any:
    if valor is None:
        return None
    if isinstance(valor, str) and valor.strip() == '':
        return None
    if isinstance(valor, Decimal):
        return format(valor, 'f')
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return valor
    return serializar_valor_seguro(valor)


def valores_diferentes(antes: Any, depois: Any) -> bool:
    return _normalizar_comparacao(antes) != _normalizar_comparacao(depois)


def capturar_snapshot(instance: Any, allowlist: frozenset[str]) -> dict[str, Any]:
    """Extrai somente campos da allowlist a partir do model (sem model_to_dict irrestrito)."""
    out: dict[str, Any] = {}
    for campo in allowlist:
        if campo.endswith('_id') and hasattr(instance, campo):
            out[campo] = getattr(instance, campo, None)
            continue
        if campo.endswith('_id'):
            base = campo[:-3]
            out[campo] = getattr(instance, f'{base}_id', None)
            continue
        if hasattr(instance, campo):
            out[campo] = getattr(instance, campo)
    return out


def montar_alteracoes(
    antes: dict[str, Any],
    depois: dict[str, Any],
    *,
    allowlist: frozenset[str],
    mascarados: frozenset[str],
) -> dict[str, Any]:
    alteracoes: dict[str, Any] = {}
    campos = set(allowlist) | set(antes) | set(depois)
    for campo in sorted(campos):
        if campo not in allowlist:
            continue
        if _eh_bloqueado(campo):
            a = antes.get(campo)
            d = depois.get(campo)
            if valores_diferentes(a, d):
                alteracoes[campo] = {'sensivel': True, 'alterado': True}
            continue
        a = antes.get(campo)
        d = depois.get(campo)
        if not valores_diferentes(a, d):
            continue
        if campo in mascarados:
            alteracoes[campo] = {'sensivel': True, 'alterado': True}
        else:
            alteracoes[campo] = {
                'antes': serializar_valor_seguro(a),
                'depois': serializar_valor_seguro(d),
            }
    return alteracoes


def registrar_auditoria(
    *,
    usuario: AbstractBaseUser | None,
    app_label: str,
    model_name: str,
    object_id: int,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any],
    allowlist: frozenset[str],
    mascarados: frozenset[str],
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    """
    Persiste um registro se houver diff real.

    Deve ser chamado dentro da mesma transação da alteração principal:
    falha de auditoria reverte a escrita; rollback da escrita reverte a auditoria.

    Parâmetros da Fase 1 da entrada de terceiros (retrocompatíveis — chamadores
    existentes não mudam de comportamento):

    - `acao`: nome máquina da ação de domínio gravado na coluna `acao`.
    - `anexos`: chaves reservadas (prefixo '_') mescladas ao diff já montado,
      ex.: `{'_snapshot': {...}, '_detalhes': {...}}`. O parser do histórico
      (serializers.py, EnriquecedorValores) trata qualquer valor; quem monta a
      UI precisa ignorar chaves iniciadas por '_' ao exibir diffs de campo.
    - `permitir_evento_sem_diff`: persiste mesmo com diff vazio (evento puro de
      `acao`). Sem isso o comportamento continua sendo "sem diff, sem registro".
    """
    alteracoes = montar_alteracoes(
        estado_anterior,
        estado_posterior,
        allowlist=allowlist,
        mascarados=mascarados,
    )
    if anexos:
        alteracoes.update(anexos)
    if not alteracoes and not permitir_evento_sem_diff:
        return None

    ator = usuario if usuario is not None and getattr(usuario, 'is_authenticated', False) else None
    ator_id = getattr(ator, 'pk', None) if ator is not None else None

    if empresa_id is None:
        # Infere do snapshot do objeto (empresa/empresa_emitente), se houver.
        for chave in ('empresa_id', 'empresa_emitente_id', 'empresa_destinataria_id'):
            valor = (estado_posterior or {}).get(chave) or (estado_anterior or {}).get(chave)
            if valor:
                empresa_id = int(valor)
                break
    return RegistroAuditoria.objects.create(
        empresa_id=empresa_id,
        app_label=app_label,
        model_name=model_name,
        object_id=object_id,
        operacao=operacao,
        acao=acao,
        alteracoes=alteracoes,
        ator_id=ator_id,
    )


def registrar_cliente(
    *,
    usuario: AbstractBaseUser | None,
    cliente,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = estado_posterior if estado_posterior is not None else capturar_snapshot(cliente, CLIENTE_ALLOWLIST)
    return registrar_auditoria(
        usuario=usuario,
        app_label='cadastros',
        model_name='cliente',
        object_id=cliente.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CLIENTE_ALLOWLIST,
        mascarados=CLIENTE_CAMPOS_MASCARADOS,
    )


def registrar_produto(
    *,
    usuario: AbstractBaseUser | None,
    produto,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = estado_posterior if estado_posterior is not None else capturar_snapshot(produto, PRODUTO_ALLOWLIST)
    return registrar_auditoria(
        usuario=usuario,
        app_label='produtos',
        model_name='produto',
        object_id=produto.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=PRODUTO_ALLOWLIST,
        mascarados=PRODUTO_CAMPOS_MASCARADOS,
    )


def snapshot_cliente(cliente) -> dict[str, Any]:
    return capturar_snapshot(cliente, CLIENTE_ALLOWLIST)


def snapshot_fornecedor(fornecedor) -> dict[str, Any]:
    return capturar_snapshot(fornecedor, FORNECEDOR_ALLOWLIST)


def snapshot_transportadora(transportadora) -> dict[str, Any]:
    return capturar_snapshot(transportadora, TRANSPORTADORA_ALLOWLIST)


def registrar_fornecedor(
    *,
    usuario: AbstractBaseUser | None,
    fornecedor,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(fornecedor, FORNECEDOR_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='cadastros',
        model_name='fornecedor',
        object_id=fornecedor.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=FORNECEDOR_ALLOWLIST,
        mascarados=FORNECEDOR_CAMPOS_MASCARADOS,
    )


def registrar_transportadora(
    *,
    usuario: AbstractBaseUser | None,
    transportadora,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(transportadora, TRANSPORTADORA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='cadastros',
        model_name='transportadora',
        object_id=transportadora.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=TRANSPORTADORA_ALLOWLIST,
        mascarados=TRANSPORTADORA_CAMPOS_MASCARADOS,
    )


def snapshot_produto(produto) -> dict[str, Any]:
    return capturar_snapshot(produto, PRODUTO_ALLOWLIST)


def registrar_familia(
    *,
    usuario: AbstractBaseUser | None,
    familia,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = estado_posterior if estado_posterior is not None else capturar_snapshot(familia, FAMILIA_ALLOWLIST)
    return registrar_auditoria(
        usuario=usuario,
        app_label='produtos',
        # model_name é o nome lowercase da classe (FamiliaProduto), não 'familia':
        # é a string que a consulta de histórico compara, e o frontend precisa enviar a mesma.
        model_name='familiaproduto',
        object_id=familia.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=FAMILIA_ALLOWLIST,
        mascarados=FAMILIA_CAMPOS_MASCARADOS,
    )


def snapshot_familia(familia) -> dict[str, Any]:
    return capturar_snapshot(familia, FAMILIA_ALLOWLIST)


# ---------------------------------------------------------------------------
# Documentos (Sprint 3.18). `model_name` é sempre o nome lowercase da classe, que é
# a chave cobrada por MODELOS_AUDITADOS e enviada pelo Chatter: 'cotacaofornecedor',
# 'nfesaida' — nunca 'cotacao' ou 'nfe_saida'.
# ---------------------------------------------------------------------------


def snapshot_cotacao(cotacao) -> dict[str, Any]:
    return capturar_snapshot(cotacao, COTACAO_ALLOWLIST)


def registrar_cotacao(
    *,
    usuario: AbstractBaseUser | None,
    cotacao,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = estado_posterior if estado_posterior is not None else capturar_snapshot(cotacao, COTACAO_ALLOWLIST)
    return registrar_auditoria(
        usuario=usuario,
        app_label='comercial',
        model_name='cotacaofornecedor',
        object_id=cotacao.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=COTACAO_ALLOWLIST,
        mascarados=COTACAO_CAMPOS_MASCARADOS,
    )


def snapshot_proposta(proposta) -> dict[str, Any]:
    return capturar_snapshot(proposta, PROPOSTA_ALLOWLIST)


def registrar_proposta(
    *,
    usuario: AbstractBaseUser | None,
    proposta,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = estado_posterior if estado_posterior is not None else capturar_snapshot(proposta, PROPOSTA_ALLOWLIST)
    return registrar_auditoria(
        usuario=usuario,
        app_label='comercial',
        model_name='proposta',
        object_id=proposta.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=PROPOSTA_ALLOWLIST,
        mascarados=PROPOSTA_CAMPOS_MASCARADOS,
    )


def snapshot_pedido_venda(pedido) -> dict[str, Any]:
    return capturar_snapshot(pedido, PEDIDO_VENDA_ALLOWLIST)


def registrar_pedido_venda(
    *,
    usuario: AbstractBaseUser | None,
    pedido,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(pedido, PEDIDO_VENDA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='comercial',
        model_name='pedidovenda',
        object_id=pedido.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=PEDIDO_VENDA_ALLOWLIST,
        mascarados=PEDIDO_VENDA_CAMPOS_MASCARADOS,
    )


def snapshot_pedido_compra(pedido) -> dict[str, Any]:
    return capturar_snapshot(pedido, PEDIDO_COMPRA_ALLOWLIST)


def registrar_pedido_compra(
    *,
    usuario: AbstractBaseUser | None,
    pedido,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(pedido, PEDIDO_COMPRA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='comercial',
        model_name='pedidocompra',
        object_id=pedido.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=PEDIDO_COMPRA_ALLOWLIST,
        mascarados=PEDIDO_COMPRA_CAMPOS_MASCARADOS,
    )


def snapshot_nfe_saida(nfe) -> dict[str, Any]:
    return capturar_snapshot(nfe, NFE_SAIDA_ALLOWLIST)


def registrar_nfe_saida(
    *,
    usuario: AbstractBaseUser | None,
    nfe,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(nfe, NFE_SAIDA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='fiscal',
        model_name='nfesaida',
        object_id=nfe.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=NFE_SAIDA_ALLOWLIST,
        mascarados=NFE_SAIDA_CAMPOS_MASCARADOS,
    )


def snapshot_nfe_entrada(nfe) -> dict[str, Any]:
    return capturar_snapshot(nfe, NFE_ENTRADA_ALLOWLIST)


def registrar_nfe_entrada(
    *,
    usuario: AbstractBaseUser | None,
    nfe,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(nfe, NFE_ENTRADA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='fiscal',
        model_name='nfeentrada',
        object_id=nfe.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=NFE_ENTRADA_ALLOWLIST,
        mascarados=NFE_ENTRADA_CAMPOS_MASCARADOS,
    )


def snapshot_expedicao(expedicao) -> dict[str, Any]:
    return capturar_snapshot(expedicao, EXPEDICAO_ALLOWLIST)


def registrar_expedicao(
    *,
    usuario: AbstractBaseUser | None,
    expedicao,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(expedicao, EXPEDICAO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='expedicao',
        model_name='expedicao',
        object_id=expedicao.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=EXPEDICAO_ALLOWLIST,
        mascarados=EXPEDICAO_CAMPOS_MASCARADOS,
        acao=acao,
    )


# ---------------------------------------------------------------------------
# Financeiro (Etapa 5, item 4). Mesmo padrão da expedição: snapshot antes,
# registrar depois, dentro da transação da escrita; `acao` nomeia o evento
# de domínio (baixa_registrada, titulo_cancelado, conciliacao_vinculada...).
# ---------------------------------------------------------------------------


def snapshot_conta_financeira(conta) -> dict[str, Any]:
    return capturar_snapshot(conta, CONTA_FINANCEIRA_ALLOWLIST)


def registrar_conta_financeira(
    *,
    usuario: AbstractBaseUser | None,
    conta,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(conta, CONTA_FINANCEIRA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='contafinanceira',
        object_id=conta.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CONTA_FINANCEIRA_ALLOWLIST,
        mascarados=CONTA_FINANCEIRA_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_categoria_financeira(categoria) -> dict[str, Any]:
    return capturar_snapshot(categoria, CATEGORIA_FINANCEIRA_ALLOWLIST)


def registrar_categoria_financeira(
    *,
    usuario: AbstractBaseUser | None,
    categoria,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(categoria, CATEGORIA_FINANCEIRA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='categoriafinanceira',
        object_id=categoria.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CATEGORIA_FINANCEIRA_ALLOWLIST,
        mascarados=CATEGORIA_FINANCEIRA_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_centro_custo(centro_custo) -> dict[str, Any]:
    return capturar_snapshot(centro_custo, CENTRO_CUSTO_ALLOWLIST)


def registrar_centro_custo(
    *,
    usuario: AbstractBaseUser | None,
    centro_custo,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(centro_custo, CENTRO_CUSTO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='centrocusto',
        object_id=centro_custo.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CENTRO_CUSTO_ALLOWLIST,
        mascarados=CENTRO_CUSTO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_titulo_financeiro(titulo) -> dict[str, Any]:
    return capturar_snapshot(titulo, TITULO_FINANCEIRO_ALLOWLIST)


def registrar_titulo_financeiro(
    *,
    usuario: AbstractBaseUser | None,
    titulo,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(titulo, TITULO_FINANCEIRO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='titulofinanceiro',
        object_id=titulo.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=TITULO_FINANCEIRO_ALLOWLIST,
        mascarados=TITULO_FINANCEIRO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_parcela_financeira(parcela) -> dict[str, Any]:
    return capturar_snapshot(parcela, PARCELA_FINANCEIRA_ALLOWLIST)


def registrar_parcela_financeira(
    *,
    usuario: AbstractBaseUser | None,
    parcela,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(parcela, PARCELA_FINANCEIRA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='parcelafinanceira',
        object_id=parcela.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=PARCELA_FINANCEIRA_ALLOWLIST,
        mascarados=PARCELA_FINANCEIRA_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_credito_financeiro(credito) -> dict[str, Any]:
    return capturar_snapshot(credito, CREDITO_FINANCEIRO_ALLOWLIST)


def registrar_credito_financeiro(
    *,
    usuario: AbstractBaseUser | None,
    credito,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(credito, CREDITO_FINANCEIRO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='creditofinanceiro',
        object_id=credito.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CREDITO_FINANCEIRO_ALLOWLIST,
        mascarados=CREDITO_FINANCEIRO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_baixa_financeira(baixa) -> dict[str, Any]:
    return capturar_snapshot(baixa, BAIXA_FINANCEIRA_ALLOWLIST)


def registrar_baixa_financeira(
    *,
    usuario: AbstractBaseUser | None,
    baixa,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(baixa, BAIXA_FINANCEIRA_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='baixafinanceira',
        object_id=baixa.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=BAIXA_FINANCEIRA_ALLOWLIST,
        mascarados=BAIXA_FINANCEIRA_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_rateio_financeiro(rateio) -> dict[str, Any]:
    return capturar_snapshot(rateio, RATEIO_FINANCEIRO_ALLOWLIST)


def registrar_rateio_financeiro(
    *,
    usuario: AbstractBaseUser | None,
    rateio,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(rateio, RATEIO_FINANCEIRO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='rateiofinanceiro',
        object_id=rateio.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=RATEIO_FINANCEIRO_ALLOWLIST,
        mascarados=RATEIO_FINANCEIRO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_extrato_bancario(extrato) -> dict[str, Any]:
    return capturar_snapshot(extrato, EXTRATO_BANCARIO_ALLOWLIST)


def registrar_extrato_bancario(
    *,
    usuario: AbstractBaseUser | None,
    extrato,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(extrato, EXTRATO_BANCARIO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='extratobancario',
        object_id=extrato.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=EXTRATO_BANCARIO_ALLOWLIST,
        mascarados=EXTRATO_BANCARIO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_lancamento_extrato(lancamento) -> dict[str, Any]:
    return capturar_snapshot(lancamento, LANCAMENTO_EXTRATO_ALLOWLIST)


def registrar_lancamento_extrato(
    *,
    usuario: AbstractBaseUser | None,
    lancamento,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(lancamento, LANCAMENTO_EXTRATO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='lancamentoextrato',
        object_id=lancamento.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=LANCAMENTO_EXTRATO_ALLOWLIST,
        mascarados=LANCAMENTO_EXTRATO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def snapshot_conciliacao_vinculo(vinculo) -> dict[str, Any]:
    return capturar_snapshot(vinculo, CONCILIACAO_VINCULO_ALLOWLIST)


def registrar_conciliacao_vinculo(
    *,
    usuario: AbstractBaseUser | None,
    vinculo,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
    empresa_id: int | None = None,
) -> RegistroAuditoria | None:
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(vinculo, CONCILIACAO_VINCULO_ALLOWLIST)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='financeiro',
        model_name='conciliacaovinculo',
        object_id=vinculo.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CONCILIACAO_VINCULO_ALLOWLIST,
        mascarados=CONCILIACAO_VINCULO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def usuario_do_contexto(serializer) -> AbstractBaseUser | None:
    request = serializer.context.get('request') if serializer and serializer.context else None
    if request is None:
        return None
    return getattr(request, 'user', None)
