"""Etapa 5 item 2 — ponte Apuração Fiscal FECHADA → Contas a Pagar (ICMS)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.apuracao_fiscal.models import (
    ApuracaoAjusteManual,
    ApuracaoFiscal,
    LogsAuditoriaApuracao,
)
from apps.cadastros.models import Empresa, Fornecedor
from apps.financeiro.models import CategoriaFinanceira, TituloFinanceiro
from apps.financeiro.services.apuracao_fiscal import (
    ContasPagarApuracaoError,
    calcular_vencimento_icms_apuracao,
    gerar_contas_pagar_apuracao,
    listar_titulos_gerados_apuracao,
    previa_contas_pagar,
)

User = get_user_model()


def _apuracao_fechada(emp, *, saldo_icms, di=date(2026, 8, 1), df=date(2026, 8, 31)):
    return ApuracaoFiscal.objects.create(
        empresa=emp,
        data_inicio=di,
        data_fim=df,
        status=ApuracaoFiscal.Status.FECHADO,
        saldo_icms=Decimal(str(saldo_icms)),
    )


class ContasPagarApuracaoTest(TestCase):
    def setUp(self) -> None:
        self.emp = Empresa.objects.create(
            razao_social='Nexus Item2',
            cnpj='44.444.444/0001-44',
            ie='123',
            regime_tributario='Lucro Real',
        )
        self.user = User.objects.create_user('item2user', 'i2@test.com', 'x')
        self.sefaz = Fornecedor.objects.create(
            razao_social='SEFAZ - Secretaria da Fazenda',
            nome_fantasia='SEFAZ',
            cnpj='00.000.000/0001-91',
        )
        self.categoria = CategoriaFinanceira.objects.create(nome='Impostos e tributos')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_somente_fechado_gera(self) -> None:
        ap = ApuracaoFiscal.objects.create(
            empresa=self.emp,
            data_inicio=date(2026, 8, 1),
            data_fim=date(2026, 8, 31),
            status=ApuracaoFiscal.Status.RASCUNHO,
            saldo_icms=Decimal('1000.00'),
        )
        with self.assertRaises(ContasPagarApuracaoError) as ctx:
            gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertEqual(ctx.exception.codigo, 'APURACAO_NAO_FECHADA')
        self.assertEqual(TituloFinanceiro.objects.count(), 0)

    def test_gera_titulo_com_valor_vencimento_e_origem(self) -> None:
        # Período futuro (dez/2026 → vencimento 15/01/2027) para o título
        # nascer EM_ABERTO: com período passado o sistema o marcaria VENCIDO.
        ap = _apuracao_fechada(
            self.emp, saldo_icms='2994.66',
            di=date(2026, 12, 1), df=date(2026, 12, 31),
        )
        titulo, criado = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertTrue(criado)
        self.assertEqual(titulo.tipo, TituloFinanceiro.Tipo.PAGAR)
        self.assertEqual(titulo.valor_original, Decimal('2994.66'))
        self.assertEqual(titulo.valor_aberto, Decimal('2994.66'))
        self.assertEqual(titulo.tipo_tributo, TituloFinanceiro.TipoTributo.ICMS)
        self.assertEqual(
            titulo.tipo_lancamento, TituloFinanceiro.TipoLancamentoPagar.TRIBUTO_IMPOSTO
        )
        self.assertEqual(titulo.fornecedor_id, self.sefaz.id)
        self.assertEqual(titulo.categoria_id, self.categoria.id)
        self.assertEqual(titulo.competencia, date(2026, 12, 1))
        self.assertEqual(titulo.periodo_apuracao, '12/2026')
        self.assertEqual(titulo.data_vencimento, date(2027, 1, 15))
        self.assertEqual(titulo.origem_tipo, TituloFinanceiro.OrigemTipo.APURACAO_FISCAL)
        self.assertEqual(titulo.origem_id, ap.id)
        self.assertEqual(titulo.origem_numero, f'APURACAO-{ap.id} 12/2026')
        self.assertEqual(titulo.status, TituloFinanceiro.Status.EM_ABERTO)
        # parcela única espelhando o título
        parcelas = list(titulo.parcelas.all())
        self.assertEqual(len(parcelas), 1)
        self.assertEqual(parcelas[0].valor_original, Decimal('2994.66'))
        self.assertEqual(parcelas[0].data_vencimento, date(2027, 1, 15))
        # log de auditoria da apuração
        self.assertTrue(
            LogsAuditoriaApuracao.objects.filter(
                apuracao=ap,
                acao=LogsAuditoriaApuracao.Acao.CONTAS_PAGAR_GERADAS,
            ).exists()
        )

    def test_saldo_final_com_ajustes(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='1000.00')
        ApuracaoAjusteManual.objects.create(
            apuracao=ap, tipo=ApuracaoAjusteManual.Tipo.DEBITO,
            valor=Decimal('100.00'), motivo='Débito manual de teste', usuario=self.user,
        )
        ApuracaoAjusteManual.objects.create(
            apuracao=ap, tipo=ApuracaoAjusteManual.Tipo.CREDITO,
            valor=Decimal('50.00'), motivo='Crédito manual de teste', usuario=self.user,
        )
        titulo, criado = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertTrue(criado)
        self.assertEqual(titulo.valor_original, Decimal('1050.00'))

    def test_segunda_tentativa_nao_duplica(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='500.00')
        titulo1, criado1 = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        titulo2, criado2 = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertTrue(criado1)
        self.assertFalse(criado2)
        self.assertEqual(titulo1.id, titulo2.id)
        self.assertEqual(
            TituloFinanceiro.objects.filter(
                origem_tipo=TituloFinanceiro.OrigemTipo.APURACAO_FISCAL,
                origem_id=ap.id,
            ).count(),
            1,
        )

    def test_saldo_zero_ou_credor_nao_gera(self) -> None:
        ap_zero = _apuracao_fechada(
            self.emp, saldo_icms='0.00', di=date(2026, 8, 1), df=date(2026, 8, 31)
        )
        with self.assertRaises(ContasPagarApuracaoError) as ctx:
            gerar_contas_pagar_apuracao(ap_zero.id, usuario=self.user)
        self.assertEqual(ctx.exception.codigo, 'SALDO_SEM_VALOR')

        ap_credor = _apuracao_fechada(
            self.emp, saldo_icms='100.00', di=date(2026, 9, 1), df=date(2026, 9, 30)
        )
        ApuracaoAjusteManual.objects.create(
            apuracao=ap_credor, tipo=ApuracaoAjusteManual.Tipo.CREDITO,
            valor=Decimal('150.00'), motivo='Crédito maior que o saldo', usuario=self.user,
        )
        with self.assertRaises(ContasPagarApuracaoError) as ctx2:
            gerar_contas_pagar_apuracao(ap_credor.id, usuario=self.user)
        self.assertEqual(ctx2.exception.codigo, 'SALDO_SEM_VALOR')
        self.assertEqual(TituloFinanceiro.objects.count(), 0)

    def test_sem_fornecedor_sefaz_gera_sem_fornecedor(self) -> None:
        # Sem SEFAZ cadastrada e sem fornecedor informado, o título nasce
        # sem fornecedor (campo opcional; a origem APURACAO_FISCAL +
        # tipo_tributo ICMS identificam o tributo). Não inventar CNPJ.
        ap = _apuracao_fechada(self.emp, saldo_icms='700.00')
        self.sefaz.delete()
        titulo, criado = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertTrue(criado)
        self.assertIsNone(titulo.fornecedor_id)
        self.assertEqual(titulo.tipo_tributo, TituloFinanceiro.TipoTributo.ICMS)
        self.assertEqual(
            titulo.tipo_lancamento, TituloFinanceiro.TipoLancamentoPagar.TRIBUTO_IMPOSTO
        )
        self.assertEqual(
            titulo.origem_tipo, TituloFinanceiro.OrigemTipo.APURACAO_FISCAL
        )
        # segunda tentativa não duplica (idempotência sem fornecedor)
        titulo2, criado2 = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertFalse(criado2)
        self.assertEqual(titulo2.id, titulo.id)

    def test_fornecedor_explicito_vinculado_quando_informado(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='700.00')
        self.sefaz.delete()
        outro = Fornecedor.objects.create(
            razao_social='Secretaria Municipal da Fazenda',
            nome_fantasia='SEFAZ Municipal',
            cnpj='11.111.111/0001-11',
        )
        titulo, criado = gerar_contas_pagar_apuracao(
            ap.id, usuario=self.user, fornecedor_id=outro.id
        )
        self.assertTrue(criado)
        self.assertEqual(titulo.fornecedor_id, outro.id)

    def test_fornecedor_invalido_erro_claro(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='700.00')
        with self.assertRaises(ContasPagarApuracaoError) as ctx:
            gerar_contas_pagar_apuracao(ap.id, usuario=self.user, fornecedor_id=999999)
        self.assertEqual(ctx.exception.codigo, 'FORNECEDOR_INVALIDO')

    def test_api_gerar_sem_fornecedor(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='1500.00')
        self.sefaz.delete()
        r = self.client.post(
            f'/api/fiscal/apuracoes/{ap.id}/gerar-contas-pagar/', {}, format='json'
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertFalse(r.data['ja_gerado'])
        self.assertIsNone(r.data['titulo']['fornecedor'])
        self.assertEqual(r.data['titulo']['fornecedor_nome'], '')
        r2 = self.client.post(
            f'/api/fiscal/apuracoes/{ap.id}/gerar-contas-pagar/', {}, format='json'
        )
        self.assertEqual(r2.status_code, 200, r2.content)
        self.assertTrue(r2.data['ja_gerado'])

    def test_vencimento_explicito_respeitado(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='800.00')
        titulo, _ = gerar_contas_pagar_apuracao(
            ap.id, usuario=self.user, data_vencimento=date(2026, 9, 20)
        )
        self.assertEqual(titulo.data_vencimento, date(2026, 9, 20))

    def test_vencimento_dezembro_vira_janeiro(self) -> None:
        ap = _apuracao_fechada(
            self.emp, saldo_icms='900.00', di=date(2026, 12, 1), df=date(2026, 12, 31)
        )
        self.assertEqual(
            calcular_vencimento_icms_apuracao(ap), date(2027, 1, 15)
        )
        titulo, _ = gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        self.assertEqual(titulo.data_vencimento, date(2027, 1, 15))

    def test_previa_e_listagem(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='1200.00')
        previa = previa_contas_pagar(ap)
        self.assertEqual(previa['saldo_final'], Decimal('1200.00'))
        self.assertEqual(previa['data_vencimento_prevista'], date(2026, 9, 15))
        self.assertEqual(previa['fornecedor_padrao']['id'], self.sefaz.id)
        self.assertEqual(previa['categoria_padrao']['id'], self.categoria.id)
        self.assertTrue(previa['pode_gerar'])
        self.assertFalse(previa['ja_gerado'])
        self.assertEqual(list(listar_titulos_gerados_apuracao(ap)), [])

        gerar_contas_pagar_apuracao(ap.id, usuario=self.user)
        previa2 = previa_contas_pagar(ap)
        self.assertTrue(previa2['ja_gerado'])
        self.assertFalse(previa2['pode_gerar'])
        self.assertEqual(len(listar_titulos_gerados_apuracao(ap)), 1)

    def test_api_gerar_e_listar(self) -> None:
        ap = _apuracao_fechada(self.emp, saldo_icms='1500.00')
        r = self.client.post(
            f'/api/fiscal/apuracoes/{ap.id}/gerar-contas-pagar/', {}, format='json'
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertFalse(r.data['ja_gerado'])
        self.assertEqual(r.data['saldo_final'], 1500.0)
        self.assertEqual(r.data['data_vencimento'], '2026-09-15')
        self.assertEqual(r.data['titulo']['tipo'], 'PAGAR')
        self.assertEqual(r.data['titulo']['origem_tipo'], 'APURACAO_FISCAL')

        r2 = self.client.post(
            f'/api/fiscal/apuracoes/{ap.id}/gerar-contas-pagar/', {}, format='json'
        )
        self.assertEqual(r2.status_code, 200, r2.content)
        self.assertTrue(r2.data['ja_gerado'])
        self.assertEqual(r2.data['titulo']['id'], r.data['titulo']['id'])

        r3 = self.client.get(f'/api/fiscal/apuracoes/{ap.id}/contas-pagar/')
        self.assertEqual(r3.status_code, 200, r3.content)
        self.assertEqual(len(r3.data['titulos']), 1)
        self.assertTrue(r3.data['previa']['ja_gerado'])

    def test_api_rascunho_nao_gera(self) -> None:
        ap = ApuracaoFiscal.objects.create(
            empresa=self.emp,
            data_inicio=date(2026, 8, 1),
            data_fim=date(2026, 8, 31),
            status=ApuracaoFiscal.Status.RASCUNHO,
            saldo_icms=Decimal('1000.00'),
        )
        r = self.client.post(
            f'/api/fiscal/apuracoes/{ap.id}/gerar-contas-pagar/', {}, format='json'
        )
        self.assertEqual(r.status_code, 400, r.content)
        self.assertEqual(r.data['codigo'], 'APURACAO_NAO_FECHADA')
