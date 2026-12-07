"""Comando idempotente de carga de parâmetros da Reforma 2027+ a partir de arquivo JSON externo."""

from __future__ import annotations

import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.regras_fiscais.reforma_2027_hardening import carregar_parametros_reforma_json


class Command(BaseCommand):
    help = (
        'Carrega de forma idempotente catálogos CST/cClassTrib, calendário de transição, '
        'alíquotas IBS/CBS/IS/ICMS UF e regras estruturadas da Reforma 2027+ a partir de '
        'um arquivo JSON fornecido pelo operador (nenhuma alíquota fixa em código).'
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            '--arquivo',
            required=True,
            help='Caminho do arquivo JSON contendo os parâmetros a carregar.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            dest='dry_run',
            help='Valida todo o payload e referências cruzadas sem persistir no banco.',
        )
        parser.add_argument(
            '--json',
            action='store_true',
            dest='as_json',
            help='Emite o resumo da execução em formato JSON.',
        )

    def handle(self, *args, **options) -> None:
        caminho = Path(options['arquivo'])
        if not caminho.is_file():
            raise CommandError(f'Arquivo JSON não encontrado: {caminho}')

        try:
            payload = json.loads(caminho.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f'Falha ao ler JSON de {caminho}: {exc}') from exc

        try:
            resumo = carregar_parametros_reforma_json(
                payload,
                dry_run=bool(options.get('dry_run')),
            )
        except ValidationError as exc:
            detalhe = exc.message_dict if hasattr(exc, 'message_dict') else exc.messages
            raise CommandError(f'Erro de validação na carga: {detalhe}') from exc

        if options.get('as_json'):
            self.stdout.write(json.dumps(resumo, ensure_ascii=False, indent=2))
            return

        prefixo = '[DRY-RUN] ' if resumo['dry_run'] else ''
        totais = resumo['totais']
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefixo}Carga concluída — criados: {totais['criados']}, "
                f"atualizados: {totais['atualizados']}, inalterados: {totais['inalterados']}.",
            ),
        )
        for secao, cont in resumo['por_secao'].items():
            self.stdout.write(
                f"  - {secao}: criados={cont['criados']}, "
                f"atualizados={cont['atualizados']}, inalterados={cont['inalterados']}",
            )
