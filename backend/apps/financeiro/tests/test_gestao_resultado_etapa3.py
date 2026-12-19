"""Testes da Etapa 3 — Hub Gestão de Resultado V1 / DRE Gerencial.

Cobre:
- DRE Gerencial em regime competência:
  * NF-e de produção autorizada (inclui venda à vista sem CR, ignora homologação/cancelada,
    deduplica CR vinculados às mesmas NF-e).
  * Comissões de representação (`REP_COMISSAO`).
  * Tributos sobre vendas extraídos do `snapshot_fiscal` (ICMS, PIS, COFINS, IBS/CBS sem regras fixas).
  * Devolução de venda conferida (`NFeEntradaConferencia.FinalidadeEntrada.DEVOLUCAO_VENDA`).
  * CMV rastreável por item (`Produto.preco_custo` / `snapshot_comercial`).
  * Despesas por `grupo_dre` e `CentroCusto` + resultado financeiro (`juros`, `multa`, `desconto`, `tarifa`).
  * Drill-down e evolução anual (12 meses).
- DRE Gerencial em regime caixa (baixas reais + reconciliação de vendas à vista).
- Exportação PDF (`GET /api/financeiro/relatorios/dre/pdf/`).
- Ausência de N+1 (`assertNumQueries` constante nos regimes competência e caixa).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Fornecedor
from apps.financeiro.constants import FormaPagamentoCodigo
from apps.financeiro.models import (
    CategoriaFinanceira,
    CentroCusto,
    ContaFinanceira,
    TituloFinanceiro,
)
from apps.financeiro.services.baixa import registrar_baixa_financeira
from apps.financeiro.services.titulo import criar_titulo_financeiro
from apps.fiscal.models import (
    ItemNFeSaida,
    NFeEntradaConferencia,
    NFeEntradaHistoricaImportada,
    NFeSaida,
)
from apps.produtos.models import Produto


class DreGerencialEtapa3Tests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_etapa3_dre', 'fin_e3@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.cli = Cliente.objects.create(razao_social='Cliente DRE Ltda', cnpj='71111222000101')
        self.forn = Fornecedor.objects.create(razao_social='Fornecedor DRE SA', cnpj='72222333000102')
        self.conta = ContaFinanceira.objects.create(nome='Banco DRE', tipo='BANCO', banco='Itaú')
        self.cc_com = CentroCusto.objects.create(nome='Comercial')
        self.cc_adm = CentroCusto.objects.create(nome='Administrativo')
        self.produto = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            descricao='Válvula Esfera 2" 300#',
            codigo_completo='VE-200-300',
            unidade='UN',
            preco_custo=Decimal('300.00'),
        )
        self.cat_com = CategoriaFinanceira.objects.create(
            nome='Comissão Vendedores',
            tipo='DESPESA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.DESPESA_COMERCIAL,
        )
        self.cat_adm = CategoriaFinanceira.objects.create(
            nome='Energia e Aluguel',
            tipo='DESPESA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.DESPESA_ADMINISTRATIVA,
        )
        self.cat_rec_fin = CategoriaFinanceira.objects.create(
            nome='Rendimento Aplicação',
            tipo='RECEITA',
            grupo_dre=CategoriaFinanceira.GrupoDRE.RECEITA_FINANCEIRA,
        )

    def _criar_nfe_producao(
        self,
        numero: str,
        dt: date,
        valor_total: Decimal,
        *,
        a_vista: bool = False,
        snapshot_fiscal: dict | None = None,
        status_sefaz: str = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
        status_op: str = 'AUTORIZADA_PRODUCAO',
        qtd: Decimal = Decimal('2.000'),
        valor_unit: Decimal = Decimal('500.0000'),
    ) -> NFeSaida:
        nf = NFeSaida.objects.create(
            numero=numero,
            numero_nfe=numero,
            data=dt,
            cliente=self.cli,
            valor_total=valor_total,
            fin_nfe='1',
            status=status_op,
            status_emissao_sefaz=status_sefaz,
            condicao_pagamento_texto='À vista' if a_vista else '30 dias',
            dias_parcelas=[0] if a_vista else [30],
            quantidade_parcelas=1,
        )
        ItemNFeSaida.objects.create(
            nf=nf,
            produto=self.produto,
            quantidade=qtd,
            valor=valor_unit,
            snapshot_fiscal=snapshot_fiscal or {},
        )
        return nf

    def test_dre_competencia_completa_com_reconciliacao_ibs_cbs_cmv_e_resultado_financeiro(self):
        # 1) NF-e Produção a prazo: 1000.00 (2 un × 500; CMV = 2 × 300 = 600)
        #    Snapshot fiscal com ICMS=120, PIS=16.50, COFINS=76.00 + Reforma IBS=10.00, CBS=9.00 (total trib = 231.50)
        nf_prazo = self._criar_nfe_producao(
            '90001',
            date(2026, 6, 10),
            Decimal('1000.00'),
            a_vista=False,
            snapshot_fiscal={
                'valor_icms': '120.00',
                'valor_pis': '16.50',
                'valor_cofins': '76.00',
                'reforma_tributaria': {
                    'cst_ibs_cbs': '000',
                    'valor_ibs_estadual': '8.00',
                    'valor_ibs_municipal': '2.00',
                    'valor_cbs': '9.00',
                },
            },
        )
        # CR vinculado à mesma NF-e (NÃO deve duplicar na Receita Bruta!)
        t_nf_cr = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 10),
            data_vencimento=date(2026, 7, 10),
            valor_original=Decimal('1000.00'),
            origem_tipo=TituloFinanceiro.OrigemTipo.NFE_SAIDA,
            origem_id=nf_prazo.id,
            usuario=self.user,
        )

        # 2) NF-e Produção À VISTA (sem CR): 500.00 (1 un × 500; CMV = 1 × 300 = 300) -> DEVE entrar!
        self._criar_nfe_producao(
            '90002',
            date(2026, 6, 12),
            Decimal('500.00'),
            a_vista=True,
            qtd=Decimal('1.000'),
            valor_unit=Decimal('500.0000'),
            snapshot_fiscal={'valor_icms': '60.00'},
        )

        # 3) NF-e HOMOLOGAÇÃO (NÃO deve entrar na DRE!)
        self._criar_nfe_producao(
            '90003',
            date(2026, 6, 13),
            Decimal('9999.00'),
            status_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
            status_op='AUTORIZADA_HOMOLOGACAO',
        )

        # 4) NF-e Produção CANCELADA (NÃO deve entrar!)
        self._criar_nfe_producao(
            '90004',
            date(2026, 6, 14),
            Decimal('8888.00'),
            status_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            status_op='CANCELADA_PRODUCAO',
        )

        # 5) Comissão de representação (REP_COMISSAO): 300.00 -> entra em Receita Bruta
        criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 15),
            data_vencimento=date(2026, 6, 25),
            valor_original=Decimal('300.00'),
            origem_tipo=TituloFinanceiro.OrigemTipo.REP_COMISSAO,
            usuario=self.user,
        )

        # 6) Devolução de venda conferida: 100.00 -> entra em Deduções
        nfe_dev = NFeEntradaHistoricaImportada.objects.create(
            chave_acesso='1' * 44,
            numero='8001',
            dh_emissao=timezone.make_aware(datetime(2026, 6, 18, 10, 0)),
            valor_total_nf=Decimal('100.00'),
            emit_json={'xNome': 'Cliente DRE Ltda'},
        )
        NFeEntradaConferencia.objects.create(
            nf_entrada_historica=nfe_dev,
            status=NFeEntradaConferencia.Status.CONFERIDA,
            finalidade_entrada=NFeEntradaConferencia.FinalidadeEntrada.DEVOLUCAO_VENDA,
        )

        # 7) Despesas Operacionais: Comercial 200.00 (CC Comercial) + Administrativa 150.00 (CC Adm)
        criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.SERVICO,
            descricao='Comissão comercial',
            data_emissao=date(2026, 6, 16),
            data_vencimento=date(2026, 6, 26),
            valor_original=Decimal('200.00'),
            categoria_id=self.cat_com.pk,
            centro_custo_id=self.cc_com.pk,
            usuario=self.user,
        )
        t_adm = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.forn.pk,
            tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.DESPESA_OPERACIONAL,
            descricao='Aluguel escritório',
            data_emissao=date(2026, 6, 17),
            data_vencimento=date(2026, 6, 27),
            valor_original=Decimal('150.00'),
            categoria_id=self.cat_adm.pk,
            centro_custo_id=self.cc_adm.pk,
            usuario=self.user,
        )

        # 8) Receita financeira de título (50.00) + baixa com juros recebidos (20.00) e tarifa bancária (5.00)
        criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cli.pk,
            data_emissao=date(2026, 6, 20),
            data_vencimento=date(2026, 6, 20),
            valor_original=Decimal('50.00'),
            categoria_id=self.cat_rec_fin.pk,
            usuario=self.user,
        )
        registrar_baixa_financeira(
            titulo=t_nf_cr,
            valor=Decimal('1020.00'),
            juros=Decimal('20.00'),
            tarifa=Decimal('5.00'),
            data_baixa=date(2026, 6, 25),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.BOLETO,
            usuario=self.user,
        )
        # Pagamento com multa paga (10.00)
        registrar_baixa_financeira(
            titulo=t_adm,
            valor=Decimal('160.00'),
            multa=Decimal('10.00'),
            data_baixa=date(2026, 6, 28),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )

        res = self.client.get('/api/financeiro/relatorios/dre/?regime=competencia&visao=mensal&mes=2026-06')
        self.assertEqual(res.status_code, 200, res.content)
        body = res.json()
        cards = body['cards']

        # Receita Bruta = 1000 (NF prazo) + 500 (NF à vista) + 300 (REP_COMISSAO) = 1800.00 (t_nf_cr deduplicado!)
        self.assertEqual(cards['receita_bruta'], '1800.00')
        self.assertEqual(body['reconciliacao']['vendas_nfe_a_vista'], '500.00')
        self.assertEqual(body['reconciliacao']['titulos_nfe_reconciliados_sem_duplicidade'], 1)

        # Deduções = Tributos (231.50 + 60.00 = 291.50) + Devolução (100.00) = 391.50
        self.assertEqual(body['tributos_sobre_vendas']['icms'], '180.00')
        self.assertEqual(body['tributos_sobre_vendas']['ibs_estadual'], '8.00')
        self.assertEqual(body['tributos_sobre_vendas']['ibs_municipal'], '2.00')
        self.assertEqual(body['tributos_sobre_vendas']['cbs'], '9.00')
        self.assertEqual(body['tributos_sobre_vendas']['total'], '291.50')
        self.assertEqual(cards['deducoes'], '391.50')

        # Receita Líquida = 1800.00 - 391.50 = 1408.50
        self.assertEqual(cards['receita_liquida'], '1408.50')

        # CMV = 600.00 + 300.00 = 900.00 -> Lucro Bruto = 1408.50 - 900.00 = 508.50
        self.assertEqual(cards['custos_cmv'], '900.00')
        self.assertEqual(cards['lucro_bruto'], '508.50')
        self.assertEqual(body['reconciliacao']['cmv_rastreabilidade']['cobertura_pct'], '100.00')

        # Despesas Operacionais = 200.00 + 150.00 = 350.00 -> Resultado Operacional = 158.50
        self.assertEqual(cards['despesas_operacionais'], '350.00')
        self.assertEqual(cards['resultado_operacional'], '158.50')
        self.assertEqual(len(body['despesas_por_centro_custo']), 2)

        # Resultado Financeiro = +50 (título) + 20 (juros rec.) - 5 (tarifa) - 10 (multa paga) = +55.00
        self.assertEqual(cards['resultado_financeiro'], '55.00')
        self.assertEqual(body['resultado_financeiro_detalhe']['juros_recebidos'], '20.00')
        self.assertEqual(body['resultado_financeiro_detalhe']['multas_pagas'], '10.00')
        self.assertEqual(body['resultado_financeiro_detalhe']['tarifas_bancarias'], '5.00')

        # Resultado Líquido = 158.50 + 55.00 = 213.50
        self.assertEqual(cards['resultado_liquido'], '213.50')

        # Drill-down populado para vendas e despesas
        self.assertEqual(body['drilldown']['RECEITA_BRUTA_VENDAS']['total'], 2)
        self.assertEqual(body['drilldown']['DESPESA_COMERCIAL']['total'], 1)

        # Regime CAIXA no mesmo mês:
        # Entradas: 1020 (baixa t_nf_cr) + 500 (NF à vista sem CR) = 1520.00
        # Saídas: 160 (baixa t_adm, Desp. Adm) + 5 (tarifa bancária) = 165.00 -> Resultado Líquido = 1355.00
        res_caixa = self.client.get('/api/financeiro/relatorios/dre/?regime=caixa&visao=mensal&mes=2026-06')
        self.assertEqual(res_caixa.status_code, 200, res_caixa.content)
        body_caixa = res_caixa.json()
        self.assertEqual(body_caixa['cards']['receita_bruta'], '1520.00')
        self.assertEqual(body_caixa['cards']['despesas_operacionais'], '160.00')
        self.assertEqual(body_caixa['cards']['resultado_financeiro'], '-5.00')
        self.assertEqual(body_caixa['cards']['resultado_liquido'], '1355.00')

        # Visão anual retorna evolução de 12 meses
        res_anual = self.client.get('/api/financeiro/relatorios/dre/?regime=competencia&visao=anual&ano=2026')
        self.assertEqual(res_anual.status_code, 200)
        self.assertEqual(len(res_anual.json()['evolucao_mensal']), 12)

        # Exportação PDF retorna application/pdf válido
        res_pdf = self.client.get(
            '/api/financeiro/relatorios/dre/pdf/?regime=competencia&visao=mensal&mes=2026-06',
            HTTP_ACCEPT='application/pdf',
        )
        self.assertEqual(res_pdf.status_code, 200)
        self.assertEqual(res_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(res_pdf.content.startswith(b'%PDF'))

    def test_dre_sem_n_plus_1(self):
        for i in range(8):
            nf = self._criar_nfe_producao(
                f'9100{i}',
                date(2026, 7, 1 + i),
                Decimal('1000.00'),
                snapshot_fiscal={'valor_icms': '100.00'},
            )
            t = criar_titulo_financeiro(
                tipo=TituloFinanceiro.Tipo.PAGAR,
                fornecedor_id=self.forn.pk,
                tipo_lancamento=TituloFinanceiro.TipoLancamentoPagar.DESPESA_OPERACIONAL,
                descricao=f'Despesa administrativa {i}',
                data_emissao=date(2026, 7, 1 + i),
                data_vencimento=date(2026, 7, 20),
                valor_original=Decimal('100.00'),
                categoria_id=self.cat_adm.pk,
                centro_custo_id=self.cc_adm.pk,
                usuario=self.user,
            )
            registrar_baixa_financeira(
                titulo=t,
                valor=Decimal('105.00'),
                juros=Decimal('5.00'),
                data_baixa=date(2026, 7, 10 + i),
                conta_financeira_id=self.conta.pk,
                forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
                usuario=self.user,
            )
            # CR vinculado à NF-e
            criar_titulo_financeiro(
                tipo=TituloFinanceiro.Tipo.RECEBER,
                cliente_id=self.cli.pk,
                data_emissao=date(2026, 7, 1 + i),
                data_vencimento=date(2026, 7, 25),
                valor_original=Decimal('1000.00'),
                origem_tipo=TituloFinanceiro.OrigemTipo.NFE_SAIDA,
                origem_id=nf.id,
                usuario=self.user,
            )

        # Competência: 7 queries constantes (NF-e + itens + devoluções + títulos + baixas fin. + prefetch de rateios dos dois)
        with self.assertNumQueries(7):
            r_comp = self.client.get('/api/financeiro/relatorios/dre/?regime=competencia&visao=mensal&mes=2026-07')
        self.assertEqual(r_comp.status_code, 200)
        self.assertEqual(r_comp.json()['cards']['receita_bruta'], '8000.00')

        # Caixa: 3 queries constantes (baixas reais + prefetch de rateios + NF-e produção à vista)
        with self.assertNumQueries(3):
            r_caixa = self.client.get('/api/financeiro/relatorios/dre/?regime=caixa&visao=mensal&mes=2026-07')
        self.assertEqual(r_caixa.status_code, 200)
