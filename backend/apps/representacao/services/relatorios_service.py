"""Geração de PDFs operacionais de Representação Comercial (reportlab — isolado de DANFE/BFR)."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
import json

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from apps.core.pdf.base import build_nexus_pdf_bytes, default_page_content_width
from apps.core.pdf.formatters import (
    format_cnpj,
    format_currency_br,
    format_date_br,
    format_decimal_br,
    p_cell,
    txt_or_emdash,
)
from apps.representacao.models import FechamentoComissao, PedidoRepresentacao
from apps.representacao.services.contrato_service import resolver_tomador_nfse_versao


def gerar_pdf_espelho_pedido_representacao(pedido: PedidoRepresentacao) -> bytes:
    """Gera espelho PDF A4 do Pedido de Representação Comercial usando reportlab."""
    usable_w = default_page_content_width()

    st_title = ParagraphStyle('RepTitle', fontName='Helvetica-Bold', fontSize=13, leading=16, textColor=colors.HexColor('#1e3a5f'))
    st_sub = ParagraphStyle('RepSub', fontName='Helvetica', fontSize=8.5, leading=11, textColor=colors.HexColor('#475569'))
    st_sec = ParagraphStyle('RepSec', fontName='Helvetica-Bold', fontSize=9.5, leading=12, textColor=colors.HexColor('#1e3a5f'))
    st_cell = ParagraphStyle('RepCell', fontName='Helvetica', fontSize=8.0, leading=10, textColor=colors.HexColor('#0f172a'))
    st_cell_b = ParagraphStyle('RepCellB', fontName='Helvetica-Bold', fontSize=8.0, leading=10, textColor=colors.HexColor('#0f172a'))
    st_cell_r = ParagraphStyle('RepCellR', fontName='Helvetica', fontSize=8.0, leading=10, alignment=2, textColor=colors.HexColor('#0f172a'))
    st_hdr = ParagraphStyle('RepHdr', fontName='Helvetica-Bold', fontSize=7.8, leading=10, textColor=colors.white)
    st_note = ParagraphStyle('RepNote', fontName='Helvetica-Oblique', fontSize=7.5, leading=10, textColor=colors.HexColor('#475569'))

    itens = list(pedido.itens.all().order_by('ordem', 'id'))
    tomador = resolver_tomador_nfse_versao(pedido.contrato_versao) if pedido.contrato_versao else None

    def _story():
        elements = []

        # Cabeçalho institucional
        elements.append(p_cell(f'PEDIDO DE REPRESENTAÇÃO COMERCIAL — {pedido.numero}', st_title))
        elements.append(
            p_cell(
                f'Representante / Prestadora: {pedido.empresa.razao_social} · CNPJ {format_cnpj(pedido.empresa.cnpj)}',
                st_sub,
            )
        )
        elements.append(Spacer(1, 3 * mm))

        # Bloco resumo documental
        resumo_rows = [
            [
                p_cell('<b>Status:</b> ' + pedido.get_status_display(), st_cell),
                p_cell('<b>Data de emissão:</b> ' + format_date_br(pedido.data_emissao), st_cell),
                p_cell('<b>Prev. faturamento:</b> ' + format_date_br(pedido.previsao_faturamento), st_cell),
            ],
            [
                p_cell('<b>Nº Pedido Cliente:</b> ' + txt_or_emdash(pedido.numero_pedido_cliente), st_cell),
                p_cell('<b>Nº Pedido Representada:</b> ' + txt_or_emdash(pedido.numero_pedido_representada), st_cell),
                p_cell('<b>Condição pagto:</b> ' + txt_or_emdash(pedido.condicao_pagamento_texto), st_cell),
            ],
        ]
        t_resumo = Table(resumo_rows, colWidths=[usable_w / 3] * 3)
        t_resumo.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
                    ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(t_resumo)
        elements.append(Spacer(1, 3 * mm))

        # Partes envolvidas (separando Representada, Cliente Comprador e Tomador da NFS-e)
        rep = pedido.representada
        cli = pedido.cliente
        partes_rows = [
            [
                p_cell('EMPRESA REPRESENTADA (Faturamento da Mercadoria)', st_hdr),
                p_cell('CLIENTE COMPRADOR FINAL DA MERCADORIA', st_hdr),
            ],
            [
                p_cell(
                    f'<b>{rep.razao_social}</b>\n'
                    f'CNPJ: {format_cnpj(rep.cnpj)} · IE: {txt_or_emdash(rep.ie)}\n'
                    f'{txt_or_emdash(rep.cidade)}/{txt_or_emdash(rep.uf)} · {txt_or_emdash(rep.email_comercial)}',
                    st_cell,
                ),
                p_cell(
                    f'<b>{cli.razao_social}</b>\n'
                    f'CNPJ: {format_cnpj(cli.cnpj)} · IE: {txt_or_emdash(cli.ie)}\n'
                    f'{txt_or_emdash(cli.cidade)}/{txt_or_emdash(cli.uf)} · {txt_or_emdash(cli.email)}',
                    st_cell,
                ),
            ],
        ]
        t_partes = Table(partes_rows, colWidths=[usable_w / 2, usable_w / 2])
        t_partes.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d5d8a')),
                    ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(t_partes)

        if pedido.contrato_versao and tomador:
            elements.append(Spacer(1, 2 * mm))
            elements.append(
                p_cell(
                    f'Contrato vinculado: {pedido.contrato_versao.contrato.numero} (v{pedido.contrato_versao.versao}) · '
                    f'Tomador da NFS-e de comissão: {tomador["razao_social"]} (CNPJ {format_cnpj(tomador["cnpj"])}).',
                    st_note,
                )
            )

        elements.append(Spacer(1, 3.5 * mm))
        elements.append(p_cell('ITENS DO PEDIDO DE REPRESENTAÇÃO', st_sec))
        elements.append(Spacer(1, 1.5 * mm))

        col_w = [
            usable_w * 0.05,
            usable_w * 0.13,
            usable_w * 0.34,
            usable_w * 0.09,
            usable_w * 0.06,
            usable_w * 0.08,
            usable_w * 0.10,
            usable_w * 0.06,
            usable_w * 0.09,
        ]
        item_rows = [
            [
                p_cell('#', st_hdr),
                p_cell('Cód. Repr.', st_hdr),
                p_cell('Descrição', st_hdr),
                p_cell('NCM', st_hdr),
                p_cell('Un.', st_hdr),
                p_cell('Qtd.', st_hdr),
                p_cell('Vl. Unit.', st_hdr),
                p_cell('Desc.%', st_hdr),
                p_cell('Total', st_hdr),
            ]
        ]
        for it in itens:
            item_rows.append(
                [
                    p_cell(str(it.ordem), st_cell),
                    p_cell(txt_or_emdash(it.codigo_item_representada), st_cell),
                    p_cell(it.descricao, st_cell),
                    p_cell(txt_or_emdash(it.ncm), st_cell),
                    p_cell(txt_or_emdash(it.unidade), st_cell),
                    p_cell(format_decimal_br(it.quantidade), st_cell_r),
                    p_cell(format_currency_br(it.valor_unitario), st_cell_r),
                    p_cell(format_decimal_br(it.desconto_percentual), st_cell_r),
                    p_cell(format_currency_br(it.valor_total), st_cell_r),
                ]
            )
        item_rows.append(
            [
                p_cell('', st_cell),
                p_cell('', st_cell),
                p_cell('TOTAL ESTIMADO DO PEDIDO', st_cell_b),
                p_cell('', st_cell),
                p_cell('', st_cell),
                p_cell('', st_cell),
                p_cell('', st_cell),
                p_cell('', st_cell),
                p_cell(format_currency_br(pedido.valor_total_estimado), st_cell_b),
            ]
        )

        t_itens = Table(item_rows, colWidths=col_w, repeatRows=1)
        t_itens.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d5d8a')),
                    ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#f1f5f9')),
                    ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('TOPPADDING', (0, 0), (-1, -1), 3.5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
                    ('LEFTPADDING', (0, 0), (-1, -1), 4),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(t_itens)

        if pedido.observacoes:
            elements.append(Spacer(1, 3 * mm))
            elements.append(p_cell('OBSERVAÇÕES', st_sec))
            elements.append(p_cell(pedido.observacoes, st_cell))

        elements.append(Spacer(1, 4 * mm))
        elements.append(
            Paragraph(
                'Aviso: Este documento refere-se exclusivamente a intermediação comercial (Representação Comercial). '
                'Não constitui documento fiscal de mercadoria (NF-e) e não realiza reserva ou baixa de estoque próprio.',
                st_note,
            )
        )
        return elements

    return build_nexus_pdf_bytes(
        meta_title=f'Pedido de Representação {pedido.numero}',
        meta_subject='Espelho de Pedido de Representação Comercial',
        story_builder=_story,
        footer_document_kind=f'Pedido de Representação {pedido.numero}',
        footer_usage_tag='representação comercial',
    )


def _dados_demonstrativo_fechamento(fechamento: FechamentoComissao) -> dict:
    """Usa o snapshot imutável quando o fechamento está FECHADO; senão lê os itens ativos."""
    if fechamento.esta_congelado and fechamento.snapshot_fechamento_json:
        return fechamento.snapshot_fechamento_json

    itens = list(
        fechamento.itens.filter(ativo=True)
        .select_related(
            'lancamento',
            'lancamento__documento',
            'lancamento__documento__cliente',
            'lancamento__pedido',
        )
        .order_by('lancamento__competencia_referencia', 'id')
    )
    return {
        'versao_fechamento': fechamento.versao_fechamento,
        'numero': fechamento.numero,
        'empresa': {
            'razao_social': fechamento.empresa.razao_social,
            'cnpj': fechamento.empresa.cnpj,
        },
        'representada': {
            'razao_social': fechamento.representada.razao_social,
            'cnpj': fechamento.representada.cnpj,
        },
        'tomador_nfse': fechamento.tomador_nfse_snapshot_json or {},
        'competencia_inicio': fechamento.competencia_inicio.isoformat(),
        'competencia_fim': fechamento.competencia_fim.isoformat(),
        'data_vencimento_prevista': (
            fechamento.data_vencimento_prevista.isoformat()
            if fechamento.data_vencimento_prevista
            else None
        ),
        'totais': {
            'total_base_calculo': str(fechamento.total_base_calculo),
            'total_creditos': str(fechamento.total_creditos),
            'total_estornos_fiscais': str(fechamento.total_estornos_fiscais),
            'total_ajustes_comerciais': str(fechamento.total_ajustes_comerciais),
            'valor_liquido_comissao': str(fechamento.valor_liquido_comissao),
            'quantidade_itens': len(itens),
        },
        'itens': [
            {
                'lancamento_id': it.lancamento_id,
                'tipo_lancamento': it.lancamento.tipo_lancamento,
                'competencia_referencia': it.lancamento.competencia_referencia.isoformat(),
                'documento_numero': it.lancamento.documento.numero if it.lancamento.documento_id else '',
                'documento_chave': it.lancamento.documento.chave_acesso if it.lancamento.documento_id else '',
                'cliente_comprador': (
                    it.lancamento.documento.cliente.razao_social
                    if (it.lancamento.documento_id and it.lancamento.documento.cliente_id)
                    else ''
                ),
                'pedido_numero': it.lancamento.pedido.numero if it.lancamento.pedido_id else '',
                'valor_base_calculo': str(it.valor_base_snapshot),
                'aliquota_aplicada': str(it.aliquota_snapshot),
                'valor_comissao': str(it.valor_comissao_snapshot),
                'chave_idempotencia': it.lancamento.chave_idempotencia,
                'memoria_calculo': it.memoria_snapshot_json or {},
            }
            for it in itens
        ],
    }


def gerar_pdf_demonstrativo_fechamento(fechamento: FechamentoComissao) -> bytes:
    """Gera demonstrativo PDF A4 do Fechamento de Comissões usando reportlab."""
    usable_w = default_page_content_width()
    dados = _dados_demonstrativo_fechamento(fechamento)
    totais = dados['totais']
    tomador = dados.get('tomador_nfse') or {}

    st_title = ParagraphStyle('FechTitle', fontName='Helvetica-Bold', fontSize=12.5, leading=16, textColor=colors.HexColor('#1e3a5f'))
    st_sub = ParagraphStyle('FechSub', fontName='Helvetica', fontSize=8.5, leading=11, textColor=colors.HexColor('#475569'))
    st_sec = ParagraphStyle('FechSec', fontName='Helvetica-Bold', fontSize=9.5, leading=12, textColor=colors.HexColor('#1e3a5f'))
    st_cell = ParagraphStyle('FechCell', fontName='Helvetica', fontSize=7.5, leading=9.5, textColor=colors.HexColor('#0f172a'))
    st_cell_b = ParagraphStyle('FechCellB', fontName='Helvetica-Bold', fontSize=7.5, leading=9.5, textColor=colors.HexColor('#0f172a'))
    st_cell_r = ParagraphStyle('FechCellR', fontName='Helvetica', fontSize=7.5, leading=9.5, alignment=2, textColor=colors.HexColor('#0f172a'))
    st_hdr = ParagraphStyle('FechHdr', fontName='Helvetica-Bold', fontSize=7.5, leading=9.5, textColor=colors.white)
    st_note = ParagraphStyle('FechNote', fontName='Helvetica-Oblique', fontSize=7.5, leading=10, textColor=colors.HexColor('#475569'))

    def _story():
        elements = []
        elements.append(
            p_cell(
                f'DEMONSTRATIVO DE FECHAMENTO DE COMISSÕES — {fechamento.numero} (v{fechamento.versao_fechamento})',
                st_title,
            )
        )
        elements.append(
            p_cell(
                f'Prestadora / Representante: {dados["empresa"]["razao_social"]} · '
                f'CNPJ {format_cnpj(dados["empresa"]["cnpj"])}',
                st_sub,
            )
        )
        elements.append(Spacer(1, 3 * mm))

        cab_rows = [
            [
                p_cell(f'<b>Status:</b> {fechamento.get_status_display()}', st_cell),
                p_cell(
                    f'<b>Competência:</b> {format_date_br(fechamento.competencia_inicio)} a '
                    f'{format_date_br(fechamento.competencia_fim)}',
                    st_cell,
                ),
                p_cell(
                    f'<b>Vencimento previsto:</b> {format_date_br(fechamento.data_vencimento_prevista)}',
                    st_cell,
                ),
            ],
            [
                p_cell(
                    f'<b>Representada:</b> {dados["representada"]["razao_social"]} '
                    f'({format_cnpj(dados["representada"]["cnpj"])})',
                    st_cell,
                ),
                p_cell(
                    f'<b>Tomador NFS-e:</b> {txt_or_emdash(tomador.get("razao_social"))} '
                    f'({format_cnpj(tomador.get("cnpj") or "")})',
                    st_cell,
                ),
                p_cell(f'<b>Itens:</b> {totais["quantidade_itens"]}', st_cell),
            ],
        ]
        t_cab = Table(cab_rows, colWidths=[usable_w * 0.36, usable_w * 0.40, usable_w * 0.24])
        t_cab.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
                    ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('LEFTPADDING', (0, 0), (-1, -1), 5),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(t_cab)
        elements.append(Spacer(1, 3 * mm))

        # Resumo financeiro do fechamento
        resumo_rows = [
            [
                p_cell('Base Total', st_hdr),
                p_cell('Créditos', st_hdr),
                p_cell('Estornos Fiscais', st_hdr),
                p_cell('Ajustes Comerciais', st_hdr),
                p_cell('Valor Líquido Comissão', st_hdr),
            ],
            [
                p_cell(format_currency_br(Decimal(totais['total_base_calculo'])), st_cell_r),
                p_cell(format_currency_br(Decimal(totais['total_creditos'])), st_cell_r),
                p_cell(format_currency_br(Decimal(totais['total_estornos_fiscais'])), st_cell_r),
                p_cell(format_currency_br(Decimal(totais['total_ajustes_comerciais'])), st_cell_r),
                p_cell(format_currency_br(Decimal(totais['valor_liquido_comissao'])), st_cell_b),
            ],
        ]
        t_res = Table(resumo_rows, colWidths=[usable_w / 5] * 5)
        t_res.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d5d8a')),
                    ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f1f5f9')),
                    ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('LEFTPADDING', (0, 0), (-1, -1), 4),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(t_res)
        elements.append(Spacer(1, 3.5 * mm))
        elements.append(p_cell('DETALHAMENTO DOS LANÇAMENTOS DE COMISSÃO', st_sec))
        elements.append(Spacer(1, 1.5 * mm))

        col_w = [
            usable_w * 0.10,
            usable_w * 0.20,
            usable_w * 0.12,
            usable_w * 0.22,
            usable_w * 0.13,
            usable_w * 0.09,
            usable_w * 0.14,
        ]
        rows = [
            [
                p_cell('Data', st_hdr),
                p_cell('Tipo', st_hdr),
                p_cell('NF / Pedido', st_hdr),
                p_cell('Cliente Comprador', st_hdr),
                p_cell('Base (R$)', st_hdr),
                p_cell('Alíq.%', st_hdr),
                p_cell('Comissão', st_hdr),
            ]
        ]
        for it in dados['itens']:
            ref = ' / '.join(p for p in [f"NF {it['documento_numero']}" if it['documento_numero'] else '', it['pedido_numero']] if p)
            rows.append(
                [
                    p_cell(txt_or_emdash(it['competencia_referencia']), st_cell),
                    p_cell(it['tipo_lancamento'].replace('_', ' '), st_cell),
                    p_cell(txt_or_emdash(ref), st_cell),
                    p_cell(txt_or_emdash(it['cliente_comprador']), st_cell),
                    p_cell(format_currency_br(Decimal(it['valor_base_calculo'])), st_cell_r),
                    p_cell(format_decimal_br(Decimal(it['aliquota_aplicada'])), st_cell_r),
                    p_cell(format_currency_br(Decimal(it['valor_comissao'])), st_cell_r),
                ]
            )

        t_itens = Table(rows, colWidths=col_w, repeatRows=1)
        t_itens.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d5d8a')),
                    ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#e2e8f0')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('TOPPADDING', (0, 0), (-1, -1), 3),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
                    ('LEFTPADDING', (0, 0), (-1, -1), 4),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(t_itens)
        elements.append(Spacer(1, 3 * mm))
        elements.append(
            Paragraph(
                'Demonstrativo de apuração de comissão de representação comercial. '
                'O cliente comprador da mercadoria não se confunde com o tomador da NFS-e de comissão.',
                st_note,
            )
        )
        return elements

    return build_nexus_pdf_bytes(
        meta_title=f'Fechamento de Comissão {fechamento.numero}',
        meta_subject='Demonstrativo de Fechamento de Comissões — Representação Comercial',
        story_builder=_story,
        footer_document_kind=f'Fechamento {fechamento.numero}',
        footer_usage_tag='representação comercial',
    )


def gerar_xlsx_demonstrativo_fechamento(fechamento: FechamentoComissao) -> bytes:
    """Gera planilha Excel (.xlsx) do Fechamento de Comissões usando openpyxl."""
    dados = _dados_demonstrativo_fechamento(fechamento)
    totais = dados['totais']
    tomador = dados.get('tomador_nfse') or {}

    wb = Workbook()
    ws_resumo = wb.active
    ws_resumo.title = 'Resumo'

    header_fill = PatternFill(start_color='1E3A5F', end_color='1E3A5F', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    bold_font = Font(bold=True)

    resumo_linhas = [
        ('Número do Fechamento', fechamento.numero),
        ('Versão do Fechamento', fechamento.versao_fechamento),
        ('Status', fechamento.get_status_display()),
        ('Empresa Prestadora', f"{dados['empresa']['razao_social']} ({dados['empresa']['cnpj']})"),
        ('Empresa Representada', f"{dados['representada']['razao_social']} ({dados['representada']['cnpj']})"),
        ('Tomador da NFS-e (Contratual)', f"{tomador.get('razao_social') or '—'} ({tomador.get('cnpj') or '—'})"),
        ('Competência Início', dados['competencia_inicio']),
        ('Competência Fim', dados['competencia_fim']),
        ('Vencimento Previsto', dados.get('data_vencimento_prevista') or '—'),
        ('Total Base de Cálculo (R$)', float(Decimal(totais['total_base_calculo']))),
        ('Total Créditos (R$)', float(Decimal(totais['total_creditos']))),
        ('Total Estornos Fiscais (R$)', float(Decimal(totais['total_estornos_fiscais']))),
        ('Total Ajustes Comerciais (R$)', float(Decimal(totais['total_ajustes_comerciais']))),
        ('Valor Líquido Comissão (R$)', float(Decimal(totais['valor_liquido_comissao']))),
        ('Quantidade de Lançamentos', int(totais['quantidade_itens'])),
    ]

    ws_resumo.append(['Campo', 'Valor'])
    for cell in ws_resumo[1]:
        cell.fill = header_fill
        cell.font = header_font

    for k, v in resumo_linhas:
        ws_resumo.append([k, v])
        ws_resumo.cell(row=ws_resumo.max_row, column=1).font = bold_font

    ws_resumo.column_dimensions['A'].width = 34
    ws_resumo.column_dimensions['B'].width = 58

    ws_itens = wb.create_sheet('Lancamentos')
    headers = [
        'ID Lançamento',
        'Competência',
        'Tipo de Lançamento',
        'NF-e',
        'Chave NF-e',
        'Pedido Repr.',
        'Cliente Comprador',
        'Base Cálculo (R$)',
        'Alíquota (%)',
        'Valor Comissão (R$)',
        'Chave Idempotência',
        'Memória de Cálculo (JSON)',
    ]
    ws_itens.append(headers)
    for cell in ws_itens[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')

    for it in dados['itens']:
        ws_itens.append(
            [
                it['lancamento_id'],
                it['competencia_referencia'],
                it['tipo_lancamento'],
                it['documento_numero'],
                it['documento_chave'],
                it['pedido_numero'],
                it['cliente_comprador'],
                float(Decimal(it['valor_base_calculo'])),
                float(Decimal(it['aliquota_aplicada'])),
                float(Decimal(it['valor_comissao'])),
                it['chave_idempotencia'],
                json.dumps(it.get('memoria_calculo') or {}, ensure_ascii=False),
            ]
        )

    widths = [14, 14, 26, 12, 46, 20, 32, 18, 14, 20, 26, 52]
    for idx, width in enumerate(widths, start=1):
        col_letter = ws_itens.cell(row=1, column=idx).column_letter
        ws_itens.column_dimensions[col_letter].width = width

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
