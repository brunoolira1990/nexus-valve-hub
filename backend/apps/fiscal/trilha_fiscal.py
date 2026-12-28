"""Fase 2 do redesenho fiscal — trilha visível ponta a ponta.

Só leitura: monta, para cada documento fiscal, as etapas do fluxo em
português simples (chegou → manifestado → XML baixado → conferido →
estoque → contas a pagar; pedido → nota → expedição → contas a
receber) e os vínculos clicáveis (pedido, título, estoque, expedição,
CT-e ↔ NF-e, MDF-e ↔ expedição/motorista). Nenhuma regra fiscal nem
cálculo de imposto é tocado; nada é transmitido ao Fisco.
"""

from __future__ import annotations

from django.db.models import Q

from apps.expedicao.models import Expedicao
from apps.financeiro.models import TituloFinanceiro

from .models import (
    CTeHistoricoImportado,
    Mdfe,
    NFeDestinadaManifestacao,
    NFeEntradaHistoricaImportada,
    NFeSaida,
    NFeSaidaHistoricaImportada,
)


def _etapas(itens):
    """itens: [(chave, rotulo, feito, detalhe, rota)] → etapas com estado."""
    etapas = []
    atual_marcada = False
    for chave, rotulo, feito, detalhe, rota in itens:
        if feito:
            estado = 'feito'
        elif not atual_marcada:
            estado = 'atual'
            atual_marcada = True
        else:
            estado = 'pendente'
        etapas.append({
            'chave': chave,
            'rotulo': rotulo,
            'estado': estado,
            'detalhe': detalhe or '',
            'rota': rota or '',
        })
    return etapas


def _vinculo(tipo, rotulo, detalhe, rota):
    return {'tipo': tipo, 'rotulo': rotulo, 'detalhe': detalhe or '', 'rota': rota}


def _data(valor):
    if not valor:
        return ''
    try:
        return valor.strftime('%d/%m/%Y')
    except AttributeError:
        return str(valor)[:10]


def _titulos(origem_tipo, origem_id, tipo):
    return list(
        TituloFinanceiro.objects.filter(
            origem_tipo=origem_tipo, origem_id=origem_id, tipo=tipo,
        ).exclude(cancelado=True).order_by('id')[:10]
    )


def _vinculos_titulos(titulos, rotulo, rota_base):
    return [
        _vinculo(
            'titulo',
            f'{rotulo} {titulo.numero}',
            f'Vence {_data(titulo.data_vencimento)} · R$ {titulo.valor_original}',
            f'{rota_base}?titulo={titulo.pk}',
        )
        for titulo in titulos
    ]


def _ctes_da_chave_nfe(chave):
    if not chave:
        return []
    return list(
        CTeHistoricoImportado.objects.filter(
            chaves_nfe_vinculadas__contains=[chave],
        ).order_by('-dh_emissao', '-id')[:10]
    )


def _vinculos_cte(ctes):
    return [
        _vinculo(
            'cte',
            f'Conhecimento de transporte (CT-e) {cte.numero}'
            + (f'/{cte.serie}' if cte.serie else ''),
            f'Frete R$ {cte.valor_total_servico} · {_data(cte.dh_emissao)}',
            f'/cte-historico-importado?id={cte.pk}',
        )
        for cte in ctes
    ]


def _notas_das_chaves(chaves):
    """Resolve chaves de NF-e para a nota certa (compra, venda ou arquivo)."""
    vinculos = []
    for chave in (chaves or [])[:20]:
        entrada = NFeEntradaHistoricaImportada.objects.filter(
            chave_acesso=chave,
        ).first()
        if entrada:
            vinculos.append(_vinculo(
                'nfe_entrada',
                f'Nota de compra {entrada.numero}'
                + (f'/{entrada.serie}' if entrada.serie else ''),
                f'R$ {entrada.valor_total_nf} · {_data(entrada.dh_emissao)}',
                f'/nfe-entrada/{entrada.pk}/conferencia',
            ))
            continue
        saida = NFeSaida.objects.filter(chave_acesso=chave).first()
        if saida:
            vinculos.append(_vinculo(
                'nfe_saida',
                f'Nota fiscal de venda (NF-e) {saida.numero_nfe or saida.numero}',
                f'R$ {saida.valor_total} · {_data(saida.data)}',
                f'/nfe-saida/{saida.pk}',
            ))
            continue
        antiga = NFeSaidaHistoricaImportada.objects.filter(
            chave_acesso=chave,
        ).first()
        if antiga:
            vinculos.append(_vinculo(
                'nfe_saida',
                f'Nota de venda do arquivo antigo {antiga.numero}'
                + (f'/{antiga.serie}' if antiga.serie else ''),
                f'R$ {antiga.valor_total_nf} · {_data(antiga.dh_emissao)}',
                '/nfe-historica-importada',
            ))
            continue
        vinculos.append(_vinculo(
            'nfe', 'Nota referenciada (ainda não localizada)',
            f'Chave …{chave[-8:]}', '/central-dfe',
        ))
    return vinculos


def trilha_entrada(nf, empresas_ids):
    conferencia = getattr(nf, 'conferencia', None)
    manifestacao = (
        NFeDestinadaManifestacao.objects.filter(
            chave_acesso=nf.chave_acesso, empresa_id__in=empresas_ids,
        ).order_by('-id').first()
        if nf.chave_acesso else None
    )
    manifestado = bool(
        manifestacao
        and manifestacao.status_manifestacao
        not in ('PENDENTE', 'ERRO', '')
    )
    xml_baixado = bool(nf.xml_conteudo) or bool(
        manifestacao and manifestacao.xml_baixado_em
    )
    conferido = bool(
        conferencia and conferencia.status in ('CONFERIDA', 'PREPARADA')
    )
    estoque = bool(conferencia and conferencia.estoque_aplicado_em)
    titulos = _titulos(
        TituloFinanceiro.OrigemTipo.NFE_ENTRADA, nf.pk,
        TituloFinanceiro.Tipo.PAGAR,
    )
    pedido = conferencia.pedido_compra if conferencia else None

    rota_conferencia = f'/nfe-entrada/{nf.pk}/conferencia'
    etapas = _etapas([
        ('chegou', 'Chegou', True,
         _data(nf.importado_em) or _data(nf.dh_emissao), '/central-dfe'),
        ('manifestado', 'Manifestado', manifestado,
         _data(manifestacao.manifestado_em) if manifestacao else '',
         '/central-dfe'),
        ('xml', 'XML baixado', xml_baixado, '', rota_conferencia),
        ('conferido', 'Conferido', conferido, '', rota_conferencia),
        ('estoque', 'Estoque', estoque,
         _data(conferencia.estoque_aplicado_em) if conferencia else '',
         '/estoque/kardex'),
        ('contas_pagar', 'Contas a pagar', bool(titulos),
         f'{len(titulos)} título(s)' if titulos else '',
         f'/financeiro/contas-pagar?titulo={titulos[0].pk}' if titulos
         else f'/nfe-entrada/{nf.pk}/gerar-contas-a-pagar'),
    ])

    vinculos = []
    if pedido:
        vinculos.append(_vinculo(
            'pedido_compra',
            f'Pedido de compra {getattr(pedido, "numero", pedido.pk)}',
            '', f'/pedidos-compra/{pedido.pk}',
        ))
    vinculos += _vinculos_titulos(
        titulos, 'Conta a pagar', '/financeiro/contas-pagar',
    )
    if estoque:
        vinculos.append(_vinculo(
            'estoque', 'Movimento de estoque',
            f'Aplicado em {_data(conferencia.estoque_aplicado_em)}',
            '/estoque/kardex',
        ))
    vinculos += _vinculos_cte(_ctes_da_chave_nfe(nf.chave_acesso))
    return {
        'tipo': 'entrada',
        'titulo': f'Nota de compra {nf.numero}'
                  + (f'/{nf.serie}' if nf.serie else ''),
        'etapas': etapas,
        'vinculos': vinculos,
    }


def trilha_cte(cte, empresas_ids):
    manifestacao = (
        NFeDestinadaManifestacao.objects.filter(
            chave_acesso=cte.chave_acesso, empresa_id__in=empresas_ids,
        ).order_by('-id').first()
        if cte.chave_acesso else None
    )
    manifestado = bool(
        manifestacao
        and manifestacao.status_manifestacao not in ('PENDENTE', 'ERRO', '')
    )
    xml_baixado = bool(cte.xml_conteudo)
    conferido = cte.status_conferencia == 'CONFERIDO'
    titulos = _titulos(
        TituloFinanceiro.OrigemTipo.CTE, cte.pk,
        TituloFinanceiro.Tipo.PAGAR,
    )
    rota_cte = f'/cte-historico-importado?id={cte.pk}'
    etapas = _etapas([
        ('chegou', 'Chegou', True,
         _data(cte.importado_em) or _data(cte.dh_emissao), '/central-dfe'),
        ('manifestado', 'Manifestado', manifestado,
         _data(manifestacao.manifestado_em) if manifestacao else '',
         '/central-dfe'),
        ('xml', 'XML baixado', xml_baixado, '', rota_cte),
        ('conferido', 'Conferido', conferido,
         _data(cte.conferido_em), rota_cte),
        ('estoque', 'Estoque', bool(cte.rateado_em),
         'Frete rateado nas notas' if cte.rateado_em else '', rota_cte),
        ('contas_pagar', 'Contas a pagar', bool(titulos),
         f'{len(titulos)} título(s)' if titulos else '',
         f'/financeiro/contas-pagar?titulo={titulos[0].pk}' if titulos
         else rota_cte),
    ])
    vinculos = _notas_das_chaves(cte.chaves_nfe_vinculadas)
    vinculos += _vinculos_titulos(
        titulos, 'Conta a pagar do frete', '/financeiro/contas-pagar',
    )
    return {
        'tipo': 'cte',
        'titulo': f'Conhecimento de transporte (CT-e) {cte.numero}'
                  + (f'/{cte.serie}' if cte.serie else ''),
        'etapas': etapas,
        'vinculos': vinculos,
    }


def trilha_saida(nfe, empresas_ids):
    expedicoes = list(
        Expedicao.objects.filter(nfe_saida=nfe).order_by('-id')[:5]
    )
    titulos = _titulos(
        TituloFinanceiro.OrigemTipo.NFE_SAIDA, nfe.pk,
        TituloFinanceiro.Tipo.RECEBER,
    )
    autorizada = (nfe.status_emissao_sefaz or '').startswith('AUTORIZADA')
    etapas = _etapas([
        ('pedido', 'Pedido', bool(nfe.pedido_venda_id),
         f'Pedido {nfe.pedido_venda.numero}'
         if nfe.pedido_venda_id and getattr(nfe.pedido_venda, 'numero', '')
         else '',
         f'/pedidos-venda/{nfe.pedido_venda_id}'
         if nfe.pedido_venda_id else '/pedidos-venda'),
        ('nota', 'Nota', autorizada,
         'Autorizada' if autorizada else 'Ainda não autorizada',
         f'/nfe-saida/{nfe.pk}/conferencia'),
        ('expedicao', 'Expedição', bool(expedicoes),
         expedicoes[0].codigo if expedicoes else '',
         f'/expedicao/{expedicoes[0].pk}' if expedicoes
         else f'/expedicao/nova?nfe_saida_id={nfe.pk}'),
        ('contas_receber', 'Contas a receber', bool(titulos),
         f'{len(titulos)} título(s)' if titulos else '',
         f'/financeiro/contas-receber?titulo={titulos[0].pk}' if titulos
         else '/financeiro/contas-receber'),
    ])
    vinculos = []
    if nfe.pedido_venda_id:
        vinculos.append(_vinculo(
            'pedido_venda',
            f'Pedido de venda {getattr(nfe.pedido_venda, "numero", nfe.pedido_venda_id)}',
            '', f'/pedidos-venda/{nfe.pedido_venda_id}',
        ))
    for expedicao in expedicoes:
        vinculos.append(_vinculo(
            'expedicao', f'Expedição {expedicao.codigo}',
            expedicao.motorista_nome or expedicao.get_status_display(),
            f'/expedicao/{expedicao.pk}',
        ))
    vinculos += _vinculos_titulos(
        titulos, 'Conta a receber', '/financeiro/contas-receber',
    )
    vinculos += _vinculos_cte(_ctes_da_chave_nfe(nfe.chave_acesso))
    mdfes = Mdfe.objects.filter(
        chaves_nfe_vinculadas__contains=[nfe.chave_acesso],
    ).order_by('-id')[:5] if nfe.chave_acesso else []
    for mdfe in mdfes:
        vinculos.append(_vinculo(
            'mdfe',
            f'Manifesto de transporte (MDF-e) {mdfe.numero or mdfe.pk}',
            mdfe.motorista_nome or '', f'/fiscal/mdfe/{mdfe.pk}',
        ))
    return {
        'tipo': 'saida',
        'titulo': f'Nota fiscal de venda (NF-e) '
                  f'{nfe.numero_nfe or nfe.numero}',
        'etapas': etapas,
        'vinculos': vinculos,
    }


def trilha_mdfe(mdfe, empresas_ids):
    expedicao = mdfe.expedicao
    motorista = mdfe.motorista_nome or (
        expedicao.motorista_nome if expedicao else ''
    )
    etapas = _etapas([
        ('manifesto', 'Manifesto', mdfe.status != 'CANCELADO',
         mdfe.get_status_display(), f'/fiscal/mdfe/{mdfe.pk}'),
        ('expedicao', 'Expedição', bool(expedicao),
         expedicao.codigo if expedicao else 'Sem expedição ligada',
         f'/expedicao/{expedicao.pk}' if expedicao else '/expedicao'),
        ('motorista', 'Motorista', bool(motorista), motorista,
         f'/expedicao?motorista={motorista}' if motorista else '/expedicao'),
        ('encerrado', 'Viagem encerrada', mdfe.status == 'ENCERRADO',
         _data(mdfe.encerrado_em), f'/fiscal/mdfe/{mdfe.pk}'),
    ])
    vinculos = []
    if expedicao:
        vinculos.append(_vinculo(
            'expedicao', f'Expedição {expedicao.codigo}',
            expedicao.get_status_display(), f'/expedicao/{expedicao.pk}',
        ))
        if expedicao.motorista_nome:
            vinculos.append(_vinculo(
                'motorista', f'Motorista {expedicao.motorista_nome}',
                expedicao.placa_veiculo or mdfe.placa_veiculo or '',
                f'/expedicao?motorista={expedicao.motorista_nome}',
            ))
    vinculos += _notas_das_chaves(mdfe.chaves_nfe_vinculadas)
    for chave in (mdfe.chaves_cte_vinculadas or [])[:10]:
        cte = CTeHistoricoImportado.objects.filter(
            chave_acesso=chave,
        ).first()
        if cte:
            vinculos += _vinculos_cte([cte])
    return {
        'tipo': 'mdfe',
        'titulo': f'Manifesto de transporte (MDF-e) {mdfe.numero or mdfe.pk}',
        'etapas': etapas,
        'vinculos': vinculos,
    }


def montar_trilha(tipo, documento_id, empresas_ids):
    """Retorna a trilha ou None quando o documento não existe no escopo."""
    if tipo == 'entrada':
        nf = (
            NFeEntradaHistoricaImportada.objects
            .filter(
                Q(empresa_destinataria_id__in=empresas_ids)
                | Q(empresa_destinataria__isnull=True),
                pk=documento_id,
            )
            .select_related('conferencia__pedido_compra')
            .first()
        )
        return trilha_entrada(nf, empresas_ids) if nf else None
    if tipo == 'cte':
        cte = CTeHistoricoImportado.objects.filter(
            Q(empresa_tomadora_id__in=empresas_ids)
            | Q(empresa_destinataria_id__in=empresas_ids)
            | Q(empresa_recebedora_id__in=empresas_ids)
            | Q(
                empresa_tomadora__isnull=True,
                empresa_destinataria__isnull=True,
                empresa_recebedora__isnull=True,
            ),
            pk=documento_id,
        ).first()
        return trilha_cte(cte, empresas_ids) if cte else None
    if tipo == 'saida':
        nfe = (
            NFeSaida.objects
            .filter(empresa_emitente_id__in=empresas_ids, pk=documento_id)
            .select_related('pedido_venda')
            .first()
        )
        return trilha_saida(nfe, empresas_ids) if nfe else None
    if tipo == 'recebido':
        manifestacao = NFeDestinadaManifestacao.objects.filter(
            empresa_id__in=empresas_ids, pk=documento_id,
        ).select_related('nf_entrada_historica').first()
        if manifestacao is None:
            return None
        if manifestacao.nf_entrada_historica_id:
            return trilha_entrada(
                manifestacao.nf_entrada_historica, empresas_ids,
            )
        manifestado = manifestacao.status_manifestacao not in (
            'PENDENTE', 'ERRO', '',
        )
        return {
            'tipo': 'recebido',
            'titulo': 'Documento recebido',
            'etapas': _etapas([
                ('chegou', 'Chegou', True,
                 _data(manifestacao.criado_em), '/central-dfe'),
                ('manifestado', 'Manifestado', manifestado,
                 _data(manifestacao.manifestado_em), '/central-dfe'),
                ('xml', 'XML baixado', bool(manifestacao.xml_baixado_em),
                 _data(manifestacao.xml_baixado_em), '/central-dfe'),
                ('conferido', 'Conferido', False, '', '/central-dfe'),
                ('estoque', 'Estoque', False, '', '/estoque/kardex'),
                ('contas_pagar', 'Contas a pagar', False, '',
                 '/financeiro/contas-pagar'),
            ]),
            'vinculos': [],
        }
    if tipo == 'mdfe':
        mdfe = (
            Mdfe.objects
            .filter(empresa_id__in=empresas_ids, pk=documento_id)
            .select_related('expedicao')
            .first()
        )
        return trilha_mdfe(mdfe, empresas_ids) if mdfe else None
    return None
