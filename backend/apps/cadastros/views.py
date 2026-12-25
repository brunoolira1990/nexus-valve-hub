from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.cadastros.consulta_cnpj import consultar_cnpj_cadastral
from apps.cadastros.consulta_ie import ConsultaIeError, consultar_inscricao_estadual
from apps.cadastros.consulta_externa import consultar_cep_viacep, normalizar_cep_digitos
from .models import Cliente, Empresa, Estado, Fornecedor, Pais, Transportadora
from .utils import normalizar_cnpj
from .serializers import (
    ClienteSerializer,
    EmpresaSerializer,
    EstadoSerializer,
    FornecedorSerializer,
    PaisSerializer,
    TransportadoraSerializer,
)
from django.db.models import Case, Q, When

from apps.core.empresa_escopo import empresas_acessiveis
from apps.core.rbac import RbacPermission, usuario_restrito
from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination
from nexus_erp.view_mixins import FriendlyDestroyMixin

from .redesenho import (
    CadastroRedesenhoMixin,
    ClienteRedesenhoMixin,
    FornecedorRedesenhoMixin,
    TransportadoraRedesenhoMixin,
    aplicar_filtros_cadastro,
)


def _digits_only(s: str) -> str:
    return ''.join(ch for ch in (s or '') if ch.isdigit())


def _cnpj_search_token(s: str) -> str:
    return normalizar_cnpj(s)


class EmpresaViewSet(CadastroRedesenhoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    queryset = Empresa.objects.all()
    serializer_class = EmpresaSerializer
    rbac_modulo = 'cadastros'
    permission_classes = [IsAuthenticated, RbacPermission]
    pagination_class = NexusPageNumberPagination

    def perform_create(self, serializer):
        empresa = serializer.save()
        from apps.fiscal.nfe_emissao.numeracao_defaults import ensure_numeracao_padrao_nfe

        ensure_numeracao_padrao_nfe(empresa)

    @staticmethod
    def _action_validar_certificado_nfe(empresa):
        from apps.fiscal.nfe_integracao.adapters.exceptions import CertificadoA1Error
        from apps.fiscal.nfe_integracao.services import validar_certificado_empresa

        try:
            return Response(validar_certificado_empresa(empresa))
        except CertificadoA1Error as exc:
            return Response(
                {'valido': False, 'mensagens': [str(exc)], 'erro': str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=['get'], url_path='validar-certificado-nfe')
    def validar_certificado_nfe(self, request, pk=None):
        """NF-e 3.6 — valida certificado A1/PFX cadastrado na empresa."""
        return self._action_validar_certificado_nfe(self.get_object())

    def get_queryset(self):
        qs = super().get_queryset()
        # RBAC: usuario restrito so enxerga as empresas dos vinculos.
        if usuario_restrito(self.request.user):
            qs = qs.filter(pk__in=[e.pk for e in empresas_acessiveis(self.request.user)])
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            cnpj_token = _cnpj_search_token(search)
            qs = qs.filter(
                Q(razao_social__icontains=search)
                | Q(nome_fantasia__icontains=search)
                | Q(cnpj__icontains=search)
                | Q(cidade__icontains=search)
                | Q(cnpj__icontains=cnpj_token),
            )
        qs = aplicar_filtros_cadastro(qs, self.request, bloqueado=True)
        return aplicar_ordering(
            qs,
            self.request.query_params.get('ordering'),
            {'razao_social': 'razao_social', 'cnpj': 'cnpj', 'cidade': 'cidade'},
            'razao_social',
        )


class ClienteViewSet(ClienteRedesenhoMixin, FriendlyDestroyMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    destroy_entity_label = 'cliente'
    queryset = Cliente.objects.prefetch_related('enderecos_entrega', 'contatos')
    serializer_class = ClienteSerializer
    rbac_modulo = 'cadastros'
    permission_classes = [IsAuthenticated, RbacPermission]
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = super().get_queryset()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            cnpj_token = _cnpj_search_token(search)
            q = (
                Q(razao_social__icontains=search)
                | Q(nome_fantasia__icontains=search)
                | Q(cnpj__icontains=search)
                | Q(cidade__icontains=search)
                | Q(ie__icontains=search)
            )
            if cnpj_token:
                q |= Q(cnpj__icontains=cnpj_token)
            qs = qs.filter(q)
        qs = aplicar_filtros_cadastro(qs, self.request, bloqueado=True)
        return aplicar_ordering(
            qs,
            self.request.query_params.get('ordering'),
            {'razao_social': 'razao_social', 'cnpj': 'cnpj', 'cidade': 'cidade'},
            'razao_social',
        )


class FornecedorViewSet(FornecedorRedesenhoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'cadastros'
    queryset = Fornecedor.objects.all()
    serializer_class = FornecedorSerializer
    permission_classes = [IsAuthenticated, RbacPermission]
    pagination_class = NexusPageNumberPagination

    @staticmethod
    def _ranked_search(qs, search: str, limit: int):
        s = search.strip()
        s_lower = s.lower()
        cnpj_token = _cnpj_search_token(s)
        q = (
            Q(razao_social__icontains=s)
            | Q(nome_fantasia__icontains=s)
            | Q(cnpj__icontains=s)
            | Q(cidade__icontains=s)
            | Q(uf__icontains=s)
            | Q(ie__icontains=s)
            | Q(telefone__icontains=s)
            | Q(email__icontains=s)
        )
        if cnpj_token:
            q |= Q(cnpj__icontains=cnpj_token)
        if len(s) == 2 and s.isalpha():
            q |= Q(uf__iexact=s.upper())
        matched = list(qs.filter(q).distinct()[:250])

        def sort_key(f: Fornecedor):
            cnpj_d = normalizar_cnpj(f.cnpj or '')
            rz = (f.razao_social or '').lower()
            nf = (f.nome_fantasia or '').lower()
            if len(cnpj_token) == 14 and cnpj_d == cnpj_token:
                return (0, rz)
            if rz.startswith(s_lower):
                return (1, rz)
            if nf.startswith(s_lower):
                return (2, rz)
            if s_lower in rz:
                return (3, rz)
            if s_lower in nf:
                return (4, rz)
            if cnpj_token and cnpj_token in cnpj_d:
                return (5, rz)
            return (6, rz)

        matched.sort(key=sort_key)
        matched = matched[:limit]
        if not matched:
            return qs.none()
        ids = [f.id for f in matched]
        preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(ids)])
        return qs.filter(pk__in=ids).order_by(preserved)

    def get_queryset(self):
        qs = Fornecedor.objects.all()
        search = (self.request.query_params.get('search') or '').strip()
        uf = (self.request.query_params.get('uf') or '').strip()
        if uf:
            qs = qs.filter(uf__iexact=uf.upper())
        if search and not (
            (self.request.query_params.get('limit') or '').strip()
            and not (self.request.query_params.get('page') or '').strip()
        ):
            cnpj_token = _cnpj_search_token(search)
            q = (
                Q(razao_social__icontains=search)
                | Q(nome_fantasia__icontains=search)
                | Q(cnpj__icontains=search)
                | Q(cidade__icontains=search)
                | Q(telefone__icontains=search)
            )
            if cnpj_token:
                q |= Q(cnpj__icontains=cnpj_token)
            qs = qs.filter(q)
        qs = aplicar_filtros_cadastro(qs, self.request, bloqueado=True)
        return aplicar_ordering(
            qs,
            self.request.query_params.get('ordering'),
            {'razao_social': 'razao_social', 'cnpj': 'cnpj', 'cidade': 'cidade'},
            'razao_social',
        )

    def list(self, request, *args, **kwargs):
        limit = (request.query_params.get('limit') or '').strip()
        page = (request.query_params.get('page') or '').strip()
        search = (request.query_params.get('search') or '').strip()
        if limit and not page:
            try:
                n = max(1, min(int(limit), 100))
            except (TypeError, ValueError):
                n = 20
            qs = Fornecedor.objects.all()
            uf = (request.query_params.get('uf') or '').strip()
            if uf:
                qs = qs.filter(uf__iexact=uf.upper())
            if search:
                qs = self._ranked_search(qs, search, n)
            else:
                qs = qs.order_by('razao_social')[:n]
            return Response(FornecedorSerializer(qs, many=True).data)
        return super().list(request, *args, **kwargs)


class TransportadoraViewSet(TransportadoraRedesenhoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'cadastros'
    queryset = Transportadora.objects.all()
    serializer_class = TransportadoraSerializer
    permission_classes = [IsAuthenticated, RbacPermission]
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = super().get_queryset()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            cnpj_token = _cnpj_search_token(search)
            q = (
                Q(razao_social__icontains=search)
                | Q(nome_fantasia__icontains=search)
                | Q(cnpj__icontains=search)
                | Q(cidade__icontains=search)
                | Q(placa_padrao__icontains=search)
                | Q(ie__icontains=search)
            )
            if cnpj_token:
                q |= Q(cnpj__icontains=cnpj_token)
            if search.isdigit():
                q |= Q(pk=int(search))
            qs = qs.filter(q)
        uf = (self.request.query_params.get('uf') or '').strip()
        if uf:
            qs = qs.filter(uf__iexact=uf.upper())
        qs = aplicar_filtros_cadastro(qs, self.request, bloqueado=True)
        return aplicar_ordering(
            qs,
            self.request.query_params.get('ordering'),
            {'razao_social': 'razao_social', 'cnpj': 'cnpj', 'cidade': 'cidade'},
            'razao_social',
        )


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def consulta_cep(request, cep: str):
    cep_digitos = normalizar_cep_digitos(cep)
    if len(cep_digitos) != 8:
        return Response({'detail': 'CEP inválido. Informe 8 dígitos.'}, status=status.HTTP_400_BAD_REQUEST)

    data = consultar_cep_viacep(cep_digitos)
    if not data:
        return Response(
            {'detail': 'CEP não encontrado ou falha na consulta.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(data)


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def consulta_cnpj(request, cnpj: str):
    data, erro = consultar_cnpj_cadastral(cnpj)
    if erro and not data:
        return Response({'detail': erro}, status=status.HTTP_400_BAD_REQUEST)
    if not data:
        return Response(
            {'detail': erro or 'Não foi possível consultar o CNPJ agora.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def consulta_ie(request):
    """Consulta Inscrição Estadual na SEFAZ (NFeConsultaCadastro) — autenticada."""
    cnpj = request.query_params.get('cnpj')
    uf = request.query_params.get('uf')
    empresa_raw = request.query_params.get('empresa_id')
    empresa_id = int(empresa_raw) if empresa_raw and str(empresa_raw).isdigit() else None

    try:
        payload = consultar_inscricao_estadual(cnpj, uf, empresa_id=empresa_id)
    except ConsultaIeError as exc:
        return Response({'detail': exc.mensagem, 'erro_codigo': exc.codigo}, status=status.HTTP_400_BAD_REQUEST)

    return Response(payload)



class PaisViewSet(viewsets.ReadOnlyModelViewSet):
    """Países cadastrados (referência geográfica, somente leitura).

    Busca por nome/código ao digitar (ex.: "Brasil", "BR"). Sem
    recorte de empresa/RBAC de módulo: é dado de referência, como as
    UFs — bloquear aqui deixava o autocomplete vazio.
    """

    queryset = Pais.objects.filter(ativo=True).prefetch_related('estados')
    serializer_class = PaisSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        qs = super().get_queryset()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(nome__icontains=search)
                | Q(codigo_iso__icontains=search)
                | Q(codigo_ibge__icontains=search)
            )
        return qs.order_by('nome')


class EstadoViewSet(viewsets.ReadOnlyModelViewSet):
    """Estados/UFs cadastrados, filtráveis por país e busca.

    Ex.: ``?pais=<id>``, ``?search=SP``, ``?search=São Paulo``.
    """

    queryset = Estado.objects.filter(ativo=True).select_related('pais')
    serializer_class = EstadoSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        qs = super().get_queryset()
        pais = (self.request.query_params.get('pais') or '').strip()
        if pais.isdigit():
            qs = qs.filter(pais_id=int(pais))
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(nome__icontains=search)
                | Q(sigla__icontains=search)
                | Q(regiao__icontains=search)
                | Q(codigo_ibge__icontains=search)
                | Q(pais__nome__icontains=search)
            )
        return qs.order_by('pais__nome', 'nome')
