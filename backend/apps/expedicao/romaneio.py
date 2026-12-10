"""Romaneio / Packing List PDF (A4) e helpers de endereço de entrega da Expedição (Fase 1B.4)."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from django.db.models import Prefetch
from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from apps.cadastros.models import Empresa, EnderecoEntregaCliente
from apps.comercial.comercial_pdf_shared import pdf_http_response
from apps.expedicao.models import Expedicao, ItemExpedicao, StatusExpedicao


class ExpedicaoRomaneioErro(ValueError):
    """Erro de regra de negócio para geração do Romaneio / Packing List PDF."""


def resolver_pedido_cliente_numero(expedicao: Expedicao) -> str:
    if expedicao.nfe_saida_id and expedicao.nfe_saida:
        val = (getattr(expedicao.nfe_saida, 'pedido_cliente_numero', '') or '').strip()
        if val:
            return val
    if expedicao.pedido_venda_id and expedicao.pedido_venda:
        val = (getattr(expedicao.pedido_venda, 'pedido_cliente_numero', '') or '').strip()
        if val:
            return val
    return ''


def _formatar_endereco(
    *,
    logradouro: str = '',
    numero: str = '',
    complemento: str = '',
    bairro: str = '',
    cidade: str = '',
    uf: str = '',
    cep: str = '',
) -> tuple[str, str, str]:
    partes_rua = []
    lgr = (logradouro or '').strip()
    nro = (numero or '').strip()
    cmp_txt = (complemento or '').strip()
    bai = (bairro or '').strip()
    if lgr:
        partes_rua.append(f'{lgr}, {nro}' if nro else lgr)
    if cmp_txt:
        partes_rua.append(cmp_txt)
    if bai:
        partes_rua.append(bai)
    linha_endereco = ' — '.join(partes_rua)

    cid = (cidade or '').strip()
    uf_limpo = (uf or '').strip().upper()
    if cid and uf_limpo:
        cidade_uf = f'{cid}/{uf_limpo}'
    else:
        cidade_uf = cid or uf_limpo

    cep_limpo = (cep or '').strip()
    return linha_endereco, cidade_uf, cep_limpo


def resolver_endereco_entrega_expedicao(expedicao: Expedicao) -> dict[str, str]:
    """Resolve endereço de entrega priorizando NF-e Saída > Endereço entrega principal > Cliente."""
    nfe = expedicao.nfe_saida if expedicao.nfe_saida_id else None
    if nfe is not None:
        lgr = (getattr(nfe, 'entrega_xLgr', '') or '').strip()
        mun = (getattr(nfe, 'entrega_xMun', '') or '').strip()
        uf = (getattr(nfe, 'entrega_UF', '') or '').strip()
        if lgr or mun or uf:
            linha, cidade_uf, cep = _formatar_endereco(
                logradouro=lgr,
                numero=getattr(nfe, 'entrega_nro', '') or '',
                complemento=getattr(nfe, 'entrega_xCmp', '') or '',
                bairro=getattr(nfe, 'entrega_xBairro', '') or '',
                cidade=mun,
                uf=uf,
                cep=getattr(nfe, 'entrega_CEP', '') or '',
            )
            dest = (getattr(nfe, 'entrega_xNome', '') or '').strip() or (
                expedicao.cliente.razao_social if expedicao.cliente_id and expedicao.cliente else ''
            )
            return {
                'destinatario': dest,
                'linha_endereco': linha,
                'cidade_uf': cidade_uf,
                'cep': cep,
                'origem': 'NF-e Saída',
            }

    cliente = expedicao.cliente if expedicao.cliente_id else None
    if cliente is not None:
        cache = getattr(cliente, '_prefetched_objects_cache', None) or {}
        if 'enderecos_entrega' in cache:
            enderecos = list(cache['enderecos_entrega'])
        else:
            enderecos = list(cliente.enderecos_entrega.order_by('-principal', 'id')[:1])
        if enderecos:
            end = enderecos[0]
            linha, cidade_uf, cep = _formatar_endereco(
                logradouro=end.logradouro,
                numero=end.numero,
                complemento=end.complemento,
                bairro=end.bairro,
                cidade=end.cidade,
                uf=end.uf,
                cep=end.cep,
            )
            if linha or cidade_uf:
                dest = (
                    f'{cliente.razao_social} ({end.identificacao})'
                    if (end.identificacao or '').strip()
                    else cliente.razao_social
                )
                return {
                    'destinatario': dest,
                    'linha_endereco': linha,
                    'cidade_uf': cidade_uf,
                    'cep': cep,
                    'origem': 'Endereço de entrega',
                }

        linha, cidade_uf, cep = _formatar_endereco(
            logradouro=cliente.logradouro,
            numero=cliente.numero,
            complemento=cliente.complemento,
            bairro=cliente.bairro,
            cidade=cliente.cidade,
            uf=cliente.uf,
            cep=cliente.cep,
        )
        return {
            'destinatario': cliente.razao_social or '',
            'linha_endereco': linha,
            'cidade_uf': cidade_uf,
            'cep': cep,
            'origem': 'Cadastro do cliente' if (linha or cidade_uf) else '',
        }

    return {
        'destinatario': '',
        'linha_endereco': '',
        'cidade_uf': '',
        'cep': '',
        'origem': '',
    }


def _truncar(texto: Any, fonte: str, tamanho: float, largura_max: float, fallback: str = '—') -> str:
    s = str(texto or '').strip()
    if not s:
        return fallback
    if stringWidth(s, fonte, tamanho) <= largura_max:
        return s
    while s and stringWidth(f'{s}…', fonte, tamanho) > largura_max:
        s = s[:-1]
    return f'{s.rstrip()}…' if s else '…'


def _fmt_data(dt) -> str:
    if not dt:
        return '—'
    if hasattr(dt, 'hour'):
        local_dt = timezone.localtime(dt) if timezone.is_aware(dt) else dt
        return local_dt.strftime('%d/%m/%Y %H:%M')
    return dt.strftime('%d/%m/%Y')


def _fmt_qtd(val) -> str:
    if val is None:
        return '0'
    s = f'{val:.3f}'.rstrip('0').rstrip('.')
    return s or '0'


def _renderizar_romaneio_pdf(expedicao: Expedicao, itens: list[ItemExpedicao], empresa: Empresa | None) -> bytes:
    largura, altura = A4
    margem_x = 14 * mm
    largura_util = largura - 2 * margem_x
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    nfe = expedicao.nfe_saida if expedicao.nfe_saida_id else None
    pv = expedicao.pedido_venda if expedicao.pedido_venda_id else None
    cliente = expedicao.cliente if expedicao.cliente_id else None
    transportadora = expedicao.transportadora if expedicao.transportadora_id else None
    endereco = resolver_endereco_entrega_expedicao(expedicao)
    oc_cliente = resolver_pedido_cliente_numero(expedicao)
    nfe_numero = str(getattr(nfe, 'numero_nfe', None) or getattr(nfe, 'numero', '') or '') if nfe else ''

    empresa_nome = (
        getattr(empresa, 'razao_social', '')
        or getattr(empresa, 'nome_fantasia', '')
        or 'NEXUS VÁLVULAS E CONEXÕES INDUSTRIAIS'
    )
    empresa_cnpj = getattr(empresa, 'cnpj', '') if empresa else ''
    empresa_tel = getattr(empresa, 'telefone', '') if empresa else ''
    emitido_em = timezone.localtime(timezone.now()).strftime('%d/%m/%Y %H:%M')

    pagina_num = 1

    def _desenhar_cabecalho() -> float:
        y = altura - 15 * mm
        pdf.setFillColor(colors.HexColor('#111827'))
        pdf.setFont('Helvetica-Bold', 12)
        pdf.drawString(margem_x, y, 'ROMANEIO DE EXPEDIÇÃO / PACKING LIST')
        pdf.setFont('Helvetica-Bold', 10)
        pdf.drawRightString(largura - margem_x, y, f'{expedicao.codigo}')

        y -= 4.8 * mm
        pdf.setFont('Helvetica', 8)
        pdf.setFillColor(colors.HexColor('#374151'))
        info_emp = empresa_nome
        if empresa_cnpj:
            info_emp += f'  |  CNPJ {empresa_cnpj}'
        if empresa_tel:
            info_emp += f'  |  Tel. {empresa_tel}'
        pdf.drawString(margem_x, y, _truncar(info_emp, 'Helvetica', 8, largura_util - 48 * mm, fallback=''))
        pdf.drawRightString(largura - margem_x, y, f'Emitido em {emitido_em}  ·  Pág. {pagina_num}')

        y -= 3.2 * mm
        pdf.setStrokeColor(colors.HexColor('#111827'))
        pdf.setLineWidth(1.0)
        pdf.line(margem_x, y, largura - margem_x, y)
        return y - 5 * mm

    def _desenhar_cabecalho_tabela(y: float) -> float:
        pdf.setFillColor(colors.HexColor('#F3F4F6'))
        pdf.rect(margem_x, y - 5.5 * mm, largura_util, 6.2 * mm, fill=1, stroke=0)
        pdf.setStrokeColor(colors.HexColor('#D1D5DB'))
        pdf.setLineWidth(0.5)
        pdf.line(margem_x, y - 5.5 * mm, largura - margem_x, y - 5.5 * mm)

        pdf.setFillColor(colors.HexColor('#111827'))
        pdf.setFont('Helvetica-Bold', 7.5)
        pdf.drawString(margem_x + 1.5 * mm, y - 3.8 * mm, '#')
        pdf.drawString(margem_x + 8 * mm, y - 3.8 * mm, 'Código')
        pdf.drawString(margem_x + 36 * mm, y - 3.8 * mm, 'Descrição / OC Item')
        pdf.drawString(margem_x + 114 * mm, y - 3.8 * mm, 'Lote / Corrida')
        pdf.drawString(margem_x + 140 * mm, y - 3.8 * mm, 'Un.')
        pdf.drawRightString(margem_x + 157 * mm, y - 3.8 * mm, 'Prev.')
        pdf.drawRightString(margem_x + 171 * mm, y - 3.8 * mm, 'Sep.')
        pdf.drawCentredString(margem_x + 177.5 * mm, y - 3.8 * mm, 'Conf.')
        return y - 6.5 * mm

    y = _desenhar_cabecalho()

    # Bloco 1: Destinatário, Endereço de Entrega e Documentos
    box_h = 31 * mm
    pdf.setStrokeColor(colors.HexColor('#D1D5DB'))
    pdf.setLineWidth(0.6)
    pdf.roundRect(margem_x, y - box_h, largura_util, box_h, 2 * mm, stroke=1, fill=0)

    col_meio = margem_x + 108 * mm
    pdf.line(col_meio, y, col_meio, y - box_h)

    ty = y - 4.8 * mm
    pdf.setFillColor(colors.HexColor('#111827'))
    pdf.setFont('Helvetica-Bold', 8)
    pdf.drawString(margem_x + 3 * mm, ty, 'DESTINATÁRIO & ENDEREÇO DE ENTREGA')
    pdf.drawString(col_meio + 3 * mm, ty, 'DOCUMENTOS & OPERAÇÃO')

    ty -= 4.8 * mm
    pdf.setFont('Helvetica-Bold', 8)
    dest_nome = endereco['destinatario'] or (cliente.razao_social if cliente else '—')
    pdf.drawString(margem_x + 3 * mm, ty, _truncar(dest_nome, 'Helvetica-Bold', 8, 102 * mm))
    pdf.setFont('Helvetica', 7.8)
    pdf.drawString(
        col_meio + 3 * mm,
        ty,
        _truncar(f'Operação: {expedicao.get_tipo_operacao_display()}  |  Status: {expedicao.get_status_display()}', 'Helvetica', 7.8, largura_util - 112 * mm),
    )

    ty -= 4.4 * mm
    pdf.setFont('Helvetica', 7.8)
    cnpj_cli = getattr(cliente, 'cnpj', '') if cliente else ''
    pdf.drawString(margem_x + 3 * mm, ty, _truncar(f'CNPJ/CPF: {cnpj_cli or "—"}', 'Helvetica', 7.8, 102 * mm))
    pdf.drawString(
        col_meio + 3 * mm,
        ty,
        _truncar(f'NF-e Saída: {nfe_numero or "—"}   |   PV: {pv.numero if pv else "—"}', 'Helvetica', 7.8, largura_util - 112 * mm),
    )

    ty -= 4.4 * mm
    pdf.drawString(
        margem_x + 3 * mm,
        ty,
        _truncar(f'End.: {endereco["linha_endereco"] or "Não informado"}', 'Helvetica', 7.8, 102 * mm),
    )
    pdf.setFont('Helvetica-Bold', 8)
    pdf.drawString(
        col_meio + 3 * mm,
        ty,
        _truncar(f'OC / Pedido do Cliente (xPed): {oc_cliente or "—"}', 'Helvetica-Bold', 8, largura_util - 112 * mm),
    )

    ty -= 4.4 * mm
    pdf.setFont('Helvetica', 7.8)
    cid_cep = '  |  '.join(
        p for p in (endereco['cidade_uf'], f'CEP {endereco["cep"]}' if endereco['cep'] else '') if p
    )
    pdf.drawString(margem_x + 3 * mm, ty, _truncar(cid_cep or 'Cidade/UF não informada', 'Helvetica', 7.8, 102 * mm))
    fat_num = expedicao.faturamento.numero_faturamento if expedicao.faturamento_id and expedicao.faturamento else ''
    pdf.drawString(
        col_meio + 3 * mm,
        ty,
        _truncar(f'Faturamento: {fat_num or "—"}   |   Prev. Entrega: {_fmt_data(expedicao.data_prevista_entrega)}', 'Helvetica', 7.8, largura_util - 112 * mm),
    )

    ty -= 4.4 * mm
    if endereco['origem']:
        pdf.setFillColor(colors.HexColor('#6B7280'))
        pdf.setFont('Helvetica', 7)
        pdf.drawString(margem_x + 3 * mm, ty, f'Origem do endereço: {endereco["origem"]}')
    pdf.setFillColor(colors.HexColor('#111827'))
    pdf.setFont('Helvetica', 7.8)
    docs_ent = []
    if expedicao.nfe_entrada_id and expedicao.nfe_entrada:
        docs_ent.append(f'NF-e Ent. {expedicao.nfe_entrada.numero}')
    if expedicao.cte_entrada_id and expedicao.cte_entrada:
        docs_ent.append(f'CT-e {expedicao.cte_entrada.numero}')
    if docs_ent:
        pdf.drawString(col_meio + 3 * mm, ty, _truncar(' · '.join(docs_ent), 'Helvetica', 7.8, largura_util - 112 * mm))

    y -= box_h + 4 * mm

    # Bloco 2: Transporte, Volumes e Pesos
    transp_h = 18 * mm
    pdf.setStrokeColor(colors.HexColor('#D1D5DB'))
    pdf.roundRect(margem_x, y - transp_h, largura_util, transp_h, 2 * mm, stroke=1, fill=0)

    ty = y - 4.6 * mm
    pdf.setFillColor(colors.HexColor('#111827'))
    pdf.setFont('Helvetica-Bold', 8)
    pdf.drawString(margem_x + 3 * mm, ty, 'TRANSPORTE & VOLUMES')

    ty -= 4.8 * mm
    pdf.setFont('Helvetica', 7.8)
    transp_nome = transportadora.razao_social if transportadora else '—'
    pdf.drawString(
        margem_x + 3 * mm,
        ty,
        _truncar(
            f'Transportadora: {transp_nome}   |   Motorista: {expedicao.motorista_nome or "—"}   |   Placa: {expedicao.placa_veiculo or "—"}',
            'Helvetica',
            7.8,
            largura_util - 6 * mm,
        ),
    )

    ty -= 4.8 * mm
    pb = f'{_fmt_qtd(expedicao.peso_bruto)} kg' if expedicao.peso_bruto is not None else '—'
    pl = f'{_fmt_qtd(expedicao.peso_liquido)} kg' if expedicao.peso_liquido is not None else '—'
    pdf.drawString(
        margem_x + 3 * mm,
        ty,
        f'Volumes: {expedicao.volumes or 0}   |   Peso Bruto: {pb}   |   Peso Líquido: {pl}   |   Prev. Retirada: {_fmt_data(expedicao.data_prevista_retirada)}',
    )

    y -= transp_h + 5 * mm

    # Bloco 3: Itens & Conferência
    pdf.setFillColor(colors.HexColor('#111827'))
    pdf.setFont('Helvetica-Bold', 8.5)
    total_conf = sum(1 for it in itens if it.conferido)
    pdf.drawString(margem_x, y, f'ITENS DA EXPEDIÇÃO ({total_conf}/{len(itens)} conferido(s))')
    y -= 2.5 * mm
    y = _desenhar_cabecalho_tabela(y)

    rodape_reserva = 58 * mm
    if not itens:
        pdf.setFont('Helvetica-Oblique', 8)
        pdf.setFillColor(colors.HexColor('#6B7280'))
        pdf.drawString(
            margem_x + 2 * mm,
            y - 4.5 * mm,
            'Sem itens discriminados nesta expedição — conferir volumes e documentos vinculados.',
        )
        y -= 10 * mm
    else:
        for idx, it in enumerate(itens, start=1):
            if y < rodape_reserva:
                pdf.showPage()
                pagina_num += 1
                y = _desenhar_cabecalho()
                y = _desenhar_cabecalho_tabela(y)

            desc = it.descricao or 'Item'
            if it.pedido_cliente_numero:
                oc_suf = f' [OC {it.pedido_cliente_numero}' + (f'/{it.pedido_cliente_item}]' if it.pedido_cliente_item else ']')
                desc = f'{desc}{oc_suf}'

            pdf.setFillColor(colors.HexColor('#111827'))
            pdf.setFont('Helvetica', 7.5)
            pdf.drawString(margem_x + 1.5 * mm, y - 3.6 * mm, str(idx))
            pdf.drawString(margem_x + 8 * mm, y - 3.6 * mm, _truncar(it.codigo_produto, 'Helvetica', 7.3, 26 * mm))
            pdf.drawString(margem_x + 36 * mm, y - 3.6 * mm, _truncar(desc, 'Helvetica', 7.5, 76 * mm))
            pdf.drawString(margem_x + 114 * mm, y - 3.6 * mm, _truncar(it.lote_corrida, 'Helvetica', 7.3, 24 * mm))
            pdf.drawString(margem_x + 140 * mm, y - 3.6 * mm, _truncar(it.unidade or 'UN', 'Helvetica', 7.3, 9 * mm))
            pdf.drawRightString(margem_x + 157 * mm, y - 3.6 * mm, _fmt_qtd(it.quantidade_prevista))
            pdf.drawRightString(margem_x + 171 * mm, y - 3.6 * mm, _fmt_qtd(it.quantidade_separada))
            pdf.drawCentredString(margem_x + 177.5 * mm, y - 3.6 * mm, 'OK' if it.conferido else 'PEND')

            pdf.setStrokeColor(colors.HexColor('#E5E7EB'))
            pdf.setLineWidth(0.4)
            pdf.line(margem_x, y - 5.2 * mm, largura - margem_x, y - 5.2 * mm)
            y -= 5.6 * mm

    # Observações operacionais (se houver espaço)
    if (expedicao.observacoes or '').strip() and y > 62 * mm:
        y -= 3 * mm
        pdf.setFillColor(colors.HexColor('#111827'))
        pdf.setFont('Helvetica-Bold', 7.8)
        pdf.drawString(margem_x, y, 'Observações:')
        pdf.setFont('Helvetica', 7.6)
        pdf.drawString(
            margem_x + 22 * mm,
            y,
            _truncar(expedicao.observacoes.replace('\n', ' '), 'Helvetica', 7.6, largura_util - 22 * mm),
        )

    # Bloco 4: Canhoto & Assinaturas (fixado no rodapé da última página)
    if y < 52 * mm:
        pdf.showPage()
        pagina_num += 1
        _desenhar_cabecalho()

    canhoto_y = 48 * mm
    pdf.setStrokeColor(colors.HexColor('#9CA3AF'))
    pdf.setLineWidth(0.7)
    pdf.roundRect(margem_x, 12 * mm, largura_util, canhoto_y - 12 * mm, 2 * mm, stroke=1, fill=0)

    cy = canhoto_y - 4.8 * mm
    pdf.setFillColor(colors.HexColor('#111827'))
    pdf.setFont('Helvetica-Bold', 8)
    pdf.drawString(margem_x + 3 * mm, cy, 'CANHOTO DE RECEBIMENTO & ASSINATURAS')

    cy -= 4.8 * mm
    pdf.setFont('Helvetica', 7.5)
    if expedicao.recebedor_nome or expedicao.canhoto_registrado_em:
        pdf.drawString(
            margem_x + 3 * mm,
            cy,
            _truncar(
                f'Recebido por: {expedicao.recebedor_nome or "—"}   |   Data/Hora: {_fmt_data(expedicao.data_hora_entrega_real or expedicao.canhoto_registrado_em)}   |   Obs.: {expedicao.canhoto_observacao or "—"}',
                'Helvetica',
                7.5,
                largura_util - 6 * mm,
            ),
        )
    else:
        pdf.drawString(
            margem_x + 3 * mm,
            cy,
            'Declaramos ter recebido os volumes e itens discriminados neste romaneio em perfeitas condições.',
        )

    # 3 linhas de assinatura
    sig_y = 20 * mm
    col_w = (largura_util - 14 * mm) / 3
    rotulos = [
        'Expedição / Conferente',
        'Motorista / Transportadora',
        'Recebedor / Destinatário (Nome, Doc., Data)',
    ]
    pdf.setStrokeColor(colors.HexColor('#374151'))
    pdf.setLineWidth(0.5)
    pdf.setFont('Helvetica', 6.8)
    for i, rotulo in enumerate(rotulos):
        x0 = margem_x + 3 * mm + i * (col_w + 4 * mm)
        pdf.line(x0, sig_y, x0 + col_w, sig_y)
        pdf.drawCentredString(x0 + col_w / 2, sig_y - 3.5 * mm, rotulo)

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def gerar_romaneio_pdf(expedicao_id: int) -> HttpResponse:
    expedicao = (
        Expedicao.objects.select_related(
            'cliente',
            'fornecedor',
            'transportadora',
            'pedido_venda',
            'faturamento',
            'nfe_saida__empresa_emitente',
            'nfe_entrada',
            'cte_entrada',
        )
        .prefetch_related(
            Prefetch(
                'cliente__enderecos_entrega',
                queryset=EnderecoEntregaCliente.objects.order_by('-principal', 'id'),
            ),
        )
        .get(pk=expedicao_id)
    )
    if expedicao.status == StatusExpedicao.CANCELADO:
        raise ExpedicaoRomaneioErro('Expedição cancelada não pode gerar romaneio.')

    itens = list(ItemExpedicao.objects.filter(expedicao_id=expedicao.pk).order_by('id'))
    empresa = getattr(expedicao.nfe_saida, 'empresa_emitente', None) if expedicao.nfe_saida_id else None
    if empresa is None:
        empresa = Empresa.objects.order_by('id').first()

    pdf = _renderizar_romaneio_pdf(expedicao, itens, empresa)
    return pdf_http_response(pdf, filename=f'romaneio-{expedicao.codigo}.pdf')
