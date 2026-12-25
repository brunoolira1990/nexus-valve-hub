"""APIs do módulo Contador (redesenho Onda 2).

RBAC: módulo ``contador`` em todas as rotas. Contador externo =
vínculo visualizador só neste módulo: lê painel/checklist/histórico e
baixa pacotes (GET), mas não altera checklist nem registra envio
(escrita é de operador/gestor interno).
"""

from __future__ import annotations

from datetime import date

from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.contabil.models import ObrigacaoSped
from apps.core.rbac import RbacPermission

from .models import ItemChecklistContador, RegistroContador
from .services import (
    ContadorError,
    coletar_documentos,
    empresas_do_escopo,
    empresa_payload,
    garantir_checklist,
    montar_pacote_fechamento,
    montar_painel,
    montar_zip_xmls,
    parse_competencia,
    periodo_competencia,
    registrar_download,
    registro_payload,
    resumo_documentos,
)

MAX_DIAS_PERIODO = 366


class _BaseContadorView(APIView):
    permission_classes = [IsAuthenticated, RbacPermission]
    rbac_modulo = 'contador'

    def _empresas(self, request):
        empresas, modo = empresas_do_escopo(request)
        if not empresas:
            raise ContadorError('Nenhuma empresa acessível no contexto.')
        return empresas, modo

    def _erro(self, exc):
        return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _item_payload(item: ItemChecklistContador) -> dict:
    hoje = timezone.localdate()
    return {
        'id': item.pk,
        'empresa_id': item.empresa_id,
        'empresa_nome': item.empresa.razao_social,
        'ano': item.ano, 'mes': item.mes, 'competencia': item.competencia,
        'codigo': item.codigo, 'titulo': item.titulo,
        'descricao': item.descricao,
        'categoria': item.categoria,
        'categoria_label': item.get_categoria_display(),
        'responsavel': item.responsavel,
        'responsavel_label': item.get_responsavel_display(),
        'prazo': item.prazo.isoformat() if item.prazo else None,
        'vencido': bool(
            item.prazo and item.prazo < hoje
            and item.status not in ('CONCLUIDO', 'NAO_APLICAVEL')
        ),
        'status': item.status,
        'status_label': item.get_status_display(),
        'observacao': item.observacao,
        'concluido_em': item.concluido_em.isoformat() if item.concluido_em else None,
        'concluido_por_nome': (
            (item.concluido_por.get_full_name() or item.concluido_por.username)
            if item.concluido_por_id else ''
        ),
    }


class PainelContadorView(_BaseContadorView):
    def get(self, request):
        try:
            empresas, modo = self._empresas(request)
            ano, mes = parse_competencia(request)
        except ContadorError as exc:
            return self._erro(exc)
        return Response(montar_painel(request, empresas, modo, ano, mes))


class PacoteResumoView(_BaseContadorView):
    """Prévia do pacote: o que entra, o que falta, por empresa/tipo."""

    def get(self, request):
        try:
            empresas, modo = self._empresas(request)
            ano, mes = parse_competencia(request)
        except ContadorError as exc:
            return self._erro(exc)
        inicio, fim = periodo_competencia(ano, mes)
        documentos, faltantes = coletar_documentos(empresas, inicio, fim)
        return Response({
            'competencia': f'{ano:04d}-{mes:02d}',
            'ano': ano, 'mes': mes, 'modo_escopo': modo,
            'empresas': list(resumo_documentos(
                documentos, faltantes, empresas,
            ).values()),
            'total_arquivos_xml': len(documentos),
            'sem_xml': len(faltantes),
            'faltantes': [
                {
                    'empresa_id': f['empresa'].pk,
                    'empresa_nome': f['empresa'].razao_social,
                    'tipo': f['tipo'], 'numero': f['numero'],
                    'motivo': f['motivo'],
                    'data': f['data'].isoformat() if f['data'] else None,
                    'valor': str(f['valor']) if f['valor'] is not None else None,
                }
                for f in faltantes[:100]
            ],
        })


class PacoteFechamentoDownloadView(_BaseContadorView):
    def get(self, request):
        try:
            empresas, _modo = self._empresas(request)
            ano, mes = parse_competencia(request)
            conteudo, nome, total, _docs, _faltas = montar_pacote_fechamento(
                empresas, ano, mes,
            )
        except ContadorError as exc:
            return self._erro(exc)
        inicio, fim = periodo_competencia(ano, mes)
        registrar_download(
            request, empresas, tipo='PACOTE_FECHAMENTO',
            nome_arquivo=nome, conteudo=conteudo, total_arquivos=total,
            ano=ano, mes=mes, periodo_inicio=inicio, periodo_fim=fim,
        )
        response = HttpResponse(conteudo, content_type='application/zip')
        response['Content-Disposition'] = f'attachment; filename="{nome}"'
        return response


class ExportarXmlsView(_BaseContadorView):
    """Exportação de XMLs por período (substitui a antiga sem escopo)."""

    def get(self, request):
        try:
            empresas, _modo = self._empresas(request)
            inicio_raw = request.query_params.get('inicio', '')
            fim_raw = request.query_params.get('fim', '')
            tipo = (request.query_params.get('tipo') or 'todos').strip().lower()
            if tipo not in ('nfe_saida', 'nfe_entrada', 'cte', 'nfse', 'todos'):
                raise ContadorError(
                    'Tipo inválido. Use nfe_saida, nfe_entrada, cte, nfse ou todos.'
                )
            try:
                inicio = date.fromisoformat(inicio_raw)
                fim = date.fromisoformat(fim_raw)
            except ValueError as exc:
                raise ContadorError(
                    'Informe data inicial e final no formato AAAA-MM-DD.'
                ) from exc
            if fim < inicio:
                raise ContadorError('Data final deve ser igual ou posterior à inicial.')
            if (fim - inicio).days > MAX_DIAS_PERIODO:
                raise ContadorError(f'Período máximo de {MAX_DIAS_PERIODO} dias.')
            conteudo, nome, total, _docs, _faltas = montar_zip_xmls(
                empresas, inicio, fim, tipo,
            )
        except ContadorError as exc:
            return self._erro(exc)
        registrar_download(
            request, empresas, tipo='XMLS', nome_arquivo=nome,
            conteudo=conteudo, total_arquivos=total,
            periodo_inicio=inicio, periodo_fim=fim,
            filtros={'tipo': tipo},
        )
        response = HttpResponse(conteudo, content_type='application/zip')
        response['Content-Disposition'] = f'attachment; filename="{nome}"'
        return response


class ChecklistView(_BaseContadorView):
    """Checklist de fechamento + obrigações SPED integradas (M11)."""

    def get(self, request):
        try:
            empresas, modo = self._empresas(request)
            ano, mes = parse_competencia(request)
        except ContadorError as exc:
            return self._erro(exc)
        itens = []
        for empresa in empresas:
            itens.extend(garantir_checklist(empresa, ano, mes))
        obrigacoes = ObrigacaoSped.objects.filter(
            empresa_id__in=[e.pk for e in empresas], ano=ano, mes=mes,
        ).select_related('empresa').order_by('empresa_id', 'tipo')
        hoje = timezone.localdate()
        return Response({
            'competencia': f'{ano:04d}-{mes:02d}',
            'ano': ano, 'mes': mes, 'modo_escopo': modo,
            'empresas': [empresa_payload(e) for e in empresas],
            'itens': [_item_payload(i) for i in itens],
            'obrigacoes_sped': [
                {
                    'id': o.pk, 'empresa_id': o.empresa_id,
                    'empresa_nome': o.empresa.razao_social,
                    'tipo': o.tipo, 'tipo_label': o.get_tipo_display(),
                    'competencia': o.competencia, 'status': o.status,
                    'status_label': o.get_status_display(),
                    'prazo': o.prazo.isoformat() if o.prazo else None,
                    'vencido': bool(
                        o.prazo and o.prazo < hoje and o.status != 'ENTREGUE'
                    ),
                    'arquivo_nome': o.arquivo_nome, 'linhas': o.linhas,
                    'rota': '/contabil/sped',
                }
                for o in obrigacoes
            ],
        })


class ChecklistItemView(_BaseContadorView):
    def patch(self, request, pk):
        try:
            empresas, _modo = self._empresas(request)
        except ContadorError as exc:
            return self._erro(exc)
        item = ItemChecklistContador.objects.filter(
            pk=pk, empresa_id__in=[e.pk for e in empresas],
        ).select_related('empresa').first()
        if item is None:
            return Response(
                {'detail': 'Item de checklist não encontrado.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        novo_status = (request.data.get('status') or '').strip().upper()
        if novo_status:
            validos = {c[0] for c in ItemChecklistContador.Status.choices}
            if novo_status not in validos:
                return Response(
                    {'detail': 'Status inválido.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            item.status = novo_status
            if novo_status == 'CONCLUIDO':
                item.concluido_em = timezone.now()
                item.concluido_por = request.user
            elif novo_status in ('PENDENTE', 'EM_ANDAMENTO'):
                item.concluido_em = None
                item.concluido_por = None
        if 'observacao' in request.data:
            item.observacao = str(request.data.get('observacao') or '')[:512]
        if 'prazo' in request.data:
            prazo = request.data.get('prazo')
            try:
                item.prazo = date.fromisoformat(prazo) if prazo else None
            except ValueError:
                return Response(
                    {'detail': 'Prazo inválido.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        item.save()
        return Response(_item_payload(item))


class HistoricoView(_BaseContadorView):
    def get(self, request):
        try:
            empresas, _modo = self._empresas(request)
        except ContadorError as exc:
            return self._erro(exc)
        ids = [e.pk for e in empresas]
        qs = RegistroContador.objects.filter(
            Q(empresa_id__in=ids) | Q(empresas_ids__overlap=ids),
        ).select_related('empresa', 'usuario')
        tipo = (request.query_params.get('tipo') or '').strip().upper()
        if tipo:
            qs = qs.filter(tipo=tipo)
        busca = (request.query_params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(nome_arquivo__icontains=busca)
                | Q(destinatario__icontains=busca)
                | Q(observacao__icontains=busca)
            )
        total = qs.count()
        registros = list(qs[:100])
        return Response({
            'count': total,
            'results': [registro_payload(r) for r in registros],
        })

    def post(self, request):
        """Registrar envio manual ao contador (e-mail/WhatsApp/portal)."""
        try:
            empresas, _modo = self._empresas(request)
            ano, mes = parse_competencia(request, request.data)
        except ContadorError as exc:
            return self._erro(exc)
        canal = (request.data.get('canal') or 'EMAIL').strip().upper()
        if canal not in {c[0] for c in RegistroContador.Canal.choices}:
            return Response(
                {'detail': 'Canal inválido.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        registro = RegistroContador.objects.create(
            empresa=empresas[0] if len(empresas) == 1 else None,
            empresas_ids=[e.pk for e in empresas],
            tipo='ENVIO_MANUAL', canal=canal, ano=ano, mes=mes,
            nome_arquivo=str(request.data.get('nome_arquivo') or '')[:255],
            destinatario=str(request.data.get('destinatario') or '')[:255],
            observacao=str(request.data.get('observacao') or '')[:512],
            usuario=request.user,
        )
        return Response(
            registro_payload(registro), status=status.HTTP_201_CREATED,
        )
