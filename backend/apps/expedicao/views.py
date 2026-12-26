from __future__ import annotations

import mimetypes

from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination
from nexus_erp.view_mixins import FriendlyDestroyMixin

from apps.cadastros.models import Colaborador
from apps.core.empresa_escopo import (
    EmpresaEscopoMixin,
    empresas_acessiveis,
    resolver_empresa_ativa,
    resolver_empresa_nexus,
)
from apps.expedicao.etiquetas import ExpedicaoEtiquetaErro, gerar_etiquetas_pdf
from apps.expedicao.models import (
    AvisoClienteExpedicao,
    Expedicao,
    ExpedicaoEvento,
    ItemExpedicao,
    StatusExpedicao,
    TipoEventoExpedicao,
)
from apps.expedicao.romaneio import ExpedicaoRomaneioErro, gerar_romaneio_pdf
from apps.expedicao.serializers import (
    AvisoClienteExpedicaoSerializer,
    ExpedicaoAlterarStatusSerializer,
    ExpedicaoCancelarSerializer,
    ExpedicaoCarregarItensSerializer,
    ExpedicaoEventoSerializer,
    ExpedicaoRegistrarCanhotoSerializer,
    ExpedicaoSerializer,
    ItemExpedicaoSerializer,
)
from apps.expedicao.services.expedicao_service import (
    ExpedicaoErro,
    adicionar_item_expedicao,
    alterar_status_expedicao,
    atualizar_expedicao,
    atualizar_item_expedicao,
    buscar_opcoes_vinculos_expedicao,
    cancelar_expedicao,
    carregar_itens_origem_expedicao,
    conferir_todos_itens_expedicao,
    criar_expedicao,
    excluir_expedicao_rascunho,
    montar_prefill_origem_expedicao,
    registrar_canhoto_expedicao,
    remover_item_expedicao,
    resumo_expedicoes_por_status,
    resumo_itens_expedicao,
    sincronizar_numeracao_nfe_explicitamente,
)


class ExpedicaoViewSet(
    EmpresaEscopoMixin, FriendlyDestroyMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet,
):
    # Multiempresa + RBAC: mesmo módulo do canhoto/estoque avançado.
    rbac_modulo = 'estoque-logistica'
    empresa_campo = 'empresa'
    queryset = (
        Expedicao.objects.select_related(
            'empresa',
            'cliente',
            'fornecedor',
            'transportadora',
            'pedido_venda',
            'pedido_compra',
            'faturamento',
            'nfe_saida',
            'alocacao_atendimento',
            'nfe_entrada',
            'cte_entrada',
            'criado_por',
            'canhoto_registrado_por',
        )
        .annotate(
            _itens_total=Count('itens', distinct=True),
            _itens_conferidos=Count('itens', filter=Q(itens__conferido=True), distinct=True),
        )
        .all()
    )
    serializer_class = ExpedicaoSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params

        search = (p.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(codigo__icontains=search)
                | Q(cliente__razao_social__icontains=search)
                | Q(fornecedor__razao_social__icontains=search)
                | Q(transportadora__razao_social__icontains=search)
                | Q(motorista_nome__icontains=search)
                | Q(placa_veiculo__icontains=search)
                | Q(observacoes__icontains=search)
                | Q(ocorrencia_descricao__icontains=search),
            )

        status_f = (p.get('status') or '').strip()
        if status_f:
            qs = qs.filter(status=status_f)

        tipo = (p.get('tipo_operacao') or '').strip()
        if tipo:
            qs = qs.filter(tipo_operacao=tipo)

        for param, campo in (
            ('cliente_id', 'cliente_id'),
            ('fornecedor_id', 'fornecedor_id'),
            ('transportadora_id', 'transportadora_id'),
            ('pedido_venda_id', 'pedido_venda_id'),
            ('pedido_compra_id', 'pedido_compra_id'),
            ('faturamento_id', 'faturamento_id'),
            ('nfe_saida_id', 'nfe_saida_id'),
            ('alocacao_atendimento_id', 'alocacao_atendimento_id'),
            ('nfe_entrada_id', 'nfe_entrada_id'),
            ('cte_entrada_id', 'cte_entrada_id'),
        ):
            val = (p.get(param) or '').strip()
            if val.isdigit():
                qs = qs.filter(**{campo: int(val)})

        motorista = (p.get('motorista') or '').strip()
        if motorista:
            qs = qs.filter(
                Q(motorista_nome__icontains=motorista) | Q(transportadora__razao_social__icontains=motorista),
            )

        def _filtro_periodo(inicio_key: str, fim_key: str, campo: str):
            nonlocal qs
            di = parse_date((p.get(inicio_key) or '').strip())
            df = parse_date((p.get(fim_key) or '').strip())
            if di:
                qs = qs.filter(**{f'{campo}__gte': di})
            if df:
                qs = qs.filter(**{f'{campo}__lte': df})

        _filtro_periodo('prev_retirada_de', 'prev_retirada_ate', 'data_prevista_retirada')
        _filtro_periodo('prev_entrega_de', 'prev_entrega_ate', 'data_prevista_entrega')

        entrega_de = parse_datetime((p.get('entrega_real_de') or '').strip())
        entrega_ate = parse_datetime((p.get('entrega_real_ate') or '').strip())
        if entrega_de:
            qs = qs.filter(data_hora_entrega_real__gte=entrega_de)
        if entrega_ate:
            qs = qs.filter(data_hora_entrega_real__lte=entrega_ate)

        atraso_raw = (p.get('atrasadas') or p.get('atraso') or '').strip().lower()
        if atraso_raw in ('1', 'true', 'sim', 'yes'):
            qs = qs.filter(data_prevista_entrega__lt=timezone.localdate()).exclude(
                status__in=(StatusExpedicao.ENTREGUE_CLIENTE, StatusExpedicao.CANCELADO),
            )

        return aplicar_ordering(
            qs,
            p.get('ordering'),
            {
                'codigo': 'codigo',
                'status': 'status',
                'tipo_operacao': 'tipo_operacao',
                'criado_em': 'criado_em',
                'data_prevista_retirada': 'data_prevista_retirada',
                'data_prevista_entrega': 'data_prevista_entrega',
                'data_hora_entrega_real': 'data_hora_entrega_real',
            },
            '-criado_em',
        )

    def _empresa_padrao_id(self):
        ativa = resolver_empresa_ativa(self.request, self.request.user)
        if ativa is not None:
            return ativa.pk
        # Consolidado: Nexus se acessível, senão a primeira acessível —
        # nunca criar em empresa proibida para usuário restrito.
        acessiveis = empresas_acessiveis(self.request.user)
        padrao = resolver_empresa_nexus()
        if padrao is not None and any(e.pk == padrao.pk for e in acessiveis):
            return padrao.pk
        return acessiveis[0].pk if acessiveis else None

    def _expedicao_no_escopo(self, pk, only=None):
        # Actions de detalhe não podem furar o escopo de empresa via
        # get_object_or_404 direto no model.
        qs = self.aplicar_escopo_empresa(Expedicao.objects.all())
        if only:
            qs = qs.only(*only)
        return get_object_or_404(qs, pk=pk)

    def _resumo_no_escopo(self):
        empresas_ids = list(
            self.aplicar_escopo_empresa(Expedicao.objects.all())
            .order_by()
            .values_list('empresa_id', flat=True)
            .distinct()
        )
        return resumo_expedicoes_por_status(empresas_ids=empresas_ids)

    def create(self, request, *args, **kwargs):
        try:
            exp = criar_expedicao(
                request.data,
                usuario=request.user,
                empresa_padrao_id=self._empresa_padrao_id(),
            )
        except (ExpedicaoErro, ValueError) as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            self.get_serializer(exp).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            exp = atualizar_expedicao(instance, request.data, usuario=request.user)
        except (ExpedicaoErro, ValueError) as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(exp).data)

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            excluir_expedicao_rascunho(instance, usuario=request.user)
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        if isinstance(response.data, dict) and 'results' in response.data:
            response.data['resumo'] = self._resumo_no_escopo()
        return response

    @action(detail=True, methods=['post'], url_path='sincronizar-numeracao-nfe')
    def sincronizar_numeracao_nfe(self, request, pk=None):
        """Aplica o código EXP-... na numeração de volumes da NF-e em rascunho (respeitando modFrete != 9)."""
        exp = self.get_object()
        try:
            exp = sincronizar_numeracao_nfe_explicitamente(exp, usuario=request.user)
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(exp).data)

    @action(detail=True, methods=['post'], url_path='etiquetas-pdf')
    def etiquetas_pdf(self, request, pk=None):
        self._expedicao_no_escopo(pk, only=('id',))
        try:
            return gerar_etiquetas_pdf(int(pk))
        except Expedicao.DoesNotExist:
            return Response({'ok': False, 'mensagem': 'Expedição não encontrada.'}, status=status.HTTP_404_NOT_FOUND)
        except ExpedicaoEtiquetaErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get'], url_path='romaneio-pdf')
    def romaneio_pdf(self, request, pk=None):
        """Gera Romaneio / Packing List PDF (A4) somente leitura."""
        self._expedicao_no_escopo(pk, only=('id',))
        try:
            return gerar_romaneio_pdf(int(pk))
        except Expedicao.DoesNotExist:
            return Response({'ok': False, 'mensagem': 'Expedição não encontrada.'}, status=status.HTTP_404_NOT_FOUND)
        except ExpedicaoRomaneioErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=True,
        methods=['post'],
        url_path='canhoto',
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def registrar_canhoto(self, request, pk=None):
        """Registra canhoto/comprovante de entrega (JSON ou multipart/form-data com arquivo opcional)."""
        exp = self.get_object()
        ser = ExpedicaoRegistrarCanhotoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        arquivo = request.FILES.get('canhoto_arquivo')
        try:
            exp = registrar_canhoto_expedicao(
                exp,
                recebedor_nome=ser.validated_data['recebedor_nome'],
                recebedor_documento=ser.validated_data.get('recebedor_documento') or '',
                canhoto_observacao=ser.validated_data.get('canhoto_observacao') or '',
                data_hora_entrega_real=ser.validated_data.get('data_hora_entrega_real'),
                marcar_entregue=bool(ser.validated_data.get('marcar_entregue', False)),
                arquivo=arquivo,
                usuario=request.user,
            )
        except (ExpedicaoErro, ValueError) as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(exp).data)

    @action(detail=True, methods=['get'], url_path='canhoto-arquivo')
    def canhoto_arquivo(self, request, pk=None):
        """Retorna o arquivo de comprovante anexado ao canhoto da expedição."""
        exp = self._expedicao_no_escopo(pk, only=('id', 'codigo', 'canhoto_arquivo'))
        self.check_object_permissions(request, exp)
        if not exp.canhoto_arquivo or not exp.canhoto_arquivo.name:
            return Response(
                {'ok': False, 'mensagem': 'Nenhum comprovante anexado a esta expedição.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            with exp.canhoto_arquivo.open('rb') as fh:
                conteudo = fh.read()
        except OSError:
            return Response(
                {'ok': False, 'mensagem': 'Arquivo de comprovante indisponível no armazenamento.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        nome = exp.canhoto_arquivo.name.rsplit('/', 1)[-1]
        ctype, _ = mimetypes.guess_type(nome)
        resp = HttpResponse(conteudo, content_type=ctype or 'application/octet-stream')
        resp['Content-Disposition'] = f'inline; filename="{nome}"'
        return resp

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        return Response(self._resumo_no_escopo())

    @action(detail=False, methods=['get'], url_path='preencher-origem')
    def preencher_origem(self, request):
        """Pré-preenchimento assistido a partir de NF-e Saída, Pedido de Venda ou Alocação (sem N+1)."""
        def _opt_int(key: str) -> int | None:
            raw = (request.query_params.get(key) or '').strip()
            return int(raw) if raw.isdigit() and int(raw) > 0 else None

        try:
            data = montar_prefill_origem_expedicao(
                nfe_saida_id=_opt_int('nfe_saida_id'),
                pedido_venda_id=_opt_int('pedido_venda_id'),
                alocacao_atendimento_id=_opt_int('alocacao_atendimento_id'),
            )
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(data)

    @action(detail=False, methods=['get'], url_path='opcoes-vinculos')
    def opcoes_vinculos(self, request):
        """Autocomplete leve de vínculos operacionais para a página dedicada da Expedição."""
        tipo = (request.query_params.get('tipo') or '').strip()
        search = (request.query_params.get('search') or '').strip()
        raw_limit = (request.query_params.get('limit') or '20').strip()
        limit = int(raw_limit) if raw_limit.isdigit() else 20
        raw_pv = (request.query_params.get('pedido_venda_id') or '').strip()
        pedido_venda_id = int(raw_pv) if raw_pv.isdigit() and int(raw_pv) > 0 else None
        try:
            itens = buscar_opcoes_vinculos_expedicao(
                tipo=tipo,
                search=search,
                limit=limit,
                pedido_venda_id=pedido_venda_id,
            )
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(itens)

    @action(detail=True, methods=['post'], url_path='alterar-status')
    def alterar_status(self, request, pk=None):
        exp = self.get_object()
        ser = ExpedicaoAlterarStatusSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            exp = alterar_status_expedicao(
                exp,
                status=ser.validated_data['status'],
                ocorrencia_descricao=ser.validated_data.get('ocorrencia_descricao') or '',
                usuario=request.user,
            )
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(exp).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        exp = self.get_object()
        ser = ExpedicaoCancelarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            exp = cancelar_expedicao(exp, motivo=ser.validated_data.get('motivo') or '', usuario=request.user)
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(exp).data)

    @action(detail=True, methods=['get', 'post'], url_path='avisos-cliente')
    def avisos_cliente(self, request, pk=None):
        """Registro de aviso ao cliente (saída/entrega). Nada é enviado."""
        expedicao = self._expedicao_no_escopo(pk)
        self.check_object_permissions(request, expedicao)
        if request.method == 'GET':
            qs = expedicao.avisos_cliente.select_related('registrado_por').all()
            return Response(AvisoClienteExpedicaoSerializer(qs, many=True).data)
        ser = AvisoClienteExpedicaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        mensagem = (ser.validated_data.get('mensagem') or '').strip()
        if not mensagem:
            tipo = ser.validated_data.get('tipo') or 'SAIDA'
            cliente_nome = (
                expedicao.cliente.razao_social if expedicao.cliente_id else 'cliente'
            )
            if tipo == 'ENTREGA':
                mensagem = f'Olá, {cliente_nome}: sua entrega da expedição {expedicao.codigo} foi realizada.'
            elif tipo == 'OCORRENCIA':
                mensagem = f'Olá, {cliente_nome}: tivemos uma ocorrência na expedição {expedicao.codigo} e já estamos tratando.'
            else:
                mensagem = f'Olá, {cliente_nome}: seu pedido saiu para entrega (expedição {expedicao.codigo}).'
        aviso = ser.save(
            expedicao=expedicao,
            cliente_id=expedicao.cliente_id,
            mensagem=mensagem,
            registrado_por=request.user if request.user.is_authenticated else None,
        )
        ExpedicaoEvento.objects.create(
            expedicao=expedicao,
            tipo=TipoEventoExpedicao.AVISO_CLIENTE,
            descricao=f'Cliente avisado ({aviso.get_tipo_display()} via {aviso.get_canal_display()}).',
            dados={'aviso_id': aviso.id, 'canal': aviso.canal},
            usuario=request.user if request.user.is_authenticated else None,
        )
        return Response(
            AvisoClienteExpedicaoSerializer(aviso).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['get'], url_path='eventos')
    def eventos(self, request, pk=None):
        """Trilha append-only de eventos operacionais da expedição (sem N+1)."""
        expedicao = self._expedicao_no_escopo(pk, only=('id',))
        self.check_object_permissions(request, expedicao)
        qs = (
            ExpedicaoEvento.objects.filter(expedicao_id=expedicao.pk)
            .select_related('usuario')
            .prefetch_related(
                Prefetch(
                    'usuario__colaborador_vinculado',
                    queryset=Colaborador.objects.order_by('-ativo', '-pk'),
                ),
            )
            .order_by('-criado_em', '-id')
        )
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = ExpedicaoEventoSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ExpedicaoEventoSerializer(qs, many=True)
        return Response(serializer.data)

    def _itens_queryset(self, expedicao_id: int):
        return (
            ItemExpedicao.objects.filter(expedicao_id=expedicao_id)
            .select_related('produto', 'conferido_por')
            .prefetch_related(
                Prefetch(
                    'conferido_por__colaborador_vinculado',
                    queryset=Colaborador.objects.order_by('-ativo', '-pk'),
                ),
            )
            .order_by('id')
        )

    @action(detail=True, methods=['get', 'post'], url_path='itens')
    def itens(self, request, pk=None):
        """Lista ou adiciona itens operacionais/conferência da expedição (sem N+1)."""
        expedicao = self._expedicao_no_escopo(
            pk,
            only=('id', 'status', 'nfe_saida_id', 'pedido_venda_id', 'alocacao_atendimento_id'),
        )
        self.check_object_permissions(request, expedicao)

        if request.method == 'POST':
            try:
                item = adicionar_item_expedicao(expedicao, request.data, usuario=request.user)
            except (ExpedicaoErro, ValueError) as exc:
                return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            item_loaded = self._itens_queryset(expedicao.pk).get(pk=item.pk)
            return Response(ItemExpedicaoSerializer(item_loaded).data, status=status.HTTP_201_CREATED)

        itens = list(self._itens_queryset(expedicao.pk))
        return Response(
            {
                'results': ItemExpedicaoSerializer(itens, many=True).data,
                'resumo': resumo_itens_expedicao(itens),
            },
        )

    @action(detail=True, methods=['post'], url_path='itens/carregar-origem')
    def carregar_itens_origem(self, request, pk=None):
        """Carrega itens da NF-e Saída, Pedido de Venda ou Alocação sem alterar estoque."""
        expedicao = self._expedicao_no_escopo(
            pk,
            only=('id', 'status', 'nfe_saida_id', 'pedido_venda_id', 'alocacao_atendimento_id'),
        )
        self.check_object_permissions(request, expedicao)
        ser = ExpedicaoCarregarItensSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            resultado = carregar_itens_origem_expedicao(
                expedicao,
                origem=ser.validated_data['origem'],
                substituir=ser.validated_data['substituir'],
                usuario=request.user,
            )
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        itens = list(self._itens_queryset(expedicao.pk))
        return Response(
            {
                **resultado,
                'results': ItemExpedicaoSerializer(itens, many=True).data,
                'resumo': resumo_itens_expedicao(itens),
            },
        )

    @action(detail=True, methods=['post'], url_path='itens/conferir-todos')
    def conferir_todos_itens(self, request, pk=None):
        """Marca todos os itens pendentes da expedição como conferidos em lote."""
        expedicao = self._expedicao_no_escopo(pk, only=('id', 'status'))
        self.check_object_permissions(request, expedicao)
        try:
            resultado = conferir_todos_itens_expedicao(expedicao, usuario=request.user)
        except ExpedicaoErro as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        itens = list(self._itens_queryset(expedicao.pk))
        return Response(
            {
                **resultado,
                'results': ItemExpedicaoSerializer(itens, many=True).data,
                'resumo': resumo_itens_expedicao(itens),
            },
        )

    @action(detail=True, methods=['patch', 'delete'], url_path=r'itens/(?P<item_id>[0-9]+)')
    def item_detalhe(self, request, pk=None, item_id=None):
        """Atualiza conferência/quantidade ou remove item da expedição."""
        expedicao = self._expedicao_no_escopo(pk, only=('id', 'status'))
        self.check_object_permissions(request, expedicao)
        item = get_object_or_404(ItemExpedicao, pk=int(item_id), expedicao_id=expedicao.pk)

        if request.method == 'DELETE':
            try:
                remover_item_expedicao(expedicao, item, usuario=request.user)
            except ExpedicaoErro as exc:
                return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return Response(status=status.HTTP_204_NO_CONTENT)

        try:
            item = atualizar_item_expedicao(expedicao, item, request.data, usuario=request.user)
        except (ExpedicaoErro, ValueError) as exc:
            return Response({'ok': False, 'mensagem': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        item_loaded = self._itens_queryset(expedicao.pk).get(pk=item.pk)
        return Response(ItemExpedicaoSerializer(item_loaded).data)
