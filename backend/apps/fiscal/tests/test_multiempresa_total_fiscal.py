"""Multiempresa total — frente fiscal + corridas.

Isolamento por X-Empresa-Id nas ViewSets que faltavam escopo e default
Nexus das FKs novas (Corrida.empresa, EstoqueBarra.empresa).

Semantica coberta aqui: em NFeEntrada, ``empresa_emitente`` so e a
empresa operante na entrada propria (tpNF=0); a entrada normal de
fornecedor tem o campo nulo e pertence a Nexus (legado monoempresa) —
nao pode sumir da listagem da Nexus nem vazar para outra empresa.
"""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa, Fornecedor
from apps.corridas.models import Corrida
from apps.fiscal.models import (
    EstoqueBarra,
    ItemNFeEntradaConferencia,
    ItemNFeEntradaConferenciaEquivalencia,
    ItemNFeEntradaHistoricaImportada,
    NFeEntrada,
    NFeEntradaConferencia,
    NFeEntradaHistoricaImportada,
    NFeSaidaHistoricaImportada,
)
from apps.produtos.models import FamiliaProduto, Produto

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'  # ficticio, so neste teste


def _results(resp):
    data = resp.data
    if isinstance(data, list):
        return data
    return data.get('results', [])


class MultiempresaTotalFiscalTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            'me_total_fiscal', 'metf@test.com', 'x'
        )
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj=CNPJ_NEXUS,
        )
        self.outra = Empresa.objects.create(
            razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _get(self, url, empresa):
        return self.client.get(url, HTTP_X_EMPRESA_ID=str(empresa.pk))

    # -- NFeEntrada ---------------------------------------------------
    def test_nfe_entrada_isola_por_empresa_e_legado_e_nexus(self):
        # Entrada normal de fornecedor: empresa_emitente nulo (legado).
        NFeEntrada.objects.create(numero='ENT-NORMAL', data=date.today())
        # Entradas proprias: emitente = empresa operante.
        NFeEntrada.objects.create(
            numero='ENT-PROPRIA-NEXUS',
            data=date.today(),
            empresa_emitente=self.nexus,
            tipo_origem=NFeEntrada.TipoOrigem.ENTRADA_PROPRIA_EMITIDA,
        )
        NFeEntrada.objects.create(
            numero='ENT-PROPRIA-OUTRA',
            data=date.today(),
            empresa_emitente=self.outra,
            tipo_origem=NFeEntrada.TipoOrigem.ENTRADA_PROPRIA_EMITIDA,
        )

        resp = self._get('/api/nf-entradas/', self.nexus)
        self.assertEqual(resp.status_code, 200, resp.content)
        numeros = {item['numero'] for item in _results(resp)}
        self.assertIn('ENT-NORMAL', numeros)
        self.assertIn('ENT-PROPRIA-NEXUS', numeros)
        self.assertNotIn('ENT-PROPRIA-OUTRA', numeros)

        resp = self._get('/api/nf-entradas/', self.outra)
        self.assertEqual(resp.status_code, 200, resp.content)
        numeros = {item['numero'] for item in _results(resp)}
        self.assertEqual(numeros, {'ENT-PROPRIA-OUTRA'})

    # -- Historica de saida -------------------------------------------
    def test_nfe_saida_historica_isola_por_empresa_emitente(self):
        NFeSaidaHistoricaImportada.objects.create(
            chave_acesso='1' * 44,
            numero='HIST-NEXUS',
            dh_emissao=timezone.now(),
            empresa_emitente=self.nexus,
        )
        NFeSaidaHistoricaImportada.objects.create(
            chave_acesso='2' * 44,
            numero='HIST-OUTRA',
            dh_emissao=timezone.now(),
            empresa_emitente=self.outra,
        )

        resp = self._get('/api/nf-saidas-historicas-importadas/', self.outra)
        self.assertEqual(resp.status_code, 200, resp.content)
        numeros = {item['numero'] for item in _results(resp)}
        self.assertEqual(numeros, {'HIST-OUTRA'})

    # -- Corrida / EstoqueBarra: default Nexus + isolamento ------------
    def _produto_e_fornecedor(self):
        fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor ME', cnpj='11.222.333/0001-81'
        )
        familia = FamiliaProduto.objects.create(
            codigo_figura='FME',
            descricao_base='Familia ME',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        produto = Produto.objects.create(
            familia=familia,
            descricao='Produto ME',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='COD-ME-TOTAL',
            unidade='PC',
            ncm='84818099',
        )
        return produto, fornecedor

    def test_corrida_default_nexus_e_isolamento_na_lista(self):
        produto, fornecedor = self._produto_e_fornecedor()
        corrida_nexus = Corrida.objects.create(
            numero='HEAT-NEXUS',
            produto=produto,
            fornecedor=fornecedor,
            data_recebimento=date.today(),
        )
        # Sem empresa informada: default e a Nexus (legado monoempresa).
        self.assertEqual(corrida_nexus.empresa_id, self.nexus.pk)

        Corrida.objects.create(
            numero='HEAT-OUTRA',
            produto=produto,
            fornecedor=fornecedor,
            data_recebimento=date.today(),
            empresa=self.outra,
        )

        resp = self._get('/api/corridas/', self.nexus)
        self.assertEqual(resp.status_code, 200, resp.content)
        numeros = {item['numero'] for item in _results(resp)}
        self.assertEqual(numeros, {'HEAT-NEXUS'})

        resp = self._get('/api/corridas/', self.outra)
        self.assertEqual(resp.status_code, 200, resp.content)
        itens = _results(resp)
        self.assertEqual({item['numero'] for item in itens}, {'HEAT-OUTRA'})
        self.assertEqual(itens[0]['empresa_id'], self.outra.pk)

    def test_corrida_criada_pela_api_herda_empresa_ativa(self):
        produto, fornecedor = self._produto_e_fornecedor()
        resp = self.client.post(
            '/api/corridas/',
            {
                'numero': 'HEAT-API-OUTRA',
                'produto_id': produto.pk,
                'fornecedor_id': fornecedor.pk,
                'data_recebimento': date.today().isoformat(),
            },
            format='json',
            HTTP_X_EMPRESA_ID=str(self.outra.pk),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        corrida = Corrida.objects.get(numero='HEAT-API-OUTRA')
        self.assertEqual(corrida.empresa_id, self.outra.pk)

    def test_estoque_barra_default_nexus(self):
        produto, _fornecedor = self._produto_e_fornecedor()
        nf_hist = NFeEntradaHistoricaImportada.objects.create(
            chave_acesso='3' * 44,
            numero='ENT-HIST-ME',
            dh_emissao=timezone.now(),
            empresa_destinataria=self.outra,
        )
        conferencia = NFeEntradaConferencia.objects.create(
            nf_entrada_historica=nf_hist
        )
        item_xml = ItemNFeEntradaHistoricaImportada.objects.create(
            nf=nf_hist, n_item=1
        )
        item_conf = ItemNFeEntradaConferencia.objects.create(
            conferencia=conferencia,
            item_nfe_historico=item_xml,
            produto=produto,
        )
        equivalencia = ItemNFeEntradaConferenciaEquivalencia.objects.create(
            item_conferencia=item_conf
        )
        barra = EstoqueBarra.objects.create(
            produto=produto,
            item_conferencia=item_conf,
            equivalencia_entrada=equivalencia,
            codigo_interno_barra='BARRA-ME-TOTAL',
            quantidade_original=Decimal('6'),
            saldo=Decimal('6'),
        )
        # Criacao direta sem empresa: default Nexus. (Na aplicacao da
        # conferencia, a barra herda a destinataria da NF — ver
        # aplicacao_estoque_barra_conferencia.)
        self.assertEqual(barra.empresa_id, self.nexus.pk)
