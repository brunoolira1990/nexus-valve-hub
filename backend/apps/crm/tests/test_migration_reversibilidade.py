"""Testes de reversibilidade das migrations incrementais do CRM (0004, 0005 e 0006)."""

from __future__ import annotations

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class CrmMigrationReversibilidadeTests(TransactionTestCase):
    def test_migrate_reversivel_0006_para_0005_e_reaplicacao(self):
        executor = MigrationExecutor(connection)
        tabela = 'crm_stakeholderoportunidade'

        tabelas_antes = set(connection.introspection.table_names())
        self.assertIn(tabela, tabelas_antes)

        # Reverter 0006 -> 0005
        executor.migrate([('crm', '0005_item_oportunidade')])
        executor.loader.build_graph()
        tabelas_apos_0005 = set(connection.introspection.table_names())
        self.assertNotIn(tabela, tabelas_apos_0005)

        # Reaplicar 0005 -> 0006
        executor.migrate([('crm', '0006_stakeholder_oportunidade')])
        executor.loader.build_graph()
        tabelas_apos_0006 = set(connection.introspection.table_names())
        self.assertIn(tabela, tabelas_apos_0006)

    def test_migrate_reversivel_0005_para_0004_e_reaplicacao(self):
        executor = MigrationExecutor(connection)
        tabela_item = 'crm_itemoportunidade'

        tabelas_antes = set(connection.introspection.table_names())
        self.assertIn(tabela_item, tabelas_antes)

        # Reverter 0006 -> 0004
        executor.migrate([('crm', '0004_historico_oportunidade')])
        executor.loader.build_graph()
        tabelas_apos_0004 = set(connection.introspection.table_names())
        self.assertNotIn(tabela_item, tabelas_apos_0004)

        # Reaplicar 0004 -> 0006
        executor.migrate([('crm', '0006_stakeholder_oportunidade')])
        executor.loader.build_graph()
        tabelas_apos_0006 = set(connection.introspection.table_names())
        self.assertIn(tabela_item, tabelas_apos_0006)

    def test_migrate_reversivel_0004_para_0003_e_reaplicacao(self):
        executor = MigrationExecutor(connection)
        tabela_hist = 'crm_historicooportunidade'
        tabela_item = 'crm_itemoportunidade'
        tabela_st = 'crm_stakeholderoportunidade'

        tabelas_antes = set(connection.introspection.table_names())
        self.assertIn(tabela_hist, tabelas_antes)

        # Reverter 0006 -> 0003
        executor.migrate([('crm', '0003_atividade_historicolead')])
        executor.loader.build_graph()
        tabelas_apos_0003 = set(connection.introspection.table_names())
        self.assertNotIn(tabela_hist, tabelas_apos_0003)
        self.assertNotIn(tabela_item, tabelas_apos_0003)
        self.assertNotIn(tabela_st, tabelas_apos_0003)

        # Reaplicar 0003 -> 0006
        executor.migrate([('crm', '0006_stakeholder_oportunidade')])
        executor.loader.build_graph()
        tabelas_apos_0006 = set(connection.introspection.table_names())
        self.assertIn(tabela_hist, tabelas_apos_0006)
        self.assertIn(tabela_item, tabelas_apos_0006)
        self.assertIn(tabela_st, tabelas_apos_0006)
