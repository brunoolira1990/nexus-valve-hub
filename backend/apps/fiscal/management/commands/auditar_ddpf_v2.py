"""Inventário administrativo DDPF v2, sem modificar dados."""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import F

from apps.fiscal.models import NFeEntradaHistoricaImportada
from apps.regras_fiscais.models import RegraFiscalEntrada


def coletar_inventario() -> dict:
    notas = list(
        NFeEntradaHistoricaImportada.objects.filter(empresa_destinataria_id__isnull=True)
        .order_by('id')
        .values('id', 'numero', 'serie'),
    )
    regras_sem_cenario = list(
        RegraFiscalEntrada.objects.filter(cenario_id__isnull=True)
        .order_by('id')
        .values('id', 'nome', 'ativo', 'escopo_id'),
    )
    regras_sem_escopo = list(
        RegraFiscalEntrada.objects.filter(escopo_id__isnull=True)
        .order_by('id')
        .values('id', 'nome', 'ativo', 'cenario_id'),
    )
    regras_inconsistentes = list(
        RegraFiscalEntrada.objects.filter(cenario_id__isnull=False, escopo_id__isnull=False)
        .exclude(cenario_id=F('escopo__cenario_id'))
        .order_by('id')
        .values('id', 'nome', 'ativo', 'cenario_id', 'escopo_id', 'escopo__cenario_id'),
    )
    return {
        'nfs_sem_empresa_destinataria': {'total': len(notas), 'registros': notas},
        'regras_sem_cenario': {'total': len(regras_sem_cenario), 'registros': regras_sem_cenario},
        'regras_sem_escopo': {'total': len(regras_sem_escopo), 'registros': regras_sem_escopo},
        'regras_cenario_escopo_inconsistentes': {
            'total': len(regras_inconsistentes), 'registros': regras_inconsistentes,
        },
    }


class Command(BaseCommand):
    help = 'Audita NFs sem empresa destinatária e regras sem cenário, sem escrita.'

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            raise CommandError('Auditoria exige PostgreSQL com transação somente leitura.')
        if connection.in_atomic_block:
            raise CommandError('Execute a auditoria fora de uma transação existente.')
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            resultado = coletar_inventario()
            self.stdout.write(json.dumps(resultado, ensure_ascii=False))
