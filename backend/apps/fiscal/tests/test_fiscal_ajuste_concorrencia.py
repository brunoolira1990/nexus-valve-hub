"""Proteção do ajuste fiscal legado contra aplicação concorrente de estoque."""

from __future__ import annotations

from queue import Queue
from threading import Event, Thread
from time import monotonic
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import close_old_connections, connection, transaction
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.fiscal.aplicacao_estoque_conferencia import aplicar_estoque_fisico_conferencia
from apps.fiscal.models import ItemConferenciaFiscalOverride, NFeEntradaConferencia
from apps.fiscal.tests.test_aplicacao_estoque_conferencia import _setup_conferencia
from apps.fiscal.tests.test_conferencia_preparar_estoque import _criar_regra_fiscal_entrada_minima


class AjusteFiscalPermissaoTests(TestCase):
    def setUp(self):
        self.ctx = _setup_conferencia('DFP')
        self.admin = get_user_model().objects.create_superuser('dfp_admin', 'dfp@test.com', 'x')
        self.usuario = get_user_model().objects.create_user('dfp_usuario', 'dfp2@test.com', 'x')
        self.client = APIClient()
        self.urls = {
            acao: reverse(f'conferencia-item-fiscal-fiscal-{acao}', kwargs={'pk': self.ctx['linha'].pk})
            for acao in ('adjust', 'preview', 'history')
        }

    def test_permissao_protege_todos_os_caminhos_fiscais(self):
        self.client.force_authenticate(self.usuario)
        for acao in ('preview', 'history'):
            with self.subTest(acao=acao):
                self.assertEqual(self.client.get(self.urls[acao]).status_code, 403)
        resp = self.client.patch(self.urls['adjust'], {'ncm_efetivo': '12345678'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(ItemConferenciaFiscalOverride.objects.exists())

    def test_grupo_fiscal_e_permissao_explicita_acessam_os_caminhos(self):
        fiscal = get_user_model().objects.create_user('dfp_fiscal', 'dfp3@test.com', 'x')
        grupo, _ = Group.objects.get_or_create(name='fiscal')
        fiscal.groups.add(grupo)
        autorizado = get_user_model().objects.create_user('dfp_perm', 'dfp4@test.com', 'x')
        permissao = Permission.objects.get(
            content_type__app_label='fiscal', codename='can_adjust_fiscal_classification',
        )
        autorizado.user_permissions.add(permissao)
        for usuario, ncm in ((fiscal, '12345678'), (autorizado, '87654321')):
            with self.subTest(usuario=usuario.username):
                self.client.force_authenticate(usuario)
                self.assertEqual(self.client.get(self.urls['preview']).status_code, 200)
                self.assertEqual(self.client.get(self.urls['history']).status_code, 200)
                resp = self.client.patch(self.urls['adjust'], {'ncm_efetivo': ncm}, format='json')
                self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(ItemConferenciaFiscalOverride.objects.count(), 2)

    def test_ajuste_legado_audita_sem_alterar_xml(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.patch(self.urls['adjust'], {'ncm_efetivo': '12345678'}, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.ctx['linha'].refresh_from_db()
        self.ctx['linha'].item_nfe_historico.refresh_from_db()
        self.assertEqual(self.ctx['linha'].ncm_efetivo, '12345678')
        self.assertEqual(self.ctx['linha'].item_nfe_historico.prod_json['NCM'], '84818099')
        auditoria = ItemConferenciaFiscalOverride.objects.get(item_conferencia=self.ctx['linha'])
        self.assertEqual(auditoria.usuario, self.admin)
        self.assertEqual(auditoria.valor_anterior, '84818099')
        self.assertEqual(auditoria.valor_novo, '12345678')
        self.assertEqual(self.client.get(self.urls['history']).status_code, 200)

    def test_estoque_da_conferencia_ou_item_bloqueia_inclusive_admin(self):
        self.client.force_authenticate(self.admin)
        for campo, obj in (('estoque_aplicado_em', self.ctx['conf']), ('estoque_aplicado_em', self.ctx['linha'])):
            with self.subTest(modelo=obj.__class__.__name__):
                setattr(obj, campo, timezone.now())
                obj.save(update_fields=[campo])
                resp = self.client.patch(self.urls['adjust'], {'ncm_efetivo': '12345678'}, format='json')
                self.assertEqual(resp.status_code, 409, resp.content)
                self.assertEqual(resp.json()['code'], 'ESTOQUE_JA_APLICADO')
                setattr(obj, campo, None)
                obj.save(update_fields=[campo])
        self.assertFalse(ItemConferenciaFiscalOverride.objects.exists())
        self.ctx['linha'].refresh_from_db()
        self.assertEqual(self.ctx['linha'].ncm_efetivo, '')


@skipUnless(connection.vendor == 'postgresql', 'A verificação de espera usa pg_blocking_pids.')
@skipUnlessDBFeature('has_select_for_update')
class AjusteFiscalConcorrenciaTests(TransactionTestCase):
    def setUp(self):
        self.ctx = _setup_conferencia('DFC')
        self.admin = get_user_model().objects.create_superuser('dfc_admin', 'dfc@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url_adjust = reverse('conferencia-item-fiscal-fiscal-adjust', kwargs={'pk': self.ctx['linha'].pk})

    def _iniciar_requisicao(self, metodo, url, dados):
        tentou_bloquear = Event()
        respostas = Queue()
        pids = Queue()

        def executar():
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    pids.put(cursor.fetchone()[0])
                client = APIClient()
                client.force_authenticate(self.admin)

                def observar(execute, sql, params, many, context):
                    if 'fiscal_nfeentradaconferencia' in sql.lower() and 'FOR UPDATE' in sql.upper():
                        tentou_bloquear.set()
                    return execute(sql, params, many, context)

                with connection.execute_wrapper(observar):
                    resp = getattr(client, metodo)(url, dados, format='json')
                respostas.put((resp.status_code, resp.json()))
            except Exception as exc:
                respostas.put(exc)
            finally:
                connection.close()

        thread = Thread(target=executar, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 30)
        return tentou_bloquear, respostas, thread, pids

    def _confirmar_espera(self, tentou_bloquear, pids):
        self.assertTrue(tentou_bloquear.wait(15), 'A requisição não tentou bloquear a conferência.')
        pid = pids.get(timeout=5)
        limite = monotonic() + 15
        while monotonic() < limite:
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))', [pid])
                if cursor.fetchone()[0]:
                    return
            Event().wait(0.01)
        self.fail('O PostgreSQL não confirmou a espera pela transação da conferência.')

    def _resultado(self, respostas, thread):
        thread.join(timeout=30)
        self.assertFalse(thread.is_alive(), 'Requisição concorrente não terminou.')
        resultado = respostas.get(timeout=5)
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    def test_aplicacao_de_estoque_concorrente_bloqueia_ajuste(self):
        with transaction.atomic():
            NFeEntradaConferencia.objects.select_for_update().get(pk=self.ctx['conf'].pk)
            tentou, respostas, thread, pids = self._iniciar_requisicao(
                'patch', self.url_adjust, {'ncm_efetivo': '12345678'},
            )
            self._confirmar_espera(tentou, pids)
            resultado = aplicar_estoque_fisico_conferencia(self.ctx['conf'], confirmar_alertas=True)
            self.assertTrue(resultado['aplicado'], resultado)
        codigo, payload = self._resultado(respostas, thread)
        self.assertEqual(codigo, 409, payload)
        self.assertEqual(payload['code'], 'ESTOQUE_JA_APLICADO')
        self.ctx['linha'].refresh_from_db()
        self.assertEqual(self.ctx['linha'].ncm_efetivo, '')
        self.assertFalse(ItemConferenciaFiscalOverride.objects.exists())

    def test_estoque_rele_ajuste_concorrente(self):
        url = reverse(
            'nf-entrada-hist-importada-aplicar-estoque-conferencia',
            kwargs={'pk': self.ctx['nf'].pk},
        )
        with transaction.atomic():
            NFeEntradaConferencia.objects.select_for_update().get(pk=self.ctx['conf'].pk)
            tentou, respostas, thread, pids = self._iniciar_requisicao('post', url, {'confirmar_alertas': True})
            self._confirmar_espera(tentou, pids)
            ajuste = self.client.patch(self.url_adjust, {'ncm_efetivo': '12345678'}, format='json')
            self.assertEqual(ajuste.status_code, 200, ajuste.content)
        codigo, payload = self._resultado(respostas, thread)
        self.assertEqual(codigo, 200, payload)
        self.assertTrue(payload['aplicado'], payload)
        self.ctx['linha'].refresh_from_db()
        self.assertEqual(self.ctx['linha'].ncm_efetivo, '12345678')
        self.assertIsNotNone(self.ctx['linha'].estoque_aplicado_em)
        self.assertEqual(ItemConferenciaFiscalOverride.objects.count(), 1)

    def test_salvar_e_preparar_releem_ajuste_concorrente(self):
        _criar_regra_fiscal_entrada_minima()
        for acao in ('conferencia', 'preparar-estoque'):
            with self.subTest(acao=acao):
                # Cada operação começa com um valor fiscal diferente do seguinte.
                novo_ncm = '12345678' if acao == 'conferencia' else '87654321'
                url = reverse(f'nf-entrada-hist-importada-{acao}', kwargs={'pk': self.ctx['nf'].pk})
                dados = {'itens': [{'id': self.ctx['linha'].pk, 'observacao': 'conferido'}]} if acao == 'conferencia' else {}
                with transaction.atomic():
                    NFeEntradaConferencia.objects.select_for_update().get(pk=self.ctx['conf'].pk)
                    tentou, respostas, thread, pids = self._iniciar_requisicao('post', url, dados)
                    self._confirmar_espera(tentou, pids)
                    ajuste = self.client.patch(self.url_adjust, {'ncm_efetivo': novo_ncm}, format='json')
                    self.assertEqual(ajuste.status_code, 200, ajuste.content)
                codigo, payload = self._resultado(respostas, thread)
                self.assertEqual(codigo, 200, payload)
                self.ctx['linha'].refresh_from_db()
                self.assertEqual(self.ctx['linha'].ncm_efetivo, novo_ncm)
