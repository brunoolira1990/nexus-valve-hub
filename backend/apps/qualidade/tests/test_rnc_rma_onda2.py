"""Onda 2, Modulo 10 - RNC/RMA: nao conformidade, quarentena e inspecao."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.comercial.models import ItemPedidoVenda, PedidoVenda
from apps.corridas.models import Corrida
from apps.fiscal.estoque_avancado import disponivel_produto
from apps.fiscal.models import (
    DepositoEstoque,
    EstoqueCorrida,
    MovimentacaoEstoqueManual,
)
from apps.produtos.models import Produto
from apps.qualidade.models import (
    AutorizacaoDevolucao,
    RegistroNaoConformidade,
)

User = get_user_model()


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class RncRmaOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminm10', 'a@m10.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.emp = Empresa.objects.create(
            razao_social='Nexus M10', cnpj=_cnpj(), uf='SP',
        )
        self.emp2 = Empresa.objects.create(
            razao_social='Outra M10', cnpj=_cnpj(), uf='RJ',
        )
        self.cli = Cliente.objects.create(
            razao_social='Cliente M10', nome_fantasia='Cliente M10',
            cnpj=_cnpj(), uf='SP',
        )
        self.forn = Fornecedor.objects.create(
            razao_social='Fornecedor M10', cnpj=_cnpj(), uf='SP',
        )
        self.produto = Produto.objects.create(
            descricao='Valvula esfera M10', figura='M10-VAL', unidade='UN',
            preco_custo=Decimal('300'), preco_venda=Decimal('550'),
        )
        self.deposito = DepositoEstoque.objects.create(
            empresa=self.emp, codigo='GER', nome='Geral',
        )
        self.corrida = Corrida.objects.create(
            numero='COR-M10-1', produto=self.produto, fornecedor=self.forn,
            data_recebimento=date.today() - timedelta(days=30),
        )
        EstoqueCorrida.objects.create(
            produto=self.produto, corrida=self.corrida,
            saldo=Decimal('10'), empresa=self.emp, deposito=self.deposito,
        )
        self.pedido = PedidoVenda.objects.create(
            numero='PED-M10-001', cliente=self.cli, empresa_emitente=self.emp,
            data=date.today(), prazo_entrega=date.today() + timedelta(days=7),
        )
        self.item_pedido = ItemPedidoVenda.objects.create(
            pedido=self.pedido, produto=self.produto,
            quantidade=Decimal('4'), valor_unitario=Decimal('550'),
        )

    def _headers(self, empresa=None):
        return {'HTTP_X_EMPRESA_ID': str((empresa or self.emp).id)}

    def _criar_rnc(self, **extra):
        dados = {
            'origem': 'CLIENTE', 'produto': self.produto.id,
            'cliente': self.cli.id, 'fornecedor': self.forn.id,
            'item_pedido_venda': self.item_pedido.id,
            'quantidade_afetada': '4', 'titulo': 'Valvula com vazamento M10',
            'descricao': 'Cliente relatou vazamento na haste.',
            'motivo': 'DEFEITO_PRODUTO', 'severidade': 'ALTA',
            'responsavel': 'Qualidade M10',
            'prazo_resolucao': (date.today() + timedelta(days=5)).isoformat(),
        }
        dados.update(extra)
        resp = self.client.post(
            '/api/qualidade/rncs/', dados, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        return resp.json()

    def _criar_rma_de_rnc(self, rnc_id, **extra):
        dados = {'tipo': 'TROCA_CLIENTE', 'validade_autorizacao': (
            date.today() + timedelta(days=30)).isoformat()}
        dados.update(extra)
        resp = self.client.post(
            f'/api/qualidade/rncs/{rnc_id}/autorizar-rma/', dados,
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        return resp.json()

    def test_rnc_herda_pedido_cliente_empresa_e_mascara_cnpj(self):
        dados = self._criar_rnc(cliente=None)
        self.assertTrue(dados['numero'].startswith('RNC-'))
        self.assertEqual(dados['pedido_venda_numero'], 'PED-M10-001')
        self.assertEqual(dados['cliente_nome'], 'Cliente M10')
        self.assertIn('***', dados['cliente_cnpj_mascarado'])
        self.assertEqual(dados['empresa'], self.emp.id)
        self.assertEqual(dados['status'], 'ABERTA')
        self.assertEqual(len(dados['eventos']), 1)

    def test_rnc_origem_exige_cliente_ou_fornecedor(self):
        resp = self.client.post(
            '/api/qualidade/rncs/',
            {'origem': 'CLIENTE', 'produto': self.produto.id, 'titulo': 'X'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            '/api/qualidade/rncs/',
            {'origem': 'FORNECEDOR', 'produto': self.produto.id, 'titulo': 'X'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)

    def test_fluxo_rnc_acao_eficacia_e_conclusao(self):
        rnc = self._criar_rnc()
        # Sem disposicao nao conclui.
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/concluir/", {},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/acoes/",
            {'tipo': 'CORRETIVA', 'descricao': 'Trocar lote da haste',
             'responsavel': 'Qualidade M10',
             'prazo': (date.today() + timedelta(days=3)).isoformat()},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        acao_id = resp.json()['acoes'][0]['id']
        # Acao aberta bloqueia a conclusao mesmo com disposicao.
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/concluir/",
            {'disposicao': 'TROCA'}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        # Eficacia exige acao concluida.
        resp = self.client.post(
            f'/api/qualidade/acoes-corretivas/{acao_id}/verificar-eficacia/',
            {'eficacia': 'EFICAZ'}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            f'/api/qualidade/acoes-corretivas/{acao_id}/concluir/', {},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        resp = self.client.post(
            f'/api/qualidade/acoes-corretivas/{acao_id}/verificar-eficacia/',
            {'eficacia': 'NAO_EFICAZ', 'observacao': 'Vazamento voltou'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/concluir/",
            {'disposicao': 'TROCA'}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        # Nova acao eficaz destrava.
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/acoes/",
            {'tipo': 'PREVENTIVA', 'descricao': 'Inspecao 100% da haste'},
            format='json', **self._headers(),
        )
        acao2 = [a for a in resp.json()['acoes'] if a['status'] == 'ABERTA'][0]
        self.client.post(
            f"/api/qualidade/acoes-corretivas/{acao2['id']}/concluir/", {},
            format='json', **self._headers(),
        )
        # Sem verificar a nova acao, a nao eficaz antiga ainda bloqueia.
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/concluir/",
            {'disposicao': 'TROCA', 'causa_raiz': 'Vedacao fora de especificacao'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        self.client.post(
            f"/api/qualidade/acoes-corretivas/{acao2['id']}/verificar-eficacia/",
            {'eficacia': 'EFICAZ'}, format='json', **self._headers(),
        )
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/concluir/",
            {'disposicao': 'TROCA', 'causa_raiz': 'Vedacao fora de especificacao'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['status'], 'CONCLUIDA')

    def test_rnc_conclui_sem_acao_com_disposicao(self):
        rnc = self._criar_rnc()
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/status/",
            {'status': 'EM_ANALISE'}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        resp = self.client.post(
            f"/api/qualidade/rncs/{rnc['id']}/concluir/",
            {'disposicao': 'ACEITE_CONCESSAO'}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['status'], 'CONCLUIDA')
        self.assertIsNotNone(resp.json()['concluida_em'])

    def test_rma_quarentena_fora_do_disponivel_e_inspecao(self):
        rnc = self._criar_rnc()
        rma = self._criar_rma_de_rnc(rnc['id'])
        self.assertTrue(rma['numero'].startswith('RMA-'))
        self.assertEqual(rma['rnc_numero'], rnc['numero'])
        self.assertEqual(rma['deposito_quarentena_nome'].split(' — ')[0], 'QUARENTENA')
        item = rma['itens'][0]
        self.assertEqual(item['quantidade_autorizada'], '4.000')
        disponivel_antes = disponivel_produto(self.produto.id)['disponivel']
        self.assertEqual(disponivel_antes, Decimal('10'))

        # Recebe 4 em quarentena: disponivel nao muda.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/receber/",
            {'item': item['id'], 'quantidade': '4'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['status'], 'RECEBIDA')
        self.assertEqual(dados['quantidade_em_quarentena_total'], '4.000')
        self.assertEqual(dados['valor_em_quarentena_total'], '1200.00')
        self.assertEqual(
            disponivel_produto(self.produto.id)['disponivel'], Decimal('10'),
        )
        saldo_quarentena = EstoqueCorrida.objects.filter(
            produto=self.produto, em_quarentena=True,
        ).get()
        self.assertEqual(saldo_quarentena.saldo, Decimal('4'))
        self.assertTrue(
            MovimentacaoEstoqueManual.objects.filter(
                tipo='ENTRADA_QUARENTENA_RMA',
            ).exists(),
        )
        # Receber acima do autorizado recusa.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/receber/",
            {'item': item['id'], 'quantidade': '1'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)

        # Inspecao: 2 bom, 1 retrabalho, 1 descarte.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/inspecionar/",
            {'item': item['id'], 'estoque_bom': '2', 'retrabalho': '1',
             'descarte': '1', 'deposito_destino': self.deposito.id,
             'observacao': '2 aprovadas, 1 retrabalhar, 1 sucata'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        item = dados['itens'][0]
        self.assertEqual(item['quantidade_estoque_bom'], '2.000')
        self.assertEqual(item['quantidade_retrabalho'], '1.000')
        self.assertEqual(item['quantidade_descartada'], '1.000')
        self.assertEqual(item['quantidade_em_quarentena'], '0.000')
        # Disponivel sobe so com o aprovado (10 + 2).
        self.assertEqual(
            disponivel_produto(self.produto.id)['disponivel'], Decimal('12'),
        )
        # Concluir com retrabalho pendente recusa.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/concluir/", {},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        # Retrabalho concluido para estoque bom.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/concluir-retrabalho/",
            {'item': item['id'], 'quantidade': '1', 'destino': 'ESTOQUE_BOM',
             'deposito_destino': self.deposito.id},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(
            disponivel_produto(self.produto.id)['disponivel'], Decimal('13'),
        )
        # Sem compensacao nao conclui (RMA de cliente).
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/concluir/", {},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/compensacao/",
            {'compensacao_tipo': 'REENVIO', 'observacao': 'Reenviar 4 novas'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        # Ressarcimento do fornecedor registrado.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/ressarcimento/",
            {'ressarcimento_status': 'ACORDADO', 'valor_ressarcimento': '1200'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/concluir/", {},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['status'], 'CONCLUIDA')

    def test_rma_avulso_credito_sugerido_e_cancelamento(self):
        resp = self.client.post(
            '/api/qualidade/rmas/',
            {'tipo': 'DEVOLUCAO_CLIENTE', 'cliente': self.cli.id,
             'itens': [{'produto': self.produto.id, 'quantidade_autorizada': '2'}]},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        rma = resp.json()
        item = rma['itens'][0]
        self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/receber/",
            {'item': item['id'], 'quantidade': '2'},
            format='json', **self._headers(),
        )
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/compensacao/",
            {'compensacao_tipo': 'CREDITO_VALE'},
            format='json', **self._headers(),
        )
        # 2 x custo 300 = 600 sugerido.
        self.assertEqual(resp.json()['valor_credito'], '600.00')
        # Com material recebido nao cancela.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/cancelar/",
            {'motivo': 'desistiu'}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        # Devolucao ao fornecedor na inspecao baixa a quarentena.
        resp = self.client.post(
            f"/api/qualidade/rmas/{rma['id']}/inspecionar/",
            {'item': item['id'], 'devolucao_fornecedor': '2'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(
            resp.json()['itens'][0]['quantidade_devolvida_fornecedor'], '2.000',
        )
        self.assertEqual(
            disponivel_produto(self.produto.id)['disponivel'], Decimal('10'),
        )

    def test_painel_e_escopo_empresa_e_sem_auth(self):
        rnc = self._criar_rnc()
        self._criar_rma_de_rnc(rnc['id'])
        resp = self.client.get(
            '/api/qualidade/rncs/painel/', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        painel = resp.json()
        self.assertEqual(painel['kpis']['rnc_abertos'], 1)
        self.assertEqual(painel['kpis']['rnc_criticos'], 1)
        self.assertEqual(painel['kpis']['rma_abertos'], 1)
        self.assertEqual(painel['por_fornecedor'][0]['rotulo'], 'Fornecedor M10')
        self.assertEqual(painel['por_motivo'][0]['rotulo'], 'Defeito do produto')
        # Outra empresa nao enxerga.
        resp = self.client.get(
            '/api/qualidade/rncs/', **self._headers(self.emp2),
        )
        self.assertEqual(resp.status_code, 200)
        resultados = resp.json()
        lista = resultados.get('results', resultados)
        self.assertEqual(len(lista), 0)
        # Sem autenticacao: 401.
        anon = APIClient()
        self.assertEqual(anon.get('/api/qualidade/rncs/').status_code, 401)
        self.assertEqual(anon.get('/api/qualidade/rmas/').status_code, 401)
        self.assertEqual(
            anon.get('/api/qualidade/rncs/painel/').status_code, 401,
        )

    def test_delete_recusado_e_numeracao_sequencial(self):
        rnc1 = self._criar_rnc()
        rnc2 = self._criar_rnc(titulo='Segunda ocorrencia M10')
        self.assertNotEqual(rnc1['numero'], rnc2['numero'])
        resp = self.client.delete(
            f"/api/qualidade/rncs/{rnc1['id']}/", **self._headers(),
        )
        self.assertEqual(resp.status_code, 405)
        self.assertTrue(
            RegistroNaoConformidade.objects.filter(pk=rnc1['id']).exists(),
        )
        self.assertEqual(AutorizacaoDevolucao.objects.count(), 0)
