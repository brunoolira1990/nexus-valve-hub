from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Count, Max, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status as drf_status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination

from apps.cadastros.models import Cliente, Colaborador
from apps.comercial.models import PedidoVenda, Proposta
from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.crm.services.ponte import (
    aplicar_escopo_empresa_qs,
    cliente_visivel_ao_vendedor_externo,
    converter_lead_em_oportunidade,
    gerar_proposta_da_oportunidade,
    historico_unificado_cliente,
    rastreabilidade_oportunidade,
    restringir_atividades_ao_vendedor_externo,
    restringir_conversoes_ao_vendedor_externo,
    restringir_leads_ao_vendedor_externo,
    restringir_oportunidades_ao_vendedor_externo,
    serializar_conversao,
)
from apps.notificacoes.events import notificar_atividade_vencida
from apps.crm.services.ciclo_comercial import (
    registrar_historico_oportunidade,
    sincronizar_criacao_oportunidade_no_crm,
)

from .models import (
    Atividade,
    ConversaoCrmComercial,
    HistoricoLead,
    HistoricoOportunidade,
    ItemOportunidade,
    Lead,
    Oportunidade,
    StakeholderOportunidade,
)
from .serializers import (
    AtividadeSerializer,
    ConversaoCrmComercialSerializer,
    HistoricoLeadSerializer,
    HistoricoOportunidadeSerializer,
    ItemOportunidadeSerializer,
    LeadSerializer,
    NotaOportunidadeCreateSerializer,
    OportunidadeSerializer,
    StakeholderOportunidadeSerializer,
)


def _exigir_modulo_crm(request):
    """RBAC M2 nas function views do CRM (dashboard/conta)."""
    from apps.core.rbac import modulos_do_usuario

    if 'crm' not in modulos_do_usuario(request.user):
        return Response(
            {'detail': 'Você não tem permissão para acessar este módulo.'},
            status=drf_status.HTTP_403_FORBIDDEN,
        )
    return None


def registrar_historico_lead(*, lead, evento, titulo, descricao='', atividade=None, realizado_por=None, dados=None):
    if not lead:
        return
    HistoricoLead.objects.create(
        lead=lead,
        evento=evento,
        titulo=titulo,
        descricao=descricao,
        atividade=atividade,
        realizado_por=realizado_por,
        dados=dados or {},
    )


class LeadViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'crm'
    queryset = Lead.objects.select_related('responsavel', 'cliente', 'empresa').prefetch_related('oportunidades').all()
    serializer_class = LeadSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    search_fields = ('nome', 'cnpj', 'nome_contato', 'email', 'telefone')
    ordering_fields = ('nome', 'status', 'origem', 'criado_em', 'atualizado_em')
    ordering_map = {
        'nome': 'nome',
        '-nome': '-nome',
        'status': 'status',
        '-status': '-status',
        'criado_em': 'criado_em',
        '-criado_em': '-criado_em',
        'atualizado_em': 'atualizado_em',
        '-atualizado_em': '-atualizado_em',
    }

    def get_queryset(self):
        queryset = restringir_leads_ao_vendedor_externo(
            super().get_queryset(), self.request.user,
        )
        params = self.request.query_params
        status = params.get('status')
        origem = params.get('origem')
        responsavel_id = params.get('responsavel_id')
        if status:
            queryset = queryset.filter(status=status)
        if origem:
            queryset = queryset.filter(origem=origem)
        if responsavel_id:
            queryset = queryset.filter(responsavel_id=responsavel_id)
        search = (params.get('search') or '').strip()
        if search:
            queryset = queryset.filter(
                Q(nome__icontains=search)
                | Q(cnpj__icontains=search)
                | Q(nome_contato__icontains=search)
                | Q(email__icontains=search)
                | Q(telefone__icontains=search)
            )
        return aplicar_ordering(
            queryset,
            params.get('ordering'),
            self.ordering_map,
            '-atualizado_em',
        )

    def perform_create(self, serializer):
        if not serializer.validated_data.get('empresa'):
            empresa = self.empresa_ativa_da_requisicao()
            lead = serializer.save(empresa=empresa) if empresa else serializer.save()
        else:
            lead = serializer.save()
        registrar_historico_lead(
            lead=lead,
            evento=HistoricoLead.Evento.CRIADO,
            titulo='Lead criado',
            descricao='Lead incluído no CRM.',
            realizado_por=getattr(self.request.user, 'colaborador', None),
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        status_anterior = instance.status
        responsavel_anterior = instance.responsavel_id
        cliente_anterior = instance.cliente_id
        lead = serializer.save()
        realizado_por = getattr(self.request.user, 'colaborador', None)
        if status_anterior != lead.status:
            registrar_historico_lead(
                lead=lead,
                evento=HistoricoLead.Evento.STATUS_ALTERADO,
                titulo='Status do lead alterado',
                descricao=f'{status_anterior} → {lead.status}',
                realizado_por=realizado_por,
                dados={'de': status_anterior, 'para': lead.status},
            )
        if responsavel_anterior != lead.responsavel_id:
            registrar_historico_lead(
                lead=lead,
                evento=HistoricoLead.Evento.RESPONSAVEL_ALTERADO,
                titulo='Responsável do lead alterado',
                realizado_por=realizado_por,
                dados={'de': responsavel_anterior, 'para': lead.responsavel_id},
            )
        if cliente_anterior != lead.cliente_id:
            registrar_historico_lead(
                lead=lead,
                evento=(
                    HistoricoLead.Evento.CONVERSAO
                    if lead.cliente_id
                    else HistoricoLead.Evento.OUTRO
                ),
                titulo=(
                    'Cliente vinculado ao lead'
                    if lead.cliente_id
                    else 'Vínculo de cliente removido do lead'
                ),
                descricao=(
                    f'Cliente "{lead.cliente.razao_social}" vinculado ao lead.'
                    if lead.cliente_id and lead.cliente
                    else 'Vínculo de cliente removido.'
                ),
                realizado_por=realizado_por,
                dados={
                    'tipo_evento_crm': 'CLIENTE_VINCULADO',
                    'de': cliente_anterior,
                    'para': lead.cliente_id,
                },
            )


    @action(detail=True, methods=['post'], url_path='converter-oportunidade')
    def converter_oportunidade(self, request, pk=None):
        """Ponte M8: lead → oportunidade sem redigitar (idempotente)."""
        lead = self.get_object()
        dados = request.data if isinstance(request.data, dict) else {}
        oportunidade, criada = converter_lead_em_oportunidade(
            lead, usuario=request.user, dados=dados,
            forcar=_flag_verdadeira(dados.get('forcar')),
        )
        return Response(
            {
                'oportunidade_id': oportunidade.pk,
                'oportunidade_titulo': oportunidade.titulo,
                'criada': criada,
                'lead_id': lead.pk,
                'origem': lead.origem,
            },
            status=drf_status.HTTP_201_CREATED if criada else drf_status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='gerar-proposta')
    def gerar_proposta(self, request, pk=None):
        """Ponte M8: lead → oportunidade → proposta numa ação só."""
        lead = self.get_object()
        dados = request.data if isinstance(request.data, dict) else {}
        oportunidade, _criada = converter_lead_em_oportunidade(
            lead, usuario=request.user, dados=dados,
        )
        try:
            proposta = gerar_proposta_da_oportunidade(
                oportunidade, usuario=request.user, request=request, dados=dados,
            )
        except Exception as exc:  # ValidationError do serializer da proposta
            detalhe = getattr(exc, 'detail', None)
            return Response(
                detalhe if isinstance(detalhe, dict) else {'detail': str(exc)},
                status=drf_status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                'proposta_id': proposta.pk,
                'proposta_numero': proposta.numero,
                'oportunidade_id': oportunidade.pk,
                'lead_id': lead.pk,
                'origem': lead.origem,
                'valor_total': float(proposta.valor_total or 0),
            },
            status=drf_status.HTTP_201_CREATED,
        )


def _parse_dias_estagnacao(raw, default: int = 14) -> int:
    try:
        valor = int(str(raw).strip())
        if 1 <= valor <= 365:
            return valor
    except (TypeError, ValueError):
        pass
    return default


def _parse_iso_date(raw) -> date | None:
    texto = (str(raw or '')).strip()[:10]
    if not texto:
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


def _parse_competencia_mes(raw) -> tuple[int, int] | None:
    texto = (str(raw or '')).strip()
    if len(texto) != 7 or texto[4] != '-':
        return None
    try:
        ano = int(texto[:4])
        mes = int(texto[5:7])
        if 1900 <= ano <= 2100 and 1 <= mes <= 12:
            return ano, mes
    except ValueError:
        return None
    return None


def _flag_verdadeira(raw) -> bool:
    return (str(raw or '')).strip().lower() in ('1', 'true', 'sim', 'yes')


class OportunidadeViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'crm'
    queryset = (
        Oportunidade.objects.select_related('lead', 'lead__cliente', 'cliente', 'responsavel', 'empresa')
        .annotate(
            ultima_atividade_em=Max('atividades__atualizado_em'),
            ultimo_historico_em=Max('historicos__criado_em'),
        )
        .prefetch_related('propostas__pedidos_gerados', 'responsavel__vendedores')
        .all()
    )
    serializer_class = OportunidadeSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    search_fields = ('titulo', 'lead__nome', 'cliente__razao_social', 'cliente__nome_fantasia')
    ordering_fields = (
        'titulo',
        'status',
        'etapa',
        'valor_estimado',
        'previsao_fechamento',
        'proxima_acao',
        'criado_em',
        'atualizado_em',
    )
    ordering_map = {
        'titulo': 'titulo',
        '-titulo': '-titulo',
        'status': 'status',
        '-status': '-status',
        'etapa': 'etapa',
        '-etapa': '-etapa',
        'valor_estimado': 'valor_estimado',
        '-valor_estimado': '-valor_estimado',
        'previsao_fechamento': 'previsao_fechamento',
        '-previsao_fechamento': '-previsao_fechamento',
        'atualizado_em': 'atualizado_em',
        '-atualizado_em': '-atualizado_em',
    }

    def get_queryset(self):
        queryset = restringir_oportunidades_ao_vendedor_externo(
            super().get_queryset(), self.request.user,
        )
        if self.action in ('retrieve', 'update', 'partial_update'):
            queryset = queryset.prefetch_related(
                Prefetch(
                    'itens_escopo',
                    queryset=ItemOportunidade.objects.select_related('produto').order_by('ordem', 'id'),
                ),
                Prefetch(
                    'stakeholders',
                    queryset=StakeholderOportunidade.objects.order_by('-principal', 'nome', 'id'),
                ),
            )
        params = self.request.query_params
        status = params.get('status')
        etapa = params.get('etapa')
        responsavel_id = params.get('responsavel_id')
        cliente_id = params.get('cliente_id')
        lead_id = params.get('lead_id')
        if status:
            queryset = queryset.filter(status=status)
        if etapa:
            queryset = queryset.filter(etapa=etapa)
        if responsavel_id:
            queryset = queryset.filter(responsavel_id=responsavel_id)
        if cliente_id:
            queryset = queryset.filter(cliente_id=cliente_id)
        if lead_id:
            queryset = queryset.filter(lead_id=lead_id)
        origem = params.get('origem')
        if origem:
            queryset = queryset.filter(Q(origem=origem) | Q(origem='', lead__origem=origem))
        previsao_inicio = _parse_iso_date(params.get('previsao_inicio'))
        if previsao_inicio is not None:
            queryset = queryset.filter(previsao_fechamento__gte=previsao_inicio)
        previsao_fim = _parse_iso_date(params.get('previsao_fim'))
        if previsao_fim is not None:
            queryset = queryset.filter(previsao_fechamento__lte=previsao_fim)
        previsao_mes_raw = (params.get('previsao_mes') or '').strip()
        if previsao_mes_raw == 'SEM_PREVISAO':
            queryset = queryset.filter(previsao_fechamento__isnull=True)
        else:
            competencia = _parse_competencia_mes(previsao_mes_raw)
            if competencia is not None:
                queryset = queryset.filter(
                    previsao_fechamento__year=competencia[0],
                    previsao_fechamento__month=competencia[1],
                )
        if _flag_verdadeira(params.get('estagnadas')):
            dias_estagnacao = _parse_dias_estagnacao(params.get('dias_estagnacao'))
            limite_estagnacao = timezone.now() - timedelta(days=dias_estagnacao)
            queryset = queryset.filter(
                status=Oportunidade.Status.ABERTA,
                atualizado_em__lt=limite_estagnacao,
            ).filter(
                Q(ultima_atividade_em__isnull=True) | Q(ultima_atividade_em__lt=limite_estagnacao),
                Q(ultimo_historico_em__isnull=True) | Q(ultimo_historico_em__lt=limite_estagnacao),
            )
        search = (params.get('search') or '').strip()
        if search:
            queryset = queryset.filter(
                Q(titulo__icontains=search)
                | Q(lead__nome__icontains=search)
                | Q(cliente__razao_social__icontains=search)
                | Q(cliente__nome_fantasia__icontains=search)
            )
        return aplicar_ordering(
            queryset,
            params.get('ordering'),
            self.ordering_map,
            '-atualizado_em',
        )

    def perform_create(self, serializer):
        if not serializer.validated_data.get('empresa'):
            empresa = self.empresa_ativa_da_requisicao()
            oportunidade = (
                serializer.save(empresa=empresa) if empresa else serializer.save()
            )
        else:
            oportunidade = serializer.save()
        sincronizar_criacao_oportunidade_no_crm(oportunidade, usuario=self.request.user)
        registrar_historico_oportunidade(
            oportunidade_id=oportunidade.pk,
            tipo=HistoricoOportunidade.Tipo.CRIADO,
            titulo='Oportunidade criada',
            descricao=f'Oportunidade "{oportunidade.titulo}" criada na etapa {oportunidade.etapa}.',
            usuario=self.request.user,
            chave_idempotencia=f'opp:criado:{oportunidade.pk}',
            dados={
                'etapa': oportunidade.etapa,
                'status': oportunidade.status,
                'valor_estimado': str(oportunidade.valor_estimado or '0.00'),
                'probabilidade': oportunidade.probabilidade,
            },
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        etapa_anterior = instance.etapa
        status_anterior = instance.status
        valor_anterior = instance.valor_estimado
        oportunidade = serializer.save()

        if etapa_anterior != oportunidade.etapa:
            registrar_historico_oportunidade(
                oportunidade_id=oportunidade.pk,
                tipo=HistoricoOportunidade.Tipo.ETAPA_ALTERADA,
                titulo='Etapa alterada',
                descricao=f'{etapa_anterior} → {oportunidade.etapa}',
                usuario=self.request.user,
                dados={'de': etapa_anterior, 'para': oportunidade.etapa},
            )
        if status_anterior != oportunidade.status:
            desc_status = f'{status_anterior} → {oportunidade.status}'
            if oportunidade.status == Oportunidade.Status.PERDIDA and oportunidade.motivo_perda:
                desc_status += f' (Motivo: {oportunidade.motivo_perda})'
            registrar_historico_oportunidade(
                oportunidade_id=oportunidade.pk,
                tipo=HistoricoOportunidade.Tipo.STATUS_ALTERADO,
                titulo='Status alterado',
                descricao=desc_status,
                usuario=self.request.user,
                dados={
                    'de': status_anterior,
                    'para': oportunidade.status,
                    'motivo_perda': oportunidade.motivo_perda or '',
                },
            )
        if valor_anterior != oportunidade.valor_estimado:
            registrar_historico_oportunidade(
                oportunidade_id=oportunidade.pk,
                tipo=HistoricoOportunidade.Tipo.VALOR_ALTERADO,
                titulo='Valor estimado alterado',
                descricao=f'R$ {valor_anterior} → R$ {oportunidade.valor_estimado}',
                usuario=self.request.user,
                dados={
                    'de': str(valor_anterior or '0.00'),
                    'para': str(oportunidade.valor_estimado or '0.00'),
                },
            )

    @action(detail=True, methods=['get'], url_path='historico')
    def historico(self, request, pk=None):
        """Linha do tempo / feed unificado da oportunidade (sem N+1)."""
        oportunidade = get_object_or_404(Oportunidade.objects.only('id'), pk=pk)
        self.check_object_permissions(request, oportunidade)
        qs = (
            HistoricoOportunidade.objects.filter(oportunidade_id=oportunidade.pk)
            .select_related('usuario')
            .prefetch_related(
                Prefetch(
                    'usuario__colaborador_vinculado',
                    queryset=Colaborador.objects.order_by('-ativo', '-pk'),
                ),
            )
            .order_by('-criado_em', '-id')
        )
        tipo = (request.query_params.get('tipo') or '').strip().upper()
        if tipo:
            qs = qs.filter(tipo=tipo)
        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(titulo__icontains=search) | Q(descricao__icontains=search))

        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = HistoricoOportunidadeSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = HistoricoOportunidadeSerializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='notas')
    def notas(self, request, pk=None):
        """Adiciona uma nota rápida (tipo=NOTA) à linha do tempo da oportunidade."""
        oportunidade = get_object_or_404(Oportunidade.objects.only('id'), pk=pk)
        self.check_object_permissions(request, oportunidade)
        serializer = NotaOportunidadeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        titulo = serializer.validated_data.get('titulo') or 'Nota rápida'
        descricao = serializer.validated_data['descricao']
        registro = HistoricoOportunidade.objects.create(
            oportunidade=oportunidade,
            tipo=HistoricoOportunidade.Tipo.NOTA,
            titulo=titulo,
            descricao=descricao,
            usuario=request.user if getattr(request.user, 'is_authenticated', False) else None,
            dados={'origem': 'nota_rapida'},
        )
        out = HistoricoOportunidadeSerializer(registro)
        return Response(out.data, status=drf_status.HTTP_201_CREATED)

    def _calcular_valor_escopo(self, oportunidade_id: int) -> Decimal:
        total = Decimal('0.00')
        for item in ItemOportunidade.objects.filter(oportunidade_id=oportunidade_id).only(
            'quantidade',
            'valor_unitario_estimado',
        ):
            total += item.valor_total_estimado
        return total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def _aplicar_valor_escopo_oportunidade(self, oportunidade: Oportunidade, usuario=None) -> Decimal:
        total = self._calcular_valor_escopo(oportunidade.pk)
        valor_anterior = oportunidade.valor_estimado
        if valor_anterior != total:
            oportunidade.valor_estimado = total
            oportunidade.save(update_fields=['valor_estimado', 'atualizado_em'])
            registrar_historico_oportunidade(
                oportunidade_id=oportunidade.pk,
                tipo=HistoricoOportunidade.Tipo.VALOR_ALTERADO,
                titulo='Valor estimado atualizado pelo escopo técnico',
                descricao=f'R$ {valor_anterior} → R$ {total}',
                usuario=usuario,
                dados={
                    'de': str(valor_anterior or '0.00'),
                    'para': str(total),
                    'origem': 'escopo_tecnico',
                },
            )
        return total

    @action(detail=True, methods=['get', 'post'], url_path='itens-escopo')
    def itens_escopo(self, request, pk=None):
        """Lista ou adiciona itens do escopo técnico estimado da oportunidade (sem N+1)."""
        oportunidade = get_object_or_404(Oportunidade, pk=pk)
        self.check_object_permissions(request, oportunidade)

        if request.method == 'GET':
            qs = (
                ItemOportunidade.objects.filter(oportunidade_id=oportunidade.pk)
                .select_related('produto')
                .order_by('ordem', 'id')
            )
            itens = list(qs)
            total = sum((it.valor_total_estimado for it in itens), Decimal('0.00')).quantize(
                Decimal('0.01'),
                rounding=ROUND_HALF_UP,
            )
            return Response(
                {
                    'count': len(itens),
                    'valor_escopo_estimado': float(total),
                    'results': ItemOportunidadeSerializer(itens, many=True).data,
                },
            )

        serializer = ItemOportunidadeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ordem = serializer.validated_data.get('ordem')
        if ordem is None or ('ordem' not in request.data):
            max_ordem = (
                ItemOportunidade.objects.filter(oportunidade_id=oportunidade.pk)
                .aggregate(m=Max('ordem'))
                .get('m')
            )
            ordem = (max_ordem + 1) if max_ordem is not None else 1
        item = serializer.save(oportunidade=oportunidade, ordem=ordem)

        if _flag_verdadeira(request.data.get('atualizar_valor_estimado')):
            total = self._aplicar_valor_escopo_oportunidade(oportunidade, usuario=request.user)
        else:
            total = self._calcular_valor_escopo(oportunidade.pk)

        item = ItemOportunidade.objects.select_related('produto').get(pk=item.pk)
        payload = dict(ItemOportunidadeSerializer(item).data)
        payload['valor_escopo_estimado'] = float(total)
        payload['oportunidade_valor_estimado'] = str(oportunidade.valor_estimado)
        return Response(payload, status=drf_status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=['patch', 'delete'],
        url_path=r'itens-escopo/(?P<item_id>[0-9]+)',
    )
    def item_escopo_detalhe(self, request, pk=None, item_id=None):
        """Atualiza ou remove um item específico do escopo técnico da oportunidade."""
        oportunidade = get_object_or_404(Oportunidade, pk=pk)
        self.check_object_permissions(request, oportunidade)
        item = get_object_or_404(
            ItemOportunidade.objects.select_related('produto'),
            pk=item_id,
            oportunidade_id=oportunidade.pk,
        )

        if request.method == 'DELETE':
            item.delete()
            if _flag_verdadeira(request.query_params.get('atualizar_valor_estimado')):
                total = self._aplicar_valor_escopo_oportunidade(oportunidade, usuario=request.user)
            else:
                total = self._calcular_valor_escopo(oportunidade.pk)
            return Response(
                {
                    'deleted': True,
                    'valor_escopo_estimado': float(total),
                    'oportunidade_valor_estimado': str(oportunidade.valor_estimado),
                },
                status=drf_status.HTTP_200_OK,
            )

        serializer = ItemOportunidadeSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = serializer.save()

        if _flag_verdadeira(request.data.get('atualizar_valor_estimado')):
            total = self._aplicar_valor_escopo_oportunidade(oportunidade, usuario=request.user)
        else:
            total = self._calcular_valor_escopo(oportunidade.pk)

        item = ItemOportunidade.objects.select_related('produto').get(pk=item.pk)
        payload = dict(ItemOportunidadeSerializer(item).data)
        payload['valor_escopo_estimado'] = float(total)
        payload['oportunidade_valor_estimado'] = str(oportunidade.valor_estimado)
        return Response(payload, status=drf_status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='aplicar-valor-escopo')
    def aplicar_valor_escopo(self, request, pk=None):
        """Atualiza valor_estimado da oportunidade com a soma atual dos itens do escopo técnico."""
        oportunidade = get_object_or_404(Oportunidade, pk=pk)
        self.check_object_permissions(request, oportunidade)
        total = self._aplicar_valor_escopo_oportunidade(oportunidade, usuario=request.user)
        return Response(
            {
                'oportunidade_id': oportunidade.pk,
                'valor_estimado': str(total),
                'valor_escopo_estimado': float(total),
            },
            status=drf_status.HTTP_200_OK,
        )

    @action(detail=True, methods=['get', 'post'], url_path='stakeholders')
    def stakeholders(self, request, pk=None):
        """Lista ou adiciona stakeholders/contatos do negócio na oportunidade (sem N+1)."""
        oportunidade = get_object_or_404(Oportunidade.objects.only('id'), pk=pk)
        self.check_object_permissions(request, oportunidade)

        if request.method == 'GET':
            itens = list(
                StakeholderOportunidade.objects.filter(oportunidade_id=oportunidade.pk).order_by(
                    '-principal',
                    'nome',
                    'id',
                ),
            )
            return Response(
                {
                    'count': len(itens),
                    'results': StakeholderOportunidadeSerializer(itens, many=True).data,
                },
            )

        serializer = StakeholderOportunidadeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        stakeholder = serializer.save(oportunidade=oportunidade)
        if stakeholder.principal:
            StakeholderOportunidade.objects.filter(
                oportunidade_id=oportunidade.pk,
                principal=True,
            ).exclude(pk=stakeholder.pk).update(principal=False)
        return Response(
            StakeholderOportunidadeSerializer(stakeholder).data,
            status=drf_status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=['patch', 'delete'],
        url_path=r'stakeholders/(?P<stakeholder_id>[0-9]+)',
    )
    def stakeholder_detalhe(self, request, pk=None, stakeholder_id=None):
        """Atualiza ou remove um stakeholder específico da oportunidade."""
        oportunidade = get_object_or_404(Oportunidade.objects.only('id'), pk=pk)
        self.check_object_permissions(request, oportunidade)
        stakeholder = get_object_or_404(
            StakeholderOportunidade,
            pk=stakeholder_id,
            oportunidade_id=oportunidade.pk,
        )

        if request.method == 'DELETE':
            stakeholder.delete()
            return Response({'deleted': True}, status=drf_status.HTTP_200_OK)

        serializer = StakeholderOportunidadeSerializer(stakeholder, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        stakeholder = serializer.save()
        if stakeholder.principal:
            StakeholderOportunidade.objects.filter(
                oportunidade_id=oportunidade.pk,
                principal=True,
            ).exclude(pk=stakeholder.pk).update(principal=False)
        return Response(
            StakeholderOportunidadeSerializer(stakeholder).data,
            status=drf_status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='gerar-proposta')
    def gerar_proposta(self, request, pk=None):
        """Ponte M8: oportunidade → proposta com cliente/itens do escopo."""
        oportunidade = self.get_object()
        dados = request.data if isinstance(request.data, dict) else {}
        try:
            proposta = gerar_proposta_da_oportunidade(
                oportunidade, usuario=request.user, request=request, dados=dados,
            )
        except Exception as exc:
            detalhe = getattr(exc, 'detail', None)
            return Response(
                detalhe if isinstance(detalhe, dict) else {'detail': str(exc)},
                status=drf_status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                'proposta_id': proposta.pk,
                'proposta_numero': proposta.numero,
                'oportunidade_id': oportunidade.pk,
                'lead_id': oportunidade.lead_id,
                'origem': oportunidade.origem_efetiva,
                'valor_total': float(proposta.valor_total or 0),
                'itens': proposta.itens.count(),
            },
            status=drf_status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['get'], url_path='rastreabilidade')
    def rastreabilidade(self, request, pk=None):
        """Cadeia lead → oportunidade → propostas → pedidos → NF-e."""
        oportunidade = self.get_object()
        return Response(rastreabilidade_oportunidade(oportunidade))

    @action(detail=False, methods=['get'], url_path='resumo-funil')
    def resumo_funil(self, request):
        """Resumo de funil por etapa, receita ponderada, forecast, responsáveis e estagnação."""
        hoje = timezone.localdate()
        agora = timezone.now()
        dias_estagnacao = _parse_dias_estagnacao(request.query_params.get('dias_estagnacao'))
        qs = self.get_queryset()
        centavo = Decimal('0.01')
        cem = Decimal('100')

        por_etapa_map = {
            codigo: {
                'etapa': codigo,
                'label': label,
                'quantidade': 0,
                'valor_total': Decimal('0.00'),
                'receita_ponderada': Decimal('0.00'),
                'estagnadas': 0,
            }
            for codigo, label in Oportunidade.Etapa.choices
        }
        por_responsavel_map: dict[int | None, dict] = {}
        forecast_mensal_map: dict[str, dict] = {}

        total_abertas = 0
        total_ganhas = 0
        total_perdidas = 0
        valor_total_aberto = Decimal('0.00')
        receita_ponderada_total = Decimal('0.00')
        proximas_acoes_atrasadas = 0
        proximas_acoes_hoje = 0
        previsoes_vencidas = 0
        estagnadas_total = 0

        for opp in qs.values(
            'id',
            'status',
            'etapa',
            'responsavel_id',
            'responsavel__nome',
            'valor_estimado',
            'probabilidade',
            'proxima_acao',
            'previsao_fechamento',
            'atualizado_em',
            'ultima_atividade_em',
            'ultimo_historico_em',
        ):
            if opp['status'] == Oportunidade.Status.GANHA:
                total_ganhas += 1
                continue
            if opp['status'] == Oportunidade.Status.PERDIDA:
                total_perdidas += 1
                continue

            total_abertas += 1
            valor = Decimal(str(opp['valor_estimado'] or 0)).quantize(centavo, rounding=ROUND_HALF_UP)
            prob = Decimal(str(opp['probabilidade'] or 0))
            ponderado = (valor * prob / cem).quantize(centavo, rounding=ROUND_HALF_UP)

            valor_total_aberto += valor
            receita_ponderada_total += ponderado

            proxima_acao = opp['proxima_acao']
            if proxima_acao is not None:
                if proxima_acao < hoje:
                    proximas_acoes_atrasadas += 1
                elif proxima_acao == hoje:
                    proximas_acoes_hoje += 1

            previsao_fechamento = opp['previsao_fechamento']
            if previsao_fechamento is not None and previsao_fechamento < hoje:
                previsoes_vencidas += 1

            candidatos_mov = [
                dt
                for dt in (
                    opp['atualizado_em'],
                    opp['ultima_atividade_em'],
                    opp['ultimo_historico_em'],
                )
                if dt is not None
            ]
            ultima_mov = max(candidatos_mov) if candidatos_mov else None
            dias_sem_mov = max(0, (agora - ultima_mov).days) if ultima_mov else 0
            opp_estagnada = dias_sem_mov >= dias_estagnacao
            if opp_estagnada:
                estagnadas_total += 1

            bucket = por_etapa_map.get(opp['etapa'])
            if bucket is not None:
                bucket['quantidade'] += 1
                bucket['valor_total'] += valor
                bucket['receita_ponderada'] += ponderado
                if opp_estagnada:
                    bucket['estagnadas'] += 1

            resp_id = opp['responsavel_id']
            resp_nome = (opp['responsavel__nome'] or '').strip() or 'Sem responsável'
            resp_bucket = por_responsavel_map.get(resp_id)
            if resp_bucket is None:
                resp_bucket = {
                    'responsavel_id': resp_id,
                    'responsavel_nome': resp_nome,
                    'quantidade': 0,
                    'valor_total': Decimal('0.00'),
                    'receita_ponderada': Decimal('0.00'),
                    'estagnadas': 0,
                }
                por_responsavel_map[resp_id] = resp_bucket
            resp_bucket['quantidade'] += 1
            resp_bucket['valor_total'] += valor
            resp_bucket['receita_ponderada'] += ponderado
            if opp_estagnada:
                resp_bucket['estagnadas'] += 1

            if previsao_fechamento is not None:
                comp = f'{previsao_fechamento.year:04d}-{previsao_fechamento.month:02d}'
                comp_label = f'{previsao_fechamento.month:02d}/{previsao_fechamento.year:04d}'
            else:
                comp = 'SEM_PREVISAO'
                comp_label = 'Sem previsão'
            fc_bucket = forecast_mensal_map.get(comp)
            if fc_bucket is None:
                fc_bucket = {
                    'competencia': comp,
                    'label': comp_label,
                    'quantidade': 0,
                    'valor_total': Decimal('0.00'),
                    'receita_ponderada': Decimal('0.00'),
                }
                forecast_mensal_map[comp] = fc_bucket
            fc_bucket['quantidade'] += 1
            fc_bucket['valor_total'] += valor
            fc_bucket['receita_ponderada'] += ponderado

        por_etapa = [
            {
                'etapa': item['etapa'],
                'label': item['label'],
                'quantidade': item['quantidade'],
                'valor_total': float(item['valor_total'].quantize(centavo, rounding=ROUND_HALF_UP)),
                'receita_ponderada': float(
                    item['receita_ponderada'].quantize(centavo, rounding=ROUND_HALF_UP),
                ),
                'estagnadas': item['estagnadas'],
            }
            for item in por_etapa_map.values()
        ]

        por_responsavel = [
            {
                'responsavel_id': item['responsavel_id'],
                'responsavel_nome': item['responsavel_nome'],
                'quantidade': item['quantidade'],
                'valor_total': float(item['valor_total'].quantize(centavo, rounding=ROUND_HALF_UP)),
                'receita_ponderada': float(
                    item['receita_ponderada'].quantize(centavo, rounding=ROUND_HALF_UP),
                ),
                'estagnadas': item['estagnadas'],
            }
            for item in sorted(
                por_responsavel_map.values(),
                key=lambda row: (-row['receita_ponderada'], -row['valor_total'], row['responsavel_nome']),
            )
        ]

        forecast_mensal = [
            {
                'competencia': item['competencia'],
                'label': item['label'],
                'quantidade': item['quantidade'],
                'valor_total': float(item['valor_total'].quantize(centavo, rounding=ROUND_HALF_UP)),
                'receita_ponderada': float(
                    item['receita_ponderada'].quantize(centavo, rounding=ROUND_HALF_UP),
                ),
            }
            for item in sorted(
                forecast_mensal_map.values(),
                key=lambda row: ('9999-99' if row['competencia'] == 'SEM_PREVISAO' else row['competencia']),
            )
        ]

        return Response(
            {
                'total_abertas': total_abertas,
                'total_ganhas': total_ganhas,
                'total_perdidas': total_perdidas,
                'valor_total_aberto': float(valor_total_aberto.quantize(centavo, rounding=ROUND_HALF_UP)),
                'receita_ponderada': float(
                    receita_ponderada_total.quantize(centavo, rounding=ROUND_HALF_UP),
                ),
                'proximas_acoes_atrasadas': proximas_acoes_atrasadas,
                'proximas_acoes_hoje': proximas_acoes_hoje,
                'previsoes_vencidas': previsoes_vencidas,
                'dias_estagnacao': dias_estagnacao,
                'estagnadas_total': estagnadas_total,
                'por_etapa': por_etapa,
                'por_responsavel': por_responsavel,
                'forecast_mensal': forecast_mensal,
            },
        )


class AtividadeViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'crm'
    queryset = Atividade.objects.select_related('lead', 'oportunidade', 'proposta', 'proposta__cliente', 'responsavel', 'empresa').all()
    serializer_class = AtividadeSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    search_fields = ('titulo', 'descricao', 'lead__nome', 'oportunidade__titulo')
    ordering_fields = ('titulo', 'tipo', 'status', 'agendada_para', 'criado_em', 'atualizado_em')
    ordering_map = {
        'titulo': 'titulo',
        '-titulo': '-titulo',
        'tipo': 'tipo',
        '-tipo': '-tipo',
        'status': 'status',
        '-status': '-status',
        'agendada_para': 'agendada_para',
        '-agendada_para': '-agendada_para',
        'criado_em': 'criado_em',
        '-criado_em': '-criado_em',
        'atualizado_em': 'atualizado_em',
        '-atualizado_em': '-atualizado_em',
    }

    def get_queryset(self):
        queryset = restringir_atividades_ao_vendedor_externo(
            super().get_queryset(), self.request.user,
        )
        params = self.request.query_params
        for field in ('lead_id', 'oportunidade_id', 'proposta_id', 'responsavel_id', 'status', 'tipo'):
            value = params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        if _flag_verdadeira(params.get('vencidas')):
            queryset = queryset.filter(
                status=Atividade.Status.PENDENTE, agendada_para__lt=timezone.now(),
            )
        if _flag_verdadeira(params.get('somente_proposta')):
            queryset = queryset.filter(proposta__isnull=False)
        cliente_id = (params.get('cliente_id') or '').strip()
        if cliente_id.isdigit():
            queryset = queryset.filter(
                Q(oportunidade__cliente_id=int(cliente_id))
                | Q(proposta__cliente_id=int(cliente_id))
            )
        search = (params.get('search') or '').strip()
        if search:
            queryset = queryset.filter(
                Q(titulo__icontains=search)
                | Q(descricao__icontains=search)
                | Q(lead__nome__icontains=search)
                | Q(oportunidade__titulo__icontains=search)
                | Q(proposta__numero__icontains=search)
            )
        return aplicar_ordering(queryset, params.get('ordering'), self.ordering_map, 'agendada_para')

    def perform_create(self, serializer):
        if not serializer.validated_data.get('empresa'):
            empresa = self.empresa_ativa_da_requisicao()
            atividade = serializer.save(empresa=empresa) if empresa else serializer.save()
        else:
            atividade = serializer.save()
        lead = atividade.lead or getattr(atividade.oportunidade, 'lead', None)
        registrar_historico_lead(
            lead=lead,
            evento=HistoricoLead.Evento.ATIVIDADE_CRIADA,
            titulo='Atividade criada',
            descricao=atividade.titulo,
            atividade=atividade,
            realizado_por=getattr(self.request.user, 'colaborador', None),
            dados={'tipo': atividade.tipo, 'status': atividade.status},
        )
        if atividade.oportunidade_id:
            registrar_historico_oportunidade(
                oportunidade_id=atividade.oportunidade_id,
                tipo=HistoricoOportunidade.Tipo.ATIVIDADE,
                titulo=f'Atividade criada: {atividade.titulo}',
                descricao=atividade.descricao or f'Tipo: {atividade.tipo} · Status: {atividade.status}',
                usuario=self.request.user,
                chave_idempotencia=f'atividade_criada:{atividade.pk}',
                dados={
                    'atividade_id': atividade.pk,
                    'acao': 'CRIADA',
                    'tipo': atividade.tipo,
                    'status': atividade.status,
                },
            )
        if atividade.proposta_id and not atividade.oportunidade_id:
            proposta = atividade.proposta
            if proposta is not None and proposta.oportunidade_id:
                registrar_historico_oportunidade(
                    oportunidade_id=proposta.oportunidade_id,
                    tipo=HistoricoOportunidade.Tipo.ATIVIDADE,
                    titulo=f'Follow-up da proposta {proposta.numero}: {atividade.titulo}',
                    descricao=atividade.descricao or f'Tipo: {atividade.tipo} · Status: {atividade.status}',
                    usuario=self.request.user,
                    chave_idempotencia=f'atividade_proposta_criada:{atividade.pk}',
                    dados={
                        'atividade_id': atividade.pk,
                        'proposta_id': proposta.pk,
                        'proposta_numero': proposta.numero,
                        'acao': 'CRIADA',
                    },
                )
        notificar_atividade_vencida(atividade)

    def perform_update(self, serializer):
        atividade_anterior = self.get_object()
        atividade = serializer.save()
        lead = atividade.lead or getattr(atividade.oportunidade, 'lead', None)
        registrar_historico_lead(
            lead=lead,
            evento=HistoricoLead.Evento.ATIVIDADE_ATUALIZADA,
            titulo='Atividade atualizada',
            descricao=atividade.titulo,
            atividade=atividade,
            realizado_por=getattr(self.request.user, 'colaborador', None),
            dados={
                'status_anterior': atividade_anterior.status,
                'status_atual': atividade.status,
            },
        )
        if atividade.oportunidade_id:
            titulo_atv = (
                f'Atividade concluída: {atividade.titulo}'
                if atividade.status == Atividade.Status.CONCLUIDA
                and atividade_anterior.status != Atividade.Status.CONCLUIDA
                else f'Atividade atualizada: {atividade.titulo}'
            )
            registrar_historico_oportunidade(
                oportunidade_id=atividade.oportunidade_id,
                tipo=HistoricoOportunidade.Tipo.ATIVIDADE,
                titulo=titulo_atv,
                descricao=f'Status: {atividade_anterior.status} → {atividade.status}',
                usuario=self.request.user,
                dados={
                    'atividade_id': atividade.pk,
                    'acao': 'ATUALIZADA',
                    'status_anterior': atividade_anterior.status,
                    'status_atual': atividade.status,
                },
            )
        notificar_atividade_vencida(atividade)


class HistoricoLeadViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    rbac_modulo = 'crm'
    empresa_campo = 'lead__empresa'
    queryset = HistoricoLead.objects.select_related('lead', 'atividade', 'realizado_por').all()
    serializer_class = HistoricoLeadSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    search_fields = ('titulo', 'descricao', 'lead__nome')
    ordering_fields = ('criado_em', 'evento', 'titulo')
    ordering_map = {
        'criado_em': 'criado_em',
        '-criado_em': '-criado_em',
        'evento': 'evento',
        '-evento': '-evento',
        'titulo': 'titulo',
        '-titulo': '-titulo',
    }

    def get_queryset(self):
        queryset = super().get_queryset()
        from apps.comercial.vendedor_externo import vendedor_externo_do_usuario

        if vendedor_externo_do_usuario(self.request.user) is not None:
            leads_visiveis = restringir_leads_ao_vendedor_externo(
                Lead.objects.all(), self.request.user,
            ).values_list('pk', flat=True)
            queryset = queryset.filter(lead_id__in=list(leads_visiveis))
        params = self.request.query_params
        lead_id = params.get('lead_id')
        evento = params.get('evento')
        if lead_id:
            queryset = queryset.filter(lead_id=lead_id)
        origem = params.get('origem')
        if origem:
            queryset = queryset.filter(Q(origem=origem) | Q(origem='', lead__origem=origem))
        if evento:
            queryset = queryset.filter(evento=evento)
        search = (params.get('search') or '').strip()
        if search:
            queryset = queryset.filter(
                Q(titulo__icontains=search)
                | Q(descricao__icontains=search)
                | Q(lead__nome__icontains=search)
            )
        return aplicar_ordering(queryset, params.get('ordering'), self.ordering_map, '-criado_em')


class ConversaoCrmComercialViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    """Conversões da ponte CRM↔Comercial (quem, quando, origem)."""

    rbac_modulo = 'crm'
    queryset = ConversaoCrmComercial.objects.select_related(
        'lead', 'oportunidade', 'proposta', 'pedido_venda', 'usuario', 'empresa',
    ).all()
    serializer_class = ConversaoCrmComercialSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        queryset = restringir_conversoes_ao_vendedor_externo(
            super().get_queryset(), self.request.user,
        )
        params = self.request.query_params
        for field in ('tipo', 'origem_lead', 'lead_id', 'oportunidade_id',
                      'proposta_id', 'pedido_venda_id'):
            value = params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        search = (params.get('search') or '').strip()
        if search:
            queryset = queryset.filter(
                Q(lead__nome__icontains=search)
                | Q(oportunidade__titulo__icontains=search)
                | Q(proposta__numero__icontains=search)
                | Q(pedido_venda__numero__icontains=search)
            )
        return queryset.order_by('-criado_em', '-id')


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def conta_crm_resumo(request, cliente_id: int):
    """Visão Conta 360° read-only consolidada por cliente (sem N+1)."""
    negado = _exigir_modulo_crm(request)
    if negado is not None:
        return negado
    cliente = get_object_or_404(Cliente.objects.prefetch_related('contatos'), pk=cliente_id)
    if not cliente_visivel_ao_vendedor_externo(cliente.pk, request.user):
        return Response(
            {'detail': 'Conta não encontrada.'},
            status=drf_status.HTTP_404_NOT_FOUND,
        )
    centavo = Decimal('0.01')
    cem = Decimal('100')

    oportunidades = list(
        aplicar_escopo_empresa_qs(
            restringir_oportunidades_ao_vendedor_externo(
                Oportunidade.objects.filter(
                    Q(cliente_id=cliente.pk) | Q(lead__cliente_id=cliente.pk),
                ),
                request.user,
            ),
            request,
        )
        .select_related('responsavel', 'lead')
        .prefetch_related(
            Prefetch(
                'stakeholders',
                queryset=StakeholderOportunidade.objects.order_by('-principal', 'nome', 'id'),
            ),
        )
        .order_by('-atualizado_em', '-id'),
    )
    propostas = list(
        aplicar_escopo_empresa_qs(
            Proposta.objects.filter(cliente_id=cliente.pk), request,
            campo='empresa_emitente',
        )
        .select_related('oportunidade', 'vendedor_ref')
        .order_by('-data', '-id')[:50],
    )
    pedidos_venda = list(
        aplicar_escopo_empresa_qs(
            PedidoVenda.objects.filter(cliente_id=cliente.pk), request,
            campo='empresa_emitente',
        )
        .select_related('proposta')
        .order_by('-data', '-id')[:50],
    )
    atividades = list(
        aplicar_escopo_empresa_qs(
            restringir_atividades_ao_vendedor_externo(
                Atividade.objects.filter(
                    Q(oportunidade__cliente_id=cliente.pk)
                    | Q(oportunidade__lead__cliente_id=cliente.pk)
                    | Q(lead__cliente_id=cliente.pk)
                    | Q(proposta__cliente_id=cliente.pk),
                ),
                request.user,
            ),
            request,
        )
        .select_related('oportunidade', 'lead', 'proposta', 'responsavel')
        .order_by('status', 'agendada_para', '-criado_em')[:30],
    )
    leads = list(
        aplicar_escopo_empresa_qs(
            restringir_leads_ao_vendedor_externo(
                Lead.objects.filter(cliente_id=cliente.pk), request.user,
            ),
            request,
        )
        .select_related('responsavel')
        .order_by('-atualizado_em', '-id')[:20],
    )

    oportunidades_abertas = 0
    oportunidades_ganhas = 0
    oportunidades_perdidas = 0
    valor_pipeline_aberto = Decimal('0.00')
    receita_ponderada = Decimal('0.00')
    valor_ganho = Decimal('0.00')
    stakeholders_oportunidades = []

    for opp in oportunidades:
        valor = Decimal(str(opp.valor_estimado or 0)).quantize(centavo, rounding=ROUND_HALF_UP)
        prob = Decimal(str(opp.probabilidade or 0))
        if opp.status == Oportunidade.Status.GANHA:
            oportunidades_ganhas += 1
            valor_ganho += valor
        elif opp.status == Oportunidade.Status.PERDIDA:
            oportunidades_perdidas += 1
        else:
            oportunidades_abertas += 1
            valor_pipeline_aberto += valor
            receita_ponderada += (valor * prob / cem).quantize(centavo, rounding=ROUND_HALF_UP)

        for st in opp.stakeholders.all():
            stakeholders_oportunidades.append(
                {
                    'id': st.pk,
                    'oportunidade_id': opp.pk,
                    'oportunidade_titulo': opp.titulo,
                    'nome': st.nome,
                    'cargo': st.cargo,
                    'papel': st.papel,
                    'papel_label': st.get_papel_display(),
                    'email': st.email,
                    'telefone': st.telefone,
                    'principal': st.principal,
                    'observacoes': st.observacoes,
                },
            )

    valor_pedidos_venda = sum(
        (Decimal(str(pv.valor_total or 0)).quantize(centavo, rounding=ROUND_HALF_UP) for pv in pedidos_venda),
        Decimal('0.00'),
    )
    atividades_pendentes = sum(1 for a in atividades if a.status == Atividade.Status.PENDENTE)

    contatos_cadastro = [
        {
            'id': c.pk,
            'tipo': c.tipo,
            'nome': c.nome,
            'telefone': c.telefone,
            'celular': c.celular,
            'email': c.email,
            'principal': c.principal,
        }
        for c in cliente.contatos.all()
        if c.ativo
    ]

    return Response(
        {
            'cliente': {
                'id': cliente.pk,
                'razao_social': cliente.razao_social,
                'nome_fantasia': cliente.nome_fantasia,
                'cnpj': cliente.cnpj,
                'cidade': cliente.cidade,
                'uf': cliente.uf,
                'telefone': cliente.telefone,
                'email': cliente.email,
                'contato_responsavel': cliente.contato_responsavel,
                'ativo': cliente.ativo,
                'bloqueado': cliente.bloqueado,
            },
            'resumo_comercial': {
                'oportunidades_abertas': oportunidades_abertas,
                'oportunidades_ganhas': oportunidades_ganhas,
                'oportunidades_perdidas': oportunidades_perdidas,
                'valor_pipeline_aberto': float(valor_pipeline_aberto.quantize(centavo, rounding=ROUND_HALF_UP)),
                'receita_ponderada': float(receita_ponderada.quantize(centavo, rounding=ROUND_HALF_UP)),
                'valor_ganho': float(valor_ganho.quantize(centavo, rounding=ROUND_HALF_UP)),
                'propostas_total': len(propostas),
                'pedidos_venda_total': len(pedidos_venda),
                'valor_pedidos_venda': float(valor_pedidos_venda.quantize(centavo, rounding=ROUND_HALF_UP)),
                'atividades_pendentes': atividades_pendentes,
                'followups_proposta_pendentes': sum(
                    1 for a in atividades
                    if a.proposta_id and a.status == Atividade.Status.PENDENTE
                ),
            },
            'contatos_cadastro': contatos_cadastro,
            'stakeholders_oportunidades': stakeholders_oportunidades,
            'oportunidades': [
                {
                    'id': opp.pk,
                    'titulo': opp.titulo,
                    'status': opp.status,
                    'etapa': opp.etapa,
                    'responsavel_nome': opp.responsavel.nome if opp.responsavel else '',
                    'valor_estimado': str(opp.valor_estimado or '0.00'),
                    'probabilidade': opp.probabilidade,
                    'previsao_fechamento': opp.previsao_fechamento.isoformat() if opp.previsao_fechamento else None,
                    'proxima_acao': opp.proxima_acao.isoformat() if opp.proxima_acao else None,
                    'atualizado_em': opp.atualizado_em.isoformat() if opp.atualizado_em else None,
                }
                for opp in oportunidades
            ],
            'propostas': [
                {
                    'id': p.pk,
                    'numero': p.numero,
                    'status': p.status,
                    'data': p.data.isoformat() if p.data else None,
                    'valor_total': float(Decimal(str(p.valor_total or 0)).quantize(centavo, rounding=ROUND_HALF_UP)),
                    'oportunidade_id': p.oportunidade_id,
                    'oportunidade_titulo': p.oportunidade.titulo if p.oportunidade else '',
                    'vendedor_nome': p.vendedor_ref.nome if p.vendedor_ref else (p.vendedor or ''),
                }
                for p in propostas
            ],
            'pedidos_venda': [
                {
                    'id': pv.pk,
                    'numero': pv.numero,
                    'status': pv.status,
                    'data': pv.data.isoformat() if pv.data else None,
                    'valor_total': float(Decimal(str(pv.valor_total or 0)).quantize(centavo, rounding=ROUND_HALF_UP)),
                    'proposta_id': pv.proposta_id,
                    'proposta_numero': pv.proposta.numero if pv.proposta else '',
                }
                for pv in pedidos_venda
            ],
            'atividades': [
                {
                    'id': a.pk,
                    'titulo': a.titulo,
                    'tipo': a.tipo,
                    'status': a.status,
                    'agendada_para': a.agendada_para.isoformat() if a.agendada_para else None,
                    'oportunidade_id': a.oportunidade_id,
                    'oportunidade_titulo': a.oportunidade.titulo if a.oportunidade else '',
                    'lead_id': a.lead_id,
                    'lead_nome': a.lead.nome if a.lead else '',
                    'proposta_id': a.proposta_id,
                    'proposta_numero': a.proposta.numero if a.proposta_id and a.proposta else '',
                    'responsavel_nome': a.responsavel.nome if a.responsavel else '',
                }
                for a in atividades
            ],
            'leads': [
                {
                    'id': lead.pk,
                    'nome': lead.nome,
                    'status': lead.status,
                    'origem': lead.origem,
                    'origem_label': lead.get_origem_display(),
                    'responsavel_nome': lead.responsavel.nome if lead.responsavel else '',
                }
                for lead in leads
            ],
        },
        status=drf_status.HTTP_200_OK,
    )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def conta_crm_historico(request, cliente_id: int):
    """Linha do tempo unificada do cliente (CRM + comercial + NF-e)."""
    negado = _exigir_modulo_crm(request)
    if negado is not None:
        return negado
    cliente = get_object_or_404(Cliente.objects.only('id'), pk=cliente_id)
    if not cliente_visivel_ao_vendedor_externo(cliente.pk, request.user):
        return Response(
            {'detail': 'Conta não encontrada.'},
            status=drf_status.HTTP_404_NOT_FOUND,
        )
    try:
        limite = min(200, max(1, int(request.query_params.get('limite') or 100)))
    except (TypeError, ValueError):
        limite = 100
    tipo = (request.query_params.get('tipo') or '').strip()
    centavo = Decimal('0.01')

    from apps.fiscal.models import NFeSaida

    nfes = list(
        NFeSaida.objects.filter(cliente_id=cliente.pk)
        .select_related('pedido_venda')
        .order_by('-data', '-id')[:50],
    )
    conversoes = list(
        aplicar_escopo_empresa_qs(
            restringir_conversoes_ao_vendedor_externo(
                ConversaoCrmComercial.objects.filter(
                    Q(lead__cliente_id=cliente.pk)
                    | Q(oportunidade__cliente_id=cliente.pk)
                    | Q(proposta__cliente_id=cliente.pk)
                    | Q(pedido_venda__cliente_id=cliente.pk),
                ),
                request.user,
            ),
            request,
        )
        .select_related('lead', 'oportunidade', 'proposta', 'pedido_venda', 'usuario')
        .order_by('-criado_em', '-id')[:50],
    )
    return Response(
        {
            'cliente_id': cliente.pk,
            'eventos': historico_unificado_cliente(cliente.pk, limite=limite, tipo=tipo),
            'nfes': [
                {
                    'id': n.pk,
                    'numero': n.numero,
                    'status': n.status,
                    'data': n.data.isoformat() if n.data else None,
                    'valor_total': float(
                        Decimal(str(n.valor_total or 0)).quantize(
                            centavo, rounding=ROUND_HALF_UP,
                        )
                    ),
                    'pedido_venda_id': n.pedido_venda_id,
                    'pedido_venda_numero': (
                        n.pedido_venda.numero if n.pedido_venda_id and n.pedido_venda else ''
                    ),
                }
                for n in nfes
            ],
            'conversoes': [serializar_conversao(c) for c in conversoes],
            'resumo': {
                'nfes_total': len(nfes),
                'valor_nfes': float(
                    sum(
                        (Decimal(str(n.valor_total or 0)) for n in nfes),
                        Decimal('0.00'),
                    ).quantize(centavo, rounding=ROUND_HALF_UP)
                ),
                'conversoes_total': len(conversoes),
            },
        },
    )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def crm_dashboard(request):
    """Hub gerencial e operacional de cadência comercial do CRM (read-only, sem N+1)."""
    negado = _exigir_modulo_crm(request)
    if negado is not None:
        return negado
    hoje = timezone.localdate()
    agora = timezone.now()
    centavo = Decimal('0.01')
    cem = Decimal('100')

    dias_estagnacao = _parse_dias_estagnacao(request.query_params.get('dias_estagnacao'))
    raw_resp = (request.query_params.get('responsavel_id') or '').strip()
    responsavel_id: int | None = None
    if raw_resp.isdigit():
        responsavel_id = int(raw_resp)

    # 1) Leads (1 query)
    leads_qs = aplicar_escopo_empresa_qs(
        restringir_leads_ao_vendedor_externo(Lead.objects.all(), request.user), request,
    )
    if responsavel_id is not None:
        leads_qs = leads_qs.filter(responsavel_id=responsavel_id)
    leads_rows = list(leads_qs.values('status', 'origem'))
    leads_total = len(leads_rows)
    leads_novos = sum(1 for r in leads_rows if r['status'] == Lead.Status.NOVO)
    leads_qualificando = sum(1 for r in leads_rows if r['status'] == Lead.Status.QUALIFICANDO)
    leads_convertidos = sum(1 for r in leads_rows if r['status'] == Lead.Status.CONVERTIDO)
    leads_descartados = sum(1 for r in leads_rows if r['status'] == Lead.Status.DESCARTADO)

    # 2) Oportunidades com timestamps de atividade/histórico (1 query)
    opps_qs = aplicar_escopo_empresa_qs(
        restringir_oportunidades_ao_vendedor_externo(
            Oportunidade.objects.annotate(
                ultima_atividade_em=Max('atividades__atualizado_em'),
                ultimo_historico_em=Max('historicos__criado_em'),
            ),
            request.user,
        ),
        request,
    )
    if responsavel_id is not None:
        opps_qs = opps_qs.filter(responsavel_id=responsavel_id)
    opps_rows = list(
        opps_qs.values(
            'id',
            'titulo',
            'status',
            'etapa',
            'responsavel_id',
            'responsavel__nome',
            'cliente_id',
            'cliente__razao_social',
            'lead_id',
            'lead__nome',
            'origem',
            'lead__origem',
            'valor_estimado',
            'probabilidade',
            'previsao_fechamento',
            'proxima_acao',
            'motivo_perda',
            'atualizado_em',
            'ultima_atividade_em',
            'ultimo_historico_em',
        ),
    )

    # 3) Propostas vinculadas a oportunidades (1 query)
    propostas_qs = aplicar_escopo_empresa_qs(
        Proposta.objects.filter(oportunidade__isnull=False), request,
        campo='empresa_emitente',
    )
    from apps.comercial.vendedor_externo import restringir_ao_vendedor_externo

    propostas_qs = restringir_ao_vendedor_externo(propostas_qs, request.user)
    if responsavel_id is not None:
        propostas_qs = propostas_qs.filter(oportunidade__responsavel_id=responsavel_id)
    # Agrupado por origem na mesma query (taxas/origem da ponte, M8).
    propostas_origem_rows = list(
        propostas_qs.values(
            'oportunidade__origem', 'oportunidade__lead__origem',
        ).annotate(
            total=Count('id'),
            valor_total=Sum('valor_total'),
            oportunidades_distintas=Count('oportunidade', distinct=True),
        )
    )
    propostas_vinculadas = sum(int(r['total'] or 0) for r in propostas_origem_rows)
    valor_propostas_vinculadas = sum(
        (Decimal(str(r['valor_total'] or 0)) for r in propostas_origem_rows),
        Decimal('0'),
    ).quantize(centavo, rounding=ROUND_HALF_UP)

    # 4) Pedidos de venda derivados de propostas de oportunidades (1 query)
    pedidos_qs = restringir_ao_vendedor_externo(
        aplicar_escopo_empresa_qs(
            PedidoVenda.objects.filter(proposta__oportunidade__isnull=False),
            request, campo='empresa_emitente',
        ),
        request.user,
    )
    if responsavel_id is not None:
        pedidos_qs = pedidos_qs.filter(proposta__oportunidade__responsavel_id=responsavel_id)
    pedidos_origem_rows = list(
        pedidos_qs.values(
            'proposta__oportunidade__origem',
            'proposta__oportunidade__lead__origem',
        ).annotate(
            total=Count('id'),
            valor_total=Sum('valor_total'),
            propostas_distintas=Count('proposta', distinct=True),
        )
    )
    pedidos_derivados = sum(int(r['total'] or 0) for r in pedidos_origem_rows)
    valor_pedidos_derivados = sum(
        (Decimal(str(r['valor_total'] or 0)) for r in pedidos_origem_rows),
        Decimal('0'),
    ).quantize(centavo, rounding=ROUND_HALF_UP)

    # 5) Atividades pendentes (1 query)
    atividades_qs = aplicar_escopo_empresa_qs(
        restringir_atividades_ao_vendedor_externo(
            Atividade.objects.filter(status=Atividade.Status.PENDENTE)
            .select_related('oportunidade', 'lead', 'proposta', 'responsavel')
            .order_by('agendada_para', '-criado_em', '-id'),
            request.user,
        ),
        request,
    )
    if responsavel_id is not None:
        atividades_qs = atividades_qs.filter(responsavel_id=responsavel_id)
    atividades_pendentes_list = list(atividades_qs)

    por_etapa_map = {
        codigo: {
            'etapa': codigo,
            'label': label,
            'quantidade': 0,
            'valor_total': Decimal('0.00'),
            'receita_ponderada': Decimal('0.00'),
            'estagnadas': 0,
        }
        for codigo, label in Oportunidade.Etapa.choices
    }
    carteira_map: dict[int | None, dict] = {}
    motivos_perda_map: dict[str, dict] = {}
    oportunidades_prioritarias: list[dict] = []

    def _get_carteira_bucket(resp_id: int | None, resp_nome: str) -> dict:
        bucket = carteira_map.get(resp_id)
        if bucket is None:
            bucket = {
                'responsavel_id': resp_id,
                'responsavel_nome': (resp_nome or '').strip() or 'Sem responsável',
                'oportunidades_abertas': 0,
                'oportunidades_ganhas': 0,
                'oportunidades_perdidas': 0,
                'valor_pipeline_aberto': Decimal('0.00'),
                'receita_ponderada': Decimal('0.00'),
                'valor_ganho': Decimal('0.00'),
                'estagnadas': 0,
                'atividades_pendentes': 0,
            }
            carteira_map[resp_id] = bucket
        return bucket

    oportunidades_abertas = 0
    oportunidades_ganhas = 0
    oportunidades_perdidas = 0
    valor_pipeline_aberto = Decimal('0.00')
    receita_ponderada_total = Decimal('0.00')
    valor_ganho = Decimal('0.00')
    valor_total_oportunidades = Decimal('0.00')
    oportunidades_estagnadas = 0
    oportunidades_sem_proxima_acao = 0

    for opp in opps_rows:
        valor = Decimal(str(opp['valor_estimado'] or 0)).quantize(centavo, rounding=ROUND_HALF_UP)
        prob = Decimal(str(opp['probabilidade'] or 0))
        valor_total_oportunidades += valor
        resp_bucket = _get_carteira_bucket(opp['responsavel_id'], opp['responsavel__nome'] or '')

        if opp['status'] == Oportunidade.Status.GANHA:
            oportunidades_ganhas += 1
            valor_ganho += valor
            resp_bucket['oportunidades_ganhas'] += 1
            resp_bucket['valor_ganho'] += valor
            continue

        if opp['status'] == Oportunidade.Status.PERDIDA:
            oportunidades_perdidas += 1
            resp_bucket['oportunidades_perdidas'] += 1
            motivo = (opp['motivo_perda'] or '').strip() or 'Não informado'
            motivo_bucket = motivos_perda_map.get(motivo)
            if motivo_bucket is None:
                motivo_bucket = {
                    'motivo': motivo,
                    'quantidade': 0,
                    'valor_total': Decimal('0.00'),
                }
                motivos_perda_map[motivo] = motivo_bucket
            motivo_bucket['quantidade'] += 1
            motivo_bucket['valor_total'] += valor
            continue

        # ABERTA
        oportunidades_abertas += 1
        ponderado = (valor * prob / cem).quantize(centavo, rounding=ROUND_HALF_UP)
        valor_pipeline_aberto += valor
        receita_ponderada_total += ponderado
        resp_bucket['oportunidades_abertas'] += 1
        resp_bucket['valor_pipeline_aberto'] += valor
        resp_bucket['receita_ponderada'] += ponderado

        candidatos_mov = [
            dt
            for dt in (opp['atualizado_em'], opp['ultima_atividade_em'], opp['ultimo_historico_em'])
            if dt is not None
        ]
        ultima_mov = max(candidatos_mov) if candidatos_mov else None
        dias_sem_mov = max(0, (agora - ultima_mov).days) if ultima_mov else 0
        estagnada = dias_sem_mov >= dias_estagnacao
        if estagnada:
            oportunidades_estagnadas += 1
            resp_bucket['estagnadas'] += 1

        etapa_bucket = por_etapa_map.get(opp['etapa'])
        if etapa_bucket is not None:
            etapa_bucket['quantidade'] += 1
            etapa_bucket['valor_total'] += valor
            etapa_bucket['receita_ponderada'] += ponderado
            if estagnada:
                etapa_bucket['estagnadas'] += 1

        alertas: list[str] = []
        prioridade_score = 0
        if estagnada:
            alertas.append('ESTAGNADA')
            prioridade_score += 4
        proxima_acao = opp['proxima_acao']
        if proxima_acao is None:
            oportunidades_sem_proxima_acao += 1
            alertas.append('SEM_PROXIMA_ACAO')
            prioridade_score += 2
        elif proxima_acao < hoje:
            alertas.append('ACAO_ATRASADA')
            prioridade_score += 5
        elif proxima_acao == hoje:
            alertas.append('ACAO_HOJE')
            prioridade_score += 3

        previsao = opp['previsao_fechamento']
        if previsao is not None and previsao < hoje:
            alertas.append('PREVISAO_VENCIDA')
            prioridade_score += 3

        if alertas:
            oportunidades_prioritarias.append(
                {
                    'id': opp['id'],
                    'titulo': opp['titulo'],
                    'etapa': opp['etapa'],
                    'cliente_id': opp['cliente_id'],
                    'cliente_nome': opp['cliente__razao_social'] or '',
                    'lead_id': opp['lead_id'],
                    'lead_nome': opp['lead__nome'] or '',
                    'responsavel_nome': (opp['responsavel__nome'] or '').strip() or 'Sem responsável',
                    'valor_estimado': float(valor),
                    'probabilidade': opp['probabilidade'],
                    'receita_ponderada': float(ponderado),
                    'proxima_acao': proxima_acao.isoformat() if proxima_acao else None,
                    'previsao_fechamento': previsao.isoformat() if previsao else None,
                    'dias_sem_movimentacao': dias_sem_mov,
                    'alertas': alertas,
                    '_score': prioridade_score,
                },
            )

    atividades_vencidas = 0
    atividades_hoje = 0
    atividades_prioritarias: list[dict] = []

    for atv in atividades_pendentes_list:
        resp_bucket = _get_carteira_bucket(
            atv.responsavel_id,
            atv.responsavel.nome if atv.responsavel else '',
        )
        resp_bucket['atividades_pendentes'] += 1

        urgencia = 'SEM_DATA'
        urg_rank = 3
        if atv.agendada_para is not None:
            agendada_local = timezone.localtime(atv.agendada_para)
            if atv.agendada_para < agora:
                urgencia = 'VENCIDA'
                urg_rank = 0
                atividades_vencidas += 1
            elif agendada_local.date() == hoje:
                urgencia = 'HOJE'
                urg_rank = 1
                atividades_hoje += 1
            else:
                urgencia = 'FUTURA'
                urg_rank = 2

        if urgencia in ('VENCIDA', 'HOJE') or len(atividades_prioritarias) < 15:
            atividades_prioritarias.append(
                {
                    'id': atv.pk,
                    'titulo': atv.titulo,
                    'tipo': atv.tipo,
                    'status': atv.status,
                    'agendada_para': atv.agendada_para.isoformat() if atv.agendada_para else None,
                    'urgencia': urgencia,
                    'oportunidade_id': atv.oportunidade_id,
                    'oportunidade_titulo': atv.oportunidade.titulo if atv.oportunidade else '',
                    'proposta_id': atv.proposta_id,
                    'proposta_numero': atv.proposta.numero if atv.proposta_id and atv.proposta else '',
                    'lead_id': atv.lead_id,
                    'lead_nome': atv.lead.nome if atv.lead else '',
                    'responsavel_nome': atv.responsavel.nome if atv.responsavel else '',
                    '_rank': urg_rank,
                },
            )

    atividades_prioritarias.sort(key=lambda r: (r['_rank'], r['agendada_para'] or '9999-12-31', r['id']))
    atividades_prioritarias = [
        {k: v for k, v in row.items() if k != '_rank'}
        for row in atividades_prioritarias[:15]
    ]

    oportunidades_prioritarias.sort(
        key=lambda r: (-r['_score'], -r['dias_sem_movimentacao'], -r['receita_ponderada'], r['id']),
    )
    oportunidades_prioritarias = [
        {k: v for k, v in row.items() if k != '_score'}
        for row in oportunidades_prioritarias[:15]
    ]

    encerradas = oportunidades_ganhas + oportunidades_perdidas
    taxa_conversao_ganho = (
        float((Decimal(oportunidades_ganhas) * cem / Decimal(encerradas)).quantize(centavo, rounding=ROUND_HALF_UP))
        if encerradas > 0
        else 0.0
    )

    pipeline_por_etapa = [
        {
            'etapa': item['etapa'],
            'label': item['label'],
            'quantidade': item['quantidade'],
            'valor_total': float(item['valor_total'].quantize(centavo, rounding=ROUND_HALF_UP)),
            'receita_ponderada': float(item['receita_ponderada'].quantize(centavo, rounding=ROUND_HALF_UP)),
            'estagnadas': item['estagnadas'],
        }
        for item in por_etapa_map.values()
    ]

    carteira_responsaveis = [
        {
            'responsavel_id': item['responsavel_id'],
            'responsavel_nome': item['responsavel_nome'],
            'oportunidades_abertas': item['oportunidades_abertas'],
            'oportunidades_ganhas': item['oportunidades_ganhas'],
            'oportunidades_perdidas': item['oportunidades_perdidas'],
            'valor_pipeline_aberto': float(item['valor_pipeline_aberto'].quantize(centavo, rounding=ROUND_HALF_UP)),
            'receita_ponderada': float(item['receita_ponderada'].quantize(centavo, rounding=ROUND_HALF_UP)),
            'valor_ganho': float(item['valor_ganho'].quantize(centavo, rounding=ROUND_HALF_UP)),
            'estagnadas': item['estagnadas'],
            'atividades_pendentes': item['atividades_pendentes'],
        }
        for item in sorted(
            carteira_map.values(),
            key=lambda row: (-row['receita_ponderada'], -row['valor_pipeline_aberto'], row['responsavel_nome']),
        )
    ]

    motivos_perda = [
        {
            'motivo': item['motivo'],
            'quantidade': item['quantidade'],
            'valor_total': float(item['valor_total'].quantize(centavo, rounding=ROUND_HALF_UP)),
        }
        for item in sorted(
            motivos_perda_map.values(),
            key=lambda row: (-row['quantidade'], -row['valor_total'], row['motivo']),
        )
    ]


    # --- Ponte CRM↔Comercial (M8): taxas, origem, follow-up de proposta ---
    def _taxa(numerador, denominador):
        if not denominador:
            return 0.0
        return float(
            (Decimal(numerador) * cem / Decimal(denominador)).quantize(
                centavo, rounding=ROUND_HALF_UP,
            )
        )

    opps_com_proposta = sum(
        int(r['oportunidades_distintas'] or 0) for r in propostas_origem_rows
    )
    propostas_com_pedido = sum(
        int(r['propostas_distintas'] or 0) for r in pedidos_origem_rows
    )
    leads_com_oportunidade = len(
        {r['lead_id'] for r in opps_rows if r.get('lead_id')}
    )
    taxas_conversao = {
        'lead_oportunidade': _taxa(leads_com_oportunidade, leads_total),
        'oportunidade_proposta': _taxa(opps_com_proposta, len(opps_rows)),
        'proposta_pedido': _taxa(propostas_com_pedido, propostas_vinculadas),
        'oportunidade_pedido': _taxa(propostas_com_pedido, len(opps_rows)),
        'leads_com_oportunidade': leads_com_oportunidade,
        'oportunidades_com_proposta': opps_com_proposta,
        'propostas_com_pedido': propostas_com_pedido,
    }

    por_origem_map = {
        codigo: {
            'origem': codigo, 'label': label, 'leads': 0, 'oportunidades': 0,
            'propostas': 0, 'pedidos': 0,
            'valor_propostas': Decimal('0.00'), 'valor_pedidos': Decimal('0.00'),
        }
        for codigo, label in Lead.Origem.choices
    }
    por_origem_map[''] = {
        'origem': '', 'label': 'Sem origem', 'leads': 0, 'oportunidades': 0,
        'propostas': 0, 'pedidos': 0,
        'valor_propostas': Decimal('0.00'), 'valor_pedidos': Decimal('0.00'),
    }

    def _bucket(origem):
        return por_origem_map.get(origem or '')

    for row in leads_rows:
        bucket = _bucket(row.get('origem'))
        if bucket is not None:
            bucket['leads'] += 1
    for row in opps_rows:
        bucket = _bucket(row.get('origem') or row.get('lead__origem'))
        if bucket is not None:
            bucket['oportunidades'] += 1
    for row in propostas_origem_rows:
        bucket = _bucket(
            row['oportunidade__origem'] or row['oportunidade__lead__origem'],
        )
        if bucket is not None:
            bucket['propostas'] += int(row['total'] or 0)
            bucket['valor_propostas'] += Decimal(str(row['valor_total'] or 0))
    for row in pedidos_origem_rows:
        bucket = _bucket(
            row['proposta__oportunidade__origem']
            or row['proposta__oportunidade__lead__origem'],
        )
        if bucket is not None:
            bucket['pedidos'] += int(row['total'] or 0)
            bucket['valor_pedidos'] += Decimal(str(row['valor_total'] or 0))
    por_origem = [
        {
            'origem': item['origem'],
            'label': item['label'],
            'leads': item['leads'],
            'oportunidades': item['oportunidades'],
            'propostas': item['propostas'],
            'pedidos': item['pedidos'],
            'valor_propostas': float(item['valor_propostas'].quantize(centavo, rounding=ROUND_HALF_UP)),
            'valor_pedidos': float(item['valor_pedidos'].quantize(centavo, rounding=ROUND_HALF_UP)),
            'taxa_lead_pedido': _taxa(item['pedidos'], item['leads']),
        }
        for item in por_origem_map.values()
        if item['leads'] or item['oportunidades'] or item['propostas'] or item['pedidos']
    ]
    por_origem.sort(key=lambda r: (-r['valor_pedidos'], -r['leads'], r['label']))

    followups_proposta = [
        atv for atv in atividades_pendentes_list if atv.proposta_id
    ]
    followups_proposta_resumo = {
        'pendentes': len(followups_proposta),
        'vencidos': sum(
            1 for atv in followups_proposta
            if atv.agendada_para is not None and atv.agendada_para < agora
        ),
        'hoje': sum(
            1 for atv in followups_proposta
            if atv.agendada_para is not None
            and timezone.localtime(atv.agendada_para).date() == hoje
        ),
        'proximos': [
            {
                'id': atv.pk,
                'titulo': atv.titulo,
                'tipo': atv.tipo,
                'agendada_para': atv.agendada_para.isoformat() if atv.agendada_para else None,
                'proposta_id': atv.proposta_id,
                'proposta_numero': atv.proposta.numero if atv.proposta else '',
                'responsavel_nome': atv.responsavel.nome if atv.responsavel else '',
                'vencida': bool(atv.agendada_para is not None and atv.agendada_para < agora),
            }
            for atv in followups_proposta[:15]
        ],
    }

    return Response(
        {
            'filtro': {
                'responsavel_id': responsavel_id,
                'dias_estagnacao': dias_estagnacao,
            },
            'kpis': {
                'leads_total': leads_total,
                'leads_novos': leads_novos,
                'leads_qualificando': leads_qualificando,
                'leads_convertidos': leads_convertidos,
                'leads_descartados': leads_descartados,
                'oportunidades_total': len(opps_rows),
                'oportunidades_abertas': oportunidades_abertas,
                'oportunidades_ganhas': oportunidades_ganhas,
                'oportunidades_perdidas': oportunidades_perdidas,
                'valor_pipeline_aberto': float(valor_pipeline_aberto.quantize(centavo, rounding=ROUND_HALF_UP)),
                'receita_ponderada': float(receita_ponderada_total.quantize(centavo, rounding=ROUND_HALF_UP)),
                'valor_ganho': float(valor_ganho.quantize(centavo, rounding=ROUND_HALF_UP)),
                'taxa_conversao_ganho': taxa_conversao_ganho,
                'propostas_vinculadas': propostas_vinculadas,
                'valor_propostas_vinculadas': float(valor_propostas_vinculadas),
                'pedidos_derivados': pedidos_derivados,
                'valor_pedidos_derivados': float(valor_pedidos_derivados),
                'atividades_pendentes': len(atividades_pendentes_list),
                'atividades_vencidas': atividades_vencidas,
                'atividades_hoje': atividades_hoje,
                'oportunidades_estagnadas': oportunidades_estagnadas,
                'oportunidades_sem_proxima_acao': oportunidades_sem_proxima_acao,
            },
            'funil_conversao': [
                {
                    'etapa': 'LEADS',
                    'label': 'Leads',
                    'quantidade': leads_total,
                    'valor_total': None,
                },
                {
                    'etapa': 'OPORTUNIDADES',
                    'label': 'Oportunidades',
                    'quantidade': len(opps_rows),
                    'valor_total': float(valor_total_oportunidades.quantize(centavo, rounding=ROUND_HALF_UP)),
                },
                {
                    'etapa': 'PROPOSTAS',
                    'label': 'Propostas',
                    'quantidade': propostas_vinculadas,
                    'valor_total': float(valor_propostas_vinculadas),
                },
                {
                    'etapa': 'PEDIDOS',
                    'label': 'Pedidos de Venda',
                    'quantidade': pedidos_derivados,
                    'valor_total': float(valor_pedidos_derivados),
                },
            ],
            'pipeline_por_etapa': pipeline_por_etapa,
            'taxas_conversao': taxas_conversao,
            'por_origem': por_origem,
            'followups_proposta': followups_proposta_resumo,
            'carteira_responsaveis': carteira_responsaveis,
            'motivos_perda': motivos_perda,
            'fila_prioritaria': {
                'atividades': atividades_prioritarias,
                'oportunidades': oportunidades_prioritarias,
            },
        },
        status=drf_status.HTTP_200_OK,
    )
