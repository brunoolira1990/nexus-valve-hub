"""Expedição Fase 1B.3 — ItemExpedicao, carga de origem, conferência pré-trânsito e reversibilidade 0003."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Colaborador, Empresa, Fornecedor
from apps.comercial.models import ItemPedidoVenda, PedidoVenda
from apps.corridas.models import Corrida
from apps.expedicao.models import (
    Expedicao,
    ExpedicaoEvento,
    ItemExpedicao,
    StatusExpedicao,
    TipoEventoExpedicao,
    TipoOperacaoExpedicao,
)
from apps.fiscal.models import AtendimentoEstoque, EstoqueCorrida, ItemNFeSaida, NFeSaida
from apps.produtos.models import Produto


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.'
        f'{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-'
        f'{int(h[8:10], 16) % 97:02d}'
    )


class ExpedicaoFase1b3Tests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'exp1b3_{uuid.uuid4().hex[:6]}', 'exp1b3@test.com', 'secret')
        self.colaborador = Colaborador.objects.create(
            nome='Ana Conferente',
            usuario=self.user,
            ativo=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        self.cliente = Cliente.objects.create(razao_social='REFINARIA DELTA SA', cnpj=_cnpj())
        self.fornecedor = Fornecedor.objects.create(razao_social='USINA BETA LTDA', cnpj=_cnpj())
        self.empresa = Empresa.objects.create(razao_social='NEXUS 1B3 LTDA', cnpj=_cnpj(), uf='SP')

        self.produto = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            descricao='Válvula Gaveta 4" 150# WCB',
            codigo_completo='VG-400-150-WCB',
            unidade='UN',
        )
        self.corrida = Corrida.objects.create(
            numero='COR-2026-9981',
            produto=self.produto,
            fornecedor=self.fornecedor,
            data_recebimento=date(2026, 12, 1),
        )

        self.pv = PedidoVenda.objects.create(
            numero='PV-1B3-0001',
            cliente=self.cliente,
            data=date(2026, 12, 7),
            pedido_cliente_numero='OC-PV-1B3',
        )
        self.item_pv = ItemPedidoVenda.objects.create(
            pedido=self.pv,
            produto=self.produto,
            quantidade=Decimal('6.000'),
            valor_unitario=Decimal('1500.00'),
            unidade_negociada='PC',
            corrida=self.corrida,
            pedido_cliente_numero='OC-PV-1B3',
            pedido_cliente_item='00010',
        )

        self.nfe = NFeSaida.objects.create(
            numero='51001',
            numero_nfe='51001',
            data=date(2026, 12, 7),
            cliente=self.cliente,
            empresa_emitente=self.empresa,
            pedido_venda=self.pv,
            pedido_cliente_numero='OC-NFE-1B3',
            status='AUTORIZADA',
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
        )
        self.item_nfe = ItemNFeSaida.objects.create(
            nf=self.nfe,
            produto=self.produto,
            quantidade=Decimal('4.000'),
            valor=Decimal('1500.0000'),
            corrida=self.corrida,
            pedido_cliente_numero='OC-NFE-1B3',
            pedido_cliente_item='00020',
        )

    def test_carregar_itens_nfe_conferencia_bloqueio_em_transito_e_sem_efeito_estoque(self):
        estoque_antes = EstoqueCorrida.objects.count()
        atend_antes = AtendimentoEstoque.objects.count()

        r_create = self.client.post(
            '/api/expedicoes/',
            {
                'tipo_operacao': TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
                'status': StatusExpedicao.AGUARDANDO_SEPARACAO,
                'cliente': self.cliente.pk,
                'pedido_venda': self.pv.pk,
                'nfe_saida': self.nfe.pk,
            },
            format='json',
        )
        self.assertEqual(r_create.status_code, status.HTTP_201_CREATED, r_create.data)
        exp_id = r_create.data['id']

        # 1) Carrega itens a partir da NF-e de saída
        r_load = self.client.post(
            f'/api/expedicoes/{exp_id}/itens/carregar-origem/',
            {'origem': 'nfe_saida'},
            format='json',
        )
        self.assertEqual(r_load.status_code, status.HTTP_200_OK, r_load.data)
        self.assertEqual(r_load.data['origem'], 'nfe_saida')
        self.assertEqual(r_load.data['criados'], 1)
        self.assertEqual(r_load.data['resumo']['pendentes'], 1)
        self.assertFalse(r_load.data['resumo']['pronto_para_transito'])

        item = r_load.data['results'][0]
        self.assertEqual(item['codigo_produto'], 'VG-400-150-WCB')
        self.assertEqual(item['lote_corrida'], 'COR-2026-9981')
        self.assertEqual(item['pedido_cliente_numero'], 'OC-NFE-1B3')
        self.assertEqual(item['pedido_cliente_item'], '00020')
        self.assertEqual(Decimal(item['quantidade_prevista']), Decimal('4.000'))
        self.assertFalse(item['conferido'])

        # Evento ITENS_CARREGADOS registrado
        self.assertTrue(
            ExpedicaoEvento.objects.filter(
                expedicao_id=exp_id,
                tipo=TipoEventoExpedicao.ITENS_CARREGADOS,
            ).exists(),
        )

        # 2) Segunda chamada sem substituir não duplica
        r_load2 = self.client.post(
            f'/api/expedicoes/{exp_id}/itens/carregar-origem/',
            {'origem': 'nfe_saida'},
            format='json',
        )
        self.assertEqual(r_load2.status_code, status.HTTP_200_OK)
        self.assertEqual(r_load2.data['criados'], 0)
        self.assertEqual(r_load2.data['ignorados'], 1)

        # 3) Bloqueia avanço para EM_TRANSITO enquanto houver item pendente (tanto alterar-status quanto PATCH)
        r_block = self.client.post(
            f'/api/expedicoes/{exp_id}/alterar-status/',
            {'status': StatusExpedicao.EM_TRANSITO},
            format='json',
        )
        self.assertEqual(r_block.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('não conferido', r_block.data['mensagem'].lower())

        r_block_patch = self.client.patch(
            f'/api/expedicoes/{exp_id}/',
            {'status': StatusExpedicao.EM_TRANSITO},
            format='json',
        )
        self.assertEqual(r_block_patch.status_code, status.HTTP_400_BAD_REQUEST)

        # 4) Conferir com quantidade_separada=0 quando prevista>0 é bloqueado
        r_zero = self.client.patch(
            f"/api/expedicoes/{exp_id}/itens/{item['id']}/",
            {'quantidade_separada': '0', 'conferido': True},
            format='json',
        )
        self.assertEqual(r_zero.status_code, status.HTTP_400_BAD_REQUEST)

        # 5) Conferir com quantidade separada válida libera EM_TRANSITO
        r_conf = self.client.patch(
            f"/api/expedicoes/{exp_id}/itens/{item['id']}/",
            {'quantidade_separada': '4.000', 'conferido': True},
            format='json',
        )
        self.assertEqual(r_conf.status_code, status.HTTP_200_OK, r_conf.data)
        self.assertTrue(r_conf.data['conferido'])
        self.assertIsNotNone(r_conf.data['conferido_em'])
        self.assertEqual(r_conf.data['conferido_por_nome'], 'Ana Conferente')

        r_ok = self.client.post(
            f'/api/expedicoes/{exp_id}/alterar-status/',
            {'status': StatusExpedicao.EM_TRANSITO},
            format='json',
        )
        self.assertEqual(r_ok.status_code, status.HTTP_200_OK, r_ok.data)
        self.assertEqual(r_ok.data['status'], StatusExpedicao.EM_TRANSITO)
        self.assertEqual(r_ok.data['itens_total'], 1)
        self.assertEqual(r_ok.data['itens_conferidos'], 1)
        self.assertEqual(r_ok.data['itens_pendentes'], 0)

        # 6) Estoque/kardex e documentos de origem permanecem intactos
        self.assertEqual(EstoqueCorrida.objects.count(), estoque_antes)
        self.assertEqual(AtendimentoEstoque.objects.count(), atend_antes)
        self.nfe.refresh_from_db()
        self.pv.refresh_from_db()
        self.assertEqual(self.nfe.pedido_cliente_numero, 'OC-NFE-1B3')
        self.assertEqual(self.pv.pedido_cliente_numero, 'OC-PV-1B3')

    def test_carregar_itens_pv_manual_conferir_todos_sem_n_mais_1_e_bloqueio_terminal(self):
        exp = Expedicao.objects.create(
            codigo='EXP-1B3-PV-001',
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.AGUARDANDO_SEPARACAO,
            cliente=self.cliente,
            pedido_venda=self.pv,
        )

        # Carrega do Pedido de Venda
        r_pv = self.client.post(
            f'/api/expedicoes/{exp.pk}/itens/carregar-origem/',
            {'origem': 'pedido_venda'},
            format='json',
        )
        self.assertEqual(r_pv.status_code, status.HTTP_200_OK, r_pv.data)
        self.assertEqual(r_pv.data['criados'], 1)
        self.assertEqual(r_pv.data['results'][0]['unidade'], 'PC')
        self.assertEqual(r_pv.data['results'][0]['pedido_cliente_numero'], 'OC-PV-1B3')

        # Adiciona item manual
        r_man = self.client.post(
            f'/api/expedicoes/{exp.pk}/itens/',
            {
                'descricao': 'Kit Parafusos e Juntas 4"',
                'unidade': 'KT',
                'quantidade_prevista': '2',
                'lote_corrida': 'LOTE-J-12',
            },
            format='json',
        )
        self.assertEqual(r_man.status_code, status.HTTP_201_CREATED, r_man.data)
        man_id = r_man.data['id']

        # Conferir todos em lote
        r_all = self.client.post(f'/api/expedicoes/{exp.pk}/itens/conferir-todos/', {}, format='json')
        self.assertEqual(r_all.status_code, status.HTTP_200_OK, r_all.data)
        self.assertEqual(r_all.data['conferidos_lote'], 2)
        self.assertEqual(r_all.data['resumo']['conferidos'], 2)
        self.assertEqual(r_all.data['resumo']['pendentes'], 0)
        self.assertTrue(r_all.data['resumo']['pronto_para_transito'])

        # GET /itens/ sem N+1 (constante: 3 queries: expedicao + itens + prefetch colaborador)
        with self.assertNumQueries(3):
            r_get = self.client.get(f'/api/expedicoes/{exp.pk}/itens/')
        self.assertEqual(r_get.status_code, status.HTTP_200_OK)
        self.assertEqual(len(r_get.data['results']), 2)

        # Remove item manual
        r_del = self.client.delete(f'/api/expedicoes/{exp.pk}/itens/{man_id}/')
        self.assertEqual(r_del.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(ItemExpedicao.objects.filter(expedicao=exp).count(), 1)

        # Status terminal bloqueia alteração de itens
        self.client.post(
            f'/api/expedicoes/{exp.pk}/alterar-status/',
            {'status': StatusExpedicao.ENTREGUE_CLIENTE},
            format='json',
        )
        r_term = self.client.post(
            f'/api/expedicoes/{exp.pk}/itens/',
            {'descricao': 'Tentativa após entrega', 'quantidade_prevista': '1'},
            format='json',
        )
        self.assertEqual(r_term.status_code, status.HTTP_400_BAD_REQUEST)


class ExpedicaoMigration0003ReversibilidadeTests(TransactionTestCase):
    def test_migrate_reversivel_0003_para_0002_e_reaplicacao(self):
        executor = MigrationExecutor(connection)
        leaf_nodes = list(executor.loader.graph.leaf_nodes('expedicao'))
        tabela = 'expedicao_itemexpedicao'

        self.assertIn(tabela, set(connection.introspection.table_names()))
        try:
            executor.migrate([('expedicao', '0002_expedicao_evento')])
            executor.loader.build_graph()
            self.assertNotIn(tabela, set(connection.introspection.table_names()))

            executor.migrate([('expedicao', '0003_item_expedicao')])
            executor.loader.build_graph()
            self.assertIn(tabela, set(connection.introspection.table_names()))
        finally:
            executor.migrate(leaf_nodes)
            executor.loader.build_graph()
