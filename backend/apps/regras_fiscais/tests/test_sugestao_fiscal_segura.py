"""Contrato read-only e isolamento da sugestão fiscal de entrada."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.fiscal.models import ItemConferenciaFiscalOverride, NFeEntradaConferencia
from apps.fiscal.tests.test_aplicacao_estoque_conferencia import _cnpj, _setup_conferencia
from apps.regras_fiscais.entrada_fiscal import avaliar_item_entrada_fiscal, montar_contexto_fiscal_entrada
from apps.regras_fiscais.models import CenarioFiscalEntrada, CenarioFiscalEntradaEscopo, RegraFiscalEntrada
from apps.regras_fiscais.sugestao_fiscal_segura import gerar_sugestao_fiscal_seguro


class SugestaoFiscalSeguraTests(TestCase):
    def setUp(self):
        self.ctx = _setup_conferencia('SG')
        self.empresa = Empresa.objects.create(razao_social='Destinatária SG', cnpj=_cnpj(), uf='RJ')
        self.outra = Empresa.objects.create(razao_social='Outra SG', cnpj=_cnpj(), uf='SP')
        nf = self.ctx['nf']
        nf.empresa_destinataria = self.empresa
        nf.save(update_fields=['empresa_destinataria'])
        conf = self.ctx['conf']
        conf.finalidade_entrada = NFeEntradaConferencia.FinalidadeEntrada.COMPRA_REVENDA
        conf.save(update_fields=['finalidade_entrada'])
        xml = self.ctx['linha'].item_nfe_historico
        xml.imposto_json = {'ICMS': {'ICMS00': {'CST': '00', 'vICMS': '0.00'}}}
        xml.save(update_fields=['imposto_json'])
        self.cenario = CenarioFiscalEntrada.objects.create(nome='Destinatária', empresa=self.empresa, ativo=True)
        self.admin = get_user_model().objects.create_superuser('sg_admin', 'sg@example.com', 'x')
        self.user = get_user_model().objects.create_user('sg_sem_permissao', password='x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url = reverse('conferencia-item-fiscal-decisao-fiscal', kwargs={'pk': self.ctx['linha'].pk})

    def _regra(self, **kwargs):
        dados = {
            'nome': 'Regra própria', 'cenario': self.cenario, 'cfop_origem': '5102',
            'ncm': '84818099', 'cfop_entrada': '2102', 'cst_icms_esperado': '60',
            'aliquota_icms': Decimal('0'),
        }
        dados.update(kwargs)
        return RegraFiscalEntrada.objects.create(**dados)

    def _get(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200, resp.content)
        return resp.json()

    def test_t1_empresa_ausente_bloqueia_sem_fallback(self):
        self.ctx['nf'].empresa_destinataria = None
        self.ctx['nf'].save(update_fields=['empresa_destinataria'])
        data = self._get()
        self.assertIsNone(data['sugestao'])
        self.assertEqual(data['situacao_atual']['motivo'], 'EMPRESA_NAO_IDENTIFICADA')

    def test_t2_cenario_ausente_ou_multiplo_bloqueia(self):
        self.cenario.ativo = False
        self.cenario.save(update_fields=['ativo'])
        data = self._get()
        self.assertIsNone(data['sugestao'])
        self.assertEqual(data['situacao_atual']['motivo'], 'CENARIO_ATIVO_INEXISTENTE')
        self.cenario.ativo = True
        self.cenario.save(update_fields=['ativo'])
        CenarioFiscalEntrada.objects.create(nome='Segundo', empresa=self.empresa, ativo=True)
        data = self._get()
        self.assertIsNone(data['sugestao'])
        self.assertEqual(data['situacao_atual']['motivo'], 'MULTIPLOS_CENARIOS_ATIVOS')

    def test_t3_somente_regra_da_empresa_exclui_global_orfa_e_outra(self):
        propria = self._regra()
        outro = CenarioFiscalEntrada.objects.create(nome='Outro', empresa=self.outra, ativo=True)
        self._regra(nome='Mais específica outra empresa', cenario=outro, produto=self.ctx['prod'])
        orfa = self._regra(nome='Órfã', produto=self.ctx['prod'])
        RegraFiscalEntrada.objects.filter(pk=orfa.pk).update(cenario=None, escopo=None)
        data = self._get()
        self.assertEqual(data['sugestao']['regras_equivalentes'], [propria.pk])
        self.assertEqual(data['sugestao']['cenario_id'], self.cenario.pk)

    def test_contexto_outra_empresa_nao_e_autorizado(self):
        self._regra()
        contexto = montar_contexto_fiscal_entrada(self.ctx['conf'], self.outra.pk)
        data = gerar_sugestao_fiscal_seguro(self.ctx['linha'], contexto)
        self.assertIsNone(data['sugestao'])
        self.assertEqual(data['situacao_atual']['motivo'], 'EMPRESA_DIVERGENTE')

    def test_uf_tipo_e_produto_ausentes_bloqueiam_sem_regra_generica(self):
        self._regra(nome='Geral', cfop_origem='', ncm='')
        self.empresa.uf = ''
        self.empresa.save(update_fields=['uf'])
        self.assertEqual(self._get()['situacao_atual']['motivo'], 'UF_NAO_IDENTIFICADA')
        self.empresa.uf = 'RJ'
        self.empresa.save(update_fields=['uf'])
        self.ctx['forn'].uf = ''
        self.ctx['forn'].save(update_fields=['uf'])
        self.assertEqual(self._get()['situacao_atual']['motivo'], 'UF_NAO_IDENTIFICADA')
        self.ctx['forn'].uf = 'SP'
        self.ctx['forn'].save(update_fields=['uf'])
        conf = self.ctx['conf']
        for finalidade in (
            NFeEntradaConferencia.FinalidadeEntrada.OUTROS,
            NFeEntradaConferencia.FinalidadeEntrada.CONSUMO_PROPRIIO,
            NFeEntradaConferencia.FinalidadeEntrada.INDUSTRIALIZACAO,
        ):
            conf.finalidade_entrada = finalidade
            conf.save(update_fields=['finalidade_entrada'])
            self.assertEqual(self._get()['situacao_atual']['motivo'], 'TIPO_OPERACAO_NAO_IDENTIFICADO')
        conf.finalidade_entrada = NFeEntradaConferencia.FinalidadeEntrada.COMPRA_REVENDA
        conf.save(update_fields=['finalidade_entrada'])
        linha = self.ctx['linha']
        linha.produto = None
        linha.save(update_fields=['produto'])
        self.assertEqual(self._get()['situacao_atual']['motivo'], 'PRODUTO_NAO_VINCULADO')

    def test_empate_com_valores_diferentes_nao_desempata_por_cst_prioridade_ou_id(self):
        uma = self._regra(prioridade=900, cst_icms_esperado='00')
        outra = self._regra(nome='Diferente', prioridade=1, cst_icms_esperado='60')
        data = self._get()
        self.assertIsNone(data['sugestao'])
        self.assertEqual(data['situacao_atual']['motivo'], 'REGRAS_EMPATADAS_COM_VALORES_DIFERENTES')
        self.assertEqual({c['regra_id'] for c in data['ambiguidade']}, {uma.pk, outra.pk})

    def test_empate_equivalente_relaciona_todas_regras_sem_escolher_id(self):
        uma = self._regra()
        outra = self._regra(nome='Equivalente', prioridade=99)
        data = self._get()
        self.assertEqual(set(data['sugestao']['regras_equivalentes']), {uma.pk, outra.pk})
        self.assertEqual(data['ambiguidade'], [])

    def test_xml_integro_zero_ausencia_e_sem_conversao_ou_overrides(self):
        regra = self._regra()
        linha = self.ctx['linha']
        linha.ncm_efetivo = '12345678'
        linha.cst_icms_efetivo = '99'
        linha.save(update_fields=['ncm_efetivo', 'cst_icms_efetivo'])
        data = self._get()
        self.assertEqual(data['fato_xml']['produto']['NCM'], '84818099')
        icms = data['fato_xml']['imposto']['ICMS']['ICMS00']
        self.assertEqual(icms['CST'], '00')
        self.assertEqual(icms['vICMS'], '0.00')
        self.assertNotIn('vBC', icms)
        self.assertEqual(data['sugestao']['regras_equivalentes'], [regra.pk])
        self.assertEqual(data['sugestao']['valores']['cst_icms_esperado'], '60')
        self.assertEqual(data['sugestao']['valores']['aliquota_icms'], '0.0000')
        self.assertIsNone(data['sugestao']['valores']['aliquota_ipi'])
        self.assertEqual(data['situacao_atual']['campos_efetivos']['cst_icms_efetivo'], '99')

    def test_motor_principal_nao_converte_sugestao_nem_override_em_decisao(self):
        from apps.fiscal.conferencia_pedido import avaliar_elegibilidade_estoque_item_conferencia

        regra = self._regra(movimenta_estoque=False)
        linha = self.ctx['linha']
        linha.ncm_efetivo = '12345678'
        linha.save(update_fields=['ncm_efetivo'])
        contexto = montar_contexto_fiscal_entrada(self.ctx['conf'], self.empresa.pk)
        with CaptureQueriesContext(connection) as queries:
            resultado = avaliar_item_entrada_fiscal(linha, contexto, [regra])
        self.assertEqual(resultado['status'], 'BLOQUEADO')
        self.assertFalse(resultado['decisao_fiscal_confirmada'])
        self.assertIsNone(resultado['movimenta_estoque'])
        self.assertIsNone(resultado['regra_id'])
        self.assertEqual(resultado['ncm_nf'], '84818099')
        self.assertEqual(resultado['sugestao_fiscal']['sugestao']['regras_equivalentes'], [regra.pk])
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))
                             for q in queries.captured_queries))
        elegibilidade = avaliar_elegibilidade_estoque_item_conferencia(
            linha, resultado_fiscal=resultado, divergencias_aceitas=True,
        )
        self.assertEqual(elegibilidade['status'], 'BLOQUEADO')
        self.assertIn('decisao_fiscal_ausente', elegibilidade['motivos'])

    def test_sugestao_nao_autoriza_aplicar_estoque_mesmo_com_alertas_confirmados(self):
        from apps.fiscal.aplicacao_estoque_conferencia import aplicar_estoque_fisico_conferencia
        from apps.fiscal.models import EstoqueCorrida

        self._regra(movimenta_estoque=True)
        resultado = aplicar_estoque_fisico_conferencia(self.ctx['conf'], confirmar_alertas=True)
        self.assertFalse(resultado['aplicado'])
        self.assertTrue(resultado['pendencias'])
        self.assertFalse(EstoqueCorrida.objects.filter(produto=self.ctx['prod']).exists())
        self.ctx['conf'].refresh_from_db()
        self.assertIsNone(self.ctx['conf'].estoque_aplicado_em)

    def test_permissao_fiscal_obrigatoria(self):
        self.assertEqual(self.url, f"/api/conferencia/items/{self.ctx['linha'].pk}/decisao-fiscal/")
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_get_sem_cenario_nao_cria_cenario_nem_vincula_orfa(self):
        orfa = RegraFiscalEntrada.objects.get(nome='R-SG')
        RegraFiscalEntrada.objects.filter(pk=orfa.pk).update(cenario=None, escopo=None)
        self.cenario.ativo = False
        self.cenario.save(update_fields=['ativo'])
        antes = (
            list(CenarioFiscalEntrada.objects.order_by('pk').values()),
            list(CenarioFiscalEntradaEscopo.objects.order_by('pk').values()),
            list(RegraFiscalEntrada.objects.order_by('pk').values()),
        )
        with CaptureQueriesContext(connection) as queries:
            data = self._get()
        depois = (
            list(CenarioFiscalEntrada.objects.order_by('pk').values()),
            list(CenarioFiscalEntradaEscopo.objects.order_by('pk').values()),
            list(RegraFiscalEntrada.objects.order_by('pk').values()),
        )
        self.assertEqual(data['situacao_atual']['motivo'], 'CENARIO_ATIVO_INEXISTENTE')
        self.assertEqual(antes, depois)
        self.assertTrue(all(q['sql'].lstrip().upper().startswith('SELECT') for q in queries.captured_queries))

    def test_ncm_exato_nao_aceita_prefixo_e_xml_invalido_nao_usa_regra_geral(self):
        regra = self._regra(ncm='84818099')
        xml = self.ctx['linha'].item_nfe_historico
        xml.prod_json = {**xml.prod_json, 'NCM': '848180990'}
        xml.save(update_fields=['prod_json'])
        data = self._get()
        self.assertIsNone(data['sugestao'])
        self.assertEqual(data['situacao_atual']['motivo'], 'CFOP_OU_NCM_XML_INVALIDO')
        RegraFiscalEntrada.objects.filter(pk=regra.pk).update(ncm='848180991')
        xml.prod_json = {**xml.prod_json, 'NCM': '84818099'}
        xml.save(update_fields=['prod_json'])
        self.assertEqual(self._get()['situacao_atual']['motivo'], 'REGRA_NAO_ENCONTRADA')

    def test_get_nao_escreve_nem_faz_bootstrap(self):
        self._regra()
        antes = (
            list(CenarioFiscalEntrada.objects.order_by('pk').values()),
            list(CenarioFiscalEntradaEscopo.objects.order_by('pk').values()),
            list(RegraFiscalEntrada.objects.order_by('pk').values()),
            list(ItemConferenciaFiscalOverride.objects.order_by('pk').values()),
            list(type(self.ctx['linha']).objects.order_by('pk').values()),
        )
        with CaptureQueriesContext(connection) as queries:
            data = self._get()
        depois = (
            list(CenarioFiscalEntrada.objects.order_by('pk').values()),
            list(CenarioFiscalEntradaEscopo.objects.order_by('pk').values()),
            list(RegraFiscalEntrada.objects.order_by('pk').values()),
            list(ItemConferenciaFiscalOverride.objects.order_by('pk').values()),
            list(type(self.ctx['linha']).objects.order_by('pk').values()),
        )
        self.assertIsNotNone(data['sugestao'])
        self.assertEqual(antes, depois)
        self.assertTrue(queries.captured_queries)
        self.assertTrue(all(q['sql'].lstrip().upper().startswith('SELECT') for q in queries.captured_queries))

    def test_decidir_fiscal_confirmar_ajustar_ambiguidade_revisao_e_trava_estoque(self):
        from django.utils import timezone
        from apps.produtos.models import Produto

        regra = self._regra(cfop_entrada='2102', cst_icms_esperado='60', aliquota_icms=Decimal('0'))
        url_decidir = reverse('conferencia-item-fiscal-decidir-fiscal', kwargs={'pk': self.ctx['linha'].pk})

        # Inicialmente PENDENTE_DECISAO
        inicial = self._get()
        self.assertEqual(inicial['situacao_atual']['situacao'], 'PENDENTE_DECISAO')
        self.assertEqual(inicial['sugestao']['origem'], 'REGRA_ESPECIFICA')

        # Primeira alteração manual (sem decisão prévia) aceita motivo vazio -> AJUSTADO
        resp_primeiro_ajuste = self.client.post(
            url_decidir,
            {'valores': {'cfop_entrada': '2556', 'cst_icms': '00', 'aliquota_icms': '18'}},
            format='json',
        )
        self.assertEqual(resp_primeiro_ajuste.status_code, 200, resp_primeiro_ajuste.content)
        self.assertEqual(resp_primeiro_ajuste.json()['situacao_atual']['situacao'], 'AJUSTADO')

        # Confirmar sugestão sem alterar -> CONFIRMADO
        resp = self.client.post(
            url_decidir,
            {'valores': {'cfop_entrada': '2102', 'cst_icms': '60', 'aliquota_icms': '0'}},
            format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(body['situacao_atual']['situacao'], 'CONFIRMADO')
        self.assertEqual(body['decisao_humana']['regra_id'], regra.pk)
        self.assertTrue(body['resultado_fiscal']['decisao_fiscal_confirmada'])

        # Revisão (já existe decisão prévia): alterar manualmente sem motivo -> 400 MOTIVO_OBRIGATORIO
        resp_sem_motivo = self.client.post(
            url_decidir,
            {'valores': {'cfop_entrada': '2556', 'cst_icms': '00', 'aliquota_icms': '18'}},
            format='json',
        )
        self.assertEqual(resp_sem_motivo.status_code, 400)
        self.assertEqual(resp_sem_motivo.json()['code'], 'MOTIVO_OBRIGATORIO')

        # Alterar manualmente com motivo -> AJUSTADO
        resp_ajustado = self.client.post(
            url_decidir,
            {
                'valores': {'cfop_entrada': '2556', 'cst_icms': '00', 'aliquota_icms': '18'},
                'motivo': 'Uso e consumo validado pelo fiscal',
            },
            format='json',
        )
        self.assertEqual(resp_ajustado.status_code, 200, resp_ajustado.content)
        self.assertEqual(resp_ajustado.json()['situacao_atual']['situacao'], 'AJUSTADO')

        # Alterar produto -> REVISAO_NECESSARIA
        outro_prod = Produto.objects.create(
            codigo_completo='SG-OUTRO',
            descricao='Outro produto SG',
            familia=self.ctx['prod'].familia,
        )
        self.ctx['linha'].produto = outro_prod
        self.ctx['linha'].save(update_fields=['produto'])
        revisao = self._get()
        self.assertEqual(revisao['situacao_atual']['situacao'], 'REVISAO_NECESSARIA')
        self.assertIn('Produto alterado', revisao['situacao_atual']['motivo_revisao'])

        # Resolver ambiguidade
        self.ctx['linha'].produto = self.ctx['prod']
        self.ctx['linha'].save(update_fields=['produto'])
        outra_regra = self._regra(nome='Concorrente', cfop_entrada='2403', cst_icms_esperado='60')
        amb = self._get()
        self.assertEqual(len(amb['ambiguidade']), 2)
        resp_amb = self.client.post(
            url_decidir,
            {
                'regra_id': outra_regra.pk,
                'valores': {'cfop_entrada': '2403', 'cst_icms': '60', 'aliquota_icms': '0'},
            },
            format='json',
        )
        self.assertEqual(resp_amb.status_code, 200, resp_amb.content)
        self.assertEqual(resp_amb.json()['situacao_atual']['situacao'], 'CONFIRMADO')
        self.assertEqual(resp_amb.json()['decisao_humana']['origem'], 'RESOLUCAO_AMBIGUIDADE')

        # Trava global de estoque -> BLOQUEADO_ESTOQUE e 409 inclusive para superuser
        self.ctx['linha'].estoque_aplicado_em = timezone.now()
        self.ctx['linha'].save(update_fields=['estoque_aplicado_em'])
        bloq = self._get()
        self.assertEqual(bloq['situacao_atual']['situacao'], 'BLOQUEADO_ESTOQUE')
        resp_bloq = self.client.post(
            url_decidir,
            {'valores': {'cfop_entrada': '2102'}},
            format='json',
        )
        self.assertEqual(resp_bloq.status_code, 409)
        self.assertEqual(resp_bloq.json()['code'], 'ESTOQUE_JA_APLICADO')
