"""Onda 2, Modulo 11 - Contabil + SPED: partida dobrada, relatorios, ECD."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.contabil.contabil_onda2 import (
    semear_plano_referencial,
    validar_arquivo_sped,
)
from apps.contabil.models import (
    LancamentoContabil,
    MapeamentoContabil,
    ObrigacaoSped,
    PlanoConta,
)
from apps.financeiro.models import BaixaFinanceira, TituloFinanceiro
from apps.fiscal.models import NFeEntrada, NFeSaida

User = get_user_model()
HOJE = date.today()


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class ContabilSpedOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminm11', 'a@m11.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.emp = Empresa.objects.create(
            razao_social='Nexus M11', cnpj=_cnpj(), uf='SP', ie='123456789',
        )
        self.emp2 = Empresa.objects.create(
            razao_social='Outra M11', cnpj=_cnpj(), uf='RJ',
        )
        semear_plano_referencial(empresa=self.emp)
        self.conta = {
            c.codigo: c for c in PlanoConta.objects.all()
        }

    def _headers(self, empresa=None):
        return {'HTTP_X_EMPRESA_ID': str((empresa or self.emp).id)}

    def _criar_lancamento(self, postar=True, valor='1000.00', **extra):
        dados = {
            'data': HOJE.isoformat(),
            'historico': 'Venda manual M11',
            'postar': postar,
            'partidas': [
                {'conta': self.conta['1.1.02.001'].id, 'tipo': 'D', 'valor': valor},
                {'conta': self.conta['3.1.01.001'].id, 'tipo': 'C', 'valor': valor},
            ],
        }
        dados.update(extra)
        return self.client.post(
            '/api/contabil/lancamentos-contabeis/', dados,
            format='json', **self._headers(),
        )

    def test_seed_plano_referencial_e_mapeamentos_idempotente(self):
        resultado = semear_plano_referencial(empresa=self.emp)
        self.assertEqual(resultado['criadas'], 0)
        self.assertEqual(resultado['mapeamentos_criados'], 0)
        self.assertEqual(
            MapeamentoContabil.objects.filter(empresa=self.emp).count(), 5,
        )
        clientes = PlanoConta.objects.get(codigo='1.1.02.001')
        self.assertTrue(clientes.analitica)
        self.assertEqual(clientes.natureza, 'D')
        self.assertTrue(clientes.conta_referencial)

    def test_lancamento_balanceado_posta_e_desbalanceado_recusa(self):
        resp = self._criar_lancamento()
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data['status'], 'POSTADO')
        self.assertEqual(Decimal(resp.data['valor_total']), Decimal('1000.00'))
        self.assertEqual(len(resp.data['partidas']), 2)

        resp = self.client.post(
            '/api/contabil/lancamentos-contabeis/',
            {
                'data': HOJE.isoformat(), 'historico': 'Errado',
                'partidas': [
                    {'conta': self.conta['1.1.02.001'].id, 'tipo': 'D', 'valor': '10'},
                    {'conta': self.conta['3.1.01.001'].id, 'tipo': 'C', 'valor': '9'},
                ],
            },
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)

        resp = self.client.post(
            '/api/contabil/lancamentos-contabeis/',
            {
                'data': HOJE.isoformat(), 'historico': 'Sintetica',
                'partidas': [
                    {'conta': self.conta['1.1'].id, 'tipo': 'D', 'valor': '10'},
                    {'conta': self.conta['3.1.01.001'].id, 'tipo': 'C', 'valor': '10'},
                ],
            },
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)

    def test_estorno_gera_inverso_e_trava_exclusao(self):
        lancamento_id = self._criar_lancamento().data['id']
        resp = self.client.delete(
            f'/api/contabil/lancamentos-contabeis/{lancamento_id}/',
            **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            f'/api/contabil/lancamentos-contabeis/{lancamento_id}/estornar/',
            {'motivo': 'Duplicado'}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['origem'], 'ESTORNO')
        original = LancamentoContabil.objects.get(pk=lancamento_id)
        self.assertEqual(original.status, 'ESTORNADO')
        dre = self.client.get(
            '/api/contabil/relatorios/dre/',
            {'ano': HOJE.year, 'mes': HOJE.month}, **self._headers(),
        )
        self.assertEqual(Decimal(dre.data['resultado']), Decimal('0.00'))

    def test_balancete_dre_balanco_e_razao(self):
        self._criar_lancamento(valor='2000.00')
        self.client.post(
            '/api/contabil/lancamentos-contabeis/',
            {
                'data': HOJE.isoformat(), 'historico': 'Capital',
                'postar': True,
                'partidas': [
                    {'conta': self.conta['1.1.01.002'].id, 'tipo': 'D', 'valor': '5000'},
                    {'conta': self.conta['2.3.01.001'].id, 'tipo': 'C', 'valor': '5000'},
                ],
            },
            format='json', **self._headers(),
        )
        params = {'ano': HOJE.year, 'mes': HOJE.month}
        balancete = self.client.get(
            '/api/contabil/relatorios/balancete/', params, **self._headers(),
        )
        self.assertEqual(balancete.status_code, 200, balancete.content)
        self.assertEqual(
            Decimal(balancete.data['totais']['debitos']),
            Decimal(balancete.data['totais']['creditos']),
        )
        dre = self.client.get(
            '/api/contabil/relatorios/dre/', params, **self._headers(),
        )
        self.assertEqual(Decimal(dre.data['resultado']), Decimal('2000.00'))
        balanco = self.client.get(
            '/api/contabil/relatorios/balanco/', params, **self._headers(),
        )
        self.assertTrue(balanco.data['confere'], balanco.data)
        self.assertEqual(
            Decimal(balanco.data['total_ativo']), Decimal('7000.00'),
        )
        razao = self.client.get(
            '/api/contabil/relatorios/razao/',
            {**params, 'conta': self.conta['1.1.02.001'].id},
            **self._headers(),
        )
        self.assertEqual(Decimal(razao.data['saldo_final']), Decimal('2000.00'))

    def test_automaticos_nfe_e_baixa_idempotentes(self):
        cliente = Cliente.objects.create(
            razao_social='Cliente M11', nome_fantasia='Cliente M11',
            cnpj=_cnpj(), uf='SP',
        )
        fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor M11', cnpj=_cnpj(), uf='SP',
        )
        NFeSaida.objects.create(
            numero='1001', numero_nfe='1001', cliente=cliente, data=HOJE,
            valor_total=Decimal('3000'), empresa_emitente=self.emp,
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
        )
        NFeEntrada.objects.create(
            numero='2002', fornecedor=fornecedor, data=HOJE,
            valor_total=Decimal('1200'),
            status_operacional='AUTORIZADA_PRODUCAO',
        )
        titulo = TituloFinanceiro.objects.create(
            empresa=self.emp, tipo='RECEBER', numero='TIT-M11-1',
            cliente=cliente, data_emissao=HOJE, data_vencimento=HOJE,
            valor_original=Decimal('3000'), valor_aberto=Decimal('0'),
        )
        BaixaFinanceira.objects.create(
            empresa=self.emp, titulo=titulo, data_baixa=HOJE,
            valor=Decimal('3000'),
        )
        dados = {'ano': HOJE.year, 'mes': HOJE.month}
        resp = self.client.post(
            '/api/contabil/lancamentos-contabeis/gerar-automaticos/',
            dados, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['criados'], 3, resp.data)
        resp = self.client.post(
            '/api/contabil/lancamentos-contabeis/gerar-automaticos/',
            dados, format='json', **self._headers(),
        )
        self.assertEqual(resp.data['criados'], 0)
        self.assertEqual(resp.data['existentes'], 3)
        self.assertEqual(
            LancamentoContabil.objects.filter(empresa=self.emp).count(), 3,
        )

    def test_periodo_fechado_bloqueia_postagem(self):
        resp = self.client.post(
            '/api/contabil/periodos/fechar/',
            {'ano': HOJE.year, 'mes': HOJE.month},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        resp = self._criar_lancamento(postar=True)
        self.assertEqual(resp.status_code, 400)

    def test_ecd_gera_valida_baixa_e_mascara_cnpj(self):
        self._criar_lancamento()
        resp = self.client.post(
            '/api/contabil/obrigacoes-sped/',
            {'tipo': 'ECD', 'ano': HOJE.year, 'mes': HOJE.month},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertIn('***', resp.data['empresa_cnpj'])
        self.assertTrue(resp.data['prazo'])
        obrigacao_id = resp.data['id']
        resp = self.client.post(
            f'/api/contabil/obrigacoes-sped/{obrigacao_id}/gerar/',
            {}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['status'], 'VALIDADO')
        self.assertTrue(resp.data['validacao']['ok'], resp.data['validacao'])
        self.assertTrue(resp.data['hash_arquivo'])
        download = self.client.get(
            f'/api/contabil/obrigacoes-sped/{obrigacao_id}/baixar/',
            **self._headers(),
        )
        conteudo = download.content.decode('utf-8')
        self.assertIn('|0000|LECD|', conteudo)
        self.assertIn('|I250|', conteudo)
        self.assertTrue(validar_arquivo_sped(conteudo)['ok'])
        resp = self.client.post(
            f'/api/contabil/obrigacoes-sped/{obrigacao_id}/marcar-entregue/',
            {'observacao': 'Entregue pelo contador'},
            format='json', **self._headers(),
        )
        self.assertEqual(resp.data['status'], 'ENTREGUE')

    def test_efd_sem_apuracao_fechada_e_tipo_sem_geracao(self):
        obrigacao = ObrigacaoSped.objects.create(
            empresa=self.emp, tipo='EFD_ICMS_IPI', ano=HOJE.year, mes=HOJE.month,
        )
        resp = self.client.post(
            f'/api/contabil/obrigacoes-sped/{obrigacao.id}/gerar/',
            {}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)
        obrigacao2 = ObrigacaoSped.objects.create(
            empresa=self.emp, tipo='ECF', ano=HOJE.year, mes=12,
        )
        resp = self.client.post(
            f'/api/contabil/obrigacoes-sped/{obrigacao2.id}/gerar/',
            {}, format='json', **self._headers(),
        )
        self.assertEqual(resp.status_code, 400)

    def test_painel_e_escopo_empresa(self):
        self._criar_lancamento()
        painel = self.client.get(
            '/api/contabil/lancamentos-contabeis/painel/',
            {'ano': HOJE.year, 'mes': HOJE.month}, **self._headers(),
        )
        self.assertEqual(painel.status_code, 200, painel.content)
        self.assertEqual(painel.data['kpis']['postados'], 1)
        self.assertEqual(painel.data['kpis']['mapeamentos_faltantes'], 0)
        lista_outra = self.client.get(
            '/api/contabil/lancamentos-contabeis/', **self._headers(self.emp2),
        )
        resultados = (
            lista_outra.data.get('results', lista_outra.data)
            if isinstance(lista_outra.data, dict) else lista_outra.data
        )
        self.assertEqual(len(resultados), 0)

    def test_validador_detecta_contador_errado(self):
        conteudo = '|0000|X|\r\n|9900|0000|5|\r\n|9999|3|\r\n'
        resultado = validar_arquivo_sped(conteudo)
        self.assertFalse(resultado['ok'])
        self.assertTrue(any('9900' in e for e in resultado['erros']))
