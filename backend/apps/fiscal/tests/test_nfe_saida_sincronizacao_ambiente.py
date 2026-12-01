"""Testes de sincronização de ambiente fiscal (Empresa ↔ NF-e Saída), indicadores e DANFE NT 2026.010."""

from __future__ import annotations

import io
import re
import uuid
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.fiscal.models import ItemNFeSaida, NFeNumeracaoConfiguracao, NFeSaida
from apps.fiscal.nfe_emissao.ambiente_emissao_nfe import garantir_ambiente_emissao_nfe_saida
from apps.fiscal.nfe_emissao.numeracao_defaults import ensure_numeracao_padrao_nfe
from apps.fiscal.nfe_saida_conferencia import montar_conferencia_nfe_saida
from apps.fiscal.validacao_nfe_saida import validar_nfe_saida_para_emissao
from apps.produtos.models import FamiliaProduto, Produto


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'


def _pdf_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return '\n'.join(page.extract_text() or '' for page in reader.pages)


class NFeSaidaSincronizacaoAmbienteNT2026Tests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            f'u_amb_{uuid.uuid4().hex[:6]}',
            'u_amb@test.com',
            'x',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS AMBIENTE LTDA',
            cnpj=_cnpj(),
            ie='152451500118',
            uf='SP',
            cidade='SAO PAULO',
            logradouro='RUA TESTE',
            numero='100',
            bairro='CENTRO',
            cep='01001000',
            regime_tributario='LUCRO_PRESUMIDO',
            nfe_ambiente=Empresa.NfeAmbiente.HOMOLOGACAO,
        )
        ensure_numeracao_padrao_nfe(self.empresa)

        self.cliente = Cliente.objects.create(
            razao_social='CLIENTE INDUSTRIAL AMBIENTE LTDA',
            cnpj=_cnpj(),
            uf='SP',
            cidade='SAO PAULO',
            logradouro='AV PAULISTA',
            numero='200',
            bairro='BELA VISTA',
            cep='01310100',
        )

        suf = uuid.uuid4().hex[:6].upper()
        self.familia = FamiliaProduto.objects.create(
            codigo_figura=f'A{suf}',
            descricao_base='Valvula Ambiente',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        self.produto = Produto.objects.create(
            familia=self.familia,
            descricao='VALVULA ESFERA INOX 2 POL',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'VALV-AMB-{suf}',
            unidade='PC',
            ncm='84818099',
        )

    def _criar_rascunho(
        self,
        *,
        ambiente_emissao: str = NFeSaida.AmbienteEmissao.PRODUCAO,
        status: str = 'RASCUNHO',
        numero_nfe: str = '',
        chave_acesso: str = '',
        status_emissao_sefaz: str = '',
        status_conferencia: str = NFeSaida.StatusConferencia.COM_PENDENCIAS,
        indicadores_confirmados: bool = False,
        data_emissao: date | None = None,
    ) -> NFeSaida:
        nf = NFeSaida.objects.create(
            numero=f'RASCUNHO-AMB-{uuid.uuid4().hex[:6]}',
            cliente=self.cliente,
            empresa_emitente=self.empresa,
            data=data_emissao or date(2026, 12, 1),
            status=status,
            valor_total=Decimal('1000.00'),
            ambiente_emissao=ambiente_emissao,
            numero_nfe=numero_nfe,
            chave_acesso=chave_acesso,
            status_emissao_sefaz=status_emissao_sefaz,
            status_conferencia=status_conferencia,
            ind_final='1',
            ind_pres='1',
            indicadores_fiscais_confirmados=indicadores_confirmados,
        )
        ItemNFeSaida.objects.create(
            nf=nf,
            produto=self.produto,
            quantidade=Decimal('2.000'),
            valor=Decimal('500.00'),
            snapshot_produto={
                'produto_id': self.produto.pk,
                'codigo': self.produto.codigo_completo,
                'descricao': self.produto.descricao,
                'unidade': self.produto.unidade,
                'ncm': self.produto.ncm,
            },
            snapshot_comercial={
                'valor_unitario': '500.00',
                'desconto': '0.00',
                'valor_total': '1000.00',
            },
            snapshot_fiscal={
                'ncm': '84818099',
                'cfop': '5102',
                'cst_icms': '00',
                'base_icms': '1000.00',
                'aliquota_icms': '18.00',
                'valor_icms': '180.00',
                'cst_pis': '01',
                'base_pis': '1000.00',
                'aliquota_pis': '0.65',
                'valor_pis': '6.50',
                'cst_cofins': '01',
                'base_cofins': '1000.00',
                'aliquota_cofins': '3.00',
                'valor_cofins': '30.00',
                'reforma_tributaria': {
                    'cbs': {'vBC': '1000.00', 'pCBS': '0.90', 'vCBS': '9.00'},
                    'ibs_uf': {'vBC': '1000.00', 'pIBSUF': '0.10', 'vIBSUF': '1.00'},
                    'ibs_mun': {'vBC': '1000.00', 'pIBSMun': '0.00', 'vIBSMun': '0.00'},
                    'cst': '000',
                    'c_class_trib': '000001',
                },
            },
        )
        return nf

    @override_settings(NFE_PRODUCAO_HABILITADA=False)
    def test_01_conferencia_sincroniza_rascunho_preso_em_producao_para_homologacao(self):
        nf = self._criar_rascunho(ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO)
        nf.xml_preliminar = '<NFe><infNFe><ide><tpAmb>1</tpAmb></ide></infNFe></NFe>'
        nf.chave_acesso_preliminar = '35261203999102000150550010000004451000001060'
        nf.save(update_fields=['xml_preliminar', 'chave_acesso_preliminar'])

        conf = montar_conferencia_nfe_saida(nf, modo='completo', usuario=self.user)
        nf.refresh_from_db()

        self.assertEqual(nf.ambiente_emissao, NFeSaida.AmbienteEmissao.HOMOLOGACAO)
        self.assertEqual(nf.xml_preliminar, '')
        self.assertEqual(nf.chave_acesso_preliminar, '')
        self.assertEqual(conf['apresentacao']['ambiente_emissao'], 'homologacao')
        self.assertEqual(conf['emissao_sefaz']['ambiente_emissao'], 'homologacao')
        self.assertEqual(conf['nfe']['ambiente_emissao'], 'homologacao')
        self.assertIsNotNone(conf['emissao_sefaz'].get('numeracao_homologacao'))
        self.assertIsNone(conf['emissao_sefaz'].get('numeracao_producao'))

    def test_02_patch_empresa_propaga_ambiente_para_rascunhos_em_aberto_sem_alterar_numeradas(self):
        self.empresa.nfe_ambiente = Empresa.NfeAmbiente.PRODUCAO
        self.empresa.save(update_fields=['nfe_ambiente'])

        nf_rascunho = self._criar_rascunho(ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO)
        nf_numerada = self._criar_rascunho(
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
            numero_nfe='000000101',
            chave_acesso='35261203999102000150550010000001011000001011',
            status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.NUMERACAO_RESERVADA,
        )

        hom_antes = NFeNumeracaoConfiguracao.objects.get(
            empresa=self.empresa,
            ambiente='homologacao',
            tipo_operacao=NFeNumeracaoConfiguracao.TipoOperacao.SAIDA,
        ).proximo_numero
        prod_antes = NFeNumeracaoConfiguracao.objects.get(
            empresa=self.empresa,
            ambiente='producao',
            tipo_operacao=NFeNumeracaoConfiguracao.TipoOperacao.SAIDA,
        ).proximo_numero

        resp = self.client.patch(
            f'/api/empresas/{self.empresa.pk}/',
            {'nfe_ambiente': 'homologacao'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)

        nf_rascunho.refresh_from_db()
        nf_numerada.refresh_from_db()
        self.assertEqual(nf_rascunho.ambiente_emissao, NFeSaida.AmbienteEmissao.HOMOLOGACAO)
        self.assertEqual(nf_numerada.ambiente_emissao, NFeSaida.AmbienteEmissao.PRODUCAO)

        self.assertEqual(
            NFeNumeracaoConfiguracao.objects.get(
                empresa=self.empresa,
                ambiente='homologacao',
                tipo_operacao=NFeNumeracaoConfiguracao.TipoOperacao.SAIDA,
            ).proximo_numero,
            hom_antes,
        )
        self.assertEqual(
            NFeNumeracaoConfiguracao.objects.get(
                empresa=self.empresa,
                ambiente='producao',
                tipo_operacao=NFeNumeracaoConfiguracao.TipoOperacao.SAIDA,
            ).proximo_numero,
            prod_antes,
        )

    def test_03_sincronizacao_invalida_prontidao_quando_ambiente_muda(self):
        nf = self._criar_rascunho(
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
            status_conferencia=NFeSaida.StatusConferencia.PRONTA_PARA_EMISSAO,
            indicadores_confirmados=True,
        )
        garantir_ambiente_emissao_nfe_saida(nf)
        nf.refresh_from_db()
        self.assertEqual(nf.ambiente_emissao, NFeSaida.AmbienteEmissao.HOMOLOGACAO)
        self.assertEqual(nf.status_conferencia, NFeSaida.StatusConferencia.EM_CONFERENCIA)

    @override_settings(NFE_PRODUCAO_HABILITADA=False)
    def test_04_homologacao_confirmacao_indicadores_xml_e_danfe_nt2026(self):
        nf = self._criar_rascunho(
            ambiente_emissao=NFeSaida.AmbienteEmissao.PRODUCAO,
            indicadores_confirmados=False,
            data_emissao=date(2026, 12, 1),
        )

        val_antes = validar_nfe_saida_para_emissao(nf)
        codigos_antes = [
            it.get('codigo')
            for grupo in (val_antes.get('grupos') or {}).values()
            for it in grupo
            if it.get('tipo') == 'PENDENCIA'
        ]
        self.assertIn('INDICADORES_NAO_CONFIRMADOS', codigos_antes)

        resp_save = self.client.post(
            f'/api/nf-saidas/{nf.pk}/salvar-e-validar-conferencia/',
            {
                'ind_final': '1',
                'ind_pres': '1',
                'indicadores_fiscais_confirmados': True,
            },
            format='json',
        )
        self.assertEqual(resp_save.status_code, 200, resp_save.content)
        body = resp_save.json()
        self.assertEqual(body['conferencia']['apresentacao']['ambiente_emissao'], 'homologacao')
        self.assertTrue(body['conferencia']['indicadores_fiscais']['indicadores_fiscais_confirmados'])
        codigos_depois = [
            it.get('codigo')
            for grupo in (body['validacao'].get('grupos') or {}).values()
            for it in grupo
            if it.get('tipo') == 'PENDENCIA'
        ]
        self.assertNotIn('INDICADORES_NAO_CONFIRMADOS', codigos_depois)

        resp_xml = self.client.get(f'/api/nf-saidas/{nf.pk}/preview-xml-preliminar/')
        self.assertEqual(resp_xml.status_code, 200, resp_xml.content)
        xml_data = resp_xml.json()
        self.assertEqual(xml_data.get('tp_amb'), '2')
        self.assertRegex(xml_data.get('xml', ''), r'<[^>]*tpAmb>2</[^>]*tpAmb>')
        self.assertRegex(xml_data.get('xml', ''), r'<[^>]*dhEmi>2026-12-01T')

        resp_danfe = self.client.get(f'/api/nf-saidas/{nf.pk}/preview-danfe/')
        self.assertEqual(resp_danfe.status_code, 200, resp_danfe.content[:300])
        self.assertTrue(resp_danfe.content.startswith(b'%PDF'))
        txt = _pdf_text(resp_danfe.content)
        self.assertIn('DANFE DE CONFERÊNCIA', txt)
        self.assertIn('SEM VALOR FISCAL', txt)
        self.assertIn('CÓDIGO DO REGIME TRIBUTÁRIO', txt)
        self.assertIn('TIPO DE REGIME DE APURAÇÃO DO IBS E DA CBS', txt)
        self.assertIn('TOTAL DO IBS/CBS/IS', txt)
