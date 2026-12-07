"""Comando de diagnóstico e verificação de consistência da Reforma Tributária 2027+."""

from __future__ import annotations

import json
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.regras_fiscais.reforma_2027_hardening import verificar_consistencia_reforma_2027


class Command(BaseCommand):
    help = (
        'Verifica integridade, vigências, sobreposições, vínculos CST/cClassTrib e lacunas '
        'nas tabelas versionadas da Reforma Tributária 2027+.'
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            '--data',
            dest='data_ref',
            default='',
            help='Data de referência opcional (YYYY-MM-DD) para verificar cobertura de calendário.',
        )
        parser.add_argument(
            '--json',
            action='store_true',
            dest='as_json',
            help='Emite o relatório completo em formato JSON.',
        )
        parser.add_argument(
            '--strict',
            action='store_true',
            dest='strict',
            help='Falha (exit != 0) caso existam erros ou avisos.',
        )

    def handle(self, *args, **options) -> None:
        raw_data = (options.get('data_ref') or '').strip()
        data_ref = None
        if raw_data:
            try:
                data_ref = date.fromisoformat(raw_data[:10])
            except ValueError as exc:
                raise CommandError(f'Data inválida em --data: {raw_data} (use YYYY-MM-DD).') from exc

        relatorio = verificar_consistencia_reforma_2027(data_referencia=data_ref)

        if options.get('as_json'):
            self.stdout.write(json.dumps(relatorio, ensure_ascii=False, indent=2))
        else:
            metricas = relatorio['metricas']
            self.stdout.write('=== Verificação de Consistência — Reforma Tributária 2027+ ===')
            if relatorio['data_referencia']:
                self.stdout.write(f"Data de referência: {relatorio['data_referencia']}")
            self.stdout.write(
                f"CSTs: {metricas['csts']} | cClassTrib: {metricas['classificacoes']} | "
                f"Calendários: {metricas['calendarios']} | Alíq. IBS/CBS: {metricas['aliquotas_ibs_cbs']} | "
                f"Alíq. IS: {metricas['aliquotas_is']} | ICMS UF ativas: {metricas['aliquotas_icms_uf_ativas']} | "
                f"Regras Reforma: {metricas['regras_reforma']}",
            )
            self.stdout.write(
                f"Legado JSON pendente migração — Saída: {metricas['legado_saida_pendente_migracao']}/"
                f"{metricas['legado_saida_com_json']} | Entrada: {metricas['legado_entrada_pendente_migracao']}/"
                f"{metricas['legado_entrada_com_json']}",
            )
            if relatorio['erros']:
                self.stdout.write(self.style.ERROR(f"Erros encontrados ({len(relatorio['erros'])}):"))
                for err in relatorio['erros']:
                    self.stdout.write(f"  - [{err['codigo']}] {err['mensagem']}")
            if relatorio['avisos']:
                self.stdout.write(self.style.WARNING(f"Avisos ({len(relatorio['avisos'])}):"))
                for av in relatorio['avisos']:
                    self.stdout.write(f"  - [{av['codigo']}] {av['mensagem']}")
            if relatorio['ok'] and not relatorio['avisos']:
                self.stdout.write(self.style.SUCCESS('Nenhuma inconsistência encontrada.'))

        if not relatorio['ok']:
            raise CommandError(
                f"Verificação da Reforma 2027+ encontrou {len(relatorio['erros'])} erro(s).",
            )
        if options.get('strict') and relatorio['avisos']:
            raise CommandError(
                f"Modo --strict: verificação encontrou {len(relatorio['avisos'])} aviso(s).",
            )
