"""Testes da Fase 2 — NCM efetivo, unidade, material_ref, busca, snapshot, propagação de complemento e normalização."""

from __future__ import annotations

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.produtos.descricao_norm import normalizar_descricao_produto as normalizar_comercial
from apps.produtos.descricao_normalizacao import (
    normalizar_descricao_equivalencia,
    normalizar_descricao_produto as alias_equivalencia,
)
from apps.produtos.material import material_label_de_valor
from apps.produtos.models import FamiliaProduto, Material, Ncm, Polegada, Produto
from apps.produtos.propagacao_descricao import (
    aplicar_propagacao_familia,
    calcular_previa_propagacao_familia,
)
from apps.produtos.serializers import ProdutoSerializer
from apps.produtos.snapshot import build_produto_snapshot
from nexus_erp.dashboard_operacional_resumo import resumo_pendencias_produto_estoque


class NcmEfetivoEUnidadeFase2Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        user = get_user_model().objects.create_user(username='fase2_ncm', password='x')
        self.client.force_authenticate(user)

        self.ncm_valv = Ncm.objects.create(codigo='84818095', descricao='VALVULA ESFERA')
        self.ncm_outro = Ncm.objects.create(codigo='73079900', descricao='CONEXAO ACO')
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
        self.fam_com_ncm = FamiliaProduto.objects.create(
            codigo_figura='F201',
            descricao_base='VALVULA ESFERA FASE 2',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            ncm_padrao=self.ncm_valv,
            unidade_padrao='PC',
        )
        self.fam_sem_ncm = FamiliaProduto.objects.create(
            codigo_figura='F202',
            descricao_base='ITEM SEM NCM FASE 2',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            ncm_padrao=None,
            unidade_padrao='PC',
        )

    def test_sem_ncm_api_e_dashboard_consideram_ncm_herdado_da_familia(self):
        # Produto 1: ncm vazio no produto, mas herda da família -> TEM NCM efetivo
        prod_herdado = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=self.fam_com_ncm,
            polegada_principal_ref=self.pol_1,
            descricao='VALVULA HERDADA 1"',
            ncm='',
        )
        # Produto 2: ncm vazio no produto e família sem ncm_padrao -> SEM NCM efetivo
        prod_sem_ncm = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=self.fam_sem_ncm,
            polegada_principal_ref=self.pol_1,
            descricao='ITEM SEM NCM 1"',
            ncm='',
        )
        # Produto 3: manual com ncm próprio -> TEM NCM efetivo
        prod_manual_ncm = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='F2-MAN-NCM',
            descricao='MANUAL COM NCM',
            ncm='84818095',
        )

        res = self.client.get('/api/produtos/?sem_ncm=1')
        self.assertEqual(res.status_code, 200)
        rows = res.data['results'] if isinstance(res.data, dict) else res.data
        ids = {r['id'] for r in rows}
        self.assertIn(prod_sem_ncm.id, ids)
        self.assertNotIn(prod_herdado.id, ids)
        self.assertNotIn(prod_manual_ncm.id, ids)

        resumo = resumo_pendencias_produto_estoque()
        self.assertEqual(resumo['sem_ncm'], 1)

    def test_alerta_ncm_divergente_compara_ncm_proprio_vs_familia(self):
        prod_herdado = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=self.fam_com_ncm,
            polegada_principal_ref=self.pol_1,
            descricao='VALVULA HERDADA',
            ncm='',
        )
        prod_igual = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=self.fam_com_ncm,
            polegada_principal_ref=self.pol_meia,
            descricao='VALVULA NCM IGUAL',
            ncm='84818095',
        )
        self.assertEqual(ProdutoSerializer(prod_herdado).data['alertas'], [])
        self.assertEqual(ProdutoSerializer(prod_igual).data['alertas'], [])

        prod_igual.ncm = self.ncm_outro.codigo
        prod_igual.save(update_fields=['ncm'])
        self.assertEqual(
            ProdutoSerializer(prod_igual).data['alertas'],
            ['Este produto usa NCM diferente do padrão da família.'],
        )

    def test_unidade_explicita_nao_e_sobrescrita_pelo_padrao_da_familia(self):
        ser_explicita = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': self.fam_com_ncm.id,
                'polegada_principal_ref_id': self.pol_1.id,
                'descricao': 'VALVULA UNIDADE M',
                'unidade': 'M',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser_explicita.is_valid(), ser_explicita.errors)
        p_m = ser_explicita.save()
        self.assertEqual(p_m.unidade, 'M')
        self.assertEqual(ProdutoSerializer(p_m).data['origem_unidade'], 'produto')

        ser_herda = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': self.fam_com_ncm.id,
                'polegada_principal_ref_id': self.pol_meia.id,
                'descricao': 'VALVULA HERDA PC',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser_herda.is_valid(), ser_herda.errors)
        p_pc = ser_herda.save()
        self.assertEqual(p_pc.unidade, 'PC')
        self.assertEqual(ProdutoSerializer(p_pc).data['origem_unidade'], 'familia')


class MaterialBuscaESnapshotFase2Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        user = get_user_model().objects.create_user(username='fase2_mat', password='x')
        self.client.force_authenticate(user)

        self.mat_a105 = Material.objects.create(
            nome='Aço Carbono A105',
            nome_curto='A105',
            categoria=Material.Categoria.ACO_CARBONO,
        )
        self.mat_316l = Material.objects.create(
            nome='Aço Inox 316L',
            nome_curto='316L',
            categoria=Material.Categoria.ACO_INOX,
        )
        self.pol_1 = Polegada.objects.create(
            tipo_medida=Polegada.TipoMedida.NPS,
            codigo='06',
            codigo_oficial='06',
            descricao='1"',
            valor_decimal=Decimal('1'),
        )
        self.fam = FamiliaProduto.objects.create(
            codigo_figura='F203',
            descricao_base='FLANGE FORJADO FASE 2',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            material_base_ref=self.mat_a105,
        )

    def test_material_label_preserva_ligas_especificas(self):
        self.assertEqual(material_label_de_valor('ACO CARBONO'), 'Aço Carbono')
        self.assertEqual(material_label_de_valor('ACO CARBONO A105'), 'Aço Carbono A105')
        self.assertEqual(material_label_de_valor('ACO INOX 316L'), 'Aço Inox 316L')
        self.assertEqual(material_label_de_valor('ACO INOXIDAVEL 304'), 'Aço Inoxidável 304')
        self.assertEqual(material_label_de_valor('FERRO FUNDIDO GG25'), 'Ferro Fundido GG25')
        self.assertEqual(material_label_de_valor('PTFE'), 'PTFE')
        self.assertEqual(material_label_de_valor('WCB'), 'WCB')

    def test_heranca_material_base_ref_sincronia_e_limpeza_explicita(self):
        ser = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.INTERNO,
                'familia_id': self.fam.id,
                'polegada_principal_ref_id': self.pol_1.id,
                'descricao': 'FLANGE FORJADO A105 1"',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        prod = ser.save()
        self.assertEqual(prod.material_ref_id, self.mat_a105.id)
        self.assertEqual(prod.material, 'ACO CARBONO A105')
        self.assertEqual(ProdutoSerializer(prod).data['material_label'], 'Aço Carbono A105')

        # Troca material_ref -> sincroniza material
        ser_upd = ProdutoSerializer(prod, data={'material_ref': self.mat_316l.id}, partial=True)
        self.assertTrue(ser_upd.is_valid(), ser_upd.errors)
        prod = ser_upd.save()
        self.assertEqual(prod.material_ref_id, self.mat_316l.id)
        self.assertEqual(prod.material, 'ACO INOX 316L')

        # Limpeza explícita via material_ref=None limpa material_ref e material
        ser_clear = ProdutoSerializer(prod, data={'material_ref': None, 'material': ''}, partial=True)
        self.assertTrue(ser_clear.is_valid(), ser_clear.errors)
        prod = ser_clear.save()
        self.assertIsNone(prod.material_ref_id)
        self.assertEqual(prod.material, '')

    def test_busca_e_snapshot_consideram_material_ref(self):
        prod = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='F2-MATREF-01',
            descricao='CORPO VALVULA ESPECIAL',
            material='',
            material_ref=self.mat_316l,
        )

        # Snapshot usa material_ref.nome mesmo quando campo texto legado está vazio
        snap = build_produto_snapshot(prod)
        self.assertEqual(snap['material_snapshot'], 'Aço Inox 316L')

        # Busca via ?search= e ?material= encontra pelo nome/nome_curto de material_ref
        res_search = self.client.get('/api/produtos/?search=316L')
        self.assertEqual(res_search.status_code, 200)
        rows_search = res_search.data['results'] if isinstance(res_search.data, dict) else res_search.data
        self.assertIn(prod.id, {r['id'] for r in rows_search})

        res_mat = self.client.get('/api/produtos/?material=316L')
        self.assertEqual(res_mat.status_code, 200)
        rows_mat = res_mat.data['results'] if isinstance(res_mat.data, dict) else res_mat.data
        self.assertIn(prod.id, {r['id'] for r in rows_mat})


class PropagacaoComplementoENormalizacaoFase2Tests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='fase2_prop', password='x')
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

    def test_propagacao_atualiza_complemento_descricao_preservando_codigo(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='F204',
            descricao_base='CURVA 90 ACO CARBONO',
            complemento_descricao_padrao='EXTREMIDADES CHANFRADAS CONFORME ASME B16.25',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
        )
        # SKU já com descrição alinhada, mas complemento_descricao vazio (divergente)
        sku = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=fam,
            polegada_principal_ref=self.pol_1,
            descricao='CURVA 90 ACO CARBONO 1"',
            complemento_descricao='',
        )
        codigo_antes = sku.codigo_completo

        previa = calcular_previa_propagacao_familia(fam)
        self.assertEqual(previa['total_divergentes'], 1)
        item = previa['divergentes'][0]
        self.assertFalse(item['diverge_descricao'])
        self.assertTrue(item['diverge_complemento'])
        self.assertEqual(item['complemento_sugerido'], 'EXTREMIDADES CHANFRADAS CONFORME ASME B16.25')

        res = aplicar_propagacao_familia(fam, usuario=self.user)
        self.assertEqual(res['atualizados'], 1)
        sku.refresh_from_db()
        self.assertEqual(sku.codigo_completo, codigo_antes)
        self.assertEqual(sku.complemento_descricao, 'EXTREMIDADES CHANFRADAS CONFORME ASME B16.25')
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='produtos',
                model_name='produto',
                object_id=sku.pk,
            ).exists(),
        )

        # Segunda prévia não aponta mais divergência
        previa2 = calcular_previa_propagacao_familia(fam)
        self.assertEqual(previa2['total_divergentes'], 0)

    def test_propagacao_nao_apaga_complemento_manual_quando_familia_nao_define_complemento(self):
        fam = FamiliaProduto.objects.create(
            codigo_figura='F205',
            descricao_base='LUVA ACO CARBONO',
            complemento_descricao_padrao='',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
        )
        sku = Produto.objects.create(
            modo_codigo=Produto.ModoCodigo.INTERNO,
            familia=fam,
            polegada_principal_ref=self.pol_meia,
            descricao='LUVA ACO CARBONO 1/2"',
            complemento_descricao='OBSERVACAO MANUAL DO SKU',
        )
        previa = calcular_previa_propagacao_familia(fam)
        self.assertEqual(previa['total_divergentes'], 0)
        sku.refresh_from_db()
        self.assertEqual(sku.complemento_descricao, 'OBSERVACAO MANUAL DO SKU')

    def test_normalizacao_equivalencia_separada_da_normalizacao_comercial(self):
        texto = 'Flange Aço Inox 304 2" ANSI 150#'
        self.assertEqual(normalizar_comercial(texto), 'FLANGE ACO INOX 304 2" ANSI 150#')
        self.assertEqual(
            normalizar_descricao_equivalencia(texto),
            alias_equivalencia(texto),
        )
        self.assertIn('INOX304', normalizar_descricao_equivalencia(texto))
        self.assertIn('ANSI150', normalizar_descricao_equivalencia(texto))
