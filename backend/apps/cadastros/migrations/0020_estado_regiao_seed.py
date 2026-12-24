# Onda 2, Módulo 6 — região de cada UF brasileira para a busca de
# território do contrato ("Sudeste" sugere SP/RJ/MG/ES etc.).

from django.db import migrations, models

REGIOES = {
    'Norte': ['AC', 'AP', 'AM', 'PA', 'RO', 'RR', 'TO'],
    'Nordeste': ['AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE'],
    'Centro-Oeste': ['DF', 'GO', 'MT', 'MS'],
    'Sudeste': ['ES', 'MG', 'RJ', 'SP'],
    'Sul': ['PR', 'RS', 'SC'],
}


def seed_regioes(apps, schema_editor):
    Estado = apps.get_model('cadastros', 'Estado')
    for regiao, siglas in REGIOES.items():
        Estado.objects.filter(pais__codigo_iso='BR', sigla__in=siglas).update(
            regiao=regiao
        )


class Migration(migrations.Migration):

    dependencies = [
        ('cadastros', '0019_pais_estado_seed_brasil'),
    ]

    operations = [
        migrations.AddField(
            model_name='estado',
            name='regiao',
            field=models.CharField(
                blank=True,
                db_index=True,
                help_text='Região do estado (ex.: Sudeste), para busca de território.',
                max_length=40,
            ),
        ),
        migrations.RunPython(seed_regioes, migrations.RunPython.noop),
    ]
