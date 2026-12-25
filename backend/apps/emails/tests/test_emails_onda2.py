"""Testes do módulo de E-mails (Onda 2) — IMAP/SMTP/helper mockados."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.emails import services
from apps.emails.models import CaixaEmailUsuario

User = get_user_model()


class EmailsOnda2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        cls.outra = Empresa.objects.create(
            razao_social='OUTRA EMPRESA LTDA', cnpj='11.222.333/0001-81',
        )
        cls.bruno = User.objects.create_user('bruno', password='x', is_superuser=True)
        cls.leonardo = User.objects.create_user('leonardo', password='x')

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.bruno)

    def _criar_caixa(self, usuario=None, empresa=None, endereco='fiscal01@nexusvalvulas.com.br'):
        caixa = CaixaEmailUsuario(
            usuario=usuario or self.bruno,
            empresa=empresa or self.empresa,
            endereco=endereco,
            nome_exibicao='Bruno',
            assinatura_texto='Bruno Prado de Lira\nNexus Válvulas',
        )
        caixa.definir_senha('segredo-da-caixa')
        caixa.save()
        return caixa

    def test_senha_criptografada_e_nunca_na_api(self):
        resposta = self.client.post('/api/emails/caixas/', {
            'empresa': self.empresa.pk,
            'endereco': 'Fiscal01@NexusValvulas.com.br',
            'senha': 'segredo-da-caixa',
        }, format='json')
        self.assertEqual(resposta.status_code, 201, resposta.content)
        self.assertNotIn('senha', resposta.data)
        self.assertTrue(resposta.data['tem_senha'])
        caixa = CaixaEmailUsuario.objects.get()
        self.assertNotIn('segredo', caixa.senha_criptografada)
        self.assertEqual(caixa.senha(), 'segredo-da-caixa')
        self.assertEqual(caixa.endereco, 'fiscal01@nexusvalvulas.com.br')

    def test_ninguem_ve_caixa_de_outro(self):
        caixa = self._criar_caixa(usuario=self.leonardo)
        resposta = self.client.get('/api/emails/caixas/')
        enderecos = [c['endereco'] for c in resposta.data['results']] \
            if isinstance(resposta.data, dict) else [c['endereco'] for c in resposta.data]
        self.assertNotIn(caixa.endereco, enderecos)
        detalhe = self.client.get(f'/api/emails/caixas/{caixa.pk}/')
        self.assertEqual(detalhe.status_code, 404)
        pastas = self.client.get(f'/api/emails/caixas/{caixa.pk}/pastas/')
        self.assertEqual(pastas.status_code, 404)

    def test_seletor_empresa_filtra_caixas(self):
        self._criar_caixa()
        self._criar_caixa(empresa=self.outra, endereco='contato@vexsteel.com.br')
        todas = self.client.get('/api/emails/caixas/', HTTP_X_EMPRESA_ID='todas')
        lista = todas.data['results'] if isinstance(todas.data, dict) else todas.data
        self.assertEqual(len(lista), 2)
        so_nexus = self.client.get(
            '/api/emails/caixas/', HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        lista = so_nexus.data['results'] if isinstance(so_nexus.data, dict) else so_nexus.data
        self.assertEqual([c['endereco'] for c in lista], ['fiscal01@nexusvalvulas.com.br'])

    def test_padrao_unico_por_usuario(self):
        primeira = self._criar_caixa()
        primeira.padrao = True
        primeira.save()
        segunda = self._criar_caixa(endereco='comercial@nexusvalvulas.com.br')
        resposta = self.client.patch(
            f'/api/emails/caixas/{segunda.pk}/', {'padrao': True}, format='json',
        )
        self.assertEqual(resposta.status_code, 200, resposta.content)
        primeira.refresh_from_db()
        self.assertFalse(primeira.padrao)

    def test_assinatura_entra_na_mensagem(self):
        caixa = self._criar_caixa()
        msg = services.montar_mensagem(
            caixa, para=['cliente@exemplo.com.br'], cc=[],
            assunto='Cotação', corpo_texto='Segue a cotação.',
            corpo_html='<p>Segue a cotação.</p>', anexos=[],
        )
        corpo = msg.get_body(('plain',)).get_content()
        self.assertIn('Segue a cotação.', corpo)
        self.assertIn('Bruno Prado de Lira', corpo)
        self.assertEqual(msg['From'], 'Bruno <fiscal01@nexusvalvulas.com.br>')

    @patch('apps.emails.services.smtplib.SMTP')
    @patch('apps.emails.services.conectar_imap')
    def test_enviar_como_caixa_salva_enviados(self, mock_imap, mock_smtp):
        caixa = self._criar_caixa()
        conexao = mock_imap.return_value
        conexao.list.return_value = ('OK', [b'(\\HasNoChildren) "." INBOX.Sent'])
        conexao.append.return_value = ('OK', [b'1'])
        servidor = mock_smtp.return_value
        servidor.send_message.return_value = {}
        resposta = self.client.post('/api/emails/enviar/', {
            'caixa_id': caixa.pk,
            'para': 'cliente@exemplo.com.br',
            'assunto': 'Teste',
            'corpo_texto': 'Olá',
        }, format='json')
        self.assertEqual(resposta.status_code, 201, resposta.content)
        self.assertTrue(resposta.data['enviado'])
        servidor.login.assert_called_once()
        # Login usa a senha descriptografada, nunca a guardada.
        self.assertEqual(servidor.login.call_args[0][1], 'segredo-da-caixa')

    @patch('apps.emails.services.listar_mensagens')
    def test_caixa_unificada_mescla_e_ordena(self, mock_listar):
        self._criar_caixa()
        self._criar_caixa(endereco='contato@vexsteel.com.br', empresa=self.outra)

        def falso(caixa, **kwargs):
            return {'total': 1, 'mensagens': [{
                'caixa_id': caixa.pk, 'uid': '1', 'assunto': caixa.endereco,
                'data': '2026-12-25T10:00:00+00:00'
                if 'vex' in caixa.endereco else '2026-12-24T10:00:00+00:00',
            }]}

        mock_listar.side_effect = falso
        resposta = self.client.get('/api/emails/mensagens/?caixa=todas')
        self.assertEqual(resposta.status_code, 200, resposta.content)
        self.assertTrue(resposta.data['unificada'])
        self.assertEqual(resposta.data['mensagens'][0]['assunto'], 'contato@vexsteel.com.br')

    @patch('apps.emails.services.testar_conexao', return_value={'ok': True, 'pastas': 5})
    def test_testar_conexao_registra_resultado(self, _mock):
        caixa = self._criar_caixa()
        resposta = self.client.post(f'/api/emails/caixas/{caixa.pk}/testar/')
        self.assertEqual(resposta.status_code, 200, resposta.content)
        self.assertTrue(resposta.data['ok'])
        caixa.refresh_from_db()
        self.assertTrue(caixa.ultimo_teste_ok)

    @override_settings(EMAIL_HELPER_URL='', EMAIL_HELPER_TOKEN='')
    def test_admin_sem_helper_retorna_503_claro(self):
        resposta = self.client.get('/api/emails/admin/caixas/')
        self.assertEqual(resposta.status_code, 503)
        self.assertIn('não configurado', resposta.data['detail'])

    def test_admin_servidor_so_admin_global(self):
        self.client.force_authenticate(self.leonardo)
        resposta = self.client.get('/api/emails/admin/status/')
        self.assertEqual(resposta.status_code, 403)

    @patch('apps.emails.admin_helper.listar_caixas_servidor',
           return_value={'caixas': [{'endereco': 'nexus@nexusvalvulas.com.br'}]})
    def test_admin_lista_caixas_do_servidor(self, _mock):
        resposta = self.client.get('/api/emails/admin/caixas/')
        self.assertEqual(resposta.status_code, 200, resposta.content)
        self.assertEqual(
            resposta.data['caixas'][0]['endereco'], 'nexus@nexusvalvulas.com.br',
        )
