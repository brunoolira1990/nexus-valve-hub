"""ViewSets DRF da Etapa 1 da Reforma Tributária 2027+ com auditoria e resolução por vigência."""

from __future__ import annotations

import zlib
from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin, resolver_empresa_ativa
from apps.regras_fiscais.auditoria_reforma import (
    registrar_auditoria_regras_fiscais,
    snapshot_modelo_regras_fiscais,
)
from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    RegraFiscalEntrada,
    RegraFiscalSaida,
    RegraReformaTributaria,
)
from apps.regras_fiscais.motor_dual_tax import (
    ContextoOperacaoDualTax,
    ItemOperacaoDualTax,
    simular_operacao_dual_tax_multi_ano,
)
from apps.regras_fiscais.reforma_2027_service import (
    resolver_aliquota_icms_uf_vigente,
    resolver_aliquota_is_vigente,
    resolver_aliquotas_ibs_cbs_vigentes,
    resolver_calendario_transicao_vigente,
    resolver_regra_reforma_vigente,
)
from apps.regras_fiscais.serializers_reforma import (
    AliquotaIbsCbsVigenciaSerializer,
    AliquotaIcmsUFSerializer,
    AliquotaImpostoSeletivoVigenciaSerializer,
    CalendarioTransicaoReformaSerializer,
    CatalogoClassificacaoTributariaSerializer,
    CatalogoCstIbsCbsSerializer,
    RegraReformaTributariaSerializer,
    SimulacaoDualTaxRequestSerializer,
)


def _parse_data_iso(valor: str | None, *, campo: str = 'data') -> date | None:
    bruto = (valor or '').strip()
    if not bruto:
        return None
    try:
        return date.fromisoformat(bruto)
    except ValueError as exc:
        raise ValidationError({campo: 'Informe a data no formato YYYY-MM-DD.'}) from exc


def _filtrar_vigente_em(qs, raw_data: str | None):
    ref = _parse_data_iso(raw_data, campo='vigente_em')
    if ref is None:
        return qs
    return qs.filter(
        Q(vigencia_inicio__isnull=True) | Q(vigencia_inicio__lte=ref),
        Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=ref),
    )


def _filtrar_ativo(qs, raw_ativo: str | None):
    val = (raw_ativo or '').strip().lower()
    if val in ('1', 'true', 'sim'):
        return qs.filter(ativo=True)
    if val in ('0', 'false', 'nao', 'não'):
        return qs.filter(ativo=False)
    return qs


_LOCK_NAMESPACE_BASE = 720270000000


def _adquirir_lock_modelo_reforma(model_cls) -> None:
    """Serializa escritas concorrentes de vigência por modelo via advisory lock transacional (PostgreSQL)."""
    if connection.vendor != 'postgresql':
        return
    chave = f'regras_fiscais.{model_cls._meta.model_name}'.encode('utf-8')
    lock_id = _LOCK_NAMESPACE_BASE + zlib.crc32(chave)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [lock_id])


def _traduzir_validation_error_django(exc: DjangoValidationError) -> ValidationError:
    if hasattr(exc, 'message_dict'):
        return ValidationError(exc.message_dict)
    return ValidationError({'detail': list(exc.messages)})


class _EscopoEmpresaGlobalNulaMixin(EmpresaEscopoMixin):
    """Escopo para configuracao fiscal com empresa nullable por semantica:

    empresa nula = configuracao GLOBAL/geral (cenario padrao sem empresa,
    calendario de transicao nacional, regra de reforma geral) e continua
    visivel em qualquer escopo; empresa preenchida = override daquela
    empresa. E a variante "compartilhado" da camada unica
    (apps.core.empresa_escopo) — sem ela, o filtro puro esconderia o
    cenario padrao/calendario nacional assim que o front mandasse
    X-Empresa-Id.
    """

    def aplicar_escopo_empresa(self, qs):
        return self.aplicar_escopo_empresa_compartilhado(qs)


class _AuditedReformaModelViewSet(viewsets.ModelViewSet):
    """Base para ViewSets auditados com lock transacional de vigência e carimbo de `atualizado_por`."""

    def _usuario_autenticado(self):
        user = getattr(self.request, 'user', None)
        if user is not None and getattr(user, 'is_authenticated', False):
            return user
        return None

    def perform_create(self, serializer):
        usuario = self._usuario_autenticado()
        model_cls = serializer.Meta.model
        with transaction.atomic():
            _adquirir_lock_modelo_reforma(model_cls)
            kwargs = {}
            if hasattr(model_cls, 'atualizado_por'):
                kwargs['atualizado_por'] = usuario
            try:
                instance = serializer.save(**kwargs)
                instance.clean()
            except DjangoValidationError as exc:
                raise _traduzir_validation_error_django(exc) from exc
            except IntegrityError as exc:
                raise ValidationError(
                    {
                        'detail': (
                            f'Conflito de integridade ou vigência ao criar '
                            f'{model_cls._meta.verbose_name}.'
                        ),
                    },
                ) from exc
            registrar_auditoria_regras_fiscais(
                usuario=usuario,
                instance=instance,
                operacao='CREATE',
                estado_anterior={},
            )

    def perform_update(self, serializer):
        usuario = self._usuario_autenticado()
        model_cls = serializer.Meta.model
        with transaction.atomic():
            _adquirir_lock_modelo_reforma(model_cls)
            atual_locked = model_cls.objects.select_for_update().get(pk=serializer.instance.pk)
            antes = snapshot_modelo_regras_fiscais(atual_locked)
            kwargs = {}
            if hasattr(model_cls, 'atualizado_por'):
                kwargs['atualizado_por'] = usuario
            try:
                instance = serializer.save(**kwargs)
                instance.clean()
            except DjangoValidationError as exc:
                raise _traduzir_validation_error_django(exc) from exc
            except IntegrityError as exc:
                raise ValidationError(
                    {
                        'detail': (
                            f'Conflito de integridade ou vigência ao atualizar '
                            f'{model_cls._meta.verbose_name}.'
                        ),
                    },
                ) from exc
            registrar_auditoria_regras_fiscais(
                usuario=usuario,
                instance=instance,
                operacao='UPDATE',
                estado_anterior=antes,
            )

    def perform_destroy(self, instance):
        usuario = self._usuario_autenticado()
        model_cls = instance.__class__
        obj_id = instance.pk
        with transaction.atomic():
            _adquirir_lock_modelo_reforma(model_cls)
            atual_locked = model_cls.objects.select_for_update().get(pk=obj_id)
            antes = snapshot_modelo_regras_fiscais(atual_locked)
            atual_locked.delete()
            registrar_auditoria_regras_fiscais(
                usuario=usuario,
                instance=atual_locked,
                operacao='DELETE',
                estado_anterior=antes,
                estado_posterior={},
                object_id=obj_id,
            )


class AliquotaIcmsUFViewSet(_AuditedReformaModelViewSet):
    queryset = AliquotaIcmsUF.objects.select_related('atualizado_por').all()
    serializer_class = AliquotaIcmsUFSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        uf = (self.request.query_params.get('uf') or '').strip().upper()
        if uf:
            qs = qs.filter(uf=uf)
        qs = _filtrar_ativo(qs, self.request.query_params.get('ativo'))
        return _filtrar_vigente_em(qs, self.request.query_params.get('vigente_em'))

    @action(detail=False, methods=['get'], url_path='vigente')
    def vigente(self, request):
        uf = (request.query_params.get('uf') or '').strip().upper()
        if len(uf) != 2:
            return Response(
                {'detail': 'Informe a UF com 2 letras.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ref = _parse_data_iso(request.query_params.get('data')) or timezone.localdate()
        registro = resolver_aliquota_icms_uf_vigente(uf, ref)
        if registro is None:
            return Response(
                {'detail': f'Nenhuma alíquota ativa encontrada para UF {uf} em {ref.isoformat()}.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                'data_referencia': ref.isoformat(),
                'aliquota': self.get_serializer(registro).data,
            },
        )


class CatalogoCstIbsCbsViewSet(_AuditedReformaModelViewSet):
    queryset = CatalogoCstIbsCbs.objects.select_related('atualizado_por').all()
    serializer_class = CatalogoCstIbsCbsSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        codigo = (self.request.query_params.get('codigo') or '').strip()
        if codigo:
            qs = qs.filter(codigo=codigo)
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(codigo__icontains=search) | Q(descricao__icontains=search))
        qs = _filtrar_ativo(qs, self.request.query_params.get('ativo'))
        return _filtrar_vigente_em(qs, self.request.query_params.get('vigente_em'))


class CatalogoClassificacaoTributariaViewSet(_AuditedReformaModelViewSet):
    queryset = CatalogoClassificacaoTributaria.objects.select_related(
        'cst',
        'atualizado_por',
    ).all()
    serializer_class = CatalogoClassificacaoTributariaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        codigo = (self.request.query_params.get('codigo') or '').strip()
        if codigo:
            qs = qs.filter(codigo=codigo)
        cst_id = (self.request.query_params.get('cst_id') or '').strip()
        if cst_id.isdigit():
            qs = qs.filter(cst_id=int(cst_id))
        cst_codigo = (self.request.query_params.get('cst_codigo') or '').strip()
        if cst_codigo:
            qs = qs.filter(cst__codigo=cst_codigo)
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(codigo__icontains=search) | Q(descricao__icontains=search))
        qs = _filtrar_ativo(qs, self.request.query_params.get('ativo'))
        return _filtrar_vigente_em(qs, self.request.query_params.get('vigente_em'))


class CalendarioTransicaoReformaViewSet(
    _EscopoEmpresaGlobalNulaMixin, _AuditedReformaModelViewSet
):
    rbac_modulo = 'fiscal'
    empresa_campo = 'empresa'
    queryset = CalendarioTransicaoReforma.objects.select_related(
        'empresa',
        'atualizado_por',
    ).all()
    serializer_class = CalendarioTransicaoReformaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        empresa_id = (self.request.query_params.get('empresa_id') or '').strip()
        if empresa_id.isdigit():
            qs = qs.filter(empresa_id=int(empresa_id))
        fase = (self.request.query_params.get('fase') or '').strip().upper()
        if fase:
            qs = qs.filter(fase=fase)
        qs = _filtrar_ativo(qs, self.request.query_params.get('ativo'))
        return _filtrar_vigente_em(qs, self.request.query_params.get('vigente_em'))

    @action(detail=False, methods=['get'], url_path='vigente')
    def vigente(self, request):
        ref = _parse_data_iso(request.query_params.get('data')) or timezone.localdate()
        empresa_raw = (request.query_params.get('empresa_id') or '').strip()
        if empresa_raw.isdigit():
            empresa_id = int(empresa_raw)
        else:
            ativa = resolver_empresa_ativa(request, request.user)
            empresa_id = ativa.pk if ativa is not None else None
        cal = resolver_calendario_transicao_vigente(ref, empresa_id=empresa_id)
        if cal is None:
            return Response(
                {'detail': f'Nenhum calendário de transição ativo encontrado para {ref.isoformat()}.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                'data_referencia': ref.isoformat(),
                'calendario': self.get_serializer(cal).data,
            },
        )


class AliquotaIbsCbsVigenciaViewSet(_AuditedReformaModelViewSet):
    queryset = AliquotaIbsCbsVigencia.objects.select_related('atualizado_por').all()
    serializer_class = AliquotaIbsCbsVigenciaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        tributo = (self.request.query_params.get('tributo') or '').strip().upper()
        if tributo:
            qs = qs.filter(tributo=tributo)
        uf = (self.request.query_params.get('uf') or '').strip().upper()
        if uf:
            qs = qs.filter(uf=uf)
        ibge = ''.join(
            ch for ch in (self.request.query_params.get('codigo_municipio_ibge') or '') if ch.isdigit()
        )
        if ibge:
            qs = qs.filter(codigo_municipio_ibge=ibge)
        qs = _filtrar_ativo(qs, self.request.query_params.get('ativo'))
        return _filtrar_vigente_em(qs, self.request.query_params.get('vigente_em'))

    @action(detail=False, methods=['get'], url_path='vigentes')
    def vigentes(self, request):
        ref = _parse_data_iso(request.query_params.get('data')) or timezone.localdate()
        uf = (request.query_params.get('uf_destino') or request.query_params.get('uf') or '').strip().upper()
        ibge = (
            request.query_params.get('codigo_municipio_destino_ibge')
            or request.query_params.get('codigo_municipio_ibge')
            or ''
        ).strip()
        res = resolver_aliquotas_ibs_cbs_vigentes(
            ref,
            uf_destino=uf,
            codigo_municipio_destino_ibge=ibge,
        )
        ser = self.get_serializer
        return Response(
            {
                'data_referencia': ref.isoformat(),
                'cbs': ser(res['cbs']).data if res['cbs'] else None,
                'ibs_uf': ser(res['ibs_uf']).data if res['ibs_uf'] else None,
                'ibs_municipal': ser(res['ibs_municipal']).data if res['ibs_municipal'] else None,
            },
        )


class AliquotaImpostoSeletivoVigenciaViewSet(_AuditedReformaModelViewSet):
    queryset = AliquotaImpostoSeletivoVigencia.objects.select_related(
        'produto',
        'atualizado_por',
    ).all()
    serializer_class = AliquotaImpostoSeletivoVigenciaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        tipo_escopo = (self.request.query_params.get('tipo_escopo') or '').strip().upper()
        if tipo_escopo:
            qs = qs.filter(tipo_escopo=tipo_escopo)
        ncm = ''.join(ch for ch in (self.request.query_params.get('ncm') or '') if ch.isdigit())
        if ncm:
            qs = qs.filter(ncm__startswith=ncm)
        qs = _filtrar_ativo(qs, self.request.query_params.get('ativo'))
        return _filtrar_vigente_em(qs, self.request.query_params.get('vigente_em'))

    @action(detail=False, methods=['get'], url_path='vigente')
    def vigente(self, request):
        ref = _parse_data_iso(request.query_params.get('data')) or timezone.localdate()
        prod_raw = (request.query_params.get('produto_id') or '').strip()
        produto_id = int(prod_raw) if prod_raw.isdigit() else None
        ncm = (request.query_params.get('ncm') or '').strip()
        registro = resolver_aliquota_is_vigente(ref, produto_id=produto_id, ncm=ncm)
        if registro is None:
            return Response(
                {'detail': 'Nenhuma alíquota ativa de Imposto Seletivo encontrada para os filtros.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                'data_referencia': ref.isoformat(),
                'aliquota_is': self.get_serializer(registro).data,
            },
        )


class RegraReformaTributariaViewSet(
    _EscopoEmpresaGlobalNulaMixin, _AuditedReformaModelViewSet
):
    rbac_modulo = 'fiscal'
    empresa_campo = 'empresa'
    queryset = RegraReformaTributaria.objects.select_related(
        'empresa',
        'regra_saida',
        'regra_entrada',
        'produto',
        'cst',
        'classificacao_tributaria',
        'aliquota_is',
        'atualizado_por',
    ).all()
    serializer_class = RegraReformaTributariaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        direcao = (self.request.query_params.get('direcao') or '').strip().upper()
        if direcao:
            qs = qs.filter(direcao=direcao)
        regra_saida_id = (self.request.query_params.get('regra_saida_id') or '').strip()
        if regra_saida_id.isdigit():
            qs = qs.filter(regra_saida_id=int(regra_saida_id))
        regra_entrada_id = (self.request.query_params.get('regra_entrada_id') or '').strip()
        if regra_entrada_id.isdigit():
            qs = qs.filter(regra_entrada_id=int(regra_entrada_id))
        ncm = ''.join(ch for ch in (self.request.query_params.get('ncm') or '') if ch.isdigit())
        if ncm:
            qs = qs.filter(ncm__startswith=ncm)
        qs = _filtrar_ativo(qs, self.request.query_params.get('ativo'))
        return _filtrar_vigente_em(qs, self.request.query_params.get('vigente_em'))

    @action(detail=False, methods=['get'], url_path='resolver')
    def resolver(self, request):
        ref = _parse_data_iso(request.query_params.get('data')) or timezone.localdate()
        direcao = (request.query_params.get('direcao') or RegraReformaTributaria.Direcao.SAIDA).strip().upper()
        emp_raw = (request.query_params.get('empresa_id') or '').strip()
        prod_raw = (request.query_params.get('produto_id') or '').strip()
        rs_raw = (request.query_params.get('regra_saida_id') or '').strip()
        re_raw = (request.query_params.get('regra_entrada_id') or '').strip()

        regra_saida = RegraFiscalSaida.objects.filter(pk=int(rs_raw)).first() if rs_raw.isdigit() else None
        regra_entrada = RegraFiscalEntrada.objects.filter(pk=int(re_raw)).first() if re_raw.isdigit() else None

        if emp_raw.isdigit():
            empresa_id = int(emp_raw)
        else:
            ativa = resolver_empresa_ativa(request, request.user)
            empresa_id = ativa.pk if ativa is not None else None
        resultado = resolver_regra_reforma_vigente(
            data_referencia=ref,
            direcao=direcao,
            empresa_id=empresa_id,
            regra_saida=regra_saida,
            regra_entrada=regra_entrada,
            produto_id=int(prod_raw) if prod_raw.isdigit() else None,
            ncm=request.query_params.get('ncm') or '',
            uf_origem=request.query_params.get('uf_origem') or '',
            uf_destino=request.query_params.get('uf_destino') or '',
            codigo_municipio_destino_ibge=request.query_params.get('codigo_municipio_destino_ibge') or '',
            regime_tributario=request.query_params.get('regime_tributario') or '',
            tipo_operacao=request.query_params.get('tipo_operacao') or '',
        )
        return Response(resultado)


def executar_simulacao_dual_tax_request(request) -> Response:
    """Processa `POST /api/regras-fiscais/simular/` (data única ou comparativo multi-ano)."""
    from apps.produtos.models import Produto

    serializer = SimulacaoDualTaxRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    itens_objs: list[ItemOperacaoDualTax] = []
    for raw_item in data['itens']:
        ncm = (raw_item.get('ncm') or '').strip()
        produto_id = raw_item.get('produto_id')
        if produto_id and not ncm:
            prod = Produto.objects.filter(pk=produto_id).first()
            if prod is not None:
                ncm = (
                    getattr(prod, 'get_ncm_efetivo_codigo', lambda: '')()
                    or getattr(prod, 'ncm', '')
                    or ''
                )
        itens_objs.append(
            ItemOperacaoDualTax(
                referencia=raw_item.get('referencia') or '',
                produto_id=produto_id,
                ncm=ncm,
                quantidade=raw_item['quantidade'],
                valor_produtos=raw_item['valor_produtos'],
                valor_frete=raw_item['valor_frete'],
                valor_seguro=raw_item['valor_seguro'],
                valor_outras_despesas=raw_item['valor_outras_despesas'],
                valor_desconto=raw_item['valor_desconto'],
                valor_iss=raw_item['valor_iss'],
            )
        )

    ctx = ContextoOperacaoDualTax(
        data_operacao=data['data_operacao'],
        direcao=data['direcao'],
        empresa_id=data.get('empresa_id'),
        cenario_id=data.get('cenario_id'),
        regime_emitente=data.get('regime_emitente') or '',
        regime_destinatario=data.get('regime_destinatario') or '',
        uf_origem=data.get('uf_origem') or '',
        uf_destino=data.get('uf_destino') or '',
        municipio_destino_ibge=data.get('municipio_destino_ibge') or '',
        destinatario_contribuinte=data.get('destinatario_contribuinte') or '',
        consumidor_final=data.get('consumidor_final'),
        tipo_operacao=data.get('tipo_operacao') or 'VENDA',
        fornecedor_id=data.get('fornecedor_id'),
        cfop_origem=data.get('cfop_origem') or '',
        itens=itens_objs,
    )
    resultado = simular_operacao_dual_tax_multi_ano(
        base_contexto=ctx,
        datas_comparacao=data['datas_resolvidas'],
    )
    return Response(resultado, status=status.HTTP_200_OK)

