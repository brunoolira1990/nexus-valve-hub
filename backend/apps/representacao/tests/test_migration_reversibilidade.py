"""Teste de reversibilidade das migrations de representacao e financeiro em banco isolado."""

from __future__ import annotations

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class RepresentacaoMigrationReversibilidadeTests(TransactionTestCase):
    def test_migrate_reversivel_0006_para_0005_para_zero_e_financeiro_0007(self):
        executor = MigrationExecutor(connection)
        tabelas_etapa1 = {
            'representacao_empresarepresentada',
            'representacao_filialrepresentadaautorizada',
            'representacao_contatorepresentada',
            'representacao_sequenciarepresentacao',
            'representacao_contratorepresentacao',
            'representacao_contratorepresentacaoversao',
            'representacao_regracomissaofaixa',
        }
        tabelas_etapa2 = {
            'representacao_pedidorepresentacao',
            'representacao_itempedidorepresentacao',
            'representacao_pedidorepresentacaohistorico',
        }
        tabelas_etapa3 = {
            'representacao_loteimportacaoxmlrepresentacao',
            'representacao_arquivoxmlrepresentacao',
            'representacao_logimportacaoxmlrepresentacao',
            'representacao_documentofiscalterceiro',
            'representacao_itemdocumentofiscalterceiro',
            'representacao_vinculofaturamentorepresentacao',
            'representacao_vinculofaturamentohistorico',
            'representacao_eventofiscaldocumentoterceiro',
            'representacao_eventocomercialrepresentacao',
            'representacao_eventofinanceirooperacaorepresentacao',
        }
        tabelas_etapa4 = {
            'representacao_lancamentocomissao',
            'representacao_fechamentocomissao',
            'representacao_fechamentocomissaoitem',
            'representacao_fechamentocomissaoevento',
        }
        tabelas_etapa5 = {
            'representacao_parametrotributariorepresentacao',
            'representacao_configuracaonfseempresa',
            'representacao_nfsecomissao',
            'representacao_nfsecomissaoevento',
        }
        tabelas_etapa6 = {
            'representacao_contarecebercomissao',
            'representacao_baixacomissaorepresentacao',
        }
        migration_etapa5 = '0005_configuracaonfseempresa_nfsecomissao_and_more'
        migration_etapa6 = '0006_contarecebercomissao_baixacomissaorepresentacao_and_more'
        migration_fin_0006 = '0006_cte_frete_financeiro_rateio'
        migration_fin_0007 = '0007_alter_titulofinanceiro_origem_tipo'

        todas = (
            tabelas_etapa1
            | tabelas_etapa2
            | tabelas_etapa3
            | tabelas_etapa4
            | tabelas_etapa5
            | tabelas_etapa6
        )
        tabelas_antes = set(connection.introspection.table_names())
        self.assertTrue(todas.issubset(tabelas_antes))

        # 1) Reverter Etapa 6 -> Etapa 5 em representacao
        executor.migrate([('representacao', migration_etapa5)])
        executor.loader.build_graph()
        tabelas_apos_0005 = set(connection.introspection.table_names())
        self.assertTrue(
            (tabelas_etapa1 | tabelas_etapa2 | tabelas_etapa3 | tabelas_etapa4 | tabelas_etapa5).issubset(
                tabelas_apos_0005
            )
        )
        self.assertTrue(tabelas_etapa6.isdisjoint(tabelas_apos_0005))

        # 2) Reverter migration aditiva de financeiro (0007 -> 0006) e reaplicar (0007)
        executor.migrate([('financeiro', migration_fin_0006)])
        executor.loader.build_graph()
        executor.migrate([('financeiro', migration_fin_0007)])
        executor.loader.build_graph()

        # 3) Reverter tudo em representacao -> zero
        executor.migrate([('representacao', None)])
        executor.loader.build_graph()
        tabelas_apos_zero = set(connection.introspection.table_names())
        self.assertTrue(todas.isdisjoint(tabelas_apos_zero))

        # 4) Reaplicar representacao até Etapa 6
        executor.migrate([('representacao', migration_etapa6)])
        executor.loader.build_graph()
        tabelas_apos_reaplicar = set(connection.introspection.table_names())
        self.assertTrue(todas.issubset(tabelas_apos_reaplicar))
