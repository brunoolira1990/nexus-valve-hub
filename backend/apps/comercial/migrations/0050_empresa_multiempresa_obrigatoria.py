# Multiempresa (Onda 2, Modulo 1) — gerado manualmente seguindo o padrao da spec:
# campo nasce null -> backfill (data migration) -> campo obrigatorio.

from django.db import migrations, models
import django.db.models.deletion

from apps.core.empresa_escopo import empresa_padrao_pk


class Migration(migrations.Migration):
    dependencies = [
        ('comercial', '0049_empresa_multiempresa_backfill'),
    ]

    operations = [
        migrations.AlterField(
            model_name='proposta',
            name='empresa_emitente',
            field=models.ForeignKey(
                'cadastros.Empresa',
                default=empresa_padrao_pk,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='propostas_emitidas',
            ),
        ),
        # PedidoVenda: apenas registra o default no estado (campo segue
        # nullable no banco — ver nota no relatorio do modulo: o fluxo de
        # conferencia sem emitente depende de poder anular a empresa).
        migrations.AlterField(
            model_name='pedidovenda',
            name='empresa_emitente',
            field=models.ForeignKey(
                'cadastros.Empresa',
                blank=True,
                default=empresa_padrao_pk,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='pedidos_venda_emitidos',
            ),
        ),
    ]
