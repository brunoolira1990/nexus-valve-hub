"""API do Módulo 12 — Folha / RH (/api/rh/).

Escopo multiempresa + RBAC do módulo ``folha-rh`` via
``EmpresaEscopoMixin`` em todas as ViewSets. Exceção: ``meus-holerites``
e o detalhe/PDF do próprio holerite, acessíveis ao colaborador logado
sem o módulo (só os dele).
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cadastros.models import Colaborador
from apps.core.empresa_escopo import EmpresaEscopoMixin, ids_grupo_empresa
from apps.core.rbac import empresas_permitidas_ids, modulos_do_usuario
from nexus_erp.pagination import NexusPageNumberPagination

from . import services
from .models import (
    Beneficio,
    Ferias,
    FolhaMensal,
    Holerite,
    ObrigacaoRh,
    ProvisaoRh,
    RegistroPonto,
    Rubrica,
    TabelaLegal,
    VinculoEmprego,
)
from .pdf import holerite_pdf_bytes
from .serializers import (
    BeneficioSerializer,
    FeriasSerializer,
    FolhaMensalSerializer,
    HoleriteSerializer,
    ObrigacaoRhSerializer,
    ProvisaoRhSerializer,
    RegistroPontoSerializer,
    RubricaSerializer,
    TabelaLegalSerializer,
    VinculoEmpregoListaSerializer,
    VinculoEmpregoSerializer,
)

MODULO = 'folha-rh'


def _empresa_ids_escopo(request) -> list[int] | None:
    """Ids de empresa do contexto; None = todas (admin/legado consolidado)."""
    bruto = (
        request.headers.get('X-Empresa-Id')
        or request.query_params.get('empresa')
        or request.query_params.get('empresa_id')
        or ''
    ).strip()
    permitidas = empresas_permitidas_ids(request.user)
    if bruto and bruto.lower() not in {'todas', 'todos', 'consolidado', 'all', '*'}:
        if bruto.lower().startswith('grupo:'):
            resto = bruto.split(':', 1)[1].strip()
            if resto.isdigit():
                ids = ids_grupo_empresa(int(resto))
                if permitidas is not None:
                    ids = [i for i in ids if i in permitidas]
                return ids
        if bruto.isdigit():
            return [int(bruto)]
    return permitidas


def _filtrar_empresas(qs, request, campo='empresa_id'):
    ids = _empresa_ids_escopo(request)
    if ids is None:
        return qs
    return qs.filter(**{f'{campo}__in': ids})


class _BaseRhMixin(EmpresaEscopoMixin):
    rbac_modulo = MODULO
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination

    def _validar_vinculo_no_escopo(self, vinculo_id) -> None:
        """Impede criar registro para vínculo de empresa fora do escopo."""
        if not vinculo_id:
            return
        permitido = _filtrar_empresas(
            VinculoEmprego.objects.filter(pk=vinculo_id), self.request,
        ).exists()
        if not permitido:
            raise ValidationError({'vinculo': 'Vínculo fora do escopo de empresas.'})

    def perform_create(self, serializer):
        self._validar_vinculo_no_escopo(serializer.validated_data.get('vinculo_id')
                                        or getattr(serializer.validated_data.get('vinculo'), 'id', None))
        serializer.save()

    def perform_update(self, serializer):
        self._validar_vinculo_no_escopo(
            getattr(serializer.validated_data.get('vinculo'), 'id', None)
        )
        serializer.save()


class PainelRhView(EmpresaEscopoMixin, APIView):
    rbac_modulo = MODULO
    permission_classes = [IsAuthenticated]
    queryset = VinculoEmprego.objects.all()

    def get(self, request):
        hoje = timezone.localdate()
        vinculos = _filtrar_empresas(
            VinculoEmprego.objects.select_related('colaborador', 'empresa'), request,
        )
        ativos = vinculos.filter(status=VinculoEmprego.Status.ATIVO)
        folhas_mes = _filtrar_empresas(
            FolhaMensal.objects.filter(
                competencia_ano=hoje.year, competencia_mes=hoje.month,
                tipo=FolhaMensal.Tipo.MENSAL,
            ), request,
        )
        folha_mes = None
        if folhas_mes.exists():
            agregados = folhas_mes.aggregate(
                liquido=Sum('total_liquido'), custo=Sum('custo_total'),
            )
            folha_mes = {
                'competencia': f'{hoje.year}-{hoje.month:02d}',
                'liquido': str(agregados['liquido'] or Decimal('0')),
                'custo_total': str(agregados['custo'] or Decimal('0')),
                'status': folhas_mes.order_by('-id').first().status,
                'folhas': folhas_mes.count(),
            }
        ferias_proximas = _filtrar_empresas(
            Ferias.objects.select_related('vinculo__colaborador').filter(
                status__in=[Ferias.Status.PROGRAMADA, Ferias.Status.APROVADA],
                inicio__gte=hoje,
            ).order_by('inicio'),
            request, campo='vinculo__empresa_id',
        )[:10]
        obrigacoes = _filtrar_empresas(
            ObrigacaoRh.objects.filter(
                status__in=[ObrigacaoRh.Status.PENDENTE, ObrigacaoRh.Status.GERADA],
            ).order_by('prazo'),
            request,
        )[:10]
        aniversariantes = [
            {
                'vinculo_id': v.id,
                'nome': v.colaborador.nome,
                'dia': v.colaborador.data_nascimento.day,
                'departamento': v.departamento,
            }
            for v in ativos.filter(colaborador__data_nascimento__month=hoje.month)
            if v.colaborador.data_nascimento
        ]
        custo_departamento = []
        if folhas_mes.exists():
            linhas = (
                Holerite.objects.filter(folha__in=folhas_mes)
                .values('vinculo__departamento')
                .annotate(
                    proventos=Sum('total_proventos'),
                    fgts=Sum('fgts'),
                    encargos=Sum('encargos_patronais'),
                )
                .order_by('vinculo__departamento')
            )
            custo_departamento = [
                {
                    'departamento': linha['vinculo__departamento'] or 'Sem departamento',
                    'custo': str(
                        (linha['proventos'] or Decimal('0'))
                        + (linha['fgts'] or Decimal('0'))
                        + (linha['encargos'] or Decimal('0'))
                    ),
                }
                for linha in linhas
            ]
        provisoes = _filtrar_empresas(
            ProvisaoRh.objects.filter(
                competencia_ano=hoje.year, competencia_mes=hoje.month,
            ), request,
        )
        provisao_mes = {
            'competencia': f'{hoje.year}-{hoje.month:02d}',
            'total': str(provisoes.aggregate(t=Sum('valor'))['t'] or Decimal('0')),
            'por_tipo': {
                p['tipo']: str(p['total'] or Decimal('0'))
                for p in provisoes.values('tipo').annotate(total=Sum('valor'))
            },
        }
        return Response({
            'colaboradores_ativos': ativos.count(),
            'folha_mes': folha_mes,
            'ferias_proximas': FeriasSerializer(ferias_proximas, many=True).data,
            'obrigacoes_pendentes': ObrigacaoRhSerializer(obrigacoes, many=True).data,
            'aniversariantes_mes': aniversariantes,
            'admissoes_90d': vinculos.filter(
                data_admissao__gte=hoje - timedelta(days=90),
            ).count(),
            'desligamentos_90d': vinculos.filter(
                data_demissao__gte=hoje - timedelta(days=90),
            ).count(),
            'custo_por_departamento': custo_departamento,
            'provisao_mes': provisao_mes,
        })


class VinculoEmpregoViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    queryset = VinculoEmprego.objects.select_related('colaborador', 'empresa').all()

    def get_serializer_class(self):
        if self.action == 'list':
            return VinculoEmpregoListaSerializer
        return VinculoEmpregoSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro in VinculoEmprego.Status.values:
            qs = qs.filter(status=status_filtro)
        departamento = (params.get('departamento') or '').strip()
        if departamento:
            qs = qs.filter(departamento__icontains=departamento)
        busca = (params.get('search') or params.get('busca') or '').strip()
        if busca:
            qs = qs.filter(
                Q(colaborador__nome__icontains=busca)
                | Q(matricula__icontains=busca)
                | Q(cargo__icontains=busca)
            )
        return qs

    @action(detail=True, methods=['post'])
    def desligar(self, request, pk=None):
        vinculo = self.get_object()
        dados = request.data or {}
        data_demissao = dados.get('data_demissao')
        if not data_demissao:
            raise ValidationError({'data_demissao': 'Informe a data de demissão.'})
        try:
            data_demissao = date.fromisoformat(str(data_demissao)[:10])
        except ValueError:
            raise ValidationError({'data_demissao': 'Data inválida (use AAAA-MM-DD).'})
        tipo_rescisao = (dados.get('tipo_rescisao') or 'SEM_JUSTA_CAUSA').upper()
        if tipo_rescisao not in VinculoEmprego.TipoRescisao.values:
            raise ValidationError({'tipo_rescisao': 'Tipo de rescisão inválido.'})
        vinculo.data_demissao = data_demissao
        vinculo.motivo_demissao = dados.get('motivo') or dados.get('motivo_demissao') or ''
        vinculo.tipo_rescisao = tipo_rescisao
        if dados.get('aviso_previo_dias') is not None:
            vinculo.aviso_previo_dias = int(dados['aviso_previo_dias'])
        vinculo.status = VinculoEmprego.Status.DESLIGADO
        vinculo.save()
        folha = FolhaMensal.objects.create(
            empresa=vinculo.empresa,
            competencia_ano=data_demissao.year,
            competencia_mes=data_demissao.month,
            tipo=FolhaMensal.Tipo.RESCISAO,
            observacoes=f'Rescisão de {vinculo.colaborador.nome} ({tipo_rescisao}).',
        )
        services.calcular_folha(folha, vinculo_id=vinculo.id)
        folha.refresh_from_db()
        return Response({
            'vinculo': VinculoEmpregoSerializer(vinculo).data,
            'folha_rescisao': FolhaMensalSerializer(folha).data,
        })

    @action(detail=True, methods=['get'], url_path='saldo-ferias')
    def saldo_ferias(self, request, pk=None):
        return Response(services.saldo_ferias(self.get_object()))

    @action(detail=True, methods=['get'], url_path='banco-horas')
    def banco_horas(self, request, pk=None):
        hoje = timezone.localdate()
        try:
            ano = int(request.query_params.get('ano') or hoje.year)
            mes = int(request.query_params.get('mes') or hoje.month)
        except ValueError:
            raise ValidationError({'competencia': 'Ano/mês inválidos.'})
        if not 1 <= mes <= 12:
            raise ValidationError({'mes': 'Mês deve estar entre 1 e 12.'})
        return Response(services.banco_horas(self.get_object(), ano, mes))


class RubricaViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = RubricaSerializer
    queryset = Rubrica.objects.select_related('empresa').all()

    def get_queryset(self):
        # Rubrica compartilhada (empresa null) aparece em qualquer escopo.
        qs = Rubrica.objects.select_related('empresa').all()
        return self.aplicar_escopo_empresa_compartilhado(qs)


class TabelaLegalViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = TabelaLegalSerializer
    queryset = TabelaLegal.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        tipo = (self.request.query_params.get('tipo') or '').strip().upper()
        if tipo in TabelaLegal.Tipo.values:
            qs = qs.filter(tipo=tipo)
        return qs


class FolhaMensalViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = FolhaMensalSerializer
    queryset = (
        FolhaMensal.objects.select_related('empresa')
        .annotate(holerites_count_anotado=Count('holerites'))
        .order_by('-competencia_ano', '-competencia_mes', 'tipo', '-id')
    )

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        for campo, param in (
            ('competencia_ano', 'ano'), ('competencia_mes', 'mes'),
        ):
            valor = params.get(param)
            if valor and str(valor).isdigit():
                qs = qs.filter(**{campo: int(valor)})
        tipo = (params.get('tipo') or '').strip().upper()
        if tipo in FolhaMensal.Tipo.values:
            qs = qs.filter(tipo=tipo)
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro in FolhaMensal.Status.values:
            qs = qs.filter(status=status_filtro)
        return qs

    def _executar(self, funcao, *args, **kwargs):
        try:
            return funcao(*args, **kwargs)
        except services.FolhaError as erro:
            raise ValidationError({'detail': str(erro)})

    @action(detail=True, methods=['post'])
    def calcular(self, request, pk=None):
        folha = self.get_object()
        vinculo_id = (request.data or {}).get('vinculo_id')
        self._executar(services.calcular_folha, folha, vinculo_id=vinculo_id)
        folha.refresh_from_db()
        return Response(FolhaMensalSerializer(folha).data)

    @action(detail=True, methods=['post'])
    def fechar(self, request, pk=None):
        folha = self.get_object()
        self._executar(services.fechar_folha, folha, usuario=request.user)
        folha.refresh_from_db()
        return Response(FolhaMensalSerializer(folha).data)

    @action(detail=True, methods=['post'], url_path='gerar-titulos')
    def gerar_titulos(self, request, pk=None):
        folha = self.get_object()
        return Response(self._executar(
            services.gerar_titulos, folha, usuario=request.user,
        ))

    @action(detail=True, methods=['post'], url_path='gerar-lancamentos')
    def gerar_lancamentos(self, request, pk=None):
        folha = self.get_object()
        return Response(self._executar(
            services.gerar_lancamentos, folha, usuario=request.user,
        ))

    @action(detail=True, methods=['get'])
    def holerites(self, request, pk=None):
        folha = self.get_object()
        qs = (
            Holerite.objects.filter(folha=folha)
            .select_related('vinculo__colaborador', 'folha__empresa')
            .prefetch_related('itens')
        )
        pagina = self.paginate_queryset(qs)
        if pagina is not None:
            return self.get_paginated_response(
                HoleriteSerializer(pagina, many=True).data
            )
        return Response(HoleriteSerializer(qs, many=True).data)


class HoleriteViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = HoleriteSerializer
    queryset = (
        Holerite.objects.select_related(
            'vinculo__colaborador', 'folha__empresa',
        ).prefetch_related('itens').all()
    )
    empresa_campo = 'folha__empresa'
    http_method_names = ['get', 'head', 'options']

    def get_permissions(self):
        # Detalhe/PDF: dono do holerite ou quem tem o módulo folha-rh.
        if self.action in ('retrieve', 'pdf'):
            return [IsAuthenticated()]
        return super().get_permissions()

    def _eh_dono(self, holerite) -> bool:
        return holerite.vinculo.colaborador.usuario_id == self.request.user.id

    def get_object(self):
        if self.action in ('retrieve', 'pdf'):
            holerite = (
                Holerite.objects.select_related(
                    'vinculo__colaborador', 'folha__empresa',
                ).prefetch_related('itens').filter(pk=self.kwargs['pk']).first()
            )
            if holerite is None:
                from rest_framework.exceptions import NotFound
                raise NotFound('Holerite não encontrado.')
            if self._eh_dono(holerite):
                return holerite
            if MODULO not in modulos_do_usuario(self.request.user):
                raise PermissionDenied('Você não tem permissão para acessar este módulo.')
            permitidas = empresas_permitidas_ids(self.request.user)
            if permitidas is not None and holerite.folha.empresa_id not in permitidas:
                raise PermissionDenied('Você não tem acesso à empresa deste holerite.')
            return holerite
        return super().get_object()

    @action(detail=True, methods=['get'])
    def pdf(self, request, pk=None):
        holerite = self.get_object()
        conteudo = holerite_pdf_bytes(holerite)
        resposta = HttpResponse(conteudo, content_type='application/pdf')
        resposta['Content-Disposition'] = (
            f'attachment; filename="holerite-{holerite.folha.competencia}'
            f'-{holerite.id}.pdf"'
        )
        return resposta


class MeusHoleritesView(APIView):
    """Holerites do usuário logado (colaborador.usuario), sem módulo folha-rh."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        colaborador = Colaborador.objects.filter(usuario=request.user).first()
        if colaborador is None:
            return Response({
                'count': 0,
                'results': [],
                'mensagem': (
                    'Seu usuário ainda não está vinculado a um colaborador; '
                    'peça ao RH para vincular.'
                ),
            })
        qs = (
            Holerite.objects.filter(vinculo__colaborador=colaborador)
            .select_related('vinculo__colaborador', 'folha__empresa')
            .prefetch_related('itens')
            .order_by('-folha__competencia_ano', '-folha__competencia_mes', '-id')
        )
        return Response({
            'count': qs.count(),
            'results': HoleriteSerializer(qs, many=True).data,
            'mensagem': None,
        })


class FeriasViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = FeriasSerializer
    queryset = Ferias.objects.select_related('vinculo__colaborador').all()
    empresa_campo = 'vinculo__empresa'

    def get_queryset(self):
        qs = super().get_queryset()
        status_filtro = (self.request.query_params.get('status') or '').strip().upper()
        if status_filtro in Ferias.Status.values:
            qs = qs.filter(status=status_filtro)
        vinculo = self.request.query_params.get('vinculo')
        if vinculo and str(vinculo).isdigit():
            qs = qs.filter(vinculo_id=int(vinculo))
        return qs

    @action(detail=True, methods=['post'])
    def aprovar(self, request, pk=None):
        ferias = self.get_object()
        if ferias.status == Ferias.Status.CANCELADA:
            raise ValidationError({'detail': 'Férias canceladas não podem ser aprovadas.'})
        if ferias.folha_id and ferias.status in (
            Ferias.Status.APROVADA, Ferias.Status.GOZADA,
        ):
            return Response({
                'ferias': FeriasSerializer(ferias).data,
                'folha_ferias': FolhaMensalSerializer(ferias.folha).data,
            })
        ferias.status = Ferias.Status.APROVADA
        ferias.save(update_fields=['status', 'atualizado_em'])
        folha = FolhaMensal.objects.create(
            empresa=ferias.vinculo.empresa,
            competencia_ano=ferias.inicio.year,
            competencia_mes=ferias.inicio.month,
            tipo=FolhaMensal.Tipo.FERIAS,
            observacoes=f'Férias de {ferias.vinculo.colaborador.nome}.',
        )
        services.calcular_folha(folha, vinculo_id=ferias.vinculo_id)
        holerite = folha.holerites.filter(vinculo=ferias.vinculo).first()
        ferias.folha = folha
        if holerite is not None:
            ferias.valor_bruto = holerite.total_proventos
            terco = holerite.itens.filter(rubrica_codigo='TERCO_FERIAS').aggregate(
                total=Sum('valor'),
            )['total']
            ferias.valor_terco = terco or Decimal('0')
            ferias.valor_liquido = holerite.liquido
        ferias.save()
        folha.refresh_from_db()
        return Response({
            'ferias': FeriasSerializer(ferias).data,
            'folha_ferias': FolhaMensalSerializer(folha).data,
        })


class RegistroPontoViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = RegistroPontoSerializer
    queryset = RegistroPonto.objects.select_related('vinculo__colaborador').all()
    empresa_campo = 'vinculo__empresa'

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        vinculo = params.get('vinculo')
        if vinculo and str(vinculo).isdigit():
            qs = qs.filter(vinculo_id=int(vinculo))
        ano, mes = params.get('ano'), params.get('mes')
        if ano and str(ano).isdigit():
            qs = qs.filter(data__year=int(ano))
        if mes and str(mes).isdigit():
            qs = qs.filter(data__month=int(mes))
        return qs

    @action(detail=False, methods=['post'])
    def importar(self, request):
        """Importa CSV: matricula;data;entrada;saida_almoco;retorno;saida."""
        conteudo = (request.data or {}).get('conteudo_csv') or ''
        if not str(conteudo).strip():
            raise ValidationError({'conteudo_csv': 'Envie o conteúdo CSV.'})
        vinculos = _filtrar_empresas(
            VinculoEmprego.objects.exclude(matricula=''), request,
        )
        por_matricula: dict[str, list[VinculoEmprego]] = {}
        for vinculo in vinculos:
            por_matricula.setdefault(vinculo.matricula, []).append(vinculo)

        def parse_data(texto):
            texto = texto.strip()
            for formato in ('%Y-%m-%d', '%d/%m/%Y'):
                try:
                    return datetime.strptime(texto, formato).date()
                except ValueError:
                    continue
            raise ValueError(f'data inválida: {texto!r}')

        def parse_hora(texto):
            texto = texto.strip()
            if not texto:
                return None
            for formato in ('%H:%M', '%H:%M:%S'):
                try:
                    return datetime.strptime(texto, formato).time()
                except ValueError:
                    continue
            raise ValueError(f'hora inválida: {texto!r}')

        importados, erros = 0, []
        leitor = csv.reader(io.StringIO(str(conteudo)), delimiter=';')
        for numero_linha, colunas in enumerate(leitor, start=1):
            if not colunas or not any(c.strip() for c in colunas):
                continue
            if colunas[0].strip().lower() == 'matricula':
                continue  # cabeçalho
            try:
                if len(colunas) < 6:
                    raise ValueError(
                        'esperado: matricula;data;entrada;saida_almoco;retorno;saida'
                    )
                matricula = colunas[0].strip()
                encontrados = por_matricula.get(matricula) or []
                if not encontrados:
                    raise ValueError(f'matrícula não encontrada: {matricula}')
                if len(encontrados) > 1:
                    raise ValueError(
                        f'matrícula {matricula} existe em mais de uma empresa; '
                        'importe com o contexto de empresa (?empresa=).'
                    )
                vinculo = encontrados[0]
                RegistroPonto.objects.update_or_create(
                    vinculo=vinculo,
                    data=parse_data(colunas[1]),
                    defaults={
                        'entrada': parse_hora(colunas[2]),
                        'saida_almoco': parse_hora(colunas[3]),
                        'retorno_almoco': parse_hora(colunas[4]),
                        'saida': parse_hora(colunas[5]),
                        'origem': RegistroPonto.Origem.IMPORTACAO,
                    },
                )
                importados += 1
            except ValueError as erro:
                erros.append({'linha': numero_linha, 'erro': str(erro)})
        return Response({'importados': importados, 'erros': erros})


class BeneficioViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = BeneficioSerializer
    queryset = Beneficio.objects.select_related('vinculo__colaborador').all()
    empresa_campo = 'vinculo__empresa'

    def get_queryset(self):
        qs = super().get_queryset()
        vinculo = self.request.query_params.get('vinculo')
        if vinculo and str(vinculo).isdigit():
            qs = qs.filter(vinculo_id=int(vinculo))
        return qs


class ProvisaoRhViewSet(_BaseRhMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = ProvisaoRhSerializer
    queryset = ProvisaoRh.objects.select_related('empresa').all()
    http_method_names = ['get', 'head', 'options']


class ObrigacaoRhViewSet(_BaseRhMixin, viewsets.ModelViewSet):
    serializer_class = ObrigacaoRhSerializer
    queryset = ObrigacaoRh.objects.select_related('empresa').all()

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro in ObrigacaoRh.Status.values:
            qs = qs.filter(status=status_filtro)
        ano, mes = params.get('ano'), params.get('mes')
        if ano and str(ano).isdigit():
            qs = qs.filter(competencia_ano=int(ano))
        if mes and str(mes).isdigit():
            qs = qs.filter(competencia_mes=int(mes))
        return qs

    @action(detail=True, methods=['post'])
    def marcar(self, request, pk=None):
        obrigacao = self.get_object()
        novo_status = ((request.data or {}).get('status') or '').strip().upper()
        if novo_status not in ObrigacaoRh.Status.values:
            raise ValidationError({
                'status': f'Status inválido. Use: {", ".join(ObrigacaoRh.Status.values)}.',
            })
        obrigacao.status = novo_status
        obrigacao.save(update_fields=['status', 'atualizado_em'])
        return Response(ObrigacaoRhSerializer(obrigacao).data)
