"""Testes da Fase 5: eliminação de N+1 (NCM e domínio de família), listagens e busca otimizadas."""

from __future__ import annotations

import uuid

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.produtos.estoque_atual import annotate_estoque_atual
from apps.produtos.models import (
    FamiliaProduto,
    FamiliaProdutoPolegadaPermitida,
    FamiliaProdutoRoscaConexaoPermitida,
    FamiliaProdutoSchedulePermitido,
    Material,
    Ncm,
    Polegada,
    Produto,
    RoscaConexao,
    ScheduleEspessura,
)
from apps.produtos.precos_praticados import annotate_ultimos_precos
from apps.produtos.serializers import ProdutoSerializer


class Fase5PerformanceNcmESaneamentoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('fase5_perf', 'fase5_perf@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        suf = uuid.uuid4().hex[:5].upper()
        self.ncm_fam = Ncm.objects.create(codigo='73072100', descricao='Flanges de aço inoxidável')
        self.ncms_proprios = [
            Ncm.objects.create(codigo=f'848180{i:02d}', descricao=f'Válvula industrial tipo {i}')
            for i in range(1, 13)
        ]
        self.material = Material.objects.create(
            codigo=f'MAT{suf}',
            nome='Aço Inox 316L',
            nome_curto='INOX 316L',
            categoria='ACO_INOX',
            ativo=True,
        )
        self.familia_com_ncm = FamiliaProduto.objects.create(
            codigo_figura=f'F{suf}1',
            descricao_base='VÁLVULA ESFERA INOX 316L',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
            ncm_padrao=self.ncm_fam,
            material_base_ref=self.material,
        )
        self.familia_sem_ncm = FamiliaProduto.objects.create(
            codigo_figura=f'F{suf}2',
            descricao_base='CONEXÃO DIVERSA',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
            ncm_padrao=None,
        )

    def _criar_lote_produtos(self, inicio: int, fim: int) -> list[Produto]:
        criados: list[Produto] = []
        for idx in range(inicio, fim):
            if idx % 3 == 0:
                # NCM próprio cadastrado em produtos_ncm
                ncm_cod = self.ncms_proprios[idx % len(self.ncms_proprios)].codigo
                fam = self.familia_com_ncm
            elif idx % 3 == 1:
                # Herda NCM da família
                ncm_cod = ''
                fam = self.familia_com_ncm
            else:
                # NCM próprio inline (não existe na tabela Ncm)
                ncm_cod = f'999900{idx:02d}'
                fam = self.familia_sem_ncm
            criados.append(
                Produto.objects.create(
                    familia=fam,
                    descricao=f'VÁLVULA TESTE PERFORMANCE {idx:02d} INOX 316L',
                    modo_codigo=Produto.ModoCodigo.MANUAL,
                    codigo_completo=f'PERF.{idx:03d}',
                    unidade='PC',
                    ncm=ncm_cod,
                    material_ref=self.material,
                    material=self.material.nome,
                )
            )
        return criados

    def test_listagem_produtos_elimina_n_mais_1_de_ncm_com_queries_constantes(self):
        self._criar_lote_produtos(1, 7)

        with CaptureQueriesContext(connection) as ctx_pequeno:
            resp_pequeno = self.client.get('/api/produtos/', {'page': 1, 'page_size': 20})
        self.assertEqual(resp_pequeno.status_code, 200)
        self.assertEqual(resp_pequeno.json()['count'], 6)

        # Dobra/triplica a quantidade de produtos na mesma página (com NCMs distintos)
        self._criar_lote_produtos(7, 19)

        with self.assertNumQueries(len(ctx_pequeno)):
            resp_grande = self.client.get('/api/produtos/', {'page': 1, 'page_size': 20})

        self.assertEqual(resp_grande.status_code, 200)
        body = resp_grande.json()
        self.assertEqual(body['count'], 18)
        self.assertEqual(len(body['results']), 18)
        # 1 query leve de IDs + 1 query hidratada da página + 1 query em lote de NCM = 3 queries
        self.assertLessEqual(len(ctx_pequeno), 4)

    def test_paridade_contrato_ncm_single_vs_many_em_produto_serializer(self):
        p_proprio = Produto.objects.create(
            familia=self.familia_com_ncm,
            descricao='PRODUTO NCM PROPRIO',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='PAR.001',
            unidade='PC',
            ncm=self.ncms_proprios[0].codigo,
        )
        p_herdado = Produto.objects.create(
            familia=self.familia_com_ncm,
            descricao='PRODUTO NCM HERDADO',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='PAR.002',
            unidade='PC',
            ncm='',
        )
        p_inline = Produto.objects.create(
            familia=self.familia_sem_ncm,
            descricao='PRODUTO NCM INLINE',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='PAR.003',
            unidade='PC',
            ncm='99887766',
        )
        p_vazio = Produto.objects.create(
            familia=self.familia_sem_ncm,
            descricao='PRODUTO SEM NCM',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='PAR.004',
            unidade='PC',
            ncm='',
        )

        qs = annotate_estoque_atual(
            annotate_ultimos_precos(
                Produto.objects.select_related(
                    'familia',
                    'familia__ncm_padrao',
                    'material_ref',
                    'rosca_conexao',
                    'schedule_ref',
                    'schedule_secundario_ref',
                    'polegada_principal_ref',
                    'polegada_secundaria_ref',
                    'dim_aba_polegada_ref',
                    'dim_espessura_polegada_ref',
                ).filter(pk__in=[p_proprio.pk, p_herdado.pk, p_inline.pk, p_vazio.pk])
            )
        )
        instancias = list(qs.order_by('codigo_completo'))

        # Serialização em lote (many=True) faz apenas 1 query em produtos_ncm
        with self.assertNumQueries(1):
            many_data = ProdutoSerializer(instancias, many=True).data

        single_data = [ProdutoSerializer(inst).data for inst in instancias]

        campos_ncm = ('ncm_efetivo', 'ncm_origem', 'origem_ncm', 'alertas')
        for item_many, item_single in zip(many_data, single_data, strict=True):
            for campo in campos_ncm:
                self.assertEqual(item_many[campo], item_single[campo], f'Divergência em {campo}')

        by_cod = {d['codigo_completo']: d for d in many_data}
        self.assertEqual(by_cod['PAR.001']['ncm_efetivo']['id'], self.ncms_proprios[0].id)
        self.assertEqual(by_cod['PAR.001']['ncm_origem'], 'produto')
        self.assertEqual(by_cod['PAR.002']['ncm_efetivo']['id'], self.ncm_fam.id)
        self.assertEqual(by_cod['PAR.002']['ncm_efetivo']['descricao'], self.ncm_fam.descricao)
        self.assertEqual(by_cod['PAR.002']['ncm_origem'], 'familia')
        self.assertEqual(by_cod['PAR.003']['ncm_efetivo'], {'id': None, 'codigo': '99887766', 'descricao': ''})
        self.assertEqual(by_cod['PAR.003']['ncm_origem'], 'produto')
        self.assertIsNone(by_cod['PAR.004']['ncm_efetivo'])
        self.assertEqual(by_cod['PAR.004']['ncm_origem'], 'nao_definido')

    def test_busca_produtos_sem_acento_limit_e_sem_resultado_nao_hidrata(self):
        self._criar_lote_produtos(1, 11)

        with CaptureQueriesContext(connection) as ctx_busca:
            resp = self.client.get('/api/produtos/', {'search': 'valvula inox 316l', 'limit': 5})
        self.assertEqual(resp.status_code, 200)
        rows = resp.json()
        self.assertIsInstance(rows, list)
        self.assertEqual(len(rows), 5)
        self.assertLessEqual(len(ctx_busca), 4)

        # Busca sem resultado retorna [] sem query de hidratação nem NCM
        with self.assertNumQueries(1):
            resp_vazio = self.client.get('/api/produtos/', {'search': 'TERMO_INEXISTENTE_999', 'limit': 10})
        self.assertEqual(resp_vazio.status_code, 200)
        self.assertEqual(resp_vazio.json(), [])

    def test_familias_listagem_elimina_n_mais_1_suporta_limit_paginacao_e_busca_sem_acento(self):
        rosca = RoscaConexao.objects.create(codigo='NPTF5', descricao='NPT Teste F5', ativo=True)
        sched = ScheduleEspessura.objects.create(codigo_schedule='40F5', codigo='40F5', descricao='SCH 40 F5', ativo=True)
        pol = Polegada.objects.create(codigo='91', codigo_oficial='1/2', descricao='1/2"', tipo_medida=Polegada.TipoMedida.NPS)

        def _criar_familias(inicio: int, fim: int):
            for i in range(inicio, fim):
                fam = FamiliaProduto.objects.create(
                    codigo_figura=f'FM{i:03d}',
                    descricao_base=f'VÁLVULA FAMILIA {i:03d}',
                    tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_ROSCA_SCHEDULE_POLEGADA,
                    tipo_dimensional=FamiliaProduto.TipoDimensional.NPS_SCHEDULE,
                    categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
                    ncm_padrao=self.ncm_fam,
                    material_base_ref=self.material,
                )
                FamiliaProdutoRoscaConexaoPermitida.objects.create(
                    familia=fam, rosca_conexao=rosca, padrao_da_familia=True, ativo=True,
                )
                FamiliaProdutoSchedulePermitido.objects.create(
                    familia=fam, schedule=sched, padrao_da_familia=True, ativo=True,
                )
                FamiliaProdutoPolegadaPermitida.objects.create(
                    familia=fam, polegada=pol, tipo=FamiliaProdutoPolegadaPermitida.TipoPolegada.AMBAS, ativo=True,
                )

        _criar_familias(1, 4)
        with CaptureQueriesContext(connection) as ctx_3:
            resp_3 = self.client.get('/api/familias-produto/')
        self.assertEqual(resp_3.status_code, 200)
        self.assertIsInstance(resp_3.json(), list)

        # Cria mais famílias com relacionamentos: o número de queries deve permanecer constante
        _criar_familias(4, 10)
        with self.assertNumQueries(len(ctx_3)):
            resp_9 = self.client.get('/api/familias-produto/')
        self.assertEqual(resp_9.status_code, 200)
        self.assertIsInstance(resp_9.json(), list)
        self.assertGreaterEqual(len(resp_9.json()), 9)

        # Verifica contrato dos relacionamentos pré-carregados
        item = next(f for f in resp_9.json() if f['codigo_figura'] == 'FM001')
        self.assertEqual(item['rosca_padrao_id'], rosca.id)
        self.assertEqual(item['schedule_padrao_id'], sched.id)
        self.assertEqual(len(item['polegadas_permitidas']), 1)

        # Suporte a limit (autocomplete)
        resp_lim = self.client.get('/api/familias-produto/', {'search': 'valvula familia', 'limit': 2})
        self.assertEqual(resp_lim.status_code, 200)
        self.assertIsInstance(resp_lim.json(), list)
        self.assertEqual(len(resp_lim.json()), 2)

        # Suporte a paginação controlada quando ?page= é informado
        resp_pag = self.client.get('/api/familias-produto/', {'page': 1, 'page_size': 20})
        self.assertEqual(resp_pag.status_code, 200)
        pag_body = resp_pag.json()
        self.assertIn('results', pag_body)
        self.assertIn('count', pag_body)
        self.assertEqual(pag_body['page'], 1)
        self.assertEqual(pag_body['page_size'], 20)

    def test_ncm_especifico_e_unidade_especifica_paridade_sem_ncm_lote_e_modos_manual_legado(self):
        # Produto legado com apenas ncm_especifico preenchido (ncm vazio)
        prod_legado_db = Produto.objects.create(
            familia=self.familia_sem_ncm,
            descricao='PRODUTO LEGADO NCM ESPECIFICO',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo='LEG.NCM.001',
            unidade='',
            ncm='',
            ncm_especifico=self.ncms_proprios[0].codigo,
            unidade_especifica='MT',
        )

        # Não deve constar em ?sem_ncm=1
        res_sem_ncm = self.client.get('/api/produtos/', {'sem_ncm': '1', 'limit': 50})
        self.assertEqual(res_sem_ncm.status_code, 200)
        ids_sem_ncm = {r['id'] for r in res_sem_ncm.json()}
        self.assertNotIn(prod_legado_db.id, ids_sem_ncm)

        # Paridade single vs many com 1 query em produtos_ncm (sem N+1)
        qs = annotate_estoque_atual(
            annotate_ultimos_precos(
                Produto.objects.select_related(
                    'familia',
                    'familia__ncm_padrao',
                    'material_ref',
                    'rosca_conexao',
                    'schedule_ref',
                    'schedule_secundario_ref',
                    'polegada_principal_ref',
                    'polegada_secundaria_ref',
                    'dim_aba_polegada_ref',
                    'dim_espessura_polegada_ref',
                ).filter(pk=prod_legado_db.pk)
            )
        )
        instancias = list(qs)
        with self.assertNumQueries(1):
            many_data = ProdutoSerializer(instancias, many=True).data
        single_data = ProdutoSerializer(instancias[0]).data
        self.assertEqual(many_data[0]['ncm_efetivo']['id'], self.ncms_proprios[0].id)
        self.assertEqual(many_data[0]['ncm_origem'], 'produto')
        self.assertEqual(many_data[0]['ncm_efetivo'], single_data['ncm_efetivo'])
        self.assertEqual(many_data[0]['unidade_efetiva'], 'MT')

        # Save via serializer em modo MANUAL sincroniza ncm_especifico -> ncm e unidade_especifica -> unidade
        ser_man = ProdutoSerializer(
            data={
                'modo_codigo': Produto.ModoCodigo.MANUAL,
                'codigo_completo': 'MAN.LEG.002',
                'descricao': 'PRODUTO MANUAL SYNC LEGADO',
                'ncm': '',
                'ncm_especifico': self.ncms_proprios[1].codigo,
                'unidade': '',
                'unidade_especifica': 'KG',
                'preco_custo': '0',
                'preco_venda': '0',
                'estoque_minimo': '0',
            },
        )
        self.assertTrue(ser_man.is_valid(), ser_man.errors)
        p_man = ser_man.save()
        self.assertEqual(p_man.ncm, self.ncms_proprios[1].codigo)
        self.assertEqual(p_man.unidade, 'KG')
