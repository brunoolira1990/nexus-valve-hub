"""Vínculo fornecedor -> EmpresaRepresentada (campo Empresa do contrato).

Regressão de 23/12/2026: na tela de novo contrato de representação, o campo
de empresa representada só buscava ``EmpresaRepresentada`` (tabela vazia) e os
fornecedores já cadastrados nunca apareciam. A action
``POST /api/representacao/representadas/vincular-fornecedor/`` cria/reaproveita
a representada a partir do fornecedor, de forma idempotente.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Fornecedor
from apps.representacao.models import EmpresaRepresentada

User = get_user_model()

URL = '/api/representacao/representadas/vincular-fornecedor/'


class VincularFornecedorRepresentadaTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser('admin_vinc', 'a@vinc.com', 'x')
        self.fornecedor = Fornecedor.objects.create(
            razao_social='FV Sistemas Hidraulicos LTDA',
            nome_fantasia='FV Sistemas',
            cnpj='60701190000104',
            ie='123456789012',
            inscricao_municipal='98765',
            cnae='4663000',
            regime_tributario='Lucro Presumido',
            logradouro='Rua das Valvulas',
            numero='100',
            complemento='Galpao 2',
            bairro='Industrial',
            cidade='Sao Paulo',
            uf='SP',
            cep='08215330',
            telefone='(11) 4240-0000',
            email='comercial@fv.example.com',
            contato_responsavel='Maria Comercial',
            ativo=True,
        )

    def test_vincular_cria_representada_copiando_campos_do_fornecedor(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post(URL, {'fornecedor_id': self.fornecedor.id}, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        dados = resp.json()
        self.assertEqual(dados['razao_social'], 'FV Sistemas Hidraulicos LTDA')
        self.assertEqual(dados['nome_fantasia'], 'FV Sistemas')
        self.assertEqual(dados['cnpj'], '60701190000104')
        self.assertEqual(dados['fornecedor_vinculado'], self.fornecedor.id)
        self.assertEqual(dados['email_comercial'], 'comercial@fv.example.com')

        rep = EmpresaRepresentada.objects.get(pk=dados['id'])
        self.assertEqual(rep.ie, '123456789012')
        self.assertEqual(rep.inscricao_municipal, '98765')
        self.assertEqual(rep.cnae, '4663000')
        self.assertEqual(rep.regime_tributario, 'Lucro Presumido')
        self.assertEqual(rep.logradouro, 'Rua das Valvulas')
        self.assertEqual(rep.numero, '100')
        self.assertEqual(rep.complemento, 'Galpao 2')
        self.assertEqual(rep.bairro, 'Industrial')
        self.assertEqual(rep.cidade, 'Sao Paulo')
        self.assertEqual(rep.uf, 'SP')
        self.assertEqual(rep.cep, '08215330')
        self.assertEqual(rep.telefone, '(11) 4240-0000')
        self.assertEqual(rep.contato_responsavel, 'Maria Comercial')
        self.assertTrue(rep.ativo)
        self.assertEqual(rep.criado_por_id, self.admin.id)
        self.assertEqual(rep.atualizado_por_id, self.admin.id)

    def test_vincular_e_idempotente_sem_duplicar(self):
        self.client.force_authenticate(self.admin)
        primeira = self.client.post(URL, {'fornecedor_id': self.fornecedor.id}, format='json')
        self.assertEqual(primeira.status_code, 201, primeira.content)
        segunda = self.client.post(URL, {'fornecedor_id': self.fornecedor.id}, format='json')
        self.assertEqual(segunda.status_code, 200, segunda.content)
        self.assertEqual(segunda.json()['id'], primeira.json()['id'])
        self.assertEqual(EmpresaRepresentada.objects.count(), 1)

    def test_vincular_reaproveita_representada_existente_pelo_cnpj(self):
        existente = EmpresaRepresentada.objects.create(
            razao_social='FV Sistemas Hidraulicos LTDA',
            cnpj='60701190000104',
            uf='SP',
        )
        self.client.force_authenticate(self.admin)
        resp = self.client.post(URL, {'fornecedor_id': self.fornecedor.id}, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['id'], existente.id)
        existente.refresh_from_db()
        self.assertEqual(existente.fornecedor_vinculado_id, self.fornecedor.id)
        # Campo vazio da representada é completado a partir do fornecedor.
        self.assertEqual(existente.cidade, 'Sao Paulo')
        self.assertEqual(EmpresaRepresentada.objects.count(), 1)

    def test_vincular_fornecedor_inexistente_retorna_404(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post(URL, {'fornecedor_id': 999999}, format='json')
        self.assertEqual(resp.status_code, 404, resp.content)

    def test_vincular_sem_fornecedor_id_retorna_400(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post(URL, {}, format='json')
        self.assertEqual(resp.status_code, 400, resp.content)

    def test_vincular_fornecedor_inativo_retorna_400(self):
        self.fornecedor.ativo = False
        self.fornecedor.save(update_fields=['ativo'])
        self.client.force_authenticate(self.admin)
        resp = self.client.post(URL, {'fornecedor_id': self.fornecedor.id}, format='json')
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertEqual(EmpresaRepresentada.objects.count(), 0)

    def test_vincular_exige_permissao_gerenciar_contratos(self):
        operador = User.objects.create_user(username='oper_vinc', password='x')
        operador.user_permissions.add(
            Permission.objects.get(
                content_type__app_label='representacao', codename='view_empresarepresentada'
            )
        )
        self.client.force_authenticate(operador)
        resp = self.client.post(URL, {'fornecedor_id': self.fornecedor.id}, format='json')
        self.assertEqual(resp.status_code, 403, resp.content)
        self.assertEqual(EmpresaRepresentada.objects.count(), 0)
