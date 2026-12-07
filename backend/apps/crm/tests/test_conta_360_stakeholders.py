"""Testes da Etapa 8: Stakeholders da Oportunidade e Conta 360° (sem N+1)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Colaborador, ContatoCliente, Empresa
from apps.comercial.models import PedidoVenda, Proposta
from apps.crm.models import Atividade, Lead, Oportunidade, StakeholderOportunidade


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class Conta360EStakeholdersApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'crm_c360_{_suf()}', password='secret')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.empresa = Empresa.objects.create(
            razao_social=f'Empresa 360 {_suf()}',
            cnpj='66777888000191',
            uf='SP',
        )
        self.colaborador = Colaborador.objects.create(nome='Marina Comercial', ativo=True)
        self.cliente = Cliente.objects.create(
            razao_social=f'Petroquímica Beta S/A {_suf()}',
            nome_fantasia='Beta Industrial',
            cnpj='77888999000112',
            cidade='Cubatão',
            uf='SP',
            telefone='(13) 3333-4444',
            email='compras@beta.example.com',
            contato_responsavel='João Diretor',
            ativo=True,
        )
        self.contato_ativo = ContatoCliente.objects.create(
            cliente=self.cliente,
            tipo=ContatoCliente.Tipo.COMERCIAL,
            nome='Fernanda Compras',
            email='fernanda@beta.example.com',
            telefone='(13) 99999-1111',
            principal=True,
            ativo=True,
        )
        ContatoCliente.objects.create(
            cliente=self.cliente,
            tipo=ContatoCliente.Tipo.FINANCEIRO,
            nome='Contato Inativo',
            email='inativo@beta.example.com',
            ativo=False,
        )

    def test_crud_stakeholders_principal_unico_e_sem_n_mais_um(self):
        opp = Oportunidade.objects.create(
            titulo='Fornecimento Válvulas Caldeira',
            cliente=self.cliente,
            responsavel=self.colaborador,
            etapa=Oportunidade.Etapa.PROPOSTA,
            valor_estimado=Decimal('30000.00'),
            probabilidade=60,
        )

        # Nome vazio é rejeitado
        resp_inv = self.client.post(
            f'/api/crm/oportunidades/{opp.pk}/stakeholders/',
            {'nome': '   ', 'papel': StakeholderOportunidade.Papel.DECISOR},
            format='json',
        )
        self.assertEqual(resp_inv.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nome', resp_inv.data)

        # Cria primeiro stakeholder como principal
        resp_s1 = self.client.post(
            f'/api/crm/oportunidades/{opp.pk}/stakeholders/',
            {
                'nome': 'Eng. Roberto Lima',
                'cargo': 'Gerente de Engenharia',
                'papel': StakeholderOportunidade.Papel.ENGENHARIA_TECNICO,
                'email': 'roberto@beta.example.com',
                'telefone': '(13) 98888-0001',
                'principal': True,
                'observacoes': 'Especificador técnico das válvulas',
            },
            format='json',
        )
        self.assertEqual(resp_s1.status_code, status.HTTP_201_CREATED, resp_s1.data)
        self.assertEqual(resp_s1.data['papel_label'], 'Engenharia / Técnico')
        self.assertTrue(resp_s1.data['principal'])

        # Cria segundo stakeholder como principal -> desmarca o primeiro
        resp_s2 = self.client.post(
            f'/api/crm/oportunidades/{opp.pk}/stakeholders/',
            {
                'nome': 'Carla Mendes',
                'cargo': 'Diretora de Suprimentos',
                'papel': StakeholderOportunidade.Papel.DECISOR,
                'email': 'carla@beta.example.com',
                'principal': True,
            },
            format='json',
        )
        self.assertEqual(resp_s2.status_code, status.HTTP_201_CREATED, resp_s2.data)
        self.assertTrue(resp_s2.data['principal'])
        self.assertFalse(StakeholderOportunidade.objects.get(pk=resp_s1.data['id']).principal)

        # Listagem dedicada em 2 queries (1 opp + 1 stakeholders)
        with self.assertNumQueries(2):
            resp_list = self.client.get(f'/api/crm/oportunidades/{opp.pk}/stakeholders/')
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_list.data['count'], 2)
        self.assertEqual(resp_list.data['results'][0]['id'], resp_s2.data['id'])

        # PATCH e DELETE
        resp_patch = self.client.patch(
            f"/api/crm/oportunidades/{opp.pk}/stakeholders/{resp_s1.data['id']}/",
            {'cargo': 'Head de Engenharia'},
            format='json',
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_patch.data['cargo'], 'Head de Engenharia')

        resp_del = self.client.delete(
            f"/api/crm/oportunidades/{opp.pk}/stakeholders/{resp_s1.data['id']}/",
        )
        self.assertEqual(resp_del.status_code, status.HTTP_200_OK)
        self.assertEqual(StakeholderOportunidade.objects.filter(oportunidade=opp).count(), 1)

    def test_conta_360_consolida_cliente_oportunidades_propostas_pedidos_atividades_sem_n_mais_um(self):
        hoje = date.today()
        lead = Lead.objects.create(
            nome='Lead Beta Expansão',
            cliente=self.cliente,
            responsavel=self.colaborador,
            status=Lead.Status.CONVERTIDO,
        )
        opp_aberta = Oportunidade.objects.create(
            titulo='Expansão Unidade 2',
            cliente=self.cliente,
            lead=lead,
            responsavel=self.colaborador,
            etapa=Oportunidade.Etapa.PROPOSTA,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('40000.00'),
            probabilidade=50,
            previsao_fechamento=hoje + timedelta(days=15),
        )
        opp_ganha = Oportunidade.objects.create(
            titulo='Manutenção Parada Programada',
            cliente=self.cliente,
            responsavel=self.colaborador,
            etapa=Oportunidade.Etapa.FECHAMENTO,
            status=Oportunidade.Status.GANHA,
            valor_estimado=Decimal('25000.00'),
            probabilidade=100,
        )
        StakeholderOportunidade.objects.create(
            oportunidade=opp_aberta,
            nome='Carla Mendes',
            cargo='Diretora de Suprimentos',
            papel=StakeholderOportunidade.Papel.DECISOR,
            principal=True,
        )
        proposta = Proposta.objects.create(
            numero=f'PROP-360-{_suf()}',
            cliente=self.cliente,
            oportunidade=opp_aberta,
            empresa_emitente=self.empresa,
            data=hoje,
            validade=hoje + timedelta(days=15),
            status='APROVADA',
            valor_total=Decimal('40000.00'),
        )
        pedido = PedidoVenda.objects.create(
            numero=f'PV-360-{_suf()}',
            empresa_emitente=self.empresa,
            cliente=self.cliente,
            proposta=proposta,
            data=hoje,
            status='ABERTO',
            valor_total=Decimal('25000.00'),
        )
        Atividade.objects.create(
            titulo='Ligar para confirmar cronograma',
            tipo=Atividade.Tipo.LIGACAO,
            status=Atividade.Status.PENDENTE,
            oportunidade=opp_aberta,
            responsavel=self.colaborador,
        )
        Atividade.objects.create(
            titulo='Reunião inicial realizada',
            tipo=Atividade.Tipo.REUNIAO,
            status=Atividade.Status.CONCLUIDA,
            oportunidade=opp_ganha,
            responsavel=self.colaborador,
        )

        # 8 queries constantes (cliente + contatos + opps + stakeholders + propostas + pedidos + atividades + leads)
        with self.assertNumQueries(8):
            resp = self.client.get(f'/api/crm/contas/{self.cliente.pk}/resumo/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['cliente']['id'], self.cliente.pk)
        self.assertEqual(resp.data['cliente']['cidade'], 'Cubatão')

        kpi = resp.data['resumo_comercial']
        self.assertEqual(kpi['oportunidades_abertas'], 1)
        self.assertEqual(kpi['oportunidades_ganhas'], 1)
        self.assertEqual(kpi['oportunidades_perdidas'], 0)
        self.assertEqual(kpi['valor_pipeline_aberto'], 40000.0)
        self.assertEqual(kpi['receita_ponderada'], 20000.0)
        self.assertEqual(kpi['valor_ganho'], 25000.0)
        self.assertEqual(kpi['propostas_total'], 1)
        self.assertEqual(kpi['pedidos_venda_total'], 1)
        self.assertEqual(kpi['valor_pedidos_venda'], 25000.0)
        self.assertEqual(kpi['atividades_pendentes'], 1)

        # Apenas contatos ativos do cadastro
        self.assertEqual(len(resp.data['contatos_cadastro']), 1)
        self.assertEqual(resp.data['contatos_cadastro'][0]['id'], self.contato_ativo.pk)

        self.assertEqual(len(resp.data['stakeholders_oportunidades']), 1)
        self.assertEqual(resp.data['stakeholders_oportunidades'][0]['nome'], 'Carla Mendes')
        self.assertEqual(resp.data['propostas'][0]['id'], proposta.pk)
        self.assertEqual(resp.data['pedidos_venda'][0]['id'], pedido.pk)
        self.assertEqual(len(resp.data['atividades']), 2)
        self.assertEqual(len(resp.data['leads']), 1)

        # Cliente inexistente retorna 404
        resp_404 = self.client.get('/api/crm/contas/999999/resumo/')
        self.assertEqual(resp_404.status_code, status.HTTP_404_NOT_FOUND)
