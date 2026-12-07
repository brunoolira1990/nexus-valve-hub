"""Testes automatizados da Etapa 2 — Pedidos de Representação Comercial."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.comercial.models import PedidoVenda
from apps.fiscal.models import (
    AlocacaoAtendimento,
    AtendimentoEstoque,
    EstoqueBarra,
    EstoqueCorrida,
)
from apps.representacao.models import (
    ContratoRepresentacaoVersao,
    EmpresaRepresentada,
    PedidoRepresentacao,
    PedidoRepresentacaoHistorico,
)
from apps.representacao.services.contrato_service import (
    ativar_versao_contrato,
    criar_contrato_representacao,
    criar_nova_versao_contrato,
)
from apps.representacao.services.pedido_service import (
    PedidoRepresentacaoError,
    atualizar_pedido_representacao,
    cancelar_pedido_representacao,
    confirmar_pedido_representacao,
    criar_pedido_representacao,
    encerrar_pedido_representacao,
    enviar_pedido_representacao,
)

User = get_user_model()

CNPJ_EMPRESA = '11222333000181'
CNPJ_REPRESENTADA = '04252011000110'
CNPJ_CLIENTE_FINAL = '40688134000161'


class PedidoRepresentacaoEtapa2Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username='admin_ped_rep', password='123', is_superuser=True)
        self.user_sem_perm = User.objects.create_user(username='sem_perm_ped', password='123')
        self.user_leitor = User.objects.create_user(username='leitor_ped', password='123')
        self.user_operador = User.objects.create_user(username='operador_ped', password='123')

        perm_view = Permission.objects.get(
            content_type__app_label='representacao',
            codename='view_pedidorepresentacao',
        )
        perm_operar = Permission.objects.get(
            content_type__app_label='representacao',
            codename='operar_pedidos',
        )
        self.user_leitor.user_permissions.add(perm_view)
        self.user_operador.user_permissions.add(perm_operar)

        self.empresa = Empresa.objects.create(
            razao_social='Prestadora Representante Teste LTDA',
            cnpj=CNPJ_EMPRESA,
            uf='SP',
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='Fabricante Representada Teste LTDA',
            cnpj=CNPJ_REPRESENTADA,
            cidade='Campinas',
            uf='SP',
            email_comercial='vendas@fabricante.example',
            email_fiscal='fiscal@fabricante.example',
        )
        self.cliente_final = Cliente.objects.create(
            razao_social='Industria Compradora Final LTDA',
            cnpj=CNPJ_CLIENTE_FINAL,
            cidade='São Paulo',
            uf='SP',
        )
        self.contrato = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada.pk,
            titulo='Contrato Vigente Teste',
            usuario=self.admin,
        )
        v1 = criar_nova_versao_contrato(
            self.contrato,
            vigencia_inicio=date(2026, 1, 1),
            dados_extras={
                'tomador_nfse_modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
                'tipo_fato_gerador': ContratoRepresentacaoVersao.TipoFatoGerador.FATURAMENTO,
                'base_calculo_comissao': ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_PRODUTOS,
                'aliquota_comissao_padrao': Decimal('5.0000'),
            },
            usuario=self.admin,
        )
        self.versao_vigente = ativar_versao_contrato(v1, usuario=self.admin)

    def test_numeracao_totais_override_auditado_e_isolamento_venda_estoque(self):
        # Override sem justificativa deve ser recusado
        with self.assertRaises(PedidoRepresentacaoError):
            criar_pedido_representacao(
                dados_pedido={
                    'empresa': self.empresa,
                    'representada': self.representada,
                    'cliente': self.cliente_final,
                    'data_emissao': date(2026, 4, 10),
                },
                itens_payload=[
                    {
                        'descricao': 'Válvula Industrial DN50',
                        'quantidade': Decimal('2'),
                        'valor_unitario': Decimal('1000.00'),
                        'aliquota_comissao_override': Decimal('3.5000'),
                        'justificativa_override_comissao': '',
                    }
                ],
                usuario=self.user_operador,
            )

        # Criação válida com 2 itens (um com desconto e override justificado)
        p1 = criar_pedido_representacao(
            dados_pedido={
                'empresa': self.empresa,
                'representada': self.representada,
                'cliente': self.cliente_final,
                'data_emissao': date(2026, 4, 10),
                'numero_pedido_cliente': 'OC-9901',
            },
            itens_payload=[
                {
                    'codigo_item_representada': 'FAB-01',
                    'descricao': 'Válvula Esfera 2 pol',
                    'ncm': '84818095',
                    'unidade': 'PC',
                    'quantidade': Decimal('4'),
                    'valor_unitario': Decimal('250.00'),
                    'desconto_percentual': Decimal('10.0000'),
                    'aliquota_comissao_override': Decimal('4.0000'),
                    'justificativa_override_comissao': 'Acordo pontual aprovado pela representada',
                },
                {
                    'descricao': 'Atuador Pneumático',
                    'quantidade': Decimal('1'),
                    'valor_unitario': Decimal('500.00'),
                },
            ],
            usuario=self.user_operador,
        )
        # 4 * 250 * 0.90 = 900.00 + 500.00 = 1400.00
        self.assertEqual(p1.numero, 'PR-20260410-0001')
        self.assertEqual(p1.valor_total_estimado, Decimal('1400.00'))
        self.assertEqual(p1.contrato_versao_id, self.versao_vigente.pk)
        self.assertTrue(
            PedidoRepresentacaoHistorico.objects.filter(
                pedido=p1,
                tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.OVERRIDE_COMISSAO,
            ).exists()
        )

        # Segundo pedido no mesmo dia incrementa sequencial diário
        p2 = criar_pedido_representacao(
            dados_pedido={
                'empresa': self.empresa,
                'representada': self.representada,
                'cliente': self.cliente_final,
                'data_emissao': date(2026, 4, 10),
            },
            itens_payload=[
                {'descricao': 'Flange Aço Carbono', 'quantidade': Decimal('10'), 'valor_unitario': Decimal('50.00')}
            ],
            usuario=self.user_operador,
        )
        self.assertEqual(p2.numero, 'PR-20260410-0002')

        # Ciclo de vida completo
        p1 = enviar_pedido_representacao(p1, observacao='Enviado por e-mail', usuario=self.user_operador)
        self.assertEqual(p1.status, PedidoRepresentacao.Status.ENVIADO_REPRESENTADA)

        p1 = confirmar_pedido_representacao(
            p1,
            numero_pedido_representada='REP-7788',
            usuario=self.user_operador,
        )
        self.assertEqual(p1.status, PedidoRepresentacao.Status.CONFIRMADO)
        self.assertEqual(p1.numero_pedido_representada, 'REP-7788')

        # Edição bloqueada após confirmação
        with self.assertRaises(PedidoRepresentacaoError):
            atualizar_pedido_representacao(
                p1,
                dados_pedido={'observacoes': 'Tentativa indevida'},
                usuario=self.user_operador,
            )

        p1 = encerrar_pedido_representacao(p1, motivo='Atendimento concluído', usuario=self.user_operador)
        self.assertEqual(p1.status, PedidoRepresentacao.Status.ENCERRADO)

        # Cancelamento exige motivo e funciona em rascunho
        with self.assertRaises(PedidoRepresentacaoError):
            cancelar_pedido_representacao(p2, motivo='', usuario=self.user_operador)
        p2 = cancelar_pedido_representacao(p2, motivo='Cliente desistiu', usuario=self.user_operador)
        self.assertEqual(p2.status, PedidoRepresentacao.Status.CANCELADO)

        # Isolamento estrito: ZERO impacto em PedidoVenda e tabelas de estoque/alocação
        self.assertEqual(PedidoVenda.objects.count(), 0)
        self.assertEqual(AtendimentoEstoque.objects.count(), 0)
        self.assertEqual(AlocacaoAtendimento.objects.count(), 0)
        self.assertEqual(EstoqueCorrida.objects.count(), 0)
        self.assertEqual(EstoqueBarra.objects.count(), 0)

    def test_api_permissoes_transicoes_pdf_timeline_e_auditoria(self):
        # Sem permissão -> 403
        self.client.force_authenticate(self.user_sem_perm)
        self.assertEqual(self.client.get('/api/representacao/pedidos/').status_code, status.HTTP_403_FORBIDDEN)

        # Somente leitura -> 200 GET, 403 POST
        self.client.force_authenticate(self.user_leitor)
        self.assertEqual(self.client.get('/api/representacao/pedidos/').status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post('/api/representacao/pedidos/', {}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Operador -> CRUD + transições + PDF + timeline
        self.client.force_authenticate(self.user_operador)
        resp_create = self.client.post(
            '/api/representacao/pedidos/',
            {
                'empresa': self.empresa.pk,
                'representada': self.representada.pk,
                'cliente': self.cliente_final.pk,
                'data_emissao': '2026-05-02',
                'numero_pedido_cliente': 'PO-555',
                'itens': [
                    {
                        'codigo_item_representada': 'ITM-10',
                        'descricao': 'Válvula Gaveta 4 pol',
                        'ncm': '84818095',
                        'unidade': 'UN',
                        'quantidade': '2.0000',
                        'valor_unitario': '1500.0000',
                        'desconto_percentual': '0',
                    }
                ],
            },
            format='json',
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED, resp_create.data)
        ped_id = resp_create.data['id']
        self.assertEqual(resp_create.data['valor_total_estimado'], '3000.00')
        # Tomador NFS-e vem do contrato (Representada) e NUNCA do cliente final comprador
        self.assertEqual(resp_create.data['tomador_nfse_contrato']['cnpj'], CNPJ_REPRESENTADA)
        self.assertNotEqual(resp_create.data['tomador_nfse_contrato']['cnpj'], CNPJ_CLIENTE_FINAL)

        # Enviar -> Confirmar -> Encerrar
        self.assertEqual(
            self.client.post(f'/api/representacao/pedidos/{ped_id}/enviar/', {}, format='json').status_code,
            status.HTTP_200_OK,
        )
        resp_conf = self.client.post(
            f'/api/representacao/pedidos/{ped_id}/confirmar/',
            {'numero_pedido_representada': 'FAB-2026-88'},
            format='json',
        )
        self.assertEqual(resp_conf.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_conf.data['status'], 'CONFIRMADO')

        # PATCH bloqueado após confirmado
        resp_patch = self.client.patch(
            f'/api/representacao/pedidos/{ped_id}/',
            {'observacoes': 'Bloqueado'},
            format='json',
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_400_BAD_REQUEST)

        # PDF espelho (reportlab, isolado de DANFE/BFR)
        resp_pdf = self.client.get(f'/api/representacao/pedidos/{ped_id}/pdf/')
        self.assertEqual(resp_pdf.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(resp_pdf.content.startswith(b'%PDF-'))

        # Timeline
        resp_tl = self.client.get(f'/api/representacao/pedidos/{ped_id}/timeline/')
        self.assertEqual(resp_tl.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp_tl.data), 3)

        # Auditoria gravada e consultável
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='representacao',
                model_name='pedidorepresentacao',
                object_id=ped_id,
            ).exists()
        )
        self.client.force_authenticate(self.admin)
        resp_aud = self.client.get(
            f'/api/auditoria/objetos/representacao/pedidorepresentacao/{ped_id}/'
        )
        self.assertEqual(resp_aud.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(resp_aud.data['count'], 3)
