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

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.expedicao.models import (
    CanhotoEntrega,
    DestinoExpedicao,
    Expedicao,
    AbastecimentoRota,
    FormaPagamentoRota,
    MetodoCanhoto,
    PedagioRota,
    QuilometragemRota,
    RegistroMotoristaAparelho,
    TipoCombustivel,
    StatusCanhoto,
    StatusExpedicao,
    TipoEventoExpedicao,
)
from apps.expedicao.services.expedicao_service import (
    ExpedicaoErro,
    _registrar_evento,
    _usuario_autenticado,
    carregar_itens_origem_expedicao,
    criar_expedicao,
    montar_prefill_origem_expedicao,
    registrar_conferencia_motorista,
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
        'endereco_completo': bool(
            getattr(obj, 'logradouro', '') and getattr(obj, 'cidade', '')
        ),
        'latitude': str(getattr(obj, 'latitude', '') or ''),
        'longitude': str(getattr(obj, 'longitude', '') or ''),
        'bairro': getattr(obj, 'bairro', ''),
        'cidade': getattr(obj, 'cidade', ''),
        'uf': getattr(obj, 'uf', ''),
        'cep': cep,
        'telefone': getattr(obj, 'celular', '') or getattr(obj, 'telefone', ''),
        'contato': (
            getattr(obj, 'contato_responsavel', '')
            or getattr(obj, 'contato', '')
        ),
    }


def _nome_usuario(usuario) -> str:
    if not usuario:
        return ''
    return usuario.get_full_name() or usuario.username


def _resumo_conferencia(itens, etapa: str) -> dict:
    if etapa == 'motorista':
        feitos = [i for i in itens if i.motorista_conferido]
        por = feitos[-1].motorista_conferido_por if feitos else None
        em = feitos[-1].motorista_conferido_em if feitos else None
    else:
        feitos = [i for i in itens if i.conferido]
        por = feitos[-1].conferido_por if feitos else None
        em = feitos[-1].conferido_em if feitos else None
    return {
        'conferidos': len(feitos),
        'total': len(itens),
        'por_nome': _nome_usuario(por),
        'em': em.isoformat() if em else None,
    }


def parada_da_rota(expedicao: Expedicao) -> dict:
    destino = destino_da_expedicao(expedicao)
    alvo = {
        DestinoExpedicao.CLIENTE: expedicao.cliente,
        DestinoExpedicao.TRANSPORTADORA: expedicao.transportadora,
        DestinoExpedicao.FORNECEDOR: expedicao.fornecedor,
    }.get(destino)
    info = _endereco_de(alvo)
    # Coordenada guardada da melhor rota (localizada uma vez, fica no
    # aparelho junto da rota salva para ordenar sem internet).
    if not info.get('latitude') and info.get('endereco'):
        from apps.expedicao.services.melhor_rota_service import coordenada_guardada

        guardada = coordenada_guardada(info['endereco'])
        if guardada:
            info['latitude'] = guardada['latitude']
            info['longitude'] = guardada['longitude']
            info['fonte_localizacao'] = guardada['fonte']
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
        'endereco_completo': bool(info.get('endereco_completo')),
        'destino_latitude': info.get('latitude', ''),
        'destino_longitude': info.get('longitude', ''),
        'fonte_localizacao': info.get('fonte_localizacao', ''),
        'bairro': info.get('bairro', ''),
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
        'itens_motorista_conferidos': sum(
            1 for i in itens if i.motorista_conferido
        ),
        'divergencias': sum(
            (1 if i.divergencia_separacao_motivo else 0)
            + (1 if i.divergencia_motorista_motivo else 0)
            for i in itens
        ),
        'conferencia_separacao': _resumo_conferencia(itens, 'separacao'),
        'conferencia_motorista': _resumo_conferencia(itens, 'motorista'),
        'itens': [
            {
                'id': i.id,
                'descricao': i.descricao,
                'quantidade_prevista': str(i.quantidade_prevista),
                'quantidade_separada': str(i.quantidade_separada),
                'quantidade_motorista': str(i.quantidade_motorista),
                'unidade': i.unidade,
                'lote_corrida': i.lote_corrida,
                'conferido': i.conferido,
                'conferido_por_nome': _nome_usuario(i.conferido_por),
                'conferido_em': i.conferido_em.isoformat() if i.conferido_em else None,
                'divergencia_separacao_motivo': i.divergencia_separacao_motivo,
                'motorista_conferido': i.motorista_conferido,
                'motorista_conferido_por_nome': _nome_usuario(
                    i.motorista_conferido_por
                ),
                'motorista_conferido_em': (
                    i.motorista_conferido_em.isoformat()
                    if i.motorista_conferido_em else None
                ),
                'divergencia_motorista_motivo': i.divergencia_motorista_motivo,
            }
            for i in itens[:100]
        ],
    }


def _base_rota(empresas_ids=None):
    qs = (
        Expedicao.objects.select_related(
            'empresa', 'cliente', 'fornecedor', 'transportadora',
            'motorista_usuario', 'pedido_compra', 'pedido_venda', 'nfe_saida',
        )
        .prefetch_related('itens__conferido_por', 'itens__motorista_conferido_por')
        .filter(status__in=_STATUS_ROTA_ATIVA)
    )
    if empresas_ids is not None:
        qs = qs.filter(empresa_id__in=tuple(empresas_ids))
    return qs


def rota_do_dia(*, usuario, data_rota: date, empresas_ids=None,
                motorista_id: int | None = None, empresa_ativa=None) -> dict:
    """Rota do dia: motorista só vê a dele; gestor vê todas/filtra."""
    from apps.core.rbac import usuario_eh_motorista

    qs = _base_rota(empresas_ids).filter(rota_data=data_rota)
    perfil_motorista = usuario_eh_motorista(usuario)
    eh_motorista = perfil_motorista or Expedicao.objects.filter(
        motorista_usuario=usuario
    ).exists()
    if motorista_id:
        qs = qs.filter(motorista_usuario_id=motorista_id)
    elif eh_motorista and not usuario.is_superuser:
        qs = qs.filter(motorista_usuario=usuario)
    expedicoes = list(qs.order_by('rota_ordem', 'id'))
    paradas = [parada_da_rota(e) for e in expedicoes]
    # Saída e volta da rota: empresa dona das paradas; sem parada (ou
    # visão do gestor), a empresa ativa da tela. Paradas de empresas
    # diferentes: sem saída única, a tela avisa para escolher a empresa.
    from apps.expedicao.services.melhor_rota_service import empresa_saida_dict

    empresas_rota = {e.empresa_id: e.empresa for e in expedicoes}
    if len(empresas_rota) == 1:
        empresa_saida = empresa_saida_dict(next(iter(empresas_rota.values())))
    elif len(empresas_rota) > 1:
        empresa_saida = None
    else:
        empresa_saida = empresa_saida_dict(empresa_ativa)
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
        'eh_motorista': perfil_motorista,
        'usuario_id': usuario.pk,
        'motorista': (
            usuario.get_full_name() or usuario.username
        ) if eh_motorista else '',
        'total_paradas': len(paradas),
        'concluidas': concluidas,
        'pendentes': len(paradas) - concluidas,
        'coletas': sum(1 for p in paradas if p['eh_coleta']),
        'entregas': sum(1 for p in paradas if not p['eh_coleta']),
        'paradas': paradas,
        'empresa_saida': empresa_saida,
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


# ---------------------------------------------------------------------------
# Rota sem internet (27/12/2026): horário do aparelho, chave única por
# registro (reenvio não duplica) e conflito seguro (nada sobrescreve em
# silêncio o que o escritório já concluiu).
# ---------------------------------------------------------------------------

_STATUS_ENCERRADA = (
    StatusExpedicao.ENTREGUE_CLIENTE,
    StatusExpedicao.ENTREGUE_TRANSPORTADORA,
    StatusExpedicao.RETIRADO_FORNECEDOR,
    StatusExpedicao.CANCELADO,
)


def validar_horario_aparelho(valor) -> datetime | None:
    """Horário real do aparelho, com validação sã.

    Aceita o relógio do celular (inclusive registro guardado por horas
    sem internet), mas rejeita futuro absurdo e data velha demais —
    relógio errado não pode carimbar entrega no futuro.
    """
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    momento = valor if isinstance(valor, datetime) else parse_datetime(str(valor).strip())
    if momento is None:
        raise ExpedicaoErro('Horário do registro inválido. Confira a data e a hora do aparelho.')
    if timezone.is_naive(momento):
        momento = timezone.make_aware(momento, timezone.get_current_timezone())
    agora = timezone.now()
    if momento > agora + timedelta(minutes=15):
        raise ExpedicaoErro(
            'O relógio do aparelho está adiantado. Acerte a data e a hora '
            'do celular e tente de novo — o registro continua guardado.'
        )
    if momento < agora - timedelta(days=30):
        raise ExpedicaoErro(
            'Este registro ficou guardado tempo demais no aparelho. '
            'Fale com o escritório para registrar manualmente.'
        )
    return momento


def _chave_limpa(chave) -> str:
    texto = str(chave or '').strip()
    if not texto:
        return ''
    if len(texto) > 64 or not all(c.isalnum() or c in '-_' for c in texto):
        raise ExpedicaoErro('Registro do aparelho inválido. Fale com o escritório.')
    return texto


def _registro_repetido(chave: str, usuario):
    """Mesma chave de novo = mesmo registro; devolve o que já foi feito."""
    if not chave:
        return None
    registro = RegistroMotoristaAparelho.objects.filter(chave=chave).first()
    if registro is None:
        return None
    if registro.usuario_id != getattr(usuario, 'id', None):
        raise ExpedicaoErro('Este registro pertence a outro usuário.')
    return registro


def _info_registro(registro=None, *, repetido=False, conflito=False, mensagem='') -> dict:
    return {
        'repetido': repetido,
        'conflito': conflito or bool(
            registro and registro.resultado == RegistroMotoristaAparelho.Resultado.CONFLITO
        ),
        'mensagem': mensagem or (registro.mensagem if registro else ''),
    }


def _gravar_registro(*, chave, usuario, expedicao, tipo, ocorrido_em,
                     conflito=False, mensagem='', dados=None):
    if not chave:
        return None
    return RegistroMotoristaAparelho.objects.create(
        chave=chave,
        usuario=usuario,
        empresa_id=getattr(expedicao, 'empresa_id', None),
        expedicao=expedicao,
        tipo=tipo,
        ocorrido_em=ocorrido_em,
        resultado=(
            RegistroMotoristaAparelho.Resultado.CONFLITO if conflito
            else RegistroMotoristaAparelho.Resultado.APLICADO
        ),
        mensagem=mensagem,
        dados=dados or {},
    )


def _prefixo_sem_internet(ocorrido_em, feito_sem_internet: bool) -> str:
    if not feito_sem_internet:
        return ''
    quando = timezone.localtime(ocorrido_em).strftime('%d/%m às %H:%M')
    return f'Registro feito sem internet em {quando} e recebido depois. '


def _evento_conflito(expedicao, *, usuario, ocorrido_em, feito_sem_internet,
                     o_que_fez: str, dados=None) -> str:
    """Parada já encerrada no escritório: guarda o que o motorista fez,
    com o horário dele, para o gestor conferir — sem sobrescrever."""
    rotulo_status = expedicao.get_status_display()
    mensagem = (
        f'A parada já estava "{rotulo_status}" no escritório quando este '
        'registro chegou. Nada foi sobrescrito: ficou guardado para o '
        'escritório conferir.'
    )
    _registrar_evento(
        expedicao=expedicao,
        tipo=TipoEventoExpedicao.REGISTRO_OFFLINE,
        status_anterior=expedicao.status,
        status_novo=expedicao.status,
        descricao=(
            _prefixo_sem_internet(ocorrido_em, feito_sem_internet)
            + f'Motorista registrou: {o_que_fez} {mensagem}'
        ),
        dados={
            **(dados or {}),
            'conflito': True,
            'ocorrido_em': ocorrido_em.isoformat(),
            'feito_sem_internet': bool(feito_sem_internet),
        },
        usuario=usuario,
    )
    return mensagem


@transaction.atomic
def acao_motorista(expedicao: Expedicao, *, acao: str, usuario,
                   latitude=None, longitude=None, descricao: str = '',
                   chave_registro: str = '', ocorrido_em=None,
                   feito_sem_internet: bool = False) -> Expedicao:
    """sair | chegar | ocorrencia — status simples da rota.

    Com chave do aparelho, reenvio não duplica e o horário gravado é o
    do aparelho. Se a parada já foi encerrada no escritório enquanto o
    motorista estava sem internet, o registro fica guardado para o
    gestor conferir, sem sobrescrever o status.
    """
    _garantir_dono_da_rota(expedicao, usuario)
    chave = _chave_limpa(chave_registro)
    repetido = _registro_repetido(chave, usuario)
    if repetido is not None:
        expedicao.registro_info = _info_registro(repetido, repetido=True)
        return expedicao
    momento = validar_horario_aparelho(ocorrido_em) or timezone.now()
    ator = _usuario_autenticado(usuario)
    anterior = expedicao.status
    geo = _aplicar_geo(expedicao, latitude, longitude)
    rotulos = {
        'sair': 'Saí (saiu para a parada).',
        'chegar': 'Cheguei (chegou ao local).',
        'ocorrencia': f'Ocorrência: {str(descricao or "").strip()}',
    }
    if acao not in rotulos:
        raise ExpedicaoErro('Ação inválida. Use sair, chegar ou ocorrencia.')
    if acao == 'ocorrencia' and not str(descricao or '').strip():
        raise ExpedicaoErro('Descreva a ocorrência.')

    if anterior in _STATUS_ENCERRADA and chave:
        mensagem = _evento_conflito(
            expedicao, usuario=ator, ocorrido_em=momento,
            feito_sem_internet=feito_sem_internet, o_que_fez=rotulos[acao],
            dados={**geo, 'acao': acao},
        )
        registro = _gravar_registro(
            chave=chave, usuario=usuario, expedicao=expedicao, tipo=acao,
            ocorrido_em=momento, conflito=True, mensagem=mensagem,
        )
        expedicao.registro_info = _info_registro(registro, conflito=True)
        return expedicao

    if acao == 'sair':
        if anterior not in (
            StatusExpedicao.MOTORISTA_ENVIADO, StatusExpedicao.CHEGOU_LOCAL,
            StatusExpedicao.EM_TRANSITO,
        ):
            validar_transicao_status(anterior, StatusExpedicao.MOTORISTA_ENVIADO)
            expedicao.status = StatusExpedicao.MOTORISTA_ENVIADO
        if not expedicao.saiu_em or momento < expedicao.saiu_em:
            expedicao.saiu_em = momento
        tipo, desc = TipoEventoExpedicao.MOTORISTA_SAIU, 'Motorista saiu para a rota.'
    elif acao == 'chegar':
        if anterior != StatusExpedicao.CHEGOU_LOCAL:
            validar_transicao_status(anterior, StatusExpedicao.CHEGOU_LOCAL)
            expedicao.status = StatusExpedicao.CHEGOU_LOCAL
        if not expedicao.chegou_em or momento < expedicao.chegou_em:
            expedicao.chegou_em = momento
        tipo, desc = TipoEventoExpedicao.MOTORISTA_CHEGOU, 'Motorista chegou ao local.'
    else:
        texto = str(descricao or '').strip()
        validar_transicao_status(anterior, StatusExpedicao.OCORRENCIA)
        expedicao.status = StatusExpedicao.OCORRENCIA
        expedicao.ocorrencia_descricao = texto
        tipo, desc = TipoEventoExpedicao.OCORRENCIA, f'Ocorrência: {texto}'
    expedicao.atualizado_por = ator
    expedicao.save()
    _registrar_evento(
        expedicao=expedicao, tipo=tipo, status_anterior=anterior,
        status_novo=expedicao.status,
        descricao=_prefixo_sem_internet(momento, feito_sem_internet) + desc,
        dados={
            **geo,
            'ocorrido_em': momento.isoformat(),
            'feito_sem_internet': bool(feito_sem_internet),
        },
        usuario=ator,
    )
    registro = _gravar_registro(
        chave=chave, usuario=usuario, expedicao=expedicao, tipo=acao,
        ocorrido_em=momento,
    )
    expedicao.registro_info = _info_registro(registro)
    return expedicao


@transaction.atomic
def concluir_parada(expedicao: Expedicao, *, usuario, recebedor_nome: str,
                    recebedor_documento: str = '', observacao: str = '',
                    assinatura=None, foto=None, arquivo=None,
                    latitude=None, longitude=None,
                    chave_registro: str = '', ocorrido_em=None,
                    feito_sem_internet: bool = False) -> CanhotoEntrega:
    """Coleta ou entrega concluída com assinatura na tela (ou upload).

    Entrega: cria canhoto RECEBIDO e marca a NF-e ENTREGUE no cliente ou
    na transportadora. Coleta: status RETIRADO_FORNECEDOR e canhoto de
    coleta com a assinatura de quem entregou a mercadoria.

    Sem internet: o horário gravado é o do aparelho e a chave única faz
    o reenvio não duplicar o canhoto. Se a parada já tinha sido
    concluída no escritório, a assinatura fica guardada como canhoto em
    divergência para o gestor conferir — recebedor, horário e NF-e já
    registrados não são sobrescritos.
    """
    _garantir_dono_da_rota(expedicao, usuario)
    chave = _chave_limpa(chave_registro)
    repetido = _registro_repetido(chave, usuario)
    if repetido is not None:
        canhoto_id = (repetido.dados or {}).get('canhoto_id')
        canhoto = (
            CanhotoEntrega.objects.filter(pk=canhoto_id).first()
            if canhoto_id else None
        )
        if canhoto is None:
            canhoto = expedicao.canhotos.order_by('-id').first()
        if canhoto is not None:
            canhoto.registro_info = _info_registro(repetido, repetido=True)
            return canhoto
    nome = str(recebedor_nome or '').strip()
    if not nome:
        raise ExpedicaoErro('Informe o nome de quem recebeu/entregou.')
    if assinatura is None and arquivo is None:
        raise ExpedicaoErro(
            'Assinatura na tela é obrigatória (ou anexe o canhoto assinado).',
        )
    _validar_imagem(assinatura, 'Assinatura')
    _validar_imagem(foto, 'Foto')
    momento = validar_horario_aparelho(ocorrido_em) or timezone.now()
    ator = _usuario_autenticado(usuario)
    anterior = expedicao.status
    destino = destino_da_expedicao(expedicao)
    eh_coleta = destino == DestinoExpedicao.FORNECEDOR
    geo = _aplicar_geo(expedicao, latitude, longitude)
    lat, lng = _geo(latitude, 'Latitude'), _geo(longitude, 'Longitude')

    if anterior in _STATUS_ENCERRADA:
        if not chave:
            if anterior == StatusExpedicao.CANCELADO:
                raise ExpedicaoErro('Expedição cancelada não pode ser concluída.')
            raise ExpedicaoErro('Esta parada já foi concluída.')
        obs = str(observacao or '').strip()
        canhoto = CanhotoEntrega.objects.create(
            empresa_id=expedicao.empresa_id,
            expedicao=expedicao,
            cliente=expedicao.cliente,
            pedido_venda=expedicao.pedido_venda,
            faturamento=expedicao.faturamento,
            nfe_saida=expedicao.nfe_saida,
            status=StatusCanhoto.DIVERGENCIA,
            metodo=MetodoCanhoto.TELA if assinatura is not None else MetodoCanhoto.UPLOAD,
            local_tipo=destino,
            recebedor_nome=nome[:120],
            recebedor_documento=str(recebedor_documento or '').strip()[:32],
            data_hora_entrega=momento,
            observacao=(
                'Conferir: a parada já estava concluída no escritório '
                'quando esta assinatura chegou. ' + obs
            ).strip(),
            arquivo=arquivo,
            assinatura=assinatura,
            foto=foto,
            latitude=lat,
            longitude=lng,
            registrado_por=ator,
        )
        mensagem = _evento_conflito(
            expedicao, usuario=ator, ocorrido_em=momento,
            feito_sem_internet=feito_sem_internet,
            o_que_fez=f'Assinatura de {nome} ({destino.lower()}).',
            dados={**geo, 'canhoto_id': canhoto.id},
        )
        registro = _gravar_registro(
            chave=chave, usuario=usuario, expedicao=expedicao, tipo='concluir',
            ocorrido_em=momento, conflito=True, mensagem=mensagem,
            dados={'canhoto_id': canhoto.id},
        )
        canhoto.registro_info = _info_registro(registro, conflito=True)
        return canhoto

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
    expedicao.canhoto_registrado_em = momento
    expedicao.canhoto_registrado_por = ator
    if eh_coleta:
        expedicao.data_hora_retirada_real = expedicao.data_hora_retirada_real or momento
    else:
        expedicao.data_hora_entrega_real = momento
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
        data_hora_entrega=momento,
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
        nfe.entregue_em = momento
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
        descricao=(
            _prefixo_sem_internet(momento, feito_sem_internet)
            + f'{rotulo} — {nome} ({destino.lower()}).'
        ),
        dados={
            **geo, 'canhoto_id': canhoto.id, 'metodo': canhoto.metodo,
            'ocorrido_em': momento.isoformat(),
            'feito_sem_internet': bool(feito_sem_internet),
        },
        usuario=ator,
    )
    registro = _gravar_registro(
        chave=chave, usuario=usuario, expedicao=expedicao, tipo='concluir',
        ocorrido_em=momento, dados={'canhoto_id': canhoto.id},
    )
    canhoto.registro_info = _info_registro(registro)
    return canhoto


# ---------------------------------------------------------------------------
# Motorista monta a própria rota + conferência da carga (26/12/2026)
# ---------------------------------------------------------------------------

_STATUS_EXP_ATIVA = (
    StatusExpedicao.RASCUNHO,
    StatusExpedicao.AGUARDANDO_SEPARACAO,
    StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
    StatusExpedicao.MOTORISTA_ENVIADO,
    StatusExpedicao.CHEGOU_LOCAL,
    StatusExpedicao.EM_TRANSITO,
    StatusExpedicao.OCORRENCIA,
)


def documentos_disponiveis(*, empresas_ids=None, busca: str = '') -> dict:
    """NF-e para entregar e pedidos de compra para coletar.

    Lista o que o motorista pode adicionar à rota dele: notas não
    entregues/canceladas e pedidos de compra ainda não recebidos.
    """
    from django.db.models import Q

    from apps.comercial.models import PedidoCompra
    from apps.fiscal.models import NFeSaida

    termo = (busca or '').strip()
    # Sem busca, só o recente/pendente de verdade: nota antiga não
    # entregue não pode esconder a coleta no fim de uma lista longa
    # ("só tem entregar?", Bruno 26/12/2026). Buscando pelo número ou
    # nome, documento antigo aparece.
    from datetime import timedelta

    hoje = timezone.localdate()
    nfe_qs = (
        NFeSaida.objects.select_related('cliente', 'transportadora')
        .exclude(cancelada_em__isnull=False)
        .exclude(status__in=['CANCELADA', 'CANCELADA_PRODUCAO', 'CANCELADA_HOMOLOGACAO'])
        .exclude(ambiente_emissao__iexact='HOMOLOGACAO')
        .filter(entregue_em__isnull=True)
        .order_by('-data', '-id')
    )
    pc_qs = (
        PedidoCompra.objects.select_related('fornecedor')
        .exclude(status__icontains='cancel')
        .exclude(status__icontains='recebid')
        .order_by('-data', '-id')
    )
    if empresas_ids:
        nfe_qs = nfe_qs.filter(empresa_emitente_id__in=tuple(empresas_ids))
        pc_qs = pc_qs.filter(empresa_id__in=tuple(empresas_ids))
    if not termo:
        nfe_qs = nfe_qs.filter(data__gte=hoje - timedelta(days=60))
        pc_qs = pc_qs.filter(data__gte=hoje - timedelta(days=180))
    if termo:
        nfe_qs = nfe_qs.filter(
            Q(numero__icontains=termo)
            | Q(numero_nfe__icontains=termo)
            | Q(cliente__razao_social__icontains=termo)
        )
        pc_qs = pc_qs.filter(
            Q(numero__icontains=termo)
            | Q(fornecedor__razao_social__icontains=termo)
        )
    notas = list(nfe_qs[:20])
    pedidos = list(pc_qs[:20])
    exp_nfe = {
        e.nfe_saida_id: e
        for e in Expedicao.objects.filter(
            nfe_saida_id__in=[n.pk for n in notas], status__in=_STATUS_EXP_ATIVA,
        ).select_related('motorista_usuario')
    }
    exp_pc = {
        e.pedido_compra_id: e
        for e in Expedicao.objects.filter(
            pedido_compra_id__in=[p.pk for p in pedidos],
            status__in=_STATUS_EXP_ATIVA,
        ).select_related('motorista_usuario')
    }

    def _ja(exp):
        if exp is None:
            return {'ja_na_rota': False, 'motorista_nome': ''}
        return {
            'ja_na_rota': True,
            'motorista_nome': _nome_usuario(exp.motorista_usuario),
        }

    return {
        'notas': [
            {
                'id': n.pk,
                'numero': str(n.numero_nfe or n.numero or n.pk),
                'cliente_nome': n.cliente.razao_social if n.cliente_id else '',
                'transportadora_nome': (
                    n.transportadora.razao_social if n.transportadora_id else ''
                ),
                'data': n.data.isoformat() if n.data else None,
                **_ja(exp_nfe.get(n.pk)),
            }
            for n in notas
        ],
        'pedidos_compra': [
            {
                'id': p.pk,
                'numero': p.numero,
                'fornecedor_nome': (
                    p.fornecedor.razao_social if p.fornecedor_id else ''
                ),
                'data': p.data.isoformat() if p.data else None,
                **_ja(exp_pc.get(p.pk)),
            }
            for p in pedidos
        ],
    }


def _proxima_ordem(usuario, data_rota) -> int:
    ultima = (
        Expedicao.objects.filter(motorista_usuario=usuario, rota_data=data_rota)
        .order_by('-rota_ordem')
        .values_list('rota_ordem', flat=True)
        .first()
    )
    return int(ultima or 0) + 1


@transaction.atomic
def adicionar_parada(
    *,
    usuario,
    documento_tipo: str,
    documento_id: int,
    destino_tipo: str = '',
    data_rota: date | None = None,
    empresas_ids=None,
    motorista_usuario=None,
    chave_registro: str = '',
    ocorrido_em=None,
    feito_sem_internet: bool = False,
) -> Expedicao:
    """O motorista adiciona com o que ele está saindo (26/12/2026).

    NF-e vira entrega (cliente ou transportadora); pedido de compra
    vira coleta no fornecedor. Itens carregados do documento. Se já
    existe expedição ativa do documento sem motorista (montada pelo
    escritório), ela é assumida por ele em vez de duplicar.
    """
    from apps.comercial.models import PedidoCompra
    from apps.fiscal.models import NFeSaida

    data_rota = data_rota or timezone.localdate()
    tipo = (documento_tipo or '').strip().lower()
    # Dono da parada: o próprio motorista, ou o motorista que o gestor
    # escolheu na tela. Sem escolha, entra na rota de quem clicou.
    dono = motorista_usuario or usuario
    nome_motorista = _nome_usuario(dono)[:120]
    chave = _chave_limpa(chave_registro)
    repetido = _registro_repetido(chave, usuario)
    if repetido is not None and repetido.expedicao_id:
        expedicao = repetido.expedicao
        expedicao.registro_info = _info_registro(repetido, repetido=True)
        return expedicao
    momento = validar_horario_aparelho(ocorrido_em) or timezone.now()

    def _finalizar(expedicao):
        if feito_sem_internet:
            _registrar_evento(
                expedicao=expedicao,
                tipo=TipoEventoExpedicao.REGISTRO_OFFLINE,
                status_anterior=expedicao.status,
                status_novo=expedicao.status,
                descricao=(
                    _prefixo_sem_internet(momento, True)
                    + 'Parada adicionada à rota pelo motorista.'
                ),
                dados={'ocorrido_em': momento.isoformat(), 'feito_sem_internet': True},
                usuario=_usuario_autenticado(usuario),
            )
        registro = _gravar_registro(
            chave=chave, usuario=usuario, expedicao=expedicao, tipo='adicionar',
            ocorrido_em=momento,
        )
        expedicao.registro_info = _info_registro(registro)
        return expedicao

    if tipo in ('nfe', 'nfe_saida', 'nota'):
        nfe = NFeSaida.objects.select_related('cliente', 'transportadora').filter(
            pk=documento_id
        ).first()
        if nfe is None:
            raise ExpedicaoErro('Nota fiscal não encontrada.')
        if empresas_ids and nfe.empresa_emitente_id not in tuple(empresas_ids):
            raise ExpedicaoErro('Esta nota é de outra empresa.')
        destino = (destino_tipo or '').strip().upper() or (
            DestinoExpedicao.TRANSPORTADORA
            if nfe.transportadora_id and not nfe.cliente_id
            else DestinoExpedicao.CLIENTE
        )
        if destino not in (DestinoExpedicao.CLIENTE, DestinoExpedicao.TRANSPORTADORA):
            raise ExpedicaoErro('Destino da entrega: cliente ou transportadora.')
        if destino == DestinoExpedicao.TRANSPORTADORA and not nfe.transportadora_id:
            raise ExpedicaoErro(
                'Esta nota não tem transportadora cadastrada. '
                'Entregue no cliente ou peça ao escritório para vincular a transportadora.'
            )
        if chave and nfe.entregue_em:
            encerrada = (
                Expedicao.objects.filter(
                    nfe_saida_id=nfe.pk, status__in=_STATUS_ENCERRADA,
                ).order_by('-id').first()
            )
            if encerrada is not None:
                mensagem = _evento_conflito(
                    encerrada, usuario=_usuario_autenticado(usuario),
                    ocorrido_em=momento, feito_sem_internet=feito_sem_internet,
                    o_que_fez='Adicionar esta nota à rota.',
                )
                registro = _gravar_registro(
                    chave=chave, usuario=usuario, expedicao=encerrada,
                    tipo='adicionar', ocorrido_em=momento, conflito=True,
                    mensagem=mensagem,
                )
                encerrada.registro_info = _info_registro(registro, conflito=True)
                return encerrada
            raise ExpedicaoErro(
                'Esta nota já foi marcada como entregue no escritório. '
                'Confira com o escritório antes de sair com ela.'
            )
        existente = (
            Expedicao.objects.filter(nfe_saida_id=nfe.pk, status__in=_STATUS_EXP_ATIVA)
            .order_by('-id')
            .first()
        )
        if existente is not None:
            return _finalizar(_assumir_parada(existente, dono, data_rota, destino))
        prefill = montar_prefill_origem_expedicao(nfe_saida_id=nfe.pk)
        expedicao = criar_expedicao(
            {
                'tipo_operacao': 'ESTOQUE_PROPRIO',
                'status': StatusExpedicao.AGUARDANDO_SEPARACAO,
                'cliente': prefill.get('cliente'),
                'transportadora': prefill.get('transportadora'),
                'pedido_venda': prefill.get('pedido_venda'),
                'faturamento': prefill.get('faturamento'),
                'nfe_saida': nfe.pk,
                'volumes': prefill.get('volumes') or 0,
                'peso_bruto': prefill.get('peso_bruto'),
                'peso_liquido': prefill.get('peso_liquido'),
                'placa_veiculo': prefill.get('placa_veiculo') or '',
                'motorista_usuario': dono.pk,
                'motorista_nome': nome_motorista,
                'destino_tipo': destino,
                'rota_data': data_rota,
                'rota_ordem': _proxima_ordem(dono, data_rota),
            },
            usuario=usuario,
        )
    elif tipo in ('pedido_compra', 'coleta', 'pc'):
        pc = PedidoCompra.objects.select_related('fornecedor').filter(
            pk=documento_id
        ).first()
        if pc is None:
            raise ExpedicaoErro('Pedido de compra não encontrado.')
        if empresas_ids and pc.empresa_id not in tuple(empresas_ids):
            raise ExpedicaoErro('Este pedido de compra é de outra empresa.')
        existente = (
            Expedicao.objects.filter(pedido_compra_id=pc.pk, status__in=_STATUS_EXP_ATIVA)
            .order_by('-id')
            .first()
        )
        if existente is not None:
            return _finalizar(_assumir_parada(
                existente, dono, data_rota, DestinoExpedicao.FORNECEDOR
            ))
        expedicao = criar_expedicao(
            {
                'tipo_operacao': 'RETIRADA_FORNECEDOR',
                'status': StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
                'fornecedor': pc.fornecedor_id,
                'pedido_compra': pc.pk,
                'motorista_usuario': dono.pk,
                'motorista_nome': nome_motorista,
                'destino_tipo': DestinoExpedicao.FORNECEDOR,
                'rota_data': data_rota,
                'rota_ordem': _proxima_ordem(dono, data_rota),
            },
            usuario=usuario,
        )
    else:
        raise ExpedicaoErro('Escolha uma nota fiscal ou um pedido de compra.')

    try:
        carregar_itens_origem_expedicao(expedicao, origem='auto', usuario=usuario)
    except ExpedicaoErro:
        # Documento sem itens cadastrados: parada entra mesmo assim e a
        # conferência aponta a falta de itens na tela.
        pass
    expedicao.refresh_from_db()
    return _finalizar(expedicao)


def _assumir_parada(expedicao, usuario, data_rota, destino) -> Expedicao:
    # Parada que já tem dono não muda de motorista em silêncio — nem
    # quando quem clica é o gestor. Trocar de motorista é decisão
    # explícita no painel de expedição, não efeito colateral de clique.
    if (
        expedicao.motorista_usuario_id
        and expedicao.motorista_usuario_id != usuario.pk
    ):
        dono_atual = _nome_usuario(expedicao.motorista_usuario)
        raise ExpedicaoErro(
            f'Este documento já está na rota de {dono_atual}. '
            'Para trocar de motorista, use o painel de expedição.'
        )
    expedicao.motorista_usuario = usuario
    expedicao.motorista_nome = _nome_usuario(usuario)[:120]
    expedicao.destino_tipo = destino
    expedicao.rota_data = data_rota
    if not expedicao.rota_ordem:
        expedicao.rota_ordem = _proxima_ordem(usuario, data_rota)
    expedicao.atualizado_por = _usuario_autenticado(usuario)
    expedicao.save()
    if not expedicao.itens.exists():
        try:
            carregar_itens_origem_expedicao(
                expedicao, origem='auto', usuario=usuario
            )
        except ExpedicaoErro:
            pass
    expedicao.refresh_from_db()
    return expedicao


@transaction.atomic
def conferir_carga(expedicao: Expedicao, *, usuario, itens_payload,
                   chave_registro: str = '', ocorrido_em=None,
                   feito_sem_internet: bool = False) -> dict:
    """Conferência do motorista na parada dele (carga ou coleta).

    Reenvio com a mesma chave não registra de novo; o horário é o do
    aparelho. Parada já encerrada no escritório: a conferência fica
    guardada no histórico para o gestor, sem mexer nos itens.
    """
    _garantir_dono_da_rota(expedicao, usuario)
    chave = _chave_limpa(chave_registro)
    repetido = _registro_repetido(chave, usuario)
    if repetido is not None:
        dados = repetido.dados or {}
        return {
            'conferidos': dados.get('conferidos', 0),
            'divergencias': dados.get('divergencias', 0),
            'registro': _info_registro(repetido, repetido=True),
        }
    momento = validar_horario_aparelho(ocorrido_em) or timezone.now()
    if expedicao.status in _STATUS_ENCERRADA and chave:
        divergencias = sum(
            1 for item in (itens_payload or [])
            if str(item.get('divergencia_motivo') or '').strip()
        )
        mensagem = _evento_conflito(
            expedicao, usuario=_usuario_autenticado(usuario),
            ocorrido_em=momento, feito_sem_internet=feito_sem_internet,
            o_que_fez=(
                f'Conferência de {len(itens_payload or [])} item(ns)'
                + (f', {divergencias} com divergência apontada.' if divergencias else '.')
            ),
            dados={'itens': itens_payload or []},
        )
        registro = _gravar_registro(
            chave=chave, usuario=usuario, expedicao=expedicao, tipo='conferir',
            ocorrido_em=momento, conflito=True, mensagem=mensagem,
            dados={'conferidos': 0, 'divergencias': divergencias},
        )
        return {
            'conferidos': 0, 'divergencias': divergencias,
            'registro': _info_registro(registro, conflito=True),
        }
    resultado = registrar_conferencia_motorista(
        expedicao,
        itens_payload,
        usuario=usuario,
        eh_coleta=destino_da_expedicao(expedicao) == DestinoExpedicao.FORNECEDOR,
        ocorrido_em=momento,
        feito_sem_internet=feito_sem_internet,
    )
    registro = _gravar_registro(
        chave=chave, usuario=usuario, expedicao=expedicao, tipo='conferir',
        ocorrido_em=momento, dados=dict(resultado),
    )
    return {**resultado, 'registro': _info_registro(registro)}


@transaction.atomic
def reordenar_rota(*, usuario, ids, empresas_ids=None,
                   chave_registro: str = '', ocorrido_em=None,
                   feito_sem_internet: bool = False) -> dict:
    """Ordem das paradas, inclusive a mexida sem internet."""
    from apps.core.rbac import usuario_eh_motorista

    chave = _chave_limpa(chave_registro)
    repetido = _registro_repetido(chave, usuario)
    if repetido is not None:
        return {
            'atualizadas': (repetido.dados or {}).get('atualizadas', 0),
            'registro': _info_registro(repetido, repetido=True),
        }
    momento = validar_horario_aparelho(ocorrido_em) or timezone.now()
    qs = Expedicao.objects.all()
    if empresas_ids is not None:
        qs = qs.filter(empresa_id__in=tuple(empresas_ids))
    if usuario_eh_motorista(usuario) and not usuario.is_superuser:
        qs = qs.filter(motorista_usuario=usuario)
    atualizadas = 0
    for ordem, pk in enumerate(ids, start=1):
        atualizadas += qs.filter(pk=pk).update(rota_ordem=ordem)
    registro = _gravar_registro(
        chave=chave, usuario=usuario, expedicao=None, tipo='reordenar',
        ocorrido_em=momento, dados={'atualizadas': atualizadas, 'ids': list(ids)},
    )
    return {'atualizadas': atualizadas, 'registro': _info_registro(registro)}


# ---------------------------------------------------------------------------
# Pedágios, combustível e quilometragem (27/12/2026, ampliação do Bruno)
# Mesma fila do aparelho: chave única, horário real, reenvio não duplica.
# Registrado e visível para o gestor — NÃO gera título a pagar automático
# (integração com o financeiro depende de decisão do Bruno).
# ---------------------------------------------------------------------------

def _decimal_positivo(valor, rotulo: str, *, permitir_zero=False) -> Decimal:
    try:
        numero = Decimal(str(valor).replace(',', '.'))
    except (InvalidOperation, ValueError, AttributeError) as exc:
        raise ExpedicaoErro(f'Informe {rotulo}.') from exc
    if numero < 0 or (numero == 0 and not permitir_zero):
        raise ExpedicaoErro(f'{rotulo.capitalize()} precisa ser maior que zero.')
    return numero


def _expedicao_vinculada(expedicao_id, usuario, empresas_ids):
    if expedicao_id in (None, ''):
        return None
    try:
        pk = int(expedicao_id)
    except (TypeError, ValueError):
        return None
    qs = Expedicao.objects.filter(pk=pk)
    if empresas_ids is not None:
        qs = qs.filter(empresa_id__in=tuple(empresas_ids))
    expedicao = qs.first()
    if expedicao is None:
        raise ExpedicaoErro('Parada vinculada não encontrada.')
    _garantir_dono_da_rota(expedicao, usuario)
    return expedicao


def _base_despesa(*, usuario, dados, empresas_ids, tipo):
    chave = _chave_limpa(dados.get('chave_registro'))
    repetido = _registro_repetido(chave, usuario)
    momento = validar_horario_aparelho(
        dados.get('registrado_em') or dados.get('ocorrido_em')
    ) or timezone.now()
    bruto_data = str(dados.get('rota_data') or '').strip()
    from django.utils.dateparse import parse_date as _parse_date

    rota_data = _parse_date(bruto_data) if bruto_data else timezone.localdate(momento)
    if rota_data is None:
        raise ExpedicaoErro('Data da rota inválida.')
    expedicao = _expedicao_vinculada(
        dados.get('expedicao_id') or dados.get('parada_id'), usuario, empresas_ids,
    )
    empresa_id = (
        expedicao.empresa_id if expedicao
        else (tuple(empresas_ids)[0] if empresas_ids else None)
    )
    placa = str(dados.get('placa') or '').strip().upper()[:16]
    if not placa and expedicao is not None:
        placa = (expedicao.placa_veiculo or '').strip().upper()[:16]
    return {
        'chave': chave,
        'repetido': repetido,
        'momento': momento,
        'campos': {
            'empresa_id': empresa_id,
            'motorista': usuario,
            'expedicao': expedicao,
            'rota_data': rota_data,
            'placa': placa,
            'ocorrido_em': momento,
            'chave_registro': chave or None,
            'feito_sem_internet': bool(dados.get('feito_sem_internet')),
            'observacao': str(dados.get('observacao') or '').strip()[:255],
        },
    }


def _finalizar_despesa(registro, *, usuario, tipo, momento, chave):
    gravado = _gravar_registro(
        chave=chave, usuario=usuario, expedicao=registro.expedicao,
        tipo=tipo, ocorrido_em=momento, dados={'registro_id': registro.pk},
    )
    registro.registro_info = _info_registro(gravado)
    return registro


def _repetido_despesa(modelo, repetido):
    if repetido is None:
        return None
    registro_id = (repetido.dados or {}).get('registro_id')
    registro = modelo.objects.filter(pk=registro_id).first() if registro_id else None
    if registro is None and repetido.chave:
        registro = modelo.objects.filter(chave_registro=repetido.chave).first()
    if registro is not None:
        registro.registro_info = _info_registro(repetido, repetido=True)
    return registro


@transaction.atomic
def registrar_pedagio(*, usuario, dados, comprovante=None, empresas_ids=None):
    base = _base_despesa(usuario=usuario, dados=dados, empresas_ids=empresas_ids, tipo='pedagio')
    repetido = _repetido_despesa(PedagioRota, base['repetido'])
    if repetido is not None:
        return repetido
    _validar_imagem(comprovante, 'Foto do comprovante') if comprovante else None
    forma = str(dados.get('forma_pagamento') or 'TAG').strip().upper()
    if forma not in FormaPagamentoRota.values:
        raise ExpedicaoErro('Forma de pagamento do pedágio inválida.')
    pedagio = PedagioRota.objects.create(
        **base['campos'],
        valor=_decimal_positivo(dados.get('valor'), 'o valor do pedágio'),
        praca_local=str(dados.get('praca_local') or dados.get('local') or '').strip()[:160],
        forma_pagamento=forma,
        comprovante=comprovante,
    )
    return _finalizar_despesa(
        pedagio, usuario=usuario, tipo='pedagio',
        momento=base['momento'], chave=base['chave'],
    )


@transaction.atomic
def registrar_abastecimento(*, usuario, dados, comprovante=None, empresas_ids=None):
    base = _base_despesa(usuario=usuario, dados=dados, empresas_ids=empresas_ids, tipo='abastecimento')
    repetido = _repetido_despesa(AbastecimentoRota, base['repetido'])
    if repetido is not None:
        return repetido
    _validar_imagem(comprovante, 'Foto da nota') if comprovante else None
    valor = _decimal_positivo(dados.get('valor_total') or dados.get('valor'), 'o valor do abastecimento')
    litros = _decimal_positivo(dados.get('litros'), 'os litros abastecidos')
    preco_bruto = dados.get('preco_litro')
    preco = (
        _decimal_positivo(preco_bruto, 'o preço por litro')
        if preco_bruto not in (None, '')
        else (valor / litros).quantize(Decimal('0.001'))
    )
    tipo_combustivel = str(dados.get('tipo_combustivel') or 'DIESEL').strip().upper()
    if tipo_combustivel not in TipoCombustivel.values:
        raise ExpedicaoErro('Tipo de combustível inválido.')
    forma = str(dados.get('forma_pagamento') or 'CARTAO').strip().upper()
    if forma not in FormaPagamentoRota.values:
        raise ExpedicaoErro('Forma de pagamento do abastecimento inválida.')
    odometro = dados.get('odometro_km')
    abastecimento = AbastecimentoRota.objects.create(
        **base['campos'],
        valor_total=valor,
        litros=litros,
        preco_litro=preco,
        tipo_combustivel=tipo_combustivel,
        posto=str(dados.get('posto') or '').strip()[:160],
        odometro_km=(
            _decimal_positivo(odometro, 'o odômetro', permitir_zero=True)
            if odometro not in (None, '') else None
        ),
        forma_pagamento=forma,
        comprovante=comprovante,
    )
    return _finalizar_despesa(
        abastecimento, usuario=usuario, tipo='abastecimento',
        momento=base['momento'], chave=base['chave'],
    )


@transaction.atomic
def registrar_quilometragem(*, usuario, dados, empresas_ids=None):
    base = _base_despesa(usuario=usuario, dados=dados, empresas_ids=empresas_ids, tipo='quilometragem')
    repetido = _repetido_despesa(QuilometragemRota, base['repetido'])
    if repetido is not None:
        return repetido
    momento_tipo = str(dados.get('momento') or '').strip().upper()
    if momento_tipo not in QuilometragemRota.Momento.values:
        raise ExpedicaoErro('Informe se é o km ao sair ou ao voltar.')
    km = _decimal_positivo(dados.get('km'), 'a quilometragem', permitir_zero=True)
    confirmado = dados.get('confirmar_diferente') is True or str(
        dados.get('confirmar_diferente') or ''
    ).lower() in ('1', 'true', 'sim')
    campos = base['campos']
    if momento_tipo == QuilometragemRota.Momento.FIM and not confirmado:
        inicio = (
            QuilometragemRota.objects.filter(
                motorista=usuario, rota_data=campos['rota_data'],
                momento=QuilometragemRota.Momento.INICIO,
            )
            .filter(placa=campos['placa']) if campos['placa'] else
            QuilometragemRota.objects.filter(
                motorista=usuario, rota_data=campos['rota_data'],
                momento=QuilometragemRota.Momento.INICIO,
            )
        ).order_by('-ocorrido_em', '-id').first()
        if inicio is not None and km < inicio.km:
            raise ExpedicaoErro(
                f'O km ao voltar ({km}) está menor que o km ao sair '
                f'({inicio.km}). Confira o odômetro e corrija, ou '
                'confirme que está certo mesmo assim.'
            )
    registro = QuilometragemRota.objects.create(
        **campos, momento=momento_tipo, km=km,
        confirmado_diferente=confirmado,
    )
    return _finalizar_despesa(
        registro, usuario=usuario, tipo='quilometragem',
        momento=base['momento'], chave=base['chave'],
    )


def _item_despesa(registro, tipo: str) -> dict:
    expedicao = registro.expedicao
    item = {
        'id': registro.pk,
        'tipo': tipo,
        'motorista_id': registro.motorista_id,
        'motorista_nome': _nome_usuario(registro.motorista),
        'empresa_id': registro.empresa_id,
        'placa': registro.placa,
        'rota_data': registro.rota_data.isoformat(),
        'ocorrido_em': registro.ocorrido_em.isoformat(),
        'feito_sem_internet': registro.feito_sem_internet,
        'observacao': registro.observacao,
        'expedicao_id': registro.expedicao_id,
        'parada_destino': (
            parada_da_rota(expedicao)['destino_nome'] if expedicao else ''
        ),
        'tem_comprovante': bool(getattr(registro, 'comprovante', None)),
    }
    if tipo == 'pedagio':
        item.update({
            'valor': str(registro.valor),
            'praca_local': registro.praca_local,
            'forma_pagamento': registro.forma_pagamento,
            'forma_pagamento_label': registro.get_forma_pagamento_display(),
        })
    elif tipo == 'abastecimento':
        item.update({
            'valor': str(registro.valor_total),
            'litros': str(registro.litros),
            'preco_litro': str(registro.preco_litro) if registro.preco_litro is not None else None,
            'tipo_combustivel': registro.tipo_combustivel,
            'tipo_combustivel_label': registro.get_tipo_combustivel_display(),
            'posto': registro.posto,
            'odometro_km': str(registro.odometro_km) if registro.odometro_km is not None else None,
            'forma_pagamento': registro.forma_pagamento,
            'forma_pagamento_label': registro.get_forma_pagamento_display(),
        })
    else:
        item.update({
            'momento': registro.momento,
            'momento_label': registro.get_momento_display(),
            'km': str(registro.km),
            'confirmado_diferente': registro.confirmado_diferente,
        })
    return item


def despesas_da_rota(*, usuario, empresas_ids=None, data_inicio=None,
                     data_fim=None, motorista_id=None, placa='', tipo='') -> dict:
    """Pedágios, abastecimentos e quilometragem, com totais.

    Motorista vê só os próprios; gestor filtra por motorista, veículo
    (placa) e período, dentro das empresas do escopo dele.
    """
    from django.db.models import Sum

    from apps.core.rbac import usuario_eh_motorista

    eh_motorista = usuario_eh_motorista(usuario) and not usuario.is_superuser

    def filtrar(qs):
        if empresas_ids is not None:
            qs = qs.filter(empresa_id__in=tuple(empresas_ids))
        if eh_motorista:
            qs = qs.filter(motorista=usuario)
        elif motorista_id:
            qs = qs.filter(motorista_id=motorista_id)
        if data_inicio:
            qs = qs.filter(rota_data__gte=data_inicio)
        if data_fim:
            qs = qs.filter(rota_data__lte=data_fim)
        if placa:
            qs = qs.filter(placa__icontains=placa.strip())
        return qs.select_related('motorista', 'expedicao', 'expedicao__cliente',
                                 'expedicao__fornecedor', 'expedicao__transportadora')

    pedagios = filtrar(PedagioRota.objects.all())
    abastecimentos = filtrar(AbastecimentoRota.objects.all())
    quilometragens = filtrar(QuilometragemRota.objects.all())

    # Km rodados por dia/motorista/placa: último km ao voltar menos o
    # último km ao sair daquele dia.
    km_por_chave: dict = {}
    for registro in quilometragens.order_by('ocorrido_em', 'id'):
        chave = (registro.rota_data, registro.motorista_id, registro.placa)
        km_por_chave.setdefault(chave, {})[registro.momento] = registro
    km_rodados = []
    for (data_rota, motorista_pk, placa_km), momentos in sorted(km_por_chave.items()):
        inicio = momentos.get(QuilometragemRota.Momento.INICIO)
        fim = momentos.get(QuilometragemRota.Momento.FIM)
        rodados = None
        if inicio is not None and fim is not None and fim.km >= inicio.km:
            rodados = str(fim.km - inicio.km)
        km_rodados.append({
            'rota_data': data_rota.isoformat(),
            'motorista_id': motorista_pk,
            'motorista_nome': _nome_usuario((fim or inicio).motorista),
            'placa': placa_km,
            'km_inicio': str(inicio.km) if inicio else None,
            'km_fim': str(fim.km) if fim else None,
            'km_rodados': rodados,
            'conferir': bool(inicio and fim and fim.km < inicio.km),
        })

    return {
        'eh_motorista': eh_motorista,
        'pedagios': (
            [_item_despesa(p, 'pedagio') for p in pedagios[:300]]
            if tipo in ('', 'pedagio') else []
        ),
        'abastecimentos': (
            [_item_despesa(a, 'abastecimento') for a in abastecimentos[:300]]
            if tipo in ('', 'abastecimento') else []
        ),
        'quilometragens': (
            [_item_despesa(q, 'quilometragem') for q in quilometragens[:300]]
            if tipo in ('', 'quilometragem') else []
        ),
        'km_rodados': km_rodados,
        'totais': {
            'pedagios_valor': str(pedagios.aggregate(t=Sum('valor'))['t'] or Decimal('0')),
            'pedagios_qtd': pedagios.count(),
            'abastecimentos_valor': str(
                abastecimentos.aggregate(t=Sum('valor_total'))['t'] or Decimal('0')
            ),
            'abastecimentos_qtd': abastecimentos.count(),
            'litros': str(abastecimentos.aggregate(t=Sum('litros'))['t'] or Decimal('0')),
            'km_rodados_total': str(sum(
                (Decimal(item['km_rodados']) for item in km_rodados if item['km_rodados']),
                Decimal('0'),
            )),
        },
    }
