"""Expedição Fase 1B.4 — Romaneio PDF, etiqueta 62x100mm evoluída, Canhoto e reversibilidade 0004."""

from __future__ import annotations

import tempfile
import uuid
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa, EnderecoEntregaCliente, Transportadora
from apps.comercial.models import PedidoVenda
from apps.expedicao.models import (
    Expedicao,
    ExpedicaoEvento,
    ItemExpedicao,
    StatusExpedicao,
    TipoEventoExpedicao,
    TipoOperacaoExpedicao,
)
from apps.fiscal.models import NFeSaida


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.'
        f'{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-'
        f'{int(h[8:10], 16) % 97:02d}'
    )


class ExpedicaoFase1b4Tests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'exp1b4_{uuid.uuid4().hex[:6]}', 'exp1b4@test.com', 'secret')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            nome_fantasia='NEXUS VALVULAS',
            cnpj=_cnpj(),
            telefone='(11) 4000-0000',
            email='contato@nexusvalvulas.com.br',
            site='www.nexusvalvulas.com.br',
            uf='SP',
        )
        self.cliente = Cliente.objects.create(
            razao_social='PETROQUIMICA SUL S/A',
            cnpj=_cnpj(),
            logradouro='Av. Industrial',
            numero='100',
            cidade='Santos',
            uf='SP',
            cep='11010-000',
        )
        self.endereco_entrega = EnderecoEntregaCliente.objects.create(
            cliente=self.cliente,
            identificacao='Planta Paulínia',
            logradouro='Rod. SP-332',
            numero='Km 132',
            bairro='Cascata',
            cidade='Paulínia',
            uf='SP',
            cep='13140-000',
            principal=True,
        )
        self.transportadora = Transportadora.objects.create(
            razao_social='TRANSVALVE LOGISTICA LTDA',
            cnpj=_cnpj(),
        )
        self.pv = PedidoVenda.objects.create(
            numero='PV-1B4-0001',
            cliente=self.cliente,
            data=date(2026, 12, 7),
            pedido_cliente_numero='OC-PV-4410',
        )
        self.nfe = NFeSaida.objects.create(
            numero='61001',
            numero_nfe='61001',
            data=date(2026, 12, 7),
            cliente=self.cliente,
            transportadora=self.transportadora,
            empresa_emitente=self.empresa,
            pedido_venda=self.pv,
            pedido_cliente_numero='OC-ROM-4410',
            numeracao_volumes='VOL-61001',
            entrega_xNome='PETROQUIMICA SUL - PORTARIA 2',
            entrega_xLgr='Av. das Refinarias',
            entrega_nro='500',
            entrega_xBairro='Distrito Industrial',
            entrega_xMun='Campinas',
            entrega_UF='SP',
            entrega_CEP='13050000',
            status='AUTORIZADA',
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
        )
        self.expedicao = Expedicao.objects.create(
            codigo='EXP-20261207-1B40',
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.EM_TRANSITO,
            cliente=self.cliente,
            transportadora=self.transportadora,
            pedido_venda=self.pv,
            nfe_saida=self.nfe,
            motorista_nome='Roberto Silva',
            placa_veiculo='EXP1B40',
            volumes=2,
            peso_bruto=Decimal('180.500'),
            peso_liquido=Decimal('170.000'),
        )
        self.item = ItemExpedicao.objects.create(
            expedicao=self.expedicao,
            codigo_produto='VG-400-300',
            descricao='Válvula Gaveta 4" Classe 300',
            unidade='UN',
            lote_corrida='COR-1B4-01',
            pedido_cliente_numero='OC-ROM-4410',
            pedido_cliente_item='00010',
            quantidade_prevista=Decimal('3.000'),
            quantidade_separada=Decimal('3.000'),
            conferido=True,
        )

    def test_romaneio_pdf_endereco_entrega_xped_itens_assinaturas_e_bloqueio_cancelada(self):
        r = self.client.get(f'/api/expedicoes/{self.expedicao.pk}/romaneio-pdf/')
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r['Content-Type'], 'application/pdf')
        self.assertTrue(r.content.startswith(b'%PDF'))

        reader = PdfReader(BytesIO(r.content))
        self.assertEqual(len(reader.pages), 1)
        box = reader.pages[0].mediabox
        self.assertAlmostEqual(float(box.width), float(A4[0]), delta=1.0)
        self.assertAlmostEqual(float(box.height), float(A4[1]), delta=1.0)

        texto = '\n'.join(p.extract_text() or '' for p in reader.pages)
        self.assertIn('ROMANEIO DE EXPEDIÇÃO / PACKING LIST', texto)
        self.assertIn('EXP-20261207-1B40', texto)
        self.assertIn('OC-ROM-4410', texto)
        self.assertIn('Campinas/SP', texto)
        self.assertIn('Av. das Refinarias, 500', texto)
        self.assertIn('Válvula Gaveta 4" Classe 300', texto)
        self.assertIn('COR-1B4-01', texto)
        self.assertIn('CANHOTO DE RECEBIMENTO & ASSINATURAS', texto)
        self.assertIn('Expedição / Conferente', texto)
        self.assertIn('Recebedor / Destinatário', texto)

        # Não altera NF-e nem Pedido de Venda
        self.nfe.refresh_from_db()
        self.assertEqual(self.nfe.pedido_cliente_numero, 'OC-ROM-4410')

        # Expedição cancelada não gera romaneio
        exp_canc = Expedicao.objects.create(
            codigo='EXP-CANC-1B4',
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.CANCELADO,
            cliente=self.cliente,
        )
        r_canc = self.client.get(f'/api/expedicoes/{exp_canc.pk}/romaneio-pdf/')
        self.assertEqual(r_canc.status_code, status.HTTP_400_BAD_REQUEST)

    def test_etiqueta_termica_preserva_62x100mm_e_exibe_cidade_uf_e_oc(self):
        r = self.client.post(f'/api/expedicoes/{self.expedicao.pk}/etiquetas-pdf/')
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r['Content-Type'], 'application/pdf')

        reader = PdfReader(BytesIO(r.content))
        self.assertEqual(len(reader.pages), 2)
        box = reader.pages[0].mediabox
        self.assertAlmostEqual(float(box.width), float(62 * mm), delta=0.5)
        self.assertAlmostEqual(float(box.height), float(100 * mm), delta=0.5)

        texto = reader.pages[0].extract_text() or ''
        self.assertIn('VOLUME 1/2', texto)
        self.assertIn('Campinas/SP', texto)
        self.assertIn('OC-ROM-4410', texto)
        self.assertIn('VOL-61001', texto)
        self.assertNotIn(self.expedicao.codigo, texto)

    def test_registro_canhoto_com_anexo_auditoria_pii_e_marcar_entregue(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                arquivo = SimpleUploadedFile(
                    'canhoto_assinado.pdf',
                    b'%PDF-1.4 comprovante assinado',
                    content_type='application/pdf',
                )
                r = self.client.post(
                    f'/api/expedicoes/{self.expedicao.pk}/canhoto/',
                    {
                        'recebedor_nome': 'Marcos Portaria',
                        'recebedor_documento': '12.345.678-9',
                        'canhoto_observacao': 'Recebido sem avarias',
                        'marcar_entregue': 'true',
                        'canhoto_arquivo': arquivo,
                    },
                    format='multipart',
                )
                self.assertEqual(r.status_code, status.HTTP_200_OK, r.data)
                self.assertEqual(r.data['status'], StatusExpedicao.ENTREGUE_CLIENTE)
                self.assertTrue(r.data['possui_canhoto'])
                self.assertEqual(r.data['recebedor_nome'], 'Marcos Portaria')
                self.assertIsNotNone(r.data['data_hora_entrega_real'])
                self.assertTrue(r.data['canhoto_arquivo_nome'].endswith('.pdf'))

                # Evento CANHOTO_REGISTRADO criado sem expor documento PII no texto
                ev = ExpedicaoEvento.objects.filter(
                    expedicao=self.expedicao,
                    tipo=TipoEventoExpedicao.CANHOTO_REGISTRADO,
                ).first()
                self.assertIsNotNone(ev)
                self.assertIn('Marcos Portaria', ev.descricao)
                self.assertNotIn('12.345.678-9', ev.descricao)

                # Auditoria mascara recebedor_documento e canhoto_observacao
                aud = RegistroAuditoria.objects.filter(
                    app_label='expedicao',
                    model_name='expedicao',
                    object_id=self.expedicao.pk,
                    acao='expedicao_canhoto_registrado',
                ).first()
                self.assertIsNotNone(aud)
                self.assertEqual(aud.alteracoes['recebedor_documento'], {'sensivel': True, 'alterado': True})
                self.assertEqual(aud.alteracoes['canhoto_observacao'], {'sensivel': True, 'alterado': True})

                # Download do arquivo anexado funciona autenticado
                r_arq = self.client.get(f'/api/expedicoes/{self.expedicao.pk}/canhoto-arquivo/')
                self.assertEqual(r_arq.status_code, status.HTTP_200_OK)
                self.assertEqual(r_arq.content, b'%PDF-1.4 comprovante assinado')

                # Rejeita extensão inválida
                invalido = SimpleUploadedFile('virus.exe', b'MZ', content_type='application/octet-stream')
                r_inv = self.client.post(
                    f'/api/expedicoes/{self.expedicao.pk}/canhoto/',
                    {'recebedor_nome': 'Teste', 'canhoto_arquivo': invalido},
                    format='multipart',
                )
                self.assertEqual(r_inv.status_code, status.HTTP_400_BAD_REQUEST)


class ExpedicaoMigration0004ReversibilidadeTests(TransactionTestCase):
    def _colunas_expedicao(self) -> set[str]:
        with connection.cursor() as cursor:
            return {
                col.name
                for col in connection.introspection.get_table_description(cursor, 'expedicao_expedicao')
            }

    def test_migrate_reversivel_0004_para_0003_e_reaplicacao(self):
        executor = MigrationExecutor(connection)
        leaf_nodes = list(executor.loader.graph.leaf_nodes('expedicao'))

        self.assertIn('recebedor_nome', self._colunas_expedicao())
        self.assertIn('canhoto_arquivo', self._colunas_expedicao())
        try:
            executor.migrate([('expedicao', '0003_item_expedicao')])
            executor.loader.build_graph()
            self.assertNotIn('recebedor_nome', self._colunas_expedicao())
            self.assertNotIn('canhoto_arquivo', self._colunas_expedicao())

            executor.migrate([('expedicao', '0004_expedicao_canhoto')])
            executor.loader.build_graph()
            self.assertIn('recebedor_nome', self._colunas_expedicao())
            self.assertIn('canhoto_arquivo', self._colunas_expedicao())
        finally:
            executor.migrate(leaf_nodes)
            executor.loader.build_graph()
