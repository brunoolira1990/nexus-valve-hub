"""Módulo Auditoria: lista central com filtros, opções e detalhe (somente leitura)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.auditoria.models import RegistroAuditoria


class AuditoriaEventosApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user('aud_ev', 'aud_ev@test.local', 'secret')
        self.other = User.objects.create_user('aud_ev2', 'aud_ev2@test.local', 'secret')
        ct = ContentType.objects.get_for_model(RegistroAuditoria)
        perm = Permission.objects.get(content_type=ct, codename='view_registroauditoria')
        self.user.user_permissions.add(perm)

        self.cliente = RegistroAuditoria.objects.create(
            app_label='cadastros',
            model_name='cliente',
            object_id=10,
            operacao='UPDATE',
            alteracoes={
                'nome_fantasia': {'antes': 'A', 'depois': 'B'},
                'cnpj': {'sensivel': True, 'alterado': True},
            },
            ator=self.user,
        )
        self.titulo = RegistroAuditoria.objects.create(
            app_label='financeiro',
            model_name='titulofinanceiro',
            object_id=77,
            operacao='UPDATE',
            acao='baixar_titulo',
            alteracoes={},
            ator=self.other,
        )
        # Fora de MODELOS_AUDITADOS: nunca aparece na leitura central.
        self.fora = RegistroAuditoria.objects.create(
            app_label='fiscal',
            model_name='cteentrada',
            object_id=1,
            operacao='CREATE',
            alteracoes={},
            ator=self.user,
        )
        self.client.force_authenticate(user=self.user)

    def test_lista_respeita_escopo_e_traz_identidade_da_entidade(self):
        r = self.client.get('/api/auditoria/eventos/')
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        ids = [item['id'] for item in r.data['results']]
        self.assertIn(self.cliente.pk, ids)
        self.assertIn(self.titulo.pk, ids)
        self.assertNotIn(self.fora.pk, ids)
        primeiro = r.data['results'][0]
        self.assertIn('app_label', primeiro)
        self.assertIn('model_name', primeiro)
        self.assertIn('object_id', primeiro)

    def test_filtros_modulo_entidade_acao_usuario_operacao(self):
        r = self.client.get('/api/auditoria/eventos/', {'modulo': 'financeiro'})
        self.assertEqual([i['id'] for i in r.data['results']], [self.titulo.pk])

        r = self.client.get(
            '/api/auditoria/eventos/',
            {'modulo': 'cadastros', 'entidade': 'cliente', 'operacao': 'UPDATE'},
        )
        self.assertEqual([i['id'] for i in r.data['results']], [self.cliente.pk])

        r = self.client.get('/api/auditoria/eventos/', {'acao': 'baixar_titulo'})
        self.assertEqual([i['id'] for i in r.data['results']], [self.titulo.pk])

        r = self.client.get('/api/auditoria/eventos/', {'usuario': self.other.pk})
        self.assertEqual([i['id'] for i in r.data['results']], [self.titulo.pk])

        r = self.client.get('/api/auditoria/eventos/', {'object_id': 10})
        self.assertEqual([i['id'] for i in r.data['results']], [self.cliente.pk])

    def test_filtro_periodo(self):
        ontem = (timezone.now() - timedelta(days=1)).date().isoformat()
        amanha = (timezone.now() + timedelta(days=1)).date().isoformat()
        r = self.client.get('/api/auditoria/eventos/', {'inicio': ontem, 'fim': amanha})
        self.assertEqual(r.data['count'], 2)
        r = self.client.get('/api/auditoria/eventos/', {'fim': ontem})
        self.assertEqual(r.data['count'], 0)

    def test_filtros_invalidos_400(self):
        for params in (
            {'modulo': 'inexistente'},
            {'entidade': 'cteentrada'},
            {'modulo': 'cadastros', 'entidade': 'titulofinanceiro'},
            {'operacao': 'DELETE'},
            {'usuario': 'abc'},
            {'inicio': 'ontem'},
        ):
            r = self.client.get('/api/auditoria/eventos/', params)
            self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST, params)

    def test_detalhe_mantem_mascaramento(self):
        r = self.client.get(f'/api/auditoria/eventos/{self.cliente.pk}/')
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data['app_label'], 'cadastros')
        self.assertEqual(
            r.data['alteracoes']['cnpj'], {'sensivel': True, 'alterado': True}
        )
        self.assertEqual(r.data['alteracoes']['nome_fantasia']['depois'], 'B')

    def test_detalhe_fora_do_escopo_404(self):
        r = self.client.get(f'/api/auditoria/eventos/{self.fora.pk}/')
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

    def test_filtros_opcoes(self):
        r = self.client.get('/api/auditoria/filtros/')
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertIn('financeiro', r.data['modulos'])
        self.assertIn(
            {'app_label': 'cadastros', 'model_name': 'cliente'}, r.data['entidades']
        )
        self.assertIn('baixar_titulo', r.data['acoes'])
        self.assertEqual(r.data['operacoes'], ['CREATE', 'UPDATE'])
        nomes = {u['id'] for u in r.data['usuarios']}
        self.assertEqual(nomes, {self.user.pk, self.other.pk})

    def test_sem_permissao_403_e_escrita_405(self):
        self.client.force_authenticate(user=self.other)
        self.assertEqual(
            self.client.get('/api/auditoria/eventos/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.user)
        self.assertEqual(
            self.client.post('/api/auditoria/eventos/', {}, format='json').status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(f'/api/auditoria/eventos/{self.cliente.pk}/').status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
