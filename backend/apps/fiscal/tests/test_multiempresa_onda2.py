"""Multiempresa (Onda 2, Módulo 1) — fiscal: escopo da NF-e de saída e emitente."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.fiscal.models import NFeSaida
from apps.fiscal.nfe_emissao.empresa_emitente import resolver_empresa_emitente_nfe

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'


class MultiempresaFiscalTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('me_fiscal', 'mef@test.com', 'x')
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS
        )
        self.outra = Empresa.objects.create(razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA)
        self.cliente = Cliente.objects.create(razao_social='Cliente ME', cnpj='39053344705')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _nf(self, numero, empresa=None):
        kwargs = dict(
            numero=numero,
            cliente=self.cliente,
            data=date.today(),
            valor_total=Decimal('100'),
        )
        if empresa is not None:
            kwargs['empresa_emitente'] = empresa
        return NFeSaida.objects.create(**kwargs)

    def test_nfe_sem_emitente_direto_resolve_via_pedido(self):
        # Semantica original preservada: NF-e sem empresa_emitente direto
        # resolve a emitente pelo pedido de venda vinculado (e e por essa
        # empresa que certificado/ambiente sao tomados na emissao).
        from apps.comercial.models import PedidoVenda

        pedido = PedidoVenda.objects.create(
            numero='PV-ME-001',
            cliente=self.cliente,
            data=date.today(),
            empresa_emitente=self.outra,
            valor_total=Decimal('100'),
        )
        nf = self._nf('ME-NF-PEDIDO')
        nf.pedido_venda = pedido
        nf.save(update_fields=['pedido_venda'])
        self.assertIsNone(nf.empresa_emitente_id)
        emitente = resolver_empresa_emitente_nfe(nf)
        self.assertEqual(emitente.pk, self.outra.pk)

    def test_emitente_da_nfe_e_a_empresa_do_documento(self):
        nf = self._nf('ME-NF-B', empresa=self.outra)
        emitente = resolver_empresa_emitente_nfe(nf)
        self.assertEqual(emitente.pk, self.outra.pk)

    def test_escopo_lista_nfe_por_empresa(self):
        self._nf('ME-NF-A', empresa=self.nexus)
        self._nf('ME-NF-B2', empresa=self.outra)
        resp = self.client.get('/api/nf-saidas/', {'empresa': self.nexus.pk})
        self.assertEqual(resp.status_code, 200)
        numeros = {item['numero'] for item in resp.data['results']}
        self.assertIn('ME-NF-A', numeros)
        self.assertNotIn('ME-NF-B2', numeros)
