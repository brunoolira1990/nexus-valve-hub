"""Multiempresa (Onda 2, Módulo 1) — camada única de escopo por empresa.

Objetivo: nenhuma ViewSet inventa o seu filtro de empresa. Toda a resolução
de "qual empresa está ativa" e o filtro de queryset passam por aqui.

Regras:
- A empresa operante padrão é a Nexus: identificada pelo CNPJ
  03.999.102/0001-50 (normalizado: 03999102000150). Sem match, vale a
  primeira empresa por pk (comportamento histórico do ERP monoempresa).
- Contexto explícito de empresa (numa requisição): parâmetro de query
  ``empresa`` (ou ``empresa_id``) ou header ``X-Empresa-Id``, sempre
  validado contra as empresas acessíveis ao usuário. O valor ``todas`` /
  ``consolidado`` desliga o filtro (visão consolidada).
- Fail-safe: SEM contexto explícito, nada é filtrado — comportamento
  idêntico ao anterior a esta camada (não quebra fluxos/testes legados).
- ``empresas_acessiveis``: ainda não existe vínculo usuário×empresa no ERP
  (isso entra com o módulo RBAC da Onda 2). Por ora, usuário autenticado
  acessa todas as empresas cadastradas; anônimo, nenhuma além da padrão
  para fins de contexto.
"""

from __future__ import annotations

import re

from django.apps import apps as django_apps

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
    """Empresas que o usuário pode enxergar/operar (ver docstring do módulo)."""
    Empresa = _modelo_empresa()
    if user is not None and getattr(user, 'is_authenticated', False):
        return list(Empresa.objects.order_by('pk'))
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


def tem_contexto_empresa(request) -> bool:
    return bool(_valor_contexto_bruto(request))


def resolver_empresa_ativa(request=None, user=None):
    """Empresa ativa do contexto.

    Com contexto explícito válido, devolve a empresa pedida. Com valor
    "consolidado", devolve None (sem filtro). Sem contexto, devolve a
    empresa padrão (Nexus) — usada por contexto de app/relatórios; o
    FILTRO de queryset só é aplicado com contexto explícito (fail-safe).
    """
    bruto = _valor_contexto_bruto(request)
    if bruto:
        if bruto.lower() in _VALORES_CONSOLIDADO:
            return None
        if bruto.isdigit():
            alvo = int(bruto)
            for empresa in empresas_acessiveis(user):
                if empresa.pk == alvo:
                    return empresa
        # Contexto inválido/não acessível: cai para a padrão (fail-safe).
    return resolver_empresa_nexus()


def campo_empresa_do_modelo(model) -> str | None:
    """Nome do campo de empresa de um modelo: ``empresa`` ou ``empresa_emitente``."""
    nomes = {f.name for f in model._meta.get_fields()}
    if 'empresa' in nomes:
        return 'empresa'
    if 'empresa_emitente' in nomes:
        return 'empresa_emitente'
    return None


class EmpresaEscopoMixin:
    """Mixin DRF: filtra o queryset pela empresa do contexto da requisição.

    Uso: coloque o mixin ANTES da ViewSet e garanta que ``get_queryset``
    passe por ``super()`` ou chame ``self.aplicar_escopo_empresa(qs)``.
    Sem contexto explícito na requisição, o queryset volta intacto.
    """

    empresa_campo: str | None = None  # None = autodetectar no modelo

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
        if request is None or not tem_contexto_empresa(request):
            return qs
        campo = self._campo_empresa() or campo_empresa_do_modelo(qs.model)
        if not campo:
            return qs
        empresa = self.empresa_ativa_da_requisicao()
        if empresa is None:  # consolidado explícito
            return qs
        return qs.filter(**{f'{campo}_id': empresa.pk})

    def get_queryset(self):
        return self.aplicar_escopo_empresa(super().get_queryset())
