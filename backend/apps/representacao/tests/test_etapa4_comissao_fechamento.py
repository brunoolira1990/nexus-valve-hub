"""Testes automatizados da Etapa 4 — Motor de Comissões, Apuração e Fechamento Periódico."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.comercial.models import PedidoVenda
from apps.financeiro.models import TituloFinanceiro
from apps.fiscal.models import NFeEntrada, NFeSaida
from apps.representacao.models import (
    ContratoRepresentacaoVersao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    FechamentoComissao,
    FechamentoComissaoEvento,
    FechamentoComissaoItem,
    LancamentoComissao,
    RegraComissaoFaixa,
)
from apps.representacao.services.contrato_service import (
    ativar_versao_contrato,
    criar_contrato_representacao,
    criar_nova_versao_contrato,
)
from apps.representacao.services.evento_comercial_service import (
    aprovar_evento_comercial,
    registrar_evento_comercial,
)
from apps.representacao.services.evento_financeiro_service import (
    estornar_evento_financeiro,
    registrar_liquidacao_parcela,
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
CNPJ_REPRESENTADA_A = '04252011000110'
CNPJ_REPRESENTADA_B = '60701190000104'
CNPJ_CLIENTE = '40688134000161'


class Etapa4ComissaoFechamentoTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin_etapa4', password='123', is_superuser=True
        )
        self.user_fechamento = User.objects.create_user(username='fechador_rep', password='123')
        self.user_leitor = User.objects.create_user(username='leitor_rep4', password='123')

        perm_fechar = Permission.objects.get(
            content_type__app_label='representacao', codename='fechar_comissoes'
        )
        perm_view = Permission.objects.get(
            content_type__app_label='representacao', codename='view_empresarepresentada'
        )
        self.user_fechamento.user_permissions.add(perm_fechar)
        self.user_leitor.user_permissions.add(perm_view)

        self.empresa = Empresa.objects.create(
            razao_social='Nexus Prestadora LTDA',
            cnpj=CNPJ_EMPRESA,
            uf='SP',
        )
        self.representada_a = EmpresaRepresentada.objects.create(
            razao_social='Fabricante Alfa LTDA',
            cnpj=CNPJ_REPRESENTADA_A,
            cidade='Campinas',
            uf='SP',
        )
        self.representada_b = EmpresaRepresentada.objects.create(
            razao_social='Fabricante Beta LTDA',
            cnpj=CNPJ_REPRESENTADA_B,
            cidade='Curitiba',
            uf='PR',
        )
        self.cliente = Cliente.objects.create(
            razao_social='Compradora Final Industrial LTDA',
            cnpj=CNPJ_CLIENTE,
            cidade='São Paulo',
            uf='SP',
        )

        # Contrato A: FATURAMENTO + FORMULA_CUSTOMIZADA (v_prod + IPI - ICMS) + faixa SP 8% (padrão 5%)
        self.contrato_a = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada_a.pk,
            titulo='Contrato Alfa Faturamento',
            usuario=self.admin,
        )
        self.versao_a1 = criar_nova_versao_contrato(
            self.contrato_a,
            vigencia_inicio=date(2026, 1, 1),
            dados_extras={
                'tomador_nfse_modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
                'tipo_fato_gerador': ContratoRepresentacaoVersao.TipoFatoGerador.FATURAMENTO,
                'base_calculo_comissao': ContratoRepresentacaoVersao.BaseCalculoComissao.FORMULA_CUSTOMIZADA,
                'incluir_ipi': True,
                'abater_icms': True,
                'aliquota_comissao_padrao': Decimal('5.0000'),
                'periodicidade_fechamento': ContratoRepresentacaoVersao.PeriodicidadeFechamento.MENSAL,
                'tipo_regra_vencimento': ContratoRepresentacaoVersao.TipoRegraVencimento.DIA_FIXO_MES_SEGUINTE,
                'dia_fixo_pagamento': 15,
                'regra_estorno_devolucao': ContratoRepresentacaoVersao.RegraEstornoDevolucao.PROPORCIONAL,
            },
            usuario=self.admin,
        )
        RegraComissaoFaixa.objects.create(
            contrato_versao=self.versao_a1,
            prioridade=10,
            descricao='Faixa destino SP',
            uf_destino='SP',
            aliquota_comissao=Decimal('8.0000'),
            ativo=True,
        )
        ativar_versao_contrato(self.versao_a1, usuario=self.admin)

        # Contrato B: LIQUIDACAO_CLIENTE + VALOR_PRODUTOS + 6%
        self.contrato_b = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada_b.pk,
            titulo='Contrato Beta Liquidacao',
            usuario=self.admin,
        )
        self.versao_b1 = criar_nova_versao_contrato(
            self.contrato_b,
            vigencia_inicio=date(2026, 1, 1),
            dados_extras={
                'tomador_nfse_modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
                'tipo_fato_gerador': ContratoRepresentacaoVersao.TipoFatoGerador.LIQUIDACAO_CLIENTE,
                'base_calculo_comissao': ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_PRODUTOS,
                'aliquota_comissao_padrao': Decimal('6.0000'),
                'tipo_regra_vencimento': ContratoRepresentacaoVersao.TipoRegraVencimento.DIAS_APOS_FECHAMENTO,
                'prazo_vencimento_dias': 10,
            },
            usuario=self.admin,
        )
        ativar_versao_contrato(self.versao_b1, usuario=self.admin)

    def _criar_pedido_e_nfe(
        self,
        *,
        representada: EmpresaRepresentada,
        chave: str,
        numero: str,
        v_prod: str = '1000.00',
        v_ipi: str = '50.00',
        v_nf: str = '1050.00',
        duplicatas=None,
    ):
        ped = criar_pedido_representacao(
            dados_pedido={
                'empresa_id': self.empresa.pk,
                'representada_id': representada.pk,
                'cliente_id': self.cliente.pk,
                'data_emissao': date(2026, 8, 5),
            },
            itens_payload=[
                {
                    'descricao': 'Valvula Industrial',
                    'ncm': '84818095',
                    'unidade': 'UN',
                    'quantidade': Decimal('10'),
                    'valor_unitario': Decimal('100'),
                }
            ],
            usuario=self.admin,
        )
        enviar_pedido_representacao(pedido=ped, usuario=self.admin)
        confirmar_pedido_representacao(pedido=ped, usuario=self.admin)

        xml_bytes = _montar_xml_nfe(
            chave=chave,
            numero=numero,
            emit_cnpj=representada.cnpj,
            emit_nome=representada.razao_social,
            dest_cnpj=self.cliente.cnpj,
            dest_nome=self.cliente.razao_social,
            v_prod=v_prod,
            v_ipi=v_ipi,
            v_nf=v_nf,
            duplicatas=duplicatas,
        )
        res = importar_xmls_terceiros(
            empresa=self.empresa,
            arquivos=[(f'nf_{numero}.xml', xml_bytes)],
            usuario=self.admin,
        )
        doc = DocumentoFiscalTerceiro.objects.get(pk=res['resultados'][0]['documento_id'])
        vincular_documento_a_pedidos(
            documento=doc,
            itens_vinculo=[{'pedido': ped.pk, 'valor_vinculado': v_nf}],
            usuario=self.admin,
        )
        return ped, doc

    def test_motor_calculo_flags_faixas_devolucao_glosa_e_idempotencia(self):
        chave_nf = '35260804252011000110550010000040011000040011'
        ped, doc = self._criar_pedido_e_nfe(
            representada=self.representada_a,
            chave=chave_nf,
            numero='4001',
            v_prod='1000.00',
            v_ipi='50.00',
            v_nf='1050.00',
        )

        # Devolução fiscal parcial de R$ 210,00 (20% de 1050.00)
        chave_dev = '35260840688134000161550010000094011000094019'
        xml_dev = _montar_xml_nfe(
            chave=chave_dev,
            numero='9401',
            emit_cnpj=self.cliente.cnpj,
            emit_nome=self.cliente.razao_social,
            dest_cnpj=self.representada_a.cnpj,
            dest_nome=self.representada_a.razao_social,
            fin_nfe='4',
            ref_nfe=chave_nf,
            v_prod='210.00',
            v_ipi='0.00',
            v_nf='210.00',
        )
        importar_xmls_terceiros(
            empresa=self.empresa,
            arquivos=[('dev_9401.xml', xml_dev)],
            usuario=self.admin,
        )

        # Evento comercial aprovado (glosa de R$ 10,00) + evento pendente (NÃO deve entrar)
        ev_glosa = registrar_evento_comercial(
            empresa=self.empresa,
            representada=self.representada_a,
            documento=doc,
            pedido=ped,
            tipo_evento_comercial=EventoComercialRepresentacao.TipoEventoComercial.GLOSA_COMERCIAL,
            justificativa='Glosa parcial alinhada com representada',
            valor_base_impacto=Decimal('100.00'),
            valor_comissao_impacto=Decimal('10.00'),
            usuario=self.admin,
        )
        aprovar_evento_comercial(evento=ev_glosa, usuario=self.admin)

        registrar_evento_comercial(
            empresa=self.empresa,
            representada=self.representada_a,
            documento=doc,
            tipo_evento_comercial=EventoComercialRepresentacao.TipoEventoComercial.GLOSA_COMERCIAL,
            justificativa='Glosa pendente ainda nao aprovada',
            valor_comissao_impacto=Decimal('99.00'),
            usuario=self.admin,
        )

        # Usuário sem permissão fechar_comissoes recebe 403
        self.client.force_authenticate(user=self.user_leitor)
        r_403 = self.client.post(
            '/api/representacao/lancamentos-comissao/apurar-periodo/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_a.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r_403.status_code, status.HTTP_403_FORBIDDEN)

        # Apuração pelo usuário autorizado
        self.client.force_authenticate(user=self.user_fechamento)
        r_ap = self.client.post(
            '/api/representacao/lancamentos-comissao/apurar-periodo/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_a.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r_ap.status_code, status.HTTP_201_CREATED, r_ap.data)
        self.assertEqual(r_ap.data['criados_count'], 3)

        # Base FORMULA_CUSTOMIZADA: v_prod (1000) + IPI (50) - ICMS (180) = 870.00; Faixa SP = 8% -> 69.60
        cred = LancamentoComissao.objects.get(
            tipo_lancamento=LancamentoComissao.TipoLancamento.CREDITO_FATURAMENTO
        )
        self.assertEqual(cred.valor_base_calculo, Decimal('870.00'))
        self.assertEqual(cred.aliquota_aplicada, Decimal('8.0000'))
        self.assertEqual(cred.valor_comissao, Decimal('69.60'))
        self.assertEqual(
            cred.memoria_calculo_json['resolucao_aliquota']['origem'], 'FAIXA_CONTRATUAL'
        )
        self.assertEqual(
            cred.memoria_calculo_json['tomador_nfse']['cnpj'], self.representada_a.cnpj
        )

        # Estorno proporcional 20% de 69.60 = -13.92
        est = LancamentoComissao.objects.get(
            tipo_lancamento=LancamentoComissao.TipoLancamento.ESTORNO_DEVOLUCAO
        )
        self.assertEqual(est.valor_comissao, Decimal('-13.92'))

        # Glosa aprovada = -10.00 (glosa pendente não foi apurada)
        glosa = LancamentoComissao.objects.get(
            tipo_lancamento=LancamentoComissao.TipoLancamento.GLOSA_COMERCIAL
        )
        self.assertEqual(glosa.valor_comissao, Decimal('-10.00'))

        # Idempotência: segunda execução cria 0 novos lançamentos
        r_ap2 = self.client.post(
            '/api/representacao/lancamentos-comissao/apurar-periodo/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_a.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r_ap2.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ap2.data['criados_count'], 0)
        self.assertEqual(LancamentoComissao.objects.count(), 3)

    def test_fato_gerador_liquidacao_financeira_e_estorno(self):
        chave_nf = '35260860701190000104550010000050011000050011'
        _, doc = self._criar_pedido_e_nfe(
            representada=self.representada_b,
            chave=chave_nf,
            numero='5001',
            v_prod='1000.00',
            v_ipi='0.00',
            v_nf='1000.00',
            duplicatas=[('001', '2026-08-20', '500.00'), ('002', '2026-09-20', '500.00')],
        )

        # Sem liquidação, apuração não gera crédito (fato gerador é LIQUIDACAO_CLIENTE)
        self.client.force_authenticate(user=self.user_fechamento)
        r0 = self.client.post(
            '/api/representacao/lancamentos-comissao/apurar-periodo/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_b.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r0.data['criados_count'], 0)

        # Registra liquidação de R$ 500,00 (50% da NF de R$ 1000 -> base 500 * 6% = 30.00)
        ev_liq, _ = registrar_liquidacao_parcela(
            documento=doc,
            numero_parcela_duplicata='001',
            data_evento_financeiro=date(2026, 8, 20),
            valor_liquidado=Decimal('500.00'),
            usuario=self.admin,
        )
        r1 = self.client.post(
            '/api/representacao/lancamentos-comissao/apurar-periodo/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_b.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r1.data['criados_count'], 1)
        lanc_liq = LancamentoComissao.objects.get(
            tipo_lancamento=LancamentoComissao.TipoLancamento.CREDITO_LIQUIDACAO
        )
        self.assertEqual(lanc_liq.valor_base_calculo, Decimal('500.00'))
        self.assertEqual(lanc_liq.valor_comissao, Decimal('30.00'))

        # Estorna a liquidação e reapura -> gera ESTORNO_LIQUIDACAO (-30.00)
        estornar_evento_financeiro(
            evento=ev_liq,
            motivo_estorno='Devolucao bancaria',
            data_estorno=date(2026, 8, 25),
            usuario=self.admin,
        )
        r2 = self.client.post(
            '/api/representacao/lancamentos-comissao/apurar-periodo/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_b.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r2.data['criados_count'], 1)
        lanc_est = LancamentoComissao.objects.get(
            tipo_lancamento=LancamentoComissao.TipoLancamento.ESTORNO_LIQUIDACAO
        )
        self.assertEqual(lanc_est.valor_comissao, Decimal('-30.00'))

    def test_ciclo_fechamento_snapshot_imutavel_reabertura_pdf_xlsx_e_anti_duplicidade(self):
        chave_nf = '35260804252011000110550010000060011000060011'
        self._criar_pedido_e_nfe(
            representada=self.representada_a,
            chave=chave_nf,
            numero='6001',
            v_prod='1000.00',
            v_ipi='50.00',
            v_nf='1050.00',
        )

        self.client.force_authenticate(user=self.user_fechamento)

        # 1) Prévia sem persistir
        r_prev = self.client.post(
            '/api/representacao/fechamentos/previa/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_a.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r_prev.status_code, status.HTTP_200_OK, r_prev.data)
        self.assertEqual(r_prev.data['totais']['valor_liquido_comissao'], '69.60')
        self.assertEqual(r_prev.data['data_vencimento_prevista'], '2026-09-15')
        self.assertEqual(r_prev.data['tomador_nfse']['cnpj'], self.representada_a.cnpj)
        self.assertEqual(FechamentoComissao.objects.count(), 0)

        # 2) Criar fechamento (PREVIA)
        r_cria = self.client.post(
            '/api/representacao/fechamentos/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada_a.pk,
                'competencia_inicio': '2026-08-01',
                'competencia_fim': '2026-08-31',
            },
            format='json',
        )
        self.assertEqual(r_cria.status_code, status.HTTP_201_CREATED, r_cria.data)
        fech_id = r_cria.data['id']
        self.assertTrue(r_cria.data['numero'].startswith('FC-'))
        self.assertEqual(r_cria.data['valor_liquido_comissao'], '69.60')

        # Constraint anti-duplicidade: o mesmo lançamento NÃO pode entrar em outro fechamento ativo
        fech_aux = FechamentoComissao.objects.create(
            numero='FC-AUX-TESTE-001',
            empresa=self.empresa,
            representada=self.representada_a,
            competencia_inicio=date(2026, 8, 1),
            competencia_fim=date(2026, 8, 31),
        )
        lanc = LancamentoComissao.objects.first()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FechamentoComissaoItem.objects.create(
                    fechamento=fech_aux,
                    lancamento=lanc,
                    ativo=True,
                )

        # 3) Fluxo: Conferir -> Aprovar -> Enviar -> Contestar -> Conferir -> Fechar
        self.assertEqual(
            self.client.post(f'/api/representacao/fechamentos/{fech_id}/conferir/', {}, format='json').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(f'/api/representacao/fechamentos/{fech_id}/aprovar/', {}, format='json').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(f'/api/representacao/fechamentos/{fech_id}/enviar-representada/', {}, format='json').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(
                f'/api/representacao/fechamentos/{fech_id}/contestar/',
                {'motivo': 'Conferir valor de IPI com a representada'},
                format='json',
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(f'/api/representacao/fechamentos/{fech_id}/conferir/', {}, format='json').status_code,
            status.HTTP_200_OK,
        )
        r_fech = self.client.post(
            f'/api/representacao/fechamentos/{fech_id}/fechar/', {}, format='json'
        )
        self.assertEqual(r_fech.status_code, status.HTTP_200_OK, r_fech.data)
        self.assertEqual(r_fech.data['status'], 'FECHADO')
        self.assertTrue(r_fech.data['esta_congelado'])
        self.assertEqual(
            r_fech.data['snapshot_fechamento_json']['totais']['valor_liquido_comissao'], '69.60'
        )
        self.assertEqual(
            r_fech.data['snapshot_fechamento_json']['tomador_nfse']['cnpj'],
            self.representada_a.cnpj,
        )

        # 4) Alteração futura de contrato (nova versão v2 com alíquota 12%) NÃO altera o fechamento encerrado
        v2 = criar_nova_versao_contrato(
            self.contrato_a,
            vigencia_inicio=date(2026, 9, 1),
            clonar_de_versao=self.versao_a1,
            dados_extras={'aliquota_comissao_padrao': Decimal('12.0000')},
            usuario=self.admin,
        )
        ativar_versao_contrato(v2, encerrar_anterior_automaticamente=True, usuario=self.admin)

        fech_db = FechamentoComissao.objects.get(pk=fech_id)
        self.assertEqual(fech_db.valor_liquido_comissao, Decimal('69.60'))
        self.assertEqual(
            fech_db.snapshot_fechamento_json['totais']['valor_liquido_comissao'], '69.60'
        )

        # 5) Exportação PDF e XLSX a partir do fechamento congelado
        r_pdf = self.client.get(f'/api/representacao/fechamentos/{fech_id}/pdf/')
        self.assertEqual(r_pdf.status_code, status.HTTP_200_OK)
        self.assertEqual(r_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(r_pdf.content.startswith(b'%PDF'))

        r_xlsx = self.client.get(f'/api/representacao/fechamentos/{fech_id}/xlsx/')
        self.assertEqual(r_xlsx.status_code, status.HTTP_200_OK)
        wb = load_workbook(BytesIO(r_xlsx.content))
        self.assertEqual(wb.sheetnames, ['Resumo', 'Lancamentos'])
        self.assertEqual(wb['Lancamentos'].max_row, 2)

        # 6) Reabertura controlada exige motivo e incrementa versao_fechamento
        r_reab_400 = self.client.post(
            f'/api/representacao/fechamentos/{fech_id}/reabrir/', {'motivo': ''}, format='json'
        )
        self.assertEqual(r_reab_400.status_code, status.HTTP_400_BAD_REQUEST)

        r_reab_ok = self.client.post(
            f'/api/representacao/fechamentos/{fech_id}/reabrir/',
            {'motivo': 'Inclusao de ajuste comercial pos-fechamento'},
            format='json',
        )
        self.assertEqual(r_reab_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(r_reab_ok.data['status'], 'REABERTO')
        self.assertEqual(r_reab_ok.data['versao_fechamento'], 2)
        self.assertTrue(
            FechamentoComissaoEvento.objects.filter(
                fechamento_id=fech_id,
                tipo_evento=FechamentoComissaoEvento.TipoEvento.REABERTURA,
            ).exists()
        )
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='representacao',
                model_name='fechamentocomissao',
                object_id=fech_id,
                acao='reabrir_fechamento',
            ).exists()
        )

        # Zero efeitos colaterais nos módulos legados
        self.assertEqual(PedidoVenda.objects.count(), 0)
        self.assertEqual(NFeSaida.objects.count(), 0)
        self.assertEqual(NFeEntrada.objects.count(), 0)
        self.assertEqual(TituloFinanceiro.objects.count(), 0)
