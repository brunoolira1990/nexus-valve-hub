from datetime import datetime, time, timedelta
from functools import reduce
from operator import or_

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.auditoria.escopo import MODELOS_AUDITADOS, entidade_auditada_permitida
from apps.auditoria.models import RegistroAuditoria
from apps.auditoria.permissions import PodeVisualizarAuditoria
from apps.auditoria.serializers import (
    EventoAuditoriaSerializer,
    RegistroAuditoriaSerializer,
    enriquecedor_para,
)


class AuditoriaHistoricoPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


def _qs_no_escopo(request=None):
    """Somente entidades de MODELOS_AUDITADOS (escopo.py) entram na leitura central.

    Multiempresa total: com empresa ativa explícita, só eventos dela (e os
    sem empresa, de cadastro compartilhado); usuário restrito nunca vê
    evento de empresa proibida.
    """
    condicao = reduce(
        or_,
        (Q(app_label=app, model_name=model) for app, model in MODELOS_AUDITADOS),
        Q(pk__in=[]),
    )
    qs = RegistroAuditoria.objects.filter(condicao).select_related('ator', 'empresa')
    if request is not None:
        from apps.core.empresa_escopo import resolver_empresa_ativa, tem_contexto_empresa
        from apps.core.rbac import empresas_permitidas_ids

        permitidas = empresas_permitidas_ids(request.user)
        empresa = resolver_empresa_ativa(request, request.user)
        if tem_contexto_empresa(request) and empresa is not None:
            qs = qs.filter(Q(empresa_id=empresa.pk) | Q(empresa__isnull=True))
        elif permitidas is not None:
            qs = qs.filter(Q(empresa_id__in=permitidas) | Q(empresa__isnull=True))
    return qs


def _parse_periodo(valor: str, *, fim: bool):
    """Aceita data (AAAA-MM-DD) ou datetime ISO; data de fim cobre o dia inteiro."""
    texto = (valor or '').strip()
    if not texto:
        return None
    momento = parse_datetime(texto)
    if momento is not None:
        if timezone.is_naive(momento):
            momento = timezone.make_aware(momento)
        return momento
    dia = parse_date(texto)
    if dia is None:
        raise ValueError(texto)
    limite = datetime.combine(dia + timedelta(days=1) if fim else dia, time.min)
    return timezone.make_aware(limite)


class AuditoriaCapacidadeView(APIView):
    """Indica se o usuário autenticado pode ver histórico de auditoria."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        pode = bool(
            user.is_superuser or user.has_perm('auditoria.view_registroauditoria')
        )
        return Response({'pode_visualizar': pode})


class AuditoriaObjetoHistoricoView(APIView):
    """Histórico somente leitura de um objeto específico (Cliente/Produto)."""

    permission_classes = [IsAuthenticated, PodeVisualizarAuditoria]
    http_method_names = ['get', 'head', 'options']

    def get(self, request, app_label: str, model_name: str, object_id: int):
        chave = entidade_auditada_permitida(app_label, model_name)
        if chave is None:
            return Response(
                {'detail': 'Entidade não suportada para consulta de auditoria.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        qs = (
            RegistroAuditoria.objects.filter(
                app_label=chave[0],
                model_name=chave[1],
                object_id=object_id,
            )
            .select_related('ator')
            .order_by('-criado_em', '-id')
        )

        paginator = AuditoriaHistoricoPagination()
        page = list(paginator.paginate_queryset(qs, request, view=self))
        serializer = RegistroAuditoriaSerializer(
            page,
            many=True,
            context={'enriquecedor': enriquecedor_para(page)},
        )
        return paginator.get_paginated_response(serializer.data)


class AuditoriaFiltrosView(APIView):
    """Opções de filtro do módulo Auditoria, restritas ao escopo auditado."""

    permission_classes = [IsAuthenticated, PodeVisualizarAuditoria]
    http_method_names = ['get', 'head', 'options']

    def get(self, request):
        qs = _qs_no_escopo(request)
        modulos = sorted({app for app, _ in MODELOS_AUDITADOS})
        entidades = [
            {'app_label': app, 'model_name': model}
            for app, model in sorted(MODELOS_AUDITADOS)
        ]
        acoes = sorted(
            qs.exclude(acao='').values_list('acao', flat=True).distinct()
        )
        usuarios = [
            {
                'id': ator.pk,
                'nome': (ator.get_full_name() or '').strip() or ator.get_username(),
            }
            for ator in {
                registro.ator
                for registro in qs.exclude(ator__isnull=True).only('ator', 'empresa')
            }
            if ator is not None
        ]
        usuarios.sort(key=lambda item: item['nome'].lower())
        return Response(
            {
                'modulos': modulos,
                'entidades': entidades,
                'acoes': acoes,
                'operacoes': [valor for valor, _ in RegistroAuditoria.Operacao.choices],
                'usuarios': usuarios,
            }
        )


class AuditoriaEventosView(APIView):
    """Lista central de eventos (somente leitura), com filtros do módulo Auditoria.

    Filtros: ``modulo`` (app_label), ``entidade`` (model_name), ``acao``,
    ``operacao`` (CREATE/UPDATE), ``usuario`` (id do ator), ``object_id``,
    ``inicio``/``fim`` (data ou datetime ISO). Entidade/módulo fora de
    MODELOS_AUDITADOS e valores inválidos respondem 400 — nunca vazam
    registros fora do escopo. O mascaramento de campos sensíveis já vem da
    escrita (politicas.py); a leitura não desmascara nada.
    """

    permission_classes = [IsAuthenticated, PodeVisualizarAuditoria]
    http_method_names = ['get', 'head', 'options']

    def get(self, request):
        params = request.query_params
        qs = _qs_no_escopo(request)

        modulo = (params.get('modulo') or '').strip().lower()
        entidade = (params.get('entidade') or '').strip().lower()
        if modulo and modulo not in {app for app, _ in MODELOS_AUDITADOS}:
            return Response(
                {'detail': 'Módulo fora do escopo de auditoria.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if entidade:
            pares = {
                (app, model)
                for app, model in MODELOS_AUDITADOS
                if model == entidade and (not modulo or app == modulo)
            }
            if not pares:
                return Response(
                    {'detail': 'Entidade fora do escopo de auditoria.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(
                reduce(
                    or_,
                    (Q(app_label=app, model_name=model) for app, model in pares),
                    Q(pk__in=[]),
                )
            )
        elif modulo:
            qs = qs.filter(app_label=modulo)

        acao = (params.get('acao') or '').strip()
        if acao:
            qs = qs.filter(acao=acao)

        operacao = (params.get('operacao') or '').strip().upper()
        if operacao:
            if operacao not in RegistroAuditoria.Operacao.values:
                return Response(
                    {'detail': 'Operação inválida para auditoria.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(operacao=operacao)

        for campo, destino in (('usuario', 'ator_id'), ('object_id', 'object_id')):
            bruto = (params.get(campo) or '').strip()
            if bruto:
                try:
                    valor = int(bruto)
                except ValueError:
                    return Response(
                        {'detail': f'Filtro {campo} deve ser numérico.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                qs = qs.filter(**{destino: valor})

        try:
            inicio = _parse_periodo(params.get('inicio') or '', fim=False)
            fim = _parse_periodo(params.get('fim') or '', fim=True)
        except ValueError:
            return Response(
                {'detail': 'Período inválido; use AAAA-MM-DD ou datetime ISO.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if inicio is not None:
            qs = qs.filter(criado_em__gte=inicio)
        if fim is not None:
            # Data pura de fim vira o início do dia seguinte (exclusivo);
            # datetime de fim também é tratado como limite exclusivo.
            qs = qs.filter(criado_em__lt=fim)

        qs = qs.order_by('-criado_em', '-id')
        paginator = AuditoriaHistoricoPagination()
        page = list(paginator.paginate_queryset(qs, request, view=self))
        # Sem enriquecedor compartilhado: a página mistura entidades e o
        # serializer resolve FK/enum por registro (app/model do próprio evento).
        serializer = EventoAuditoriaSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AuditoriaEventoDetalheView(APIView):
    """Detalhe de um evento da auditoria central (antes/depois mascarado)."""

    permission_classes = [IsAuthenticated, PodeVisualizarAuditoria]
    http_method_names = ['get', 'head', 'options']

    def get(self, request, evento_id: int):
        registro = _qs_no_escopo(request).filter(pk=evento_id).first()
        if registro is None:
            return Response(
                {'detail': 'Evento de auditoria não encontrado.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(EventoAuditoriaSerializer(registro).data)
