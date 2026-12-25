"""Multiempresa total — BI, busca global e auditoria respeitam a empresa ativa.

Prova de isolamento com segunda empresa de teste: KPIs do BI, resultados da
busca global e eventos de auditoria não misturam empresas; consolidado
('todas') soma; usuário restrito (RBAC) não vaza empresa proibida.
"""

from __future__ import annotations

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.comercial.models import PedidoCompra, PedidoVenda
from apps.core.busca_global import executar_busca_global
from apps.core.models import UsuarioEmpresaAcesso
from apps.financeiro.models import TituloFinanceiro
from apps.financeiro.resumo import montar_resumo_financeiro
from nexus_erp.dashboard_filters import parse_dashboard_filters

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_TESTE = '11.111.111/0001-11'


class MultiempresaTotalBITests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('me_total_admin', 'a@test.com', 'x')
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS, uf='SP'
        )
        self.outra = Empresa.objects.create(
            razao_social='Empresa Teste Multiempresa', cnpj=CNPJ_TESTE, uf='SP'
        )
        self.cliente = Cliente.objects.create(
            razao_social='Cliente ME Total', cnpj='22.222.222/0001-22', uf='SP'
        )
        self.hoje = timezone.localdate()
        PedidoVenda.objects.create(
            numero='PV-ME-NEXUS', cliente=self.cliente, empresa_emitente=self.nexus,
            data=self.hoje, status='ABERTO', valor_total=Decimal('1000.00'),
        )
        PedidoVenda.objects.create(
            numero='PV-ME-OUTRA', cliente=self.cliente, empresa_emitente=self.outra,
            data=self.hoje, status='ABERTO', valor_total=Decimal('2000.00'),
        )
        fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor ME Total', cnpj='33.333.333/0001-33', uf='SP'
        )
        PedidoCompra.objects.create(
            numero='PC-ME-NEXUS', empresa=self.nexus, fornecedor=fornecedor, data=self.hoje,
            status='ABERTO', valor_total=Decimal('300.00'),
        )
        PedidoCompra.objects.create(
            numero='PC-ME-OUTRA', empresa=self.outra, fornecedor=fornecedor, data=self.hoje,
            status='ABERTO', valor_total=Decimal('400.00'),
        )
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def _kpis(self, modulo, **kwargs):
        resp = self.client.get(f'/api/dashboard/{modulo}/', **kwargs)
        self.assertEqual(resp.status_code, 200, resp.content)
        return {k['id']: k for k in resp.json()['kpis']}

    def test_bi_comercial_header_isola_empresa(self):
        kpis = self._kpis('comercial', HTTP_X_EMPRESA_ID=str(self.outra.pk))
        # Só o pedido da outra empresa entra nos abertos.
        self.assertEqual(kpis['pedidos_abertos']['valor'], 1)

    def test_bi_comercial_consolidado_soma(self):
        kpis = self._kpis('comercial', HTTP_X_EMPRESA_ID='todas')
        self.assertGreaterEqual(kpis['pedidos_abertos']['valor'], 2)

    def test_bi_compras_isola_pedido_compra_por_empresa(self):
        kpis = self._kpis('compras', HTTP_X_EMPRESA_ID=str(self.nexus.pk))
        self.assertEqual(kpis['pc_abertos']['valor'], 1)
        self.assertEqual(Decimal(str(kpis['valor_aberto_compras']['valor'])), Decimal('300.00'))

    def test_parse_filtros_header_e_consolidado(self):
        f = parse_dashboard_filters({}, empresa_header=str(self.outra.pk))
        self.assertEqual(f.empresa_id, self.outra.pk)
        f = parse_dashboard_filters({}, empresa_header='todas')
        self.assertIsNone(f.empresa_id)
        # Slicer do BI tem precedência sobre o header.
        f = parse_dashboard_filters({'empresa_id': str(self.nexus.pk)}, empresa_header=str(self.outra.pk))
        self.assertEqual(f.empresa_id, self.nexus.pk)

    def test_usuario_restrito_nao_ve_outra_empresa_no_bi(self):
        restrito = get_user_model().objects.create_user('me_total_restrito', 'r@test.com', 'x')
        from django.contrib.auth.models import Permission

        restrito.user_permissions.add(
            Permission.objects.get(codename='view_pedidovenda')
        )
        UsuarioEmpresaAcesso.objects.create(
            usuario=restrito, empresa=self.nexus, papel=UsuarioEmpresaAcesso.Papel.ADMIN
            if hasattr(UsuarioEmpresaAcesso, 'Papel') else 'admin',
        )
        self.client.force_authenticate(restrito)
        # Pedir empresa proibida = 403.
        resp = self.client.get('/api/dashboard/comercial/', HTTP_X_EMPRESA_ID=str(self.outra.pk))
        self.assertEqual(resp.status_code, 403)
        # Consolidado do restrito só soma as permitidas.
        kpis = self._kpis('comercial', HTTP_X_EMPRESA_ID='todas')
        self.assertEqual(kpis['pedidos_abertos']['valor'], 1)

    def test_busca_global_isola_documentos_por_empresa(self):
        res = executar_busca_global('PV-ME', empresas_ids=(self.outra.pk,))
        titulos = [r['titulo'] for r in res['resultados']]
        self.assertTrue(any('PV-ME-OUTRA' in t for t in titulos))
        self.assertFalse(any('PV-ME-NEXUS' in t for t in titulos))
        res_todas = executar_busca_global('PV-ME', empresas_ids=None)
        titulos_todas = [r['titulo'] for r in res_todas['resultados']]
        self.assertTrue(any('PV-ME-NEXUS' in t for t in titulos_todas))

    def test_resumo_financeiro_por_empresa(self):
        TituloFinanceiro.objects.create(
            empresa=self.nexus, tipo=TituloFinanceiro.Tipo.RECEBER, numero='CR-ME-NEXUS',
            cliente=self.cliente, data_emissao=self.hoje, data_vencimento=self.hoje,
            valor_original=Decimal('500.00'), valor_aberto=Decimal('500.00'),
            status=TituloFinanceiro.Status.EM_ABERTO,
        )
        TituloFinanceiro.objects.create(
            empresa=self.outra, tipo=TituloFinanceiro.Tipo.RECEBER, numero='CR-ME-OUTRA',
            cliente=self.cliente, data_emissao=self.hoje, data_vencimento=self.hoje,
            valor_original=Decimal('700.00'), valor_aberto=Decimal('700.00'),
            status=TituloFinanceiro.Status.EM_ABERTO,
        )
        resumo = montar_resumo_financeiro(empresas_ids=(self.outra.pk,))
        self.assertEqual(Decimal(resumo['receber']['em_aberto']['valor']), Decimal('700.00'))
        resumo_todas = montar_resumo_financeiro()
        self.assertEqual(Decimal(resumo_todas['receber']['em_aberto']['valor']), Decimal('1200.00'))

    def test_auditoria_filtra_por_empresa(self):
        RegistroAuditoria.objects.create(
            empresa=self.nexus, app_label='comercial', model_name='pedidovenda',
            object_id=1, operacao='CREATE', alteracoes={},
        )
        RegistroAuditoria.objects.create(
            empresa=self.outra, app_label='comercial', model_name='pedidovenda',
            object_id=2, operacao='CREATE', alteracoes={},
        )
        RegistroAuditoria.objects.create(
            empresa=None, app_label='cadastros', model_name='cliente',
            object_id=3, operacao='CREATE', alteracoes={},
        )
        from apps.auditoria.views import _qs_no_escopo

        class _Req:
            user = self.admin
            headers = {'X-Empresa-Id': str(self.outra.pk)}
            META = {}
            query_params = {}

        ids = set(_qs_no_escopo(_Req()).values_list('object_id', flat=True))
        # Evento da outra empresa + compartilhado (sem empresa); Nexus fora.
        self.assertIn(2, ids)
        self.assertNotIn(1, ids)
