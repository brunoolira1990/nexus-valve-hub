"""Melhor rota do motorista (27/12/2026): sair da empresa, passar nas
paradas na melhor ordem pelo endereço e voltar para a empresa.

Sem internet nos testes: a consulta ao mapa é substituída por respostas
fixas (endereços reais de bairros de São Paulo) e a coordenada guardada
é conferida — localizar uma vez, reusar depois.
"""

from __future__ import annotations

import os
import uuid
from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.expedicao.models import CoordenadaEndereco, Expedicao, StatusExpedicao
from apps.expedicao.services.melhor_rota_service import (
    chave_endereco,
    km_do_giro,
    localizar_endereco,
    ordenar_pontos,
)

User = get_user_model()


def _cnpj() -> str:
    h = uuid.uuid4().hex[:12]
    return (
        f'{int(h[:2], 16) % 90 + 10:02d}.{int(h[2:5], 16) % 900 + 100:03d}.'
        f'{int(h[5:8], 16) % 900 + 100:03d}/0001-{int(h[8:10], 16) % 97:02d}'
    )


# Coordenadas reais aproximadas (empresa em Itaquera + bairros de SP).
COORDS = {
    'MIGUEL LANGONE': (-23.5423, -46.4712),      # Itaquera (empresa)
    'PAULISTA': (-23.5649, -46.6519),            # Bela Vista
    'SE': (-23.5504, -46.6331),                  # Sé (centro)
    'TATUAPE': (-23.5400, -46.5750),             # Tatuapé
    'SAO MIGUEL': (-23.4980, -46.4440),          # São Miguel Paulista
    'SANTO AMARO': (-23.6520, -46.7100),         # Santo Amaro
}


def _mapa_falso(consulta: str):
    texto = consulta.upper()
    for chave, coord in COORDS.items():
        if chave in texto:
            return coord
    return None


class MelhorRotaTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminmelhor', 'a@melhor.com', 'x')
        self.motorista = User.objects.create_user(
            'carlosmelhor', 'c@melhor.com', 'x',
            first_name='Carlos', last_name='Melhor',
        )
        grupo, _ = Group.objects.get_or_create(name='motorista')
        self.motorista.groups.add(grupo)
        self.outro = User.objects.create_user('outromelhor', 'o@melhor.com', 'x')
        self.outro.groups.add(grupo)
        self.emp = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj=_cnpj(), logradouro='R MIGUEL LANGONE', numero='341',
            bairro='ITAQUERA', cidade='SAO PAULO', uf='SP', cep='08215-330',
        )
        self.hoje = timezone.localdate()
        self.client = APIClient()
        # Paradas fora de ordem de propósito: Santo Amaro, Sé, São
        # Miguel, Paulista, Tatuapé — saindo de Itaquera a melhor ordem
        # anda pelo leste, centro e volta sem cruzar a cidade à toa.
        self.paradas = {}
        dados = [
            ('SANTO AMARO', 'Av Santo Amaro', '1000', 'Santo Amaro', '04701-000'),
            ('SE', 'Praca da Se', '10', 'Se', '01001-000'),
            ('SAO MIGUEL', 'Rua Sao Miguel', '200', 'Sao Miguel Paulista', '08010-000'),
            ('PAULISTA', 'Av Paulista', '1000', 'Bela Vista', '01310-100'),
            ('TATUAPE', 'Rua Tuiuti', '500', 'Tatuape', '03307-000'),
        ]
        for ordem, (nome, rua, numero, bairro, cep) in enumerate(dados, start=1):
            cli = Cliente.objects.create(
                razao_social=f'Cliente {nome}', cnpj=_cnpj(), uf='SP',
                logradouro=rua, numero=numero, bairro=bairro,
                cidade='Sao Paulo', cep=cep,
            )
            exp = Expedicao.objects.create(
                codigo=f'EXP-MELHOR-{ordem}', empresa=self.emp,
                tipo_operacao='ESTOQUE_PROPRIO',
                status=StatusExpedicao.AGUARDANDO_SEPARACAO,
                cliente=cli, motorista_usuario=self.motorista,
                destino_tipo='CLIENTE', rota_data=self.hoje,
                rota_ordem=ordem,
            )
            self.paradas[nome] = exp

    def _preparar(self, usuario=None, **extra):
        self.client.force_authenticate(usuario or self.motorista)
        with mock.patch(
            'apps.expedicao.services.melhor_rota_service._consultar_mapa',
            side_effect=_mapa_falso,
        ):
            return self.client.post(
                '/api/motorista/rota/melhor-rota/',
                {'data': self.hoje.isoformat(), **extra}, format='json',
            )

    def test_sugere_melhor_ordem_saindo_e_voltando_para_empresa(self):
        resp = self._preparar()
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['empresa_saida']['endereco_completo'], True)
        self.assertIn('MIGUEL LANGONE', resp.data['empresa_saida']['endereco'])
        sugeridos = resp.data['ids_sugeridos']
        self.assertEqual(set(sugeridos), {e.pk for e in self.paradas.values()})
        # São Miguel e Tatuapé (leste, perto de Itaquera) vêm antes de
        # Santo Amaro (sul, o mais longe) — e o km cai em relação à
        # ordem bagunçada, já contando a volta para a empresa.
        nomes = [
            nome for pk in sugeridos
            for nome, exp in self.paradas.items() if exp.pk == pk
        ]
        self.assertLess(nomes.index('SAO MIGUEL'), nomes.index('SANTO AMARO'))
        self.assertLess(nomes.index('TATUAPE'), nomes.index('SANTO AMARO'))
        self.assertLess(resp.data['km_depois'], resp.data['km_antes'])
        self.assertGreater(resp.data['km_depois'], 0)
        # Não muda a ordem sozinho: confirmar é decisão da pessoa.
        ordens = list(
            Expedicao.objects.filter(pk__in=sugeridos)
            .order_by('rota_ordem').values_list('pk', flat=True)
        )
        self.assertEqual(ordens, resp.data['ids_antes'])

    def test_coordenada_fica_guardada_e_reusa_sem_consultar_mapa(self):
        self.assertEqual(self._preparar().status_code, 200)
        guardadas = CoordenadaEndereco.objects.exclude(latitude__isnull=True)
        self.assertEqual(guardadas.count(), 6)  # empresa + 5 paradas
        # Segunda vez: nenhuma consulta ao mapa (tudo guardado).
        self.client.force_authenticate(self.motorista)
        with mock.patch(
            'apps.expedicao.services.melhor_rota_service._consultar_mapa',
            side_effect=AssertionError('não deveria consultar o mapa'),
        ):
            resp = self.client.post(
                '/api/motorista/rota/melhor-rota/',
                {'data': self.hoje.isoformat()}, format='json',
            )
        self.assertEqual(resp.status_code, 200, resp.data)
        # Rota do dia já traz empresa de saída e coordenadas guardadas
        # (é o que fica salvo no aparelho para ordenar sem internet).
        rota = self.client.get('/api/motorista/rota/', {'data': self.hoje.isoformat()})
        self.assertEqual(rota.status_code, 200)
        self.assertIn('MIGUEL LANGONE', rota.data['empresa_saida']['endereco'])
        self.assertTrue(rota.data['empresa_saida']['latitude'])
        self.assertTrue(all(p['destino_latitude'] for p in rota.data['paradas']))

    def test_parada_sem_endereco_vai_para_o_fim_com_aviso(self):
        forn = Fornecedor.objects.create(
            razao_social='Fornecedor Sem Endereco', cnpj=_cnpj(), uf='SP',
        )
        exp = Expedicao.objects.create(
            codigo='EXP-MELHOR-SEM', empresa=self.emp,
            tipo_operacao='RETIRADA_FORNECEDOR',
            status=StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
            fornecedor=forn, motorista_usuario=self.motorista,
            destino_tipo='FORNECEDOR', rota_data=self.hoje, rota_ordem=99,
        )
        resp = self._preparar()
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['ids_sugeridos'][-1], exp.pk)
        self.assertEqual(resp.data['sem_localizacao'], [exp.pk])
        self.assertTrue(any(
            'Sem endereço completo para ordenar' in aviso
            for aviso in resp.data['avisos']
        ))

    def test_empresa_sem_endereco_avisa_para_completar_cadastro(self):
        self.emp.logradouro = ''
        self.emp.cidade = ''
        self.emp.save()
        resp = self._preparar()
        self.assertEqual(resp.status_code, 400)
        self.assertIn('endereço completo da empresa', resp.data['mensagem'])
        self.assertIn('Cadastros', resp.data['mensagem'])

    def test_motorista_so_ordena_a_propria_rota_e_gestor_escolhe(self):
        # Outro motorista não enxerga a rota do Carlos.
        resp = self._preparar(usuario=self.outro)
        self.assertEqual(resp.status_code, 400)
        # Gestor ordena escolhendo o motorista.
        resp = self._preparar(usuario=self.admin, motorista_id=self.motorista.pk)
        self.assertEqual(resp.status_code, 200, resp.data)

    def test_mapa_nao_conhece_rua_cai_para_bairro_e_depois_estimativa(self):
        info = {
            'endereco': 'Rua Que Nao Existe, 1, Itaquera - Sao Paulo/SP - CEP 08215-330',
            'endereco_completo': True, 'bairro': 'Itaquera',
            'cidade': 'Sao Paulo', 'uf': 'SP', 'cep': '08215-330',
        }
        with mock.patch(
            'apps.expedicao.services.melhor_rota_service._consultar_mapa',
            side_effect=lambda consulta: (
                COORDS['MIGUEL LANGONE'] if consulta.startswith('Itaquera') else None
            ),
        ):
            achou = localizar_endereco(info)
        self.assertEqual(achou['fonte'], 'bairro')
        # Nem rua nem bairro: estimativa pela faixa de CEP (leste).
        info2 = dict(info, endereco='Rua Sumida, 2, Bairro Sumido - Sao Paulo/SP - CEP 08215-330',
                     bairro='Bairro Sumido')
        with mock.patch(
            'apps.expedicao.services.melhor_rota_service._consultar_mapa',
            return_value=None,
        ):
            achou2 = localizar_endereco(info2)
        self.assertEqual(achou2['fonte'], 'estimativa')
        self.assertAlmostEqual(float(achou2['longitude']), -46.46, places=2)

    def test_ordenacao_e_km_do_giro_fechado(self):
        origem = COORDS['MIGUEL LANGONE']
        pontos = [
            (1, COORDS['SANTO AMARO']), (2, COORDS['TATUAPE']),
            (3, COORDS['SAO MIGUEL']),
        ]
        ordem = ordenar_pontos(origem, pontos)
        self.assertEqual(ordem[-1], 1)  # Santo Amaro por último no giro
        km = km_do_giro(origem, [COORDS['TATUAPE']])
        # Ida e volta Itaquera<->Tatuapé, com fator de rua.
        self.assertGreater(km, 15)
        self.assertLess(km, 35)

    def test_chave_endereco_estavel(self):
        self.assertEqual(
            chave_endereco('Rua A, 10 - São Paulo/SP'),
            chave_endereco('rua a,  10 - sao paulo/sp'),
        )

    def test_desligar_consulta_ao_mapa_por_ambiente(self):
        from apps.expedicao.services.melhor_rota_service import _consultar_mapa

        with mock.patch.dict(os.environ, {'MOTORISTA_LOCALIZAR_ENDERECOS': 'off'}):
            self.assertIsNone(_consultar_mapa('Av Paulista, Sao Paulo'))
