"""Melhor rota do motorista (pedido do Bruno, 27/12/2026).

"Quando adicionar as rotas do motorista, aquele dia tem que colocar no
Maps todas, colocar a melhor rota pelo endereço a partir da saída e a
chegada de volta para a empresa."

Desenho sem custo e sem chave paga:

- Cada endereço é localizado UMA vez no mapa aberto gratuito
  (OpenStreetMap/Nominatim, uso moderado: no máximo 1 consulta por
  segundo, só quando o motorista/gestor toca em "Ordenar pela melhor
  rota") e a coordenada fica guardada em ``CoordenadaEndereco``.
  Nas próximas vezes — inclusive sem internet no aparelho — a
  ordenação usa a coordenada guardada.
- O mapa aberto nem sempre conhece a rua (ex.: rua pequena em
  Itaquera). Cascata honesta: endereço completo -> centro do bairro
  -> estimativa pela faixa de CEP/cidade. A fonte vai junto na
  resposta e a tela avisa quando a ordem é aproximada. A navegação no
  Google Maps usa o endereço escrito completo, que é preciso; a
  coordenada serve só para decidir a ORDEM das paradas.
- Ordenação: vizinho mais próximo saindo da empresa + melhoria 2-opt,
  fechando o giro de volta à empresa. A mesma conta roda no aparelho
  (``frontend/src/lib/melhorRota.ts``) para funcionar sem internet;
  aqui ela também existe para conferir/testar e devolver o km
  estimado antes/depois.
- Km estimado = distância em linha reta entre os pontos x 1,3
  (fator aproximado de rua). É estimativa para comparar ordens, não
  promessa de hodômetro — a tela diz "cerca de".
- Parada sem endereço completo (sem rua/cidade) nunca trava a rota:
  fica no fim da ordem sugerida com o aviso "sem endereço completo
  para ordenar" e fora do link do mapa.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from apps.expedicao.models import CoordenadaEndereco, Expedicao, StatusExpedicao
from apps.expedicao.services.expedicao_service import ExpedicaoErro

FATOR_RUA = 1.3
_STATUS_CONCLUIDA = (
    StatusExpedicao.ENTREGUE_CLIENTE,
    StatusExpedicao.ENTREGUE_TRANSPORTADORA,
    StatusExpedicao.RETIRADO_FORNECEDOR,
    StatusExpedicao.CANCELADO,
)

# Centros aproximados para a estimativa quando o mapa não conhece nem a
# rua nem o bairro. São Paulo capital por faixa de CEP (2 primeiros
# dígitos) e cidades da Grande SP mais comuns na rota. Coordenada
# aproximada de propósito: serve para ordenar, não para navegar.
_ESTIMATIVA_CEP_SP = {
    '01': (-23.5505, -46.6333),  # centro
    '02': (-23.4900, -46.6200),  # zona norte
    '03': (-23.5400, -46.5400),  # zona leste (Tatuapé/Mooca)
    '04': (-23.6400, -46.6600),  # zona sul
    '05': (-23.5500, -46.7200),  # zona oeste
    '06': (-23.5300, -46.7600),  # oeste/noroeste (Pirituba/Osasco divisa)
    '07': (-23.4600, -46.5600),  # Guarulhos e norte
    '08': (-23.5400, -46.4600),  # leste extremo (Itaquera/São Miguel)
    '09': (-23.6700, -46.5600),  # ABC
}
_ESTIMATIVA_CIDADE = {
    'sao paulo': (-23.5505, -46.6333),
    'guarulhos': (-23.4538, -46.5333),
    'osasco': (-23.5329, -46.7918),
    'santo andre': (-23.6739, -46.5433),
    'sao bernardo do campo': (-23.6910, -46.5550),
    'sao caetano do sul': (-23.6229, -46.5548),
    'maua': (-23.6677, -46.4613),
    'diadema': (-23.6863, -46.6228),
    'barueri': (-23.5105, -46.8761),
    'cotia': (-23.6030, -46.9194),
    'taboao da serra': (-23.6019, -46.7853),
    'embu das artes': (-23.6486, -46.8522),
    'itaquaquecetuba': (-23.4864, -46.3483),
    'suzano': (-23.5425, -46.3108),
    'mogi das cruzes': (-23.5236, -46.1883),
    'poa': (-23.5286, -46.3453),
    'ferraz de vasconcelos': (-23.5413, -46.3689),
    'aruja': (-23.3964, -46.3218),
    'santana de parnaiba': (-23.4444, -46.9180),
    'carapicuiba': (-23.5226, -46.8359),
    'jandira': (-23.5275, -46.9028),
    'itapevi': (-23.5489, -46.9344),
    'cajamar': (-23.3556, -46.8764),
    'ribeirao pires': (-23.7106, -46.4136),
    'rio grande da serra': (-23.7447, -46.3978),
}


def _sem_acento(texto: str) -> str:
    bruto = unicodedata.normalize('NFKD', texto or '')
    return ''.join(c for c in bruto if not unicodedata.combining(c)).lower().strip()


def chave_endereco(endereco: str) -> str:
    normalizado = re.sub(r'\s+', ' ', _sem_acento(endereco))
    return hashlib.sha256(normalizado.encode('utf-8')).hexdigest()


def endereco_texto(obj) -> dict:
    """Endereço de Empresa/Cliente/Fornecedor/Transportadora em texto."""
    if obj is None:
        return {
            'nome': '', 'endereco': '', 'endereco_completo': False,
            'bairro': '', 'cidade': '', 'uf': '', 'cep': '',
        }
    partes = [
        getattr(obj, 'logradouro', ''), getattr(obj, 'numero', ''),
        getattr(obj, 'complemento', ''), getattr(obj, 'bairro', ''),
    ]
    cidade_uf = '/'.join(
        x for x in [getattr(obj, 'cidade', ''), getattr(obj, 'uf', '')] if x
    )
    texto = ', '.join(str(x) for x in partes if x)
    if cidade_uf:
        texto = f'{texto} - {cidade_uf}' if texto else cidade_uf
    cep = getattr(obj, 'cep', '') or ''
    if cep:
        texto = f'{texto} - CEP {cep}' if texto else f'CEP {cep}'
    return {
        'nome': (
            getattr(obj, 'nome_fantasia', '')
            or getattr(obj, 'razao_social', '')
        ),
        'endereco': texto,
        'endereco_completo': bool(
            getattr(obj, 'logradouro', '') and getattr(obj, 'cidade', '')
        ),
        'bairro': getattr(obj, 'bairro', '') or '',
        'cidade': getattr(obj, 'cidade', '') or '',
        'uf': getattr(obj, 'uf', '') or '',
        'cep': cep,
    }


def coordenada_guardada(endereco: str) -> dict | None:
    """Coordenada já guardada, sem ir à internet (None se não houver)."""
    if not endereco:
        return None
    linha = CoordenadaEndereco.objects.filter(
        chave=chave_endereco(endereco),
    ).first()
    if linha is None or linha.latitude is None or linha.longitude is None:
        return None
    return {
        'latitude': str(linha.latitude),
        'longitude': str(linha.longitude),
        'fonte': linha.fonte,
    }


def _estimativa(info: dict) -> tuple[float, float] | None:
    cep_digitos = re.sub(r'\D', '', info.get('cep') or '')
    cidade = _sem_acento(info.get('cidade') or '')
    if cidade == 'sao paulo' and len(cep_digitos) >= 2:
        achou = _ESTIMATIVA_CEP_SP.get(cep_digitos[:2])
        if achou:
            return achou
    if cidade in _ESTIMATIVA_CIDADE:
        return _ESTIMATIVA_CIDADE[cidade]
    if len(cep_digitos) >= 2 and cep_digitos[:2] in _ESTIMATIVA_CEP_SP:
        return _ESTIMATIVA_CEP_SP[cep_digitos[:2]]
    return None


_ultima_consulta_mapa = 0.0


def _consultar_mapa(consulta: str) -> tuple[float, float] | None:
    """Uma consulta ao mapa aberto gratuito (no máximo 1 por segundo).

    Devolve None em qualquer falha — ordenar nunca pode travar por
    causa do serviço de mapa. ``MOTORISTA_LOCALIZAR_ENDERECOS=off``
    desliga a consulta (testes e emergência).
    """
    global _ultima_consulta_mapa
    if os.environ.get('MOTORISTA_LOCALIZAR_ENDERECOS', '').lower() == 'off':
        return None
    espera = 1.05 - (time.monotonic() - _ultima_consulta_mapa)
    if espera > 0:
        time.sleep(espera)
    _ultima_consulta_mapa = time.monotonic()
    url = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode(
        {'q': consulta, 'format': 'jsonv2', 'limit': 1, 'countrycodes': 'br'},
    )
    pedido = urllib.request.Request(url, headers={
        'User-Agent': 'NexusERP-RotaMotorista/1.0 (nexusvalvulas.com.br)',
        'Accept-Language': 'pt-BR',
    })
    try:
        with urllib.request.urlopen(pedido, timeout=5) as resposta:
            dados = json.loads(resposta.read().decode('utf-8'))
    except Exception:
        return None
    if not dados:
        return None
    try:
        lat, lng = float(dados[0]['lat']), float(dados[0]['lon'])
    except (KeyError, TypeError, ValueError):
        return None
    # Brasil, caixa larga: resultado fora disso é homônimo errado.
    if not (-34 <= lat <= 6 and -74 <= lng <= -34):
        return None
    return lat, lng


def localizar_endereco(info: dict, *, ir_a_internet: bool = True) -> dict | None:
    """Coordenada do endereço: guardada, mapa, bairro ou estimativa.

    Guarda o resultado (inclusive "não achou", para não perguntar de
    novo por 7 dias; estimativa pode ser melhorada numa próxima vez
    com internet). Sem endereço completo devolve None.
    """
    endereco = (info.get('endereco') or '').strip()
    if not endereco or not info.get('endereco_completo'):
        return None
    chave = chave_endereco(endereco)
    linha = CoordenadaEndereco.objects.filter(chave=chave).first()
    if linha is not None and linha.latitude is not None:
        if linha.fonte != CoordenadaEndereco.Fonte.ESTIMATIVA or not ir_a_internet:
            return {
                'latitude': str(linha.latitude),
                'longitude': str(linha.longitude),
                'fonte': linha.fonte,
            }
    if (
        linha is not None and linha.latitude is None
        and linha.atualizado_em > timezone.now() - timedelta(days=7)
    ):
        return None
    if not ir_a_internet:
        return None

    achou = _consultar_mapa(endereco)
    fonte = CoordenadaEndereco.Fonte.ENDERECO
    if achou is None and info.get('bairro') and info.get('cidade'):
        consulta_bairro = ', '.join(
            x for x in [info['bairro'], info['cidade'], info.get('uf'), 'Brasil'] if x
        )
        achou = _consultar_mapa(consulta_bairro)
        fonte = CoordenadaEndereco.Fonte.BAIRRO
    if achou is None:
        achou = _estimativa(info)
        fonte = CoordenadaEndereco.Fonte.ESTIMATIVA
    if achou is None:
        CoordenadaEndereco.objects.update_or_create(
            chave=chave,
            defaults={'endereco': endereco[:512], 'latitude': None,
                      'longitude': None, 'fonte': ''},
        )
        return None
    lat = Decimal(str(round(achou[0], 7)))
    lng = Decimal(str(round(achou[1], 7)))
    # Estimativa guardada só é trocada por algo melhor, nunca piorada.
    if linha is not None and linha.latitude is not None and fonte == (
        CoordenadaEndereco.Fonte.ESTIMATIVA
    ):
        return {
            'latitude': str(linha.latitude),
            'longitude': str(linha.longitude),
            'fonte': linha.fonte,
        }
    CoordenadaEndereco.objects.update_or_create(
        chave=chave,
        defaults={'endereco': endereco[:512], 'latitude': lat,
                  'longitude': lng, 'fonte': fonte},
    )
    return {'latitude': str(lat), 'longitude': str(lng), 'fonte': fonte}


def empresa_saida_dict(empresa, *, ir_a_internet: bool = False) -> dict | None:
    """Empresa de onde a rota sai e para onde volta (cadastro dela)."""
    if empresa is None:
        return None
    info = endereco_texto(empresa)
    coord = (
        localizar_endereco(info, ir_a_internet=True)
        if ir_a_internet else coordenada_guardada(info['endereco'])
    )
    return {
        'id': empresa.pk,
        'nome': info['nome'],
        'endereco': info['endereco'],
        'endereco_completo': info['endereco_completo'],
        'bairro': info['bairro'],
        'cidade': info['cidade'],
        'uf': info['uf'],
        'cep': info['cep'],
        'latitude': (coord or {}).get('latitude', ''),
        'longitude': (coord or {}).get('longitude', ''),
        'fonte': (coord or {}).get('fonte', ''),
    }


def distancia_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    raio = 6371.0
    lat1, lng1 = math.radians(a[0]), math.radians(a[1])
    lat2, lng2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlng = lat2 - lat1, lng2 - lng1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2 * raio * math.asin(math.sqrt(h))


def km_do_giro(origem, pontos) -> float:
    """Km estimado saindo da empresa, passando nos pontos e voltando."""
    if not pontos:
        return 0.0
    caminho = [origem, *pontos, origem]
    total = sum(distancia_km(caminho[i], caminho[i + 1]) for i in range(len(caminho) - 1))
    return round(total * FATOR_RUA, 1)


def ordenar_pontos(origem, pontos):
    """Vizinho mais próximo + 2-opt. ``pontos`` = [(id, (lat, lng))].

    Devolve os ids na ordem sugerida. Giro fechado: começa e termina
    na empresa. Empate mantém a ordem atual (estável).
    """
    restantes = list(pontos)
    ordem = []
    atual = origem
    while restantes:
        proximo = min(
            restantes,
            key=lambda p: (distancia_km(atual, p[1]), pontos.index(p)),
        )
        ordem.append(proximo)
        restantes.remove(proximo)
        atual = proximo[1]

    def custo(seq):
        caminho = [origem, *[p[1] for p in seq], origem]
        return sum(
            distancia_km(caminho[i], caminho[i + 1])
            for i in range(len(caminho) - 1)
        )

    melhorou = True
    voltas = 0
    while melhorou and voltas < 50:
        melhorou = False
        voltas += 1
        for i in range(len(ordem) - 1):
            for j in range(i + 1, len(ordem)):
                candidata = ordem[:i] + list(reversed(ordem[i:j + 1])) + ordem[j + 1:]
                if custo(candidata) < custo(ordem) - 1e-9:
                    ordem = candidata
                    melhorou = True
    return [p[0] for p in ordem]


def preparar_melhor_rota(*, usuario, data_rota: date, empresas_ids=None,
                         motorista_id: int | None = None) -> dict:
    """Localiza os endereços da rota do dia e sugere a melhor ordem.

    Não muda a ordem sozinho: devolve antes/depois + km estimado para
    a tela mostrar e a pessoa confirmar ("Usar esta ordem"). A ordem
    manual continua valendo até a confirmação — inclusive ao adicionar
    parada nova, a tela só oferece reordenar, nunca reordena em
    silêncio por cima da ordem manual.
    """
    from apps.core.rbac import usuario_eh_motorista
    from apps.expedicao.services.motorista_service import (
        _STATUS_ROTA_ATIVA,
        destino_da_expedicao,
        parada_da_rota,
    )
    from apps.expedicao.models import DestinoExpedicao

    qs = (
        Expedicao.objects.select_related(
            'empresa', 'cliente', 'fornecedor', 'transportadora',
            'motorista_usuario', 'pedido_compra', 'pedido_venda', 'nfe_saida',
        )
        .prefetch_related('itens__conferido_por', 'itens__motorista_conferido_por')
        .filter(rota_data=data_rota, status__in=_STATUS_ROTA_ATIVA)
        .order_by('rota_ordem', 'id')
    )
    if empresas_ids is not None:
        qs = qs.filter(empresa_id__in=tuple(empresas_ids))
    if usuario_eh_motorista(usuario) and not usuario.is_superuser:
        qs = qs.filter(motorista_usuario=usuario)
    elif motorista_id:
        qs = qs.filter(motorista_usuario_id=motorista_id)
    expedicoes = list(qs)
    pendentes = [e for e in expedicoes if e.status not in _STATUS_CONCLUIDA]
    if len(pendentes) < 2:
        raise ExpedicaoErro(
            'A rota precisa de pelo menos 2 paradas pendentes para ordenar.'
        )
    donos = {e.motorista_usuario_id for e in pendentes}
    if len(donos) > 1 and not motorista_id:
        raise ExpedicaoErro(
            'Estas paradas são de motoristas diferentes. '
            'Escolha o motorista acima para ordenar a rota dele.'
        )
    empresas = {e.empresa_id: e.empresa for e in pendentes}
    if len(empresas) > 1:
        raise ExpedicaoErro(
            'Estas paradas são de empresas diferentes. '
            'Escolha uma empresa para ordenar a rota dela.'
        )
    empresa = next(iter(empresas.values()))
    saida = empresa_saida_dict(empresa, ir_a_internet=True)
    if not saida['endereco_completo']:
        raise ExpedicaoErro(
            f'Falta o endereço completo da empresa {saida["nome"] or ""} '
            'no cadastro para sair e voltar por ela. Complete rua e '
            'cidade em Cadastros > Empresas e tente de novo.'
        )
    if not saida['latitude']:
        raise ExpedicaoErro(
            'Não foi possível localizar o endereço da empresa no mapa. '
            'Confira rua, bairro, cidade e CEP no cadastro da empresa.'
        )
    origem = (float(saida['latitude']), float(saida['longitude']))

    paradas_info = []
    com_ponto = []
    sem_localizacao = []
    aproximada = saida['fonte'] != CoordenadaEndereco.Fonte.ENDERECO
    for expedicao in pendentes:
        destino = destino_da_expedicao(expedicao)
        alvo = {
            DestinoExpedicao.CLIENTE: expedicao.cliente,
            DestinoExpedicao.TRANSPORTADORA: expedicao.transportadora,
            DestinoExpedicao.FORNECEDOR: expedicao.fornecedor,
        }.get(destino)
        info = endereco_texto(alvo)
        coord = localizar_endereco(info, ir_a_internet=True)
        parada = parada_da_rota(expedicao)
        if coord:
            parada['destino_latitude'] = coord['latitude']
            parada['destino_longitude'] = coord['longitude']
            parada['fonte_localizacao'] = coord['fonte']
            com_ponto.append(
                (expedicao.pk, (float(coord['latitude']), float(coord['longitude'])))
            )
            if coord['fonte'] != CoordenadaEndereco.Fonte.ENDERECO:
                aproximada = True
        else:
            parada['fonte_localizacao'] = ''
            sem_localizacao.append(expedicao.pk)
        paradas_info.append(parada)

    ids_sugeridos = ordenar_pontos(origem, com_ponto) + sem_localizacao
    por_id = {p['id']: p for p in paradas_info}
    pontos_antes = [ponto for _id, ponto in com_ponto]
    mapa_ponto = dict(com_ponto)
    pontos_depois = [mapa_ponto[i] for i in ids_sugeridos if i in mapa_ponto]
    concluidas_ids = [e.pk for e in expedicoes if e.status in _STATUS_CONCLUIDA]
    avisos = []
    if sem_localizacao:
        nomes = ', '.join(
            por_id[i]['destino_nome'] or por_id[i]['codigo']
            for i in sem_localizacao
        )
        avisos.append(
            f'Sem endereço completo para ordenar: {nomes}. '
            'Fica no fim da ordem — confira o endereço no cadastro.'
        )
    if aproximada:
        avisos.append(
            'Ordem aproximada: algum endereço foi localizado pelo bairro '
            'ou pela faixa de CEP, porque o mapa não conhece a rua. '
            'No Google Maps o destino continua sendo o endereço completo.'
        )
    return {
        'ok': True,
        'empresa_saida': saida,
        'paradas': paradas_info,
        'ids_antes': [e.pk for e in pendentes],
        'ids_sugeridos': ids_sugeridos,
        'ids_ordem_completa': concluidas_ids + ids_sugeridos,
        'km_antes': km_do_giro(origem, pontos_antes),
        'km_depois': km_do_giro(origem, pontos_depois),
        'sem_localizacao': sem_localizacao,
        'avisos': avisos,
    }
