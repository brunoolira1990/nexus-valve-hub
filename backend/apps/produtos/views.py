from decimal import Decimal

from django.db.models import ProtectedError
from django.http import JsonResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from apps.core.rbac import RbacPermission
from rest_framework.response import Response

from nexus_erp.list_mixins import AutocompleteOrPaginationMixin
from nexus_erp.view_mixins import FriendlyDestroyMixin
from nexus_erp.pagination import NexusPageNumberPagination

from apps.produtos.models import (
    FamiliaProduto,
    FamiliaProdutoPolegadaPermitida,
    FamiliaProdutoRoscaConexaoPermitida,
    FamiliaProdutoSchedulePermitido,
    Ncm,
    Polegada,
    Produto,
    RoscaConexao,
    ScheduleEspessura,
    q_produto_sem_ncm_efetivo,
)
from apps.produtos.serializers import (
    ConverterMedidaSerializer,
    FamiliaProdutoSerializer,
    FamiliaProdutoPolegadaPermitidaSerializer,
    FamiliaProdutoRoscaConexaoPermitidaSerializer,
    FamiliaProdutoSchedulePermitidoSerializer,
    NcmSerializer,
    PolegadaSerializer,
    PreviewCodigoSerializer,
    ProdutoSerializer,
    RoscaConexaoSerializer,
    ScheduleEspessuraSerializer,
)
from django.db.models import CharField, Q, Value
from django.db.models.functions import Coalesce, Concat
from apps.produtos.polegadas import extract_mm_from_term
from apps.produtos.estoque_atual import annotate_estoque_atual
from apps.produtos.precos_praticados import annotate_ultimos_precos
from apps.produtos.produto_busca import (
    aplicar_filtro_busca_produto,
    compilar_contexto_busca,
    normalizar_termo_busca,
    produto_busca_rank,
    produto_busca_rank_from_values,
    strip_accents_sql_expr,
)
from apps.produtos.painel_operacional import montar_painel_resumo_produto
from apps.produtos.painel_rastreabilidade import montar_painel_rastreabilidade
from apps.produtos.sorting import (
    natural_codigo_completo_key,
    natural_codigo_figura_key,
    rosca_ordenacao_tuple,
    schedule_ordenacao_tuple,
)


def _familia_busca_rank_vals(term_norm: str, codigo_figura: str, descricao_base: str) -> int:
    cf = normalizar_termo_busca(codigo_figura)
    db = normalizar_termo_busca(descricao_base)
    if cf == term_norm:
        return 0
    if cf.startswith(term_norm):
        return 1
    if db.startswith(term_norm):
        return 2
    if term_norm in db:
        return 3
    if term_norm in cf:
        return 4
    return 5


def _familia_busca_rank(term: str, obj: FamiliaProduto) -> int:
    return _familia_busca_rank_vals(
        normalizar_termo_busca(term),
        obj.codigo_figura or '',
        obj.descricao_base or '',
    )


def _produto_busca_rank(term: str, obj: Produto) -> tuple[int, int, int, str]:
    return produto_busca_rank(term, obj)


class FamiliaProdutoViewSet(viewsets.ModelViewSet):
    rbac_modulo = 'catalogo'
    permission_classes = [IsAuthenticated, RbacPermission]
    queryset = FamiliaProduto.objects.prefetch_related(
        'polegadas_permitidas__polegada',
        'roscas_permitidas__rosca_conexao',
        'schedules_permitidos__schedule',
    ).select_related(
        'ncm_padrao',
        'material_base_ref',
    ).all()
    serializer_class = FamiliaProdutoSerializer
    pagination_class = NexusPageNumberPagination

    def _aplicar_filtros_familia(self, qs):
        q = (self.request.query_params.get('search') or '').strip()
        if q:
            q_norm = normalizar_termo_busca(q)
            if q_norm:
                blob = Concat(
                    Coalesce('codigo_figura', Value(''), output_field=CharField()),
                    Value(' ', output_field=CharField()),
                    Coalesce('descricao_base', Value(''), output_field=CharField()),
                    output_field=CharField(),
                )
                qs = qs.annotate(_fam_busca_norm=strip_accents_sql_expr(blob)).filter(
                    _fam_busca_norm__contains=q_norm,
                )
        if self.request.query_params.get('apenas_ativas') == '1':
            qs = qs.filter(ativo=True)
        return qs

    def get_queryset(self):
        return self._aplicar_filtros_familia(super().get_queryset())

    def _hidratar_familias_por_ids(self, ordered_ids: list[int]) -> list[FamiliaProduto]:
        if not ordered_ids:
            return []
        by_id = {
            obj.pk: obj
            for obj in FamiliaProduto.objects.filter(pk__in=ordered_ids)
            .select_related('ncm_padrao', 'material_base_ref')
            .prefetch_related(
                'polegadas_permitidas__polegada',
                'roscas_permitidas__rosca_conexao',
                'schedules_permitidos__schedule',
            )
        }
        return [by_id[pk] for pk in ordered_ids if pk in by_id]

    def list(self, request, *args, **kwargs):
        term = (request.query_params.get('search') or '').strip()
        limit = (request.query_params.get('limit') or '').strip()
        page_param = (request.query_params.get('page') or '').strip()
        page_size_param = (request.query_params.get('page_size') or '').strip()

        qs_leve = self.filter_queryset(self._aplicar_filtros_familia(FamiliaProduto.objects.all()))
        candidatos = list(qs_leve.values_list('id', 'codigo_figura', 'descricao_base'))
        if term:
            term_norm = normalizar_termo_busca(term)
            candidatos.sort(
                key=lambda row: (
                    _familia_busca_rank_vals(term_norm, row[1] or '', row[2] or ''),
                    natural_codigo_figura_key(row[1] or ''),
                ),
            )
        else:
            candidatos.sort(key=lambda row: natural_codigo_figura_key(row[1] or ''))

        ordered_ids = [row[0] for row in candidatos]

        # Paginação controlada apenas quando explicitamente solicitada (?page= ou ?page_size=),
        # preservando o contrato de array simples para getAll() no frontend.
        if page_param or page_size_param:
            page_ids = self.paginate_queryset(ordered_ids)
            if page_ids is not None:
                rows = self._hidratar_familias_por_ids(page_ids)
                serializer = self.get_serializer(rows, many=True)
                return self.get_paginated_response(serializer.data)

        if limit:
            try:
                lim = max(1, min(int(limit), 100))
            except (TypeError, ValueError):
                lim = 20
            ordered_ids = ordered_ids[:lim]

        rows = self._hidratar_familias_por_ids(ordered_ids)
        serializer = self.get_serializer(rows, many=True)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        familia = self.get_object()
        total_produtos = familia.produtos.count()
        if total_produtos:
            plural = 's' if total_produtos > 1 else ''
            return Response(
                {
                    'detail': (
                        f'Não é possível excluir a família {familia.codigo_figura}: '
                        f'existem {total_produtos} produto{plural} cadastrado{plural} nesta família. '
                        'Exclua ou mova os produtos antes de excluir a família.'
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError as exc:
            # Salvaguarda para FKs PROTECT futuras que não sejam Produto.
            modelos = sorted({obj._meta.verbose_name for obj in exc.protected_objects})
            vinculos = ', '.join(str(m) for m in modelos) or 'registros vinculados'
            return Response(
                {
                    'detail': (
                        f'Não é possível excluir a família {familia.codigo_figura}: '
                        f'existem vínculos de {vinculos} impedindo a exclusão.'
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=['post'], url_path='propagar-descricoes')
    def propagar_descricoes(self, request, pk=None):
        """Prévia (confirm=false) ou aplicação explícita (confirm=true) de Produto.descricao."""
        from apps.produtos.codigo_produto import DescricaoExcedeLimiteXProdError
        from apps.produtos.propagacao_descricao import (
            aplicar_propagacao_familia,
            calcular_previa_propagacao_familia,
        )

        familia = self.get_object()
        raw_confirm = request.data.get('confirm', False) if hasattr(request, 'data') else False
        confirm = raw_confirm is True or str(raw_confirm).strip().lower() in ('true', '1', 'yes')
        if not confirm:
            return Response(calcular_previa_propagacao_familia(familia))

        usuario = request.user if getattr(request.user, 'is_authenticated', False) else None
        try:
            resultado = aplicar_propagacao_familia(familia, usuario=usuario)
        except DescricaoExcedeLimiteXProdError as exc:
            return Response({'detail': exc.mensagem, 'descricao': [exc.mensagem]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(resultado)


class RoscaConexaoViewSet(viewsets.ModelViewSet):
    queryset = RoscaConexao.objects.all()
    serializer_class = RoscaConexaoSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(codigo__icontains=search) | Q(descricao__icontains=search))
        if self.request.query_params.get('apenas_ativas') == '1':
            qs = qs.filter(ativo=True)
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
        rows = list(qs)
        rows.sort(key=lambda o: rosca_ordenacao_tuple(o.codigo or ''))
        lim = request.query_params.get('limit')
        if lim:
            try:
                rows = rows[: max(1, min(int(lim), 100))]
            except (TypeError, ValueError):
                pass
        return Response(self.get_serializer(rows, many=True).data)


class ScheduleEspessuraViewSet(viewsets.ModelViewSet):
    queryset = ScheduleEspessura.objects.all()
    serializer_class = ScheduleEspessuraSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(codigo_schedule__icontains=search)
                | Q(codigo__icontains=search)
                | Q(descricao__icontains=search)
                | Q(aplicacao__icontains=search),
            )
        if self.request.query_params.get('apenas_ativas') == '1':
            qs = qs.filter(ativo=True)
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
        rows = list(qs)
        rows.sort(
            key=lambda o: schedule_ordenacao_tuple(
                ordem=o.ordem,
                codigo_schedule=o.codigo_schedule or '',
                codigo=o.codigo or '',
            ),
        )
        lim = request.query_params.get('limit')
        if lim:
            try:
                rows = rows[: max(1, min(int(lim), 100))]
            except (TypeError, ValueError):
                pass
        return Response(self.get_serializer(rows, many=True).data)


class FiltroPorFamiliaMixin:
    """Filtro `?familia=<id>` para as tabelas de domínio da família (sem filterset declarado)."""

    def get_queryset(self):
        qs = super().get_queryset()
        familia = (self.request.query_params.get('familia') or '').strip()
        if familia.isdigit():
            qs = qs.filter(familia_id=int(familia))
        return qs


class FamiliaProdutoPolegadaPermitidaViewSet(FiltroPorFamiliaMixin, viewsets.ModelViewSet):
    queryset = FamiliaProdutoPolegadaPermitida.objects.select_related('familia', 'polegada').all()
    serializer_class = FamiliaProdutoPolegadaPermitidaSerializer


class FamiliaProdutoRoscaConexaoPermitidaViewSet(FiltroPorFamiliaMixin, viewsets.ModelViewSet):
    queryset = FamiliaProdutoRoscaConexaoPermitida.objects.select_related('familia', 'rosca_conexao').all()
    serializer_class = FamiliaProdutoRoscaConexaoPermitidaSerializer


class FamiliaProdutoSchedulePermitidoViewSet(FiltroPorFamiliaMixin, viewsets.ModelViewSet):
    queryset = FamiliaProdutoSchedulePermitido.objects.select_related('familia', 'schedule').all()
    serializer_class = FamiliaProdutoSchedulePermitidoSerializer


class ProdutoViewSet(FriendlyDestroyMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'catalogo'
    permission_classes = [IsAuthenticated, RbacPermission]
    destroy_entity_label = 'produto'
    queryset = Produto.objects.select_related(
        'familia',
        'familia__ncm_padrao',
        'familia__material_base_ref',
        'material_ref',
        'rosca_conexao',
        'schedule_ref',
        'schedule_secundario_ref',
        'polegada_principal_ref',
        'polegada_secundaria_ref',
        'dim_aba_polegada_ref',
        'dim_espessura_polegada_ref',
    ).all()
    serializer_class = ProdutoSerializer
    pagination_class = NexusPageNumberPagination

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        qs = Produto.objects.all()
        return Response({
            'total': qs.count(),
            'sem_preco': qs.filter(preco_venda__lte=0).count(),
            'sem_ncm': qs.filter(q_produto_sem_ncm_efetivo()).count(),
        })

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == 'retrieve':
            context['familia_completa'] = True
        return context

    def _aplicar_filtros_produto(self, qs):
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = aplicar_filtro_busca_produto(qs, search)
        if (self.request.query_params.get('sem_ncm') or '').strip() in ('1', 'true', 'True'):
            qs = qs.filter(q_produto_sem_ncm_efetivo())
        material = (self.request.query_params.get('material') or '').strip()
        if material:
            qs = qs.filter(
                Q(material__icontains=material)
                | Q(material_ref__nome__icontains=material)
                | Q(material_ref__nome_curto__icontains=material),
            )
        return qs

    def get_queryset(self):
        qs = self._aplicar_filtros_produto(super().get_queryset())
        if self.action == 'retrieve':
            qs = qs.prefetch_related(
                'familia__polegadas_permitidas__polegada',
                'familia__roscas_permitidas__rosca_conexao',
                'familia__schedules_permitidos__schedule',
            )
        return annotate_estoque_atual(annotate_ultimos_precos(qs))

    def _hidratar_produtos_por_ids(self, ordered_ids: list[int]) -> list[Produto]:
        """Carrega select_related + anotações de preço/estoque apenas para os IDs da página/limit."""
        if not ordered_ids:
            return []
        qs = annotate_estoque_atual(
            annotate_ultimos_precos(
                self.queryset.filter(pk__in=ordered_ids),
            ),
        )
        by_id = {obj.pk: obj for obj in qs}
        return [by_id[pk] for pk in ordered_ids if pk in by_id]

    def list(self, request, *args, **kwargs):
        limit = (request.query_params.get('limit') or '').strip()
        page = (request.query_params.get('page') or '').strip()
        term = (request.query_params.get('search') or '').strip()

        # Primeiro filtra e ordena apenas pelos campos mínimos (sem JOINs nem subqueries de preço/estoque).
        qs_leve = self.filter_queryset(self._aplicar_filtros_produto(Produto.objects.all()))
        if term:
            ctx = compilar_contexto_busca(term)
            candidatos = list(
                qs_leve.values_list('id', 'codigo_completo', 'descricao', '_busca_norm'),
            )
            candidatos.sort(
                key=lambda row: (
                    produto_busca_rank_from_values(
                        ctx,
                        codigo_completo=row[1] or '',
                        descricao=row[2] or '',
                        blob_norm=row[3] or '',
                    ),
                    natural_codigo_completo_key(row[1] or ''),
                ),
            )
            ordered_ids = [row[0] for row in candidatos]
        else:
            candidatos = list(qs_leve.values_list('id', 'codigo_completo'))
            candidatos.sort(key=lambda row: natural_codigo_completo_key(row[1] or ''))
            ordered_ids = [row[0] for row in candidatos]

        if limit and not page:
            try:
                lim = max(1, min(int(limit), 100))
            except (TypeError, ValueError):
                lim = 20
            rows = self._hidratar_produtos_por_ids(ordered_ids[:lim])
            return Response(self.get_serializer(rows, many=True).data)

        page_ids = self.paginate_queryset(ordered_ids)
        if page_ids is not None:
            rows = self._hidratar_produtos_por_ids(page_ids)
            serializer = self.get_serializer(rows, many=True)
            return self.get_paginated_response(serializer.data)

        rows = self._hidratar_produtos_por_ids(ordered_ids)
        serializer = self.get_serializer(rows, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'], url_path='preview-codigo')
    def preview_codigo(self, request):
        ser = PreviewCodigoSerializer(data=request.data)
        if not ser.is_valid():
            err = ser.errors
            msg = 'Ajuste os campos para prévia do código.'
            if isinstance(err, dict):
                for v in err.values():
                    if isinstance(v, (list, tuple)) and v:
                        msg = str(v[0])
                        break
                    if isinstance(v, dict):
                        for w in v.values():
                            if isinstance(w, (list, tuple)) and w:
                                msg = str(w[0])
                                break
            return Response(
                {
                    'codigo': '',
                    'descricao_sugerida': '',
                    'descricao_tamanho': 0,
                    'descricao_limite': 120,
                    'descricao_contagem': '0/120',
                    'descricao_status': 'ok',
                    'descricao_alerta': '',
                    'mensagem': msg,
                },
            )
        v = ser.validated_data
        return Response(
            {
                'codigo': v.get('_codigo', ''),
                'codigo_base': v.get('_codigo_base', v.get('_codigo', '')),
                'sequencia_tecnica': bool(v.get('_sequencia_tecnica', False)),
                'descricao_sugerida': v.get('_descricao', ''),
                'complemento_sugerido': v.get('_complemento_sugerido', ''),
                'descricao_tamanho': v.get('_descricao_tamanho', len(v.get('_descricao', '') or '')),
                'descricao_limite': v.get('_descricao_limite', 120),
                'descricao_contagem': v.get('_descricao_contagem', f"{len(v.get('_descricao', '') or '')}/120"),
                'descricao_status': v.get('_descricao_status', 'ok'),
                'descricao_alerta': v.get('_descricao_alerta', ''),
                'mensagem': v.get('_mensagem', ''),
                'ncm_efetivo': v.get('_ncm_efetivo', ''),
                'unidade_efetiva': v.get('_unidade_efetiva', ''),
                'origem_ncm': v.get('_origem_ncm', 'familia'),
                'origem_unidade': v.get('_origem_unidade', 'familia'),
                'mensagens': v.get('_mensagens', []),
            },
        )

    @action(detail=False, methods=['post'], url_path='converter-medida')
    def converter_medida(self, request):
        ser = ConverterMedidaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        v = ser.validated_data
        r = v['_resultado']
        return Response(
            {
                'produto_id': v['produto'].id,
                'quantidade_origem': str(r.quantidade_origem),
                'unidade_origem': r.unidade_origem,
                'quantidade_destino': str(r.quantidade_destino),
                'unidade_destino': r.unidade_destino,
                'peso_kg': str(r.peso_kg) if r.peso_kg is not None else None,
                'metros': str(r.metros) if r.metros is not None else None,
                'barras': str(r.barras) if r.barras is not None else None,
                'unidade_estoque': v['produto'].get_unidade_estoque_efetiva(),
                'mensagem': r.mensagem,
            },
        )

    @action(detail=True, methods=['get'], url_path='painel/resumo')
    def painel_resumo(self, request, pk=None):
        produto = self.get_object()
        return Response(montar_painel_resumo_produto(produto))

    @action(detail=True, methods=['get'], url_path='painel/rastreabilidade')
    def painel_rastreabilidade(self, request, pk=None):
        produto = self.get_object()
        return JsonResponse(montar_painel_rastreabilidade(produto))


class PolegadaViewSet(viewsets.ModelViewSet):
    queryset = Polegada.objects.all()
    serializer_class = PolegadaSerializer

    def get_queryset(self):
        hi = Decimal('999999999')
        qs = (
            super()
            .get_queryset()
            .annotate(
                _sort_vd=Coalesce('valor_decimal', Value(hi)),
                _sort_mm=Coalesce('valor_mm', Value(hi)),
            )
            .order_by('tipo_medida', '_sort_vd', '_sort_mm', 'codigo_oficial')
        )
        tipo_medida = (self.request.query_params.get('tipo_medida') or '').strip().upper()
        if tipo_medida in {Polegada.TipoMedida.NPS, Polegada.TipoMedida.OD}:
            qs = qs.filter(tipo_medida=tipo_medida)
        if self.request.query_params.get('ativo') is None:
            qs = qs.filter(ativo=True)
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            query = (
                Q(codigo_oficial__icontains=search)
                | Q(codigo__icontains=search)
                | Q(descricao__icontains=search)
                | Q(aliases__icontains=search)
            )
            mm = extract_mm_from_term(search)
            if mm is not None and (not tipo_medida or tipo_medida == Polegada.TipoMedida.OD):
                tol = Decimal('0.05')
                query = query | Q(valor_mm__gte=mm - tol, valor_mm__lte=mm + tol)
            qs = qs.filter(query)
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
        lim = request.query_params.get('limit')
        rows = list(qs)
        if lim:
            try:
                rows = rows[: max(1, min(int(lim), 100))]
            except (TypeError, ValueError):
                pass
        return Response(self.get_serializer(rows, many=True).data)


class NcmViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Ncm.objects.all()
    serializer_class = NcmSerializer

    def get_queryset(self):
        qs = super().get_queryset().order_by('codigo')
        ativo_param = self.request.query_params.get('ativo')
        if ativo_param is None:
            qs = qs.filter(ativo=True)
        else:
            flag = str(ativo_param).strip().lower() in {'1', 'true', 'sim', 'yes'}
            qs = qs.filter(ativo=flag)
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            from django.db.models import Q

            qs = qs.filter(Q(codigo__icontains=search) | Q(descricao__icontains=search))
        limit = self.request.query_params.get('limit')
        if limit:
            try:
                max_items = max(1, min(int(limit), 100))
                qs = qs[:max_items]
            except (TypeError, ValueError):
                pass
        return qs
