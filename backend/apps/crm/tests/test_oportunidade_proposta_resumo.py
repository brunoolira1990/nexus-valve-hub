"""Testes de resumo de propostas e pedidos vinculados em Oportunidade (CRM Etapa 1)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Colaborador, Empresa
from apps.comercial.models import PedidoVenda, Proposta, Vendedor
from apps.crm.models import Atividade, Lead, Oportunidade


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class OportunidadePropostaResumoApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'crm_res_{_suf()}', password='secret')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.empresa = Empresa.objects.create(
            razao_social=f'Empresa CRM {_suf()}',
            cnpj='44555666000171',
            uf='SP',
        )
        self.cliente = Cliente.objects.create(
            razao_social=f'Cliente CRM {_suf()}',
            cnpj='55666777000182',
            uf='SP',
        )

    def test_oportunidade_sem_propostas_retorna_resumos_vazios(self):
        lead = Lead.objects.create(nome='Lead sem proposta')
        opp = Oportunidade.objects.create(titulo='Opp inicial', lead=lead)

        resp = self.client.get(f'/api/crm/oportunidades/{opp.pk}/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['propostas_count'], 0)
        self.assertEqual(resp.data['propostas_resumo'], [])
        self.assertEqual(resp.data['pedidos_venda_resumo'], [])

    def test_oportunidade_retorna_resumo_de_propostas_e_pedidos_consolidados(self):
        opp = Oportunidade.objects.create(
            titulo='Projeto válvulas',
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.PROPOSTA,
        )
        hoje = date.today()
        p1 = Proposta.objects.create(
            numero=f'PROP-{_suf()}',
            cliente=self.cliente,
            oportunidade=opp,
            empresa_emitente=self.empresa,
            data=hoje - timedelta(days=2),
            validade=hoje + timedelta(days=13),
            status='CONVERTIDA',
            valor_total=Decimal('1200.50'),
        )
        p2 = Proposta.objects.create(
            numero=f'PROP-{_suf()}',
            cliente=self.cliente,
            oportunidade=opp,
            empresa_emitente=self.empresa,
            data=hoje,
            validade=hoje + timedelta(days=15),
            status='PENDENTE',
            valor_total=Decimal('2500.00'),
        )
        pv1 = PedidoVenda.objects.create(
            numero=f'PV-{_suf()}',
            empresa_emitente=self.empresa,
            cliente=self.cliente,
            proposta=p1,
            data=hoje - timedelta(days=1),
            status='ABERTO',
            valor_total=Decimal('1200.50'),
        )

        resp = self.client.get(f'/api/crm/oportunidades/{opp.pk}/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['propostas_count'], 2)
        self.assertEqual([item['id'] for item in resp.data['propostas_resumo']], [p2.pk, p1.pk])
        self.assertEqual(resp.data['propostas_resumo'][1]['pedidos_gerados_resumo'][0]['id'], pv1.pk)

        self.assertEqual(len(resp.data['pedidos_venda_resumo']), 1)
        self.assertEqual(
            resp.data['pedidos_venda_resumo'][0],
            {
                'id': pv1.pk,
                'numero': pv1.numero,
                'status': 'ABERTO',
                'data': pv1.data.isoformat(),
                'valor_total': 1200.5,
                'proposta_id': p1.pk,
                'proposta_numero': p1.numero,
            },
        )

    def test_campos_resumo_sao_read_only_e_listagem_evita_n_mais_um(self):
        hoje = date.today()
        for idx in range(3):
            opp = Oportunidade.objects.create(titulo=f'Opp lote {idx}', cliente=self.cliente)
            prop = Proposta.objects.create(
                numero=f'PL-{idx}-{_suf()}',
                cliente=self.cliente,
                oportunidade=opp,
                empresa_emitente=self.empresa,
                data=hoje,
                validade=hoje + timedelta(days=15),
                status='PENDENTE',
                valor_total=Decimal('500.00'),
            )
            PedidoVenda.objects.create(
                numero=f'PVL-{idx}-{_suf()}',
                empresa_emitente=self.empresa,
                cliente=self.cliente,
                proposta=prop,
                data=hoje,
                status='ABERTO',
                valor_total=Decimal('500.00'),
            )

        # 1 count + 1 oportunidades + 1 prefetch propostas + 1 prefetch pedidos_gerados = 4 queries
        with self.assertNumQueries(4):
            resp = self.client.get('/api/crm/oportunidades/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 3)
        for row in resp.data['results']:
            self.assertEqual(row['propostas_count'], 1)
            self.assertEqual(len(row['pedidos_venda_resumo']), 1)

        # Campos read-only enviados no POST são ignorados sem erro
        create_resp = self.client.post(
            '/api/crm/oportunidades/',
            {
                'titulo': 'Opp read-only check',
                'cliente_id': self.cliente.pk,
                'propostas_count': 99,
                'propostas_resumo': [{'id': 999}],
                'pedidos_venda_resumo': [{'id': 888}],
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED, create_resp.data)
        self.assertEqual(create_resp.data['propostas_count'], 0)
        self.assertEqual(create_resp.data['propostas_resumo'], [])
        self.assertEqual(create_resp.data['pedidos_venda_resumo'], [])

    def test_oportunidade_expoe_campos_de_prefill_de_lead_e_vendedor_sugerido(self):
        colaborador = Colaborador.objects.create(nome='Vendedor CRM', ativo=True)
        Vendedor.objects.create(nome='Vendedor Inativo', colaborador=colaborador, ativo=False)
        vendedor_ativo = Vendedor.objects.create(nome='Vendedor Ativo', colaborador=colaborador, ativo=True)

        lead_sem_cliente = Lead.objects.create(nome='Prospect Minas', uf='mg')
        opp_lead = Oportunidade.objects.create(
            titulo='Opp Lead sem cliente',
            lead=lead_sem_cliente,
            responsavel=colaborador,
            observacoes='Contato técnico inicial',
        )

        resp_lead = self.client.get(f'/api/crm/oportunidades/{opp_lead.pk}/')
        self.assertEqual(resp_lead.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_lead.data['lead_nome'], 'Prospect Minas')
        self.assertEqual(resp_lead.data['lead_uf'], 'MG')
        self.assertIsNone(resp_lead.data['lead_cliente_id'])
        self.assertEqual(resp_lead.data['lead_cliente_nome'], '')
        self.assertEqual(resp_lead.data['vendedor_sugerido_id'], vendedor_ativo.pk)
        self.assertEqual(resp_lead.data['vendedor_sugerido_nome'], 'Vendedor Ativo')
        self.assertEqual(resp_lead.data['observacoes'], 'Contato técnico inicial')

        lead_com_cliente = Lead.objects.create(
            nome='Prospect Convertido',
            uf='sp',
            cliente=self.cliente,
        )
        opp_lead_cli = Oportunidade.objects.create(
            titulo='Opp Lead com cliente',
            lead=lead_com_cliente,
            responsavel=colaborador,
        )
        resp_cli = self.client.get(f'/api/crm/oportunidades/{opp_lead_cli.pk}/')
        self.assertEqual(resp_cli.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_cli.data['lead_cliente_id'], self.cliente.pk)
        self.assertEqual(resp_cli.data['lead_cliente_nome'], self.cliente.razao_social)

        # Listagem com 2 oportunidades com responsável/vendedor mantém queries constantes (sem N+1)
        # 1 count + 1 oportunidades + 1 prefetch propostas (vazio -> pula pedidos) + 1 prefetch vendedores = 4
        with self.assertNumQueries(4):
            list_resp = self.client.get('/api/crm/oportunidades/')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 2)

    def test_resumo_funil_calcula_etapas_receita_ponderada_e_prazos(self):
        hoje = date.today()
        Oportunidade.objects.create(
            titulo='Opp Qualificação Atrasada',
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.QUALIFICACAO,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('10000.00'),
            probabilidade=25,
            proxima_acao=hoje - timedelta(days=2),
            previsao_fechamento=hoje - timedelta(days=1),
        )
        Oportunidade.objects.create(
            titulo='Opp Proposta Hoje',
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.PROPOSTA,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('20000.00'),
            probabilidade=60,
            proxima_acao=hoje,
            previsao_fechamento=hoje + timedelta(days=10),
        )
        Oportunidade.objects.create(
            titulo='Opp Ganha',
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.FECHAMENTO,
            status=Oportunidade.Status.GANHA,
            valor_estimado=Decimal('50000.00'),
            probabilidade=100,
        )

        resp = self.client.get('/api/crm/oportunidades/resumo-funil/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['total_abertas'], 2)
        self.assertEqual(resp.data['total_ganhas'], 1)
        self.assertEqual(resp.data['total_perdidas'], 0)
        self.assertEqual(resp.data['valor_total_aberto'], 30000.0)
        # 10000 * 25% (2500) + 20000 * 60% (12000) = 14500
        self.assertEqual(resp.data['receita_ponderada'], 14500.0)
        self.assertEqual(resp.data['proximas_acoes_atrasadas'], 1)
        self.assertEqual(resp.data['proximas_acoes_hoje'], 1)
        self.assertEqual(resp.data['previsoes_vencidas'], 1)

        etapas = {row['etapa']: row for row in resp.data['por_etapa']}
        self.assertEqual(etapas['QUALIFICACAO']['quantidade'], 1)
        self.assertEqual(etapas['QUALIFICACAO']['receita_ponderada'], 2500.0)
        self.assertEqual(etapas['PROPOSTA']['quantidade'], 1)
        self.assertEqual(etapas['PROPOSTA']['receita_ponderada'], 12000.0)
        self.assertEqual(etapas['FECHAMENTO']['quantidade'], 0)

    def test_resumo_funil_estagnacao_forecast_e_filtros_responsavel_previsao(self):
        ana = Colaborador.objects.create(nome='Ana Comercial', ativo=True)
        carlos = Colaborador.objects.create(nome='Carlos Vendas', ativo=True)
        vinte_dias_atras = timezone.now() - timedelta(days=20)

        opp_estagnada = Oportunidade.objects.create(
            titulo='Opp Estagnada',
            cliente=self.cliente,
            responsavel=ana,
            etapa=Oportunidade.Etapa.QUALIFICACAO,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('10000.00'),
            probabilidade=50,
            previsao_fechamento=date(2026, 12, 20),
        )
        opp_ativa_via_atividade = Oportunidade.objects.create(
            titulo='Opp Com Atividade Recente',
            cliente=self.cliente,
            responsavel=ana,
            etapa=Oportunidade.Etapa.PROPOSTA,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('20000.00'),
            probabilidade=60,
            previsao_fechamento=date(2027, 1, 15),
        )
        opp_carlos = Oportunidade.objects.create(
            titulo='Opp Carlos Sem Previsao',
            cliente=self.cliente,
            responsavel=carlos,
            etapa=Oportunidade.Etapa.NEGOCIACAO,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('30000.00'),
            probabilidade=40,
            previsao_fechamento=None,
        )
        opp_ganha = Oportunidade.objects.create(
            titulo='Opp Ganha Antiga',
            cliente=self.cliente,
            responsavel=ana,
            etapa=Oportunidade.Etapa.FECHAMENTO,
            status=Oportunidade.Status.GANHA,
            valor_estimado=Decimal('40000.00'),
            probabilidade=100,
        )

        # Retroage atualizado_em sem alterar os sinais de atividade recente
        Oportunidade.objects.filter(
            pk__in=[opp_estagnada.pk, opp_ativa_via_atividade.pk, opp_ganha.pk],
        ).update(atualizado_em=vinte_dias_atras)

        # Atividade recente retira opp_ativa_via_atividade da condição de estagnada
        Atividade.objects.create(
            titulo='Follow-up recente',
            tipo=Atividade.Tipo.LIGACAO,
            oportunidade=opp_ativa_via_atividade,
            responsavel=ana,
        )

        # resumo-funil executa em query única (sem N+1)
        with self.assertNumQueries(1):
            resp_resumo = self.client.get('/api/crm/oportunidades/resumo-funil/')
        self.assertEqual(resp_resumo.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_resumo.data['dias_estagnacao'], 14)
        self.assertEqual(resp_resumo.data['estagnadas_total'], 1)
        etapas = {row['etapa']: row for row in resp_resumo.data['por_etapa']}
        self.assertEqual(etapas['QUALIFICACAO']['estagnadas'], 1)
        self.assertEqual(etapas['PROPOSTA']['estagnadas'], 0)

        por_resp = {row['responsavel_id']: row for row in resp_resumo.data['por_responsavel']}
        self.assertEqual(por_resp[ana.pk]['quantidade'], 2)
        self.assertEqual(por_resp[ana.pk]['estagnadas'], 1)
        self.assertEqual(por_resp[carlos.pk]['quantidade'], 1)
        self.assertEqual(por_resp[carlos.pk]['estagnadas'], 0)

        forecast = {row['competencia']: row for row in resp_resumo.data['forecast_mensal']}
        self.assertEqual(list(forecast.keys()), ['2026-12', '2027-01', 'SEM_PREVISAO'])
        self.assertEqual(forecast['2026-12']['receita_ponderada'], 5000.0)
        self.assertEqual(forecast['2027-01']['receita_ponderada'], 12000.0)
        self.assertEqual(forecast['SEM_PREVISAO']['receita_ponderada'], 12000.0)

        # Filtro estagnadas=1 retorna apenas a oportunidade aberta sem movimentação recente
        resp_estag = self.client.get('/api/crm/oportunidades/?estagnadas=1')
        self.assertEqual(resp_estag.status_code, status.HTTP_200_OK)
        self.assertEqual([row['id'] for row in resp_estag.data['results']], [opp_estagnada.pk])
        self.assertTrue(resp_estag.data['results'][0]['estagnada'])
        self.assertGreaterEqual(resp_estag.data['results'][0]['dias_sem_movimentacao'], 19)

        # Filtros por responsavel_id e previsao_mes no resumo-funil
        resp_carlos = self.client.get(
            f'/api/crm/oportunidades/resumo-funil/?responsavel_id={carlos.pk}&previsao_mes=SEM_PREVISAO',
        )
        self.assertEqual(resp_carlos.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_carlos.data['total_abertas'], 1)
        self.assertEqual(resp_carlos.data['estagnadas_total'], 0)

        # Filtros por intervalo previsao_inicio / previsao_fim
        resp_faixa = self.client.get(
            '/api/crm/oportunidades/?previsao_inicio=2027-01-01&previsao_fim=2027-01-31',
        )
        self.assertEqual(resp_faixa.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row['id'] for row in resp_faixa.data['results']],
            [opp_ativa_via_atividade.pk],
        )

        # Transição inválida para PERDIDA sem motivo_perda segue bloqueada
        resp_perdida = self.client.patch(
            f'/api/crm/oportunidades/{opp_estagnada.pk}/',
            {'status': Oportunidade.Status.PERDIDA},
            format='json',
        )
        self.assertEqual(resp_perdida.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('motivo_perda', resp_perdida.data)
