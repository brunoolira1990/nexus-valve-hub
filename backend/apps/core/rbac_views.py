"""Gestão de acessos RBAC (Onda 2, Módulo 2) — CRUD de vínculos.

Somente admin global (superusuário/grupo admin/administrador) gerencia.
Endpoints (registrados em ``apps/api_urls.py``):
- ``GET/POST /api/rbac/acessos/`` e ``GET/PATCH/DELETE /api/rbac/acessos/<id>/``
- ``GET /api/rbac/acessos/catalogo/`` — módulos e papéis disponíveis
- ``GET /api/rbac/acessos/usuarios/`` — usuários com seus vínculos
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from apps.cadastros.models import Empresa
from apps.core.models import UsuarioEmpresaAcesso
from apps.core.rbac import MODULOS, pode_gerenciar_acessos

User = get_user_model()


class SomenteAdminGlobal(BasePermission):
    message = 'Apenas administradores podem gerenciar acessos.'

    def has_permission(self, request, view):
        return pode_gerenciar_acessos(getattr(request, 'user', None))


class UsuarioEmpresaAcessoSerializer(serializers.ModelSerializer):
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    usuario_nome = serializers.SerializerMethodField()
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    papel_label = serializers.CharField(source='get_papel_display', read_only=True)

    class Meta:
        model = UsuarioEmpresaAcesso
        fields = [
            'id', 'usuario', 'usuario_username', 'usuario_nome',
            'empresa', 'empresa_nome', 'papel', 'papel_label',
            'modulos', 'ativo', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['id', 'criado_em', 'atualizado_em']

    def get_usuario_nome(self, obj):
        nome = (obj.usuario.get_full_name() or '').strip()
        return nome or obj.usuario.username

    def validate_modulos(self, valor):
        if valor in (None, ''):
            return []
        if not isinstance(valor, list):
            raise serializers.ValidationError('Informe uma lista de módulos.')
        invalidos = [m for m in valor if m not in MODULOS]
        if invalidos:
            raise serializers.ValidationError(
                f"Módulos inválidos: {', '.join(str(m) for m in invalidos)}."
            )
        # Sem duplicados, na ordem do catálogo.
        return [m for m in MODULOS if m in valor]


class UsuarioEmpresaAcessoViewSet(viewsets.ModelViewSet):
    queryset = (
        UsuarioEmpresaAcesso.objects.select_related('usuario', 'empresa')
        .order_by('usuario__username', 'empresa__razao_social')
    )
    serializer_class = UsuarioEmpresaAcessoSerializer
    permission_classes = [IsAuthenticated, SomenteAdminGlobal]
    rbac_modulo = 'administracao'

    def get_queryset(self):
        qs = super().get_queryset()
        usuario_id = (self.request.query_params.get('usuario') or '').strip()
        if usuario_id.isdigit():
            qs = qs.filter(usuario_id=int(usuario_id))
        empresa_id = (self.request.query_params.get('empresa') or '').strip()
        if empresa_id.isdigit():
            qs = qs.filter(empresa_id=int(empresa_id))
        return qs

    @action(detail=False, methods=['get'], url_path='catalogo')
    def catalogo(self, request):
        return Response(
            {
                'modulos': [
                    {'id': modulo_id, 'label': label}
                    for modulo_id, label in MODULOS.items()
                ],
                'papeis': [
                    {'id': valor, 'label': label}
                    for valor, label in UsuarioEmpresaAcesso.Papel.choices
                ],
                'empresas': [
                    {'id': e.pk, 'nome': e.razao_social, 'cnpj': e.cnpj}
                    for e in Empresa.objects.order_by('razao_social')
                ],
            }
        )

    @action(detail=False, methods=['get'], url_path='usuarios')
    def usuarios(self, request):
        acessos_por_usuario: dict[int, list] = {}
        for acesso in self.get_queryset():
            acessos_por_usuario.setdefault(acesso.usuario_id, []).append(
                UsuarioEmpresaAcessoSerializer(acesso).data
            )
        usuarios = []
        for user in User.objects.order_by('username'):
            usuarios.append(
                {
                    'id': user.pk,
                    'username': user.username,
                    'nome': (user.get_full_name() or '').strip() or user.username,
                    'email': user.email or '',
                    'is_active': user.is_active,
                    'is_superuser': user.is_superuser,
                    'grupos': list(
                        user.groups.order_by('name').values_list('name', flat=True)
                    ),
                    'acessos': acessos_por_usuario.get(user.pk, []),
                }
            )
        return Response({'usuarios': usuarios})

    def destroy(self, request, *args, **kwargs):
        # Remover o último vínculo devolve o usuário ao acesso legado
        # total (regra de transição) — a tela avisa; aqui só executa.
        return super().destroy(request, *args, **kwargs)
