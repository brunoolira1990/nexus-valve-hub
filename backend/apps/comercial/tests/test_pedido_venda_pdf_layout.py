"""Layout compacto do PDF do Pedido de Venda — paginação e rodapé."""

from __future__ import annotations

import io
import uuid
from datetime import date
from decimal import Decimal

from django.test import TestCase
from pypdf import PdfReader

from apps.cadastros.models import Cliente, Empresa
from apps.comercial.models import ItemPedidoVenda, PedidoVenda
from apps.comercial.pedido_venda_pdf import gerar_pedido_venda_pdf_bytes
from apps.produtos.models import FamiliaProduto, Produto


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'


def _produto(suf: str) -> Produto:
    u = uuid.uuid4().hex[:4].upper()
    fam = FamiliaProduto.objects.create(
        codigo_figura=f'L{u}{suf}'[:12],
        descricao_base='Fam',
        tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
        categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
    )
    return Produto.objects.create(
        familia=fam,
        descricao=f'Item layout {suf}',
        modo_codigo=Produto.ModoCodigo.MANUAL,
        codigo_completo=f'PV-LAY-{suf}-{uuid.uuid4().hex[:6]}',
        unidade='PC',
        ncm='84818200',
    )


def _pedido_com_itens(qtd_itens: int, *, observacoes_comerciais: str = '') -> PedidoVenda:
    emp = Empresa.objects.create(razao_social='Emit Layout', cnpj=_cnpj(), uf='SP')
    cli = Cliente.objects.create(razao_social='Cli Layout', cnpj=_cnpj(), uf='SP')
    pedido = PedidoVenda.objects.create(
        numero=f'PV-LAY-{uuid.uuid4().hex[:6]}',
        empresa_emitente=emp,
        cliente=cli,
        data=date.today(),
        status='ABERTO',
        vendedor='Vendedor Layout',
        condicao_pagamento_texto='30',
        valor_total=Decimal(str(100 * qtd_itens)),
        observacoes_comerciais=observacoes_comerciais,
    )
    for i in range(qtd_itens):
        ItemPedidoVenda.objects.create(
            pedido=pedido,
            produto=_produto(f'{i:02d}'),
            quantidade=Decimal('1'),
            valor_unitario=Decimal('100'),
            unidade_negociada='PC',
        )
    return pedido


def _page_count(pdf_bytes: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf_bytes)).pages)


def _pdf_text(pdf_bytes: bytes) -> str:
    return ''.join(page.extract_text() or '' for page in PdfReader(io.BytesIO(pdf_bytes)).pages)


class PedidoVendaPdfLayoutTests(TestCase):
    def test_pdf_ate_dez_itens_curtos_cabe_em_uma_pagina(self):
        for n in (3, 5, 10):
            with self.subTest(itens=n):
                pedido = _pedido_com_itens(n)
                pages = _page_count(gerar_pedido_venda_pdf_bytes(pedido))
                self.assertEqual(pages, 1, f'esperado 1 página com {n} item(ns), obtido {pages}')

    def test_pdf_poucos_itens_cabe_em_uma_pagina(self):
        for n in (1, 2):
            with self.subTest(itens=n):
                pedido = _pedido_com_itens(n)
                pages = _page_count(gerar_pedido_venda_pdf_bytes(pedido))
                self.assertEqual(pages, 1, f'esperado 1 página com {n} item(ns), obtido {pages}')

    def test_pdf_dez_itens_totais_na_primeira_pagina(self):
        pedido = _pedido_com_itens(10)
        reader = PdfReader(io.BytesIO(gerar_pedido_venda_pdf_bytes(pedido)))
        self.assertEqual(len(reader.pages), 1)
        texto = (reader.pages[0].extract_text() or '').replace('\n', ' ').upper()
        self.assertIn('VALOR TOTAL FINAL', texto)

    def test_pdf_totais_na_mesma_pagina_dos_itens(self):
        pedido = _pedido_com_itens(2)
        reader = PdfReader(io.BytesIO(gerar_pedido_venda_pdf_bytes(pedido)))
        self.assertEqual(len(reader.pages), 1)
        texto = reader.pages[0].extract_text() or ''
        self.assertIn('VALOR TOTAL FINAL', texto.replace('\n', ' ').upper())

    def test_pdf_muitos_itens_pagina_corretamente(self):
        pedido = _pedido_com_itens(12)
        pages = _page_count(gerar_pedido_venda_pdf_bytes(pedido))
        self.assertGreaterEqual(pages, 2, 'pedido com 12+ itens deve usar mais de uma página')

    def test_pdf_observacao_longa_pode_paginar_sem_cortar(self):
        obs = 'Observação operacional longa. ' * 40
        pedido = _pedido_com_itens(3, observacoes_comerciais=obs)
        pdf_bytes = gerar_pedido_venda_pdf_bytes(pedido)
        texto = _pdf_text(pdf_bytes)
        self.assertIn('Observação operacional longa', texto)
        self.assertGreaterEqual(_page_count(pdf_bytes), 1)

    def test_pdf_tabela_compacta_exibe_ncm_e_faturamento_inline(self):
        pedido = _pedido_com_itens(3)
        texto = _pdf_text(gerar_pedido_venda_pdf_bytes(pedido))
        self.assertIn('NCM:', texto)
        self.assertIn('Ped:', texto)
        self.assertIn('Cód.', texto)

    def test_pdf_condicoes_essenciais_e_faturamento_nos_itens(self):
        pedido = _pedido_com_itens(1)
        texto = _pdf_text(gerar_pedido_venda_pdf_bytes(pedido))
        self.assertIn('Vendedor', texto)
        self.assertIn('Forma de pagamento', texto)
        self.assertIn('Prazo de entrega', texto)
        self.assertNotIn('Valor faturado', texto)
        # Layout atual (decisão do Bruno em 18/12/2026): a nota do item traz
        # o estado do faturamento na forma completa ('Faturada'/'Pendente'),
        # sem a palavra 'faturamento'.
        self.assertIn('Faturada', texto)
        self.assertIn('Pendente', texto)
        self.assertIn('Qtd. pedida', texto)

    def test_fracoes_colunas_itens_somam_largura_util(self):
        from apps.core.pdf.components import pedido_venda_items_batch_col_fracs

        self.assertAlmostEqual(sum(pedido_venda_items_batch_col_fracs()), 1.0, places=6)

    def test_tabela_itens_ocupa_largura_util_do_frame(self):
        from decimal import Decimal

        from apps.core.pdf.base import default_page_content_width
        from apps.core.pdf.components import build_pedido_venda_items_batch_table
        from apps.core.pdf.styles import base_paragraph_styles

        page_w = default_page_content_width()
        _ph, ph_small, *_rest = base_paragraph_styles()
        linha = {
            'codigo': 'COD-1',
            'descricao': 'Produto teste',
            'descricao_markup': False,
            'unidade': 'PC',
            'qtd_txt': '1',
            'valor_unit': Decimal('100'),
            'valor_produtos': Decimal('100'),
            'desconto': Decimal('0'),
            'ipi': Decimal('0'),
            'icms_st': Decimal('0'),
            'total': Decimal('100'),
            'nota_rodape': '',
        }
        tbl = build_pedido_venda_items_batch_table(
            page_w=page_w,
            ph_small=ph_small,
            linhas=[linha],
            readable_compact=True,
            descricao_largura_total=True,
        )
        self.assertAlmostEqual(sum(tbl._colWidths), page_w, delta=0.5)
