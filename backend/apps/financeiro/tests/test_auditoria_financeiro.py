"""Etapa 5, item 4 — financeiro na auditoria central.

Cobre: escopo, criação/edição/cancelamento/exclusão de título, baixa e
estorno, crédito (criar/aplicar/cancelar), conciliação (importar, vincular,
desvincular, ignorar, ponte), rateio (definir/remover), geração de contas a
pagar da apuração, mascaramento e consulta do histórico pela API.
Banco isolado, sem dados visíveis no app.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.apuracao_fiscal.models import ApuracaoFiscal
from apps.auditoria.escopo import MODELOS_AUDITADOS
from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.financeiro.conciliacao import (
    criar_ponte,
    desvincular_lancamento,
    ignorar_lancamento,
    importar_extrato,
    vincular_lancamento,
)
from apps.financeiro.constants import FormaPagamentoCodigo
from apps.financeiro.models import (
    CategoriaFinanceira,
    CentroCusto,
    ContaFinanceira,
    LancamentoExtrato,
    TituloFinanceiro,
)
from apps.financeiro.serializers import (
    ContaFinanceiraSerializer,
    TituloFinanceiroSerializer,
)
from apps.financeiro.services.apuracao_fiscal import gerar_contas_pagar_apuracao
from apps.financeiro.services.baixa import estornar_baixa_financeira, registrar_baixa_financeira
from apps.financeiro.services.credito import (
    aplicar_credito_em_titulo,
    cancelar_credito_financeiro,
    criar_credito_financeiro,
)
from apps.financeiro.services.rateio import substituir_rateios
from apps.financeiro.services.titulo import (
    cancelar_titulo_financeiro,
    criar_titulo_financeiro,
    excluir_titulo_financeiro,
)

CSV_AMOSTRA = (
    'data;descricao;valor;documento\n'
    '05/12/2026;Recebimento NF 100;500,00;NF100\n'
    '06/12/2026;Pagamento NF 200;-200,00;NF200\n'
    '07/12/2026;Tarifa bancaria;-12,50;\n'
)


def _registros(model_name, object_id=None, acao=None):
    qs = RegistroAuditoria.objects.filter(app_label='financeiro', model_name=model_name)
    if object_id is not None:
        qs = qs.filter(object_id=object_id)
    if acao is not None:
        qs = qs.filter(acao=acao)
    return qs.order_by('id')


class AuditoriaFinanceiroTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fin_aud', 'aud@test.com', 'x')
        self.cliente = Cliente.objects.create(razao_social='Cliente Auditoria', cnpj='39053344705')
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor Auditoria', cnpj='59443075000120'
        )
        self.conta = ContaFinanceira.objects.create(nome='Conta Auditoria', tipo='CAIXA')
        self.dia = date(2026, 12, 5)

    def _titulo_receber(self, valor='500.00', **kwargs):
        return criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cliente.pk,
            data_emissao=self.dia,
            data_vencimento=self.dia,
            valor_original=Decimal(valor),
            usuario=self.user,
            **kwargs,
        )

    def _titulo_pagar(self, valor='200.00', **kwargs):
        return criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.fornecedor.pk,
            data_emissao=self.dia,
            data_vencimento=self.dia,
            valor_original=Decimal(valor),
            usuario=self.user,
            **kwargs,
        )

    # -- escopo -------------------------------------------------------------
    def test_escopo_inclui_financeiro_e_exclui_eventos(self):
        for model in (
            'contafinanceira', 'categoriafinanceira', 'centrocusto',
            'titulofinanceiro', 'parcelafinanceira', 'creditofinanceiro',
            'baixafinanceira', 'rateiofinanceiro', 'extratobancario',
            'lancamentoextrato', 'conciliacaovinculo',
        ):
            self.assertIn(('financeiro', model), MODELOS_AUDITADOS)
        self.assertNotIn(('financeiro', 'financeiroevento'), MODELOS_AUDITADOS)
        self.assertNotIn(('financeiro', 'creditofinanceiroevento'), MODELOS_AUDITADOS)

    # -- titulo -------------------------------------------------------------
    def test_criar_titulo_registra_create_com_valores(self):
        titulo = self._titulo_receber(observacoes='obs secreta do titulo')
        regs = list(_registros('titulofinanceiro', titulo.pk, 'titulo_criado'))
        self.assertEqual(len(regs), 1)
        reg = regs[0]
        self.assertEqual(reg.operacao, 'CREATE')
        self.assertEqual(reg.ator_id, self.user.pk)
        self.assertEqual(reg.alteracoes['valor_original']['depois'], '500.00')
        self.assertEqual(reg.alteracoes['numero']['depois'], titulo.numero)
        # observacoes mascarada: sem valor bruto
        self.assertEqual(reg.alteracoes['observacoes'], {'sensivel': True, 'alterado': True})
        self.assertNotIn('obs secreta', str(reg.alteracoes))
        # parcela unica tambem auditada
        parcela = titulo.parcelas.get()
        self.assertEqual(_registros('parcelafinanceira', parcela.pk, 'parcela_criada').count(), 1)

    def test_editar_titulo_registra_antes_depois(self):
        titulo = self._titulo_pagar()
        ser = TituloFinanceiroSerializer(
            titulo,
            data={'data_vencimento': '2026-12-20', 'descricao': 'nova descricao'},
            partial=True,
            context={'request': SimpleNamespace(user=self.user)},
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        ser.save()
        regs = list(_registros('titulofinanceiro', titulo.pk, 'titulo_editado'))
        self.assertEqual(len(regs), 1)
        alt = regs[0].alteracoes
        self.assertEqual(alt['data_vencimento']['antes'], '2026-12-05')
        self.assertEqual(alt['data_vencimento']['depois'], '2026-12-20')
        self.assertEqual(alt['descricao'], {'sensivel': True, 'alterado': True})
        self.assertNotIn('nova descricao', str(alt))

    def test_cancelar_e_excluir_titulo(self):
        titulo = self._titulo_pagar()
        cancelar_titulo_financeiro(titulo, motivo='motivo sigiloso', usuario=self.user)
        regs = list(_registros('titulofinanceiro', titulo.pk, 'titulo_cancelado'))
        self.assertEqual(len(regs), 1)
        self.assertEqual(regs[0].alteracoes['cancelado']['depois'], True)
        self.assertEqual(regs[0].alteracoes['status']['depois'], 'CANCELADO')
        self.assertNotIn('motivo sigiloso', str(regs[0].alteracoes))

        outro = self._titulo_pagar()
        outro_id = outro.pk
        excluir_titulo_financeiro(outro, motivo='lancamento errado', usuario=self.user)
        self.assertFalse(TituloFinanceiro.objects.filter(pk=outro_id).exists())
        regs = list(_registros('titulofinanceiro', outro_id, 'titulo_excluido'))
        self.assertEqual(len(regs), 1)
        self.assertEqual(regs[0].operacao, 'DELETE')

    # -- baixa / estorno ------------------------------------------------------
    def test_baixa_e_estorno_registram_titulo_baixa_e_parcela(self):
        titulo = self._titulo_receber()
        baixa = registrar_baixa_financeira(
            titulo,
            data_baixa=self.dia,
            valor=Decimal('500.00'),
            forma_pagamento_codigo=FormaPagamentoCodigo.OUTROS,
            conta_financeira_id=self.conta.pk,
            usuario=self.user,
        )
        self.assertEqual(_registros('baixafinanceira', baixa.pk, 'baixa_registrada').count(), 1)
        regs_titulo = list(_registros('titulofinanceiro', titulo.pk, 'baixa_registrada'))
        self.assertEqual(len(regs_titulo), 1)
        alt = regs_titulo[0].alteracoes
        self.assertEqual(alt['valor_aberto']['antes'], '500.00')
        self.assertEqual(Decimal(alt['valor_aberto']['depois']), Decimal('0'))
        self.assertEqual(alt['status']['depois'], 'RECEBIDO')
        parcela = titulo.parcelas.get()
        self.assertEqual(_registros('parcelafinanceira', parcela.pk, 'baixa_registrada').count(), 1)

        estornar_baixa_financeira(baixa, motivo='estorno sigiloso', usuario=self.user)
        regs_baixa = list(_registros('baixafinanceira', baixa.pk, 'baixa_estornada'))
        self.assertEqual(len(regs_baixa), 1)
        self.assertEqual(regs_baixa[0].alteracoes['estornada']['depois'], True)
        self.assertNotIn('estorno sigiloso', str(regs_baixa[0].alteracoes))
        regs_titulo = list(_registros('titulofinanceiro', titulo.pk, 'baixa_estornada'))
        self.assertEqual(regs_titulo[0].alteracoes['valor_aberto']['depois'], '500.00')

    # -- credito --------------------------------------------------------------
    def test_credito_criar_aplicar_cancelar(self):
        credito = criar_credito_financeiro(
            tipo='CLIENTE',
            cliente_id=self.cliente.pk,
            valor_original=Decimal('300.00'),
            data_credito=self.dia,
            motivo='devolucao sigilosa',
            usuario=self.user,
        )
        regs = list(_registros('creditofinanceiro', credito.pk, 'credito_criado'))
        self.assertEqual(len(regs), 1)
        self.assertEqual(regs[0].alteracoes['saldo']['depois'], '300.00')
        self.assertNotIn('devolucao sigilosa', str(regs[0].alteracoes))

        titulo = self._titulo_receber()
        baixa = aplicar_credito_em_titulo(
            credito, titulo, valor=Decimal('300.00'), data_aplicacao=self.dia,
            motivo='aplicar', usuario=self.user,
        )
        self.assertEqual(_registros('baixafinanceira', baixa.pk, 'credito_aplicado').count(), 1)
        regs = list(_registros('creditofinanceiro', credito.pk, 'credito_aplicado'))
        self.assertEqual(regs[0].alteracoes['saldo']['antes'], '300.00')
        self.assertEqual(Decimal(regs[0].alteracoes['saldo']['depois']), Decimal('0'))
        self.assertEqual(_registros('titulofinanceiro', titulo.pk, 'credito_aplicado').count(), 1)

        outro = criar_credito_financeiro(
            tipo='CLIENTE', cliente_id=self.cliente.pk,
            valor_original=Decimal('50.00'), data_credito=self.dia,
            motivo='ajuste', usuario=self.user,
        )
        cancelar_credito_financeiro(outro, motivo='cancelar', usuario=self.user)
        regs = list(_registros('creditofinanceiro', outro.pk, 'credito_cancelado'))
        self.assertEqual(regs[0].alteracoes['status']['depois'], 'CANCELADO')

    # -- rateio ---------------------------------------------------------------
    def test_rateio_definir_e_remover(self):
        cc_prod = CentroCusto.objects.create(nome='Producao')
        cc_adm = CentroCusto.objects.create(nome='Administrativo')
        titulo = self._titulo_pagar(valor='1000.00')
        substituir_rateios(
            titulo,
            [
                {'centro_custo_id': cc_prod.pk, 'percentual': Decimal('60'), 'ordem': 1},
                {'centro_custo_id': cc_adm.pk, 'percentual': Decimal('40'), 'ordem': 2},
            ],
            usuario=self.user,
        )
        regs = list(_registros('titulofinanceiro', titulo.pk, 'rateio_definido'))
        self.assertEqual(len(regs), 1)
        detalhes = regs[0].alteracoes['_detalhes']
        self.assertEqual(detalhes['rateio_antes'], [])
        self.assertEqual(len(detalhes['rateio_depois']), 2)
        self.assertEqual(detalhes['rateio_depois'][0]['valor'], '600.00')
        self.assertEqual(_registros('rateiofinanceiro', acao='rateio_definido').count(), 2)

        substituir_rateios(titulo, [], usuario=self.user)
        regs = list(_registros('titulofinanceiro', titulo.pk, 'rateio_removido'))
        self.assertEqual(len(regs), 1)
        self.assertEqual(len(regs[0].alteracoes['_detalhes']['rateio_antes']), 2)
        self.assertEqual(regs[0].alteracoes['_detalhes']['rateio_depois'], [])
        self.assertEqual(_registros('rateiofinanceiro', acao='rateio_removido').count(), 2)

    # -- conciliacao ------------------------------------------------------------
    def test_conciliacao_importar_vincular_desvincular_ignorar_ponte(self):
        titulo = self._titulo_receber()
        baixa = registrar_baixa_financeira(
            titulo, data_baixa=self.dia, valor=Decimal('500.00'),
            forma_pagamento_codigo=FormaPagamentoCodigo.OUTROS,
            conta_financeira_id=self.conta.pk, usuario=self.user,
        )
        extrato, resumo = importar_extrato(
            conta=self.conta, arquivo_nome='extrato.csv',
            conteudo_bytes=CSV_AMOSTRA.encode(), usuario=self.user,
        )
        regs = list(_registros('extratobancario', extrato.pk, 'extrato_importado'))
        self.assertEqual(len(regs), 1)
        self.assertEqual(regs[0].alteracoes['_detalhes']['importados'], 3)
        # importacao em massa nao gera registro por linha
        self.assertEqual(_registros('lancamentoextrato').count(), 0)

        lanc_credito = LancamentoExtrato.objects.get(extrato=extrato, valor=Decimal('500.00'))
        vinculo = vincular_lancamento(lancamento=lanc_credito, baixa=baixa, usuario=self.user)
        self.assertEqual(_registros('conciliacaovinculo', vinculo.pk, 'conciliacao_vinculada').count(), 1)
        regs = list(_registros('lancamentoextrato', lanc_credito.pk, 'conciliacao_vinculada'))
        self.assertEqual(regs[0].alteracoes['status']['antes'], 'PENDENTE')
        self.assertEqual(regs[0].alteracoes['status']['depois'], 'CONCILIADO')
        self.assertNotIn('Recebimento NF 100', str(regs[0].alteracoes))

        desvincular_lancamento(lancamento=lanc_credito, usuario=self.user)
        self.assertEqual(_registros('conciliacaovinculo', vinculo.pk, 'conciliacao_desvinculada').count(), 1)
        regs = list(_registros('lancamentoextrato', lanc_credito.pk, 'conciliacao_desvinculada'))
        self.assertEqual(regs[0].alteracoes['status']['depois'], 'PENDENTE')

        # re-vincula para o extrato poder fechar ao final
        vincular_lancamento(lancamento=lanc_credito, baixa=baixa, usuario=self.user)

        lanc_tarifa = LancamentoExtrato.objects.get(extrato=extrato, valor=Decimal('-12.50'))
        ignorar_lancamento(lancamento=lanc_tarifa, motivo='tarifa conhecida', usuario=self.user)
        regs = list(_registros('lancamentoextrato', lanc_tarifa.pk, 'lancamento_ignorado'))
        self.assertEqual(regs[0].alteracoes['status']['depois'], 'IGNORADO')
        self.assertNotIn('tarifa conhecida', str(regs[0].alteracoes))

        lanc_debito = LancamentoExtrato.objects.get(extrato=extrato, valor=Decimal('-200.00'))
        ponte = criar_ponte(
            lancamento=lanc_debito, tipo='PONTE_TRANSITO',
            motivo='em transito', usuario=self.user,
        )
        self.assertEqual(_registros('conciliacaovinculo', ponte.pk, 'ponte_criada').count(), 1)
        regs = list(_registros('lancamentoextrato', lanc_debito.pk, 'ponte_criada'))
        self.assertEqual(regs[0].alteracoes['status']['depois'], 'PONTE')
        # extrato fechou (sem pendentes): status auditado
        regs_extrato = _registros('extratobancario', extrato.pk)
        status_depois = [
            r.alteracoes.get('status', {}).get('depois') for r in regs_extrato
        ]
        self.assertIn('CONCILIADO', status_depois)

    # -- apuracao ---------------------------------------------------------------
    def test_gerar_contas_pagar_apuracao_registra_evento_no_titulo(self):
        emp = Empresa.objects.create(
            razao_social='Nexus Auditoria', cnpj='44.444.444/0001-44',
            ie='123', regime_tributario='Lucro Real',
        )
        CategoriaFinanceira.objects.create(nome='Impostos e tributos')
        ap = ApuracaoFiscal.objects.create(
            empresa=emp, data_inicio=date(2026, 12, 1), data_fim=date(2026, 12, 31),
            status=ApuracaoFiscal.Status.FECHADO, saldo_icms=Decimal('2994.66'),
        )
        titulo, criado = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertTrue(criado)
        self.assertEqual(_registros('titulofinanceiro', titulo.pk, 'titulo_criado').count(), 1)
        regs = list(_registros('titulofinanceiro', titulo.pk, 'contas_pagar_apuracao_geradas'))
        self.assertEqual(len(regs), 1)
        self.assertEqual(regs[0].alteracoes['_detalhes']['apuracao_id'], ap.id)
        self.assertEqual(regs[0].alteracoes['_detalhes']['saldo_final'], '2994.66')
        # segunda tentativa idempotente nao gera novo evento
        gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertEqual(
            _registros('titulofinanceiro', titulo.pk, 'contas_pagar_apuracao_geradas').count(), 1
        )

    # -- cadastros financeiros ----------------------------------------------------
    def test_conta_financeira_serializer_mascara_dados_bancarios(self):
        ser = ContaFinanceiraSerializer(
            data={
                'nome': 'Banco Teste', 'tipo': 'BANCO', 'banco': 'Banco X',
                'agencia': '1234', 'conta': '56789-0', 'saldo_inicial': '1000.00',
            },
            context={'request': SimpleNamespace(user=self.user)},
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        conta = ser.save()
        regs = list(_registros('contafinanceira', conta.pk, 'conta_financeira_criada'))
        self.assertEqual(len(regs), 1)
        alt = regs[0].alteracoes
        self.assertEqual(alt['saldo_inicial']['depois'], '1000.00')
        self.assertEqual(alt['agencia'], {'sensivel': True, 'alterado': True})
        self.assertEqual(alt['conta'], {'sensivel': True, 'alterado': True})
        self.assertNotIn('56789-0', str(alt))

    # -- historico via API ---------------------------------------------------------
    def test_historico_api_retorna_financeiro(self):
        titulo = self._titulo_receber()
        admin = get_user_model().objects.create_superuser('fin_admin', 'adm@test.com', 'x')
        client = APIClient()
        client.force_authenticate(user=admin)
        resp = client.get(f'/api/auditoria/objetos/financeiro/titulofinanceiro/{titulo.pk}/')
        self.assertEqual(resp.status_code, 200)
        acoes = [r['acao'] for r in resp.data['results']]
        self.assertIn('titulo_criado', acoes)
        # entidade fora do escopo continua 404
        resp = client.get('/api/auditoria/objetos/financeiro/financeiroevento/1/')
        self.assertEqual(resp.status_code, 404)
