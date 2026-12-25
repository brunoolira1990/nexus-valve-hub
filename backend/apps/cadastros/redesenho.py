"""Redesenho de Cadastros (Onda 2): resumo/KPIs, inativação com motivo,
vínculos por empresa, avaliação de fornecedor, duplicidades e histórico 360.

Cadastro compartilhado entre empresas + condições por empresa (padrão
TOTVS/SAP/Sankhya). Matriz/filiais: grupo = matriz + filiais.
"""

from __future__ import annotations

from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.empresa_escopo import empresas_acessiveis
from apps.core.rbac import usuario_restrito

from .models import Cliente, Empresa, Fornecedor, Transportadora
from .serializers import (
    AvaliacaoFornecedorSerializer,
    ClienteEmpresaSerializer,
    FornecedorEmpresaSerializer,
    TransportadoraEmpresaSerializer,
)
from .utils import normalizar_cnpj


def _bool_param(request, nome):
    valor = (request.query_params.get(nome) or '').strip().lower()
    if valor in ('true', '1', 'sim'):
        return True
    if valor in ('false', '0', 'nao', 'não'):
        return False
    return None


def aplicar_filtros_cadastro(qs, request, *, bloqueado=False):
    ativo = _bool_param(request, 'ativo')
    if ativo is not None and 'ativo' in {f.name for f in qs.model._meta.get_fields()}:
        qs = qs.filter(ativo=ativo)
    if bloqueado and 'bloqueado' in {f.name for f in qs.model._meta.get_fields()}:
        valor = _bool_param(request, 'bloqueado')
        if valor is not None:
            qs = qs.filter(bloqueado=valor)
    uf = (request.query_params.get('uf') or '').strip()
    if uf and 'uf' in {f.name for f in qs.model._meta.get_fields()}:
        qs = qs.filter(uf__iexact=uf.upper())
    return qs


class CadastroRedesenhoMixin:
    """Ações comuns das listas de cadastro (resumo, inativar/reativar, vínculos)."""

    vinculo_serializer = None
    vinculo_campo = None  # 'cliente' | 'fornecedor' | 'transportadora'

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        model = self.queryset.model
        qs = model.objects.all()
        if model is Empresa and usuario_restrito(request.user):
            qs = qs.filter(pk__in=[e.pk for e in empresas_acessiveis(request.user)])
        dados = {'total': qs.count()}
        campos = {f.name for f in model._meta.get_fields()}
        if 'ativo' in campos:
            dados['ativos'] = qs.filter(ativo=True).count()
            dados['inativos'] = qs.filter(ativo=False).count()
        if 'bloqueado' in campos:
            dados['bloqueados'] = qs.filter(bloqueado=True).count()
        # KPI so com numero util (Bruno 2026-12-25): somar limite de
        # credito nao diz nada (quase todos sem limite) - contar quem
        # tem limite definido, quem esta sem contato e os novos do mes.
        if 'criado_em' in campos:
            hoje = timezone.localdate()
            dados['novos_mes'] = qs.filter(
                criado_em__year=hoje.year, criado_em__month=hoje.month,
            ).count()
        if model is Cliente:
            dados['com_limite'] = qs.filter(
                ativo=True, limite_credito__gt=0,
            ).count()
            dados['sem_contato'] = qs.filter(
                Q(email='') & Q(telefone='') & Q(celular='')
            ).count()
        if model is Fornecedor:
            dados['avaliacao_media'] = qs.aggregate(
                v=Avg('avaliacoes__qualidade')
            )['v']
            dados['sem_avaliacao'] = qs.filter(avaliacoes__isnull=True).count()
            dados['sem_contato'] = qs.filter(
                Q(email='') & Q(telefone='') & Q(celular='')
            ).count()
        if model is Empresa:
            dados['matrizes'] = qs.filter(empresa_pai__isnull=True).count()
            dados['filiais'] = qs.filter(empresa_pai__isnull=False).count()
            dados['certificados_vencendo_30d'] = qs.filter(
                certificado_validade__isnull=False,
                certificado_validade__lte=timezone.localdate() + timezone.timedelta(days=30),
                certificado_validade__gte=timezone.localdate(),
            ).count()
            dados['certificados_vencidos'] = qs.filter(
                certificado_validade__isnull=False,
                certificado_validade__lt=timezone.localdate(),
            ).count()
            dados['sem_certificado'] = qs.filter(
                Q(certificado_validade__isnull=True)
            ).count()
        if model is Transportadora:
            dados['com_valor_km'] = qs.filter(valor_km__gt=0).count()
            dados['sem_placa'] = qs.filter(Q(placa_padrao='')).count()
            dados['sem_contato'] = qs.filter(
                Q(email='') & Q(telefone='') & Q(celular='')
            ).count()
        if model.__name__ == 'Colaborador':
            dados['com_acesso'] = qs.filter(usuario__isnull=False).count()
            dados['sem_email'] = qs.filter(Q(email='')).count()
        return Response(dados)

    @action(detail=True, methods=['post'], url_path='inativar')
    def inativar(self, request, pk=None):
        obj = self.get_object()
        if not hasattr(obj, 'ativo'):
            return Response({'detail': 'Cadastro sem status ativo/inativo.'}, status=400)
        motivo = (request.data.get('motivo') or '').strip()
        obj.ativo = False
        if hasattr(obj, 'motivo_inativacao'):
            obj.motivo_inativacao = motivo
        if hasattr(obj, 'inativado_em'):
            obj.inativado_em = timezone.now()
        obj.save()
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=['post'], url_path='reativar')
    def reativar(self, request, pk=None):
        obj = self.get_object()
        if not hasattr(obj, 'ativo'):
            return Response({'detail': 'Cadastro sem status ativo/inativo.'}, status=400)
        obj.ativo = True
        if hasattr(obj, 'motivo_inativacao'):
            obj.motivo_inativacao = ''
        if hasattr(obj, 'inativado_em'):
            obj.inativado_em = None
        obj.save()
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=['get', 'post'], url_path='vinculos-empresa')
    def vinculos_empresa(self, request, pk=None):
        if self.vinculo_serializer is None:
            return Response({'detail': 'Vínculos por empresa não se aplicam.'}, status=400)
        obj = self.get_object()
        if request.method == 'GET':
            vinculos = obj.vinculos_empresa.select_related('empresa').all()
            return Response(self.vinculo_serializer(vinculos, many=True).data)
        empresa_id = request.data.get('empresa')
        if not empresa_id:
            return Response({'empresa': 'Informe a empresa do vínculo.'}, status=400)
        acessiveis = {e.pk for e in empresas_acessiveis(request.user)}
        if usuario_restrito(request.user) and int(empresa_id) not in acessiveis:
            return Response({'detail': 'Sem acesso a esta empresa.'}, status=403)
        dados = {k: v for k, v in request.data.items() if k != self.vinculo_campo}
        serializer = self.vinculo_serializer(data=dados)
        serializer.is_valid(raise_exception=True)
        vinculo, _criado = serializer.Meta.model.objects.update_or_create(
            **{self.vinculo_campo: obj, 'empresa_id': int(empresa_id)},
            defaults={
                k: v for k, v in serializer.validated_data.items() if k != 'empresa'
            },
        )
        return Response(
            self.vinculo_serializer(vinculo).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=['get'], url_path='visao-360')
    def visao_360(self, request, pk=None):
        """Detalhe 360: KPIs, contatos/endereços, vínculos e histórico."""
        from .visao360 import montar_visao_360

        return Response(montar_visao_360(request, self.get_object()))

    @action(detail=True, methods=['get'], url_path='historico')
    def historico(self, request, pk=None):
        """Histórico 360 resumido: contagens dos registros ligados ao cadastro."""
        obj = self.get_object()
        itens = []
        for rel in obj._meta.related_objects:
            acessor = rel.get_accessor_name()
            if not acessor:
                continue
            try:
                total = getattr(obj, acessor).count()
            except Exception:
                continue
            if total:
                itens.append(
                    {
                        'relacao': acessor,
                        'rotulo': str(rel.related_model._meta.verbose_name_plural),
                        'total': total,
                    }
                )
        itens.sort(key=lambda i: -i['total'])
        return Response({'id': obj.pk, 'relacoes': itens})


class ClienteRedesenhoMixin(CadastroRedesenhoMixin):
    vinculo_serializer = ClienteEmpresaSerializer
    vinculo_campo = 'cliente'

    @action(detail=False, methods=['get'], url_path='duplicidades')
    def duplicidades(self, request):
        """Mesmo CNPJ em mais de um tipo de cadastro (cliente/fornecedor/transportadora)."""
        mapa: dict[str, list[dict]] = {}
        for model, tipo in (
            (Cliente, 'cliente'),
            (Fornecedor, 'fornecedor'),
            (Transportadora, 'transportadora'),
        ):
            for obj in model.objects.all().only('id', 'razao_social', 'cnpj'):
                cnpj = normalizar_cnpj(obj.cnpj or '')
                if len(cnpj) == 14:
                    mapa.setdefault(cnpj, []).append(
                        {'tipo': tipo, 'id': obj.pk, 'razao_social': obj.razao_social}
                    )
        duplicados = [
            {'cnpj': cnpj, 'cadastros': itens}
            for cnpj, itens in mapa.items()
            if len(itens) > 1
        ]
        return Response({'total': len(duplicados), 'duplicidades': duplicados})


class FornecedorRedesenhoMixin(CadastroRedesenhoMixin):
    vinculo_serializer = FornecedorEmpresaSerializer
    vinculo_campo = 'fornecedor'

    @action(detail=True, methods=['get', 'post'], url_path='avaliacoes')
    def avaliacoes(self, request, pk=None):
        fornecedor = self.get_object()
        if request.method == 'GET':
            return Response(
                AvaliacaoFornecedorSerializer(
                    fornecedor.avaliacoes.all(), many=True
                ).data
            )
        serializer = AvaliacaoFornecedorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        avaliacao = serializer.save(
            fornecedor=fornecedor, avaliado_por=request.user
        )
        return Response(
            AvaliacaoFornecedorSerializer(avaliacao).data,
            status=status.HTTP_201_CREATED,
        )


class TransportadoraRedesenhoMixin(CadastroRedesenhoMixin):
    vinculo_serializer = TransportadoraEmpresaSerializer
    vinculo_campo = 'transportadora'
