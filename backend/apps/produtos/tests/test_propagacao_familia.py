"""SPEC H (H2) — Propagação explícita de descrições da família (endpoint + command + auditoria)."""

from __future__ import annotations

from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.produtos.models import (
    FamiliaProduto,
    Material,
    Polegada,
    Produto,
    RoscaConexao,
)


class PropagacaoFamiliaTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='spec_h2_user', password='x')
        self.client.force_authenticate(self.user)

        self.mat_inox = Material.objects.create(
            nome='Aço Inox 316',
            nome_curto='316',
            categoria=Material.Categoria.ACO_INOX,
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

        self.familia = FamiliaProduto.objects.create(
            codigo_figura='H201',
            descricao_base='NIPLE REDUCAO',
            tipo_peca='CONCENTRICA',
            material_base_ref=self.mat_inox,
            pressao_base='3000#',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )

        # SKU 1: já alinhado ao molde
        self.sku_alinhado = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=self.familia,
            rosca_conexao=self.rosca_npt,
            polegada_principal_ref=self.pol_1,
            polegada_secundaria_ref=self.pol_meia,
            descricao='NIPLE REDUCAO CONCENTRICA ACO INOX 316 3000# NPT 1" X 1/2"',
        )
        # SKU 2: divergente (typo + falta material)
        self.sku_divergente = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=self.familia,
            rosca_conexao=self.rosca_npt,
            polegada_principal_ref=self.pol_34,
            polegada_secundaria_ref=self.pol_meia,
            descricao='NIPEL REDUCAO ANTIGO 3/4 X 1/2',
        )

    def test_previa_lista_somente_divergentes_e_nao_grava(self):
        res = self.client.post(f'/api/familias/{self.familia.pk}/propagar-descricoes/', {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(res.data['aplicado'])
        self.assertEqual(res.data['total_skus'], 2)
        self.assertEqual(res.data['total_divergentes'], 1)
        self.assertEqual(len(res.data['divergentes']), 1)
        self.assertEqual(res.data['divergentes'][0]['sku'], self.sku_divergente.codigo_completo)
        self.assertEqual(
            res.data['divergentes'][0]['descricao_sugerida'],
            'NIPLE REDUCAO CONCENTRICA ACO INOX 316 3000# NPT 3/4" X 1/2"',
        )

        # Garante que nada foi gravado
        self.sku_divergente.refresh_from_db()
        self.assertEqual(self.sku_divergente.descricao, 'NIPEL REDUCAO ANTIGO 3/4 X 1/2')

    def test_apply_grava_apenas_divergentes_preserva_codigo_e_audita(self):
        codigo_antes = self.sku_divergente.codigo_completo
        res = self.client.post(
            f'/api/familias-produto/{self.familia.pk}/propagar-descricoes/',
            {'confirm': True},
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['aplicado'])
        self.assertEqual(res.data['atualizados'], 1)
        self.assertEqual(res.data['usuario'], 'spec_h2_user')

        self.sku_divergente.refresh_from_db()
        self.sku_alinhado.refresh_from_db()
        self.assertEqual(
            self.sku_divergente.descricao,
            'NIPLE REDUCAO CONCENTRICA ACO INOX 316 3000# NPT 3/4" X 1/2"',
        )
        self.assertEqual(self.sku_divergente.codigo_completo, codigo_antes)
        self.assertEqual(
            self.sku_alinhado.descricao,
            'NIPLE REDUCAO CONCENTRICA ACO INOX 316 3000# NPT 1" X 1/2"',
        )

        # Auditoria gravada somente para o SKU divergente
        aud_div = RegistroAuditoria.objects.filter(
            app_label='produtos',
            model_name='produto',
            object_id=self.sku_divergente.pk,
        )
        aud_ali = RegistroAuditoria.objects.filter(
            app_label='produtos',
            model_name='produto',
            object_id=self.sku_alinhado.pk,
        )
        self.assertTrue(aud_div.exists())
        self.assertFalse(aud_ali.exists())

    def test_save_da_familia_nao_propaga_automaticamente(self):
        desc_antes = self.sku_alinhado.descricao
        res = self.client.patch(
            f'/api/familias-produto/{self.familia.pk}/',
            {'pressao_base': '6000#'},
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.sku_alinhado.refresh_from_db()
        self.sku_divergente.refresh_from_db()
        self.assertEqual(self.sku_alinhado.descricao, desc_antes)
        self.assertEqual(self.sku_divergente.descricao, 'NIPEL REDUCAO ANTIGO 3/4 X 1/2')

    def test_command_dry_run_nao_grava_e_apply_grava_somente_divergentes(self):
        out_dry = StringIO()
        call_command('propagar_descricoes_familia', familia='H201', dry_run=True, stdout=out_dry)
        self.assertIn('DRY-RUN', out_dry.getvalue())
        self.assertIn('Divergentes: 1', out_dry.getvalue())
        self.sku_divergente.refresh_from_db()
        self.assertEqual(self.sku_divergente.descricao, 'NIPEL REDUCAO ANTIGO 3/4 X 1/2')

        out_apply = StringIO()
        call_command('propagar_descricoes_familia', familia='H201', apply=True, stdout=out_apply)
        self.assertIn('1 SKU(s) atualizado(s)', out_apply.getvalue())
        self.sku_divergente.refresh_from_db()
        self.assertEqual(
            self.sku_divergente.descricao,
            'NIPLE REDUCAO CONCENTRICA ACO INOX 316 3000# NPT 3/4" X 1/2"',
        )

    def test_propagacao_bloqueia_quando_sugerida_excede_120_chars(self):
        fam_longa = FamiliaProduto.objects.create(
            codigo_figura='H202',
            descricao_base='NIPLE REDUCAO SUPER LONGO ' + ('DETALHE TECNICO ' * 7),
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_DUAS_POLEGADAS,
            tipo_dimensional=FamiliaProduto.TipoDimensional.SIMPLES,
        )
        sku = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=fam_longa,
            rosca_conexao=self.rosca_npt,
            polegada_principal_ref=self.pol_1,
            polegada_secundaria_ref=self.pol_meia,
            descricao='CURTO ATUAL',
        )

        res_prev = self.client.post(f'/api/familias/{fam_longa.pk}/propagar-descricoes/', {}, format='json')
        self.assertEqual(res_prev.status_code, 200)
        self.assertEqual(res_prev.data['total_bloqueados_120'], 1)
        self.assertTrue(res_prev.data['divergentes'][0]['excede_limite_xprod'])

        res_apply = self.client.post(
            f'/api/familias/{fam_longa.pk}/propagar-descricoes/',
            {'confirm': True},
            format='json',
        )
        self.assertEqual(res_apply.status_code, 400)
        self.assertIn('120 chars', str(res_apply.data))
        sku.refresh_from_db()
        self.assertEqual(sku.descricao, 'CURTO ATUAL')

        with self.assertRaises(CommandError):
            call_command('propagar_descricoes_familia', familia='H202', apply=True, stdout=StringIO())

    def test_endpoint_propaga_descricao_e_complemento_juntos_e_metalon_altura_x_largura_x_espessura(self):
        fam_met = FamiliaProduto.objects.create(
            codigo_figura='H203',
            descricao_base='METALON ACO CARBONO',
            complemento_descricao_padrao='BARRA 6 METROS CONFORME NBR 6591',
            categoria_produto=FamiliaProduto.CategoriaProduto.MATERIAL_DIMENSIONAL,
            tipo_dimensional=FamiliaProduto.TipoDimensional.METALON_MM,
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        )
        sku = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=fam_met,
            dim_altura_mm=Decimal('50'),
            dim_largura_mm=Decimal('30'),
            dim_espessura_mm=Decimal('2'),
            descricao='METALON ANTIGO 30X50X2',
            complemento_descricao='COMPLEMENTO ANTIGO',
        )
        codigo_antes = sku.codigo_completo
        self.assertEqual(codigo_antes, 'H203.50X30X2')

        res_prev = self.client.post(f'/api/familias-produto/{fam_met.pk}/propagar-descricoes/', {}, format='json')
        self.assertEqual(res_prev.status_code, 200, res_prev.data)
        self.assertEqual(res_prev.data['total_divergentes'], 1)
        item = res_prev.data['divergentes'][0]
        self.assertTrue(item['diverge_descricao'])
        self.assertTrue(item['diverge_complemento'])
        self.assertEqual(item['descricao_sugerida'], 'METALON ACO CARBONO 50 X 30 X 2MM')
        self.assertEqual(item['complemento_atual'], 'COMPLEMENTO ANTIGO')
        self.assertEqual(item['complemento_sugerido'], 'BARRA 6 METROS CONFORME NBR 6591')

        res_apply = self.client.post(
            f'/api/familias-produto/{fam_met.pk}/propagar-descricoes/',
            {'confirm': True},
            format='json',
        )
        self.assertEqual(res_apply.status_code, 200, res_apply.data)
        self.assertEqual(res_apply.data['atualizados'], 1)

        sku.refresh_from_db()
        self.assertEqual(sku.codigo_completo, codigo_antes)
        self.assertEqual(sku.descricao, 'METALON ACO CARBONO 50 X 30 X 2MM')
        self.assertEqual(sku.complemento_descricao, 'BARRA 6 METROS CONFORME NBR 6591')
