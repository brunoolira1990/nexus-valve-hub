"""Onda 2, Modulo 7 - estoque avancado: painel, reserva, inventario, escopo."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.comercial.models import ItemPedidoVenda, PedidoVenda
from apps.corridas.models import Corrida
from apps.fiscal.models import (
    DepositoEstoque,
    EstoqueCorrida,
    ItemNFeSaida,
    LocalizacaoEstoque,
    MovimentacaoEstoqueManual,
    NFeSaida,
    ParametroEstoqueProduto,
    ReservaEstoque,
    StatusReservaEstoque,
)
from apps.produtos.models import Produto

User = get_user_model()


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


class EstoqueAvancadoOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminm7', 'a@m7.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.emp = Empresa.objects.create(razao_social='Nexus M7', cnpj=_cnpj(), uf='SP')
        self.emp2 = Empresa.objects.create(razao_social='Outra M7', cnpj=_cnpj(), uf='RJ')
        self.cli = Cliente.objects.create(
            razao_social='Cliente M7', nome_fantasia='Cliente M7', cnpj=_cnpj(), uf='SP',
        )
        self.forn = Fornecedor.objects.create(
            razao_social='Fornecedor M7', cnpj=_cnpj(), uf='SP',
        )
        self.produto = Produto.objects.create(
            descricao='Valvula esfera M7', figura='M7-001',
            unidade='UN', preco_custo=Decimal('100'), preco_venda=Decimal('200'),
            estoque_minimo=Decimal('5'),
        )
        self.produto2 = Produto.objects.create(
            descricao='Flange M7 sem giro', figura='M7-002',
            unidade='UN', preco_custo=Decimal('10'), preco_venda=Decimal('20'),
        )
        self.corrida = Corrida.objects.create(
            numero='COR-M7-1', produto=self.produto, fornecedor=self.forn,
            data_recebimento=date.today() - timedelta(days=400),
        )
        self.corrida2 = Corrida.objects.create(
            numero='COR-M7-2', produto=self.produto2, fornecedor=self.forn,
            data_recebimento=date.today() - timedelta(days=400),
        )
        self.deposito = DepositoEstoque.objects.create(
            empresa=self.emp, codigo='MAT', nome='Matriz',
        )
        self.localizacao = LocalizacaoEstoque.objects.create(
            deposito=self.deposito, codigo='R1-P2', descricao='Rua 1 prateleira 2',
        )
        EstoqueCorrida.objects.create(
            produto=self.produto, corrida=self.corrida, saldo=Decimal('8'),
            empresa=self.emp, deposito=self.deposito, localizacao=self.localizacao,
        )
        EstoqueCorrida.objects.create(
            produto=self.produto2, corrida=self.corrida2, saldo=Decimal('50'),
        )
        ParametroEstoqueProduto.objects.create(
            empresa=self.emp, produto=self.produto,
            deposito_padrao=self.deposito, localizacao_padrao=self.localizacao,
            estoque_minimo=Decimal('5'), estoque_maximo=Decimal('40'),
            ponto_pedido=Decimal('10'), lead_time_dias=7, lote_compra=Decimal('6'),
        )
        self.pedido = PedidoVenda.objects.create(
            numero='PED-M7-001', cliente=self.cli, empresa_emitente=self.emp,
            data=date.today(),
        )
        self.item_pedido = ItemPedidoVenda.objects.create(
            pedido=self.pedido, produto=self.produto,
            quantidade=Decimal('3'), valor_unitario=Decimal('200'),
        )

    def test_painel_kpis_abc_alertas_idade_e_deposito(self):
        resp = self.client.get(
            '/api/estoque-avancado/painel/', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        # 8x100 + 50x10 = 1300 de custo; produto M7-001 e classe A.
        self.assertEqual(dados['kpis']['valor_estoque_custo'], '1300.00')
        self.assertEqual(dados['kpis']['produtos_com_saldo'], 2)
        self.assertEqual(dados['kpis']['abaixo_ponto_pedido'], 1)
        self.assertEqual(dados['kpis']['sem_giro_365_dias'], 1)
        self.assertEqual(dados['kpis']['idade_media_ponderada_dias'], 400)
        abc = {linha['codigo']: linha for linha in dados['curva_abc']}
        self.assertEqual(abc['M7-001']['classe_abc'], 'A')
        alertas = dados['alertas_reposicao']
        self.assertEqual(len(alertas), 1)
        self.assertEqual(alertas[0]['codigo'], 'M7-001')
        # Sugestao: alvo maximo 40 - disponivel 8 = 32, arredonda p/ lote 6 => 36.
        self.assertEqual(alertas[0]['sugestao_compra'], '36.000')
        depositos = {d['deposito']: d for d in dados['saldos_por_deposito']}
        self.assertIn('MAT — Matriz', depositos)
        self.assertEqual(depositos['MAT — Matriz']['localizacoes'], ['R1-P2'])
        faixas = {f['faixa']: f for f in dados['idade_estoque']}
        self.assertEqual(faixas['acima_365']['valor_custo'], '1300.00')

    def test_reserva_respeita_disponivel_e_ciclo_de_vida(self):
        resp = self.client.post('/api/estoque-avancado/reservas/', {
            'produto': self.produto.id, 'corrida': self.corrida.id,
            'deposito': self.deposito.id, 'pedido_venda': self.pedido.id,
            'item_pedido_venda': self.item_pedido.id, 'quantidade': '3',
        }, format='json', HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 201, resp.content)
        reserva = resp.json()
        self.assertEqual(reserva['cliente'], self.cli.id)
        self.assertEqual(reserva['pedido_venda_numero'], 'PED-M7-001')
        self.assertEqual(reserva['status'], 'ATIVA')

        # Disponivel agora e 5: reservar 6 tem que recusar.
        resp = self.client.post('/api/estoque-avancado/reservas/', {
            'produto': self.produto.id, 'quantidade': '6',
        }, format='json', HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 400, resp.content)

        resp = self.client.post(
            f"/api/estoque-avancado/reservas/{reserva['id']}/consumir/", {},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['status'], 'CONSUMIDA')
        # Encerrar de novo e recusado.
        resp = self.client.post(
            f"/api/estoque-avancado/reservas/{reserva['id']}/cancelar/", {},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 400)

    def test_reserva_vencida_expira_e_libera_disponivel(self):
        ReservaEstoque.objects.create(
            empresa=self.emp, produto=self.produto, quantidade=Decimal('8'),
            validade=date.today() - timedelta(days=1),
        )
        resp = self.client.get(
            '/api/estoque-avancado/reservas/resumo/',
            HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.json()['expiradas'], 1)
        self.assertEqual(
            ReservaEstoque.objects.get().status, StatusReservaEstoque.EXPIRADA,
        )

    def test_inventario_rotativo_divergencia_e_ajuste_rastreavel(self):
        resp = self.client.post('/api/estoque-avancado/inventarios/', {
            'titulo': 'Rotativo valvulas M7', 'deposito': self.deposito.id,
            'responsavel': 'Almoxarifado',
        }, format='json', HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 201, resp.content)
        inventario_id = resp.json()['id']
        self.assertEqual(resp.json()['empresa'], self.emp.id)

        resp = self.client.post(
            f'/api/estoque-avancado/inventarios/{inventario_id}/gerar-itens/', {},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.json()['itens_criados'], 1)  # so o deposito MAT

        itens = self.client.get(
            f'/api/estoque-avancado/inventarios/{inventario_id}/itens/',
            HTTP_X_EMPRESA_ID=str(self.emp.id),
        ).json()
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]['saldo_sistema'], '8.000')

        resp = self.client.post(
            f'/api/estoque-avancado/inventarios/{inventario_id}/contar/',
            {'item_id': itens[0]['id'], 'quantidade_contada': '6'},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['divergencia'], '-2.000')

        # Ajuste antes de concluir e recusado; saldo intacto.
        resp = self.client.post(
            f'/api/estoque-avancado/inventarios/{inventario_id}/aplicar-ajustes/', {},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            EstoqueCorrida.objects.get(produto=self.produto).saldo, Decimal('8'),
        )

        self.client.post(
            f'/api/estoque-avancado/inventarios/{inventario_id}/concluir/', {},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        resp = self.client.post(
            f'/api/estoque-avancado/inventarios/{inventario_id}/aplicar-ajustes/', {},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['ajustes_aplicados'], 1)
        self.assertEqual(
            EstoqueCorrida.objects.get(produto=self.produto).saldo, Decimal('6'),
        )
        mov = MovimentacaoEstoqueManual.objects.get()
        self.assertEqual(mov.quantidade_assinada, Decimal('-2'))
        self.assertEqual(mov.saldo_antes, Decimal('8'))
        self.assertEqual(mov.saldo_depois, Decimal('6'))

        # Kardex enxerga o ajuste como natureza AJUSTE.
        kardex = self.client.get('/api/estoque/kardex/', {'natureza': 'AJUSTE'})
        self.assertEqual(kardex.status_code, 200, kardex.content)
        resultados = kardex.json()['results']
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]['quantidade_assinada'], '-2.000')
        self.assertEqual(kardex.json()['resumo']['ajustes'], '-2.000')

        # Aplicar de novo e recusado (idempotencia).
        resp = self.client.post(
            f'/api/estoque-avancado/inventarios/{inventario_id}/aplicar-ajustes/', {},
            format='json', HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 400)

    def test_movimentacao_manual_e_transferencia(self):
        resp = self.client.post('/api/estoque-avancado/movimentacoes/', {
            'produto': self.produto.id, 'corrida': self.corrida.id,
            'tipo': 'ENTRADA_MANUAL', 'quantidade': '2',
            'motivo': 'Sobrou de obra M7',
        }, format='json', HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(
            EstoqueCorrida.objects.get(produto=self.produto).saldo, Decimal('10'),
        )
        deposito2 = DepositoEstoque.objects.create(
            empresa=self.emp, codigo='GAL', nome='Galpao',
        )
        resp = self.client.post('/api/estoque-avancado/movimentacoes/', {
            'produto': self.produto.id, 'corrida': self.corrida.id,
            'tipo': 'TRANSFERENCIA', 'quantidade': '0',
            'deposito': deposito2.id, 'motivo': 'Mudou de galpao',
        }, format='json', HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 201, resp.content)
        linha = EstoqueCorrida.objects.get(produto=self.produto)
        self.assertEqual(linha.saldo, Decimal('10'))
        self.assertEqual(linha.deposito_id, deposito2.id)

    def test_escopo_empresa_e_cadastro_deposito_localizacao_parametro(self):
        resp = self.client.post('/api/estoque-avancado/depositos/', {
            'codigo': 'TER', 'nome': 'Terceiros',
        }, format='json', HTTP_X_EMPRESA_ID=str(self.emp2.id))
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['empresa'], self.emp2.id)

        lista_emp = self.client.get(
            '/api/estoque-avancado/depositos/', HTTP_X_EMPRESA_ID=str(self.emp.id),
        ).json()
        codigos = [d['codigo'] for d in lista_emp.get('results', lista_emp)]
        self.assertEqual(codigos, ['MAT'])

        resp = self.client.post('/api/estoque-avancado/parametros/', {
            'produto': self.produto2.id, 'estoque_minimo': '10',
            'estoque_maximo': '5',
        }, format='json', HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 400)  # maximo < minimo

    def test_giro_por_saidas_nfe(self):
        nfe = NFeSaida.objects.create(
            numero='900-M7', cliente=self.cli, data=date.today(),
            efeitos_autorizacao_aplicados_em=timezone.now(),
            modo_atendimento_estoque='IMEDIATO',
        )
        ItemNFeSaida.objects.create(
            nf=nfe, produto=self.produto, quantidade=Decimal('4'),
            valor=Decimal('200'), corrida=self.corrida,
        )
        dados = self.client.get(
            '/api/estoque-avancado/painel/', HTTP_X_EMPRESA_ID=str(self.emp.id),
        ).json()
        linha = [p for p in dados['curva_abc'] if p['codigo'] == 'M7-001'][0]
        self.assertEqual(linha['saidas_90_dias'], '4.000')
        # Giro anualizado: 4*4/8 = 2.00; cobertura 8/(4/90)=180 dias.
        self.assertEqual(linha['giro_anual'], '2.00')
        self.assertEqual(linha['cobertura_dias'], 180)
