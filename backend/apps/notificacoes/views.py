from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from nexus_erp.pagination import NexusPageNumberPagination

from .models import Notificacao
from .serializers import NotificacaoSerializer
from .service import arquivar, marcar_como_lida


class NotificacaoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificacaoSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        # Escopo RBAC/multiempresa: cada usuário só vê as próprias
        # notificações; o filtro de empresa apenas recorta dentro delas.
        queryset = Notificacao.objects.filter(destinatario=self.request.user).select_related(
            'empresa'
        )
        params = self.request.query_params
        if params.get('incluir_arquivadas') not in ('1', 'true', 'True'):
            queryset = queryset.filter(arquivada=False)
        for field in ('modulo', 'tipo', 'prioridade'):
            value = params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        empresa = (params.get('empresa') or '').strip()
        if empresa == 'sem-empresa':
            queryset = queryset.filter(empresa__isnull=True)
        elif empresa.isdigit():
            queryset = queryset.filter(empresa_id=int(empresa))
        lida = params.get('lida')
        if lida in ('true', '1', 'True'):
            queryset = queryset.filter(lida=True)
        elif lida in ('false', '0', 'False'):
            queryset = queryset.filter(lida=False)
        busca = (params.get('busca') or '').strip()
        if busca:
            queryset = queryset.filter(titulo__icontains=busca) | queryset.filter(mensagem__icontains=busca)
        return queryset.order_by('-criado_em', '-id')

    @action(detail=False, methods=['get'], url_path='nao-lidas-count')
    def nao_lidas_count(self, request):
        count = self.get_queryset().filter(lida=False).count()
        return Response({'count': count})

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        """KPIs e agrupamentos (tipo/módulo/empresa) das notificações do
        usuário, sem arquivadas — alimenta o topo da tela de Notificações."""
        base = Notificacao.objects.filter(destinatario=request.user, arquivada=False)
        hoje = timezone.localdate()
        nao_lidas = Q(lida=False)
        agg = base.aggregate(
            total=Count('id'),
            nao_lidas=Count('id', filter=nao_lidas),
            alta_prioridade=Count(
                'id',
                filter=nao_lidas
                & Q(
                    prioridade__in=(
                        Notificacao.Prioridade.ALTA,
                        Notificacao.Prioridade.CRITICA,
                    )
                ),
            ),
            hoje=Count('id', filter=Q(criado_em__date=hoje)),
        )

        def agrupar(campo, rotulos):
            linhas = (
                base.values(campo)
                .annotate(total=Count('id'), nao_lidas=Count('id', filter=nao_lidas))
                .order_by('-nao_lidas', '-total', campo)
            )
            return [
                {
                    'valor': linha[campo],
                    'rotulo': rotulos.get(linha[campo], linha[campo]),
                    'total': linha['total'],
                    'nao_lidas': linha['nao_lidas'],
                }
                for linha in linhas
            ]

        por_empresa = []
        for linha in (
            base.values('empresa_id', 'empresa__razao_social', 'empresa__nome_fantasia')
            .annotate(total=Count('id'), nao_lidas=Count('id', filter=nao_lidas))
            .order_by('-nao_lidas', '-total')
        ):
            por_empresa.append(
                {
                    'empresa_id': linha['empresa_id'],
                    'empresa_nome': (
                        linha['empresa__nome_fantasia']
                        or linha['empresa__razao_social']
                        or 'Sem empresa vinculada'
                    ),
                    'total': linha['total'],
                    'nao_lidas': linha['nao_lidas'],
                }
            )

        return Response(
            {
                **agg,
                'por_modulo': agrupar('modulo', dict(Notificacao.Modulo.choices)),
                'por_tipo': agrupar('tipo', dict(Notificacao.Tipo.choices)),
                'por_empresa': por_empresa,
            }
        )

    @action(detail=False, methods=['post'], url_path='marcar-todas-lidas')
    def marcar_todas_lidas(self, request):
        # Respeita os filtros da query (módulo/tipo/empresa/prioridade):
        # sem filtro, marca todas as do usuário.
        agora = timezone.now()
        atualizadas = self.get_queryset().filter(lida=False).update(lida=True, lida_em=agora)
        return Response({'atualizadas': atualizadas, 'count': 0})

    @action(detail=False, methods=['post'], url_path='limpar-antigas')
    def limpar_antigas(self, request):
        """Arquiva (não apaga) notificações já lidas mais antigas que
        ``dias`` (padrão 30). Não lidas nunca são arquivadas aqui."""
        try:
            dias = int(request.data.get('dias', 30))
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Informe "dias" como número inteiro.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if dias < 1 or dias > 3650:
            return Response(
                {'detail': '"dias" deve ficar entre 1 e 3650.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        limite = timezone.now() - timedelta(days=dias)
        arquivadas = Notificacao.objects.filter(
            destinatario=request.user,
            arquivada=False,
            lida=True,
            criado_em__lt=limite,
        ).update(arquivada=True, arquivada_em=timezone.now())
        return Response({'arquivadas': arquivadas, 'dias': dias})

    @action(detail=True, methods=['post'], url_path='marcar-lida')
    def marcar_lida(self, request, pk=None):
        notificacao = self.get_object()
        marcar_como_lida(notificacao)
        return Response(self.get_serializer(notificacao).data)

    @action(detail=True, methods=['post'], url_path='arquivar')
    def arquivar(self, request, pk=None):
        notificacao = self.get_object()
        arquivar(notificacao)
        return Response(self.get_serializer(notificacao).data)
