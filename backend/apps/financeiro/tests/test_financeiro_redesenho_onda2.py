"""Redesenho Financeiro Onda 2: painel, inadimplência, alçadas, contratos."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.financeiro.models import (
    AprovacaoPagamento,
    ContaFinanceira,
    ContratoFinanceiro,
    PoliticaAprovacaoPagamento,
    TituloFinanceiro,
)
from apps.financeiro.painel import encargos_atraso, etapa_regua, montar_inadimplencia, montar_painel


class FinanceiroRedesenhoTests(TestCase):
    def setUp(self):
        self.hoje = timezone.localdate()
        self.empresa = Empresa.objects.create(razao_social='Empresa Teste Fin', cnpj='11222333000181')
        self.cliente = Cliente.objects.create(razao_social='Cliente Devedor', cnpj='22333444000155')
        self.fornecedor = Fornecedor.objects.create(razao_social='Fornecedor Caro', cnpj='33444555000122')
        self.user = get_user_model().objects.create_superuser(
            username='fin-admin', email='fin@teste.local', password='x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _titulo(self, tipo, numero, valor, vencimento, **kw):
        return TituloFinanceiro.objects.create(
            empresa=self.empresa, tipo=tipo, numero=numero,
            data_emissao=self.hoje - timedelta(days=40), data_vencimento=vencimento,
            valor_original=Decimal(valor), valor_aberto=Decimal(valor), **kw)

    def test_encargos_e_regua(self):
        cfg = {'multa_percentual': Decimal('2'), 'juros_mes_percentual': Decimal('1'),
               'dias_cobranca': [1, 5, 15, 30], 'dias_protesto': 30, 'dias_lembrete_antes': 3}
        multa, juros = encargos_atraso(Decimal('1000.00'), 30, cfg)
        self.assertEqual(multa, Decimal('20.00'))
        self.assertEqual(juros, Decimal('10.00'))
        self.assertEqual(etapa_regua(6, cfg), 'Cobrança 2 (D+5)')
        self.assertEqual(etapa_regua(45, cfg), 'Protesto/jurídico')

    def test_inadimplencia_agrupa_e_atualiza(self):
        self._titulo('RECEBER', 'R-1', '1000.00', self.hoje - timedelta(days=30), cliente=self.cliente)
        self._titulo('RECEBER', 'R-2', '500.00', self.hoje + timedelta(days=5), cliente=self.cliente)
        dados = montar_inadimplencia([self.empresa.id])
        self.assertEqual(dados['quantidade'], 1)
        self.assertEqual(dados['total_vencido'], '1000.00')
        self.assertEqual(dados['total_atualizado'], '1030.00')
        self.assertEqual(dados['top_devedores'][0]['cliente'], 'Cliente Devedor')
        resp = self.client.get('/api/financeiro/inadimplencia/', {'empresa': self.empresa.id})
        self.assertEqual(resp.status_code, 200)

    def test_painel_kpis_e_fluxo(self):
        self._titulo('RECEBER', 'R-3', '2000.00', self.hoje, cliente=self.cliente)
        self._titulo('PAGAR', 'P-1', '800.00', self.hoje, fornecedor=self.fornecedor)
        ContratoFinanceiro.objects.create(
            empresa=self.empresa, tipo='APLICACAO', instituicao='Banco X',
            valor_principal=Decimal('5000'), saldo_atual=Decimal('5100'), data_inicio=self.hoje)
        dados = montar_painel([self.empresa.id])
        self.assertEqual(dados['receber']['hoje']['valor'], '2000.00')
        self.assertEqual(dados['pagar']['hoje']['valor'], '800.00')
        self.assertEqual(dados['aplicacoes_saldo'], '5100.00')
        self.assertEqual(len(dados['fluxo_30_dias']), 31)
        resp = self.client.get('/api/financeiro/painel/', {'empresa': self.empresa.id})
        self.assertEqual(resp.status_code, 200)

    def test_alcada_bloqueia_baixa_sem_aprovacao_e_libera_apos(self):
        titulo = self._titulo('PAGAR', 'P-2', '9000.00', self.hoje, fornecedor=self.fornecedor)
        PoliticaAprovacaoPagamento.objects.create(
            empresa=self.empresa, valor_minimo=Decimal('5000.00'), ativa=True)
        conta = ContaFinanceira.objects.create(empresa=self.empresa, nome='Banco Teste', tipo='BANCO')
        payload = {'data_baixa': self.hoje.isoformat(), 'valor': '9000.00',
                   'forma_pagamento_codigo': 'PIX', 'conta_financeira': conta.id}
        resp = self.client.post(f'/api/financeiro/contas-pagar/{titulo.id}/baixar/', payload, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('alçada', resp.data['mensagem'])
        aprovacao = AprovacaoPagamento.objects.create(
            titulo=titulo, valor=Decimal('9000.00'), solicitado_por=self.user)
        resp = self.client.post(f'/api/financeiro/aprovacoes/{aprovacao.id}/aprovar/', {}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'APROVADA')
        resp = self.client.post(f'/api/financeiro/contas-pagar/{titulo.id}/baixar/', payload, format='json')
        self.assertEqual(resp.status_code, 200)

    def test_acao_cobranca_e_contrato_via_api(self):
        titulo = self._titulo('RECEBER', 'R-9', '700.00', self.hoje - timedelta(days=10), cliente=self.cliente)
        resp = self.client.post('/api/financeiro/acoes-cobranca/', {
            'titulo': titulo.id, 'tipo': 'COBRANCA', 'canal': 'WHATSAPP',
            'data': self.hoje.isoformat(), 'observacao': 'Cliente prometeu pagar sexta.',
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['empresa'], self.empresa.id)
        resp = self.client.post('/api/financeiro/contratos/', {
            'empresa': self.empresa.id, 'tipo': 'EMPRESTIMO', 'instituicao': 'Banco Y',
            'valor_principal': '20000.00', 'saldo_atual': '18500.00',
            'taxa_juros_mes_percentual': '1.5000', 'data_inicio': self.hoje.isoformat(),
        }, format='json')
        self.assertEqual(resp.status_code, 201)
