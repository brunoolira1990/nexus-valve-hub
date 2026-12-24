# Onda 2, Módulo 6 — cadastro de países/estados (referência
# geográfica) com seed do Brasil e das 27 UFs (códigos IBGE).
# Antes não existia tabela de país/estado no ERP: só a constante
# UFS (siglas) no frontend — por isso a busca de UF/território na
# tela de contrato não retornava nada.

from django.db import migrations, models
import django.db.models.deletion

ESTADOS_BRASIL = [
    ('AC', 'Acre', '12'), ('AL', 'Alagoas', '27'), ('AP', 'Amapá', '16'),
    ('AM', 'Amazonas', '13'), ('BA', 'Bahia', '29'), ('CE', 'Ceará', '23'),
    ('DF', 'Distrito Federal', '53'), ('ES', 'Espírito Santo', '32'),
    ('GO', 'Goiás', '52'), ('MA', 'Maranhão', '21'), ('MT', 'Mato Grosso', '51'),
    ('MS', 'Mato Grosso do Sul', '50'), ('MG', 'Minas Gerais', '31'),
    ('PA', 'Pará', '15'), ('PB', 'Paraíba', '25'), ('PR', 'Paraná', '41'),
    ('PE', 'Pernambuco', '26'), ('PI', 'Piauí', '22'), ('RJ', 'Rio de Janeiro', '33'),
    ('RN', 'Rio Grande do Norte', '24'), ('RS', 'Rio Grande do Sul', '43'),
    ('RO', 'Rondônia', '11'), ('RR', 'Roraima', '14'), ('SC', 'Santa Catarina', '42'),
    ('SP', 'São Paulo', '35'), ('SE', 'Sergipe', '28'), ('TO', 'Tocantins', '17'),
]


def seed_brasil(apps, schema_editor):
    Pais = apps.get_model('cadastros', 'Pais')
    Estado = apps.get_model('cadastros', 'Estado')
    brasil, _ = Pais.objects.get_or_create(
        codigo_iso='BR', defaults={'nome': 'Brasil', 'codigo_ibge': '1058'}
    )
    for sigla, nome, ibge in ESTADOS_BRASIL:
        Estado.objects.get_or_create(
            pais=brasil, sigla=sigla,
            defaults={'nome': nome, 'codigo_ibge': ibge},
        )


def unseed_brasil(apps, schema_editor):
    Pais = apps.get_model('cadastros', 'Pais')
    Pais.objects.filter(codigo_iso='BR').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('cadastros', '0018_alter_colaborador_options_colaborador_bairro_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='Pais',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nome', models.CharField(max_length=120, unique=True)),
                ('codigo_iso', models.CharField(help_text='ISO 3166-1 alfa-2/3.', max_length=3, unique=True)),
                ('codigo_ibge', models.CharField(blank=True, max_length=4)),
                ('ativo', models.BooleanField(db_index=True, default=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
            ],
            options={'ordering': ['nome'], 'verbose_name': 'País', 'verbose_name_plural': 'Países'},
        ),
        migrations.CreateModel(
            name='Estado',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nome', models.CharField(max_length=120)),
                ('sigla', models.CharField(db_index=True, max_length=3)),
                ('codigo_ibge', models.CharField(blank=True, max_length=4)),
                ('ativo', models.BooleanField(db_index=True, default=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('pais', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='estados', to='cadastros.pais')),
            ],
            options={
                'ordering': ['pais__nome', 'nome'],
                'verbose_name': 'Estado (UF)',
                'verbose_name_plural': 'Estados (UFs)',
                'constraints': [models.UniqueConstraint(fields=['pais', 'sigla'], name='cad_estado_pais_sigla_uniq')],
            },
        ),
        migrations.RunPython(seed_brasil, unseed_brasil),
    ]
