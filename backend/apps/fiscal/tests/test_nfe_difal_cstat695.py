"""Regressão SEFAZ cStat 695: Informado indevidamente o grupo ICMSUFDest (NT 2015.003 NA01-20).

Garante que `<ICMSUFDest>` (e totais DIFAL/FCP correspondentes) só seja calculado,
validado e serializado quando a operação atender simultaneamente:
- saída (`tpNF='1'`),
- interestadual (`idDest='2'`),
- consumidor final (`indFinal='1'`),
- destinatário isento de IE (`indIEDest='2'`) ou não contribuinte (`indIEDest='9'`);
  contribuinte com IE (`indIEDest='1'`) é rejeitado.
"""

from __future__ import annotations

from decimal import Decimal
import re
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from apps.fiscal.models import NFeSaida
from apps.fiscal.nfe_difal_calculo import (
    NFeDifalXmlInconsistenteError,
    _icms_uf_dest_det,
    deve_aplicar_difal,
    operacao_permite_icms_uf_dest,
    validar_consistencia_difal_tnfe,
)
from apps.fiscal.nfe_saida_atualizar_impostos import aplicar_atualizacao_impostos_nfe
from apps.fiscal.nfe_saida_conferencia import montar_conferencia_nfe_saida
from apps.fiscal.nfe_saida_from_faturamento import gerar_nfe_saida_from_faturamento
from apps.fiscal.nfe_saida_preview import gerar_preview_xml_nfe_saida
from apps.fiscal.nfe_saida_xml_nfelib import montar_tnfe_oficial, serializar_tnfe
from apps.fiscal.tests.test_nfe_difal_cstat798 import (
    _dados_xml_base,
    _linha_com_difal,
)
from apps.fiscal.tests.test_nfe_saida_faturamento import _faturamento_pronto, _pedido_item
from apps.fiscal.validacao_nfe_saida import validar_nfe_saida_para_emissao
from apps.regras_fiscais.cenario_fiscal_saida import garantir_cenario_saida_padrao
from apps.regras_fiscais.models import (
    CenarioFiscalSaidaEscopo,
    RegraFiscalSaida,
)

_CEP_LOCALIDADE = {
    '40010000': {'uf': 'BA', 'cidade': 'Salvador'},
    '01001000': {'uf': 'SP', 'cidade': 'São Paulo'},
    '20040020': {'uf': 'RJ', 'cidade': 'Rio de Janeiro'},
}


def _limpar_ns(xml: str) -> str:
    return re.sub(r'<(/?)(?:[\w.-]+:)?', r'<\1', xml)


class OperacaoPermiteIcmsUfDestUnitTests(SimpleTestCase):
    def test_permite_saida_interestadual_consumidor_final_com_ind_ie_dest_2_ou_9(self):
        for ind_ie_dest in ('2', '9'):
            with self.subTest(ind_ie_dest=ind_ie_dest):
                ok, motivo = operacao_permite_icms_uf_dest(
                    tp_nf='1',
                    id_dest='2',
                    ind_final='1',
                    ind_ie_dest=ind_ie_dest,
                )
                self.assertTrue(ok)
                self.assertEqual(motivo, '')

    def test_rejeita_entrada_interna_exterior_nao_consumidor_final_e_contribuinte(self):
        casos = [
            ({'tp_nf': '0', 'id_dest': '2', 'ind_final': '1', 'ind_ie_dest': '9'}, 'tpNF=0'),
            ({'tp_nf': '1', 'id_dest': '1', 'ind_final': '1', 'ind_ie_dest': '9'}, 'idDest=1'),
            ({'tp_nf': '1', 'id_dest': '1', 'ind_final': '1', 'ind_ie_dest': '2'}, 'idDest=1'),
            ({'tp_nf': '1', 'id_dest': '3', 'ind_final': '1', 'ind_ie_dest': '9'}, 'idDest=3'),
            ({'tp_nf': '1', 'id_dest': '2', 'ind_final': '0', 'ind_ie_dest': '9'}, 'indFinal=0'),
            ({'tp_nf': '1', 'id_dest': '2', 'ind_final': '0', 'ind_ie_dest': '2'}, 'indFinal=0'),
            ({'tp_nf': '1', 'id_dest': '2', 'ind_final': '1', 'ind_ie_dest': '1'}, 'indIEDest=1'),
        ]
        for kwargs, trecho in casos:
            with self.subTest(**kwargs):
                ok, motivo = operacao_permite_icms_uf_dest(**kwargs)
                self.assertFalse(ok)
                self.assertIn(trecho, motivo)

    def test_deve_aplicar_difal_respeita_ind_ie_dest_e_id_dest(self):
        regra = mock.Mock(difal_aplicavel=True)
        base = {
            'uf_origem': 'SP',
            'uf_destino': 'BA',
            'destinatario_contribuinte': RegraFiscalSaida.DestinatarioContribuinte.NAO_CONTRIBUINTE,
            'consumidor_final': True,
            'regra': regra,
        }
        self.assertTrue(deve_aplicar_difal(**base, ind_ie_dest='9', id_dest='2'))
        self.assertTrue(deve_aplicar_difal(**base, ind_ie_dest='2', id_dest='2'))
        self.assertFalse(deve_aplicar_difal(**base, ind_ie_dest='1', id_dest='2'))
        self.assertFalse(deve_aplicar_difal(**base, ind_ie_dest='9', id_dest='1'))
        self.assertFalse(deve_aplicar_difal(**base, ind_ie_dest='2', id_dest='1'))


def _dados_xml_com_difal() -> dict:
    dados = _dados_xml_base()
    dados['itens'] = [
        _linha_com_difal(
            n_item='1',
            v_prod='1000.00',
            difal={
                'aplicavel': True,
                'v_bc_uf_dest': '1000.00',
                'p_icms_uf_dest': '18.00',
                'p_icms_inter': '7.00',
                'p_icms_inter_part': '100.00',
                'v_icms_uf_dest': '110.00',
                'v_icms_uf_remet': '0.00',
                'p_fcp_uf_dest': '2.00',
                'v_fcp_uf_dest': '20.00',
            },
        ),
    ]
    return dados


class XmlBlindagemCStat695UnitTests(SimpleTestCase):
    def test_xml_omite_icmsufdest_quando_operacao_interna_indfinal_0_ou_indiedest_1(self):
        cenarios = [
            ('operacao_interna', {'id_dest': '1'}, {}),
            ('nao_consumidor_final', {'ind_final': '0'}, {}),
            ('nao_consumidor_final_isento', {'ind_final': '0'}, {'ind_ie_dest': '2', 'ie': ''}),
            ('contribuinte_icms', {}, {'ind_ie_dest': '1', 'ie': '123456789012'}),
        ]
        for nome, ide_patch, dest_patch in cenarios:
            with self.subTest(cenario=nome):
                dados = _dados_xml_com_difal()
                dados['ide'].update(ide_patch)
                dados['destinatario'].update(dest_patch)

                tnfe = montar_tnfe_oficial(dados)
                validar_consistencia_difal_tnfe(tnfe)
                self.assertIsNone(_icms_uf_dest_det(tnfe.infNFe.det[0]))
                icms_tot = tnfe.infNFe.total.ICMSTot
                self.assertEqual(Decimal(str(icms_tot.vICMSUFDest)), Decimal('0.00'))
                self.assertEqual(Decimal(str(icms_tot.vFCPUFDest)), Decimal('0.00'))
                xml = _limpar_ns(serializar_tnfe(tnfe, pretty=False))
                self.assertNotIn('<ICMSUFDest>', xml)

    def test_xml_mantem_icmsufdest_e_resolve_ind_ie_dest_9_quando_elegivel(self):
        for ind_ie_entrada in ('2', '9'):
            with self.subTest(ind_ie_entrada=ind_ie_entrada):
                dados = _dados_xml_com_difal()
                dados['ide']['id_dest'] = '2'
                dados['ide']['ind_final'] = '1'
                dados['destinatario']['ind_ie_dest'] = ind_ie_entrada
                dados['destinatario']['ie'] = ''
                tnfe = montar_tnfe_oficial(dados)
                validar_consistencia_difal_tnfe(tnfe)
                self.assertEqual(tnfe.infNFe.dest.indIEDest, '9')
                self.assertIsNotNone(_icms_uf_dest_det(tnfe.infNFe.det[0]))
                xml = _limpar_ns(serializar_tnfe(tnfe, pretty=False))
                self.assertIn('<indIEDest>9</indIEDest>', xml)
                self.assertNotIn('<indIEDest>2</indIEDest>', xml)
                self.assertIn('<ICMSUFDest>', xml)
                self.assertIn('<vICMSUFDest>110.00</vICMSUFDest>', xml)

    def test_xml_preserva_ind_ie_dest_2_quando_sem_difal(self):
        dados = _dados_xml_base()
        dados['ide']['id_dest'] = '2'
        dados['ide']['ind_final'] = '1'
        dados['destinatario']['ind_ie_dest'] = '2'
        dados['destinatario']['ie'] = ''
        tnfe = montar_tnfe_oficial(dados)
        validar_consistencia_difal_tnfe(tnfe)
        self.assertEqual(tnfe.infNFe.dest.indIEDest, '2')
        self.assertIsNone(_icms_uf_dest_det(tnfe.infNFe.det[0]))
        xml = _limpar_ns(serializar_tnfe(tnfe, pretty=False))
        self.assertIn('<indIEDest>2</indIEDest>', xml)
        self.assertNotIn('<ICMSUFDest>', xml)

    def test_validar_consistencia_difal_tnfe_bloqueia_cstat_695_se_tag_injetada(self):
        dados = _dados_xml_com_difal()
        tnfe = montar_tnfe_oficial(dados)
        self.assertIsNotNone(_icms_uf_dest_det(tnfe.infNFe.det[0]))

        # Simula divergência injetada no binding antes da assinatura/transmissão
        # Inclusive indIEDest='2' + ICMSUFDest (rejeitado pela SEFAZ SP com cStat 695)
        for attr_alvo, valor in (
            (('ide', 'idDest'), '1'),
            (('ide', 'indFinal'), '0'),
            (('dest', 'indIEDest'), '1'),
            (('dest', 'indIEDest'), '2'),
        ):
            with self.subTest(campo=attr_alvo, valor=valor):
                tnfe_mod = montar_tnfe_oficial(_dados_xml_com_difal())
                bloco = getattr(tnfe_mod.infNFe, attr_alvo[0])
                setattr(bloco, attr_alvo[1], valor)
                with self.assertRaises(NFeDifalXmlInconsistenteError) as ctx:
                    validar_consistencia_difal_tnfe(tnfe_mod)
                self.assertIn('695', str(ctx.exception))


class NFeSaidaCStat695IntegracaoTests(TestCase):
    def setUp(self):
        patcher = mock.patch(
            'apps.cadastros.endereco_fiscal.consultar_cep_viacep',
            side_effect=lambda cep: _CEP_LOCALIDADE.get(cep or ''),
        )
        self.addCleanup(patcher.stop)
        patcher.start()
        self.user = get_user_model().objects.create_user('difal_695', 'difal695@test.com', 'x')
        self.cenario = garantir_cenario_saida_padrao()
        self.escopo = CenarioFiscalSaidaEscopo.objects.get_or_create(
            cenario=self.cenario,
            tipo_escopo=CenarioFiscalSaidaEscopo.TipoEscopo.GERAL,
            defaults={'ativo': True},
        )[0]
        self.regra_ba = RegraFiscalSaida.objects.create(
            nome='SP -> BA DIFAL',
            cenario=self.cenario,
            escopo=self.escopo,
            ativo=True,
            uf_origem='SP',
            uf_destino='BA',
            cfop_venda='6108',
            cst_icms='00',
            aliquota_icms=Decimal('7'),
            cst_pis='01',
            aliquota_pis=Decimal('1.65'),
            cst_cofins='01',
            aliquota_cofins=Decimal('7.6'),
            difal_aplicavel=True,
            aliquota_icms_interestadual=Decimal('7'),
            aliquota_icms_interna_destino=Decimal('20.5'),
        )

    def _criar_nf(
        self,
        *,
        uf: str = 'BA',
        ie: str = '',
        ie_isento: bool = False,
        ind_final: str = '1',
    ) -> NFeSaida:
        pedido, item = _pedido_item()
        cep_por_uf = {'BA': ('Salvador', '40010-000'), 'SP': ('São Paulo', '01001-000')}
        cidade, cep = cep_por_uf[uf]
        pedido.cliente.uf = uf
        pedido.cliente.cidade = cidade
        pedido.cliente.cep = cep
        pedido.cliente.ie = ie
        pedido.cliente.ie_isento = ie_isento
        pedido.cliente.save(update_fields=['uf', 'cidade', 'cep', 'ie', 'ie_isento'])
        fat = _faturamento_pronto(pedido, item)
        gerada = gerar_nfe_saida_from_faturamento(pedido, fat.pk)
        nf = NFeSaida.objects.get(pk=gerada['nfe_saida_id'])
        nf.ind_final = ind_final
        nf.save(update_fields=['ind_final'])
        return nf

    def _codigos_pendencias(self, nf: NFeSaida) -> list[str]:
        val = validar_nfe_saida_para_emissao(nf)
        codigos: list[str] = []
        for itens in (val.get('grupos') or {}).values():
            for p in itens or []:
                if p.get('tipo') == 'PENDENCIA':
                    codigos.append(p.get('codigo', ''))
        return codigos

    def test_cliente_ie_isento_ind_ie_dest_2_calcula_e_emite_icmsufdest_em_saida_interestadual_consumidor_final(self):
        nf = self._criar_nf(uf='BA', ie='', ie_isento=True, ind_final='1')
        aplicar_atualizacao_impostos_nfe(nf, usuario=self.user, motivo='Teste ie_isento DIFAL')
        nf = NFeSaida.objects.prefetch_related('itens', 'cliente').get(pk=nf.pk)
        item = nf.itens.first()
        assert item is not None
        difal = (item.snapshot_fiscal or {}).get('difal') or {}
        self.assertTrue(difal.get('aplicavel'))
        self.assertEqual(difal.get('v_icms_uf_dest'), '67.92')

        codigos = self._codigos_pendencias(nf)
        self.assertNotIn('DIFAL_NAO_CALCULADO', codigos)
        self.assertNotIn('DIFAL_INDEVIDO_OPERACAO', codigos)

        conf = montar_conferencia_nfe_saida(nf, incluir_checklist=False)
        self.assertTrue(conf['difal']['aplicavel'])

        preview = gerar_preview_xml_nfe_saida(nf)
        self.assertFalse(preview.get('bloqueado'), preview.get('mensagens'))
        xml = _limpar_ns(preview['xml'])
        self.assertIn('<idDest>2</idDest>', xml)
        self.assertIn('<indFinal>1</indFinal>', xml)
        # Regra SEFAZ SP (NF-e 469): com ICMSUFDest, XML sai com indIEDest=9 (nunca 2)
        self.assertIn('<indIEDest>9</indIEDest>', xml)
        self.assertNotIn('<indIEDest>2</indIEDest>', xml)
        self.assertIn('<ICMSUFDest>', xml)
        self.assertIn('<vICMSUFDest>67.92</vICMSUFDest>', xml)

        # Verifica também o caminho de emissão oficial (montar_tnfe_emissao + validar_consistencia_difal_tnfe)
        from apps.fiscal.nfe_integracao.nfe_chave_acesso import ChaveAcessoNFe
        from apps.fiscal.nfe_emissao.xml_oficial import _preparar_dados_emissao, montar_tnfe_emissao

        empresa = nf.pedido_venda.empresa_emitente
        empresa.ie = '123456789012'
        empresa.logradouro = 'Rua Emitente'
        empresa.numero = '100'
        empresa.bairro = 'Centro'
        empresa.cidade = 'São Paulo'
        empresa.cep = '01001000'
        empresa.save(update_fields=['ie', 'logradouro', 'numero', 'bairro', 'cidade', 'cep'])
        nf.serie_nfe = '1'
        nf.numero_nfe = '469'
        nf.codigo_numerico = '12345678'
        nf.save(update_fields=['serie_nfe', 'numero_nfe', 'codigo_numerico'])
        dados_emissao = _preparar_dados_emissao(nf)
        # Mesmo se o payload chegar com ind_ie_dest='2' bruto, montar_tnfe_emissao resolve para '9'
        dados_emissao['destinatario']['ind_ie_dest'] = '2'
        chave = ChaveAcessoNFe(
            chave_43='3526120000000000019155001000000469112345678',
            digito_verificador='9',
            chave_44='35261200000000000191550010000004691123456789',
            inf_nfe_id='NFe35261200000000000191550010000004691123456789',
        )
        tnfe_emissao = montar_tnfe_emissao(
            dados_emissao,
            nfe_saida=nf,
            chave=chave,
            serie='1',
            nnf='469',
            codigo_numerico='12345678',
            tp_amb='1',
        )
        validar_consistencia_difal_tnfe(tnfe_emissao)
        self.assertEqual(tnfe_emissao.infNFe.dest.indIEDest, '9')
        self.assertIsNone(tnfe_emissao.infNFe.dest.IE)
        self.assertIsNotNone(_icms_uf_dest_det(tnfe_emissao.infNFe.det[0]))

        # Ao mudar ind_final para 0 (não consumidor final), deve bloquear, suprimir ICMSUFDest e limpar no recálculo
        nf.ind_final = '0'
        nf.save(update_fields=['ind_final'])
        self.assertIn('DIFAL_INDEVIDO_OPERACAO', self._codigos_pendencias(nf))
        preview_sem_difal = gerar_preview_xml_nfe_saida(nf)
        xml_sem_difal = _limpar_ns(preview_sem_difal['xml'])
        self.assertIn('<indFinal>0</indFinal>', xml_sem_difal)
        self.assertIn('<indIEDest>2</indIEDest>', xml_sem_difal)
        self.assertNotIn('<ICMSUFDest>', xml_sem_difal)
        aplicar_atualizacao_impostos_nfe(nf, usuario=self.user, motivo='Recalcula ie_isento indFinal=0')
        item.refresh_from_db()
        self.assertNotIn('difal', item.snapshot_fiscal or {})
        self.assertNotIn('DIFAL_INDEVIDO_OPERACAO', self._codigos_pendencias(nf))

    def test_alterar_ind_final_para_0_apos_difal_bloqueia_validacao_e_suprime_xml_ate_recalculo(self):
        nf = self._criar_nf(uf='BA', ie='', ie_isento=False, ind_final='1')
        aplicar_atualizacao_impostos_nfe(nf, usuario=self.user, motivo='Calcula DIFAL inicial')
        nf.refresh_from_db()
        item = nf.itens.first()
        assert item is not None
        self.assertTrue((item.snapshot_fiscal or {}).get('difal'))

        # Operador altera ind_final para '0' na conferência sem clicar em Atualizar impostos
        nf.ind_final = '0'
        nf.save(update_fields=['ind_final'])

        codigos = self._codigos_pendencias(nf)
        self.assertIn('DIFAL_INDEVIDO_OPERACAO', codigos)

        conf = montar_conferencia_nfe_saida(nf, incluir_checklist=False)
        self.assertFalse(conf['difal']['aplicavel'])
        self.assertTrue(any('695' in p for p in conf['difal']['pendencias']))

        preview = gerar_preview_xml_nfe_saida(nf)
        self.assertFalse(preview.get('bloqueado'), preview.get('mensagens'))
        xml = _limpar_ns(preview['xml'])
        self.assertIn('<indFinal>0</indFinal>', xml)
        self.assertNotIn('<ICMSUFDest>', xml)

        # Após clicar em Atualizar impostos, snapshot DIFAL obsoleto é limpo e pendência some
        aplicar_atualizacao_impostos_nfe(nf, usuario=self.user, motivo='Recalcula após indFinal=0')
        nf.refresh_from_db()
        item.refresh_from_db()
        self.assertNotIn('difal', item.snapshot_fiscal or {})
        self.assertNotIn('DIFAL_INDEVIDO_OPERACAO', self._codigos_pendencias(nf))

    def test_operacao_interna_com_entrega_em_outra_uf_nao_emite_icmsufdest_com_iddest_1(self):
        RegraFiscalSaida.objects.create(
            nome='SP -> SP Interna',
            cenario=self.cenario,
            escopo=self.escopo,
            ativo=True,
            uf_origem='SP',
            uf_destino='SP',
            cfop_venda='5102',
            cst_icms='00',
            aliquota_icms=Decimal('18'),
            cst_pis='01',
            aliquota_pis=Decimal('1.65'),
            cst_cofins='01',
            aliquota_cofins=Decimal('7.6'),
            difal_aplicavel=False,
        )
        RegraFiscalSaida.objects.create(
            nome='SP -> RJ DIFAL',
            cenario=self.cenario,
            escopo=self.escopo,
            ativo=True,
            uf_origem='SP',
            uf_destino='RJ',
            cfop_venda='6108',
            cst_icms='00',
            aliquota_icms=Decimal('12'),
            cst_pis='01',
            aliquota_pis=Decimal('1.65'),
            cst_cofins='01',
            aliquota_cofins=Decimal('7.6'),
            difal_aplicavel=True,
            aliquota_icms_interestadual=Decimal('12'),
            aliquota_icms_interna_destino=Decimal('20'),
        )
        nf = self._criar_nf(uf='SP', ie='', ie_isento=False, ind_final='1')
        nf.entrega_UF = 'RJ'
        nf.entrega_cUF = '33'
        nf.entrega_cMun = '3304557'
        nf.entrega_xMun = 'Rio de Janeiro'
        nf.entrega_xLgr = 'Rua Entrega RJ'
        nf.entrega_nro = '100'
        nf.entrega_xBairro = 'Centro'
        nf.entrega_CEP = '20040020'
        nf.entrega_cnpj = '12345678000199'
        nf.difal_endereco_entrada_fisica_confirmado = True
        nf.save()

        aplicar_atualizacao_impostos_nfe(nf, usuario=self.user, motivo='Teste interna entrega RJ')
        nf.refresh_from_db()
        item = nf.itens.first()
        assert item is not None
        self.assertNotIn('difal', item.snapshot_fiscal or {})

        preview = gerar_preview_xml_nfe_saida(nf)
        self.assertFalse(preview.get('bloqueado'), preview.get('mensagens'))
        xml = _limpar_ns(preview['xml'])
        self.assertIn('<idDest>1</idDest>', xml)
        self.assertNotIn('<ICMSUFDest>', xml)

    def test_cliente_passa_para_contribuinte_com_difal_obsoleto_bloqueia_e_suprime_xml(self):
        nf = self._criar_nf(uf='BA', ie='', ie_isento=False, ind_final='1')
        aplicar_atualizacao_impostos_nfe(nf, usuario=self.user, motivo='Calcula DIFAL inicial')

        # Cliente recebe IE depois da NF-e já ter snapshot DIFAL
        nf.cliente.ie = '123456789012'
        nf.cliente.ie_isento = False
        nf.cliente.save(update_fields=['ie', 'ie_isento'])

        codigos = self._codigos_pendencias(nf)
        self.assertIn('DIFAL_INDEVIDO_OPERACAO', codigos)

        preview = gerar_preview_xml_nfe_saida(nf)
        self.assertFalse(preview.get('bloqueado'), preview.get('mensagens'))
        xml = _limpar_ns(preview['xml'])
        self.assertIn('<indIEDest>1</indIEDest>', xml)
        self.assertNotIn('<ICMSUFDest>', xml)
