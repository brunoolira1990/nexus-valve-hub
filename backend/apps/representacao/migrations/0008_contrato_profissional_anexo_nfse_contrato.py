# Onda 2, Módulo 6 — contrato de representação profissional:
# objeto/território/exclusividade/assinatura/renovação/rescisão/foro,
# anexos do documento assinado e vínculo direto NFS-e <-> contrato.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('representacao', '0007_nfsecomissao_vendedor'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='contratorepresentacao',
            name='objeto',
            field=models.TextField(
                blank=True,
                help_text='Objeto do contrato e linhas de produto representadas.',
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='territorio',
            field=models.CharField(
                blank=True,
                help_text='Território/região de atuação (ex.: Grande São Paulo e interior).',
                max_length=255,
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='ufs_atendidas',
            field=models.JSONField(
                blank=True,
                default=list,
                help_text='UFs atendidas (lista de siglas, ex.: ["SP", "RJ"]).',
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='exclusividade',
            field=models.BooleanField(
                default=False,
                help_text='Representação exclusiva no território/linhas do objeto.',
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='data_assinatura',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='renovacao_automatica',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='renovacao_prazo_meses',
            field=models.PositiveSmallIntegerField(
                blank=True,
                help_text='Prazo de cada renovação, em meses, quando automática.',
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='aviso_previo_rescisao_dias',
            field=models.PositiveSmallIntegerField(
                blank=True,
                help_text='Aviso prévio para rescisão sem justa causa, em dias.',
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='condicoes_rescisao',
            field=models.TextField(
                blank=True,
                help_text='Condições de rescisão, multa e comissões após o término.',
            ),
        ),
        migrations.AddField(
            model_name='contratorepresentacao',
            name='foro',
            field=models.CharField(
                blank=True,
                help_text='Foro/comarca eleito para disputas do contrato.',
                max_length=255,
            ),
        ),
        migrations.AddField(
            model_name='nfsecomissao',
            name='contrato',
            field=models.ForeignKey(
                blank=True,
                help_text=(
                    'Contrato de representação que originou a comissão/NFS-e '
                    '(rastreabilidade contrato <-> fechamento <-> NFS-e).'
                ),
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='nfses_comissao',
                to='representacao.contratorepresentacao',
            ),
        ),
        migrations.CreateModel(
            name='AnexoContratoRepresentacao',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('tipo', models.CharField(choices=[('CONTRATO_ASSINADO', 'Contrato assinado'), ('ADITIVO', 'Aditivo contratual'), ('OUTRO', 'Outro documento')], default='CONTRATO_ASSINADO', max_length=24)),
                ('descricao', models.CharField(blank=True, max_length=255)),
                ('arquivo', models.FileField(upload_to='representacao/contratos/%Y/%m/')),
                ('nome_original', models.CharField(blank=True, max_length=255)),
                ('tamanho_bytes', models.PositiveBigIntegerField(default=0)),
                ('content_type', models.CharField(blank=True, max_length=120)),
                ('criado_em', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('contrato', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='anexos', to='representacao.contratorepresentacao')),
                ('enviado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='anexos_contrato_rep_enviados', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Anexo de contrato de representação',
                'verbose_name_plural': 'Anexos de contratos de representação',
                'ordering': ['-criado_em', '-id'],
            },
        ),
    ]
