"""SPEC H (H2) — Propaga descrições padronizadas da família para os SKUs divergentes."""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.produtos.codigo_produto import DescricaoExcedeLimiteXProdError
from apps.produtos.models import FamiliaProduto
from apps.produtos.propagacao_descricao import (
    aplicar_propagacao_familia,
    calcular_previa_propagacao_familia,
)


class Command(BaseCommand):
    help = (
        'Calcula prévia ou aplica propagação explícita de Produto.descricao a partir do '
        'molde da Família. Sem --apply, executa em dry-run sem gravar no banco.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--familia',
            required=True,
            help='codigo_figura da família alvo (ex.: 0052, 0153, 6118).',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Apenas simula e exibe divergências (padrão quando --apply não é informado).',
        )
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Persiste Produto.descricao apenas nos SKUs divergentes (bloqueia se >120 chars).',
        )

    def handle(self, *args, **options):
        codigo = (options['familia'] or '').strip()
        aplicar = bool(options['apply'])
        dry_run = bool(options['dry_run'])
        if aplicar and dry_run:
            raise CommandError('Não use --dry-run junto com --apply.')

        familia = FamiliaProduto.objects.select_related('material_base_ref').filter(
            codigo_figura__iexact=codigo,
        ).first()
        if familia is None:
            raise CommandError(f'Família não encontrada para codigo_figura={codigo!r}.')

        modo = 'APPLY' if aplicar else 'DRY-RUN'
        self.stdout.write(
            f'=== propagar_descricoes_familia [{modo}] {familia.codigo_figura} — {familia.descricao_base} ===',
        )
        previa = calcular_previa_propagacao_familia(familia)
        self.stdout.write(
            f"SKUs analisados: {previa['total_skus']} | Divergentes: {previa['total_divergentes']} "
            f"| Bloqueados (>120 chars): {previa['total_bloqueados_120']}",
        )
        for item in previa['divergentes']:
            aviso = f" [BLOQUEIO {item['contagem']}]" if item['excede_limite_xprod'] else f" [{item['contagem']}]"
            self.stdout.write(f"  - {item['sku']}{aviso}")
            self.stdout.write(f"      ATUAL:    {item['descricao_atual']}")
            self.stdout.write(f"      SUGERIDA: {item['descricao_sugerida']}")

        if not aplicar:
            self.stdout.write(self.style.NOTICE('Dry-run concluído. Nada foi gravado.'))
            return

        try:
            resultado = aplicar_propagacao_familia(familia, usuario=None)
        except DescricaoExcedeLimiteXProdError as exc:
            raise CommandError(exc.mensagem) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Propagação concluída: {resultado['atualizados']} SKU(s) atualizado(s) "
                f"na família {familia.codigo_figura}.",
            ),
        )
