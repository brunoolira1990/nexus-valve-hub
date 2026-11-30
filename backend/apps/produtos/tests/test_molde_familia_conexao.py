"""SPEC H (H1) — Molde estruturado na Família para conexões/reduções e normalização ortográfica."""

from __future__ import annotations

from decimal import Decimal

from django.test import TestCase

from apps.produtos.codigo_produto import (
    corrigir_ortografia_descricao_molde,
    montar_codigo_interno,
    montar_complemento_descricao_sugerido,
    montar_descricao_sugerida,
)
from apps.produtos.models import (
    FamiliaProduto,
    Material,
    Polegada,
    Produto,
    RoscaConexao,
    ScheduleEspessura,
)
from apps.produtos.serializers import PreviewCodigoSerializer, ProdutoSerializer


class MoldeFamiliaConexaoTests(TestCase):
    def setUp(self):
        self.mat_inox_316 = Material.objects.create(
            nome='Aço Inox 316',
            nome_curto='316',
            categoria=Material.Categoria.ACO_INOX,
        )
        self.mat_carbono_a105 = Material.objects.create(
            nome='Aço Carbono A105',
            nome_curto='A105',
            categoria=Material.Categoria.ACO_CARBONO,
        )
        self.mat_latao = Material.objects.create(
            nome='Latão',
            nome_curto='LATAO',
            categoria=Material.Categoria.NAO_FERROSO,
        )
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
        self.pol_34 = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='05',
            codigo_oficial='05',
            descricao='3/4"',
            valor_decimal=Decimal('0.75'),
        )
        self.rosca_npt = RoscaConexao.objects.create(codigo='N', descricao='NPT')
        self.rosca_bsp = RoscaConexao.objects.create(codigo='BSP', descricao='BSP')
        self.sch_80 = ScheduleEspessura.objects.create(codigo_schedule='80', descricao='SCH 80')
        self.sch_40 = ScheduleEspessura.objects.create(codigo_schedule='40', descricao='SCH 40')

    def test_niple_reducao_estruturado_com_material_pressao_schedule_e_duas_polegadas(self):
        familia = FamiliaProduto.objects.create(
            codigo_figura='H101',
            descricao_base='NIPLE REDUCAO',
            tipo_peca='CONCENTRICA',
            material_base_ref=self.mat_inox_316,
            pressao_base='3000#',
            norma_base='ASME B16.11',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )

        desc = montar_descricao_sugerida(
            familia,
            rosca=self.rosca_npt,
            schedule=self.sch_80,
            polegada_principal=self.pol_1,
            polegada_secundaria=self.pol_meia,
        )

        self.assertEqual(
            desc,
            'NIPLE REDUCAO CONCENTRICA ACO INOX 316 3000# ASME B16.11 NPT SCH 80 1" X 1/2"',
        )
        self.assertLessEqual(len(desc), 120)

    def test_molde_com_placeholders_explicitos_respeita_ordem_e_geometria_de_tipo_peca(self):
        familia = FamiliaProduto.objects.create(
            codigo_figura='H102',
            descricao_base='[TIPO_PECA] [MATERIAL] [PRESSAO] [ROSCA] [SCHEDULE] [P1] X [P2]',
            tipo_peca='NIPLE REDUCAO EXCETRICA',
            material_base_ref=self.mat_carbono_a105,
            pressao_base='3000#',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )

        desc = montar_descricao_sugerida(
            familia,
            rosca=self.rosca_npt,
            schedule=self.sch_80,
            polegada_principal=self.pol_1,
            polegada_secundaria=self.pol_meia,
        )

        self.assertEqual(
            desc,
            'NIPLE REDUCAO EXCENTRICA ACO CARBONO A105 3000# NPT SCH 80 1" X 1/2"',
        )
        self.assertNotIn('EXCETRICA', desc)
        self.assertLessEqual(len(desc), 120)

    def test_normalizacao_ortografica_centralizada_corrige_gavalnizado_e_geometrias(self):
        self.assertEqual(
            corrigir_ortografia_descricao_molde('BUCHA REDUCAO GAVALNIZADO 150#'),
            'BUCHA REDUCAO GALVANIZADO 150#',
        )
        self.assertEqual(
            corrigir_ortografia_descricao_molde('NIPEL REDUCCAO CONCETRICA'),
            'NIPLE REDUCAO CONCENTRICA',
        )
        self.assertEqual(
            corrigir_ortografia_descricao_molde('REDUCAO EXCETRICA'),
            'REDUCAO EXCENTRICA',
        )

        fam_bucha = FamiliaProduto.objects.create(
            codigo_figura='H103',
            descricao_base='BUCHA REDUCAO GAVALNIZADO 150#',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )
        desc = montar_descricao_sugerida(
            fam_bucha,
            rosca=self.rosca_bsp,
            schedule=None,
            polegada_principal=self.pol_34,
            polegada_secundaria=self.pol_meia,
        )
        self.assertEqual(desc, 'BUCHA REDUCAO GALVANIZADO 150# BSP 3/4" X 1/2"')

    def test_retrocompatibilidade_familia_sem_atributos_e_sem_duplicar_material(self):
        fam_legada = FamiliaProduto.objects.create(
            codigo_figura='H104',
            descricao_base='NIPLE REDUCAO LATAO BSP',
            material_base='Latão',
            material_base_ref=self.mat_latao,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )
        desc = montar_descricao_sugerida(
            fam_legada,
            rosca=None,
            schedule=None,
            polegada_principal=self.pol_1,
            polegada_secundaria=self.pol_meia,
        )
        self.assertEqual(desc, 'NIPLE REDUCAO LATAO BSP 1" X 1/2"')
        self.assertEqual(desc.count('LATAO'), 1)

        fam_reducao_sem_attrs = FamiliaProduto.objects.create(
            codigo_figura='H105',
            descricao_base='REDUCAO CONCENTRICA ACO CARBONO',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_SCHEDULE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        desc_red = montar_descricao_sugerida(
            fam_reducao_sem_attrs,
            rosca=None,
            schedule=self.sch_40,
            polegada_principal=self.pol_1,
            polegada_secundaria=self.pol_meia,
        )
        self.assertEqual(desc_red, 'REDUCAO CONCENTRICA ACO CARBONO SCH 40 1" X 1/2"')

    def test_conexao_base_entra_quando_sku_nao_informa_rosca(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='H106',
            descricao_base='NIPLE REDUCAO',
            material_base_ref=self.mat_latao,
            conexao_base='BSP',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )
        desc = montar_descricao_sugerida(
            fam,
            rosca=None,
            schedule=None,
            polegada_principal=self.pol_1,
            polegada_secundaria=self.pol_meia,
        )
        self.assertEqual(desc, 'NIPLE REDUCAO LATAO BSP 1" X 1/2"')

    def test_niple_reducao_excentrico_duplo_schedule_e_complemento_fora_xprod(self):
        mat_forjado = Material.objects.create(
            nome='Aço Carbono Forjado',
            nome_curto='FORJADO',
            categoria=Material.Categoria.ACO_CARBONO,
        )
        pol_2 = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='09',
            codigo_oficial='09',
            descricao='2"',
            valor_decimal=Decimal('2'),
        )
        pol_1_meia = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='08',
            codigo_oficial='08',
            descricao='1.1/2"',
            valor_decimal=Decimal('1.5'),
        )
        familia = FamiliaProduto.objects.create(
            codigo_figura='H107',
            descricao_base='NIPLE REDUCAO',
            tipo_peca='EXENTRICO',
            material_base_ref=mat_forjado,
            conexao_base='BW X SW',
            complemento_descricao_padrao=(
                'ESTREMIDADE MAIOR CHANFRADA SCH40, '
                'ESTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH80'
            ),
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_SCHEDULE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )

        # Sem schedule secundário: código padrão preservado
        cod_simples = montar_codigo_interno(
            familia,
            rosca=None,
            schedule=self.sch_40,
            polegada_principal=pol_2,
            polegada_secundaria=pol_1_meia,
        )
        self.assertEqual(cod_simples, 'H10740.0908')

        # Com schedule secundário (SCH 80 na ponta menor): código distinto + <xProd> <= 120 + complemento fora do <xProd>
        preview = PreviewCodigoSerializer(
            data={
                'familia_id': familia.id,
                'schedule_ref_id': self.sch_40.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
                'dimensoes_json': {'schedule_secundario': 'SCH 80'},
            },
        )
        self.assertTrue(preview.is_valid(), preview.errors)
        self.assertEqual(preview.validated_data['_codigo'], 'H10740X80.0908')
        self.assertEqual(
            preview.validated_data['_descricao'],
            'NIPLE REDUCAO EXCENTRICO ACO CARBONO FORJADO BW X SW SCH 40 X SCH 80 2" X 1.1/2"',
        )
        self.assertLessEqual(len(preview.validated_data['_descricao']), 120)
        self.assertEqual(preview.validated_data['_descricao_status'], 'ok')
        self.assertEqual(
            preview.validated_data['_complemento_sugerido'],
            'EXTREMIDADE MAIOR CHANFRADA SCH40, EXTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH80',
        )

        # Persistência via ProdutoSerializer herda o complemento fora do <xProd> sem estourar 120 chars
        prod_ser = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': familia.id,
                'schedule_ref_id': self.sch_40.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
                'descricao': preview.validated_data['_descricao'],
                'dimensoes_json': {'schedule_secundario': 'SCH 80'},
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(prod_ser.is_valid(), prod_ser.errors)
        prod = prod_ser.save()
        self.assertEqual(prod.codigo_completo, 'H10740X80.0908')
        self.assertLessEqual(len(prod.descricao), 120)
        self.assertIn('EXTREMIDADE MAIOR CHANFRADA', prod.complemento_descricao)
        self.assertNotIn('ESTREMIDADE', prod.complemento_descricao)

        # Separador || no molde separa <xProd> do complemento
        fam_pipe = FamiliaProduto.objects.create(
            codigo_figura='H108',
            descricao_base='NIPLE REDUCAO EXENTRICO ACO CARBONO FORJADO || ESTREMIDADE MAIOR CHANFRADA SCH40',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_SCHEDULE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        desc_pipe = montar_descricao_sugerida(
            fam_pipe,
            rosca=None,
            schedule=self.sch_40,
            polegada_principal=pol_2,
            polegada_secundaria=pol_1_meia,
        )
        self.assertEqual(desc_pipe, 'NIPLE REDUCAO EXCENTRICO ACO CARBONO FORJADO SCH 40 2" X 1.1/2"')
        self.assertEqual(
            montar_complemento_descricao_sugerido(fam_pipe),
            'EXTREMIDADE MAIOR CHANFRADA SCH40',
        )
