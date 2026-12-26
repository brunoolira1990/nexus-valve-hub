"""RBAC (Onda 2, Módulo 2) — quem acessa qual empresa e qual módulo.

Desenho (a spec/roadmap não detalham papéis da Onda 2; reaproveita os
grupos Django existentes de ``create_groups``):

- Vínculo ``UsuarioEmpresaAcesso`` (usuário↔empresa) com papel
  (admin/gestor/operador/visualizador) e lista de módulos permitidos.
  Os ids de módulo são os mesmos da grade do frontend
  (``frontend/src/config/navigation.ts``).
- Superusuário e grupo ``admin``/``administrador``: acesso total,
  sempre (nunca travar o administrador fora do sistema).
- REGRA DE TRANSIÇÃO: usuário autenticado SEM nenhum vínculo mantém o
  acesso legado total (comportamento anterior ao RBAC). Criar o
  primeiro vínculo de um usuário passa a restringi-lo às empresas e
  módulos dos vínculos. Nenhum usuário existente perde acesso na
  migration — a restrição só nasce de um ato explícito do admin.
- Módulos de um vínculo: papel ``admin`` = todos; lista ``modulos``
  não vazia = exatamente ela; lista vazia = módulos dos grupos Django
  do usuário (``GRUPOS_MODULOS``) ou todos, se ele não tem grupo.
- ``visualizador`` é somente leitura (métodos seguros).
- Consolidado (``todas``) de usuário restrito = só as empresas dos
  vínculos (enforcement em ``empresa_escopo``).
- Gestão de acessos (CRUD de vínculos): só admin global
  (superusuário/grupo admin); papel admin de empresa não gerencia.
"""

from __future__ import annotations

from django.apps import apps as django_apps
from rest_framework.permissions import BasePermission

# Catálogo de módulos: id (frontend) -> rótulo.
MODULOS: dict[str, str] = {
    'dashboard': 'Dashboard',
    'comercial': 'Comercial',
    'compras': 'Compras',
    'fiscal': 'Fiscal',
    'financeiro': 'Financeiro',
    'estoque-logistica': 'Estoque & Logística',
    'catalogo': 'Catálogo',
    'qualidade': 'Qualidade',
    'cadastros': 'Cadastros',
    'crm': 'CRM',
    'representacao': 'Representação Comercial',
    'contabil': 'Contábil',
    'contador': 'Contador',
    'emails': 'E-mails',
    'gestao-resultado': 'Gestão de Resultado',
    'folha-rh': 'Folha / RH',
    'auditoria': 'Auditoria',
    'notificacoes': 'Notificações',
    'administracao': 'Administração de acessos',
}

TODOS_MODULOS = list(MODULOS.keys())

GRUPOS_ADMIN = ('admin', 'administrador')

# Grupos Django existentes (create_groups) -> módulos liberados quando o
# vínculo não lista módulos explicitamente.
GRUPOS_MODULOS: dict[str, list[str]] = {
    'operador': [
        'dashboard', 'cadastros', 'catalogo', 'comercial', 'compras',
        'fiscal', 'estoque-logistica', 'notificacoes', 'emails',
    ],
    'comercial': [
        'dashboard', 'comercial', 'crm', 'cadastros', 'catalogo',
        'notificacoes', 'emails',
    ],
    'compras': [
        'dashboard', 'compras', 'cadastros', 'catalogo', 'fiscal',
        'notificacoes', 'emails',
    ],
    'financeiro': [
        'dashboard', 'financeiro', 'contabil', 'gestao-resultado',
        'contador', 'notificacoes', 'emails',
    ],
    'estoque': ['dashboard', 'estoque-logistica', 'catalogo', 'notificacoes', 'emails'],
    'produtos': ['dashboard', 'catalogo', 'cadastros', 'notificacoes', 'emails'],
    'consulta': [m for m in TODOS_MODULOS if m not in ('administracao', 'auditoria')],
    'qualidade': ['dashboard', 'qualidade', 'catalogo', 'notificacoes', 'emails'],
    'fiscal': [
        'dashboard', 'fiscal', 'contabil', 'contador', 'cadastros',
        'notificacoes', 'emails',
    ],
    # Contador externo: so o modulo Contador (vinculo visualizador =
    # somente leitura + download do pacote). Nada de fiscal/financeiro.
    'contador': ['contador'],
    # Motorista: só rota e canhotos (dentro de Estoque & Logística).
    'motorista': ['estoque-logistica'],
}

_ORDEM_PAPEL = {'visualizador': 0, 'operador': 1, 'gestor': 2, 'admin': 3}

METODOS_SEGUROS = {'GET', 'HEAD', 'OPTIONS'}


def _modelo_acesso():
    return django_apps.get_model('core', 'UsuarioEmpresaAcesso')


def usuario_autenticado(user) -> bool:
    return bool(user is not None and getattr(user, 'is_authenticated', False))


def _consultar_estado_rbac(user) -> tuple[bool, bool]:
    """(admin_global, restrito) numa UNICA query."""
    from django.contrib.auth import get_user_model
    from django.db.models import Exists, OuterRef

    Acesso = _modelo_acesso()
    linha = (
        get_user_model()
        .objects.filter(pk=user.pk)
        .annotate(
            _rbac_admin=Exists(
                user.groups.model.objects.filter(
                    user=OuterRef('pk'), name__in=GRUPOS_ADMIN
                )
            ),
            _rbac_restrito=Exists(
                Acesso.objects.filter(usuario_id=OuterRef('pk'), ativo=True)
            ),
            _rbac_motorista=Exists(
                user.groups.model.objects.filter(
                    user=OuterRef('pk'), name='motorista'
                )
            ),
        )
        .values('_rbac_admin', '_rbac_restrito', '_rbac_motorista')
        .first()
    )
    if linha is None:
        return (False, False)
    try:
        user._eh_motorista = bool(linha['_rbac_motorista']) and not linha['_rbac_admin']
    except Exception:
        pass
    return (
        bool(linha['_rbac_admin']),
        bool(linha['_rbac_restrito']) and not linha['_rbac_admin'],
    )


def _estado_rbac(user) -> tuple[bool, bool]:
    """Estado RBAC memoizado na instancia do usuario.

    Numa requisicao real (JWT), o usuario e um objeto novo e o estado
    custa 1 query. Signals mantem o atributo quando vinculo/grupo muda
    na mesma instancia (ex.: force_authenticate em testes, onde o
    orcamento exato de queries da Fase 5 nao pode pagar a query).
    """
    if not usuario_autenticado(user):
        return (False, False)
    if user.is_superuser:
        return (True, False)
    estado = getattr(user, '_rbac_estado', None)
    if estado is not None:
        return estado
    estado = _consultar_estado_rbac(user)
    try:
        user._rbac_estado = estado
    except Exception:
        pass
    return estado


def _atualizar_estado_instancia(user) -> None:
    if user is None or not getattr(user, 'pk', None):
        return
    try:
        user._rbac_estado = (
            (True, False) if user.is_superuser else _consultar_estado_rbac(user)
        )
        if hasattr(user, '_eh_motorista'):
            del user._eh_motorista
    except Exception:
        pass


def registrar_signals_rbac() -> None:
    """Chamado no ready() do app core."""
    from django.contrib.auth import get_user_model
    from django.db.models.signals import m2m_changed, post_delete, post_save

    User = get_user_model()
    Acesso = _modelo_acesso()

    def _vinculo_mudou(sender, instance, **kwargs):
        # Atualiza a instancia em memoria, se for a mesma do chamador.
        usuario = instance.__dict__.get('usuario') or getattr(instance, 'usuario', None)
        _atualizar_estado_instancia(usuario)

    def _usuario_criado(sender, instance, created=False, **kwargs):
        if created:
            # Usuario novo nasce legado (sem grupo/vinculo ainda).
            try:
                instance._rbac_estado = (True, False) if instance.is_superuser else (False, False)
                instance._eh_motorista = False
            except Exception:
                pass

    def _grupos_mudaram(sender, instance, reverse, **kwargs):
        if not reverse:
            _atualizar_estado_instancia(instance)

    post_save.connect(_vinculo_mudou, sender=Acesso, dispatch_uid='rbac_vinculo_save')
    post_delete.connect(_vinculo_mudou, sender=Acesso, dispatch_uid='rbac_vinculo_delete')
    post_save.connect(_usuario_criado, sender=User, dispatch_uid='rbac_usuario_save')
    m2m_changed.connect(
        _grupos_mudaram, sender=User.groups.through, dispatch_uid='rbac_grupos_m2m'
    )


def usuario_eh_motorista(user) -> bool:
    """Perfil Motorista (grupo 'motorista'): só rota e canhotos.

    Vale mesmo sem vínculo de empresa — motorista não cai na regra de
    transição do acesso legado total. Admin global nunca é motorista.
    """
    if not usuario_autenticado(user) or user.is_superuser:
        return False
    if _estado_rbac(user)[0]:
        return False
    cached = getattr(user, '_eh_motorista', None)
    if cached is None and getattr(user, '_rbac_estado', None) is not None:
        cached = user.groups.filter(name='motorista').exists()
        try:
            user._eh_motorista = cached
        except Exception:
            pass
    return cached


def usuario_eh_admin_global(user) -> bool:
    """Superusuário ou grupo admin/administrador: acesso total."""
    return _estado_rbac(user)[0]


def vinculos_do_usuario(user) -> list:
    if not usuario_autenticado(user):
        return []
    return list(
        _modelo_acesso()
        .objects.filter(usuario_id=user.pk, ativo=True)
        .select_related('empresa')
        .order_by('empresa_id')
    )


def usuario_restrito(user) -> bool:
    """Restrito = autenticado, não-admin e com pelo menos um vínculo."""
    return _estado_rbac(user)[1]


def acesso_total(user) -> bool:
    """Admin global ou legado sem vínculo (regra de transição).

    Motorista nunca tem acesso total: o perfil restringe por si só.
    """
    return (
        usuario_autenticado(user)
        and not usuario_restrito(user)
        and not usuario_eh_motorista(user)
    )


def empresas_permitidas_ids(user) -> list[int] | None:
    """Ids permitidos; ``None`` = todas (admin/legado)."""
    if not usuario_restrito(user):
        return None
    return [v.empresa_id for v in vinculos_do_usuario(user)]


def _modulos_dos_grupos(user) -> list[str]:
    modulos: list[str] = []
    for nome in user.groups.values_list('name', flat=True):
        for modulo in GRUPOS_MODULOS.get(nome, []):
            if modulo not in modulos:
                modulos.append(modulo)
    return modulos


def modulos_do_usuario(user) -> list[str]:
    if not usuario_autenticado(user):
        return []
    if usuario_eh_motorista(user):
        return ['estoque-logistica']
    if acesso_total(user):
        return list(TODOS_MODULOS)
    modulos: list[str] = []
    for vinculo in vinculos_do_usuario(user):
        if vinculo.papel == 'admin':
            return list(TODOS_MODULOS)
        lista = [m for m in (vinculo.modulos or []) if m in MODULOS]
        if not lista:
            lista = _modulos_dos_grupos(user) or list(TODOS_MODULOS)
        for modulo in lista:
            if modulo not in modulos:
                modulos.append(modulo)
    return [m for m in TODOS_MODULOS if m in modulos]


def papel_do_usuario(user) -> str:
    """Papel mais alto entre os vínculos ('' para admin/legado)."""
    if not usuario_restrito(user):
        return ''
    papeis = [v.papel for v in vinculos_do_usuario(user)]
    if not papeis:
        return ''
    return max(papeis, key=lambda p: _ORDEM_PAPEL.get(p, 0))


def pode_gerenciar_acessos(user) -> bool:
    return usuario_eh_admin_global(user)


def montar_rbac_contexto(user) -> dict:
    """Payload RBAC do ``GET /api/app/contexto/``."""
    restrito = usuario_restrito(user)
    vinculos = vinculos_do_usuario(user) if restrito else []
    return {
        'acesso_total': acesso_total(user),
        'legado': bool(
            usuario_autenticado(user)
            and not usuario_eh_admin_global(user)
            and not restrito
            and not usuario_eh_motorista(user)
        ),
        'eh_motorista': usuario_eh_motorista(user),
        'restrito': restrito,
        'papel': papel_do_usuario(user),
        'papeis_por_empresa': {str(v.empresa_id): v.papel for v in vinculos},
        'modulos': modulos_do_usuario(user),
        'pode_gerenciar_acessos': pode_gerenciar_acessos(user),
    }


def _valor_contexto_empresa(request) -> str:
    """Header X-Empresa-Id / ?empresa= (mesma leitura do escopo)."""
    if request is None:
        return ''
    headers = getattr(request, 'headers', None)
    if headers is not None:
        for nome in ('X-Empresa-Id', 'X-Empresa'):
            valor = headers.get(nome)
            if valor:
                return str(valor).strip()
    meta = getattr(request, 'META', None) or {}
    for nome in ('HTTP_X_EMPRESA_ID', 'HTTP_X_EMPRESA'):
        if meta.get(nome):
            return str(meta[nome]).strip()
    params = getattr(request, 'query_params', None) or getattr(request, 'GET', None)
    if params is not None:
        for nome in ('empresa', 'empresa_id'):
            valor = params.get(nome)
            if valor:
                return str(valor).strip()
    return ''


_VALORES_CONSOLIDADO = {'todas', 'todos', 'consolidado', 'all', '*'}


class RbacPermission(BasePermission):
    """Permission DRF reutilizável de RBAC (empresa + módulo + papel).

    A ViewSet declara ``rbac_modulo = '<id do módulo>'`` (opcional).
    Admin/legado passam sempre; usuário restrito é barrado (403) ao
    pedir empresa sem vínculo (header/query/corpo), módulo sem
    permissão, ou escrita como visualizador.
    """

    message = 'Você não tem permissão para acessar este recurso.'

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not usuario_autenticado(user):
            return False
        if acesso_total(user):
            return True

        if usuario_eh_motorista(user):
            # Motorista só entra no módulo da rota/canhotos. Empresa:
            # sem vínculo vale o escopo da rota dele; com vínculo, o
            # filtro de empresa abaixo continua valendo.
            modulo = getattr(view, 'rbac_modulo', None)
            if modulo != 'estoque-logistica':
                self.message = 'Seu perfil é de motorista: acesso só à rota e aos canhotos.'
                return False
            if not usuario_restrito(user):
                return True

        permitidas = empresas_permitidas_ids(user) or []

        bruto = _valor_contexto_empresa(request)
        if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
            grupo = bruto.lower().startswith('grupo:') and bruto.split(':', 1)[1].strip()
            if grupo and grupo.isdigit():
                if int(grupo) not in permitidas:
                    self.message = 'Você não tem acesso à empresa solicitada.'
                    return False
            elif not bruto.isdigit() or int(bruto) not in permitidas:
                self.message = 'Você não tem acesso à empresa solicitada.'
                return False

        dados = getattr(request, 'data', None)
        if isinstance(dados, dict):
            for campo in ('empresa', 'empresa_emitente'):
                valor = dados.get(campo)
                if valor not in (None, ''):
                    try:
                        empresa_id = int(valor)
                    except (TypeError, ValueError):
                        continue
                    if empresa_id not in permitidas:
                        self.message = 'Você não tem acesso à empresa informada.'
                        return False

        modulo = getattr(view, 'rbac_modulo', None)
        if modulo and modulo not in modulos_do_usuario(user):
            self.message = 'Você não tem permissão para acessar este módulo.'
            return False

        if request.method not in METODOS_SEGUROS:
            vinculos = vinculos_do_usuario(user)
            if bruto.isdigit():
                papeis = [v.papel for v in vinculos if v.empresa_id == int(bruto)]
            else:
                papeis = [v.papel for v in vinculos]
            if papeis and all(p == 'visualizador' for p in papeis):
                self.message = 'Seu papel é de visualizador (somente leitura).'
                return False

        return True

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)

