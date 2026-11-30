"""SPEC H (H3) — Guarda do limite fiscal de 120 chars (<xProd>) no molde, validate e preview."""

from __future__ import annotations

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.produtos.codigo_produto import (
    DescricaoExcedeLimiteXProdError,
    analisar_limite_descricao_xprod,
    montar_descricao_sugerida,
    validar_limite_descricao_xprod,
)
from apps.produtos.models import FamiliaProduto, Polegada, Produto, RoscaConexao
from apps.produtos.serializers import PreviewCodigoSerializer, ProdutoSerializer


class Guarda120CharsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='spec_h3_user', password='x')
        self.client.force_authenticate(self.user)

        self.pol_1 = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='06',
            codigo_oficial='06',
            descricao='1"',
            valor_decimal=Decimal('1'),
        )
        self.pol_meia = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='04',
            codigo_oficial='04',
            descricao='1/2"',
            valor_decimal=Decimal('0.5'),
        )
        self.rosca_npt = RoscaConexao.objects.create(codigo='N', descricao='NPT')

        self.fam_normal = FamiliaProduto.objects.create(
            codigo_figura='H301',
            descricao_base='NIPLE REDUCAO ACO INOX 316 3000#',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )
        self.fam_aviso = FamiliaProduto.objects.create(
            codigo_figura='H302',
            descricao_base='NIPLE REDUCAO ACO INOX 316L FORJADO ALTA PRESSAO 3000# ASME B16.11 ACABAMENTO ESPECIAL POLIDO',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )
        self.fam_longa = FamiliaProduto.objects.create(
            codigo_figura='H303',
            descricao_base='NIPLE REDUCAO ACO INOX 316L FORJADO ALTA PRESSAO 3000# ASME B16.11 ACABAMENTO ESPECIAL POLIDO CERTIFICADO DUPLO EXTRA',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )

    def test_molde_bloqueia_quando_descricao_excede_120_chars(self):
        with self.assertRaises(DescricaoExcedeLimiteXProdError) as ctx:
            montar_descricao_sugerida(
                self.fam_longa,
                rosca=self.rosca_npt,
                schedule=None,
                polegada_principal=self.pol_1,
                polegada_secundaria=self.pol_meia,
            )
        self.assertIn('120 chars', str(ctx.exception))
        self.assertIn('infAdProd', str(ctx.exception))
        self.assertGreater(ctx.exception.tamanho, 120)

    def test_validate_bloqueia_descricao_maior_que_120_em_interno_e_manual(self):
        desc_121 = 'A' * 121
        ser_manual = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.MANUAL,
                'codigo_completo': 'MAN-121',
                'descricao': desc_121,
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertFalse(ser_manual.is_valid())
        self.assertIn('descricao', ser_manual.errors)
        self.assertIn('120 chars', str(ser_manual.errors['descricao']))
        self.assertIn('infAdProd', str(ser_manual.errors['descricao']))

        ser_interno = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': self.fam_normal.id,
                'rosca_conexao_id': self.rosca_npt.id,
                'polegada_principal_ref_id': self.pol_1.id,
                'polegada_secundaria_ref_id': self.pol_meia.id,
                'descricao': desc_121,
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertFalse(ser_interno.is_valid())
        self.assertIn('descricao', ser_interno.errors)
        self.assertIn('120 chars', str(ser_interno.errors['descricao']))

        # Também bloqueia quando descrição vazia gera >120 via molde da família
        ser_molde = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': self.fam_longa.id,
                'rosca_conexao_id': self.rosca_npt.id,
                'polegada_principal_ref_id': self.pol_1.id,
                'polegada_secundaria_ref_id': self.pol_meia.id,
                'descricao': '',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertFalse(ser_molde.is_valid())
        self.assertIn('descricao', ser_molde.errors)

    def test_descricao_ate_120_chars_passa_sem_truncar(self):
        desc_120 = 'B' * 120
        ser = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.MANUAL,
                'codigo_completo': 'MAN-120',
                'descricao': desc_120,
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(len(prod.descricao), 120)
        self.assertEqual(prod.descricao, desc_120)

    def test_preview_expoe_contagem_e_faixas_ok_aviso_bloqueio(self):
        # OK (<=100)
        ser_ok = PreviewCodigoSerializer(
            data={
                'familia_id': self.fam_normal.id,
                'rosca_conexao_id': self.rosca_npt.id,
                'polegada_principal_ref_id': self.pol_1.id,
                'polegada_secundaria_ref_id': self.pol_meia.id,
            },
        )
        self.assertTrue(ser_ok.is_valid(), ser_ok.errors)
        self.assertEqual(ser_ok.validated_data['_descricao_status'], 'ok')
        self.assertTrue(ser_ok.validated_data['_descricao_contagem'].endswith('/120'))
        self.assertEqual(ser_ok.validated_data['_descricao_alerta'], '')

        # AVISO (101..120)
        ser_aviso = PreviewCodigoSerializer(
            data={
                'familia_id': self.fam_aviso.id,
                'rosca_conexao_id': self.rosca_npt.id,
                'polegada_principal_ref_id': self.pol_1.id,
                'polegada_secundaria_ref_id': self.pol_meia.id,
            },
        )
        self.assertTrue(ser_aviso.is_valid(), ser_aviso.errors)
        self.assertEqual(ser_aviso.validated_data['_descricao_status'], 'aviso')
        self.assertGreater(ser_aviso.validated_data['_descricao_tamanho'], 100)
        self.assertLessEqual(ser_aviso.validated_data['_descricao_tamanho'], 120)

        # BLOQUEIO (>120) via endpoint HTTP /api/produtos/preview-codigo/
        res = self.client.post(
            '/api/produtos/preview-codigo/',
            {
                'familia_id': self.fam_longa.id,
                'rosca_conexao_id': self.rosca_npt.id,
                'polegada_principal_ref_id': self.pol_1.id,
                'polegada_secundaria_ref_id': self.pol_meia.id,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['descricao_status'], 'bloqueio')
        self.assertEqual(res.data['descricao_limite'], 120)
        self.assertGreater(res.data['descricao_tamanho'], 120)
        self.assertEqual(res.data['descricao_contagem'], f"{res.data['descricao_tamanho']}/120")
        self.assertIn('120 chars', res.data['descricao_alerta'])

    def test_helper_analise_e_validacao_detectam_qualquer_descricao_maior_120(self):
        desc_manometro_160 = (
            'MANOMETRO 100MM TOTAL INOX 304 ROSCA RETA 1/2" BSP '
            'ESCALA 0 A 6 BAR PONTEIRO MICROMETRICO VIDRO SAFETY GLASS '
            'E CLASSE A1 C/ GLICERINA E CERTIFICACAO RBC INMETRO'
        )
        info = analisar_limite_descricao_xprod(desc_manometro_160)
        self.assertTrue(info['excede_limite'])
        self.assertEqual(info['nivel'], 'bloqueio')
        self.assertEqual(info['contagem'], '160/120')
        with self.assertRaises(DescricaoExcedeLimiteXProdError):
            validar_limite_descricao_xprod(desc_manometro_160)
