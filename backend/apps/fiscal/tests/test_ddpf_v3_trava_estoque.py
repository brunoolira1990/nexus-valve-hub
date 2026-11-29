"""Trava fiscal global para sinais de estoque físico, inclusive parciais."""

from datetime import date
from decimal import Decimal
from queue import Queue
from threading import Event, Thread
from time import monotonic
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, transaction
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.corridas.models import Corrida
from apps.fiscal.fiscal_classificacao_manual import AjusteFiscalErro, aplicar_ajuste_fiscal_item
from apps.fiscal.models import (
    AtendimentoEstoque,
    AtendimentoEstoqueLinha,
    EstoqueBarra,
    EstoqueCorrida,
    ItemConferenciaFiscalOverride,
    ItemNFeEntradaConferencia,
    ItemNFeEntradaConferenciaCorridaSplit,
    ItemNFeEntradaConferenciaEquivalencia,
    ItemNFeEntradaHistoricaImportada,
    NFeEntradaConferencia,
    NFeSaida,
)
from apps.fiscal.tests.test_aplicacao_estoque_conferencia import _setup_conferencia
from apps.fiscal.trava_estoque_fiscal import detectar_trava_estoque


def _segundo_item(ctx):
    xml = ItemNFeEntradaHistoricaImportada.objects.create(
        nf=ctx['nf'], n_item=2, prod_json={'NCM': '84818099'}, imposto_json={},
    )
    return ItemNFeEntradaConferencia.objects.get_or_create(
        conferencia=ctx['conf'], item_nfe_historico=xml,
    )[0]


class TravaEstoqueV3Tests(TestCase):
    def setUp(self):
        self.ctx = _setup_conferencia('TV3')
        self.outro = _segundo_item(self.ctx)
        self.admin = get_user_model().objects.create_superuser('v3_admin', 'v3@example.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url = reverse('conferencia-item-fiscal-fiscal-adjust', kwargs={'pk': self.outro.pk})

    def _assert_bloqueio(self):
        self.assertTrue(detectar_trava_estoque(self.ctx['conf'].pk)['bloqueado'])
        resp = self.client.patch(self.url, {'ncm_efetivo': '12345678'}, format='json')
        self.assertEqual(resp.status_code, 409, resp.content)
        self.assertEqual(resp.json()['code'], 'ESTOQUE_JA_APLICADO')
        with self.assertRaises(AjusteFiscalErro) as erro:
            aplicar_ajuste_fiscal_item(self.outro, {'ncm_efetivo': '12345678'}, self.admin)
        self.assertEqual(erro.exception.code, 'ESTOQUE_JA_APLICADO')
        self.outro.refresh_from_db()
        self.assertEqual(self.outro.ncm_efetivo, '')
        self.assertFalse(ItemConferenciaFiscalOverride.objects.exists())

    def test_sem_sinal_fisico_nao_aciona_trava(self):
        self.assertFalse(detectar_trava_estoque(self.ctx['conf'].pk)['bloqueado'])
        self.assertFalse(detectar_trava_estoque(self.ctx['conf'].pk, for_update=True)['bloqueado'])

    def test_preparar_e_aplicar_bloqueiam_sinal_em_item_irmao(self):
        from apps.fiscal.aplicacao_estoque_conferencia import (
            aplicar_estoque_fisico_conferencia,
            montar_preview_aplicacao_estoque_conferencia,
        )
        from apps.fiscal.conferencia_pedido import validar_preparar_estoque_conferencia

        self.ctx['linha'].quantidade_estoque_aplicada = Decimal('1')
        self.ctx['linha'].save(update_fields=['quantidade_estoque_aplicada'])
        pendencias_preparar, _ = validar_preparar_estoque_conferencia(
            self.ctx['conf'], list(self.ctx['conf'].itens.all()),
        )
        self.assertTrue(pendencias_preparar)
        url = f"/api/nf-entradas-historicas-importadas/{self.ctx['nf'].pk}/preparar-estoque/"
        resp = self.client.post(url, {}, format='json')
        self.assertEqual(resp.status_code, 409, resp.content)
        self.assertEqual(resp.json()['code'], 'ESTOQUE_JA_APLICADO')
        preview = montar_preview_aplicacao_estoque_conferencia(self.ctx['conf'])
        self.assertFalse(preview['aplicado'])
        self.assertTrue(preview['pendencias'])
        resultado = aplicar_estoque_fisico_conferencia(self.ctx['conf'])
        self.assertFalse(resultado['aplicado'])
        self.assertTrue(resultado['pendencias'])
        self.ctx['conf'].refresh_from_db()
        self.assertIsNone(self.ctx['conf'].estoque_aplicado_em)

    def test_cabecalho_atualizado_no_banco_nao_depende_de_objeto_antigo(self):
        NFeEntradaConferencia.objects.filter(pk=self.ctx['conf'].pk).update(estoque_aplicado_em=timezone.now())
        self.assertIsNone(self.ctx['conf'].estoque_aplicado_em)
        self._assert_bloqueio()

    def test_trava_detectada_no_servico_tambem_retorna_conflito(self):
        NFeEntradaConferencia.objects.filter(pk=self.ctx['conf'].pk).update(estoque_aplicado_em=timezone.now())
        with patch('apps.fiscal.views.detectar_trava_estoque', return_value={'bloqueado': False}):
            resp = self.client.patch(self.url, {'ncm_efetivo': '12345678'}, format='json')
        self.assertEqual(resp.status_code, 409, resp.content)
        self.assertEqual(resp.json()['code'], 'ESTOQUE_JA_APLICADO')
        self.assertFalse(ItemConferenciaFiscalOverride.objects.exists())

    def test_timestamp_em_item_irmao_bloqueia_alvo_e_retorna_item(self):
        self.ctx['linha'].estoque_aplicado_em = timezone.now()
        self.ctx['linha'].save(update_fields=['estoque_aplicado_em'])
        trava = detectar_trava_estoque(self.ctx['conf'].pk)
        self.assertEqual(trava['motivo'], 'ESTOQUE_JA_APLICADO')
        self.assertEqual(trava['elementos_afetados']['itens'], [self.ctx['linha'].pk])
        self._assert_bloqueio()

    def test_quantidade_aplicada_em_item_irmao_sem_timestamp(self):
        self.ctx['linha'].quantidade_estoque_aplicada = Decimal('1')
        self.ctx['linha'].save(update_fields=['quantidade_estoque_aplicada'])
        self._assert_bloqueio()

    def test_split_aplicado_em_item_irmao_sem_timestamp(self):
        ItemNFeEntradaConferenciaCorridaSplit.objects.create(
            item_conferencia=self.ctx['linha'], ordem=1,
            quantidade=Decimal('1'), quantidade_aplicada=Decimal('1'),
        )
        self._assert_bloqueio()

    def test_split_planejado_sem_estoque_nao_bloqueia(self):
        ItemNFeEntradaConferenciaCorridaSplit.objects.create(
            item_conferencia=self.ctx['linha'], ordem=1,
            quantidade=Decimal('1'), quantidade_aplicada=Decimal('0'),
        )
        self.assertFalse(detectar_trava_estoque(self.ctx['conf'].pk)['bloqueado'])

    def test_vinculos_de_corrida_e_estoque_em_item_ou_split_bloqueiam(self):
        corrida = Corrida.objects.create(
            numero='V3', produto=self.ctx['prod'], fornecedor=self.ctx['forn'],
            data_recebimento=date(2026, 6, 1),
        )
        estoque = EstoqueCorrida.objects.create(produto=self.ctx['prod'], corrida=corrida)
        split = ItemNFeEntradaConferenciaCorridaSplit.objects.create(
            item_conferencia=self.ctx['linha'], ordem=1, quantidade=Decimal('1'),
        )
        for obj in (self.ctx['linha'], split):
            for campo, valor in (('corrida_estoque', corrida), ('estoque_corrida', estoque)):
                with self.subTest(modelo=obj.__class__.__name__, campo=campo):
                    setattr(obj, campo, valor)
                    obj.save(update_fields=[campo])
                    self._assert_bloqueio()
                    setattr(obj, campo, None)
                    obj.save(update_fields=[campo])
                    self.assertFalse(detectar_trava_estoque(self.ctx['conf'].pk)['bloqueado'])

    def test_barra_nao_cancelada_bloqueia_sem_carimbo(self):
        equiv = ItemNFeEntradaConferenciaEquivalencia.objects.create(item_conferencia=self.ctx['linha'])
        barra = EstoqueBarra.objects.create(
            produto=self.ctx['prod'], item_conferencia=self.ctx['linha'],
            equivalencia_entrada=equiv, codigo_interno_barra='barra-v3-teste',
            status=EstoqueBarra.Status.DISPONIVEL,
        )
        trava = detectar_trava_estoque(self.ctx['conf'].pk)
        self.assertEqual(trava['elementos_afetados']['barras'], [barra.pk])
        self._assert_bloqueio()

    def test_barra_cancelada_isolada_nao_aciona_trava(self):
        equiv = ItemNFeEntradaConferenciaEquivalencia.objects.create(item_conferencia=self.ctx['linha'])
        EstoqueBarra.objects.create(
            produto=self.ctx['prod'], item_conferencia=self.ctx['linha'],
            equivalencia_entrada=equiv, codigo_interno_barra='barra-v3-cancelada',
            status=EstoqueBarra.Status.CANCELADA,
        )
        trava = detectar_trava_estoque(self.ctx['conf'].pk)
        self.assertFalse(trava['bloqueado'])
        self.assertEqual(trava['elementos_afetados']['barras'], [])

    def test_atendimento_com_estoque_aplicado_bloqueia(self):
        saida = NFeSaida.objects.create(numero='1', fornecedor=self.ctx['forn'], data=date(2026, 6, 1))
        atendimento = AtendimentoEstoque.objects.create(
            nf_saida=saida, produto=self.ctx['prod'], quantidade_comprometida=Decimal('1'),
            estoque_fisico_aplicado=True,
        )
        AtendimentoEstoqueLinha.objects.create(
            atendimento=atendimento, conferencia=self.ctx['conf'],
            item_conferencia=self.ctx['linha'], quantidade=Decimal('1'),
        )
        self._assert_bloqueio()
        atendimento.estoque_fisico_aplicado = False
        atendimento.estoque_aplicado_em = timezone.now()
        atendimento.save(update_fields=['estoque_fisico_aplicado', 'estoque_aplicado_em'])
        self._assert_bloqueio()


@skipUnless(connection.vendor == 'postgresql', 'A verificação de espera usa pg_blocking_pids.')
@skipUnlessDBFeature('has_select_for_update')
class TravaEstoqueV3ConcorrenciaTests(TransactionTestCase):
    def test_lock_exige_transacao_externa(self):
        from django.db.transaction import TransactionManagementError

        ctx = _setup_conferencia('TV3TX')
        with self.assertRaises(TransactionManagementError):
            detectar_trava_estoque(ctx['conf'].pk, for_update=True)
        self.assertFalse(detectar_trava_estoque(ctx['conf'].pk)['bloqueado'])

    def test_escritor_real_de_barra_serializa_ajuste_fiscal(self):
        from apps.fiscal.aplicacao_estoque_barra_conferencia import aplicar_estoque_barras_composicao_conferencia
        from apps.fiscal.tests.test_aplicacao_estoque_barra_conferencia import _criar_composicao_tres_barras
        from apps.fiscal.tests.test_conferencia_equivalencia_entrada import _setup_tubo_conferencia

        ctx = _setup_tubo_conferencia('TV3BAR', qty='17.750', controla_composicao=True)
        outro = _segundo_item(ctx)
        _criar_composicao_tres_barras(ctx['linha'])
        admin = get_user_model().objects.create_superuser('v3_bar', 'v3bar@example.com', 'x')
        url = reverse('conferencia-item-fiscal-fiscal-adjust', kwargs={'pk': outro.pk})
        tentou = Event()
        resultados, pids = Queue(), Queue()

        def requisicao():
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    pids.put(cursor.fetchone()[0])
                client = APIClient()
                client.force_authenticate(admin)

                def observar(execute, sql, params, many, context):
                    if 'fiscal_nfeentradaconferencia' in sql.lower() and 'FOR UPDATE' in sql.upper():
                        tentou.set()
                    return execute(sql, params, many, context)

                with connection.execute_wrapper(observar):
                    resp = client.patch(url, {'ncm_efetivo': '12345678'}, format='json')
                resultados.put((resp.status_code, resp.json()))
            except Exception as exc:
                resultados.put(exc)
            finally:
                connection.close()

        with transaction.atomic():
            barras = aplicar_estoque_barras_composicao_conferencia(
                ctx['linha'], fornecedor_id=ctx['forn'].pk,
                nfe_entrada_historica_id=ctx['nf'].pk, conferencia_id=ctx['conf'].pk,
            )
            self.assertTrue(barras)
            thread = Thread(target=requisicao, daemon=True)
            thread.start()
            self.addCleanup(thread.join, 30)
            self.assertTrue(tentou.wait(15))
            pid = pids.get(timeout=5)
            bloqueado = False
            limite = monotonic() + 15
            while monotonic() < limite:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))', [pid])
                    bloqueado = cursor.fetchone()[0]
                if bloqueado:
                    break
                Event().wait(0.01)
            self.assertTrue(bloqueado, 'O ajuste não aguardou o escritor real de barras.')
        thread.join(timeout=30)
        self.assertFalse(thread.is_alive())
        resultado = resultados.get(timeout=5)
        if isinstance(resultado, Exception):
            raise resultado
        self.assertEqual(resultado[0], 409, resultado)
        self.assertEqual(resultado[1]['code'], 'ESTOQUE_JA_APLICADO')
        outro.refresh_from_db()
        self.assertEqual(outro.ncm_efetivo, '')

    def test_split_concorrente_e_revalidado_apos_lock_da_conferencia(self):
        ctx = _setup_conferencia('TV3C')
        outro = _segundo_item(ctx)
        admin = get_user_model().objects.create_superuser('v3_conc', 'v3conc@example.com', 'x')
        url = reverse('conferencia-item-fiscal-fiscal-adjust', kwargs={'pk': outro.pk})
        tentou = Event()
        resultados, pids = Queue(), Queue()

        def requisicao():
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    pids.put(cursor.fetchone()[0])
                client = APIClient()
                client.force_authenticate(admin)

                def observar(execute, sql, params, many, context):
                    if 'fiscal_nfeentradaconferencia' in sql.lower() and 'FOR UPDATE' in sql.upper():
                        tentou.set()
                    return execute(sql, params, many, context)

                with connection.execute_wrapper(observar):
                    resp = client.patch(url, {'ncm_efetivo': '12345678'}, format='json')
                resultados.put((resp.status_code, resp.json()))
            except Exception as exc:
                resultados.put(exc)
            finally:
                connection.close()

        with transaction.atomic():
            NFeEntradaConferencia.objects.select_for_update().get(pk=ctx['conf'].pk)
            thread = Thread(target=requisicao, daemon=True)
            thread.start()
            self.addCleanup(thread.join, 30)
            self.assertTrue(tentou.wait(15))
            pid = pids.get(timeout=5)
            bloqueado = False
            limite = monotonic() + 15
            while monotonic() < limite:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))', [pid])
                    bloqueado = cursor.fetchone()[0]
                if bloqueado:
                    break
                Event().wait(0.01)
            self.assertTrue(bloqueado, 'O PostgreSQL não confirmou espera pela conferência.')
            ItemNFeEntradaConferenciaCorridaSplit.objects.create(
                item_conferencia=ctx['linha'], ordem=1,
                quantidade=Decimal('1'), quantidade_aplicada=Decimal('1'),
            )
        thread.join(timeout=30)
        self.assertFalse(thread.is_alive())
        resultado = resultados.get(timeout=5)
        if isinstance(resultado, Exception):
            raise resultado
        self.assertEqual(resultado[0], 409, resultado)
        self.assertEqual(resultado[1]['code'], 'ESTOQUE_JA_APLICADO')
        outro.refresh_from_db()
        self.assertEqual(outro.ncm_efetivo, '')
        self.assertFalse(ItemConferenciaFiscalOverride.objects.exists())
