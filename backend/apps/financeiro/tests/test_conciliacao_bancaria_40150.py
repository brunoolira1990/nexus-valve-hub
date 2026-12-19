"""Testes conciliação bancária manual — Etapa 5, item 1.

Cobre parsers OFX/CSV, importação com dedupe, sugestão de vínculo
(valor/data/descrição), vincular/desvincular/ignorar/ponte e os endpoints.
Banco isolado, sem dados visíveis no app.
"""

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Fornecedor
from apps.financeiro.conciliacao import (
    ConciliacaoError,
    criar_ponte,
    desvincular_lancamento,
    ignorar_lancamento,
    importar_extrato,
    parse_csv,
    parse_ofx,
    sugerir_vinculos,
    vincular_lancamento,
)
from apps.financeiro.constants import FormaPagamentoCodigo
from apps.financeiro.models import (
    BaixaFinanceira,
    ConciliacaoVinculo,
    ContaFinanceira,
    ExtratoBancario,
    LancamentoExtrato,
    TituloFinanceiro,
)
from apps.financeiro.services.baixa import estornar_baixa_financeira, registrar_baixa_financeira
from apps.financeiro.services.titulo import criar_titulo_financeiro

OFX_AMOSTRA = """OFXHEADER:100
DATA:OFXSGML
VERSION:102
SECURITY:NONE
ENCODING:USASCII
CHARSET:1252
COMPRESSION:NONE
OLDFILEUID:NONE
NEWFILEUID:NONE
<OFX>
<BANKMSGSRSV1>
<STMTTRNRS>
<TRNUID>1
<STATUS><CODE>0<SEVERITY>INFO
<STMTRS>
<CURDEF>BRL
<BANKACCTFROM>
<BANKID>001
<ACCTID>12345-6
<ACCTTYPE>CHECKING
</BANKACCTFROM>
<BANKTRANLIST>
<DTSTART>20261201
<DTEND>20261210
<STMTTRN>
<TRNTYPE>CREDIT
<DTPOSTED>20261205
<TRNAMT>500.00
<FITID>OFX-001
<NAME>CLIENTE TESTE
<MEMO>Recebimento NF 100
</STMTTRN>
<STMTTRN>
<TRNTYPE>DEBIT
<DTPOSTED>20261206
<TRNAMT>-200.00
<FITID>OFX-002
<NAME>FORNECEDOR TESTE
<MEMO>Pagamento NF 200
</STMTTRN>
</BANKTRANLIST>
</STMTRS>
</STMTTRNRS>
</BANKMSGSRSV1>
</OFX>
"""

CSV_AMOSTRA = (
    'data;descricao;valor;documento\n'
    '05/12/2026;Recebimento NF 100;500,00;NF100\n'
    '06/12/2026;Pagamento NF 200;-200,00;NF200\n'
    '07/12/2026;Tarifa bancaria;-12,50;\n'
)


class ConciliacaoParsersTests(TestCase):
    def test_parse_ofx_basico(self):
        linhas, erros = parse_ofx(OFX_AMOSTRA)
        self.assertEqual(erros, [])
        self.assertEqual(len(linhas), 2)
        self.assertEqual(linhas[0]['data'], date(2026, 12, 5))
        self.assertEqual(linhas[0]['valor'], Decimal('500.00'))
        self.assertEqual(linhas[0]['fitid'], 'OFX-001')
        self.assertIn('CLIENTE TESTE', linhas[0]['descricao'])
        self.assertEqual(linhas[1]['valor'], Decimal('-200.00'))
        self.assertEqual(linhas[1]['data'], date(2026, 12, 6))

    def test_parse_ofx_sem_lancamentos(self):
        with self.assertRaises(ConciliacaoError):
            parse_ofx('<OFX><BANKTRANLIST></BANKTRANLIST></OFX>')

    def test_parse_ofx_linha_invalida_nao_derruba_as_outras(self):
        texto = OFX_AMOSTRA.replace('<DTPOSTED>20261206', '<DTPOSTED>20261340')
        linhas, erros = parse_ofx(texto)
        self.assertEqual(len(linhas), 1)
        self.assertEqual(len(erros), 1)
        self.assertEqual(erros[0]['linha'], 2)

    def test_parse_csv_ponto_e_virgula_e_decimal_br(self):
        linhas, erros = parse_csv(CSV_AMOSTRA)
        self.assertEqual(erros, [])
        self.assertEqual(len(linhas), 3)
        self.assertEqual(linhas[0]['data'], date(2026, 12, 5))
        self.assertEqual(linhas[0]['valor'], Decimal('500.00'))
        self.assertEqual(linhas[2]['valor'], Decimal('-12.50'))

    def test_parse_csv_virgula_e_coluna_tipo(self):
        texto = 'data,valor,tipo,descricao\n2026-12-05,150.00,D,Pagamento\n2026-12-06,80.00,C,Recebimento\n'
        linhas, erros = parse_csv(texto)
        self.assertEqual(erros, [])
        self.assertEqual(linhas[0]['valor'], Decimal('-150.00'))
        self.assertEqual(linhas[1]['valor'], Decimal('80.00'))

    def test_parse_csv_cabecalho_nao_reconhecido(self):
        with self.assertRaises(ConciliacaoError):
            parse_csv('foo;bar;baz\n1;2;3\n')

    def test_parse_csv_linha_invalida_vira_erro(self):
        texto = 'data;descricao;valor\n05/12/2026;Ok;100,00\n99/99/9999;Ruim;50,00\n'
        linhas, erros = parse_csv(texto)
        self.assertEqual(len(linhas), 1)
        self.assertEqual(len(erros), 1)
        self.assertEqual(erros[0]['linha'], 3)


class ConciliacaoServicoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('conc_test', 'conc@test.com', 'x')
        self.cliente = Cliente.objects.create(razao_social='Cliente Teste', cnpj='39053344705')
        self.fornecedor = Fornecedor.objects.create(razao_social='Fornecedor Teste', cnpj='59443075000120')
        self.conta = ContaFinanceira.objects.create(nome='Conta Teste', tipo='CAIXA')
        self.outra_conta = ContaFinanceira.objects.create(nome='Outra Conta', tipo='CAIXA')
        self.dia = date(2026, 12, 5)

    def _titulo_receber(self, valor='500.00', vencimento=None):
        return criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cliente.pk,
            data_emissao=self.dia,
            data_vencimento=vencimento or self.dia,
            valor_original=Decimal(valor),
            usuario=self.user,
        )

    def _titulo_pagar(self, valor='200.00', vencimento=None):
        return criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.PAGAR,
            fornecedor_id=self.fornecedor.pk,
            data_emissao=self.dia,
            data_vencimento=vencimento or self.dia,
            valor_original=Decimal(valor),
            usuario=self.user,
        )

    def _baixa(self, titulo, valor, data_baixa, conta=None, **kwargs):
        return registrar_baixa_financeira(
            titulo,
            data_baixa=data_baixa,
            valor=Decimal(valor),
            conta_financeira_id=(conta or self.conta).pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
            **kwargs,
        )

    def _importar_ofx(self, conta=None):
        return importar_extrato(
            conta=conta or self.conta,
            arquivo_nome='extrato.ofx',
            conteudo_bytes=OFX_AMOSTRA.encode('utf-8'),
            usuario=self.user,
        )

    def test_importar_ofx_cria_extrato_e_linhas(self):
        extrato, resumo = self._importar_ofx()
        self.assertEqual(extrato.formato, ExtratoBancario.Formato.OFX)
        self.assertEqual(extrato.status, ExtratoBancario.Status.EM_ANDAMENTO)
        self.assertEqual(resumo['importados'], 2)
        self.assertEqual(resumo['duplicados'], 0)
        self.assertEqual(extrato.lancamentos.count(), 2)
        linha = extrato.lancamentos.get(fitid='OFX-001')
        self.assertEqual(linha.tipo, LancamentoExtrato.Tipo.CREDITO)
        self.assertEqual(linha.status, LancamentoExtrato.Status.PENDENTE)

    def test_importar_mesmo_arquivo_duas_vezes_recusa(self):
        self._importar_ofx()
        with self.assertRaises(ConciliacaoError):
            self._importar_ofx()

    def test_importar_csv_com_linha_duplicada(self):
        csv_duplicado = CSV_AMOSTRA + '05/12/2026;Recebimento NF 100;500,00;NF100\n'
        extrato, resumo = importar_extrato(
            conta=self.conta,
            arquivo_nome='extrato.csv',
            conteudo_bytes=csv_duplicado.encode('utf-8'),
            usuario=self.user,
        )
        self.assertEqual(resumo['importados'], 3)
        self.assertEqual(resumo['duplicados'], 1)
        self.assertEqual(extrato.lancamentos.count(), 3)

    def test_sugestao_exata_mesmo_valor_e_data(self):
        titulo = self._titulo_receber()
        baixa = self._baixa(titulo, '500.00', self.dia)
        extrato, _ = self._importar_ofx()
        linha = extrato.lancamentos.get(fitid='OFX-001')
        sugestoes = sugerir_vinculos(self.conta, linha)
        self.assertEqual(len(sugestoes), 1)
        self.assertEqual(sugestoes[0]['baixa'].pk, baixa.pk)
        self.assertEqual(sugestoes[0]['pontuacao'], 'EXATA')
        self.assertEqual(sugestoes[0]['base_valor'], 'valor')

    def test_sugestao_provavel_e_possivel_por_distancia_de_data(self):
        titulo = self._titulo_receber()
        self._baixa(titulo, '500.00', self.dia)
        extrato, _ = self._importar_ofx()
        linha = extrato.lancamentos.get(fitid='OFX-001')
        linha.data = self.dia + timedelta(days=2)
        linha.save(update_fields=['data'])
        self.assertEqual(sugerir_vinculos(self.conta, linha)[0]['pontuacao'], 'PROVAVEL')
        linha.data = self.dia + timedelta(days=10)
        linha.save(update_fields=['data'])
        self.assertEqual(sugerir_vinculos(self.conta, linha)[0]['pontuacao'], 'POSSIVEL')

    def test_sugestao_valor_efetivo_com_juros(self):
        titulo = self._titulo_receber()
        baixa = self._baixa(titulo, '500.00', self.dia, juros=Decimal('10.00'))
        extrato, _ = self._importar_ofx()
        linha = extrato.lancamentos.get(fitid='OFX-001')
        linha.valor = Decimal('510.00')
        linha.save(update_fields=['valor'])
        sugestoes = sugerir_vinculos(self.conta, linha)
        self.assertEqual(len(sugestoes), 1)
        self.assertEqual(sugestoes[0]['baixa'].pk, baixa.pk)
        self.assertEqual(sugestoes[0]['base_valor'], 'valor_efetivo')

    def test_sugestao_ignora_valor_diferente_e_sentido_inverso(self):
        titulo = self._titulo_receber()
        self._baixa(titulo, '500.00', self.dia)
        extrato, _ = self._importar_ofx()
        linha_entrada = extrato.lancamentos.get(fitid='OFX-001')
        linha_entrada.valor = Decimal('501.00')
        linha_entrada.save(update_fields=['valor'])
        self.assertEqual(sugerir_vinculos(self.conta, linha_entrada), [])
        linha_saida = extrato.lancamentos.get(fitid='OFX-002')
        self.assertEqual(sugerir_vinculos(self.conta, linha_saida), [])

    def test_sugestao_ignora_baixa_estornada_e_de_outra_conta(self):
        titulo = self._titulo_receber()
        baixa = self._baixa(titulo, '500.00', self.dia)
        estornar_baixa_financeira(baixa, motivo='Estorno teste', usuario=self.user)
        titulo2 = self._titulo_receber()
        self._baixa(titulo2, '500.00', self.dia, conta=self.outra_conta)
        extrato, _ = self._importar_ofx()
        linha = extrato.lancamentos.get(fitid='OFX-001')
        self.assertEqual(sugerir_vinculos(self.conta, linha), [])

    def test_vincular_e_desvincular(self):
        titulo = self._titulo_receber()
        baixa = self._baixa(titulo, '500.00', self.dia)
        extrato, _ = self._importar_ofx()
        linha = extrato.lancamentos.get(fitid='OFX-001')
        vinculo = vincular_lancamento(lancamento=linha, baixa=baixa, usuario=self.user)
        self.assertEqual(vinculo.tipo, ConciliacaoVinculo.Tipo.BAIXA)
        linha.refresh_from_db()
        self.assertEqual(linha.status, LancamentoExtrato.Status.CONCILIADO)
        extrato.refresh_from_db()
        self.assertEqual(extrato.status, ExtratoBancario.Status.EM_ANDAMENTO)
        # Segunda tentativa com a mesma baixa deve falhar.
        outra_linha = extrato.lancamentos.get(fitid='OFX-002')
        outra_linha.valor = Decimal('500.00')
        outra_linha.tipo = LancamentoExtrato.Tipo.CREDITO
        outra_linha.save(update_fields=['valor', 'tipo'])
        with self.assertRaises(ConciliacaoError):
            vincular_lancamento(lancamento=outra_linha, baixa=baixa, usuario=self.user)
        desvincular_lancamento(lancamento=linha)
        linha.refresh_from_db()
        self.assertEqual(linha.status, LancamentoExtrato.Status.PENDENTE)
        self.assertFalse(ConciliacaoVinculo.objects.filter(lancamento=linha).exists())
        # Após desvincular, a baixa volta a ser sugerida.
        self.assertEqual(len(sugerir_vinculos(self.conta, linha)), 1)

    def test_vincular_valor_divergente_e_conta_diferente(self):
        titulo = self._titulo_receber()
        baixa = self._baixa(titulo, '500.00', self.dia)
        extrato, _ = self._importar_ofx()
        linha = extrato.lancamentos.get(fitid='OFX-001')
        linha.valor = Decimal('499.00')
        linha.save(update_fields=['valor'])
        with self.assertRaises(ConciliacaoError):
            vincular_lancamento(lancamento=linha, baixa=baixa, usuario=self.user)
        linha.valor = Decimal('500.00')
        linha.save(update_fields=['valor'])
        titulo_outra = self._titulo_receber()
        baixa_outra = self._baixa(titulo_outra, '500.00', self.dia, conta=self.outra_conta)
        with self.assertRaises(ConciliacaoError):
            vincular_lancamento(lancamento=linha, baixa=baixa_outra, usuario=self.user)

    def test_ignorar_exige_motivo(self):
        extrato, _ = self._importar_ofx()
        linha = extrato.lancamentos.get(fitid='OFX-001')
        with self.assertRaises(ConciliacaoError):
            ignorar_lancamento(lancamento=linha, motivo='  ', usuario=self.user)
        ignorar_lancamento(lancamento=linha, motivo='Tarifa já lançada em outro extrato.', usuario=self.user)
        linha.refresh_from_db()
        self.assertEqual(linha.status, LancamentoExtrato.Status.IGNORADO)
        self.assertEqual(linha.resolvido_por, self.user)

    def test_ponte_e_extrato_conciliado_quando_tudo_resolvido(self):
        titulo = self._titulo_receber()
        baixa = self._baixa(titulo, '500.00', self.dia)
        extrato, _ = self._importar_ofx()
        linha_entrada = extrato.lancamentos.get(fitid='OFX-001')
        linha_saida = extrato.lancamentos.get(fitid='OFX-002')
        with self.assertRaises(ConciliacaoError):
            criar_ponte(lancamento=linha_saida, tipo=ConciliacaoVinculo.Tipo.PONTE_TRANSITO, motivo='', usuario=self.user)
        vinculo = criar_ponte(
            lancamento=linha_saida,
            tipo=ConciliacaoVinculo.Tipo.PONTE_TRANSITO,
            motivo='Pagamento em trânsito para o fornecedor.',
            usuario=self.user,
        )
        self.assertIsNone(vinculo.baixa)
        linha_saida.refresh_from_db()
        self.assertEqual(linha_saida.status, LancamentoExtrato.Status.PONTE)
        vincular_lancamento(lancamento=linha_entrada, baixa=baixa, usuario=self.user)
        extrato.refresh_from_db()
        self.assertEqual(extrato.status, ExtratoBancario.Status.CONCILIADO)
        # Nenhuma baixa foi criada pela conciliação.
        self.assertEqual(BaixaFinanceira.objects.filter(conta_financeira=self.conta).count(), 1)


class ConciliacaoApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('conc_api', 'concapi@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.cliente = Cliente.objects.create(razao_social='Cliente Teste', cnpj='39053344705')
        self.conta = ContaFinanceira.objects.create(nome='Conta Teste', tipo='CAIXA')
        self.dia = date(2026, 12, 5)

    def _importar_via_api(self):
        arquivo = SimpleUploadedFile('extrato.ofx', OFX_AMOSTRA.encode('utf-8'), content_type='application/octet-stream')
        url = reverse('financeiro-conciliacao-importar')
        return self.client.post(url, {'conta_financeira': self.conta.pk, 'arquivo': arquivo}, format='multipart')

    def test_api_importar_extrato(self):
        resposta = self._importar_via_api()
        self.assertEqual(resposta.status_code, 201, resposta.content)
        self.assertEqual(resposta.data['resumo']['importados'], 2)
        self.assertEqual(resposta.data['extrato']['total_lancamentos'], 2)
        self.assertEqual(resposta.data['extrato']['pendentes'], 2)

    def test_api_importar_sem_arquivo(self):
        url = reverse('financeiro-conciliacao-importar')
        resposta = self.client.post(url, {'conta_financeira': self.conta.pk}, format='multipart')
        self.assertEqual(resposta.status_code, 400)

    def test_api_fluxo_vincular_e_resumo(self):
        titulo = criar_titulo_financeiro(
            tipo=TituloFinanceiro.Tipo.RECEBER,
            cliente_id=self.cliente.pk,
            data_emissao=self.dia,
            data_vencimento=self.dia,
            valor_original=Decimal('500.00'),
            usuario=self.user,
        )
        baixa = registrar_baixa_financeira(
            titulo,
            data_baixa=self.dia,
            valor=Decimal('500.00'),
            conta_financeira_id=self.conta.pk,
            forma_pagamento_codigo=FormaPagamentoCodigo.PIX,
            usuario=self.user,
        )
        resposta = self._importar_via_api()
        extrato_id = resposta.data['extrato']['id']
        lista_url = reverse('financeiro-conciliacao-extrato-lancamentos', kwargs={'pk': extrato_id})
        lista = self.client.get(lista_url)
        self.assertEqual(lista.status_code, 200, lista.content)
        linha_id = lista.data['results'][0]['id']
        sugestoes_url = reverse('financeiro-conciliacao-extrato-sugestoes', kwargs={'pk': extrato_id})
        sugestoes = self.client.get(sugestoes_url, {'lancamento_id': linha_id})
        self.assertEqual(sugestoes.status_code, 200, sugestoes.content)
        self.assertEqual(len(sugestoes.data), 1)
        self.assertEqual(sugestoes.data[0]['sugestoes'][0]['baixa_id'], baixa.pk)
        self.assertEqual(sugestoes.data[0]['sugestoes'][0]['pontuacao'], 'EXATA')
        vincular_url = reverse('financeiro-conciliacao-lancamento-vincular', kwargs={'pk': linha_id})
        vinculo = self.client.post(vincular_url, {'baixa_id': baixa.pk}, format='json')
        self.assertEqual(vinculo.status_code, 200, vinculo.content)
        self.assertEqual(vinculo.data['status'], LancamentoExtrato.Status.CONCILIADO)
        resumo_url = reverse('financeiro-conciliacao-resumo')
        resumo = self.client.get(resumo_url, {
            'conta_financeira': self.conta.pk,
            'periodo': 'personalizado',
            'data_inicio': '2026-12-01',
            'data_fim': '2026-12-31',
        })
        self.assertEqual(resumo.status_code, 200, resumo.content)
        self.assertEqual(resumo.data['por_status']['CONCILIADO']['quantidade'], 1)
        self.assertEqual(resumo.data['por_status']['PENDENTE']['quantidade'], 1)
        self.assertEqual(resumo.data['extrato']['quantidade'], 2)

    def test_api_resumo_sem_conta(self):
        url = reverse('financeiro-conciliacao-resumo')
        resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 400)
