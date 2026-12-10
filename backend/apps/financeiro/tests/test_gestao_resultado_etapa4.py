"""Testes da Etapa 4 — Margem Realizada × Prevista (Proposta → Pedido → NF-e Saída).

Cobre:
- Cruzamento completo ItemProposta → ItemPedidoVenda → ItemFaturamentoPedidoVenda → ItemNFeSaida.
- Custo rastreável priorizando entrada conferida da corrida + frete rateado de CT-e (`CTeHistoricoImportado.rateio_frete_json`).
- Fallback transparente para custo cadastrado do produto (`CUSTO_CADASTRO_PRODUTO`).
- Sinalização explícita `disponivel: false` / `fonte: 'INDISPONIVEL'` quando não há custo rastreável (sem inventar zero).
- Filtro `apenas_com_custo_indisponivel=true`.
- Agregações por cliente, produto, vendedor e fonte de custo.
- Ausência de N+1 (`assertNumQueries` constante).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Fornecedor
from apps.comercial.models import (
    FaturamentoPedidoVenda,
    ItemFaturamentoPedidoVenda,
    ItemPedidoVenda,
    ItemProposta,
    PedidoVenda,
    Proposta,
    Vendedor,
)
from apps.corridas.models import Corrida
from apps.fiscal.models import (
    CTeHistoricoImportado,
    ItemNFeEntradaConferencia,
    ItemNFeEntradaHistoricaImportada,
    ItemNFeSaida,
    NFeEntradaConferencia,
    NFeEntradaHistoricaImportada,
    NFeSaida,
)
from apps.produtos.models import Produto


class MargemRealizadaPrevistaEtapa4Tests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_etapa4_margem', 'fin_e4@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.cli = Cliente.objects.create(razao_social='Indústria Alfa Ltda', cnpj='81111222000101')
        self.forn = Fornecedor.objects.create(razao_social='Siderúrgica Beta SA', cnpj='82222333000102')
        self.vendedor = Vendedor.objects.create(nome='Carlos Vendas', ativo=True)

        self.prod_rastreado = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            descricao='Válvula Globo 3" 150#',
            codigo_completo='VG-300-150',
            unidade='UN',
            preco_custo=Decimal('250.00'),
        )
        self.prod_sem_custo = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            descricao='Peça Especial Sem Custo',
            codigo_completo='PE-000-001',
            unidade='UN',
            preco_custo=Decimal('0.00'),
        )

    def test_margem_realizada_vs_prevista_com_entrada_conferida_cte_e_custo_indisponivel(self):
        # 1) Corrida + NF-e Entrada Conferida (10 un × 300 = 3000) + CT-e rateado (+200 de frete na NF-e => +20/un)
        #    Custo unitário rastreável esperado: 300.0000 + 20.0000 = 320.0000 / un
        corrida = Corrida.objects.create(
            produto=self.prod_rastreado,
            numero='CORR-2026-01',
            fornecedor=self.forn,
            data_recebimento=date(2026, 6, 1),
        )
        chave_ent = '2' * 44
        nfe_ent = NFeEntradaHistoricaImportada.objects.create(
            chave_acesso=chave_ent,
            numero='5501',
            dh_emissao=timezone.make_aware(datetime(2026, 6, 1, 9, 0)),
            valor_produtos=Decimal('3000.00'),
            valor_total_nf=Decimal('3000.00'),
        )
        item_ent_hist = ItemNFeEntradaHistoricaImportada.objects.create(
            nf=nfe_ent,
            n_item=1,
            prod_json={'cProd': 'VG-300-150'},
        )
        conf_ent = NFeEntradaConferencia.objects.create(
            nf_entrada_historica=nfe_ent,
            status=NFeEntradaConferencia.Status.CONFERIDA,
            finalidade_entrada=NFeEntradaConferencia.FinalidadeEntrada.COMPRA_REVENDA,
        )
        ItemNFeEntradaConferencia.objects.create(
            conferencia=conf_ent,
            item_nfe_historico=item_ent_hist,
            produto=self.prod_rastreado,
            status=ItemNFeEntradaConferencia.Status.CONFERIDO,
            quantidade_nf=Decimal('10.000'),
            valor_unitario_nf=Decimal('300.0000'),
            valor_total_nf=Decimal('3000.00'),
            quantidade_estoque_calculada=Decimal('10.000'),
            quantidade_estoque_aplicada=Decimal('10.000'),
            corrida_estoque=corrida,
        )
        CTeHistoricoImportado.objects.create(
            chave_acesso='3' * 44,
            numero='7701',
            dh_emissao=timezone.make_aware(datetime(2026, 6, 2, 10, 0)),
            rateado_em=timezone.now(),
            rateio_frete_json={
                'metodo': 'PROPORCIONAL_VALOR_NFE',
                'valor_base': '200.00',
                'linhas': [
                    {
                        'chave_acesso': chave_ent,
                        'documento_id': nfe_ent.id,
                        'valor_frete': '200.00',
                    },
                ],
            },
        )

        # 2) Cadeia comercial: Proposta -> Pedido -> Faturamento -> NF-e Saída (Produção)
        #    Item 1 (rastreado): 2 un × 500.00 = 1000.00; tributos = 100.00 => Rec. Líq. = 900.00
        #      Previsto: preco_final 500, custo_final 300 => Rec. Prev 1000, Custo Prev 600, Lucro Prev 400 (Margem Prev 40.00%)
        #      Realizado: Custo merc 600 + Frete CT-e 40 = 640.00 => Lucro Real = 900 - 640 = 260.00 (Margem Real 28.89%)
        #      Desvio: 28.89 - 40.00 = -11.11 p.p.
        #    Item 2 (sem custo cadastrado nem entrada): 1 un × 200.00 = 200.00, tributos = 0 => Rec. Líq. = 200.00
        #      custo_realizado.disponivel = False (NÃO inventa zero!)
        prop = Proposta.objects.create(
            numero='PROP-20260605-0001',
            cliente=self.cli,
            data=date(2026, 6, 5),
            validade=date(2026, 6, 20),
            vendedor_ref=self.vendedor,
            vendedor=self.vendedor.nome,
        )
        ip1 = ItemProposta.objects.create(
            proposta=prop,
            produto=self.prod_rastreado,
            quantidade=Decimal('2.000'),
            valor_unitario=Decimal('500.00'),
            preco_final=Decimal('500.00'),
            custo_utilizado=Decimal('280.00'),
            custo_final=Decimal('300.00'),
            margem_resultante=Decimal('40.00'),
            lucro_resultante=Decimal('400.00'),
        )
        pv = PedidoVenda.objects.create(
            numero='PV-20260606-0001',
            cliente=self.cli,
            data=date(2026, 6, 6),
            proposta=prop,
            vendedor_ref=self.vendedor,
            vendedor=self.vendedor.nome,
        )
        ipv1 = ItemPedidoVenda.objects.create(
            pedido=pv,
            item_proposta=ip1,
            produto=self.prod_rastreado,
            quantidade=Decimal('2.000'),
            valor_unitario=Decimal('500.00'),
            corrida=corrida,
        )
        ipv2 = ItemPedidoVenda.objects.create(
            pedido=pv,
            produto=self.prod_sem_custo,
            quantidade=Decimal('1.000'),
            valor_unitario=Decimal('200.00'),
        )
        fat = FaturamentoPedidoVenda.objects.create(
            pedido=pv,
            status=FaturamentoPedidoVenda.Status.GERADO_NFE,
        )
        ifat1 = ItemFaturamentoPedidoVenda.objects.create(
            faturamento=fat,
            item_pedido=ipv1,
            produto=self.prod_rastreado,
            quantidade=Decimal('2.000'),
            valor_unitario=Decimal('500.0000'),
            valor_total=Decimal('1000.00'),
        )
        ifat2 = ItemFaturamentoPedidoVenda.objects.create(
            faturamento=fat,
            item_pedido=ipv2,
            produto=self.prod_sem_custo,
            quantidade=Decimal('1.000'),
            valor_unitario=Decimal('200.0000'),
            valor_total=Decimal('200.00'),
        )
        nf = NFeSaida.objects.create(
            numero='88001',
            numero_nfe='88001',
            data=date(2026, 6, 10),
            cliente=self.cli,
            pedido_venda=pv,
            faturamento_pedido_venda=fat,
            valor_total=Decimal('1200.00'),
            fin_nfe='1',
            status='AUTORIZADA_PRODUCAO',
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
        )
        ItemNFeSaida.objects.create(
            nf=nf,
            item_faturamento_pedido=ifat1,
            produto=self.prod_rastreado,
            corrida=corrida,
            quantidade=Decimal('2.000'),
            valor=Decimal('500.0000'),
            snapshot_fiscal={'valor_icms': '100.00'},
        )
        ItemNFeSaida.objects.create(
            nf=nf,
            item_faturamento_pedido=ifat2,
            produto=self.prod_sem_custo,
            quantidade=Decimal('1.000'),
            valor=Decimal('200.0000'),
            snapshot_fiscal={},
        )

        res = self.client.get('/api/financeiro/relatorios/margem/?mes=2026-06')
        self.assertEqual(res.status_code, 200, res.content)
        body = res.json()
        cards = body['cards']

        self.assertEqual(cards['receita_bruta_realizada'], '1200.00')
        self.assertEqual(cards['tributos_vendas'], '100.00')
        self.assertEqual(cards['receita_liquida_realizada'], '1100.00')
        # Somente o item 1 possui custo realizado -> RL comparável = 900.00, Custo = 640.00 (600 + 40 CT-e)
        self.assertEqual(cards['receita_liquida_com_custo'], '900.00')
        self.assertEqual(cards['custo_realizado_total'], '640.00')
        self.assertEqual(cards['frete_cte_rateado_total'], '40.00')
        self.assertEqual(cards['lucro_realizado_total'], '260.00')
        self.assertEqual(cards['margem_realizada_pct'], '28.89')
        self.assertEqual(cards['margem_prevista_pct'], '40.00')
        self.assertEqual(cards['desvio_margem_pp'], '-11.11')
        self.assertEqual(cards['cobertura']['total_itens'], 2)
        self.assertEqual(cards['cobertura']['itens_com_custo_realizado'], 1)
        self.assertEqual(cards['cobertura']['itens_sem_custo_realizado'], 1)
        self.assertEqual(cards['cobertura']['cobertura_custo_pct'], '50.00')

        # Item 1 rastreado com CT-e
        it1 = next(i for i in body['itens'] if i['produto_codigo'] == 'VG-300-150')
        self.assertEqual(it1['proposta_numero'], 'PROP-20260605-0001')
        self.assertEqual(it1['pedido_venda_numero'], 'PV-20260606-0001')
        self.assertTrue(it1['custo_realizado']['disponivel'])
        self.assertEqual(it1['custo_realizado']['fonte'], 'ENTRADA_CONFERIDA_COM_CTE')
        self.assertEqual(it1['custo_realizado']['custo_unitario_mercadoria'], '300.0000')
        self.assertEqual(it1['custo_realizado']['frete_cte_rateado_unitario'], '20.0000')
        self.assertEqual(it1['custo_realizado']['custo_total'], '640.00')
        self.assertEqual(it1['desvio_margem_pp'], '-11.11')

        # Item 2 sem custo: disponivel=False, custo_total=None, lucro=None, margem_pct=None (ZERO fake proibido!)
        it2 = next(i for i in body['itens'] if i['produto_codigo'] == 'PE-000-001')
        self.assertFalse(it2['custo_realizado']['disponivel'])
        self.assertEqual(it2['custo_realizado']['fonte'], 'INDISPONIVEL')
        self.assertIsNone(it2['custo_realizado']['custo_total'])
        self.assertFalse(it2['realizado']['disponivel'])
        self.assertIsNone(it2['realizado']['lucro'])
        self.assertIsNone(it2['realizado']['margem_pct'])

        # Filtro apenas_com_custo_indisponivel=true retorna apenas item 2
        res_ind = self.client.get(
            '/api/financeiro/relatorios/margem/?mes=2026-06&apenas_com_custo_indisponivel=true',
        )
        self.assertEqual(res_ind.status_code, 200)
        self.assertEqual(res_ind.json()['total_itens'], 1)
        self.assertEqual(res_ind.json()['itens'][0]['produto_codigo'], 'PE-000-001')

        # Agrupamento por vendedor identifica Carlos Vendas
        self.assertEqual(body['por_vendedor'][0]['nome'], 'Carlos Vendas')

    def test_margem_sem_n_plus_1(self):
        for i in range(8):
            nf = NFeSaida.objects.create(
                numero=f'8900{i}',
                numero_nfe=f'8900{i}',
                data=date(2026, 7, 1 + i),
                cliente=self.cli,
                valor_total=Decimal('1000.00'),
                fin_nfe='1',
                status='AUTORIZADA_PRODUCAO',
                status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            )
            ItemNFeSaida.objects.create(
                nf=nf,
                produto=self.prod_rastreado,
                quantidade=Decimal('2.000'),
                valor=Decimal('500.0000'),
                snapshot_fiscal={'valor_icms': '100.00'},
            )

        # 3 queries constantes (NF-e + prefetch itens/cadeia + entradas conferidas por produto;
        # sem corridas faltantes nem chaves de entrada para CT-e)
        with self.assertNumQueries(3):
            res = self.client.get('/api/financeiro/relatorios/margem/?mes=2026-07')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['total_itens'], 8)
        self.assertEqual(res.json()['itens'][0]['custo_realizado']['fonte'], 'CUSTO_CADASTRO_PRODUTO')
