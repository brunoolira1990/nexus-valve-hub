"""Testes automatizados da Etapa 5 — Parametrização Tributária com Vigência e NFS-e de Comissões."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import hashlib

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.fiscal.models import NFeSaida
from apps.regras_fiscais.models import RegraFiscalSaida
from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    ConfiguracaoNfseEmpresa,
    ContratoRepresentacaoVersao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    NfseComissao,
    ParametroTributarioRepresentacao,
)
from apps.representacao.services.contrato_service import (
    ativar_versao_contrato,
    criar_contrato_representacao,
    criar_nova_versao_contrato,
)
from apps.representacao.services.fechamento_service import (
    aprovar_interno_fechamento,
    criar_fechamento_comissao,
    fechar_fechamento_comissao,
)
from apps.representacao.services.nfse.base import (
    NfseProviderNotImplementedError,
    obter_adapter_nfse,
)
from apps.representacao.services.pedido_service import (
    confirmar_pedido_representacao,
    criar_pedido_representacao,
    enviar_pedido_representacao,
)
from apps.representacao.services.vinculo_faturamento_service import vincular_documento_a_pedidos
from apps.representacao.services.xml_terceiro_service import importar_xmls_terceiros
from apps.representacao.tests.test_etapa3_xml_eventos import _montar_xml_nfe

User = get_user_model()

CNPJ_EMPRESA = '11222333000181'
CNPJ_REPRESENTADA = '04252011000110'
CNPJ_TOMADOR_CUSTOM = '60701190000104'
CNPJ_CLIENTE_FINAL = '40688134000161'


class Etapa5TributacaoNfseTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin_etapa5', password='123', is_superuser=True
        )
        self.user_tributos = User.objects.create_user(username='fiscal_rep5', password='123')
        self.user_nfse = User.objects.create_user(username='nfse_rep5', password='123')
        self.user_leitor = User.objects.create_user(username='leitor_rep5', password='123')

        def _perm(code: str) -> Permission:
            return Permission.objects.get(content_type__app_label='representacao', codename=code)

        self.user_tributos.user_permissions.add(_perm('parametrizar_tributos'))
        self.user_nfse.user_permissions.add(
            _perm('gerenciar_nfse'), _perm('acessar_xml_original')
        )
        self.user_leitor.user_permissions.add(_perm('view_empresarepresentada'))

        self.empresa = Empresa.objects.create(
            razao_social='Nexus Prestadora Servicos LTDA',
            cnpj=CNPJ_EMPRESA,
            im='123456',
            cidade='São Paulo',
            uf='SP',
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='Fabricante Contratante Alfa LTDA',
            cnpj=CNPJ_REPRESENTADA,
            inscricao_municipal='998877',
            cidade='Campinas',
            uf='SP',
            email_fiscal='fiscal@alfa.example',
        )
        self.cliente_comprador = Cliente.objects.create(
            razao_social='Cliente Comprador Mercadoria LTDA',
            cnpj=CNPJ_CLIENTE_FINAL,
            cidade='Santos',
            uf='SP',
        )

        # Contrato com tomador customizado explícito (ou Representada) — nunca o cliente comprador
        self.contrato = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada.pk,
            titulo='Contrato Alfa Servicos',
            usuario=self.admin,
        )
        self.versao = criar_nova_versao_contrato(
            self.contrato,
            vigencia_inicio=date(2026, 1, 1),
            dados_extras={
                'tomador_nfse_modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
                'tipo_fato_gerador': ContratoRepresentacaoVersao.TipoFatoGerador.FATURAMENTO,
                'base_calculo_comissao': ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_PRODUTOS,
                'aliquota_comissao_padrao': Decimal('10.0000'),
            },
            usuario=self.admin,
        )
        ativar_versao_contrato(self.versao, usuario=self.admin)

        # Criar pedido, NF-e de terceiro R$ 10.000 -> comissão R$ 1.000,00 -> fechamento FECHADO
        ped = criar_pedido_representacao(
            dados_pedido={
                'empresa_id': self.empresa.pk,
                'representada_id': self.representada.pk,
                'cliente_id': self.cliente_comprador.pk,
                'data_emissao': date(2026, 8, 5),
            },
            itens_payload=[
                {
                    'descricao': 'Valvula Esfera 4 Pol',
                    'ncm': '84818095',
                    'unidade': 'UN',
                    'quantidade': Decimal('10'),
                    'valor_unitario': Decimal('1000'),
                }
            ],
            usuario=self.admin,
        )
        enviar_pedido_representacao(pedido=ped, usuario=self.admin)
        confirmar_pedido_representacao(pedido=ped, usuario=self.admin)

        chave = '35260804252011000110550010000070011000070011'
        xml_bytes = _montar_xml_nfe(
            chave=chave,
            numero='7001',
            emit_cnpj=self.representada.cnpj,
            dest_cnpj=self.cliente_comprador.cnpj,
            v_prod='10000.00',
            v_ipi='0.00',
            v_nf='10000.00',
        )
        res_imp = importar_xmls_terceiros(
            empresa=self.empresa,
            arquivos=[('nf7001.xml', xml_bytes)],
            usuario=self.admin,
        )
        doc = DocumentoFiscalTerceiro.objects.get(pk=res_imp['resultados'][0]['documento_id'])
        vincular_documento_a_pedidos(
            documento=doc,
            itens_vinculo=[{'pedido': ped.pk, 'valor_vinculado': '10000.00'}],
            usuario=self.admin,
        )
        self.fechamento = criar_fechamento_comissao(
            empresa=self.empresa,
            representada=self.representada,
            competencia_inicio=date(2026, 8, 1),
            competencia_fim=date(2026, 8, 31),
            usuario=self.admin,
        )
        aprovar_interno_fechamento(fechamento=self.fechamento, usuario=self.admin)
        self.fechamento = fechar_fechamento_comissao(fechamento=self.fechamento, usuario=self.admin)

    def test_parametrizacao_tributaria_vigencia_sobreposicao_limites_e_ibs_cbs(self):
        # Usuário sem parametrizar_tributos recebe 403
        self.client.force_authenticate(user=self.user_leitor)
        r_403 = self.client.post(
            '/api/representacao/parametros-tributarios/',
            {
                'empresa': self.empresa.pk,
                'descricao': 'LP 2026',
                'vigencia_inicio': '2026-01-01',
            },
            format='json',
        )
        self.assertEqual(r_403.status_code, status.HTTP_403_FORBIDDEN)

        # Criar parâmetro tributário 2026 com ISS, IRRF (min 10.00), PCC (min 10.00) e IBS/CBS
        self.client.force_authenticate(user=self.user_tributos)
        r_ok = self.client.post(
            '/api/representacao/parametros-tributarios/',
            {
                'empresa': self.empresa.pk,
                'descricao': 'Lucro Presumido Servicos 2026',
                'regime_tributario': 'LUCRO_PRESUMIDO',
                'vigencia_inicio': '2026-01-01',
                'vigencia_fim': '2026-12-31',
                'codigo_servico_lc116': '10.09',
                'codigo_cnae': '4619200',
                'codigo_nbs': '102030405',
                'municipio_incidencia_ibge': '3550308',
                'aliquota_iss': '5.0000',
                'iss_retido_padrao': False,
                'aliquota_pis': '0.6500',
                'aliquota_cofins': '3.0000',
                'base_presuncao_irpj_percentual': '32.0000',
                'aliquota_irpj': '15.0000',
                'base_presuncao_csll_percentual': '32.0000',
                'aliquota_csll': '9.0000',
                'reter_irrf': True,
                'aliquota_irrf': '1.5000',
                'valor_minimo_retencao_irrf': '10.00',
                'criterio_minimo_irrf': 'VALOR_RETIDO',
                'reter_pcc': True,
                'aliquota_pis_retido': '0.6500',
                'aliquota_cofins_retido': '3.0000',
                'aliquota_csll_retido': '1.0000',
                'valor_minimo_retencao_pcc': '10.00',
                'criterio_minimo_pcc': 'VALOR_RETIDO',
                'habilitar_ibs_cbs_servicos': True,
                'cst_ibs_cbs_servico': '000',
                'aliquota_ibs_estadual': '0.1000',
                'aliquota_ibs_municipal': '0.0000',
                'aliquota_cbs': '0.9000',
            },
            format='json',
        )
        self.assertEqual(r_ok.status_code, status.HTTP_201_CREATED, r_ok.data)

        # Sobreposição de vigência no mesmo escopo deve ser rejeitada (400)
        r_sobrep = self.client.post(
            '/api/representacao/parametros-tributarios/',
            {
                'empresa': self.empresa.pk,
                'descricao': 'Conflito 2026',
                'vigencia_inicio': '2026-06-01',
            },
            format='json',
        )
        self.assertEqual(r_sobrep.status_code, status.HTTP_400_BAD_REQUEST)

        # Simulação 1: serviço R$ 1.000,00 -> IRRF = 15,00 (>= 10), PCC = 46,50 (>= 10), IBS = 1,00, CBS = 9,00
        r_sim1 = self.client.post(
            '/api/representacao/parametros-tributarios/simular/',
            {
                'empresa': self.empresa.pk,
                'data_referencia': '2026-08-31',
                'valor_servicos': '1000.00',
            },
            format='json',
        )
        self.assertEqual(r_sim1.status_code, status.HTTP_200_OK, r_sim1.data)
        self.assertEqual(r_sim1.data['valor_iss'], '50.00')
        self.assertEqual(r_sim1.data['valor_irrf_retido'], '15.00')
        self.assertEqual(r_sim1.data['valor_pis_retido'], '6.50')
        self.assertEqual(r_sim1.data['valor_cofins_retido'], '30.00')
        self.assertEqual(r_sim1.data['valor_csll_retido'], '10.00')
        self.assertEqual(r_sim1.data['total_retencoes'], '61.50')
        self.assertEqual(r_sim1.data['valor_liquido_nfse'], '938.50')
        self.assertEqual(r_sim1.data['valor_ibs_estimado'], '1.00')
        self.assertEqual(r_sim1.data['valor_cbs_estimado'], '9.00')

        # Simulação 2: serviço R$ 200,00 -> IRRF bruto = 3,00 (< 10 => dispensado!), PCC bruto = 9,30 (< 10 => dispensado!)
        r_sim2 = self.client.post(
            '/api/representacao/parametros-tributarios/simular/',
            {
                'empresa': self.empresa.pk,
                'data_referencia': '2026-08-31',
                'valor_servicos': '200.00',
            },
            format='json',
        )
        self.assertEqual(r_sim2.status_code, status.HTTP_200_OK)
        self.assertEqual(r_sim2.data['valor_irrf_retido'], '0.00')
        self.assertEqual(r_sim2.data['total_retencoes'], '0.00')
        self.assertEqual(r_sim2.data['valor_liquido_nfse'], '200.00')

        # Zero efeitos em apps.regras_fiscais
        self.assertEqual(RegraFiscalSaida.objects.count(), 0)

    def test_fluxo_nfse_manual_externo_rps_custodia_constraint_substituicao_e_adapter(self):
        # Configurar parâmetro tributário + config NFS-e MANUAL_EXTERNO
        ParametroTributarioRepresentacao.objects.create(
            empresa=self.empresa,
            descricao='LP Servicos Padrao',
            regime_tributario='LUCRO_PRESUMIDO',
            vigencia_inicio=date(2026, 1, 1),
            codigo_servico_lc116='10.09',
            aliquota_iss=Decimal('5.0000'),
            reter_irrf=True,
            aliquota_irrf=Decimal('1.5000'),
            valor_minimo_retencao_irrf=Decimal('10.00'),
        )
        self.client.force_authenticate(user=self.user_nfse)
        r_cfg = self.client.post(
            '/api/representacao/nfse-configuracao/',
            {
                'empresa': self.empresa.pk,
                'provedor_nfse': 'MANUAL_EXTERNO',
                'ambiente': 'HOMOLOGACAO',
                'padrao_layout': 'NFSE_NACIONAL_DPS',
                'codigo_municipio_ibge': '3550308',
                'inscricao_municipal_prestador': '123456',
                'usa_controle_rps_dps': True,
                'serie_rps': 'RPS',
                'proximo_numero_rps': 100,
            },
            format='json',
        )
        self.assertEqual(r_cfg.status_code, status.HTTP_201_CREATED, r_cfg.data)

        # Provedor futuro não implementado levanta erro explícito (sem fingir emissão automática)
        with self.assertRaises(NfseProviderNotImplementedError):
            obter_adapter_nfse('PADRAO_NACIONAL_DPS')

        # 1) Preparar rascunho de NFS-e a partir do fechamento encerrado
        r_prep = self.client.post(
            '/api/representacao/nfse/',
            {'fechamento': self.fechamento.pk},
            format='json',
        )
        self.assertEqual(r_prep.status_code, status.HTTP_201_CREATED, r_prep.data)
        nfse_id = r_prep.data['id']
        # Tomador DEVE ser a Empresa Representada contratante (NUNCA o cliente comprador!)
        self.assertEqual(r_prep.data['tomador_cnpj'], self.representada.cnpj)
        self.assertNotEqual(r_prep.data['tomador_cnpj'], self.cliente_comprador.cnpj)
        self.assertEqual(r_prep.data['valor_servicos'], '1000.00')
        self.assertEqual(r_prep.data['valor_irrf_retido'], '15.00')
        self.assertEqual(r_prep.data['valor_liquido_nfse'], '985.00')

        # 2) Constraint no banco + regra de domínio: não permite 2ª NFS-e ativa no mesmo fechamento
        r_dup = self.client.post(
            '/api/representacao/nfse/',
            {'fechamento': self.fechamento.pk},
            format='json',
        )
        self.assertEqual(r_dup.status_code, status.HTTP_400_BAD_REQUEST)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                NfseComissao.objects.create(
                    empresa=self.empresa,
                    representada=self.representada,
                    fechamento=self.fechamento,
                    competencia=date(2026, 8, 31),
                    tomador_razao_social=self.representada.razao_social,
                    tomador_cnpj=self.representada.cnpj,
                    discriminacao_servicos='Duplicada',
                    valor_servicos=Decimal('1000.00'),
                    status=NfseComissao.Status.RASCUNHO,
                )

        # 3) Editar discriminação em rascunho
        r_edit = self.client.patch(
            f'/api/representacao/nfse/{nfse_id}/',
            {'discriminacao_servicos': 'Servicos de representacao comercial - Competencia 08/2026.'},
            format='json',
        )
        self.assertEqual(r_edit.status_code, status.HTTP_200_OK)

        # 4) Gerar RPS/DPS estruturado + custódia imutável do XML RPS
        r_rps = self.client.post(f'/api/representacao/nfse/{nfse_id}/gerar-rps/', {}, format='json')
        self.assertEqual(r_rps.status_code, status.HTTP_200_OK, r_rps.data)
        self.assertEqual(r_rps.data['status'], 'AGUARDANDO_EMISSAO_EXTERNA')
        self.assertEqual(r_rps.data['numero_rps'], '100')
        self.assertTrue(r_rps.data['possui_xml_rps'])

        # 5) Registrar NFS-e emitida externamente com XML autorizado custodiado byte-a-byte
        xml_aut_bytes = b'<?xml version="1.0" encoding="UTF-8"?><CompNfse><Numero>202600001</Numero></CompNfse>'
        sha_aut = hashlib.sha256(xml_aut_bytes).hexdigest()
        r_ext = self.client.post(
            f'/api/representacao/nfse/{nfse_id}/registrar-externa/',
            {
                'numero_nfse': '202600001',
                'codigo_verificacao': 'ABCD-1234',
                'xml_autorizado': SimpleUploadedFile(
                    'nfse_202600001.xml', xml_aut_bytes, content_type='application/xml'
                ),
            },
            format='multipart',
        )
        self.assertEqual(r_ext.status_code, status.HTTP_200_OK, r_ext.data)
        self.assertEqual(r_ext.data['status'], 'AUTORIZADA')
        self.assertEqual(r_ext.data['arquivo_xml_autorizado_meta']['sha256'], sha_aut)

        # Download auditado do XML autorizado
        r_dl = self.client.get(f'/api/representacao/nfse/{nfse_id}/download-xml/?tipo=autorizado')
        self.assertEqual(r_dl.status_code, status.HTTP_200_OK)
        self.assertEqual(r_dl.content, xml_aut_bytes)
        self.assertEqual(r_dl['X-Content-SHA256'], sha_aut)
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='representacao',
                model_name='nfsecomissao',
                object_id=nfse_id,
                acao='download_xml_nfse',
            ).exists()
        )

        # 6) Substituição controlada marca a antiga como SUBSTITUIDA e cria nova em RASCUNHO
        r_sub = self.client.post(
            f'/api/representacao/nfse/{nfse_id}/substituir/',
            {'motivo': 'Correcao de codigo de servico municipal'},
            format='json',
        )
        self.assertEqual(r_sub.status_code, status.HTTP_201_CREATED, r_sub.data)
        self.assertEqual(r_sub.data['nfse_substituida']['status'], 'SUBSTITUIDA')
        nova_id = r_sub.data['nova_nfse']['id']
        self.assertEqual(r_sub.data['nova_nfse']['nfse_substituida'], nfse_id)

        # 7) Cancelamento da nova NFS-e libera o fechamento
        r_canc = self.client.post(
            f'/api/representacao/nfse/{nova_id}/cancelar/',
            {'motivo': 'Cancelada antes da emissao externa'},
            format='json',
        )
        self.assertEqual(r_canc.status_code, status.HTTP_200_OK)
        self.assertEqual(r_canc.data['status'], 'CANCELADA')

        # Zero efeitos em NF-e de produtos ou regras fiscais legadas
        self.assertEqual(NFeSaida.objects.count(), 0)
        self.assertEqual(RegraFiscalSaida.objects.count(), 0)
        self.assertGreaterEqual(
            ArquivoXmlRepresentacao.objects.filter(
                tipo_xml=ArquivoXmlRepresentacao.TipoXml.NFSE_COMISSAO_AUTORIZADA
            ).count(),
            1,
        )

    def test_tomador_customizado_e_permissoes_nfse_e_download_xml(self):
        # Usuário sem gerenciar_nfse recebe 403 ao tentar preparar NFS-e
        self.client.force_authenticate(user=self.user_leitor)
        r_403 = self.client.post(
            '/api/representacao/nfse/',
            {'fechamento': self.fechamento.pk},
            format='json',
        )
        self.assertEqual(r_403.status_code, status.HTTP_403_FORBIDDEN)

        # Novo fechamento com versão contratual usando TOMADOR_CONTRATUAL_CUSTOMIZADO
        self.fechamento.tomador_nfse_snapshot_json = {
            'modo': ContratoRepresentacaoVersao.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO,
            'origem': 'TOMADOR_CONTRATUAL_CUSTOMIZADO',
            'razao_social': 'Holding Pagadora Contratual LTDA',
            'cnpj': CNPJ_TOMADOR_CUSTOM,
            'inscricao_municipal': '776655',
            'email_fiscal': 'nfse@holding.example',
            'endereco': {'cidade': 'São Paulo', 'uf': 'SP', 'codigo_municipio_ibge': '3550308'},
        }
        self.fechamento.save(update_fields=['tomador_nfse_snapshot_json'])

        user_so_nfse = User.objects.create_user(username='so_nfse_rep5', password='123')
        perm_nfse = Permission.objects.get(
            content_type__app_label='representacao', codename='gerenciar_nfse'
        )
        user_so_nfse.user_permissions.add(perm_nfse)

        self.client.force_authenticate(user=user_so_nfse)
        r_prep = self.client.post(
            '/api/representacao/nfse/',
            {'fechamento': self.fechamento.pk},
            format='json',
        )
        self.assertEqual(r_prep.status_code, status.HTTP_201_CREATED, r_prep.data)
        self.assertEqual(r_prep.data['tomador_modo'], 'TOMADOR_CONTRATUAL_CUSTOMIZADO')
        self.assertEqual(r_prep.data['tomador_cnpj'], CNPJ_TOMADOR_CUSTOM)
        self.assertNotEqual(r_prep.data['tomador_cnpj'], self.cliente_comprador.cnpj)

        nfse_id = r_prep.data['id']
        r_rps = self.client.post(f'/api/representacao/nfse/{nfse_id}/gerar-rps/', {}, format='json')
        self.assertEqual(r_rps.status_code, status.HTTP_200_OK, r_rps.data)

        # Sem permissão acessar_xml_original -> download bloqueado com 403
        r_dl_403 = self.client.get(f'/api/representacao/nfse/{nfse_id}/download-xml/?tipo=rps')
        self.assertEqual(r_dl_403.status_code, status.HTTP_403_FORBIDDEN)

        # Com permissão acessar_xml_original -> download retorna XML com CNPJ do tomador customizado
        self.client.force_authenticate(user=self.user_nfse)
        r_dl_ok = self.client.get(f'/api/representacao/nfse/{nfse_id}/download-xml/?tipo=rps')
        self.assertEqual(r_dl_ok.status_code, status.HTTP_200_OK)
        self.assertIn(CNPJ_TOMADOR_CUSTOM.encode(), r_dl_ok.content)
        self.assertNotIn(CNPJ_CLIENTE_FINAL.encode(), r_dl_ok.content)
