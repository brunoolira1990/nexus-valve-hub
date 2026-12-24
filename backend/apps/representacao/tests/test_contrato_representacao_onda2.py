"""Onda 2, Módulo 6 — contrato de representação em padrão profissional.

Cadastro completo (objeto, território, exclusividade, assinatura,
renovação, rescisão), anexo do documento assinado, escopo de empresa
(M1), RBAC (M2), resumo com indicadores e rastreabilidade
contrato <-> fechamento/comissão <-> NFS-e.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa, Estado, Pais
from apps.core.models import UsuarioEmpresaAcesso
from apps.representacao.models import (
    ContratoRepresentacao,
    EmpresaRepresentada,
    FechamentoComissao,
)
from apps.representacao.services.contrato_service import (
    ativar_versao_contrato,
    criar_contrato_representacao,
    criar_nova_versao_contrato,
)

User = get_user_model()


class ContratoRepresentacaoOnda2Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser('admin_ctr_m6', 'a@m6.com', 'x')

        def _perm(code):
            return Permission.objects.get(
                content_type__app_label='representacao', codename=code
            )

        self.perms = [
            _perm('gerenciar_contratos'), _perm('gerenciar_nfse'),
            _perm('view_empresarepresentada'),
        ]
        self.emp = Empresa.objects.create(
            razao_social='Vex Steel Representacao LTDA', cnpj='11222333000181', uf='SP'
        )
        self.emp2 = Empresa.objects.create(
            razao_social='Outra Prestadora LTDA', cnpj='04252011000110', uf='RJ'
        )
        self.representada = EmpresaRepresentada.objects.create(
            razao_social='FV Sistemas Hidraulicos LTDA', cnpj='60701190000104', uf='SP'
        )
        self.contrato = criar_contrato_representacao(
            empresa_id=self.emp.pk,
            representada_id=self.representada.pk,
            titulo='Representação FV Sistemas',
            objeto='Válvulas e conexões hidráulicas (linhas industriais).',
            territorio='Grande São Paulo e interior paulista',
            ufs_atendidas=['sp', 'SP'],
            exclusividade=True,
            data_assinatura=date(2026, 12, 8),
            renovacao_automatica=True,
            renovacao_prazo_meses=12,
            aviso_previo_rescisao_dias=30,
            condicoes_rescisao='Rescisão sem justa causa com aviso de 30 dias.',
            foro='São Paulo/SP',
            usuario=self.admin,
        )
        self.versao = criar_nova_versao_contrato(
            self.contrato,
            vigencia_inicio=date(2026, 12, 8),
            vigencia_fim=date(2027, 12, 7),
            dados_extras={
                'tipo_fato_gerador': 'FATURAMENTO',
                'base_calculo_comissao': 'VALOR_PRODUTOS',
                'aliquota_comissao_padrao': Decimal('5.0000'),
                'periodicidade_fechamento': 'MENSAL',
                'tipo_regra_vencimento': 'DIA_FIXO_MES_SEGUINTE',
                'dia_fixo_pagamento': 10,
            },
            usuario=self.admin,
        )
        ativar_versao_contrato(self.versao, usuario=self.admin)
        self.contrato.refresh_from_db()

        self.contrato_outra = criar_contrato_representacao(
            empresa_id=self.emp2.pk,
            representada_id=self.representada.pk,
            titulo='Contrato outra empresa',
            usuario=self.admin,
        )

        self.operador = self._usuario('operador_ctr_m6', 'operador', ['representacao'])
        self.sem_modulo = self._usuario('sem_mod_ctr_m6', 'operador', ['comercial'])
        self.visualizador = self._usuario('vis_ctr_m6', 'visualizador', ['representacao'])

    def _usuario(self, username, papel, modulos):
        user = User.objects.create_user(username=username, password='x')
        user.user_permissions.add(*self.perms)
        UsuarioEmpresaAcesso.objects.create(
            usuario=user, empresa=self.emp, papel=papel, modulos=modulos, ativo=True
        )
        return user

    def test_cadastro_completo_e_versao_vigente_no_detalhe(self):
        self.assertEqual(self.contrato.ufs_atendidas, ['SP'])  # normalizado/dedup
        self.assertEqual(self.contrato.status, ContratoRepresentacao.Status.ATIVO)
        self.client.force_authenticate(self.admin)
        resp = self.client.get(f'/api/representacao/contratos/{self.contrato.id}/')
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertTrue(dados['exclusividade'])
        self.assertEqual(dados['territorio'], 'Grande São Paulo e interior paulista')
        self.assertEqual(dados['aviso_previo_rescisao_dias'], 30)
        self.assertEqual(dados['versao_vigente']['aliquota_comissao_padrao'], '5.0000')
        self.assertEqual(dados['versao_vigente']['dia_fixo_pagamento'], 10)
        self.assertEqual(dados['anexos'], [])

    def test_criar_contrato_pela_api_com_campos_profissionais(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post('/api/representacao/contratos/', {
            'empresa': self.emp.id,
            'representada': self.representada.id,
            'titulo': 'Novo contrato profissional',
            'objeto': 'Conexões industriais',
            'territorio': 'Sul do Brasil',
            'ufs_atendidas': ['PR', 'SC', 'RS'],
            'exclusividade': False,
            'renovacao_automatica': True,
            'renovacao_prazo_meses': 24,
            'aviso_previo_rescisao_dias': 60,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['ufs_atendidas'], ['PR', 'SC', 'RS'])

        # Renovação automática sem prazo e UF inválida são recusadas.
        resp = self.client.post('/api/representacao/contratos/', {
            'empresa': self.emp.id, 'representada': self.representada.id,
            'titulo': 'Inválido', 'renovacao_automatica': True,
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post('/api/representacao/contratos/', {
            'empresa': self.emp.id, 'representada': self.representada.id,
            'titulo': 'Inválido 2', 'ufs_atendidas': ['SPO'],
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_anexo_contrato_assinado_upload_download_e_validacao(self):
        self.client.force_authenticate(self.admin)
        url = f'/api/representacao/contratos/{self.contrato.id}/anexos/'
        arquivo = SimpleUploadedFile(
            'contrato-assinado.pdf', b'%PDF-1.4 fake', content_type='application/pdf'
        )
        resp = self.client.post(url, {
            'tipo': 'CONTRATO_ASSINADO', 'descricao': 'Assinado em 08/12/2026',
            'arquivo': arquivo,
        }, format='multipart')
        self.assertEqual(resp.status_code, 201, resp.content)
        anexo = resp.json()
        self.assertEqual(anexo['nome_original'], 'contrato-assinado.pdf')
        self.assertTrue(anexo['arquivo_url'].endswith(f"/anexos/{anexo['id']}/arquivo/"))

        download = self.client.get(anexo['arquivo_url'])
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, b'%PDF-1.4 fake')

        invalido = SimpleUploadedFile('contrato.exe', b'MZ')
        resp = self.client.post(url, {'arquivo': invalido}, format='multipart')
        self.assertEqual(resp.status_code, 400)

        resp = self.client.get(url)
        self.assertEqual(len(resp.json()), 1)

    def test_escopo_empresa_e_rbac(self):
        self.client.force_authenticate(self.operador)
        resp = self.client.get('/api/representacao/contratos/', {'empresa': 'todas'})
        self.assertEqual(resp.status_code, 200, resp.content)
        ids = [r['id'] for r in (resp.json().get('results', resp.json()) if isinstance(resp.json(), dict) else resp.json())]
        self.assertIn(self.contrato.id, ids)
        self.assertNotIn(self.contrato_outra.id, ids)

        resp = self.client.get('/api/representacao/contratos/',
                               {'empresa': self.emp2.id})
        self.assertEqual(resp.status_code, 403)
        resp = self.client.get(
            f'/api/representacao/contratos/{self.contrato_outra.id}/')
        self.assertEqual(resp.status_code, 404)
        # Versões também escopadas pelo contrato.
        resp = self.client.get('/api/representacao/contrato-versoes/')
        self.assertEqual(resp.status_code, 200, resp.content)
        versoes = (resp.json().get('results', resp.json()) if isinstance(resp.json(), dict) else resp.json())
        self.assertTrue(all(v['contrato'] == self.contrato.id for v in versoes))

        self.client.force_authenticate(self.sem_modulo)
        self.assertEqual(
            self.client.get('/api/representacao/contratos/').status_code, 403)

        self.client.force_authenticate(self.visualizador)
        self.assertEqual(
            self.client.get('/api/representacao/contratos/').status_code, 200)
        resp = self.client.patch(
            f'/api/representacao/contratos/{self.contrato.id}/',
            {'titulo': 'Tentativa'}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_resumo_indicadores(self):
        hoje = timezone.localdate()
        FechamentoComissao.objects.create(
            numero='FC-CTR-M6-0001', empresa=self.emp,
            representada=self.representada, contrato_versao=self.versao,
            competencia_inicio=hoje.replace(day=1), competencia_fim=hoje,
            valor_liquido_comissao=Decimal('1234.56'),
            status=FechamentoComissao.Status.FECHADO,
        )
        self.client.force_authenticate(self.operador)
        resp = self.client.get('/api/representacao/contratos/resumo/')
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual(dados['contratos_vigentes'], 1)
        self.assertEqual(dados['exclusivos'], 1)
        self.assertEqual(Decimal(dados['comissao_mes']), Decimal('1234.56'))
        self.assertIn(10, dados['dias_pagamento'])
        self.assertIsNotNone(dados['proximo_pagamento'])
        proximo = date.fromisoformat(dados['proximo_pagamento'])
        self.assertGreaterEqual(proximo, hoje)
        self.assertEqual(proximo.day, 10)

    def test_vinculos_contrato_fechamento_nfse(self):
        fech = FechamentoComissao.objects.create(
            numero='FC-CTR-M6-0002', empresa=self.emp,
            representada=self.representada, contrato_versao=self.versao,
            competencia_inicio=date(2026, 12, 1), competencia_fim=date(2026, 12, 31),
            valor_liquido_comissao=Decimal('500.00'),
            status=FechamentoComissao.Status.FECHADO,
        )
        self.client.force_authenticate(self.admin)
        # A NFS-e nasce do fechamento do contrato e herda o vínculo.
        resp = self.client.post('/api/representacao/nfse/',
                                {'fechamento': fech.id}, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['contrato'], self.contrato.id)
        self.assertEqual(resp.json()['contrato_numero'], self.contrato.numero)

        resp = self.client.get('/api/representacao/nfse/',
                               {'contrato': self.contrato.id})
        self.assertEqual(len((resp.json().get('results', resp.json()) if isinstance(resp.json(), dict) else resp.json())), 1)

        resp = self.client.get(
            f'/api/representacao/contratos/{self.contrato.id}/vinculos/')
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertEqual([f['id'] for f in dados['fechamentos']], [fech.id])
        self.assertEqual(len(dados['nfses']), 1)
        self.assertEqual(dados['nfses'][0]['fechamento'], fech.id)


    def test_territorio_automatico_nacional_e_parcial(self):
        brasil = Pais.objects.get(codigo_iso='BR')
        self.assertEqual(brasil.estados.count(), 27)
        self.client.force_authenticate(self.admin)

        # Nacional: país + todas as UFs dele.
        resp = self.client.post('/api/representacao/contratos/', {
            'empresa': self.emp.id, 'representada': self.representada.id,
            'titulo': 'Contrato nacional', 'pais': brasil.id,
            'estados': list(brasil.estados.values_list('id', flat=True)),
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        dados = resp.json()
        self.assertTrue(dados['territorio_nacional'])
        self.assertEqual(dados['territorio_automatico'], 'Território nacional (Brasil)')
        self.assertEqual(len(dados['ufs_atendidas']), 27)
        self.assertIn('SP', dados['ufs_atendidas'])

        # Parcial: só SP e RJ.
        sp = Estado.objects.get(pais=brasil, sigla='SP')
        rj = Estado.objects.get(pais=brasil, sigla='RJ')
        resp = self.client.patch(
            f"/api/representacao/contratos/{dados['id']}/",
            {'pais': brasil.id, 'estados': [sp.id, rj.id]}, format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        self.assertFalse(dados['territorio_nacional'])
        self.assertEqual(dados['ufs_atendidas'], ['RJ', 'SP'])
        self.assertEqual(dados['territorio_automatico'], 'RJ, SP (Brasil)')
        self.assertEqual(
            sorted(e['sigla'] for e in dados['estados_detalhe']), ['RJ', 'SP'])

    def test_busca_pais_e_estado_ao_digitar(self):
        self.client.force_authenticate(self.operador)
        resp = self.client.get('/api/paises/', {'search': 'Brasil'})
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual([p['nome'] for p in resp.json()], ['Brasil'])
        self.assertEqual(resp.json()[0]['total_estados'], 27)

        for termo in ('SP', 'São Paulo', 'Sao Paulo'.replace('Sao', 'São')):
            resp = self.client.get('/api/estados/', {'search': termo})
            self.assertEqual(resp.status_code, 200, resp.content)
            siglas = [e['sigla'] for e in resp.json()]
            self.assertIn('SP', siglas, termo)

        brasil = Pais.objects.get(codigo_iso='BR')
        resp = self.client.get('/api/estados/', {'pais': brasil.id})
        self.assertEqual(len(resp.json()), 27)


    def test_termos_juridicos_gerados_dos_dados_do_contrato(self):
        brasil = Pais.objects.get(codigo_iso='BR')
        self.contrato.pais = brasil
        self.contrato.save(update_fields=['pais'])
        self.contrato.estados.set(brasil.estados.all())
        self.client.force_authenticate(self.admin)
        resp = self.client.get(
            f'/api/representacao/contratos/{self.contrato.id}/termos-juridicos/')
        self.assertEqual(resp.status_code, 200, resp.content)
        dados = resp.json()
        texto = dados['texto']
        self.assertIn('Lei nº 4.886', texto)
        self.assertIn('FV Sistemas Hidraulicos LTDA', texto)
        self.assertIn('Vex Steel Representacao LTDA', texto)
        self.assertIn('Território nacional (Brasil)', texto)
        self.assertIn('com exclusividade', texto)
        self.assertIn('comissão de 5%', texto)
        self.assertIn('até o dia 10', texto)
        self.assertIn('art. 34', texto)
        self.assertIn('1/12', texto)
        self.assertIn('aviso prévio escrito de 30 dias', texto)
        self.assertIn('Confidencialidade', texto)
        # Não-circunvenção / proteção da carteira (pedido do Bruno):
        # representada não contata nem vende ao cliente do representante
        # sem aviso prévio por escrito; venda direta gera comissão
        # integral, durante a vigência e por 24 meses após o término.
        self.assertIn('Não-circunvenção e proteção da carteira', texto)
        self.assertIn('sem aviso prévio e por escrito ao REPRESENTANTE', texto)
        self.assertIn('comissão integral ao REPRESENTANTE', texto)
        self.assertIn('24 (vinte e quatro) meses após o seu término', texto)
        self.assertIn('justa causa para a rescisão do contrato pelo', texto)
        # Cliente que procura a representada direto: aviso imediato e
        # repasse do atendimento ao representante.
        self.assertIn('procurar diretamente a REPRESENTADA', texto)
        self.assertIn('avisar o REPRESENTANTE imediatamente', texto)
        self.assertIn('repassar-lhe o atendimento', texto)
        titulos = [c['titulo'] for c in dados['clausulas']]
        self.assertTrue(titulos[6].startswith('Cláusula 7ª — Não-circunvenção'))
        self.assertTrue(titulos[7].startswith('Cláusula 8ª — Comissão'))
        self.assertTrue(titulos[11].startswith('Cláusula 12ª'))
        self.assertIn('São Paulo/SP', texto)
        self.assertIn('Não constitui parecer jurídico', dados['aviso'])
        self.assertEqual(len(dados['clausulas']), 12)
        # CNPJ com máscara na qualificação das partes.
        self.assertIn('60.701.190/0001-04', texto)
        self.assertIn('11.222.333/0001-81', texto)

    def test_termos_juridicos_pdf_baixavel(self):
        from io import BytesIO

        from pypdf import PdfReader

        brasil = Pais.objects.get(codigo_iso='BR')
        self.contrato.pais = brasil
        self.contrato.save(update_fields=['pais'])
        self.contrato.estados.set(brasil.estados.all())
        self.client.force_authenticate(self.admin)
        # Accept: application/pdf (como o frontend envia) não pode dar 406.
        resp = self.client.get(
            f'/api/representacao/contratos/{self.contrato.id}/termos-juridicos/pdf/',
            HTTP_ACCEPT='application/pdf',
        )
        self.assertEqual(resp.status_code, 200, resp.content[:200])
        self.assertEqual(resp['Content-Type'], 'application/pdf')
        self.assertIn(
            f'contrato-{self.contrato.numero}-termos-juridicos.pdf',
            resp['Content-Disposition'],
        )
        self.assertTrue(resp.content.startswith(b'%PDF'))
        leitor = PdfReader(BytesIO(resp.content))
        self.assertGreaterEqual(len(leitor.pages), 2)
        texto_pdf = '\n'.join(p.extract_text() or '' for p in leitor.pages)
        self.assertIn(self.contrato.numero, texto_pdf)
        self.assertIn('CONTRATO DE REPRESENTAÇÃO COMERCIAL', texto_pdf)
        self.assertIn('FV Sistemas Hidraulicos LTDA', texto_pdf)
        self.assertIn('60.701.190/0001-04', texto_pdf)
        for clausula in (
            'Cláusula 1ª', 'Cláusula 7ª', 'Cláusula 10ª', 'Cláusula 12ª',
        ):
            self.assertIn(clausula, texto_pdf)
        self.assertIn('comissão de 5%', texto_pdf)
        self.assertIn('Não-circunvenção', texto_pdf)
        self.assertIn('comissão integral ao REPRESENTANTE', texto_pdf)
        self.assertIn('Testemunhas', texto_pdf)
        # Rodapé com número do contrato e paginação.
        self.assertIn('Página 1 de', texto_pdf)

    def test_termos_juridicos_pdf_exige_autenticacao(self):
        resp = self.client.get(
            f'/api/representacao/contratos/{self.contrato.id}/termos-juridicos/pdf/'
        )
        self.assertIn(resp.status_code, (401, 403))

    def test_busca_territorio_por_regiao(self):
        self.client.force_authenticate(self.operador)
        resp = self.client.get('/api/estados/', {'search': 'Sudeste'})
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(
            sorted(e['sigla'] for e in resp.json()), ['ES', 'MG', 'RJ', 'SP'])
        self.assertTrue(all(e['regiao'] == 'Sudeste' for e in resp.json()))
