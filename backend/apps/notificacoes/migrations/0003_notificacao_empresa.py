from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('cadastros', '0021_cadastros_redesenho_onda2'),
        ('notificacoes', '0002_tipos_alerta_fiscal'),
    ]

    operations = [
        migrations.AddField(
            model_name='notificacao',
            name='empresa',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='notificacoes',
                to='cadastros.empresa',
            ),
        ),
    ]
