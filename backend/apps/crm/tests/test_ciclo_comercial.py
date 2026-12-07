"""Testes da Etapa 4A: sincronização assistida e não destrutiva CRM <-> Comercial."""

from __future__ import annotations

import uuid
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.comercial.converter_proposta_pedido import (
    ACAO_MANTER_PENDENTE,
    converter_proposta_em_pedido_venda,
    gerar_pedido_venda_de_proposta,
)
from apps.comercial.models import PedidoVenda, Proposta
from apps.comercial.pedido_venda_exclusao import excluir_pedido_venda
from apps.crm.models import HistoricoLead, Lead, Oportunidade
from apps.crm.services.ciclo_comercial import sincronizar_exclusao_pedido_no_crm
from apps.produtos.models import FamiliaProduto, Produto


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class CicloComercialCrmTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'ciclo_{_suf()}', password='secret')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.empresa = Empresa.objects.create(
            razao_social=f'Emitente Ciclo {_suf()}',
            cnpj='22333444000182',
            uf='SP',
        )
        self.cliente = Cliente.objects.create(
            razao_social=f'Cliente Ciclo {_suf()}',
            cnpj='11222333000181',
            uf='SP',
        )
        familia = FamiliaProduto.objects.create(
            codigo_figura=f'CC{_suf()}'[:16],
            descricao_base=f'Família Ciclo {_suf()}',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        self.produto_1 = Produto.objects.create(
            familia=familia,
            descricao=f'Válvula 1 {_suf()}',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'C1-{_suf()}',
            unidade='PC',
            ncm='84818200',
        )
        self.produto_2 = Produto.objects.create(
            familia=familia,
            descricao=f'Válvula 2 {_suf()}',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'C2-{_suf()}',
            unidade='PC',
            ncm='84818200',
        )

    def _criar_proposta_api(
        self,
        *,
        oportunidade: Oportunidade,
        cliente_id: int | None = None,
        cliente_avulso_nome: str = '',
        uf_destino_avulso: str = '',
        itens: list[dict] | None = None,
        status_proposta: str = 'PENDENTE',
        condicao_pagamento_texto: str = 'À vista',
    ):
        payload: dict = {
            'oportunidade_id': oportunidade.pk,
            'empresa_emitente_id': self.empresa.pk,
            'status': status_proposta,
            'condicao_pagamento_texto': condicao_pagamento_texto,
            'itens': itens
            if itens is not None
            else [
                {
                    'produto_id': self.produto_1.pk,
                    'quantidade': 1,
                    'valor_unitario': 300.0,
                    'preco_por_unidade_negociada': 300.0,
                },
            ],
        }
        if cliente_id is not None:
            payload['cliente_id'] = cliente_id
        if cliente_avulso_nome:
            payload['cliente_avulso_nome'] = cliente_avulso_nome
            payload['uf_destino_avulso'] = uf_destino_avulso or 'SP'
        resp = self.client.post('/api/propostas/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        return resp

    def test_proposta_vinculada_avanca_etapa_para_proposta_e_registra_historico_idempotente(self):
        lead = Lead.objects.create(nome='Lead Qualificação', uf='SP', cliente=self.cliente)
        opp = Oportunidade.objects.create(
            titulo='Oportunidade em Qualificação',
            lead=lead,
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.QUALIFICACAO,
            status=Oportunidade.Status.ABERTA,
        )

        resp = self._criar_proposta_api(oportunidade=opp, cliente_id=self.cliente.pk)
        self.assertEqual(resp.data['oportunidade_etapa'], Oportunidade.Etapa.PROPOSTA)

        opp.refresh_from_db()
        self.assertEqual(opp.etapa, Oportunidade.Etapa.PROPOSTA)
        self.assertEqual(opp.status, Oportunidade.Status.ABERTA)

        eventos = HistoricoLead.objects.filter(
            lead=lead,
            dados__tipo_evento_crm='PROPOSTA_VINCULADA',
        )
        self.assertEqual(eventos.count(), 1)
        self.assertEqual(eventos.first().dados['etapa_anterior'], Oportunidade.Etapa.QUALIFICACAO)
        self.assertEqual(eventos.first().dados['etapa_atual'], Oportunidade.Etapa.PROPOSTA)

        # Novo PATCH na mesma proposta não duplica evento no HistoricoLead
        patch_resp = self.client.patch(
            f"/api/propostas/{resp.data['id']}/",
            {'frete_texto': 'CIF'},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK, patch_resp.data)
        self.assertEqual(eventos.count(), 1)

    def test_proposta_nao_retrocede_etapa_nem_sobrescreve_status_manual(self):
        lead = Lead.objects.create(nome='Lead Avançado', uf='SP', cliente=self.cliente)
        opp_neg = Oportunidade.objects.create(
            titulo='Opp em Negociação',
            lead=lead,
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.NEGOCIACAO,
            status=Oportunidade.Status.ABERTA,
        )
        self._criar_proposta_api(oportunidade=opp_neg, cliente_id=self.cliente.pk)
        opp_neg.refresh_from_db()
        self.assertEqual(opp_neg.etapa, Oportunidade.Etapa.NEGOCIACAO)

        opp_perdida = Oportunidade.objects.create(
            titulo='Opp Perdida',
            lead=lead,
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.ESPECIFICACAO,
            status=Oportunidade.Status.PERDIDA,
            motivo_perda='Preço',
        )
        self._criar_proposta_api(oportunidade=opp_perdida, cliente_id=self.cliente.pk)
        opp_perdida.refresh_from_db()
        self.assertEqual(opp_perdida.status, Oportunidade.Status.PERDIDA)
        self.assertEqual(opp_perdida.etapa, Oportunidade.Etapa.ESPECIFICACAO)

    def test_conversao_parcial_mantem_aberta_e_conversao_total_marca_ganha_preservando_pedido_cliente(self):
        lead = Lead.objects.create(nome='Lead Conversão', uf='SP', cliente=self.cliente)
        opp = Oportunidade.objects.create(
            titulo='Opp Conversão Parcial -> Total',
            lead=lead,
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.ESPECIFICACAO,
            status=Oportunidade.Status.ABERTA,
        )
        resp = self._criar_proposta_api(
            oportunidade=opp,
            cliente_id=self.cliente.pk,
            status_proposta='Aprovada',
            itens=[
                {
                    'produto_id': self.produto_1.pk,
                    'quantidade': 1,
                    'valor_unitario': 200.0,
                    'preco_por_unidade_negociada': 200.0,
                },
                {
                    'produto_id': self.produto_2.pk,
                    'quantidade': 1,
                    'valor_unitario': 400.0,
                    'preco_por_unidade_negociada': 400.0,
                },
            ],
        )
        proposta = Proposta.objects.prefetch_related('itens').get(pk=resp.data['id'])
        itens = list(proposta.itens.order_by('id'))
        self.assertEqual(len(itens), 2)

        # 1ª conversão (parcial): não fecha como GANHA, avança etapa para NEGOCIACAO
        res_parcial = gerar_pedido_venda_de_proposta(
            proposta,
            itens_payload=[{'proposta_item_id': itens[0].pk}],
            acao_itens_nao_selecionados=ACAO_MANTER_PENDENTE,
            usuario=self.user,
        )
        opp.refresh_from_db()
        self.assertEqual(opp.status, Oportunidade.Status.ABERTA)
        self.assertEqual(opp.etapa, Oportunidade.Etapa.NEGOCIACAO)

        pedido_1 = PedidoVenda.objects.get(pk=res_parcial['pedido_id'])
        pedido_1.pedido_cliente_numero = 'OC-PARCIAL-01'
        pedido_1.save(update_fields=['pedido_cliente_numero'])

        ev_parcial = HistoricoLead.objects.get(
            lead=lead,
            dados__tipo_evento_crm='PEDIDO_GERADO',
            dados__pedido_venda_id=pedido_1.pk,
        )
        self.assertEqual(ev_parcial.evento, HistoricoLead.Evento.CONVERSAO)
        self.assertTrue(ev_parcial.dados['parcial'])
        self.assertFalse(ev_parcial.dados['totalmente_convertida'])

        # 2ª conversão (completa os itens restantes): marca GANHA / FECHAMENTO
        res_final = gerar_pedido_venda_de_proposta(
            proposta,
            itens_payload=[{'proposta_item_id': itens[1].pk}],
            acao_itens_nao_selecionados=ACAO_MANTER_PENDENTE,
            usuario=self.user,
        )
        opp.refresh_from_db()
        self.assertEqual(opp.status, Oportunidade.Status.GANHA)
        self.assertEqual(opp.etapa, Oportunidade.Etapa.FECHAMENTO)

        pedido_1.refresh_from_db()
        self.assertEqual(pedido_1.pedido_cliente_numero, 'OC-PARCIAL-01')

        ev_final = HistoricoLead.objects.get(
            lead=lead,
            dados__tipo_evento_crm='PEDIDO_GERADO',
            dados__pedido_venda_id=res_final['pedido_id'],
        )
        self.assertTrue(ev_final.dados['totalmente_convertida'])

    def test_exclusao_pedido_preserva_vinculo_oportunidade_e_registra_evento_idempotente(self):
        lead = Lead.objects.create(nome='Lead Reversão', uf='SP', cliente=self.cliente)
        opp = Oportunidade.objects.create(
            titulo='Opp Reversão Pedido',
            lead=lead,
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.PROPOSTA,
            status=Oportunidade.Status.ABERTA,
        )
        resp = self._criar_proposta_api(
            oportunidade=opp,
            cliente_id=self.cliente.pk,
            status_proposta='Aprovada',
        )
        proposta = Proposta.objects.get(pk=resp.data['id'])
        res_conv = converter_proposta_em_pedido_venda(proposta)
        pedido = PedidoVenda.objects.get(pk=res_conv['pedido_id'])
        pedido_id = pedido.pk
        pedido_numero = pedido.numero

        excluir_pedido_venda(pedido, usuario=self.user)

        proposta.refresh_from_db()
        self.assertEqual(proposta.oportunidade_id, opp.pk)
        self.assertFalse(PedidoVenda.objects.filter(pk=pedido_id).exists())

        eventos = HistoricoLead.objects.filter(
            lead=lead,
            dados__tipo_evento_crm='PEDIDO_EXCLUIDO',
            dados__pedido_venda_id=pedido_id,
        )
        self.assertEqual(eventos.count(), 1)
        self.assertEqual(eventos.first().dados['pedido_venda_numero'], pedido_numero)

        # Idempotência em chamada repetida
        sincronizar_exclusao_pedido_no_crm(
            proposta,
            pedido_id=pedido_id,
            pedido_numero=pedido_numero,
            usuario=self.user,
        )
        self.assertEqual(eventos.count(), 1)

    def test_falha_no_crm_nao_bloqueia_proposta_conversao_nem_exclusao(self):
        lead = Lead.objects.create(nome='Lead Falha Isolada', uf='SP', cliente=self.cliente)
        opp = Oportunidade.objects.create(
            titulo='Opp Falha Isolada',
            lead=lead,
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.QUALIFICACAO,
            status=Oportunidade.Status.ABERTA,
        )

        with patch(
            'apps.crm.services.ciclo_comercial.HistoricoLead.objects.create',
            side_effect=RuntimeError('Falha simulada no histórico do CRM'),
        ):
            resp = self._criar_proposta_api(
                oportunidade=opp,
                cliente_id=self.cliente.pk,
                status_proposta='Aprovada',
            )
            proposta = Proposta.objects.get(pk=resp.data['id'])
            self.assertEqual(proposta.oportunidade_id, opp.pk)

            res_conv = converter_proposta_em_pedido_venda(proposta)
            pedido = PedidoVenda.objects.get(pk=res_conv['pedido_id'])
            self.assertEqual(pedido.proposta_id, proposta.pk)

            excluir_pedido_venda(pedido, usuario=self.user)
            self.assertFalse(PedidoVenda.objects.filter(pk=pedido.pk).exists())
            proposta.refresh_from_db()
            self.assertEqual(proposta.oportunidade_id, opp.pk)

    def test_abrir_oportunidade_via_api_converte_lead_e_registra_historico_idempotente(self):
        lead = Lead.objects.create(nome='Lead Qualificado API', uf='SP', status=Lead.Status.QUALIFICANDO)

        resp_opp = self.client.post(
            '/api/crm/oportunidades/',
            {
                'titulo': 'Oportunidade vinda do Lead',
                'lead_id': lead.pk,
                'etapa': Oportunidade.Etapa.QUALIFICACAO,
                'valor_estimado': '12000.00',
            },
            format='json',
        )
        self.assertEqual(resp_opp.status_code, status.HTTP_201_CREATED, resp_opp.data)

        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.CONVERTIDO)

        eventos = HistoricoLead.objects.filter(
            lead=lead,
            dados__tipo_evento_crm='OPORTUNIDADE_CRIADA',
            dados__oportunidade_id=resp_opp.data['id'],
        )
        self.assertEqual(eventos.count(), 1)
        self.assertEqual(eventos.first().evento, HistoricoLead.Evento.CONVERSAO)

        # GET do lead expõe oportunidades vinculadas e filtro ?lead_id= na API de oportunidades funciona
        resp_lead = self.client.get(f'/api/crm/leads/{lead.pk}/')
        self.assertEqual(resp_lead.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_lead.data['oportunidades_count'], 1)
        self.assertEqual(resp_lead.data['oportunidades_resumo'][0]['id'], resp_opp.data['id'])

        resp_list = self.client.get(f'/api/crm/oportunidades/?lead_id={lead.pk}')
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_list.data['count'], 1)

        # Vincular cliente ao lead via PATCH registra evento no HistoricoLead
        resp_patch = self.client.patch(
            f'/api/crm/leads/{lead.pk}/',
            {'cliente_id': self.cliente.pk},
            format='json',
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK, resp_patch.data)
        ev_cli = HistoricoLead.objects.filter(
            lead=lead,
            dados__tipo_evento_crm='CLIENTE_VINCULADO',
        )
        self.assertEqual(ev_cli.count(), 1)
        self.assertEqual(ev_cli.first().dados['para'], self.cliente.pk)

    def test_abrir_oportunidade_nao_sobrescreve_lead_descartado(self):
        lead = Lead.objects.create(nome='Lead Descartado', status=Lead.Status.DESCARTADO)
        resp_opp = self.client.post(
            '/api/crm/oportunidades/',
            {'titulo': 'Opp em lead descartado', 'lead_id': lead.pk},
            format='json',
        )
        self.assertEqual(resp_opp.status_code, status.HTTP_201_CREATED, resp_opp.data)
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.DESCARTADO)
