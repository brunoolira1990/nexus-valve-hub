"""Testes automatizados da Etapa 3 — XML/DANFE NT 2025.002-RTC, Conferência de Entrada, Apuração e Precificação."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.apuracao_fiscal.models import ApuracaoFiscal
from apps.apuracao_fiscal.serializers import ApuracaoReformaSerializer
from apps.apuracao_fiscal.services.fechamento import _persistir_reforma
from apps.cadastros.models import Empresa
from apps.comercial.pricing import (
    compute_lucro_margem,
    compute_preco_base,
    simular_comparativo_reforma_precificacao,
)
from apps.fiscal.models import (
    ItemNFeEntradaConferencia,
    ItemNFeEntradaHistoricaImportada,
    NFeEntradaConferencia,
    NFeEntradaHistoricaImportada,
)
from apps.fiscal.nfe_saida_xml_nfelib import montar_tnfe_oficial, serializar_tnfe
from apps.fiscal.reforma_tributaria.config import reforma_nfe_config
from apps.fiscal.reforma_tributaria.danfe import montar_secao_reforma_danfe
from apps.fiscal.reforma_tributaria.validacoes import (
    reforma_deve_serializar_no_xml,
    reforma_pode_incluir_no_danfe,
)
from apps.fiscal.reforma_tributaria.xml import (
    build_imposto_seletivo_item_bindings,
    build_imposto_seletivo_total_bindings,
    build_reforma_tributaria_item_bindings,
    build_reforma_tributaria_total_bindings,
    extrair_resumo_reforma_xml,
    validar_reforma_serializada_em_xml,
)
from apps.fiscal.services.imposto_item_xml import extrair_tributos_item
from apps.fiscal.services.reforma_tributaria import processar_reforma_nfe_historica
from apps.regras_fiscais.entrada_fiscal import (
    ContextoFiscalEntrada,
    avaliar_reforma_item_entrada,
)
from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    CenarioFiscalSaida,
    CenarioFiscalSaidaEscopo,
    RegraFiscalSaida,
    RegraReformaTributaria,
)

RTC_HOMOLOG_SETTINGS = {
    'REFORMA_TRIBUTARIA_NFE_ENABLED': True,
    'REFORMA_TRIBUTARIA_NFE_MODO': 'homologacao',
    'REFORMA_TRIBUTARIA_NFE_AMBIENTE_HOMOLOGACAO': True,
    'REFORMA_TRIBUTARIA_NFE_INCLUIR_XML': True,
    'REFORMA_TRIBUTARIA_NFE_INCLUIR_DANFE': True,
    'REFORMA_TRIBUTARIA_NFE_PRODUCAO_BLOQUEADA': True,
}


def _linha_item_reforma_completa() -> dict:
    return {
        'n_item': 1,
        'item_id': 101,
        'c_prod': 'VALV-RTC-01',
        'x_prod': 'Válvula Industrial RTC',
        'ncm': '84818099',
        'cfop': '5102',
        'u_com': 'UN',
        'q_com': '2.0000',
        'v_un_com': '500.0000',
        'v_prod': '1000.00',
        'snapshot_fiscal': {
            'ncm': '84818099',
            'cfop': '5102',
            'icms': {'cst': '00', 'orig': '0', 'base': '1000.00', 'aliquota': '18.00', 'valor': '180.00'},
            'pis': {'cst': '01', 'base': '820.00', 'aliquota': '1.65', 'valor': '13.53'},
            'cofins': {'cst': '01', 'base': '820.00', 'aliquota': '7.60', 'valor': '62.32'},
            'reforma_tributaria': {
                'cst_ibs_cbs': '200',
                'classificacao_tributaria': '200010',
                'base_cbs': '820.00',
                'base_ibs': '820.00',
                'aliquota_cbs': '10.0000',
                'aliquota_ibs_estadual': '15.0000',
                'aliquota_ibs_municipal': '2.5000',
                'reducao_cbs': '20.0000',
                'reducao_ibs': '20.0000',
                'diferimento_cbs': '10.0000',
                'diferimento_ibs': '5.0000',
                'valor_devolucao_cbs': '2.50',
                'valor_devolucao_ibs_uf': '3.00',
                'credito_presumido_cbs': '1.0000',
                'credito_presumido_ibs': '1.5000',
                'codigo_credito_presumido': '01',
                'valor_cbs': '59.04',
                'valor_ibs_estadual': '93.48',
                'valor_ibs_municipal': '15.58',
                'valor_ibs': '109.06',
                'valor_total_ibs_cbs': '168.10',
                # Imposto Seletivo (IS)
                'cst_is': '000',
                'classificacao_tributaria_is': '000001',
                'base_is': '820.00',
                'aliquota_is': '2.0000',
                'valor_is_unidade': '5.0000',
                'unidade_tributavel_is': 'UN',
                'quantidade_tributavel_is': '2.0000',
                'valor_is': '26.40',
            },
        },
    }


def _dados_nfe_minimo(linha: dict) -> dict:
    return {
        'nfe_saida_id': 9001,
        'ide': {
            'c_uf': '35',
            'nat_op': 'Venda de mercadoria',
            'tp_nf': '1',
            'id_dest': '1',
            'c_mun_fg': '3550308',
            'tp_amb': '2',
            'fin_nfe': '1',
            'ind_final': '0',
            'ind_pres': '1',
            'dh_emi': '2027-06-15T10:00:00-03:00',
        },
        'emitente': {
            'cnpj': '12345678000199',
            'x_nome': 'NEXUS VALVULAS LTDA',
            'ie': '110042490114',
            'crt': '3',
            'logradouro': 'Av Industrial',
            'numero': '100',
            'bairro': 'Centro',
            'codigo_municipio': '3550308',
            'cidade': 'Sao Paulo',
            'uf': 'SP',
            'cep': '01001000',
        },
        'destinatario': {
            'cnpj': '98765432000110',
            'x_nome': 'CLIENTE INDUSTRIAL SA',
            'ie': '110042490114',
            'ind_ie_dest': '1',
            'logradouro': 'Rua das Valvulas',
            'numero': '200',
            'bairro': 'Distrito',
            'codigo_municipio': '3550308',
            'cidade': 'Sao Paulo',
            'uf': 'SP',
            'cep': '01001000',
        },
        'itens': [linha],
        'totais': {
            'v_bc': '1000.00',
            'v_icms': '180.00',
            'v_prod': '1000.00',
            'v_pis': '13.53',
            'v_cofins': '62.32',
            'v_nf': '1000.00',
        },
        'transporte': {'mod_frete': '9'},
    }


class XmlDanfeEAtivacaoGranularReformaTests(TestCase):
    @override_settings(**RTC_HOMOLOG_SETTINGS)
    def test_xml_item_totais_completo_com_gred_gdif_gdevtrib_gcredpres_e_is(self):
        linha = _linha_item_reforma_completa()

        ibscbs = build_reforma_tributaria_item_bindings(linha)
        self.assertIsNotNone(ibscbs)
        self.assertEqual(ibscbs.CST, '200')
        self.assertEqual(ibscbs.cClassTrib, '200010')
        # gRed em CBS e IBS UF: 20% redução -> alíquota efetiva 8% e 12%
        self.assertEqual(ibscbs.gIBSCBS.gCBS.gRed.pRedAliq, '20.0000')
        self.assertEqual(ibscbs.gIBSCBS.gCBS.gRed.pAliqEfet, '8.0000')
        self.assertEqual(ibscbs.gIBSCBS.gIBSUF.gRed.pAliqEfet, '12.0000')
        # gDif: CBS 10% sobre (820 * 8% = 65.60) = 6.56; IBS UF 5% sobre (820 * 12% = 98.40) = 4.92
        self.assertEqual(ibscbs.gIBSCBS.gCBS.gDif.vDif, '6.56')
        self.assertEqual(ibscbs.gIBSCBS.gIBSUF.gDif.vDif, '4.92')
        # gDevTrib explícito
        self.assertEqual(ibscbs.gIBSCBS.gCBS.gDevTrib.vDevTrib, '2.50')
        self.assertEqual(ibscbs.gIBSCBS.gIBSUF.gDevTrib.vDevTrib, '3.00')
        # gCredPresOper: CBS 1% de 820 = 8.20; IBS 1.5% de 820 = 12.30
        self.assertIsNotNone(ibscbs.gCredPresOper)
        self.assertEqual(ibscbs.gCredPresOper.gCBSCredPres.vCredPres, '8.20')
        self.assertEqual(ibscbs.gCredPresOper.gIBSCredPres.vCredPres, '12.30')

        # Grupo <IS> e <ISTot>
        is_item = build_imposto_seletivo_item_bindings(linha)
        self.assertIsNotNone(is_item)
        self.assertEqual(is_item.vIS, '26.40')
        self.assertEqual(is_item.pIS, '2.0000')
        self.assertEqual(is_item.adRemIS, '5.0000')

        tot = build_reforma_tributaria_total_bindings([linha])
        self.assertIsNotNone(tot)
        self.assertEqual(tot.gCBS.vDif, '6.56')
        self.assertEqual(tot.gCBS.vDevTrib, '2.50')
        self.assertEqual(tot.gCBS.vCredPres, '8.20')
        self.assertEqual(tot.gIBS.gIBSUF.vDif, '4.92')
        self.assertEqual(tot.gIBS.gIBSUF.vDevTrib, '3.00')
        self.assertEqual(tot.gIBS.vCredPres, '12.30')

        is_tot = build_imposto_seletivo_total_bindings([linha])
        self.assertIsNotNone(is_tot)
        self.assertEqual(is_tot.vIS, '26.40')

        # Serialização completa de TNFe com <IBSCBS>, <IS>, <IBSCBSTot> e <ISTot>
        dados = _dados_nfe_minimo(linha)
        tnfe = montar_tnfe_oficial(dados)
        xml_str = serializar_tnfe(tnfe)
        self.assertIn('IBSCBS>', xml_str)
        self.assertIn('IBSCBSTot>', xml_str)
        self.assertIn('IS>', xml_str)
        self.assertIn('ISTot>', xml_str)
        self.assertIn('vIS>26.40<', xml_str)
        self.assertIn('gCredPresOper>', xml_str)

        resumo = extrair_resumo_reforma_xml(xml_str)
        self.assertIsNotNone(resumo)
        self.assertAlmostEqual(resumo['valor_cbs'], 59.04, places=2)
        self.assertAlmostEqual(resumo['valor_ibs_uf'], 93.48, places=2)
        self.assertAlmostEqual(resumo['valor_is'], 26.40, places=2)
        self.assertAlmostEqual(resumo['valor_diferimento_cbs'], 6.56, places=2)
        self.assertAlmostEqual(resumo['valor_credito_presumido_cbs'], 8.20, places=2)

        validacoes = validar_reforma_serializada_em_xml(xml_str, itens=[linha])
        self.assertEqual(len(validacoes), 1)
        self.assertEqual(validacoes[0]['codigo'], 'REFORMA_XML_OK')

        # DANFE com flag ativa gera seção informativa completa
        secao_danfe = montar_secao_reforma_danfe(dados)
        self.assertIn('REFORMA TRIBUTÁRIA', secao_danfe)
        self.assertIn('CBS: R$ 59,04', secao_danfe)
        self.assertIn('IS: R$ 26,40', secao_danfe)

    @override_settings(
        REFORMA_TRIBUTARIA_NFE_ENABLED=False,
        REFORMA_TRIBUTARIA_NFE_MODO='pesquisa',
        REFORMA_TRIBUTARIA_NFE_INCLUIR_XML=False,
        REFORMA_TRIBUTARIA_NFE_INCLUIR_DANFE=False,
        REFORMA_TRIBUTARIA_NFE_EMPRESAS={
            77: {
                'enabled': True,
                'modo': 'homologacao',
                'incluir_xml': True,
                'incluir_danfe': True,
                'producao_bloqueada': True,
                'vigencia_inicio': '2027-01-01',
                'vigencia_fim': '2027-12-31',
            }
        },
    )
    def test_ativacao_granular_por_empresa_ambiente_vigencia_e_calendario(self):
        # Empresa sem override continua bloqueada (preserva 2026!)
        self.assertFalse(
            reforma_deve_serializar_no_xml(
                contexto={'empresa_id': 99, 'ambiente': 'HOMOLOGACAO', 'data_operacao': date(2027, 5, 1)}
            )
        )
        self.assertEqual(
            montar_secao_reforma_danfe(
                {'itens': [_linha_item_reforma_completa()]},
                contexto={'empresa_id': 99, 'ambiente': 'HOMOLOGACAO', 'data_operacao': date(2027, 5, 1)},
            ),
            '',
        )

        # Empresa 77 em homologação dentro da vigência 2027 -> permitido
        ctx_ok = {'empresa_id': 77, 'ambiente': 'HOMOLOGACAO', 'data_operacao': date(2027, 5, 1)}
        self.assertTrue(reforma_deve_serializar_no_xml(contexto=ctx_ok))
        self.assertTrue(reforma_pode_incluir_no_danfe(contexto=ctx_ok))

        # Empresa 77 em 2026 (fora da vigência) -> bloqueado
        self.assertFalse(
            reforma_deve_serializar_no_xml(
                contexto={'empresa_id': 77, 'ambiente': 'HOMOLOGACAO', 'data_operacao': date(2026, 12, 31)}
            )
        )
        # Empresa 77 em produção (producao_bloqueada=True) -> bloqueado
        self.assertFalse(
            reforma_deve_serializar_no_xml(
                contexto={'empresa_id': 77, 'ambiente': 'PRODUCAO', 'data_operacao': date(2027, 5, 1)}
            )
        )

        # Controle via CalendarioTransicaoReforma.parametros_extras_json no banco
        CalendarioTransicaoReforma.objects.create(
            empresa=None,
            nome='Piloto RTC 2028',
            fase=CalendarioTransicaoReforma.Fase.TRANSICAO_FEDERAL,
            vigencia_inicio=date(2028, 1, 1),
            vigencia_fim=date(2028, 12, 31),
            cbs_ativa=True,
            parametros_extras_json={
                'nfe': {
                    'enabled': True,
                    'modo': 'homologacao',
                    'incluir_xml': True,
                    'incluir_danfe': True,
                    'producao_bloqueada': True,
                }
            },
        )
        cfg_2028 = reforma_nfe_config(
            empresa_id=99,
            ambiente='HOMOLOGACAO',
            data_operacao=date(2028, 3, 15),
        )
        self.assertTrue(cfg_2028['enabled'])
        self.assertTrue(cfg_2028['incluir_xml'])


class ParserEntradaApuracaoEPrecificacaoReformaTests(TestCase):
    def setUp(self):
        self.empresa_lr = Empresa.objects.create(
            razao_social='DESTINATARIA LUCRO REAL LTDA',
            cnpj='11.222.333/0001-81',
            uf='SP',
            regime_tributario='lucro_real',
        )
        self.empresa_sn = Empresa.objects.create(
            razao_social='DESTINATARIA SIMPLES LTDA',
            cnpj='22.333.444/0001-72',
            uf='SP',
            regime_tributario='simples_nacional',
        )

    def test_parser_xml_ibscbs_is_e_conferencia_entrada_credito_estimado(self):
        cst_000 = CatalogoCstIbsCbs.objects.create(
            codigo='000',
            descricao='Tributação integral',
            tributado_integralmente=True,
            vigencia_inicio=date(2026, 1, 1),
        )
        cclass_000 = CatalogoClassificacaoTributaria.objects.create(
            cst=cst_000,
            codigo='000001',
            descricao='Operação integral com crédito',
            permite_aproveitamento_credito=True,
            vigencia_inicio=date(2026, 1, 1),
        )
        CalendarioTransicaoReforma.objects.create(
            nome='Transição 2027 Entrada',
            fase=CalendarioTransicaoReforma.Fase.TRANSICAO_FEDERAL,
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=date(2028, 12, 31),
            cbs_ativa=True,
            ibs_ativo=True,
            is_ativo=True,
            compensavel_com_tributos_atuais=False,
        )
        RegraReformaTributaria.objects.create(
            nome='Entrada NCM 84818099',
            direcao=RegraReformaTributaria.Direcao.ENTRADA,
            tipo_escopo=RegraReformaTributaria.TipoEscopo.NCM,
            ncm='84818099',
            cst=cst_000,
            classificacao_tributaria=cclass_000,
            vigencia_inicio=date(2027, 1, 1),
        )

        imposto_xml = {
            'ICMS': {'ICMS00': {'CST': '00', 'vBC': '1000.00', 'pICMS': '18.00', 'vICMS': '180.00'}},
            'IBSCBS': {
                'CST': '000',
                'cClassTrib': '000001',
                'gIBSCBS': {
                    'vBC': '820.00',
                    'gIBSUF': {
                        'pIBSUF': '15.0000',
                        'vIBSUF': '123.00',
                        'gDif': {'pDif': '5.0000', 'vDif': '6.15'},
                    },
                    'gIBSMun': {'pIBSMun': '2.0000', 'vIBSMun': '16.40'},
                    'vIBS': '139.40',
                    'gCBS': {
                        'pCBS': '8.8000',
                        'vCBS': '72.16',
                        'gDif': {'pDif': '10.0000', 'vDif': '7.22'},
                    },
                },
                'gCredPresOper': {
                    'vBCCredPres': '820.00',
                    'cCredPres': '01',
                    'gCBSCredPres': {'pCredPres': '1.0000', 'vCredPres': '8.20'},
                },
            },
            'IS': {
                'CSTIS': '000',
                'cClassTribIS': '000001',
                'vBCIS': '820.00',
                'pIS': '2.0000',
                'vIS': '16.40',
            },
        }
        prod_xml = {'NCM': '84818099', 'CFOP': '5102', 'vProd': '1000.00'}

        # 1) Parser de tributos mantém ICMS intacto e extrai IBSCBS + IS
        trib = extrair_tributos_item(prod_xml, imposto_xml)
        self.assertEqual(trib['valor_icms'], Decimal('180.00'))
        self.assertTrue(trib['ibscbs_xml']['presente'])
        self.assertEqual(trib['ibscbs_xml']['cbs_valor'], 72.16)
        self.assertEqual(trib['ibscbs_xml']['cbs_diferimento_valor'], 7.22)
        self.assertEqual(trib['ibscbs_xml']['cbs_credito_presumido_valor'], 8.20)
        self.assertTrue(trib['is_xml']['presente'])
        self.assertEqual(trib['is_xml']['valor_is'], 16.40)

        # 2) Consolidador histórico soma IS + diferimento + crédito presumido
        tot_hist, _, _ = processar_reforma_nfe_historica({}, {}, [imposto_xml])
        self.assertEqual(tot_hist['valor_cbs'], Decimal('72.16'))
        self.assertEqual(tot_hist['valor_is'], Decimal('16.40'))
        self.assertEqual(tot_hist['valor_diferimento_cbs'], Decimal('7.22'))
        self.assertEqual(tot_hist['valor_diferimento_ibs'], Decimal('6.15'))
        self.assertEqual(tot_hist['valor_credito_presumido_cbs'], Decimal('8.20'))

        # 3) Conferência de entrada calcula crédito estimado para Lucro Real e zera para Simples Nacional
        nf_hist = NFeEntradaHistoricaImportada.objects.create(
            chave_acesso='3' * 44,
            numero='1234',
            serie='1',
            dh_emissao=timezone.make_aware(datetime(2027, 6, 15, 10, 0)),
            empresa_destinataria=self.empresa_lr,
            valor_produtos=Decimal('1000.00'),
            valor_total_nf=Decimal('1000.00'),
        )
        item_hist = ItemNFeEntradaHistoricaImportada.objects.create(
            nf=nf_hist,
            n_item=1,
            prod_json=prod_xml,
            imposto_json=imposto_xml,
        )
        conf = NFeEntradaConferencia.objects.create(nf_entrada_historica=nf_hist)
        item_conf = ItemNFeEntradaConferencia.objects.create(
            conferencia=conf,
            item_nfe_historico=item_hist,
            quantidade_nf=Decimal('1'),
        )
        ctx = ContextoFiscalEntrada(
            uf_origem='SP',
            uf_destino='SP',
            empresa_id=self.empresa_lr.pk,
        )
        av_lr = avaliar_reforma_item_entrada(item_conf, ctx, trib=trib)
        self.assertEqual(av_lr['credito_estimado']['cbs'], '72.16')
        self.assertEqual(av_lr['credito_estimado']['ibs'], '139.40')
        self.assertEqual(av_lr['credito_estimado']['imposto_seletivo_xml'], '16.40')
        self.assertEqual(av_lr['divergencias_reforma'], [])

        av_sn = avaliar_reforma_item_entrada(
            item_conf,
            ctx,
            trib=trib,
            regime_destinatario='simples_nacional',
        )
        self.assertEqual(av_sn['credito_estimado']['cbs'], '0.00')
        self.assertEqual(av_sn['credito_estimado']['ibs'], '0.00')
        self.assertEqual(av_sn['credito_estimado']['motivo'], 'REGIME_DESTINATARIO_SEM_CREDITO_INTEGRAL')

    def test_apuracao_reforma_consolida_debito_credito_diferimento_estorno_e_saldos(self):
        apuracao = ApuracaoFiscal.objects.create(
            empresa=self.empresa_lr,
            data_inicio=date(2027, 6, 1),
            data_fim=date(2027, 6, 30),
        )
        payload = {
            'reforma_tributaria': {
                'valor_cbs': 500.00,
                'valor_ibs_total': 900.00,
                'valor_is': 80.00,
                'estornos': {'cbs': 15.00, 'ibs': 20.00, 'is': 5.00},
                'por_documento': {
                    'entrada': {
                        'valor_cbs': 200.00,
                        'valor_ibs_uf': 300.00,
                        'valor_ibs_municipio': 50.00,
                        'valor_ibs_total': 350.00,
                        'valor_is': 10.00,
                        'valor_credito_presumido_cbs': 10.00,
                        'valor_credito_presumido_ibs': 15.00,
                    },
                    'saida': {
                        'valor_cbs': 500.00,
                        'valor_ibs_uf': 750.00,
                        'valor_ibs_municipio': 150.00,
                        'valor_ibs_total': 900.00,
                        'valor_is': 80.00,
                        'valor_diferimento_cbs': 25.00,
                        'valor_diferimento_ibs': 40.00,
                        'valor_credito_presumido_cbs': 0.00,
                        'valor_credito_presumido_ibs': 0.00,
                    },
                    'cte': {},
                },
            }
        }
        ref = _persistir_reforma(apuracao, payload)
        # CBS saldo = 500 - 200 - 25 - 10 + 15 = 280.00
        self.assertEqual(ref.cbs_debito, Decimal('500'))
        self.assertEqual(ref.cbs_credito, Decimal('200'))
        self.assertEqual(ref.cbs_diferimento, Decimal('25'))
        self.assertEqual(ref.cbs_credito_presumido, Decimal('10'))
        self.assertEqual(ref.cbs_estorno, Decimal('15'))
        self.assertEqual(ref.cbs_saldo, Decimal('280'))
        # IBS saldo = 900 - 350 - 40 - 15 + 20 = 515.00
        self.assertEqual(ref.ibs_uf_debito, Decimal('750'))
        self.assertEqual(ref.ibs_mun_debito, Decimal('150'))
        self.assertEqual(ref.ibs_saldo, Decimal('515'))
        # IS saldo = 80 - 10 + 5 = 75.00
        self.assertEqual(ref.is_debito, Decimal('80'))
        self.assertEqual(ref.is_credito, Decimal('10'))
        self.assertEqual(ref.is_estorno, Decimal('5'))
        self.assertEqual(ref.is_saldo, Decimal('75'))

        ser = ApuracaoReformaSerializer(ref).data
        self.assertEqual(Decimal(ser['cbs_saldo']), Decimal('280.00'))
        self.assertEqual(Decimal(ser['ibs_saldo']), Decimal('515.00'))
        self.assertEqual(Decimal(ser['is_saldo']), Decimal('75.00'))

    def test_precificacao_comercial_preserva_2026_e_simula_comparativo_2027_opcional(self):
        # 1) Regra vigente de formação de preço permanece intocada (divisor 0.60)
        self.assertEqual(compute_preco_base(Decimal('600.00')), Decimal('1000.00'))
        lucro_2026, margem_2026 = compute_lucro_margem(
            Decimal('1000.00'),
            Decimal('600.00'),
            Decimal('250.00'),
            Decimal('20.00'),
            Decimal('10.00'),
        )
        self.assertEqual(lucro_2026, Decimal('120.00'))
        self.assertEqual(margem_2026, Decimal('12.00'))

        # 2) Configura calendário e alíquotas em banco para 2026 vs 2027
        CalendarioTransicaoReforma.objects.create(
            nome='2026 Preço',
            fase=CalendarioTransicaoReforma.Fase.TESTE,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
            fator_pis_cofins=Decimal('100.0000'),
            fator_icms=Decimal('100.0000'),
            cbs_ativa=False,
            ibs_ativo=False,
            is_ativo=False,
        )
        CalendarioTransicaoReforma.objects.create(
            nome='2027 Preço',
            fase=CalendarioTransicaoReforma.Fase.TRANSICAO_FEDERAL,
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=date(2028, 12, 31),
            fator_pis_cofins=Decimal('0.0000'),
            fator_icms=Decimal('100.0000'),
            fator_cbs=Decimal('100.0000'),
            cbs_ativa=True,
            ibs_ativo=False,
            is_ativo=False,
        )
        AliquotaIbsCbsVigencia.objects.create(
            tributo=AliquotaIbsCbsVigencia.Tributo.CBS,
            esfera=AliquotaIbsCbsVigencia.Esfera.FEDERAL,
            aliquota=Decimal('8.8000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        cenario = CenarioFiscalSaida.objects.create(
            nome='Cenário Precificação',
            empresa=self.empresa_lr,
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
            nome='Venda SP->SP',
            uf_origem='SP',
            uf_destino='SP',
            cfop_venda='5102',
            aliquota_icms=Decimal('18.00'),
            aliquota_pis=Decimal('1.65'),
            aliquota_cofins=Decimal('7.60'),
        )

        comp = simular_comparativo_reforma_precificacao(
            preco_referencia=Decimal('1000.00'),
            custo_carregado=Decimal('600.00'),
            ncm='84818099',
            uf_origem='SP',
            uf_destino='SP',
            empresa_id=self.empresa_lr.pk,
            regime_emitente='lucro_real',
            datas_comparacao=[date(2026, 6, 1), date(2027, 6, 1)],
            comissao=Decimal('3.00'),
        )
        self.assertFalse(comp['formacao_preco_vigente_alterada'])
        self.assertEqual(comp['modo'], 'COMPARATIVO_MULTI_ANO')
        self.assertEqual(len(comp['cenarios']), 2)
        # 2026: ICMS 180 + PIS 16.50 + COFINS 76.00 = 272.50 indiretos + 30.00 comissão = 302.50 -> lucro 97.50
        self.assertEqual(comp['cenarios'][0]['carga_tributos_indiretos'], '272.50')
        self.assertEqual(comp['cenarios'][0]['lucro_estimado'], '97.50')
        # 2027: ICMS 180 + CBS 88.00 (sem dedução configurada) = 268.00 indiretos + 30.00 comissão = 298.00 -> lucro 102.00
        self.assertEqual(comp['cenarios'][1]['carga_tributos_indiretos'], '268.00')
        self.assertEqual(comp['cenarios'][1]['lucro_estimado'], '102.00')
