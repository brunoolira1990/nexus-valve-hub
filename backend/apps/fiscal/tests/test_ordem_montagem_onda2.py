"""Onda 2, Modulo 9 - ordem de montagem: BOM, reserva, baixa, entrada, custo."""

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
from apps.fiscal.models import (
    DepositoEstoque,
    EstoqueCorrida,
    MovimentacaoEstoqueManual,
    OrdemMontagem,
    ReservaEstoque,
    StatusOrdemMontagem,
    StatusReservaEstoque,
)
from apps.produtos.models import Produto, ProdutoComposicao, ProdutoComposicaoItem

User = get_user_model()


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class OrdemMontagemOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminm9', 'a@m9.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.emp = Empresa.objects.create(razao_social='Nexus M9', cnpj=_cnpj(), uf='SP')
        self.emp2 = Empresa.objects.create(razao_social='Outra M9', cnpj=_cnpj(), uf='RJ')
        self.cli = Cliente.objects.create(
            razao_social='Cliente M9', nome_fantasia='Cliente M9', cnpj=_cnpj(), uf='SP',
        )
        self.forn = Fornecedor.objects.create(
            razao_social='Fornecedor M9', cnpj=_cnpj(), uf='SP',
        )
        # Conjunto montado: valvula + 2 flanges + 8 parafusos (perda 25% = 10).
        self.conjunto = Produto.objects.create(
            descricao='Conjunto valvula flangeada M9', figura='M9-CONJ',
            unidade='UN', preco_custo=Decimal('500'), preco_venda=Decimal('900'),
        )
        self.valvula = Produto.objects.create(
            descricao='Valvula esfera M9', figura='M9-VAL',
            unidade='UN', preco_custo=Decimal('300'), preco_venda=Decimal('550'),
        )
        self.flange = Produto.objects.create(
            descricao='Flange M9', figura='M9-FLA',
            unidade='UN', preco_custo=Decimal('50'), preco_venda=Decimal('90'),
        )
        self.parafuso = Produto.objects.create(
            descricao='Parafuso M9', figura='M9-PAR',
            unidade='UN', preco_custo=Decimal('2'), preco_venda=Decimal('5'),
        )
        self.composicao = ProdutoComposicao.objects.create(
            produto_final=self.conjunto, nome='Montagem padrao M9',
            tipo_composicao='MONTAGEM_ROSCADA', ativo=True, padrao=True,
            permite_montar=True, exige_ordem_montagem=True,
        )
        ProdutoComposicaoItem.objects.create(
            composicao=self.composicao, componente_produto=self.valvula,
            quantidade_por_unidade_final=Decimal('1'), ordem=1,
        )
        ProdutoComposicaoItem.objects.create(
            composicao=self.composicao, componente_produto=self.flange,
            quantidade_por_unidade_final=Decimal('2'), ordem=2,
        )
        ProdutoComposicaoItem.objects.create(
            composicao=self.composicao, componente_produto=self.parafuso,
            quantidade_por_unidade_final=Decimal('8'),
            perda_percentual=Decimal('25'), ordem=3,
        )
        self.deposito = DepositoEstoque.objects.create(
            empresa=self.emp, codigo='MON', nome='Montagem',
        )
        # Saldos: valvula em 2 corridas (FIFO), flange e parafuso folgados.
        self.corrida_valvula_antiga = Corrida.objects.create(
            numero='COR-M9-V1', produto=self.valvula, fornecedor=self.forn,
            data_recebimento=date.today() - timedelta(days=90),
        )
        self.corrida_valvula_nova = Corrida.objects.create(
            numero='COR-M9-V2', produto=self.valvula, fornecedor=self.forn,
            data_recebimento=date.today() - timedelta(days=10),
        )
        EstoqueCorrida.objects.create(
            produto=self.valvula, corrida=self.corrida_valvula_antiga,
            saldo=Decimal('3'), empresa=self.emp, deposito=self.deposito,
        )
        EstoqueCorrida.objects.create(
            produto=self.valvula, corrida=self.corrida_valvula_nova,
            saldo=Decimal('10'), empresa=self.emp, deposito=self.deposito,
        )
        for produto, saldo in ((self.flange, '100'), (self.parafuso, '1000')):
            corrida = Corrida.objects.create(
                numero=f'COR-M9-{produto.figura}', produto=produto,
                fornecedor=self.forn, data_recebimento=date.today(),
            )
            EstoqueCorrida.objects.create(
                produto=produto, corrida=corrida, saldo=Decimal(saldo),
                empresa=self.emp, deposito=self.deposito,
            )
        self.pedido = PedidoVenda.objects.create(
            numero='PED-M9-001', cliente=self.cli, empresa_emitente=self.emp,
            data=date.today(), prazo_entrega=date.today() + timedelta(days=7),
        )
        self.item_pedido = ItemPedidoVenda.objects.create(
            pedido=self.pedido, produto=self.conjunto,
            quantidade=Decimal('4'), valor_unitario=Decimal('900'),
        )

    def _criar_de_pedido(self):
        resp = self.client.post(
            '/api/ordens-montagem/criar-de-pedido/',
            {'item_pedido_venda': self.item_pedido.id, 'responsavel': 'Montador M9'},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        return resp.json()

    def test_criar_de_pedido_snapshot_bom_com_perda_e_heranca(self):
        dados = self._criar_de_pedido()
        self.assertTrue(dados['numero'].startswith('OM-'))
        self.assertEqual(dados['origem'], 'PEDIDO_VENDA')
        self.assertEqual(dados['pedido_venda_numero'], 'PED-M9-001')
        self.assertEqual(dados['cliente_nome'], 'Cliente M9')
        self.assertIn('***', dados['cliente_cnpj_mascarado'])
        self.assertEqual(dados['quantidade_planejada'], '4.000')
        self.assertEqual(dados['status'], 'ABERTA')
        componentes = {c['componente_codigo']: c for c in dados['componentes']}
        self.assertEqual(componentes['M9-VAL']['quantidade_necessaria'], '4.000')
        self.assertEqual(componentes['M9-FLA']['quantidade_necessaria'], '8.000')
        # 8 parafusos x 4 conjuntos + 25% de perda = 40.
        self.assertEqual(componentes['M9-PAR']['quantidade_necessaria'], '40.000')
        # Custo estimado: 4x300 + 8x50 + 40x2 = 1680.
        self.assertEqual(dados['custo_estimado_componentes'], '1680.00')

    def test_fluxo_completo_reserva_inicio_conclusao_baixa_fifo_entrada_custo(self):
        dados = self._criar_de_pedido()
        ordem_id = dados['id']

        resp = self.client.post(f'/api/ordens-montagem/{ordem_id}/reservar/', {}, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['componentes_reservados'], 3)
        reservas = ReservaEstoque.objects.filter(ordem_montagem_id=ordem_id)
        self.assertEqual(reservas.filter(status=StatusReservaEstoque.ATIVA).count(), 3)
        # Reserva nao baixa saldo fisico.
        saldo_valvula = sum(
            EstoqueCorrida.objects.filter(produto=self.valvula)
            .values_list('saldo', flat=True),
        )
        self.assertEqual(saldo_valvula, Decimal('13.000'))

        resp = self.client.post(
            f'/api/ordens-montagem/{ordem_id}/iniciar/',
            {'responsavel': 'Montador M9'}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['status'], 'EM_MONTAGEM')
        self.assertIsNotNone(resp.json()['iniciada_em'])

        resp = self.client.post(
            f'/api/ordens-montagem/{ordem_id}/concluir/',
            {'custo_mao_obra': '200.00', 'custo_outros': '20.00'}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['status'], 'CONCLUIDA')
        self.assertEqual(dados['quantidade_produzida'], '4.000')
        self.assertEqual(dados['custo_componentes'], '1680.00')
        self.assertEqual(dados['custo_total'], '1900.00')
        self.assertEqual(dados['custo_unitario_montado'], '475.0000')
        self.assertEqual(dados['corrida_montado_numero'], dados['numero'])

        # Baixa FIFO: corrida antiga zera (3), nova fica 10 - 1 = 9.
        antiga = EstoqueCorrida.objects.get(corrida=self.corrida_valvula_antiga)
        nova = EstoqueCorrida.objects.get(corrida=self.corrida_valvula_nova)
        self.assertEqual(antiga.saldo, Decimal('0.000'))
        self.assertEqual(nova.saldo, Decimal('9.000'))
        # Entrada do montado: 4 na corrida da ordem.
        entrada = EstoqueCorrida.objects.get(
            produto=self.conjunto, corrida__numero=dados['numero'],
        )
        self.assertEqual(entrada.saldo, Decimal('4.000'))
        self.assertEqual(entrada.deposito_id, None)  # ordem sem deposito informado
        # Reservas consumidas e trilha completa no kardex manual.
        self.assertEqual(
            reservas.filter(status=StatusReservaEstoque.CONSUMIDA).count(), 3,
        )
        tipos = list(
            MovimentacaoEstoqueManual.objects.filter(ordem_montagem_id=ordem_id)
            .values_list('tipo', flat=True),
        )
        self.assertEqual(tipos.count('BAIXA_MONTAGEM'), 4)  # valvula em 2 corridas
        self.assertEqual(tipos.count('ENTRADA_MONTAGEM'), 1)
        # Apontamentos: inicio + conclusao.
        tipos_apontamento = [a['tipo'] for a in dados['apontamentos']]
        self.assertEqual(tipos_apontamento, ['INICIO', 'CONCLUSAO'])

    def test_conclusao_parcial_baixa_proporcional_e_segue_em_montagem(self):
        dados = self._criar_de_pedido()
        ordem_id = dados['id']
        self.client.post(f'/api/ordens-montagem/{ordem_id}/reservar/', {}, format='json')
        self.client.post(f'/api/ordens-montagem/{ordem_id}/iniciar/', {}, format='json')
        resp = self.client.post(
            f'/api/ordens-montagem/{ordem_id}/concluir/',
            {'quantidade_produzida': '1', 'custo_mao_obra': '50.00'}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['status'], 'EM_MONTAGEM')
        self.assertEqual(dados['quantidade_produzida'], '1.000')
        self.assertEqual(dados['quantidade_restante'], '3.000')
        self.assertEqual(dados['percentual_produzido'], '25.00')
        # Custo parcial: 1x300 + 2x50 + 10x2 = 420 + 50 mao de obra.
        self.assertEqual(dados['custo_total'], '470.00')
        # Reserva da valvula reduz de 4 para 3, continua ativa.
        reserva_valvula = ReservaEstoque.objects.get(
            ordem_montagem_id=ordem_id, produto=self.valvula,
        )
        self.assertEqual(reserva_valvula.status, StatusReservaEstoque.ATIVA)
        self.assertEqual(reserva_valvula.quantidade, Decimal('3.000'))
        # Conclui o restante: fecha sem residuo.
        resp = self.client.post(
            f'/api/ordens-montagem/{ordem_id}/concluir/',
            {'custo_mao_obra': '150.00'}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['status'], 'CONCLUIDA')
        self.assertEqual(dados['custo_componentes'], '1680.00')
        self.assertEqual(dados['custo_total'], '1880.00')
        entrada = EstoqueCorrida.objects.get(
            produto=self.conjunto, corrida__numero=dados['numero'],
        )
        self.assertEqual(entrada.saldo, Decimal('4.000'))

    def test_reserva_sem_disponivel_recusa_tudo_ou_nada(self):
        resp = self.client.post(
            '/api/ordens-montagem/',
            {
                'produto_final': self.conjunto.id,
                'quantidade_planejada': '20',  # precisa 20 valvulas, saldo 13
            },
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        ordem_id = resp.json()['id']
        resp = self.client.get(f'/api/ordens-montagem/{ordem_id}/analise-componentes/')
        self.assertEqual(resp.status_code, 200, resp.content)
        analise = {c['codigo']: c for c in resp.json()['componentes']}
        self.assertFalse(analise['M9-VAL']['atende'])
        self.assertEqual(analise['M9-VAL']['faltante'], '7.000')
        resp = self.client.post(f'/api/ordens-montagem/{ordem_id}/reservar/', {}, format='json')
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertEqual(
            ReservaEstoque.objects.filter(ordem_montagem_id=ordem_id).count(), 0,
        )

    def test_concluir_sem_saldo_fisico_nao_deixa_negativo_nem_entra_montado(self):
        dados = self._criar_de_pedido()
        ordem_id = dados['id']
        self.client.post(f'/api/ordens-montagem/{ordem_id}/iniciar/', {}, format='json')
        # Some com o saldo de flanges depois de iniciar (sem reserva).
        EstoqueCorrida.objects.filter(produto=self.flange).update(saldo=Decimal('1'))
        resp = self.client.post(
            f'/api/ordens-montagem/{ordem_id}/concluir/', {}, format='json',
        )
        self.assertEqual(resp.status_code, 400, resp.content)
        ordem = OrdemMontagem.objects.get(pk=ordem_id)
        self.assertEqual(ordem.status, StatusOrdemMontagem.EM_MONTAGEM)
        self.assertEqual(ordem.quantidade_produzida, Decimal('0.000'))
        # Atomicidade: valvula nao foi baixada e montado nao entrou.
        saldo_valvula = sum(
            EstoqueCorrida.objects.filter(produto=self.valvula)
            .values_list('saldo', flat=True),
        )
        self.assertEqual(saldo_valvula, Decimal('13.000'))
        self.assertFalse(
            EstoqueCorrida.objects.filter(produto=self.conjunto).exists(),
        )

    def test_cancelar_libera_reservas_e_avulsa_manual_sem_bom(self):
        # Produto sem BOM + componentes manuais.
        avulso = Produto.objects.create(
            descricao='Kit avulso M9', figura='M9-KIT', unidade='UN',
            preco_custo=Decimal('100'), preco_venda=Decimal('180'),
        )
        resp = self.client.post(
            '/api/ordens-montagem/',
            {
                'produto_final': avulso.id, 'quantidade_planejada': '2',
                'componentes': [
                    {'componente_produto': self.flange.id, 'quantidade_por_unidade': '3'},
                ],
            },
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        dados = resp.json()
        self.assertEqual(dados['origem'], 'AVULSA')
        self.assertEqual(dados['composicao_nome'], 'Componentes manuais')
        ordem_id = dados['id']
        self.client.post(f'/api/ordens-montagem/{ordem_id}/reservar/', {}, format='json')
        resp = self.client.post(
            f'/api/ordens-montagem/{ordem_id}/cancelar/',
            {'motivo': 'Cliente desistiu'}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['status'], 'CANCELADA')
        self.assertEqual(resp.json()['motivo_cancelamento'], 'Cliente desistiu')
        reserva = ReservaEstoque.objects.get(ordem_montagem_id=ordem_id)
        self.assertEqual(reserva.status, StatusReservaEstoque.CANCELADA)

    def test_sem_bom_e_sem_componentes_recusa_com_orientacao(self):
        sem_bom = Produto.objects.create(
            descricao='Produto sem BOM M9', figura='M9-SEM', unidade='UN',
        )
        resp = self.client.post(
            '/api/ordens-montagem/',
            {'produto_final': sem_bom.id, 'quantidade_planejada': '1'},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertIn('composicao', resp.content.decode().lower())

    def test_painel_rastreabilidade_escopo_empresa_e_sem_auth(self):
        dados = self._criar_de_pedido()
        ordem_id = dados['id']
        self.client.post(f'/api/ordens-montagem/{ordem_id}/reservar/', {}, format='json')
        self.client.post(f'/api/ordens-montagem/{ordem_id}/iniciar/', {}, format='json')
        self.client.post(f'/api/ordens-montagem/{ordem_id}/concluir/', {}, format='json')

        resp = self.client.get(
            '/api/ordens-montagem/painel/', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        kpis = resp.json()['kpis']
        self.assertEqual(kpis['concluidas_mes'], 1)
        self.assertEqual(kpis['produzido_mes'], '4.000')
        self.assertEqual(kpis['custo_montagem_mes'], '1680.00')
        self.assertIsNotNone(kpis['tempo_medio_montagem_horas'])

        resp = self.client.get(f'/api/ordens-montagem/{ordem_id}/rastreabilidade/')
        self.assertEqual(resp.status_code, 200, resp.content)
        rastreio = resp.json()
        self.assertEqual(rastreio['pedido_venda']['numero'], 'PED-M9-001')
        self.assertEqual(len(rastreio['componentes']), 3)
        self.assertEqual(len(rastreio['movimentacoes']), 5)
        corridas_baixa = {
            m['corrida_numero'] for m in rastreio['movimentacoes']
            if m['tipo'] == 'BAIXA_MONTAGEM'
        }
        self.assertIn('COR-M9-V1', corridas_baixa)
        self.assertIn('COR-M9-V2', corridas_baixa)

        # Escopo de empresa: outra empresa nao ve a ordem na lista.
        resp = self.client.get(
            '/api/ordens-montagem/', HTTP_X_EMPRESA_ID=str(self.emp2.id),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        numeros = [o['numero'] for o in resp.json()['results']]
        self.assertNotIn(dados['numero'], numeros)

        anonimo = APIClient()
        resp = anonimo.get('/api/ordens-montagem/')
        self.assertIn(resp.status_code, (401, 403))
        resp = anonimo.get('/api/ordens-montagem/painel/')
        self.assertIn(resp.status_code, (401, 403))
