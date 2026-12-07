"""Testes automatizados da Etapa 1 — Módulo de Representação Comercial."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.representacao.models import (
    ContatoRepresentada,
    ContratoRepresentacao,
    ContratoRepresentacaoVersao,
    EmpresaRepresentada,
    FilialRepresentadaAutorizada,
    RegraComissaoFaixa,
)
from apps.representacao.services.contrato_service import (
    ContratoRepresentacaoError,
    ativar_versao_contrato,
    criar_contrato_representacao,
    criar_nova_versao_contrato,
    encerrar_versao_contrato,
    resolver_tomador_nfse_versao,
    resolver_versao_vigente,
)

User = get_user_model()

# CNPJs sinteticamente válidos apenas para massa de teste (sem vínculos com empresas reais)
CNPJ_EMPRESA = '11222333000181'
CNPJ_REP_A = '04252011000110'
CNPJ_REP_A_FILIAL = '04252011000209'
CNPJ_REP_B = '11444777000161'
CNPJ_CLIENTE_COMPRADOR = '40688134000161'
CNPJ_TOMADOR_CUSTOM = '19131243000197'


class RepresentacaoEtapa1DomainTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='gestor_rep', password='123', is_superuser=True)
        self.empresa = Empresa.objects.create(
            razao_social='Prestadora Teste LTDA',
            cnpj=CNPJ_EMPRESA,
            uf='SP',
        )
        self.cliente_comprador = Cliente.objects.create(
            razao_social='Comprador Mercadoria Final LTDA',
            cnpj=CNPJ_CLIENTE_COMPRADOR,
            uf='SP',
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='Representada Alfa Industrial LTDA',
            nome_fantasia='Alfa Industrial',
            cnpj='04.252.011/0001-10',
            inscricao_municipal='123456',
            cidade='São Paulo',
            codigo_municipio_ibge='3550308',
            uf='sp',
            email_fiscal='fiscal@alfa.example',
            criado_por=self.user,
            atualizado_por=self.user,
        )

    def test_normalizacao_e_unicidade_cnpj_representada_e_filial(self):
        self.assertEqual(self.representada.cnpj, CNPJ_REP_A)
        self.assertEqual(self.representada.uf, 'SP')

        filial = FilialRepresentadaAutorizada.objects.create(
            representada=self.representada,
            identificacao='Unidade Sul',
            razao_social='Representada Alfa Filial',
            cnpj='04.252.011/0002-09',
            uf='pr',
        )
        self.assertEqual(filial.cnpj, CNPJ_REP_A_FILIAL)
        self.assertEqual(filial.uf, 'PR')

        with self.assertRaises(Exception):
            EmpresaRepresentada.objects.create(
                razao_social='Duplicada LTDA',
                cnpj=CNPJ_REP_A,
            )

        with self.assertRaises(Exception):
            FilialRepresentadaAutorizada.objects.create(
                representada=self.representada,
                razao_social='Filial Duplicada',
                cnpj=CNPJ_REP_A_FILIAL,
            )

    def test_versionamento_imutabilidade_vigencia_e_tomador_nfse(self):
        contrato = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada.pk,
            titulo='Contrato Padrão Genérico',
            usuario=self.user,
        )
        self.assertTrue(contrato.numero.startswith('CTR-'))
        self.assertEqual(contrato.status, ContratoRepresentacao.Status.RASCUNHO)

        v1 = criar_nova_versao_contrato(
            contrato,
            vigencia_inicio=date(2026, 1, 1),
            dados_extras={
                'tomador_nfse_modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
                'tipo_fato_gerador': ContratoRepresentacaoVersao.TipoFatoGerador.FATURAMENTO,
                'base_calculo_comissao': ContratoRepresentacaoVersao.BaseCalculoComissao.VALOR_PRODUTOS,
                'aliquota_comissao_padrao': Decimal('5.0000'),
                'periodicidade_fechamento': ContratoRepresentacaoVersao.PeriodicidadeFechamento.MENSAL,
                'dia_corte_fechamento': 31,
                'tipo_regra_vencimento': ContratoRepresentacaoVersao.TipoRegraVencimento.DIAS_APOS_FECHAMENTO,
                'prazo_vencimento_dias': 15,
            },
            usuario=self.user,
        )
        RegraComissaoFaixa.objects.create(
            contrato_versao=v1,
            prioridade=10,
            descricao='Faixa desconto específico',
            desconto_min_percentual=Decimal('0'),
            desconto_max_percentual=Decimal('5'),
            cliente_especifico=self.cliente_comprador,
            aliquota_comissao=Decimal('6.5000'),
        )

        # Ativação de v1 torna contrato ATIVO e v1 imutável
        v1 = ativar_versao_contrato(v1, usuario=self.user)
        contrato.refresh_from_db()
        self.assertEqual(v1.status, ContratoRepresentacaoVersao.Status.VIGENTE)
        self.assertEqual(contrato.status, ContratoRepresentacao.Status.ATIVO)

        # Tomador NFS-e padrão = Empresa Representada (NUNCA o cliente comprador da mercadoria)
        tomador_v1 = resolver_tomador_nfse_versao(v1)
        self.assertEqual(tomador_v1['modo'], ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA)
        self.assertEqual(tomador_v1['cnpj'], CNPJ_REP_A)
        self.assertEqual(tomador_v1['razao_social'], self.representada.razao_social)
        self.assertNotEqual(tomador_v1['cnpj'], CNPJ_CLIENTE_COMPRADOR)

        # Tentativa de editar versão vigente diretamente falha (imutabilidade)
        v1.aliquota_comissao_padrao = Decimal('9.0000')
        with self.assertRaises(ValidationError):
            v1.save()
        v1.refresh_from_db()
        self.assertEqual(v1.aliquota_comissao_padrao, Decimal('5.0000'))

        # Tentativa de adicionar faixa em versão vigente falha
        with self.assertRaises(ValidationError):
            RegraComissaoFaixa.objects.create(
                contrato_versao=v1,
                prioridade=20,
                aliquota_comissao=Decimal('4.0000'),
            )

        # Criar v2 clonando v1, com tomador contratual customizado
        v2 = criar_nova_versao_contrato(
            contrato,
            vigencia_inicio=date(2026, 7, 1),
            clonar_de_versao=v1,
            dados_extras={
                'tomador_nfse_modo': ContratoRepresentacaoVersao.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO,
                'tomador_custom_razao_social': 'Holding Pagadora Contratual LTDA',
                'tomador_custom_cnpj': '19.131.243/0001-97',
                'tomador_custom_im': '998877',
                'tomador_custom_email_fiscal': 'nfse@holding.example',
                'aliquota_comissao_padrao': Decimal('4.5000'),
            },
            usuario=self.user,
        )
        self.assertEqual(v2.versao, 2)
        self.assertEqual(v2.faixas_comissao.count(), 1)

        # Sem flag de encerrar anterior, ativa bloqueia sobreposição com v1 aberta
        with self.assertRaises(ContratoRepresentacaoError):
            ativar_versao_contrato(v2, encerrar_anterior_automaticamente=False, usuario=self.user)

        # Com flag de encerrar anterior aberta, v1 fecha na véspera (30/06/2026) e vira SUBSTITUIDA
        v2 = ativar_versao_contrato(v2, encerrar_anterior_automaticamente=True, usuario=self.user)
        v1.refresh_from_db()
        self.assertEqual(v1.status, ContratoRepresentacaoVersao.Status.SUBSTITUIDA)
        self.assertEqual(v1.vigencia_fim, date(2026, 6, 30))
        self.assertEqual(v2.status, ContratoRepresentacaoVersao.Status.VIGENTE)

        # Tomador NFS-e de v2 resolve explicitamente o tomador customizado
        tomador_v2 = resolver_tomador_nfse_versao(v2)
        self.assertEqual(
            tomador_v2['modo'],
            ContratoRepresentacaoVersao.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO,
        )
        self.assertEqual(tomador_v2['cnpj'], CNPJ_TOMADOR_CUSTOM)
        self.assertEqual(tomador_v2['razao_social'], 'Holding Pagadora Contratual LTDA')

        # Resolução determinística por data
        self.assertEqual(
            resolver_versao_vigente(
                empresa_id=self.empresa.pk,
                representada_id=self.representada.pk,
                data_referencia=date(2026, 3, 15),
            ).pk,
            v1.pk,
        )
        self.assertEqual(
            resolver_versao_vigente(
                empresa_id=self.empresa.pk,
                representada_id=self.representada.pk,
                data_referencia=date(2026, 8, 10),
            ).pk,
            v2.pk,
        )

        # Sobreposição com v1 fechada é sempre bloqueada
        v3 = criar_nova_versao_contrato(
            contrato,
            vigencia_inicio=date(2026, 5, 1),
            vigencia_fim=date(2026, 6, 15),
            clonar_de_versao=v1,
            usuario=self.user,
        )
        with self.assertRaises(ContratoRepresentacaoError):
            ativar_versao_contrato(v3, encerrar_anterior_automaticamente=True, usuario=self.user)

        # Encerrar v2
        v2 = encerrar_versao_contrato(v2, data_encerramento=date(2026, 12, 31), usuario=self.user)
        self.assertEqual(v2.status, ContratoRepresentacaoVersao.Status.ENCERRADA)
        self.assertEqual(v2.vigencia_fim, date(2026, 12, 31))

    def test_ativacao_exige_completude_sem_valores_hardcoded(self):
        contrato = criar_contrato_representacao(
            empresa_id=self.empresa.pk,
            representada_id=self.representada.pk,
            titulo='Contrato Incompleto',
            usuario=self.user,
        )
        v1 = criar_nova_versao_contrato(
            contrato,
            vigencia_inicio=date(2026, 1, 1),
            usuario=self.user,
        )
        with self.assertRaises(ContratoRepresentacaoError) as ctx:
            ativar_versao_contrato(v1, usuario=self.user)
        self.assertIn('fato gerador', str(ctx.exception).lower())
        self.assertIn('base de cálculo', str(ctx.exception).lower())
        self.assertIn('alíquota', str(ctx.exception).lower())


class RepresentacaoEtapa1ApiPermissionAuditTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.empresa = Empresa.objects.create(
            razao_social='Nexus Prestadora Teste LTDA',
            cnpj=CNPJ_EMPRESA,
            uf='SP',
        )
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor Opcional LTDA',
            cnpj=CNPJ_REP_B,
        )
        self.user_sem_perm = User.objects.create_user(username='sem_perm', password='123')
        self.user_leitura = User.objects.create_user(username='leitor_rep', password='123')
        self.user_gestor = User.objects.create_user(username='gestor_rep_api', password='123')

        perm_view = Permission.objects.get(
            content_type__app_label='representacao',
            codename='view_empresarepresentada',
        )
        perm_gerenciar = Permission.objects.get(
            content_type__app_label='representacao',
            codename='gerenciar_contratos',
        )
        self.user_leitura.user_permissions.add(perm_view)
        self.user_gestor.user_permissions.add(perm_gerenciar)

    def test_enforcement_permissoes_403_leitura_e_escrita(self):
        # Sem permissão -> 403 em GET e POST
        self.client.force_authenticate(self.user_sem_perm)
        self.assertEqual(
            self.client.get('/api/representacao/representadas/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post('/api/representacao/representadas/', {}).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Somente leitura -> 200 em GET, 403 em POST
        self.client.force_authenticate(self.user_leitura)
        self.assertEqual(
            self.client.get('/api/representacao/representadas/').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(
                '/api/representacao/representadas/',
                {'razao_social': 'Teste', 'cnpj': CNPJ_REP_A},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Com gerenciar_contratos -> 201 em criação + auditoria gravada
        self.client.force_authenticate(self.user_gestor)
        resp = self.client.post(
            '/api/representacao/representadas/',
            {
                'razao_social': 'Representada API LTDA',
                'cnpj': '04.252.011/0001-10',
                'uf': 'SP',
                'fornecedor_vinculado': self.fornecedor.pk,
                'email_fiscal': 'fiscal@repapi.example',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        rep_id = resp.data['id']
        self.assertEqual(resp.data['cnpj'], CNPJ_REP_A)

        self.assertTrue(
            RegistroAuditoria.objects.filter(
                app_label='representacao',
                model_name='empresarepresentada',
                object_id=rep_id,
                operacao=RegistroAuditoria.Operacao.CREATE,
                ator=self.user_gestor,
            ).exists()
        )

        # Fluxo completo de contrato + versão + faixa + ativação + bloqueio PATCH pós-ativação via API
        resp_ctr = self.client.post(
            '/api/representacao/contratos/',
            {
                'empresa': self.empresa.pk,
                'representada': rep_id,
                'titulo': 'Contrato API Comercial',
            },
            format='json',
        )
        self.assertEqual(resp_ctr.status_code, status.HTTP_201_CREATED, resp_ctr.data)
        ctr_id = resp_ctr.data['id']

        resp_v1 = self.client.post(
            f'/api/representacao/contratos/{ctr_id}/nova-versao/',
            {
                'vigencia_inicio': '2026-01-01',
                'tomador_nfse_modo': 'REPRESENTADA',
                'tipo_fato_gerador': 'FATURAMENTO',
                'base_calculo_comissao': 'VALOR_PRODUTOS',
                'aliquota_comissao_padrao': '3.7500',
            },
            format='json',
        )
        self.assertEqual(resp_v1.status_code, status.HTTP_201_CREATED, resp_v1.data)
        v1_id = resp_v1.data['id']

        resp_fx = self.client.post(
            '/api/representacao/faixas-comissao/',
            {
                'contrato_versao': v1_id,
                'prioridade': 1,
                'descricao': 'Faixa especial',
                'aliquota_comissao': '4.2500',
            },
            format='json',
        )
        self.assertEqual(resp_fx.status_code, status.HTTP_201_CREATED, resp_fx.data)

        resp_ativ = self.client.post(
            f'/api/representacao/contrato-versoes/{v1_id}/ativar/',
            {},
            format='json',
        )
        self.assertEqual(resp_ativ.status_code, status.HTTP_200_OK, resp_ativ.data)
        self.assertEqual(resp_ativ.data['status'], 'VIGENTE')
        self.assertEqual(resp_ativ.data['tomador_nfse_resolvido']['cnpj'], CNPJ_REP_A)

        # PATCH em versão vigente deve retornar 400
        resp_patch = self.client.patch(
            f'/api/representacao/contrato-versoes/{v1_id}/',
            {'aliquota_comissao_padrao': '9.9900'},
            format='json',
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_400_BAD_REQUEST)

        # Endpoint /contratos/vigente/ resolve a versão ativa
        resp_vig = self.client.get(
            f'/api/representacao/contratos/vigente/?empresa={self.empresa.pk}&representada={rep_id}&data=2026-04-01'
        )
        self.assertEqual(resp_vig.status_code, status.HTTP_200_OK, resp_vig.data)
        self.assertEqual(resp_vig.data['id'], v1_id)

        # Endpoint de auditoria aceita o novo escopo representacao.*
        user_admin = User.objects.create_user(username='admin_aud', password='123', is_superuser=True)
        self.client.force_authenticate(user_admin)
        resp_aud = self.client.get(
            f'/api/auditoria/objetos/representacao/contratorepresentacaoversao/{v1_id}/'
        )
        self.assertEqual(resp_aud.status_code, status.HTTP_200_OK, resp_aud.data)
        self.assertGreaterEqual(resp_aud.data['count'], 2)

        # Contato e Filial via API
        self.client.force_authenticate(self.user_gestor)
        resp_contato = self.client.post(
            '/api/representacao/contatos/',
            {
                'representada': rep_id,
                'tipo': ContatoRepresentada.Tipo.FISCAL,
                'nome': 'Responsável Fiscal',
                'email': 'fiscal2@repapi.example',
                'recebe_nfse': True,
            },
            format='json',
        )
        self.assertEqual(resp_contato.status_code, status.HTTP_201_CREATED, resp_contato.data)

    def test_criacao_representada_herda_dados_do_fornecedor_vinculado(self):
        self.fornecedor.nome_fantasia = 'Fornecedor Fantasia ERP'
        self.fornecedor.cidade = 'Sorocaba'
        self.fornecedor.uf = 'SP'
        self.fornecedor.email = 'comercial@fornecedor.example'
        self.fornecedor.email_nf = 'fiscal@fornecedor.example'
        self.fornecedor.save()

        self.client.force_authenticate(self.user_gestor)
        resp = self.client.post(
            '/api/representacao/representadas/',
            {'fornecedor_vinculado': self.fornecedor.pk},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertEqual(resp.data['fornecedor_vinculado'], self.fornecedor.pk)
        self.assertEqual(resp.data['razao_social'], self.fornecedor.razao_social)
        self.assertEqual(resp.data['cnpj'], self.fornecedor.cnpj)
        self.assertEqual(resp.data['cidade'], 'Sorocaba')
        self.assertEqual(resp.data['email_fiscal'], 'fiscal@fornecedor.example')
