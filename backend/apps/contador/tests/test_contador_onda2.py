"""Redesenho Contador Onda 2: painel, pacote, checklist, histórico, RBAC."""

from __future__ import annotations

import io
import uuid
import zipfile
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.contabil.models import ObrigacaoSped
from apps.contador.models import ItemChecklistContador, RegistroContador
from apps.core.models import UsuarioEmpresaAcesso
from apps.fiscal.models import (
    GuiaDifalFcp,
    NFeEntrada,
    NFeEntradaHistoricaImportada,
    NFeSaida,
)

User = get_user_model()
HOJE = timezone.localdate()


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return (
        f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.'
        f'{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'
    )


class ContadorOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin-cont', 'a@c.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.matriz = Empresa.objects.create(
            razao_social='Nexus Contador', cnpj='03.999.102/0001-50', uf='SP',
        )
        self.filial = Empresa.objects.create(
            razao_social='Nexus Filial Contador',
            cnpj='03.999.102/0002-31', uf='ES', empresa_pai=self.matriz,
        )
        self.outra = Empresa.objects.create(
            razao_social='Outra Contador', cnpj=_cnpj(), uf='RJ',
        )
        self.cliente = Cliente.objects.create(
            razao_social='Cliente Cont', cnpj=_cnpj(), uf='SP',
        )
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Forn Cont', cnpj=_cnpj(), uf='SP',
        )
        self.nfe_saida = NFeSaida.objects.create(
            numero='900', numero_nfe='900', cliente=self.cliente,
            empresa_emitente=self.matriz, data=HOJE,
            valor_total=Decimal('1000'), chave_acesso='1' * 44,
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
            xml_autorizado='<nfeProc>saida</nfeProc>',
        )
        # Autorizada sem XML = pendência, nunca some em silêncio.
        NFeSaida.objects.create(
            numero='901', numero_nfe='901', cliente=self.cliente,
            empresa_emitente=self.matriz, data=HOJE,
            valor_total=Decimal('500'), chave_acesso='2' * 44,
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
        )
        # Homologação nunca vai para o contador.
        NFeSaida.objects.create(
            numero='902', numero_nfe='902', cliente=self.cliente,
            empresa_emitente=self.matriz, data=HOJE,
            valor_total=Decimal('700'), chave_acesso='3' * 44,
            status_emissao_sefaz='AUTORIZADA_HOMOLOGACAO',
            xml_autorizado='<nfeProc>homolog</nfeProc>',
        )
        # Outra empresa: fora do escopo da matriz.
        NFeSaida.objects.create(
            numero='903', numero_nfe='903', cliente=self.cliente,
            empresa_emitente=self.outra, data=HOJE,
            valor_total=Decimal('800'), chave_acesso='4' * 44,
            status_emissao_sefaz='AUTORIZADA_PRODUCAO',
            xml_autorizado='<nfeProc>outra</nfeProc>',
        )
        # Entrada histórica (sem status_documento) com XML custodiado.
        NFeEntradaHistoricaImportada.objects.create(
            numero='101', serie='1', chave_acesso='6' * 44,
            dh_emissao=timezone.make_aware(
                datetime.combine(HOJE, time(10, 0))
            ),
            tp_amb='1', cstat='100', valor_total_nf=Decimal('200'),
            empresa_destinataria=self.matriz,
            xml_conteudo='<nfe>entrada historica</nfe>',
        )
        NFeEntrada.objects.create(
            numero='100', serie='1', chave_acesso='5' * 44,
            fornecedor=self.fornecedor, empresa_destinataria=self.matriz,
            data=HOJE, valor_total=Decimal('300'),
            status_operacional='IMPORTADA_PENDENTE_CONFERENCIA',
            xml_importado='<nfe>entrada</nfe>',
        )

    def _headers(self, empresa=None):
        return {'HTTP_X_EMPRESA_ID': str((empresa or self.matriz).id)}

    def _comp(self):
        return {'ano': HOJE.year, 'mes': HOJE.month}

    def test_painel_pendencias_e_escopo(self):
        r = self.client.get(
            '/api/contador/painel/', self._comp(), **self._headers(),
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data['kpis']['documentos'], 3)  # saída + entradas
        self.assertEqual(r.data['kpis']['sem_xml'], 1)
        tipos = {p['tipo'] for p in r.data['pendencias']}
        self.assertIn('SEM_XML', tipos)
        self.assertEqual(len(r.data['empresas']), 1)
        self.assertIn('***', r.data['empresas'][0]['cnpj_mascarado'])

    def test_painel_consolidado_e_grupo(self):
        r = self.client.get(
            '/api/contador/painel/', self._comp(),
            HTTP_X_EMPRESA_ID='todas',
        )
        self.assertEqual(r.data['kpis']['empresas'], 3)
        self.assertEqual(r.data['kpis']['documentos'], 4)
        r = self.client.get(
            '/api/contador/painel/', self._comp(),
            HTTP_X_EMPRESA_ID=f'grupo:{self.matriz.id}',
        )
        self.assertEqual(r.data['modo_escopo'], 'grupo')
        self.assertEqual(r.data['kpis']['empresas'], 2)
        self.assertEqual(r.data['kpis']['documentos'], 3)

    def test_pacote_fechamento_zip_e_historico(self):
        r = self.client.get(
            '/api/contador/pacote-fechamento/resumo/', self._comp(),
            **self._headers(),
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data['total_arquivos_xml'], 3)
        self.assertEqual(r.data['sem_xml'], 1)

        r = self.client.get(
            '/api/contador/pacote-fechamento/baixar/', self._comp(),
            **self._headers(),
        )
        self.assertEqual(r.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            nomes = zf.namelist()
        self.assertIn('LEIA-ME.txt', nomes)
        self.assertTrue(any(n.endswith('xml/nfe-saida/' + '1' * 44 + '.xml')
                            for n in nomes), nomes)
        self.assertTrue(any(n.endswith('xml/nfe-entrada/' + '5' * 44 + '.xml')
                            for n in nomes), nomes)
        self.assertFalse(any('3' * 44 in n for n in nomes))  # homologação
        self.assertFalse(any('4' * 44 in n for n in nomes))  # outra empresa
        self.assertTrue(any(n.endswith('relatorios/documentos.csv')
                            for n in nomes), nomes)
        self.assertTrue(any(n.endswith('relatorios/checklist.csv')
                            for n in nomes), nomes)

        registro = RegistroContador.objects.get(tipo='PACOTE_FECHAMENTO')
        self.assertEqual(registro.empresa_id, self.matriz.id)
        self.assertTrue(registro.sha256)
        self.assertGreater(registro.total_arquivos, 2)

        r = self.client.get('/api/contador/historico/', **self._headers())
        self.assertEqual(r.data['count'], 1)
        self.assertEqual(r.data['results'][0]['tipo'], 'PACOTE_FECHAMENTO')

    def test_exportar_xmls_escopo_e_validacao(self):
        r = self.client.get(
            '/api/contador/exportar-xmls/',
            {'inicio': HOJE.isoformat(), 'fim': HOJE.isoformat(),
             'tipo': 'nfe_saida'},
            **self._headers(),
        )
        self.assertEqual(r.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            self.assertEqual(zf.namelist(), [f'xml/nfe-saida/{"1" * 44}.xml'])
        self.assertTrue(
            RegistroContador.objects.filter(tipo='XMLS').exists()
        )
        r = self.client.get(
            '/api/contador/exportar-xmls/',
            {'inicio': HOJE.isoformat(),
             'fim': (HOJE - timedelta(days=1)).isoformat(), 'tipo': 'todos'},
            **self._headers(),
        )
        self.assertEqual(r.status_code, 400)
        r = self.client.get(
            '/api/contador/exportar-xmls/',
            {'inicio': '2020-01-01', 'fim': '2020-01-31', 'tipo': 'cte'},
            **self._headers(),
        )
        self.assertEqual(r.status_code, 400)

    def test_checklist_seed_status_e_sped_integrado(self):
        ObrigacaoSped.objects.create(
            empresa=self.matriz, tipo='EFD_ICMS_IPI',
            ano=HOJE.year, mes=HOJE.month, status='PENDENTE',
            prazo=HOJE - timedelta(days=1),
        )
        r = self.client.get(
            '/api/contador/checklist/', self._comp(), **self._headers(),
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(r.data['itens']), 10)
        self.assertEqual(len(r.data['obrigacoes_sped']), 1)
        self.assertTrue(r.data['obrigacoes_sped'][0]['vencido'])
        # Seed idempotente
        r = self.client.get(
            '/api/contador/checklist/', self._comp(), **self._headers(),
        )
        self.assertEqual(ItemChecklistContador.objects.count(), 10)

        item = r.data['itens'][0]
        r = self.client.patch(
            f"/api/contador/checklist/{item['id']}/",
            {'status': 'CONCLUIDO', 'observacao': 'Conferido'},
            format='json', **self._headers(),
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data['status'], 'CONCLUIDO')
        self.assertIsNotNone(r.data['concluido_em'])

    def test_registrar_envio_manual(self):
        r = self.client.post(
            '/api/contador/historico/',
            {**self._comp(), 'canal': 'EMAIL',
             'destinatario': 'contador@escritorio.com.br',
             'observacao': 'Pacote do mês enviado'},
            format='json', **self._headers(),
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data['tipo'], 'ENVIO_MANUAL')
        self.assertEqual(r.data['canal'], 'EMAIL')

    def test_contador_externo_visualizador_so_leitura(self):
        externo = User.objects.create_user('contador-ext', password='x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=externo, empresa=self.matriz, papel='visualizador',
            modulos=['contador'], ativo=True,
        )
        client = APIClient()
        client.force_authenticate(externo)
        # Lê painel, checklist e baixa pacote da empresa vinculada.
        r = client.get('/api/contador/painel/', self._comp(), **self._headers())
        self.assertEqual(r.status_code, 200, r.content)
        r = client.get(
            '/api/contador/pacote-fechamento/baixar/', self._comp(),
            **self._headers(),
        )
        self.assertEqual(r.status_code, 200)
        # Não altera checklist nem registra envio (somente leitura).
        item = ItemChecklistContador.objects.filter(empresa=self.matriz).first()
        r = client.patch(
            f'/api/contador/checklist/{item.id}/',
            {'status': 'CONCLUIDO'}, format='json', **self._headers(),
        )
        self.assertEqual(r.status_code, 403)
        r = client.post(
            '/api/contador/historico/', self._comp(),
            format='json', **self._headers(),
        )
        self.assertEqual(r.status_code, 403)
        # Empresa sem vínculo = 403; consolidado só soma a permitida.
        r = client.get(
            '/api/contador/painel/', self._comp(),
            HTTP_X_EMPRESA_ID=str(self.outra.id),
        )
        self.assertEqual(r.status_code, 403)
        r = client.get(
            '/api/contador/painel/', self._comp(),
            HTTP_X_EMPRESA_ID='todas',
        )
        self.assertEqual(r.data['kpis']['empresas'], 1)
        self.assertEqual(r.data['kpis']['documentos'], 3)

    def test_sem_modulo_contador_barrado(self):
        usuario = User.objects.create_user('sem-contador', password='x')
        UsuarioEmpresaAcesso.objects.create(
            usuario=usuario, empresa=self.matriz, papel='operador',
            modulos=['comercial'], ativo=True,
        )
        client = APIClient()
        client.force_authenticate(usuario)
        r = client.get('/api/contador/painel/', self._comp(), **self._headers())
        self.assertEqual(r.status_code, 403)

    def test_guia_vencida_vira_pendencia(self):
        GuiaDifalFcp.objects.create(
            nfe_saida=self.nfe_saida, tipo='DIFAL', uf_destino='ES',
            canal='GNRE', valor=Decimal('120'),
            vencimento=HOJE - timedelta(days=2), status='GERADA',
        )
        r = self.client.get(
            '/api/contador/painel/', self._comp(), **self._headers(),
        )
        tipos = {p['tipo'] for p in r.data['pendencias']}
        self.assertIn('GUIA_VENCIDA', tipos)
