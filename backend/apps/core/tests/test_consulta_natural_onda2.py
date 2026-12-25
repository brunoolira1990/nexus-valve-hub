"""Consulta em linguagem natural (Onda 2, IA sem custo) — interpretador
determinístico, escopo multiempresa e RBAC por módulo."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.comercial.models import (
    FechamentoComissaoVendedor,
    PedidoVenda,
    Proposta,
    Vendedor,
)
from apps.core.consulta_natural import identificar_intencao
from apps.core.models import UsuarioEmpresaAcesso
from apps.corridas.models import Corrida
from apps.financeiro.models import TituloFinanceiro
from apps.fiscal.models import EstoqueCorrida
from apps.produtos.models import Produto
from apps.representacao.models import EmpresaRepresentada, LancamentoComissao

User = get_user_model()
URL = '/api/consulta-natural/'


class InterpretadorTests(TestCase):
    def test_reconhece_perguntas_com_e_sem_acento(self):
        casos = {
            'Qual foi o faturamento deste mês?': 'faturamento_mes',
            'quanto faturou no mes passado': 'faturamento_mes',
            'Quantas propostas estão abertas?': 'propostas_abertas',
            'pedidos a faturar': 'pedidos_a_faturar',
            'contas a receber vencidas': 'contas_receber_vencidas',
            'inadimplência de clientes': 'contas_receber_vencidas',
            'contas a pagar atrasadas': 'contas_pagar_vencidas',
            'estoque baixo': 'estoque_baixo',
            'comissões do mês': 'comissoes_mes',
        }
        for pergunta, esperado in casos.items():
            with self.subTest(pergunta=pergunta):
                self.assertEqual(identificar_intencao(pergunta).id, esperado)

    def test_prioridade_comissao_e_pedidos_sobre_faturamento(self):
        self.assertEqual(
            identificar_intencao('comissão sobre o faturamento do mês').id,
            'comissoes_mes',
        )
        self.assertEqual(
            identificar_intencao('valor dos pedidos a faturar').id,
            'pedidos_a_faturar',
        )

    def test_pergunta_fora_do_catalogo_e_none(self):
        self.assertIsNone(identificar_intencao('qual a previsão do tempo amanhã?'))
        self.assertIsNone(identificar_intencao(''))


class ConsultaNaturalBaseTests(TestCase):
    def setUp(self):
        self.hoje = timezone.localdate()
        self.inicio_mes = self.hoje.replace(day=1)
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.outra = Empresa.objects.create(
            razao_social='Outra Empresa ME', cnpj='11.111.111/0001-11',
        )
        self.cliente = Cliente.objects.create(
            razao_social='Cliente Consulta', cnpj='39053344705',
        )
        self.admin = User.objects.create_superuser('consulta_admin', 'a@test.com', 'x')
        self.client = APIClient()
        self._dados_comerciais()
        self._dados_financeiros()
        self._dados_estoque()
        self._dados_comissoes()

    def _dados_comerciais(self):
        for numero, empresa, status, valor in [
            ('PROP-N1', self.nexus, 'PENDENTE', '1000.00'),
            ('PROP-O1', self.outra, 'PENDENTE', '9000.00'),
            ('PROP-N2', self.nexus, 'CONVERTIDA', '500.00'),
        ]:
            Proposta.objects.create(
                numero=numero, cliente=self.cliente, empresa_emitente=empresa,
                data=self.hoje, validade=self.hoje + timedelta(days=15),
                status=status, valor_total=Decimal(valor),
            )
        mes_passado = self.inicio_mes - timedelta(days=1)
        for numero, empresa, status, valor, data in [
            ('PV-N1', self.nexus, 'FATURADO', '2000.00', self.hoje),
            ('PV-O1', self.outra, 'FATURADO', '7000.00', self.hoje),
            ('PV-N2', self.nexus, 'ABERTO', '3000.00', self.hoje),
            ('PV-O2', self.outra, 'ABERTO', '8000.00', self.hoje),
            ('PV-N3', self.nexus, 'FATURADO', '400.00', mes_passado),
        ]:
            PedidoVenda.objects.create(
                numero=numero, cliente=self.cliente, empresa_emitente=empresa,
                data=data, status=status, valor_total=Decimal(valor),
            )

    def _titulo(self, numero, empresa, tipo, vencimento, valor):
        return TituloFinanceiro.objects.create(
            tipo=tipo, numero=numero, cliente=self.cliente, empresa=empresa,
            data_emissao=self.hoje, data_vencimento=vencimento,
            valor_original=Decimal(valor), valor_aberto=Decimal(valor),
        )

    def _dados_financeiros(self):
        ontem = self.hoje - timedelta(days=1)
        self._titulo('CR-N1', self.nexus, 'RECEBER', ontem, '1500.00')
        self._titulo('CR-O1', self.outra, 'RECEBER', ontem, '6000.00')
        self._titulo('CR-N2', self.nexus, 'RECEBER', self.hoje + timedelta(days=10), '250.00')
        self._titulo('CP-N1', self.nexus, 'PAGAR', ontem, '700.00')

    def _produto_com_saldo(self, codigo, *, minimo, saldo, empresa_saldo):
        produto = Produto.objects.create(
            descricao=f'Produto {codigo}',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=codigo,
            unidade='PC',
            estoque_minimo=Decimal(minimo),
        )
        fornecedor = Fornecedor.objects.create(
            razao_social=f'Fornecedor {codigo}',
            cnpj=f'96.543.210/0001-{len(codigo):02d}{codigo[-1]}',
        )
        corrida = Corrida.objects.create(
            numero=f'CR-{codigo}', produto=produto, fornecedor=fornecedor,
            empresa=empresa_saldo or self.nexus,
            data_recebimento=self.hoje,
        )
        EstoqueCorrida.objects.create(
            produto=produto, corrida=corrida, saldo=Decimal(saldo),
            empresa=empresa_saldo,
        )
        return produto

    def _dados_estoque(self):
        # Abaixo do mínimo na Nexus, abaixo na outra, legado sem empresa
        # (monoempresa = Nexus) e um saudável que não pode entrar.
        self._produto_com_saldo('CN-EST-N', minimo='10', saldo='5', empresa_saldo=self.nexus)
        self._produto_com_saldo('CN-EST-O', minimo='10', saldo='1', empresa_saldo=self.outra)
        self._produto_com_saldo('CN-EST-L', minimo='10', saldo='2', empresa_saldo=None)
        self._produto_com_saldo('CN-EST-OK', minimo='10', saldo='50', empresa_saldo=self.nexus)

    def _dados_comissoes(self):
        vendedor = Vendedor.objects.create(nome='Vendedor Consulta', empresa=self.nexus)
        for empresa, liquida in [(self.nexus, '800.00'), (self.outra, '5000.00')]:
            FechamentoComissaoVendedor.objects.create(
                vendedor=vendedor, empresa=empresa, competencia=self.inicio_mes,
                base_faturada=Decimal('10000.00'),
                comissao_percentual_aplicado=Decimal('5.00'),
                comissao_bruta=Decimal(liquida), comissao_liquida=Decimal(liquida),
            )
        representada = EmpresaRepresentada.objects.create(
            razao_social='Representada Consulta', cnpj='12.345.678/0001-95',
        )
        for chave, empresa, valor, sinal in [
            ('cn-com-n1', self.nexus, '200.00', 1),
            ('cn-com-n2', self.nexus, '50.00', -1),
            ('cn-com-o1', self.outra, '9000.00', 1),
        ]:
            LancamentoComissao.objects.create(
                empresa=empresa, representada=representada,
                tipo_lancamento='CREDITO_FATURAMENTO',
                competencia_referencia=self.hoje,
                valor_comissao=Decimal(valor), sinal=sinal,
                chave_idempotencia=chave,
            )

    def _perguntar(self, pergunta, *, user=None, empresa=None):
        self.client.force_authenticate(user or self.admin)
        extra = {}
        if empresa is not None:
            extra['HTTP_X_EMPRESA_ID'] = str(empresa)
        return self.client.get(URL, {'pergunta': pergunta}, **extra)

    def _user_restrito(self, username, modulos, papel='operador'):
        user = User.objects.create_user(username, f'{username}@test.com', 'x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=user, empresa=self.nexus, papel=papel, modulos=modulos,
        )
        return user


class ConsultaNaturalRespostasTests(ConsultaNaturalBaseTests):
    def test_anonimo_e_401(self):
        resp = self.client.get(URL, {'pergunta': 'faturamento do mês'})
        self.assertEqual(resp.status_code, 401)

    def test_sem_pergunta_devolve_sugestoes(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get(URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['sugestoes']), 7)

    def test_faturamento_do_mes_e_do_mes_passado_por_empresa(self):
        resp = self._perguntar(
            'Qual foi o faturamento deste mês?', empresa=self.nexus.pk,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['reconhecida'])
        self.assertEqual(resp.data['valor_principal']['valor'], '2000.00')
        self.assertEqual(resp.data['link']['url'], '/pedidos-venda?status=FATURADO')
        self.assertIn('R$ 2.000,00', resp.data['resposta'])

        resp = self._perguntar(
            'quanto faturou no mês passado?', empresa=self.nexus.pk,
        )
        self.assertEqual(resp.data['valor_principal']['valor'], '400.00')

    def test_propostas_abertas_e_pedidos_a_faturar(self):
        resp = self._perguntar('quantas propostas abertas?', empresa=self.nexus.pk)
        self.assertEqual(resp.data['valor_principal']['valor'], 1)
        self.assertEqual(resp.data['detalhes'][0]['valor'], '1000.00')

        # Admin sem contexto = consolidado (fail-safe do Módulo 1).
        resp = self._perguntar('quantas propostas abertas?')
        self.assertEqual(resp.data['valor_principal']['valor'], 2)

        resp = self._perguntar('pedidos a faturar', empresa=self.nexus.pk)
        self.assertEqual(resp.data['valor_principal']['valor'], 1)
        self.assertEqual(resp.data['detalhes'][0]['valor'], '3000.00')

    def test_contas_vencidas_e_em_aberto(self):
        resp = self._perguntar(
            'contas a receber vencidas', empresa=self.nexus.pk,
        )
        self.assertEqual(resp.data['valor_principal']['valor'], '1500.00')
        self.assertEqual(resp.data['detalhes'][0]['valor'], 1)
        self.assertEqual(resp.data['itens'][0]['titulo'], 'Título CR-N1')

        # Sem "vencidas": total em aberto, rotulado como em aberto.
        resp = self._perguntar('quanto tenho a receber?', empresa=self.nexus.pk)
        self.assertEqual(resp.data['valor_principal']['valor'], '1750.00')
        self.assertIn('em aberto', resp.data['resposta'])

        resp = self._perguntar('contas a pagar vencidas', empresa=self.nexus.pk)
        self.assertEqual(resp.data['valor_principal']['valor'], '700.00')

    def test_estoque_baixo_isola_empresa_e_legado_e_da_padrao(self):
        resp = self._perguntar('estoque baixo', empresa=self.nexus.pk)
        # Produto da Nexus + legado sem empresa (monoempresa).
        self.assertEqual(resp.data['valor_principal']['valor'], 2)

        resp = self._perguntar('estoque baixo', empresa=self.outra.pk)
        # Só o da outra empresa; o legado não vaza para ela.
        self.assertEqual(resp.data['valor_principal']['valor'], 1)
        self.assertIn('CN-EST-O', resp.data['itens'][0]['titulo'])

    def test_comissoes_do_mes_soma_vendedor_e_representacao(self):
        resp = self._perguntar('comissões deste mês', empresa=self.nexus.pk)
        # 800 (vendedor) + 200 - 50 (representação) = 950.
        self.assertEqual(resp.data['valor_principal']['valor'], '950.00')
        self.assertEqual(len(resp.data['detalhes']), 2)

    def test_pergunta_desconhecida_responde_o_que_sabe(self):
        resp = self._perguntar('qual a previsão do tempo?', empresa=self.nexus.pk)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.data['reconhecida'])
        self.assertIn('Ainda não sei responder', resp.data['resposta'])
        self.assertEqual(len(resp.data['sugestoes']), 7)

    def test_pergunta_muito_longa_e_400(self):
        resp = self._perguntar('faturamento ' + 'x' * 400)
        self.assertEqual(resp.status_code, 400)


class ConsultaNaturalRbacTests(ConsultaNaturalBaseTests):
    def test_restrito_consolidado_nao_vaza_outra_empresa(self):
        user = self._user_restrito('cn_restrito', ['comercial', 'financeiro'])
        resp = self._perguntar(
            'faturamento deste mês', user=user, empresa='todas',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['valor_principal']['valor'], '2000.00')
        self.assertEqual(resp.data['escopo']['empresa_ids'], [self.nexus.pk])

    def test_restrito_pedindo_empresa_sem_acesso_e_403(self):
        user = self._user_restrito('cn_sem_empresa', ['comercial'])
        resp = self._perguntar(
            'faturamento deste mês', user=user, empresa=self.outra.pk,
        )
        self.assertEqual(resp.status_code, 403)

    def test_modulo_sem_permissao_403_e_fora_das_sugestoes(self):
        user = self._user_restrito('cn_so_financeiro', ['financeiro'])
        resp = self._perguntar(
            'faturamento deste mês', user=user, empresa=self.nexus.pk,
        )
        self.assertEqual(resp.status_code, 403)

        resp = self._perguntar(
            'contas a receber vencidas', user=user, empresa=self.nexus.pk,
        )
        self.assertEqual(resp.status_code, 200)
        intencoes = {s['intencao'] for s in resp.data['sugestoes']}
        self.assertEqual(
            intencoes, {'contas_receber_vencidas', 'contas_pagar_vencidas'},
        )

        resp = self._perguntar('pergunta qualquer sem sentido', user=user)
        self.assertFalse(resp.data['reconhecida'])
        self.assertNotIn('faturamento', resp.data['resposta'])

    def test_comissoes_respeita_modulo_de_cada_parte(self):
        so_comercial = self._user_restrito('cn_com_comercial', ['comercial'])
        resp = self._perguntar(
            'comissões do mês', user=so_comercial, empresa=self.nexus.pk,
        )
        self.assertEqual(resp.data['valor_principal']['valor'], '800.00')
        self.assertEqual(len(resp.data['detalhes']), 1)

        so_rep = self._user_restrito('cn_com_rep', ['representacao'])
        resp = self._perguntar(
            'comissões do mês', user=so_rep, empresa=self.nexus.pk,
        )
        self.assertEqual(resp.data['valor_principal']['valor'], '150.00')
        self.assertEqual(resp.data['link']['url'], '/representacao/fechamentos')

    def test_visualizador_pode_perguntar(self):
        user = self._user_restrito(
            'cn_visualizador', ['comercial'], papel='visualizador',
        )
        resp = self._perguntar(
            'faturamento deste mês', user=user, empresa=self.nexus.pk,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['valor_principal']['valor'], '2000.00')
