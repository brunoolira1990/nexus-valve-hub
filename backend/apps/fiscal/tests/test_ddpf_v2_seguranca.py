"""Incrementos isolados da DDPF v2: auditoria e trava global de estoque."""

from __future__ import annotations

import json
from io import StringIO
from queue import Queue
from threading import Event, Thread
from time import monotonic
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import DatabaseError, close_old_connections, connection, transaction
from django.test import TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.fiscal.models import (
    ItemConferenciaFiscalOverride,
    ItemNFeEntradaHistoricaImportada,
    NFeEntradaConferencia,
    NFeEntradaHistoricaImportada,
)
from apps.fiscal.tests.test_aplicacao_estoque_conferencia import _cnpj, _setup_conferencia
from apps.regras_fiscais.models import CenarioFiscalEntrada, RegraFiscalEntrada


@skipUnless(connection.vendor == 'postgresql', 'A auditoria exige transação PostgreSQL somente leitura.')
class AuditoriaDDPFV2Tests(TransactionTestCase):
    def setUp(self):
        self.sem_empresa = _setup_conferencia('V2A')
        self.com_empresa = _setup_conferencia('V2B')
        empresa = Empresa.objects.create(razao_social='Empresa teste', cnpj=_cnpj(), uf='SP')
        self.com_empresa['nf'].empresa_destinataria = empresa
        self.com_empresa['nf'].save(update_fields=['empresa_destinataria'])
        cenario = CenarioFiscalEntrada.objects.create(nome='Cenário teste', empresa=empresa)
        outro = CenarioFiscalEntrada.objects.create(nome='Outro cenário', empresa=empresa)
        self.orfa = RegraFiscalEntrada.objects.get(nome='R-V2A')
        self.sem_escopo = RegraFiscalEntrada.objects.get(nome='R-V2B')
        self.vinculada = RegraFiscalEntrada.objects.create(nome='Vinculada', cenario=cenario)
        self.escopo_cruzado = RegraFiscalEntrada.objects.create(nome='Escopo cruzado', cenario=outro)
        RegraFiscalEntrada.objects.filter(pk=self.orfa.pk).update(cenario=None, escopo=None)
        RegraFiscalEntrada.objects.filter(pk=self.sem_escopo.pk).update(cenario=cenario, escopo=None)
        RegraFiscalEntrada.objects.filter(pk=self.escopo_cruzado.pk).update(escopo=self.vinculada.escopo)

    def test_identifica_registros_sem_modifica_los(self):
        antes_nfs = list(NFeEntradaHistoricaImportada.objects.order_by('id').values())
        antes_regras = list(RegraFiscalEntrada.objects.order_by('id').values())
        saida = StringIO()
        call_command('auditar_ddpf_v2', stdout=saida)
        resultado = json.loads(saida.getvalue())
        nfs = resultado['nfs_sem_empresa_destinataria']
        regras = resultado['regras_sem_cenario']
        self.assertEqual(nfs['total'], len(nfs['registros']))
        self.assertEqual(regras['total'], len(regras['registros']))
        self.assertIn(self.sem_empresa['nf'].id, [row['id'] for row in nfs['registros']])
        self.assertNotIn(self.com_empresa['nf'].id, [row['id'] for row in nfs['registros']])
        self.assertIn(self.orfa.id, [row['id'] for row in regras['registros']])
        self.assertNotIn(self.vinculada.id, [row['id'] for row in regras['registros']])
        sem_escopo = resultado['regras_sem_escopo']
        inconsistentes = resultado['regras_cenario_escopo_inconsistentes']
        self.assertEqual(sem_escopo['total'], len(sem_escopo['registros']))
        self.assertEqual(inconsistentes['total'], len(inconsistentes['registros']))
        self.assertIn(self.orfa.id, [row['id'] for row in sem_escopo['registros']])
        self.assertIn(self.sem_escopo.id, [row['id'] for row in sem_escopo['registros']])
        self.assertNotIn(self.vinculada.id, [row['id'] for row in sem_escopo['registros']])
        self.assertIn(self.escopo_cruzado.id, [row['id'] for row in inconsistentes['registros']])
        self.assertNotIn(self.vinculada.id, [row['id'] for row in inconsistentes['registros']])
        self.assertEqual(antes_nfs, list(NFeEntradaHistoricaImportada.objects.order_by('id').values()))
        self.assertEqual(antes_regras, list(RegraFiscalEntrada.objects.order_by('id').values()))

    def test_banco_recusa_escrita_durante_auditoria(self):
        def tentativa_de_escrita():
            NFeEntradaHistoricaImportada.objects.filter(pk=self.sem_empresa['nf'].pk).update(numero='ALTERADA')

        with patch('apps.fiscal.management.commands.auditar_ddpf_v2.coletar_inventario', tentativa_de_escrita):
            with self.assertRaises(DatabaseError):
                call_command('auditar_ddpf_v2', stdout=StringIO())
        self.sem_empresa['nf'].refresh_from_db()
        self.assertNotEqual(self.sem_empresa['nf'].numero, 'ALTERADA')


@skipUnless(connection.vendor == 'postgresql', 'O teste confirma espera real no PostgreSQL.')
@skipUnlessDBFeature('has_select_for_update')
class TravaGlobalDDPFV2Tests(TransactionTestCase):
    def setUp(self):
        self.ctx = _setup_conferencia('V2C')
        self.admin = get_user_model().objects.create_superuser('v2_admin', 'v2@test.com', 'x')
        self.sem_permissao = get_user_model().objects.create_user('v2_sem_perm', 'v22@test.com', 'x')
        self.client = APIClient()
        outro_xml = ItemNFeEntradaHistoricaImportada.objects.create(
            nf=self.ctx['nf'], n_item=2, prod_json={'NCM': '84818099'}, imposto_json={},
        )
        self.outro_item = self.ctx['conf'].itens.get_or_create(item_nfe_historico=outro_xml)[0]
        self.url = reverse('conferencia-item-fiscal-fiscal-adjust', kwargs={'pk': self.outro_item.pk})

    def test_estoque_em_outro_item_bloqueia_admin_com_cabecalho_ainda_vazio(self):
        self.ctx['linha'].estoque_aplicado_em = timezone.now()
        self.ctx['linha'].save(update_fields=['estoque_aplicado_em'])
        self.ctx['conf'].refresh_from_db()
        self.assertIsNone(self.ctx['conf'].estoque_aplicado_em)
        self.client.force_authenticate(self.sem_permissao)
        self.assertEqual(self.client.patch(self.url, {'ncm_efetivo': '12345678'}, format='json').status_code, 403)
        self.client.force_authenticate(self.admin)
        resp = self.client.patch(self.url, {'ncm_efetivo': '12345678'}, format='json')
        self.assertEqual(resp.status_code, 409, resp.content)
        self.assertEqual(resp.json()['code'], 'ESTOQUE_JA_APLICADO')
        self.outro_item.refresh_from_db()
        self.assertEqual(self.outro_item.ncm_efetivo, '')
        self.assertFalse(ItemConferenciaFiscalOverride.objects.filter(item_conferencia=self.outro_item).exists())

    def test_gravacao_concorrente_em_outro_item_e_revalidada_apos_lock(self):
        tentou = Event()
        respostas, pids = Queue(), Queue()

        def requisicao():
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    pids.put(cursor.fetchone()[0])
                client = APIClient()
                client.force_authenticate(self.admin)

                def observar(execute, sql, params, many, context):
                    if 'fiscal_nfeentradaconferencia' in sql.lower() and 'FOR UPDATE' in sql.upper():
                        tentou.set()
                    return execute(sql, params, many, context)

                with connection.execute_wrapper(observar):
                    resp = client.patch(self.url, {'ncm_efetivo': '12345678'}, format='json')
                respostas.put((resp.status_code, resp.json()))
            except Exception as exc:
                respostas.put(exc)
            finally:
                connection.close()

        with transaction.atomic():
            NFeEntradaConferencia.objects.select_for_update().get(pk=self.ctx['conf'].pk)
            thread = Thread(target=requisicao, daemon=True)
            thread.start()
            self.addCleanup(thread.join, 30)
            self.assertTrue(tentou.wait(15))
            pid = pids.get(timeout=5)
            limite = monotonic() + 15
            bloqueado = False
            while monotonic() < limite:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))', [pid])
                    bloqueado = cursor.fetchone()[0]
                if bloqueado:
                    break
                Event().wait(0.01)
            self.assertTrue(bloqueado, 'O PostgreSQL não confirmou espera na conferência.')
            self.ctx['linha'].estoque_aplicado_em = timezone.now()
            self.ctx['linha'].save(update_fields=['estoque_aplicado_em'])
        thread.join(timeout=30)
        self.assertFalse(thread.is_alive())
        resultado = respostas.get(timeout=5)
        if isinstance(resultado, Exception):
            raise resultado
        self.assertEqual(resultado[0], 409, resultado)
        self.assertEqual(resultado[1]['code'], 'ESTOQUE_JA_APLICADO')
        self.outro_item.refresh_from_db()
        self.assertEqual(self.outro_item.ncm_efetivo, '')
        self.assertFalse(ItemConferenciaFiscalOverride.objects.filter(item_conferencia=self.outro_item).exists())
