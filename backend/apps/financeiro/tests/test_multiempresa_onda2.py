"""Multiempresa (Onda 2, Módulo 1) — financeiro: default/backfill, escopo e integridade."""

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.financeiro.constants import FormaPagamentoCodigo
from apps.financeiro.models import ContaFinanceira, ParcelaFinanceira, TituloFinanceiro
from apps.financeiro.services.baixa import BaixaFinanceiraError, registrar_baixa_financeira
from apps.financeiro.services.titulo import criar_titulo_financeiro

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'


def _empresa(razao, cnpj):
    return Empresa.objects.create(razao_social=razao, cnpj=cnpj)


class MultiempresaFinanceiroTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('me_fin', 'me@test.com', 'x')
        self.nexus = _empresa('NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', CNPJ_NEXUS)
        self.outra = _empresa('Outra Empresa ME', CNPJ_OUTRA)
        self.cliente = Cliente.objects.create(razao_social='Cliente ME', cnpj='39053344705')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _titulo(self, numero, empresa=None, valor='100.00'):
        kwargs = dict(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            numero=numero,
            cliente=self.cliente,
            data_emissao=date.today(),
            data_vencimento=date.today() + timedelta(days=10),
            valor_original=Decimal(valor),
            valor_aberto=Decimal(valor),
        )
        if empresa is not None:
            kwargs['empresa'] = empresa
        return TituloFinanceiro.objects.create(**kwargs)

    def test_titulo_sem_empresa_recebe_nexus(self):
        titulo = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cliente.pk,
            data_emissao=date.today(),
            data_vencimento=date.today(),
            valor_original=Decimal('500.00'),
            usuario=self.user,
        )
        self.assertEqual(titulo.empresa_id, self.nexus.pk)

    def test_parcela_e_baixa_herdam_empresa_do_titulo(self):
        titulo = self._titulo('ME-HERDA', empresa=self.outra)
        parcela = ParcelaFinanceira.objects.create(
            titulo=titulo,
            numero_parcela=1,
            data_vencimento=date.today(),
            valor_original=Decimal('100.00'),
            valor_aberto=Decimal('100.00'),
        )
        self.assertEqual(parcela.empresa_id, self.outra.pk)

        conta_outra = ContaFinanceira.objects.create(nome='Conta Outra', tipo='BANCO', empresa=self.outra)
        baixa = registrar_baixa_financeira(
            titulo,
            data_baixa=date.today(),
            valor=Decimal('40.00'),
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            conta_financeira_id=conta_outra.pk,
            usuario=self.user,
        )
        self.assertEqual(baixa.empresa_id, self.outra.pk)

    def test_baixa_em_conta_de_outra_empresa_e_recusada(self):
        titulo = self._titulo('ME-INTEG', empresa=self.nexus)
        conta_outra = ContaFinanceira.objects.create(nome='Conta Outra', tipo='BANCO', empresa=self.outra)
        with self.assertRaises(BaixaFinanceiraError) as ctx:
            registrar_baixa_financeira(
                titulo,
                data_baixa=date.today(),
                valor=Decimal('10.00'),
                forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
                conta_financeira_id=conta_outra.pk,
                usuario=self.user,
            )
        self.assertIn('outra empresa', str(ctx.exception))

        conta_nexus = ContaFinanceira.objects.create(nome='Conta Nexus', tipo='BANCO', empresa=self.nexus)
        baixa = registrar_baixa_financeira(
            titulo,
            data_baixa=date.today(),
            valor=Decimal('10.00'),
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            conta_financeira_id=conta_nexus.pk,
            usuario=self.user,
        )
        self.assertEqual(baixa.empresa_id, self.nexus.pk)

    def test_escopo_lista_titulos_por_empresa(self):
        self._titulo('ME-A', empresa=self.nexus)
        self._titulo('ME-B', empresa=self.outra)

        resp = self.client.get('/api/financeiro/contas-receber/', {'empresa': self.nexus.pk})
        self.assertEqual(resp.status_code, 200)
        numeros = {item['numero'] for item in resp.data['results']}
        self.assertIn('ME-A', numeros)
        self.assertNotIn('ME-B', numeros)

        resp = self.client.get(
            '/api/financeiro/contas-receber/',
            HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 200)
        numeros = {item['numero'] for item in resp.data['results']}
        self.assertIn('ME-B', numeros)
        self.assertNotIn('ME-A', numeros)

        # Fail-safe: sem contexto, comportamento anterior (lista tudo).
        resp = self.client.get('/api/financeiro/contas-receber/')
        self.assertEqual(resp.status_code, 200)
        numeros = {item['numero'] for item in resp.data['results']}
        self.assertIn('ME-A', numeros)
        self.assertIn('ME-B', numeros)

    def test_escopo_lista_contas_por_empresa(self):
        ContaFinanceira.objects.create(nome='Conta ME A', tipo='CAIXA', empresa=self.nexus)
        ContaFinanceira.objects.create(nome='Conta ME B', tipo='CAIXA', empresa=self.outra)
        resp = self.client.get('/api/financeiro/contas/', {'empresa': self.outra.pk})
        self.assertEqual(resp.status_code, 200)
        nomes = {item['nome'] for item in resp.data['results']}
        self.assertIn('Conta ME B', nomes)
        self.assertNotIn('Conta ME A', nomes)


class MultiempresaBackfillMigrationTests(TransactionTestCase):
    """Roda a migration de backfill de verdade: volta a 0013 (campo null),
    cria registro sem empresa, avança e confere o preenchimento com a Nexus."""

    migrate_from = [('financeiro', '0013_empresa_multiempresa_null')]
    migrate_to = [('financeiro', '0017_titulofinanceiro_boleto_codigo_barras_and_more')]

    def test_backfill_preenche_empresa_nexus(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor

        nexus = _empresa('NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', CNPJ_NEXUS)
        _empresa('Outra Empresa ME', CNPJ_OUTRA)

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        try:
            old_apps = executor.loader.project_state(self.migrate_from).apps
            OldTitulo = old_apps.get_model('financeiro', 'TituloFinanceiro')
            antigo = OldTitulo.objects.create(
                tipo='RECEBER',
                numero='ME-BACKFILL',
                data_emissao=date.today(),
                data_vencimento=date.today(),
                valor_original=Decimal('10.00'),
                valor_aberto=Decimal('10.00'),
                empresa=None,
            )
            self.assertIsNone(antigo.empresa_id)
        finally:
            executor.loader.build_graph()
            executor.migrate(self.migrate_to)

        titulo = TituloFinanceiro.objects.get(numero='ME-BACKFILL')
        self.assertEqual(titulo.empresa_id, nexus.pk)
