# Onda 2, Módulo 6 — território automático do contrato a partir do
# cadastro de países/estados (cadastros.Pais/Estado).

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('cadastros', '0019_pais_estado_seed_brasil'),
        ('representacao', '0008_contrato_profissional_anexo_nfse_contrato'),
    ]

    operations = [
        migrations.AddField(
            model_name='contratorepresentacao',
            name='pais',
            field=models.ForeignKey(
                blank=True,
                help_text='País do território; selecionar o país seleciona todos os estados dele.',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='contratos_representacao',
                to='cadastros.pais',
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='estados',
            field=models.ManyToManyField(
                blank=True,
                help_text='UFs do território (todas do país = território nacional).',
                related_name='contratos_representacao',
                to='cadastros.estado',
            ),
        ),
    ]
