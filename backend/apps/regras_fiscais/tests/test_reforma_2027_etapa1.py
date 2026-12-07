"""Testes automatizados da Etapa 1 — Reforma Tributária 2027+ (vigências, catálogos, alíquotas, API e auditoria)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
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
from apps.regras_fiscais.reforma_2027_service import (
    resolver_aliquota_icms_uf_vigente,
    resolver_aliquota_is_vigente,
    resolver_aliquotas_ibs_cbs_vigentes,
    resolver_calendario_transicao_vigente,
    resolver_classificacao_tributaria_vigente,
    resolver_cst_ibs_cbs_vigente,
    resolver_regra_reforma_vigente,
)


class Reforma2027Etapa1MigrationReversibilityTests(TransactionTestCase):
    """Valida reversibilidade real da migration 0020 -> 0019 -> 0020 no banco de testes isolado."""

    NOVAS_TABELAS = {
        'regras_fiscais_catalogocstibscbs',
        'regras_fiscais_catalogoclassificacaotributaria',
        'regras_fiscais_calendariotransicaoreforma',
        'regras_fiscais_aliquotaibscbsvigencia',
        'regras_fiscais_aliquotaimpostoseletivovigencia',
        'regras_fiscais_regrareformatributaria',
    }

    def test_reversibilidade_migration_0020_para_0019_e_retorno_0020(self):
        # Garante no máximo uma linha por UF antes de reverter (0019 exige uf UNIQUE)
        ufs_vistas: set[str] = set()
        for row in AliquotaIcmsUF.objects.order_by('id'):
            if row.uf in ufs_vistas:
                row.delete()
            else:
                ufs_vistas.add(row.uf)

        executor = MigrationExecutor(connection)
        tabelas_antes = set(connection.introspection.table_names())
        self.assertTrue(self.NOVAS_TABELAS.issubset(tabelas_antes))

        # Reverte 0020 -> 0019
        executor.migrate([('regras_fiscais', '0019_aliquotaicmsuf_base_dupla')])
        executor.loader.build_graph()
        tabelas_pos_rollback = set(connection.introspection.table_names())
        self.assertTrue(self.NOVAS_TABELAS.isdisjoint(tabelas_pos_rollback))

        # Reaplica 0019 -> 0020
        executor = MigrationExecutor(connection)
        executor.migrate([('regras_fiscais', '0020_aliquotaibscbsvigencia_and_more')])
        executor.loader.build_graph()
        tabelas_pos_reapply = set(connection.introspection.table_names())
        self.assertTrue(self.NOVAS_TABELAS.issubset(tabelas_pos_reapply))


class VigenciaModelosLegadosEAliquotaIcmsUFTests(TestCase):
    def test_vigencia_ordem_e_sobreposicao_cenario_e_regra_saida(self):
        c1 = CenarioFiscalSaida(
            nome='Cenário Saída 2026',
            regime_tributario='lucro_real',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        c1.full_clean()
        c1.save()

        # Fim anterior ao início deve falhar em clean() e no CheckConstraint do banco
        c_invalido = CenarioFiscalSaida(
            nome='Cenário Inválido',
            regime_tributario='lucro_real',
            vigencia_inicio=date(2027, 6, 1),
            vigencia_fim=date(2027, 5, 31),
        )
        with self.assertRaises(ValidationError):
            c_invalido.full_clean()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                c_invalido.save()

        # Sobreposição de cenário padrão ativo no mesmo regime deve falhar
        c_sobreposto = CenarioFiscalSaida(
            nome='Cenário Sobreposto',
            regime_tributario='lucro_real',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2026, 7, 1),
            vigencia_fim=date(2027, 6, 30),
        )
        with self.assertRaises(ValidationError):
            c_sobreposto.full_clean()

        # Vigência contígua (2027+) deve passar
        c2 = CenarioFiscalSaida(
            nome='Cenário Saída 2027+',
            regime_tributario='lucro_real',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=None,
        )
        c2.full_clean()
        c2.save()

        escopo = CenarioFiscalSaidaEscopo.objects.create(
            cenario=c1,
            tipo_escopo=CenarioFiscalSaidaEscopo.TipoEscopo.GERAL,
        )
        r_2026 = RegraFiscalSaida(
            cenario=c1,
            escopo=escopo,
            nome='SP->RJ 2026',
            uf_origem='SP',
            uf_destino='RJ',
            cfop_venda='6102',
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        r_2026.full_clean()
        r_2026.save()

        r_conflito = RegraFiscalSaida(
            cenario=c1,
            escopo=escopo,
            nome='SP->RJ conflito',
            uf_origem='SP',
            uf_destino='RJ',
            cfop_venda='6102',
            vigencia_inicio=date(2026, 12, 31),
            vigencia_fim=date(2027, 12, 31),
        )
        with self.assertRaises(ValidationError):
            r_conflito.full_clean()

        r_2027 = RegraFiscalSaida(
            cenario=c1,
            escopo=escopo,
            nome='SP->RJ 2027+',
            uf_origem='SP',
            uf_destino='RJ',
            cfop_venda='6102',
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=None,
        )
        r_2027.full_clean()
        r_2027.save()

        # Regra legada sem datas continua 100% compatível
        r_legada = RegraFiscalSaida(
            cenario=c1,
            escopo=escopo,
            nome='SP->MG legada',
            uf_origem='SP',
            uf_destino='MG',
            cfop_venda='6102',
        )
        r_legada.full_clean()
        r_legada.save()

    def test_vigencia_cenario_e_regra_entrada(self):
        ce = CenarioFiscalEntrada(
            nome='Entrada 2026',
            regime_tributario='lucro_presumido',
            ativo=True,
            padrao=True,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        ce.full_clean()
        ce.save()

        re_2026 = RegraFiscalEntrada(
            cenario=ce,
            nome='Compra SP 2026',
            cfop='5102',
            cfop_origem='5102',
            cfop_entrada='1102',
            uf_origem='SP',
            uf_destino='SP',
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
        )
        re_2026.full_clean()
        re_2026.save()

        re_conflito = RegraFiscalEntrada(
            cenario=ce,
            nome='Compra SP conflito',
            cfop='5102',
            cfop_origem='5102',
            cfop_entrada='1102',
            uf_origem='SP',
            uf_destino='SP',
            vigencia_inicio=date(2026, 6, 1),
            vigencia_fim=date(2026, 8, 1),
        )
        with self.assertRaises(ValidationError):
            re_conflito.full_clean()

        re_2027 = RegraFiscalEntrada(
            cenario=ce,
            nome='Compra SP 2027+',
            cfop='5102',
            cfop_origem='5102',
            cfop_entrada='1102',
            uf_origem='SP',
            uf_destino='SP',
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=None,
        )
        re_2027.full_clean()
        re_2027.save()

    def test_aliquota_icms_uf_multiplas_vigencias_e_resolucao_por_data(self):
        # Remove seed prévia de SC para controlar o cenário do teste de ponta a ponta
        AliquotaIcmsUF.objects.filter(uf='SC').delete()

        base = AliquotaIcmsUF(
            uf='SC',
            aliquota_interna=Decimal('17.00'),
            aliquota_interestadual=Decimal('12.00'),
            aliquota_fcp=Decimal('0.00'),
            vigencia_inicio=None,
            vigencia_fim=None,
            ativo=True,
        )
        base.full_clean()
        base.save()

        vig_2026 = AliquotaIcmsUF(
            uf='SC',
            aliquota_interna=Decimal('18.00'),
            aliquota_interestadual=Decimal('12.00'),
            aliquota_fcp=Decimal('0.00'),
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
            ativo=True,
        )
        vig_2026.full_clean()
        vig_2026.save()

        vig_2027 = AliquotaIcmsUF(
            uf='SC',
            aliquota_interna=Decimal('19.50'),
            aliquota_interestadual=Decimal('12.00'),
            aliquota_fcp=Decimal('1.00'),
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=None,
            ativo=True,
        )
        vig_2027.full_clean()
        vig_2027.save()

        # Segunda linha base ativa sem vigência inicial para mesma UF deve ser bloqueada
        base_duplicada = AliquotaIcmsUF(
            uf='SC',
            aliquota_interna=Decimal('17.50'),
            aliquota_interestadual=Decimal('12.00'),
            vigencia_inicio=None,
            ativo=True,
        )
        with self.assertRaises(ValidationError):
            base_duplicada.full_clean()

        # Sobreposição de faixas datadas ativas deve ser bloqueada
        sobreposta = AliquotaIcmsUF(
            uf='SC',
            aliquota_interna=Decimal('20.00'),
            aliquota_interestadual=Decimal('12.00'),
            vigencia_inicio=date(2026, 6, 1),
            vigencia_fim=date(2027, 2, 1),
            ativo=True,
        )
        with self.assertRaises(ValidationError):
            sobreposta.full_clean()

        # Resolução por data de referência
        self.assertEqual(
            resolver_aliquota_icms_uf_vigente('SC', date(2025, 11, 10)).aliquota_interna,
            Decimal('17.00'),
        )
        self.assertEqual(
            resolver_aliquota_icms_uf_vigente('SC', date(2026, 6, 15)).aliquota_interna,
            Decimal('18.00'),
        )
        self.assertEqual(
            resolver_aliquota_icms_uf_vigente('SC', date(2027, 3, 20)).aliquota_interna,
            Decimal('19.50'),
        )


class CatalogosCalendarioAliquotasERegraReformaTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='EMPRESA REFORMA LTDA',
            cnpj='12.345.678/0001-99',
            uf='SP',
            regime_tributario='lucro_real',
        )
        self.produto = Produto.objects.create(
            codigo_completo='VALV-REF-001',
            descricao='Válvula Industrial Teste Reforma',
            ncm='84818099',
        )

    def test_catalogos_cst_e_cclasstrib_validacoes_e_resolucao(self):
        cst_tributado = CatalogoCstIbsCbs(
            codigo='000',
            descricao='Tributação integral',
            tributado_integralmente=True,
            permite_reducao_aliquota=False,
            permite_diferimento=False,
            permite_credito_presumido=False,
            exige_classificacao_tributaria=True,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2028, 12, 31),
        )
        cst_tributado.full_clean()
        cst_tributado.save()

        # cClassTrib com redução vinculada a CST que não permite redução deve falhar
        cclass_invalida = CatalogoClassificacaoTributaria(
            cst=cst_tributado,
            codigo='000001',
            descricao='Tentativa redução em CST integral',
            percentual_reducao_cbs=Decimal('30.0000'),
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2028, 12, 31),
        )
        with self.assertRaises(ValidationError):
            cclass_invalida.full_clean()

        # cClassTrib com vigência fora da vigência do CST deve falhar
        cclass_fora_vig = CatalogoClassificacaoTributaria(
            cst=cst_tributado,
            codigo='000002',
            descricao='Fora da janela do CST',
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2029, 12, 31),
        )
        with self.assertRaises(ValidationError):
            cclass_fora_vig.full_clean()

        cclass_ok = CatalogoClassificacaoTributaria(
            cst=cst_tributado,
            codigo='000001',
            descricao='Tributação integral padrão',
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2028, 12, 31),
        )
        cclass_ok.full_clean()
        cclass_ok.save()

        self.assertEqual(
            resolver_cst_ibs_cbs_vigente('000', date(2027, 5, 1)).pk,
            cst_tributado.pk,
        )
        self.assertIsNone(resolver_cst_ibs_cbs_vigente('000', date(2029, 1, 1)))
        self.assertEqual(
            resolver_classificacao_tributaria_vigente('000001', date(2027, 5, 1)).pk,
            cclass_ok.pk,
        )

    def test_calendario_transicao_nacional_e_override_empresa(self):
        cal_2026 = CalendarioTransicaoReforma(
            empresa=None,
            nome='Transição Nacional 2026',
            fase=CalendarioTransicaoReforma.Fase.TESTE,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=date(2026, 12, 31),
            fator_pis_cofins=Decimal('100.0000'),
            fator_icms=Decimal('100.0000'),
            fator_cbs=Decimal('100.0000'),
            fator_ibs_uf=Decimal('100.0000'),
            cbs_ativa=True,
            ibs_ativo=True,
            compensavel_com_tributos_atuais=True,
        )
        cal_2026.full_clean()
        cal_2026.save()

        cal_2027 = CalendarioTransicaoReforma(
            empresa=None,
            nome='Transição Nacional 2027',
            fase=CalendarioTransicaoReforma.Fase.TRANSICAO_FEDERAL,
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=date(2028, 12, 31),
            fator_pis_cofins=Decimal('0.0000'),
            fator_icms=Decimal('100.0000'),
            fator_cbs=Decimal('100.0000'),
            cbs_ativa=True,
            ibs_ativo=True,
            is_ativo=True,
        )
        cal_2027.full_clean()
        cal_2027.save()

        # Override específico da empresa em 2027
        cal_emp = CalendarioTransicaoReforma(
            empresa=self.empresa,
            nome='Override Empresa 2027',
            fase=CalendarioTransicaoReforma.Fase.PERSONALIZADA,
            vigencia_inicio=date(2027, 1, 1),
            vigencia_fim=date(2027, 12, 31),
            fator_cbs=Decimal('50.0000'),
            cbs_ativa=True,
        )
        cal_emp.full_clean()
        cal_emp.save()

        # Sobreposição no mesmo escopo nacional deve falhar
        cal_conflito = CalendarioTransicaoReforma(
            empresa=None,
            nome='Conflito 2027',
            vigencia_inicio=date(2027, 6, 1),
            vigencia_fim=date(2027, 12, 31),
        )
        with self.assertRaises(ValidationError):
            cal_conflito.full_clean()

        self.assertEqual(
            resolver_calendario_transicao_vigente(date(2026, 6, 1), empresa_id=self.empresa.pk).pk,
            cal_2026.pk,
        )
        self.assertEqual(
            resolver_calendario_transicao_vigente(date(2027, 6, 1), empresa_id=self.empresa.pk).pk,
            cal_emp.pk,
        )
        self.assertEqual(
            resolver_calendario_transicao_vigente(date(2027, 6, 1), empresa_id=None).pk,
            cal_2027.pk,
        )

    def test_aliquotas_ibs_cbs_is_e_resolucao_regra_reforma_com_fallback_legado(self):
        # Validações de esfera/localidade
        cbs_errada = AliquotaIbsCbsVigencia(
            tributo=AliquotaIbsCbsVigencia.Tributo.CBS,
            uf='SP',
            aliquota=Decimal('8.5000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        with self.assertRaises(ValidationError):
            cbs_errada.full_clean()

        ibs_mun_errado = AliquotaIbsCbsVigencia(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_MUNICIPAL,
            uf='SP',
            codigo_municipio_ibge='3550',
            aliquota=Decimal('2.1000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        with self.assertRaises(ValidationError):
            ibs_mun_errado.full_clean()

        # Alíquotas válidas para 2027
        cbs_2027 = AliquotaIbsCbsVigencia(
            tributo=AliquotaIbsCbsVigencia.Tributo.CBS,
            aliquota=Decimal('8.8000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        cbs_2027.full_clean()
        cbs_2027.save()

        ibs_sp_2027 = AliquotaIbsCbsVigencia(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_UF,
            uf='SP',
            aliquota=Decimal('15.2000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        ibs_sp_2027.full_clean()
        ibs_sp_2027.save()

        ibs_sp_cap_2027 = AliquotaIbsCbsVigencia(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_MUNICIPAL,
            uf='SP',
            codigo_municipio_ibge='3550308',
            nome_localidade='São Paulo',
            aliquota=Decimal('2.5000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        ibs_sp_cap_2027.full_clean()
        ibs_sp_cap_2027.save()

        resolvidas = resolver_aliquotas_ibs_cbs_vigentes(
            date(2027, 4, 10),
            uf_destino='SP',
            codigo_municipio_destino_ibge='3550308',
        )
        self.assertEqual(resolvidas['cbs'].aliquota, Decimal('8.8000'))
        self.assertEqual(resolvidas['ibs_uf'].aliquota, Decimal('15.2000'))
        self.assertEqual(resolvidas['ibs_municipal'].aliquota, Decimal('2.5000'))

        # Imposto Seletivo: especificidade PRODUTO > NCM > NCM_PREFIXO
        is_pref = AliquotaImpostoSeletivoVigencia(
            descricao='IS capítulo 84',
            tipo_escopo=AliquotaImpostoSeletivoVigencia.TipoEscopo.NCM_PREFIXO,
            ncm='8481',
            modalidade_calculo=AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.AD_VALOREM,
            aliquota_ad_valorem=Decimal('1.5000'),
            vigencia_inicio=date(2027, 1, 1),
        )
        is_pref.full_clean()
        is_pref.save()

        is_prod = AliquotaImpostoSeletivoVigencia(
            descricao='IS produto específico',
            tipo_escopo=AliquotaImpostoSeletivoVigencia.TipoEscopo.PRODUTO,
            produto=self.produto,
            modalidade_calculo=AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.AD_VALOREM,
            aliquota_ad_valorem=Decimal('3.2500'),
            vigencia_inicio=date(2027, 1, 1),
        )
        is_prod.full_clean()
        is_prod.save()

        self.assertEqual(
            resolver_aliquota_is_vigente(
                date(2027, 4, 10),
                produto_id=self.produto.pk,
                ncm='84818099',
            ).pk,
            is_prod.pk,
        )
        self.assertEqual(
            resolver_aliquota_is_vigente(
                date(2027, 4, 10),
                produto_id=None,
                ncm='84819000',
            ).pk,
            is_pref.pk,
        )

        # Catálogos + RegraReformaTributaria + fallback legado
        cst_red = CatalogoCstIbsCbs.objects.create(
            codigo='200',
            descricao='Alíquota reduzida',
            permite_reducao_aliquota=True,
            exige_classificacao_tributaria=True,
            vigencia_inicio=date(2027, 1, 1),
        )
        cclass_red = CatalogoClassificacaoTributaria.objects.create(
            cst=cst_red,
            codigo='200001',
            descricao='Redução parametrizada',
            percentual_reducao_cbs=Decimal('40.0000'),
            percentual_reducao_ibs=Decimal('40.0000'),
            vigencia_inicio=date(2027, 1, 1),
        )

        regra_saida_legada = RegraFiscalSaida.objects.create(
            nome='Saída legada com JSON Reforma',
            uf_origem='SP',
            uf_destino='SP',
            cfop_venda='5102',
            reforma_tributaria={
                'cst_ibs_cbs': '000',
                'aliquota_cbs': '0.90',
                'aliquota_ibs_estadual': '0.10',
            },
        )

        # Em 2026 não existe RegraReformaTributaria estruturada vigente -> fallback JSON_LEGADO
        res_2026 = resolver_regra_reforma_vigente(
            data_referencia=date(2026, 8, 1),
            direcao=RegraReformaTributaria.Direcao.SAIDA,
            regra_saida=regra_saida_legada,
            ncm='84818099',
            uf_origem='SP',
            uf_destino='SP',
            codigo_municipio_destino_ibge='3550308',
        )
        self.assertEqual(res_2026['origem'], 'JSON_LEGADO')
        self.assertEqual(res_2026['reforma_json_compat']['cst_ibs_cbs'], '000')
        self.assertEqual(res_2026['reforma_json_compat']['aliquota_cbs'], '0.9')

        # Em 2027 entra RegraReformaTributaria estruturada sem override de alíquota -> busca nas tabelas
        regra_ref = RegraReformaTributaria(
            nome='Regra Estruturada NCM 84818099 (2027+)',
            direcao=RegraReformaTributaria.Direcao.SAIDA,
            tipo_escopo=RegraReformaTributaria.TipoEscopo.NCM,
            ncm='8481.80.99',
            uf_destino='SP',
            cst=cst_red,
            classificacao_tributaria=cclass_red,
            vigencia_inicio=date(2027, 1, 1),
            deduzir_icms_base=True,
            fonte_regra_base='legislacao_parametrizada',
        )
        regra_ref.full_clean()
        regra_ref.save()

        res_2027 = resolver_regra_reforma_vigente(
            data_referencia=date(2027, 4, 10),
            direcao=RegraReformaTributaria.Direcao.SAIDA,
            regra_saida=regra_saida_legada,
            produto_id=self.produto.pk,
            ncm='84818099',
            uf_origem='SP',
            uf_destino='SP',
            codigo_municipio_destino_ibge='3550308',
        )
        self.assertEqual(res_2027['origem'], 'ESTRUTURADA')
        self.assertEqual(res_2027['regra_reforma_id'], regra_ref.pk)
        self.assertEqual(res_2027['aliquota_is_id'], is_prod.pk)
        compat = res_2027['reforma_json_compat']
        self.assertEqual(compat['cst_ibs_cbs'], '200')
        self.assertEqual(compat['classificacao_tributaria'], '200001')
        self.assertEqual(compat['aliquota_cbs'], '8.8')
        self.assertEqual(compat['aliquota_ibs_estadual'], '15.2')
        self.assertEqual(compat['aliquota_ibs_municipal'], '2.5')
        self.assertEqual(compat['reducao_cbs'], '40')
        self.assertEqual(compat['reducao_ibs'], '40')
        self.assertTrue(compat['deduzir_icms_base_ibs_cbs'])


class Reforma2027Etapa1ApiEAuditoriaTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            'reforma_admin',
            'reforma_admin@test.local',
            'secret123',
        )
        self.client.force_authenticate(user=self.user)

    def test_crud_api_auditoria_e_resolucao_por_vigencia(self):
        # 1) Cria CST IBS/CBS via API
        r_cst = self.client.post(
            '/api/reforma-cst-ibs-cbs/',
            {
                'codigo': '000',
                'descricao': 'Tributação integral',
                'tributado_integralmente': True,
                'exige_classificacao_tributaria': True,
                'vigencia_inicio': '2027-01-01',
                'fundamento_legal': 'LC 214/2025',
            },
            format='json',
        )
        self.assertEqual(r_cst.status_code, status.HTTP_201_CREATED, r_cst.data)
        cst_id = r_cst.data['id']
        self.assertEqual(r_cst.data['atualizado_por_nome'], 'reforma_admin')

        # Auditoria CREATE gravada e acessível pela API de auditoria
        r_aud = self.client.get(f'/api/auditoria/objetos/regras_fiscais/catalogocstibscbs/{cst_id}/')
        self.assertEqual(r_aud.status_code, status.HTTP_200_OK)
        self.assertEqual(r_aud.data['count'], 1)

        # Sobreposição de vigência na API deve retornar 400
        r_cst_dup = self.client.post(
            '/api/reforma-cst-ibs-cbs/',
            {
                'codigo': '000',
                'descricao': 'Duplicado sobreposto',
                'vigencia_inicio': '2027-06-01',
            },
            format='json',
        )
        self.assertEqual(r_cst_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # 2) Cria cClassTrib
        r_cc = self.client.post(
            '/api/reforma-classificacoes-tributarias/',
            {
                'cst': cst_id,
                'codigo': '000001',
                'descricao': 'Operação tributada integralmente',
                'vigencia_inicio': '2027-01-01',
            },
            format='json',
        )
        self.assertEqual(r_cc.status_code, status.HTTP_201_CREATED, r_cc.data)
        cclass_id = r_cc.data['id']

        # 3) Cria Calendário de Transição e testa /vigente/
        r_cal = self.client.post(
            '/api/reforma-calendario-transicao/',
            {
                'nome': 'Fase Federal 2027',
                'fase': 'TRANSICAO_FEDERAL',
                'vigencia_inicio': '2027-01-01',
                'vigencia_fim': '2028-12-31',
                'fator_pis_cofins': '0.0000',
                'fator_cbs': '100.0000',
                'cbs_ativa': True,
                'is_ativo': True,
            },
            format='json',
        )
        self.assertEqual(r_cal.status_code, status.HTTP_201_CREATED, r_cal.data)

        r_cal_vig = self.client.get('/api/reforma-calendario-transicao/vigente/?data=2027-05-15')
        self.assertEqual(r_cal_vig.status_code, status.HTTP_200_OK)
        self.assertEqual(r_cal_vig.data['calendario']['fase'], 'TRANSICAO_FEDERAL')

        # 4) Cria alíquotas CBS + IBS UF + IBS Municipal e testa /vigentes/
        r_cbs = self.client.post(
            '/api/reforma-aliquotas-ibs-cbs/',
            {
                'tributo': 'CBS',
                'aliquota': '8.7500',
                'vigencia_inicio': '2027-01-01',
            },
            format='json',
        )
        self.assertEqual(r_cbs.status_code, status.HTTP_201_CREATED, r_cbs.data)
        self.assertEqual(r_cbs.data['esfera'], 'FEDERAL')

        r_ibs_uf = self.client.post(
            '/api/reforma-aliquotas-ibs-cbs/',
            {
                'tributo': 'IBS_UF',
                'uf': 'mg',
                'aliquota': '14.5000',
                'vigencia_inicio': '2027-01-01',
            },
            format='json',
        )
        self.assertEqual(r_ibs_uf.status_code, status.HTTP_201_CREATED, r_ibs_uf.data)
        self.assertEqual(r_ibs_uf.data['uf'], 'MG')

        r_ibs_mun = self.client.post(
            '/api/reforma-aliquotas-ibs-cbs/',
            {
                'tributo': 'IBS_MUNICIPAL',
                'uf': 'MG',
                'codigo_municipio_ibge': '3106200',
                'nome_localidade': 'Belo Horizonte',
                'aliquota': '2.2500',
                'vigencia_inicio': '2027-01-01',
            },
            format='json',
        )
        self.assertEqual(r_ibs_mun.status_code, status.HTTP_201_CREATED, r_ibs_mun.data)

        r_vigs = self.client.get(
            '/api/reforma-aliquotas-ibs-cbs/vigentes/'
            '?data=2027-05-15&uf_destino=MG&codigo_municipio_destino_ibge=3106200',
        )
        self.assertEqual(r_vigs.status_code, status.HTTP_200_OK)
        self.assertEqual(r_vigs.data['cbs']['aliquota'], '8.7500')
        self.assertEqual(r_vigs.data['ibs_uf']['aliquota'], '14.5000')
        self.assertEqual(r_vigs.data['ibs_municipal']['aliquota'], '2.2500')

        # 5) Cria RegraReformaTributaria, atualiza e valida /resolver/ + auditoria UPDATE
        r_regra = self.client.post(
            '/api/reforma-regras/',
            {
                'nome': 'Regra MG 2027',
                'direcao': 'SAIDA',
                'tipo_escopo': 'GERAL',
                'uf_destino': 'MG',
                'cst': cst_id,
                'classificacao_tributaria': cclass_id,
                'vigencia_inicio': '2027-01-01',
            },
            format='json',
        )
        self.assertEqual(r_regra.status_code, status.HTTP_201_CREATED, r_regra.data)
        regra_id = r_regra.data['id']

        r_patch = self.client.patch(
            f'/api/reforma-regras/{regra_id}/',
            {'prioridade': 15},
            format='json',
        )
        self.assertEqual(r_patch.status_code, status.HTTP_200_OK)

        auds_regra = RegistroAuditoria.objects.filter(
            app_label='regras_fiscais',
            model_name='regrareformatributaria',
            object_id=regra_id,
        ).order_by('id')
        self.assertEqual(list(auds_regra.values_list('operacao', flat=True)), ['CREATE', 'UPDATE'])
        self.assertEqual(auds_regra.last().alteracoes['prioridade'], {'antes': 0, 'depois': 15})

        r_res = self.client.get(
            '/api/reforma-regras/resolver/'
            '?data=2027-05-15&direcao=SAIDA&uf_destino=MG&codigo_municipio_destino_ibge=3106200',
        )
        self.assertEqual(r_res.status_code, status.HTTP_200_OK)
        self.assertEqual(r_res.data['origem'], 'ESTRUTURADA')
        self.assertEqual(r_res.data['reforma_json_compat']['aliquota_cbs'], '8.75')
        self.assertEqual(r_res.data['reforma_json_compat']['aliquota_ibs_estadual'], '14.5')
        self.assertEqual(r_res.data['reforma_json_compat']['aliquota_ibs_municipal'], '2.25')

        # 6) Valida AliquotaIcmsUF com múltiplas vigências via API + /vigente/
        AliquotaIcmsUF.objects.filter(uf='PR').delete()
        r_pr_26 = self.client.post(
            '/api/aliquotas-icms-uf/',
            {
                'uf': 'PR',
                'aliquota_interna': '19.50',
                'aliquota_interestadual': '12.00',
                'vigencia_inicio': '2026-01-01',
                'vigencia_fim': '2026-12-31',
            },
            format='json',
        )
        self.assertEqual(r_pr_26.status_code, status.HTTP_201_CREATED, r_pr_26.data)

        r_pr_27 = self.client.post(
            '/api/aliquotas-icms-uf/',
            {
                'uf': 'PR',
                'aliquota_interna': '20.50',
                'aliquota_interestadual': '12.00',
                'vigencia_inicio': '2027-01-01',
            },
            format='json',
        )
        self.assertEqual(r_pr_27.status_code, status.HTTP_201_CREATED, r_pr_27.data)

        r_pr_vig = self.client.get('/api/aliquotas-icms-uf/vigente/?uf=PR&data=2027-02-01')
        self.assertEqual(r_pr_vig.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(r_pr_vig.data['aliquota']['aliquota_interna']), Decimal('20.50'))

        # 7) Valida vigencia_inicio/vigencia_fim e auditoria em RegraFiscalSaida via API
        r_saida = self.client.post(
            '/api/regras-fiscais-saida/',
            {
                'nome': 'Venda SP->RJ 2027',
                'uf_origem': 'SP',
                'uf_destino': 'RJ',
                'cfop_venda': '6102',
                'vigencia_inicio': '2027-01-01',
                'vigencia_fim': '2027-12-31',
            },
            format='json',
        )
        self.assertEqual(r_saida.status_code, status.HTTP_201_CREATED, r_saida.data)
        self.assertEqual(r_saida.data['vigencia_inicio'], '2027-01-01')
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='regras_fiscais',
                model_name='regrafiscalsaida',
                object_id=r_saida.data['id'],
                operacao='CREATE',
            ).exists()
        )
