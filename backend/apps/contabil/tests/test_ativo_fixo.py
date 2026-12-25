"""Testes de ativo fixo: depreciação linear mensal e baixa."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.contabil import ativo_fixo_services as services
from apps.contabil.models_ativo_fixo import AtivoFixo, DepreciacaoAtivoFixo

D = Decimal


class AtivoFixoTest(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        # 120.000 - 12.000 residual = 108.000 / 60 meses = 1.800/mês.
        self.ativo = AtivoFixo.objects.create(
            empresa=self.empresa, codigo='AF-001',
            descricao='Torno mecânico', categoria='Máquinas',
            data_aquisicao=date(2026, 1, 10),
            data_inicio_depreciacao=date(2026, 1, 1),
            valor_aquisicao=D('120000'), valor_residual=D('12000'),
            vida_util_meses=60,
        )

    def test_calculo_linear(self):
        self.assertEqual(services.depreciacao_mensal(self.ativo), D('1800.00'))
        self.assertEqual(
            services.acumulado_ate(self.ativo, ano=2026, mes=12),
            D('21600.00'),
        )
        self.assertEqual(
            services.valor_contabil_em(self.ativo, ano=2026, mes=12),
            D('98400.00'),
        )
        # Antes do início: zero. Depois da vida útil: só o residual.
        self.assertEqual(
            services.acumulado_ate(self.ativo, ano=2025, mes=12), D('0.00'),
        )
        self.assertEqual(
            services.valor_contabil_em(self.ativo, ano=2035, mes=1),
            D('12000.00'),
        )

    def test_gerar_parcelas_idempotente_e_fechamento(self):
        criadas = services.gerar_depreciacoes(self.ativo, ano=2026, mes=3)
        self.assertEqual(len(criadas), 3)
        self.assertEqual(
            services.gerar_depreciacoes(self.ativo, ano=2026, mes=3), [],
        )
        parcela = DepreciacaoAtivoFixo.objects.get(
            ativo=self.ativo, ano=2026, mes=3,
        )
        self.assertEqual(parcela.valor, D('1800.00'))
        self.assertEqual(parcela.acumulado, D('5400.00'))
        self.assertEqual(parcela.valor_contabil, D('114600.00'))
        # Fim da vida útil: status muda e acumulado fecha no depreciável.
        services.gerar_depreciacoes(self.ativo, ano=2030, mes=12)
        self.ativo.refresh_from_db()
        self.assertEqual(self.ativo.status, 'TOTALMENTE_DEPRECIADO')
        ultima = self.ativo.depreciacoes.order_by('ano', 'mes').last()
        self.assertEqual(ultima.acumulado, D('108000.00'))
        self.assertEqual(ultima.valor_contabil, D('12000.00'))

    def test_arredondamento_ultima_parcela(self):
        # 100 / 3 = 33,33 + 33,33 + 33,34.
        ativo = AtivoFixo.objects.create(
            empresa=self.empresa, codigo='AF-002', descricao='Furadeira',
            data_aquisicao=date(2026, 1, 1),
            data_inicio_depreciacao=date(2026, 1, 1),
            valor_aquisicao=D('100'), valor_residual=D('0'),
            vida_util_meses=3,
        )
        services.gerar_depreciacoes(ativo, ano=2026, mes=3)
        valores = list(
            ativo.depreciacoes.order_by('mes').values_list('valor', flat=True)
        )
        self.assertEqual(valores, [D('33.33'), D('33.33'), D('33.34')])

    def test_baixa_com_resultado(self):
        # Baixa em jun/2026: acumulado 6x1.800=10.800; contábil 109.200;
        # alienação 115.000 => ganho 5.800.
        services.baixar_ativo(
            self.ativo, data_baixa=date(2026, 6, 15),
            motivo='ALIENACAO', valor_alienacao=D('115000'),
        )
        self.assertEqual(self.ativo.status, 'BAIXADO')
        self.assertEqual(services.resultado_baixa(self.ativo), D('5800.00'))
        self.assertEqual(self.ativo.depreciacoes.count(), 6)
        with self.assertRaises(ValidationError):
            services.baixar_ativo(
                self.ativo, data_baixa=date(2026, 7, 1), motivo='SUCATA',
            )

    def test_api_gerar_mes_e_baixar(self):
        admin = get_user_model().objects.create_superuser(
            username='admin', password='x',
        )
        client = APIClient()
        client.force_authenticate(admin)
        resp = client.post(
            '/api/contabil/ativos-fixos/gerar-depreciacao-mes/',
            {'ano': 2026, 'mes': 1}, format='json',
            HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['parcelas_do_mes'], 1)
        self.assertEqual(resp.data['valor_do_mes'], D('1800.00'))
        resp = client.post(
            f'/api/contabil/ativos-fixos/{self.ativo.pk}/baixar/',
            {'data_baixa': '2026-06-15', 'motivo_baixa': 'SUCATA'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'BAIXADO')


class AtivoFixoLancamentoRascunhoTest(TestCase):
    """Depreciação gera lançamento contábil em rascunho (idempotente)."""

    def setUp(self):
        from apps.contabil.models import PlanoConta

        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.despesa = PlanoConta.objects.create(
            codigo='3.1.01', nome='Despesa de depreciação',
            natureza='D', analitica=True,
        )
        self.acumulada = PlanoConta.objects.create(
            codigo='1.2.09', nome='Depreciação acumulada',
            natureza='C', analitica=True,
        )
        self.ativo = AtivoFixo.objects.create(
            empresa=self.empresa, codigo='AF-010', descricao='Prensa',
            data_aquisicao=date(2026, 1, 5),
            data_inicio_depreciacao=date(2026, 1, 1),
            valor_aquisicao=D('12000'), valor_residual=D('0'),
            vida_util_meses=12,
            conta_despesa_depreciacao=self.despesa,
            conta_depreciacao_acumulada=self.acumulada,
        )

    def test_lancamento_rascunho_debito_credito_idempotente(self):
        from apps.contabil.models import LancamentoContabil

        services.gerar_depreciacoes(self.ativo, ano=2026, mes=2)
        services.gerar_depreciacoes(self.ativo, ano=2026, mes=2)
        lancamentos = LancamentoContabil.objects.filter(
            origem=LancamentoContabil.Origem.ATIVO_FIXO,
        )
        self.assertEqual(lancamentos.count(), 2)
        jan = lancamentos.get(referencia=f'ATIVO-{self.ativo.pk}-202601')
        self.assertEqual(jan.status, LancamentoContabil.Status.RASCUNHO)
        self.assertEqual(jan.data, date(2026, 1, 31))
        partidas = {p.tipo: p for p in jan.partidas.all()}
        self.assertEqual(partidas['D'].conta, self.despesa)
        self.assertEqual(partidas['D'].valor, D('1000.00'))
        self.assertEqual(partidas['C'].conta, self.acumulada)
        self.assertEqual(partidas['C'].valor, D('1000.00'))
        parcela = self.ativo.depreciacoes.get(ano=2026, mes=1)
        self.assertEqual(parcela.lancamento_contabil, jan)

    def test_sem_contas_nao_gera_lancamento(self):
        from apps.contabil.models import LancamentoContabil

        ativo = AtivoFixo.objects.create(
            empresa=self.empresa, codigo='AF-011', descricao='Serra',
            data_aquisicao=date(2026, 1, 5),
            data_inicio_depreciacao=date(2026, 1, 1),
            valor_aquisicao=D('6000'), valor_residual=D('0'),
            vida_util_meses=12,
        )
        criadas = services.gerar_depreciacoes(ativo, ano=2026, mes=1)
        self.assertEqual(len(criadas), 1)
        self.assertIsNone(criadas[0].lancamento_contabil)
        self.assertEqual(
            LancamentoContabil.objects.filter(
                origem=LancamentoContabil.Origem.ATIVO_FIXO,
            ).count(), 0,
        )
