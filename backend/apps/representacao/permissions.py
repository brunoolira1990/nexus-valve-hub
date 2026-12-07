"""Permissões granulares DRF do módulo de Representação Comercial."""

from __future__ import annotations

from rest_framework.permissions import BasePermission, SAFE_METHODS

PERMISSOES_LEITURA_REPRESENTACAO = (
    'representacao.view_empresarepresentada',
    'representacao.view_contratorepresentacao',
    'representacao.view_contratorepresentacaoversao',
    'representacao.view_pedidorepresentacao',
    'representacao.view_documentofiscalterceiro',
    'representacao.gerenciar_contratos',
    'representacao.operar_pedidos',
    'representacao.importar_xml_terceiros',
    'representacao.acessar_xml_original',
    'representacao.autorizar_excecao_xml',
    'representacao.gerenciar_vinculos_faturamento',
    'representacao.registrar_eventos_comerciais',
    'representacao.aprovar_eventos_comerciais',
    'representacao.registrar_eventos_financeiros',
    'representacao.fechar_comissoes',
    'representacao.parametrizar_tributos',
    'representacao.gerenciar_nfse',
    'representacao.conciliar_recebimentos',
    'representacao.visualizar_relatorios',
)


def usuario_admin_representacao(user) -> bool:
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name__in=('admin', 'administrador')).exists()


def usuario_tem_alguma_permissao(user, perms: tuple[str, ...]) -> bool:
    if usuario_admin_representacao(user):
        return True
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    return any(user.has_perm(p) for p in perms)


class PodeGerenciarContratosRepresentacao(BasePermission):
    """
    Leitura exige permissão de visualização/operação em representação.
    Escrita (POST/PUT/PATCH/DELETE/ações contratuais) exige `representacao.gerenciar_contratos`.
    """

    message = 'Você não tem permissão para gerenciar cadastros ou contratos de representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.gerenciar_contratos',))


class PodeOperarPedidosRepresentacao(BasePermission):
    """
    Leitura exige permissão de visualização/operação em representação.
    Escrita e transições de status exigem `representacao.operar_pedidos` (ou `gerenciar_contratos`).
    """

    message = 'Você não tem permissão para operar pedidos de representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(
            user,
            ('representacao.operar_pedidos', 'representacao.gerenciar_contratos'),
        )


class PermissaoRepresentacaoExigida(BasePermission):
    """Permissão genérica configurável por atributo `required_perms` na view (uso nas etapas seguintes)."""

    message = 'Você não tem permissão para executar esta ação no módulo de Representação Comercial.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        perms = tuple(getattr(view, 'required_perms', ()))
        if not perms:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, perms)


class PodeImportarXmlTerceiros(BasePermission):
    message = 'Você não tem permissão para importar XMLs de terceiros na representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.importar_xml_terceiros',))


class PodeAcessarXmlOriginal(BasePermission):
    message = 'Você não tem permissão para baixar ou visualizar arquivos XML originais da representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        return usuario_tem_alguma_permissao(user, ('representacao.acessar_xml_original',))


class PodeAutorizarExcecaoXml(BasePermission):
    message = 'Você não tem permissão para autorizar exceções de validação de XML na representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        return usuario_tem_alguma_permissao(user, ('representacao.autorizar_excecao_xml',))


class PodeGerenciarVinculosFaturamento(BasePermission):
    message = 'Você não tem permissão para gerenciar vínculos de faturamento na representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        return usuario_tem_alguma_permissao(user, ('representacao.gerenciar_vinculos_faturamento',))


class PodeRegistrarEventosComerciais(BasePermission):
    message = 'Você não tem permissão para registrar eventos comerciais na representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.registrar_eventos_comerciais',))


class PodeAprovarEventosComerciais(BasePermission):
    message = 'Você não tem permissão para aprovar ou rejeitar eventos comerciais na representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        return usuario_tem_alguma_permissao(user, ('representacao.aprovar_eventos_comerciais',))


class PodeRegistrarEventosFinanceiros(BasePermission):
    message = 'Você não tem permissão para registrar eventos financeiros de operação na representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.registrar_eventos_financeiros',))


class PodeFecharComissoesRepresentacao(BasePermission):
    """
    Leitura exige permissão de leitura em representação.
    Escrita, apuração, fechamento, reabertura e cancelamento exigem `representacao.fechar_comissoes`.
    """

    message = 'Você não tem permissão para apurar, fechar ou reabrir comissões de representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.fechar_comissoes',))


class PodeParametrizarTributosRepresentacao(BasePermission):
    message = 'Você não tem permissão para parametrizar tributos do módulo de Representação Comercial.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.parametrizar_tributos',))


class PodeGerenciarNfseRepresentacao(BasePermission):
    message = 'Você não tem permissão para gerenciar configurações ou NFS-e de comissões.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.gerenciar_nfse',))


class PodeConciliarRecebimentosRepresentacao(BasePermission):
    message = (
        'Você não tem permissão para gerar contas a receber, conciliar baixas ou '
        'sincronizar recebimentos de comissão.'
    )

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if request.method in SAFE_METHODS:
            return usuario_tem_alguma_permissao(user, PERMISSOES_LEITURA_REPRESENTACAO)
        return usuario_tem_alguma_permissao(user, ('representacao.conciliar_recebimentos',))


class PodeVisualizarRelatoriosRepresentacao(BasePermission):
    message = 'Você não tem permissão para acessar o painel gerencial e relatórios de representação.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        return usuario_tem_alguma_permissao(user, ('representacao.visualizar_relatorios',))
