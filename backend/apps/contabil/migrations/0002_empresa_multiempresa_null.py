# Multiempresa (Onda 2, Modulo 1) — gerado manualmente seguindo o padrao da spec:
# campo nasce null -> backfill (data migration) -> campo obrigatorio.

from django.db import migrations, models
import django.db.models.deletion

from apps.core.empresa_escopo import empresa_padrao_pk


class Migration(migrations.Migration):
    dependencies = [
        ('cadastros', '0018_alter_colaborador_options_colaborador_bairro_and_more'),
        ('contabil', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='lancamento',
            name='empresa',
            field=models.ForeignKey(
                'cadastros.Empresa',
                blank=True,
                default=empresa_padrao_pk,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='lancamentos_contabeis',
            ),
        ),
    ]
