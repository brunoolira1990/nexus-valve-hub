"""Multiempresa total — representação: isolamento por X-Empresa-Id e consolidado."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.representacao.models import (
    EmpresaRepresentada,
    LancamentoComissao,
    SequenciaRepresentacao,
)
from apps.representacao.services.numeracao import alocar_numero_representacao

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'  # fictício, só neste teste
CNPJ_REPRESENTADA = '04252011000110'


def _ids(resp):
    dados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
    return {item['id'] for item in dados}


class MultiempresaTotalRepresentacaoTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(
            username='admin_me_rep', password='x', is_superuser=True
        )
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS
        )
        self.outra = Empresa.objects.create(
            razao_social='Outra Prestadora ME', cnpj=CNPJ_OUTRA
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='Fabricante Representada ME', cnpj=CNPJ_REPRESENTADA
        )
        self.lanc_nexus = self._lancamento(self.nexus, 'me-total-nexus')
        self.lanc_outra = self._lancamento(self.outra, 'me-total-outra')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def _lancamento(self, empresa, chave):
        return LancamentoComissao.objects.create(
            empresa=empresa,
            representada=self.representada,
            tipo_lancamento=LancamentoComissao.TipoLancamento.CREDITO_FATURAMENTO,
            competencia_referencia=date(2026, 12, 1),
            valor_base_calculo=Decimal('1000.00'),
            aliquota_aplicada=Decimal('5.0000'),
            valor_comissao=Decimal('50.00'),
            chave_idempotencia=chave,
        )

    def test_isolamento_por_header_x_empresa_id(self):
        resp = self.client.get(
            '/api/representacao/lancamentos-comissao/',
            HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_ids(resp), {self.lanc_outra.pk})

        resp = self.client.get(
            '/api/representacao/lancamentos-comissao/',
            HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_ids(resp), {self.lanc_nexus.pk})

    def test_consolidado_todas_e_query_empresa(self):
        resp = self.client.get(
            '/api/representacao/lancamentos-comissao/',
            HTTP_X_EMPRESA_ID='todas',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_ids(resp), {self.lanc_nexus.pk, self.lanc_outra.pk})

        resp = self.client.get(
            '/api/representacao/lancamentos-comissao/', {'empresa': 'todas'}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_ids(resp), {self.lanc_nexus.pk, self.lanc_outra.pk})

        resp = self.client.get(
            '/api/representacao/lancamentos-comissao/', {'empresa': self.nexus.pk}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_ids(resp), {self.lanc_nexus.pk})

    def test_dashboard_respeita_empresa_ativa_e_consolidado(self):
        resp = self.client.get(
            '/api/representacao/dashboard/', HTTP_X_EMPRESA_ID=str(self.outra.pk)
        )
        self.assertEqual(resp.status_code, 200)
        # Só o lançamento da outra empresa entra na agregação de comissões.
        self.assertEqual(resp.data['filtros_aplicados']['empresa'], self.outra.pk)

        resp = self.client.get(
            '/api/representacao/dashboard/', HTTP_X_EMPRESA_ID='todas'
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.data['filtros_aplicados']['empresa'])

    def test_numeracao_por_empresa_e_sem_empresa_padrao(self):
        ref = date(2026, 12, 24)
        n_nexus_1 = alocar_numero_representacao(
            SequenciaRepresentacao.Tipo.PEDIDO, data_referencia=ref, empresa=self.nexus
        )
        n_outra_1 = alocar_numero_representacao(
            SequenciaRepresentacao.Tipo.PEDIDO, data_referencia=ref, empresa=self.outra.pk
        )
        n_padrao = alocar_numero_representacao(
            SequenciaRepresentacao.Tipo.PEDIDO, data_referencia=ref
        )
        # Séries independentes por empresa; sem empresa = padrão (Nexus).
        self.assertTrue(n_nexus_1.endswith('-0001'))
        self.assertTrue(n_outra_1.endswith('-0001'))
        self.assertTrue(n_padrao.endswith('-0002'))
