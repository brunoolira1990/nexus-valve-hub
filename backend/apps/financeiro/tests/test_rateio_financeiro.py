"""Testes do rateio multi-categoria/multi-centro (Etapa 5, item 3)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Fornecedor
from apps.financeiro.dre import relatorio_dre_gerencial
from apps.financeiro.gestao_resultado import relatorio_centros_custo
from apps.financeiro.models import (
    CategoriaFinanceira,
    CentroCusto,
    ContaFinanceira,
    RateioFinanceiro,
    TituloFinanceiro,
)
from apps.financeiro.relatorios import relatorio_categorias
from apps.financeiro.services.baixa import registrar_baixa_financeira
from apps.financeiro.services.rateio import RateioFinanceiroError, substituir_rateios
from apps.financeiro.services.titulo import criar_titulo_financeiro


class RateioFinanceiroTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_rateio', 'rateio@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.forn = Fornecedor.objects.create(
            razao_social='Fornecedor Rateio SA', cnpj='73333444000103'
        )
        self.conta = ContaFinanceira.objects.create(nome='Banco Rateio', tipo='BANCO')
        self.cc_prod = CentroCusto.objects.create(nome='Produção')
        self.cc_adm = CentroCusto.objects.create(nome='Administrativo')
        self.cat_energia = CategoriaFinanceira.objects.create(
            nome='Energia',
            tipo='DESPESA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.DESPESA_OPERACIONAL_LOGISTICA,
        )
        self.cat_adm = CategoriaFinanceira.objects.create(
            nome='Despesas administrativas',
            tipo='DESPESA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.DESPESA_ADMINISTRATIVA,
        )

    def _titulo(self, valor='1000.00', **kwargs):
        return criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.DESPESA_OPERACIONAL,
            descricao=kwargs.pop('descricao', 'Conta de energia'),
            competencia=date(2026, 6, 1),
            data_emissao=date(2026, 6, 10),
            data_vencimento=date(2026, 6, 20),
            valor_original=Decimal(valor),
            categoria_id=self.cat_energia.pk,
            centro_custo_id=self.cc_prod.pk,
            usuario=self.user,
            **kwargs,
        )

    def _ratear_60_40(self, titulo):
        return substituir_rateios(
            titulo,
            [
                {
                    'categoria_id': self.cat_energia.pk,
                    'centro_custo_id': self.cc_prod.pk,
                    'percentual': Decimal('60'),
                },
                {
                    'categoria_id': self.cat_adm.pk,
                    'centro_custo_id': self.cc_adm.pk,
                    'percentual': Decimal('40'),
                },
            ],
        )

    def test_soma_percentual_invalida_recusada(self):
        titulo = self._titulo()
        with self.assertRaisesMessage(RateioFinanceiroError, 'faltam 10'):
            substituir_rateios(
                titulo,
                [
                    {'centro_custo_id': self.cc_prod.pk, 'percentual': Decimal('60')},
                    {'centro_custo_id': self.cc_adm.pk, 'percentual': Decimal('30')},
                ],
            )
        self.assertEqual(RateioFinanceiro.objects.count(), 0)

    def test_soma_valor_invalida_recusada_e_valida_aceita(self):
        titulo = self._titulo()
        with self.assertRaisesMessage(RateioFinanceiroError, 'faltam R$ 100.00'):
            substituir_rateios(
                titulo,
                [
                    {'centro_custo_id': self.cc_prod.pk, 'valor': Decimal('600.00')},
                    {'centro_custo_id': self.cc_adm.pk, 'valor': Decimal('300.00')},
                ],
            )
        criados = substituir_rateios(
            titulo,
            [
                {'centro_custo_id': self.cc_prod.pk, 'valor': Decimal('600.00')},
                {'centro_custo_id': self.cc_adm.pk, 'valor': Decimal('400.00')},
            ],
        )
        self.assertEqual([str(r.percentual) for r in criados], ['60.0000', '40.0000'])
        self.assertEqual(sum(r.valor for r in criados), Decimal('1000.00'))

    def test_api_rateios_get_put_e_erro_claro(self):
        titulo = self._titulo()
        url = f'/api/financeiro/contas-pagar/{titulo.id}/rateios/'
        resp = self.client.put(
            url,
            {
                'rateios': [
                    {'centro_custo': self.cc_prod.pk, 'percentual': '70.0000'},
                    {'centro_custo': self.cc_adm.pk, 'percentual': '20.0000'},
                ]
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn('faltam 10', resp.data['detail'])

        resp = self.client.put(
            url,
            {
                'rateios': [
                    {
                        'categoria': self.cat_energia.pk,
                        'centro_custo': self.cc_prod.pk,
                        'percentual': '60.0000',
                    },
                    {
                        'categoria': self.cat_adm.pk,
                        'centro_custo': self.cc_adm.pk,
                        'percentual': '40.0000',
                    },
                ]
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['rateios']), 2)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['rateios'][0]['valor'], '600.00')

    def test_dre_e_centros_agregam_fatias_sem_mudar_total(self):
        titulo = self._titulo()
        self._ratear_60_40(titulo)
        sem_rateio = self._titulo('200.00', descricao='Despesa sem rateio')

        dre = relatorio_dre_gerencial(
            {'regime': 'competencia', 'visao': 'mensal', 'mes': '2026-06'}
        )
        linhas = {linha['codigo']: linha['valor'] for linha in dre['linhas']}
        self.assertEqual(linhas['DESPESAS_OPERACIONAIS'], '-1200.00')
        self.assertEqual(linhas[CategoriaFinanceira.GrupoDRE.DESPESA_OPERACIONAL_LOGISTICA], '-800.00')
        self.assertEqual(linhas[CategoriaFinanceira.GrupoDRE.DESPESA_ADMINISTRATIVA], '-400.00')
        por_cc = {r['centro_custo_id']: r['valor'] for r in dre['despesas_por_centro_custo']}
        self.assertEqual(por_cc[self.cc_prod.pk], '800.00')
        self.assertEqual(por_cc[self.cc_adm.pk], '400.00')

        dre_adm = relatorio_dre_gerencial(
            {
                'regime': 'competencia',
                'visao': 'mensal',
                'mes': '2026-06',
                'centro_custo': str(self.cc_adm.pk),
            }
        )
        self.assertEqual(dre_adm['cards']['despesas_operacionais'], '400.00')

        centros = relatorio_centros_custo(
            {'regime': 'competencia', 'periodo': 'personalizado', 'data_inicio': '2026-06-01', 'data_fim': '2026-06-30'}
        )
        por_centro = {r['centro_custo_id']: r for r in centros['linhas']}
        self.assertEqual(por_centro[self.cc_prod.pk]['despesas'], '800.00')
        self.assertEqual(por_centro[self.cc_adm.pk]['despesas'], '400.00')
        self.assertEqual(centros['cards']['total_despesas'], '1200.00')
        self.assertFalse(sem_rateio.rateios.exists())

    def test_relatorio_categorias_e_baixa_rateados(self):
        titulo = self._titulo()
        self._ratear_60_40(titulo)
        registrar_baixa_financeira(
            titulo,
            data_baixa=date(2026, 6, 15),
            valor=Decimal('500.00'),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo='PIX',
            usuario=self.user,
        )
        data = relatorio_categorias(
            {'periodo': 'personalizado', 'data_inicio': '2026-06-01', 'data_fim': '2026-06-30', 'incluir_sem_saldo': '1'}
        )
        despesas = {r['categoria_id']: r for r in data['despesas']}
        self.assertEqual(despesas[self.cat_energia.pk]['valor_original'], '600.00')
        self.assertEqual(despesas[self.cat_energia.pk]['em_aberto'], '300.00')
        self.assertEqual(despesas[self.cat_energia.pk]['baixado_periodo'], '300.00')
        self.assertEqual(despesas[self.cat_adm.pk]['valor_original'], '400.00')
        self.assertEqual(despesas[self.cat_adm.pk]['em_aberto'], '200.00')
        self.assertEqual(despesas[self.cat_adm.pk]['baixado_periodo'], '200.00')
        self.assertEqual(data['cards']['total_despesas']['valor'], '1000.00')

    def test_criar_titulo_com_rateio_e_remover_volta_classificacao_unica(self):
        titulo = self._titulo(
            rateios=[
                {'centro_custo_id': self.cc_prod.pk, 'percentual': Decimal('60')},
                {'centro_custo_id': self.cc_adm.pk, 'percentual': Decimal('40')},
            ]
        )
        self.assertEqual(titulo.rateios.count(), 2)
        substituir_rateios(titulo, [])
        self.assertEqual(titulo.rateios.count(), 0)
        centros = relatorio_centros_custo(
            {'regime': 'competencia', 'periodo': 'personalizado', 'data_inicio': '2026-06-01', 'data_fim': '2026-06-30'}
        )
        por_centro = {r['centro_custo_id']: r for r in centros['linhas']}
        self.assertEqual(por_centro[self.cc_prod.pk]['despesas'], '1000.00')
