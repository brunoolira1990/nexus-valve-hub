"""Onda 2, Módulo 6 — NFS-e Representação: escopo de empresa, RBAC,
resumo por competência/empresa e vínculo opcional com vendedor (M4).

A NFS-e de comissão em si (rascunho -> RPS/DPS -> registro da emissão
externa manual -> cancelamento/substituição) já existia na Etapa 5;
este módulo a integra ao Multiempresa (M1) e ao RBAC (M2) sem
duplicar o fluxo e sem emitir nota real (MANUAL_EXTERNO continua).
"""

from __future__ import annotations

import itertools
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.comercial.models import Vendedor
from apps.core.models import UsuarioEmpresaAcesso
from apps.representacao.models import (
    ConfiguracaoNfseEmpresa,
    EmpresaRepresentada,
    FechamentoComissao,
    NfseComissao,
    ParametroTributarioRepresentacao,
)

User = get_user_model()
_seq = itertools.count(1)


class NfseRepresentacaoOnda2Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser('admin_m6', 'a@m6.com', 'x')

        def _perm(code):
            return Permission.objects.get(
                content_type__app_label='representacao', codename=code
            )

        self.perms = [_perm('gerenciar_nfse'), _perm('parametrizar_tributos'),
                      _perm('view_empresarepresentada')]

        self.emp = Empresa.objects.create(
            razao_social='Vex Steel Representacao LTDA', cnpj='11222333000181', uf='SP'
        )
        self.emp2 = Empresa.objects.create(
            razao_social='Outra Prestadora LTDA', cnpj='04252011000110', uf='RJ'
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='FV Sistemas Hidraulicos LTDA', cnpj='60701190000104', uf='SP'
        )
        self.vendedor = Vendedor.objects.create(
            nome='Vendedor Externo M6', tipo=Vendedor.Tipo.EXTERNO,
            comissao_percentual=Decimal('5.00'), empresa=self.emp,
        )
        self.vendedor_outra = Vendedor.objects.create(
            nome='Vendedor Outra Empresa', tipo=Vendedor.Tipo.INTERNO, empresa=self.emp2,
        )

        self.nfse_emp = self._nfse(self.emp, competencia=date(2026, 8, 31),
                                   valor='1000.00', status=NfseComissao.Status.AUTORIZADA)
        self.nfse_emp_rasc = self._nfse(self.emp, competencia=date(2026, 8, 31),
                                        valor='500.00', status=NfseComissao.Status.RASCUNHO)
        self.nfse_emp2 = self._nfse(self.emp2, competencia=date(2026, 8, 31),
                                    valor='2000.00', status=NfseComissao.Status.AUTORIZADA)
        self.nfse_set = self._nfse(self.emp, competencia=date(2026, 9, 30),
                                   valor='700.00', status=NfseComissao.Status.CANCELADA)

        self.operador = self._usuario('operador_m6', papel='operador',
                                      modulos=['representacao'])
        self.sem_modulo = self._usuario('sem_modulo_m6', papel='operador',
                                        modulos=['comercial'])
        self.visualizador = self._usuario('visualizador_m6', papel='visualizador',
                                          modulos=['representacao'])
        self.legado = User.objects.create_user(username='legado_m6', password='x')
        self.legado.user_permissions.add(*self.perms)

    # -- fixtures -----------------------------------------------------
    def _usuario(self, username, *, papel, modulos):
        user = User.objects.create_user(username=username, password='x')
        user.user_permissions.add(*self.perms)
        UsuarioEmpresaAcesso.objects.create(
            usuario=user, empresa=self.emp, papel=papel, modulos=modulos, ativo=True
        )
        return user

    def _fechamento(self, empresa, *, valor='1000.00', competencia_fim=date(2026, 8, 31)):
        n = next(_seq)
        return FechamentoComissao.objects.create(
            numero=f'FC-M6-{n:04d}', empresa=empresa, representada=self.representada,
            competencia_inicio=date(competencia_fim.year, competencia_fim.month, 1),
            competencia_fim=competencia_fim,
            valor_liquido_comissao=Decimal(valor),
            status=FechamentoComissao.Status.FECHADO,
        )

    def _nfse(self, empresa, *, competencia, valor, status):
        fech = self._fechamento(empresa, valor=valor, competencia_fim=competencia)
        bruto = Decimal(valor)
        iss = (bruto * Decimal('0.02')).quantize(Decimal('0.01'))
        ret = (bruto * Decimal('0.015')).quantize(Decimal('0.01'))
        return NfseComissao.objects.create(
            empresa=empresa, representada=self.representada, fechamento=fech,
            competencia=competencia,
            tomador_razao_social=self.representada.razao_social,
            tomador_cnpj=self.representada.cnpj,
            discriminacao_servicos='Representação comercial (teste M6).',
            valor_servicos=bruto, base_calculo_iss=bruto,
            aliquota_iss=Decimal('2.0000'), valor_iss=iss,
            total_retencoes=ret, valor_liquido_nfse=bruto - ret,
            status=status,
        )

    def _ids(self, resp):
        dados = resp.json()
        resultados = dados.get('results', dados) if isinstance(dados, dict) else dados
        return sorted(r['id'] for r in resultados)

    # -- escopo de empresa (M1) ---------------------------------------
    def test_escopo_header_query_e_todas_para_admin(self):
        self.client.force_authenticate(self.admin)
        esperado_emp = sorted([self.nfse_emp.id, self.nfse_emp_rasc.id, self.nfse_set.id])
        resp = self.client.get('/api/representacao/nfse/',
                               HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(self._ids(resp), esperado_emp)

        resp = self.client.get('/api/representacao/nfse/', {'empresa': self.emp2.id})
        self.assertEqual(self._ids(resp), [self.nfse_emp2.id])

        resp = self.client.get('/api/representacao/nfse/', {'empresa': 'todas'})
        self.assertEqual(len(self._ids(resp)), 4)

        # Sem contexto, admin/legado mantém o fail-safe do M1 (tudo).
        resp = self.client.get('/api/representacao/nfse/')
        self.assertEqual(len(self._ids(resp)), 4)

    def test_restrito_so_ve_empresa_do_vinculo(self):
        self.client.force_authenticate(self.operador)
        resp = self.client.get('/api/representacao/nfse/', {'empresa': 'todas'})
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertNotIn(self.nfse_emp2.id, self._ids(resp))
        self.assertEqual(len(self._ids(resp)), 3)

        # Pedir empresa sem vínculo: 403 (header e query).
        resp = self.client.get('/api/representacao/nfse/', {'empresa': self.emp2.id})
        self.assertEqual(resp.status_code, 403)
        resp = self.client.get('/api/representacao/nfse/',
                               HTTP_X_EMPRESA_ID=str(self.emp2.id))
        self.assertEqual(resp.status_code, 403)

        # Detalhe de NFS-e de outra empresa: fora do escopo (404).
        resp = self.client.get(f'/api/representacao/nfse/{self.nfse_emp2.id}/')
        self.assertEqual(resp.status_code, 404)

    def test_legado_sem_vinculo_mantem_acesso_total(self):
        self.client.force_authenticate(self.legado)
        resp = self.client.get('/api/representacao/nfse/')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(len(self._ids(resp)), 4)

    def test_config_e_parametros_tambem_escopados(self):
        ConfiguracaoNfseEmpresa.objects.create(empresa=self.emp)
        ConfiguracaoNfseEmpresa.objects.create(empresa=self.emp2)
        for empresa in (self.emp, self.emp2):
            ParametroTributarioRepresentacao.objects.create(
                empresa=empresa, descricao=f'Param {empresa.pk}',
                vigencia_inicio=date(2026, 1, 1),
            )
        self.client.force_authenticate(self.operador)
        resp = self.client.get('/api/representacao/nfse-configuracao/')
        self.assertEqual([r['empresa'] for r in (resp.json().get('results', resp.json()) if isinstance(resp.json(), dict) else resp.json())],
                         [self.emp.id])
        resp = self.client.get('/api/representacao/parametros-tributarios/')
        self.assertEqual([r['empresa'] for r in (resp.json().get('results', resp.json()) if isinstance(resp.json(), dict) else resp.json())],
                         [self.emp.id])
        resp = self.client.get('/api/representacao/nfse-configuracao/',
                               {'empresa': self.emp2.id})
        self.assertEqual(resp.status_code, 403)

    # -- RBAC módulo/papel (M2) ----------------------------------------
    def test_sem_modulo_representacao_recebe_403(self):
        self.client.force_authenticate(self.sem_modulo)
        resp = self.client.get('/api/representacao/nfse/')
        self.assertEqual(resp.status_code, 403)
        resp = self.client.get('/api/representacao/nfse/resumo/')
        self.assertEqual(resp.status_code, 403)

    def test_visualizador_le_mas_nao_escreve(self):
        self.client.force_authenticate(self.visualizador)
        resp = self.client.get('/api/representacao/nfse/')
        self.assertEqual(resp.status_code, 200, resp.content)
        fech = self._fechamento(self.emp)
        resp = self.client.post('/api/representacao/nfse/',
                                {'fechamento': fech.id}, format='json')
        self.assertEqual(resp.status_code, 403)
        resp = self.client.patch(
            f'/api/representacao/nfse/{self.nfse_emp_rasc.id}/',
            {'observacoes': 'tentativa'}, format='json')
        self.assertEqual(resp.status_code, 403)

    # -- resumo por competência/empresa --------------------------------
    def test_resumo_por_competencia_e_empresa(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get('/api/representacao/nfse/resumo/',
                               {'competencia': '2026-08'})
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['competencia'], '2026-08')
        self.assertEqual(dados['totais']['total'], 3)
        self.assertEqual(Decimal(dados['totais']['valor_servicos']), Decimal('3500.00'))
        self.assertEqual(Decimal(dados['totais']['valor_iss']), Decimal('70.00'))
        self.assertEqual(dados['autorizadas'], 2)
        self.assertEqual(dados['pendentes_emissao'], 1)
        linhas = {(l['competencia'], l['empresa']): l
                  for l in dados['por_empresa_competencia']}
        self.assertEqual(linhas[('2026-08', self.emp.id)]['total'], 2)
        self.assertEqual(
            Decimal(linhas[('2026-08', self.emp.id)]['valor_servicos']),
            Decimal('1500.00'))
        self.assertEqual(linhas[('2026-08', self.emp2.id)]['total'], 1)

        # Escopo de empresa recorta o resumo.
        resp = self.client.get('/api/representacao/nfse/resumo/',
                               {'competencia': '2026-08'},
                               HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.json()['totais']['total'], 2)

        # Competência inválida: 400.
        resp = self.client.get('/api/representacao/nfse/resumo/',
                               {'competencia': '08/2026'})
        self.assertEqual(resp.status_code, 400)

    def test_resumo_restrito_nao_vaza_outra_empresa(self):
        self.client.force_authenticate(self.operador)
        resp = self.client.get('/api/representacao/nfse/resumo/',
                               {'competencia': '2026-08', 'empresa': 'todas'})
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['totais']['total'], 2)
        self.assertEqual(
            [l['empresa'] for l in dados['por_empresa_competencia']], [self.emp.id])

    # -- vínculo com vendedor (M4) --------------------------------------
    def test_preparar_com_vendedor_e_filtro(self):
        self.client.force_authenticate(self.admin)
        fech = self._fechamento(self.emp, valor='800.00')
        resp = self.client.post(
            '/api/representacao/nfse/',
            {'fechamento': fech.id, 'vendedor': self.vendedor.id}, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        dados = resp.json()
        self.assertEqual(dados['empresa'], self.emp.id)
        self.assertEqual(dados['vendedor'], self.vendedor.id)
        self.assertEqual(dados['vendedor_nome'], 'Vendedor Externo M6')
        self.assertEqual(dados['status'], 'RASCUNHO')

        resp = self.client.get('/api/representacao/nfse/',
                               {'vendedor': self.vendedor.id})
        self.assertEqual(self._ids(resp), [dados['id']])
        resp = self.client.get('/api/representacao/nfse/resumo/',
                               {'vendedor': self.vendedor.id})
        self.assertEqual(resp.json()['totais']['total'], 1)

    def test_preparar_vendedor_de_outra_empresa_ou_inexistente(self):
        self.client.force_authenticate(self.admin)
        fech = self._fechamento(self.emp)
        resp = self.client.post(
            '/api/representacao/nfse/',
            {'fechamento': fech.id, 'vendedor': self.vendedor_outra.id},
            format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            '/api/representacao/nfse/',
            {'fechamento': fech.id, 'vendedor': 999999}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(NfseComissao.objects.filter(fechamento=fech).exists())

    def test_editar_vendedor_vincula_e_limpa(self):
        self.client.force_authenticate(self.admin)
        url = f'/api/representacao/nfse/{self.nfse_emp_rasc.id}/'
        resp = self.client.patch(url, {'vendedor': self.vendedor.id}, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['vendedor'], self.vendedor.id)
        resp = self.client.patch(url, {'vendedor': None}, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertIsNone(resp.json()['vendedor'])

    # -- guardas de empresa na escrita ----------------------------------
    def test_preparar_fechamento_de_outra_empresa(self):
        fech_outra = self._fechamento(self.emp2)
        # Restrito sem vínculo com a empresa do fechamento: 403.
        self.client.force_authenticate(self.operador)
        resp = self.client.post('/api/representacao/nfse/',
                                {'fechamento': fech_outra.id}, format='json')
        self.assertEqual(resp.status_code, 403)
        # Admin operando no escopo da emp, fechamento da emp2: 400.
        self.client.force_authenticate(self.admin)
        resp = self.client.post('/api/representacao/nfse/',
                                {'fechamento': fech_outra.id}, format='json',
                                HTTP_X_EMPRESA_ID=str(self.emp.id))
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(NfseComissao.objects.filter(fechamento=fech_outra).exists())

    def test_filtro_competencia_na_lista(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get('/api/representacao/nfse/', {'competencia': '2026-09'})
        self.assertEqual(self._ids(resp), [self.nfse_set.id])
        resp = self.client.get('/api/representacao/nfse/', {'competencia': 'setembro'})
        self.assertEqual(resp.status_code, 400)
