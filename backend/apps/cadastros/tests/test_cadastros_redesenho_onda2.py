from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import (
    AvaliacaoFornecedor,
    Cliente,
    ClienteEmpresa,
    Empresa,
    Fornecedor,
    Transportadora,
)


def _cnpj(base12):
    digitos = [int(c) for c in base12]
    for pesos in (range(5, 1, -1), range(6, 1, -1)):
        soma = sum(d * p for d, p in zip(digitos, pesos)) if len(pesos) == 4 else None
    # cálculo padrão CNPJ
    def dv(nums, pesos):
        resto = sum(n * p for n, p in zip(nums, pesos)) % 11
        return 0 if resto < 2 else 11 - resto

    d1 = dv(digitos, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = dv(digitos + [d1], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return f'{base12}{d1}{d2}'


class CadastrosRedesenhoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username='admin-cad', email='a@a.com', password='x'
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.matriz = Empresa.objects.create(
            razao_social='Nexus Matriz', cnpj=_cnpj('039991020001'), uf='SP'
        )
        self.filial = Empresa.objects.create(
            razao_social='Nexus Filial ES',
            cnpj=_cnpj('039991020002'),
            uf='ES',
            empresa_pai=self.matriz,
        )
        self.cliente = Cliente.objects.create(
            razao_social='Cliente Teste', cnpj=_cnpj('112223330001'), uf='SP',
            limite_credito=Decimal('10000'),
        )
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor Teste', cnpj=_cnpj('112223330001'), uf='SP'
        )

    def test_matriz_filial_raiz_e_grupo(self):
        self.assertTrue(self.matriz.eh_matriz)
        self.assertTrue(self.filial.eh_filial)
        self.assertEqual(self.filial.raiz_cnpj, '03999102')
        self.assertEqual(self.filial.sufixo_cnpj, '0002')
        self.assertEqual(
            set(self.filial.ids_do_grupo()), {self.matriz.pk, self.filial.pk}
        )

    def test_filial_raiz_diferente_rejeitada(self):
        outra = Empresa(
            razao_social='Outra', cnpj=_cnpj('998887770002'), empresa_pai=self.matriz
        )
        with self.assertRaises(ValidationError):
            outra.full_clean()

    def test_filial_de_filial_rejeitada(self):
        neta = Empresa(
            razao_social='Neta', cnpj=_cnpj('039991020003'), empresa_pai=self.filial
        )
        with self.assertRaises(ValidationError):
            neta.full_clean()

    def test_resumo_clientes_e_empresas(self):
        r = self.client.get('/api/clientes/resumo/')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data['total'], 1)
        self.assertEqual(r.data['ativos'], 1)
        r = self.client.get('/api/empresas/resumo/')
        self.assertEqual(r.data['matrizes'], 1)
        self.assertEqual(r.data['filiais'], 1)

    def test_inativar_com_motivo_e_reativar(self):
        r = self.client.post(
            f'/api/clientes/{self.cliente.pk}/inativar/',
            {'motivo': 'Sem movimento'}, format='json',
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.cliente.refresh_from_db()
        self.assertFalse(self.cliente.ativo)
        self.assertEqual(self.cliente.motivo_inativacao, 'Sem movimento')
        self.assertIsNotNone(self.cliente.inativado_em)
        r = self.client.get('/api/clientes/?ativo=false')
        self.assertEqual(r.data['count'], 1)
        r = self.client.post(f'/api/clientes/{self.cliente.pk}/reativar/', {}, format='json')
        self.assertEqual(r.status_code, 200)
        self.cliente.refresh_from_db()
        self.assertTrue(self.cliente.ativo)
        self.assertEqual(self.cliente.motivo_inativacao, '')

    def test_vinculo_cliente_empresa_condicoes_proprias(self):
        r = self.client.post(
            f'/api/clientes/{self.cliente.pk}/vinculos-empresa/',
            {
                'empresa': self.filial.pk,
                'limite_credito': '5000.00',
                'condicao_pagamento_texto': '30/60',
                'desconto_percentual': '2.50',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)
        vinculo = ClienteEmpresa.objects.get(cliente=self.cliente, empresa=self.filial)
        self.assertEqual(vinculo.limite_credito, Decimal('5000.00'))
        # upsert não duplica
        r = self.client.post(
            f'/api/clientes/{self.cliente.pk}/vinculos-empresa/',
            {'empresa': self.filial.pk, 'limite_credito': '7000.00'},
            format='json',
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(ClienteEmpresa.objects.count(), 1)
        r = self.client.get(f'/api/clientes/{self.cliente.pk}/vinculos-empresa/')
        self.assertEqual(len(r.data), 1)
        self.assertEqual(r.data[0]['empresa_razao_social'], 'Nexus Filial ES')

    def test_avaliacao_fornecedor_e_media(self):
        r = self.client.post(
            f'/api/fornecedores/{self.fornecedor.pk}/avaliacoes/',
            {'qualidade': 5, 'prazo': 4, 'preco': 3, 'observacao': 'Bom'},
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data['media'], 4.0)
        r = self.client.get(f'/api/fornecedores/{self.fornecedor.pk}/')
        self.assertEqual(r.data['avaliacao_media'], 4.0)
        self.assertEqual(r.data['avaliacoes_count'], 1)

    def test_avaliacao_nota_invalida(self):
        avaliacao = AvaliacaoFornecedor(fornecedor=self.fornecedor, qualidade=9)
        with self.assertRaises(ValidationError):
            avaliacao.full_clean()

    def test_duplicidades_entre_cadastros(self):
        r = self.client.get('/api/clientes/duplicidades/')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data['total'], 1)
        tipos = {c['tipo'] for c in r.data['duplicidades'][0]['cadastros']}
        self.assertEqual(tipos, {'cliente', 'fornecedor'})

    def test_historico_360(self):
        ClienteEmpresa.objects.create(cliente=self.cliente, empresa=self.matriz)
        r = self.client.get(f'/api/clientes/{self.cliente.pk}/historico/')
        self.assertEqual(r.status_code, 200, r.content)
        relacoes = {i['relacao']: i['total'] for i in r.data['relacoes']}
        self.assertEqual(relacoes.get('vinculos_empresa'), 1)

    def test_cnpj_alfanumerico_cadastro_busca_e_filial(self):
        # Novo padrão Receita (2026): 12 posições alfanuméricas + 2 DV.
        cliente = Cliente.objects.create(
            razao_social='Cliente Alfa', cnpj='12ABC34501DE35', uf='SP'
        )
        cliente.full_clean()
        r = self.client.get('/api/clientes/?search=12ABC345')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data['count'], 1)
        matriz = Empresa.objects.create(
            razao_social='Matriz Alfa', cnpj='12ABC34501DE35', uf='SP'
        )
        filial = Empresa.objects.create(
            razao_social='Filial Alfa', cnpj='12ABC34502DE06', uf='ES',
            empresa_pai=matriz,
        )
        self.assertEqual(filial.raiz_cnpj, '12ABC345')
        self.assertEqual(filial.sufixo_cnpj, '02DE')
        self.assertEqual(set(filial.ids_do_grupo()), {matriz.pk, filial.pk})

    def test_transportadora_resumo_e_filtro(self):
        Transportadora.objects.create(
            razao_social='Transp', cnpj=_cnpj('445556660001'), valor_km=Decimal('3.5')
        )
        r = self.client.get('/api/transportadoras/resumo/')
        self.assertEqual(r.data['total'], 1)
        self.assertEqual(r.data['com_valor_km'], 1)

    def test_resumo_kpi_util_sem_soma_de_limite(self):
        # Bruno 2026-12-25: somar limite de credito nao diz nada.
        r = self.client.get('/api/clientes/resumo/')
        self.assertNotIn('limite_credito_total', r.data)
        self.assertEqual(r.data['com_limite'], 1)
        self.assertEqual(r.data['sem_contato'], 1)
        self.assertEqual(r.data['novos_mes'], 1)
        r = self.client.get('/api/fornecedores/resumo/')
        self.assertEqual(r.data['sem_contato'], 1)
        r = self.client.get('/api/empresas/resumo/')
        self.assertIn('certificados_vencidos', r.data)
        self.assertEqual(r.data['sem_certificado'], 2)

    def test_visao_360_cliente_com_credito_e_historico(self):
        from datetime import date, timedelta

        from apps.comercial.models import PedidoVenda, Proposta
        from apps.financeiro.models import TituloFinanceiro

        ClienteEmpresa.objects.create(
            cliente=self.cliente, empresa=self.matriz,
            limite_credito=Decimal('8000'), condicao_pagamento_texto='30/60',
        )
        Proposta.objects.create(
            numero='PROP-360', cliente=self.cliente,
            empresa_emitente=self.matriz, data=date.today(),
            validade=date.today() + timedelta(days=15), status='ENVIADA', valor_total=Decimal('1500'),
        )
        PedidoVenda.objects.create(
            numero='PV-360', cliente=self.cliente,
            empresa_emitente=self.matriz, data=date.today(),
            status='ABERTO', valor_total=Decimal('2000'),
        )
        TituloFinanceiro.objects.create(
            empresa=self.matriz, tipo='RECEBER', numero='TIT-360',
            cliente=self.cliente, data_emissao=date.today(),
            data_vencimento=date.today() - timedelta(days=5),
            valor_original=Decimal('900'), valor_aberto=Decimal('900'),
            status='EM_ABERTO',
        )
        r = self.client.get(f'/api/clientes/{self.cliente.pk}/visao-360/')
        self.assertEqual(r.status_code, 200, r.content)
        kpis = {k['rotulo']: k for k in r.data['kpis']}
        self.assertEqual(kpis['A receber em aberto']['valor'], '900.00')
        self.assertEqual(kpis['Vencido']['valor'], '900.00')
        self.assertIn('usado 900.00', kpis['Limite de crédito']['detalhe'])
        titulos_listas = {l['titulo'] for l in r.data['listas']}
        self.assertIn('Propostas recentes', titulos_listas)
        self.assertIn('Pedidos de venda recentes', titulos_listas)
        self.assertEqual(len(r.data['vinculos_empresa']), 1)
        # CNPJ mascarado nas secoes
        dados = r.data['secoes'][0]['itens']
        cnpj_item = [i for i in dados if i['rotulo'] == 'CNPJ'][0]
        self.assertIn('***', cnpj_item['valor'])

    def test_visao_360_fornecedor_transportadora_empresa(self):
        transp = Transportadora.objects.create(
            razao_social='Transp 360', cnpj=_cnpj('445556660001'),
            placa_padrao='ABC1D23', uf_placa='SP', valor_km=Decimal('3.5'),
        )
        for path in (
            f'/api/fornecedores/{self.fornecedor.pk}/visao-360/',
            f'/api/transportadoras/{transp.pk}/visao-360/',
            f'/api/empresas/{self.matriz.pk}/visao-360/',
        ):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, (path, r.content))
            self.assertTrue(r.data['kpis'], path)
            self.assertTrue(r.data['secoes'], path)
        r = self.client.get(f'/api/empresas/{self.matriz.pk}/visao-360/')
        titulos_listas = {l['titulo'] for l in r.data['listas']}
        self.assertIn('Filiais', titulos_listas)
