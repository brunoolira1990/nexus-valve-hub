"""Expedição Fase 1B.2 — prefill assistido, autocomplete de vínculos e xPed somente leitura."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor, Transportadora
from apps.comercial.models import (
    FaturamentoPedidoVenda,
    ItemFaturamentoPedidoVenda,
    ItemPedidoCompra,
    ItemPedidoVenda,
    PedidoCompra,
    PedidoVenda,
)
from apps.expedicao.models import Expedicao, StatusExpedicao, TipoOperacaoExpedicao
from apps.fiscal.models import (
    AlocacaoAtendimento,
    CTeEntrada,
    NFeEntrada,
    NFeSaida,
    TipoAtendimentoItem,
)
from apps.produtos.models import Produto


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.'
        f'{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-'
        f'{int(h[8:10], 16) % 97:02d}'
    )


class ExpedicaoFase1b2Tests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'exp1b2_{uuid.uuid4().hex[:6]}', 'exp1b2@test.com', 'secret')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        self.cliente = Cliente.objects.create(razao_social='PETROVALVE INDUSTRIAL LTDA', cnpj=_cnpj())
        self.fornecedor = Fornecedor.objects.create(razao_social='METALURGICA ALFA SA', cnpj=_cnpj())
        self.transportadora = Transportadora.objects.create(razao_social='TRANSVALVE EXPRESS', cnpj=_cnpj())
        self.empresa = Empresa.objects.create(razao_social='NEXUS EMPRESA', cnpj=_cnpj(), uf='SP')

        self.produto = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            descricao='Válvula Esfera 2" 300# WCB',
            codigo_completo='VE-200-300-WCB',
        )

        self.pv = PedidoVenda.objects.create(
            numero='PV-1B2-0001',
            cliente=self.cliente,
            data=date(2026, 12, 7),
            pedido_cliente_numero='OC-PV-5501',
        )
        self.item_pv = ItemPedidoVenda.objects.create(
            pedido=self.pv,
            produto=self.produto,
            quantidade=Decimal('5.000'),
            valor_unitario=Decimal('1000.00'),
        )
        self.fat = FaturamentoPedidoVenda.objects.create(
            pedido=self.pv,
            numero_faturamento='FAT-1B2-0001',
        )
        self.item_fat = ItemFaturamentoPedidoVenda.objects.create(
            faturamento=self.fat,
            item_pedido=self.item_pv,
            produto=self.produto,
            quantidade=Decimal('5.000'),
            valor_unitario=Decimal('1000.00'),
        )
        self.pc = PedidoCompra.objects.create(
            numero='PC-1B2-0001',
            fornecedor=self.fornecedor,
            data=date(2026, 12, 6),
        )
        self.item_pc = ItemPedidoCompra.objects.create(
            pedido=self.pc,
            produto=self.produto,
            quantidade=Decimal('5.000'),
            valor_unitario=Decimal('600.00'),
        )

        self.nfe_prod = NFeSaida.objects.create(
            numero='41010',
            numero_nfe='41010',
            data=date(2026, 12, 7),
            cliente=self.cliente,
            transportadora=self.transportadora,
            empresa_emitente=self.empresa,
            pedido_venda=self.pv,
            faturamento_pedido_venda=self.fat,
            pedido_cliente_numero='OC-NFE-9901',
            placa_veiculo='BRA2E19',
            quantidade_volumes=3,
            peso_bruto=Decimal('145.500'),
            peso_liquido=Decimal('138.000'),
            status='AUTORIZADA',
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
        )
        self.nfe_homolog = NFeSaida.objects.create(
            numero='41011',
            numero_nfe='41011',
            data=date(2026, 12, 7),
            cliente=self.cliente,
            status='AUTORIZADA',
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
            ambiente_emissao=NFeSaida.AmbienteEmissao.HOMOLOGACAO,
        )
        self.nfe_cancelada = NFeSaida.objects.create(
            numero='41012',
            numero_nfe='41012',
            data=date(2026, 12, 7),
            cliente=self.cliente,
            status='CANCELADA',
            cancelada_em=timezone.now(),
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
        )

        self.nfe_ent = NFeEntrada.objects.create(
            numero='77801',
            fornecedor=self.fornecedor,
            data=date(2026, 12, 5),
        )
        self.cte_ent = CTeEntrada.objects.create(
            numero='88901',
            transportadora=self.transportadora,
            tomador=self.empresa,
            data=date(2026, 12, 6),
        )
        self.aloc = AlocacaoAtendimento.objects.create(
            pedido_venda_item=self.item_pv,
            faturamento_item=self.item_fat,
            pedido_compra_item=self.item_pc,
            fornecedor=self.fornecedor,
            produto=self.produto,
            quantidade_necessaria=Decimal('5.000'),
            tipo_atendimento=TipoAtendimentoItem.RETIRADA_FORNECEDOR,
        )

    def test_pedido_cliente_numero_somente_leitura_no_serializer(self):
        # 1) Derivado de NFeSaida (prioridade sobre PV), ignorando tentativa de sobrescrita no payload
        r = self.client.post(
            '/api/expedicoes/',
            {
                'tipo_operacao': TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
                'status': StatusExpedicao.RASCUNHO,
                'cliente': self.cliente.pk,
                'pedido_venda': self.pv.pk,
                'nfe_saida': self.nfe_prod.pk,
                'pedido_cliente_numero': 'TENTATIVA-ALTERAR-XPED',
            },
            format='json',
        )
        self.assertEqual(r.status_code, status.HTTP_201_CREATED, r.data)
        self.assertEqual(r.data['pedido_cliente_numero'], 'OC-NFE-9901')

        # 2) Derivado de PedidoVenda quando sem NF-e Saída
        r_pv = self.client.post(
            '/api/expedicoes/',
            {
                'tipo_operacao': TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
                'status': StatusExpedicao.RASCUNHO,
                'pedido_venda': self.pv.pk,
            },
            format='json',
        )
        self.assertEqual(r_pv.status_code, status.HTTP_201_CREATED, r_pv.data)
        self.assertEqual(r_pv.data['pedido_cliente_numero'], 'OC-PV-5501')

        # 3) Listagem retorna pedido_cliente_numero sem alterar NF-e ou PV
        r_list = self.client.get('/api/expedicoes/', {'pedido_venda_id': self.pv.pk})
        self.assertEqual(r_list.status_code, status.HTTP_200_OK)
        self.assertEqual(r_list.data['count'], 2)
        self.nfe_prod.refresh_from_db()
        self.pv.refresh_from_db()
        self.assertEqual(self.nfe_prod.pedido_cliente_numero, 'OC-NFE-9901')
        self.assertEqual(self.pv.pedido_cliente_numero, 'OC-PV-5501')

    def test_prefill_origem_nfe_pv_alocacao_e_bloqueio_homologacao_cancelada(self):
        # Cria uma expedição existente para validar alerta expedicoes_existentes
        exp_existente = Expedicao.objects.create(
            codigo='EXP-EXISTENTE-001',
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            status=StatusExpedicao.EM_TRANSITO,
            cliente=self.cliente,
            nfe_saida=self.nfe_prod,
            pedido_venda=self.pv,
        )

        # 1) Prefill por NF-e de produção
        r_nf = self.client.get('/api/expedicoes/preencher-origem/', {'nfe_saida_id': self.nfe_prod.pk})
        self.assertEqual(r_nf.status_code, status.HTTP_200_OK, r_nf.data)
        self.assertEqual(r_nf.data['cliente'], self.cliente.pk)
        self.assertEqual(r_nf.data['transportadora'], self.transportadora.pk)
        self.assertEqual(r_nf.data['pedido_venda'], self.pv.pk)
        self.assertEqual(r_nf.data['faturamento'], self.fat.pk)
        self.assertEqual(r_nf.data['placa_veiculo'], 'BRA2E19')
        self.assertEqual(r_nf.data['volumes'], 3)
        self.assertEqual(r_nf.data['pedido_cliente_numero'], 'OC-NFE-9901')
        self.assertEqual(len(r_nf.data['expedicoes_existentes']), 1)
        self.assertEqual(r_nf.data['expedicoes_existentes'][0]['id'], exp_existente.pk)

        # 2) Prefill por Pedido de Venda
        r_pv = self.client.get('/api/expedicoes/preencher-origem/', {'pedido_venda_id': self.pv.pk})
        self.assertEqual(r_pv.status_code, status.HTTP_200_OK, r_pv.data)
        self.assertEqual(r_pv.data['cliente'], self.cliente.pk)
        self.assertEqual(r_pv.data['pedido_venda'], self.pv.pk)
        self.assertEqual(r_pv.data['pedido_cliente_numero'], 'OC-PV-5501')

        # 3) Prefill por Alocação de Atendimento (sugere tipo_operacao + fornecedor + PV + PC + faturamento)
        r_aloc = self.client.get('/api/expedicoes/preencher-origem/', {'alocacao_atendimento_id': self.aloc.pk})
        self.assertEqual(r_aloc.status_code, status.HTTP_200_OK, r_aloc.data)
        self.assertEqual(r_aloc.data['tipo_operacao_sugerido'], TipoOperacaoExpedicao.RETIRADA_FORNECEDOR)
        self.assertEqual(r_aloc.data['fornecedor'], self.fornecedor.pk)
        self.assertEqual(r_aloc.data['pedido_compra'], self.pc.pk)
        self.assertEqual(r_aloc.data['pedido_venda'], self.pv.pk)
        self.assertEqual(r_aloc.data['faturamento'], self.fat.pk)
        self.assertEqual(r_aloc.data['pedido_cliente_numero'], 'OC-PV-5501')

        # 4) Rejeição de NF-e de homologação e cancelada
        r_hom = self.client.get('/api/expedicoes/preencher-origem/', {'nfe_saida_id': self.nfe_homolog.pk})
        self.assertEqual(r_hom.status_code, status.HTTP_400_BAD_REQUEST)
        r_can = self.client.get('/api/expedicoes/preencher-origem/', {'nfe_saida_id': self.nfe_cancelada.pk})
        self.assertEqual(r_can.status_code, status.HTTP_400_BAD_REQUEST)
        r_vazio = self.client.get('/api/expedicoes/preencher-origem/')
        self.assertEqual(r_vazio.status_code, status.HTTP_400_BAD_REQUEST)

    def test_opcoes_vinculos_todos_os_tipos_e_exclusao_nfe_homologacao_cancelada(self):
        casos = [
            ('pedido_venda', 'PV-1B2-0001', self.pv.pk),
            ('pedido_compra', 'PC-1B2-0001', self.pc.pk),
            ('faturamento', 'FAT-1B2-0001', self.fat.pk),
            ('alocacao_atendimento', 'VE-200-300', self.aloc.pk),
            ('nfe_saida', '41010', self.nfe_prod.pk),
            ('nfe_entrada', '77801', self.nfe_ent.pk),
            ('cte_entrada', '88901', self.cte_ent.pk),
        ]
        for tipo, termo, expected_id in casos:
            r = self.client.get('/api/expedicoes/opcoes-vinculos/', {'tipo': tipo, 'search': termo})
            self.assertEqual(r.status_code, status.HTTP_200_OK, f'tipo={tipo}: {r.data}')
            ids = [item['id'] for item in r.data]
            self.assertIn(expected_id, ids, f'tipo={tipo} não retornou id={expected_id}')

        # NF-e saída nunca lista homologação nem cancelada
        r_nf_all = self.client.get('/api/expedicoes/opcoes-vinculos/', {'tipo': 'nfe_saida', 'search': '4101'})
        self.assertEqual(r_nf_all.status_code, status.HTTP_200_OK)
        nf_ids = [item['id'] for item in r_nf_all.data]
        self.assertIn(self.nfe_prod.pk, nf_ids)
        self.assertNotIn(self.nfe_homolog.pk, nf_ids)
        self.assertNotIn(self.nfe_cancelada.pk, nf_ids)

        # Tipo inválido -> 400
        r_inv = self.client.get('/api/expedicoes/opcoes-vinculos/', {'tipo': 'desconhecido'})
        self.assertEqual(r_inv.status_code, status.HTTP_400_BAD_REQUEST)
