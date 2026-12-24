# Onda 2, Módulo 6 — NFS-e Representação: vínculo opcional com o
# vendedor (interno/externo, Módulo 4) na NFS-e de comissão.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('comercial', '0051_vendedor_externo_carteira_comissao'),
        ('representacao', '0006_contarecebercomissao_baixacomissaorepresentacao_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='nfsecomissao',
            name='vendedor',
            field=models.ForeignKey(
                blank=True,
                help_text=(
                    'Vendedor (interno/externo, Onda 2 Módulo 4) vinculado opcionalmente '
                    'à comissão desta NFS-e; vazio = sem vínculo.'
                ),
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='nfses_comissao_representacao',
                to='comercial.vendedor',
            ),
        ),
    ]
