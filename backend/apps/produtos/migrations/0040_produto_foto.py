from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('produtos', '0039_produto_codigo_completo_unique_nao_vazio'),
    ]

    operations = [
        migrations.AddField(
            model_name='produto',
            name='foto',
            field=models.ImageField(
                blank=True,
                help_text='Foto do produto exibida na proposta (tela e PDF).',
                null=True,
                upload_to='produtos/fotos/',
            ),
        ),
    ]
