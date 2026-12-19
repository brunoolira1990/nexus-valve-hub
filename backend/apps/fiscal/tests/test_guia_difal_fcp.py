"""Etapa 4 — guias DIFAL/FCP por UF a partir da NF-e de saída.

Cobre: tabela das 27 UFs, proposta AL (DAR)/GNRE/SP (DARE)/ES (DUA),
leitura do XML autorizado e do snapshot, idempotência nota+tipo,
título a pagar vinculado, dados do portal/anexos, paga/cancelada e API.
Nenhuma guia real é emitida: tudo é registro assistido no ERP.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.financeiro.models import CategoriaFinanceira, TituloFinanceiro
from apps.fiscal.guia_difal_config_uf import CONFIG_PADRAO_POR_UF, UFS_27
from apps.fiscal.guia_difal_servico import (
    GuiaDifalError,
    cancelar_guia,
    extrair_totais_difal_xml,
    gerar_guias_difal_fcp,
    listar_configs_uf,
    marcar_guia_paga,
    montar_proposta_guias,
    registrar_dados_portal,
)
from apps.fiscal.models import ConfiguracaoGuiaDifalUf, GuiaDifalFcp, NFeSaida
from apps.produtos.models import FamiliaProduto, Produto

User = get_user_model()

XML_AL = (
    '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe>'
    '<total><ICMSTot><vBC>0.00</vBC><vICMS>0.00</vICMS>'
    '<vFCPUFDest>65.89</vFCPUFDest><vICMSUFDest>956.48</vICMSUFDest>'
    '<vICMSUFRemet>0.00</vICMSUFRemet><vNF>10000.00</vNF></ICMSTot></total>'
    '</infNFe></NFe></nfeProc>'
)


def _nfe(cliente, empresa, *, numero='469', xml=XML_AL, uf_destino='AL',
         status=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO):
    return NFeSaida.objects.create(
        numero=f'NF-{numero}',
        cliente=cliente,
        empresa_emitente=empresa,
        data=date(2026, 12, 14),
        valor_total=Decimal('10000.00'),
        status='AUTORIZADA',
        ind_final='1',
        difal_uf_destino=uf_destino,
        ambiente_emissao='producao',
        numero_nfe=numero,
        serie_nfe='1',
        chave_acesso='35261203999200000150550010000004691000004690',
        status_emissao_sefaz=status,
        xml_autorizado=xml,
    )


class GuiaDifalFcpTest(TestCase):
    def setUp(self) -> None:
        self.empresa = Empresa.objects.create(
            razao_social='Nexus Válvulas Teste',
            cnpj='44.444.444/0001-44',
            ie='111222333444',
            uf='SP',
            cidade='São Paulo',
        )
        self.cliente_al = Cliente.objects.create(
            razao_social='CONY Teste',
            cnpj='55.555.555/0001-55',
            uf='AL',
            cidade='Maceió',
        )
        self.user = User.objects.create_user('guiauser', 'g@test.com', 'x')
        CategoriaFinanceira.objects.create(nome='Impostos e tributos')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    # --- tabela de configuração -------------------------------------
    def test_tabela_27_ufs_populada(self) -> None:
        self.assertEqual(len(UFS_27), 27)
        self.assertEqual(set(CONFIG_PADRAO_POR_UF), set(UFS_27))
        configs = listar_configs_uf()
        self.assertEqual(len(configs), 27)
        # Migration popula o espelho no banco.
        self.assertEqual(ConfiguracaoGuiaDifalUf.objects.count(), 27)

    def test_canais_por_uf(self) -> None:
        por_uf = {c['uf']: c for c in listar_configs_uf()}
        self.assertEqual(por_uf['AL']['canal'], 'DAR_UF')
        self.assertEqual(por_uf['AL']['receita_difal_operacao'], '13189-0')
        self.assertEqual(por_uf['AL']['receita_fcp_operacao'], '50068-2')
        self.assertEqual(por_uf['AL']['receita_difal_apuracao'], '13190-3')
        self.assertEqual(por_uf['AL']['receita_fcp_apuracao'], '50069-0')
        self.assertTrue(por_uf['AL']['fcp_guia_separada'])
        self.assertEqual(por_uf['SP']['canal'], 'DARE_SP')
        self.assertTrue(por_uf['SP']['receitas_confirmadas'])
        self.assertEqual(por_uf['SP']['receita_difal_operacao'], '101-6')
        self.assertEqual(por_uf['SP']['receita_difal_apuracao'], '102-8')
        self.assertEqual(por_uf['SP']['receita_fcp_operacao'], '103-0')
        self.assertEqual(por_uf['SP']['receita_fcp_apuracao'], '104-1')
        self.assertTrue(por_uf['SP']['fcp_guia_separada'])
        self.assertEqual(por_uf['ES']['canal'], 'DUA_ES')
        self.assertTrue(por_uf['ES']['receitas_confirmadas'])
        self.assertEqual(por_uf['ES']['receita_difal_operacao'], '386-7')
        self.assertEqual(por_uf['ES']['receita_difal_apuracao'], '386-7')
        self.assertEqual(por_uf['ES']['receita_fcp_operacao'], '162-7')
        self.assertEqual(por_uf['ES']['receita_fcp_apuracao'], '162-7')
        self.assertTrue(por_uf['ES']['fcp_guia_separada'])
        gnre = [c for c in por_uf.values() if c['canal'] == 'GNRE']
        self.assertEqual(len(gnre), 24)  # 27 - AL(DAR) - SP - ES
        for cfg in gnre:
            self.assertEqual(cfg['receita_difal_operacao'], '10010-2')
            self.assertEqual(cfg['receita_difal_apuracao'], '10011-0')
            self.assertEqual(cfg['receita_fcp_operacao'], '10012-9')
            self.assertEqual(cfg['receita_fcp_apuracao'], '10013-7')

    # --- leitura de valores ------------------------------------------
    def test_extrai_totais_do_xml(self) -> None:
        totais = extrair_totais_difal_xml(XML_AL)
        self.assertEqual(totais['v_icms_uf_dest'], Decimal('956.48'))
        self.assertEqual(totais['v_fcp_uf_dest'], Decimal('65.89'))
        self.assertIsNone(extrair_totais_difal_xml(''))
        self.assertIsNone(extrair_totais_difal_xml('<quebrado'))

    def test_proposta_al_duas_guias_dar(self) -> None:
        nfe = _nfe(self.cliente_al, self.empresa)
        proposta = montar_proposta_guias(nfe)
        self.assertTrue(proposta['pode_gerar'])
        self.assertEqual(proposta['uf_destino'], 'AL')
        self.assertEqual(proposta['valores']['fonte'], 'XML_AUTORIZADO')
        guias = {g['tipo']: g for g in proposta['guias_propostas']}
        self.assertEqual(guias['DIFAL']['valor'], Decimal('956.48'))
        self.assertEqual(guias['DIFAL']['receita_codigo'], '13189-0')
        self.assertEqual(guias['FCP']['valor'], Decimal('65.89'))
        self.assertEqual(guias['FCP']['receita_codigo'], '50068-2')
        self.assertEqual(guias['DIFAL']['vencimento'], date(2026, 12, 14))
        assistidos = proposta['dados_assistidos']
        self.assertEqual(assistidos['nfe']['ind_ie_dest'], '9')
        self.assertEqual(assistidos['destinatario']['uf'], 'AL')

    def test_proposta_gnre_e_apuracao(self) -> None:
        cliente = Cliente.objects.create(
            razao_social='Cliente BA', cnpj='66.666.666/0001-66', uf='BA',
        )
        nfe = _nfe(cliente, self.empresa, numero='470', uf_destino='BA')
        proposta = montar_proposta_guias(nfe)
        guias = {g['tipo']: g for g in proposta['guias_propostas']}
        self.assertEqual(proposta['config']['canal'], 'GNRE')
        self.assertEqual(guias['DIFAL']['receita_codigo'], '10010-2')
        self.assertEqual(guias['FCP']['receita_codigo'], '10012-9')
        proposta_ap = montar_proposta_guias(nfe, regime='APURACAO')
        guias_ap = {g['tipo']: g for g in proposta_ap['guias_propostas']}
        self.assertEqual(guias_ap['DIFAL']['receita_codigo'], '10011-0')
        self.assertEqual(guias_ap['FCP']['receita_codigo'], '10013-7')

    def test_proposta_sp_es_receitas_confirmadas(self) -> None:
        # SP/ES confirmados em fonte oficial em 18/12/2026 (ver
        # guia_difal_config_uf): proposta sem o alerta de receita a
        # confirmar e com os códigos oficiais do regime por operação.
        esperado = {
            'SP': ('DARE_SP', '101-6', '103-0'),
            'ES': ('DUA_ES', '386-7', '162-7'),
        }
        for uf, (canal, cod_difal, cod_fcp) in esperado.items():
            cliente = Cliente.objects.create(
                razao_social=f'Cliente {uf}',
                cnpj=f'77.777.777/000{1 if uf == "SP" else 2}-7{1 if uf == "SP" else 2}',
                uf=uf,
            )
            nfe = _nfe(cliente, self.empresa, numero=f'48{uf}', uf_destino=uf)
            proposta = montar_proposta_guias(nfe)
            self.assertEqual(proposta['config']['canal'], canal)
            self.assertTrue(proposta['config']['receitas_confirmadas'])
            self.assertFalse(
                any('a confirmar' in a for a in proposta['alertas']),
                proposta['alertas'],
            )
            guias = {g['tipo']: g for g in proposta['guias_propostas']}
            self.assertEqual(guias['DIFAL']['receita_codigo'], cod_difal)
            self.assertEqual(guias['FCP']['receita_codigo'], cod_fcp)

    def test_snapshot_itens_sem_xml(self) -> None:
        fam = FamiliaProduto.objects.create(
            codigo_figura='FAGUIA',
            descricao_base='Fam',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        prod = Produto.objects.create(
            familia=fam, descricao='Válvula', modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='P-GUIA', unidade='PC', ncm='84818099',
        )
        nfe = _nfe(self.cliente_al, self.empresa, numero='471', xml='')
        nfe.itens.create(
            produto=prod, quantidade=Decimal('1'), valor=Decimal('10000'),
            snapshot_fiscal={'difal': {
                'aplicavel': True,
                'v_icms_uf_dest': '956.48',
                'v_fcp_uf_dest': '65.89',
                'p_fcp_uf_dest': '1.00',
            }},
        )
        proposta = montar_proposta_guias(nfe)
        self.assertEqual(proposta['valores']['fonte'], 'SNAPSHOT_ITENS')
        self.assertEqual(proposta['valores']['v_icms_uf_dest'], Decimal('956.48'))

    def test_bloqueia_nota_nao_autorizada_e_sem_difal(self) -> None:
        nfe = _nfe(
            self.cliente_al, self.empresa, numero='472',
            status=NFeSaida.StatusEmissaoSefaz.XML_GERADO,
        )
        with self.assertRaises(GuiaDifalError):
            gerar_guias_difal_fcp(nfe.id, usuario=self.user)
        xml_zero = XML_AL.replace('956.48', '0.00').replace('65.89', '0.00')
        nfe2 = _nfe(self.cliente_al, self.empresa, numero='473', xml=xml_zero)
        proposta = montar_proposta_guias(nfe2)
        self.assertFalse(proposta['pode_gerar'])
        self.assertTrue(any('sem DIFAL' in b for b in proposta['bloqueios']))

    # --- geração + título + idempotência ------------------------------
    def test_gera_guias_e_titulos_idempotente(self) -> None:
        nfe = _nfe(self.cliente_al, self.empresa)
        resultado = gerar_guias_difal_fcp(nfe.id, usuario=self.user)
        self.assertEqual(len(resultado['guias']), 2)
        self.assertTrue(all(g['criada'] for g in resultado['guias']))
        guias = GuiaDifalFcp.objects.filter(nfe_saida=nfe)
        self.assertEqual(guias.count(), 2)
        difal = guias.get(tipo='DIFAL')
        self.assertEqual(difal.status, GuiaDifalFcp.Status.GERADA)
        self.assertEqual(difal.canal, 'DAR_UF')
        self.assertEqual(difal.receita_codigo, '13189-0')
        self.assertTrue(difal.receita_confirmada)
        titulo = difal.titulo_pagar
        self.assertIsNotNone(titulo)
        self.assertEqual(titulo.tipo, TituloFinanceiro.Tipo.PAGAR)
        self.assertEqual(titulo.valor_original, Decimal('956.48'))
        self.assertEqual(titulo.origem_tipo, TituloFinanceiro.OrigemTipo.GUIA_DIFAL_FCP)
        self.assertEqual(titulo.origem_id, difal.id)
        self.assertEqual(titulo.codigo_receita, '13189-0')
        self.assertEqual(titulo.tipo_tributo, TituloFinanceiro.TipoTributo.ICMS)
        self.assertEqual(titulo.data_vencimento, date(2026, 12, 14))
        # Auditoria central da guia e do título.
        self.assertTrue(RegistroAuditoria.objects.filter(
            app_label='fiscal', model_name='guiadifalfcp',
            object_id=difal.id, acao='guia_difal_fcp_gerada',
        ).exists())
        # Reexecução não duplica guia nem título.
        resultado2 = gerar_guias_difal_fcp(nfe.id, usuario=self.user)
        self.assertTrue(all(not g['criada'] for g in resultado2['guias']))
        self.assertEqual(GuiaDifalFcp.objects.filter(nfe_saida=nfe).count(), 2)
        self.assertEqual(
            TituloFinanceiro.objects.filter(
                origem_tipo=TituloFinanceiro.OrigemTipo.GUIA_DIFAL_FCP,
            ).count(),
            2,
        )

    def test_gera_com_valor_e_vencimento_editados(self) -> None:
        nfe = _nfe(self.cliente_al, self.empresa, numero='474')
        resultado = gerar_guias_difal_fcp(
            nfe.id, usuario=self.user,
            vencimento=date(2026, 12, 20),
            valores_editados={'DIFAL': '950.00'},
        )
        difal = next(g['guia'] for g in resultado['guias'] if g['guia'].tipo == 'DIFAL')
        self.assertEqual(difal.valor, Decimal('950.00'))
        self.assertEqual(difal.vencimento, date(2026, 12, 20))
        self.assertEqual(difal.titulo_pagar.valor_original, Decimal('950.00'))
        self.assertEqual(difal.snapshot_dados['valor_xml'], '956.48')

    # --- portal / paga / cancelada ------------------------------------
    def test_dados_portal_anexo_e_paga_com_comprovante(self) -> None:
        nfe = _nfe(self.cliente_al, self.empresa, numero='475')
        gerar_guias_difal_fcp(nfe.id, usuario=self.user)
        guia = GuiaDifalFcp.objects.get(nfe_saida=nfe, tipo='DIFAL')
        pdf = SimpleUploadedFile('dar.pdf', b'%PDF-1.4 teste', content_type='application/pdf')
        guia = registrar_dados_portal(
            guia.id, usuario=self.user,
            numero_guia='204181080',
            linha_digitavel='8589 0000095 6480 131890 000000 000000',
            codigo_barras='85890000095648131890000000000000000000000000',
            pdf_guia=pdf,
        )
        self.assertEqual(guia.numero_guia, '204181080')
        self.assertIsNotNone(guia.emitida_no_portal_em)
        self.assertTrue(guia.pdf_guia)
        guia.titulo_pagar.refresh_from_db()
        self.assertEqual(guia.titulo_pagar.numero_guia, '204181080')

        comprovante = SimpleUploadedFile(
            'comp.pdf', b'%PDF-1.4 comp', content_type='application/pdf',
        )
        guia = marcar_guia_paga(
            guia.id, usuario=self.user,
            paga_em=date(2026, 12, 14), comprovante=comprovante,
        )
        self.assertEqual(guia.status, GuiaDifalFcp.Status.PAGA)
        self.assertEqual(guia.valor_pago, Decimal('956.48'))
        self.assertTrue(guia.comprovante_pagamento)
        with self.assertRaises(GuiaDifalError):
            cancelar_guia(guia.id, usuario=self.user, motivo='tarde demais')

    def test_cancelar_cancela_titulo_e_libera_regeracao(self) -> None:
        nfe = _nfe(self.cliente_al, self.empresa, numero='476')
        gerar_guias_difal_fcp(nfe.id, usuario=self.user)
        guia = GuiaDifalFcp.objects.get(nfe_saida=nfe, tipo='FCP')
        titulo_id = guia.titulo_pagar_id
        guia = cancelar_guia(guia.id, usuario=self.user, motivo='Guia errada')
        self.assertEqual(guia.status, GuiaDifalFcp.Status.CANCELADA)
        titulo = TituloFinanceiro.objects.get(pk=titulo_id)
        self.assertTrue(titulo.cancelado)
        self.assertEqual(titulo.status, TituloFinanceiro.Status.CANCELADO)
        # Nova geração cria outra guia FCP (a cancelada não bloqueia).
        resultado = gerar_guias_difal_fcp(nfe.id, usuario=self.user)
        fcp = next(g for g in resultado['guias'] if g['guia'].tipo == 'FCP')
        self.assertTrue(fcp['criada'])
        self.assertNotEqual(fcp['guia'].id, guia.id)

    # --- API -----------------------------------------------------------
    def test_api_proposta_gerar_lista_e_filtros(self) -> None:
        nfe = _nfe(self.cliente_al, self.empresa, numero='477')
        resp = self.client.get(
            '/api/fiscal/guias-difal-fcp/proposta/', {'nfe_saida': nfe.id},
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertTrue(resp.data['pode_gerar'])
        self.assertEqual(resp.data['config']['canal'], 'DAR_UF')
        self.assertEqual(len(resp.data['guias_propostas']), 2)

        resp = self.client.post(
            '/api/fiscal/guias-difal-fcp/gerar/',
            {'nfe_saida': nfe.id, 'vencimento': '2026-12-14'},
            format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(len(resp.data['guias']), 2)
        guia_id = resp.data['guias'][0]['id']

        resp = self.client.get('/api/fiscal/guias-difal-fcp/', {'uf': 'AL'})
        self.assertEqual(resp.status_code, 200)
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertEqual(len(resultados), 2)
        resp = self.client.get(
            '/api/fiscal/guias-difal-fcp/', {'uf': 'BA', 'status': 'GERADA'},
        )
        resultados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        self.assertEqual(len(resultados), 0)

        resp = self.client.get('/api/fiscal/guias-difal-fcp/config-ufs/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['results']), 27)

        resp = self.client.post(
            f'/api/fiscal/guias-difal-fcp/{guia_id}/marcar-paga/',
            {'paga_em': '2026-12-14'}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data['status'], 'PAGA')
