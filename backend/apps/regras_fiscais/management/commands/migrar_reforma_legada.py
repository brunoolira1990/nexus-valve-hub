"""Comando idempotente de migração de regras legadas (`reforma_tributaria` JSON) para `RegraReformaTributaria`."""

from __future__ import annotations

import json
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.regras_fiscais.reforma_2027_hardening import migrar_regras_legadas_reforma


class Command(BaseCommand):
    help = (
        'Migra de forma idempotente parâmetros legados em `reforma_tributaria` (JSONField) de '
        'RegraFiscalSaida e RegraFiscalEntrada para registros estruturados `RegraReformaTributaria`, '
        'usando apenas CST/cClassTrib já catalogados no banco.'
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            '--vigencia-inicio',
            required=True,
            dest='vigencia_inicio',
            help='Data inicial de vigência das regras estruturadas migradas (YYYY-MM-DD).',
        )
        parser.add_argument(
            '--vigencia-fim',
            default='',
            dest='vigencia_fim',
            help='Data final opcional de vigência (YYYY-MM-DD).',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            dest='dry_run',
            help='Simula a migração sem gravar no banco.',
        )
        parser.add_argument(
            '--json',
            action='store_true',
            dest='as_json',
            help='Emite o resumo completo em formato JSON.',
        )

    def handle(self, *args, **options) -> None:
        try:
            vig_ini = date.fromisoformat(str(options['vigencia_inicio']).strip()[:10])
        except ValueError as exc:
            raise CommandError('Data inválida em --vigencia-inicio (use YYYY-MM-DD).') from exc

        vig_fim = None
        raw_fim = (options.get('vigencia_fim') or '').strip()
        if raw_fim:
            try:
                vig_fim = date.fromisoformat(raw_fim[:10])
            except ValueError as exc:
                raise CommandError('Data inválida em --vigencia-fim (use YYYY-MM-DD).') from exc

        resumo = migrar_regras_legadas_reforma(
            vigencia_inicio=vig_ini,
            vigencia_fim=vig_fim,
            dry_run=bool(options.get('dry_run')),
        )

        if options.get('as_json'):
            self.stdout.write(json.dumps(resumo, ensure_ascii=False, indent=2))
            return

        prefixo = '[DRY-RUN] ' if resumo['dry_run'] else ''
        totais = resumo['totais']
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefixo}Migração legada ({resumo['vigencia_inicio']}) — "
                f"migradas: {totais['migradas']}, já migradas: {totais['ja_migradas']}, "
                f"pendentes: {totais['pendentes']}.",
            ),
        )
        for pend in resumo['pendentes']:
            self.stdout.write(
                self.style.WARNING(
                    f"  - Pendente {pend['origem']} #{pend['regra_legada_id']}: {pend['motivo']}",
                ),
            )
