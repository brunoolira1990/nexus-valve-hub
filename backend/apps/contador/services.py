"""Serviços do módulo Contador: escopo, coleta de documentos,
pacote de fechamento, painel de pendências e checklist padrão.

Regras de documento (o que vai para o contador):
- Só produção/autorizado: homologação, rejeitado e rascunho nunca
  entram no pacote; cancelado vai em pasta separada.
- Documento autorizado sem XML não some em silêncio: vira pendência
  no painel e linha no manifesto do pacote.
- Escopo multiempresa sempre respeitado (empresa, grupo matriz+
  filiais ou consolidado), com RBAC do usuário restrito.
"""

from __future__ import annotations

import calendar
import csv
import hashlib
import io
import re
import zipfile
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from apps.cadastros.models import Empresa
from apps.cadastros.utils import normalizar_cnpj
from apps.core.empresa_escopo import (
    _valor_contexto_bruto,
    empresas_acessiveis,
    ids_grupo_empresa,
    resolver_empresa_ativa,
    resolver_empresa_nexus,
)
from apps.core.rbac import empresas_permitidas_ids, usuario_restrito

ZERO = Decimal('0')
TIPOS_XML = ('nfe_saida', 'nfe_entrada', 'cte', 'nfse')
PASTAS = {
    'nfe_saida': 'xml/nfe-saida',
    'nfe_saida_cancelada': 'xml/nfe-saida-canceladas',
    'nfe_entrada': 'xml/nfe-entrada',
    'nfe_entrada_cancelada': 'xml/nfe-entrada-canceladas',
    'cte': 'xml/cte',
    'cte_cancelado': 'xml/cte-cancelados',
    'nfse': 'xml/nfse',
    'nfse_cancelada': 'xml/nfse-canceladas',
}


class ContadorError(Exception):
    pass


# ---------------------------------------------------------------------------
# Escopo / competência
# ---------------------------------------------------------------------------

def empresas_do_escopo(request) -> tuple[list[Empresa], str]:
    """Empresas do contexto: uma, grupo (matriz+filiais) ou consolidado.

    Sem contexto: empresa ativa padrão (Nexus) para admin/legado;
    usuário restrito sem contexto soma só as permitidas.
    """
    bruto = _valor_contexto_bruto(request)
    acessiveis = empresas_acessiveis(request.user)
    if bruto:
        if bruto.lower() in ('todas', 'todos', 'consolidado', 'all', '*'):
            return acessiveis, 'consolidado'
        if bruto.lower().startswith('grupo:'):
            resto = bruto.split(':', 1)[1].strip()
            if resto.isdigit():
                ids = ids_grupo_empresa(int(resto))
                permitidas = empresas_permitidas_ids(request.user)
                if permitidas is not None:
                    ids = [i for i in ids if i in permitidas]
                empresas = [e for e in acessiveis if e.pk in ids]
                return empresas, 'grupo'
        if bruto.isdigit():
            alvo = [e for e in acessiveis if e.pk == int(bruto)]
            return alvo, 'empresa'
    if usuario_restrito(request.user):
        return acessiveis, 'consolidado' if len(acessiveis) != 1 else 'empresa'
    ativa = resolver_empresa_ativa(request, request.user)
    return ([ativa] if ativa else acessiveis[:1]), 'empresa'


def parse_competencia(request, dados=None) -> tuple[int, int]:
    dados = dados or {}
    params = getattr(request, 'query_params', {}) or {}
    hoje = timezone.localdate()
    try:
        ano = int(dados.get('ano') or params.get('ano') or hoje.year)
        mes = int(dados.get('mes') or params.get('mes') or hoje.month)
    except (TypeError, ValueError) as exc:
        raise ContadorError('Competência inválida: informe ano e mês.') from exc
    if not (2000 <= ano <= 2100 and 1 <= mes <= 12):
        raise ContadorError('Competência inválida: informe ano e mês.')
    return ano, mes


def periodo_competencia(ano: int, mes: int) -> tuple[date, date]:
    ultimo = calendar.monthrange(ano, mes)[1]
    return date(ano, mes, 1), date(ano, mes, ultimo)


def mascarar_cnpj(cnpj: str) -> str:
    limpo = normalizar_cnpj(cnpj or '')
    if len(limpo) != 14:
        return cnpj or '—'
    return f'{limpo[:2]}.***.***/{limpo[8:12]}-{limpo[12:]}'


def empresa_payload(empresa: Empresa) -> dict:
    return {
        'id': empresa.pk,
        'razao_social': empresa.razao_social,
        'nome_fantasia': empresa.nome_fantasia,
        'cnpj_mascarado': mascarar_cnpj(empresa.cnpj),
        'sufixo_cnpj': empresa.sufixo_cnpj,
        'eh_matriz': empresa.eh_matriz,
        'eh_filial': empresa.eh_filial,
        'empresa_pai_id': empresa.empresa_pai_id,
        'uf': empresa.uf,
        'regime_tributario': empresa.regime_tributario,
        'certificado_validade': (
            empresa.certificado_validade.isoformat()
            if empresa.certificado_validade else None
        ),
    }


def _slug_empresa(empresa: Empresa) -> str:
    base = re.sub(r'[^A-Za-z0-9]+', '-', empresa.razao_social or '').strip('-')
    sufixo = empresa.sufixo_cnpj or str(empresa.pk)
    return f'{base[:40]}-{sufixo}' if base else f'empresa-{empresa.pk}'


# ---------------------------------------------------------------------------
# Coleta de documentos
# ---------------------------------------------------------------------------

def _doc(empresa, tipo, nome, conteudo, *, chave='', numero='', data=None,
         valor=None, status=''):
    if isinstance(conteudo, str):
        conteudo = conteudo.encode('utf-8')
    return {
        'empresa': empresa, 'tipo': tipo, 'pasta': PASTAS[tipo],
        'nome': nome, 'conteudo': conteudo, 'chave': chave or '',
        'numero': str(numero or ''), 'data': data,
        'valor': valor, 'status': status or '',
    }


def _faltante(empresa, tipo, numero, motivo, *, data=None, valor=None):
    return {
        'empresa': empresa, 'tipo': tipo, 'numero': str(numero or ''),
        'motivo': motivo, 'data': data, 'valor': valor,
    }


def _nome_xml(chave, prefixo, pk):
    base = re.sub(r'[^A-Za-z0-9_-]+', '-', (chave or '').strip()) or f'{prefixo}-{pk}'
    return f'{base}.xml'


def _xml_saida(nf) -> str:
    xml = (nf.xml_autorizado or '').strip()
    if xml:
        return xml
    try:
        from apps.fiscal.nfe_integracao.danfe_xml_autorizado import (
            resolver_xml_autorizado_danfe,
        )

        return (resolver_xml_autorizado_danfe(nf, persistir=False) or '').strip()
    except Exception:
        return ''


def coletar_documentos(empresas, inicio: date, fim: date, tipos=None):
    """Documentos fiscais do período + faltantes (autorizado sem XML)."""
    from apps.fiscal.models import (
        CTeHistoricoImportado,
        NFeEntrada,
        NFeEntradaHistoricaImportada,
        NFeSaida,
        NFeSaidaHistoricaImportada,
    )
    from apps.fiscal.nfe_entrada_data_entrada import (
        filtrar_entrada_historica_por_competencia,
    )

    tipos = set(tipos or TIPOS_XML)
    ids = [e.pk for e in empresas]
    por_id = {e.pk: e for e in empresas}
    padrao = resolver_empresa_nexus()
    padrao_id = padrao.pk if padrao else None
    documentos: list[dict] = []
    faltantes: list[dict] = []

    def empresa_de(empresa_id):
        if empresa_id in por_id:
            return por_id[empresa_id]
        if empresa_id is None and padrao_id in por_id:
            return por_id[padrao_id]
        return None

    if 'nfe_saida' in tipos:
        qs = NFeSaida.objects.filter(
            data__gte=inicio, data__lte=fim,
        ).filter(
            Q(empresa_emitente_id__in=ids)
            | Q(empresa_emitente__isnull=True)
        )
        for nf in qs.iterator(chunk_size=200):
            empresa = empresa_de(nf.empresa_emitente_id)
            if empresa is None:
                continue
            cancelada = (
                nf.status_emissao_sefaz == 'CANCELADA_PRODUCAO'
                or nf.cancelada_em is not None
                and nf.status_emissao_sefaz == 'AUTORIZADA_PRODUCAO'
            )
            if nf.status_emissao_sefaz != 'AUTORIZADA_PRODUCAO' and not cancelada:
                continue
            xml = _xml_saida(nf)
            tipo = 'nfe_saida_cancelada' if cancelada else 'nfe_saida'
            if not xml:
                faltantes.append(_faltante(
                    empresa, tipo, nf.numero_nfe or nf.numero,
                    'NF-e autorizada sem XML armazenado',
                    data=nf.data, valor=nf.valor_total,
                ))
                continue
            documentos.append(_doc(
                empresa, tipo,
                _nome_xml(nf.chave_acesso, 'NFE-SAIDA', nf.pk), xml,
                chave=nf.chave_acesso, numero=nf.numero_nfe or nf.numero,
                data=nf.data, valor=nf.valor_total,
                status=nf.status_emissao_sefaz,
            ))
        # Histórica de saída não guarda XML: conta como faltante agrupado.
        tz = timezone.get_current_timezone()
        ini_dt = timezone.make_aware(datetime.combine(inicio, time.min), tz)
        fim_dt = timezone.make_aware(datetime.combine(fim, time.max), tz)
        hist = NFeSaidaHistoricaImportada.objects.filter(
            empresa_emitente_id__in=ids,
            dh_emissao__gte=ini_dt, dh_emissao__lte=fim_dt,
        ).exclude(tp_amb='2')
        for doc in hist.iterator(chunk_size=200):
            empresa = por_id.get(doc.empresa_emitente_id)
            if empresa is None:
                continue
            faltantes.append(_faltante(
                empresa,
                'nfe_saida_cancelada' if doc.cancelada else 'nfe_saida',
                doc.numero,
                'NF-e histórica importada sem XML armazenado',
                data=doc.dh_emissao.date() if doc.dh_emissao else None,
                valor=doc.valor_total_nf,
            ))

    if 'nfe_entrada' in tipos:
        qs = NFeEntrada.objects.filter(
            data__gte=inicio, data__lte=fim,
            empresa_destinataria_id__in=ids,
        )
        for nf in qs.iterator(chunk_size=200):
            empresa = por_id.get(nf.empresa_destinataria_id)
            if empresa is None:
                continue
            status = nf.status_operacional or ''
            if status in (
                'REJEITADA', 'ERRO_TRANSMISSAO',
                'AUTORIZADA_HOMOLOGACAO', 'PRONTA_HOMOLOGACAO',
                'INUTILIZADA_HOMOLOGACAO', 'CANCELADA_HOMOLOGACAO',
            ):
                continue
            cancelada = status == 'CANCELADA_PRODUCAO'
            xml = (nf.xml_importado or nf.xml_autorizado or '').strip()
            tipo = 'nfe_entrada_cancelada' if cancelada else 'nfe_entrada'
            if not xml:
                if nf.chave_acesso or status == 'AUTORIZADA_PRODUCAO':
                    faltantes.append(_faltante(
                        empresa, tipo, nf.numero,
                        'NF-e de entrada sem XML armazenado',
                        data=nf.data, valor=nf.valor_total,
                    ))
                continue
            documentos.append(_doc(
                empresa, tipo,
                _nome_xml(nf.chave_acesso, 'NFE-ENTRADA', nf.pk), xml,
                chave=nf.chave_acesso, numero=nf.numero,
                data=nf.data, valor=nf.valor_total, status=status,
            ))
        hist = filtrar_entrada_historica_por_competencia(
            NFeEntradaHistoricaImportada.objects.filter(
                empresa_destinataria_id__in=ids,
            ).exclude(tp_amb='2'),
            inicio, fim,
        )
        for doc in hist.iterator(chunk_size=200):
            empresa = por_id.get(doc.empresa_destinataria_id)
            if empresa is None:
                continue
            xml = (doc.xml_conteudo or '').strip()
            if not xml:
                faltantes.append(_faltante(
                    empresa, 'nfe_entrada', doc.numero,
                    'NF-e de entrada histórica sem XML armazenado',
                    data=doc.dh_emissao.date() if doc.dh_emissao else None,
                    valor=doc.valor_total_nf,
                ))
                continue
            documentos.append(_doc(
                empresa, 'nfe_entrada',
                _nome_xml(doc.chave_acesso, 'NFE-ENTRADA', doc.pk), xml,
                chave=doc.chave_acesso, numero=doc.numero,
                data=doc.dh_emissao.date() if doc.dh_emissao else None,
                valor=doc.valor_total_nf,
                status=f'cStat {doc.cstat}' if doc.cstat else 'importada',
            ))

    if 'cte' in tipos:
        tz = timezone.get_current_timezone()
        ini_dt = timezone.make_aware(datetime.combine(inicio, time.min), tz)
        fim_dt = timezone.make_aware(datetime.combine(fim, time.max), tz)
        qs = CTeHistoricoImportado.objects.filter(
            empresa_tomadora_id__in=ids,
            dh_emissao__gte=ini_dt, dh_emissao__lte=fim_dt,
        ).exclude(tp_amb='2')
        for cte in qs.iterator(chunk_size=200):
            empresa = por_id.get(cte.empresa_tomadora_id)
            if empresa is None:
                continue
            tipo = 'cte_cancelado' if cte.cancelado else 'cte'
            xml = (cte.xml_conteudo or '').strip()
            if not xml:
                faltantes.append(_faltante(
                    empresa, tipo, cte.numero,
                    'CT-e sem XML armazenado',
                    data=cte.dh_emissao.date() if cte.dh_emissao else None,
                    valor=cte.valor_total_servico,
                ))
                continue
            documentos.append(_doc(
                empresa, tipo,
                _nome_xml(cte.chave_acesso, 'CTE', cte.pk), xml,
                chave=cte.chave_acesso, numero=cte.numero,
                data=cte.dh_emissao.date() if cte.dh_emissao else None,
                valor=cte.valor_total_servico, status=cte.status_documento,
            ))

    if 'nfse' in tipos:
        from apps.representacao.models import NfseComissao

        qs = NfseComissao.objects.filter(
            empresa_id__in=ids,
            competencia__gte=inicio, competencia__lte=fim,
            status__in=('AUTORIZADA', 'CANCELADA', 'SUBSTITUIDA'),
        ).select_related('arquivo_xml_autorizado', 'arquivo_xml_cancelamento')
        for nfse in qs.iterator(chunk_size=100):
            empresa = por_id.get(nfse.empresa_id)
            if empresa is None:
                continue
            cancelada = nfse.status == 'CANCELADA'
            arquivo = (
                nfse.arquivo_xml_cancelamento if cancelada
                else nfse.arquivo_xml_autorizado
            )
            tipo = 'nfse_cancelada' if cancelada else 'nfse'
            if arquivo is None or not arquivo.conteudo_bytes:
                faltantes.append(_faltante(
                    empresa, tipo, nfse.numero_nfse or nfse.numero_rps,
                    'NFS-e autorizada sem XML custodiado',
                    data=nfse.competencia, valor=nfse.valor_servicos,
                ))
                continue
            documentos.append(_doc(
                empresa, tipo,
                _nome_xml(
                    nfse.chave_nfse_nacional or arquivo.chave_documento,
                    'NFSE', nfse.pk,
                ),
                bytes(arquivo.conteudo_bytes),
                chave=nfse.chave_nfse_nacional or arquivo.chave_documento,
                numero=nfse.numero_nfse or nfse.numero_rps,
                data=nfse.competencia, valor=nfse.valor_servicos,
                status=nfse.status,
            ))

    # Deduplica por empresa+tipo+chave (operacional x histórica).
    vistos = set()
    unicos = []
    for doc in documentos:
        chave = (doc['empresa'].pk, doc['tipo'], doc['chave'] or doc['nome'])
        if chave in vistos:
            continue
        vistos.add(chave)
        unicos.append(doc)
    return unicos, faltantes


def resumo_documentos(documentos, faltantes, empresas):
    resumo = {}
    for empresa in empresas:
        docs = [d for d in documentos if d['empresa'].pk == empresa.pk]
        falta = [f for f in faltantes if f['empresa'].pk == empresa.pk]
        por_tipo = {}
        for tipo in list(TIPOS_XML) + [
            'nfe_saida_cancelada', 'nfe_entrada_cancelada',
            'cte_cancelado', 'nfse_cancelada',
        ]:
            qtd = len([d for d in docs if d['tipo'] == tipo])
            sem_xml = len([f for f in falta if f['tipo'] == tipo])
            if qtd or sem_xml:
                por_tipo[tipo] = {'arquivos': qtd, 'sem_xml': sem_xml}
        resumo[empresa.pk] = {
            'empresa': empresa_payload(empresa),
            'total_arquivos': len(docs),
            'sem_xml': len(falta),
            'valor_total': str(sum(
                (d['valor'] or ZERO for d in docs
                 if not d['tipo'].endswith('cancelada')
                 and not d['tipo'].endswith('cancelado')),
                ZERO,
            )),
            'por_tipo': por_tipo,
        }
    return resumo


# ---------------------------------------------------------------------------
# Checklist padrão
# ---------------------------------------------------------------------------

CHECKLIST_PADRAO = [
    ('xml-saida', 'XMLs de NF-e de saída conferidos',
     'Autorizadas em produção do mês, com canceladas separadas.',
     'DOCUMENTOS', 'INTERNO', 5),
    ('xml-entrada', 'XMLs de NF-e de entrada conferidos',
     'Entradas do mês com XML; manifestação DF-e em dia.',
     'DOCUMENTOS', 'INTERNO', 5),
    ('cte-nfse', 'CT-e e NFS-e do mês conferidos',
     'CT-e tomados e NFS-e emitidas com XML custodiado.',
     'DOCUMENTOS', 'INTERNO', 5),
    ('guias', 'Guias DIFAL/FCP emitidas e pagas',
     'Guias do mês com PDF e comprovante anexados.',
     'FISCAL', 'INTERNO', 10),
    ('apuracao', 'Apuração fiscal fechada',
     'ICMS/IPI/PIS/COFINS apurados e fechados na competência.',
     'FISCAL', 'CONTADOR', 15),
    ('lancamentos', 'Lançamentos contábeis postados',
     'Automáticos gerados e rascunhos resolvidos.',
     'CONTABIL', 'CONTADOR', 15),
    ('periodo-contabil', 'Período contábil fechado',
     'Fechar o mês no Contábil após a conferência.',
     'CONTABIL', 'CONTADOR', 20),
    ('sped', 'Obrigações SPED geradas e validadas',
     'EFD/ECD/Reinf no controle do Contábil (transmissão é do contador).',
     'FISCAL', 'CONTADOR', 20),
    ('financeiro', 'Financeiro conciliado',
     'Baixas do mês conferidas; títulos vencidos tratados.',
     'FINANCEIRO', 'INTERNO', 10),
    ('pacote', 'Pacote de fechamento enviado ao contador',
     'Baixar o pacote do mês e registrar o envio no histórico.',
     'ENTREGA', 'INTERNO', 7),
]


def garantir_checklist(empresa, ano, mes):
    """Seed idempotente do checklist da competência (não sobrescreve)."""
    from .models import ItemChecklistContador

    _ini, fim = periodo_competencia(ano, mes)
    itens = []
    for codigo, titulo, descricao, categoria, responsavel, dia in CHECKLIST_PADRAO:
        prazo = fim + timedelta(days=dia)
        item, _criado = ItemChecklistContador.objects.get_or_create(
            empresa=empresa, ano=ano, mes=mes, codigo=codigo,
            defaults={
                'titulo': titulo, 'descricao': descricao,
                'categoria': categoria, 'responsavel': responsavel,
                'prazo': prazo,
            },
        )
        itens.append(item)
    return itens


# ---------------------------------------------------------------------------
# Painel de pendências
# ---------------------------------------------------------------------------

def _pendencia(empresa, tipo, titulo, detalhe, severidade='alerta', rota=None):
    return {
        'empresa_id': empresa.pk,
        'empresa_nome': empresa.razao_social,
        'tipo': tipo, 'titulo': titulo, 'detalhe': detalhe,
        'severidade': severidade, 'rota': rota,
    }


def montar_painel(request, empresas, modo, ano, mes) -> dict:
    from apps.apuracao_fiscal.models import ApuracaoFiscal
    from apps.contabil.models import (
        LancamentoContabil,
        ObrigacaoSped,
        PeriodoContabil,
    )
    from apps.fiscal.models import GuiaDifalFcp, NFeDestinadaManifestacao

    from .models import ItemChecklistContador, RegistroContador

    inicio, fim = periodo_competencia(ano, mes)
    hoje = timezone.localdate()
    documentos, faltantes = coletar_documentos(empresas, inicio, fim)
    resumo_docs = resumo_documentos(documentos, faltantes, empresas)

    pendencias = []
    empresas_payload = []
    total_checklist = concluidos_checklist = 0

    for empresa in empresas:
        itens = garantir_checklist(empresa, ano, mes)
        total_checklist += len(itens)
        concluidos_checklist += len([
            i for i in itens if i.status in ('CONCLUIDO', 'NAO_APLICAVEL')
        ])
        for item in itens:
            if item.status in ('CONCLUIDO', 'NAO_APLICAVEL'):
                continue
            if item.prazo and item.prazo < hoje:
                pendencias.append(_pendencia(
                    empresa, 'CHECKLIST_VENCIDO',
                    f'Checklist vencido: {item.titulo}',
                    f'Prazo {item.prazo:%d/%m/%Y} · {item.get_responsavel_display()}',
                    'erro', '/contador/checklist',
                ))

        sem_xml = resumo_docs[empresa.pk]['sem_xml']
        if sem_xml:
            pendencias.append(_pendencia(
                empresa, 'SEM_XML',
                f'{sem_xml} documento(s) autorizado(s) sem XML',
                'Não entram no pacote até o XML ser armazenado.',
                'erro', '/contador/pacote-fechamento',
            ))

        guias = GuiaDifalFcp.objects.filter(
            nfe_saida__empresa_emitente=empresa,
            status='GERADA',
        ).filter(Q(vencimento__lte=fim + timedelta(days=31)))
        guias_vencidas = guias.filter(vencimento__lt=hoje).count()
        if guias_vencidas:
            pendencias.append(_pendencia(
                empresa, 'GUIA_VENCIDA',
                f'{guias_vencidas} guia(s) DIFAL/FCP vencida(s) sem pagamento',
                'Confira emissão no portal e baixa do pagamento.',
                'erro', '/fiscal/guias-difal-fcp',
            ))
        elif guias.exists():
            pendencias.append(_pendencia(
                empresa, 'GUIA_ABERTA',
                f'{guias.count()} guia(s) DIFAL/FCP aguardando pagamento',
                'Guias geradas ainda não pagas.',
                'alerta', '/fiscal/guias-difal-fcp',
            ))

        apuracao = ApuracaoFiscal.objects.filter(
            empresa=empresa, data_inicio__lte=fim, data_fim__gte=inicio,
        ).order_by('-data_fim', '-id').first()
        if apuracao is None:
            if fim < hoje:
                pendencias.append(_pendencia(
                    empresa, 'APURACAO_AUSENTE',
                    'Sem apuração fiscal na competência',
                    'Gere e feche a apuração do mês.',
                    'alerta', '/apuracao-fiscal',
                ))
        elif str(apuracao.status).upper() not in ('FECHADA', 'FECHADO'):
            pendencias.append(_pendencia(
                empresa, 'APURACAO_ABERTA',
                f'Apuração fiscal não fechada ({apuracao.status})',
                'Feche a apuração antes de entregar ao contador.',
                'alerta', '/apuracao-fiscal',
            ))

        rascunhos = LancamentoContabil.objects.filter(
            empresa=empresa, data__gte=inicio, data__lte=fim,
            status='RASCUNHO',
        ).count()
        if rascunhos:
            pendencias.append(_pendencia(
                empresa, 'LANCAMENTO_RASCUNHO',
                f'{rascunhos} lançamento(s) contábil(is) em rascunho',
                'Poste ou exclua antes de fechar o período.',
                'alerta', '/contabil/lancamentos',
            ))

        periodo = PeriodoContabil.objects.filter(
            empresa=empresa, ano=ano, mes=mes,
        ).first()
        if fim < hoje and (periodo is None or periodo.status != 'FECHADO'):
            pendencias.append(_pendencia(
                empresa, 'PERIODO_ABERTO',
                'Período contábil ainda aberto',
                'Feche o mês no Contábil após a conferência.',
                'alerta', '/contabil/painel',
            ))

        obrigacoes = ObrigacaoSped.objects.filter(
            empresa=empresa, ano=ano, mes=mes,
        )
        if fim < hoje and not obrigacoes.exists():
            pendencias.append(_pendencia(
                empresa, 'SPED_NAO_CADASTRADO',
                'Obrigações SPED da competência não cadastradas',
                'Cadastre no Contábil > SPED para controlar prazos.',
                'alerta', '/contabil/sped',
            ))
        for obrigacao in obrigacoes.exclude(status='ENTREGUE'):
            vencida = bool(obrigacao.prazo and obrigacao.prazo < hoje)
            pendencias.append(_pendencia(
                empresa,
                'SPED_VENCIDO' if vencida else 'SPED_PENDENTE',
                f'{obrigacao.get_tipo_display()} {obrigacao.competencia} '
                f'({obrigacao.get_status_display()})',
                f'Prazo {obrigacao.prazo:%d/%m/%Y}' if obrigacao.prazo else 'Sem prazo',
                'erro' if vencida else 'alerta', '/contabil/sped',
            ))

        manifestacao = NFeDestinadaManifestacao.objects.filter(
            empresa=empresa, status_manifestacao='PENDENTE',
            dh_emissao__gte=timezone.make_aware(
                datetime.combine(inicio, time.min),
                timezone.get_current_timezone(),
            ),
            dh_emissao__lte=timezone.make_aware(
                datetime.combine(fim, time.max),
                timezone.get_current_timezone(),
            ),
        ).count()
        if manifestacao:
            pendencias.append(_pendencia(
                empresa, 'MANIFESTACAO',
                f'{manifestacao} NF-e destinada(s) sem manifestação',
                'Manifeste na Central DF-e para baixar o XML completo.',
                'alerta', '/fiscal/central-dfe',
            ))

        if empresa.certificado_validade:
            dias = (empresa.certificado_validade - hoje).days
            if dias < 0:
                pendencias.append(_pendencia(
                    empresa, 'CERTIFICADO_VENCIDO',
                    f'Certificado A1 vencido há {-dias} dia(s)',
                    'Emissão de NF-e fica bloqueada.',
                    'erro', f'/empresas/{empresa.pk}/editar',
                ))
            elif dias <= 30:
                pendencias.append(_pendencia(
                    empresa, 'CERTIFICADO_VENCENDO',
                    f'Certificado A1 vence em {dias} dia(s)',
                    f'Validade {empresa.certificado_validade:%d/%m/%Y}.',
                    'alerta', f'/empresas/{empresa.pk}/editar',
                ))

        payload = empresa_payload(empresa)
        payload['documentos'] = resumo_docs[empresa.pk]
        payload['checklist'] = {
            'total': len(itens),
            'concluidos': len([
                i for i in itens if i.status in ('CONCLUIDO', 'NAO_APLICAVEL')
            ]),
        }
        payload['apuracao_status'] = apuracao.status if apuracao else None
        payload['periodo_contabil'] = periodo.status if periodo else 'ABERTO'
        empresas_payload.append(payload)

    ids = [e.pk for e in empresas]
    ultimos = RegistroContador.objects.filter(
        Q(empresa_id__in=ids) | Q(empresas_ids__overlap=ids)
        if ids else Q(pk__in=[]),
    ).select_related('empresa', 'usuario')[:5] if ids else []

    erros = len([p for p in pendencias if p['severidade'] == 'erro'])
    return {
        'competencia': f'{ano:04d}-{mes:02d}',
        'ano': ano, 'mes': mes, 'modo_escopo': modo,
        'empresas': empresas_payload,
        'kpis': {
            'empresas': len(empresas),
            'documentos': len(documentos),
            'sem_xml': len(faltantes),
            'pendencias': len(pendencias),
            'pendencias_criticas': erros,
            'checklist_total': total_checklist,
            'checklist_concluidos': concluidos_checklist,
            'valor_documentos': str(sum(
                (d['valor'] or ZERO for d in documentos
                 if not d['tipo'].endswith(('cancelada', 'cancelado'))),
                ZERO,
            )),
        },
        'pendencias': pendencias,
        'ultimos_registros': [registro_payload(r) for r in ultimos],
    }


def registro_payload(registro) -> dict:
    return {
        'id': registro.pk,
        'tipo': registro.tipo,
        'tipo_label': registro.get_tipo_display(),
        'canal': registro.canal,
        'canal_label': registro.get_canal_display(),
        'empresa_id': registro.empresa_id,
        'empresa_nome': (
            registro.empresa.razao_social if registro.empresa_id else 'Consolidado'
        ),
        'empresas_ids': registro.empresas_ids,
        'competencia': registro.competencia,
        'periodo_inicio': (
            registro.periodo_inicio.isoformat() if registro.periodo_inicio else None
        ),
        'periodo_fim': (
            registro.periodo_fim.isoformat() if registro.periodo_fim else None
        ),
        'nome_arquivo': registro.nome_arquivo,
        'tamanho_bytes': registro.tamanho_bytes,
        'total_arquivos': registro.total_arquivos,
        'sha256': registro.sha256,
        'destinatario': registro.destinatario,
        'observacao': registro.observacao,
        'usuario_nome': (
            (registro.usuario.get_full_name() or registro.usuario.username)
            if registro.usuario_id else ''
        ),
        'criado_em': registro.criado_em.isoformat() if registro.criado_em else None,
    }


def registrar_download(request, empresas, *, tipo, nome_arquivo, conteudo,
                       total_arquivos, ano=None, mes=None,
                       periodo_inicio=None, periodo_fim=None, filtros=None):
    from .models import RegistroContador

    return RegistroContador.objects.create(
        empresa=empresas[0] if len(empresas) == 1 else None,
        empresas_ids=[e.pk for e in empresas],
        tipo=tipo, canal='DOWNLOAD',
        ano=ano, mes=mes,
        periodo_inicio=periodo_inicio, periodo_fim=periodo_fim,
        nome_arquivo=nome_arquivo,
        tamanho_bytes=len(conteudo),
        total_arquivos=total_arquivos,
        sha256=hashlib.sha256(conteudo).hexdigest(),
        filtros_json=filtros or {},
        usuario=request.user if request.user.is_authenticated else None,
    )


# ---------------------------------------------------------------------------
# Pacote de fechamento / exportação XML
# ---------------------------------------------------------------------------

def _csv_bytes(linhas: list[list]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=';')
    writer.writerows(linhas)
    return buffer.getvalue().encode('utf-8-sig')


def _arquivos_relatorios(empresas, ano, mes, documentos, faltantes):
    """CSV de conferência do pacote (documentos, apuração, contábil)."""
    from apps.apuracao_fiscal.models import ApuracaoFiscal
    from apps.contabil.contabil_onda2 import montar_balancete, montar_dre
    from apps.contabil.models import ObrigacaoSped
    from apps.financeiro.models import TituloFinanceiro
    from apps.fiscal.models import GuiaDifalFcp

    from .models import ItemChecklistContador

    inicio, fim = periodo_competencia(ano, mes)
    arquivos = []

    linhas = [[
        'empresa', 'cnpj_mascarado', 'tipo', 'numero', 'chave', 'data',
        'valor', 'status', 'arquivo',
    ]]
    for doc in documentos:
        linhas.append([
            doc['empresa'].razao_social, mascarar_cnpj(doc['empresa'].cnpj),
            doc['tipo'], doc['numero'], doc['chave'],
            doc['data'].isoformat() if doc['data'] else '',
            str(doc['valor'] or ''), doc['status'],
            f"{doc['pasta']}/{doc['nome']}",
        ])
    for falta in faltantes:
        linhas.append([
            falta['empresa'].razao_social,
            mascarar_cnpj(falta['empresa'].cnpj),
            falta['tipo'], falta['numero'], '',
            falta['data'].isoformat() if falta['data'] else '',
            str(falta['valor'] or ''), falta['motivo'], '',
        ])
    arquivos.append(('relatorios/documentos.csv', _csv_bytes(linhas)))

    for empresa in empresas:
        slug = _slug_empresa(empresa)
        apuracoes = ApuracaoFiscal.objects.filter(
            empresa=empresa, data_inicio__lte=fim, data_fim__gte=inicio,
        ).order_by('-data_fim', '-id')
        linhas = [[
            'empresa', 'inicio', 'fim', 'status', 'entradas', 'saidas',
            'icms_debito', 'icms_credito', 'saldo_icms', 'difal',
            'ipi_debito', 'ipi_credito', 'pis_debito', 'pis_credito',
            'cofins_debito', 'cofins_credito',
        ]]
        for ap in apuracoes:
            linhas.append([
                empresa.razao_social, ap.data_inicio, ap.data_fim, ap.status,
                ap.valor_entradas, ap.valor_saidas, ap.icms_debito,
                ap.icms_credito, ap.saldo_icms, ap.difal_valor,
                ap.ipi_debito, ap.ipi_credito, ap.pis_debito, ap.pis_credito,
                ap.cofins_debito, ap.cofins_credito,
            ])
        arquivos.append((
            f'{slug}/relatorios/apuracao-fiscal.csv', _csv_bytes(linhas),
        ))

        try:
            balancete = montar_balancete(empresa_id=empresa.pk, ano=ano, mes=mes)
            linhas = [['codigo', 'conta', 'saldo_anterior', 'debitos',
                       'creditos', 'saldo_atual']]
            for linha in balancete.get('linhas', balancete.get('contas', [])):
                linhas.append([
                    linha.get('codigo', ''), linha.get('nome', ''),
                    linha.get('saldo_anterior', ''), linha.get('debitos', ''),
                    linha.get('creditos', ''), linha.get('saldo_atual', ''),
                ])
            arquivos.append((
                f'{slug}/relatorios/balancete.csv', _csv_bytes(linhas),
            ))
            dre = montar_dre(empresa_id=empresa.pk, ano=ano, mes=mes)
            linhas = [['grupo', 'codigo', 'conta', 'valor']]
            for grupo in ('receitas', 'custos_despesas'):
                for linha in dre.get(grupo, []):
                    linhas.append([grupo, linha.get('codigo', ''),
                                   linha.get('nome', ''), linha.get('valor', '')])
            linhas.append(['total_receitas', '', '', dre.get('total_receitas', '')])
            linhas.append(['total_custos_despesas', '', '',
                           dre.get('total_custos_despesas', '')])
            linhas.append(['resultado', '', '', dre.get('resultado', '')])
            arquivos.append((f'{slug}/relatorios/dre.csv', _csv_bytes(linhas)))
        except Exception:
            pass

        guias = GuiaDifalFcp.objects.filter(
            nfe_saida__empresa_emitente=empresa,
        ).filter(
            Q(nfe_saida__data__gte=inicio, nfe_saida__data__lte=fim)
            | Q(vencimento__gte=inicio, vencimento__lte=fim)
        ).exclude(status='CANCELADA').select_related('nfe_saida')
        linhas = [[
            'tipo', 'uf', 'nfe', 'valor', 'vencimento', 'status',
            'numero_guia', 'linha_digitavel', 'paga_em', 'valor_pago',
        ]]
        for guia in guias:
            linhas.append([
                guia.tipo, guia.uf_destino,
                guia.nfe_saida.numero_nfe or guia.nfe_saida.numero,
                guia.valor, guia.vencimento, guia.status,
                guia.numero_guia, guia.linha_digitavel,
                guia.paga_em or '', guia.valor_pago or '',
            ])
            for campo, rotulo in (
                ('pdf_guia', 'guia'), ('comprovante_pagamento', 'comprovante'),
            ):
                arquivo = getattr(guia, campo)
                if arquivo:
                    try:
                        arquivo.open('rb')
                        conteudo = arquivo.read()
                        arquivo.close()
                    except Exception:
                        continue
                    nome = re.sub(
                        r'[^A-Za-z0-9_.-]+', '-',
                        arquivo.name.rsplit('/', 1)[-1],
                    )
                    arquivos.append((
                        f'{slug}/guias/{rotulo}-{guia.tipo}-{guia.uf_destino}-{nome}',
                        conteudo,
                    ))
        arquivos.append((f'{slug}/relatorios/guias-difal-fcp.csv', _csv_bytes(linhas)))

        titulos = TituloFinanceiro.objects.filter(
            empresa=empresa, cancelado=False,
        ).exclude(status__in=('PAGO', 'RECEBIDO', 'CANCELADO')).order_by(
            'data_vencimento',
        )[:500]
        linhas = [[
            'tipo', 'numero', 'descricao', 'vencimento', 'valor_original',
            'valor_aberto', 'status',
        ]]
        for titulo in titulos:
            linhas.append([
                titulo.tipo, titulo.numero, titulo.descricao,
                titulo.data_vencimento, titulo.valor_original,
                titulo.valor_aberto, titulo.status,
            ])
        arquivos.append((
            f'{slug}/relatorios/titulos-em-aberto.csv', _csv_bytes(linhas),
        ))

        obrigacoes = ObrigacaoSped.objects.filter(
            empresa=empresa, ano=ano, mes=mes,
        )
        linhas = [['tipo', 'competencia', 'status', 'prazo', 'arquivo',
                   'linhas', 'hash']]
        for obrigacao in obrigacoes:
            linhas.append([
                obrigacao.tipo, obrigacao.competencia, obrigacao.status,
                obrigacao.prazo or '', obrigacao.arquivo_nome,
                obrigacao.linhas, obrigacao.hash_arquivo,
            ])
            if obrigacao.conteudo_arquivo:
                nome = obrigacao.arquivo_nome or (
                    f'{obrigacao.tipo}-{obrigacao.competencia}.txt'
                )
                arquivos.append((
                    f'{slug}/sped/{nome}',
                    obrigacao.conteudo_arquivo.encode('utf-8'),
                ))
        arquivos.append((
            f'{slug}/relatorios/obrigacoes-sped.csv', _csv_bytes(linhas),
        ))

        itens = ItemChecklistContador.objects.filter(
            empresa=empresa, ano=ano, mes=mes,
        )
        linhas = [['codigo', 'titulo', 'categoria', 'responsavel',
                   'prazo', 'status', 'observacao']]
        for item in itens:
            linhas.append([
                item.codigo, item.titulo, item.categoria, item.responsavel,
                item.prazo or '', item.status, item.observacao,
            ])
        arquivos.append((f'{slug}/relatorios/checklist.csv', _csv_bytes(linhas)))

    return arquivos


def montar_zip(arquivos: list[tuple[str, bytes]]) -> bytes:
    usados = set()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for nome, conteudo in arquivos:
            nome_zip = nome
            if nome_zip in usados:
                base, _, ext = nome.rpartition('.')
                idx = 2
                while f'{base}-{idx}.{ext}' in usados:
                    idx += 1
                nome_zip = f'{base}-{idx}.{ext}'
            usados.add(nome_zip)
            zf.writestr(nome_zip, conteudo)
    return buffer.getvalue()


def montar_pacote_fechamento(empresas, ano, mes, *, incluir_relatorios=True):
    inicio, fim = periodo_competencia(ano, mes)
    for empresa in empresas:
        garantir_checklist(empresa, ano, mes)
    documentos, faltantes = coletar_documentos(empresas, inicio, fim)

    arquivos: list[tuple[str, bytes]] = []
    for doc in documentos:
        slug = _slug_empresa(doc['empresa'])
        arquivos.append((f"{slug}/{doc['pasta']}/{doc['nome']}", doc['conteudo']))

    if incluir_relatorios:
        arquivos.extend(_arquivos_relatorios(
            empresas, ano, mes, documentos, faltantes,
        ))

    manifesto = [
        'Pacote de fechamento do mês — Nexus ERP (módulo Contador)',
        f'Competência: {ano:04d}-{mes:02d} ({inicio:%d/%m/%Y} a {fim:%d/%m/%Y})',
        f'Gerado em: {timezone.localtime():%d/%m/%Y %H:%M}',
        '',
        'Empresas:',
    ]
    for empresa in empresas:
        resumo = resumo_documentos(documentos, faltantes, [empresa])[empresa.pk]
        manifesto.append(
            f"- {empresa.razao_social} ({mascarar_cnpj(empresa.cnpj)}): "
            f"{resumo['total_arquivos']} XML(s), "
            f"{resumo['sem_xml']} documento(s) sem XML"
        )
    if faltantes:
        manifesto.extend(['', 'Documentos autorizados SEM XML (não incluídos):'])
        for falta in faltantes[:200]:
            manifesto.append(
                f"- {falta['empresa'].razao_social} · {falta['tipo']} "
                f"nº {falta['numero']}: {falta['motivo']}"
            )
    manifesto.extend([
        '',
        'Nada foi transmitido ao Fisco: este pacote é para conferência',
        'e entrega ao contador. SPED/PVA/SEFAZ continua com o contador.',
    ])
    arquivos.insert(0, ('LEIA-ME.txt', '\n'.join(manifesto).encode('utf-8')))

    conteudo = montar_zip(arquivos)
    if len(empresas) == 1:
        nome = f'fechamento-{ano:04d}-{mes:02d}-{_slug_empresa(empresas[0])}.zip'
    else:
        nome = f'fechamento-{ano:04d}-{mes:02d}-consolidado.zip'
    return conteudo, nome, len(arquivos), documentos, faltantes


def montar_zip_xmls(empresas, inicio, fim, tipo):
    tipos = TIPOS_XML if tipo == 'todos' else (tipo,)
    documentos, faltantes = coletar_documentos(empresas, inicio, fim, tipos)
    if not documentos:
        raise ContadorError(
            'Nenhum XML encontrado para o período, tipo e empresa '
            'selecionados.'
            + (f' {len(faltantes)} documento(s) autorizado(s) sem XML.'
               if faltantes else '')
        )
    arquivos = []
    for doc in documentos:
        prefixo = (
            f"{_slug_empresa(doc['empresa'])}/" if len(empresas) > 1 else ''
        )
        arquivos.append((f"{prefixo}{doc['pasta']}/{doc['nome']}", doc['conteudo']))
    conteudo = montar_zip(arquivos)
    nome = f'nexus-xmls-{inicio.isoformat()}-{fim.isoformat()}-{tipo}.zip'
    return conteudo, nome, len(arquivos), documentos, faltantes
