"""Testes da Etapa 9: Endpoint gerencial GET /api/crm/dashboard/ (sem N+1)."""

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
from apps.comercial.models import PedidoVenda, Proposta
from apps.crm.models import Atividade, Lead, Oportunidade


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class CrmDashboardApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'crm_dash_{_suf()}', password='secret')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.empresa = Empresa.objects.create(
            razao_social=f'Emitente Dash {_suf()}',
            cnpj='88999000000121',
            uf='SP',
        )
        self.cliente = Cliente.objects.create(
            razao_social=f'Cliente Dash {_suf()}',
            cnpj='99000111000132',
            uf='SP',
        )
        self.ana = Colaborador.objects.create(nome='Ana Executiva', ativo=True)
        self.carlos = Colaborador.objects.create(nome='Carlos Comercial', ativo=True)

    def test_dashboard_consolida_funil_carteira_perdas_e_fila_prioritaria_sem_n_mais_um(self):
        hoje = date.today()
        agora = timezone.now()

        Lead.objects.create(nome='Lead Novo Ana', status=Lead.Status.NOVO, responsavel=self.ana)
        lead_conv = Lead.objects.create(
            nome='Lead Convertido Ana',
            status=Lead.Status.CONVERTIDO,
            responsavel=self.ana,
            cliente=self.cliente,
        )
        Lead.objects.create(nome='Lead Carlos', status=Lead.Status.QUALIFICANDO, responsavel=self.carlos)

        opp_estagnada = Oportunidade.objects.create(
            titulo='Opp Estagnada Sem Ação',
            cliente=self.cliente,
            responsavel=self.ana,
            etapa=Oportunidade.Etapa.ESPECIFICACAO,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('10000.00'),
            probabilidade=50,
            proxima_acao=None,
        )
        Oportunidade.objects.filter(pk=opp_estagnada.pk).update(
            atualizado_em=agora - timedelta(days=20),
        )

        opp_ganha = Oportunidade.objects.create(
            titulo='Opp Ganha Ana',
            cliente=self.cliente,
            lead=lead_conv,
            responsavel=self.ana,
            etapa=Oportunidade.Etapa.FECHAMENTO,
            status=Oportunidade.Status.GANHA,
            valor_estimado=Decimal('25000.00'),
            probabilidade=100,
        )
        Oportunidade.objects.create(
            titulo='Opp Perdida Preço',
            cliente=self.cliente,
            responsavel=self.ana,
            etapa=Oportunidade.Etapa.NEGOCIACAO,
            status=Oportunidade.Status.PERDIDA,
            motivo_perda='Preço acima do orçamento',
            valor_estimado=Decimal('15000.00'),
            probabilidade=0,
        )
        opp_carlos = Oportunidade.objects.create(
            titulo='Opp Carlos Atrasada',
            cliente=self.cliente,
            responsavel=self.carlos,
            etapa=Oportunidade.Etapa.PROPOSTA,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('20000.00'),
            probabilidade=60,
            proxima_acao=hoje - timedelta(days=1),
        )

        proposta = Proposta.objects.create(
            numero=f'PROP-D-{_suf()}',
            cliente=self.cliente,
            oportunidade=opp_ganha,
            empresa_emitente=self.empresa,
            data=hoje,
            validade=hoje + timedelta(days=15),
            status='CONVERTIDA',
            valor_total=Decimal('25000.00'),
        )
        PedidoVenda.objects.create(
            numero=f'PV-D-{_suf()}',
            empresa_emitente=self.empresa,
            cliente=self.cliente,
            proposta=proposta,
            data=hoje,
            status='ABERTO',
            valor_total=Decimal('25000.00'),
        )

        atv_vencida = Atividade.objects.create(
            titulo='Retornar orçamento Ana',
            tipo=Atividade.Tipo.LIGACAO,
            status=Atividade.Status.PENDENTE,
            oportunidade=opp_estagnada,
            responsavel=self.ana,
            agendada_para=agora - timedelta(hours=3),
        )
        atv_hoje = Atividade.objects.create(
            titulo='Reunião técnica Carlos',
            tipo=Atividade.Tipo.REUNIAO,
            status=Atividade.Status.PENDENTE,
            oportunidade=opp_carlos,
            responsavel=self.carlos,
            agendada_para=agora + timedelta(hours=1),
        )
        # retroage atualizado_em de atv_vencida para manter opp_estagnada estagnada
        Atividade.objects.filter(pk=atv_vencida.pk).update(atualizado_em=agora - timedelta(days=20))

        # 5 queries constantes (leads + opps + propostas agg + pedidos agg + atividades pendentes)
        with self.assertNumQueries(5):
            resp = self.client.get('/api/crm/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        kpis = resp.data['kpis']
        self.assertEqual(kpis['leads_total'], 3)
        self.assertEqual(kpis['leads_novos'], 1)
        self.assertEqual(kpis['leads_convertidos'], 1)
        self.assertEqual(kpis['oportunidades_total'], 4)
        self.assertEqual(kpis['oportunidades_abertas'], 2)
        self.assertEqual(kpis['oportunidades_ganhas'], 1)
        self.assertEqual(kpis['oportunidades_perdidas'], 1)
        self.assertEqual(kpis['valor_pipeline_aberto'], 30000.0)
        # 10000 * 50% (5000) + 20000 * 60% (12000) = 17000
        self.assertEqual(kpis['receita_ponderada'], 17000.0)
        self.assertEqual(kpis['valor_ganho'], 25000.0)
        self.assertEqual(kpis['taxa_conversao_ganho'], 50.0)
        self.assertEqual(kpis['propostas_vinculadas'], 1)
        self.assertEqual(kpis['pedidos_derivados'], 1)
        self.assertEqual(kpis['atividades_pendentes'], 2)
        self.assertEqual(kpis['atividades_vencidas'], 1)
        self.assertEqual(kpis['oportunidades_estagnadas'], 1)
        self.assertEqual(kpis['oportunidades_sem_proxima_acao'], 1)

        funil = {row['etapa']: row for row in resp.data['funil_conversao']}
        self.assertEqual(funil['LEADS']['quantidade'], 3)
        self.assertEqual(funil['OPORTUNIDADES']['quantidade'], 4)
        self.assertEqual(funil['PROPOSTAS']['quantidade'], 1)
        self.assertEqual(funil['PEDIDOS']['quantidade'], 1)

        self.assertEqual(len(resp.data['motivos_perda']), 1)
        self.assertEqual(resp.data['motivos_perda'][0]['motivo'], 'Preço acima do orçamento')
        self.assertEqual(resp.data['motivos_perda'][0]['valor_total'], 15000.0)

        # Fila prioritária de atividades traz vencida antes
        fila_atv = resp.data['fila_prioritaria']['atividades']
        self.assertEqual([a['id'] for a in fila_atv], [atv_vencida.pk, atv_hoje.pk])
        self.assertEqual(fila_atv[0]['urgencia'], 'VENCIDA')

        # Fila prioritária de oportunidades sinaliza estagnada/sem próxima ação e atrasada
        fila_opps = {o['id']: o for o in resp.data['fila_prioritaria']['oportunidades']}
        self.assertIn('ESTAGNADA', fila_opps[opp_estagnada.pk]['alertas'])
        self.assertIn('SEM_PROXIMA_ACAO', fila_opps[opp_estagnada.pk]['alertas'])
        self.assertIn('ACAO_ATRASADA', fila_opps[opp_carlos.pk]['alertas'])

        # Filtro por responsavel_id isola tudo para Carlos (também em 5 queries constantes)
        with self.assertNumQueries(5):
            resp_carlos = self.client.get(f'/api/crm/dashboard/?responsavel_id={self.carlos.pk}')
        self.assertEqual(resp_carlos.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_carlos.data['filtro']['responsavel_id'], self.carlos.pk)
        self.assertEqual(resp_carlos.data['kpis']['leads_total'], 1)
        self.assertEqual(resp_carlos.data['kpis']['oportunidades_abertas'], 1)
        self.assertEqual(resp_carlos.data['kpis']['propostas_vinculadas'], 0)
        self.assertEqual(resp_carlos.data['kpis']['atividades_pendentes'], 1)
        self.assertEqual(resp_carlos.data['motivos_perda'], [])
