from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('expedicao', '0011_motorista_pedagio_combustivel_odometro'),
    ]

    operations = [
        migrations.CreateModel(
            name='CoordenadaEndereco',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('chave', models.CharField(db_index=True, max_length=64, unique=True)),
                ('endereco', models.CharField(max_length=512)),
                ('latitude', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('longitude', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('fonte', models.CharField(blank=True, choices=[('endereco', 'Endereço localizado no mapa'), ('bairro', 'Centro do bairro'), ('estimativa', 'Estimativa pela faixa de CEP/cidade')], max_length=16)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Coordenada de endereço',
                'verbose_name_plural': 'Coordenadas de endereços',
                'ordering': ['endereco'],
            },
        ),
    ]
