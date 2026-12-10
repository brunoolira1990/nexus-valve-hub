"""Fluxo operacional NF-e de Saída <-> Expedição: rascunho/nVol, modFrete=9 e vínculo pós-autorização."""

from __future__ import annotations

import uuid
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.comercial.models import PedidoVenda
from apps.expedicao.models import StatusExpedicao, TipoOperacaoExpedicao
from apps.fiscal.models import NFeSaida


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.'
        f'{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-'
        f'{int(h[8:10], 16) % 97:02d}'
    )


class ExpedicaoNfeFluxoVolumesTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'expnfe_{uuid.uuid4().hex[:6]}', 'expnfe@test.com', 'secret')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        self.empresa = Empresa.objects.create(
            razao_social='NEXUS EMISSORA LTDA',
            cnpj=_cnpj(),
            uf='SP',
        )
        self.cliente = Cliente.objects.create(razao_social='CLIENTE FLUXO NFE SA', cnpj=_cnpj())
        self.pv = PedidoVenda.objects.create(
            numero='PV-FLUXO-77',
            cliente=self.cliente,
            data=date(2026, 12, 7),
            pedido_cliente_numero='OC-FLUXO-77',
        )

    def test_fluxo_rascunho_sincronizacao_nvol_mod9_e_pos_autorizacao_imutavel_auditada(self):
        # 1) NF-e em rascunho (produção) com modalidade_frete='9' -> cria expedição SEM forçar numeracao_volumes
        nf_rascunho = NFeSaida.objects.create(
            numero='77001',
            data=date(2026, 12, 7),
            cliente=self.cliente,
            empresa_emitente=self.empresa,
            pedido_venda=self.pv,
            pedido_cliente_numero='OC-FLUXO-77',
            status='RASCUNHO',
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
            modalidade_frete='9',
        )
        r_create = self.client.post(
            '/api/expedicoes/',
            {
                'tipo_operacao': TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
                'status': StatusExpedicao.RASCUNHO,
                'cliente': self.cliente.pk,
                'pedido_venda': self.pv.pk,
                'nfe_saida': nf_rascunho.pk,
                'volumes': 2,
            },
            format='json',
        )
        self.assertEqual(r_create.status_code, status.HTTP_201_CREATED, r_create.data)
        exp_id = r_create.data['id']
        exp_codigo = r_create.data['codigo']
        self.assertFalse(r_create.data['nfe_saida_autorizada'])
        self.assertEqual(r_create.data['nfe_saida_modalidade_frete'], '9')
        self.assertEqual(r_create.data['nfe_saida_numeracao_volumes'], '')
        self.assertEqual(r_create.data['pedido_cliente_numero'], 'OC-FLUXO-77')

        nf_rascunho.refresh_from_db()
        self.assertEqual(nf_rascunho.numeracao_volumes, '')

        # Sincronização explícita com modalidade 9 é rejeitada com 400
        r_sync_mod9 = self.client.post(f'/api/expedicoes/{exp_id}/sincronizar-numeracao-nfe/', {}, format='json')
        self.assertEqual(r_sync_mod9.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('modalidade 9', r_sync_mod9.data['mensagem'].lower())

        # 2) Operador altera modalidade_frete para '0' no rascunho -> sincronização aplica EXP-... em numeracao_volumes
        nf_rascunho.modalidade_frete = '0'
        nf_rascunho.save(update_fields=['modalidade_frete'])

        r_sync_ok = self.client.post(f'/api/expedicoes/{exp_id}/sincronizar-numeracao-nfe/', {}, format='json')
        self.assertEqual(r_sync_ok.status_code, status.HTTP_200_OK, r_sync_ok.data)
        self.assertEqual(r_sync_ok.data['nfe_saida_numeracao_volumes'], exp_codigo)
        nf_rascunho.refresh_from_db()
        self.assertEqual(nf_rascunho.numeracao_volumes, exp_codigo)

        # 3) NF-e é transmitida/autorizada em produção -> GET exibe chave, nVol, xPed read-only e bloqueia mutação
        chave_prod = '35261212345678000199550010000770011000770019'
        nf_rascunho.status = 'AUTORIZADA'
        nf_rascunho.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO
        nf_rascunho.chave_acesso = chave_prod
        nf_rascunho.save(update_fields=['status', 'status_emissao_sefaz', 'chave_acesso'])

        r_det = self.client.get(f'/api/expedicoes/{exp_id}/')
        self.assertEqual(r_det.status_code, status.HTTP_200_OK)
        self.assertTrue(r_det.data['nfe_saida_autorizada'])
        self.assertEqual(r_det.data['nfe_saida_chave_acesso'], chave_prod)
        self.assertEqual(r_det.data['nfe_saida_numeracao_volumes'], exp_codigo)
        self.assertEqual(r_det.data['pedido_cliente_numero'], 'OC-FLUXO-77')

        r_sync_aut = self.client.post(f'/api/expedicoes/{exp_id}/sincronizar-numeracao-nfe/', {}, format='json')
        self.assertEqual(r_sync_aut.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('imutável', r_sync_aut.data['mensagem'].lower())

        # 4) Vínculo definitivo pós-autorização (expedição criada pelo PV, depois vinculada à NF-e autorizada)
        chave_aut2 = '35261212345678000199550010000770021000770020'
        nf_aut2 = NFeSaida.objects.create(
            numero='77002',
            numero_nfe='77002',
            data=date(2026, 12, 7),
            cliente=self.cliente,
            empresa_emitente=self.empresa,
            pedido_venda=self.pv,
            pedido_cliente_numero='OC-POS-AUT-77',
            numeracao_volumes='NVOL-FIXO-99',
            chave_acesso=chave_aut2,
            status='AUTORIZADA',
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
            modalidade_frete='0',
        )
        r_exp2 = self.client.post(
            '/api/expedicoes/',
            {
                'tipo_operacao': TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
                'status': StatusExpedicao.AGUARDANDO_SEPARACAO,
                'cliente': self.cliente.pk,
                'pedido_venda': self.pv.pk,
            },
            format='json',
        )
        self.assertEqual(r_exp2.status_code, status.HTTP_201_CREATED)
        exp2_id = r_exp2.data['id']

        r_link = self.client.patch(
            f'/api/expedicoes/{exp2_id}/',
            {'nfe_saida': nf_aut2.pk},
            format='json',
        )
        self.assertEqual(r_link.status_code, status.HTTP_200_OK, r_link.data)
        self.assertTrue(r_link.data['nfe_saida_autorizada'])
        self.assertEqual(r_link.data['nfe_saida_chave_acesso'], chave_aut2)
        self.assertEqual(r_link.data['nfe_saida_numeracao_volumes'], 'NVOL-FIXO-99')
        self.assertEqual(r_link.data['pedido_cliente_numero'], 'OC-POS-AUT-77')

        # NF-e autorizada não sofreu qualquer alteração
        nf_aut2.refresh_from_db()
        self.assertEqual(nf_aut2.numeracao_volumes, 'NVOL-FIXO-99')
        self.assertEqual(nf_aut2.chave_acesso, chave_aut2)

        # Vínculo pós-autorização registrado na auditoria
        aud = RegistroAuditoria.objects.filter(
            app_label='expedicao',
            model_name='expedicao',
            object_id=exp2_id,
            operacao='UPDATE',
        ).first()
        self.assertIsNotNone(aud)
        self.assertEqual(aud.alteracoes['nfe_saida_id']['depois'], nf_aut2.pk)
