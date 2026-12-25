# Redesenho Fiscal Onda 2: MDF-e (documento que faltava no módulo).
from decimal import Decimal

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import apps.core.empresa_escopo


class Migration(migrations.Migration):

    dependencies = [
        ('cadastros', '0021_cadastros_redesenho_onda2'),
        ('fiscal', '0094_estoquebarra_empresa_nfeentrada_empresa_destinataria_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Mdfe',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('numero', models.CharField(blank=True, max_length=16)),
                ('serie', models.CharField(blank=True, max_length=4)),
                ('chave_acesso', models.CharField(blank=True, db_index=True, max_length=44)),
                ('status', models.CharField(choices=[('RASCUNHO', 'Rascunho'), ('AUTORIZADO', 'Autorizado'), ('ENCERRADO', 'Encerrado'), ('CANCELADO', 'Cancelado')], db_index=True, default='RASCUNHO', max_length=16)),
                ('data_emissao', models.DateField(blank=True, db_index=True, null=True)),
                ('uf_inicio', models.CharField(blank=True, max_length=2)),
                ('uf_fim', models.CharField(blank=True, max_length=2)),
                ('municipio_inicio', models.CharField(blank=True, max_length=120)),
                ('municipio_fim', models.CharField(blank=True, max_length=120)),
                ('placa_veiculo', models.CharField(blank=True, max_length=16)),
                ('motorista_nome', models.CharField(blank=True, max_length=160)),
                ('motorista_cpf', models.CharField(blank=True, max_length=11)),
                ('valor_carga', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14)),
                ('peso_bruto_kg', models.DecimalField(decimal_places=3, default=Decimal('0'), max_digits=14)),
                ('quantidade_documentos', models.PositiveIntegerField(default=0)),
                ('chaves_nfe_vinculadas', models.JSONField(blank=True, default=list)),
                ('chaves_cte_vinculadas', models.JSONField(blank=True, default=list)),
                ('protocolo_autorizacao', models.CharField(blank=True, max_length=30)),
                ('protocolo_encerramento', models.CharField(blank=True, max_length=30)),
                ('encerrado_em', models.DateTimeField(blank=True, null=True)),
                ('cancelado_em', models.DateTimeField(blank=True, null=True)),
                ('motivo_cancelamento', models.CharField(blank=True, max_length=255)),
                ('xml_importado', models.TextField(blank=True)),
                ('observacoes', models.TextField(blank=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('criado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='mdfes_criados', to=settings.AUTH_USER_MODEL)),
                ('empresa', models.ForeignKey(default=apps.core.empresa_escopo.empresa_padrao_pk, on_delete=django.db.models.deletion.PROTECT, related_name='mdfes', to='cadastros.empresa')),
            ],
            options={
                'verbose_name': 'MDF-e',
                'verbose_name_plural': 'MDF-e',
                'ordering': ['-data_emissao', '-id'],
                'constraints': [models.UniqueConstraint(condition=models.Q(('chave_acesso__gt', '')), fields=('empresa', 'chave_acesso'), name='mdfe_empresa_chave_unica')],
            },
        ),
    ]
