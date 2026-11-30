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
from apps.produtos.dimensional_regra import (
    requisitos_efetivos_produto,
    validar_tipo_dimensional_x_regra,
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

    def test_regra_dois_schedules_duas_polegadas_sem_dependencia_de_complemento(self):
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
        rosca_sw = RoscaConexao.objects.create(codigo='SW', descricao='SW')

        # Validação dimensional × regra aceita as regras 22 e 23 em REDUCAO_NPS e bloqueia em OD_POLEGADA
        self.assertIsNone(
            validar_tipo_dimensional_x_regra(
                tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
                tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DOIS_SCHEDULES_DUAS_POLEGADAS,
            ),
        )
        self.assertIsNone(
            validar_tipo_dimensional_x_regra(
                tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
                tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS,
            ),
        )
        self.assertIsNotNone(
            validar_tipo_dimensional_x_regra(
                tipo_dimensional=FamiliaProduto.TipoDimensional.OD_POLEGADA,
                tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DOIS_SCHEDULES_DUAS_POLEGADAS,
            ),
        )

        # Regra 22: Base + dois schedules + duas polegadas — SEM complemento_descricao_padrao
        familia_2sch = FamiliaProduto.objects.create(
            codigo_figura='H107',
            descricao_base='NIPLE REDUCAO',
            tipo_peca='EXENTRICO',
            material_base_ref=mat_forjado,
            conexao_base='BW X SW',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DOIS_SCHEDULES_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        req = requisitos_efetivos_produto(familia_2sch)
        self.assertTrue(req['usa_schedule'])
        self.assertTrue(req['usa_schedule_secundario'])
        self.assertTrue(req['usa_polegada_principal'])
        self.assertTrue(req['usa_polegada_secundaria'])
        self.assertFalse(req['usa_rosca_conexao'])

        # Falta schedule secundário -> bloqueia na validação da regra
        preview_sem_sch2 = PreviewCodigoSerializer(
            data={
                'familia_id': familia_2sch.id,
                'schedule_ref_id': self.sch_40.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
            },
        )
        self.assertFalse(preview_sem_sch2.is_valid())
        self.assertIn('schedule_secundario_ref_id', preview_sem_sch2.errors)

        # Com ambos schedules (SCH 40 e SCH 80) via FK: monta código e <xProd> <= 120 sem complemento
        preview = PreviewCodigoSerializer(
            data={
                'familia_id': familia_2sch.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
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
        self.assertEqual(preview.validated_data['_complemento_sugerido'], '')

        prod_ser = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': familia_2sch.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
                'descricao': preview.validated_data['_descricao'],
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(prod_ser.is_valid(), prod_ser.errors)
        prod = prod_ser.save()
        self.assertEqual(prod.codigo_completo, 'H10740X80.0908')
        self.assertEqual(prod.schedule_secundario_ref_id, self.sch_80.id)
        self.assertEqual(prod.schedule, '40X80')
        self.assertLessEqual(len(prod.descricao), 120)
        self.assertEqual(prod.complemento_descricao, '')

        # Regra 23: Base + rosca/SW + dois schedules + duas polegadas + placeholders [SCH1]/[SCH2]
        familia_rosca_2sch = FamiliaProduto.objects.create(
            codigo_figura='H108',
            descricao_base='NIPLE REDUCAO EXENTRICO [MATERIAL] CHANFRADA [SCH1] X [ROSCA] [SCH2] [P1] X [P2]',
            material_base_ref=mat_forjado,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        cod_r23 = montar_codigo_interno(
            familia_rosca_2sch,
            rosca=rosca_sw,
            schedule=self.sch_40,
            schedule_secundario=self.sch_80,
            polegada_principal=pol_2,
            polegada_secundaria=pol_1_meia,
        )
        self.assertEqual(cod_r23, 'H108S40X80.0908')
        desc_r23 = montar_descricao_sugerida(
            familia_rosca_2sch,
            rosca=rosca_sw,
            schedule=self.sch_40,
            schedule_secundario=self.sch_80,
            polegada_principal=pol_2,
            polegada_secundaria=pol_1_meia,
        )
        self.assertEqual(
            desc_r23,
            'NIPLE REDUCAO EXCENTRICO ACO CARBONO FORJADO CHANFRADA SCH 40 X SW SCH 80 2" X 1.1/2"',
        )
        self.assertLessEqual(len(desc_r23), 120)

        # Regra 6 continua de schedule único e rejeita schedule_secundario_ref_id
        familia_1sch = FamiliaProduto.objects.create(
            codigo_figura='H109',
            descricao_base='NIPLE REDUCAO CONCENTRICO ACO CARBONO',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_SCHEDULE_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        self.assertFalse(requisitos_efetivos_produto(familia_1sch)['usa_schedule_secundario'])
        self.assertEqual(
            montar_codigo_interno(
                familia_1sch,
                rosca=None,
                schedule=self.sch_40,
                polegada_principal=pol_2,
                polegada_secundaria=pol_1_meia,
            ),
            'H10940.0908',
        )
        preview_rejeita_sch2 = PreviewCodigoSerializer(
            data={
                'familia_id': familia_1sch.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
            },
        )
        self.assertFalse(preview_rejeita_sch2.is_valid())
        self.assertIn('schedule_secundario_ref_id', preview_rejeita_sch2.errors)

        # Complemento opcional continua disponível como recurso auxiliar fora do <xProd>
        familia_aux = FamiliaProduto.objects.create(
            codigo_figura='H110',
            descricao_base='NIPLE REDUCAO EXENTRICO ACO CARBONO FORJADO',
            complemento_descricao_padrao='ESTREMIDADE MAIOR CHANFRADA, MENOR PLANA/LISA',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DOIS_SCHEDULES_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        self.assertEqual(
            montar_complemento_descricao_sugerido(familia_aux),
            'EXTREMIDADE MAIOR CHANFRADA, MENOR PLANA/LISA',
        )

    def test_regra_dois_schedules_com_extremidades_chanfrada_e_plana_lisa_sem_travar_rosca(self):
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
        rosca_sw = RoscaConexao.objects.create(codigo='SW', descricao='SW')

        # 1) Regra 22 (sem rosca): extremidade maior Chanfrada + menor Plana/Lisa preparado p/ encaixe solda
        fam_r22 = FamiliaProduto.objects.create(
            codigo_figura='H111',
            descricao_base='NIPLE REDUCAO EXENTRICO',
            material_base_ref=mat_forjado,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DOIS_SCHEDULES_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        prev_r22 = PreviewCodigoSerializer(
            data={
                'familia_id': fam_r22.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
                'dimensoes_json': {
                    'extremidade_maior': 'CHANFRADA',
                    'extremidade_menor': 'PLANA_LISA_ENCAIXE_SOLDA',
                },
            },
        )
        self.assertTrue(prev_r22.is_valid(), prev_r22.errors)
        self.assertEqual(prev_r22.validated_data['_codigo'], 'H11140X80.0908')
        self.assertEqual(
            prev_r22.validated_data['_descricao'],
            'NIPLE REDUCAO EXCENTRICO ACO CARBONO FORJADO CHANFRADA SCH 40 X PLANA/LISA SW SCH 80 2" X 1.1/2"',
        )
        self.assertLessEqual(len(prev_r22.validated_data['_descricao']), 120)
        self.assertEqual(
            prev_r22.validated_data['_complemento_sugerido'],
            'EXTREMIDADE MAIOR CHANFRADA SCH 40, EXTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH 80',
        )

        # 2) Regra 23 (rosca + 2 schedules) com extremidades selecionadas e sem rosca:
        #    NÃO trava em "Informe a rosca/conexão.", corrige EXECENTRICO -> EXCENTRICO e gera código + descrição
        fam_r23 = FamiliaProduto.objects.create(
            codigo_figura='H112',
            descricao_base='NIPLE REDUCAO EXECENTRICO ACO CARBONO',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )
        prev_r23_sem_rosca_sem_ext = PreviewCodigoSerializer(
            data={
                'familia_id': fam_r23.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
            },
        )
        self.assertFalse(prev_r23_sem_rosca_sem_ext.is_valid())
        self.assertIn('rosca_conexao_id', prev_r23_sem_rosca_sem_ext.errors)

        prev_r23_ext = PreviewCodigoSerializer(
            data={
                'familia_id': fam_r23.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
                'dimensoes_json': {
                    'extremidade_maior': 'CHANFRADA',
                    'extremidade_menor': 'PLANA_LISA_ENCAIXE_SOLDA',
                },
            },
        )
        self.assertTrue(prev_r23_ext.is_valid(), prev_r23_ext.errors)
        self.assertEqual(prev_r23_ext.validated_data['_codigo'], 'H112S40X80.0908')
        self.assertEqual(
            prev_r23_ext.validated_data['_descricao'],
            'NIPLE REDUCAO EXCENTRICO ACO CARBONO CHANFRADA SCH 40 X PLANA/LISA SW SCH 80 2" X 1.1/2"',
        )
        self.assertLessEqual(len(prev_r23_ext.validated_data['_descricao']), 120)
        self.assertEqual(
            prev_r23_ext.validated_data['_complemento_sugerido'],
            'EXTREMIDADE MAIOR CHANFRADA SCH 40, EXTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH 80',
        )

        # Com rosca SW explícita + extremidade SW: não duplica SW na descrição nem S no código
        prev_r23_sw = PreviewCodigoSerializer(
            data={
                'familia_id': fam_r23.id,
                'rosca_conexao_id': rosca_sw.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
                'dimensoes_json': {
                    'extremidade_maior': 'CHANFRADA',
                    'extremidade_menor': 'PLANA_LISA_ENCAIXE_SOLDA',
                },
            },
        )
        self.assertTrue(prev_r23_sw.is_valid(), prev_r23_sw.errors)
        self.assertEqual(prev_r23_sw.validated_data['_codigo'], 'H112S40X80.0908')
        self.assertEqual(prev_r23_sw.validated_data['_descricao'].count('SW'), 1)

        # Persistência via ProdutoSerializer salva normalmente <= 120 chars + complemento detalhado
        prod_ser = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': fam_r23.id,
                'schedule_ref_id': self.sch_40.id,
                'schedule_secundario_ref_id': self.sch_80.id,
                'polegada_principal_ref_id': pol_2.id,
                'polegada_secundaria_ref_id': pol_1_meia.id,
                'descricao': prev_r23_ext.validated_data['_descricao'],
                'dimensoes_json': {
                    'extremidade_maior': 'CHANFRADA',
                    'extremidade_menor': 'PLANA_LISA_ENCAIXE_SOLDA',
                },
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(prod_ser.is_valid(), prod_ser.errors)
        prod = prod_ser.save()
        self.assertEqual(prod.codigo_completo, 'H112S40X80.0908')
        self.assertLessEqual(len(prod.descricao), 120)
        self.assertIn('EXTREMIDADE MAIOR CHANFRADA SCH 40', prod.complemento_descricao)
        self.assertIn('PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH 80', prod.complemento_descricao)

        # 3) Base curta onde o detalhado cabe em <= 120 chars: vai direto para <xProd>
        fam_curta = FamiliaProduto.objects.create(
            codigo_figura='H113',
            descricao_base='NIPLE REDUCAO',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_DOIS_SCHEDULES_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.REDUCAO_NPS,
        )
        desc_curta = montar_descricao_sugerida(
            fam_curta,
            rosca=None,
            schedule=self.sch_40,
            schedule_secundario=self.sch_80,
            polegada_principal=pol_2,
            polegada_secundaria=pol_1_meia,
            dimensoes={'extremidade_maior': 'CHANFRADA', 'extremidade_menor': 'PLANA_LISA'},
        )
        self.assertEqual(
            desc_curta,
            'NIPLE REDUCAO EXTREMIDADE MAIOR CHANFRADA SCH 40, EXTREMIDADE MENOR PLANA/LISA SCH 80 2" X 1.1/2"',
        )
        self.assertLessEqual(len(desc_curta), 120)
