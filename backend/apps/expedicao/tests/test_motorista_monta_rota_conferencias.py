"""Motorista monta a própria rota + duas conferências + perfil (26/12/2026)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor, Transportadora
from apps.comercial.models import ItemPedidoCompra, PedidoCompra, PedidoVenda
from apps.core.rbac import modulos_do_usuario, usuario_eh_motorista
from apps.expedicao.models import Expedicao, ItemExpedicao, StatusExpedicao
from apps.fiscal.models import ItemNFeSaida, NFeSaida
from apps.produtos.models import Produto

User = get_user_model()


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class MotoristaMontaRotaTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminrota', 'a@rota.com', 'x')
        self.motorista = User.objects.create_user(
            'carlosrota', 'c@rota.com', 'x', first_name='Carlos', last_name='Rota',
        )
        grupo, _ = Group.objects.get_or_create(name='motorista')
        self.motorista.groups.add(grupo)
        self.outro = User.objects.create_user('outrorota', 'o@rota.com', 'x')
        self.emp = Empresa.objects.create(razao_social='Nexus Rota', cnpj=_cnpj(), uf='SP')
        self.cli = Cliente.objects.create(
            razao_social='Cliente Entrega', cnpj=_cnpj(), uf='SP',
            logradouro='Rua A', numero='10', cidade='São Paulo',
        )
        self.transp = Transportadora.objects.create(
            razao_social='Transp Entrega', cnpj=_cnpj(), uf='SP',
        )
        self.forn = Fornecedor.objects.create(
            razao_social='Fornecedor Coleta', cnpj=_cnpj(), uf='SP',
            logradouro='Rua C', numero='30', cidade='Osasco',
        )
        self.produto = Produto.objects.create(modo_codigo=Produto.ModoCodigo.MANUAL, descricao='Valvula esfera 2 pol', codigo_completo='VE-ROTA-1', unidade='UN')
        self.pv = PedidoVenda.objects.create(
            numero='PED-ROTA-1', cliente=self.cli, empresa_emitente=self.emp,
            data=date.today(),
        )
        self.nfe = NFeSaida.objects.create(
            numero='9101', cliente=self.cli, transportadora=self.transp,
            pedido_venda=self.pv, empresa_emitente=self.emp, data=date.today(),
        )
        ItemNFeSaida.objects.create(
            nf=self.nfe, produto=self.produto, quantidade=Decimal('4'), valor=Decimal('100'),
        )
        self.pc = PedidoCompra.objects.create(
            numero='PC-ROTA-1', empresa=self.emp, fornecedor=self.forn,
            data=date.today(),
        )
        ItemPedidoCompra.objects.create(
            pedido=self.pc, produto=self.produto, quantidade=Decimal('7'),
            valor_unitario=Decimal('10'),
        )
        self.client = APIClient()
        self.hoje = timezone.localdate().isoformat()

    def test_perfil_motorista_so_rota_e_canhotos(self):
        self.assertTrue(usuario_eh_motorista(self.motorista))
        self.assertEqual(modulos_do_usuario(self.motorista), ['estoque-logistica'])
        self.client.force_authenticate(self.motorista)
        resp = self.client.get('/api/motorista/rota/', {'data': self.hoje})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['eh_motorista'])
        # Fora do módulo da rota: barrado.
        resp = self.client.get('/api/clientes/')
        self.assertIn(resp.status_code, (403, 404))

    def test_motorista_adiciona_entrega_com_itens_da_nota(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['motorista_usuario'], self.motorista.pk)
        self.assertEqual(resp.data['itens_total'], 1)
        self.assertEqual(resp.data['itens'][0]['quantidade_prevista'], '4.000')
        exp = Expedicao.objects.get(nfe_saida=self.nfe)
        self.assertEqual(exp.status, StatusExpedicao.AGUARDANDO_SEPARACAO)
        # Adicionar de novo não duplica: assume a mesma parada.
        resp2 = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
        }, format='json')
        self.assertEqual(resp2.status_code, 201)
        self.assertEqual(resp2.data['id'], resp.data['id'])
        self.assertEqual(Expedicao.objects.filter(nfe_saida=self.nfe).count(), 1)

    def test_motorista_adiciona_coleta_com_itens_do_pedido_compra(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'pedido_compra', 'documento_id': self.pc.pk,
            'data': self.hoje,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['eh_coleta'])
        self.assertEqual(resp.data['itens'][0]['quantidade_prevista'], '7.000')
        item = ItemExpedicao.objects.get(expedicao__pedido_compra=self.pc)
        self.assertIsNotNone(item.item_pedido_compra_id)

    def test_documento_na_rota_de_outro_motorista_nao_assume(self):
        Expedicao.objects.create(
            codigo='EXP-ROTA-OUTRO', empresa=self.emp,
            tipo_operacao='ESTOQUE_PROPRIO',
            status=StatusExpedicao.AGUARDANDO_SEPARACAO,
            cliente=self.cli, nfe_saida=self.nfe,
            motorista_usuario=self.outro, destino_tipo='CLIENTE',
            rota_data=timezone.localdate(),
        )
        self.client.force_authenticate(self.motorista)
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'data': self.hoje,
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('já está na rota de outrorota', resp.data['mensagem'])

    def test_duas_conferencias_com_divergencia_registrada(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
        }, format='json')
        exp_id = resp.data['id']
        item = ItemExpedicao.objects.get(expedicao_id=exp_id)

        # Conferente separa 3 de 4 sem motivo: barrado.
        self.client.force_authenticate(self.admin)
        resp = self.client.patch(
            f'/api/expedicoes/{exp_id}/itens/{item.pk}/',
            {'quantidade_separada': '3', 'conferido': True}, format='json',
        )
        self.assertEqual(resp.status_code, 400, resp.data)
        # Com motivo: registra e segue.
        resp = self.client.patch(
            f'/api/expedicoes/{exp_id}/itens/{item.pk}/',
            {
                'quantidade_separada': '3', 'conferido': True,
                'divergencia_separacao_motivo': 'Faltou 1 no estoque',
            }, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        item.refresh_from_db()
        self.assertEqual(item.conferido_por, self.admin)
        self.assertIsNotNone(item.conferido_em)

        # Motorista confere a carga: 3 (o separado) sem divergência.
        self.client.force_authenticate(self.motorista)
        resp = self.client.post(
            f'/api/motorista/paradas/{exp_id}/conferir-carga/',
            {'itens': [{'id': item.pk, 'quantidade_motorista': '3'}]},
            format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['divergencias'], 0)
        item.refresh_from_db()
        self.assertTrue(item.motorista_conferido)
        self.assertEqual(item.motorista_conferido_por, self.motorista)
        self.assertIsNotNone(item.motorista_conferido_em)

        # Divergência do motorista sem motivo: barrada; com motivo: registra.
        resp = self.client.post(
            f'/api/motorista/paradas/{exp_id}/conferir-carga/',
            {'itens': [{'id': item.pk, 'quantidade_motorista': '2'}]},
            format='json',
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            f'/api/motorista/paradas/{exp_id}/conferir-carga/',
            {'itens': [{
                'id': item.pk, 'quantidade_motorista': '2',
                'divergencia_motivo': 'Uma caixa avariada ficou no galpão',
            }]},
            format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['divergencias'], 1)
        parada = resp.data['parada']
        self.assertEqual(parada['conferencia_separacao']['conferidos'], 1)
        self.assertEqual(parada['conferencia_motorista']['conferidos'], 1)
        self.assertEqual(parada['divergencias'], 2)

    def test_opcoes_so_motoristas_e_ja_atribuidos(self):
        Expedicao.objects.create(
            codigo='EXP-ROTA-LEGADO', empresa=self.emp,
            tipo_operacao='ESTOQUE_PROPRIO',
            status=StatusExpedicao.AGUARDANDO_SEPARACAO,
            cliente=self.cli, motorista_usuario=self.outro,
            destino_tipo='CLIENTE', rota_data=timezone.localdate(),
        )
        self.client.force_authenticate(self.admin)
        resp = self.client.get('/api/motorista/opcoes/')
        self.assertEqual(resp.status_code, 200)
        ids = {o['id']: o for o in resp.data}
        self.assertIn(self.motorista.pk, ids)
        self.assertTrue(ids[self.motorista.pk]['perfil_motorista'])
        self.assertIn(self.outro.pk, ids)  # compatibilidade
        self.assertFalse(ids[self.outro.pk]['perfil_motorista'])
        self.assertNotIn(self.admin.pk, ids)


class GestorMontaRotaDoMotoristaTests(MotoristaMontaRotaTests):
    """Gestor clicando na rota de outro motorista (26/12/2026).

    O clique do gestor não pode roubar a parada do motorista nem
    montar a rota no nome errado em silêncio.
    """

    def test_gestor_adiciona_parada_para_motorista_escolhido(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
            'motorista_id': self.motorista.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['motorista_usuario'], self.motorista.pk)

    def test_gestor_nao_rouba_parada_que_ja_tem_dono(self):
        Expedicao.objects.create(
            codigo='EXP-ROTA-DONO', empresa=self.emp,
            tipo_operacao='ESTOQUE_PROPRIO',
            status=StatusExpedicao.AGUARDANDO_SEPARACAO,
            cliente=self.cli, nfe_saida=self.nfe,
            motorista_usuario=self.motorista, destino_tipo='CLIENTE',
            rota_data=timezone.localdate(),
        )
        self.client.force_authenticate(self.admin)
        # Sem escolher motorista, entraria na rota do gestor: barrado,
        # com o nome do dono na mensagem, e o dono não muda.
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
        }, format='json')
        self.assertEqual(resp.status_code, 400, resp.data)
        self.assertIn('Carlos Rota', resp.data['mensagem'])
        exp = Expedicao.objects.get(nfe_saida=self.nfe)
        self.assertEqual(exp.motorista_usuario, self.motorista)
        # Escolhendo o próprio dono, é a mesma parada (não duplica).
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
            'motorista_id': self.motorista.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['id'], exp.pk)

    def test_motorista_nao_monta_rota_de_outro(self):
        self.client.force_authenticate(self.motorista)
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
            'motorista_id': self.outro.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 403, resp.data)
