"""Expedição redesenhada: app do motorista + canhoto assinado na tela."""

from __future__ import annotations

import uuid
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor, Transportadora
from apps.comercial.models import PedidoCompra, PedidoVenda
from apps.expedicao.models import (
    CanhotoEntrega,
    Expedicao,
    MetodoCanhoto,
    StatusExpedicao,
    TipoOperacaoExpedicao,
)
from apps.fiscal.models import NFeSaida

User = get_user_model()
PNG = b'\x89PNG\r\n\x1a\nfake-assinatura'


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class MotoristaCanhotoTelaTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminmot', 'a@mot.com', 'x')
        self.motorista = User.objects.create_user(
            'motorista1', 'm@mot.com', 'x', first_name='Carlos', last_name='Motorista',
        )
        self.outro = User.objects.create_user('motorista2', 'o@mot.com', 'x')
        self.emp = Empresa.objects.create(razao_social='Nexus Mot', cnpj=_cnpj(), uf='SP')
        self.cli = Cliente.objects.create(
            razao_social='Cliente Rota', cnpj=_cnpj(), uf='SP',
            logradouro='Rua A', numero='10', cidade='São Paulo', cep='01001000',
        )
        self.transp = Transportadora.objects.create(
            razao_social='Transp Rota', cnpj=_cnpj(), uf='SP',
            logradouro='Av B', numero='20', cidade='Guarulhos',
        )
        self.forn = Fornecedor.objects.create(
            razao_social='Fornecedor Coleta', cnpj=_cnpj(), uf='SP',
            logradouro='Rua C', numero='30', cidade='Osasco',
        )
        hoje = timezone.localdate()
        self.pedido_venda = PedidoVenda.objects.create(
            numero='PED-MOT-1', cliente=self.cli, empresa_emitente=self.emp,
            data=date.today(),
        )
        self.nfe = NFeSaida.objects.create(
            numero='9001', cliente=self.cli, data=date.today(),
        )
        self.exp_entrega = Expedicao.objects.create(
            codigo='EXP-MOT-ENT', empresa=self.emp,
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.AGUARDANDO_SEPARACAO,
            cliente=self.cli, pedido_venda=self.pedido_venda, nfe_saida=self.nfe,
            motorista_usuario=self.motorista, destino_tipo='CLIENTE',
            rota_data=hoje, rota_ordem=2, volumes=3,
        )
        self.pedido_compra = PedidoCompra.objects.create(
            numero='PC-MOT-1', empresa=self.emp, fornecedor=self.forn,
            data=date.today(),
        )
        self.exp_coleta = Expedicao.objects.create(
            codigo='EXP-MOT-COL', empresa=self.emp,
            tipo_operacao=TipoOperacaoExpedicao.RETIRADA_FORNECEDOR,
            status=StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
            fornecedor=self.forn, pedido_compra=self.pedido_compra,
            motorista_usuario=self.motorista, destino_tipo='FORNECEDOR',
            rota_data=hoje, rota_ordem=1,
        )
        self.exp_outro = Expedicao.objects.create(
            codigo='EXP-MOT-OUT', empresa=self.emp,
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.AGUARDANDO_SEPARACAO,
            cliente=self.cli, motorista_usuario=self.outro,
            destino_tipo='CLIENTE', rota_data=hoje, rota_ordem=1,
        )
        self.client = APIClient()

    def test_rota_do_motorista_so_mostra_a_dele_em_ordem(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.get('/api/motorista/rota/')
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['total_paradas'], 2)
        self.assertEqual(dados['coletas'], 1)
        self.assertEqual(dados['entregas'], 1)
        codigos = [p['codigo'] for p in dados['paradas']]
        self.assertEqual(codigos, ['EXP-MOT-COL', 'EXP-MOT-ENT'])
        coleta = dados['paradas'][0]
        self.assertTrue(coleta['eh_coleta'])
        self.assertEqual(coleta['pedido_compra_numero'], 'PC-MOT-1')
        self.assertIn('Osasco', coleta['endereco'])

    def test_gestor_ve_todas_e_filtra_por_motorista(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get('/api/motorista/rota/')
        self.assertEqual(resp.json()['total_paradas'], 3)
        resp = self.client.get(f'/api/motorista/rota/?motorista={self.outro.id}')
        self.assertEqual(resp.json()['total_paradas'], 1)

    def test_fluxo_sair_chegar_entregar_assinado_marca_nfe(self):
        self.client.force_authenticate(self.motorista)
        for acao in ('sair', 'chegar'):
            resp = self.client.post(
                f'/api/motorista/paradas/{self.exp_entrega.id}/acao/',
                {'acao': acao, 'latitude': '-23.5505', 'longitude': '-46.6333'},
                format='json',
            )
            self.assertEqual(resp.status_code, 200, resp.content)
        self.exp_entrega.refresh_from_db()
        self.assertEqual(self.exp_entrega.status, StatusExpedicao.CHEGOU_LOCAL)
        self.assertIsNotNone(self.exp_entrega.saiu_em)
        self.assertIsNotNone(self.exp_entrega.chegou_em)

        resp = self.client.post(
            f'/api/motorista/paradas/{self.exp_entrega.id}/concluir/',
            {
                'recebedor_nome': 'Maria Recebedora',
                'recebedor_documento': '123.456.789-00',
                'latitude': '-23.5505', 'longitude': '-46.6333',
                'assinatura': SimpleUploadedFile('assinatura.png', PNG, 'image/png'),
                'foto': SimpleUploadedFile('foto.jpg', PNG, 'image/jpeg'),
            },
            format='multipart',
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.exp_entrega.refresh_from_db()
        self.nfe.refresh_from_db()
        self.assertEqual(self.exp_entrega.status, StatusExpedicao.ENTREGUE_CLIENTE)
        self.assertIsNotNone(self.nfe.entregue_em)
        self.assertEqual(self.nfe.entrega_local_tipo, 'CLIENTE')
        self.assertEqual(self.nfe.entrega_recebedor_nome, 'Maria Recebedora')
        canhoto = CanhotoEntrega.objects.get(expedicao=self.exp_entrega)
        self.assertEqual(canhoto.metodo, MetodoCanhoto.TELA)
        self.assertEqual(canhoto.local_tipo, 'CLIENTE')
        self.assertTrue(canhoto.assinatura.name)
        self.assertTrue(canhoto.foto.name)
        download = self.client.get(f'/api/canhotos/{canhoto.id}/assinatura/')
        self.assertEqual(download.status_code, 200)

    def test_entrega_transportadora_marca_nfe_entregue_na_transportadora(self):
        exp = Expedicao.objects.create(
            codigo='EXP-MOT-TR', empresa=self.emp,
            tipo_operacao=TipoOperacaoExpedicao.RETIRADA_FORNECEDOR_TRANSPORTADORA,
            status=StatusExpedicao.EM_TRANSITO,
            cliente=self.cli, transportadora=self.transp, nfe_saida=self.nfe,
            motorista_usuario=self.motorista, destino_tipo='TRANSPORTADORA',
            rota_data=timezone.localdate(), rota_ordem=3,
        )
        self.client.force_authenticate(self.motorista)
        resp = self.client.post(
            f'/api/motorista/paradas/{exp.id}/concluir/',
            {
                'recebedor_nome': 'Conferente Transp',
                'assinatura': SimpleUploadedFile('a.png', PNG, 'image/png'),
            },
            format='multipart',
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        exp.refresh_from_db()
        self.nfe.refresh_from_db()
        self.assertEqual(exp.status, StatusExpedicao.ENTREGUE_TRANSPORTADORA)
        self.assertEqual(self.nfe.entrega_local_tipo, 'TRANSPORTADORA')

    def test_coleta_com_pedido_compra(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.post(
            f'/api/motorista/paradas/{self.exp_coleta.id}/concluir/',
            {
                'recebedor_nome': 'Expedidor Fornecedor',
                'assinatura': SimpleUploadedFile('a.png', PNG, 'image/png'),
            },
            format='multipart',
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.exp_coleta.refresh_from_db()
        self.assertEqual(self.exp_coleta.status, StatusExpedicao.RETIRADO_FORNECEDOR)
        self.assertIsNotNone(self.exp_coleta.data_hora_retirada_real)
        canhoto = CanhotoEntrega.objects.get(expedicao=self.exp_coleta)
        self.assertEqual(canhoto.local_tipo, 'FORNECEDOR')

    def test_sem_assinatura_e_parada_de_outro_sao_recusados(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.post(
            f'/api/motorista/paradas/{self.exp_entrega.id}/concluir/',
            {'recebedor_nome': 'Sem Assinatura'}, format='multipart',
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            f'/api/motorista/paradas/{self.exp_outro.id}/acao/',
            {'acao': 'sair'}, format='json',
        )
        self.assertEqual(resp.status_code, 400)

    def test_ocorrencia_e_reordenar(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.post(
            f'/api/motorista/paradas/{self.exp_coleta.id}/acao/',
            {'acao': 'ocorrencia', 'descricao': 'Fornecedor sem mercadoria pronta.'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.exp_coleta.refresh_from_db()
        self.assertEqual(self.exp_coleta.status, StatusExpedicao.OCORRENCIA)

        self.client.force_authenticate(self.admin)
        resp = self.client.post(
            '/api/motorista/rota/reordenar/',
            {'ids': [self.exp_entrega.id, self.exp_coleta.id]}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.exp_entrega.refresh_from_db()
        self.assertEqual(self.exp_entrega.rota_ordem, 1)

    def test_resumo_painel_tem_kpis_uteis(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get('/api/expedicoes/resumo/')
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        for chave in (
            'rota_hoje', 'coletas_hoje', 'entregues_hoje',
            'canhotos_pendentes', 'sem_motorista',
        ):
            self.assertIn(chave, dados)
        self.assertGreaterEqual(dados['rota_hoje'], 3)
