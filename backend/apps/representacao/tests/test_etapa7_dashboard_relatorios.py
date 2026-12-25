"""Testes automatizados da Etapa 7 — Painel Gerencial e Relatórios (JSON, PDF e XLSX)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.representacao.models import (
    ContratoRepresentacaoVersao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    ParametroTributarioRepresentacao,
)
from apps.representacao.services.contrato_service import (
    ativar_versao_contrato,
    criar_contrato_representacao,
    criar_nova_versao_contrato,
)
from apps.representacao.services.evento_comercial_service import registrar_evento_comercial
from apps.representacao.services.fechamento_service import (
    aprovar_interno_fechamento,
    criar_fechamento_comissao,
    fechar_fechamento_comissao,
)
from apps.representacao.services.financeiro_service import (
    gerar_conta_receber_comissao,
    registrar_baixa_comissao,
)
from apps.representacao.services.nfse.nfse_service import (
    preparar_nfse_para_fechamento,
    registrar_emissao_externa_nfse,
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
CNPJ_CLIENTE_FINAL = '40688134000161'


class Etapa7DashboardRelatoriosTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin_etapa7', password='123', is_superuser=True
        )
        self.user_rel = User.objects.create_user(username='gestor_rep7', password='123')
        self.user_sem_perm = User.objects.create_user(username='operador_rep7', password='123')

        perm_rel = Permission.objects.get(
            content_type__app_label='representacao', codename='visualizar_relatorios'
        )
        perm_view = Permission.objects.get(
            content_type__app_label='representacao', codename='view_empresarepresentada'
        )
        self.user_rel.user_permissions.add(perm_rel)
        self.user_sem_perm.user_permissions.add(perm_view)

        self.empresa = Empresa.objects.create(
            razao_social='Nexus Comercial Representacoes LTDA',
            cnpj=CNPJ_EMPRESA,
            cidade='São Paulo',
            uf='SP',
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='Valvulas Beta Representada LTDA',
            cnpj=CNPJ_REPRESENTADA,
            cidade='Jundiaí',
            uf='SP',
        )
        self.cliente_comprador = Cliente.objects.create(
            razao_social='Industria Compradora Final LTDA',
            cnpj=CNPJ_CLIENTE_FINAL,
            cidade='Sorocaba',
            uf='SP',
        )

        # Contrato com vencimento dentro de 15 dias para validar alerta de vencimento
        hoje = date.today()
        self.contrato = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada.pk,
            titulo='Contrato Beta 2026',
            usuario=self.admin,
        )
        self.versao = criar_nova_versao_contrato(
            self.contrato,
            vigencia_inicio=date(2026, 1, 1),
            vigencia_fim=hoje + timedelta(days=15),
            dados_extras={
                'tomador_nfse_modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
                'tipo_fato_gerador': ContratoRepresentacaoVersao.TipoFatoGerador.FATURAMENTO,
                'base_calculo_comissao': ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_PRODUTOS,
                'aliquota_comissao_padrao': Decimal('8.0000'),
                'tipo_regra_vencimento': ContratoRepresentacaoVersao.TipoRegraVencimento.DIAS_APOS_NFSE,
                'prazo_vencimento_dias': 10,
                'exige_nfse_para_pagamento': True,
            },
            usuario=self.admin,
        )
        ativar_versao_contrato(self.versao, usuario=self.admin)

        ParametroTributarioRepresentacao.objects.create(
            empresa=self.empresa,
            descricao='LP 2026 Servicos',
            regime_tributario='LUCRO_PRESUMIDO',
            vigencia_inicio=date(2026, 1, 1),
            codigo_servico_lc116='10.09',
            aliquota_iss=Decimal('5.0000'),
            reter_irrf=True,
            aliquota_irrf=Decimal('1.5000'),
            valor_minimo_retencao_irrf=Decimal('10.00'),
        )

        # Ciclo completo: Pedido -> NF-e terceiro -> Fechamento -> NFS-e -> Conta a Receber + Baixa parcial
        self.pedido = criar_pedido_representacao(
            dados_pedido={
                'empresa_id': self.empresa.pk,
                'representada_id': self.representada.pk,
                'cliente_id': self.cliente_comprador.pk,
                'data_emissao': date(2026, 8, 5),
            },
            itens_payload=[
                {
                    'descricao': 'Valvula Retencao 3 Pol',
                    'ncm': '84813000',
                    'unidade': 'UN',
                    'quantidade': Decimal('10'),
                    'valor_unitario': Decimal('1000'),
                }
            ],
            usuario=self.admin,
        )
        enviar_pedido_representacao(pedido=self.pedido, usuario=self.admin)
        confirmar_pedido_representacao(pedido=self.pedido, usuario=self.admin)

        chave = '35260804252011000110550010000090011000090011'
        xml_bytes = _montar_xml_nfe(
            chave=chave,
            numero='9001',
            emit_cnpj=self.representada.cnpj,
            dest_cnpj=self.cliente_comprador.cnpj,
            v_prod='10000.00',
            v_ipi='0.00',
            v_nf='10000.00',
        )
        res_imp = importar_xmls_terceiros(
            empresa=self.empresa,
            arquivos=[('nf9001.xml', xml_bytes)],
            usuario=self.admin,
        )
        doc = DocumentoFiscalTerceiro.objects.get(pk=res_imp['resultados'][0]['documento_id'])
        vincular_documento_a_pedidos(
            documento=doc,
            itens_vinculo=[{'pedido': self.pedido.pk, 'valor_vinculado': '10000.00'}],
            usuario=self.admin,
        )

        # Evento comercial pendente para validar separação dos 3 domínios + alertas
        registrar_evento_comercial(
            empresa=self.empresa,
            representada=self.representada,
            pedido=self.pedido,
            documento=doc,
            tipo_evento_comercial=EventoComercialRepresentacao.TipoEventoComercial.GLOSA_COMERCIAL,
            justificativa='Glosa parcial em análise',
            valor_comissao_impacto=Decimal('-50.00'),
            exige_aprovacao=True,
            usuario=self.admin,
        )

        fech = criar_fechamento_comissao(
            empresa=self.empresa,
            representada=self.representada,
            competencia_inicio=date(2026, 8, 1),
            competencia_fim=date(2026, 8, 31),
            usuario=self.admin,
        )
        aprovar_interno_fechamento(fechamento=fech, usuario=self.admin)
        fech = fechar_fechamento_comissao(fechamento=fech, usuario=self.admin)

        nfse = preparar_nfse_para_fechamento(fechamento=fech, usuario=self.admin)
        nfse = registrar_emissao_externa_nfse(
            nfse=nfse,
            numero_nfse='202600099',
            data_emissao_nfse=datetime(2026, 8, 31, 14, 0, tzinfo=dt_timezone.utc),
            usuario=self.admin,
        )
        cr = gerar_conta_receber_comissao(
            fechamento=fech,
            nfse=nfse,
            data_vencimento=date(2026, 9, 10),
            usuario=self.admin,
        )
        registrar_baixa_comissao(
            conta_receber=cr,
            data_recebimento=date(2026, 9, 8),
            valor_recebido=Decimal('300.00'),
            usuario=self.admin,
        )

    def test_permissoes_dashboard_e_relatorios_json_pdf_xlsx(self):
        # 1) Usuário sem visualizar_relatorios recebe 403
        self.client.force_authenticate(user=self.user_sem_perm)
        self.assertEqual(
            self.client.get('/api/representacao/dashboard/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get('/api/representacao/relatorios/comissoes/').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 2) Dashboard consolidado com permissão visualizar_relatorios
        self.client.force_authenticate(user=self.user_rel)
        r_dash = self.client.get(
            f'/api/representacao/dashboard/?representada={self.representada.pk}&dias_vencimento_contrato=30'
        )
        self.assertEqual(r_dash.status_code, status.HTTP_200_OK, r_dash.data)
        kpis = r_dash.data['kpis']
        self.assertEqual(kpis['pedidos']['quantidade'], 1)
        self.assertEqual(kpis['faturamento_terceiros']['valor_total_nf'], '10000.00')
        self.assertEqual(kpis['eventos_3_dominios']['comerciais']['pendentes_aprovacao'], 1)
        self.assertEqual(kpis['comissoes']['fechado'], '800.00')
        # KPI "comissões do mês" (item 7 Onda 2): competência do mês corrente
        self.assertIn('comissoes_mes', kpis)
        self.assertLessEqual(
            kpis['comissoes_mes']['competencia_inicio'],
            kpis['comissoes_mes']['competencia_fim'],
        )
        self.assertEqual(kpis['comissoes_mes']['competencia_inicio'][8:], '01')
        self.assertEqual(kpis['nfse_tributos']['autorizadas'], 1)
        self.assertEqual(kpis['nfse_tributos']['valor_servicos'], '800.00')
        self.assertEqual(kpis['nfse_tributos']['total_retencoes'], '12.00')
        self.assertEqual(kpis['recebimentos_comissao']['total_liquido'], '788.00')
        self.assertEqual(kpis['recebimentos_comissao']['total_recebido'], '300.00')
        self.assertEqual(kpis['recebimentos_comissao']['total_aberto'], '488.00')
        self.assertEqual(kpis['contratos']['versoes_proximas_vencimento'], 1)
        self.assertEqual(len(r_dash.data['por_representada']), 1)
        codigos_alertas = {a['codigo'] for a in r_dash.data['alertas_operacionais']}
        self.assertIn('EVENTO_COMERCIAL_PENDENTE', codigos_alertas)
        self.assertIn('CONTRATO_PROXIMO_VENCIMENTO', codigos_alertas)

        # 3) Catálogo de relatórios
        r_cat = self.client.get('/api/representacao/relatorios/')
        self.assertEqual(r_cat.status_code, status.HTTP_200_OK)
        self.assertEqual(len(r_cat.data['relatorios']), 6)

        # 4) Todos os 6 relatórios em JSON, PDF e XLSX
        tipos = [
            'faturamento-pedidos',
            'comissoes',
            'xmls-eventos',
            'contratos',
            'recebimentos',
            'nfse-tributos',
        ]
        for tipo in tipos:
            r_json = self.client.get(
                f'/api/representacao/relatorios/{tipo}/?representada={self.representada.pk}'
            )
            self.assertEqual(r_json.status_code, status.HTTP_200_OK, (tipo, r_json.data))
            self.assertEqual(r_json.data['tipo'], tipo)
            self.assertGreaterEqual(len(r_json.data['linhas']), 1, f'Sem linhas em {tipo}')

            # PDF válido
            r_pdf = self.client.get(f'/api/representacao/relatorios/{tipo}/?formato=pdf')
            self.assertEqual(r_pdf.status_code, status.HTTP_200_OK)
            self.assertEqual(r_pdf['Content-Type'], 'application/pdf')
            self.assertTrue(r_pdf.content.startswith(b'%PDF-'))

            # XLSX válido legível por openpyxl
            r_xlsx = self.client.get(f'/api/representacao/relatorios/{tipo}/?formato=xlsx')
            self.assertEqual(r_xlsx.status_code, status.HTTP_200_OK)
            wb = load_workbook(BytesIO(r_xlsx.content))
            self.assertIn('Resumo', wb.sheetnames)
            self.assertIn('Dados', wb.sheetnames)

        # 5) Validação de erro para tipo ou formato inválido
        self.assertEqual(
            self.client.get('/api/representacao/relatorios/inexistente/').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get('/api/representacao/relatorios/comissoes/?formato=csv').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
