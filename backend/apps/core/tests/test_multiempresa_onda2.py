"""Multiempresa (Onda 2, Módulo 1) — contexto do app: empresas acessíveis e ativa."""

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.cadastros.models import Empresa
from apps.core.app_contexto import montar_contexto_app

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'


class MultiempresaContextoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('me_ctx', 'mec@test.com', 'x')
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS
        )
        self.outra = Empresa.objects.create(razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA)

    def test_contexto_lista_empresas_e_ativa_padrao_nexus(self):
        ctx = montar_contexto_app(self.user)
        ids = {e['id'] for e in ctx['empresas']}
        self.assertEqual(ids, {self.nexus.pk, self.outra.pk})
        # Campos legados preservados: 'empresa' segue sendo a ativa (Nexus).
        self.assertEqual(ctx['empresa']['id'], self.nexus.pk)
        self.assertEqual(ctx['empresa_ativa']['id'], self.nexus.pk)

    def test_contexto_empresa_ativa_explicita(self):
        ctx = montar_contexto_app(self.user, empresa_ativa_id=self.outra.pk)
        self.assertEqual(ctx['empresa']['id'], self.outra.pk)
        self.assertEqual(ctx['empresa_ativa']['id'], self.outra.pk)


class MultiempresaContextoEndpointTests(TestCase):
    """GET /api/app/contexto/ respeita X-Empresa-Id (seletor do cabeçalho)."""

    def setUp(self):
        from rest_framework.test import APIClient

        self.user = get_user_model().objects.create_user('me_ep', 'mep@test.com', 'x')
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS
        )
        self.outra = Empresa.objects.create(razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_contexto_endpoint_com_header_de_empresa(self):
        resp = self.client.get('/api/app/contexto/', HTTP_X_EMPRESA_ID=str(self.outra.pk))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['empresa_ativa']['id'], self.outra.pk)
        self.assertEqual({e['id'] for e in resp.data['empresas']}, {self.nexus.pk, self.outra.pk})

    def test_contexto_endpoint_sem_header_usa_nexus(self):
        resp = self.client.get('/api/app/contexto/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['empresa_ativa']['id'], self.nexus.pk)
