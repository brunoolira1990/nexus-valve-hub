"""Onda 2, Módulo 5 - canhoto digital: registro, busca, escopo e integração."""

from __future__ import annotations

import uuid
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.comercial.models import PedidoVenda
from apps.expedicao.models import (
    CanhotoEntrega,
    Expedicao,
    StatusCanhoto,
    TipoOperacaoExpedicao,
)
from apps.fiscal.models import NFeSaida

User = get_user_model()


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class CanhotoDigitalOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminm5', 'a@m5.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.emp = Empresa.objects.create(razao_social='Emit M5', cnpj=_cnpj(), uf='SP')
        self.emp2 = Empresa.objects.create(razao_social='Emit2 M5', cnpj=_cnpj(), uf='RJ')
        self.cli = Cliente.objects.create(
            razao_social='Cliente Canhoto M5', nome_fantasia='Canhoto M5',
            cnpj=_cnpj(), uf='SP',
        )
        self.pedido = PedidoVenda.objects.create(
            numero='PED-M5-001', cliente=self.cli,
            empresa_emitente=self.emp, data=date.today(),
        )
        self.nfe = NFeSaida.objects.create(
            numero='469-M5', cliente=self.cli, data=date.today(),
        )
        self.expedicao = Expedicao.objects.create(
            codigo='EXP-M5-001',
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            cliente=self.cli, pedido_venda=self.pedido, nfe_saida=self.nfe,
        )

    def test_cria_pendente_e_recebido_com_vinculos_herdados(self):
        resp = self.client.post('/api/canhotos/', {
            'expedicao': self.expedicao.id, 'status': 'PENDENTE',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        dados = resp.json()
        self.assertEqual(dados['cliente'], self.cli.id)
        self.assertEqual(dados['pedido_venda'], self.pedido.id)
        self.assertEqual(dados['nfe_saida'], self.nfe.id)
        self.assertEqual(dados['pedido_venda_numero'], 'PED-M5-001')
        self.assertEqual(dados['nfe_saida_numero'], '469-M5')

        resp = self.client.post('/api/canhotos/', {
            'expedicao': self.expedicao.id, 'status': 'RECEBIDO',
            'recebedor_nome': 'Maria Recebedora', 'recebedor_documento': '123.456.789-00',
            'observacao': 'Entregue sem avaria.',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['status_label'], 'Recebido')

    def test_recebido_sem_recebedor_eh_recusado(self):
        resp = self.client.post('/api/canhotos/', {
            'expedicao': self.expedicao.id, 'status': 'RECEBIDO',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_upload_foto_e_download(self):
        arquivo = SimpleUploadedFile(
            'canhoto.png', b'\x89PNG\r\n\x1a\nfake', content_type='image/png',
        )
        resp = self.client.post('/api/canhotos/', {
            'expedicao': self.expedicao.id, 'status': 'RECEBIDO',
            'recebedor_nome': 'João Porteiro', 'arquivo': arquivo,
        }, format='multipart')
        self.assertEqual(resp.status_code, 201, resp.content)
        canhoto_id = resp.json()['id']
        self.assertTrue(resp.json()['arquivo_url'].endswith(f'/api/canhotos/{canhoto_id}/arquivo/'))
        download = self.client.get(f'/api/canhotos/{canhoto_id}/arquivo/')
        self.assertEqual(download.status_code, 200)

    def test_upload_formato_invalido_eh_recusado(self):
        arquivo = SimpleUploadedFile('canhoto.exe', b'MZ', content_type='application/octet-stream')
        resp = self.client.post('/api/canhotos/', {
            'status': 'PENDENTE', 'arquivo': arquivo,
        }, format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_busca_por_nfe_pedido_cliente_e_filtro_status(self):
        CanhotoEntrega.objects.create(
            expedicao=self.expedicao, cliente=self.cli, pedido_venda=self.pedido,
            nfe_saida=self.nfe, status=StatusCanhoto.DIVERGENCIA,
            recebedor_nome='Carlos Divergente', observacao='Faltou 1 volume.',
        )
        CanhotoEntrega.objects.create(status=StatusCanhoto.PENDENTE)
        for termo in ('469-M5', 'PED-M5', 'Canhoto M5', 'Divergente'):
            resp = self.client.get('/api/canhotos/', {'search': termo})
            self.assertEqual(resp.status_code, 200)
            resultados = resp.json().get('results', resp.json())
            self.assertEqual(len(resultados), 1, termo)
        resp = self.client.get('/api/canhotos/', {'status': 'PENDENTE'})
        resultados = resp.json().get('results', resp.json())
        self.assertEqual(len(resultados), 1)
        resumo = self.client.get('/api/canhotos/resumo/').json()
        self.assertEqual(resumo, {
            'pendentes': 1, 'recebidos': 0, 'divergencias': 1, 'total': 2,
        })

    def test_escopo_empresa_explicito_filtra(self):
        CanhotoEntrega.objects.create(empresa=self.emp, status=StatusCanhoto.PENDENTE)
        CanhotoEntrega.objects.create(empresa=self.emp2, status=StatusCanhoto.PENDENTE)
        resp = self.client.get('/api/canhotos/', HTTP_X_EMPRESA_ID=str(self.emp.id))
        resultados = resp.json().get('results', resp.json())
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]['empresa'], self.emp.id)

    def test_registro_rapido_na_expedicao_gera_canhoto_historico(self):
        resp = self.client.post(f'/api/expedicoes/{self.expedicao.id}/canhoto/', {
            'recebedor_nome': 'Ana Almoxarifado', 'marcar_entregue': False,
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        canhoto = CanhotoEntrega.objects.get(expedicao=self.expedicao)
        self.assertEqual(canhoto.status, StatusCanhoto.RECEBIDO)
        self.assertEqual(canhoto.recebedor_nome, 'Ana Almoxarifado')
        self.assertEqual(canhoto.pedido_venda_id, self.pedido.id)
        self.assertEqual(canhoto.nfe_saida_id, self.nfe.id)

    def test_sem_autenticacao_eh_recusado(self):
        anon = APIClient()
        self.assertIn(anon.get('/api/canhotos/').status_code, (401, 403))
