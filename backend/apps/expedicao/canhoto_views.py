"""Canhoto digital / comprovante de entrega (Onda 2, Módulo 5).

- Escopo de empresa (M1) + módulo estoque-logistica (M2) via mixin.
- Busca por NF-e, pedido, faturamento, cliente, recebedor e expedição.
- Vínculos herdados da expedição/NF-e/pedido quando não informados.
"""

from __future__ import annotations

import mimetypes

from django.db.models import Count, Q
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.expedicao.models import CanhotoEntrega, StatusCanhoto
from apps.expedicao.serializers import CanhotoEntregaSerializer
from nexus_erp.pagination import NexusPageNumberPagination


class CanhotoEntregaViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'estoque-logistica'
    empresa_campo = 'empresa'
    queryset = CanhotoEntrega.objects.select_related(
        'empresa', 'expedicao', 'cliente', 'pedido_venda',
        'faturamento', 'nfe_saida', 'registrado_por',
    ).all()
    serializer_class = CanhotoEntregaSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro in StatusCanhoto.values:
            qs = qs.filter(status=status_filtro)
        for chave, campo in (
            ('cliente', 'cliente_id'),
            ('pedido_venda', 'pedido_venda_id'),
            ('faturamento', 'faturamento_id'),
            ('nfe_saida', 'nfe_saida_id'),
            ('expedicao', 'expedicao_id'),
        ):
            valor = (params.get(chave) or '').strip()
            if valor.isdigit():
                qs = qs.filter(**{campo: int(valor)})
        busca = (params.get('search') or params.get('q') or '').strip()
        if busca:
            qs = qs.filter(
                Q(recebedor_nome__icontains=busca)
                | Q(recebedor_documento__icontains=busca)
                | Q(cliente__razao_social__icontains=busca)
                | Q(cliente__nome_fantasia__icontains=busca)
                | Q(pedido_venda__numero__icontains=busca)
                | Q(faturamento__numero_faturamento__icontains=busca)
                | Q(nfe_saida__numero__icontains=busca)
                | Q(expedicao__codigo__icontains=busca)
            )
        return qs.order_by('-criado_em', '-id')

    def _herdar_vinculos(self, serializer):
        dados = serializer.validated_data
        expedicao = dados.get('expedicao')
        if expedicao is not None:
            dados.setdefault('cliente', expedicao.cliente)
            dados.setdefault('pedido_venda', expedicao.pedido_venda)
            dados.setdefault('faturamento', expedicao.faturamento)
            dados.setdefault('nfe_saida', expedicao.nfe_saida)
        nfe = dados.get('nfe_saida')
        if nfe is not None:
            dados.setdefault('cliente', nfe.cliente)
            empresa_nfe = getattr(nfe, 'empresa_emitente', None)
            if empresa_nfe is not None:
                dados.setdefault('empresa', empresa_nfe)
        pedido = dados.get('pedido_venda')
        if pedido is not None:
            dados.setdefault('cliente', pedido.cliente)
            empresa_pedido = getattr(pedido, 'empresa_emitente', None)
            if empresa_pedido is not None:
                dados.setdefault('empresa', empresa_pedido)
        # Remove vínculos herdados vazios para não gravar FK nula à força.
        for chave in ('cliente', 'pedido_venda', 'faturamento', 'nfe_saida', 'empresa'):
            if dados.get(chave) is None:
                dados.pop(chave, None)

    def perform_create(self, serializer):
        self._herdar_vinculos(serializer)
        usuario = self.request.user if self.request.user.is_authenticated else None
        serializer.save(registrado_por=usuario)

    @action(detail=True, methods=['get'], url_path='arquivo')
    def arquivo(self, request, pk=None):
        canhoto = self.get_object()
        if not canhoto.arquivo or not canhoto.arquivo.name:
            return Response(
                {'ok': False, 'mensagem': 'Nenhum arquivo anexado a este canhoto.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            with canhoto.arquivo.open('rb') as fh:
                conteudo = fh.read()
        except OSError:
            return Response(
                {'ok': False, 'mensagem': 'Arquivo indisponível no armazenamento.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        nome = canhoto.arquivo.name.rsplit('/', 1)[-1]
        ctype, _ = mimetypes.guess_type(nome)
        resp = HttpResponse(conteudo, content_type=ctype or 'application/octet-stream')
        resp['Content-Disposition'] = f'inline; filename="{nome}"'
        return resp

    def _servir_arquivo(self, campo, rotulo):
        canhoto = self.get_object()
        arquivo = getattr(canhoto, campo)
        if not arquivo or not arquivo.name:
            return Response(
                {'ok': False, 'mensagem': f'Nenhum(a) {rotulo} neste canhoto.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            with arquivo.open('rb') as fh:
                conteudo = fh.read()
        except OSError:
            return Response(
                {'ok': False, 'mensagem': 'Arquivo indisponível no armazenamento.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        nome = arquivo.name.rsplit('/', 1)[-1]
        ctype, _ = mimetypes.guess_type(nome)
        resp = HttpResponse(conteudo, content_type=ctype or 'application/octet-stream')
        resp['Content-Disposition'] = f'inline; filename="{nome}"'
        return resp

    @action(detail=True, methods=['get'], url_path='assinatura')
    def assinatura(self, request, pk=None):
        return self._servir_arquivo('assinatura', 'assinatura')

    @action(detail=True, methods=['get'], url_path='foto')
    def foto(self, request, pk=None):
        return self._servir_arquivo('foto', 'foto')

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        contagens = {
            linha['status']: linha['total']
            for linha in self.get_queryset().values('status').annotate(total=Count('id'))
        }
        return Response({
            'pendentes': contagens.get(StatusCanhoto.PENDENTE, 0),
            'recebidos': contagens.get(StatusCanhoto.RECEBIDO, 0),
            'divergencias': contagens.get(StatusCanhoto.DIVERGENCIA, 0),
            'total': sum(contagens.values()),
        })
