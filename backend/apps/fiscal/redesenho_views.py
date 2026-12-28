"""Redesenho Fiscal Onda 2 — APIs novas do módulo.

Painel fiscal (KPIs úteis + pendências), certificados digitais por
empresa, livros/relatórios (resumo + CSV de documentos do período) e
MDF-e (documento que faltava). Tudo com escopo multiempresa
(empresa/grupo matriz+filiais/consolidado) e RBAC módulo ``fiscal``.
Nada aqui transmite documento à SEFAZ — Bruno emite; o ERP organiza,
confere e registra.
"""

from __future__ import annotations

import csv
import io
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.apuracao_fiscal.models import ApuracaoFiscal
from apps.cadastros.models import Empresa
from apps.contador.services import empresas_do_escopo
from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.core.rbac import RbacPermission

from .cnpj_alfanumerico import (
    chave_acesso_valida,
    formatar_cnpj,
    normalizar_chave_acesso,
)
from .models import (
    CTeHistoricoImportado,
    GuiaDifalFcp,
    Mdfe,
    NFeDestinadaManifestacao,
    NFeEntrada,
    NFeNumeracaoConfiguracao,
    NFeSaida,
)


class _BaseFiscalView(APIView):
    permission_classes = [IsAuthenticated, RbacPermission]
    rbac_modulo = 'fiscal'

    def _empresas(self, request):
        empresas, modo = empresas_do_escopo(request)
        return empresas, modo


def _competencia(request) -> tuple[int, int, date, date]:
    hoje = timezone.localdate()
    try:
        ano = int(request.query_params.get('ano') or hoje.year)
        mes = int(request.query_params.get('mes') or hoje.month)
    except (TypeError, ValueError):
        ano, mes = hoje.year, hoje.month
    if not (2000 <= ano <= 2100 and 1 <= mes <= 12):
        ano, mes = hoje.year, hoje.month
    inicio = date(ano, mes, 1)
    fim = date(ano + (mes == 12), 1 if mes == 12 else mes + 1, 1) - timedelta(days=1)
    return ano, mes, inicio, fim


def _empresa_payload(empresa: Empresa) -> dict:
    return {
        'id': empresa.pk,
        'razao_social': empresa.razao_social,
        'cnpj': formatar_cnpj(empresa.cnpj),
        'uf': empresa.uf,
        'eh_filial': empresa.eh_filial,
        'empresa_pai_id': empresa.empresa_pai_id,
    }


def _certificado_payload(empresa: Empresa, hoje: date) -> dict:
    validade = empresa.certificado_validade
    dias = (validade - hoje).days if validade else None
    if not empresa.certificado_arquivo:
        situacao = 'SEM_CERTIFICADO'
    elif validade is None:
        situacao = 'SEM_VALIDADE'
    elif dias < 0:
        situacao = 'VENCIDO'
    elif dias <= 30:
        situacao = 'VENCENDO'
    else:
        situacao = 'VALIDO'
    return {
        **_empresa_payload(empresa),
        'tem_certificado': bool(empresa.certificado_arquivo),
        'validade': validade.isoformat() if validade else None,
        'dias_para_vencer': dias,
        'situacao': situacao,
        'ambiente': empresa.nfe_ambiente,
    }


class PainelFiscalView(_BaseFiscalView):
    """KPIs e pendências do mês — só número que decide alguma coisa."""

    def get(self, request):
        empresas, modo = self._empresas(request)
        ids = [e.pk for e in empresas]
        ano, mes, inicio, fim = _competencia(request)
        hoje = timezone.localdate()

        saidas = NFeSaida.objects.filter(
            empresa_emitente_id__in=ids, data__range=(inicio, fim),
        )
        autorizadas = saidas.filter(
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
        )
        rejeitadas = saidas.filter(
            Q(status_emissao_sefaz__startswith='REJEITADA')
            | Q(status_emissao_sefaz__startswith='ERRO'),
        )
        rascunhos = NFeSaida.objects.filter(
            empresa_emitente_id__in=ids,
        ).exclude(
            status_emissao_sefaz__in=[
                'AUTORIZADA_PRODUCAO', 'AUTORIZADA_HOMOLOGACAO',
            ],
        ).filter(Q(status__icontains='rascunho') | Q(status_emissao_sefaz=''))

        entradas = NFeEntrada.objects.filter(
            Q(empresa_destinataria_id__in=ids) | Q(empresa_emitente_id__in=ids),
            data__range=(inicio, fim),
        )
        manifestacao_pendente = NFeDestinadaManifestacao.objects.filter(
            empresa_id__in=ids,
            status_manifestacao=NFeDestinadaManifestacao.StatusManifestacao.PENDENTE,
        )
        ctes = CTeHistoricoImportado.objects.filter(
            Q(empresa_tomadora_id__in=ids)
            | Q(empresa_destinataria_id__in=ids)
            | Q(empresa_recebedora_id__in=ids),
            dh_emissao__date__range=(inicio, fim),
            cancelado=False,
        )
        guias_abertas = GuiaDifalFcp.objects.filter(
            nfe_saida__empresa_emitente_id__in=ids,
            status=GuiaDifalFcp.Status.GERADA,
        )
        guias_vencidas = guias_abertas.filter(vencimento__lt=hoje)
        guias_vencendo = guias_abertas.filter(
            vencimento__range=(hoje, hoje + timedelta(days=7)),
        )
        mdfes_abertos = Mdfe.objects.filter(
            empresa_id__in=ids, status=Mdfe.Status.AUTORIZADO,
        )
        certificados = [_certificado_payload(e, hoje) for e in empresas]
        cert_alerta = [
            c for c in certificados
            if c['situacao'] in ('VENCIDO', 'VENCENDO', 'SEM_CERTIFICADO')
        ]
        apuracao = (
            ApuracaoFiscal.objects.filter(
                empresa_id__in=ids, data_inicio__lte=fim, data_fim__gte=inicio,
            )
            .order_by('-data_inicio', '-id')
            .first()
        )
        numeracoes = NFeNumeracaoConfiguracao.objects.filter(
            empresa_id__in=ids, ativo=True,
        ).order_by('empresa_id', 'modelo_documento', 'serie')

        pendencias = []
        if manifestacao_pendente.exists():
            pendencias.append({
                'codigo': 'manifestacao', 'titulo': 'Documentos aguardando manifestação',
                'quantidade': manifestacao_pendente.count(), 'rota': '/central-dfe',
                'severidade': 'alta',
            })
        if guias_vencidas.exists():
            pendencias.append({
                'codigo': 'guias_vencidas', 'titulo': 'Guias DIFAL/FCP vencidas',
                'quantidade': guias_vencidas.count(),
                'valor': str(guias_vencidas.aggregate(v=Sum('valor'))['v'] or Decimal('0')),
                'rota': '/fiscal/guias-difal-fcp', 'severidade': 'alta',
            })
        if rejeitadas.exists():
            pendencias.append({
                'codigo': 'nfe_rejeitadas', 'titulo': 'NF-e rejeitadas/erro no mês',
                'quantidade': rejeitadas.count(), 'rota': '/nfe-saida',
                'severidade': 'alta',
            })
        if cert_alerta:
            pendencias.append({
                'codigo': 'certificados',
                'titulo': 'Certificado digital vencendo, vencido ou ausente',
                'quantidade': len(cert_alerta),
                'rota': '/fiscal/certificados-digitais', 'severidade': 'alta',
            })
        if guias_vencendo.exists():
            pendencias.append({
                'codigo': 'guias_vencendo', 'titulo': 'Guias vencendo em 7 dias',
                'quantidade': guias_vencendo.count(),
                'valor': str(guias_vencendo.aggregate(v=Sum('valor'))['v'] or Decimal('0')),
                'rota': '/fiscal/guias-difal-fcp', 'severidade': 'media',
            })
        if rascunhos.exists():
            pendencias.append({
                'codigo': 'rascunhos', 'titulo': 'NF-e em rascunho',
                'quantidade': rascunhos.count(), 'rota': '/nfe-saida',
                'severidade': 'media',
            })
        if mdfes_abertos.exists():
            pendencias.append({
                'codigo': 'mdfe_abertos', 'titulo': 'Manifestos de transporte sem encerramento',
                'quantidade': mdfes_abertos.count(), 'rota': '/fiscal/mdfe',
                'severidade': 'media',
            })
        if apuracao is None:
            pendencias.append({
                'codigo': 'apuracao', 'titulo': 'Apuração do mês ainda não criada',
                'quantidade': 1, 'rota': '/apuracao-fiscal', 'severidade': 'media',
            })

        return Response({
            'ano': ano, 'mes': mes, 'modo_escopo': modo,
            'empresas': [_empresa_payload(e) for e in empresas],
            'kpis': {
                'nfe_saida_autorizadas': autorizadas.count(),
                'valor_saidas_autorizadas': str(
                    autorizadas.aggregate(v=Sum('valor_total'))['v'] or Decimal('0')
                ),
                'nfe_saida_rejeitadas': rejeitadas.count(),
                'nfe_entrada_mes': entradas.count(),
                'valor_entradas_mes': str(
                    entradas.aggregate(v=Sum('valor_total'))['v'] or Decimal('0')
                ),
                'cte_mes': ctes.count(),
                'valor_frete_cte_mes': str(
                    ctes.aggregate(v=Sum('valor_total_servico'))['v'] or Decimal('0')
                ),
                'dfe_aguardando_manifestacao': manifestacao_pendente.count(),
                'guias_abertas': guias_abertas.count(),
                'valor_guias_abertas': str(
                    guias_abertas.aggregate(v=Sum('valor'))['v'] or Decimal('0')
                ),
                'mdfe_abertos': mdfes_abertos.count(),
                'certificados_em_alerta': len(cert_alerta),
            },
            'pendencias': pendencias,
            'apuracao': (
                {
                    'id': apuracao.pk, 'status': apuracao.status,
                    'data_inicio': apuracao.data_inicio.isoformat(),
                    'data_fim': apuracao.data_fim.isoformat(),
                    'saldo_icms': str(apuracao.saldo_icms),
                }
                if apuracao else None
            ),
            'numeracoes': [
                {
                    'id': n.pk, 'empresa_id': n.empresa_id,
                    'modelo': n.modelo_documento, 'serie': n.serie,
                    'ambiente': n.ambiente, 'tipo_operacao': n.tipo_operacao,
                    'proximo_numero': n.proximo_numero,
                    'ultimo_autorizado': n.ultimo_numero_autorizado,
                }
                for n in numeracoes[:24]
            ],
            'certificados': certificados,
        })


class CertificadosDigitaisView(_BaseFiscalView):
    def get(self, request):
        empresas, modo = self._empresas(request)
        hoje = timezone.localdate()
        itens = [_certificado_payload(e, hoje) for e in empresas]
        return Response({
            'modo_escopo': modo,
            'resumo': {
                'total': len(itens),
                'validos': sum(1 for i in itens if i['situacao'] == 'VALIDO'),
                'vencendo_30d': sum(1 for i in itens if i['situacao'] == 'VENCENDO'),
                'vencidos': sum(1 for i in itens if i['situacao'] == 'VENCIDO'),
                'sem_certificado': sum(
                    1 for i in itens if i['situacao'] == 'SEM_CERTIFICADO'
                ),
            },
            'itens': itens,
        })


class LivrosRelatoriosView(_BaseFiscalView):
    """Livros/relatórios do período: resumo por documento + CSV."""

    def _linhas(self, ids, inicio, fim):
        linhas = []
        for nf in NFeSaida.objects.filter(
            empresa_emitente_id__in=ids, data__range=(inicio, fim),
        ).select_related('empresa_emitente', 'cliente').order_by('data', 'id'):
            linhas.append({
                'tipo': 'NF-e saída', 'empresa': nf.empresa_emitente.razao_social,
                'numero': nf.numero_nfe or nf.numero, 'serie': nf.serie_nfe,
                'data': nf.data.isoformat(),
                'participante': getattr(nf.cliente, 'razao_social', '') or '',
                'chave': nf.chave_acesso, 'valor': str(nf.valor_total),
                'status': nf.status_emissao_sefaz or nf.status,
            })
        for nf in NFeEntrada.objects.filter(
            Q(empresa_destinataria_id__in=ids) | Q(empresa_emitente_id__in=ids),
            data__range=(inicio, fim),
        ).select_related('fornecedor').order_by('data', 'id'):
            linhas.append({
                'tipo': 'NF-e entrada', 'empresa': '',
                'numero': nf.numero_nfe or nf.numero, 'serie': nf.serie_nfe or nf.serie,
                'data': nf.data.isoformat(),
                'participante': getattr(nf.fornecedor, 'razao_social', '') or '',
                'chave': nf.chave_acesso, 'valor': str(nf.valor_total),
                'status': nf.status_emissao_sefaz or nf.status_operacional,
            })
        for cte in CTeHistoricoImportado.objects.filter(
            Q(empresa_tomadora_id__in=ids)
            | Q(empresa_destinataria_id__in=ids)
            | Q(empresa_recebedora_id__in=ids),
            dh_emissao__date__range=(inicio, fim),
        ).order_by('dh_emissao', 'id'):
            linhas.append({
                'tipo': 'CT-e', 'empresa': '', 'numero': cte.numero,
                'serie': cte.serie, 'data': cte.dh_emissao.date().isoformat(),
                'participante': (cte.emit_json or {}).get('xNome', ''),
                'chave': cte.chave_acesso, 'valor': str(cte.valor_total_servico),
                'status': 'cancelado' if cte.cancelado else cte.status_documento,
            })
        for mdfe in Mdfe.objects.filter(
            empresa_id__in=ids, data_emissao__range=(inicio, fim),
        ).select_related('empresa').order_by('data_emissao', 'id'):
            linhas.append({
                'tipo': 'MDF-e', 'empresa': mdfe.empresa.razao_social,
                'numero': mdfe.numero, 'serie': mdfe.serie,
                'data': mdfe.data_emissao.isoformat() if mdfe.data_emissao else '',
                'participante': mdfe.motorista_nome, 'chave': mdfe.chave_acesso,
                'valor': str(mdfe.valor_carga), 'status': mdfe.status,
            })
        return sorted(linhas, key=lambda l: (l['data'], l['tipo'], str(l['numero'])))

    def get(self, request):
        empresas, modo = self._empresas(request)
        ids = [e.pk for e in empresas]
        ano, mes, inicio, fim = _competencia(request)
        linhas = self._linhas(ids, inicio, fim)
        if request.query_params.get('formato') == 'csv':
            buffer = io.StringIO()
            writer = csv.DictWriter(
                buffer,
                fieldnames=[
                    'tipo', 'empresa', 'numero', 'serie', 'data',
                    'participante', 'chave', 'valor', 'status',
                ],
                delimiter=';',
            )
            writer.writeheader()
            writer.writerows(linhas)
            resposta = HttpResponse(
                '﻿' + buffer.getvalue(),
                content_type='text/csv; charset=utf-8',
            )
            resposta['Content-Disposition'] = (
                f'attachment; filename="livro-documentos-{ano}-{mes:02d}.csv"'
            )
            return resposta
        por_tipo = {}
        for linha in linhas:
            item = por_tipo.setdefault(
                linha['tipo'], {'quantidade': 0, 'valor': Decimal('0')},
            )
            item['quantidade'] += 1
            item['valor'] += Decimal(linha['valor'] or '0')
        return Response({
            'ano': ano, 'mes': mes, 'modo_escopo': modo,
            'empresas': [_empresa_payload(e) for e in empresas],
            'resumo': [
                {'tipo': tipo, 'quantidade': v['quantidade'], 'valor': str(v['valor'])}
                for tipo, v in sorted(por_tipo.items())
            ],
            'total_documentos': len(linhas),
            'documentos': linhas[:200],
        })


class MdfeSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    expedicao_resumo = serializers.SerializerMethodField()

    def get_expedicao_resumo(self, mdfe):
        expedicao = mdfe.expedicao
        if not expedicao:
            return None
        return {
            'id': expedicao.pk,
            'codigo': expedicao.codigo,
            'status': expedicao.status,
            'status_label': expedicao.get_status_display(),
            'motorista_nome': expedicao.motorista_nome,
            'placa_veiculo': expedicao.placa_veiculo,
            'rota': f'/expedicao/{expedicao.pk}',
        }

    class Meta:
        model = Mdfe
        fields = [
            'id', 'empresa', 'empresa_nome', 'numero', 'serie', 'chave_acesso',
            'status', 'status_label', 'data_emissao', 'uf_inicio', 'uf_fim',
            'municipio_inicio', 'municipio_fim', 'placa_veiculo',
            'motorista_nome', 'motorista_cpf', 'valor_carga', 'peso_bruto_kg',
            'quantidade_documentos', 'chaves_nfe_vinculadas',
            'chaves_cte_vinculadas', 'protocolo_autorizacao',
            'protocolo_encerramento', 'encerrado_em', 'cancelado_em',
            'motivo_cancelamento', 'observacoes', 'expedicao',
            'expedicao_resumo', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['encerrado_em', 'cancelado_em', 'criado_em', 'atualizado_em']

    def validate_chave_acesso(self, valor):
        chave = normalizar_chave_acesso(valor)
        if chave and not chave_acesso_valida(chave):
            raise serializers.ValidationError(
                'Chave de acesso inválida (44 posições, dígito verificador).'
            )
        return chave

    def _validar_chaves(self, valores, rotulo):
        chaves = []
        for valor in valores or []:
            chave = normalizar_chave_acesso(valor)
            if not chave_acesso_valida(chave):
                raise serializers.ValidationError(
                    f'Chave de {rotulo} inválida: {valor}'
                )
            if chave not in chaves:
                chaves.append(chave)
        return chaves

    def validate_chaves_nfe_vinculadas(self, valores):
        return self._validar_chaves(valores, 'NF-e')

    def validate_chaves_cte_vinculadas(self, valores):
        return self._validar_chaves(valores, 'CT-e')

    def validate(self, attrs):
        empresa = attrs.get('empresa') or getattr(self.instance, 'empresa', None)
        request = self.context.get('request')
        if empresa is not None and request is not None:
            acessiveis = {e.pk for e in empresas_do_escopo(request)[0]}
            # Consolido/grupo: empresa precisa ser acessível ao usuário.
            from apps.core.empresa_escopo import empresas_acessiveis

            acessiveis |= {e.pk for e in empresas_acessiveis(request.user)}
            if empresa.pk not in acessiveis:
                raise serializers.ValidationError(
                    {'empresa': 'Empresa fora do seu acesso.'}
                )
        expedicao = attrs.get('expedicao', getattr(self.instance, 'expedicao', None))
        if expedicao is not None and empresa is not None:
            if expedicao.empresa_id != empresa.pk:
                raise serializers.ValidationError(
                    {'expedicao': 'Expedição de outra empresa.'}
                )
        return attrs


def _texto_xml(raiz, nome):
    for elemento in raiz.iter():
        if elemento.tag.rsplit('}', 1)[-1] == nome and (elemento.text or '').strip():
            return elemento.text.strip()
    return ''


def _chaves_xml(raiz, nome):
    chaves = []
    for elemento in raiz.iter():
        if elemento.tag.rsplit('}', 1)[-1] == nome:
            chave = normalizar_chave_acesso(elemento.text)
            if chave and chave not in chaves:
                chaves.append(chave)
    return chaves


class MdfeViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    queryset = Mdfe.objects.select_related('empresa', 'expedicao').all()
    serializer_class = MdfeSerializer
    rbac_modulo = 'fiscal'
    empresa_campo = 'empresa'

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro:
            qs = qs.filter(status=status_filtro)
        expedicao_id = (params.get('expedicao') or '').strip()
        if expedicao_id.isdigit():
            qs = qs.filter(expedicao_id=int(expedicao_id))
        busca = (params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(numero__icontains=busca)
                | Q(chave_acesso__icontains=normalizar_chave_acesso(busca) or busca)
                | Q(placa_veiculo__icontains=busca)
                | Q(motorista_nome__icontains=busca)
            )
        return qs

    def perform_create(self, serializer):
        serializer.save(criado_por=self.request.user)

    @action(detail=False, methods=['get'])
    def resumo(self, request):
        qs = self.get_queryset()
        por_status = {
            item['status']: item['total']
            for item in qs.values('status').annotate(total=Count('id'))
        }
        return Response({
            'total': qs.count(),
            'autorizados_abertos': por_status.get(Mdfe.Status.AUTORIZADO, 0),
            'rascunhos': por_status.get(Mdfe.Status.RASCUNHO, 0),
            'encerrados': por_status.get(Mdfe.Status.ENCERRADO, 0),
            'cancelados': por_status.get(Mdfe.Status.CANCELADO, 0),
            'valor_carga_aberta': str(
                qs.filter(status=Mdfe.Status.AUTORIZADO)
                .aggregate(v=Sum('valor_carga'))['v'] or Decimal('0')
            ),
        })

    @action(detail=True, methods=['post'])
    def encerrar(self, request, pk=None):
        mdfe = self.get_object()
        if mdfe.status != Mdfe.Status.AUTORIZADO:
            return Response(
                {'detail': 'Só MDF-e autorizado pode ser encerrado.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        mdfe.status = Mdfe.Status.ENCERRADO
        mdfe.encerrado_em = timezone.now()
        mdfe.protocolo_encerramento = str(
            request.data.get('protocolo_encerramento') or ''
        )[:30]
        mdfe.save(update_fields=[
            'status', 'encerrado_em', 'protocolo_encerramento', 'atualizado_em',
        ])
        return Response(MdfeSerializer(mdfe).data)

    @action(detail=True, methods=['post'])
    def cancelar(self, request, pk=None):
        mdfe = self.get_object()
        if mdfe.status == Mdfe.Status.CANCELADO:
            return Response(
                {'detail': 'MDF-e já cancelado.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if mdfe.status == Mdfe.Status.ENCERRADO:
            return Response(
                {'detail': 'MDF-e encerrado não pode ser cancelado.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        motivo = str(request.data.get('motivo') or '').strip()
        if len(motivo) < 15:
            return Response(
                {'detail': 'Informe o motivo do cancelamento (mínimo 15 caracteres).'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        mdfe.status = Mdfe.Status.CANCELADO
        mdfe.cancelado_em = timezone.now()
        mdfe.motivo_cancelamento = motivo[:255]
        mdfe.save(update_fields=[
            'status', 'cancelado_em', 'motivo_cancelamento', 'atualizado_em',
        ])
        return Response(MdfeSerializer(mdfe).data)

    @action(detail=False, methods=['post'], url_path='importar-xml')
    def importar_xml(self, request):
        """Importa XML de MDF-e já autorizado (registro, sem transmissão)."""
        xml = str(request.data.get('xml') or '')
        if not xml.strip():
            return Response(
                {'detail': 'Envie o conteúdo XML do MDF-e.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            raiz = ET.fromstring(xml.encode('utf-8'))
        except ET.ParseError:
            return Response(
                {'detail': 'XML inválido.'}, status=status.HTTP_400_BAD_REQUEST,
            )
        inf_id = ''
        for elemento in raiz.iter():
            if elemento.tag.rsplit('}', 1)[-1] == 'infMDFe':
                inf_id = elemento.attrib.get('Id', '')
                break
        chave = normalizar_chave_acesso(re.sub(r'^MDFe', '', inf_id))
        if not chave_acesso_valida(chave):
            return Response(
                {'detail': 'Chave do MDF-e não encontrada ou inválida no XML.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        empresas, _modo = empresas_do_escopo(request)
        empresa_id = request.data.get('empresa')
        empresa = None
        if empresa_id:
            empresa = next((e for e in empresas if str(e.pk) == str(empresa_id)), None)
        if empresa is None:
            empresa = empresas[0] if empresas else None
        if empresa is None:
            return Response(
                {'detail': 'Nenhuma empresa acessível no contexto.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        existente = Mdfe.objects.filter(empresa=empresa, chave_acesso=chave).first()
        if existente:
            return Response(
                {**MdfeSerializer(existente).data, 'ja_existia': True},
                status=status.HTTP_200_OK,
            )
        dh_emi = _texto_xml(raiz, 'dhEmi')[:10]
        try:
            data_emissao = date.fromisoformat(dh_emi) if dh_emi else None
        except ValueError:
            data_emissao = None
        chaves_nfe = _chaves_xml(raiz, 'chNFe')
        chaves_cte = _chaves_xml(raiz, 'chCTe')
        mdfe = Mdfe.objects.create(
            empresa=empresa,
            numero=_texto_xml(raiz, 'nMDF'),
            serie=_texto_xml(raiz, 'serie'),
            chave_acesso=chave,
            status=Mdfe.Status.AUTORIZADO,
            data_emissao=data_emissao,
            uf_inicio=_texto_xml(raiz, 'UFIni')[:2],
            uf_fim=_texto_xml(raiz, 'UFFim')[:2],
            placa_veiculo=_texto_xml(raiz, 'placa')[:16],
            motorista_nome=_texto_xml(raiz, 'xNome')[:160],
            valor_carga=Decimal(_texto_xml(raiz, 'vCarga') or '0'),
            peso_bruto_kg=Decimal(_texto_xml(raiz, 'qCarga') or '0'),
            quantidade_documentos=len(chaves_nfe) + len(chaves_cte),
            chaves_nfe_vinculadas=chaves_nfe,
            chaves_cte_vinculadas=chaves_cte,
            protocolo_autorizacao=_texto_xml(raiz, 'nProt')[:30],
            xml_importado=xml,
            criado_por=request.user,
        )
        return Response(
            {**MdfeSerializer(mdfe).data, 'ja_existia': False},
            status=status.HTTP_201_CREATED,
        )


class TrilhaFiscalView(_BaseFiscalView):
    """Fase 2: trilha de estados + vínculos clicáveis do documento.

    GET /api/fiscal/trilha/?tipo=entrada|cte|saida|mdfe&id=<id>
    Só leitura, escopo multiempresa, RBAC fiscal. Nada é transmitido.
    """

    def get(self, request):
        from .trilha_fiscal import montar_trilha

        tipo = (request.query_params.get('tipo') or '').strip().lower()
        bruto = (request.query_params.get('id') or '').strip()
        if tipo not in ('entrada', 'cte', 'saida', 'mdfe', 'recebido') or not bruto.isdigit():
            return Response(
                {'detail': 'Informe tipo (entrada, cte, saida ou mdfe) e id.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        empresas, _modo = self._empresas(request)
        trilha = montar_trilha(tipo, int(bruto), [e.pk for e in empresas])
        if trilha is None:
            return Response(
                {'detail': 'Documento não encontrado no seu escopo.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(trilha)
