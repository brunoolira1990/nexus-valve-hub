"""Testes da Fase 1 — geração de código, materiais dimensionais, cantoneira, reduções, políticas e unicidade."""

from __future__ import annotations

import os
from decimal import Decimal
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.produtos.codigo_produto import montar_codigo_interno, montar_descricao_sugerida
from apps.produtos.dimensional_regra import validar_tipo_dimensional_x_regra
from apps.produtos.familia_codigo import (
    ENV_POLITICA,
    PoliticaPrefixoCodigoFigura,
    reservar_codigo_figura,
)
from apps.produtos.manometro_sku import (
    reservar_codigo_manometro,
    validar_alteracao_estrutural_manometro,
)
from apps.produtos.models import (
    FamiliaProduto,
    FamiliaProdutoCodigoSequencia,
    Polegada,
    Produto,
    RoscaConexao,
)
from apps.produtos.propagacao_descricao import calcular_previa_propagacao_familia
from apps.produtos.serializers import (
    FamiliaProdutoSerializer,
    PreviewCodigoSerializer,
    ProdutoSerializer,
)


class MateriaisDimensionaisFase1Tests(TestCase):
    def setUp(self):
        self.pol_od_2 = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.OD,
            codigo='08',
            codigo_oficial='08',
            descricao='2"',
            valor_decimal=Decimal('2'),
        )
        self.pol_od_14 = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.OD,
            codigo='02',
            codigo_oficial='02',
            descricao='1/4"',
            valor_decimal=Decimal('0.25'),
        )
        self.pol_nps_2 = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='08',
            codigo_oficial='08',
            descricao='2"',
            valor_decimal=Decimal('2'),
        )

    def _base_produto_payload(self, familia: FamiliaProduto, **extra) -> dict:
        data = {
            'modo_codigo': Produto.ModoCodigo.INTERNO,
            'familia_id': familia.id,
            'descricao': 'PRODUTO TESTE FASE 1',
            'preco_custo': '0',
            'preco_venda': '0',
            'estoque_minimo': '0',
        }
        data.update(extra)
        return data

    def test_chapa_mm_por_colunas_dim_preview_e_save_geram_codigo_e_descricao(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='7101',
            descricao_base='CHAPA ACO CARBONO A36',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.CHAPA_MM,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        preview = PreviewCodigoSerializer(
            data={
                'familia_id': fam.id,
                'dim_espessura_mm': '3.2',
                'dim_largura_mm': '1000',
                'dim_comprimento_mm': '2000',
            },
        )
        self.assertTrue(preview.is_valid(), preview.errors)
        self.assertEqual(preview.validated_data['_codigo'], '7101.3P2X1000X2000')
        self.assertEqual(
            preview.validated_data['_descricao'],
            'CHAPA ACO CARBONO A36 3,2MM X 1000MM X 2000MM',
        )

        ser = ProdutoSerializer(
            data=self._base_produto_payload(
                fam,
                descricao=preview.validated_data['_descricao'],
                dim_espessura_mm='3.2',
                dim_largura_mm='1000',
                dim_comprimento_mm='2000',
            ),
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(prod.codigo_completo, '7101.3P2X1000X2000')
        self.assertEqual(prod.descricao, 'CHAPA ACO CARBONO A36 3,2MM X 1000MM X 2000MM')
        self.assertEqual(fam.gerar_descricao_para_produto(prod), 'CHAPA ACO CARBONO A36 3,2MM X 1000MM X 2000MM')

    def test_metalon_mm_respeita_ordem_altura_x_largura_x_espessura(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='7102',
            descricao_base='METALON ACO CARBONO',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.METALON_MM,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        preview = PreviewCodigoSerializer(
            data={
                'familia_id': fam.id,
                'dim_altura_mm': '50',
                'dim_largura_mm': '30',
                'dim_espessura_mm': '2',
            },
        )
        self.assertTrue(preview.is_valid(), preview.errors)
        self.assertEqual(preview.validated_data['_codigo'], '7102.50X30X2')
        self.assertEqual(preview.validated_data['_descricao'], 'METALON ACO CARBONO 50 X 30 X 2MM')

        ser = ProdutoSerializer(
            data=self._base_produto_payload(
                fam,
                descricao=preview.validated_data['_descricao'],
                dim_altura_mm='50',
                dim_largura_mm='30',
                dim_espessura_mm='2',
            ),
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(prod.codigo_completo, '7102.50X30X2')
        self.assertEqual(prod.descricao, 'METALON ACO CARBONO 50 X 30 X 2MM')
        self.assertEqual(fam.gerar_descricao_para_produto(prod), 'METALON ACO CARBONO 50 X 30 X 2MM')

    def test_chapa_furo_barra_chata_e_cantoneira_mm_por_colunas(self):
        fam_furo = FamiliaProduto.objects.create(
            codigo_figura='7103',
            descricao_base='CHAPA FURO ACO',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.CHAPA_FURO_MM,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        ser_furo = ProdutoSerializer(
            data=self._base_produto_payload(
                fam_furo,
                dim_furo_mm='13',
                dim_espessura_mm='6',
                dim_largura_mm='200',
                dim_comprimento_mm='300',
            ),
        )
        self.assertTrue(ser_furo.is_valid(), ser_furo.errors)
        prod_furo = ser_furo.save()
        self.assertEqual(prod_furo.codigo_completo, '7103.F13X6X200X300')

        fam_barra = FamiliaProduto.objects.create(
            codigo_figura='7104',
            descricao_base='BARRA CHATA ACO',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.BARRA_CHATA_MM,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        ser_barra = ProdutoSerializer(
            data=self._base_produto_payload(
                fam_barra,
                dim_largura_mm='50',
                dim_espessura_mm='6.35',
            ),
        )
        self.assertTrue(ser_barra.is_valid(), ser_barra.errors)
        prod_barra = ser_barra.save()
        self.assertEqual(prod_barra.codigo_completo, '7104.50X6P35')

        fam_cant = FamiliaProduto.objects.create(
            codigo_figura='7105',
            descricao_base='CANTONEIRA ACO',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.CANTONEIRA_MM,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        ser_cant = ProdutoSerializer(
            data=self._base_produto_payload(
                fam_cant,
                dim_aba_mm='40',
                dim_espessura_mm='4.8',
            ),
        )
        self.assertTrue(ser_cant.is_valid(), ser_cant.errors)
        prod_cant = ser_cant.save()
        self.assertEqual(prod_cant.codigo_completo, '7105.40X4P8')

    def test_dimensional_livre_controlado_preview_e_save(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='7106',
            descricao_base='PERFIL ESPECIAL INOX',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.DIMENSIONAL_LIVRE_CONTROLADO,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        preview = PreviewCodigoSerializer(
            data={
                'familia_id': fam.id,
                'dimensao_codigo': 'u40x20x3',
                'dimensao_descricao': 'U 40x20x3mm',
            },
        )
        self.assertTrue(preview.is_valid(), preview.errors)
        self.assertEqual(preview.validated_data['_codigo'], '7106.U40X20X3')
        self.assertEqual(preview.validated_data['_descricao'], 'PERFIL ESPECIAL INOX U 40X20X3MM')

        ser = ProdutoSerializer(
            data=self._base_produto_payload(
                fam,
                descricao=preview.validated_data['_descricao'],
                dimensao_codigo='u40x20x3',
                dimensao_descricao='U 40x20x3mm',
            ),
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(prod.codigo_completo, '7106.U40X20X3')
        self.assertEqual(prod.descricao, 'PERFIL ESPECIAL INOX U 40X20X3MM')
        self.assertEqual(fam.gerar_descricao_para_produto(prod), 'PERFIL ESPECIAL INOX U 40X20X3MM')

    def test_cantoneira_polegada_ponta_a_ponta_preview_save_re_save_e_propagacao(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='7107',
            descricao_base='CANTONEIRA ACO CARBONO',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.CANTONEIRA_POLEGADA,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )

        # Preview aceitando tanto dim_*_polegada_ref_id quanto dim_*_polegada_ref
        preview_id = PreviewCodigoSerializer(
            data={
                'familia_id': fam.id,
                'dim_aba_polegada_ref_id': self.pol_od_2.id,
                'dim_espessura_polegada_ref_id': self.pol_od_14.id,
            },
        )
        self.assertTrue(preview_id.is_valid(), preview_id.errors)
        self.assertEqual(preview_id.validated_data['_codigo'], '7107.P08X02')
        self.assertEqual(preview_id.validated_data['_descricao'], 'CANTONEIRA ACO CARBONO 2" X 1/4"')

        preview_alias = PreviewCodigoSerializer(
            data={
                'familia_id': fam.id,
                'dim_aba_polegada_ref': self.pol_od_2.id,
                'dim_espessura_polegada_ref': self.pol_od_14.id,
            },
        )
        self.assertTrue(preview_alias.is_valid(), preview_alias.errors)
        self.assertEqual(preview_alias.validated_data['_codigo'], '7107.P08X02')

        # Save sem informar polegada_principal_ref_id / polegada_secundaria_ref_id
        ser = ProdutoSerializer(
            data=self._base_produto_payload(
                fam,
                descricao=preview_id.validated_data['_descricao'],
                dim_aba_polegada_ref=self.pol_od_2.id,
                dim_espessura_polegada_ref=self.pol_od_14.id,
            ),
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(prod.codigo_completo, '7107.P08X02')
        self.assertEqual(prod.descricao, 'CANTONEIRA ACO CARBONO 2" X 1/4"')
        self.assertEqual(prod.polegada_principal, '2"')
        self.assertEqual(prod.polegada_secundaria, '1/4"')

        # Re-save direto no model preserva codigo_completo e gerar_descricao_para_produto funciona
        prod.save()
        prod.refresh_from_db()
        self.assertEqual(prod.codigo_completo, '7107.P08X02')
        self.assertEqual(fam.gerar_descricao_para_produto(prod), 'CANTONEIRA ACO CARBONO 2" X 1/4"')

        # Propagação também usa dim_aba_polegada_ref / dim_espessura_polegada_ref
        fam.descricao_base = 'CANTONEIRA ACO CARBONO A36'
        fam.save()
        previa = calcular_previa_propagacao_familia(fam)
        self.assertEqual(previa['total_divergentes'], 1)
        self.assertEqual(previa['divergentes'][0]['descricao_sugerida'], 'CANTONEIRA ACO CARBONO A36 2" X 1/4"')

        # Rejeita polegada NPS em CANTONEIRA_POLEGADA
        ser_nps = ProdutoSerializer(
            data=self._base_produto_payload(
                fam,
                dim_aba_polegada_ref=self.pol_nps_2.id,
                dim_espessura_polegada_ref=self.pol_od_14.id,
            ),
        )
        self.assertFalse(ser_nps.is_valid())
        self.assertIn('dim_aba_polegada_ref', ser_nps.errors)

        # Sem informar aba/espessura acusa nos campos de cantoneira, não em polegada_principal_ref_id
        ser_vazio = ProdutoSerializer(data=self._base_produto_payload(fam))
        self.assertFalse(ser_vazio.is_valid())
        self.assertIn('dim_aba_polegada_ref_id', ser_vazio.errors)
        self.assertNotIn('polegada_principal_ref_id', ser_vazio.errors)

    def test_perfil_retangular_mm_preview_save_e_cantoneira_alias_id(self):
        fam_perfil = FamiliaProduto.objects.create(
            codigo_figura='7108',
            descricao_base='PERFIL RETANGULAR ACO CARBONO',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.PERFIL_RETANGULAR_MM,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        preview = PreviewCodigoSerializer(
            data={
                'familia_id': fam_perfil.id,
                'dim_altura_mm': '80',
                'dim_largura_mm': '40',
                'dim_espessura_mm': '2.5',
            },
        )
        self.assertTrue(preview.is_valid(), preview.errors)
        self.assertEqual(preview.validated_data['_codigo'], '7108.80X40X2P5')
        self.assertEqual(
            preview.validated_data['_descricao'],
            'PERFIL RETANGULAR ACO CARBONO 80 X 40 X 2,5MM',
        )

        ser_perfil = ProdutoSerializer(
            data=self._base_produto_payload(
                fam_perfil,
                descricao=preview.validated_data['_descricao'],
                dim_altura_mm='80',
                dim_largura_mm='40',
                dim_espessura_mm='2.5',
            ),
        )
        self.assertTrue(ser_perfil.is_valid(), ser_perfil.errors)
        prod_perfil = ser_perfil.save()
        self.assertEqual(prod_perfil.codigo_completo, '7108.80X40X2P5')
        self.assertEqual(
            fam_perfil.gerar_descricao_para_produto(prod_perfil),
            'PERFIL RETANGULAR ACO CARBONO 80 X 40 X 2,5MM',
        )

        # ProdutoSerializer também aceita alias dim_*_polegada_ref_id
        fam_cant_pol = FamiliaProduto.objects.create(
            codigo_figura='7109',
            descricao_base='CANTONEIRA ALIAS ID',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.CANTONEIRA_POLEGADA,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        ser_alias = ProdutoSerializer(
            data=self._base_produto_payload(
                fam_cant_pol,
                descricao='CANTONEIRA ALIAS ID 2" X 1/4"',
                dim_aba_polegada_ref_id=self.pol_od_2.id,
                dim_espessura_polegada_ref_id=self.pol_od_14.id,
            ),
        )
        self.assertTrue(ser_alias.is_valid(), ser_alias.errors)
        prod_alias = ser_alias.save()
        self.assertEqual(prod_alias.codigo_completo, '7109.P08X02')


class ReducaoMmParidadePreviewSaveTests(TestCase):
    def test_dn_mm_reducao_auto_swap_identico_no_preview_e_no_save(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='7201',
            descricao_base='LUVA REDUCAO PVC',
            tipo_dimensional=FamiliaProduto.TipoDimensional.DN_MM_REDUCAO,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DN_MM_REDUCAO,
        )
        preview = PreviewCodigoSerializer(
            data={'familia_id': fam.id, 'od_mm': '25', 'espessura_mm': '50'},
        )
        self.assertTrue(preview.is_valid(), preview.errors)
        self.assertEqual(preview.validated_data['_codigo'], '7201.050025')
        self.assertEqual(preview.validated_data['_descricao'], 'LUVA REDUCAO PVC 50MM X 25MM')

        ser = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': fam.id,
                'od_mm': '25',
                'espessura_mm': '50',
                'descricao': preview.validated_data['_descricao'],
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(prod.codigo_completo, preview.validated_data['_codigo'])
        self.assertEqual(prod.descricao, preview.validated_data['_descricao'])
        self.assertEqual(fam.gerar_descricao_para_produto(prod), preview.validated_data['_descricao'])
        self.assertEqual(prod.od_mm, Decimal('50'))
        self.assertEqual(prod.espessura_mm, Decimal('25'))

    def test_od_mm_reducao_auto_swap_identico_no_preview_e_no_save(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='7202',
            descricao_base='UNIAO REDUCAO PU',
            tipo_dimensional=FamiliaProduto.TipoDimensional.OD_MM_REDUCAO,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_OD_MM_REDUCAO,
        )
        preview = PreviewCodigoSerializer(
            data={'familia_id': fam.id, 'od_mm': '6', 'espessura_mm': '10'},
        )
        self.assertTrue(preview.is_valid(), preview.errors)
        self.assertEqual(preview.validated_data['_codigo'], '7202.010006')

        ser = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': fam.id,
                'od_mm': '6',
                'espessura_mm': '10',
                'descricao': preview.validated_data['_descricao'],
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(prod.codigo_completo, '7202.010006')


class ValidacaoDimensionalEPoliticaFamiliaTests(TestCase):
    def tearDown(self):
        os.environ.pop(ENV_POLITICA, None)

    def test_simples_rejeita_regras_especializadas(self):
        Td = FamiliaProduto.TipoDimensional
        Tr = FamiliaProduto.TipoRegraCodigo
        for regra in (
            Tr.BASE_OD_MM_ESPESSURA,
            Tr.BASE_OD_POLEGADA_ESPESSURA,
            Tr.BASE_DN_MM,
            Tr.BASE_DN_MM_REDUCAO,
            Tr.BASE_BITOLA_POLEGADA,
            Tr.BASE_OD_MM,
            Tr.BASE_OD_MM_REDUCAO,
            Tr.BASE_OD_MM_X_ROSCA,
            Tr.BASE_ESPIGAO_FLANGE_NPS,
            Tr.BASE_JUNTA_VEDACAO,
            Tr.BASE_JUNTA_EXPANSAO,
        ):
            msg = validar_tipo_dimensional_x_regra(
                tipo_dimensional=Td.SIMPLES,
                tipo_regra_codigo=regra,
            )
            self.assertIsNotNone(msg, f'SIMPLES + {regra} deveria ser rejeitada')

    def test_material_dimensional_aceita_base_polegada_e_rejeita_outras_regras(self):
        Td = FamiliaProduto.TipoDimensional
        Tr = FamiliaProduto.TipoRegraCodigo
        for td in (
            Td.CHAPA_MM,
            Td.CHAPA_FURO_MM,
            Td.BARRA_CHATA_MM,
            Td.METALON_MM,
            Td.PERFIL_RETANGULAR_MM,
            Td.CANTONEIRA_MM,
            Td.CANTONEIRA_POLEGADA,
            Td.DIMENSIONAL_LIVRE_CONTROLADO,
        ):
            self.assertIsNone(
                validar_tipo_dimensional_x_regra(tipo_dimensional=td, tipo_regra_codigo=Tr.BASE_POLEGADA),
            )
            self.assertIsNotNone(
                validar_tipo_dimensional_x_regra(tipo_dimensional=td, tipo_regra_codigo=Tr.BASE_SCHEDULE_POLEGADA),
            )
            self.assertIsNotNone(
                validar_tipo_dimensional_x_regra(tipo_dimensional=td, tipo_regra_codigo=Tr.MANUAL_FABRICANTE),
            )

    def test_valor_completo_sem_mock_permite_0001_com_0001od_e_unicidade_bloqueia_auto_e_manual(self):
        FamiliaProduto.objects.all().delete()
        Produto.objects.all().delete()
        FamiliaProdutoCodigoSequencia.objects.update_or_create(pk=1, defaults={'proximo_numero': 1})
        FamiliaProduto.objects.create(
            codigo_figura='0001OD',
            descricao_base='TUBO OD BASE',
            tipo_dimensional=FamiliaProduto.TipoDimensional.OD_MM_X_ESPESSURA,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_OD_MM_ESPESSURA,
        )

        # VALOR_COMPLETO: 0001OD NÃO bloqueia 0001 automático nem 0001 manual
        with patch.dict(os.environ, {ENV_POLITICA: PoliticaPrefixoCodigoFigura.VALOR_COMPLETO}):
            self.assertEqual(reservar_codigo_figura(), '0001')
            ser_vc = FamiliaProdutoSerializer(
                data={
                    'modo_codigo': 'MANUAL',
                    'codigo_figura': '0001',
                    'descricao_base': 'FAMILIA MANUAL VC',
                    'tipo_dimensional': FamiliaProduto.TipoDimensional.SIMPLES,
                    'tipo_regra_codigo': FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
                },
            )
            self.assertTrue(ser_vc.is_valid(), ser_vc.errors)

        # PREFIXO_GLOBAL_UNICIDADE: 0001OD bloqueia 0001 automático (pula para 0002) E bloqueia 0001 manual
        with patch.dict(os.environ, {ENV_POLITICA: PoliticaPrefixoCodigoFigura.PREFIXO_GLOBAL_UNICIDADE}):
            self.assertEqual(reservar_codigo_figura(), '0002')
            ser_uni = FamiliaProdutoSerializer(
                data={
                    'modo_codigo': 'MANUAL',
                    'codigo_figura': '0001',
                    'descricao_base': 'FAMILIA MANUAL UNI',
                    'tipo_dimensional': FamiliaProduto.TipoDimensional.SIMPLES,
                    'tipo_regra_codigo': FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
                },
            )
            self.assertFalse(ser_uni.is_valid())
            self.assertIn('codigo_figura', ser_uni.errors)


class UnicidadeCodigoCompletoEManometroFase1Tests(TestCase):
    def test_constraint_banco_bloqueia_codigo_duplicado_e_permite_vazios(self):
        # Múltiplos produtos com codigo_completo vazio continuam permitidos pela constraint parcial
        p_vazio1 = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.LEGADO,
            descricao='LEGADO VAZIO 1',
        )
        p_vazio2 = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.LEGADO,
            descricao='LEGADO VAZIO 2',
        )
        self.assertEqual(p_vazio1.codigo_completo, '')
        self.assertEqual(p_vazio2.codigo_completo, '')

        Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='UNIQ-FASE1-001',
            descricao='PRODUTO UNICO 1',
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Produto.objects.create(
                    modo_codigo=Produto.ModoCodigo.MANUAL,
                    codigo_completo='UNIQ-FASE1-001',
                    descricao='PRODUTO UNICO DUPLICADO',
                )

    def test_modo_legado_rejeita_codigo_duplicado_no_serializer(self):
        ser1 = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.LEGADO,
                'figura': '8801',
                'polegada_principal': '1/2"',
                'descricao': 'LEGADO PRIMEIRO',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser1.is_valid(), ser1.errors)
        p1 = ser1.save()
        self.assertEqual(p1.codigo_completo, '8801.1/2')

        ser2 = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.LEGADO,
                'figura': '8801',
                'polegada_principal': '1/2"',
                'descricao': 'LEGADO DUPLICADO',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertFalse(ser2.is_valid())
        self.assertIn('codigo_completo', ser2.errors)

    def test_unicidade_case_insensitive_em_manual_legado_e_interno(self):
        Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='fab-uniq-01',
            descricao='MANUAL CAIXA BAIXA EXISTENTE',
        )
        ser_manual = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.MANUAL,
                'codigo_completo': 'FAB-UNIQ-01',
                'descricao': 'MANUAL DUPLICADO CASE',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertFalse(ser_manual.is_valid())
        self.assertIn('codigo_completo', ser_manual.errors)
        self.assertIn('FAB-UNIQ-01', str(ser_manual.errors['codigo_completo']))

        Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.LEGADO,
            figura='abc',
            polegada_principal='1/2"',
            descricao='LEGADO CAIXA BAIXA EXISTENTE',
        )
        ser_legado = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.LEGADO,
                'figura': 'ABC',
                'polegada_principal': '1/2"',
                'descricao': 'LEGADO DUPLICADO CASE',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertFalse(ser_legado.is_valid())
        self.assertIn('codigo_completo', ser_legado.errors)

    def test_manometro_sem_fk_obrigatoria_nao_lanca_does_not_exist(self):
        pol = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='04',
            codigo_oficial='04',
            descricao='1/2"',
            valor_decimal=Decimal('0.5'),
        )
        rosca = RoscaConexao.objects.create(codigo='N', descricao='NPT')
        fam = FamiliaProduto.objects.create(
            codigo_figura='9940',
            descricao_base='MANOMETRO FASE1',
            tipo_dimensional=FamiliaProduto.TipoDimensional.MANOMETRO,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_POLEGADA,
        )
        prod_sem_rosca = Produto(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=fam,
            rosca_conexao=None,
            polegada_principal_ref=pol,
            diametro_mostrador_mm=Decimal('100'),
            descricao='MANOMETRO SEM ROSCA',
        )
        with self.assertRaises(ValueError):
            reservar_codigo_manometro(prod_sem_rosca)

        # Validação estrutural rejeita limpeza de rosca (None)
        prod_valido = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=fam,
            rosca_conexao=rosca,
            polegada_principal_ref=pol,
            diametro_mostrador_mm=Decimal('100'),
            descricao='MANOMETRO VALIDO',
        )
        with self.assertRaises(ValueError):
            validar_alteracao_estrutural_manometro(prod_valido, rosca=None)
