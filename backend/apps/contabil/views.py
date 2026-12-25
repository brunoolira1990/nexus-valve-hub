from collections import defaultdict
from decimal import Decimal

from django.db.models import Sum
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.core.rbac import RbacPermission

from .models import Lancamento, PlanoConta
from .serializers import LancamentoSerializer, PlanoContaSerializer


def _aplicar_escopo_lancamentos(qs, request):
    """Mesma regra do EmpresaEscopoMixin, para a APIView do balancete."""
    from apps.core.empresa_escopo import _VALORES_CONSOLIDADO, _valor_contexto_bruto
    from apps.core.rbac import empresas_permitidas_ids, usuario_restrito

    user = getattr(request, 'user', None)
    bruto = _valor_contexto_bruto(request)
    if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
        if bruto.isdigit():
            alvo = int(bruto)
            permitidas = empresas_permitidas_ids(user)
            if permitidas is not None and alvo not in permitidas:
                return qs.none()
            return qs.filter(empresa_id=alvo)
        if not usuario_restrito(user):
            return qs
    if usuario_restrito(user):
        return qs.filter(empresa_id__in=empresas_permitidas_ids(user) or [])
    return qs


class ContaViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    # Config compartilhável: empresa null = de todas; com contexto explícito
    # lista as da empresa ativa + compartilhadas (ver empresa_escopo).
    queryset = PlanoConta.objects.select_related('empresa', 'pai').prefetch_related('filhos').all()
    serializer_class = PlanoContaSerializer
    rbac_modulo = 'contabil'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated, RbacPermission]

    def get_queryset(self):
        qs = PlanoConta.objects.select_related('empresa', 'pai').prefetch_related('filhos').all()
        return self.aplicar_escopo_empresa_compartilhado(qs)


class LancamentoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    queryset = Lancamento.objects.select_related('conta').all()
    serializer_class = LancamentoSerializer
    rbac_modulo = 'contabil'
    permission_classes = [IsAuthenticated]


class BalanceteView(APIView):
    # Multiempresa: lançamentos da empresa ativa/consolidado (Lancamento
    # já tem empresa); restrito só agrega as empresas permitidas.
    rbac_modulo = 'contabil'
    permission_classes = [IsAuthenticated, RbacPermission]

    def get(self, request):
        mes = int(request.query_params.get('mes', 1))
        ano = int(request.query_params.get('ano', 2024))
        qs = Lancamento.objects.filter(data__year=ano, data__month=mes).select_related('conta')
        qs = _aplicar_escopo_lancamentos(qs, request)
        debitos = defaultdict(Decimal)
        creditos = defaultdict(Decimal)
        for l in qs:
            if l.tipo == Lancamento.Tipo.DEBITO:
                debitos[l.conta_id] += l.valor
            else:
                creditos[l.conta_id] += l.valor
        conta_ids = set(debitos) | set(creditos)
        out = []
        for cid in sorted(conta_ids):
            c = PlanoConta.objects.get(pk=cid)
            d = debitos[cid]
            cr = creditos[cid]
            out.append(
                {
                    'conta_id': c.id,
                    'conta_codigo': c.codigo,
                    'conta_nome': c.nome,
                    'debito': float(d),
                    'credito': float(cr),
                    'saldo': float(d - cr),
                }
            )
        return Response(out)
