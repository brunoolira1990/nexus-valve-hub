"""Ponte CRM↔Comercial (Onda 2, Módulo 8).

Conversão lead → oportunidade → proposta → pedido com rastreabilidade,
histórico unificado do cliente, funil/origem, follow-up de proposta,
escopo Multiempresa (M1), RBAC (M2) e vendedor externo (M4).
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Colaborador, Empresa
from apps.comercial.models import (
    CarteiraCliente,
    PedidoVenda,
    Proposta,
    Vendedor,
)
from apps.core.models import UsuarioEmpresaAcesso
from apps.crm.models import (
    Atividade,
    ConversaoCrmComercial,
    ItemOportunidade,
    Lead,
    Oportunidade,
)
from apps.fiscal.models import NFeSaida
from apps.produtos.models import FamiliaProduto, Produto


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class PonteBaseTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'ponte_{_suf()}', password='x')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.empresa = Empresa.objects.create(
            razao_social=f'Nexus Ponte {_suf()}', cnpj='03999102000150', uf='SP',
        )
        self.outra_empresa = Empresa.objects.create(
            razao_social=f'Vex Ponte {_suf()}', cnpj='22333444000182', uf='SP',
        )
        self.cliente = Cliente.objects.create(
            razao_social=f'Cliente Ponte {_suf()}', cnpj='11222333000181', uf='SP',
        )
        self.colaborador = Colaborador.objects.create(
            nome=f'Vendedor Interno {_suf()}', ativo=True,
        )
        familia = FamiliaProduto.objects.create(
            codigo_figura=f'PT{_suf()}'[:16],
            descricao_base=f'Família Ponte {_suf()}',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        self.produto = Produto.objects.create(
            familia=familia,
            descricao=f'Válvula gaveta {_suf()}',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'PT-{_suf()}',
            unidade='PC',
            ncm='84818095',
        )

    def _lead(self, **kwargs):
        defaults = dict(
            nome=f'Lead Ponte {_suf()}',
            origem=Lead.Origem.SITE,
            cliente=self.cliente,
            responsavel=self.colaborador,
            empresa=self.empresa,
            produto_interesse='Válvulas gaveta 2 pol',
            uf='SP',
        )
        defaults.update(kwargs)
        return Lead.objects.create(**defaults)

    def _oportunidade(self, lead=None, **kwargs):
        defaults = dict(
            titulo=f'Oportunidade Ponte {_suf()}',
            lead=lead,
            cliente=self.cliente,
            responsavel=self.colaborador,
            empresa=self.empresa,
            origem=(lead.origem if lead else Lead.Origem.INDICACAO),
            valor_estimado=Decimal('10000.00'),
            probabilidade=50,
        )
        defaults.update(kwargs)
        return Oportunidade.objects.create(**defaults)


class ConversaoDiretaTests(PonteBaseTests):
    def test_lead_converte_em_oportunidade_herdando_origem_e_registrando(self):
        lead = self._lead()
        resp = self.client.post(f'/api/crm/leads/{lead.pk}/converter-oportunidade/', {}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        oportunidade = Oportunidade.objects.get(pk=resp.data['oportunidade_id'])
        self.assertEqual(oportunidade.cliente_id, self.cliente.pk)
        self.assertEqual(oportunidade.responsavel_id, self.colaborador.pk)
        self.assertEqual(oportunidade.empresa_id, self.empresa.pk)
        self.assertEqual(oportunidade.origem_efetiva, Lead.Origem.SITE)
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.CONVERTIDO)
        conversao = ConversaoCrmComercial.objects.get(
            tipo=ConversaoCrmComercial.Tipo.LEAD_OPORTUNIDADE,
            oportunidade=oportunidade,
        )
        self.assertEqual(conversao.lead_id, lead.pk)
        self.assertEqual(conversao.origem_lead, Lead.Origem.SITE)
        self.assertEqual(conversao.usuario_id, self.user.pk)
        self.assertEqual(conversao.empresa_id, self.empresa.pk)

        # Idempotente: segunda chamada devolve a mesma oportunidade aberta.
        resp2 = self.client.post(f'/api/crm/leads/{lead.pk}/converter-oportunidade/', {}, format='json')
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.data['oportunidade_id'], oportunidade.pk)
        self.assertFalse(resp2.data['criada'])
        self.assertEqual(lead.oportunidades.count(), 1)

    def test_oportunidade_gera_proposta_com_cliente_e_itens_do_escopo(self):
        lead = self._lead()
        oportunidade = self._oportunidade(lead=lead)
        ItemOportunidade.objects.create(
            oportunidade=oportunidade, produto=self.produto,
            quantidade=Decimal('2'), valor_unitario_estimado=Decimal('1500.00'),
        )
        ItemOportunidade.objects.create(
            oportunidade=oportunidade, descricao_tecnica='Flange especial',
            quantidade=Decimal('1'), valor_unitario_estimado=Decimal('500.00'),
        )
        resp = self.client.post(
            f'/api/crm/oportunidades/{oportunidade.pk}/gerar-proposta/', {}, format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        proposta = Proposta.objects.get(pk=resp.data['proposta_id'])
        self.assertEqual(proposta.oportunidade_id, oportunidade.pk)
        self.assertEqual(proposta.cliente_id, self.cliente.pk)
        self.assertEqual(proposta.empresa_emitente_id, self.empresa.pk)
        self.assertEqual(proposta.itens.count(), 2)
        self.assertGreater(proposta.valor_total, Decimal('0'))
        oportunidade.refresh_from_db()
        self.assertEqual(oportunidade.etapa, Oportunidade.Etapa.PROPOSTA)
        conversao = ConversaoCrmComercial.objects.get(
            tipo=ConversaoCrmComercial.Tipo.OPORTUNIDADE_PROPOSTA, proposta=proposta,
        )
        self.assertEqual(conversao.origem_lead, Lead.Origem.SITE)
        self.assertEqual(conversao.usuario_id, self.user.pk)

        # Serializer da proposta expõe a ponte (lead/origem/follow-up).
        resp_prop = self.client.get(f'/api/propostas/{proposta.pk}/')
        self.assertEqual(resp_prop.status_code, 200)
        self.assertEqual(resp_prop.data['lead_id'], lead.pk)
        self.assertEqual(resp_prop.data['origem_lead'], Lead.Origem.SITE)
        self.assertEqual(resp_prop.data['followups_pendentes'], 0)
        self.assertIsNone(resp_prop.data['proximo_followup'])

    def test_lead_gera_proposta_direto_criando_oportunidade(self):
        lead = self._lead(cliente=None, nome='Empresa Avulsa Ponte')
        resp = self.client.post(f'/api/crm/leads/{lead.pk}/gerar-proposta/', {}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        proposta = Proposta.objects.get(pk=resp.data['proposta_id'])
        self.assertIsNone(proposta.cliente_id)
        self.assertIn('EMPRESA AVULSA PONTE', proposta.cliente_avulso_nome.upper())
        self.assertIsNotNone(proposta.oportunidade_id)
        self.assertTrue(
            ConversaoCrmComercial.objects.filter(
                tipo=ConversaoCrmComercial.Tipo.LEAD_OPORTUNIDADE, lead=lead,
            ).exists()
        )
        self.assertTrue(
            ConversaoCrmComercial.objects.filter(
                tipo=ConversaoCrmComercial.Tipo.OPORTUNIDADE_PROPOSTA, proposta=proposta,
            ).exists()
        )


class RastreabilidadeEHistoricoTests(PonteBaseTests):
    def _cadeia(self):
        lead = self._lead()
        oportunidade = self._oportunidade(lead=lead)
        proposta = Proposta.objects.create(
            numero=f'PROP-PONTE-{_suf()}', cliente=self.cliente,
            oportunidade=oportunidade, empresa_emitente=self.empresa,
            data=date.today(), validade=date.today() + timedelta(days=15),
            status='APROVADA', valor_total=Decimal('8000.00'),
        )
        pedido = PedidoVenda.objects.create(
            numero=f'PV-PONTE-{_suf()}', cliente=self.cliente, proposta=proposta,
            empresa_emitente=self.empresa, data=date.today(),
            status='EM_ABERTO', valor_total=Decimal('8000.00'),
        )
        nfe = NFeSaida.objects.create(
            numero='9001', cliente=self.cliente, pedido_venda=pedido,
            data=date.today(), status='AUTORIZADA', valor_total=Decimal('8000.00'),
        )
        return lead, oportunidade, proposta, pedido, nfe

    def test_rastreabilidade_oportunidade_ate_nfe(self):
        lead, oportunidade, proposta, pedido, nfe = self._cadeia()
        resp = self.client.get(f'/api/crm/oportunidades/{oportunidade.pk}/rastreabilidade/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['lead']['id'], lead.pk)
        self.assertEqual(resp.data['lead']['origem'], Lead.Origem.SITE)
        self.assertEqual(len(resp.data['propostas']), 1)
        prop = resp.data['propostas'][0]
        self.assertEqual(prop['numero'], proposta.numero)
        self.assertEqual(prop['pedidos'][0]['numero'], pedido.numero)
        self.assertEqual(prop['pedidos'][0]['nfes'][0]['numero'], nfe.numero)

    def test_historico_unificado_do_cliente(self):
        lead, oportunidade, proposta, pedido, nfe = self._cadeia()
        Atividade.objects.create(
            titulo='Ligar para cobrar retorno', tipo=Atividade.Tipo.LIGACAO,
            proposta=proposta, responsavel=self.colaborador, empresa=self.empresa,
            agendada_para=timezone.now() + timedelta(days=1),
        )
        resp = self.client.get(f'/api/crm/contas/{self.cliente.pk}/historico/')
        self.assertEqual(resp.status_code, 200, resp.data)
        categorias = {e['categoria'] for e in resp.data['eventos']}
        self.assertTrue({'PROPOSTA', 'PEDIDO', 'NFE', 'ATIVIDADE'} <= categorias)

        self.assertEqual(resp.data['resumo']['nfes_total'], 1)
        self.assertEqual(len(resp.data['nfes']), 1)

        resp_resumo = self.client.get(f'/api/crm/contas/{self.cliente.pk}/resumo/')
        self.assertEqual(resp_resumo.status_code, 200)
        self.assertEqual(
            resp_resumo.data['resumo_comercial']['followups_proposta_pendentes'], 1,
        )

    def test_pedido_serializer_expoe_oportunidade_e_origem(self):
        lead, oportunidade, proposta, pedido, _nfe = self._cadeia()
        resp = self.client.get(f'/api/pedidos-venda/{pedido.pk}/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['oportunidade_id'], oportunidade.pk)
        self.assertEqual(resp.data['lead_id'], lead.pk)
        self.assertEqual(resp.data['origem_lead'], Lead.Origem.SITE)


class FollowupPropostaTests(PonteBaseTests):
    def test_atividade_ligada_a_proposta_herda_vinculos(self):
        lead = self._lead()
        oportunidade = self._oportunidade(lead=lead)
        proposta = Proposta.objects.create(
            numero=f'PROP-FU-{_suf()}', cliente=self.cliente,
            oportunidade=oportunidade, empresa_emitente=self.empresa,
            data=date.today(), validade=date.today() + timedelta(days=15),
            status='PENDENTE', valor_total=Decimal('1000.00'),
        )
        resp = self.client.post('/api/crm/atividades/', {
            'titulo': 'Cobrar retorno da proposta',
            'tipo': 'WHATSAPP',
            'proposta_id': proposta.pk,
            'responsavel_id': self.colaborador.pk,
            'agendada_para': (timezone.now() - timedelta(hours=2)).isoformat(),
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        atividade = Atividade.objects.get(pk=resp.data['id'])
        self.assertEqual(atividade.oportunidade_id, oportunidade.pk)
        self.assertEqual(atividade.lead_id, lead.pk)
        self.assertEqual(atividade.empresa_id, self.empresa.pk)
        self.assertEqual(resp.data['proposta_numero'], proposta.numero)

        # Filtros: por proposta, vencidas, somente proposta.
        resp_lista = self.client.get('/api/crm/atividades/', {'proposta_id': proposta.pk})
        self.assertEqual(len(resp_lista.data['results']), 1)
        resp_vencidas = self.client.get('/api/crm/atividades/', {'vencidas': '1'})
        self.assertIn(atividade.pk, {a['id'] for a in resp_vencidas.data['results']})

        # Proposta mostra o próximo follow-up.
        resp_prop = self.client.get(f'/api/propostas/{proposta.pk}/')
        self.assertEqual(resp_prop.data['followups_pendentes'], 1)
        self.assertEqual(resp_prop.data['proximo_followup']['titulo'], 'Cobrar retorno da proposta')

    def test_atividade_sem_vinculo_e_recusada(self):
        resp = self.client.post('/api/crm/atividades/', {
            'titulo': 'Sem vínculo', 'tipo': 'TAREFA',
        }, format='json')
        self.assertEqual(resp.status_code, 400)


class FunilOrigemTests(PonteBaseTests):
    def test_dashboard_taxas_origem_e_followups(self):
        lead = self._lead()
        oportunidade = self._oportunidade(lead=lead)
        proposta = Proposta.objects.create(
            numero=f'PROP-DASH-{_suf()}', cliente=self.cliente,
            oportunidade=oportunidade, empresa_emitente=self.empresa,
            data=date.today(), validade=date.today() + timedelta(days=15),
            status='PENDENTE', valor_total=Decimal('5000.00'),
        )
        PedidoVenda.objects.create(
            numero=f'PV-DASH-{_suf()}', cliente=self.cliente, proposta=proposta,
            empresa_emitente=self.empresa, data=date.today(),
            status='EM_ABERTO', valor_total=Decimal('5000.00'),
        )
        Atividade.objects.create(
            titulo='Follow-up vencido', proposta=proposta,
            responsavel=self.colaborador, empresa=self.empresa,
            agendada_para=timezone.now() - timedelta(days=1),
        )
        resp = self.client.get('/api/crm/dashboard/')
        self.assertEqual(resp.status_code, 200, resp.data)
        taxas = resp.data['taxas_conversao']
        self.assertEqual(taxas['lead_oportunidade'], 100.0)
        self.assertEqual(taxas['oportunidade_proposta'], 100.0)
        self.assertEqual(taxas['proposta_pedido'], 100.0)
        origem_site = next(o for o in resp.data['por_origem'] if o['origem'] == Lead.Origem.SITE)
        self.assertEqual(origem_site['leads'], 1)
        self.assertEqual(origem_site['pedidos'], 1)
        self.assertEqual(origem_site['valor_pedidos'], 5000.0)
        self.assertEqual(resp.data['followups_proposta']['vencidos'], 1)


class EscopoRbacVendedorTests(PonteBaseTests):
    def test_empresa_escopo_e_rbac_no_crm(self):
        lead_nexus = self._lead(nome='Lead Nexus')
        lead_vex = self._lead(nome='Lead Vex', empresa=self.outra_empresa)
        User = get_user_model()
        restrito = User.objects.create_user(f'ponte_rbac_{_suf()}', password='x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=restrito, empresa=self.empresa, papel='operador', modulos=['crm'],
        )
        self.client.force_authenticate(user=restrito)
        resp = self.client.get('/api/crm/leads/')
        nomes = {item['nome'] for item in resp.data['results']}
        self.assertIn('Lead Nexus', nomes)
        self.assertNotIn('Lead Vex', nomes)
        resp_403 = self.client.get(
            '/api/crm/leads/', HTTP_X_EMPRESA_ID=str(self.outra_empresa.pk),
        )
        self.assertEqual(resp_403.status_code, 403)
        # Sem módulo crm: 403 também no dashboard.
        sem_crm = User.objects.create_user(f'ponte_sem_{_suf()}', password='x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=sem_crm, empresa=self.empresa, papel='operador', modulos=['financeiro'],
        )
        self.client.force_authenticate(user=sem_crm)
        self.assertEqual(self.client.get('/api/crm/leads/').status_code, 403)
        self.assertEqual(self.client.get('/api/crm/dashboard/').status_code, 403)
        self.assertIsNotNone(lead_nexus)
        self.assertIsNotNone(lead_vex)

    def test_vendedor_externo_so_ve_o_dele_no_crm(self):
        User = get_user_model()
        user_ext = User.objects.create_user(f'ponte_ext_{_suf()}', password='x')
        colaborador_ext = Colaborador.objects.create(nome=f'Externo {_suf()}', ativo=True)
        vendedor_ext = Vendedor.objects.create(
            nome='Vendedor Externo Ponte', tipo=Vendedor.Tipo.EXTERNO,
            usuario=user_ext, colaborador=colaborador_ext, empresa=self.empresa,
            comissao_percentual=Decimal('5'),
        )
        cliente_carteira = Cliente.objects.create(
            razao_social=f'Cliente Carteira {_suf()}', cnpj='22333444000182', uf='SP',
        )
        CarteiraCliente.objects.create(vendedor=vendedor_ext, cliente=cliente_carteira)
        lead_meu = self._lead(nome='Lead Meu', responsavel=colaborador_ext)
        lead_carteira = self._lead(
            nome='Lead Carteira', cliente=cliente_carteira, responsavel=None,
        )
        self._lead(nome='Lead Alheio')
        opp_minha = self._oportunidade(lead=lead_meu, responsavel=colaborador_ext)
        self._oportunidade(titulo='Oportunidade Alheia')

        self.client.force_authenticate(user=user_ext)
        resp = self.client.get('/api/crm/leads/')
        nomes = {item['nome'] for item in resp.data['results']}
        self.assertEqual(nomes, {'Lead Meu', 'Lead Carteira'})
        resp_opp = self.client.get('/api/crm/oportunidades/')
        titulos = {item['titulo'] for item in resp_opp.data['results']}
        self.assertIn(opp_minha.titulo, titulos)
        self.assertNotIn('Oportunidade Alheia', titulos)
        # Conta fora da carteira/sem documento dele: 404.
        resp_conta = self.client.get(f'/api/crm/contas/{self.cliente.pk}/resumo/')
        self.assertEqual(resp_conta.status_code, 404)
        resp_conta_ok = self.client.get(f'/api/crm/contas/{cliente_carteira.pk}/resumo/')
        self.assertEqual(resp_conta_ok.status_code, 200)
        self.assertIsNotNone(lead_carteira)

    def test_conversoes_listagem_com_filtro_origem(self):
        lead = self._lead()
        resp = self.client.post(f'/api/crm/leads/{lead.pk}/converter-oportunidade/', {}, format='json')
        self.assertEqual(resp.status_code, 201)
        resp_lista = self.client.get(
            '/api/crm/conversoes/', {'origem_lead': Lead.Origem.SITE},
        )
        self.assertEqual(resp_lista.status_code, 200)
        self.assertGreaterEqual(len(resp_lista.data['results']), 1)
        item = resp_lista.data['results'][0]
        self.assertEqual(item['tipo'], ConversaoCrmComercial.Tipo.LEAD_OPORTUNIDADE)
        self.assertEqual(item['origem_lead_label'], 'Site')
