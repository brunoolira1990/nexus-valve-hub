"""Testes automatizados da Etapa 2 — Motor Dual-Tax Unificado, Trace Auditável e Simulação Multi-Ano."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Empresa
from apps.produtos.models import Produto
from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    CenarioFiscalEntrada,
    CenarioFiscalSaida,
    CenarioFiscalSaidaEscopo,
    RegraFiscalEntrada,
    RegraFiscalSaida,
    RegraReformaTributaria,
)
from apps.regras_fiscais.motor_dual_tax import (
    ContextoOperacaoDualTax,
    ItemOperacaoDualTax,
    executar_motor_dual_tax,
    simular_operacao_dual_tax_multi_ano,
)


def _memoria_por_tributo(item_res: dict) -> dict[str, dict]:
    return {m['tributo']: m for m in item_res['memoria_calculo']}


class MotorDualTaxTransicaoEMemoriaTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='EMPRESA DUAL TAX LTDA',
            cnpj='98.765.432/0001-10',
            uf='SP',
            regime_tributario='lucro_real',
        )
        self.produto = Produto.objects.create(
            codigo_completo='VALV-DT-001',
            descricao='Válvula Esfera Dual Tax',
            ncm='84818099',
        )

        # Cenário e regra tradicional de saída (SP -> MG)
        self.cenario_lr = CenarioFiscalSaida.objects.create(
            nome='Cenário Lucro Real 2026-2035',
            empresa=self.empresa,
            regime_tributario='lucro_real',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2035, 12, 31),
        )
        self.cenario_sn = CenarioFiscalSaida.objects.create(
            nome='Cenário Simples Nacional',
            empresa=self.empresa,
            regime_tributario='simples_nacional',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2026, 1, 1),
        )
        self.escopo_ncm = CenarioFiscalSaidaEscopo.objects.create(
            cenario=self.cenario_lr,
            tipo_escopo=CenarioFiscalSaidaEscopo.TipoEscopo.NCM,
            ncm='84818099',
        )
        self.escopo_geral = CenarioFiscalSaidaEscopo.objects.create(
            cenario=self.cenario_lr,
            tipo_escopo=CenarioFiscalSaidaEscopo.TipoEscopo.GERAL,
        )

        # Regra vencedora (NCM exato, SP->MG, vigente)
        self.regra_saida = RegraFiscalSaida.objects.create(
            cenario=self.cenario_lr,
            escopo=self.escopo_ncm,
            nome='Saída NCM 84818099 SP->MG',
            uf_origem='SP',
            uf_destino='MG',
            cfop_venda='6102',
            tipo_operacao='VENDA',
            cst_icms='00',
            aliquota_icms=Decimal('12.00'),
            cst_pis='01',
            aliquota_pis=Decimal('1.65'),
            deduzir_icms_base_pis=True,
            cst_cofins='01',
            aliquota_cofins=Decimal('7.60'),
            deduzir_icms_base_cofins=True,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2035, 12, 31),
        )
        # Regras extras para provar trace de descarte
        self.regra_saida_inativa = RegraFiscalSaida.objects.create(
            cenario=self.cenario_lr,
            escopo=self.escopo_ncm,
            nome='Regra Inativa',
            uf_origem='SP',
            uf_destino='MG',
            cfop_venda='6102',
            ativo=False,
        )
        self.regra_saida_expirada = RegraFiscalSaida.objects.create(
            cenario=self.cenario_lr,
            escopo=self.escopo_ncm,
            nome='Regra Expirada 2025',
            uf_origem='SP',
            uf_destino='MG',
            cfop_venda='6102',
            vigencia_inicio=date(2025, 1, 1),
            vigencia_fim=date(2025, 12, 31),
        )
        self.regra_saida_rj = RegraFiscalSaida.objects.create(
            cenario=self.cenario_lr,
            escopo=self.escopo_ncm,
            nome='Regra SP->RJ',
            uf_origem='SP',
            uf_destino='RJ',
            cfop_venda='6102',
        )
        self.regra_saida_geral = RegraFiscalSaida.objects.create(
            cenario=self.cenario_lr,
            escopo=self.escopo_geral,
            nome='Regra Geral SP->MG',
            uf_origem='SP',
            uf_destino='MG',
            cfop_venda='6102',
            aliquota_icms=Decimal('18.00'),
        )

        # Calendário de Transição 100% parametrizado em banco (2026, 2027, 2029, 2033)
        self.cal_2026 = CalendarioTransicaoReforma.objects.create(
            empresa=None,
            nome='2026 Calibragem Compensável',
            fase=CalendarioTransicaoReforma.Fase.TESTE,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
            fator_pis_cofins=Decimal('100.0000'),
            fator_icms=Decimal('100.0000'),
            fator_cbs=Decimal('100.0000'),
            fator_ibs_uf=Decimal('100.0000'),
            fator_ibs_municipal=Decimal('100.0000'),
            cbs_ativa=True,
            ibs_ativo=True,
            is_ativo=False,
            compensavel_com_tributos_atuais=True,
            fundamento_legal='EC 132/2023 + LC 214/2025 (Teste)',
        )
        self.cal_2027 = CalendarioTransicaoReforma.objects.create(
            empresa=None,
            nome='2027 Transição Federal',
            fase=CalendarioTransicaoReforma.Fase.TRANSICAO_FEDERAL,
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=date(2028, 12, 31),
            fator_pis_cofins=Decimal('0.0000'),
            fator_icms=Decimal('100.0000'),
            fator_cbs=Decimal('100.0000'),
            fator_ibs_uf=Decimal('0.0000'),
            fator_ibs_municipal=Decimal('0.0000'),
            cbs_ativa=True,
            ibs_ativo=False,
            is_ativo=True,
            compensavel_com_tributos_atuais=False,
            fundamento_legal='LC 214/2025 (Fase Federal)',
        )
        self.cal_2029 = CalendarioTransicaoReforma.objects.create(
            empresa=None,
            nome='2029 Transição Gradual 90/10',
            fase=CalendarioTransicaoReforma.Fase.TRANSICAO_GRADUAL,
            vigencia_inicio=date(2029, 1, 1),
            vigencia_fim=date(2029, 12, 31),
            fator_pis_cofins=Decimal('0.0000'),
            fator_icms=Decimal('90.0000'),
            fator_cbs=Decimal('100.0000'),
            fator_ibs_uf=Decimal('10.0000'),
            fator_ibs_municipal=Decimal('10.0000'),
            cbs_ativa=True,
            ibs_ativo=True,
            is_ativo=True,
            compensavel_com_tributos_atuais=False,
            fundamento_legal='EC 132/2023 (Gradual 2029)',
        )
        self.cal_2033 = CalendarioTransicaoReforma.objects.create(
            empresa=None,
            nome='2033 Regime Pleno',
            fase=CalendarioTransicaoReforma.Fase.REGIME_PLENO,
            vigencia_inicio=date(2033, 1, 1),
            vigencia_fim=None,
            fator_pis_cofins=Decimal('0.0000'),
            fator_icms=Decimal('0.0000'),
            fator_cbs=Decimal('100.0000'),
            fator_ibs_uf=Decimal('100.0000'),
            fator_ibs_municipal=Decimal('100.0000'),
            cbs_ativa=True,
            ibs_ativo=True,
            is_ativo=True,
            compensavel_com_tributos_atuais=False,
            fundamento_legal='EC 132/2023 (Regime Pleno)',
        )

        # Catálogos CST + cClassTrib
        self.cst_200 = CatalogoCstIbsCbs.objects.create(
            codigo='200',
            descricao='Tributação com redução e diferimento',
            permite_reducao_aliquota=True,
            permite_diferimento=True,
            permite_credito_presumido=True,
            exige_classificacao_tributaria=True,
            vigencia_inicio=date(2026, 1, 1),
            fundamento_legal='LC 214/2025 Art. X',
        )
        self.cclass_200 = CatalogoClassificacaoTributaria.objects.create(
            cst=self.cst_200,
            codigo='200010',
            descricao='Redução parametrizada 20%',
            percentual_reducao_cbs=Decimal('20.0000'),
            percentual_reducao_ibs=Decimal('20.0000'),
            permite_diferimento=True,
            permite_credito_presumido=True,
            permite_aproveitamento_credito=True,
            vigencia_inicio=date(2026, 1, 1),
        )
        self.cst_isento = CatalogoCstIbsCbs.objects.create(
            codigo='410',
            descricao='Imunidade / Isenção',
            isento_ou_imune=True,
            exige_classificacao_tributaria=False,
            vigencia_inicio=date(2026, 1, 1),
        )

        # Alíquotas parametrizadas: 2026 (teste) vs 2027+ (referência)
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.CBS,
            esfera=AliquotaIbsCbsVigencia.Esfera.FEDERAL,
            aliquota=Decimal('0.9000'),
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_UF,
            esfera=AliquotaIbsCbsVigencia.Esfera.ESTADUAL,
            uf='MG',
            aliquota=Decimal('0.1000'),
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.CBS,
            esfera=AliquotaIbsCbsVigencia.Esfera.FEDERAL,
            aliquota=Decimal('10.0000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_UF,
            esfera=AliquotaIbsCbsVigencia.Esfera.ESTADUAL,
            uf='MG',
            aliquota=Decimal('15.0000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_MUNICIPAL,
            esfera=AliquotaIbsCbsVigencia.Esfera.MUNICIPAL,
            uf='MG',
            codigo_municipio_ibge='3106200',
            nome_localidade='Belo Horizonte',
            aliquota=Decimal('2.5000'),
            vigencia_inicio=date(2027, 1, 1),
        )

        # Imposto Seletivo (modalidade MISTA: 2% ad valorem + R$ 5,00 por unidade)
        self.aliq_is = AliquotaImpostoSeletivoVigencia.objects.create(
            descricao='IS Misto NCM 84818099',
            tipo_escopo=AliquotaImpostoSeletivoVigencia.TipoEscopo.NCM,
            ncm='84818099',
            modalidade_calculo=AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.MISTA,
            aliquota_ad_valorem=Decimal('2.0000'),
            valor_especifico_unidade=Decimal('5.0000'),
            unidade_tributavel='UN',
            vigencia_inicio=date(2027, 1, 1),
            fundamento_legal='LC 214/2025 IS',
        )

        # Regra estruturada da Reforma para BH/MG (Lucro Real)
        self.regra_reforma_bh = RegraReformaTributaria.objects.create(
            nome='Reforma NCM 84818099 MG/BH',
            empresa=self.empresa,
            direcao=RegraReformaTributaria.Direcao.SAIDA,
            tipo_escopo=RegraReformaTributaria.TipoEscopo.NCM,
            ncm='84818099',
            uf_origem='SP',
            uf_destino='MG',
            codigo_municipio_destino_ibge='3106200',
            regime_tributario='lucro_real',
            cst=self.cst_200,
            classificacao_tributaria=self.cclass_200,
            deduzir_icms_base=True,
            deduzir_pis_base=True,
            deduzir_cofins_base=True,
            diferimento_cbs=Decimal('10.0000'),
            credito_presumido_cbs=Decimal('5.0000'),
            vigencia_inicio=date(2026, 1, 1),
            fundamento_legal='Regra Interna Reforma 2026+',
        )
        # Regra mais genérica (sem IBGE) para provar precedência e trace
        self.regra_reforma_mg_geral = RegraReformaTributaria.objects.create(
            nome='Reforma Geral MG',
            direcao=RegraReformaTributaria.Direcao.SAIDA,
            tipo_escopo=RegraReformaTributaria.TipoEscopo.GERAL,
            uf_destino='MG',
            cst=self.cst_200,
            classificacao_tributaria=self.cclass_200,
            vigencia_inicio=date(2026, 1, 1),
        )

    def _base_ctx(self, dt: date, **overrides) -> ContextoOperacaoDualTax:
        params = dict(
            data_operacao=dt,
            direcao='SAIDA',
            empresa_id=self.empresa.pk,
            regime_emitente='lucro_real',
            regime_destinatario='lucro_real',
            uf_origem='SP',
            uf_destino='MG',
            municipio_destino_ibge='3106200',
            destinatario_contribuinte='CONTRIBUINTE',
            consumidor_final=False,
            tipo_operacao='VENDA',
            itens=[
                ItemOperacaoDualTax(
                    referencia='VALV-1',
                    produto_id=self.produto.pk,
                    ncm='84818099',
                    quantidade=Decimal('2'),
                    valor_produtos=Decimal('1000.00'),
                )
            ],
        )
        params.update(overrides)
        return ContextoOperacaoDualTax(**params)

    def test_transicao_multi_ano_2026_2027_2029_2033_memoria_e_trace(self):
        sim = simular_operacao_dual_tax_multi_ano(
            base_contexto=self._base_ctx(date(2026, 6, 15)),
            datas_comparacao=[
                date(2026, 6, 15),
                date(2027, 6, 15),
                date(2029, 6, 15),
                date(2033, 6, 15),
            ],
        )
        self.assertEqual(sim['modo'], 'COMPARATIVO_MULTI_ANO')
        self.assertEqual(len(sim['resultados_por_data']), 4)
        por_ano = {r['data_operacao'][:4]: r for r in sim['resultados_por_data']}

        # ---- 2026 (Calibragem compensável: ICMS 120, PIS/COFINS sobre 880, CBS/IBS compensáveis) ----
        r26 = por_ano['2026']
        m26 = _memoria_por_tributo(r26['itens'][0])
        self.assertEqual(m26['ICMS']['valor_tributo'], '120.00')
        # PIS = 880 * 1.65% = 14.52; COFINS = 880 * 7.60% = 66.88
        self.assertEqual(m26['PIS']['valor_tributo'], '14.52')
        self.assertEqual(m26['COFINS']['valor_tributo'], '66.88')
        self.assertTrue(m26['CBS']['compensavel_com_tributos_atuais'])
        self.assertEqual(m26['IS']['aplicavel'], False)
        self.assertEqual(m26['IS']['motivo_nao_aplicacao'], 'INATIVO_NO_CALENDARIO_TRANSICAO')
        # Como CBS/IBS de 2026 são compensáveis, total_reforma_efetivo = 0.00 (sem dupla contagem)
        self.assertEqual(r26['totais_operacao']['total_tributos_atuais'], '201.40')
        self.assertEqual(r26['totais_operacao']['total_tributos_reforma_efetivo'], '0.00')
        self.assertEqual(r26['totais_operacao']['carga_tributaria_efetiva'], '201.40')

        # ---- 2027 (PIS/COFINS zerados pelo calendário, ICMS 100%, CBS + IS ativos, IBS inativo) ----
        r27 = por_ano['2027']
        m27 = _memoria_por_tributo(r27['itens'][0])
        self.assertEqual(m27['ICMS']['valor_tributo'], '120.00')
        self.assertEqual(m27['PIS']['valor_tributo'], '0.00')
        self.assertEqual(m27['PIS']['motivo_nao_aplicacao'], 'EXTINTO_OU_ZERADO_NO_CALENDARIO')
        self.assertEqual(m27['COFINS']['valor_tributo'], '0.00')
        # CBS: base = 1000 - 120 (ICMS) = 880; aliq nom 10%, red 20% -> efetiva 8% -> bruto 70.40
        # diferimento 10% = 7.04 -> pos_dif = 63.36; cred_pres 5% = 3.17 -> valor final = 60.19
        self.assertEqual(m27['CBS']['base_calculo'], '880.00')
        self.assertEqual(m27['CBS']['aliquota_efetiva'], '8.0000')
        self.assertEqual(m27['CBS']['valor_bruto_tributo'], '70.40')
        self.assertEqual(m27['CBS']['valor_diferido'], '7.04')
        self.assertEqual(m27['CBS']['valor_credito_presumido'], '3.17')
        self.assertEqual(m27['CBS']['valor_tributo'], '60.19')
        self.assertEqual(m27['CBS']['valor_credito_destinatario_estimado'], '60.19')
        # IBS inativo em 2027
        self.assertEqual(m27['IBS_UF']['aplicavel'], False)
        self.assertEqual(m27['IBS_MUNICIPAL']['aplicavel'], False)
        # IS Misto: 2% de 880 = 17.60 + (2 UN * 5.00 = 10.00) = 27.60
        self.assertEqual(m27['IS']['valor_tributo'], '27.60')

        # ---- 2029 (ICMS 90%, IBS_UF 10% de 15% c/ red 20% = 1.2%, IBS_MUN 10% de 2.5% c/ red 20% = 0.2%) ----
        r29 = por_ano['2029']
        m29 = _memoria_por_tributo(r29['itens'][0])
        # ICMS = 1000 * (12% * 90%) = 108.00
        self.assertEqual(m29['ICMS']['aliquota_efetiva'], '10.8000')
        self.assertEqual(m29['ICMS']['valor_tributo'], '108.00')
        # Base IBS/CBS = 1000 - 108 = 892.00
        self.assertEqual(m29['IBS_UF']['base_calculo'], '892.00')
        self.assertEqual(m29['IBS_UF']['aliquota_efetiva'], '1.2000')
        self.assertEqual(m29['IBS_UF']['valor_tributo'], '10.70')
        self.assertEqual(m29['IBS_MUNICIPAL']['aliquota_efetiva'], '0.2000')
        self.assertEqual(m29['IBS_MUNICIPAL']['valor_tributo'], '1.78')

        # ---- 2033 (Regime pleno: ICMS=0, PIS=0, COFINS=0; base IBS/CBS = 1000.00) ----
        r33 = por_ano['2033']
        m33 = _memoria_por_tributo(r33['itens'][0])
        self.assertEqual(m33['ICMS']['valor_tributo'], '0.00')
        self.assertEqual(m33['IBS_UF']['base_calculo'], '1000.00')
        # IBS_UF: 15% * (1 - 20%) = 12% -> 120.00; IBS_MUN: 2.5% * 80% = 2% -> 20.00
        self.assertEqual(m33['IBS_UF']['valor_tributo'], '120.00')
        self.assertEqual(m33['IBS_MUNICIPAL']['valor_tributo'], '20.00')
        self.assertEqual(r33['totais_operacao']['total_tributos_atuais'], '0.00')

        # ---- Validação do Trace de Decisão em 2027 ----
        trace_global = r27['trace_global']
        self.assertEqual(trace_global['cenario_tradicional']['vencedor']['id'], self.cenario_lr.pk)
        motivos_cen = {d['id']: d['motivo'] for d in trace_global['cenario_tradicional']['descartados']}
        self.assertEqual(motivos_cen[self.cenario_sn.pk], 'REGIME_TRIBUTARIO_DIVERGENTE')

        trace_trad = r27['itens'][0]['trace_decisao']['regra_tradicional']
        self.assertEqual(trace_trad['vencedora']['id'], self.regra_saida.pk)
        motivos_trad = {d['id']: d['motivo'] for d in trace_trad['descartadas']}
        self.assertEqual(motivos_trad[self.regra_saida_inativa.pk], 'INATIVA')
        self.assertEqual(motivos_trad[self.regra_saida_expirada.pk], 'FORA_DE_VIGENCIA')
        self.assertEqual(motivos_trad[self.regra_saida_rj.pk], 'UF_DESTINO_DIVERGENTE')
        self.assertEqual(
            motivos_trad[self.regra_saida_geral.pk],
            'PRETERIDA_POR_ESPECIFICIDADE_OU_PRIORIDADE',
        )

        trace_ref = r27['itens'][0]['trace_decisao']['regra_reforma']
        self.assertEqual(trace_ref['vencedora']['id'], self.regra_reforma_bh.pk)
        motivos_ref = {d['id']: d['motivo'] for d in trace_ref['descartadas']}
        self.assertEqual(
            motivos_ref[self.regra_reforma_mg_geral.pk],
            'PRETERIDA_POR_ESPECIFICIDADE_OU_PRIORIDADE',
        )

    def test_regime_destinatario_consumidor_final_zera_credito_e_usa_difal_por_vigencia(self):
        # Configura AliquotaIcmsUF de MG com duas vigências (2026 vs 2027) e ativa DIFAL na regra
        AliquotaIcmsUF.objects.filter(uf='MG').delete()
        AliquotaIcmsUF.objects.create(
            uf='MG',
            aliquota_interna=Decimal('18.00'),
            aliquota_interestadual=Decimal('12.00'),
            aliquota_fcp=Decimal('2.00'),
            usa_base_dupla=False,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        AliquotaIcmsUF.objects.create(
            uf='MG',
            aliquota_interna=Decimal('20.00'),
            aliquota_interestadual=Decimal('12.00'),
            aliquota_fcp=Decimal('2.00'),
            usa_base_dupla=False,
            vigencia_inicio=date(2027, 1, 1),
        )
        self.regra_saida.difal_aplicavel = True
        self.regra_saida.fcp_aplicavel = True
        self.regra_saida.save(update_fields=['difal_aplicavel', 'fcp_aplicavel'])

        res_2026 = executar_motor_dual_tax(
            self._base_ctx(
                date(2026, 5, 1),
                regime_destinatario='nao_contribuinte',
                destinatario_contribuinte='NAO_CONTRIBUINTE',
                consumidor_final=True,
            )
        )
        res_2027 = executar_motor_dual_tax(
            self._base_ctx(
                date(2027, 5, 1),
                regime_destinatario='nao_contribuinte',
                destinatario_contribuinte='NAO_CONTRIBUINTE',
                consumidor_final=True,
            )
        )
        m26 = _memoria_por_tributo(res_2026['itens'][0])
        m27 = _memoria_por_tributo(res_2027['itens'][0])

        # DIFAL 2026: (18 - 12)% = 6% -> 60.00; DIFAL 2027: (20 - 12)% = 8% -> 80.00
        self.assertEqual(m26['DIFAL']['valor_tributo'], '60.00')
        self.assertEqual(m27['DIFAL']['valor_tributo'], '80.00')
        # Consumidor final não contribuinte não gera crédito estimado de CBS/IBS
        self.assertEqual(m27['CBS']['valor_credito_destinatario_estimado'], '0.00')
        self.assertEqual(res_2027['totais_operacao']['total_credito_destinatario_estimado'], '0.00')

    def test_cst_isento_ou_imune_e_fallback_json_legado_entrada(self):
        # 1) CST isento_ou_imune=True zera CBS/IBS mesmo com alíquotas de referência vigentes
        RegraReformaTributaria.objects.create(
            nome='Regra Isenta Produto Específico',
            empresa=self.empresa,
            direcao=RegraReformaTributaria.Direcao.SAIDA,
            tipo_escopo=RegraReformaTributaria.TipoEscopo.PRODUTO,
            produto=self.produto,
            cst=self.cst_isento,
            vigencia_inicio=date(2027, 1, 1),
        )
        res_isento = executar_motor_dual_tax(self._base_ctx(date(2027, 6, 1)))
        m_isento = _memoria_por_tributo(res_isento['itens'][0])
        self.assertEqual(m_isento['CBS']['aplicavel'], False)
        self.assertEqual(m_isento['CBS']['motivo_nao_aplicacao'], 'CST_ISENTO_OU_IMUNE')
        self.assertEqual(m_isento['CBS']['valor_tributo'], '0.00')

        # 2) Direção ENTRADA com fallback para reforma_tributaria (JSONField) legado
        cenario_ent = CenarioFiscalEntrada.objects.create(
            nome='Cenário Entrada 2027',
            empresa=self.empresa,
            regime_tributario='lucro_real',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2026, 1, 1),
        )
        RegraFiscalEntrada.objects.create(
            cenario=cenario_ent,
            nome='Entrada Compra Legado JSON',
            cfop='5102',
            cfop_origem='5102',
            cfop_entrada='1102',
            uf_origem='SP',
            uf_destino='SP',
            aliquota_icms=Decimal('18.00'),
            reforma_tributaria={
                'cst_ibs_cbs': '000',
                'aliquota_cbs': '9.25',
                'deduzir_icms_base_ibs_cbs': True,
            },
            vigencia_inicio=date(2026, 1, 1),
        )
        res_ent = executar_motor_dual_tax(
            ContextoOperacaoDualTax(
                data_operacao=date(2027, 6, 1),
                direcao='ENTRADA',
                empresa_id=self.empresa.pk,
                regime_emitente='lucro_real',
                uf_origem='SP',
                uf_destino='SP',
                cfop_origem='5102',
                itens=[
                    ItemOperacaoDualTax(
                        ncm='99999999',
                        valor_produtos=Decimal('1000.00'),
                    )
                ],
            )
        )
        item_ent = res_ent['itens'][0]
        self.assertEqual(item_ent['origem_reforma'], 'JSON_LEGADO')
        m_ent = _memoria_por_tributo(item_ent)
        self.assertEqual(m_ent['ICMS']['valor_tributo'], '180.00')
        # CBS legado: base = 1000 - 180 = 820; 9.25% = 75.85
        self.assertEqual(m_ent['CBS']['valor_tributo'], '75.85')


class SimularDualTaxApiTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            'sim_admin',
            'sim_admin@test.local',
            'secret123',
        )
        self.client.force_authenticate(user=self.user)

        CalendarioTransicaoReforma.objects.create(
            nome='2026',
            fase=CalendarioTransicaoReforma.Fase.TESTE,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
            fator_pis_cofins=Decimal('100.0000'),
            fator_icms=Decimal('100.0000'),
            fator_cbs=Decimal('100.0000'),
            cbs_ativa=True,
            ibs_ativo=False,
            is_ativo=False,
            compensavel_com_tributos_atuais=True,
        )
        CalendarioTransicaoReforma.objects.create(
            nome='2033 Pleno',
            fase=CalendarioTransicaoReforma.Fase.REGIME_PLENO,
            vigencia_inicio=date(2033, 1, 1),
            fator_pis_cofins=Decimal('0.0000'),
            fator_icms=Decimal('0.0000'),
            fator_cbs=Decimal('100.0000'),
            fator_ibs_uf=Decimal('100.0000'),
            fator_ibs_municipal=Decimal('100.0000'),
            cbs_ativa=True,
            ibs_ativo=True,
            is_ativo=False,
            compensavel_com_tributos_atuais=False,
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.CBS,
            esfera=AliquotaIbsCbsVigencia.Esfera.FEDERAL,
            aliquota=Decimal('0.9000'),
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.CBS,
            esfera=AliquotaIbsCbsVigencia.Esfera.FEDERAL,
            aliquota=Decimal('8.8000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_UF,
            esfera=AliquotaIbsCbsVigencia.Esfera.ESTADUAL,
            uf='SP',
            aliquota=Decimal('15.2000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_MUNICIPAL,
            esfera=AliquotaIbsCbsVigencia.Esfera.MUNICIPAL,
            uf='SP',
            codigo_municipio_ibge='3550308',
            aliquota=Decimal('2.5000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        cenario = CenarioFiscalSaida.objects.create(
            nome='Cenário API Simulação',
            regime_tributario='lucro_real',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2026, 1, 1),
        )
        escopo = CenarioFiscalSaidaEscopo.objects.create(
            cenario=cenario,
            tipo_escopo=CenarioFiscalSaidaEscopo.TipoEscopo.GERAL,
        )
        RegraFiscalSaida.objects.create(
            cenario=cenario,
            escopo=escopo,
            nome='Saída Interna SP',
            uf_origem='SP',
            uf_destino='SP',
            cfop_venda='5102',
            aliquota_icms=Decimal('18.00'),
            aliquota_pis=Decimal('1.65'),
            aliquota_cofins=Decimal('7.60'),
        )

    def test_post_simular_multi_ano_e_readonly_sem_efeito_colateral(self):
        aud_antes = RegistroAuditoria.objects.count()
        r = self.client.post(
            '/api/regras-fiscais/simular/',
            {
                'data_operacao': '2026-06-15',
                'anos_comparacao': [2026, 2033],
                'direcao': 'SAIDA',
                'regime_emitente': 'lucro_real',
                'regime_destinatario': 'lucro_real',
                'uf_origem': 'SP',
                'uf_destino': 'SP',
                'municipio_destino_ibge': '3550308',
                'itens': [
                    {
                        'referencia': 'ITEM-A',
                        'ncm': '84818099',
                        'quantidade': '10',
                        'valor_unitario': '100.00',
                    }
                ],
            },
            format='json',
        )
        self.assertEqual(r.status_code, status.HTTP_200_OK, r.data)
        self.assertEqual(r.data['modo'], 'COMPARATIVO_MULTI_ANO')
        self.assertEqual(r.data['datas_simuladas'], ['2026-06-15', '2033-06-15'])
        resumo = r.data['comparativo_resumo']
        self.assertEqual(len(resumo), 2)
        # 2026: ICMS 180 + PIS 16.50 + COFINS 76.00 = 272.50 (CBS compensável)
        self.assertEqual(resumo[0]['carga_tributaria_efetiva'], '272.50')
        # 2033: CBS 88.00 + IBS_UF 152.00 + IBS_MUN 25.00 = 265.00
        self.assertEqual(resumo[1]['carga_tributaria_efetiva'], '265.00')
        self.assertEqual(resumo[1]['delta_carga_vs_primeira_data'], '-7.50')
        # Simulação é 100% read-only: não gera efeitos colaterais no banco
        self.assertEqual(RegistroAuditoria.objects.count(), aud_antes)

    def test_post_simular_validacoes_400(self):
        r_vazio = self.client.post(
            '/api/regras-fiscais/simular/',
            {'data_operacao': '2027-01-01', 'itens': []},
            format='json',
        )
        self.assertEqual(r_vazio.status_code, status.HTTP_400_BAD_REQUEST)

        r_ibge = self.client.post(
            '/api/regras-fiscais/simular/',
            {
                'data_operacao': '2027-01-01',
                'municipio_destino_ibge': '123',
                'itens': [{'ncm': '84818099', 'valor_produtos': '100.00'}],
            },
            format='json',
        )
        self.assertEqual(r_ibge.status_code, status.HTTP_400_BAD_REQUEST)

        r_ambos = self.client.post(
            '/api/regras-fiscais/simular/',
            {
                'datas_comparacao': ['2026-01-01'],
                'anos_comparacao': [2026],
                'itens': [{'ncm': '84818099', 'valor_produtos': '100.00'}],
            },
            format='json',
        )
        self.assertEqual(r_ambos.status_code, status.HTTP_400_BAD_REQUEST)
