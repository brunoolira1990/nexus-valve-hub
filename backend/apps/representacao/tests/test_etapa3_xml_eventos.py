"""Testes automatizados da Etapa 3 — Custódia imutável de XML, vínculos parciais e 3 domínios de eventos."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import hashlib

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.fiscal.models import (
    NFeDestinadaManifestacao,
    NFeEntrada,
    NFeEntradaHistoricaImportada,
    NFeSaida,
    NFeSaidaHistoricaImportada,
)
from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    EventoFinanceiroOperacaoRepresentacao,
    EventoFiscalDocumentoTerceiro,
    FilialRepresentadaAutorizada,
    LogImportacaoXmlRepresentacao,
    PedidoRepresentacao,
    VinculoFaturamentoHistorico,
    VinculoFaturamentoRepresentacao,
)
from apps.representacao.services.pedido_service import (
    confirmar_pedido_representacao,
    criar_pedido_representacao,
    enviar_pedido_representacao,
)

User = get_user_model()

CNPJ_EMPRESA = '11222333000181'
CNPJ_REPRESENTADA = '04252011000110'
CNPJ_FILIAL_AUTORIZADA = '04252011000292'
CNPJ_CLIENTE_FINAL = '40688134000161'
CNPJ_TERCEIRO_DIVERGENTE = '60701190000104'


def _montar_xml_nfe(
    *,
    chave: str,
    numero: str = '1001',
    serie: str = '1',
    emit_cnpj: str = CNPJ_REPRESENTADA,
    emit_nome: str = 'Fabricante Representada Teste LTDA',
    dest_cnpj: str = CNPJ_CLIENTE_FINAL,
    dest_nome: str = 'Industria Compradora Final LTDA',
    fin_nfe: str = '1',
    tp_nf: str = '1',
    ref_nfe: str = '',
    v_prod: str = '1000.00',
    v_ipi: str = '50.00',
    v_nf: str = '1050.00',
    q_com: str = '10.0000',
    v_un: str = '100.0000',
    x_ped: str = '',
    duplicatas: list[tuple[str, str, str]] | None = None,
    comentario_original: str = '<!-- preservacao-byte-a-byte -->',
) -> bytes:
    ref_xml = f'<NFref><refNFe>{ref_nfe}</refNFe></NFref>' if ref_nfe else ''
    xped_xml = f'<xPed>{x_ped}</xPed>' if x_ped else ''
    cobr_xml = ''
    if duplicatas:
        dups = ''.join(
            f'<dup><nDup>{n}</nDup><dVenc>{d}</dVenc><vDup>{v}</vDup></dup>'
            for n, d, v in duplicatas
        )
        cobr_xml = f'<cobr>{dups}</cobr>'

    xml_str = f'''<?xml version="1.0" encoding="UTF-8"?>
{comentario_original}
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
  <NFe>
    <infNFe Id="NFe{chave}" versao="4.00">
      <ide>
        <cUF>35</cUF>
        <natOp>VENDA DE MERCADORIA</natOp>
        <mod>55</mod>
        <serie>{serie}</serie>
        <nNF>{numero}</nNF>
        <dhEmi>2026-08-10T14:30:00-03:00</dhEmi>
        <tpNF>{tp_nf}</tpNF>
        <finNFe>{fin_nfe}</finNFe>
        {ref_xml}
      </ide>
      <emit>
        <CNPJ>{emit_cnpj}</CNPJ>
        <xNome>{emit_nome}</xNome>
      </emit>
      <dest>
        <CNPJ>{dest_cnpj}</CNPJ>
        <xNome>{dest_nome}</xNome>
      </dest>
      <det nItem="1">
        <prod>
          <cProd>VALV-001</cProd>
          <xProd>Valvula Esfera Industrial 2 Pol</xProd>
          <NCM>84818095</NCM>
          <CFOP>5101</CFOP>
          <uCom>UN</uCom>
          <qCom>{q_com}</qCom>
          <vUnCom>{v_un}</vUnCom>
          <vProd>{v_prod}</vProd>
          {xped_xml}
        </prod>
        <imposto>
          <ICMS>
            <ICMS00>
              <orig>0</orig>
              <CST>00</CST>
              <vBC>{v_prod}</vBC>
              <pICMS>18.00</pICMS>
              <vICMS>180.00</vICMS>
            </ICMS00>
          </ICMS>
          <IPI>
            <IPITrib>
              <CST>50</CST>
              <vBC>{v_prod}</vBC>
              <pIPI>5.00</pIPI>
              <vIPI>{v_ipi}</vIPI>
            </IPITrib>
          </IPI>
        </imposto>
      </det>
      <total>
        <ICMSTot>
          <vBC>{v_prod}</vBC>
          <vICMS>180.00</vICMS>
          <vST>0.00</vST>
          <vProd>{v_prod}</vProd>
          <vFrete>0.00</vFrete>
          <vSeg>0.00</vSeg>
          <vDesc>0.00</vDesc>
          <vIPI>{v_ipi}</vIPI>
          <vPIS>16.50</vPIS>
          <vCOFINS>76.00</vCOFINS>
          <vOutro>0.00</vOutro>
          <vNF>{v_nf}</vNF>
        </ICMSTot>
      </total>
      {cobr_xml}
    </infNFe>
  </NFe>
  <protNFe versao="4.00">
    <infProt>
      <chNFe>{chave}</chNFe>
      <nProt>135260000123456</nProt>
      <cStat>100</cStat>
      <xMotivo>Autorizado o uso da NF-e</xMotivo>
    </infProt>
  </protNFe>
</nfeProc>'''
    return xml_str.encode('utf-8')


def _montar_xml_evento(
    *,
    chave: str,
    tp_evento: str = '110111',
    seq: int = 1,
    desc_evento: str = 'Cancelamento',
    x_just: str = 'Erro no faturamento solicitado pelo cliente',
    x_correcao: str = '',
    protocolo: str = '135260000999888',
) -> bytes:
    det_extra = (
        f'<xCorrecao>{x_correcao}</xCorrecao>'
        if x_correcao
        else f'<xJust>{x_just}</xJust>'
    )
    xml_str = f'''<?xml version="1.0" encoding="UTF-8"?>
<procEventoNFe xmlns="http://www.portalfiscal.inf.br/nfe" versao="1.00">
  <evento versao="1.00">
    <infEvento Id="ID{tp_evento}{chave}{seq:02d}">
      <chNFe>{chave}</chNFe>
      <dhEvento>2026-08-11T10:15:00-03:00</dhEvento>
      <tpEvento>{tp_evento}</tpEvento>
      <nSeqEvento>{seq}</nSeqEvento>
      <detEvento versao="1.00">
        <descEvento>{desc_evento}</descEvento>
        {det_extra}
      </detEvento>
    </infEvento>
  </evento>
  <retEvento versao="1.00">
    <infEvento>
      <cStat>135</cStat>
      <xMotivo>Evento registrado e vinculado a NF-e</xMotivo>
      <chNFe>{chave}</chNFe>
      <tpEvento>{tp_evento}</tpEvento>
      <nSeqEvento>{seq}</nSeqEvento>
      <nProt>{protocolo}</nProt>
    </infEvento>
  </retEvento>
</procEventoNFe>'''
    return xml_str.encode('utf-8')


class Etapa3XmlVinculosEventosTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin_etapa3', password='123', is_superuser=True
        )
        self.user_importador = User.objects.create_user(username='importador_xml', password='123')
        self.user_auditor_xml = User.objects.create_user(username='auditor_xml', password='123')
        self.user_sem_perm = User.objects.create_user(username='sem_perm_etapa3', password='123')

        def _perm(codename: str) -> Permission:
            return Permission.objects.get(
                content_type__app_label='representacao', codename=codename
            )

        self.user_importador.user_permissions.add(
            _perm('importar_xml_terceiros'),
            _perm('gerenciar_vinculos_faturamento'),
            _perm('registrar_eventos_comerciais'),
            _perm('registrar_eventos_financeiros'),
        )
        self.user_auditor_xml.user_permissions.add(
            _perm('acessar_xml_original'),
            _perm('autorizar_excecao_xml'),
            _perm('aprovar_eventos_comerciais'),
        )

        self.empresa = Empresa.objects.create(
            razao_social='Nexus Prestadora Representacao LTDA',
            cnpj=CNPJ_EMPRESA,
            uf='SP',
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='Fabricante Representada Teste LTDA',
            cnpj=CNPJ_REPRESENTADA,
            cidade='Campinas',
            uf='SP',
        )
        self.filial = FilialRepresentadaAutorizada.objects.create(
            representada=self.representada,
            identificacao='Unidade Fabril Filial 02',
            razao_social='Fabricante Representada Teste Filial LTDA',
            cnpj=CNPJ_FILIAL_AUTORIZADA,
            uf='MG',
            ativo=True,
        )
        self.cliente = Cliente.objects.create(
            razao_social='Industria Compradora Final LTDA',
            cnpj=CNPJ_CLIENTE_FINAL,
            cidade='São Paulo',
            uf='SP',
        )

        self.pedido1 = self._criar_pedido_confirmado(valor_unit=Decimal('100.0000'), qtd=Decimal('10'))
        self.pedido2 = self._criar_pedido_confirmado(valor_unit=Decimal('100.0000'), qtd=Decimal('10'))

    def _criar_pedido_confirmado(self, *, valor_unit: Decimal, qtd: Decimal) -> PedidoRepresentacao:
        ped = criar_pedido_representacao(
            dados_pedido={
                'empresa_id': self.empresa.pk,
                'representada_id': self.representada.pk,
                'cliente_id': self.cliente.pk,
                'data_emissao': date(2026, 8, 1),
            },
            itens_payload=[
                {
                    'descricao': 'Valvula Esfera Industrial 2 Pol',
                    'ncm': '84818095',
                    'unidade': 'UN',
                    'quantidade': qtd,
                    'valor_unitario': valor_unit,
                }
            ],
            usuario=self.admin,
        )
        enviar_pedido_representacao(pedido=ped, usuario=self.admin)
        confirmar_pedido_representacao(pedido=ped, usuario=self.admin)
        ped.refresh_from_db()
        return ped

    def _assert_zero_efeito_fiscal_legado(self):
        self.assertEqual(NFeSaida.objects.count(), 0)
        self.assertEqual(NFeEntrada.objects.count(), 0)
        self.assertEqual(NFeSaidaHistoricaImportada.objects.count(), 0)
        self.assertEqual(NFeEntradaHistoricaImportada.objects.count(), 0)
        self.assertEqual(NFeDestinadaManifestacao.objects.count(), 0)

    def test_custodia_imutavel_sha256_download_auditado_e_permissoes(self):
        chave = '35260804252011000110550010000010011000010011'
        raw_xml = _montar_xml_nfe(
            chave=chave,
            numero='1001',
            comentario_original='<!-- espaco   preservado   integralmente -->',
        )
        expected_sha = hashlib.sha256(raw_xml).hexdigest()

        self.client.force_authenticate(user=self.user_importador)
        upload = SimpleUploadedFile('nfe_1001.xml', raw_xml, content_type='application/xml')
        resp = self.client.post(
            '/api/representacao/documentos-terceiros/importar-xml/',
            {'empresa': self.empresa.pk, 'arquivos': upload},
            format='multipart',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertEqual(resp.data['lote']['importados'], 1)
        doc_id = resp.data['resultados'][0]['documento_id']

        doc = DocumentoFiscalTerceiro.objects.get(pk=doc_id)
        self.assertEqual(doc.status_validacao_operacional, 'VALIDO')
        self.assertEqual(doc.representada_id, self.representada.pk)
        self.assertEqual(doc.cliente_id, self.cliente.pk)
        self.assertEqual(doc.arquivo_xml.sha256, expected_sha)
        self.assertEqual(doc.arquivo_xml.raw_bytes(), raw_xml)

        # Imutabilidade: não permite sobrescrita nem exclusão física
        arq = doc.arquivo_xml
        with self.assertRaises(DjangoValidationError):
            arq.nome_arquivo_original = 'alterado.xml'
            arq.save()
        with self.assertRaises(DjangoValidationError):
            arq.delete()
        with self.assertRaises(DjangoValidationError):
            ArquivoXmlRepresentacao.objects.filter(pk=arq.pk).update(nome_arquivo_original='x.xml')
        with self.assertRaises(DjangoValidationError):
            ArquivoXmlRepresentacao.objects.filter(pk=arq.pk).delete()

        # Importador SEM acessar_xml_original recebe 403 no download
        resp_forbidden = self.client.get(
            f'/api/representacao/documentos-terceiros/{doc_id}/download-xml/'
        )
        self.assertEqual(resp_forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Auditor COM acessar_xml_original baixa bytes exatos e gera RegistroAuditoria(acao='download_xml')
        self.client.force_authenticate(user=self.user_auditor_xml)
        resp_dl = self.client.get(
            f'/api/representacao/documentos-terceiros/{doc_id}/download-xml/?motivo=Conferencia'
        )
        self.assertEqual(resp_dl.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_dl.content, raw_xml)
        self.assertEqual(resp_dl['X-Content-SHA256'], expected_sha)

        aud_dl = RegistroAuditoria.objects.filter(
            app_label='representacao',
            model_name='documentofiscalterceiro',
            object_id=doc_id,
            acao='download_xml',
        )
        self.assertEqual(aud_dl.count(), 1)

        # Idempotência na reimportação do mesmo XML
        self.client.force_authenticate(user=self.user_importador)
        upload_dup = SimpleUploadedFile('nfe_1001_copia.xml', raw_xml, content_type='application/xml')
        resp_dup = self.client.post(
            '/api/representacao/documentos-terceiros/importar-xml/',
            {'empresa': self.empresa.pk, 'arquivos': upload_dup},
            format='multipart',
        )
        self.assertEqual(resp_dup.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_dup.data['lote']['duplicados'], 1)
        self.assertEqual(DocumentoFiscalTerceiro.objects.count(), 1)
        self.assertTrue(
            LogImportacaoXmlRepresentacao.objects.filter(
                resultado=LogImportacaoXmlRepresentacao.Resultado.DUPLICADO_IGNORADO
            ).exists()
        )
        self._assert_zero_efeito_fiscal_legado()

    def test_validacao_contextual_filial_autorizada_e_excecao_auditada(self):
        # 1) Emissão por FilialRepresentadaAutorizada é aceita como VALIDO automaticamente
        chave_filial = '35260804252011000292550010000010021000010022'
        xml_filial = _montar_xml_nfe(
            chave=chave_filial,
            numero='1002',
            emit_cnpj=CNPJ_FILIAL_AUTORIZADA,
            emit_nome='Fabricante Representada Teste Filial LTDA',
        )
        self.client.force_authenticate(user=self.user_importador)
        resp_fil = self.client.post(
            '/api/representacao/documentos-terceiros/importar-xml/',
            {
                'empresa': self.empresa.pk,
                'arquivos': SimpleUploadedFile('filial.xml', xml_filial, content_type='application/xml'),
            },
            format='multipart',
        )
        self.assertEqual(resp_fil.status_code, status.HTTP_201_CREATED)
        doc_fil = DocumentoFiscalTerceiro.objects.get(pk=resp_fil.data['resultados'][0]['documento_id'])
        self.assertEqual(doc_fil.status_validacao_operacional, 'VALIDO')
        self.assertEqual(doc_fil.representada_id, self.representada.pk)
        self.assertEqual(
            doc_fil.validacoes_json['origem_match_representada'], 'FILIAL_AUTORIZADA'
        )

        # 2) Emitente divergente -> PENDENTE_AUTORIZACAO_EXCECAO (sem bloqueio cego da custódia)
        chave_div = '35260860701190000104550010000010031000010033'
        xml_div = _montar_xml_nfe(
            chave=chave_div,
            numero='1003',
            emit_cnpj=CNPJ_TERCEIRO_DIVERGENTE,
            emit_nome='Parceiro Industrial Terceiro LTDA',
        )
        resp_div = self.client.post(
            '/api/representacao/documentos-terceiros/importar-xml/',
            {
                'empresa': self.empresa.pk,
                'arquivos': SimpleUploadedFile('div.xml', xml_div, content_type='application/xml'),
            },
            format='multipart',
        )
        self.assertEqual(resp_div.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_div.data['lote']['pendentes_excecao'], 1)
        doc_div_id = resp_div.data['resultados'][0]['documento_id']

        # Não pode vincular antes de autorizar exceção
        resp_vinc_bloq = self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_div_id}/vincular-pedidos/',
            {'itens': [{'pedido': self.pedido1.pk, 'valor_vinculado': '500.00'}]},
            format='json',
        )
        self.assertEqual(resp_vinc_bloq.status_code, status.HTTP_400_BAD_REQUEST)

        # Usuário sem autorizar_excecao_xml recebe 403
        resp_exc_403 = self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_div_id}/autorizar-excecao/',
            {'categoria_excecao': 'INDUSTRIALIZACAO_TERCEIRO', 'justificativa': 'Autorizado pela representada'},
            format='json',
        )
        self.assertEqual(resp_exc_403.status_code, status.HTTP_403_FORBIDDEN)

        # Usuário com autorizar_excecao_xml sem justificativa recebe 400
        self.client.force_authenticate(user=self.user_auditor_xml)
        resp_exc_400 = self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_div_id}/autorizar-excecao/',
            {'categoria_excecao': 'INDUSTRIALIZACAO_TERCEIRO', 'justificativa': ''},
            format='json',
        )
        self.assertEqual(resp_exc_400.status_code, status.HTTP_400_BAD_REQUEST)

        # Autorização com justificativa libera o documento e cria EventoComercialRepresentacao
        resp_exc_ok = self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_div_id}/autorizar-excecao/',
            {
                'categoria_excecao': 'INDUSTRIALIZACAO_TERCEIRO',
                'justificativa': 'Faturamento direto por unidade parceira conforme email formal da representada.',
                'representada': self.representada.pk,
            },
            format='json',
        )
        self.assertEqual(resp_exc_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_exc_ok.data['status_validacao_operacional'], 'EXCECAO_AUTORIZADA')
        self.assertTrue(
            EventoComercialRepresentacao.objects.filter(
                documento_id=doc_div_id,
                tipo_evento_comercial=EventoComercialRepresentacao.TipoEventoComercial.AUTORIZACAO_EXCECAO_XML,
            ).exists()
        )
        self._assert_zero_efeito_fiscal_legado()

    def test_vinculos_parciais_nm_saldos_e_historico_correcao(self):
        # 2 XMLs parciais atendendo o Pedido 1 (total estimado R$ 1.000,00) + 1 XML dividido entre Pedido 1 e Pedido 2
        chave_a = '35260804252011000110550010000020011000020011'
        chave_b = '35260804252011000110550010000020021000020022'
        xml_a = _montar_xml_nfe(chave=chave_a, numero='2001', v_prod='400.00', v_ipi='0.00', v_nf='400.00', q_com='4.0000')
        xml_b = _montar_xml_nfe(chave=chave_b, numero='2002', v_prod='900.00', v_ipi='0.00', v_nf='900.00', q_com='9.0000')

        self.client.force_authenticate(user=self.user_importador)
        resp_imp = self.client.post(
            '/api/representacao/documentos-terceiros/importar-xml/',
            {
                'empresa': self.empresa.pk,
                'arquivos': [
                    SimpleUploadedFile('nf2001.xml', xml_a, content_type='application/xml'),
                    SimpleUploadedFile('nf2002.xml', xml_b, content_type='application/xml'),
                ],
            },
            format='multipart',
        )
        self.assertEqual(resp_imp.status_code, status.HTTP_201_CREATED)
        doc_a_id = resp_imp.data['resultados'][0]['documento_id']
        doc_b_id = resp_imp.data['resultados'][1]['documento_id']

        item_p1 = self.pedido1.itens.first()
        item_p2 = self.pedido2.itens.first()

        # Vínculo 1: NF 2001 -> Pedido 1 (R$ 400,00 / 4 UN) => Pedido 1 PARCIALMENTE_FATURADO
        r1 = self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_a_id}/vincular-pedidos/',
            {
                'itens': [
                    {
                        'pedido': self.pedido1.pk,
                        'item_pedido': item_p1.pk,
                        'quantidade_vinculada': '4.0000',
                        'valor_vinculado': '400.00',
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED, r1.data)
        self.pedido1.refresh_from_db()
        item_p1.refresh_from_db()
        self.assertEqual(self.pedido1.status, PedidoRepresentacao.Status.PARCIALMENTE_FATURADO)
        self.assertEqual(self.pedido1.valor_faturado_acumulado, Decimal('400.00'))
        self.assertEqual(item_p1.quantidade_faturada, Decimal('4.0000'))

        # Vínculo 2 (N:M): NF 2002 (R$ 900) dividida entre Pedido 1 (R$ 600 / 6 UN) e Pedido 2 (R$ 300 / 3 UN)
        r2 = self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_b_id}/vincular-pedidos/',
            {
                'itens': [
                    {
                        'pedido': self.pedido1.pk,
                        'item_pedido': item_p1.pk,
                        'quantidade_vinculada': '6.0000',
                        'valor_vinculado': '600.00',
                    },
                    {
                        'pedido': self.pedido2.pk,
                        'item_pedido': item_p2.pk,
                        'quantidade_vinculada': '3.0000',
                        'valor_vinculado': '300.00',
                    },
                ]
            },
            format='json',
        )
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED, r2.data)
        self.pedido1.refresh_from_db()
        self.pedido2.refresh_from_db()
        self.assertEqual(self.pedido1.status, PedidoRepresentacao.Status.FATURADO)
        self.assertEqual(self.pedido1.valor_faturado_acumulado, Decimal('1000.00'))
        self.assertEqual(self.pedido2.status, PedidoRepresentacao.Status.PARCIALMENTE_FATURADO)
        self.assertEqual(self.pedido2.valor_faturado_acumulado, Decimal('300.00'))

        # Correção auditada de vínculos na NF 2002: transferir tudo para Pedido 2 (R$ 900)
        r_corr = self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_b_id}/corrigir-vinculos/',
            {
                'motivo': 'Rateio corrigido conforme espelho oficial da representada.',
                'itens': [
                    {
                        'pedido': self.pedido2.pk,
                        'item_pedido': item_p2.pk,
                        'quantidade_vinculada': '9.0000',
                        'valor_vinculado': '900.00',
                    }
                ],
            },
            format='json',
        )
        self.assertEqual(r_corr.status_code, status.HTTP_200_OK, r_corr.data)
        self.pedido1.refresh_from_db()
        self.pedido2.refresh_from_db()
        self.assertEqual(self.pedido1.status, PedidoRepresentacao.Status.PARCIALMENTE_FATURADO)
        self.assertEqual(self.pedido1.valor_faturado_acumulado, Decimal('400.00'))
        self.assertEqual(self.pedido2.valor_faturado_acumulado, Decimal('900.00'))

        # Histórico append-only preservado + EventoComercial(CORRECAO_VINCULO) criado
        self.assertTrue(
            VinculoFaturamentoHistorico.objects.filter(
                documento_id=doc_b_id,
                acao=VinculoFaturamentoHistorico.Acao.CORRECAO,
            ).exists()
        )
        self.assertEqual(
            VinculoFaturamentoRepresentacao.objects.filter(documento_id=doc_b_id, ativo=False).count(),
            2,
        )
        self.assertTrue(
            EventoComercialRepresentacao.objects.filter(
                documento_id=doc_b_id,
                tipo_evento_comercial=EventoComercialRepresentacao.TipoEventoComercial.CORRECAO_VINCULO,
            ).exists()
        )
        self._assert_zero_efeito_fiscal_legado()

    def test_tres_dominios_de_eventos_separados_fiscal_comercial_financeiro(self):
        chave_orig = '35260804252011000110550010000030011000030011'
        xml_orig = _montar_xml_nfe(
            chave=chave_orig,
            numero='3001',
            v_prod='1000.00',
            v_ipi='0.00',
            v_nf='1000.00',
            duplicatas=[('001', '2026-09-10', '500.00'), ('002', '2026-10-10', '500.00')],
        )
        self.client.force_authenticate(user=self.user_importador)
        r_imp = self.client.post(
            '/api/representacao/documentos-terceiros/importar-xml/',
            {
                'empresa': self.empresa.pk,
                'arquivos': SimpleUploadedFile('nf3001.xml', xml_orig, content_type='application/xml'),
            },
            format='multipart',
        )
        doc_orig_id = r_imp.data['resultados'][0]['documento_id']

        # Vincular ao Pedido 1
        self.client.post(
            f'/api/representacao/documentos-terceiros/{doc_orig_id}/vincular-pedidos/',
            {'itens': [{'pedido': self.pedido1.pk, 'valor_vinculado': '1000.00'}]},
            format='json',
        )

        # DOMÍNIO 1 (FISCAL): Carta de Correção 110110 + NF-e de Devolução parcial (finNFe=4, refNFe)
        xml_cce = _montar_xml_evento(
            chave=chave_orig,
            tp_evento='110110',
            seq=1,
            desc_evento='Carta de Correcao',
            x_correcao='Ajuste de endereco de entrega no campo de observacoes',
        )
        r_cce = self.client.post(
            '/api/representacao/eventos-fiscais/importar-xml-evento/',
            {
                'empresa': self.empresa.pk,
                'arquivo': SimpleUploadedFile('cce_3001.xml', xml_cce, content_type='application/xml'),
            },
            format='multipart',
        )
        self.assertEqual(r_cce.status_code, status.HTTP_201_CREATED, r_cce.data)
        self.assertEqual(r_cce.data['evento']['tipo_evento_fiscal'], 'CARTA_CORRECAO_110110')

        chave_dev = '35260840688134000161550010000090011000090019'
        xml_dev = _montar_xml_nfe(
            chave=chave_dev,
            numero='9001',
            emit_cnpj=CNPJ_CLIENTE_FINAL,
            emit_nome='Industria Compradora Final LTDA',
            dest_cnpj=CNPJ_REPRESENTADA,
            dest_nome='Fabricante Representada Teste LTDA',
            fin_nfe='4',
            tp_nf='1',
            ref_nfe=chave_orig,
            v_prod='200.00',
            v_ipi='0.00',
            v_nf='200.00',
        )
        r_dev = self.client.post(
            '/api/representacao/documentos-terceiros/importar-xml/',
            {
                'empresa': self.empresa.pk,
                'arquivos': SimpleUploadedFile('dev_9001.xml', xml_dev, content_type='application/xml'),
            },
            format='multipart',
        )
        self.assertEqual(r_dev.status_code, status.HTTP_201_CREATED, r_dev.data)
        doc_orig = DocumentoFiscalTerceiro.objects.get(pk=doc_orig_id)
        self.assertEqual(doc_orig.status_fiscal, DocumentoFiscalTerceiro.StatusFiscal.DEVOLVIDA_PARCIAL)
        self.pedido1.refresh_from_db()
        self.assertEqual(self.pedido1.valor_cancelado_devolvido, Decimal('200.00'))

        # DOMÍNIO 2 (COMERCIAL): Glosa comercial -> exige aprovação -> aprovada por quem tem permissão
        r_glosa = self.client.post(
            '/api/representacao/eventos-comerciais/',
            {
                'documento': doc_orig_id,
                'pedido': self.pedido1.pk,
                'tipo_evento_comercial': 'GLOSA_COMERCIAL',
                'categoria_motivo': 'DESCONTO_EXTRA_ACORDADO',
                'justificativa': 'Glosa parcial alinhada com a representada.',
                'valor_base_impacto': '100.00',
                'valor_comissao_impacto': '-5.00',
            },
            format='json',
        )
        self.assertEqual(r_glosa.status_code, status.HTTP_201_CREATED, r_glosa.data)
        glosa_id = r_glosa.data['id']
        self.assertEqual(r_glosa.data['status'], 'PENDENTE_APROVACAO')

        # Importador sem aprovar_eventos_comerciais recebe 403
        self.assertEqual(
            self.client.post(f'/api/representacao/eventos-comerciais/{glosa_id}/aprovar/', {}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.user_auditor_xml)
        r_aprov = self.client.post(
            f'/api/representacao/eventos-comerciais/{glosa_id}/aprovar/',
            {'motivo_decisao': 'Aprovado conforme acordo comercial'},
            format='json',
        )
        self.assertEqual(r_aprov.status_code, status.HTTP_200_OK)
        self.assertEqual(r_aprov.data['status'], 'APROVADO')

        # DOMÍNIO 3 (FINANCEIRO): Liquidação parcial + liquidação complementar (total) + inadimplência + estorno
        self.client.force_authenticate(user=self.user_importador)
        r_liq1 = self.client.post(
            '/api/representacao/eventos-financeiros/registrar-liquidacao/',
            {
                'documento': doc_orig_id,
                'numero_parcela_duplicata': '001',
                'data_evento_financeiro': '2026-09-10',
                'valor_liquidado': '200.00',
                'referencia_comprovante': 'TED-001',
            },
            format='json',
        )
        self.assertEqual(r_liq1.status_code, status.HTTP_201_CREATED, r_liq1.data)
        self.assertEqual(r_liq1.data['evento']['tipo_evento_financeiro'], 'LIQUIDACAO_PARCELA_PARCIAL')
        liq1_id = r_liq1.data['evento']['id']

        r_liq2 = self.client.post(
            '/api/representacao/eventos-financeiros/registrar-liquidacao/',
            {
                'documento': doc_orig_id,
                'numero_parcela_duplicata': '001',
                'data_evento_financeiro': '2026-09-12',
                'valor_liquidado': '300.00',
                'referencia_comprovante': 'TED-002',
            },
            format='json',
        )
        self.assertEqual(r_liq2.status_code, status.HTTP_201_CREATED, r_liq2.data)
        self.assertEqual(r_liq2.data['evento']['tipo_evento_financeiro'], 'LIQUIDACAO_PARCELA_TOTAL')

        # Estorno de liquidação
        r_est = self.client.post(
            f'/api/representacao/eventos-financeiros/{liq1_id}/estornar/',
            {'motivo_estorno': 'Comprovante devolvido pelo banco'},
            format='json',
        )
        self.assertEqual(r_est.status_code, status.HTTP_201_CREATED, r_est.data)
        self.assertEqual(r_est.data['tipo_evento_financeiro'], 'ESTORNO_LIQUIDACAO')

        # Inadimplência na parcela 002
        r_inad = self.client.post(
            '/api/representacao/eventos-financeiros/registrar-inadimplencia/',
            {
                'documento': doc_orig_id,
                'numero_parcela_duplicata': '002',
                'data_evento_financeiro': '2026-10-20',
                'observacoes': 'Parcela vencida sem liquidacao',
            },
            format='json',
        )
        self.assertEqual(r_inad.status_code, status.HTTP_201_CREATED, r_inad.data)
        self.assertEqual(r_inad.data['evento']['tipo_evento_financeiro'], 'INADIMPLENCIA_REGISTRADA')

        # Cancelamento SEFAZ 110111 em outro XML atualiza status_fiscal = CANCELADA
        xml_canc = _montar_xml_evento(
            chave=chave_orig,
            tp_evento='110111',
            seq=1,
            desc_evento='Cancelamento',
            x_just='Cancelamento homologado pela SEFAZ',
        )
        r_canc = self.client.post(
            '/api/representacao/eventos-fiscais/importar-xml-evento/',
            {
                'empresa': self.empresa.pk,
                'arquivo': SimpleUploadedFile('canc_3001.xml', xml_canc, content_type='application/xml'),
            },
            format='multipart',
        )
        self.assertEqual(r_canc.status_code, status.HTTP_201_CREATED, r_canc.data)
        doc_orig.refresh_from_db()
        self.assertEqual(doc_orig.status_fiscal, DocumentoFiscalTerceiro.StatusFiscal.CANCELADA)

        # Garantir separação física dos 3 modelos de eventos
        self.assertEqual(EventoFiscalDocumentoTerceiro.objects.filter(documento_id=doc_orig_id).count(), 3)
        self.assertEqual(EventoComercialRepresentacao.objects.filter(documento_id=doc_orig_id).count(), 1)
        self.assertEqual(EventoFinanceiroOperacaoRepresentacao.objects.filter(documento_id=doc_orig_id).count(), 4)

        self._assert_zero_efeito_fiscal_legado()
