"""Item 5: conciliação do demonstrativo da representada × apuração."""

from datetime import date
from decimal import Decimal

from django.test import TestCase

from apps.cadastros.models import Cliente, Empresa
from apps.representacao.models import (
    EmpresaRepresentada,
    FechamentoComissao,
    FechamentoComissaoItem,
    LancamentoComissao,
    PedidoRepresentacao,
)
from apps.representacao.services.conciliacao_demonstrativo import (
    conciliar_demonstrativo,
    parse_demonstrativo_csv,
)


class ConciliacaoDemonstrativoTest(TestCase):
    def setUp(self):
        self.emp = Empresa.objects.create(razao_social='Emp Rep', cnpj='10.203.040/0001-50')
        self.rep = EmpresaRepresentada.objects.create(
            razao_social='Representada Teste', cnpj='60.708.090/0001-10'
        )
        self.fech = FechamentoComissao.objects.create(
            numero='FECH-DEM1', empresa=self.emp, representada=self.rep,
            competencia_inicio=date(2026, 11, 1), competencia_fim=date(2026, 11, 30),
            valor_liquido_comissao=Decimal('700'),
        )
        for numero, comissao in [('PED-1', '500'), ('PED-2', '200')]:
            cliente = Cliente.objects.create(
                razao_social=f'Cli {numero}', cnpj=f'30.405.060/0001-{numero[-1]}0'
            )
            pedido = PedidoRepresentacao.objects.create(
                numero=numero, empresa=self.emp, representada=self.rep,
                cliente=cliente, data_emissao=date(2026, 11, 10),
            )
            lanc = LancamentoComissao.objects.create(
                empresa=self.emp, representada=self.rep, pedido=pedido,
                tipo_lancamento='CREDITO_FATURAMENTO',
                competencia_referencia=date(2026, 11, 15),
                valor_base_calculo=Decimal('10000'), aliquota_aplicada=Decimal('5'),
                valor_comissao=Decimal(comissao),
                chave_idempotencia=f'dem-{numero}',
            )
            FechamentoComissaoItem.objects.create(
                fechamento=self.fech, lancamento=lanc,
                valor_base_snapshot=Decimal('10000'),
                valor_comissao_snapshot=Decimal(comissao),
            )

    def test_parse_csv_brasileiro(self):
        linhas = parse_demonstrativo_csv(
            'referencia;base;comissao\nPED-1;10.000,00;500,00'
        )
        self.assertEqual(linhas[0]['comissao'], '500.00')

    def test_divergencias_apontadas(self):
        linhas = parse_demonstrativo_csv(
            'PED-1;10.000,00;450,00\nPED-9;1.000,00;50,00'
        )
        resultado = conciliar_demonstrativo(self.fech, linhas)
        situacoes = {l['referencia']: l['situacao'] for l in resultado['linhas']}
        self.assertEqual(situacoes['PED-1'], 'VALOR_DIFERENTE')
        self.assertEqual(situacoes['PED-9'], 'SO_NO_DEMONSTRATIVO')
        self.assertEqual(situacoes['PED-2'], 'FALTA_NO_DEMONSTRATIVO')
        self.assertEqual(resultado['resumo']['divergencias'], 3)
        self.assertEqual(
            Decimal(resultado['resumo']['diferenca_total']), Decimal('-200')
        )
