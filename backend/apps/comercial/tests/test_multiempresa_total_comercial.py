"""Multiempresa total — comercial + expedição + cadastros (vínculo/empresa).

Cobre: PedidoCompra com empresa (default Nexus, empresa ativa, isolamento
por X-Empresa-Id e consolidado), sequência de numeração por empresa
(proposta/pedido de venda/faturamento/pedido de compra, com compatibilidade
sem empresa = Nexus), cotação/análise pelo empresa_emitente da proposta,
expedição isolada/herdando empresa da origem, vínculo nullable e lista de
empresas do usuário restrito.
"""

import uuid
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Colaborador, Empresa, Fornecedor, Vinculo
from apps.comercial.models import (
    AnaliseFinanceiraProposta,
    CotacaoFornecedor,
    PedidoCompra,
    PedidoVenda,
    Proposta,
)
from apps.comercial.numbering import (
    gerar_numero_faturamento,
    gerar_numero_pedido_venda,
    gerar_numero_proposta,
)
from apps.comercial.pedido_compra_numero import alocar_numero_pedido_compra
from apps.core.models import UsuarioEmpresaAcesso
from apps.expedicao.models import Expedicao, TipoOperacaoExpedicao
from apps.produtos.models import FamiliaProduto, Produto

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'
User = get_user_model()


class MultiempresaComercialBaseTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('me_comercial', 'me@test.com', 'x')
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS,
        )
        self.outra = Empresa.objects.create(
            razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA,
        )
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor ME', cnpj='11.222.333/0001-81',
        )
        self.cliente = Cliente.objects.create(
            razao_social='Cliente ME', cnpj='39053344705',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _pedido_compra(self, numero, empresa=None, data_ref=date(2026, 1, 5)):
        kwargs = dict(
            numero=numero,
            fornecedor=self.fornecedor,
            data=data_ref,
            status='Pendente',
        )
        if empresa is not None:
            kwargs['empresa'] = empresa
        return PedidoCompra.objects.create(**kwargs)

    def _produto(self):
        s = uuid.uuid4().hex[:8]
        familia = FamiliaProduto.objects.create(
            codigo_figura=f'FT{s}'[:16],
            descricao_base=f'Família teste {s}',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        return Produto.objects.create(
            familia=familia,
            descricao=f'Produto teste {s}',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'PR-{s}',
            unidade='PC',
        )

    def _payload_pedido_compra(self, produto, data_iso='2026-01-05'):
        return {
            'fornecedor_id': self.fornecedor.id,
            'data': data_iso,
            'status': 'Pendente',
            'condicao_pagamento_texto': '30',
            'itens': [{
                'produto_id': produto.id,
                'quantidade': '10',
                'quantidade_negociada': '10',
                'valor_unitario': '50.00',
                'preco_por_unidade_negociada': '50.00',
                'unidade_negociada': 'PC',
            }],
        }

    def _proposta(self, numero, empresa):
        return Proposta.objects.create(
            numero=numero,
            cliente=self.cliente,
            empresa_emitente=empresa,
            data=date(2026, 1, 5),
            validade=date(2026, 1, 20),
        )


class PedidoCompraEmpresaTests(MultiempresaComercialBaseTests):
    def test_pedido_compra_sem_empresa_cai_na_nexus(self):
        pedido = self._pedido_compra('PC-20260105-0001')
        self.assertEqual(pedido.empresa_id, self.nexus.pk)

    def test_api_cria_sem_empresa_na_nexus_e_com_header_na_ativa(self):
        produto = self._produto()

        resp = self.client.post(
            '/api/pedidos-compra/',
            self._payload_pedido_compra(produto),
            format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['empresa_id'], self.nexus.pk)
        self.assertEqual(resp.data['numero'], 'PC-20260105-0001')

        # Com X-Empresa-Id da outra, nasce nela e a sequência dela é própria:
        # mesmo número do dia, sem colidir com o da Nexus.
        resp = self.client.post(
            '/api/pedidos-compra/',
            self._payload_pedido_compra(produto),
            format='json',
            HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['empresa_id'], self.outra.pk)
        self.assertEqual(resp.data['numero'], 'PC-20260105-0001')

    def test_lista_isola_por_empresa_e_consolidado_mostra_as_duas(self):
        self._pedido_compra('PC-20260105-0001', empresa=self.nexus)
        self._pedido_compra('PC-20260105-0001', empresa=self.outra)

        resp = self.client.get(
            '/api/pedidos-compra/', HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            {item['empresa_id'] for item in resp.data['results']}, {self.nexus.pk},
        )

        resp = self.client.get(
            '/api/pedidos-compra/', HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            {item['empresa_id'] for item in resp.data['results']}, {self.outra.pk},
        )

        resp = self.client.get('/api/pedidos-compra/', HTTP_X_EMPRESA_ID='todas')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            {item['empresa_id'] for item in resp.data['results']},
            {self.nexus.pk, self.outra.pk},
        )

    def test_restrito_nao_cria_em_empresa_sem_acesso(self):
        produto = self._produto()
        restrito = User.objects.create_user('me_restrito_pc', 'r@test.com', 'x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=restrito, empresa=self.nexus, papel='operador',
            modulos=['compras'],
        )
        self.client.force_authenticate(restrito)

        payload = self._payload_pedido_compra(produto)
        payload['empresa_id'] = self.outra.pk
        resp = self.client.post('/api/pedidos-compra/', payload, format='json')
        self.assertEqual(resp.status_code, 403, resp.data)

        # Consolidado sem empresa no payload: nasce na empresa acessível,
        # nunca numa proibida.
        resp = self.client.post(
            '/api/pedidos-compra/',
            self._payload_pedido_compra(produto),
            format='json',
            HTTP_X_EMPRESA_ID='todas',
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['empresa_id'], self.nexus.pk)


class SequenciaPorEmpresaTests(MultiempresaComercialBaseTests):
    def test_sequencia_comercial_independente_por_empresa(self):
        dia = date(2026, 1, 5)
        self.assertEqual(
            gerar_numero_proposta(dia, empresa=self.nexus), 'PROP-20260105-0001',
        )
        self.assertEqual(
            gerar_numero_proposta(dia, empresa=self.outra), 'PROP-20260105-0001',
        )
        self.assertEqual(
            gerar_numero_proposta(dia, empresa=self.nexus), 'PROP-20260105-0002',
        )
        # Compatibilidade: chamada sem empresa continua na linha da Nexus.
        self.assertEqual(gerar_numero_proposta(dia), 'PROP-20260105-0003')
        # A outra empresa não foi afetada pelas alocações da Nexus.
        self.assertEqual(
            gerar_numero_proposta(dia, empresa=self.outra), 'PROP-20260105-0002',
        )

    def test_sequencia_pedido_venda_e_faturamento_por_empresa(self):
        dia = date(2026, 1, 5)
        self.assertEqual(
            gerar_numero_pedido_venda(dia, empresa=self.outra), 'PV-20260105-0001',
        )
        self.assertEqual(gerar_numero_pedido_venda(dia), 'PV-20260105-0001')
        self.assertEqual(
            gerar_numero_faturamento(dia, empresa=self.outra), 'FAT-20260105-0001',
        )
        self.assertEqual(gerar_numero_faturamento(dia), 'FAT-20260105-0001')

    def test_sequencia_pedido_compra_por_empresa(self):
        dia = date(2026, 1, 5)
        self.assertEqual(
            alocar_numero_pedido_compra(dia, empresa=self.nexus), 'PC-20260105-0001',
        )
        self.assertEqual(
            alocar_numero_pedido_compra(dia, empresa=self.outra), 'PC-20260105-0001',
        )
        self.assertEqual(alocar_numero_pedido_compra(dia), 'PC-20260105-0002')

    def test_numero_igual_em_empresas_diferentes_e_unico_na_mesma(self):
        self._proposta('PROP-20260105-0001', self.nexus)
        # Mesma numeração em outra empresa: permitido.
        self._proposta('PROP-20260105-0001', self.outra)
        self.assertEqual(Proposta.objects.filter(numero='PROP-20260105-0001').count(), 2)


class CotacaoAnaliseEmpresaTests(MultiempresaComercialBaseTests):
    def setUp(self):
        super().setUp()
        # Administrador geral passa nas permissions próprias de cotação/análise;
        # o recorte por header continua valendo.
        admin = User.objects.create_superuser('me_admin', 'admin@test.com', 'x')
        self.client.force_authenticate(admin)
        self.prop_nexus = self._proposta('PROP-20260105-0001', self.nexus)
        self.prop_outra = self._proposta('PROP-20260105-0001', self.outra)

    def test_cotacao_isolada_pela_empresa_da_proposta(self):
        CotacaoFornecedor.objects.create(
            numero='CF-20260105-0001', proposta=self.prop_nexus,
            data=date(2026, 1, 5), responsavel=self.user,
        )
        CotacaoFornecedor.objects.create(
            numero='CF-20260105-0002', proposta=self.prop_outra,
            data=date(2026, 1, 5), responsavel=self.user,
        )

        resp = self.client.get(
            '/api/cotacoes-fornecedores/', HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertEqual({item['numero'] for item in resultados}, {'CF-20260105-0001'})

        resp = self.client.get(
            '/api/cotacoes-fornecedores/', HTTP_X_EMPRESA_ID='todas',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertEqual(
            {item['numero'] for item in resultados},
            {'CF-20260105-0001', 'CF-20260105-0002'},
        )

    def test_analise_financeira_isolada_pela_empresa_da_proposta(self):
        for proposta in (self.prop_nexus, self.prop_outra):
            AnaliseFinanceiraProposta.objects.create(
                proposta=proposta,
                cliente=self.cliente,
                valor_solicitado=Decimal('1000.00'),
            )

        resp = self.client.get(
            '/api/analises-financeiras/', HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        resultados = resp.data['results']
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]['proposta'], self.prop_outra.pk)

        resp = self.client.get(
            '/api/analises-financeiras/', HTTP_X_EMPRESA_ID='todas',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(len(resp.data['results']), 2)


class ExpedicaoEmpresaTests(MultiempresaComercialBaseTests):
    def _expedicao(self, codigo, empresa=None, **extra):
        kwargs = dict(
            codigo=codigo,
            tipo_operacao=TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            cliente=self.cliente,
        )
        if empresa is not None:
            kwargs['empresa'] = empresa
        kwargs.update(extra)
        return Expedicao.objects.create(**kwargs)

    def test_expedicao_sem_empresa_cai_na_nexus(self):
        exp = self._expedicao('EXP-20260105-0001')
        self.assertEqual(exp.empresa_id, self.nexus.pk)

    def test_lista_e_resumo_isolados_por_empresa(self):
        self._expedicao('EXP-20260105-0001', empresa=self.nexus)
        self._expedicao('EXP-20260105-0002', empresa=self.outra)

        resp = self.client.get(
            '/api/expedicoes/', HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(
            {item['codigo'] for item in resp.data['results']}, {'EXP-20260105-0002'},
        )
        self.assertEqual(resp.data['resumo']['total'], 1)

        resp = self.client.get('/api/expedicoes/', HTTP_X_EMPRESA_ID='todas')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(
            {item['codigo'] for item in resp.data['results']},
            {'EXP-20260105-0001', 'EXP-20260105-0002'},
        )
        self.assertEqual(resp.data['resumo']['total'], 2)

    def test_api_cria_na_empresa_ativa_e_herda_da_origem(self):
        payload = {
            'tipo_operacao': TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
            'cliente': self.cliente.pk,
        }
        resp = self.client.post(
            '/api/expedicoes/', payload, format='json',
            HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['empresa'], self.outra.pk)

        # Nasce de pedido de venda da outra empresa: herda dele, mesmo com
        # a empresa ativa sendo a Nexus.
        pedido = PedidoVenda.objects.create(
            numero='PV-20260105-0001',
            empresa_emitente=self.outra,
            cliente=self.cliente,
            data=date(2026, 1, 5),
        )
        resp = self.client.post(
            '/api/expedicoes/',
            {**payload, 'pedido_venda': pedido.pk},
            format='json',
            HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['empresa'], self.outra.pk)

    def test_detalhe_de_outra_empresa_nao_vaza_no_recorte(self):
        exp_outra = self._expedicao('EXP-20260105-0002', empresa=self.outra)
        resp = self.client.get(
            f'/api/expedicoes/{exp_outra.pk}/eventos/',
            HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 404)


class CadastrosEmpresaTests(MultiempresaComercialBaseTests):
    def test_vinculo_sem_empresa_so_aparece_sem_recorte(self):
        colaborador = Colaborador.objects.create(nome='Colaborador ME')
        Vinculo.objects.create(colaborador=colaborador, empresa=self.nexus)
        Vinculo.objects.create(colaborador=colaborador, empresa=self.outra)
        sem_empresa = Vinculo.objects.create(colaborador=colaborador, empresa=None)

        resp = self.client.get('/api/vinculos/', HTTP_X_EMPRESA_ID=str(self.nexus.pk))
        self.assertEqual(resp.status_code, 200, resp.data)
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertEqual({item['empresa'] for item in resultados}, {self.nexus.pk})

        resp = self.client.get('/api/vinculos/', HTTP_X_EMPRESA_ID='todas')
        self.assertEqual(resp.status_code, 200, resp.data)
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertIn(sem_empresa.pk, {item['id'] for item in resultados})
        self.assertEqual(len(resultados), 3)

    def test_empresas_do_restrito_sao_so_as_acessiveis(self):
        restrito = User.objects.create_user('me_restrito_emp', 're@test.com', 'x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=restrito, empresa=self.outra, papel='operador',
            modulos=['cadastros'],
        )
        self.client.force_authenticate(restrito)

        resp = self.client.get('/api/empresas/')
        self.assertEqual(resp.status_code, 200, resp.data)
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertEqual({item['id'] for item in resultados}, {self.outra.pk})

        resp = self.client.get(f'/api/empresas/{self.nexus.pk}/')
        self.assertEqual(resp.status_code, 404)


class TrocaEmpresaDocumentoTests(MultiempresaComercialBaseTests):
    """Trocar a empresa direto no documento, sem refazer (Bruno 2026-12-25)."""

    def _proposta(self, empresa):
        return Proposta.objects.create(
            cliente=self.cliente, empresa_emitente=empresa,
            data=date(2026, 1, 5), validade=date(2026, 1, 20),
            numero=f'P-{empresa.pk}', valor_total=Decimal('1000'),
        )

    def test_troca_empresa_proposta_com_historico(self):
        from apps.auditoria.models import RegistroAuditoria

        prop = self._proposta(self.nexus)
        r = self.client.patch(
            f'/api/propostas/{prop.pk}/',
            {'empresa_emitente_id': self.outra.pk}, format='json',
        )
        self.assertEqual(r.status_code, 200, r.content)
        prop.refresh_from_db()
        self.assertEqual(prop.empresa_emitente_id, self.outra.pk)
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                model_name='proposta', object_id=prop.pk, acao='TROCA_EMPRESA',
            ).exists()
        )

    def test_troca_empresa_pedido_compra(self):
        pc = self._pedido_compra('PC-TROCA-1', empresa=self.nexus)
        r = self.client.patch(
            f'/api/pedidos-compra/{pc.pk}/',
            {'empresa_id': self.outra.pk}, format='json',
        )
        self.assertEqual(r.status_code, 200, r.content)
        pc.refresh_from_db()
        self.assertEqual(pc.empresa_id, self.outra.pk)

    def test_troca_travada_apos_faturamento(self):
        from apps.comercial.models import FaturamentoPedidoVenda

        pv = PedidoVenda.objects.create(
            cliente=self.cliente, empresa_emitente=self.nexus,
            data=date(2026, 1, 5), numero='PV-TROCA-1',
            valor_total=Decimal('1000'),
        )
        FaturamentoPedidoVenda.objects.create(pedido=pv, status='GERADO_NFE')
        r = self.client.patch(
            f'/api/pedidos-venda/{pv.pk}/',
            {'empresa_emitente_id': self.outra.pk}, format='json',
        )
        self.assertEqual(r.status_code, 400, r.content)
        pv.refresh_from_db()
        self.assertEqual(pv.empresa_emitente_id, self.nexus.pk)

    def test_troca_respeita_rbac(self):
        restrito = User.objects.create_user('me_restrito', 'r@test.com', 'x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=restrito, empresa=self.nexus, papel='operador',
            modulos=['comercial'],
        )
        prop = self._proposta(self.nexus)
        client = APIClient()
        client.force_authenticate(restrito)
        r = client.patch(
            f'/api/propostas/{prop.pk}/',
            {'empresa_emitente_id': self.outra.pk}, format='json',
            HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(r.status_code, 400, r.content)
        prop.refresh_from_db()
        self.assertEqual(prop.empresa_emitente_id, self.nexus.pk)
