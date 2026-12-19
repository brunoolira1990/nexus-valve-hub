"""Testes da Etapa 1 — Financeiro / Gestão de Resultado.

Cobre:
- Classificação opcional `grupo_dre` em `CategoriaFinanceira` + filtros + choices endpoint.
- Endpoint somente leitura de Aging CR/CP (faixas, PMR/PMP, segregação venda própria vs. REP_COMISSAO, sem N+1).
- Endpoint somente leitura de Análise por Centro de Custo (competência, vencimento, caixa, sem centro, sem N+1).
- Reversibilidade da migration 0008_categoria_grupo_dre.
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
from apps.financeiro.constants import FormaPagamentoCodigo, TipoMovimentoFinanceiro
from apps.financeiro.models import (
    BaixaFinanceira,
    CategoriaFinanceira,
    CentroCusto,
    ContaFinanceira,
    TituloFinanceiro,
)
from apps.financeiro.services.baixa import estornar_baixa_financeira, registrar_baixa_financeira
from apps.financeiro.services.titulo import criar_titulo_financeiro


class CategoriaGrupoDreTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_etapa1_cat', 'fin_cat@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_crud_grupo_dre_opcional_e_filtros(self):
        # Criação retrocompatível sem informar grupo_dre
        r1 = self.client.post(
            '/api/financeiro/categorias/',
            {'nome': 'Vendas Sem Grupo', 'tipo': 'RECEITA', 'ativo': True},
            format='json',
        )
        self.assertEqual(r1.status_code, 201, r1.content)
        cat1 = r1.json()
        self.assertIsNone(cat1['grupo_dre'])
        self.assertIsNone(cat1['grupo_dre_label'])

        # Criação com grupo_dre explícito
        r2 = self.client.post(
            '/api/financeiro/categorias/',
            {
                'nome': 'Frete de Vendas',
                'tipo': 'DESPESA',
                'grupo_dre': CategoriaFinanceira.GrupoDRE.DESPESA_COMERCIAL,
                'ativo': True,
            },
            format='json',
        )
        self.assertEqual(r2.status_code, 201, r2.content)
        cat2 = r2.json()
        self.assertEqual(cat2['grupo_dre'], 'DESPESA_COMERCIAL')
        self.assertEqual(cat2['grupo_dre_label'], 'Despesas comerciais')

        # Filtro por grupo específico
        rf_com = self.client.get('/api/financeiro/categorias/?grupo_dre=DESPESA_COMERCIAL')
        self.assertEqual(rf_com.status_code, 200)
        nomes_com = [item['nome'] for item in rf_com.json()['results']]
        self.assertEqual(nomes_com, ['Frete de Vendas'])

        # Filtro por SEM_CLASSIFICACAO
        rf_sem = self.client.get('/api/financeiro/categorias/?grupo_dre=SEM_CLASSIFICACAO')
        self.assertEqual(rf_sem.status_code, 200)
        nomes_sem = [item['nome'] for item in rf_sem.json()['results']]
        self.assertIn('Vendas Sem Grupo', nomes_sem)
        self.assertNotIn('Frete de Vendas', nomes_sem)

        # Limpar grupo_dre enviando string vazia volta para None
        r_patch = self.client.patch(
            f"/api/financeiro/categorias/{cat2['id']}/",
            {'grupo_dre': ''},
            format='json',
        )
        self.assertEqual(r_patch.status_code, 200)
        self.assertIsNone(r_patch.json()['grupo_dre'])
        self.assertIsNone(r_patch.json()['grupo_dre_label'])

    def test_endpoint_grupos_dre_lista_todas_opcoes(self):
        res = self.client.get('/api/financeiro/categorias/grupos-dre/')
        self.assertEqual(res.status_code, 200)
        codigos = [g['codigo'] for g in res.json()['grupos_dre']]
        self.assertEqual(codigos, [c for c, _ in CategoriaFinanceira.GrupoDRE.choices])


class AgingCrCpTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_etapa1_aging', 'fin_aging@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.cli1 = Cliente.objects.create(razao_social='Cliente Industrial A', cnpj='11222333000181')
        self.cli2 = Cliente.objects.create(razao_social='Representada B', cnpj='22333444000192')
        self.forn = Fornecedor.objects.create(razao_social='Fornecedor Metais Ltda', cnpj='33444555000103')
        self.conta = ContaFinanceira.objects.create(nome='Banco Principal', tipo='BANCO', banco='Itaú')
        self.cc_com = CentroCusto.objects.create(nome='Comercial')
        self.cat_rec = CategoriaFinanceira.objects.create(
            nome='Venda Válvulas',
            tipo='RECEITA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.RECEITA_BRUTA,
        )
        self.cat_desp = CategoriaFinanceira.objects.create(
            nome='Compra Matéria-Prima',
            tipo='DESPESA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.CUSTO_PRODUTOS_SERVICOS,
        )
        self.data_base = date(2026, 6, 30)

    def _criar_cr(self, emissao: date, vencimento: date, valor: str, **kwargs) -> TituloFinanceiro:
        return criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=kwargs.pop('cliente_id', self.cli1.pk),
            data_emissao=emissao,
            data_vencimento=vencimento,
            valor_original=Decimal(valor),
            origem_tipo=kwargs.pop('origem_tipo', TituloFinanceiro.OrigemTipo.NFE_SAIDA),
            categoria_id=kwargs.pop('categoria_id', self.cat_rec.pk),
            centro_custo_id=kwargs.pop('centro_custo_id', self.cc_com.pk),
            usuario=self.user,
            **kwargs,
        )

    def _criar_cp(self, emissao: date, vencimento: date, valor: str, **kwargs) -> TituloFinanceiro:
        return criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.FORNECEDOR,
            data_emissao=emissao,
            data_vencimento=vencimento,
            valor_original=Decimal(valor),
            origem_tipo=kwargs.pop('origem_tipo', TituloFinanceiro.OrigemTipo.NFE_ENTRADA),
            categoria_id=kwargs.pop('categoria_id', self.cat_desp.pk),
            centro_custo_id=kwargs.pop('centro_custo_id', self.cc_com.pk),
            usuario=self.user,
            **kwargs,
        )

    def test_aging_faixas_segregacao_rep_comissao_e_pmr_pmp(self):
        # CR A vencer (10 dias após data_base) - venda própria
        self._criar_cr(date(2026, 6, 20), date(2026, 7, 10), '1000.00')
        # CR Vencido 15 dias (faixa 1-30) - venda própria
        self._criar_cr(date(2026, 5, 15), date(2026, 6, 15), '500.00')
        # CR Vencido 45 dias (faixa 31-60) - REP_COMISSAO
        self._criar_cr(
            date(2026, 4, 15),
            date(2026, 5, 16),
            '300.00',
            cliente_id=self.cli2.pk,
            origem_tipo=TituloFinanceiro.OrigemTipo.REP_COMISSAO,
        )
        # CR Vencido 100 dias (faixa >90) - cancelado (NÃO deve entrar!)
        t_canc = self._criar_cr(date(2026, 2, 1), date(2026, 3, 22), '999.00')
        t_canc.cancelado = True
        t_canc.status = TituloFinanceiro.Status.CANCELADO
        t_canc.save(update_fields=['cancelado', 'status'])

        # CP Vencido 70 dias (faixa 61-90)
        self._criar_cp(date(2026, 3, 20), date(2026, 4, 21), '400.00')

        # CR quitado em 20 dias (PMR = 20d, valor 200) - venda própria
        t_cr_quit = self._criar_cr(date(2026, 6, 1), date(2026, 6, 21), '200.00')
        registrar_baixa_financeira(
            titulo=t_cr_quit,
            valor=Decimal('200.00'),
            data_baixa=date(2026, 6, 21),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )
        # CR REP_COMISSAO quitado em 40 dias (valor 200) -> PMR geral = (20*200 + 40*200)/400 = 30.0d
        t_rep_quit = self._criar_cr(
            date(2026, 5, 1),
            date(2026, 6, 10),
            '200.00',
            cliente_id=self.cli2.pk,
            origem_tipo=TituloFinanceiro.OrigemTipo.REP_COMISSAO,
        )
        registrar_baixa_financeira(
            titulo=t_rep_quit,
            valor=Decimal('200.00'),
            data_baixa=date(2026, 6, 10),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.TRANSFERENCIA_BANCARIA,
            usuario=self.user,
        )
        # Baixa estornada não deve entrar no PMR
        t_est = self._criar_cr(date(2026, 1, 1), date(2026, 7, 15), '100.00')
        b_est = registrar_baixa_financeira(
            titulo=t_est,
            valor=Decimal('100.00'),
            data_baixa=date(2026, 6, 25),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )
        estornar_baixa_financeira(baixa=b_est, motivo='Erro de lançamento', usuario=self.user)

        # CP quitado em 10 dias (PMP = 10.0d)
        t_cp_quit = self._criar_cp(date(2026, 6, 1), date(2026, 6, 11), '500.00')
        registrar_baixa_financeira(
            titulo=t_cp_quit,
            valor=Decimal('500.00'),
            data_baixa=date(2026, 6, 11),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.BOLETO,
            usuario=self.user,
        )

        res = self.client.get(f'/api/financeiro/relatorios/aging/?data_base={self.data_base.isoformat()}')
        self.assertEqual(res.status_code, 200, res.content)
        body = res.json()

        # CR abertos: 1000 (a vencer) + 100 (t_est reaberto a vencer) + 500 (1-30) + 300 (31-60 REP) = 1900.00
        self.assertEqual(body['receber']['total_em_aberto'], '1900.00')
        self.assertEqual(body['receber']['total_vencido'], '800.00')
        self.assertEqual(body['receber']['total_a_vencer'], '1100.00')

        faixas_cr = {f['codigo']: f for f in body['receber']['faixas']}
        self.assertEqual(faixas_cr['A_VENCER']['valor'], '1100.00')
        self.assertEqual(faixas_cr['VENCIDO_1_30']['valor'], '500.00')
        self.assertEqual(faixas_cr['VENCIDO_31_60']['valor'], '300.00')

        # Segregação venda própria vs REP_COMISSAO
        self.assertEqual(body['receber']['por_segmento']['venda_propria']['total_em_aberto'], '1600.00')
        self.assertEqual(body['receber']['por_segmento']['rep_comissao']['total_em_aberto'], '300.00')
        self.assertEqual(body['receber']['por_segmento']['rep_comissao']['total_vencido'], '300.00')

        # CP: 400.00 na faixa 61-90
        self.assertEqual(body['pagar']['total_em_aberto'], '400.00')
        faixas_cp = {f['codigo']: f for f in body['pagar']['faixas']}
        self.assertEqual(faixas_cp['VENCIDO_61_90']['valor'], '400.00')

        # PMR / PMP / Ciclo
        ind = body['indicadores']
        self.assertEqual(ind['pmr_dias'], 30.0)
        self.assertEqual(ind['pmr_venda_propria_dias'], 20.0)
        self.assertEqual(ind['pmr_rep_comissao_dias'], 40.0)
        self.assertEqual(ind['pmp_dias'], 10.0)
        self.assertEqual(ind['ciclo_financeiro_dias'], 20.0)

        # Filtro exclusivo REP_COMISSAO + cortes customizados
        res_rep = self.client.get(
            f'/api/financeiro/relatorios/aging/?data_base={self.data_base.isoformat()}&segmento=REP_COMISSAO&cortes=15,40',
        )
        self.assertEqual(res_rep.status_code, 200)
        body_rep = res_rep.json()
        self.assertEqual(body_rep['receber']['total_em_aberto'], '300.00')
        self.assertEqual(body_rep['filtros']['cortes_dias'], [15, 40])
        codigos_rep = [f['codigo'] for f in body_rep['receber']['faixas']]
        self.assertIn('VENCIDO_ACIMA_40', codigos_rep)

    def test_aging_sem_n_plus_1(self):
        for idx in range(12):
            self._criar_cr(
                self.data_base - timedelta(days=40 + idx),
                self.data_base - timedelta(days=idx),
                '100.00',
            )
            self._criar_cp(
                self.data_base - timedelta(days=35 + idx),
                self.data_base + timedelta(days=idx),
                '75.00',
            )

        # 3 queries constantes: títulos abertos + prefetch de rateios + baixas (PMR/PMP)
        with self.assertNumQueries(3):
            res = self.client.get(f'/api/financeiro/relatorios/aging/?data_base={self.data_base.isoformat()}')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['total_titulos_abertos'], 24)


class CentrosCustoAnaliseTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_etapa1_cc', 'fin_cc@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.cli = Cliente.objects.create(razao_social='Cliente CC', cnpj='44555666000114')
        self.forn = Fornecedor.objects.create(razao_social='Fornecedor CC', cnpj='55666777000125')
        self.conta = ContaFinanceira.objects.create(nome='Caixa CC', tipo='CAIXA')
        self.cc_ops = CentroCusto.objects.create(nome='Operações')
        self.cc_adm = CentroCusto.objects.create(nome='Administrativo')
        self.cat_rec = CategoriaFinanceira.objects.create(
            nome='Receita Vendas',
            tipo='RECEITA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.RECEITA_BRUTA,
        )
        self.cat_adm = CategoriaFinanceira.objects.create(
            nome='Aluguel Escritório',
            tipo='DESPESA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.DESPESA_ADMINISTRATIVA,
        )

    def test_centros_custo_regimes_competencia_vencimento_caixa_e_sem_centro(self):
        # Receita Operações: competência junho, vencimento julho, baixa em agosto
        t_rec = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 5),
            competencia=date(2026, 6, 1),
            data_vencimento=date(2026, 7, 10),
            valor_original=Decimal('2000.00'),
            categoria_id=self.cat_rec.pk,
            centro_custo_id=self.cc_ops.pk,
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_rec,
            valor=Decimal('1500.00'),
            data_baixa=date(2026, 8, 5),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )

        # Despesa Administrativo: competência junho, vencimento junho, baixa em junho
        t_desp = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.FORNECEDOR,
            data_emissao=date(2026, 6, 10),
            competencia=date(2026, 6, 10),
            data_vencimento=date(2026, 6, 20),
            valor_original=Decimal('600.00'),
            categoria_id=self.cat_adm.pk,
            centro_custo_id=self.cc_adm.pk,
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_desp,
            valor=Decimal('600.00'),
            data_baixa=date(2026, 6, 20),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.BOLETO,
            usuario=self.user,
        )

        # Despesa sem centro de custo em junho
        criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.DESPESA_OPERACIONAL,
            descricao='Serviço avulso',
            data_emissao=date(2026, 6, 15),
            data_vencimento=date(2026, 6, 25),
            valor_original=Decimal('250.00'),
            centro_custo_id=None,
            usuario=self.user,
        )

        # 1) Competência em junho/2026: receitas 2000, despesas 850 (600 + 250), resultado 1150
        res_comp = self.client.get(
            '/api/financeiro/relatorios/centros-custo/?regime=competencia&periodo=personalizado&data_inicio=2026-06-01&data_fim=2026-06-30',
        )
        self.assertEqual(res_comp.status_code, 200, res_comp.content)
        body_comp = res_comp.json()
        self.assertEqual(body_comp['cards']['total_receitas'], '2000.00')
        self.assertEqual(body_comp['cards']['total_despesas'], '850.00')
        self.assertEqual(body_comp['cards']['resultado_liquido'], '1150.00')
        self.assertEqual(body_comp['cards']['sem_centro_custo']['quantidade'], 1)
        self.assertEqual(body_comp['cards']['sem_centro_custo']['valor_movimentado'], '250.00')
        self.assertEqual(len(body_comp['linhas']), 3)

        # 2) Vencimento em julho/2026: somente a receita de 2000
        res_venc = self.client.get(
            '/api/financeiro/relatorios/centros-custo/?regime=vencimento&periodo=personalizado&data_inicio=2026-07-01&data_fim=2026-07-31',
        )
        self.assertEqual(res_venc.status_code, 200)
        self.assertEqual(res_venc.json()['cards']['total_receitas'], '2000.00')
        self.assertEqual(res_venc.json()['cards']['total_despesas'], '0.00')

        # 3) Caixa em agosto/2026: somente a baixa de 1500
        res_caixa = self.client.get(
            '/api/financeiro/relatorios/centros-custo/?regime=caixa&periodo=personalizado&data_inicio=2026-08-01&data_fim=2026-08-31',
        )
        self.assertEqual(res_caixa.status_code, 200)
        body_caixa = res_caixa.json()
        self.assertEqual(body_caixa['cards']['total_receitas'], '1500.00')
        self.assertEqual(body_caixa['cards']['total_despesas'], '0.00')
        self.assertEqual(len(body_caixa['baixas']), 1)

        # 4) Filtro incluir_sem_centro=false + grupo_dre=DESPESA_ADMINISTRATIVA
        res_filt = self.client.get(
            '/api/financeiro/relatorios/centros-custo/?regime=competencia&periodo=todos&incluir_sem_centro=false&grupo_dre=DESPESA_ADMINISTRATIVA',
        )
        self.assertEqual(res_filt.status_code, 200)
        body_filt = res_filt.json()
        self.assertEqual(body_filt['cards']['total_despesas'], '600.00')
        self.assertEqual(len(body_filt['linhas']), 1)
        self.assertEqual(body_filt['linhas'][0]['centro_custo_nome'], 'Administrativo')

    def test_centros_custo_sem_n_plus_1(self):
        for i in range(10):
            cc = self.cc_ops if i % 2 == 0 else self.cc_adm
            t = criar_titulo_financeiro(
                tipo=TituloFinanceiro.Tipo.RECEBER if i % 2 == 0 else TituloFinanceiro.Tipo.PAGAR,
                cliente_id=self.cli.pk if i % 2 == 0 else None,
                fornecedor_id=self.forn.pk if i % 2 != 0 else None,
                tipo_lancamento='' if i % 2 == 0 else TituloFinanceiro.TipoLancamentoPagar.FORNECEDOR,
                data_emissao=date(2026, 6, 1 + i),
                data_vencimento=date(2026, 6, 15 + i),
                valor_original=Decimal('100.00'),
                categoria_id=self.cat_rec.pk if i % 2 == 0 else self.cat_adm.pk,
                centro_custo_id=cc.pk,
                usuario=self.user,
            )
            registrar_baixa_financeira(
                titulo=t,
                valor=Decimal('100.00'),
                data_baixa=date(2026, 6, 20),
                conta_financeira_id=self.conta.pk,
                forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
                usuario=self.user,
            )

        # Competência: 4 queries constantes (títulos + baixas + prefetch de rateios dos dois)
        with self.assertNumQueries(4):
            r_comp = self.client.get('/api/financeiro/relatorios/centros-custo/?regime=competencia&periodo=todos')
        self.assertEqual(r_comp.status_code, 200)
        self.assertEqual(r_comp.json()['total_itens_vinculados'], 10)

        # Caixa: 2 queries constantes (baixas com select_related + prefetch de rateios)
        with self.assertNumQueries(2):
            r_caixa = self.client.get('/api/financeiro/relatorios/centros-custo/?regime=caixa&periodo=todos')
        self.assertEqual(r_caixa.status_code, 200)
        self.assertEqual(r_caixa.json()['total_itens_vinculados'], 10)


class FinanceiroMigration0008ReversibilidadeTests(TransactionTestCase):
    def test_reversibilidade_migration_0008_categoria_grupo_dre(self):
        executor = MigrationExecutor(connection)
        leaf_nodes = executor.loader.graph.leaf_nodes('financeiro')
        try:
            executor.migrate([('financeiro', '0008_categoria_grupo_dre')])
            with connection.cursor() as cursor:
                cols_0008 = {
                    c.name
                    for c in connection.introspection.get_table_description(
                        cursor,
                        'financeiro_categoriafinanceira',
                    )
                }
            self.assertIn('grupo_dre', cols_0008)

            # Reverte para 0007
            executor = MigrationExecutor(connection)
            executor.migrate([('financeiro', '0007_alter_titulofinanceiro_origem_tipo')])
            with connection.cursor() as cursor:
                cols_0007 = {
                    c.name
                    for c in connection.introspection.get_table_description(
                        cursor,
                        'financeiro_categoriafinanceira',
                    )
                }
            self.assertNotIn('grupo_dre', cols_0007)

            # Reaplica 0008
            executor = MigrationExecutor(connection)
            executor.migrate([('financeiro', '0008_categoria_grupo_dre')])
            with connection.cursor() as cursor:
                cols_reap = {
                    c.name
                    for c in connection.introspection.get_table_description(
                        cursor,
                        'financeiro_categoriafinanceira',
                    )
                }
            self.assertIn('grupo_dre', cols_reap)
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(leaf_nodes)
