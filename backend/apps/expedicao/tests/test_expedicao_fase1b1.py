"""Expedição Fase 1B.1 — máquina de estados, ExpedicaoEvento, proteção NF-e, auditoria e reversibilidade."""

from __future__ import annotations

import uuid
from datetime import date

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Colaborador, Empresa, Fornecedor
from apps.expedicao.models import (
    Expedicao,
    ExpedicaoEvento,
    StatusExpedicao,
    TipoEventoExpedicao,
    TipoOperacaoExpedicao,
)
from apps.fiscal.models import NFeSaida


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.'
        f'{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-'
        f'{int(h[8:10], 16) % 97:02d}'
    )


class ExpedicaoFase1b1Tests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'exp1b1_{uuid.uuid4().hex[:6]}', 'exp1b1@test.com', 'secret')
        self.colaborador = Colaborador.objects.create(
            nome='Lucas Logística',
            usuario=self.user,
            ativo=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.cliente = Cliente.objects.create(razao_social='CLIENTE 1B1 TEST', cnpj=_cnpj())
        self.fornecedor = Fornecedor.objects.create(razao_social='FORN 1B1 TEST', cnpj=_cnpj())
        self.empresa = Empresa.objects.create(
            razao_social='EMPRESA 1B1 LTDA',
            cnpj=_cnpj(),
            uf='SP',
        )

    def _payload(self, **extra):
        base = {
            'tipo_operacao': TipoOperacaoExpedicao.RETIRADA_FORNECEDOR,
            'status': StatusExpedicao.RASCUNHO,
            'cliente': self.cliente.pk,
            'fornecedor': self.fornecedor.pk,
            'motorista_nome': 'Pedro Motorista',
            'motorista_documento': '123.456.789-00',
            'telefone_motorista': '(11) 99999-0000',
            'placa_veiculo': 'XYZ9A88',
            'volumes': 2,
        }
        base.update(extra)
        return base

    def test_maquina_estados_timestamps_automaticos_eventos_e_auditoria(self):
        # 1) Criar expedição -> registra evento CRIADA e RegistroAuditoria CREATE (mascarando PII)
        r_create = self.client.post('/api/expedicoes/', self._payload(), format='json')
        self.assertEqual(r_create.status_code, status.HTTP_201_CREATED, r_create.data)
        exp_id = r_create.data['id']
        self.assertIn(StatusExpedicao.MOTORISTA_ENVIADO, r_create.data['transicoes_permitidas'])
        self.assertNotIn(StatusExpedicao.ENTREGUE_CLIENTE, r_create.data['transicoes_permitidas'])

        aud_create = RegistroAuditoria.objects.filter(
            app_label='expedicao',
            model_name='expedicao',
            object_id=exp_id,
            operacao='CREATE',
        ).first()
        self.assertIsNotNone(aud_create)
        self.assertEqual(aud_create.alteracoes['motorista_documento'], {'sensivel': True, 'alterado': True})
        self.assertEqual(aud_create.alteracoes['telefone_motorista'], {'sensivel': True, 'alterado': True})

        # 2) Transição inválida: RASCUNHO -> ENTREGUE_CLIENTE é bloqueada
        r_inv = self.client.post(
            f'/api/expedicoes/{exp_id}/alterar-status/',
            {'status': StatusExpedicao.ENTREGUE_CLIENTE},
            format='json',
        )
        self.assertEqual(r_inv.status_code, status.HTTP_400_BAD_REQUEST)

        # 3) Fluxo válido: RASCUNHO -> MOTORISTA_ENVIADO -> RETIRADO_FORNECEDOR (carimba retirada real) -> ENTREGUE_CLIENTE (carimba entrega real)
        r_m = self.client.post(
            f'/api/expedicoes/{exp_id}/alterar-status/',
            {'status': StatusExpedicao.MOTORISTA_ENVIADO},
            format='json',
        )
        self.assertEqual(r_m.status_code, status.HTTP_200_OK)

        r_ret = self.client.post(
            f'/api/expedicoes/{exp_id}/alterar-status/',
            {'status': StatusExpedicao.RETIRADO_FORNECEDOR},
            format='json',
        )
        self.assertEqual(r_ret.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(r_ret.data['data_hora_retirada_real'])

        r_ent = self.client.post(
            f'/api/expedicoes/{exp_id}/alterar-status/',
            {'status': StatusExpedicao.ENTREGUE_CLIENTE},
            format='json',
        )
        self.assertEqual(r_ent.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(r_ent.data['data_hora_entrega_real'])
        self.assertEqual(r_ent.data['transicoes_permitidas'], [])

        # 4) Terminal ENTREGUE_CLIENTE bloqueia nova mudança de status, PATCH e cancelamento
        self.assertEqual(
            self.client.post(
                f'/api/expedicoes/{exp_id}/alterar-status/',
                {'status': StatusExpedicao.EM_TRANSITO},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                f'/api/expedicoes/{exp_id}/',
                {'volumes': 5},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                f'/api/expedicoes/{exp_id}/cancelar/',
                {'motivo': 'Tentativa após entrega'},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # 5) Endpoint GET /api/expedicoes/<id>/eventos/ sem N+1 (4 queries constantes)
        with self.assertNumQueries(4):
            r_ev = self.client.get(f'/api/expedicoes/{exp_id}/eventos/')
        self.assertEqual(r_ev.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ev.data['count'], 4)
        self.assertEqual(r_ev.data['results'][0]['usuario_nome'], 'Lucas Logística')
        tipos = [row['tipo'] for row in r_ev.data['results']]
        self.assertIn(TipoEventoExpedicao.CRIADA, tipos)
        self.assertIn(TipoEventoExpedicao.STATUS_ALTERADO, tipos)

        # 6) Auditoria acessível pela API central para ('expedicao', 'expedicao')
        self.user.is_superuser = True
        self.user.save(update_fields=['is_superuser'])
        r_aud = self.client.get(f'/api/auditoria/objetos/expedicao/expedicao/{exp_id}/')
        self.assertEqual(r_aud.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(r_aud.data['count'], 4)

    def test_protecao_nfe_homologacao_cancelada_e_modalidade_frete_9(self):
        nf_homol = NFeSaida.objects.create(
            numero='501',
            data=date(2026, 8, 20),
            cliente=self.cliente,
            status='AUTORIZADA',
            ambiente_emissao=NFeSaida.AmbienteEmissao.HOMOLOGACAO,
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
            empresa_emitente=self.empresa,
        )
        r_homol = self.client.post(
            '/api/expedicoes/',
            self._payload(nfe_saida=nf_homol.pk),
            format='json',
        )
        self.assertEqual(r_homol.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('homologação', r_homol.data['mensagem'].lower())

        nf_canc = NFeSaida.objects.create(
            numero='502',
            data=date(2026, 8, 20),
            cliente=self.cliente,
            status='CANCELADA',
            cancelada_em=timezone.now(),
            empresa_emitente=self.empresa,
        )
        r_canc = self.client.post(
            '/api/expedicoes/',
            self._payload(nfe_saida=nf_canc.pk),
            format='json',
        )
        self.assertEqual(r_canc.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('cancelada', r_canc.data['mensagem'].lower())

        # NF-e rascunho com modalidade_frete='9' (sem frete) NÃO tem numeracao_volumes alterada
        nf_mod9 = NFeSaida.objects.create(
            numero='503',
            data=date(2026, 8, 20),
            cliente=self.cliente,
            status='RASCUNHO',
            modalidade_frete='9',
            empresa_emitente=self.empresa,
        )
        r_mod9 = self.client.post(
            '/api/expedicoes/',
            self._payload(nfe_saida=nf_mod9.pk),
            format='json',
        )
        self.assertEqual(r_mod9.status_code, status.HTTP_201_CREATED, r_mod9.data)
        nf_mod9.refresh_from_db()
        self.assertEqual(nf_mod9.numeracao_volumes, '')

    def test_excluir_rascunho_audita_delete_e_bloqueia_fora_de_rascunho(self):
        r_create = self.client.post('/api/expedicoes/', self._payload(), format='json')
        exp_id = r_create.data['id']
        r_del = self.client.delete(f'/api/expedicoes/{exp_id}/')
        self.assertEqual(r_del.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Expedicao.objects.filter(pk=exp_id).exists())
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='expedicao',
                model_name='expedicao',
                object_id=exp_id,
                operacao='DELETE',
            ).exists(),
        )

        # Fora de rascunho não pode excluir
        r2 = self.client.post(
            '/api/expedicoes/',
            self._payload(status=StatusExpedicao.AGUARDANDO_SEPARACAO),
            format='json',
        )
        r2_del = self.client.delete(f"/api/expedicoes/{r2.data['id']}/")
        self.assertEqual(r2_del.status_code, status.HTTP_400_BAD_REQUEST)


class ExpedicaoMigrationReversibilidadeTests(TransactionTestCase):
    def test_migrate_reversivel_0002_para_0001_e_reaplicacao(self):
        executor = MigrationExecutor(connection)
        leaf_nodes = list(executor.loader.graph.leaf_nodes('expedicao'))
        tabela = 'expedicao_expedicaoevento'

        self.assertIn(tabela, set(connection.introspection.table_names()))
        try:
            executor.migrate([('expedicao', '0001_initial')])
            executor.loader.build_graph()
            self.assertNotIn(tabela, set(connection.introspection.table_names()))

            executor.migrate([('expedicao', '0002_expedicao_evento')])
            executor.loader.build_graph()
            self.assertIn(tabela, set(connection.introspection.table_names()))
        finally:
            executor.migrate(leaf_nodes)
            executor.loader.build_graph()
