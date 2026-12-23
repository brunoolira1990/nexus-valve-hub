"""RBAC (Onda 2, Módulo 2) — empresa, módulo, papel, contexto e transição."""

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.core.app_contexto import montar_contexto_app
from apps.core.models import UsuarioEmpresaAcesso
from apps.core.rbac import modulos_do_usuario, usuario_restrito
from apps.financeiro.models import TituloFinanceiro

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'
User = get_user_model()


class RbacBaseTests(TestCase):
    def setUp(self):
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS
        )
        self.outra = Empresa.objects.create(razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA)
        self.cliente = Cliente.objects.create(razao_social='Cliente RBAC', cnpj='39053344705')
        self._titulo('RBAC-A', self.nexus)
        self._titulo('RBAC-B', self.outra)
        self.client = APIClient()

    def _titulo(self, numero, empresa):
        return TituloFinanceiro.objects.create(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            numero=numero,
            cliente=self.cliente,
            empresa=empresa,
            data_emissao=date.today(),
            data_vencimento=date.today() + timedelta(days=10),
            valor_original=Decimal('100.00'),
            valor_aberto=Decimal('100.00'),
        )

    def _user(self, username, **kwargs):
        return User.objects.create_user(username, f'{username}@test.com', 'x', **kwargs)

    def _vinculo(self, user, empresa, papel='operador', modulos=None):
        return UsuarioEmpresaAcesso.objects.create(
            usuario=user, empresa=empresa, papel=papel, modulos=modulos or []
        )

    def _numeros(self, resp):
        return {item['numero'] for item in resp.data['results']}


class RbacEmpresaTests(RbacBaseTests):
    def test_sem_acesso_a_empresa_b_nao_lista_dados_de_b(self):
        user = self._user('rbac_so_nexus')
        self._vinculo(user, self.nexus, modulos=['financeiro'])
        self.client.force_authenticate(user)

        # Sem contexto: só a empresa permitida.
        resp = self.client.get('/api/financeiro/contas-receber/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._numeros(resp), {'RBAC-A'})

        # Consolidado não vaza a empresa proibida.
        resp = self.client.get(
            '/api/financeiro/contas-receber/', HTTP_X_EMPRESA_ID='todas'
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._numeros(resp), {'RBAC-A'})

    def test_header_de_empresa_sem_acesso_e_403(self):
        user = self._user('rbac_header')
        self._vinculo(user, self.nexus, modulos=['financeiro'])
        self.client.force_authenticate(user)

        resp = self.client.get(
            '/api/financeiro/contas-receber/', HTTP_X_EMPRESA_ID=str(self.outra.pk)
        )
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(
            '/api/financeiro/contas-receber/', {'empresa': self.outra.pk}
        )
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(
            '/api/financeiro/contas-receber/', HTTP_X_EMPRESA_ID=str(self.nexus.pk)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._numeros(resp), {'RBAC-A'})

    def test_lista_de_empresas_so_as_permitidas(self):
        user = self._user('rbac_empresas')
        self._vinculo(user, self.outra, modulos=['cadastros'])
        self.client.force_authenticate(user)
        resp = self.client.get('/api/empresas/')
        self.assertEqual(resp.status_code, 200)
        ids = {item['id'] for item in resp.data['results']}
        self.assertEqual(ids, {self.outra.pk})


class RbacModuloTests(RbacBaseTests):
    def test_modulo_sem_permissao_403_e_com_permissao_ok(self):
        user = self._user('rbac_modulo')
        self._vinculo(user, self.nexus, modulos=['financeiro'])
        self.client.force_authenticate(user)

        resp = self.client.get('/api/financeiro/contas-receber/')
        self.assertEqual(resp.status_code, 200)

        resp = self.client.get('/api/propostas/')
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get('/api/clientes/')
        self.assertEqual(resp.status_code, 403)

    def test_modulos_vazios_usam_grupo_django(self):
        grupo, _ = Group.objects.get_or_create(name='financeiro')
        user = self._user('rbac_grupo')
        user.groups.add(grupo)
        self._vinculo(user, self.nexus, modulos=[])
        self.assertIn('financeiro', modulos_do_usuario(user))
        self.assertNotIn('comercial', modulos_do_usuario(user))

    def test_visualizador_nao_escreve(self):
        user = self._user('rbac_visualizador')
        self._vinculo(user, self.nexus, papel='visualizador', modulos=['cadastros'])
        self.client.force_authenticate(user)

        resp = self.client.get('/api/clientes/')
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post(
            '/api/clientes/',
            {'razao_social': 'Novo Cliente', 'cnpj': '11222333000181'},
            format='json',
        )
        self.assertEqual(resp.status_code, 403)


class RbacAdminELegadoTests(RbacBaseTests):
    def test_superusuario_acessa_tudo_mesmo_com_vinculo_restrito(self):
        admin = self._user('rbac_super', is_superuser=True, is_staff=True)
        self._vinculo(admin, self.nexus, modulos=['financeiro'])
        self.assertFalse(usuario_restrito(admin))
        self.client.force_authenticate(admin)

        resp = self.client.get(
            '/api/financeiro/contas-receber/', HTTP_X_EMPRESA_ID=str(self.outra.pk)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._numeros(resp), {'RBAC-B'})

        resp = self.client.get('/api/propostas/')
        self.assertEqual(resp.status_code, 200)

    def test_grupo_admin_acessa_tudo(self):
        grupo, _ = Group.objects.get_or_create(name='administrador')
        user = self._user('rbac_admin_grupo')
        user.groups.add(grupo)
        self._vinculo(user, self.nexus, modulos=['financeiro'])
        self.client.force_authenticate(user)
        resp = self.client.get(
            '/api/financeiro/contas-receber/', HTTP_X_EMPRESA_ID='todas'
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._numeros(resp), {'RBAC-A', 'RBAC-B'})

    def test_usuario_legado_sem_vinculo_mantem_acesso_total(self):
        """Regra de transição: sem vínculo, nada muda (não perde acesso)."""
        user = self._user('rbac_legado')
        self.assertFalse(usuario_restrito(user))
        self.client.force_authenticate(user)

        resp = self.client.get('/api/financeiro/contas-receber/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._numeros(resp), {'RBAC-A', 'RBAC-B'})

        resp = self.client.get(
            '/api/financeiro/contas-receber/', HTTP_X_EMPRESA_ID=str(self.outra.pk)
        )
        self.assertEqual(resp.status_code, 200)

        ctx = montar_contexto_app(user)
        self.assertTrue(ctx['rbac']['acesso_total'])
        self.assertTrue(ctx['rbac']['legado'])
        self.assertEqual(
            {e['id'] for e in ctx['empresas']}, {self.nexus.pk, self.outra.pk}
        )


class RbacContextoTests(RbacBaseTests):
    def test_contexto_so_empresas_e_modulos_permitidos(self):
        user = self._user('rbac_contexto')
        self._vinculo(user, self.outra, papel='gestor', modulos=['financeiro', 'dashboard'])
        self.client.force_authenticate(user)

        resp = self.client.get('/api/app/contexto/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual({e['id'] for e in resp.data['empresas']}, {self.outra.pk})
        # Ativa cai para a permitida (Nexus não é acessível a ele).
        self.assertEqual(resp.data['empresa_ativa']['id'], self.outra.pk)
        rbac = resp.data['rbac']
        self.assertTrue(rbac['restrito'])
        self.assertFalse(rbac['acesso_total'])
        self.assertEqual(rbac['papel'], 'gestor')
        self.assertEqual(set(rbac['modulos']), {'financeiro', 'dashboard'})
        self.assertFalse(rbac['pode_gerenciar_acessos'])


class RbacGestaoAcessosTests(RbacBaseTests):
    def test_crud_de_vinculos_so_admin(self):
        comum = self._user('rbac_comum')
        self._vinculo(comum, self.nexus, modulos=['administracao'])
        self.client.force_authenticate(comum)
        resp = self.client.get('/api/rbac/acessos/')
        self.assertEqual(resp.status_code, 403)

        admin = self._user('rbac_gestor_admin', is_superuser=True, is_staff=True)
        alvo = self._user('rbac_alvo')
        self.client.force_authenticate(admin)

        resp = self.client.post(
            '/api/rbac/acessos/',
            {
                'usuario': alvo.pk,
                'empresa': self.nexus.pk,
                'papel': 'operador',
                'modulos': ['financeiro'],
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 201)
        acesso_id = resp.data['id']
        # Usuario fresco, como numa nova requisicao autenticada.
        self.assertTrue(usuario_restrito(User.objects.get(pk=alvo.pk)))

        resp = self.client.patch(
            f'/api/rbac/acessos/{acesso_id}/',
            {'papel': 'visualizador'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['papel'], 'visualizador')

        resp = self.client.post(
            '/api/rbac/acessos/',
            {
                'usuario': alvo.pk,
                'empresa': self.outra.pk,
                'papel': 'operador',
                'modulos': ['modulo-inexistente'],
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 400)

        resp = self.client.get('/api/rbac/acessos/catalogo/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('financeiro', {m['id'] for m in resp.data['modulos']})

        resp = self.client.get('/api/rbac/acessos/usuarios/')
        self.assertEqual(resp.status_code, 200)
        alvo_payload = next(u for u in resp.data['usuarios'] if u['id'] == alvo.pk)
        self.assertEqual(len(alvo_payload['acessos']), 1)

        resp = self.client.delete(f'/api/rbac/acessos/{acesso_id}/')
        self.assertEqual(resp.status_code, 204)
        # Sem vínculo, volta ao acesso legado total (transição declarada).
        self.assertFalse(usuario_restrito(User.objects.get(pk=alvo.pk)))
