"""Rota do motorista sem internet (27/12/2026).

Horário real do aparelho, chave única por registro (reenvio não
duplica canhoto/conferência) e conflito seguro: parada já concluída no
escritório não é sobrescrita — o registro fica guardado para conferir.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.comercial.models import ItemPedidoCompra, PedidoCompra, PedidoVenda
from apps.expedicao.models import (
    CanhotoEntrega,
    Expedicao,
    ExpedicaoEvento,
    ItemExpedicao,
    RegistroMotoristaAparelho,
    StatusCanhoto,
    StatusExpedicao,
    TipoEventoExpedicao,
)
from apps.fiscal.models import ItemNFeSaida, NFeSaida
from apps.produtos.models import Produto

User = get_user_model()
PNG = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
    b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01'
    b'\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
)


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class MotoristaOfflineTests(TestCase):
    def setUp(self):
        self.motorista = User.objects.create_user(
            'carlosoffline', 'c@offline.com', 'x',
            first_name='Carlos', last_name='Offline',
        )
        grupo, _ = Group.objects.get_or_create(name='motorista')
        self.motorista.groups.add(grupo)
        self.emp = Empresa.objects.create(
            razao_social='Nexus Offline', cnpj=_cnpj(), uf='SP',
        )
        self.cli = Cliente.objects.create(
            razao_social='Cliente Offline', cnpj=_cnpj(), uf='SP',
            logradouro='Rua A', numero='10', cidade='São Paulo',
        )
        self.forn = Fornecedor.objects.create(
            razao_social='Fornecedor Offline', cnpj=_cnpj(), uf='SP',
            logradouro='Rua C', numero='30', cidade='Osasco',
        )
        self.produto = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            descricao='Valvula esfera 2 pol',
            codigo_completo='VE-OFF-1', unidade='UN',
        )
        self.pv = PedidoVenda.objects.create(
            numero='PED-OFF-1', cliente=self.cli, empresa_emitente=self.emp,
            data=date.today(),
        )
        self.nfe = NFeSaida.objects.create(
            numero='9201', cliente=self.cli, pedido_venda=self.pv,
            empresa_emitente=self.emp, data=date.today(),
        )
        ItemNFeSaida.objects.create(
            nf=self.nfe, produto=self.produto,
            quantidade=Decimal('4'), valor=Decimal('100'),
        )
        self.pc = PedidoCompra.objects.create(
            numero='PC-OFF-1', empresa=self.emp, fornecedor=self.forn,
            data=date.today(),
        )
        ItemPedidoCompra.objects.create(
            pedido=self.pc, produto=self.produto, quantidade=Decimal('7'),
            valor_unitario=Decimal('10'),
        )
        self.client = APIClient()
        self.client.force_authenticate(self.motorista)
        self.hoje = timezone.localdate().isoformat()
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.entrega_id = resp.data['id']
        resp = self.client.post('/api/motorista/rota/adicionar/', {
            'documento_tipo': 'pedido_compra', 'documento_id': self.pc.pk,
            'data': self.hoje,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.coleta_id = resp.data['id']

    def _assinatura(self):
        return SimpleUploadedFile('assinatura.png', PNG, content_type='image/png')

    def test_horario_do_aparelho_e_reenvio_sem_duplicar(self):
        saiu = timezone.now() - timedelta(hours=3)
        chave_sair = str(uuid.uuid4())
        for _ in range(2):
            resp = self.client.post(
                f'/api/motorista/paradas/{self.entrega_id}/acao/',
                {
                    'acao': 'sair', 'chave_registro': chave_sair,
                    'registrado_em': saiu.isoformat(), 'sem_internet': True,
                }, format='json',
            )
            self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(resp.data['registro']['repetido'])
        exp = Expedicao.objects.get(pk=self.entrega_id)
        self.assertEqual(exp.status, StatusExpedicao.MOTORISTA_ENVIADO)
        self.assertAlmostEqual(
            exp.saiu_em.timestamp(), saiu.timestamp(), delta=2,
        )
        self.assertEqual(
            ExpedicaoEvento.objects.filter(
                expedicao=exp, tipo=TipoEventoExpedicao.MOTORISTA_SAIU,
            ).count(),
            1,
        )

        assinou = timezone.now() - timedelta(hours=1)
        chave = str(uuid.uuid4())
        for _ in range(2):
            resp = self.client.post(
                f'/api/motorista/paradas/{self.entrega_id}/concluir/',
                {
                    'recebedor_nome': 'Maria Recebeu',
                    'recebedor_documento': '123',
                    'assinatura': self._assinatura(),
                    'chave_registro': chave,
                    'registrado_em': assinou.isoformat(),
                    'sem_internet': 'true',
                }, format='multipart',
            )
            self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['registro']['repetido'])
        self.assertEqual(
            CanhotoEntrega.objects.filter(expedicao_id=self.entrega_id).count(), 1,
        )
        exp.refresh_from_db()
        self.assertEqual(exp.status, StatusExpedicao.ENTREGUE_CLIENTE)
        self.assertAlmostEqual(
            exp.data_hora_entrega_real.timestamp(), assinou.timestamp(), delta=2,
        )
        self.nfe.refresh_from_db()
        self.assertAlmostEqual(
            self.nfe.entregue_em.timestamp(), assinou.timestamp(), delta=2,
        )
        canhoto = CanhotoEntrega.objects.get(expedicao_id=self.entrega_id)
        self.assertAlmostEqual(
            canhoto.data_hora_entrega.timestamp(), assinou.timestamp(), delta=2,
        )
        self.assertEqual(
            RegistroMotoristaAparelho.objects.filter(chave=chave).count(), 1,
        )

    def test_conferencia_offline_com_divergencia_e_reenvio(self):
        item = ItemExpedicao.objects.get(expedicao_id=self.coleta_id)
        quando = timezone.now() - timedelta(hours=2)
        chave = str(uuid.uuid4())
        payload = {
            'itens': [{
                'id': item.pk, 'quantidade_motorista': '6',
                'divergencia_motivo': 'Faltou 1 caixa no fornecedor',
            }],
            'chave_registro': chave,
            'registrado_em': quando.isoformat(), 'sem_internet': True,
        }
        for _ in range(2):
            resp = self.client.post(
                f'/api/motorista/paradas/{self.coleta_id}/conferir-carga/',
                payload, format='json',
            )
            self.assertEqual(resp.status_code, 200, resp.data)
            self.assertEqual(resp.data['divergencias'], 1)
        self.assertTrue(resp.data['registro']['repetido'])
        item.refresh_from_db()
        self.assertTrue(item.motorista_conferido)
        self.assertAlmostEqual(
            item.motorista_conferido_em.timestamp(), quando.timestamp(), delta=2,
        )
        self.assertEqual(
            ExpedicaoEvento.objects.filter(
                expedicao_id=self.coleta_id,
                tipo=TipoEventoExpedicao.CONFERENCIA_MOTORISTA,
            ).count(),
            1,
        )

    def test_conflito_parada_concluida_no_escritorio_nao_sobrescreve(self):
        # Escritório conclui enquanto o motorista está sem internet.
        exp = Expedicao.objects.get(pk=self.entrega_id)
        horario_escritorio = timezone.now() - timedelta(minutes=30)
        exp.status = StatusExpedicao.ENTREGUE_CLIENTE
        exp.recebedor_nome = 'Joao Escritorio'
        exp.data_hora_entrega_real = horario_escritorio
        exp.save()

        resp = self.client.post(
            f'/api/motorista/paradas/{self.entrega_id}/concluir/',
            {
                'recebedor_nome': 'Maria Recebeu',
                'assinatura': self._assinatura(),
                'chave_registro': str(uuid.uuid4()),
                'registrado_em': (
                    timezone.now() - timedelta(hours=1)
                ).isoformat(),
                'sem_internet': 'true',
            }, format='multipart',
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['registro']['conflito'])
        exp.refresh_from_db()
        self.assertEqual(exp.recebedor_nome, 'Joao Escritorio')
        self.assertAlmostEqual(
            exp.data_hora_entrega_real.timestamp(),
            horario_escritorio.timestamp(), delta=2,
        )
        canhoto = CanhotoEntrega.objects.get(expedicao_id=self.entrega_id)
        self.assertEqual(canhoto.status, StatusCanhoto.DIVERGENCIA)
        self.assertEqual(canhoto.recebedor_nome, 'Maria Recebeu')
        self.assertTrue(canhoto.assinatura)
        evento = ExpedicaoEvento.objects.filter(
            expedicao=exp, tipo=TipoEventoExpedicao.REGISTRO_OFFLINE,
        ).first()
        self.assertIsNotNone(evento)
        self.assertIn('sem internet', evento.descricao)
        self.assertIn('Nada foi sobrescrito', evento.descricao)

        # Ocorrência atrasada também fica guardada, sem mudar o status.
        resp = self.client.post(
            f'/api/motorista/paradas/{self.entrega_id}/acao/',
            {
                'acao': 'ocorrencia', 'descricao': 'Portaria demorou',
                'chave_registro': str(uuid.uuid4()),
                'registrado_em': (
                    timezone.now() - timedelta(hours=1)
                ).isoformat(),
                'sem_internet': True,
            }, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(resp.data['registro']['conflito'])
        exp.refresh_from_db()
        self.assertEqual(exp.status, StatusExpedicao.ENTREGUE_CLIENTE)
        self.assertNotEqual(exp.ocorrencia_descricao, 'Portaria demorou')

    def test_horario_futuro_absurdo_e_rejeitado(self):
        resp = self.client.post(
            f'/api/motorista/paradas/{self.coleta_id}/acao/',
            {
                'acao': 'sair', 'chave_registro': str(uuid.uuid4()),
                'registrado_em': (
                    timezone.now() + timedelta(days=2)
                ).isoformat(),
                'sem_internet': True,
            }, format='json',
        )
        self.assertEqual(resp.status_code, 400, resp.data)
        self.assertIn('relógio do aparelho', resp.data['mensagem'])
        exp = Expedicao.objects.get(pk=self.coleta_id)
        self.assertIsNone(exp.saiu_em)

    def test_adicionar_e_reordenar_reenvio_sem_duplicar(self):
        chave = str(uuid.uuid4())
        payload = {
            'documento_tipo': 'nfe', 'documento_id': self.nfe.pk,
            'destino_tipo': 'CLIENTE', 'data': self.hoje,
            'chave_registro': chave,
            'registrado_em': (
                timezone.now() - timedelta(hours=1)
            ).isoformat(),
            'sem_internet': True,
        }
        for _ in range(2):
            resp = self.client.post(
                '/api/motorista/rota/adicionar/', payload, format='json',
            )
            self.assertEqual(resp.status_code, 201, resp.data)
            self.assertEqual(resp.data['id'], self.entrega_id)
        self.assertTrue(resp.data['registro']['repetido'])
        self.assertEqual(
            Expedicao.objects.filter(nfe_saida=self.nfe).count(), 1,
        )

        chave_ordem = str(uuid.uuid4())
        ordem = {
            'ids': [self.coleta_id, self.entrega_id],
            'chave_registro': chave_ordem,
            'registrado_em': timezone.now().isoformat(),
            'sem_internet': True,
        }
        for _ in range(2):
            resp = self.client.post(
                '/api/motorista/rota/reordenar/', ordem, format='json',
            )
            self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(resp.data['registro']['repetido'])
        self.assertEqual(
            Expedicao.objects.get(pk=self.coleta_id).rota_ordem, 1,
        )


class MotoristaDespesasOfflineTests(TestCase):
    setUp = MotoristaOfflineTests.setUp
    _assinatura = MotoristaOfflineTests._assinatura
    """Pedágio, combustível e quilometragem na mesma fila do aparelho."""

    def test_pedagio_e_abastecimento_offline_sem_duplicar(self):
        quando = timezone.now() - timedelta(hours=2)
        chave = str(uuid.uuid4())
        for _ in range(2):
            resp = self.client.post('/api/motorista/pedagios/', {
                'valor': '12.50', 'praca_local': 'Praça Anhanguera km 20',
                'forma_pagamento': 'SEM_PARAR', 'placa': 'ABC1D23',
                'rota_data': self.hoje, 'expedicao_id': self.entrega_id,
                'comprovante': self._assinatura(),
                'chave_registro': chave,
                'registrado_em': quando.isoformat(), 'sem_internet': 'true',
            }, format='multipart')
            self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['registro']['repetido'])
        self.assertEqual(resp.data['item']['valor'], '12.50')
        self.assertTrue(resp.data['item']['tem_comprovante'])

        chave_abast = str(uuid.uuid4())
        for _ in range(2):
            resp = self.client.post('/api/motorista/abastecimentos/', {
                'valor_total': '300.00', 'litros': '50',
                'tipo_combustivel': 'DIESEL', 'posto': 'Posto Estrada',
                'odometro_km': '100250', 'forma_pagamento': 'CARTAO',
                'placa': 'ABC1D23', 'rota_data': self.hoje,
                'chave_registro': chave_abast,
                'registrado_em': quando.isoformat(), 'sem_internet': 'true',
            }, format='multipart')
            self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['registro']['repetido'])
        # Preço por litro calculado: 300 / 50 = 6,000.
        self.assertEqual(resp.data['item']['preco_litro'], '6.000')

        resp = self.client.get('/api/motorista/despesas/', {
            'data_inicio': self.hoje, 'data_fim': self.hoje,
        })
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['totais']['pedagios_valor'], '12.50')
        self.assertEqual(resp.data['totais']['abastecimentos_valor'], '300.00')
        self.assertEqual(resp.data['totais']['litros'], '50.000')
        self.assertEqual(len(resp.data['pedagios']), 1)
        self.assertEqual(len(resp.data['abastecimentos']), 1)

    def test_quilometragem_km_rodados_e_final_menor_barrado(self):
        for momento, km in (('INICIO', '100000'),):
            resp = self.client.post('/api/motorista/quilometragem/', {
                'momento': momento, 'km': km, 'placa': 'ABC1D23',
                'rota_data': self.hoje, 'chave_registro': str(uuid.uuid4()),
                'registrado_em': timezone.now().isoformat(),
                'sem_internet': True,
            }, format='json')
            self.assertEqual(resp.status_code, 201, resp.data)
        # Final menor que o inicial: barrado com aviso, nada gravado.
        resp = self.client.post('/api/motorista/quilometragem/', {
            'momento': 'FIM', 'km': '99900', 'placa': 'ABC1D23',
            'rota_data': self.hoje, 'chave_registro': str(uuid.uuid4()),
            'registrado_em': timezone.now().isoformat(),
            'sem_internet': True,
        }, format='json')
        self.assertEqual(resp.status_code, 400, resp.data)
        self.assertIn('menor que o km ao sair', resp.data['mensagem'])
        # Corrigido: registra e o km rodados aparece.
        resp = self.client.post('/api/motorista/quilometragem/', {
            'momento': 'FIM', 'km': '100180', 'placa': 'ABC1D23',
            'rota_data': self.hoje, 'chave_registro': str(uuid.uuid4()),
            'registrado_em': timezone.now().isoformat(),
            'sem_internet': True,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        resp = self.client.get('/api/motorista/despesas/', {
            'data_inicio': self.hoje, 'data_fim': self.hoje,
        })
        self.assertEqual(resp.data['km_rodados'][0]['km_rodados'], '180.0')
        self.assertEqual(resp.data['totais']['km_rodados_total'], '180.0')

    def test_gestor_filtra_e_motorista_so_ve_os_proprios(self):
        self.client.post('/api/motorista/pedagios/', {
            'valor': '10.00', 'placa': 'ABC1D23', 'rota_data': self.hoje,
            'chave_registro': str(uuid.uuid4()),
            'registrado_em': timezone.now().isoformat(),
        }, format='json')
        admin = User.objects.create_superuser('gestordespesas', 'g@despesas.com', 'x')
        self.client.force_authenticate(admin)
        resp = self.client.get('/api/motorista/despesas/', {
            'motorista': self.motorista.pk, 'placa': 'ABC1D23',
            'data_inicio': self.hoje, 'data_fim': self.hoje,
        })
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['totais']['pedagios_valor'], '10.00')
        resp = self.client.get('/api/motorista/despesas/', {'placa': 'ZZZ9Z99'})
        self.assertEqual(resp.data['totais']['pedagios_qtd'], 0)
        # Outro motorista não vê o pedágio do colega.
        outro = User.objects.create_user('outrodespesas', 'o@despesas.com', 'x')
        grupo, _ = Group.objects.get_or_create(name='motorista')
        outro.groups.add(grupo)
        self.client.force_authenticate(outro)
        resp = self.client.get('/api/motorista/despesas/')
        self.assertEqual(resp.data['totais']['pedagios_qtd'], 0)
