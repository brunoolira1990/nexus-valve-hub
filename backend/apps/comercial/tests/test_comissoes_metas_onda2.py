"""Comissões e metas dos vendedores internos — Onda 2 (2026-12-25)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.comercial.models import (
    AjusteComissaoVendedor,
    FaixaComissaoVendedor,
    FaturamentoPedidoVenda,
    FechamentoComissaoVendedor,
    ItemFaturamentoPedidoVenda,
    ItemPedidoVenda,
    MetaVendedor,
    PedidoVenda,
    Vendedor,
)
from apps.comercial.tests.test_converter_proposta_pedido import _produto
from apps.financeiro.models import TituloFinanceiro
from apps.fiscal.models import NFeSaida

User = get_user_model()


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'


class ComissoesMetasOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admincm', 'a@cm.com', 'x')
        self.user_vend = User.objects.create_user('vendcm', 'v@cm.com', 'x')
        self.client = APIClient()
        self.emp = Empresa.objects.create(
            razao_social='Emit CM', cnpj=_cnpj(), uf='SP',
        )
        self.emp2 = Empresa.objects.create(
            razao_social='Emit2 CM', cnpj=_cnpj(), uf='RJ',
        )
        self.cli = Cliente.objects.create(
            razao_social='Cli CM', cnpj=_cnpj(), uf='SP',
        )
        self.vend = Vendedor.objects.create(
            nome='Vendedor Interno CM', tipo=Vendedor.Tipo.INTERNO,
            comissao_percentual=Decimal('2.00'), usuario=self.user_vend,
            empresa=self.emp, ativo=True,
        )
        self.outro = Vendedor.objects.create(
            nome='Outro Interno CM', tipo=Vendedor.Tipo.INTERNO,
            comissao_percentual=Decimal('1.00'), empresa=self.emp, ativo=True,
        )
        self.hoje = date.today()
        self.competencia = self.hoje.strftime('%Y-%m')
        self.produto = _produto()

    def _faturar(self, vendedor, valor, frete='0', empresa=None, quando=None):
        pedido = PedidoVenda.objects.create(
            numero=f'PED-CM-{uuid.uuid4().hex[:8]}', cliente=self.cli,
            empresa_emitente=empresa or self.emp, data=self.hoje,
            vendedor_ref=vendedor, valor_total=Decimal(valor),
        )
        item = ItemPedidoVenda.objects.create(
            pedido=pedido, produto=self.produto, quantidade=Decimal('1'),
            valor_unitario=Decimal(valor),
        )
        fat = FaturamentoPedidoVenda.objects.create(
            pedido=pedido,
            status=FaturamentoPedidoVenda.Status.GERADO_NFE,
            valor_frete=Decimal(frete),
            nfe_saida_gerada_em=quando or timezone.now(),
        )
        ItemFaturamentoPedidoVenda.objects.create(
            faturamento=fat, item_pedido=item, produto=self.produto,
            quantidade=Decimal('1'), valor_unitario=Decimal(valor),
            valor_total=Decimal(valor),
        )
        return fat

    def test_painel_meta_faixa_e_ranking(self):
        MetaVendedor.objects.create(
            vendedor=self.vend, empresa=self.emp,
            competencia=self.hoje.replace(day=1),
            valor_meta=Decimal('10000.00'),
        )
        MetaVendedor.objects.create(
            vendedor=None, empresa=self.emp,
            competencia=self.hoje.replace(day=1),
            valor_meta=Decimal('30000.00'),
        )
        FaixaComissaoVendedor.objects.create(
            vendedor=self.vend, empresa=self.emp,
            atingimento_minimo_percentual=Decimal('100'),
            comissao_percentual=Decimal('3.00'),
        )
        # 12.000 de itens - 2.000 de frete = 10.000 de base = 100% da meta.
        self._faturar(self.vend, '12000.00', frete='2000.00')
        self._faturar(self.outro, '5000.00')

        self.client.force_authenticate(self.admin)
        r = self.client.get('/api/vendedores/painel-comissoes/', {
            'competencia': self.competencia,
        })
        self.assertEqual(r.status_code, 200, r.data)
        linhas = {l['vendedor_id']: l for l in r.data['linhas']}
        linha = linhas[self.vend.pk]
        self.assertEqual(linha['posicao'], 1)
        self.assertEqual(linha['base_faturada'], '10000.00')
        self.assertEqual(linha['atingimento_percentual'], '100.00')
        self.assertEqual(linha['comissao_percentual_aplicado'], '3.00')
        self.assertEqual(linha['comissao_liquida'], '300.00')
        self.assertEqual(linhas[self.outro.pk]['comissao_liquida'], '50.00')
        self.assertEqual(r.data['vendedores_bateram_meta'], 1)
        equipe = r.data['metas_equipe'][0]
        self.assertEqual(equipe['base_faturada'], '15000.00')
        self.assertEqual(equipe['atingimento_percentual'], '50.00')

    def test_vendedor_ve_so_o_dele_e_nao_escreve(self):
        self._faturar(self.vend, '10000.00')
        self._faturar(self.outro, '10000.00')
        self.client.force_authenticate(self.user_vend)
        r = self.client.get('/api/vendedores/painel-comissoes/', {
            'competencia': self.competencia,
        })
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(
            [l['vendedor_id'] for l in r.data['linhas']], [self.vend.pk],
        )
        r = self.client.post('/api/vendedores/metas/', {
            'vendedor_id': self.vend.pk, 'empresa_id': self.emp.pk,
            'competencia': self.competencia, 'valor_meta': '1.00',
        }, format='json')
        self.assertEqual(r.status_code, 403)
        r = self.client.post('/api/vendedores/fechar-comissao/', {
            'vendedor_id': self.vend.pk, 'empresa_id': self.emp.pk,
            'competencia': self.competencia,
        }, format='json')
        self.assertEqual(r.status_code, 403)

    def test_fechamento_gera_titulo_e_e_idempotente(self):
        self._faturar(self.vend, '10000.00')
        self.client.force_authenticate(self.admin)
        payload = {
            'vendedor_id': self.vend.pk, 'empresa_id': self.emp.pk,
            'competencia': self.competencia,
        }
        r = self.client.post(
            '/api/vendedores/fechar-comissao/', payload, format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['comissao_liquida'], '200.00')
        titulo_id = r.data['titulo_financeiro_id']
        self.assertTrue(titulo_id)
        titulo = TituloFinanceiro.objects.get(pk=titulo_id)
        self.assertEqual(titulo.tipo, TituloFinanceiro.Tipo.PAGAR)
        self.assertEqual(titulo.valor_original, Decimal('200.00'))
        self.assertEqual(titulo.empresa_id, self.emp.pk)
        self.assertEqual(
            titulo.origem_tipo,
            TituloFinanceiro.OrigemTipo.COMISSAO_VENDEDOR,
        )
        # Fechar de novo devolve o mesmo, sem duplicar título.
        r = self.client.post(
            '/api/vendedores/fechar-comissao/', payload, format='json',
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(FechamentoComissaoVendedor.objects.count(), 1)
        self.assertEqual(
            TituloFinanceiro.objects.filter(
                origem_tipo=TituloFinanceiro.OrigemTipo.COMISSAO_VENDEDOR,
            ).count(),
            1,
        )

    def test_estorno_cancelamento_mes_seguinte_e_devolucao_manual(self):
        mes_passado = (self.hoje.replace(day=1) - timedelta(days=1))
        quando = timezone.make_aware(
            timezone.datetime(mes_passado.year, mes_passado.month, 15, 12),
        )
        fat = self._faturar(self.vend, '10000.00', quando=quando)
        nfe = NFeSaida.objects.create(
            numero='123', cliente=self.cli, data=mes_passado,
            valor_total=Decimal('10000.00'), status='CANCELADA',
            cancelada_em=timezone.now(),
        )
        fat.nfe_saida = nfe
        fat.save(update_fields=['nfe_saida'])

        self.client.force_authenticate(self.admin)
        r = self.client.get('/api/vendedores/painel-comissoes/', {
            'competencia': self.competencia,
        })
        self.assertEqual(r.status_code, 200, r.data)
        linha = [l for l in r.data['linhas']
                 if l['vendedor_id'] == self.vend.pk][0]
        # Estorno de 2% sobre 10.000 no mês do cancelamento.
        self.assertEqual(linha['total_estornos'], '-200.00')
        self.assertEqual(linha['comissao_liquida'], '-200.00')
        # Idempotente: ler de novo não duplica o estorno.
        self.client.get('/api/vendedores/painel-comissoes/', {
            'competencia': self.competencia,
        })
        self.assertEqual(
            AjusteComissaoVendedor.objects.filter(
                tipo=AjusteComissaoVendedor.Tipo.ESTORNO_CANCELAMENTO,
            ).count(),
            1,
        )
        # Devolução manual.
        r = self.client.post('/api/vendedores/ajuste-comissao/', {
            'vendedor_id': self.vend.pk, 'empresa_id': self.emp.pk,
            'competencia': self.competencia, 'tipo': 'ESTORNO_DEVOLUCAO',
            'valor': '-50.00', 'descricao': 'Devolução parcial',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.get('/api/vendedores/extrato-comissao/', {
            'competencia': self.competencia, 'vendedor_id': self.vend.pk,
        })
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['total_comissao_liquida'], '-250.00')

    def test_escopo_empresa_e_meta_por_empresa(self):
        self._faturar(self.vend, '10000.00', empresa=self.emp)
        self._faturar(self.vend, '4000.00', empresa=self.emp2)
        self.client.force_authenticate(self.admin)
        r = self.client.get(
            '/api/vendedores/painel-comissoes/',
            {'competencia': self.competencia},
            HTTP_X_EMPRESA_ID=str(self.emp2.pk),
        )
        self.assertEqual(r.status_code, 200, r.data)
        linhas = [l for l in r.data['linhas']
                  if l['vendedor_id'] == self.vend.pk]
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0]['empresa_id'], self.emp2.pk)
        self.assertEqual(linhas[0]['base_faturada'], '4000.00')

    def test_meta_e_faixa_cadastro_via_api(self):
        self.client.force_authenticate(self.admin)
        r = self.client.post('/api/vendedores/metas/', {
            'vendedor_id': self.vend.pk, 'empresa_id': self.emp.pk,
            'competencia': self.competencia, 'valor_meta': '20000.00',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        # Upsert atualiza, não duplica.
        r = self.client.post('/api/vendedores/metas/', {
            'vendedor_id': self.vend.pk, 'empresa_id': self.emp.pk,
            'competencia': self.competencia, 'valor_meta': '25000.00',
        }, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(MetaVendedor.objects.count(), 1)
        r = self.client.post('/api/vendedores/faixas-comissao/', {
            'vendedor_id': self.vend.pk,
            'atingimento_minimo_percentual': '120',
            'comissao_percentual': '4.00',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        faixa_id = r.data['id']
        r = self.client.delete(f'/api/vendedores/faixas-comissao/{faixa_id}/')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(
            FaixaComissaoVendedor.objects.get(pk=faixa_id).ativo,
        )
