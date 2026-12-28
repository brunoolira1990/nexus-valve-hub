"""Fase 2 do redesenho fiscal: trilha ponta a ponta + MDF-e↔expedição."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.expedicao.models import Expedicao
from apps.financeiro.models import TituloFinanceiro
from apps.fiscal.models import (
    CTeHistoricoImportado,
    Mdfe,
    NFeDestinadaManifestacao,
    NFeEntradaConferencia,
    NFeEntradaHistoricaImportada,
    NFeSaida,
)

CHAVE_NFE = '3' * 44
CHAVE_CTE = '4' * 44


class TrilhaFiscalFase2Tests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            'trilha_fiscal', 'tf@test.com', 'x',
        )
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50', uf='SP',
        )
        self.outra = Empresa.objects.create(
            razao_social='Outra Empresa ME', cnpj='11.222.333/0001-81', uf='SP',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        agora = timezone.now()

        self.entrada = NFeEntradaHistoricaImportada.objects.create(
            chave_acesso=CHAVE_NFE, numero='123', serie='1',
            dh_emissao=agora, valor_total_nf=Decimal('1000'),
            empresa_destinataria=self.empresa, xml_conteudo='<nfe/>',
        )
        self.conferencia = NFeEntradaConferencia.objects.create(
            nf_entrada_historica=self.entrada, status='CONFERIDA',
            estoque_aplicado_em=agora,
        )
        NFeDestinadaManifestacao.objects.create(
            empresa=self.empresa, chave_acesso=CHAVE_NFE,
            cnpj_destinatario='03999102000150',
            status_manifestacao='CONFIRMADA', status_xml='BAIXADO',
            manifestado_em=agora, xml_baixado_em=agora,
        )
        self.titulo_pagar = TituloFinanceiro.objects.create(
            empresa=self.empresa, tipo='PAGAR', numero='CP-1',
            origem_tipo='NFE_ENTRADA', origem_id=self.entrada.pk,
            data_emissao=date.today(), data_vencimento=date.today(),
            valor_original=Decimal('1000'), valor_aberto=Decimal('1000'),
        )
        self.cte = CTeHistoricoImportado.objects.create(
            chave_acesso=CHAVE_CTE, numero='55', serie='1',
            dh_emissao=agora, valor_total_servico=Decimal('200'),
            empresa_tomadora=self.empresa, xml_conteudo='<cte/>',
            chaves_nfe_vinculadas=[CHAVE_NFE],
            status_conferencia='CONFERIDO', conferido_em=agora,
        )
        cliente = Cliente.objects.create(
            razao_social='Cliente Trilha', cnpj='11.222.333/0001-81', uf='SP',
        )
        self.saida = NFeSaida.objects.create(
            numero='9', numero_nfe='9', cliente=cliente, data=date.today(),
            valor_total=Decimal('1500'), empresa_emitente=self.empresa,
            chave_acesso=CHAVE_NFE,
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
        )
        self.expedicao = Expedicao.objects.create(
            codigo='EXP-TRILHA1', empresa=self.empresa,
            tipo_operacao='ESTOQUE_PROPRIO', cliente=cliente,
            nfe_saida=self.saida, motorista_nome='Motorista Teste',
            placa_veiculo='ABC1D23',
        )
        self.titulo_receber = TituloFinanceiro.objects.create(
            empresa=self.empresa, tipo='RECEBER', numero='CR-1',
            origem_tipo='NFE_SAIDA', origem_id=self.saida.pk,
            data_emissao=date.today(), data_vencimento=date.today(),
            valor_original=Decimal('1500'), valor_aberto=Decimal('1500'),
        )
        self.mdfe = Mdfe.objects.create(
            empresa=self.empresa, numero='7', serie='1',
            status='AUTORIZADO', motorista_nome='Motorista Teste',
            chaves_nfe_vinculadas=[CHAVE_NFE],
            chaves_cte_vinculadas=[CHAVE_CTE],
            expedicao=self.expedicao,
        )

    def _trilha(self, tipo, pk, empresa=None):
        return self.client.get(
            f'/api/fiscal/trilha/?tipo={tipo}&id={pk}',
            HTTP_X_EMPRESA_ID=str(empresa or self.empresa.pk),
        )

    def test_trilha_entrada_completa_e_cte_clicavel(self):
        resp = self._trilha('entrada', self.entrada.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        rotulos = [e['rotulo'] for e in resp.data['etapas']]
        self.assertEqual(
            rotulos,
            ['Chegou', 'Manifestado', 'XML baixado', 'Conferido',
             'Estoque', 'Contas a pagar'],
        )
        self.assertTrue(all(e['estado'] == 'feito' for e in resp.data['etapas']))
        rotas = [v['rota'] for v in resp.data['vinculos']]
        self.assertIn(
            f'/financeiro/contas-pagar?titulo={self.titulo_pagar.pk}', rotas,
        )
        self.assertIn(f'/cte-historico-importado?id={self.cte.pk}', rotas)

    def test_trilha_cte_abre_nota_vinculada(self):
        resp = self._trilha('cte', self.cte.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        rotas = [v['rota'] for v in resp.data['vinculos']]
        self.assertIn(f'/nfe-entrada/{self.entrada.pk}/conferencia', rotas)
        estados = {e['chave']: e['estado'] for e in resp.data['etapas']}
        self.assertEqual(estados['conferido'], 'feito')
        self.assertEqual(estados['manifestado'], 'atual')
        self.assertEqual(estados['estoque'], 'pendente')
        self.assertEqual(estados['contas_pagar'], 'pendente')

    def test_trilha_saida_pedido_nota_expedicao_receber(self):
        resp = self._trilha('saida', self.saida.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        rotulos = [e['rotulo'] for e in resp.data['etapas']]
        self.assertEqual(
            rotulos, ['Pedido', 'Nota', 'Expedição', 'Contas a receber'],
        )
        rotas = [v['rota'] for v in resp.data['vinculos']]
        self.assertIn(f'/expedicao/{self.expedicao.pk}', rotas)
        self.assertIn(
            f'/financeiro/contas-receber?titulo={self.titulo_receber.pk}',
            rotas,
        )
        self.assertIn(f'/cte-historico-importado?id={self.cte.pk}', rotas)
        self.assertIn(f'/fiscal/mdfe/{self.mdfe.pk}', rotas)

    def test_trilha_mdfe_ligada_expedicao_e_motorista(self):
        resp = self._trilha('mdfe', self.mdfe.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        rotas = [v['rota'] for v in resp.data['vinculos']]
        self.assertIn(f'/expedicao/{self.expedicao.pk}', rotas)
        self.assertIn('/expedicao?motorista=Motorista Teste', rotas)
        self.assertIn(f'/cte-historico-importado?id={self.cte.pk}', rotas)

    def test_trilha_respeita_escopo_empresa(self):
        resp = self._trilha('saida', self.saida.pk, empresa=self.outra.pk)
        self.assertEqual(resp.status_code, 404)
        resp = self._trilha('mdfe', self.mdfe.pk, empresa=self.outra.pk)
        self.assertEqual(resp.status_code, 404)

    def test_mdfe_vinculo_expedicao_no_serializer_e_filtro(self):
        resp = self.client.get(
            f'/api/fiscal/mdfe/{self.mdfe.pk}/',
            HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['expedicao'], self.expedicao.pk)
        self.assertEqual(
            resp.data['expedicao_resumo']['codigo'], 'EXP-TRILHA1',
        )
        resp = self.client.get(
            f'/api/fiscal/mdfe/?expedicao={self.expedicao.pk}',
            HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertEqual(len(resultados), 1)

    def test_mdfe_recusa_expedicao_de_outra_empresa(self):
        expedicao_outra = Expedicao.objects.create(
            codigo='EXP-OUTRA1', empresa=self.outra,
            tipo_operacao='ESTOQUE_PROPRIO',
        )
        resp = self.client.patch(
            f'/api/fiscal/mdfe/{self.mdfe.pk}/',
            {'expedicao': expedicao_outra.pk}, format='json',
            HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        self.assertEqual(resp.status_code, 400, resp.content)
