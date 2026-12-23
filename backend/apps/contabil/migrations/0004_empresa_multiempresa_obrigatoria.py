# Multiempresa (Onda 2, Modulo 1) — gerado manualmente seguindo o padrao da spec:
# campo nasce null -> backfill (data migration) -> campo obrigatorio.

from django.db import migrations, models
import django.db.models.deletion

from apps.core.empresa_escopo import empresa_padrao_pk


class Migration(migrations.Migration):
    dependencies = [
        ('contabil', '0003_empresa_multiempresa_backfill'),
    ]

    operations = [
        migrations.AlterField(
            model_name='lancamento',
            name='empresa',
            field=models.ForeignKey(
                'cadastros.Empresa',
                default=empresa_padrao_pk,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='lancamentos_contabeis',
            ),
        ),
    ]
