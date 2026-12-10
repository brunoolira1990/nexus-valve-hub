"""Testes da Etapa 2 — Financeiro / Gestão de Resultado.

Cobre:
- `saldo_inicial` e `data_saldo_inicial` opcionais em `ContaFinanceira`, cálculo de saldo
  respeitando data de referência, reembolsos, exclusão de estornos e movimentos sem caixa, sem N+1.
- Endpoint somente leitura `GET /api/financeiro/relatorios/fluxo-caixa/` (Previsto × Realizado)
  sem duplicar parcelas baixadas, com agrupamento diário/mensal e `assertNumQueries` sem N+1.
- Reversibilidade da migration `0009_contafinanceira_saldo_inicial`.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Fornecedor
from apps.financeiro.constants import FormaPagamentoCodigo
from apps.financeiro.models import (
    CategoriaFinanceira,
    CentroCusto,
    ContaFinanceira,
    CreditoFinanceiro,
    TituloFinanceiro,
)
from apps.financeiro.services.baixa import estornar_baixa_financeira, registrar_baixa_financeira
from apps.financeiro.services.credito import (
    aplicar_credito_em_titulo,
    criar_credito_financeiro,
    reembolsar_credito,
)
from apps.financeiro.services.titulo import criar_titulo_financeiro


class ContaFinanceiraSaldoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_etapa2_conta', 'fin_e2_c@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.cli = Cliente.objects.create(razao_social='Cliente E2', cnpj='61111222000101')
        self.forn = Fornecedor.objects.create(razao_social='Fornecedor E2', cnpj='62222333000102')

    def test_crud_saldo_inicial_e_calculo_respeitando_data_e_movimentos(self):
        # Criação retrocompatível sem saldo inicial
        r_retro = self.client.post(
            '/api/financeiro/contas/',
            {'nome': 'Caixa Sem Saldo', 'tipo': 'CAIXA', 'ativo': True},
            format='json',
        )
        self.assertEqual(r_retro.status_code, 201, r_retro.content)
        self.assertIsNone(r_retro.json()['saldo_inicial'])
        self.assertIsNone(r_retro.json()['data_saldo_inicial'])
        self.assertFalse(r_retro.json()['possui_saldo_inicial'])
        self.assertEqual(r_retro.json()['saldo_calculado'], '0.00')

        # Conta bancária com saldo inicial em 2026-06-01
        r_banco = self.client.post(
            '/api/financeiro/contas/',
            {
                'nome': 'Conta Movimento',
                'tipo': 'BANCO',
                'banco': 'Itaú',
                'saldo_inicial': '10000.00',
                'data_saldo_inicial': '2026-06-01',
                'ativo': True,
            },
            format='json',
        )
        self.assertEqual(r_banco.status_code, 201, r_banco.content)
        conta_id = r_banco.json()['id']

        # Movimento ANTERIOR a data_saldo_inicial (2026-05-20): NÃO deve somar ao saldo_inicial
        t_ant = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 5, 1),
            data_vencimento=date(2026, 5, 20),
            valor_original=Decimal('5000.00'),
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_ant,
            valor=Decimal('5000.00'),
            data_baixa=date(2026, 5, 20),
            conta_financeira_id=conta_id,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )

        # Recebimento em 2026-06-05 (+1500.00)
        t_rec = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 1),
            data_vencimento=date(2026, 6, 5),
            valor_original=Decimal('1500.00'),
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_rec,
            valor=Decimal('1500.00'),
            data_baixa=date(2026, 6, 5),
            conta_financeira_id=conta_id,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )

        # Pagamento em 2026-06-06 (-400.00)
        t_pag = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.FORNECEDOR,
            data_emissao=date(2026, 6, 1),
            data_vencimento=date(2026, 6, 6),
            valor_original=Decimal('400.00'),
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_pag,
            valor=Decimal('400.00'),
            data_baixa=date(2026, 6, 6),
            conta_financeira_id=conta_id,
            forma_pagamento_codigo=FormaPagamentoCodigo.BOLETO,
            usuario=self.user,
        )

        # Baixa estornada NÃO deve afetar saldo
        t_est = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 1),
            data_vencimento=date(2026, 6, 7),
            valor_original=Decimal('700.00'),
            usuario=self.user,
        )
        b_est = registrar_baixa_financeira(
            titulo=t_est,
            valor=Decimal('700.00'),
            data_baixa=date(2026, 6, 7),
            conta_financeira_id=conta_id,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )
        estornar_baixa_financeira(b_est, motivo='Estorno teste', usuario=self.user)

        # Reembolso de crédito ao cliente (-100.00) deve reduzir o caixa real
        cred = criar_credito_financeiro(
            tipo=CreditoFinanceiro.Tipo.CLIENTE,
            cliente_id=self.cli.pk,
            valor_original=Decimal('300.00'),
            data_credito=date(2026, 6, 2),
            motivo='Devolução parcial',
            usuario=self.user,
        )
        reembolsar_credito(
            cred,
            valor=Decimal('100.00'),
            data_reembolso=date(2026, 6, 8),
            conta_financeira_id=conta_id,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            observacoes='Reembolso via Pix',
            usuario=self.user,
        )
        # Uso de crédito (sem caixa) NÃO deve alterar o saldo da conta
        aplicar_credito_em_titulo(
            cred,
            t_est,
            valor=Decimal('200.00'),
            data_aplicacao=date(2026, 6, 9),
            motivo='Abater título',
            usuario=self.user,
        )

        # Saldo esperado = 10000 + 1500 - 400 - 100 = 11000.00
        res_det = self.client.get(f'/api/financeiro/contas/{conta_id}/')
        self.assertEqual(res_det.status_code, 200)
        body = res_det.json()
        self.assertEqual(body['entradas_realizadas'], '1500.00')
        self.assertEqual(body['saidas_realizadas'], '500.00')
        self.assertEqual(body['saldo_calculado'], '11000.00')

        # Endpoint consolidado de saldos em 2026-06-30 (1 query SQL)
        with self.assertNumQueries(1):
            res_saldos = self.client.get('/api/financeiro/contas/saldos/?data_referencia=2026-06-30')
        self.assertEqual(res_saldos.status_code, 200)
        self.assertEqual(res_saldos.json()['totais']['saldo_calculado_total'], '11000.00')

        # Em data anterior à data_saldo_inicial (2026-05-31), saldo da conta deve ser 0.00
        res_antes = self.client.get('/api/financeiro/contas/saldos/?data_referencia=2026-05-31')
        self.assertEqual(res_antes.status_code, 200)
        self.assertEqual(res_antes.json()['totais']['saldo_calculado_total'], '0.00')

    def test_listagem_contas_sem_n_plus_1(self):
        for i in range(8):
            ContaFinanceira.objects.create(
                nome=f'Conta {i}',
                tipo='CAIXA',
                saldo_inicial=Decimal('100.00'),
                ativo=True,
            )
        # 1 única query SQL anotada (AutocompleteOrPaginationMixin com limit=50)
        with self.assertNumQueries(1):
            res = self.client.get('/api/financeiro/contas/?limit=50')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        items = data['results'] if isinstance(data, dict) else data
        self.assertEqual(len(items), 8)


class FluxoCaixaPrevistoRealizadoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_etapa2_fc', 'fin_e2_fc@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.cli = Cliente.objects.create(razao_social='Cliente FC', cnpj='63333444000103')
        self.forn = Fornecedor.objects.create(razao_social='Fornecedor FC', cnpj='64444555000104')
        self.conta = ContaFinanceira.objects.create(
            nome='Banco Fluxo',
            tipo='BANCO',
            banco='Bradesco',
            saldo_inicial=Decimal('5000.00'),
            data_saldo_inicial=date(2026, 6, 1),
            ativo=True,
        )
        self.cc = CentroCusto.objects.create(nome='Operações FC')
        self.cat_rec = CategoriaFinanceira.objects.create(
            nome='Vendas FC',
            tipo='RECEITA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.RECEITA_BRUTA,
        )

    def test_fluxo_caixa_reconcilia_parcial_sem_duplicar_e_projeccao_mensal(self):
        # Movimento em 2026-06-05 (antes da janela 10..20): entra no saldo_inicial_periodo (+1000 => 6000)
        t_hist = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 1),
            data_vencimento=date(2026, 6, 5),
            valor_original=Decimal('1000.00'),
            conta_financeira_prevista_id=self.conta.pk,
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_hist,
            valor=Decimal('1000.00'),
            data_baixa=date(2026, 6, 5),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )

        # Título CR de 1000.00 com vencimento 2026-06-15 e baixa PARCIAL de 600.00 em 2026-06-12:
        # -> Realizado em 2026-06-12 = 600.00
        # -> Previsto em 2026-06-15 = SOMENTE valor_aberto = 400.00 (ZERO duplicação!)
        t_parcial = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 1),
            data_vencimento=date(2026, 6, 15),
            valor_original=Decimal('1000.00'),
            conta_financeira_prevista_id=self.conta.pk,
            categoria_id=self.cat_rec.pk,
            centro_custo_id=self.cc.pk,
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_parcial,
            valor=Decimal('600.00'),
            data_baixa=date(2026, 6, 12),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.TRANSFERENCIA_BANCARIA,
            usuario=self.user,
        )

        # Título CP totalmente aberto de 300.00 vencendo em 2026-06-18
        criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.FORNECEDOR,
            data_emissao=date(2026, 6, 2),
            data_vencimento=date(2026, 6, 18),
            valor_original=Decimal('300.00'),
            conta_financeira_prevista_id=self.conta.pk,
            usuario=self.user,
        )

        # Título CP vencido antes do período (2026-06-08) de 200.00
        criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.FORNECEDOR,
            data_emissao=date(2026, 6, 1),
            data_vencimento=date(2026, 6, 8),
            valor_original=Decimal('200.00'),
            conta_financeira_prevista_id=self.conta.pk,
            usuario=self.user,
        )

        res = self.client.get(
            '/api/financeiro/relatorios/fluxo-caixa/?periodo=personalizado&data_inicio=2026-06-10&data_fim=2026-06-20',
        )
        self.assertEqual(res.status_code, 200, res.content)
        body = res.json()
        cards = body['cards']

        # Saldo inicial em 2026-06-10 = 5000 + 1000 (baixa dia 05) = 6000.00
        self.assertEqual(cards['saldo_inicial_periodo'], '6000.00')
        # Realizado no período = +600.00 -> saldo final realizado = 6600.00
        self.assertEqual(cards['entradas_realizadas'], '600.00')
        self.assertEqual(cards['saidas_realizadas'], '0.00')
        self.assertEqual(cards['saldo_final_realizado'], '6600.00')
        # Previsto pendente = +400.00 (restante do parcial, NÃO 1000!) e -500.00 (300 dia 18 + 200 vencido ant.)
        self.assertEqual(cards['entradas_previstas'], '400.00')
        self.assertEqual(cards['saidas_previstas'], '500.00')
        # Total entradas projetadas = 600 + 400 = 1000.00 (zero duplicação!)
        self.assertEqual(cards['entradas_projetadas'], '1000.00')
        # Saldo final projetado = 6600 + 400 - 500 = 6500.00
        self.assertEqual(cards['saldo_final_projetado'], '6500.00')
        self.assertEqual(cards['vencidos_anteriores']['quantidade'], 1)
        self.assertEqual(cards['vencidos_anteriores']['saidas'], '200.00')

        # Reconciliação por conta bate com total
        self.assertEqual(len(body['por_conta']), 1)
        self.assertEqual(body['por_conta'][0]['saldo_final_realizado'], '6600.00')
        self.assertEqual(body['por_conta'][0]['saldo_final_projetado'], '6500.00')

        # Sem projetar vencidos anteriores: saídas previstas caem para 300.00 e saldo projetado sobe para 6700.00
        res_sem_venc = self.client.get(
            '/api/financeiro/relatorios/fluxo-caixa/?periodo=personalizado&data_inicio=2026-06-10&data_fim=2026-06-20&projetar_vencidos_no_inicio=false',
        )
        self.assertEqual(res_sem_venc.status_code, 200)
        self.assertEqual(res_sem_venc.json()['cards']['saidas_previstas'], '300.00')
        self.assertEqual(res_sem_venc.json()['cards']['saldo_final_projetado'], '6700.00')

        # Agrupamento mensal
        res_mensal = self.client.get(
            '/api/financeiro/relatorios/fluxo-caixa/?periodo=personalizado&data_inicio=2026-06-10&data_fim=2026-07-10&agrupamento=mensal',
        )
        self.assertEqual(res_mensal.status_code, 200)
        chaves = [ln['chave'] for ln in res_mensal.json()['linhas']]
        self.assertEqual(chaves, ['2026-06', '2026-07'])

    def test_fluxo_caixa_sem_n_plus_1(self):
        for i in range(10):
            t = criar_titulo_financeiro(
                tipo=TituloFinanceiro.Tipo.RECEBER if i % 2 == 0 else TituloFinanceiro.Tipo.PAGAR,
                cliente_id=self.cli.pk if i % 2 == 0 else None,
                fornecedor_id=self.forn.pk if i % 2 != 0 else None,
                tipo_lancamento='' if i % 2 == 0 else TituloFinanceiro.TipoLancamentoPagar.FORNECEDOR,
                data_emissao=date(2026, 6, 1),
                data_vencimento=date(2026, 6, 10) + timedelta(days=i),
                valor_original=Decimal('200.00'),
                conta_financeira_prevista_id=self.conta.pk,
                usuario=self.user,
            )
            registrar_baixa_financeira(
                titulo=t,
                valor=Decimal('50.00'),
                data_baixa=date(2026, 6, 10) + timedelta(days=i),
                conta_financeira_id=self.conta.pk,
                forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
                usuario=self.user,
            )

        # 4 queries constantes: contas + baixas anteriores + baixas do período + títulos em aberto
        with self.assertNumQueries(4):
            res = self.client.get(
                '/api/financeiro/relatorios/fluxo-caixa/?periodo=personalizado&data_inicio=2026-06-05&data_fim=2026-06-30',
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['total_movimentos_realizados'], 10)
        self.assertEqual(res.json()['total_titulos_previstos'], 10)


class FinanceiroMigration0009ReversibilidadeTests(TransactionTestCase):
    def test_reversibilidade_migration_0009_contafinanceira_saldo_inicial(self):
        executor = MigrationExecutor(connection)
        leaf_nodes = executor.loader.graph.leaf_nodes('financeiro')
        try:
            executor.migrate([('financeiro', '0009_contafinanceira_saldo_inicial')])
            with connection.cursor() as cursor:
                cols_0009 = {
                    c.name
                    for c in connection.introspection.get_table_description(
                        cursor,
                        'financeiro_contafinanceira',
                    )
                }
            self.assertIn('saldo_inicial', cols_0009)
            self.assertIn('data_saldo_inicial', cols_0009)

            # Reverte para 0008
            executor = MigrationExecutor(connection)
            executor.migrate([('financeiro', '0008_categoria_grupo_dre')])
            with connection.cursor() as cursor:
                cols_0008 = {
                    c.name
                    for c in connection.introspection.get_table_description(
                        cursor,
                        'financeiro_contafinanceira',
                    )
                }
            self.assertNotIn('saldo_inicial', cols_0008)
            self.assertNotIn('data_saldo_inicial', cols_0008)

            # Reaplica 0009
            executor = MigrationExecutor(connection)
            executor.migrate([('financeiro', '0009_contafinanceira_saldo_inicial')])
            with connection.cursor() as cursor:
                cols_reap = {
                    c.name
                    for c in connection.introspection.get_table_description(
                        cursor,
                        'financeiro_contafinanceira',
                    )
                }
            self.assertIn('saldo_inicial', cols_reap)
            self.assertIn('data_saldo_inicial', cols_reap)
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(leaf_nodes)
