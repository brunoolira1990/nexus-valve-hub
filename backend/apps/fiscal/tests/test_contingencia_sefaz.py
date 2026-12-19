"""Testes do módulo de contingência SEFAZ (NF-e).

Cobertura:
- Bloqueio de tpEmis inválido/descontinuado (FS-IA, SCAN, FS-DA, off-line).
- Registro e encerramento de contingência (uma ativa por vez).
- Emissão em contingência EPEC (tpEmis=4): chave recomputada, XML assinado
  com dhCont/xJust, status XML_ASSINADO, evento registrado.
- Emissão SVC-AN (tpEmis=6) em produção com transmissão mockada: autoriza,
  grava protocolo e chave com tpEmis=6.
- URLs SVC atuais no adaptador PyNFe e delegação da emissão produção.
- Transmissão de pendentes (mock da transmissão normal).
"""

from datetime import datetime, timedelta, timezone as dt_tz

from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone

from apps.fiscal.contingencia_sefaz import (
    PRAZO_CONTINGENCIA_HORAS,
    ContingenciaSefazError,
    encerrar_contingencia,
    emitir_em_contingencia,
    registrar_contingencia,
    transmitir_pendentes_contingencia,
)
from apps.fiscal.models import ContingenciaSefaz, NFeSaida


class _FixtureMixin:
    """Helpers mínimos para fixtures compartilhados entre os testes."""

    def _empresa(self):
        from apps.cadastros.models import Empresa

        # Padrão dos testes de emissão existentes: campos mínimos e CNPJ
        # determinístico válido. A IE é complementada pela camada de preview
        # quando a empresa possui insenção configurada em homologação.
        empresa, _ = Empresa.objects.update_or_create(
            cnpj='12345678000195',
            defaults={
                'razao_social': 'Empresa Contingência Validação',
                'logradouro': 'Rua Teste',
                'numero': '100',
                'bairro': 'Centro',
                'cidade': 'São Paulo',
                'uf': 'SP',
                'cep': '01001000',
                'ie': '110042490114',
                'regime_tributario': 'Lucro Presumido',
                'senha_certificado': 'test123',
            },
        )
        if not empresa.certificado_arquivo:
            pfx_bytes = _gerar_pfx_teste()
            empresa.certificado_arquivo.save('t.pfx', ContentFile(pfx_bytes), save=True)
        _garantir_numeracao(empresa)
        return empresa

    def _pedido_e_nf(self, empresa, status=NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO):
        from apps.comercial.models import PedidoVenda
        from apps.fiscal.models import ItemNFeSaida
        from apps.produtos.models import Produto

        pedido, _ = PedidoVenda.objects.get_or_create(
            numero='PV-CONTING',
            defaults={
                'cliente': self._cliente(),
                'empresa_emitente': empresa,
                'data': timezone.now().date(),
                'valor_total': '100.00',
                'status': 'CONCLUIDO',
            },
        )
        produto, _ = Produto.objects.get_or_create(
            codigo_completo='SKU-CONTING',
            defaults={
                'descricao': 'Produto Contingência',
                'ncm': '84818200',
                'preco_venda': '100.00',
                'tipo_fisico': 'valvula',
                'unidade_venda_padrao': 'UN',
            },
        )
        nf, _ = NFeSaida.objects.get_or_create(
            numero='RASCUNHO-CONTING',
            defaults={
                'pedido_venda': pedido,
                'cliente': pedido.cliente,
                'data': timezone.now(),
                'status_emissao_sefaz': status,
                'ambiente_emissao': NFeSaida.AmbienteEmissao.HOMOLOGACAO,
                'indicadores_fiscais_confirmados': True,
                'tipo_emissao': '1',
                'empresa_emitente': empresa,
            },
        )
        ItemNFeSaida.objects.get_or_create(
            nf=nf,
            produto=produto,
            defaults={
                'quantidade': '1.000',
                'valor': '100.00',
                'snapshot_fiscal': {'cfop': '5102', 'cst_icms': '00', 'ncm': '84818200'},
            },
        )
        return nf

    def _cliente(self):
        from apps.cadastros.models import Cliente

        cliente, _ = Cliente.objects.get_or_create(
            cnpj='51021317000199',
            defaults={
                'razao_social': 'Cliente Contingência',
                'logradouro': 'Rua Cliente',
                'numero': '200',
                'bairro': 'Centro',
                'uf': 'RJ',
                'cidade': 'Rio de Janeiro',
                'cep': '20010000',
                'ie_isento': True,
            },
        )
        return cliente


def _gerar_pfx_teste(senha: str = 'test123') -> bytes:
    """Gera um PFX autoassinado de teste (equivalente ao helper do teste 402)."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Empresa Teste')])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(dt_tz.utc) - timedelta(days=1))
        .not_valid_after(datetime.now(dt_tz.utc) + timedelta(days=365))
        .sign(key, hashes.SHA256())
    )
    return serialization.pkcs12.serialize_key_and_certificates(
        b'cert', key, cert, None, serialization.BestAvailableEncryption(senha.encode()),
    )


def _garantir_numeracao(empresa):
    from apps.fiscal.nfe_emissao.numeracao_defaults import ensure_numeracao_padrao_nfe

    ensure_numeracao_padrao_nfe(empresa)


def _mock_evento_epec_ok():
    """Mock da transmissão do evento EPEC (sem rede) com protocolo gravado."""
    import unittest.mock as mock

    def _fake(nf, empresa, *, usuario=None):
        from apps.fiscal.contingencia_sefaz import _registrar_evento_contingencia
        from apps.fiscal.nfe_saida_efeitos import _lock_nfe_saida
        from django.db import transaction

        with transaction.atomic():
            nf_lock = _lock_nfe_saida(nf.pk)
            nf_lock.protocolo_autorizacao = '591260000000001'
            nf_lock.cstat_autorizacao = '136'
            nf_lock.save(update_fields=['protocolo_autorizacao', 'cstat_autorizacao'])
            _registrar_evento_contingencia(
                nf_lock,
                tipo='CONTINGENCIA_EPEC_ATIVADA',
                resumo={'tp_evento': '110140', 'cStat': '136', 'protocolo': '591260000000001'},
                observacao='Evento EPEC registrado (mock de teste).',
                usuario=usuario,
            )
        return {
            'autorizado': False,
            'protocolo': '591260000000001',
            'cstat': '136',
            'xmotivo': 'Evento registrado, mas não vinculado a NF-e',
            'status_emissao_sefaz': nf.status_emissao_sefaz,
        }

    return mock.patch(
        'apps.fiscal.contingencia_sefaz._transmitir_evento_epec',
        side_effect=_fake,
    )

class ContingenciaRegistroTest(TestCase):
    def test_tp_emis_normal_rejeitado(self):
        empresa = _FixtureMixin()._empresa()
        with self.assertRaises(ContingenciaSefazError) as ctx:
            registrar_contingencia(empresa, motivo='teste', tp_emis='1')
        self.assertIn('não é um modo de contingência', str(ctx.exception))

    def test_tp_emis_descontinuados_bloqueados(self):
        empresa = _FixtureMixin()._empresa()
        for tp in ('2', '3', '5', '9'):
            with self.subTest(tp=tp), self.assertRaises(ContingenciaSefazError):
                registrar_contingencia(empresa, motivo='teste', tp_emis=tp)

    def test_registrar_e_encerrar(self):
        empresa = _FixtureMixin()._empresa()
        reg = registrar_contingencia(empresa, motivo='SEFAZ fora do ar', tp_emis='6')
        self.assertEqual(reg.tp_emis, '6')
        self.assertTrue(reg.ativa)
        with self.assertRaises(ContingenciaSefazError):
            registrar_contingencia(empresa, motivo='segunda', tp_emis='6')
        enc = encerrar_contingencia(empresa)
        self.assertFalse(enc.ativa)
        self.assertIsNotNone(enc.encerrada_em)
        # Nova contingência pode ser ativada após encerrar.
        reg2 = registrar_contingencia(empresa, motivo='nova', tp_emis='7')
        self.assertEqual(reg2.tp_emis, '7')


class ContingenciaEmissaoTest(_FixtureMixin, TestCase):
    def test_emitir_epec_recomputa_chave(self):
        mixin = _FixtureMixin()
        empresa = mixin._empresa()
        nf = mixin._pedido_e_nf(empresa)
        _garantir_numeracao(empresa)
        # Reservar numeração (chave real com tpEmis=1).
        from apps.fiscal.nfe_emissao.numeracao import reservar_numeracao_nfe

        reservar_numeracao_nfe(nf, usuario=None)
        nf.refresh_from_db()
        chave_original = nf.chave_acesso
        self.assertEqual(chave_original[34:35], '1')

        registrar_contingencia(empresa, motivo='teste epec contingencia', tp_emis='4')
        with _mock_evento_epec_ok() as tx_epec:
            resultado = emitir_em_contingencia(nf, usuario=None)
        tx_epec.assert_called_once()

        nf.refresh_from_db()
        self.assertEqual(nf.tipo_emissao, '4')
        self.assertEqual(nf.chave_acesso[34:35], '4')
        self.assertNotEqual(nf.chave_acesso, chave_original)
        self.assertEqual(nf.status_emissao_sefaz, NFeSaida.StatusEmissaoSefaz.XML_ASSINADO)
        self.assertIn('<tpEmis>4</tpEmis>', nf.xml_assinado)
        self.assertIn('<dhCont>', nf.xml_assinado)
        self.assertIn('<xJust>', nf.xml_assinado)
        self.assertIn(f'Id="NFe{nf.chave_acesso}"', nf.xml_assinado)
        self.assertEqual(resultado['tp_emis'], '4')
        self.assertEqual(resultado['protocolo'], '591260000000001')
        self.assertEqual(resultado['cstat'], '136')
        self.assertTrue(resultado['pendente_transmissao'])
        self.assertTrue(
            nf.eventos.filter(tipo_evento='CONTINGENCIA_EPEC_ATIVADA').exists()
        )
        self.assertEqual(resultado['prazo_horas'], PRAZO_CONTINGENCIA_HORAS)
        self.assertTrue(nf.eventos.filter(tipo_evento='CONTINGENCIA_EMITIDA').exists())

    def test_emitir_sem_contingencia_ativa_rejeita(self):
        mixin = _FixtureMixin()
        empresa = mixin._empresa()
        nf = mixin._pedido_e_nf(empresa)
        with self.assertRaises(ContingenciaSefazError) as ctx:
            emitir_em_contingencia(nf, usuario=None)
        self.assertIn('Nenhuma contingência', str(ctx.exception))

    def test_dupla_emissao_contingencia_rejeitada(self):
        mixin = _FixtureMixin()
        empresa = mixin._empresa()
        nf = mixin._pedido_e_nf(empresa)
        _garantir_numeracao(empresa)
        from apps.fiscal.nfe_emissao.numeracao import reservar_numeracao_nfe

        reservar_numeracao_nfe(nf, usuario=None)
        registrar_contingencia(empresa, motivo='teste contingencia', tp_emis='4')
        with _mock_evento_epec_ok():
            emitir_em_contingencia(nf, usuario=None)
        with self.assertRaises(ContingenciaSefazError) as ctx:
            emitir_em_contingencia(nf, usuario=None)
        self.assertIn('Evento EPEC já registrado', str(ctx.exception))

    def test_transmitir_pendentes(self):
        mixin = _FixtureMixin()
        empresa = mixin._empresa()
        nf = mixin._pedido_e_nf(empresa)
        _garantir_numeracao(empresa)
        from apps.fiscal.nfe_emissao.numeracao import reservar_numeracao_nfe

        reservar_numeracao_nfe(nf, usuario=None)
        registrar_contingencia(empresa, motivo='teste contingencia', tp_emis='4')
        with _mock_evento_epec_ok():
            emitir_em_contingencia(nf, usuario=None)

        # Mock: a transmissão da NF completa é chamada com a NF de contingência.
        import unittest.mock as mock

        with mock.patch('apps.fiscal.contingencia_sefaz._transmitir_nf_contingencia') as tx:
            tx.return_value = {'autorizada': True}
            resumo = transmitir_pendentes_contingencia(empresa, usuario=None)

        self.assertEqual(resumo['total'], 1)
        self.assertEqual(len(resumo['sucesso']), 1)
        self.assertEqual(len(resumo['falhas']), 0)
        tx.assert_called_once()
        nf.refresh_from_db()
        self.assertEqual(nf.tipo_emissao, '4')


class ContingenciaSvcAnProducaoTest(_FixtureMixin, TestCase):
    def test_emitir_svc_an_producao_autoriza(self):
        import unittest.mock as mock

        from django.test import override_settings

        from apps.fiscal.nfe_emissao.retorno_sefaz import (
            DadosLoteSefaz,
            DadosProtocoloNFe,
            ResultadoAutorizacaoSefaz,
        )
        from apps.fiscal.nfe_emissao.numeracao import reservar_numeracao_nfe

        empresa = self._empresa()
        nf = self._pedido_e_nf(
            empresa, status=NFeSaida.StatusEmissaoSefaz.ERRO_RETORNO_SEFAZ,
        )
        nf.ambiente_emissao = NFeSaida.AmbienteEmissao.PRODUCAO
        nf.save(update_fields=['ambiente_emissao'])
        with override_settings(NFE_PRODUCAO_HABILITADA=True):
            reservar_numeracao_nfe(
                nf, ambiente=NFeSaida.AmbienteEmissao.PRODUCAO, usuario=None,
            )
        nf.refresh_from_db()
        self.assertEqual(nf.chave_acesso[34:35], '1')

        registrar_contingencia(
            empresa,
            motivo='SEFAZ-SP indisponivel; contingencia SVC-AN ativada',
            tp_emis='6',
        )
        resultado_fake = ResultadoAutorizacaoSefaz(
            status_final='AUTORIZADA_PRODUCAO',
            autorizado=True,
            rejeitado=False,
            lote=DadosLoteSefaz(c_stat='104', x_motivo='Lote processado'),
            nfe=DadosProtocoloNFe(
                c_stat='100',
                x_motivo='Autorizado o uso da NF-e',
                protocolo='135260000000001',
                dh_recbto='2026-12-11T11:10:00-03:00',
            ),
            xml_retorno_lote='<retEnviNFe/>',
            xml_protocolo='<protNFe/>',
            xml_autorizado='<nfeProc/>',
        )
        with override_settings(NFE_PRODUCAO_HABILITADA=True), mock.patch(
            'apps.fiscal.contingencia_sefaz._transmitir_svc',
            return_value=resultado_fake,
        ) as tx, mock.patch(
            'apps.fiscal.nfe_saida_financeiro.'
            'gerar_contas_receber_automatico_apos_autorizacao_producao',
            return_value={'gerado': False},
        ):
            resultado = emitir_em_contingencia(nf, usuario=None)

        tx.assert_called_once()
        self.assertTrue(resultado['autorizado'])
        self.assertEqual(resultado['protocolo'], '135260000000001')
        nf.refresh_from_db()
        self.assertEqual(nf.tipo_emissao, '6')
        self.assertEqual(nf.chave_acesso[34:35], '6')
        self.assertEqual(
            nf.status_emissao_sefaz,
            NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
        )
        self.assertIn('<tpEmis>6</tpEmis>', nf.xml_assinado)
        self.assertIn('<dhCont>', nf.xml_assinado)
        self.assertIn('<xJust>', nf.xml_assinado)
        self.assertIn(f'Id="NFe{nf.chave_acesso}"', nf.xml_assinado)

    def test_urls_svc_atuais_no_adaptador(self):
        from apps.fiscal.nfe_integracao.adapters.pynfe_adapter import (
            criar_comunicacao_contingencia,
        )

        prod = criar_comunicacao_contingencia(
            'SP', 'cert.pfx', 'x', homologacao=False, tp_emis='6',
        )
        self.assertEqual(
            prod._get_url('nfe', 'AUTORIZACAO'),
            'https://www.sefazvirtual.fazenda.gov.br/NFeAutorizacao4/NFeAutorizacao4.asmx',
        )
        hom = criar_comunicacao_contingencia(
            'SP', 'cert.pfx', 'x', homologacao=True, tp_emis='6',
        )
        self.assertEqual(
            hom._get_url('nfe', 'AUTORIZACAO'),
            'https://hom.sefazvirtual.fazenda.gov.br/NFeAutorizacao4/NFeAutorizacao4.asmx',
        )
        rs = criar_comunicacao_contingencia(
            'SP', 'cert.pfx', 'x', homologacao=False, tp_emis='7',
        )
        self.assertEqual(
            rs._get_url('nfe', 'AUTORIZACAO'),
            'https://nfe.svrs.rs.gov.br/ws/NfeAutorizacao/NFeAutorizacao4.asmx',
        )

    def test_emissao_producao_delega_para_contingencia_ativa(self):
        import unittest.mock as mock

        empresa = self._empresa()
        nf = self._pedido_e_nf(empresa)
        registrar_contingencia(
            empresa, motivo='SEFAZ-SP indisponivel SVC-AN', tp_emis='6',
        )
        fake = {
            'autorizado': True,
            'pendente_transmissao': False,
            'mensagem': 'autorizada svc',
            'cstat': '100',
            'xmotivo': 'Autorizado o uso da NF-e',
            'protocolo': '135260000000002',
        }
        with mock.patch(
            'apps.fiscal.nfe_emissao.servico_producao.exigir_producao_habilitada',
        ), mock.patch(
            'apps.fiscal.nfe_emissao.permissoes_producao.'
            'exigir_permissao_usuario_producao',
        ), mock.patch(
            'apps.fiscal.nfe_emissao.servico_producao.validar_pre_emissao_producao',
        ), mock.patch(
            'apps.fiscal.contingencia_sefaz.emitir_em_contingencia',
            return_value=fake,
        ) as emitir:
            from apps.fiscal.nfe_emissao.servico_producao import emitir_nfe_producao

            payload = emitir_nfe_producao(
                nf,
                usuario=None,
                confirmacao_payload={
                    'confirmar_emissao_producao': True,
                    'confirmar_ambiente': 'PRODUCAO_SEFAZ',
                },
            )
        emitir.assert_called_once()
        self.assertTrue(payload['autorizado'])
        self.assertEqual(payload['protocolo'], '135260000000002')
        self.assertEqual(payload['etapa'], 'CONTINGENCIA_SEFAZ')

class ContingenciaEpecEventoDanfeTest(_FixtureMixin, TestCase):
    def _nf_epec_emitida(self):
        empresa = self._empresa()
        nf = self._pedido_e_nf(empresa)
        _garantir_numeracao(empresa)
        from apps.fiscal.nfe_emissao.numeracao import reservar_numeracao_nfe

        reservar_numeracao_nfe(nf, usuario=None)
        registrar_contingencia(empresa, motivo='teste epec evento', tp_emis='4')
        with _mock_evento_epec_ok():
            emitir_em_contingencia(nf, usuario=None)
        nf.refresh_from_db()
        return empresa, nf

    def test_montar_xml_evento_epec(self):
        from lxml import etree

        from apps.fiscal.contingencia_sefaz import _montar_xml_evento_epec

        empresa, nf = self._nf_epec_emitida()
        evento = _montar_xml_evento_epec(nf, empresa, homologacao=True)
        xml = etree.tostring(evento, encoding='unicode')
        self.assertIn(f'Id="ID110140{nf.chave_acesso}01"', xml)
        self.assertIn('<cOrgao>91</cOrgao>', xml)
        self.assertIn('<tpEvento>110140</tpEvento>', xml)
        self.assertIn('<descEvento>EPEC</descEvento>', xml)
        self.assertIn('<tpAutor>1</tpAutor>', xml)
        self.assertIn('<vNF>', xml)
        self.assertIn('<UF>RJ</UF>', xml)

    def test_danfe_marca_contingencia_e_preview_usa_xml_assinado(self):
        from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import (
            gerar_danfe_bfr_de_nfe_saida_preview,
        )
        from apps.fiscal.nfe_integracao.danfe_marca_dagua import (
            resolver_marca_dagua_danfe,
        )

        _empresa, nf = self._nf_epec_emitida()
        marca = resolver_marca_dagua_danfe(nf, '2', tem_protocolo=False)
        self.assertIn('DANFE EM CONTINGÊNCIA - EPEC', marca)
        pdf, meta = gerar_danfe_bfr_de_nfe_saida_preview(nf)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertEqual(meta['danfe_origem'], 'xml_assinado_contingencia')
        self.assertEqual(meta['chave_acesso'], nf.chave_acesso)
        self.assertEqual(meta['protocolo_evento'], '591260000000001')
        self.assertFalse(meta['preliminar'])

    def test_transmitir_pendente_preserva_xml_assinado(self):
        import unittest.mock as mock

        from apps.fiscal.contingencia_sefaz import _transmitir_nf_contingencia
        from apps.fiscal.nfe_emissao.retorno_sefaz import (
            DadosLoteSefaz,
            DadosProtocoloNFe,
            ResultadoAutorizacaoSefaz,
        )

        _empresa, nf = self._nf_epec_emitida()
        xml_original = nf.xml_assinado
        resultado_fake = ResultadoAutorizacaoSefaz(
            status_final='AUTORIZADA_HOMOLOGACAO',
            autorizado=True,
            rejeitado=False,
            lote=DadosLoteSefaz(c_stat='104', x_motivo='Lote processado'),
            nfe=DadosProtocoloNFe(
                c_stat='100',
                x_motivo='Autorizado o uso da NF-e',
                protocolo='135260000000099',
                dh_recbto='2026-12-11T12:00:00-03:00',
            ),
            xml_retorno_lote='<retEnviNFe/>',
            xml_protocolo='<protNFe/>',
            xml_autorizado='<nfeProc/>',
        )
        with mock.patch(
            'apps.fiscal.nfe_emissao.transmissao.transmitir_nfe_homologacao',
            return_value=resultado_fake,
        ) as tx:
            retorno = _transmitir_nf_contingencia(nf, usuario=None)
        # O XML transmitido é exatamente o assinado do EPEC (sem regenerar).
        self.assertEqual(tx.call_args[0][1], xml_original)
        self.assertTrue(retorno['autorizado'])
        nf.refresh_from_db()
        self.assertEqual(nf.xml_assinado, xml_original)

