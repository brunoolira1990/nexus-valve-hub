"""API das guias DIFAL/FCP (Etapa 4) — geração assistida por NF-e.

Rotas (router ``fiscal/guias-difal-fcp``):
- GET  /                              lista geral (filtros uf, status,
                                      tipo, nfe_saida, vencimento_de/ate)
- GET  /{id}/                         detalhe da guia
- GET  /proposta/?nfe_saida={id}      proposta a partir da nota
- POST /gerar/                        gera guia(s) + título(s) (idempotente)
- POST /{id}/dados-portal/            número/linha/PDF emitidos no portal
- POST /{id}/marcar-paga/             baixa com comprovante
- POST /{id}/cancelar/                cancela guia + título em aberto
- GET  /config-ufs/                   tabela das 27 UFs
- GET  /{id}/baixar-pdf/              PDF da guia anexado
- GET  /{id}/baixar-comprovante/      comprovante anexado
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from django.http import FileResponse, Http404
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.fiscal.guia_difal_servico import (
    GuiaDifalError,
    cancelar_guia,
    gerar_guias_difal_fcp,
    listar_configs_uf,
    marcar_guia_paga,
    montar_proposta_guias,
    registrar_dados_portal,
)
from apps.core.empresa_escopo import (
    _VALORES_CONSOLIDADO,
    EmpresaEscopoMixin,
    _valor_contexto_bruto,
    empresa_padrao_pk,
)
from apps.core.rbac import empresas_permitidas_ids
from apps.fiscal.models import GuiaDifalFcp, NFeSaida


class GuiaDifalFcpSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    canal_label = serializers.CharField(source='get_canal_display', read_only=True)
    regime_label = serializers.CharField(source='get_regime_display', read_only=True)
    nfe_numero = serializers.SerializerMethodField()
    nfe_chave_acesso = serializers.CharField(
        source='nfe_saida.chave_acesso', read_only=True,
    )
    cliente_nome = serializers.SerializerMethodField()
    titulo_numero = serializers.SerializerMethodField()
    tem_pdf_guia = serializers.SerializerMethodField()
    tem_comprovante = serializers.SerializerMethodField()
    vencida = serializers.SerializerMethodField()

    class Meta:
        model = GuiaDifalFcp
        fields = [
            'id', 'nfe_saida', 'nfe_numero', 'nfe_chave_acesso',
            'cliente_nome', 'tipo', 'tipo_label', 'uf_destino', 'canal',
            'canal_label', 'portal_nome', 'portal_url', 'regime',
            'regime_label', 'receita_codigo', 'receita_confirmada',
            'valor', 'vencimento', 'status', 'status_label', 'vencida',
            'numero_guia', 'linha_digitavel', 'codigo_barras',
            'emitida_no_portal_em', 'tem_pdf_guia', 'tem_comprovante',
            'paga_em', 'valor_pago', 'titulo_pagar', 'titulo_numero',
            'snapshot_dados', 'observacoes', 'cancelada_em',
            'motivo_cancelamento', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = fields

    def get_nfe_numero(self, obj):
        return obj.nfe_saida.numero_nfe or obj.nfe_saida.numero

    def get_cliente_nome(self, obj):
        dest = obj.nfe_saida.cliente or obj.nfe_saida.fornecedor
        if dest is None:
            return ''
        return (dest.nome_fantasia or dest.razao_social or '').strip()

    def get_titulo_numero(self, obj):
        return obj.titulo_pagar.numero if obj.titulo_pagar_id else ''

    def get_tem_pdf_guia(self, obj):
        return bool(obj.pdf_guia)

    def get_tem_comprovante(self, obj):
        return bool(obj.comprovante_pagamento)

    def get_vencida(self, obj):
        return (
            obj.status == GuiaDifalFcp.Status.GERADA
            and obj.vencimento < date.today()
        )


def _erro(exc: GuiaDifalError) -> Response:
    return Response(
        {'detail': exc.message, 'codigo': exc.codigo},
        status=status.HTTP_400_BAD_REQUEST,
    )


def _parse_data(valor) -> date | None:
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _serializar_proposta(proposta: dict) -> dict:
    return {
        'nfe_id': proposta['nfe_id'],
        'uf_destino': proposta['uf_destino'],
        'config': proposta['config'],
        'regime': proposta['regime'],
        'valores': {
            'v_icms_uf_dest': str(proposta['valores']['v_icms_uf_dest']),
            'v_fcp_uf_dest': str(proposta['valores']['v_fcp_uf_dest']),
            'fonte': proposta['valores']['fonte'],
        },
        'guias_propostas': [
            {
                'tipo': g['tipo'],
                'valor': str(g['valor']),
                'receita_codigo': g['receita_codigo'],
                'vencimento': g['vencimento'].isoformat(),
                'ja_existe': g['tipo'] in proposta['guias_existentes'],
                'guia_existente_id': (
                    proposta['guias_existentes'][g['tipo']].id
                    if g['tipo'] in proposta['guias_existentes'] else None
                ),
            }
            for g in proposta['guias_propostas']
        ],
        'dados_assistidos': proposta['dados_assistidos'],
        'alertas': proposta['alertas'],
        'bloqueios': proposta['bloqueios'],
        'pode_gerar': proposta['pode_gerar'],
    }


class GuiaDifalFcpViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    # Guia pertence a empresa emitente da NF-e de saida vinculada.
    rbac_modulo = 'fiscal'
    empresa_campo = 'nfe_saida__empresa_emitente'
    queryset = (
        GuiaDifalFcp.objects.select_related(
            'nfe_saida', 'nfe_saida__cliente', 'nfe_saida__fornecedor',
            'titulo_pagar',
        ).all()
    )
    serializer_class = GuiaDifalFcpSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        uf = (params.get('uf') or '').strip().upper()
        if uf:
            qs = qs.filter(uf_destino=uf)
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro:
            qs = qs.filter(status=status_filtro)
        tipo = (params.get('tipo') or '').strip().upper()
        if tipo:
            qs = qs.filter(tipo=tipo)
        nfe_saida = (params.get('nfe_saida') or '').strip()
        if nfe_saida.isdigit():
            qs = qs.filter(nfe_saida_id=int(nfe_saida))
        venc_de = _parse_data(params.get('vencimento_de'))
        if venc_de:
            qs = qs.filter(vencimento__gte=venc_de)
        venc_ate = _parse_data(params.get('vencimento_ate'))
        if venc_ate:
            qs = qs.filter(vencimento__lte=venc_ate)
        return qs

    def _nfe_no_escopo(self, request, nfe) -> bool:
        """NF fora do escopo de empresa = como inexistente (404).

        Emitente nulo = legado monoempresa (Nexus), mesma regra das
        telas de atendimento/entrada.
        """
        emitente_id = nfe.empresa_emitente_id or empresa_padrao_pk()
        permitidas = empresas_permitidas_ids(request.user)
        if permitidas is not None and emitente_id not in permitidas:
            return False
        bruto = _valor_contexto_bruto(request)
        if bruto and bruto.lower() not in _VALORES_CONSOLIDADO and bruto.isdigit():
            return emitente_id == int(bruto)
        return True

    @action(detail=False, methods=['get'], url_path='config-ufs')
    def config_ufs(self, request):
        return Response({'results': listar_configs_uf()})

    @action(detail=False, methods=['get'], url_path='proposta')
    def proposta(self, request):
        nfe_id = (request.query_params.get('nfe_saida') or '').strip()
        if not nfe_id.isdigit():
            return Response(
                {'detail': 'Informe nfe_saida.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        nfe = (
            NFeSaida.objects.select_related(
                'cliente', 'fornecedor', 'empresa_emitente',
            )
            .prefetch_related('itens')
            .filter(pk=int(nfe_id))
            .first()
        )
        if nfe is None or not self._nfe_no_escopo(request, nfe):
            return Response(
                {'detail': 'NF-e de saída não encontrada.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        regime = (request.query_params.get('regime') or 'OPERACAO').upper()
        if regime not in GuiaDifalFcp.Regime.values:
            regime = GuiaDifalFcp.Regime.OPERACAO
        proposta = montar_proposta_guias(
            nfe,
            regime=regime,
            vencimento=_parse_data(request.query_params.get('vencimento')),
        )
        dados = _serializar_proposta(proposta)
        dados['guias_existentes'] = GuiaDifalFcpSerializer(
            list(proposta['guias_existentes'].values()), many=True,
        ).data
        return Response(dados)

    @action(detail=False, methods=['post'], url_path='gerar')
    def gerar(self, request):
        dados = request.data or {}
        nfe_id = dados.get('nfe_saida')
        if not str(nfe_id or '').isdigit():
            return Response(
                {'detail': 'Informe nfe_saida.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        regime = str(dados.get('regime') or 'OPERACAO').upper()
        if regime not in GuiaDifalFcp.Regime.values:
            return Response(
                {'detail': 'Regime inválido (OPERACAO ou APURACAO).'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        nfe = NFeSaida.objects.filter(pk=int(nfe_id)).first()
        if nfe is None or not self._nfe_no_escopo(request, nfe):
            return Response(
                {'detail': 'NF-e de saída não encontrada.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            resultado = gerar_guias_difal_fcp(
                int(nfe_id),
                usuario=request.user,
                regime=regime,
                vencimento=_parse_data(dados.get('vencimento')),
                valores_editados=dados.get('valores') or None,
                receitas_editadas=dados.get('receitas') or None,
            )
        except GuiaDifalError as exc:
            return _erro(exc)
        guias = [
            {
                **GuiaDifalFcpSerializer(item['guia']).data,
                'criada_agora': item['criada'],
            }
            for item in resultado['guias']
        ]
        return Response(
            {'guias': guias, 'alertas': resultado['proposta']['alertas']},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'], url_path='dados-portal')
    def dados_portal(self, request, pk=None):
        self.get_object()  # 404 se a guia esta fora do escopo de empresa
        try:
            guia = registrar_dados_portal(
                int(pk),
                usuario=request.user,
                numero_guia=request.data.get('numero_guia'),
                linha_digitavel=request.data.get('linha_digitavel'),
                codigo_barras=request.data.get('codigo_barras'),
                pdf_guia=request.FILES.get('pdf_guia'),
            )
        except GuiaDifalFcp.DoesNotExist:
            raise Http404
        except GuiaDifalError as exc:
            return _erro(exc)
        return Response(GuiaDifalFcpSerializer(guia).data)

    @action(detail=True, methods=['post'], url_path='marcar-paga')
    def marcar_paga(self, request, pk=None):
        self.get_object()  # 404 se a guia esta fora do escopo de empresa
        valor_pago = request.data.get('valor_pago')
        try:
            valor_pago_dec = (
                Decimal(str(valor_pago)) if valor_pago not in (None, '') else None
            )
        except InvalidOperation:
            return Response(
                {'detail': 'valor_pago inválido.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            guia = marcar_guia_paga(
                int(pk),
                usuario=request.user,
                paga_em=_parse_data(request.data.get('paga_em')),
                valor_pago=valor_pago_dec,
                comprovante=request.FILES.get('comprovante'),
            )
        except GuiaDifalFcp.DoesNotExist:
            raise Http404
        except GuiaDifalError as exc:
            return _erro(exc)
        return Response(GuiaDifalFcpSerializer(guia).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        self.get_object()  # 404 se a guia esta fora do escopo de empresa
        try:
            guia = cancelar_guia(
                int(pk),
                usuario=request.user,
                motivo=str(request.data.get('motivo') or ''),
            )
        except GuiaDifalFcp.DoesNotExist:
            raise Http404
        except GuiaDifalError as exc:
            return _erro(exc)
        return Response(GuiaDifalFcpSerializer(guia).data)

    def _baixar(self, pk, campo: str, nome: str):
        guia = self.get_object()
        arquivo = getattr(guia, campo)
        if not arquivo:
            raise Http404
        return FileResponse(
            arquivo.open('rb'),
            as_attachment=True,
            filename=f'{nome}-{guia.id}.pdf',
        )

    @action(detail=True, methods=['get'], url_path='baixar-pdf')
    def baixar_pdf(self, request, pk=None):
        return self._baixar(pk, 'pdf_guia', 'guia-difal-fcp')

    @action(detail=True, methods=['get'], url_path='baixar-comprovante')
    def baixar_comprovante(self, request, pk=None):
        return self._baixar(pk, 'comprovante_pagamento', 'comprovante-guia-difal-fcp')
