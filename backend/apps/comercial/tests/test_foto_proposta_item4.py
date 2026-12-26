"""Item 4: foto do produto na proposta (serializer + PDF) e meta da empresa."""

import io
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from apps.cadastros.models import Cliente, Empresa
from apps.comercial.comissoes_metas import painel_comissoes
from apps.comercial.models import ItemProposta, MetaVendedor, Proposta
from apps.comercial.proposta_pdf import gerar_proposta_pdf_bytes
from apps.comercial.serializers import ItemPropostaSerializer
from apps.produtos.models import Produto


def _png():
    buf = io.BytesIO()
    Image.new('RGB', (40, 40), (200, 80, 20)).save(buf, format='PNG')
    return SimpleUploadedFile('foto.png', buf.getvalue(), content_type='image/png')


class FotoPropostaTest(TestCase):
    def setUp(self):
        self.emp = Empresa.objects.create(razao_social='Emp Foto', cnpj='88.888.888/0001-88')
        self.cliente = Cliente.objects.create(razao_social='Cli Foto', cnpj='99.999.999/0001-99')
        self.produto = Produto.objects.create(descricao='Valvula com foto', foto=_png())
        self.proposta = Proposta.objects.create(
            numero='PROP-FOTO1', empresa_emitente=self.emp, cliente=self.cliente,
            data=date(2026, 12, 20), validade=date(2027, 1, 20), valor_total=Decimal('100'),
        )
        self.item = ItemProposta.objects.create(
            proposta=self.proposta, produto=self.produto,
            quantidade=Decimal('2'), valor_unitario=Decimal('50'),
        )

    def test_serializer_expoe_foto(self):
        dados = ItemPropostaSerializer(self.item).data
        self.assertIn('produtos/fotos/', dados['produto_foto_url'])

    def test_pdf_com_foto_gera(self):
        pdf = gerar_proposta_pdf_bytes(self.proposta)
        self.assertTrue(pdf.startswith(b'%PDF'))
        # Imagem embutida aumenta o arquivo vs. proposta sem foto.
        self.produto.foto = None
        self.produto.save()
        pdf_sem = gerar_proposta_pdf_bytes(self.proposta)
        self.assertGreater(len(pdf), len(pdf_sem))

    def test_meta_empresa_no_painel(self):
        MetaVendedor.objects.create(
            vendedor=None, empresa=self.emp, competencia=date(2026, 12, 1),
            valor_meta=Decimal('100000'),
        )
        painel = painel_comissoes(
            competencia=date(2026, 12, 1), empresa_ids=[self.emp.id]
        )
        self.assertEqual(len(painel['metas_empresa']), 1)
        self.assertEqual(
            Decimal(painel['metas_empresa'][0]['falta_para_meta']), Decimal('100000')
        )
