"""Testes automatizados da Etapa 6 — Contas a Receber de Comissões, Conciliação e Ponte ERP."""

from __future__ import annotations

from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.financeiro.models import (
    BaixaFinanceira,
    CategoriaFinanceira,
    CentroCusto,
    ContaFinanceira,
    TituloFinanceiro,
)
from apps.representacao.models import (
    BaixaComissaoRepresentacao,
    ContaReceberComissao,
    ContratoRepresentacaoVersao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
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


class Etapa6FinanceiroComissoesTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin_etapa6', password='123', is_superuser=True
        )
        self.user_fin = User.objects.create_user(username='fin_rep6', password='123')
        self.user_leitor = User.objects.create_user(username='leitor_rep6', password='123')

        perm_conciliar = Permission.objects.get(
            content_type__app_label='representacao', codename='conciliar_recebimentos'
        )
        perm_view = Permission.objects.get(
            content_type__app_label='representacao', codename='view_empresarepresentada'
        )
        self.user_fin.user_permissions.add(perm_conciliar)
        self.user_leitor.user_permissions.add(perm_view)

        self.empresa = Empresa.objects.create(
            razao_social='Nexus Representacao LTDA',
            cnpj=CNPJ_EMPRESA,
            cidade='São Paulo',
            uf='SP',
        )
        # Cliente ERP correspondente à própria Empresa Representada (pagadora da comissão)
        self.cliente_erp_representada = Cliente.objects.create(
            razao_social='Fabricante Alfa Pagadora LTDA',
            cnpj=CNPJ_REPRESENTADA,
            cidade='Campinas',
            uf='SP',
        )
        # Cliente comprador da mercadoria (NUNCA pode ser usado como pagador da comissão!)
        self.cliente_comprador = Cliente.objects.create(
            razao_social='Comprador Final Mercadoria LTDA',
            cnpj=CNPJ_CLIENTE_FINAL,
            cidade='Santos',
            uf='SP',
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='Fabricante Alfa Pagadora LTDA',
            cnpj=CNPJ_REPRESENTADA,
            cidade='Campinas',
            uf='SP',
            cliente_faturamento=self.cliente_erp_representada,
        )
        self.conta_banco = ContaFinanceira.objects.create(
            nome='Banco Principal Nexus',
            tipo=ContaFinanceira.Tipo.BANCO,
            banco='Itaú',
        )
        self.categoria_rec = CategoriaFinanceira.objects.create(
            nome='Receita de Comissões Representação',
            tipo=CategoriaFinanceira.Tipo.RECEITA,
        )
        self.centro_custo = CentroCusto.objects.create(nome='Comercial Representação')

        self.contrato = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada.pk,
            titulo='Contrato Alfa Comissoes',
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
                'tipo_regra_vencimento': ContratoRepresentacaoVersao.TipoRegraVencimento.DIAS_APOS_NFSE,
                'prazo_vencimento_dias': 15,
                'ajustar_dia_util': True,
                'exige_nfse_para_pagamento': True,
            },
            usuario=self.admin,
        )
        ativar_versao_contrato(self.versao, usuario=self.admin)

        ParametroTributarioRepresentacao.objects.create(
            empresa=self.empresa,
            descricao='LP Comissoes 2026',
            regime_tributario='LUCRO_PRESUMIDO',
            vigencia_inicio=date(2026, 1, 1),
            codigo_servico_lc116='10.09',
            aliquota_iss=Decimal('5.0000'),
            reter_irrf=True,
            aliquota_irrf=Decimal('1.5000'),
            valor_minimo_retencao_irrf=Decimal('10.00'),
        )

        # Pedido R$ 10.000 -> NF-e R$ 10.000 -> Comissão R$ 1.000 -> Fechamento FECHADO
        ped = criar_pedido_representacao(
            dados_pedido={
                'empresa_id': self.empresa.pk,
                'representada_id': self.representada.pk,
                'cliente_id': self.cliente_comprador.pk,
                'data_emissao': date(2026, 8, 5),
            },
            itens_payload=[
                {
                    'descricao': 'Valvula Gaveta 6 Pol',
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

        chave = '35260904252011000110550010000080011000080011'
        xml_bytes = _montar_xml_nfe(
            chave=chave,
            numero='8001',
            emit_cnpj=self.representada.cnpj,
            dest_cnpj=self.cliente_comprador.cnpj,
            v_prod='10000.00',
            v_ipi='0.00',
            v_nf='10000.00',
        )
        res_imp = importar_xmls_terceiros(
            empresa=self.empresa,
            arquivos=[('nf8001.xml', xml_bytes)],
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

    def test_fluxo_completo_subledger_baixas_idempotencia_estorno_e_ponte_erp(self):
        # 1) Usuário sem conciliar_recebimentos recebe 403
        self.client.force_authenticate(user=self.user_leitor)
        r_403 = self.client.post(
            '/api/representacao/contas-receber/',
            {'fechamento': self.fechamento.pk},
            format='json',
        )
        self.assertEqual(r_403.status_code, status.HTTP_403_FORBIDDEN)

        # 2) Contrato exige NFS-e autorizada -> bloqueia antes da autorização
        self.client.force_authenticate(user=self.user_fin)
        r_sem_nf = self.client.post(
            '/api/representacao/contas-receber/',
            {'fechamento': self.fechamento.pk},
            format='json',
        )
        self.assertEqual(r_sem_nf.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('NFS-e', r_sem_nf.data['detail'])

        # Autoriza NFS-e em 2026-10-02 (sexta) -> +15d = 2026-10-17 (sábado) -> ajusta dia útil = 2026-10-19 (segunda)!
        nfse = preparar_nfse_para_fechamento(fechamento=self.fechamento, usuario=self.admin)
        nfse = registrar_emissao_externa_nfse(
            nfse=nfse,
            numero_nfse='202600088',
            data_emissao_nfse=datetime(2026, 10, 2, 10, 0, tzinfo=dt_timezone.utc),
            usuario=self.admin,
        )

        # 3) Gera ContaReceberComissao no sub-ledger (sem ativar ponte ERP ainda)
        r_cr = self.client.post(
            '/api/representacao/contas-receber/',
            {'fechamento': self.fechamento.pk, 'sincronizar_financeiro_erp': False},
            format='json',
        )
        self.assertEqual(r_cr.status_code, status.HTTP_201_CREATED, r_cr.data)
        cr_id = r_cr.data['id']
        self.assertEqual(r_cr.data['valor_bruto'], '1000.00')
        self.assertEqual(r_cr.data['valor_retencoes'], '15.00')
        self.assertEqual(r_cr.data['valor_liquido'], '985.00')
        self.assertEqual(r_cr.data['valor_aberto'], '985.00')
        self.assertEqual(r_cr.data['data_vencimento'], '2026-10-19')
        self.assertEqual(r_cr.data['pagador_cnpj'], self.representada.cnpj)
        self.assertNotEqual(r_cr.data['pagador_cnpj'], self.cliente_comprador.cnpj)
        self.assertFalse(r_cr.data['sincronizada_erp'])
        # Sub-ledger puro não cria título no Financeiro do ERP
        self.assertEqual(TituloFinanceiro.objects.count(), 0)

        # 4) Impede duplicidade de parcela ativa por fechamento (API + constraint de banco)
        r_dup = self.client.post(
            '/api/representacao/contas-receber/',
            {'fechamento': self.fechamento.pk},
            format='json',
        )
        self.assertEqual(r_dup.status_code, status.HTTP_400_BAD_REQUEST)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ContaReceberComissao.objects.create(
                    numero='CRC-DUP-0001',
                    empresa=self.empresa,
                    representada=self.representada,
                    fechamento=self.fechamento,
                    numero_parcela=1,
                    pagador_razao_social=self.representada.razao_social,
                    pagador_cnpj=self.representada.cnpj,
                    competencia=date(2026, 9, 30),
                    data_emissao=date(2026, 10, 2),
                    data_vencimento=date(2026, 10, 19),
                    valor_bruto=Decimal('1000.00'),
                    valor_retencoes=Decimal('15.00'),
                    valor_liquido=Decimal('985.00'),
                    valor_aberto=Decimal('985.00'),
                    status=ContaReceberComissao.Status.EM_ABERTO,
                )

        # 5) Baixa parcial no sub-ledger com chave de idempotência
        r_bx1 = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/registrar-baixa/',
            {
                'data_recebimento': '2026-10-15',
                'valor_recebido': '400.00',
                'forma_pagamento_codigo': 'PIX',
                'conta_financeira': self.conta_banco.pk,
                'referencia_bancaria': 'PIX-E2E-001',
                'chave_idempotencia': 'CONC-PIX-001',
            },
            format='json',
        )
        self.assertEqual(r_bx1.status_code, status.HTTP_201_CREATED, r_bx1.data)
        bx1_id = r_bx1.data['baixa_id']
        self.assertEqual(r_bx1.data['conta_receber']['status'], 'PARCIALMENTE_RECEBIDA')
        self.assertEqual(r_bx1.data['conta_receber']['valor_recebido'], '400.00')
        self.assertEqual(r_bx1.data['conta_receber']['valor_aberto'], '585.00')

        # Reenvio com mesma chave de idempotência -> 200 e zero baixa duplicada!
        r_bx1_dup = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/registrar-baixa/',
            {
                'data_recebimento': '2026-10-15',
                'valor_recebido': '400.00',
                'forma_pagamento_codigo': 'PIX',
                'conta_financeira': self.conta_banco.pk,
                'chave_idempotencia': 'CONC-PIX-001',
            },
            format='json',
        )
        self.assertEqual(r_bx1_dup.status_code, status.HTTP_200_OK)
        self.assertFalse(r_bx1_dup.data['criada_agora'])
        self.assertEqual(BaixaComissaoRepresentacao.objects.filter(conta_receber_id=cr_id).count(), 1)

        # 6) Tentativa de sincronizar ERP informando o cliente comprador final é bloqueada!
        r_sync_err = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/sincronizar-erp/',
            {'cliente_erp': self.cliente_comprador.pk},
            format='json',
        )
        self.assertEqual(r_sync_err.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(TituloFinanceiro.objects.count(), 0)

        # 7) Ativar ponte opcional com TituloFinanceiro (origem_tipo='REP_COMISSAO')
        r_sync = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/sincronizar-erp/',
            {
                'conta_financeira_prevista': self.conta_banco.pk,
                'categoria': self.categoria_rec.pk,
                'centro_custo': self.centro_custo.pk,
            },
            format='json',
        )
        self.assertEqual(r_sync.status_code, status.HTTP_201_CREATED, r_sync.data)
        self.assertTrue(r_sync.data['criado_agora'])
        titulo_id = r_sync.data['titulo_financeiro_erp_id']
        titulo = TituloFinanceiro.objects.get(pk=titulo_id)
        self.assertEqual(titulo.origem_tipo, TituloFinanceiro.OrigemTipo.REP_COMISSAO)
        self.assertEqual(titulo.origem_id, cr_id)
        self.assertEqual(titulo.cliente_id, self.cliente_erp_representada.pk)
        self.assertEqual(titulo.valor_original, Decimal('985.00'))
        # A baixa pré-existente de R$ 400,00 foi espelhada sem duplicidade
        self.assertEqual(titulo.valor_baixado, Decimal('400.00'))
        self.assertEqual(titulo.valor_aberto, Decimal('585.00'))
        self.assertEqual(BaixaFinanceira.objects.filter(titulo=titulo, estornada=False).count(), 1)

        # Reexecutar sincronizar-erp é 100% idempotente (não cria título nem baixa duplicados)
        r_sync2 = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/sincronizar-erp/',
            {},
            format='json',
        )
        self.assertEqual(r_sync2.status_code, status.HTTP_200_OK)
        self.assertFalse(r_sync2.data['criado_agora'])
        self.assertEqual(TituloFinanceiro.objects.count(), 1)
        self.assertEqual(BaixaFinanceira.objects.filter(titulo=titulo).count(), 1)

        # 8) 2ª baixa quita o restante (R$ 585,00) e espelha automaticamente no ERP
        r_bx2 = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/registrar-baixa/',
            {
                'data_recebimento': '2026-10-18',
                'valor_recebido': '585.00',
                'forma_pagamento_codigo': 'TRANSFERENCIA_BANCARIA',
                'conta_financeira': self.conta_banco.pk,
                'referencia_bancaria': 'TED-002',
            },
            format='json',
        )
        self.assertEqual(r_bx2.status_code, status.HTTP_201_CREATED, r_bx2.data)
        bx2_id = r_bx2.data['baixa_id']
        self.assertEqual(r_bx2.data['conta_receber']['status'], 'RECEBIDA')
        self.assertEqual(r_bx2.data['conta_receber']['valor_aberto'], '0.00')
        titulo.refresh_from_db()
        self.assertEqual(titulo.status, TituloFinanceiro.Status.RECEBIDO)
        self.assertEqual(titulo.valor_aberto, Decimal('0.00'))
        self.assertEqual(BaixaFinanceira.objects.filter(titulo=titulo, estornada=False).count(), 2)

        # 9) Estorno da 2ª baixa reabre saldo no sub-ledger E no TituloFinanceiro
        r_est2 = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/estornar-baixa/',
            {'baixa_id': bx2_id, 'motivo': 'TED devolvida pelo banco'},
            format='json',
        )
        self.assertEqual(r_est2.status_code, status.HTTP_200_OK, r_est2.data)
        self.assertEqual(r_est2.data['status'], 'PARCIALMENTE_RECEBIDA')
        self.assertEqual(r_est2.data['valor_aberto'], '585.00')
        titulo.refresh_from_db()
        self.assertEqual(titulo.valor_aberto, Decimal('585.00'))
        self.assertEqual(BaixaFinanceira.objects.filter(titulo=titulo, estornada=False).count(), 1)

        # 10) Não permite cancelar com baixa ativa; após estornar 1ª baixa, cancela ambos!
        r_canc_err = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/cancelar/',
            {'motivo': 'Teste bloqueio'},
            format='json',
        )
        self.assertEqual(r_canc_err.status_code, status.HTTP_400_BAD_REQUEST)

        r_est1 = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/estornar-baixa/',
            {'baixa_id': bx1_id, 'motivo': 'Conciliação refeita'},
            format='json',
        )
        self.assertEqual(r_est1.status_code, status.HTTP_200_OK)

        r_canc_ok = self.client.post(
            f'/api/representacao/contas-receber/{cr_id}/cancelar/',
            {'motivo': 'Fechamento será reaberto'},
            format='json',
        )
        self.assertEqual(r_canc_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(r_canc_ok.data['status'], 'CANCELADA')
        titulo.refresh_from_db()
        self.assertTrue(titulo.cancelado)

        # Resumo + opcoes-erp + auditoria registrados
        r_resumo = self.client.get('/api/representacao/contas-receber/resumo/')
        self.assertEqual(r_resumo.status_code, status.HTTP_200_OK)
        self.assertEqual(r_resumo.data['quantidade_ativas'], 0)

        r_opcoes = self.client.get('/api/representacao/contas-receber/opcoes-erp/')
        self.assertEqual(r_opcoes.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(r_opcoes.data['contas_financeiras']), 1)

        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='representacao',
                model_name='contarecebercomissao',
                object_id=cr_id,
                acao='sincronizar_financeiro_erp',
            ).exists()
        )
