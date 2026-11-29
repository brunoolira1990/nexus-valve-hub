"""Seleção restrita de cenário DDPF v2, sem ativação no fluxo legado."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.cadastros.models import Empresa
from apps.fiscal.tests.test_aplicacao_estoque_conferencia import _cnpj, _setup_conferencia
from apps.regras_fiscais.models import CenarioFiscalEntrada, CenarioFiscalEntradaEscopo, RegraFiscalEntrada
from apps.regras_fiscais.selecao_ddpf_v2 import selecionar_regras_ddpf_v2


class SelecaoDDPFV2Tests(TestCase):
    def setUp(self):
        self.ctx = _setup_conferencia('SV2')
        self.empresa = Empresa.objects.create(razao_social='Empresa v2', cnpj=_cnpj(), uf='SP')
        self.outra_empresa = Empresa.objects.create(razao_social='Outra empresa', cnpj=_cnpj(), uf='RJ')

    def _definir_empresa(self):
        self.ctx['nf'].empresa_destinataria = self.empresa
        self.ctx['nf'].save(update_fields=['empresa_destinataria'])

    def test_empresa_ausente_nao_usa_cenario_global(self):
        CenarioFiscalEntrada.objects.create(nome='Global', ativo=True, padrao=True)
        selecao = selecionar_regras_ddpf_v2(self.ctx['nf'])
        self.assertEqual(selecao.erro, 'ERRO_CONFIGURACAO_EMPRESA_NAO_IDENTIFICADA')
        self.assertIsNone(selecao.cenario_id)
        self.assertEqual(selecao.regras, ())

    def test_sem_cenario_ativo_nao_usa_outras_empresas(self):
        self._definir_empresa()
        CenarioFiscalEntrada.objects.create(nome='Inativo', empresa=self.empresa, ativo=False)
        CenarioFiscalEntrada.objects.create(nome='Outra empresa', empresa=self.outra_empresa, ativo=True)
        selecao = selecionar_regras_ddpf_v2(self.ctx['nf'])
        self.assertEqual(selecao.erro, 'CENARIO_ATIVO_INEXISTENTE')
        self.assertEqual(selecao.regras, ())

    def test_multiplos_cenarios_ativos_nao_sao_desempatados(self):
        self._definir_empresa()
        CenarioFiscalEntrada.objects.create(nome='Um', empresa=self.empresa, ativo=True, padrao=True)
        CenarioFiscalEntrada.objects.create(nome='Dois', empresa=self.empresa, ativo=True)
        selecao = selecionar_regras_ddpf_v2(self.ctx['nf'])
        self.assertEqual(selecao.erro, 'MULTIPLOS_CENARIOS_ATIVOS')
        self.assertIsNone(selecao.cenario_id)
        self.assertEqual(selecao.regras, ())

    def test_somente_regras_ativas_do_cenario_exclusivo_sem_gravacao(self):
        self._definir_empresa()
        cenario = CenarioFiscalEntrada.objects.create(nome='Próprio', empresa=self.empresa, ativo=True)
        outro = CenarioFiscalEntrada.objects.create(nome='Outro', empresa=self.outra_empresa, ativo=True)
        regra = RegraFiscalEntrada.objects.create(nome='Ativa própria', cenario=cenario, ativo=True)
        RegraFiscalEntrada.objects.create(nome='Inativa própria', cenario=cenario, ativo=False)
        RegraFiscalEntrada.objects.create(nome='Ativa de outro', cenario=outro, ativo=True)
        orfa = RegraFiscalEntrada.objects.get(nome='R-SV2')
        RegraFiscalEntrada.objects.filter(pk=orfa.pk).update(cenario=None, escopo=None)
        with CaptureQueriesContext(connection) as queries:
            selecao = selecionar_regras_ddpf_v2(self.ctx['nf'])
        self.assertIsNone(selecao.erro)
        self.assertEqual(selecao.cenario_id, cenario.id)
        self.assertEqual([r.id for r in selecao.regras], [regra.id])
        self.assertTrue(queries.captured_queries)
        self.assertTrue(all(q['sql'].lstrip().upper().startswith('SELECT') for q in queries.captured_queries))

    def test_exclui_escopo_ausente_inativo_ou_de_outro_cenario(self):
        self._definir_empresa()
        cenario = CenarioFiscalEntrada.objects.create(nome='Próprio', empresa=self.empresa, ativo=True)
        outro = CenarioFiscalEntrada.objects.create(nome='Outro', empresa=self.outra_empresa, ativo=True)
        correta = RegraFiscalEntrada.objects.create(nome='Correta', cenario=cenario, ativo=True)
        sem_escopo = RegraFiscalEntrada.objects.create(nome='Sem escopo', cenario=cenario, ativo=True)
        escopo_inativo = RegraFiscalEntrada.objects.create(
            nome='Escopo inativo', cenario=cenario, ncm='12345678', ativo=True,
        )
        regra_externa = RegraFiscalEntrada.objects.create(nome='Externa', cenario=outro, ativo=True)
        escopo_cruzado = RegraFiscalEntrada.objects.create(nome='Escopo cruzado', cenario=cenario, ativo=True)
        RegraFiscalEntrada.objects.filter(pk=sem_escopo.pk).update(escopo=None)
        RegraFiscalEntrada.objects.filter(pk=escopo_cruzado.pk).update(escopo=regra_externa.escopo)
        CenarioFiscalEntradaEscopo.objects.filter(pk=escopo_inativo.escopo_id).update(ativo=False)

        selecao = selecionar_regras_ddpf_v2(self.ctx['nf'])

        self.assertIsNone(selecao.erro)
        self.assertEqual([r.pk for r in selecao.regras], [correta.pk])
