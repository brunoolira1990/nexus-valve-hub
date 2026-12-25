"""Redesenho Fiscal Onda 2: painel, MDF-e, certificados, livros, CNPJ alfa."""

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.fiscal.cnpj_alfanumerico import (
    chave_acesso_valida,
    cnpj_da_chave,
    formatar_cnpj,
    validar_cnpj,
)
from apps.fiscal.models import Mdfe, NFeSaida
from apps.fiscal.nfe_integracao.nfe_chave_acesso import montar_chave_acesso_nfe

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.222.333/0001-81'


def _chave(modelo='58', cnpj='03999102000150', numero='1'):
    return montar_chave_acesso_nfe(
        cuf='35', aamm='2612', cnpj_emitente=cnpj, modelo=modelo,
        serie='1', nnf=numero, tp_emis='1', codigo_numerico='12345678',
    ).chave_44


class FiscalRedesenhoOnda2Tests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            'fiscal_redesenho', 'fr@test.com', 'x',
        )
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj=CNPJ_NEXUS, uf='SP',
            certificado_validade=timezone.localdate() + timedelta(days=10),
        )
        self.nexus.certificado_arquivo = 'certificados/teste.pfx'
        self.nexus.save(update_fields=['certificado_arquivo'])
        self.outra = Empresa.objects.create(
            razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA, uf='SP',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        hoje = timezone.localdate()
        cliente = Cliente.objects.create(razao_social='Cliente Fiscal', cnpj='11.222.333/0001-81', uf='SP')
        NFeSaida.objects.create(
            numero='1', cliente=cliente, data=hoje, valor_total=Decimal('1000'),
            empresa_emitente=self.nexus,
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
        )
        NFeSaida.objects.create(
            numero='2', cliente=cliente, data=hoje, valor_total=Decimal('500'),
            empresa_emitente=self.outra,
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
        )

    def _get(self, url, empresa=None):
        kwargs = {}
        if empresa is not None:
            kwargs['HTTP_X_EMPRESA_ID'] = str(empresa)
        return self.client.get(url, **kwargs)

    def test_painel_isola_empresa_e_consolida(self):
        resp = self._get('/api/fiscal/painel/', self.nexus.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['kpis']['nfe_saida_autorizadas'], 1)
        self.assertEqual(resp.data['kpis']['valor_saidas_autorizadas'], '1000.00')
        self.assertEqual(resp.data['kpis']['certificados_em_alerta'], 1)

        resp = self._get('/api/fiscal/painel/', 'todas')
        self.assertEqual(resp.data['kpis']['nfe_saida_autorizadas'], 2)
        codigos = [p['codigo'] for p in resp.data['pendencias']]
        self.assertIn('certificados', codigos)
        self.assertIn('apuracao', codigos)

    def test_certificados_digitais_resumo(self):
        resp = self._get('/api/fiscal/certificados-digitais/', 'todas')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['resumo']['total'], 2)
        self.assertEqual(resp.data['resumo']['vencendo_30d'], 1)
        self.assertEqual(resp.data['resumo']['sem_certificado'], 1)

    def test_mdfe_ciclo_encerrar_e_cancelar(self):
        chave = _chave()
        resp = self.client.post(
            '/api/fiscal/mdfe/',
            {
                'empresa': self.nexus.pk, 'numero': '1', 'serie': '1',
                'chave_acesso': chave, 'status': 'AUTORIZADO',
                'data_emissao': timezone.localdate().isoformat(),
                'uf_inicio': 'SP', 'uf_fim': 'RJ', 'placa_veiculo': 'ABC1D23',
                'valor_carga': '1000.00',
                'chaves_nfe_vinculadas': [_chave(modelo='55', numero='9')],
            },
            format='json', HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        mdfe_id = resp.data['id']

        resp = self._get('/api/fiscal/mdfe/resumo/', self.nexus.pk)
        self.assertEqual(resp.data['autorizados_abertos'], 1)
        resp = self._get('/api/fiscal/mdfe/', self.outra.pk)
        self.assertEqual(resp.data['count'] if 'count' in resp.data else len(resp.data), 0)

        resp = self.client.post(
            f'/api/fiscal/mdfe/{mdfe_id}/cancelar/', {'motivo': 'curto'},
            format='json', HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 400)

        resp = self.client.post(
            f'/api/fiscal/mdfe/{mdfe_id}/encerrar/', {},
            format='json', HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['status'], 'ENCERRADO')
        self.assertIsNotNone(resp.data['encerrado_em'])

    def test_mdfe_importar_xml_idempotente(self):
        chave = _chave(numero='7')
        chave_nfe = _chave(modelo='55', numero='11')
        xml = f"""<mdfeProc xmlns="http://www.portalfiscal.inf.br/mdfe">
          <MDFe><infMDFe Id="MDFe{chave}" versao="3.00">
            <ide><serie>1</serie><nMDF>7</nMDF><dhEmi>2026-12-20T10:00:00-03:00</dhEmi>
            <UFIni>SP</UFIni><UFFim>MG</UFFim></ide>
            <infDoc><infMunDescarga><infNFe><chNFe>{chave_nfe}</chNFe></infNFe>
            </infMunDescarga></infDoc>
            <prodPred><xProd>VALVULAS</xProd></prodPred>
            <tot><qCTe>0</qCTe><qNFe>1</qNFe><vCarga>2500.00</vCarga>
            <qCarga>800.000</qCarga></tot>
          </infMDFe></MDFe>
          <protMDFe><infProt><nProt>135260000000001</nProt></infProt></protMDFe>
        </mdfeProc>"""
        resp = self.client.post(
            '/api/fiscal/mdfe/importar-xml/', {'xml': xml},
            format='json', HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data['numero'], '7')
        self.assertEqual(resp.data['chaves_nfe_vinculadas'], [chave_nfe])
        resp = self.client.post(
            '/api/fiscal/mdfe/importar-xml/', {'xml': xml},
            format='json', HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['ja_existia'])
        self.assertEqual(Mdfe.objects.count(), 1)

    def test_livros_relatorios_resumo_e_csv(self):
        resp = self._get('/api/fiscal/livros-relatorios/', self.nexus.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['total_documentos'], 1)
        self.assertEqual(resp.data['resumo'][0]['tipo'], 'NF-e saída')

        resp = self.client.get(
            '/api/fiscal/livros-relatorios/?formato=csv',
            HTTP_X_EMPRESA_ID=str(self.nexus.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn('text/csv', resp['Content-Type'])
        self.assertIn('NF-e saída', resp.content.decode('utf-8-sig'))

    def test_cnpj_alfanumerico_chave_e_formatacao(self):
        # CNPJ com letras: DV oficial ASCII-48 (gerado pela regra da Receita).
        base = 'AB1234567890'
        from apps.cadastros.utils import validar_cnpj as validar

        def dv(parcial, pesos):
            total = sum((ord(c) - 48) * p for c, p in zip(parcial, pesos))
            resto = total % 11
            return '0' if resto < 2 else str(11 - resto)

        d1 = dv(base, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
        d2 = dv(base + d1, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
        cnpj_alfa = base + d1 + d2
        self.assertTrue(validar(cnpj_alfa))
        self.assertTrue(validar_cnpj(cnpj_alfa))
        self.assertEqual(formatar_cnpj(cnpj_alfa)[-2:], d1 + d2)

        chave = _chave(modelo='55', cnpj=cnpj_alfa, numero='3')
        self.assertEqual(len(chave), 44)
        self.assertIn('AB', chave)
        self.assertTrue(chave_acesso_valida(chave))
        self.assertEqual(cnpj_da_chave(chave), cnpj_alfa)
