"""BI Dashboard (etapa 3): indicadores de período, comparação e drill-down."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Fornecedor
from apps.comercial.models import PedidoVenda, Proposta
from apps.corridas.models import Corrida
from apps.financeiro.models import TituloFinanceiro
from apps.fiscal.models import EstoqueCorrida, ItemNFeSaida, NFeSaida
from apps.produtos.models import Produto
from nexus_erp.dashboard_filters import parse_dashboard_filters, periodo_anterior


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'


class DashboardBIEtapa3Tests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('bi_etapa3', 'admin@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.hoje = timezone.localdate()
        self.cliente = Cliente.objects.create(razao_social='Cliente E3', cnpj=_cnpj(), uf='SP')
        self.fornecedor = Fornecedor.objects.create(razao_social='Forn E3', cnpj=_cnpj(), uf='SP')

    def _kpis(self, modulo, params=None):
        data = self.client.get(f'/api/dashboard/{modulo}/', params or {}).json()
        return data, {x['id']: x for x in data['kpis']}

    def test_filtro_ultimos_90_dias_e_periodo_anterior(self):
        f = parse_dashboard_filters({'periodo': 'ultimos_90_dias'})
        self.assertEqual((f.data_fim - f.data_inicio).days, 89)
        self.assertEqual(f.label, 'Últimos 90 dias')
        ant = periodo_anterior(f)
        self.assertEqual(ant.data_fim, f.data_inicio - timedelta(days=1))
        self.assertEqual((ant.data_fim - ant.data_inicio).days, 89)

    def test_comercial_ticket_conversao_e_variacao(self):
        # Período atual (mês): 2 faturados de 300 e 100 -> ticket 200.
        for numero, valor in (('PV-E3-A', '300'), ('PV-E3-B', '100')):
            PedidoVenda.objects.create(
                numero=numero, cliente=self.cliente, data=self.hoje,
                status='FATURADO', valor_total=Decimal(valor),
            )
        # Janela anterior de mesma duração: 1 faturado de 200.
        f = parse_dashboard_filters({'periodo': 'mes_atual'})
        ant = periodo_anterior(f)
        PedidoVenda.objects.create(
            numero='PV-E3-ANT', cliente=self.cliente, data=ant.data_fim,
            status='FATURADO', valor_total=Decimal('200'),
        )
        Proposta.objects.create(
            numero='PROP-E3-G', cliente=self.cliente, data=self.hoje,
            validade=self.hoje + timedelta(days=10), status='CONVERTIDA',
            valor_total=Decimal('500'),
        )
        Proposta.objects.create(
            numero='PROP-E3-P', cliente=self.cliente, data=self.hoje,
            validade=self.hoje + timedelta(days=10), status='Rejeitada',
            valor_total=Decimal('500'),
        )
        data, k = self._kpis('comercial')
        self.assertEqual(k['valor_faturado']['valor'], '400.00')
        self.assertEqual(k['ticket_medio']['valor'], '200.00')
        self.assertEqual(k['propostas_ganhas']['valor'], 1)
        self.assertEqual(k['propostas_perdidas']['valor'], 1)
        self.assertEqual(k['taxa_conversao']['valor'], '50.0')
        self.assertEqual(k['taxa_conversao']['formato'], 'percentual')
        # 400 vs 200 no período anterior = +100,0%
        self.assertEqual(k['valor_faturado']['valor_anterior'], '200.00')
        self.assertEqual(k['valor_faturado']['variacao_pct'], '100.0')
        self.assertIn('periodo_anterior', data)
        # KPI de foto não compara
        self.assertNotIn('variacao_pct', k['pedidos_abertos'])
        # drill-down presente
        self.assertEqual(k['ticket_medio']['link'], '/pedidos-venda?status=FATURADO')
        graficos = {g['id']: g for g in data['graficos']}
        self.assertEqual(graficos['vendas_valor_periodo']['link'], '/pedidos-venda?status=FATURADO')
        self.assertTrue(graficos['propostas_funil_periodo']['dados'][0]['link'])

    def test_fiscal_periodo_e_impostos_snapshot(self):
        produto = Produto.objects.create(
            codigo_completo='BI-E3-FISC', descricao='Produto fiscal E3', material='Aço',
        )
        nf = NFeSaida.objects.create(
            numero='9001', cliente=self.cliente, data=self.hoje,
            status='AUTORIZADA', valor_total=Decimal('1000'),
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
        )
        ItemNFeSaida.objects.create(
            nf=nf, produto=produto, quantidade=Decimal('1'), valor=Decimal('1000'),
            snapshot_fiscal={'valor_icms': '180.00', 'valor_pis': '16.50', 'valor_cofins': '76.00'},
        )
        NFeSaida.objects.create(
            numero='9002', cliente=self.cliente, data=self.hoje,
            status='REJEITADA', valor_total=Decimal('10'),
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.REJEITADA_PRODUCAO,
        )
        data, k = self._kpis('fiscal')
        self.assertEqual(k['nfe_emitidas_periodo']['valor'], 2)
        self.assertEqual(k['nfe_autorizadas_periodo']['valor'], 1)
        self.assertEqual(k['nfe_valor_autorizado_periodo']['valor'], '1000.00')
        self.assertEqual(k['nfe_rejeitadas_periodo']['valor'], 1)
        self.assertEqual(k['impostos_periodo']['valor'], '272.50')
        graficos = {g['id']: g for g in data['graficos']}
        self.assertIn('impostos_por_tipo', graficos)

    def test_estoque_valor_e_movimentacoes(self):
        produto = Produto.objects.create(
            codigo_completo='BI-E3-EST', descricao='Produto estoque E3', material='Aço',
            preco_custo=Decimal('10'), preco_venda=Decimal('25'),
            estoque_minimo=Decimal('100'),
        )
        corrida = Corrida.objects.create(
            numero='CORR-E3-EST', produto=produto, fornecedor=self.fornecedor,
            data_recebimento=self.hoje,
        )
        EstoqueCorrida.objects.create(produto=produto, corrida=corrida, saldo=Decimal('4'))
        data, k = self._kpis('estoque')
        self.assertEqual(k['valor_estoque_custo']['valor'], '40.00')
        self.assertEqual(k['valor_estoque_venda']['valor'], '100.00')
        self.assertEqual(k['estoque_baixo']['valor'], 1)
        self.assertIn('movimentacoes_periodo', k)
        rankings = {r['id']: r for r in data['rankings']}
        self.assertEqual(rankings['maior_valor_estoque']['itens'][0]['valor'], '40.00')

    def test_financeiro_fluxo_previsto_e_dre_resumido(self):
        TituloFinanceiro.objects.create(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            numero='CR-E3-1',
            descricao='Receber E3',
            cliente=self.cliente,
            valor_original=Decimal('700'),
            valor_aberto=Decimal('700'),
            data_emissao=self.hoje,
            data_vencimento=self.hoje,
            status=TituloFinanceiro.Status.EM_ABERTO,
        )
        TituloFinanceiro.objects.create(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            numero='CP-E3-1',
            descricao='Pagar E3',
            fornecedor=self.fornecedor,
            valor_original=Decimal('200'),
            valor_aberto=Decimal('200'),
            data_emissao=self.hoje,
            data_vencimento=self.hoje,
            status=TituloFinanceiro.Status.EM_ABERTO,
        )
        data, k = self._kpis('financeiro')
        self.assertEqual(k['fluxo_entradas_previstas']['valor'], '700.00')
        self.assertEqual(k['fluxo_saidas_previstas']['valor'], '200.00')
        self.assertEqual(k['fluxo_saldo_previsto_periodo']['valor'], '500.00')
        self.assertIn('dre_receita_liquida', k)
        self.assertIn('dre_resultado_liquido', k)
        self.assertEqual(k['dre_resultado_liquido']['link'], '/gestao-resultado')
        graficos = {g['id']: g for g in data['graficos']}
        self.assertIn('fluxo_previsto_periodo', graficos)
