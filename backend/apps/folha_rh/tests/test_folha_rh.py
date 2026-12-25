"""Testes do Módulo 12 — Folha/RH (valores conferidos à mão, tabela 2025)."""

from datetime import date, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Colaborador, Empresa
from apps.contabil.models import LancamentoContabil
from apps.core.models import UsuarioEmpresaAcesso
from apps.financeiro.models import TituloFinanceiro
from apps.folha_rh import calculo, services
from apps.folha_rh.models import (
    Beneficio,
    Ferias,
    FolhaMensal,
    Holerite,
    ObrigacaoRh,
    ProvisaoRh,
    RegistroPonto,
    Rubrica,
    TabelaLegal,
    VinculoEmprego,
)

D = Decimal


class CalculoPuroTest(SimpleTestCase):
    def test_inss_progressivo(self):
        # 1518×7,5% = 113,85
        self.assertEqual(calculo.inss(D('1518')), D('113.85'))
        # 113,85 + 1275,88×9% (114,8292) + 206,12×12% (24,7344) = 253,41
        self.assertEqual(calculo.inss(D('3000')), D('253.41'))

    def test_inss_teto(self):
        # Teto 8157,41: 113,85+114,8292+167,634+555,3212 = 951,63
        self.assertEqual(calculo.inss(D('8157.41')), D('951.63'))
        self.assertEqual(calculo.inss(D('20000')), D('951.63'))
        self.assertEqual(calculo.inss(D('0')), D('0.00'))

    def test_irrf_simplificado_mais_benefico(self):
        # Legal: (3000−253,41)×7,5%−182,16 = 23,83.
        # Simplificado: 3000−607,20 = 2392,80 (isento) → vale 0.
        self.assertEqual(
            calculo.irrf(D('3000'), 0, None, usar_simplificado=False,
                         inss_desconto=D('253.41')),
            D('23.83'),
        )
        self.assertEqual(
            calculo.irrf(D('3000'), 0, None, usar_simplificado=True,
                         inss_desconto=D('253.41')),
            D('0.00'),
        )

    def test_irrf_dependentes(self):
        # INSS(6000)=649,60; legal sem dep.: 5350,40×27,5%−908,73=562,63
        # (simplificado daria 574,29). Com 2 dep.: 4971,22×27,5%−908,73=458,36.
        self.assertEqual(calculo.inss(D('6000')), D('649.60'))
        self.assertEqual(
            calculo.irrf(D('6000'), 0, None, inss_desconto=D('649.60')),
            D('562.63'),
        )
        self.assertEqual(
            calculo.irrf(D('6000'), 2, None, inss_desconto=D('649.60')),
            D('458.36'),
        )

    def test_fgts(self):
        self.assertEqual(calculo.fgts(D('3000'), 'CLT'), D('240.00'))
        self.assertEqual(calculo.fgts(D('3000'), 'CLT', aprendiz=True), D('60.00'))
        self.assertEqual(calculo.fgts(D('3000'), 'PJ'), D('0.00'))


class _BaseFolhaTest(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.colaborador = Colaborador.objects.create(
            nome='Maria Silva', cpf='123.456.789-09',
            cargo='Analista', departamento='Administrativo',
        )
        self.vinculo = VinculoEmprego.objects.create(
            colaborador=self.colaborador,
            empresa=self.empresa,
            matricula='001',
            cargo='Analista',
            departamento='Administrativo',
            salario=D('3000'),
            data_admissao=date(2024, 1, 2),
            banco='Banco Teste', agencia='1234', conta='56789-0',
        )

    def folha(self, tipo='MENSAL', ano=2025, mes=6, empresa=None):
        return FolhaMensal.objects.create(
            empresa=empresa or self.empresa,
            competencia_ano=ano, competencia_mes=mes, tipo=tipo,
        )


class FolhaMensalTest(_BaseFolhaTest):
    def test_folha_mensal_salario_3000(self):
        folha = services.calcular_folha(self.folha())
        holerite = folha.holerites.get()
        self.assertEqual(holerite.total_proventos, D('3000.00'))
        self.assertEqual(holerite.inss, D('253.41'))
        self.assertEqual(holerite.irrf, D('0.00'))  # desconto simplificado
        self.assertEqual(holerite.fgts, D('240.00'))
        self.assertEqual(holerite.encargos_patronais, D('834.00'))  # 27,8%
        self.assertEqual(holerite.liquido, D('2746.59'))
        self.assertEqual(folha.custo_total, D('4074.00'))
        self.assertEqual(folha.status, FolhaMensal.Status.CALCULADA)

    def test_recalcular_idempotente_e_provisoes(self):
        folha = self.folha()
        services.calcular_folha(folha)
        services.calcular_folha(folha)
        self.assertEqual(Holerite.objects.filter(folha=folha).count(), 1)
        provisoes = {
            p.tipo: p.valor
            for p in ProvisaoRh.objects.filter(empresa=self.empresa)
        }
        self.assertEqual(provisoes['FERIAS'], D('333.33'))  # 3000/12×4/3
        self.assertEqual(provisoes['DECIMO_TERCEIRO'], D('250.00'))
        self.assertEqual(provisoes['ENCARGOS'], D('208.83'))  # 583,33×35,8%

    def test_beneficios_vt_limitado_a_6_por_cento(self):
        Beneficio.objects.create(
            vinculo=self.vinculo, tipo='VT', valor_colaborador=D('300'),
        )
        Beneficio.objects.create(
            vinculo=self.vinculo, tipo='VR', valor_colaborador=D('100'),
        )
        folha = services.calcular_folha(self.folha())
        holerite = folha.holerites.get()
        vt = holerite.itens.get(rubrica_codigo='VT_DESCONTO')
        self.assertEqual(vt.valor, D('180.00'))  # teto 6% de 3000
        self.assertEqual(holerite.liquido, D('2746.59') - D('280'))

    def test_ponto_hora_extra_e_banco_horas(self):
        registro = RegistroPonto.objects.create(
            vinculo=self.vinculo, data=date(2025, 6, 10),
            entrada=time(8, 0), saida_almoco=time(12, 0),
            retorno_almoco=time(13, 0), saida=time(19, 0),
        )
        self.assertEqual(registro.horas_trabalhadas, D('10.00'))
        self.assertEqual(registro.horas_extras, D('2.00'))
        folha = services.calcular_folha(self.folha())
        holerite = folha.holerites.get()
        extra = holerite.itens.get(rubrica_codigo='HORA_EXTRA')
        # 2h × (3000/220) × 1,5 = 40,91
        self.assertEqual(extra.valor, D('40.91'))
        banco = services.banco_horas(self.vinculo, 2025, 6)
        self.assertEqual(banco['saldo_horas'], '2.00')

    def test_ponto_falta_desconta_e_reduz_base(self):
        registro = RegistroPonto.objects.create(
            vinculo=self.vinculo, data=date(2025, 6, 11),
            entrada=time(8, 0), saida=time(12, 0),
        )
        self.assertEqual(registro.horas_falta, D('4.00'))
        folha = services.calcular_folha(self.folha())
        holerite = folha.holerites.get()
        falta = holerite.itens.get(rubrica_codigo='FALTA')
        self.assertEqual(falta.valor, D('54.55'))  # 4 × 3000/220
        self.assertEqual(holerite.base_inss, D('3000.00') - D('54.55'))


class DecimoFeriasRescisaoTest(_BaseFolhaTest):
    def setUp(self):
        super().setUp()
        self.vinculo.data_admissao = date(2025, 1, 1)
        self.vinculo.save()

    def test_decimo_terceiro_primeira_e_segunda(self):
        primeira = services.calcular_folha(
            self.folha(tipo='DECIMO_TERCEIRO_1', mes=11),
        )
        holerite1 = primeira.holerites.get()
        # 11/12 avos = 2750; 1ª parcela 1375 sem INSS/IRRF, FGTS 8%.
        self.assertEqual(holerite1.liquido, D('1375.00'))
        self.assertEqual(holerite1.inss, D('0.00'))
        self.assertEqual(holerite1.fgts, D('110.00'))

        segunda = services.calcular_folha(
            self.folha(tipo='DECIMO_TERCEIRO_2', mes=12),
        )
        holerite2 = segunda.holerites.get()
        # Total 3000 − 1ª 1500 − INSS 253,41 = 1246,59; IRRF 0 (simplificado).
        self.assertEqual(holerite2.inss, D('253.41'))
        self.assertEqual(holerite2.irrf, D('0.00'))
        self.assertEqual(holerite2.liquido, D('1246.59'))
        self.assertEqual(holerite2.fgts, D('120.00'))

    def test_ferias_mais_terco(self):
        Ferias.objects.create(
            vinculo=self.vinculo, inicio=date(2025, 7, 1), fim=date(2025, 7, 30),
            dias=30, status=Ferias.Status.APROVADA,
        )
        folha = services.calcular_folha(self.folha(tipo='FERIAS', mes=7))
        holerite = folha.holerites.get()
        # 3000 + 1000 (1/3) = 4000; INSS 373,41;
        # IRRF simplificado: (4000−607,20)×15%−394,16 = 114,76.
        self.assertEqual(holerite.total_proventos, D('4000.00'))
        self.assertEqual(holerite.inss, D('373.41'))
        self.assertEqual(holerite.irrf, D('114.76'))
        self.assertEqual(holerite.liquido, D('3511.83'))

    def test_rescisao_sem_justa_causa(self):
        self.vinculo.data_demissao = date(2025, 6, 15)
        self.vinculo.tipo_rescisao = 'SEM_JUSTA_CAUSA'
        self.vinculo.aviso_previo_dias = 30
        self.vinculo.status = VinculoEmprego.Status.DESLIGADO
        self.vinculo.save()
        folha = services.calcular_folha(self.folha(tipo='RESCISAO', mes=6))
        holerite = folha.holerites.get()
        # Saldo 1500 + aviso 3000 + férias prop. 1500 + 1/3 500
        # + 13º prop. 1500 + multa FGTS 576 (40% de 3000×8%×6) = 8576.
        self.assertEqual(holerite.total_proventos, D('8576.00'))
        # INSS/IRRF só sobre saldo+13º (3000): 253,41 / 0.
        self.assertEqual(holerite.base_inss, D('3000.00'))
        self.assertEqual(holerite.inss, D('253.41'))
        self.assertEqual(holerite.irrf, D('0.00'))
        self.assertEqual(holerite.liquido, D('8322.59'))
        # FGTS sobre saldo+aviso+13º (6000) = 480.
        self.assertEqual(holerite.fgts, D('480.00'))
        multa = holerite.itens.get(rubrica_codigo='FGTS')
        self.assertEqual(multa.valor, D('576.00'))


class IntegracoesTest(_BaseFolhaTest):
    def setUp(self):
        super().setUp()
        self.folha = services.calcular_folha(self.folha())

    def test_fechamento_gera_obrigacoes_com_prazos(self):
        services.fechar_folha(self.folha)
        obrigacoes = {
            o.tipo: o for o in ObrigacaoRh.objects.filter(empresa=self.empresa)
        }
        self.assertEqual(
            set(obrigacoes),
            {'ESOCIAL_S1200', 'ESOCIAL_S1210', 'FGTS_DIGITAL', 'DCTFWEB', 'REINF_R4010'},
        )
        self.assertEqual(obrigacoes['ESOCIAL_S1200'].prazo, date(2025, 7, 15))
        self.assertEqual(obrigacoes['FGTS_DIGITAL'].prazo, date(2025, 7, 20))
        self.assertEqual(obrigacoes['DCTFWEB'].prazo, date(2025, 7, 15))
        evento = obrigacoes['ESOCIAL_S1200'].evento_conferencia
        self.assertEqual(evento['totais']['liquido'], '2746.59')
        self.assertEqual(len(evento['vinculos']), 1)

    def test_gerar_titulos_idempotente(self):
        with self.assertRaises(services.FolhaError):
            services.gerar_titulos(self.folha)  # ainda não fechada
        services.fechar_folha(self.folha)
        resultado = services.gerar_titulos(self.folha)
        # LIQ + INSS + FGTS + ENCARGOS (IRRF zerado não gera título).
        self.assertEqual(resultado['criados'], 4)
        numeros = set(
            TituloFinanceiro.objects.filter(empresa=self.empresa)
            .values_list('numero', flat=True)
        )
        prefixo = f'FOLHA-202506-{self.empresa.id}'
        self.assertEqual(
            numeros,
            {f'{prefixo}-LIQ', f'{prefixo}-INSS', f'{prefixo}-FGTS',
             f'{prefixo}-ENCARGOS'},
        )
        liquido = TituloFinanceiro.objects.get(numero=f'{prefixo}-LIQ')
        self.assertEqual(liquido.valor_original, D('2746.59'))
        self.assertEqual(liquido.data_vencimento, date(2025, 7, 5))
        self.assertEqual(liquido.origem_tipo, 'FOLHA_PAGAMENTO')
        guia = TituloFinanceiro.objects.get(numero=f'{prefixo}-FGTS')
        self.assertEqual(guia.data_vencimento, date(2025, 7, 20))
        self.assertEqual(guia.origem_tipo, 'ENCARGO_RH')
        de_novo = services.gerar_titulos(self.folha)
        self.assertEqual(de_novo['criados'], 0)
        self.assertEqual(
            TituloFinanceiro.objects.filter(empresa=self.empresa).count(), 4,
        )

    def test_gerar_lancamentos_idempotente_partida_dobrada(self):
        services.fechar_folha(self.folha)
        resultado = services.gerar_lancamentos(self.folha)
        self.assertTrue(resultado['criado'])
        self.assertEqual(resultado['valor_total'], '4074.00')
        lancamento = LancamentoContabil.objects.get()
        self.assertEqual(lancamento.origem, 'FOLHA_RH')
        self.assertEqual(lancamento.referencia, f'FOLHA-{self.folha.id}')
        self.assertEqual(lancamento.status, 'RASCUNHO')
        debitos = sum(
            p.valor for p in lancamento.partidas.all() if p.tipo == 'D'
        )
        creditos = sum(
            p.valor for p in lancamento.partidas.all() if p.tipo == 'C'
        )
        self.assertEqual(debitos, creditos)
        de_novo = services.gerar_lancamentos(self.folha)
        self.assertFalse(de_novo['criado'])
        self.assertEqual(LancamentoContabil.objects.count(), 1)


class ApiRhTest(_BaseFolhaTest):
    def setUp(self):
        super().setUp()
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username='admin', email='admin@teste.local', password='x',
        )
        self.empresa_b = Empresa.objects.create(
            razao_social='EMPRESA B LTDA', cnpj='11.222.333/0001-81',
        )
        self.colaborador_b = Colaborador.objects.create(
            nome='João Souza', cpf='987.654.321-00', departamento='Comercial',
        )
        self.vinculo_b = VinculoEmprego.objects.create(
            colaborador=self.colaborador_b, empresa=self.empresa_b,
            matricula='001', cargo='Vendedor', departamento='Comercial',
            salario=D('5000'), data_admissao=date(2024, 2, 1),
        )
        hoje = timezone.localdate()
        self.folha_a = services.calcular_folha(
            self.folha(ano=hoje.year, mes=hoje.month)
        )
        self.folha_b = services.calcular_folha(
            self.folha(ano=hoje.year, mes=hoje.month, empresa=self.empresa_b)
        )
        # Usuário restrito à empresa A com módulo folha-rh.
        self.rh_a = User.objects.create_user(username='rh_a', password='x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=self.rh_a, empresa=self.empresa,
            papel='operador', modulos=['folha-rh'], ativo=True,
        )
        # Colaboradora comum (sem módulo folha-rh) vinculada ao colaborador A.
        self.comum = User.objects.create_user(username='maria', password='x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=self.comum, empresa=self.empresa,
            papel='operador', modulos=['dashboard'], ativo=True,
        )
        self.colaborador.usuario = self.comum
        self.colaborador.save()
        self.client = APIClient()

    def test_seed_tabelas_e_rubricas(self):
        self.assertEqual(TabelaLegal.objects.count(), 4)
        self.assertEqual(Rubrica.objects.count(), 15)
        self.client.force_authenticate(self.admin)
        resposta = self.client.get('/api/rh/tabelas-legais/')
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data['count'], 4)

    def test_lista_vinculos_mascara_documento_e_conta(self):
        self.client.force_authenticate(self.admin)
        resposta = self.client.get('/api/rh/vinculos/')
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data['count'], 2)
        maria = next(
            r for r in resposta.data['results']
            if r['colaborador_nome'] == 'Maria Silva'
        )
        self.assertEqual(maria['cpf_mascarado'], '***.***.***-09')
        self.assertEqual(maria['conta_mascarada'], '***-0')
        self.assertNotIn('conta', maria)
        self.assertNotIn('cpf', maria)

    def test_isolamento_multiempresa_e_consolidado(self):
        self.client.force_authenticate(self.rh_a)
        resposta = self.client.get('/api/rh/vinculos/')
        self.assertEqual(resposta.data['count'], 1)
        self.assertEqual(
            resposta.data['results'][0]['empresa'], self.empresa.id,
        )
        resposta = self.client.get(f'/api/rh/vinculos/?empresa={self.empresa_b.id}')
        self.assertEqual(resposta.status_code, 403)
        resposta = self.client.get('/api/rh/folhas/?empresa=todas')
        self.assertEqual(resposta.data['count'], 1)  # consolidado só do escopo
        resposta = self.client.get('/api/rh/painel/')
        self.assertEqual(resposta.data['colaboradores_ativos'], 1)

        self.client.force_authenticate(self.admin)
        resposta = self.client.get('/api/rh/painel/?empresa=todas')
        self.assertEqual(resposta.data['colaboradores_ativos'], 2)
        self.assertIsNotNone(resposta.data['folha_mes'])
        resposta = self.client.get(f'/api/rh/painel/?empresa={self.empresa.id}')
        self.assertEqual(resposta.data['colaboradores_ativos'], 1)

    def test_rbac_sem_modulo_403_mas_meus_holerites_ok(self):
        self.client.force_authenticate(self.comum)
        self.assertEqual(self.client.get('/api/rh/vinculos/').status_code, 403)
        self.assertEqual(self.client.get('/api/rh/painel/').status_code, 403)
        self.assertEqual(self.client.get('/api/rh/folhas/').status_code, 403)

        resposta = self.client.get('/api/rh/meus-holerites/')
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data['count'], 1)
        meu = resposta.data['results'][0]
        self.assertEqual(meu['colaborador_nome'], 'Maria Silva')

        # Detalhe e PDF do próprio holerite; o de outro colaborador, não.
        self.assertEqual(
            self.client.get(f"/api/rh/holerites/{meu['id']}/").status_code, 200,
        )
        pdf = self.client.get(f"/api/rh/holerites/{meu['id']}/pdf/")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertTrue(pdf.content.startswith(b'%PDF'))
        holerite_b = self.folha_b.holerites.get()
        self.assertEqual(
            self.client.get(f'/api/rh/holerites/{holerite_b.id}/').status_code, 403,
        )

    def test_meus_holerites_sem_vinculo_de_usuario(self):
        User = get_user_model()
        orfao = User.objects.create_user(username='orfao', password='x')
        self.client.force_authenticate(orfao)
        resposta = self.client.get('/api/rh/meus-holerites/')
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data['count'], 0)
        self.assertEqual(resposta.data['results'], [])
        self.assertIn('vinculado', resposta.data['mensagem'])

    def test_desligar_gera_folha_rescisao_calculada(self):
        self.client.force_authenticate(self.admin)
        resposta = self.client.post(
            f'/api/rh/vinculos/{self.vinculo.id}/desligar/',
            {
                'data_demissao': '2025-06-15',
                'motivo': 'Reestruturação',
                'tipo_rescisao': 'SEM_JUSTA_CAUSA',
                'aviso_previo_dias': 30,
            },
            format='json',
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data['vinculo']['status'], 'DESLIGADO')
        folha = resposta.data['folha_rescisao']
        self.assertEqual(folha['tipo'], 'RESCISAO')
        self.assertEqual(folha['status'], 'CALCULADA')
        self.assertGreater(D(folha['total_liquido']), D('0'))

    def test_ferias_aprovar_gera_folha_e_importar_ponto(self):
        self.client.force_authenticate(self.admin)
        ferias = Ferias.objects.create(
            vinculo=self.vinculo, inicio=date(2025, 8, 1), fim=date(2025, 8, 30),
            dias=30, status=Ferias.Status.PROGRAMADA,
        )
        resposta = self.client.post(f'/api/rh/ferias/{ferias.id}/aprovar/', {})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data['ferias']['status'], 'APROVADA')
        self.assertEqual(
            D(resposta.data['ferias']['valor_bruto']), D('4000.00'),
        )
        self.assertEqual(resposta.data['folha_ferias']['tipo'], 'FERIAS')

        csv_texto = (
            'matricula;data;entrada;saida_almoco;retorno;saida\n'
            '001;2025-06-10;08:00;12:00;13:00;19:00\n'
            '999;2025-06-10;08:00;12:00;13:00;17:00\n'
        )
        resposta = self.client.post(
            f'/api/rh/ponto/importar/?empresa={self.empresa.id}',
            {'conteudo_csv': csv_texto}, format='json',
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data['importados'], 1)
        self.assertEqual(len(resposta.data['erros']), 1)
        registro = RegistroPonto.objects.get(vinculo=self.vinculo)
        self.assertEqual(registro.horas_extras, D('2.00'))
        self.assertEqual(registro.origem, 'IMPORTACAO')


class SaldoFeriasCamposTelaTest(_BaseFolhaTest):
    def test_saldo_total_e_periodos_com_campos_da_tela(self):
        # Homologacao 25/12: tela lia saldo_total/vencimento_concessivo e
        # o servico devolvia saldo_dias/concessivo_fim (undefined na tela).
        info = services.saldo_ferias(self.vinculo, ate=date(2026, 1, 10))
        self.assertEqual(info['saldo_total'], info['saldo_dias'])
        self.assertTrue(info['periodos'])
        periodo = info['periodos'][0]
        self.assertEqual(
            periodo['vencimento_concessivo'], periodo['concessivo_fim'],
        )
        self.assertIn('saldo_dias', periodo)
