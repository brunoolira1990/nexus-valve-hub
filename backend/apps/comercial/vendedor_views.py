from datetime import date

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin

from .models import CarteiraCliente, Vendedor
from .serializers import CarteiraClienteSerializer, VendedorSerializer
from .vendedor_externo import relatorio_comissoes, vendedor_externo_do_usuario

User = get_user_model()


class VendedorViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """Vendedores (Onda 2, M4): carteira, comissões e recorte externo.

    - Escopo de empresa (M1) + módulo comercial (M2) via mixin.
    - Vendedor externo vinculado: lista/retrieve só ele mesmo, sem
      escrita no cadastro nem na carteira; comissões só as dele.
    """

    rbac_modulo = 'comercial'
    empresa_campo = 'empresa'
    queryset = Vendedor.objects.select_related('usuario', 'empresa').all()
    serializer_class = VendedorSerializer

    def _externo(self):
        return vendedor_externo_do_usuario(getattr(self.request, 'user', None))

    def get_queryset(self):
        qs = super().get_queryset().order_by('nome')
        externo = self._externo()
        if externo is not None:
            return qs.filter(pk=externo.pk)
        if self.request.query_params.get('ativo') in ('1', 'true', 'True'):
            qs = qs.filter(ativo=True)
        tipo = (self.request.query_params.get('tipo') or '').strip().upper()
        if tipo in (Vendedor.Tipo.INTERNO, Vendedor.Tipo.EXTERNO):
            qs = qs.filter(tipo=tipo)
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(nome__icontains=search)
                | Q(codigo__icontains=search)
                | Q(email__icontains=search),
            )
        limit = self.request.query_params.get('limit')
        if limit:
            try:
                qs = qs[: max(1, min(int(limit), 100))]
            except (TypeError, ValueError):
                pass
        return qs

    def _bloquear_escrita_externo(self):
        if self._externo() is not None:
            raise PermissionDenied(
                'Vendedor externo não altera o cadastro nem a carteira.',
            )

    def perform_create(self, serializer):
        self._bloquear_escrita_externo()
        serializer.save()

    def perform_update(self, serializer):
        self._bloquear_escrita_externo()
        serializer.save()

    def perform_destroy(self, instance):
        self._bloquear_escrita_externo()
        instance.delete()

    @action(detail=False, methods=['get'], url_path='vinculado')
    def vinculado(self, request):
        """Vendedor ativo vinculado ao usuário autenticado (default em nova proposta)."""
        if not request.user.is_authenticated:
            return Response(None)
        from apps.cadastros.colaborador_sync import sincronizar_vendedor_colaborador
        from apps.cadastros.models import Colaborador

        colab = (
            Colaborador.objects.filter(usuario=request.user, ativo=True, eh_vendedor=True)
            .order_by('pk')
            .first()
        )
        if colab:
            v = sincronizar_vendedor_colaborador(colab) or Vendedor.objects.filter(
                colaborador=colab, ativo=True,
            ).first()
            if v:
                return Response(VendedorSerializer(v).data)
        v = Vendedor.objects.filter(usuario=request.user, ativo=True).order_by('pk').first()
        if not v:
            return Response(None)
        return Response(VendedorSerializer(v).data)

    @action(detail=True, methods=['get', 'post'], url_path='carteira')
    def carteira(self, request, pk=None):
        """Carteira de clientes do vendedor (GET lista; POST vincula)."""
        vendedor = self.get_object()
        if request.method == 'GET':
            itens = (
                CarteiraCliente.objects.filter(vendedor=vendedor)
                .select_related('cliente')
                .order_by('-ativo', 'cliente__razao_social')
            )
            return Response(CarteiraClienteSerializer(itens, many=True).data)
        self._bloquear_escrita_externo()
        cliente_id = request.data.get('cliente')
        if not cliente_id:
            raise ValidationError({'cliente': 'Informe o cliente da carteira.'})
        try:
            item, criado = CarteiraCliente.objects.get_or_create(
                vendedor=vendedor,
                cliente_id=cliente_id,
                defaults={'observacoes': request.data.get('observacoes', '')},
            )
        except IntegrityError as exc:
            raise ValidationError({'cliente': 'Cliente inválido.'}) from exc
        if not criado and not item.ativo:
            item.ativo = True
            item.save(update_fields=['ativo', 'atualizado_em'])
        return Response(
            CarteiraClienteSerializer(item).data,
            status=status.HTTP_201_CREATED if criado else status.HTTP_200_OK,
        )

    @action(
        detail=True, methods=['delete'],
        url_path=r'carteira/(?P<carteira_id>[0-9]+)',
    )
    def carteira_remover(self, request, pk=None, carteira_id=None):
        """Desativa (não apaga) um cliente da carteira."""
        self._bloquear_escrita_externo()
        vendedor = self.get_object()
        item = CarteiraCliente.objects.filter(
            pk=carteira_id, vendedor=vendedor,
        ).first()
        if item is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        item.ativo = False
        item.save(update_fields=['ativo', 'atualizado_em'])
        return Response(CarteiraClienteSerializer(item).data)

    @action(detail=False, methods=['get'], url_path='comissoes')
    def comissoes(self, request):
        """Relatório de comissões sobre faturado com NF-e (período opcional)."""
        def _data(nome):
            bruto = (request.query_params.get(nome) or '').strip()
            if not bruto:
                return None
            try:
                return date.fromisoformat(bruto)
            except ValueError as exc:
                raise ValidationError({nome: 'Data inválida (use AAAA-MM-DD).'}) from exc

        externo = self._externo()
        vendedor_id = externo.pk if externo is not None else None
        if vendedor_id is None:
            bruto = (request.query_params.get('vendedor_id') or '').strip()
            if bruto:
                try:
                    vendedor_id = int(bruto)
                except ValueError as exc:
                    raise ValidationError({'vendedor_id': 'Vendedor inválido.'}) from exc
        return Response(relatorio_comissoes(
            inicio=_data('inicio'), fim=_data('fim'), vendedor_id=vendedor_id,
        ))
