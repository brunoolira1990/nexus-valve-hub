"""App do motorista + canhoto assinado na tela (Onda 2, Expedição).

Desenho aprovado pelo Bruno (2026-12-25): o motorista sai com pedido de
compra para COLETAR ou com NF-e para ENTREGAR na transportadora ou no
cliente (tipo Link Monitoramento). Rota do dia em ordem, status
saiu/chegou/coletado/entregou, ocorrência, foto e assinatura na tela de
quem recebeu — ao assinar, a NF-e fica marcada ENTREGUE (cliente ou
transportadora) com o canhoto anexado.

Motorista vê só a rota dele: expedições com ``motorista_usuario`` igual
ao usuário logado. Gestor/admin (superuser ou sem rota própria e com
permissão do módulo) enxerga todas e pode filtrar por motorista.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from apps.expedicao.models import (
    CanhotoEntrega,
    DestinoExpedicao,
    Expedicao,
    MetodoCanhoto,
    StatusCanhoto,
    StatusExpedicao,
    TipoEventoExpedicao,
)
from apps.expedicao.services.expedicao_service import (
    ExpedicaoErro,
    _registrar_evento,
    _usuario_autenticado,
    validar_transicao_status,
)

_STATUS_ROTA_ATIVA = (
    StatusExpedicao.AGUARDANDO_SEPARACAO,
    StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
    StatusExpedicao.MOTORISTA_ENVIADO,
    StatusExpedicao.CHEGOU_LOCAL,
    StatusExpedicao.RETIRADO_FORNECEDOR,
    StatusExpedicao.EM_TRANSITO,
    StatusExpedicao.OCORRENCIA,
    StatusExpedicao.ENTREGUE_TRANSPORTADORA,
    StatusExpedicao.ENTREGUE_CLIENTE,
)

_EXT_IMAGEM = {'.png', '.jpg', '.jpeg', '.webp'}
_MAX_BYTES_IMAGEM = 10 * 1024 * 1024


def destino_da_expedicao(expedicao: Expedicao) -> str:
    """CLIENTE, TRANSPORTADORA ou FORNECEDOR (coleta)."""
    if expedicao.destino_tipo:
        return expedicao.destino_tipo
    if expedicao.pedido_compra_id and not expedicao.nfe_saida_id:
        return DestinoExpedicao.FORNECEDOR
    if expedicao.transportadora_id and not expedicao.cliente_id:
        return DestinoExpedicao.TRANSPORTADORA
    if expedicao.tipo_operacao in (
        'RETIRADA_FORNECEDOR_TRANSPORTADORA',
    ):
        return DestinoExpedicao.TRANSPORTADORA
    return DestinoExpedicao.CLIENTE


def _endereco_de(obj) -> dict:
    if obj is None:
        return {}
    partes = [
        getattr(obj, 'logradouro', ''),
        getattr(obj, 'numero', ''),
        getattr(obj, 'complemento', ''),
        getattr(obj, 'bairro', ''),
    ]
    cidade_uf = '/'.join(
        x for x in [getattr(obj, 'cidade', ''), getattr(obj, 'uf', '')] if x
    )
    texto = ', '.join(x for x in partes if x)
    if cidade_uf:
        texto = f'{texto} - {cidade_uf}' if texto else cidade_uf
    cep = getattr(obj, 'cep', '') or ''
    if cep:
        texto = f'{texto} - CEP {cep}' if texto else f'CEP {cep}'
    return {
        'nome': getattr(obj, 'nome_fantasia', '') or getattr(obj, 'razao_social', ''),
        'endereco': texto,
        'cidade': getattr(obj, 'cidade', ''),
        'uf': getattr(obj, 'uf', ''),
        'cep': cep,
        'telefone': getattr(obj, 'celular', '') or getattr(obj, 'telefone', ''),
        'contato': (
            getattr(obj, 'contato_responsavel', '')
            or getattr(obj, 'contato', '')
        ),
    }


def parada_da_rota(expedicao: Expedicao) -> dict:
    destino = destino_da_expedicao(expedicao)
    alvo = {
        DestinoExpedicao.CLIENTE: expedicao.cliente,
        DestinoExpedicao.TRANSPORTADORA: expedicao.transportadora,
        DestinoExpedicao.FORNECEDOR: expedicao.fornecedor,
    }.get(destino)
    info = _endereco_de(alvo)
    itens = list(expedicao.itens.all()) if hasattr(expedicao, 'itens') else []
    return {
        'id': expedicao.id,
        'codigo': expedicao.codigo,
        'empresa_id': expedicao.empresa_id,
        'empresa_nome': getattr(expedicao.empresa, 'razao_social', '') or '',
        'status': expedicao.status,
        'status_label': expedicao.get_status_display(),
        'tipo_operacao': expedicao.tipo_operacao,
        'destino_tipo': destino,
        'eh_coleta': destino == DestinoExpedicao.FORNECEDOR,
        'destino_nome': info.get('nome', ''),
        'endereco': info.get('endereco', ''),
        'cidade': info.get('cidade', ''),
        'uf': info.get('uf', ''),
        'cep': info.get('cep', ''),
        'telefone': info.get('telefone', ''),
        'contato': info.get('contato', ''),
        'cliente_nome': (
            getattr(expedicao.cliente, 'razao_social', '') if expedicao.cliente_id else ''
        ),
        'fornecedor_nome': (
            getattr(expedicao.fornecedor, 'razao_social', '')
            if expedicao.fornecedor_id else ''
        ),
        'transportadora_nome': (
            getattr(expedicao.transportadora, 'razao_social', '')
            if expedicao.transportadora_id else ''
        ),
        'motorista_usuario': expedicao.motorista_usuario_id,
        'motorista_nome': expedicao.motorista_nome or (
            expedicao.motorista_usuario.get_full_name()
            or expedicao.motorista_usuario.username
            if expedicao.motorista_usuario_id else ''
        ),
        'placa_veiculo': expedicao.placa_veiculo,
        'volumes': expedicao.volumes,
        'peso_bruto': str(expedicao.peso_bruto) if expedicao.peso_bruto is not None else None,
        'rota_data': expedicao.rota_data.isoformat() if expedicao.rota_data else None,
        'rota_ordem': expedicao.rota_ordem,
        'data_prevista_entrega': (
            expedicao.data_prevista_entrega.isoformat()
            if expedicao.data_prevista_entrega else None
        ),
        'data_prevista_retirada': (
            expedicao.data_prevista_retirada.isoformat()
            if expedicao.data_prevista_retirada else None
        ),
        'saiu_em': expedicao.saiu_em.isoformat() if expedicao.saiu_em else None,
        'chegou_em': expedicao.chegou_em.isoformat() if expedicao.chegou_em else None,
        'data_hora_entrega_real': (
            expedicao.data_hora_entrega_real.isoformat()
            if expedicao.data_hora_entrega_real else None
        ),
        'pedido_compra': expedicao.pedido_compra_id,
        'pedido_compra_numero': (
            getattr(expedicao.pedido_compra, 'numero', '')
            if expedicao.pedido_compra_id else ''
        ),
        'pedido_venda_numero': (
            getattr(expedicao.pedido_venda, 'numero', '')
            if expedicao.pedido_venda_id else ''
        ),
        'nfe_saida': expedicao.nfe_saida_id,
        'nfe_saida_numero': (
            str(getattr(expedicao.nfe_saida, 'numero', '') or '')
            if expedicao.nfe_saida_id else ''
        ),
        'nfe_entregue_em': (
            expedicao.nfe_saida.entregue_em.isoformat()
            if expedicao.nfe_saida_id and expedicao.nfe_saida.entregue_em else None
        ),
        'observacoes': expedicao.observacoes,
        'ocorrencia_descricao': expedicao.ocorrencia_descricao,
        'itens_total': len(itens),
        'itens_conferidos': sum(1 for i in itens if i.conferido),
        'itens': [
            {
                'descricao': i.descricao,
                'quantidade_prevista': str(i.quantidade_prevista),
                'unidade': i.unidade,
                'lote_corrida': i.lote_corrida,
                'conferido': i.conferido,
            }
            for i in itens[:50]
        ],
    }


def _base_rota(empresas_ids=None):
    qs = (
        Expedicao.objects.select_related(
            'empresa', 'cliente', 'fornecedor', 'transportadora',
            'motorista_usuario', 'pedido_compra', 'pedido_venda', 'nfe_saida',
        )
        .prefetch_related('itens')
        .filter(status__in=_STATUS_ROTA_ATIVA)
    )
    if empresas_ids is not None:
        qs = qs.filter(empresa_id__in=tuple(empresas_ids))
    return qs


def rota_do_dia(*, usuario, data_rota: date, empresas_ids=None,
                motorista_id: int | None = None) -> dict:
    """Rota do dia: motorista só vê a dele; gestor vê todas/filtra."""
    qs = _base_rota(empresas_ids).filter(rota_data=data_rota)
    eh_motorista = Expedicao.objects.filter(motorista_usuario=usuario).exists()
    if motorista_id:
        qs = qs.filter(motorista_usuario_id=motorista_id)
    elif eh_motorista and not usuario.is_superuser:
        qs = qs.filter(motorista_usuario=usuario)
    paradas = [parada_da_rota(e) for e in qs.order_by('rota_ordem', 'id')]
    concluidas = sum(
        1 for p in paradas
        if p['status'] in (
            StatusExpedicao.ENTREGUE_CLIENTE,
            StatusExpedicao.ENTREGUE_TRANSPORTADORA,
            StatusExpedicao.RETIRADO_FORNECEDOR,
        )
    )
    return {
        'data': data_rota.isoformat(),
        'motorista': (
            usuario.get_full_name() or usuario.username
        ) if eh_motorista else '',
        'total_paradas': len(paradas),
        'concluidas': concluidas,
        'pendentes': len(paradas) - concluidas,
        'coletas': sum(1 for p in paradas if p['eh_coleta']),
        'entregas': sum(1 for p in paradas if not p['eh_coleta']),
        'paradas': paradas,
    }


def _geo(valor, campo: str) -> Decimal | None:
    if valor is None or str(valor).strip() == '':
        return None
    try:
        return Decimal(str(valor).replace(',', '.'))
    except (InvalidOperation, ValueError) as exc:
        raise ExpedicaoErro(f'{campo} inválida.') from exc


def _validar_imagem(arquivo, campo: str) -> None:
    if arquivo is None:
        return
    nome = str(getattr(arquivo, 'name', '') or '').lower()
    ext = f".{nome.rsplit('.', 1)[-1]}" if '.' in nome else ''
    if ext not in _EXT_IMAGEM:
        raise ExpedicaoErro(f'{campo}: use imagem PNG, JPG ou WEBP.')
    if int(getattr(arquivo, 'size', 0) or 0) > _MAX_BYTES_IMAGEM:
        raise ExpedicaoErro(f'{campo} excede o limite de 10 MB.')


def _garantir_dono_da_rota(expedicao: Expedicao, usuario) -> None:
    if (
        expedicao.motorista_usuario_id
        and expedicao.motorista_usuario_id != usuario.id
        and not usuario.is_superuser
    ):
        raise ExpedicaoErro('Esta parada é de outro motorista.')


def _aplicar_geo(expedicao, latitude, longitude) -> dict:
    lat, lng = _geo(latitude, 'Latitude'), _geo(longitude, 'Longitude')
    if lat is not None:
        expedicao.ultima_latitude = lat
    if lng is not None:
        expedicao.ultima_longitude = lng
    return {
        'latitude': str(lat) if lat is not None else None,
        'longitude': str(lng) if lng is not None else None,
    }


@transaction.atomic
def acao_motorista(expedicao: Expedicao, *, acao: str, usuario,
                   latitude=None, longitude=None, descricao: str = '') -> Expedicao:
    """sair | chegar | ocorrencia — status simples da rota."""
    _garantir_dono_da_rota(expedicao, usuario)
    ator = _usuario_autenticado(usuario)
    agora = timezone.now()
    anterior = expedicao.status
    geo = _aplicar_geo(expedicao, latitude, longitude)
    if acao == 'sair':
        validar_transicao_status(anterior, StatusExpedicao.MOTORISTA_ENVIADO)
        expedicao.status = StatusExpedicao.MOTORISTA_ENVIADO
        expedicao.saiu_em = expedicao.saiu_em or agora
        tipo, desc = TipoEventoExpedicao.MOTORISTA_SAIU, 'Motorista saiu para a rota.'
    elif acao == 'chegar':
        validar_transicao_status(anterior, StatusExpedicao.CHEGOU_LOCAL)
        expedicao.status = StatusExpedicao.CHEGOU_LOCAL
        expedicao.chegou_em = agora
        tipo, desc = TipoEventoExpedicao.MOTORISTA_CHEGOU, 'Motorista chegou ao local.'
    elif acao == 'ocorrencia':
        texto = str(descricao or '').strip()
        if not texto:
            raise ExpedicaoErro('Descreva a ocorrência.')
        validar_transicao_status(anterior, StatusExpedicao.OCORRENCIA)
        expedicao.status = StatusExpedicao.OCORRENCIA
        expedicao.ocorrencia_descricao = texto
        tipo, desc = TipoEventoExpedicao.OCORRENCIA, f'Ocorrência: {texto}'
    else:
        raise ExpedicaoErro('Ação inválida. Use sair, chegar ou ocorrencia.')
    expedicao.atualizado_por = ator
    expedicao.save()
    _registrar_evento(
        expedicao=expedicao, tipo=tipo, status_anterior=anterior,
        status_novo=expedicao.status, descricao=desc, dados=geo, usuario=ator,
    )
    return expedicao


@transaction.atomic
def concluir_parada(expedicao: Expedicao, *, usuario, recebedor_nome: str,
                    recebedor_documento: str = '', observacao: str = '',
                    assinatura=None, foto=None, arquivo=None,
                    latitude=None, longitude=None) -> CanhotoEntrega:
    """Coleta ou entrega concluída com assinatura na tela (ou upload).

    Entrega: cria canhoto RECEBIDO e marca a NF-e ENTREGUE no cliente ou
    na transportadora. Coleta: status RETIRADO_FORNECEDOR e canhoto de
    coleta com a assinatura de quem entregou a mercadoria.
    """
    _garantir_dono_da_rota(expedicao, usuario)
    if expedicao.status == StatusExpedicao.CANCELADO:
        raise ExpedicaoErro('Expedição cancelada não pode ser concluída.')
    nome = str(recebedor_nome or '').strip()
    if not nome:
        raise ExpedicaoErro('Informe o nome de quem recebeu/entregou.')
    if assinatura is None and arquivo is None:
        raise ExpedicaoErro(
            'Assinatura na tela é obrigatória (ou anexe o canhoto assinado).',
        )
    _validar_imagem(assinatura, 'Assinatura')
    _validar_imagem(foto, 'Foto')
    ator = _usuario_autenticado(usuario)
    agora = timezone.now()
    anterior = expedicao.status
    destino = destino_da_expedicao(expedicao)
    eh_coleta = destino == DestinoExpedicao.FORNECEDOR
    geo = _aplicar_geo(expedicao, latitude, longitude)
    lat, lng = _geo(latitude, 'Latitude'), _geo(longitude, 'Longitude')

    if eh_coleta:
        novo_status = StatusExpedicao.RETIRADO_FORNECEDOR
    elif destino == DestinoExpedicao.TRANSPORTADORA:
        novo_status = StatusExpedicao.ENTREGUE_TRANSPORTADORA
    else:
        novo_status = StatusExpedicao.ENTREGUE_CLIENTE
    if anterior != novo_status:
        validar_transicao_status(anterior, novo_status)

    expedicao.status = novo_status
    expedicao.recebedor_nome = nome[:120]
    expedicao.recebedor_documento = str(recebedor_documento or '').strip()[:32]
    expedicao.canhoto_observacao = str(observacao or '').strip()[:255]
    expedicao.canhoto_registrado_em = agora
    expedicao.canhoto_registrado_por = ator
    if eh_coleta:
        expedicao.data_hora_retirada_real = expedicao.data_hora_retirada_real or agora
    else:
        expedicao.data_hora_entrega_real = agora
    expedicao.atualizado_por = ator
    expedicao.save()

    canhoto = CanhotoEntrega.objects.create(
        empresa_id=expedicao.empresa_id,
        expedicao=expedicao,
        cliente=expedicao.cliente,
        pedido_venda=expedicao.pedido_venda,
        faturamento=expedicao.faturamento,
        nfe_saida=expedicao.nfe_saida,
        status=StatusCanhoto.RECEBIDO,
        metodo=MetodoCanhoto.TELA if assinatura is not None else MetodoCanhoto.UPLOAD,
        local_tipo=destino,
        recebedor_nome=expedicao.recebedor_nome,
        recebedor_documento=expedicao.recebedor_documento,
        data_hora_entrega=agora,
        observacao=expedicao.canhoto_observacao,
        arquivo=arquivo,
        assinatura=assinatura,
        foto=foto,
        latitude=lat,
        longitude=lng,
        registrado_por=ator,
    )

    if not eh_coleta and expedicao.nfe_saida_id:
        nfe = expedicao.nfe_saida
        nfe.entregue_em = agora
        nfe.entrega_local_tipo = destino
        nfe.entrega_recebedor_nome = expedicao.recebedor_nome
        nfe.save(update_fields=[
            'entregue_em', 'entrega_local_tipo', 'entrega_recebedor_nome',
        ])

    tipo = (
        TipoEventoExpedicao.COLETA_REALIZADA if eh_coleta
        else TipoEventoExpedicao.ENTREGA_ASSINADA
    )
    rotulo = 'Coleta realizada' if eh_coleta else 'Entrega assinada na tela'
    _registrar_evento(
        expedicao=expedicao, tipo=tipo, status_anterior=anterior,
        status_novo=novo_status,
        descricao=f'{rotulo} — {nome} ({destino.lower()}).',
        dados={**geo, 'canhoto_id': canhoto.id, 'metodo': canhoto.metodo},
        usuario=ator,
    )
    return canhoto
