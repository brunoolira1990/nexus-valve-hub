"""APIs do módulo de E-mails (Onda 2, tipo Outlook).

- Minhas caixas: CRUD das caixas do próprio usuário (senha write-only,
  criptografada), assinatura por caixa, teste de conexão.
- Leitura: pastas, lista (por conta ou unificada), mensagem, anexo,
  busca, ações (lida/estrela/mover/arquivar/excluir).
- Envio: novo/responder/encaminhar como qualquer caixa própria, com
  anexos e assinatura; rascunho salvo no servidor (IMAP Drafts).
- Admin: caixas do servidor via helper (criar/senha/apagar/
  redirecionamentos/uso) — só admin global.

Multiempresa/RBAC: caixa vinculada à empresa; o seletor do cabeçalho
filtra (empresa, grupo matriz+filiais ou "todas" = consolidado das
minhas caixas). Ninguém acessa caixa de outro usuário (404).
"""

from __future__ import annotations

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.empresa_escopo import (
    _grupo_id_do_contexto,
    _valor_contexto_bruto,
    _VALORES_CONSOLIDADO,
    ids_grupo_empresa,
)
from apps.core.rbac import RbacPermission, empresas_permitidas_ids, usuario_eh_admin_global
from apps.emails import admin_helper, services
from apps.emails.models import CaixaEmailUsuario
from apps.emails.serializers import CaixaEmailSerializer

MAX_ANEXO_BYTES = 25 * 1024 * 1024


def caixas_do_usuario(request, somente_ativas=False):
    """Caixas do usuário respeitando seletor de empresa + RBAC."""
    qs = CaixaEmailUsuario.objects.filter(usuario=request.user).select_related('empresa')
    if somente_ativas:
        qs = qs.filter(ativa=True)
    permitidas = empresas_permitidas_ids(request.user)
    if permitidas is not None:
        qs = qs.filter(empresa_id__in=permitidas)
    bruto = _valor_contexto_bruto(request)
    if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
        grupo_id = _grupo_id_do_contexto(bruto)
        if grupo_id is not None:
            ids = ids_grupo_empresa(grupo_id)
            if permitidas is not None:
                ids = [i for i in ids if i in permitidas]
            qs = qs.filter(empresa_id__in=ids)
        elif bruto.isdigit():
            qs = qs.filter(empresa_id=int(bruto))
    return qs


def _obter_caixa(request, caixa_id) -> CaixaEmailUsuario | None:
    return caixas_do_usuario(request).filter(pk=caixa_id).first()


def _erro(exc, codigo=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': str(exc)}, status=codigo)


class _BaseEmailsView(APIView):
    permission_classes = [IsAuthenticated, RbacPermission]
    rbac_modulo = 'emails'


class CaixaEmailViewSet(viewsets.ModelViewSet):
    serializer_class = CaixaEmailSerializer
    permission_classes = [IsAuthenticated, RbacPermission]
    rbac_modulo = 'emails'

    def get_queryset(self):
        return caixas_do_usuario(self.request)

    def perform_create(self, serializer):
        caixa = serializer.save(usuario=self.request.user)
        self._garantir_padrao_unico(caixa)

    def perform_update(self, serializer):
        caixa = serializer.save()
        self._garantir_padrao_unico(caixa)

    def _garantir_padrao_unico(self, caixa):
        if caixa.padrao:
            CaixaEmailUsuario.objects.filter(usuario=self.request.user).exclude(
                pk=caixa.pk
            ).update(padrao=False)

    @action(detail=True, methods=['post'], url_path='testar')
    def testar(self, request, pk=None):
        caixa = self.get_object()
        try:
            resultado = services.testar_conexao(caixa)
            caixa.ultimo_teste_ok = True
            caixa.ultimo_teste_mensagem = f"IMAP e SMTP ok · {resultado['pastas']} pastas"
        except services.ErroEmail as exc:
            caixa.ultimo_teste_ok = False
            caixa.ultimo_teste_mensagem = str(exc)[:300]
        caixa.ultimo_teste_em = timezone.now()
        caixa.save(update_fields=[
            'ultimo_teste_ok', 'ultimo_teste_mensagem', 'ultimo_teste_em', 'atualizado_em',
        ])
        return Response({
            'ok': caixa.ultimo_teste_ok,
            'mensagem': caixa.ultimo_teste_mensagem,
            'testado_em': caixa.ultimo_teste_em.isoformat(),
        })


class PastasView(_BaseEmailsView):
    def get(self, request, caixa_id):
        caixa = _obter_caixa(request, caixa_id)
        if caixa is None:
            return _erro('Caixa não encontrada.', status.HTTP_404_NOT_FOUND)
        try:
            return Response({'caixa_id': caixa.pk, 'pastas': services.listar_pastas(caixa)})
        except services.ErroEmail as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)


class MensagensView(_BaseEmailsView):
    """Lista por conta/pasta ou caixa de entrada unificada (caixa=todas)."""

    def get(self, request):
        pasta = request.query_params.get('pasta', 'INBOX')
        busca = request.query_params.get('busca', '').strip()
        try:
            limite = min(max(int(request.query_params.get('limite', 50)), 1), 100)
            deslocamento = max(int(request.query_params.get('deslocamento', 0)), 0)
        except ValueError:
            limite, deslocamento = 50, 0
        caixa_param = request.query_params.get('caixa', 'todas')
        if caixa_param == 'todas':
            caixas = list(caixas_do_usuario(request, somente_ativas=True))
            if not caixas:
                return Response({'total': 0, 'mensagens': [], 'erros': [], 'sem_caixas': True})
            mensagens, erros, total = [], [], 0
            for caixa in caixas:
                try:
                    resultado = services.listar_mensagens(
                        caixa, pasta=pasta, busca=busca,
                        limite=limite, deslocamento=0,
                    )
                    mensagens.extend(resultado['mensagens'])
                    total += resultado['total']
                except services.ErroEmail as exc:
                    erros.append({'caixa_id': caixa.pk, 'endereco': caixa.endereco, 'erro': str(exc)})
            mensagens.sort(key=lambda m: m.get('data') or '', reverse=True)
            return Response({
                'total': total,
                'mensagens': mensagens[deslocamento:deslocamento + limite],
                'erros': erros,
                'unificada': True,
            })
        caixa = _obter_caixa(request, caixa_param)
        if caixa is None:
            return _erro('Caixa não encontrada.', status.HTTP_404_NOT_FOUND)
        try:
            resultado = services.listar_mensagens(
                caixa, pasta=pasta, busca=busca, limite=limite, deslocamento=deslocamento,
            )
        except services.ErroEmail as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)
        resultado['erros'] = []
        return Response(resultado)


class MensagemDetalheView(_BaseEmailsView):
    def get(self, request, caixa_id, uid):
        caixa = _obter_caixa(request, caixa_id)
        if caixa is None:
            return _erro('Caixa não encontrada.', status.HTTP_404_NOT_FOUND)
        pasta = request.query_params.get('pasta', 'INBOX')
        try:
            return Response(services.obter_mensagem(caixa, pasta, uid))
        except services.ErroEmail as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)


class AnexoDownloadView(_BaseEmailsView):
    def get(self, request, caixa_id, uid, indice):
        caixa = _obter_caixa(request, caixa_id)
        if caixa is None:
            return _erro('Caixa não encontrada.', status.HTTP_404_NOT_FOUND)
        pasta = request.query_params.get('pasta', 'INBOX')
        try:
            nome, tipo, conteudo = services.baixar_anexo(caixa, pasta, uid, indice)
        except services.ErroEmail as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)
        resposta = HttpResponse(conteudo, content_type=tipo or 'application/octet-stream')
        resposta['Content-Disposition'] = f'attachment; filename="{nome}"'
        return resposta


class MensagemAcaoView(_BaseEmailsView):
    def post(self, request, caixa_id, uid):
        caixa = _obter_caixa(request, caixa_id)
        if caixa is None:
            return _erro('Caixa não encontrada.', status.HTTP_404_NOT_FOUND)
        acao = str(request.data.get('acao', '')).strip()
        pasta = str(request.data.get('pasta', 'INBOX'))
        destino = str(request.data.get('destino', '')).strip()
        try:
            pasta_final = services.acao_mensagem(caixa, pasta, uid, acao, destino)
        except services.ErroEmail as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)
        return Response({'ok': True, 'acao': acao, 'pasta': pasta_final})


def _lista_enderecos(valor) -> list[str]:
    if isinstance(valor, list):
        itens = valor
    else:
        itens = str(valor or '').replace(';', ',').split(',')
    return [str(i).strip() for i in itens if str(i).strip()]


def _anexos_do_request(request) -> list[dict]:
    anexos = []
    for arquivo in request.FILES.getlist('anexos'):
        if arquivo.size > MAX_ANEXO_BYTES:
            raise services.ErroEmail(f'Anexo {arquivo.name} passa de 25 MB.')
        anexos.append({
            'nome': arquivo.name,
            'tipo': arquivo.content_type or 'application/octet-stream',
            'conteudo': arquivo.read(),
        })
    return anexos


class EnviarEmailView(_BaseEmailsView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        caixa = _obter_caixa(request, request.data.get('caixa_id'))
        if caixa is None:
            return _erro('Caixa de envio não encontrada.', status.HTTP_404_NOT_FOUND)
        para = _lista_enderecos(request.data.get('para'))
        if not para:
            return _erro('Informe ao menos um destinatário.')
        try:
            resultado = services.enviar_email(
                caixa,
                para=para,
                cc=_lista_enderecos(request.data.get('cc')),
                assunto=str(request.data.get('assunto', '')),
                corpo_texto=str(request.data.get('corpo_texto', '')),
                corpo_html=str(request.data.get('corpo_html', '')),
                anexos=_anexos_do_request(request),
                em_resposta_a=str(request.data.get('em_resposta_a', '')),
                referencias=str(request.data.get('referencias', '')),
            )
        except services.ErroEmail as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)
        return Response(resultado, status=status.HTTP_201_CREATED)


class RascunhoEmailView(_BaseEmailsView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        caixa = _obter_caixa(request, request.data.get('caixa_id'))
        if caixa is None:
            return _erro('Caixa não encontrada.', status.HTTP_404_NOT_FOUND)
        try:
            resultado = services.salvar_rascunho(
                caixa,
                para=_lista_enderecos(request.data.get('para')),
                cc=_lista_enderecos(request.data.get('cc')),
                assunto=str(request.data.get('assunto', '')),
                corpo_texto=str(request.data.get('corpo_texto', '')),
                corpo_html=str(request.data.get('corpo_html', '')),
                anexos=_anexos_do_request(request),
            )
        except services.ErroEmail as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)
        return Response(resultado, status=status.HTTP_201_CREATED)


class ResumoEmailsView(_BaseEmailsView):
    """KPIs úteis do módulo (sem número que não diz nada)."""

    def get(self, request):
        caixas = list(caixas_do_usuario(request))
        return Response({
            'caixas': len(caixas),
            'caixas_ativas': sum(1 for c in caixas if c.ativa),
            'sem_senha': sum(1 for c in caixas if not c.tem_senha),
            'teste_falhou': sum(1 for c in caixas if c.ultimo_teste_ok is False),
            'empresas': len({c.empresa_id for c in caixas}),
            'admin_servidor': bool(request.user.is_superuser or usuario_eh_admin_global(request.user)),
            'helper': admin_helper.status_servidor()
            if (request.user.is_superuser or usuario_eh_admin_global(request.user)) else None,
        })


# ---------------------------------------------------------------------------
# Admin do servidor (helper) — somente admin global.
# ---------------------------------------------------------------------------

class _SomenteAdminGlobal(BasePermission):
    message = 'Somente administrador global gerencia as caixas do servidor.'

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user is not None
            and user.is_authenticated
            and (user.is_superuser or usuario_eh_admin_global(user))
        )


class _BaseAdminEmailsView(_BaseEmailsView):
    permission_classes = [IsAuthenticated, RbacPermission, _SomenteAdminGlobal]

    def _helper(self, funcao, *args, **kwargs):
        try:
            return Response(funcao(*args, **kwargs))
        except admin_helper.HelperNaoConfigurado as exc:
            return _erro(exc, status.HTTP_503_SERVICE_UNAVAILABLE)
        except admin_helper.ErroHelper as exc:
            return _erro(exc, status.HTTP_502_BAD_GATEWAY)


class AdminStatusView(_BaseAdminEmailsView):
    def get(self, request):
        return Response(admin_helper.status_servidor())


class AdminCaixasView(_BaseAdminEmailsView):
    def get(self, request):
        return self._helper(admin_helper.listar_caixas_servidor)

    def post(self, request):
        endereco = str(request.data.get('endereco', '')).strip().lower()
        senha = str(request.data.get('senha', ''))
        if '@' not in endereco or len(senha) < 8:
            return _erro('Informe endereço válido e senha com ao menos 8 caracteres.')
        return self._helper(admin_helper.criar_caixa_servidor, endereco, senha)


class AdminCaixaSenhaView(_BaseAdminEmailsView):
    def post(self, request):
        endereco = str(request.data.get('endereco', '')).strip().lower()
        senha = str(request.data.get('senha', ''))
        if '@' not in endereco or len(senha) < 8:
            return _erro('Informe endereço válido e senha com ao menos 8 caracteres.')
        return self._helper(admin_helper.trocar_senha_servidor, endereco, senha)


class AdminCaixaApagarView(_BaseAdminEmailsView):
    def post(self, request):
        endereco = str(request.data.get('endereco', '')).strip().lower()
        if '@' not in endereco:
            return _erro('Informe o endereço da caixa.')
        return self._helper(
            admin_helper.apagar_caixa_servidor, endereco,
            bool(request.data.get('apagar_mensagens')),
        )


class AdminRedirecionamentosView(_BaseAdminEmailsView):
    def get(self, request):
        return self._helper(admin_helper.listar_redirecionamentos)

    def post(self, request):
        origem = str(request.data.get('origem', '')).strip().lower()
        destinos = _lista_enderecos(request.data.get('destinos'))
        if '@' not in origem or not destinos:
            return _erro('Informe origem e ao menos um destino.')
        return self._helper(admin_helper.salvar_redirecionamento, origem, destinos)


class AdminRedirecionamentoApagarView(_BaseAdminEmailsView):
    def post(self, request):
        origem = str(request.data.get('origem', '')).strip().lower()
        if '@' not in origem:
            return _erro('Informe a origem do redirecionamento.')
        return self._helper(admin_helper.apagar_redirecionamento, origem)
