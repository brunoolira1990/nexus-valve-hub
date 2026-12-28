"""App do motorista (Onda 2, Expedição) — rota do dia e conclusão assinada."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.expedicao.models import (
    AbastecimentoRota,
    Expedicao,
    PedagioRota,
)
from apps.expedicao.serializers import CanhotoEntregaSerializer
from apps.expedicao.services.expedicao_service import ExpedicaoErro
from apps.expedicao.services.melhor_rota_service import preparar_melhor_rota
from apps.expedicao.services.motorista_service import (
    acao_motorista,
    adicionar_parada,
    concluir_parada,
    conferir_carga,
    despesas_da_rota,
    documentos_disponiveis,
    parada_da_rota,
    registrar_abastecimento,
    registrar_pedagio,
    registrar_quilometragem,
    reordenar_rota,
    rota_do_dia,
)


class _MotoristaBase(EmpresaEscopoMixin, APIView):
    rbac_modulo = 'estoque-logistica'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    queryset = Expedicao.objects.all()

    def _empresas_ids(self):
        qs = self.aplicar_escopo_empresa(Expedicao.objects.all())
        return list(qs.values_list('empresa_id', flat=True).distinct())

    def _expedicao_no_escopo(self, pk):
        qs = self.aplicar_escopo_empresa(
            Expedicao.objects.select_related(
                'empresa', 'cliente', 'fornecedor', 'transportadora',
                'motorista_usuario', 'pedido_compra', 'pedido_venda',
                'faturamento', 'nfe_saida',
            ).prefetch_related('itens__conferido_por', 'itens__motorista_conferido_por'),
        )
        return get_object_or_404(qs, pk=pk)

    def _registro_aparelho(self, request) -> dict:
        """Chave única + horário real do aparelho (rota sem internet)."""
        bruto = request.data.get('sem_internet')
        return {
            'chave_registro': str(request.data.get('chave_registro') or ''),
            'ocorrido_em': request.data.get('registrado_em') or None,
            'feito_sem_internet': bruto is True or str(bruto).lower() in ('1', 'true', 'sim'),
        }

    def _erro(self, exc: ExpedicaoErro):
        return Response(
            {'ok': False, 'mensagem': str(exc)},
            status=status.HTTP_400_BAD_REQUEST,
        )


class RotaMotoristaView(_MotoristaBase):
    """GET /api/motorista/rota/?data=AAAA-MM-DD[&motorista=ID]"""

    def get(self, request):
        bruto = (request.query_params.get('data') or '').strip()
        data_rota = parse_date(bruto) if bruto else timezone.localdate()
        if data_rota is None:
            return Response(
                {'ok': False, 'mensagem': 'Data inválida.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        motorista = (request.query_params.get('motorista') or '').strip()
        dados = rota_do_dia(
            usuario=request.user,
            data_rota=data_rota,
            empresas_ids=self._empresas_ids(),
            motorista_id=int(motorista) if motorista.isdigit() else None,
            empresa_ativa=self.empresa_ativa_da_requisicao(),
        )
        return Response(dados)


class OpcoesMotoristaView(_MotoristaBase):
    """Motoristas atribuíveis: perfil Motorista + quem já está numa
    parada (compatibilidade com atribuições anteriores ao perfil)."""

    def get(self, request):
        from django.db.models import Q

        User = get_user_model()
        ja_atribuidos = Expedicao.objects.exclude(
            motorista_usuario__isnull=True
        ).values_list('motorista_usuario_id', flat=True)
        usuarios = (
            User.objects.filter(is_active=True)
            .filter(Q(groups__name='motorista') | Q(pk__in=ja_atribuidos))
            .distinct()
            .prefetch_related('groups')
            .order_by('first_name', 'username')[:200]
        )
        return Response([
            {
                'id': u.id,
                'nome': u.get_full_name() or u.username,
                'username': u.username,
                'perfil_motorista': any(
                    g.name == 'motorista' for g in u.groups.all()
                ),
            }
            for u in usuarios
        ])


class DocumentosDisponiveisView(_MotoristaBase):
    """GET /api/motorista/documentos/?busca= — notas e coletas."""

    def get(self, request):
        return Response(documentos_disponiveis(
            empresas_ids=self._empresas_ids(),
            busca=str(request.query_params.get('busca') or ''),
        ))


class AdicionarParadaView(_MotoristaBase):
    """POST /api/motorista/rota/adicionar/ — motorista monta a rota."""

    def post(self, request):
        bruto = str(request.data.get('data') or '').strip()
        data_rota = parse_date(bruto) if bruto else timezone.localdate()
        if data_rota is None:
            return Response(
                {'ok': False, 'mensagem': 'Data inválida.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        documento_id = request.data.get('documento_id')
        try:
            documento_id = int(documento_id)
        except (TypeError, ValueError):
            return Response(
                {'ok': False, 'mensagem': 'Escolha o documento.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        motorista_usuario = None
        motorista_id = request.data.get('motorista_id')
        if motorista_id not in (None, ''):
            from apps.core.rbac import usuario_eh_motorista

            if usuario_eh_motorista(request.user) and not request.user.is_superuser:
                return Response(
                    {'ok': False, 'mensagem': 'Você só monta a sua própria rota.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            User = get_user_model()
            motorista_usuario = User.objects.filter(
                pk=motorista_id, is_active=True,
            ).first()
            if motorista_usuario is None:
                return Response(
                    {'ok': False, 'mensagem': 'Motorista escolhido não encontrado.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        try:
            expedicao = adicionar_parada(
                usuario=request.user,
                motorista_usuario=motorista_usuario,
                documento_tipo=str(request.data.get('documento_tipo') or ''),
                documento_id=documento_id,
                destino_tipo=str(request.data.get('destino_tipo') or ''),
                data_rota=data_rota,
                empresas_ids=self._empresas_ids(),
                **self._registro_aparelho(request),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        info = getattr(expedicao, 'registro_info', {})
        expedicao = self._expedicao_no_escopo(expedicao.pk)
        return Response(
            {**parada_da_rota(expedicao), 'registro': info},
            status=status.HTTP_201_CREATED,
        )


class ConferirCargaView(_MotoristaBase):
    """POST /api/motorista/paradas/{id}/conferir-carga/ {itens:[...]}"""

    def post(self, request, pk=None):
        expedicao = self._expedicao_no_escopo(pk)
        itens = request.data.get('itens') or []
        if not isinstance(itens, list):
            return Response(
                {'ok': False, 'mensagem': 'Informe os itens conferidos.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            resultado = conferir_carga(
                expedicao, usuario=request.user, itens_payload=itens,
                **self._registro_aparelho(request),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        expedicao = self._expedicao_no_escopo(pk)
        return Response({'ok': True, **resultado, 'parada': parada_da_rota(expedicao)})


class AcaoMotoristaView(_MotoristaBase):
    """POST /api/motorista/paradas/{id}/acao/ {acao: sair|chegar|ocorrencia}"""

    def post(self, request, pk=None):
        expedicao = self._expedicao_no_escopo(pk)
        try:
            expedicao = acao_motorista(
                expedicao,
                acao=str(request.data.get('acao') or '').strip(),
                usuario=request.user,
                latitude=request.data.get('latitude'),
                longitude=request.data.get('longitude'),
                descricao=str(request.data.get('descricao') or ''),
                **self._registro_aparelho(request),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        return Response({
            **parada_da_rota(expedicao),
            'registro': getattr(expedicao, 'registro_info', {}),
        })


class ConcluirParadaView(_MotoristaBase):
    """POST /api/motorista/paradas/{id}/concluir/ (multipart, assinatura PNG)."""

    def post(self, request, pk=None):
        expedicao = self._expedicao_no_escopo(pk)
        try:
            canhoto = concluir_parada(
                expedicao,
                usuario=request.user,
                recebedor_nome=str(request.data.get('recebedor_nome') or ''),
                recebedor_documento=str(request.data.get('recebedor_documento') or ''),
                observacao=str(request.data.get('observacao') or ''),
                assinatura=request.FILES.get('assinatura'),
                foto=request.FILES.get('foto'),
                arquivo=request.FILES.get('arquivo'),
                latitude=request.data.get('latitude'),
                longitude=request.data.get('longitude'),
                **self._registro_aparelho(request),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        expedicao.refresh_from_db()
        return Response({
            'ok': True,
            'parada': parada_da_rota(expedicao),
            'canhoto': CanhotoEntregaSerializer(canhoto).data,
            'registro': getattr(canhoto, 'registro_info', {}),
        }, status=status.HTTP_201_CREATED)


class ReordenarRotaView(_MotoristaBase):
    """POST /api/motorista/rota/reordenar/ {ids: [..]} — ordem das paradas."""

    def post(self, request):
        ids = request.data.get('ids') or []
        if not isinstance(ids, list) or not ids:
            return Response(
                {'ok': False, 'mensagem': 'Informe a lista de paradas na ordem.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            resultado = reordenar_rota(
                usuario=request.user, ids=ids,
                empresas_ids=self._empresas_ids(),
                **self._registro_aparelho(request),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        return Response({'ok': True, **resultado})


class _DespesaRotaBase(_MotoristaBase):
    """Pedágio, abastecimento e quilometragem da rota do dia."""

    def _dados(self, request):
        # Multipart chega como listas; achata para valor simples.
        dados = {
            chave: (valor[-1] if isinstance(valor, list) else valor)
            for chave, valor in dict(request.data).items()
        }
        dados.update(self._registro_aparelho(request))
        # O horário editável da tela manda; sem ele, o do aparelho.
        if request.data.get('ocorrido_em'):
            dados['registrado_em'] = request.data.get('ocorrido_em')
        return dados

    def _responder(self, registro, tipo):
        from apps.expedicao.services.motorista_service import _item_despesa

        return Response(
            {
                'ok': True,
                'registro': getattr(registro, 'registro_info', {}),
                'item': _item_despesa(registro, tipo),
            },
            status=status.HTTP_201_CREATED,
        )


class PedagioRotaView(_DespesaRotaBase):
    """POST /api/motorista/pedagios/ (multipart, foto opcional)."""

    def post(self, request):
        try:
            registro = registrar_pedagio(
                usuario=request.user, dados=self._dados(request),
                comprovante=request.FILES.get('comprovante'),
                empresas_ids=self._empresas_ids(),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        return self._responder(registro, 'pedagio')


class AbastecimentoRotaView(_DespesaRotaBase):
    """POST /api/motorista/abastecimentos/ (multipart, foto opcional)."""

    def post(self, request):
        try:
            registro = registrar_abastecimento(
                usuario=request.user, dados=self._dados(request),
                comprovante=request.FILES.get('comprovante'),
                empresas_ids=self._empresas_ids(),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        return self._responder(registro, 'abastecimento')


class QuilometragemRotaView(_DespesaRotaBase):
    """POST /api/motorista/quilometragem/ {momento: INICIO|FIM, km}."""

    def post(self, request):
        try:
            registro = registrar_quilometragem(
                usuario=request.user, dados=self._dados(request),
                empresas_ids=self._empresas_ids(),
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        return self._responder(registro, 'quilometragem')


class DespesasRotaView(_MotoristaBase):
    """GET /api/motorista/despesas/ — gestor filtra; motorista só os dele."""

    def get(self, request):
        def data_param(nome):
            bruto = (request.query_params.get(nome) or '').strip()
            return parse_date(bruto) if bruto else None

        motorista = (request.query_params.get('motorista') or '').strip()
        return Response(despesas_da_rota(
            usuario=request.user,
            empresas_ids=self._empresas_ids(),
            data_inicio=data_param('data_inicio'),
            data_fim=data_param('data_fim'),
            motorista_id=int(motorista) if motorista.isdigit() else None,
            placa=str(request.query_params.get('placa') or ''),
            tipo=str(request.query_params.get('tipo') or ''),
        ))


class ComprovanteDespesaView(_MotoristaBase):
    """GET /api/motorista/despesas/<tipo>/<id>/comprovante/"""

    def get(self, request, tipo=None, pk=None):
        import mimetypes

        from django.http import HttpResponse

        from apps.core.rbac import usuario_eh_motorista

        modelo = {'pedagio': PedagioRota, 'abastecimento': AbastecimentoRota}.get(tipo)
        if modelo is None:
            return Response(
                {'ok': False, 'mensagem': 'Comprovante não encontrado.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        qs = self.aplicar_escopo_empresa(modelo.objects.all())
        if usuario_eh_motorista(request.user) and not request.user.is_superuser:
            qs = qs.filter(motorista=request.user)
        registro = get_object_or_404(qs, pk=pk)
        if not registro.comprovante:
            return Response(
                {'ok': False, 'mensagem': 'Este registro não tem foto de comprovante.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            with registro.comprovante.open('rb') as fh:
                conteudo = fh.read()
        except OSError:
            return Response(
                {'ok': False, 'mensagem': 'Comprovante indisponível no armazenamento.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        nome = registro.comprovante.name.rsplit('/', 1)[-1]
        ctype, _ = mimetypes.guess_type(nome)
        resp = HttpResponse(conteudo, content_type=ctype or 'application/octet-stream')
        resp['Content-Disposition'] = f'inline; filename="{nome}"'
        return resp


class MelhorRotaView(_MotoristaBase):
    """POST /api/motorista/rota/melhor-rota/ {data, motorista_id?}

    Localiza os endereços (uma vez, fica guardado) e sugere a melhor
    ordem saindo da empresa e voltando para ela. Não muda a ordem
    sozinho: a tela mostra antes/depois e a pessoa confirma; a
    confirmação usa a reordenação normal (que também funciona sem
    internet, pela fila do aparelho).
    """

    def post(self, request):
        bruto = str(request.data.get('data') or '').strip()
        data_rota = parse_date(bruto) if bruto else timezone.localdate()
        if data_rota is None:
            return Response(
                {'ok': False, 'mensagem': 'Data inválida.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        motorista_id = request.data.get('motorista_id')
        try:
            resultado = preparar_melhor_rota(
                usuario=request.user,
                data_rota=data_rota,
                empresas_ids=self._empresas_ids(),
                motorista_id=int(motorista_id) if str(motorista_id or '').isdigit() else None,
            )
        except ExpedicaoErro as exc:
            return self._erro(exc)
        return Response(resultado)
