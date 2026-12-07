"""Testes da Etapa 5: Linha do tempo unificada e notas rápidas da Oportunidade."""

from __future__ import annotations

import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Colaborador, Empresa
from apps.comercial.converter_proposta_pedido import converter_proposta_em_pedido_venda
from apps.comercial.models import PedidoVenda, Proposta
from apps.comercial.pedido_venda_exclusao import excluir_pedido_venda
from apps.crm.models import Atividade, HistoricoOportunidade, Oportunidade
from apps.crm.services.ciclo_comercial import registrar_historico_oportunidade
from apps.produtos.models import FamiliaProduto, Produto


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class HistoricoOportunidadeApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'hist_opp_{_suf()}', password='secret')
        self.colaborador = Colaborador.objects.create(
            nome='Ana Comercial',
            usuario=self.user,
            ativo=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.empresa = Empresa.objects.create(
            razao_social=f'Emitente Feed {_suf()}',
            cnpj='22333444000182',
            uf='SP',
        )
        self.cliente = Cliente.objects.create(
            razao_social=f'Cliente Feed {_suf()}',
            cnpj='11222333000181',
            uf='SP',
        )
        familia = FamiliaProduto.objects.create(
            codigo_figura=f'HF{_suf()}'[:16],
            descricao_base=f'Família Feed {_suf()}',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        self.produto = Produto.objects.create(
            familia=familia,
            descricao=f'Válvula Feed {_suf()}',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'VF-{_suf()}',
            unidade='PC',
            ncm='84818200',
        )

    def test_ciclo_completo_registra_eventos_idempotentes_e_notas_rapidas(self):
        # 1) Criação de oportunidade via API -> CRIADO
        resp_opp = self.client.post(
            '/api/crm/oportunidades/',
            {
                'titulo': 'Fornecimento Planta Química',
                'cliente_id': self.cliente.pk,
                'etapa': Oportunidade.Etapa.QUALIFICACAO,
                'valor_estimado': '10000.00',
                'probabilidade': 40,
            },
            format='json',
        )
        self.assertEqual(resp_opp.status_code, status.HTTP_201_CREATED, resp_opp.data)
        opp_id = resp_opp.data['id']

        # 2) Alteração de etapa, valor e status via PATCH
        resp_patch = self.client.patch(
            f'/api/crm/oportunidades/{opp_id}/',
            {
                'etapa': Oportunidade.Etapa.ESPECIFICACAO,
                'valor_estimado': '15000.00',
            },
            format='json',
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK, resp_patch.data)

        # 3) Atividade criada e concluída -> ATIVIDADE
        resp_atv = self.client.post(
            '/api/crm/atividades/',
            {
                'titulo': 'Visita técnica',
                'tipo': Atividade.Tipo.VISITA,
                'oportunidade_id': opp_id,
            },
            format='json',
        )
        self.assertEqual(resp_atv.status_code, status.HTTP_201_CREATED, resp_atv.data)
        self.client.patch(
            f"/api/crm/atividades/{resp_atv.data['id']}/",
            {'status': Atividade.Status.CONCLUIDA},
            format='json',
        )

        # 4) Proposta vinculada -> PROPOSTA_VINCULADA (idempotente em PATCH posterior)
        resp_prop = self.client.post(
            '/api/propostas/',
            {
                'cliente_id': self.cliente.pk,
                'oportunidade_id': opp_id,
                'empresa_emitente_id': self.empresa.pk,
                'status': 'Aprovada',
                'condicao_pagamento_texto': 'À vista',
                'itens': [
                    {
                        'produto_id': self.produto.pk,
                        'quantidade': 1,
                        'valor_unitario': 15000.0,
                        'preco_por_unidade_negociada': 15000.0,
                    },
                ],
            },
            format='json',
        )
        self.assertEqual(resp_prop.status_code, status.HTTP_201_CREATED, resp_prop.data)
        proposta = Proposta.objects.get(pk=resp_prop.data['id'])
        self.client.patch(f'/api/propostas/{proposta.pk}/', {'frete_texto': 'CIF'}, format='json')

        self.assertEqual(
            HistoricoOportunidade.objects.filter(
                oportunidade_id=opp_id,
                tipo=HistoricoOportunidade.Tipo.PROPOSTA_VINCULADA,
            ).count(),
            1,
        )

        # 5) Conversão e exclusão de pedido -> CONVERSAO e PEDIDO_EXCLUIDO
        res_conv = converter_proposta_em_pedido_venda(proposta)
        pedido = PedidoVenda.objects.get(pk=res_conv['pedido_id'])
        excluir_pedido_venda(pedido, usuario=self.user)

        # 6) Notas rápidas (permite múltiplas e rejeita vazia)
        resp_nota_vazia = self.client.post(
            f'/api/crm/oportunidades/{opp_id}/notas/',
            {'descricao': '   '},
            format='json',
        )
        self.assertEqual(resp_nota_vazia.status_code, status.HTTP_400_BAD_REQUEST)

        resp_n1 = self.client.post(
            f'/api/crm/oportunidades/{opp_id}/notas/',
            {'titulo': 'Alinhamento preço', 'descricao': 'Cliente pediu revisão de prazo.'},
            format='json',
        )
        self.assertEqual(resp_n1.status_code, status.HTTP_201_CREATED, resp_n1.data)
        self.assertEqual(resp_n1.data['tipo'], HistoricoOportunidade.Tipo.NOTA)
        self.assertEqual(resp_n1.data['usuario_nome'], 'Ana Comercial')

        resp_n2 = self.client.post(
            f'/api/crm/oportunidades/{opp_id}/notas/',
            {'descricao': 'Segunda nota sem título explícito.'},
            format='json',
        )
        self.assertEqual(resp_n2.status_code, status.HTTP_201_CREATED, resp_n2.data)
        self.assertEqual(resp_n2.data['titulo'], 'Nota rápida')

        # 7) Consulta do feed unificado + filtros + ausência de N+1
        # Queries constantes (4): 1 oportunidade + 1 count historico + 1 select historico/usuario + 1 prefetch colaborador_vinculado
        with self.assertNumQueries(4):
            resp_hist = self.client.get(f'/api/crm/oportunidades/{opp_id}/historico/')
        self.assertEqual(resp_hist.status_code, status.HTTP_200_OK)
        tipos_encontrados = {row['tipo'] for row in resp_hist.data['results']}
        self.assertTrue(
            {
                HistoricoOportunidade.Tipo.CRIADO,
                HistoricoOportunidade.Tipo.ETAPA_ALTERADA,
                HistoricoOportunidade.Tipo.VALOR_ALTERADO,
                HistoricoOportunidade.Tipo.ATIVIDADE,
                HistoricoOportunidade.Tipo.PROPOSTA_VINCULADA,
                HistoricoOportunidade.Tipo.CONVERSAO,
                HistoricoOportunidade.Tipo.PEDIDO_EXCLUIDO,
                HistoricoOportunidade.Tipo.NOTA,
            }.issubset(tipos_encontrados),
        )

        # Filtro por tipo=NOTA
        resp_notas = self.client.get(f'/api/crm/oportunidades/{opp_id}/historico/?tipo=NOTA')
        self.assertEqual(resp_notas.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_notas.data['count'], 2)

        # Filtro por search
        resp_busca = self.client.get(f'/api/crm/oportunidades/{opp_id}/historico/?search=revisão')
        self.assertEqual(resp_busca.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_busca.data['count'], 1)
        self.assertEqual(resp_busca.data['results'][0]['id'], resp_n1.data['id'])

    def test_falha_em_historico_oportunidade_nao_bloqueia_proposta_nem_conversao(self):
        opp = Oportunidade.objects.create(
            titulo='Opp Isolamento Feed',
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.QUALIFICACAO,
        )
        with patch(
            'apps.crm.services.ciclo_comercial.HistoricoOportunidade.objects.create',
            side_effect=RuntimeError('Falha simulada no feed'),
        ):
            resp_prop = self.client.post(
                '/api/propostas/',
                {
                    'cliente_id': self.cliente.pk,
                    'oportunidade_id': opp.pk,
                    'empresa_emitente_id': self.empresa.pk,
                    'status': 'Aprovada',
                    'condicao_pagamento_texto': 'À vista',
                    'itens': [
                        {
                            'produto_id': self.produto.pk,
                            'quantidade': 1,
                            'valor_unitario': 500.0,
                            'preco_por_unidade_negociada': 500.0,
                        },
                    ],
                },
                format='json',
            )
            self.assertEqual(resp_prop.status_code, status.HTTP_201_CREATED, resp_prop.data)
            proposta = Proposta.objects.get(pk=resp_prop.data['id'])
            res_conv = converter_proposta_em_pedido_venda(proposta)
            self.assertTrue(PedidoVenda.objects.filter(pk=res_conv['pedido_id']).exists())

    def test_idempotencia_chave_unica_nao_duplica_evento(self):
        opp = Oportunidade.objects.create(titulo='Opp Idempotência', cliente=self.cliente)
        e1 = registrar_historico_oportunidade(
            oportunidade_id=opp.pk,
            tipo=HistoricoOportunidade.Tipo.PROPOSTA_VINCULADA,
            titulo='Proposta vinculada',
            chave_idempotencia='proposta_vinculada:999',
        )
        e2 = registrar_historico_oportunidade(
            oportunidade_id=opp.pk,
            tipo=HistoricoOportunidade.Tipo.PROPOSTA_VINCULADA,
            titulo='Proposta vinculada duplicada',
            chave_idempotencia='proposta_vinculada:999',
        )
        self.assertIsNotNone(e1)
        self.assertEqual(e1.pk, e2.pk)
        self.assertEqual(HistoricoOportunidade.objects.filter(oportunidade=opp).count(), 1)
