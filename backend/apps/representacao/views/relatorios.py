"""Views REST do Painel Gerencial e Relatórios Consolidados (JSON, PDF e XLSX) — Etapa 7.

Multiempresa: agregações filtradas pela empresa ativa/consolidado
(header ``X-Empresa-Id`` / ``?empresa=`` / ``todas``) com RBAC do módulo
``representacao``; usuário restrito nunca agrega empresa sem vínculo.
"""

from __future__ import annotations

from django.http import HttpResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.rbac import RbacPermission
from apps.representacao.permissions import PodeVisualizarRelatoriosRepresentacao
from apps.representacao.services.relatorios_gerenciais_service import (
    CATALOGO_RELATORIOS,
    RelatorioRepresentacaoError,
    gerar_relatorio_representacao_dados,
    montar_dashboard_representacao,
    renderizar_relatorio_pdf,
    renderizar_relatorio_xlsx,
)


class DashboardRepresentacaoAPIView(APIView):
    """Indicadores gerenciais consolidados do Módulo de Representação Comercial."""

    rbac_modulo = 'representacao'
    permission_classes = [PodeVisualizarRelatoriosRepresentacao, RbacPermission]

    def get(self, request):
        try:
            payload = montar_dashboard_representacao(request.query_params.dict(), request=request)
        except RelatorioRepresentacaoError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)


class TiposRelatoriosRepresentacaoAPIView(APIView):
    """Catálogo de relatórios gerenciais disponíveis no módulo de Representação."""

    permission_classes = [PodeVisualizarRelatoriosRepresentacao]

    def get(self, request):
        return Response({'relatorios': CATALOGO_RELATORIOS})


class RelatorioRepresentacaoAPIView(APIView):
    """Relatórios consolidados em JSON, PDF ou XLSX (`/api/representacao/relatorios/{tipo}/`)."""

    rbac_modulo = 'representacao'
    permission_classes = [PodeVisualizarRelatoriosRepresentacao, RbacPermission]

    def get(self, request, tipo: str):
        formato = (
            request.query_params.get('formato')
            or request.query_params.get('export')
            or 'json'
        ).strip().lower()
        if formato not in ('json', 'pdf', 'xlsx'):
            return Response(
                {'detail': f'Formato inválido: {formato!r}. Utilize json, pdf ou xlsx.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            dados = gerar_relatorio_representacao_dados(tipo, request.query_params.dict(), request=request)
        except RelatorioRepresentacaoError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if formato == 'pdf':
            pdf_bytes = renderizar_relatorio_pdf(dados)
            resp = HttpResponse(pdf_bytes, content_type='application/pdf')
            resp['Content-Disposition'] = f'attachment; filename="relatorio_rep_{dados["tipo"]}.pdf"'
            return resp

        if formato == 'xlsx':
            xlsx_bytes = renderizar_relatorio_xlsx(dados)
            resp = HttpResponse(
                xlsx_bytes,
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            )
            resp['Content-Disposition'] = (
                f'attachment; filename="relatorio_rep_{dados["tipo"]}.xlsx"'
            )
            return resp

        return Response(dados)
