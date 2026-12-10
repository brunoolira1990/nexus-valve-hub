"""Expedição Fase 1B.5 — filtros operacionais (período/motorista/atraso), Chatter e busca global EXP-..."""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Transportadora
from apps.comercial.models import PedidoVenda
from apps.core.busca_global import _buscar_expedicoes
from apps.expedicao.models import Expedicao, StatusExpedicao, TipoOperacaoExpedicao


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.'
        f'{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-'
        f'{int(h[8:10], 16) % 97:02d}'
    )


class ExpedicaoFase1b5Tests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'exp1b5_{uuid.uuid4().hex[:6]}', 'exp1b5@test.com', 'secret')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        self.cliente = Cliente.objects.create(razao_social='INDUSTRIA OMEGA LTDA', cnpj=_cnpj())
        self.transportadora = Transportadora.objects.create(razao_social='RAPIDO VALVULAS LTDA', cnpj=_cnpj())
        self.hoje = timezone.localdate()

        self.pv = PedidoVenda.objects.create(
            numero='PV-1B5-0001',
            cliente=self.cliente,
            data=self.hoje,
            pedido_cliente_numero='OC-BUSCA-1B5',
        )

        self.exp_atrasada = Expedicao.objects.create(
            codigo='EXP-20261207-9901',
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.EM_TRANSITO,
            cliente=self.cliente,
            transportadora=self.transportadora,
            pedido_venda=self.pv,
            motorista_nome='Carlos Silva',
            placa_veiculo='EXP9B01',
            data_prevista_entrega=self.hoje - timedelta(days=2),
        )
        self.exp_entregue_passado = Expedicao.objects.create(
            codigo='EXP-20261207-9902',
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.ENTREGUE_CLIENTE,
            cliente=self.cliente,
            motorista_nome='João Entregue',
            data_prevista_entrega=self.hoje - timedelta(days=3),
        )
        self.exp_futura = Expedicao.objects.create(
            codigo='EXP-20261207-9903',
            tipo_operacao=TipoOperacaoExpedicao.RETIRADA_FORNECEDOR,
            status=StatusExpedicao.AGUARDANDO_SEPARACAO,
            cliente=self.cliente,
            motorista_nome='Maria Souza',
            data_prevista_entrega=self.hoje + timedelta(days=5),
        )

    def test_filtros_operacionais_periodo_motorista_atraso_e_resumo(self):
        # 1) Somente em atraso exclui ENTREGUE_CLIENTE e datas futuras
        r_atr = self.client.get('/api/expedicoes/', {'atrasadas': '1'})
        self.assertEqual(r_atr.status_code, status.HTTP_200_OK)
        self.assertEqual(r_atr.data['count'], 1)
        self.assertEqual(r_atr.data['results'][0]['id'], self.exp_atrasada.pk)
        self.assertTrue(r_atr.data['results'][0]['em_atraso'])
        self.assertEqual(r_atr.data['resumo']['atrasadas'], 1)

        # Alias atraso=true
        r_atr2 = self.client.get('/api/expedicoes/', {'atraso': 'true'})
        self.assertEqual(r_atr2.status_code, status.HTTP_200_OK)
        self.assertEqual(r_atr2.data['count'], 1)

        # 2) Filtro por motorista
        r_mot = self.client.get('/api/expedicoes/', {'motorista': 'Maria Souza'})
        self.assertEqual(r_mot.status_code, status.HTTP_200_OK)
        self.assertEqual(r_mot.data['count'], 1)
        self.assertEqual(r_mot.data['results'][0]['id'], self.exp_futura.pk)
        self.assertFalse(r_mot.data['results'][0]['em_atraso'])

        # 3) Filtro por período de previsão de entrega
        de = (self.hoje + timedelta(days=1)).isoformat()
        ate = (self.hoje + timedelta(days=10)).isoformat()
        r_per = self.client.get('/api/expedicoes/', {'prev_entrega_de': de, 'prev_entrega_ate': ate})
        self.assertEqual(r_per.status_code, status.HTTP_200_OK)
        self.assertEqual(r_per.data['count'], 1)
        self.assertEqual(r_per.data['results'][0]['id'], self.exp_futura.pk)

    def test_chatter_notas_para_entity_type_expedicao(self):
        r_post = self.client.post(
            '/api/chatter/notas/',
            {
                'entity_type': 'expedicao',
                'entity_id': self.exp_atrasada.pk,
                'texto': 'Motorista confirmou previsão de chegada na portaria 2.',
            },
            format='json',
        )
        self.assertEqual(r_post.status_code, status.HTTP_201_CREATED, r_post.data)
        self.assertEqual(r_post.data['entity_type'], 'expedicao')
        self.assertEqual(r_post.data['entity_id'], self.exp_atrasada.pk)

        r_get = self.client.get(
            '/api/chatter/notas/',
            {'entity_type': 'expedicao', 'entity_id': self.exp_atrasada.pk},
        )
        self.assertEqual(r_get.status_code, status.HTTP_200_OK)
        self.assertEqual(r_get.data['count'], 1)
        self.assertIn('portaria 2', r_get.data['results'][0]['texto'])

    def test_busca_global_inclui_expedicao_exp_sem_n_mais_1(self):
        # 1) Query única sem N+1 no helper _buscar_expedicoes
        with self.assertNumQueries(1):
            itens = _buscar_expedicoes('EXP-20261207-9901')
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]['tipo'], 'expedicao')
        self.assertEqual(itens[0]['grupo'], 'Logística')
        self.assertEqual(itens[0]['titulo'], 'EXP-20261207-9901')
        self.assertEqual(itens[0]['url'], f'/expedicao/{self.exp_atrasada.pk}')
        self.assertIn('OC: OC-BUSCA-1B5', itens[0]['subtitulo'])

        # 2) Endpoint /api/busca-global/ retorna a expedição priorizada no topo
        r = self.client.get('/api/busca-global/', {'q': 'EXP-20261207-9901'})
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(r.data['resultados']), 1)
        primeiro = r.data['resultados'][0]
        self.assertEqual(primeiro['tipo'], 'expedicao')
        self.assertEqual(primeiro['titulo'], 'EXP-20261207-9901')
        self.assertEqual(primeiro['url'], f'/expedicao/{self.exp_atrasada.pk}')
