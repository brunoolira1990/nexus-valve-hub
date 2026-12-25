"""PDF do holerite no padrão Nexus (apps.core.pdf, ReportLab)."""

from __future__ import annotations

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from apps.core.pdf.base import build_nexus_pdf_bytes, default_page_content_width
from apps.core.pdf.formatters import format_currency_br
from apps.core.pdf.styles import C_BORDER, C_MUTED, C_PRIMARY, C_TABLE_HEADER_BG

from .serializers import mascarar_cpf
from .services import AVISO_GERENCIAL


def holerite_pdf_bytes(holerite) -> bytes:
    folha = holerite.folha
    vinculo = holerite.vinculo
    colaborador = vinculo.colaborador
    empresa = folha.empresa

    def story_builder():
        styles = getSampleStyleSheet()
        titulo = ParagraphStyle(
            'holerite-titulo', parent=styles['Title'],
            fontSize=16, leading=19, textColor=C_PRIMARY, alignment=0,
        )
        normal = ParagraphStyle(
            'holerite-normal', parent=styles['Normal'],
            fontSize=9.5, leading=13, textColor=C_PRIMARY,
        )
        muted = ParagraphStyle(
            'holerite-muted', parent=normal, textColor=C_MUTED, fontSize=8.5,
        )
        largura = default_page_content_width()
        story = [
            Paragraph('Holerite — Recibo de Pagamento', titulo),
            Paragraph(
                f'{escape(empresa.razao_social)}'
                + (f' · CNPJ {escape(empresa.cnpj)}' if empresa.cnpj else ''),
                muted,
            ),
            Spacer(1, 4 * mm),
            Paragraph(
                f'<b>{escape(colaborador.nome)}</b> · CPF {mascarar_cpf(colaborador.cpf)}'
                + (f' · Matrícula {escape(vinculo.matricula)}' if vinculo.matricula else ''),
                normal,
            ),
            Paragraph(
                f'Cargo: {escape(vinculo.cargo or "—")} · '
                f'Departamento: {escape(vinculo.departamento or "—")} · '
                f'Competência: {folha.competencia_mes:02d}/{folha.competencia_ano} '
                f'({escape(folha.get_tipo_display())})',
                normal,
            ),
            Spacer(1, 4 * mm),
        ]

        linhas = [['Rubrica', 'Referência', 'Proventos', 'Descontos']]
        for item in holerite.itens.all():
            linhas.append([
                f'{item.rubrica_codigo} — {item.descricao}',
                item.referencia or '—',
                format_currency_br(item.valor) if item.tipo == 'PROVENTO' else '—',
                format_currency_br(item.valor) if item.tipo == 'DESCONTO' else '—',
            ])
        linhas.append([
            'Totais', '',
            format_currency_br(holerite.total_proventos),
            format_currency_br(holerite.total_descontos),
        ])
        tabela = Table(
            linhas,
            colWidths=[largura * 0.52, largura * 0.18, largura * 0.15, largura * 0.15],
            repeatRows=1,
        )
        tabela.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), C_TABLE_HEADER_BG),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8.5),
            ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 0.4, C_BORDER),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(tabela)
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(
            f'<b>Líquido a receber: {format_currency_br(holerite.liquido)}</b>',
            ParagraphStyle('holerite-liquido', parent=normal, fontSize=12, leading=15),
        ))
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(
            f'Salário base: {format_currency_br(holerite.salario_base)} · '
            f'Base INSS: {format_currency_br(holerite.base_inss)} · '
            f'Base IRRF: {format_currency_br(holerite.base_irrf)} · '
            f'Base FGTS: {format_currency_br(holerite.base_fgts)} · '
            f'FGTS do mês: {format_currency_br(holerite.fgts)}',
            muted,
        ))
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(escape(AVISO_GERENCIAL), muted))
        return story

    return build_nexus_pdf_bytes(
        meta_title=f'Holerite {folha.competencia} — {colaborador.nome}',
        meta_subject='Recibo de pagamento (cálculo gerencial)',
        story_builder=story_builder,
        footer_document_kind='Holerite — Folha / RH',
        footer_usage_tag='cálculo gerencial',
    )
