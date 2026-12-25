import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import apps.core.empresa_escopo


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ('cadastros', '0021_cadastros_redesenho_onda2'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='ItemChecklistContador',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ano', models.PositiveIntegerField()),
                ('mes', models.PositiveSmallIntegerField()),
                ('codigo', models.CharField(db_index=True, max_length=48)),
                ('titulo', models.CharField(max_length=255)),
                ('descricao', models.CharField(blank=True, max_length=512)),
                ('categoria', models.CharField(choices=[('DOCUMENTOS', 'Documentos fiscais'), ('FISCAL', 'Fiscal / apuração'), ('CONTABIL', 'Contábil'), ('FINANCEIRO', 'Financeiro'), ('ENTREGA', 'Entrega ao contador')], default='DOCUMENTOS', max_length=24)),
                ('responsavel', models.CharField(choices=[('INTERNO', 'Interno (Nexus)'), ('CONTADOR', 'Contador externo')], default='INTERNO', max_length=16)),
                ('prazo', models.DateField(blank=True, null=True)),
                ('status', models.CharField(choices=[('PENDENTE', 'Pendente'), ('EM_ANDAMENTO', 'Em andamento'), ('CONCLUIDO', 'Concluído'), ('NAO_APLICAVEL', 'Não se aplica')], db_index=True, default='PENDENTE', max_length=16)),
                ('observacao', models.CharField(blank=True, max_length=512)),
                ('concluido_em', models.DateTimeField(blank=True, null=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('concluido_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='itens_checklist_concluidos', to=settings.AUTH_USER_MODEL)),
                ('empresa', models.ForeignKey(default=apps.core.empresa_escopo.empresa_padrao_pk, on_delete=django.db.models.deletion.PROTECT, related_name='itens_checklist_contador', to='cadastros.empresa')),
            ],
            options={
                'ordering': ['ano', 'mes', 'categoria', 'codigo'],
                'constraints': [models.UniqueConstraint(fields=('empresa', 'ano', 'mes', 'codigo'), name='uniq_checklist_contador_competencia')],
            },
        ),
        migrations.CreateModel(
            name='RegistroContador',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('empresas_ids', models.JSONField(blank=True, default=list)),
                ('tipo', models.CharField(choices=[('PACOTE_FECHAMENTO', 'Pacote de fechamento do mês'), ('XMLS', 'Exportação de XMLs'), ('RELATORIO', 'Relatório'), ('ENVIO_MANUAL', 'Envio manual registrado')], db_index=True, max_length=24)),
                ('canal', models.CharField(choices=[('DOWNLOAD', 'Download no ERP'), ('EMAIL', 'E-mail'), ('WHATSAPP', 'WhatsApp'), ('PORTAL', 'Portal do contador'), ('OUTRO', 'Outro')], default='DOWNLOAD', max_length=16)),
                ('ano', models.PositiveIntegerField(blank=True, null=True)),
                ('mes', models.PositiveSmallIntegerField(blank=True, null=True)),
                ('periodo_inicio', models.DateField(blank=True, null=True)),
                ('periodo_fim', models.DateField(blank=True, null=True)),
                ('nome_arquivo', models.CharField(blank=True, max_length=255)),
                ('tamanho_bytes', models.PositiveBigIntegerField(default=0)),
                ('total_arquivos', models.PositiveIntegerField(default=0)),
                ('sha256', models.CharField(blank=True, max_length=64)),
                ('destinatario', models.CharField(blank=True, max_length=255)),
                ('observacao', models.CharField(blank=True, max_length=512)),
                ('filtros_json', models.JSONField(blank=True, default=dict)),
                ('criado_em', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('empresa', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='registros_contador', to='cadastros.empresa')),
                ('usuario', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='registros_contador', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-criado_em', '-id'],
            },
        ),
    ]
