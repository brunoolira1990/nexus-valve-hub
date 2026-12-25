"""Endpoint da consulta em linguagem natural (somente leitura).

``GET /api/consulta-natural/?pergunta=...`` — GET de propósito: é uma
consulta, então o papel ``visualizador`` (somente leitura no RBAC)
também pode perguntar. Sem ``pergunta``, devolve só as sugestões dos
módulos que o usuário pode ver (a tela carrega daqui).

Permissões: autenticado + ``RbacPermission`` (empresa do header/query
sem vínculo = 403). O módulo é conferido por intenção, porque cada
pergunta pertence a um módulo diferente: sem o módulo, 403 — e a
intenção nem aparece nas sugestões.
"""

from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.consulta_natural import (
    descricao_escopo,
    identificar_intencao,
    ids_escopo,
    responder,
    sugestoes_para,
)
from apps.core.rbac import RbacPermission, modulos_do_usuario

TAMANHO_MAXIMO_PERGUNTA = 300


class ConsultaNaturalView(APIView):
    permission_classes = [IsAuthenticated, RbacPermission]
    # Sem módulo único: a conferência é por intenção (ver get()).
    rbac_modulo = None

    def get(self, request):
        pergunta = (request.query_params.get('pergunta') or '').strip()
        if len(pergunta) > TAMANHO_MAXIMO_PERGUNTA:
            return Response(
                {'detail': f'Pergunta muito longa (máximo {TAMANHO_MAXIMO_PERGUNTA} caracteres).'},
                status=400,
            )
        if not pergunta:
            ids = ids_escopo(request, request.user)
            return Response({
                'reconhecida': None,
                'pergunta': '',
                'escopo': {
                    'descricao': descricao_escopo(request, request.user, ids),
                    'empresa_ids': ids,
                },
                'sugestoes': sugestoes_para(request.user),
            })

        intencao = identificar_intencao(pergunta)
        if intencao is not None:
            modulos = set(modulos_do_usuario(request.user))
            if not modulos.intersection(intencao.modulos):
                return Response(
                    {
                        'detail': 'Você não tem permissão para consultar este assunto.',
                        'intencao': intencao.id,
                    },
                    status=403,
                )

        resultado = responder(pergunta, request, request.user)
        resultado['pergunta'] = pergunta
        return Response(resultado)
