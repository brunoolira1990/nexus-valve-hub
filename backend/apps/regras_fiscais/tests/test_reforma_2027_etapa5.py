"""Testes automatizados da Etapa 5 — Hardening, Migração Idempotente, Comandos e Transição E2E 2026→2033."""

from __future__ import annotations

import json
import tempfile
from datetime import date, datetime
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.apuracao_fiscal.models import ApuracaoFiscal
from apps.apuracao_fiscal.services.fechamento import _persistir_reforma
from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Empresa
from apps.comercial.pricing import (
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
from apps.fiscal.reforma_tributaria.danfe import montar_secao_reforma_danfe
from apps.fiscal.reforma_tributaria.validacoes import reforma_deve_serializar_no_xml
from apps.fiscal.reforma_tributaria.xml import (
    extrair_resumo_reforma_xml,
    validar_reforma_serializada_em_xml,
)
from apps.fiscal.services.imposto_item_xml import extrair_tributos_item
from apps.regras_fiscais.entrada_fiscal import (
    ContextoFiscalEntrada,
    avaliar_reforma_item_entrada,
)
from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    CenarioFiscalEntrada,
    CenarioFiscalEntradaEscopo,
    CenarioFiscalSaida,
    CenarioFiscalSaidaEscopo,
    RegraFiscalEntrada,
    RegraFiscalSaida,
    RegraReformaTributaria,
)
from apps.regras_fiscais.reforma_2027_hardening import (
    carregar_parametros_reforma_json,
    migrar_regras_legadas_reforma,
    verificar_consistencia_reforma_2027,
)

RTC_HOMOLOG_SETTINGS = {
    'REFORMA_TRIBUTARIA_NFE_ENABLED': True,
    'REFORMA_TRIBUTARIA_NFE_MODO': 'homologacao',
    'REFORMA_TRIBUTARIA_NFE_AMBIENTE_HOMOLOGACAO': True,
    'REFORMA_TRIBUTARIA_NFE_INCLUIR_XML': True,
    'REFORMA_TRIBUTARIA_NFE_INCLUIR_DANFE': True,
    'REFORMA_TRIBUTARIA_NFE_PRODUCAO_BLOQUEADA': True,
}


def _payload_transicao_completo() -> dict:
    """Payload de teste fornecido externamente (simulando JSON do operador; nada fixo na produção)."""
    return {
        'csts': [
            {
                'codigo': '000',
                'descricao': 'Tributação integral (teste E2E)',
                'tributado_integralmente': True,
                'permite_reducao_aliquota': False,
                'exige_classificacao_tributaria': True,
                'vigencia_inicio': '2026-01-01',
                'fundamento_legal': 'Teste E2E Etapa 5',
            },
            {
                'codigo': '200',
                'descricao': 'Alíquota reduzida (teste E2E)',
                'permite_reducao_aliquota': True,
                'exige_classificacao_tributaria': True,
                'vigencia_inicio': '2026-01-01',
                'fundamento_legal': 'Teste E2E Etapa 5',
            },
        ],
        'classificacoes': [
            {
                'codigo': '000001',
                'cst_codigo': '000',
                'descricao': 'Tributação padrão (teste E2E)',
                'permite_aproveitamento_credito': True,
                'vigencia_inicio': '2026-01-01',
            },
            {
                'codigo': '200010',
                'cst_codigo': '200',
                'descricao': 'Redução parametrizada (teste E2E)',
                'percentual_reducao_cbs': '30.0000',
                'percentual_reducao_ibs': '30.0000',
                'permite_aproveitamento_credito': True,
                'vigencia_inicio': '2026-01-01',
            },
        ],
        'calendarios': [
            {
                'nome': '2026 — Regime Atual Preservado',
                'fase': 'TESTE',
                'vigencia_inicio': '2026-01-01',
                'vigencia_fim': '2026-12-31',
                'fator_pis_cofins': '100.0000',
                'fator_icms': '100.0000',
                'fator_ipi': '100.0000',
                'fator_cbs': '0.0000',
                'fator_ibs_uf': '0.0000',
                'fator_ibs_municipal': '0.0000',
                'cbs_ativa': False,
                'ibs_ativo': False,
                'is_ativo': False,
            },
            {
                'nome': '2027-2028 — Entrada CBS / Extinção PIS-COFINS',
                'fase': 'TRANSICAO_FEDERAL',
                'vigencia_inicio': '2027-01-01',
                'vigencia_fim': '2028-12-31',
                'fator_pis_cofins': '0.0000',
                'fator_icms': '100.0000',
                'fator_ipi': '100.0000',
                'fator_cbs': '100.0000',
                'fator_ibs_uf': '0.0000',
                'fator_ibs_municipal': '0.0000',
                'cbs_ativa': True,
                'ibs_ativo': False,
                'is_ativo': True,
            },
            {
                'nome': '2029-2032 — Transição Gradual ICMS → IBS',
                'fase': 'TRANSICAO_GRADUAL',
                'vigencia_inicio': '2029-01-01',
                'vigencia_fim': '2032-12-31',
                'fator_pis_cofins': '0.0000',
                'fator_icms': '90.0000',
                'fator_ipi': '100.0000',
                'fator_cbs': '100.0000',
                'fator_ibs_uf': '10.0000',
                'fator_ibs_municipal': '10.0000',
                'cbs_ativa': True,
                'ibs_ativo': True,
                'is_ativo': True,
            },
            {
                'nome': '2033+ — Regime Pleno IBS/CBS/IS',
                'fase': 'REGIME_PLENO',
                'vigencia_inicio': '2033-01-01',
                'vigencia_fim': None,
                'fator_pis_cofins': '0.0000',
                'fator_icms': '0.0000',
                'fator_ipi': '100.0000',
                'fator_cbs': '100.0000',
                'fator_ibs_uf': '100.0000',
                'fator_ibs_municipal': '100.0000',
                'cbs_ativa': True,
                'ibs_ativo': True,
                'is_ativo': True,
            },
        ],
        'aliquotas_ibs_cbs': [
            {
                'tributo': 'CBS',
                'aliquota': '8.8000',
                'vigencia_inicio': '2026-01-01',
            },
            {
                'tributo': 'IBS_UF',
                'uf': 'SP',
                'aliquota': '14.0000',
                'vigencia_inicio': '2026-01-01',
            },
            {
                'tributo': 'IBS_MUNICIPAL',
                'uf': 'SP',
                'codigo_municipio_ibge': '3550308',
                'nome_localidade': 'São Paulo',
                'aliquota': '3.0000',
                'vigencia_inicio': '2026-01-01',
            },
        ],
        'aliquotas_is': [
            {
                'descricao': 'IS Teste NCM 84818099',
                'tipo_escopo': 'NCM',
                'ncm': '84818099',
                'modalidade_calculo': 'AD_VALOREM',
                'aliquota_ad_valorem': '2.0000',
                'vigencia_inicio': '2027-01-01',
            },
        ],
        'aliquotas_icms_uf': [
            {
                'uf': 'SP',
                'alias': 'São Paulo',
                'aliquota_interna': '18.0000',
                'aliquota_interestadual': '12.0000',
                'aliquota_fcp': None,
                'usa_base_dupla': True,
                'vigencia_inicio': '2026-01-01',
            },
        ],
        'regras_reforma': [
            {
                'nome': 'Regra Saída Válvulas NCM 84818099',
                'codigo': 'RF-SAIDA-8481',
                'direcao': 'SAIDA',
                'tipo_escopo': 'NCM',
                'ncm': '84818099',
                'uf_origem': 'SP',
                'uf_destino': 'SP',
                'cst_codigo': '000',
                'classificacao_tributaria_codigo': '000001',
                'deduzir_icms_base': True,
                'deduzir_pis_base': True,
                'deduzir_cofins_base': True,
                'fonte_regra_base': 'lc214_teste',
                'prioridade': 10,
                'vigencia_inicio': '2026-01-01',
            },
        ],
    }


class Reforma2027HardeningEComandosTest(TestCase):
    """Testes de hardening transacional, verificador de consistência e comandos idempotentes."""

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username='admin_etapa5',
            email='admin_etapa5@example.com',
            password='pw',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def test_api_converte_integrity_error_em_http_400_sem_sujar_banco(self):
        payload = {
            'codigo': '000',
            'descricao': 'CST teste integrity',
            'tributado_integralmente': True,
            'vigencia_inicio': '2027-01-01',
            'ativo': True,
        }
        auditoria_antes = RegistroAuditoria.objects.count()
        with patch.object(
            CatalogoCstIbsCbs,
            'save',
            side_effect=IntegrityError('simulated concurrent unique violation'),
        ):
            resp = self.client.post('/api/reforma-cst-ibs-cbs/', payload, format='json')

        self.assertEqual(resp.status_code, 400)
        self.assertIn('detail', resp.data)
        self.assertEqual(CatalogoCstIbsCbs.objects.count(), 0)
        self.assertEqual(RegistroAuditoria.objects.count(), auditoria_antes)

    def test_api_bloqueia_sobreposicao_no_update_com_http_400(self):
        c1 = CatalogoCstIbsCbs.objects.create(
            codigo='000',
            descricao='Vigência 2027',
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=date(2027, 12, 31),
            ativo=True,
        )
        c2 = CatalogoCstIbsCbs.objects.create(
            codigo='000',
            descricao='Vigência 2028',
            vigencia_inicio=date(2028, 1, 1),
            vigencia_fim=date(2028, 12, 31),
            ativo=True,
        )
        resp = self.client.patch(
            f'/api/reforma-cst-ibs-cbs/{c2.pk}/',
            {'vigencia_inicio': '2027-06-01'},
            format='json',
        )
        self.assertEqual(resp.status_code, 400)
        c2.refresh_from_db()
        self.assertEqual(c2.vigencia_inicio, date(2028, 1, 1))
        self.assertEqual(c1.vigencia_fim, date(2027, 12, 31))

    def test_carregar_reforma_2027_dry_run_e_idempotencia(self):
        payload = _payload_transicao_completo()
        with tempfile.TemporaryDirectory() as tmpdir:
            arquivo = Path(tmpdir) / 'reforma_2027.json'
            arquivo.write_text(json.dumps(payload), encoding='utf-8')

            # 1) Dry-run valida tudo mas não persiste nada
            out_dry = StringIO()
            call_command(
                'carregar_reforma_2027',
                '--arquivo',
                str(arquivo),
                '--dry-run',
                '--json',
                stdout=out_dry,
            )
            res_dry = json.loads(out_dry.getvalue())
            self.assertTrue(res_dry['dry_run'])
            self.assertGreater(res_dry['totais']['criados'], 0)
            self.assertEqual(CatalogoCstIbsCbs.objects.count(), 0)
            self.assertEqual(CalendarioTransicaoReforma.objects.count(), 0)
            self.assertEqual(AliquotaIbsCbsVigencia.objects.count(), 0)

            # 2) Primeira execução real cria todos os registros e gera auditoria
            out_run1 = StringIO()
            call_command(
                'carregar_reforma_2027',
                '--arquivo',
                str(arquivo),
                '--json',
                stdout=out_run1,
            )
            res1 = json.loads(out_run1.getvalue())
            self.assertFalse(res1['dry_run'])
            self.assertEqual(res1['por_secao']['csts']['criados'], 2)
            self.assertEqual(res1['por_secao']['classificacoes']['criados'], 2)
            self.assertEqual(res1['por_secao']['calendarios']['criados'], 4)
            self.assertEqual(res1['por_secao']['aliquotas_ibs_cbs']['criados'], 3)
            self.assertEqual(res1['por_secao']['aliquotas_is']['criados'], 1)
            self.assertEqual(res1['por_secao']['regras_reforma']['criados'], 1)
            self.assertTrue(
                RegistroAuditoria.objects.filter(
                    app_label='regras_fiscais',
                    acao='carga_reforma_2027',
                ).exists()
            )

            # 3) Segunda execução idêntica é 100% idempotente
            out_run2 = StringIO()
            call_command(
                'carregar_reforma_2027',
                '--arquivo',
                str(arquivo),
                '--json',
                stdout=out_run2,
            )
            res2 = json.loads(out_run2.getvalue())
            self.assertEqual(res2['totais']['criados'], 0)
            self.assertEqual(res2['totais']['atualizados'], 0)
            self.assertEqual(res2['totais']['inalterados'], res1['totais']['criados'])

            # 4) Terceira execução alterando apenas 1 alíquota atualiza exatamente 1 registro
            payload['aliquotas_ibs_cbs'][0]['aliquota'] = '9.1000'
            arquivo.write_text(json.dumps(payload), encoding='utf-8')
            out_run3 = StringIO()
            call_command(
                'carregar_reforma_2027',
                '--arquivo',
                str(arquivo),
                '--json',
                stdout=out_run3,
            )
            res3 = json.loads(out_run3.getvalue())
            self.assertEqual(res3['totais']['criados'], 0)
            self.assertEqual(res3['totais']['atualizados'], 1)
            cbs = AliquotaIbsCbsVigencia.objects.get(tributo='CBS')
            self.assertEqual(cbs.aliquota, Decimal('9.1000'))

    def test_verificar_reforma_2027_detecta_inconsistencias_forcadas_e_lacunas(self):
        carregar_parametros_reforma_json(_payload_transicao_completo())

        # Base limpa passa no comando com --strict
        out_ok = StringIO()
        call_command(
            'verificar_reforma_2027',
            '--data',
            '2027-06-15',
            '--json',
            '--strict',
            stdout=out_ok,
        )
        rel_ok = json.loads(out_ok.getvalue())
        self.assertTrue(rel_ok['ok'])
        self.assertEqual(rel_ok['erros'], [])
        self.assertEqual(rel_ok['avisos'], [])

        # Força sobreposição via bulk_create (simulando carga SQL fora do clean)
        CatalogoCstIbsCbs.objects.bulk_create(
            [
                CatalogoCstIbsCbs(
                    codigo='000',
                    descricao='Duplicado forçado',
                    vigencia_inicio=date(2027, 1, 1),
                    vigencia_fim=date(2028, 12, 31),
                    ativo=True,
                ),
            ]
        )
        # Cria lacuna artificial no calendário (2027-01-01 encerra em 2027-06-30; próximo só 2029-01-01)
        CalendarioTransicaoReforma.objects.filter(vigencia_inicio=date(2027, 1, 1)).update(
            vigencia_fim=date(2027, 6, 30),
        )

        rel_bad = verificar_consistencia_reforma_2027(data_referencia=date(2028, 1, 15))
        self.assertFalse(rel_bad['ok'])
        cods_erro = {e['codigo'] for e in rel_bad['erros']}
        cods_aviso = {a['codigo'] for a in rel_bad['avisos']}
        self.assertIn('vigencia_sobreposta', cods_erro)
        self.assertIn('lacuna_calendario', cods_aviso)
        self.assertIn('sem_calendario_na_data', cods_aviso)

        with self.assertRaises(CommandError):
            call_command('verificar_reforma_2027', '--data', '2028-01-15', stdout=StringIO())

    def test_migrar_reforma_legada_dry_run_idempotencia_e_pendencia_sem_cst(self):
        carregar_parametros_reforma_json(_payload_transicao_completo())

        cen_s = CenarioFiscalSaida.objects.create(nome='Cenário Legado Saída', ativo=True, padrao=True)
        esc_s = CenarioFiscalSaidaEscopo.objects.create(
            cenario=cen_s,
            tipo_escopo='NCM',
            ncm='84818099',
        )
        rs_ok = RegraFiscalSaida.objects.create(
            cenario=cen_s,
            escopo=esc_s,
            nome='Saída legada CST 200',
            uf_origem='SP',
            uf_destino='RJ',
            reforma_tributaria={
                'cst_ibs_cbs': '200',
                'classificacao_tributaria': '200010',
                'aliquota_cbs': '8,8',
                'reducao_cbs': '30',
                'deduzir_icms_base_ibs_cbs': True,
            },
        )
        rs_pendente = RegraFiscalSaida.objects.create(
            cenario=cen_s,
            escopo=esc_s,
            nome='Saída legada CST não catalogado',
            uf_origem='SP',
            uf_destino='MG',
            reforma_tributaria={'cst_ibs_cbs': '999'},
        )

        cen_e = CenarioFiscalEntrada.objects.create(nome='Cenário Legado Entrada', ativo=True, padrao=True)
        esc_e = CenarioFiscalEntradaEscopo.objects.create(
            cenario=cen_e,
            tipo_escopo='NCM',
            ncm='84818099',
        )
        re_ok = RegraFiscalEntrada.objects.create(
            cenario=cen_e,
            escopo=esc_e,
            nome='Entrada legada CST 000',
            uf_origem='SP',
            uf_destino='SP',
            reforma_tributaria={
                'cst_ibs_cbs': '000',
                'classificacao_tributaria': '000001',
            },
        )

        # 1) Dry-run não cria registros
        antes = RegraReformaTributaria.objects.count()
        out_dry = StringIO()
        call_command(
            'migrar_reforma_legada',
            '--vigencia-inicio',
            '2027-01-01',
            '--dry-run',
            '--json',
            stdout=out_dry,
        )
        res_dry = json.loads(out_dry.getvalue())
        self.assertTrue(res_dry['dry_run'])
        self.assertEqual(res_dry['totais']['migradas'], 2)
        self.assertEqual(res_dry['totais']['pendentes'], 1)
        self.assertEqual(RegraReformaTributaria.objects.count(), antes)

        # 2) Execução real migra 2 e lista 1 pendente sem criar CST fictício
        out_real = StringIO()
        call_command(
            'migrar_reforma_legada',
            '--vigencia-inicio',
            '2027-01-01',
            '--json',
            stdout=out_real,
        )
        res_real = json.loads(out_real.getvalue())
        self.assertEqual(res_real['totais']['migradas'], 2)
        self.assertEqual(res_real['totais']['pendentes'], 1)
        self.assertEqual(res_real['pendentes'][0]['regra_legada_id'], rs_pendente.pk)
        self.assertFalse(CatalogoCstIbsCbs.objects.filter(codigo='999').exists())

        migrada_s = RegraReformaTributaria.objects.get(regra_saida=rs_ok)
        self.assertEqual(migrada_s.cst.codigo, '200')
        self.assertEqual(migrada_s.classificacao_tributaria.codigo, '200010')
        self.assertEqual(migrada_s.aliquota_cbs_override, Decimal('8.8'))
        self.assertTrue(migrada_s.deduzir_icms_base)

        migrada_e = RegraReformaTributaria.objects.get(regra_entrada=re_ok)
        self.assertEqual(migrada_e.direcao, RegraReformaTributaria.Direcao.ENTRADA)

        # 3) Reexecução é 100% idempotente
        res_repeat = migrar_regras_legadas_reforma(vigencia_inicio=date(2027, 1, 1))
        self.assertEqual(res_repeat['totais']['migradas'], 0)
        self.assertEqual(res_repeat['totais']['ja_migradas'], 2)
        self.assertEqual(res_repeat['totais']['pendentes'], 1)


class Reforma2027TransicaoE2ETest(TestCase):
    """Teste E2E completo da transição 2026 → 2027 → 2029 → 2033 em toda a cadeia ERP."""

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username='admin_e2e_reforma',
            email='admin_e2e_reforma@example.com',
            password='pw',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

        self.empresa = Empresa.objects.create(
            razao_social='Nexus E2E Reforma Ltda',
            cnpj='12.345.678/0001-95',
            regime_tributario='lucro_real',
            uf='SP',
        )
        # Cenário tradicional 2026 (ICMS 18%, PIS 1.65%, COFINS 7.60%)
        cen = CenarioFiscalSaida.objects.create(
            nome='Cenário Saída SP E2E',
            empresa=self.empresa,
            ativo=True,
            padrao=True,
        )
        esc = CenarioFiscalSaidaEscopo.objects.create(
            cenario=cen,
            tipo_escopo='NCM',
            ncm='84818099',
        )
        RegraFiscalSaida.objects.create(
            cenario=cen,
            escopo=esc,
            nome='Venda SP E2E',
            uf_origem='SP',
            uf_destino='SP',
            cfop_venda='5102',
            cst_icms='00',
            aliquota_icms=Decimal('18.0000'),
            cst_pis='01',
            aliquota_pis=Decimal('1.6500'),
            deduzir_icms_base_pis=True,
            cst_cofins='01',
            aliquota_cofins=Decimal('7.6000'),
            deduzir_icms_base_cofins=True,
            ativo=True,
            prioridade=10,
        )

        # Carrega toda a parametrização 2026→2033 via utilitário idempotente
        carregar_parametros_reforma_json(_payload_transicao_completo())

    def test_fluxo_completo_e2e_2026_2027_2029_2033(self):
        # 1) Verificação de consistência 100% limpa antes de operar
        rel = verificar_consistencia_reforma_2027(data_referencia=date(2029, 6, 15))
        self.assertTrue(rel['ok'], f'Erros inesperados: {rel["erros"]}')
        self.assertEqual(rel['avisos'], [])

        # 2) Simulação Multi-Ano via API (2026 → 2027 → 2029 → 2033)
        resp = self.client.post(
            '/api/regras-fiscais/simular/',
            {
                'empresa_id': self.empresa.pk,
                'direcao': 'SAIDA',
                'uf_origem': 'SP',
                'uf_destino': 'SP',
                'municipio_destino_ibge': '3550308',
                'regime_emitente': 'lucro_real',
                'datas_comparacao': ['2026-06-15', '2027-06-15', '2029-06-15', '2033-06-15'],
                'itens': [
                    {
                        'referencia': 'VALV-E2E',
                        'ncm': '84818099',
                        'quantidade': '2',
                        'valor_produtos': '1000.00',
                    },
                ],
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['modo'], 'COMPARATIVO_MULTI_ANO')
        por_data = {s['data_operacao']: s for s in resp.data['resultados_por_data']}

        s2026 = por_data['2026-06-15']
        s2027 = por_data['2027-06-15']
        s2029 = por_data['2029-06-15']
        s2033 = por_data['2033-06-15']

        t2026 = s2026['totais_operacao']['por_tributo']
        t2027 = s2027['totais_operacao']['por_tributo']
        t2029 = s2029['totais_operacao']['por_tributo']
        t2033 = s2033['totais_operacao']['por_tributo']

        # 2026: 100% regime atual, zero Reforma
        self.assertEqual(Decimal(s2026['totais_operacao']['total_tributos_reforma_efetivo']), Decimal('0.00'))
        self.assertGreater(Decimal(t2026.get('ICMS', '0')), Decimal('0.00'))
        self.assertGreater(Decimal(t2026.get('PIS', '0')), Decimal('0.00'))

        # 2027: PIS/COFINS zerados, CBS ativa, ICMS preservado, IS ativo
        self.assertEqual(Decimal(t2027.get('PIS', '0')), Decimal('0.00'))
        self.assertEqual(Decimal(t2027.get('COFINS', '0')), Decimal('0.00'))
        self.assertGreater(Decimal(t2027.get('CBS', '0')), Decimal('0.00'))
        self.assertEqual(Decimal(t2027.get('IBS_UF', '0')), Decimal('0.00'))
        self.assertEqual(Decimal(t2027.get('IBS_MUNICIPAL', '0')), Decimal('0.00'))
        self.assertGreater(Decimal(t2027.get('IS', '0')), Decimal('0.00'))
        self.assertEqual(Decimal(t2027['ICMS']), Decimal(t2026['ICMS']))

        # 2029: ICMS reduzido a 90%, IBS gradual (10%), CBS plena (100%)
        self.assertLess(Decimal(t2029['ICMS']), Decimal(t2026['ICMS']))
        self.assertGreater(Decimal(t2029['IBS_UF']), Decimal('0.00'))
        self.assertGreater(Decimal(t2029['IBS_MUNICIPAL']), Decimal('0.00'))

        # 2033: Regime pleno (ICMS=0, PIS/COFINS=0, CBS e IBS plenos)
        self.assertEqual(Decimal(t2033.get('ICMS', '0')), Decimal('0.00'))
        self.assertEqual(Decimal(t2033.get('PIS', '0')), Decimal('0.00'))
        self.assertEqual(Decimal(t2033.get('COFINS', '0')), Decimal('0.00'))
        ibs_2029 = Decimal(t2029['IBS_UF']) + Decimal(t2029['IBS_MUNICIPAL'])
        ibs_2033 = Decimal(t2033['IBS_UF']) + Decimal(t2033['IBS_MUNICIPAL'])
        self.assertGreater(ibs_2033, ibs_2029)

        # 3) Proteção de 2026: por padrão XML Reforma está desabilitado
        self.assertFalse(
            reforma_deve_serializar_no_xml(
                contexto={
                    'empresa_id': self.empresa.pk,
                    'ambiente': 'PRODUCAO',
                    'data_operacao': date(2026, 6, 15),
                },
            )
        )

        # 4) Emissão XML + DANFE NT 2025.002-RTC em Homologação a partir do resultado de 2029
        mem_2029 = {m['tributo']: m for m in s2029['itens'][0]['memoria_calculo']}
        m_cbs = mem_2029['CBS']
        m_ibs_uf = mem_2029['IBS_UF']
        m_ibs_mun = mem_2029['IBS_MUNICIPAL']
        m_is = mem_2029['IS']
        ibs_total_str = str(
            (Decimal(m_ibs_uf['valor_tributo']) + Decimal(m_ibs_mun['valor_tributo'])).quantize(
                Decimal('0.01')
            )
        )
        cbs_val_str = str(Decimal(m_cbs['valor_tributo']).quantize(Decimal('0.01')))
        linha_xml = {
            'n_item': 1,
            'item_id': 1,
            'c_prod': 'VALV-E2E',
            'x_prod': 'Válvula Industrial E2E',
            'ncm': '84818099',
            'cfop': '5102',
            'u_com': 'UN',
            'q_com': '2.0000',
            'v_un_com': '500.0000',
            'v_prod': '1000.00',
            'snapshot_fiscal': {
                'ncm': '84818099',
                'cfop': '5102',
                'icms': {
                    'cst': '00',
                    'orig': '0',
                    'base': '1000.00',
                    'aliquota': '16.20',
                    'valor': t2029['ICMS'],
                },
                'pis': {'cst': '08', 'base': '0.00', 'aliquota': '0.00', 'valor': '0.00'},
                'cofins': {'cst': '08', 'base': '0.00', 'aliquota': '0.00', 'valor': '0.00'},
                'reforma_tributaria': {
                    'cst_ibs_cbs': m_cbs['cst'],
                    'classificacao_tributaria': m_cbs['classificacao_tributaria'],
                    'base_cbs': m_cbs['base_calculo'],
                    'base_ibs': m_ibs_uf['base_calculo'],
                    'aliquota_cbs': m_cbs['aliquota_efetiva'],
                    'aliquota_ibs_estadual': m_ibs_uf['aliquota_efetiva'],
                    'aliquota_ibs_municipal': m_ibs_mun['aliquota_efetiva'],
                    'valor_cbs': cbs_val_str,
                    'valor_ibs_estadual': m_ibs_uf['valor_tributo'],
                    'valor_ibs_municipal': m_ibs_mun['valor_tributo'],
                    'valor_ibs': ibs_total_str,
                    'valor_total_ibs_cbs': str(
                        (Decimal(cbs_val_str) + Decimal(ibs_total_str)).quantize(Decimal('0.01'))
                    ),
                    'cst_is': '000',
                    'classificacao_tributaria_is': '000001',
                    'base_is': m_is['base_calculo'],
                    'aliquota_is': m_is['aliquota_efetiva'],
                    'valor_is': m_is['valor_tributo'],
                },
            },
        }
        dados_nfe = {
            'nfe_saida_id': 9505,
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
                'dh_emi': '2029-06-15T10:00:00-03:00',
            },
            'emitente': {
                'cnpj': '12345678000199',
                'x_nome': 'NEXUS E2E REFORMA LTDA',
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
                'logradouro': 'Rua Industrial',
                'numero': '200',
                'bairro': 'Centro',
                'codigo_municipio': '3550308',
                'cidade': 'Sao Paulo',
                'uf': 'SP',
                'cep': '01002000',
            },
            'itens': [linha_xml],
            'totais': {
                'v_prod': '1000.00',
                'v_nf': '1000.00',
                'v_icms': t2029['ICMS'],
                'v_bc': '1000.00',
            },
            'transporte': {'mod_frete': '9'},
            'pagamentos': [{'t_pag': '15', 'v_pag': '1000.00'}],
        }

        with override_settings(**RTC_HOMOLOG_SETTINGS):
            tnfe = montar_tnfe_oficial(dados_nfe)
            xml_str = serializar_tnfe(tnfe)
            self.assertIn('IBSCBS', xml_str)
            self.assertIn('IBSCBSTot', xml_str)
            self.assertIn('ISTot', xml_str)
            validacoes = validar_reforma_serializada_em_xml(xml_str, itens=[linha_xml])
            self.assertEqual(len(validacoes), 1)
            self.assertEqual(validacoes[0]['codigo'], 'REFORMA_XML_OK')
            resumo_xml = extrair_resumo_reforma_xml(xml_str)
            self.assertAlmostEqual(resumo_xml['valor_cbs'], float(cbs_val_str), places=2)
            secao_danfe = montar_secao_reforma_danfe(
                dados_nfe,
                contexto={
                    'ambiente': 'HOMOLOGACAO',
                    'data_operacao': date(2029, 6, 15),
                },
            )
            self.assertIn('REFORMA TRIBUTÁRIA (NT 2025.002-RTC)', secao_danfe)
            self.assertIn('CBS:', secao_danfe)
            self.assertIn('IS:', secao_danfe)

        # 5) Conferência de Entrada (crédito estimado de IBS/CBS de NF-e de fornecedor)
        imposto_forn = {
            'IBSCBS': {
                'CST': '000',
                'cClassTrib': '000001',
                'gIBSCBS': {
                    'vBC': m_cbs['base_calculo'],
                    'gCBS': {'pCBS': m_cbs['aliquota_efetiva'], 'vCBS': cbs_val_str},
                    'gIBSUF': {
                        'pIBSUF': m_ibs_uf['aliquota_efetiva'],
                        'vIBSUF': m_ibs_uf['valor_tributo'],
                    },
                    'gIBSMun': {
                        'pIBSMun': m_ibs_mun['aliquota_efetiva'],
                        'vIBSMun': m_ibs_mun['valor_tributo'],
                    },
                },
            },
            'IS': {
                'CSTIS': '000',
                'cClassTribIS': '000001',
                'vBCIS': m_is['base_calculo'],
                'pIS': m_is['aliquota_efetiva'],
                'vIS': m_is['valor_tributo'],
            },
        }
        prod_forn = {'NCM': '84818099', 'CFOP': '1102', 'vProd': '1000.00'}
        trib = extrair_tributos_item(prod_forn, imposto_forn)
        nf_hist = NFeEntradaHistoricaImportada.objects.create(
            chave_acesso='5' * 44,
            numero='5555',
            serie='1',
            dh_emissao=timezone.make_aware(datetime(2029, 6, 15, 11, 0)),
            empresa_destinataria=self.empresa,
            valor_produtos=Decimal('1000.00'),
            valor_total_nf=Decimal('1000.00'),
        )
        item_hist = ItemNFeEntradaHistoricaImportada.objects.create(
            nf=nf_hist,
            n_item=1,
            prod_json=prod_forn,
            imposto_json=imposto_forn,
        )
        conf = NFeEntradaConferencia.objects.create(nf_entrada_historica=nf_hist)
        item_conf = ItemNFeEntradaConferencia.objects.create(
            conferencia=conf,
            item_nfe_historico=item_hist,
            quantidade_nf=Decimal('2'),
        )
        av_ent = avaliar_reforma_item_entrada(
            item_conf,
            ContextoFiscalEntrada(uf_origem='SP', uf_destino='SP', empresa_id=self.empresa.pk),
            trib=trib,
        )
        self.assertEqual(Decimal(av_ent['credito_estimado']['cbs']), Decimal(cbs_val_str))
        self.assertEqual(Decimal(av_ent['credito_estimado']['ibs']), Decimal(ibs_total_str))

        # 6) Fechamento em ApuracaoReforma (débito saída 2029 - crédito entrada 50% = saldo 50%)
        apuracao = ApuracaoFiscal.objects.create(
            empresa=self.empresa,
            data_inicio=date(2029, 6, 1),
            data_fim=date(2029, 6, 30),
        )
        cbs_deb = Decimal(cbs_val_str)
        ibs_uf_deb = Decimal(m_ibs_uf['valor_tributo'])
        ibs_mun_deb = Decimal(m_ibs_mun['valor_tributo'])
        is_deb = Decimal(m_is['valor_tributo'])
        cbs_cred = (cbs_deb / Decimal('2')).quantize(Decimal('0.01'))
        ibs_cred = ((ibs_uf_deb + ibs_mun_deb) / Decimal('2')).quantize(Decimal('0.01'))

        ap_ref = _persistir_reforma(
            apuracao,
            {
                'reforma_tributaria': {
                    'valor_cbs': float(cbs_deb),
                    'valor_ibs_total': float(ibs_uf_deb + ibs_mun_deb),
                    'valor_is': float(is_deb),
                    'por_documento': {
                        'saida': {
                            'valor_cbs': float(cbs_deb),
                            'valor_ibs_uf': float(ibs_uf_deb),
                            'valor_ibs_municipio': float(ibs_mun_deb),
                            'valor_ibs_total': float(ibs_uf_deb + ibs_mun_deb),
                            'valor_is': float(is_deb),
                        },
                        'entrada': {
                            'valor_cbs': float(cbs_cred),
                            'valor_ibs_total': float(ibs_cred),
                            'valor_is': 0.0,
                        },
                        'cte': {},
                    },
                },
            },
        )
        self.assertEqual(ap_ref.cbs_saldo, cbs_deb - cbs_cred)
        self.assertEqual(ap_ref.ibs_saldo, (ibs_uf_deb + ibs_mun_deb) - ibs_cred)
        self.assertEqual(ap_ref.is_saldo, is_deb)

        # 7) Precificação comercial: regra vigente 2026 intocada + comparativo opt-in 2026→2033
        self.assertEqual(compute_preco_base(Decimal('600.00')), Decimal('1000.00'))
        comp = simular_comparativo_reforma_precificacao(
            preco_referencia=Decimal('1000.00'),
            custo_carregado=Decimal('600.00'),
            ncm='84818099',
            uf_origem='SP',
            uf_destino='SP',
            municipio_destino_ibge='3550308',
            empresa_id=self.empresa.pk,
            regime_emitente='lucro_real',
            datas_comparacao=[date(2026, 6, 15), date(2027, 6, 15), date(2033, 6, 15)],
        )
        self.assertFalse(comp['formacao_preco_vigente_alterada'])
        self.assertEqual(len(comp['cenarios']), 3)
        self.assertEqual(comp['cenarios'][0]['data_operacao'], '2026-06-15')
        self.assertEqual(comp['cenarios'][2]['data_operacao'], '2033-06-15')
