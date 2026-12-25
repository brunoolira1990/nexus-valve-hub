"""Multiempresa (Onda 2, Módulo 1) + RBAC (Onda 2, Módulo 2).

Camada única de escopo por empresa: nenhuma ViewSet inventa o seu
filtro de empresa. Toda a resolução de "qual empresa está ativa" e o
filtro de queryset passam por aqui.

Regras:
- A empresa operante padrão é a Nexus: identificada pelo CNPJ
  03.999.102/0001-50 (normalizado: 03999102000150). Sem match, vale a
  primeira empresa por pk (comportamento histórico do ERP monoempresa).
- Contexto explícito de empresa (numa requisição): parâmetro de query
  ``empresa`` (ou ``empresa_id``) ou header ``X-Empresa-Id``. O valor
  ``todas`` / ``consolidado`` é a visão consolidada.
- RBAC: ``empresas_acessiveis`` respeita os vínculos
  ``UsuarioEmpresaAcesso`` (ver ``apps.core.rbac``). Admin global e
  usuário legado sem vínculo acessam todas (regra de transição);
  usuário restrito só as empresas dos vínculos.
- Pedir empresa sem acesso (header/query) numa API com escopo = 403
  (``RbacPermission``, anexada pelo mixin). No contexto do app, a
  ativa cai para uma empresa permitida (fallback seguro, para não
  travar a abertura do sistema com escolha persistida revogada).
- Consolidado de usuário restrito filtra para as empresas permitidas
  (nunca vaza empresa proibida). Sem contexto explícito, usuário
  restrito também é filtrado para as permitidas; admin/legado seguem
  sem filtro (fail-safe do Módulo 1 preservado).
"""

from __future__ import annotations

import re

from django.apps import apps as django_apps

from apps.core.rbac import empresas_permitidas_ids, usuario_restrito

CNPJ_NEXUS_NORMALIZADO = '03999102000150'
RAZAO_SOCIAL_NEXUS = 'NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA'
CNPJ_NEXUS_FORMATADO = '03.999.102/0001-50'

_VALORES_CONSOLIDADO = {'todas', 'todos', 'consolidado', 'all', '*'}


def _modelo_empresa():
    return django_apps.get_model('cadastros', 'Empresa')


def normalizar_cnpj(valor: str | None) -> str:
    return re.sub(r'\D', '', valor or '')


def resolver_empresa_nexus():
    """Empresa operante padrão: match por CNPJ da Nexus; senão, menor pk."""
    Empresa = _modelo_empresa()
    por_cnpj = (
        Empresa.objects.filter(cnpj=CNPJ_NEXUS_NORMALIZADO).order_by('pk').first()
    )
    if por_cnpj is not None:
        return por_cnpj
    # Bancos antigos podem ter o CNPJ formatado; confere normalizando.
    for empresa in Empresa.objects.order_by('pk').only('pk', 'cnpj'):
        if normalizar_cnpj(empresa.cnpj) == CNPJ_NEXUS_NORMALIZADO:
            return empresa
    return Empresa.objects.order_by('pk').first()


def empresa_padrao_pk() -> int | None:
    empresa = resolver_empresa_nexus()
    return empresa.pk if empresa is not None else None


def empresa_padrao_pk_ou_criar() -> int:
    """Default de FK ``empresa`` das entidades transacionais.

    Se já existe empresa cadastrada, devolve a padrão (Nexus). Se o banco
    ainda não tem NENHUMA empresa (ex.: base de testes isolada), cria a
    empresa operante Nexus — o ERP é monoempresa por origem e toda entidade
    transacional precisa pertencer a ela.
    """
    pk = empresa_padrao_pk()
    if pk is not None:
        return pk
    Empresa = _modelo_empresa()
    empresa = Empresa.objects.create(
        razao_social=RAZAO_SOCIAL_NEXUS,
        cnpj=CNPJ_NEXUS_FORMATADO,
    )
    return empresa.pk


def empresas_acessiveis(user) -> list:
    """Empresas que o usuário pode enxergar/operar (RBAC Onda 2).

    Admin global e legado sem vínculo: todas. Restrito: só os vínculos.
    Anônimo: apenas a padrão, para fins de contexto.
    """
    Empresa = _modelo_empresa()
    if user is not None and getattr(user, 'is_authenticated', False):
        permitidas = empresas_permitidas_ids(user)
        qs = Empresa.objects.order_by('pk')
        if permitidas is not None:
            qs = qs.filter(pk__in=permitidas)
        return list(qs)
    padrao = resolver_empresa_nexus()
    return [padrao] if padrao is not None else []


def _valor_contexto_bruto(request) -> str:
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


def ids_grupo_empresa(matriz_id: int) -> list[int]:
    """Matriz + filiais (consolidado de grupo, redesenho Cadastros)."""
    Empresa = _modelo_empresa()
    matriz = Empresa.objects.filter(pk=matriz_id).first()
    if matriz is None:
        return []
    return matriz.ids_do_grupo()


def _grupo_id_do_contexto(bruto: str) -> int | None:
    if bruto and bruto.lower().startswith('grupo:'):
        resto = bruto.split(':', 1)[1].strip()
        return int(resto) if resto.isdigit() else None
    return None


def tem_contexto_empresa(request) -> bool:
    return bool(_valor_contexto_bruto(request))


def resolver_empresa_ativa(request=None, user=None):
    """Empresa ativa do contexto.

    Com contexto explícito válido, devolve a empresa pedida. Com valor
    "consolidado", devolve None (sem filtro único). Sem contexto, ou
    com empresa pedida sem acesso, devolve uma empresa permitida (a
    padrão Nexus se permitida; senão a primeira permitida) — fallback
    seguro do contexto do app. Nas APIs de dados, pedir empresa sem
    acesso é 403 (``RbacPermission``), não fallback.
    """
    acessiveis = empresas_acessiveis(user)
    bruto = _valor_contexto_bruto(request)
    if bruto:
        if bruto.lower() in _VALORES_CONSOLIDADO:
            return None
        grupo_id = _grupo_id_do_contexto(bruto)
        if grupo_id is not None:
            for empresa in acessiveis:
                if empresa.pk == grupo_id:
                    return empresa
            return None
        if bruto.isdigit():
            alvo = int(bruto)
            for empresa in acessiveis:
                if empresa.pk == alvo:
                    return empresa
    padrao = resolver_empresa_nexus()
    if padrao is not None and any(e.pk == padrao.pk for e in acessiveis):
        return padrao
    return acessiveis[0] if acessiveis else padrao


def campo_empresa_do_modelo(model) -> str | None:
    """Nome do campo de empresa de um modelo: ``empresa`` ou ``empresa_emitente``."""
    nomes = {f.name for f in model._meta.get_fields()}
    if 'empresa' in nomes:
        return 'empresa'
    if 'empresa_emitente' in nomes:
        return 'empresa_emitente'
    return None


class EmpresaEscopoMixin:
    """Mixin DRF: escopo de empresa + enforcement RBAC do queryset.

    Uso: coloque o mixin ANTES da ViewSet e garanta que ``get_queryset``
    passe por ``super()`` ou chame ``self.aplicar_escopo_empresa(qs)``.
    Declare ``rbac_modulo`` na ViewSet para exigir o módulo.

    - Admin/legado sem contexto explícito: queryset intacto (Módulo 1).
    - Contexto explícito válido: filtra pela empresa pedida.
    - Consolidado ou sem contexto, usuário restrito: filtra para as
      empresas permitidas (nunca vaza empresa proibida).
    - Empresa pedida sem acesso: 403 via ``RbacPermission`` (anexada em
      ``get_permissions``) e, como segunda barreira, queryset vazio.
    """

    empresa_campo: str | None = None  # None = autodetectar no modelo
    rbac_modulo: str | None = None

    def get_permissions(self):
        from apps.core.rbac import RbacPermission

        permissoes = list(super().get_permissions())
        if not any(isinstance(p, RbacPermission) for p in permissoes):
            permissoes.append(RbacPermission())
        return permissoes

    def _campo_empresa(self) -> str | None:
        if self.empresa_campo:
            return self.empresa_campo
        qs = getattr(self, 'queryset', None)
        model = qs.model if qs is not None else None
        if model is None:
            return None
        return campo_empresa_do_modelo(model)

    def empresa_ativa_da_requisicao(self):
        request = getattr(self, 'request', None)
        user = getattr(request, 'user', None) if request is not None else None
        return resolver_empresa_ativa(request, user)

    def aplicar_escopo_empresa(self, qs):
        request = getattr(self, 'request', None)
        if request is None:
            return qs
        campo = self._campo_empresa() or campo_empresa_do_modelo(qs.model)
        if not campo:
            return qs
        user = getattr(request, 'user', None)
        bruto = _valor_contexto_bruto(request)
        if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
            grupo_id = _grupo_id_do_contexto(bruto)
            if grupo_id is not None:
                ids = ids_grupo_empresa(grupo_id)
                permitidas = empresas_permitidas_ids(user)
                if permitidas is not None:
                    ids = [i for i in ids if i in permitidas]
                return qs.filter(**{f'{campo}_id__in': ids})
            if bruto.isdigit():
                alvo = int(bruto)
                permitidas = empresas_permitidas_ids(user)
                if permitidas is not None and alvo not in permitidas:
                    # Segunda barreira: o 403 vem da RbacPermission.
                    return qs.none()
                return qs.filter(**{f'{campo}_id': alvo})
            # Contexto inválido: admin/legado mantêm o fail-safe do
            # Módulo 1; restrito cai para as permitidas abaixo.
            if not usuario_restrito(user):
                return qs
        if usuario_restrito(user):
            permitidas = empresas_permitidas_ids(user) or []
            return qs.filter(**{f'{campo}_id__in': permitidas})
        return qs

    def aplicar_escopo_empresa_compartilhado(self, qs):
        """Variante para config compartilhável (empresa null = de todas)."""
        campo = self._campo_empresa() or campo_empresa_do_modelo(qs.model) or 'empresa'
        return aplicar_escopo_empresa_compartilhado(
            qs, getattr(self, 'request', None), campo=campo
        )

    def get_queryset(self):
        return self.aplicar_escopo_empresa(super().get_queryset())


def aplicar_escopo_empresa_compartilhado(qs, request, campo='empresa'):
    """Escopo para cadastros de configuração compartilháveis entre empresas.

    Modelos de config (categoria financeira, centro de custo, plano de
    contas) têm FK ``empresa`` nullable: ``null`` = compartilhado entre
    todas as empresas; preenchida = só daquela empresa.

    - Contexto explícito válido: registros da empresa pedida + compartilhados.
    - Consolidado/sem contexto, usuário restrito: registros das empresas
      permitidas + compartilhados (nunca vaza outra empresa).
    - Consolidado/sem contexto, admin/legado: tudo (fail-safe Módulo 1).
    - Empresa pedida sem acesso: queryset vazio (403 via RbacPermission).
    """
    from django.db.models import Q

    if request is None:
        return qs
    user = getattr(request, 'user', None)
    bruto = _valor_contexto_bruto(request)
    compartilhado = Q(**{f'{campo}__isnull': True})
    if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
        grupo_id = _grupo_id_do_contexto(bruto)
        if grupo_id is not None:
            ids = ids_grupo_empresa(grupo_id)
            permitidas = empresas_permitidas_ids(user)
            if permitidas is not None:
                ids = [i for i in ids if i in permitidas]
            return qs.filter(Q(**{f'{campo}_id__in': ids}) | compartilhado)
        if bruto.isdigit():
            alvo = int(bruto)
            permitidas = empresas_permitidas_ids(user)
            if permitidas is not None and alvo not in permitidas:
                return qs.none()
            return qs.filter(Q(**{f'{campo}_id': alvo}) | compartilhado)
        if not usuario_restrito(user):
            return qs
    if usuario_restrito(user):
        permitidas = empresas_permitidas_ids(user) or []
        return qs.filter(Q(**{f'{campo}_id__in': permitidas}) | compartilhado)
    return qs
