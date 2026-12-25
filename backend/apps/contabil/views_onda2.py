"""APIs do Contabil + SPED (Onda 2, Modulo 11).

Escopo de empresa (M1) + modulo ``contabil`` (M2) via EmpresaEscopoMixin.
Geracao/validacao de SPED e interna; nada e transmitido.
"""

from __future__ import annotations

from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cadastros.models import Empresa
from apps.core.empresa_escopo import EmpresaEscopoMixin, resolver_empresa_ativa
from apps.core.rbac import RbacPermission
from nexus_erp.pagination import NexusPageNumberPagination

from .contabil_onda2 import (
    criar_lancamento,
    estornar_lancamento,
    gerar_lancamentos_automaticos,
    gerar_obrigacao_sped,
    montar_balancete,
    montar_balanco,
    montar_dre,
    montar_painel_contabil,
    montar_razao,
    postar_lancamento,
    prazo_obrigacao,
    semear_plano_referencial,
    validar_arquivo_sped,
)
from .models import (
    LancamentoContabil,
    MapeamentoContabil,
    ObrigacaoSped,
    PeriodoContabil,
)
from .serializers_onda2 import (
    LancamentoContabilSerializer,
    MapeamentoContabilSerializer,
    ObrigacaoSpedSerializer,
    PeriodoContabilSerializer,
)


class _BaseContabilViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'contabil'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination

    def _empresa_ativa(self) -> Empresa:
        empresa = resolver_empresa_ativa(self.request, self.request.user)
        if empresa is None:
            raise ValidationError({'empresa': 'Nenhuma empresa ativa no contexto.'})
        return empresa

    def _competencia(self, dados=None) -> tuple[int, int]:
        dados = dados or {}
        hoje = timezone.localdate()
        try:
            ano = int(dados.get('ano') or self.request.query_params.get('ano') or hoje.year)
            mes = int(dados.get('mes') or self.request.query_params.get('mes') or hoje.month)
        except (TypeError, ValueError):
            raise ValidationError({'competencia': 'Ano/mês inválidos.'})
        if not (1 <= mes <= 12):
            raise ValidationError({'mes': 'Mês deve estar entre 1 e 12.'})
        return ano, mes


class LancamentoContabilViewSet(_BaseContabilViewSet):
    serializer_class = LancamentoContabilSerializer
    queryset = LancamentoContabil.objects.select_related(
        'empresa', 'criado_por', 'postado_por',
    ).prefetch_related('partidas__conta').all()

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro in LancamentoContabil.Status.values:
            qs = qs.filter(status=status_filtro)
        origem = (params.get('origem') or '').strip().upper()
        if origem in LancamentoContabil.Origem.values:
            qs = qs.filter(origem=origem)
        ano, mes = params.get('ano'), params.get('mes')
        if ano and str(ano).isdigit():
            qs = qs.filter(data__year=int(ano))
        if mes and str(mes).isdigit():
            qs = qs.filter(data__month=int(mes))
        busca = (params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(numero__icontains=busca)
                | Q(historico__icontains=busca)
                | Q(referencia__icontains=busca),
            )
        return qs

    def create(self, request, *args, **kwargs):
        dados = dict(request.data)
        dados['empresa'] = self._empresa_ativa().id
        lancamento = criar_lancamento(
            dados=dados, usuario=request.user,
            postar=bool(dados.get('postar')),
        )
        lancamento = self.get_queryset().get(pk=lancamento.pk)
        return Response(
            self.get_serializer(lancamento).data,
            status=status.HTTP_201_CREATED,
        )

    def destroy(self, request, *args, **kwargs):
        lancamento = self.get_object()
        if lancamento.status != LancamentoContabil.Status.RASCUNHO:
            raise ValidationError(
                {'status': 'Só rascunho pode ser excluído; postado se estorna.'},
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=['get'])
    def painel(self, request):
        ano, mes = self._competencia()
        dados = montar_painel_contabil(
            empresa=self._empresa_ativa(), ano=ano, mes=mes,
        )
        dados['ultimos_lancamentos'] = LancamentoContabilSerializer(
            dados['ultimos_lancamentos'], many=True,
        ).data
        dados['obrigacoes'] = ObrigacaoSpedSerializer(
            dados['obrigacoes'], many=True,
        ).data
        return Response(dados)

    @action(detail=False, methods=['post'], url_path='gerar-automaticos')
    def gerar_automaticos(self, request):
        ano, mes = self._competencia(request.data)
        resultado = gerar_lancamentos_automaticos(
            empresa=self._empresa_ativa(), ano=ano, mes=mes,
            usuario=request.user,
        )
        return Response(resultado)

    @action(detail=True, methods=['post'])
    def postar(self, request, pk=None):
        lancamento = postar_lancamento(self.get_object(), usuario=request.user)
        return Response(self.get_serializer(
            self.get_queryset().get(pk=lancamento.pk),
        ).data)

    @action(detail=True, methods=['post'])
    def estornar(self, request, pk=None):
        inverso = estornar_lancamento(
            self.get_object(),
            motivo=str(request.data.get('motivo') or ''),
            usuario=request.user,
        )
        return Response(self.get_serializer(
            self.get_queryset().get(pk=inverso.pk),
        ).data)


class MapeamentoContabilViewSet(_BaseContabilViewSet):
    serializer_class = MapeamentoContabilSerializer
    queryset = MapeamentoContabil.objects.select_related(
        'empresa', 'conta_debito', 'conta_credito',
    ).all()

    def perform_create(self, serializer):
        serializer.save(empresa=self._empresa_ativa())


class ObrigacaoSpedViewSet(_BaseContabilViewSet):
    serializer_class = ObrigacaoSpedSerializer
    queryset = ObrigacaoSped.objects.select_related('empresa').all()

    def get_queryset(self):
        qs = super().get_queryset()
        tipo = (self.request.query_params.get('tipo') or '').strip().upper()
        if tipo in ObrigacaoSped.Tipo.values:
            qs = qs.filter(tipo=tipo)
        status_filtro = (self.request.query_params.get('status') or '').strip().upper()
        if status_filtro in ObrigacaoSped.Status.values:
            qs = qs.filter(status=status_filtro)
        return qs

    def perform_create(self, serializer):
        obrigacao = serializer.save(empresa=self._empresa_ativa())
        if not obrigacao.prazo:
            obrigacao.prazo = prazo_obrigacao(
                obrigacao.tipo, obrigacao.ano, obrigacao.mes,
            )
            obrigacao.save(update_fields=['prazo'])

    @action(detail=True, methods=['post'])
    def gerar(self, request, pk=None):
        obrigacao = gerar_obrigacao_sped(self.get_object())
        return Response(self.get_serializer(obrigacao).data)

    @action(detail=True, methods=['post'])
    def validar(self, request, pk=None):
        obrigacao = self.get_object()
        if not obrigacao.conteudo_arquivo:
            raise ValidationError({'arquivo': 'Gere o arquivo antes de validar.'})
        obrigacao.validacao_json = validar_arquivo_sped(obrigacao.conteudo_arquivo)
        if obrigacao.validacao_json['ok'] and obrigacao.status != ObrigacaoSped.Status.ENTREGUE:
            obrigacao.status = ObrigacaoSped.Status.VALIDADO
        obrigacao.save(update_fields=['validacao_json', 'status', 'atualizado_em'])
        return Response(self.get_serializer(obrigacao).data)

    @action(detail=True, methods=['get'])
    def baixar(self, request, pk=None):
        obrigacao = self.get_object()
        if not obrigacao.conteudo_arquivo:
            raise ValidationError({'arquivo': 'Gere o arquivo antes de baixar.'})
        resposta = HttpResponse(
            obrigacao.conteudo_arquivo, content_type='text/plain; charset=utf-8',
        )
        resposta['Content-Disposition'] = (
            f'attachment; filename="{obrigacao.arquivo_nome or "sped.txt"}"'
        )
        return resposta

    @action(detail=True, methods=['post'], url_path='marcar-entregue')
    def marcar_entregue(self, request, pk=None):
        obrigacao = self.get_object()
        obrigacao.status = ObrigacaoSped.Status.ENTREGUE
        observacao = str(request.data.get('observacao') or '').strip()
        if observacao:
            obrigacao.observacao = observacao
        obrigacao.save(update_fields=['status', 'observacao', 'atualizado_em'])
        return Response(self.get_serializer(obrigacao).data)


class PeriodoContabilViewSet(_BaseContabilViewSet):
    serializer_class = PeriodoContabilSerializer
    queryset = PeriodoContabil.objects.select_related('empresa').all()
    http_method_names = ['get', 'post', 'head', 'options']

    @action(detail=False, methods=['post'])
    def fechar(self, request):
        ano, mes = self._competencia(request.data)
        periodo, _ = PeriodoContabil.objects.get_or_create(
            empresa=self._empresa_ativa(), ano=ano, mes=mes,
        )
        periodo.status = PeriodoContabil.Status.FECHADO
        periodo.fechado_em = timezone.now()
        periodo.fechado_por = request.user
        periodo.save(update_fields=['status', 'fechado_em', 'fechado_por'])
        return Response(self.get_serializer(periodo).data)

    @action(detail=False, methods=['post'])
    def reabrir(self, request):
        ano, mes = self._competencia(request.data)
        periodo, _ = PeriodoContabil.objects.get_or_create(
            empresa=self._empresa_ativa(), ano=ano, mes=mes,
        )
        periodo.status = PeriodoContabil.Status.ABERTO
        periodo.fechado_em = None
        periodo.fechado_por = None
        periodo.save(update_fields=['status', 'fechado_em', 'fechado_por'])
        return Response(self.get_serializer(periodo).data)


class _RelatorioContabilView(APIView):
    permission_classes = [IsAuthenticated, RbacPermission]
    rbac_modulo = 'contabil'

    def _empresa(self, request) -> Empresa:
        empresa = resolver_empresa_ativa(request, request.user)
        if empresa is None:
            raise ValidationError({'empresa': 'Nenhuma empresa ativa no contexto.'})
        return empresa

    def _competencia(self, request) -> tuple[int, int]:
        hoje = timezone.localdate()
        try:
            ano = int(request.query_params.get('ano') or hoje.year)
            mes = int(request.query_params.get('mes') or hoje.month)
        except (TypeError, ValueError):
            raise ValidationError({'competencia': 'Ano/mês inválidos.'})
        return ano, mes


class BalanceteOnda2View(_RelatorioContabilView):
    def get(self, request):
        ano, mes = self._competencia(request)
        return Response(montar_balancete(
            empresa_id=self._empresa(request).id, ano=ano, mes=mes,
        ))


class DreContabilView(_RelatorioContabilView):
    def get(self, request):
        ano, mes = self._competencia(request)
        return Response(montar_dre(
            empresa_id=self._empresa(request).id, ano=ano, mes=mes,
        ))


class BalancoContabilView(_RelatorioContabilView):
    def get(self, request):
        ano, mes = self._competencia(request)
        return Response(montar_balanco(
            empresa_id=self._empresa(request).id, ano=ano, mes=mes,
        ))


class RazaoContabilView(_RelatorioContabilView):
    def get(self, request):
        ano, mes = self._competencia(request)
        conta = request.query_params.get('conta')
        if not conta or not str(conta).isdigit():
            raise ValidationError({'conta': 'Informe a conta do razão.'})
        return Response(montar_razao(
            empresa_id=self._empresa(request).id,
            conta_id=int(conta), ano=ano, mes=mes,
        ))


class SeedPlanoContabilView(_RelatorioContabilView):
    def post(self, request):
        return Response(semear_plano_referencial(empresa=self._empresa(request)))
