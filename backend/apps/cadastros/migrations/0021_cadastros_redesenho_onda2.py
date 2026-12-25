from decimal import Decimal

import django.contrib.postgres.fields
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


import apps.cadastros.models


class Migration(migrations.Migration):
    dependencies = [
        ('cadastros', '0020_estado_regiao_seed'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(model_name='empresa', name='ativo', field=models.BooleanField(default=True)),
        migrations.AddField(model_name='empresa', name='motivo_inativacao', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='empresa', name='inativado_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='cliente', name='motivo_bloqueio', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='cliente', name='motivo_inativacao', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='cliente', name='inativado_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='cliente', name='criado_em', field=models.DateTimeField(auto_now_add=True, blank=True, null=True)),
        migrations.AddField(model_name='cliente', name='atualizado_em', field=models.DateTimeField(auto_now=True, blank=True, null=True)),
        migrations.AddField(model_name='fornecedor', name='motivo_inativacao', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='fornecedor', name='inativado_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='fornecedor', name='criado_em', field=models.DateTimeField(auto_now_add=True, blank=True, null=True)),
        migrations.AddField(model_name='fornecedor', name='atualizado_em', field=models.DateTimeField(auto_now=True, blank=True, null=True)),
        migrations.AddField(model_name='transportadora', name='motivo_inativacao', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='transportadora', name='inativado_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='transportadora', name='criado_em', field=models.DateTimeField(auto_now_add=True, blank=True, null=True)),
        migrations.AddField(model_name='transportadora', name='atualizado_em', field=models.DateTimeField(auto_now=True, blank=True, null=True)),
        migrations.CreateModel(
            name='ClienteEmpresa',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ativo', models.BooleanField(default=True)),
                ('limite_credito', models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True)),
                ('condicao_pagamento_texto', models.CharField(blank=True, max_length=120)),
                ('dias_parcelas', django.contrib.postgres.fields.ArrayField(base_field=models.IntegerField(), blank=True, default=apps.cadastros.models._default_dias_parcelas, size=None)),
                ('vendedor_padrao', models.CharField(blank=True, max_length=100)),
                ('desconto_percentual', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=6)),
                ('bloqueado', models.BooleanField(default=False)),
                ('motivo_bloqueio', models.CharField(blank=True, max_length=255)),
                ('observacoes', models.TextField(blank=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('cliente', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='vinculos_empresa', to='cadastros.cliente')),
                ('empresa', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='clientes_vinculados', to='cadastros.empresa')),
            ],
            options={'ordering': ['empresa__razao_social']},
        ),
        migrations.CreateModel(
            name='FornecedorEmpresa',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ativo', models.BooleanField(default=True)),
                ('condicao_pagamento_texto', models.CharField(blank=True, max_length=120)),
                ('dias_parcelas', django.contrib.postgres.fields.ArrayField(base_field=models.IntegerField(), blank=True, default=apps.cadastros.models._default_dias_parcelas, size=None)),
                ('prazo_entrega', models.IntegerField(blank=True, null=True)),
                ('observacoes', models.TextField(blank=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('empresa', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='fornecedores_vinculados', to='cadastros.empresa')),
                ('fornecedor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='vinculos_empresa', to='cadastros.fornecedor')),
            ],
            options={'ordering': ['empresa__razao_social']},
        ),
        migrations.CreateModel(
            name='TransportadoraEmpresa',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ativo', models.BooleanField(default=True)),
                ('valor_km', models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ('observacoes', models.TextField(blank=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('empresa', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='transportadoras_vinculadas', to='cadastros.empresa')),
                ('transportadora', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='vinculos_empresa', to='cadastros.transportadora')),
            ],
            options={'ordering': ['empresa__razao_social']},
        ),
        migrations.CreateModel(
            name='AvaliacaoFornecedor',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('qualidade', models.PositiveSmallIntegerField(default=0)),
                ('prazo', models.PositiveSmallIntegerField(default=0)),
                ('preco', models.PositiveSmallIntegerField(default=0)),
                ('observacao', models.TextField(blank=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('avaliado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ('empresa', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='avaliacoes_fornecedor', to='cadastros.empresa')),
                ('fornecedor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='avaliacoes', to='cadastros.fornecedor')),
            ],
            options={'ordering': ['-criado_em', '-id']},
        ),
        migrations.AddConstraint(model_name='clienteempresa', constraint=models.UniqueConstraint(fields=('cliente', 'empresa'), name='uniq_cliente_empresa')),
        migrations.AddConstraint(model_name='fornecedorempresa', constraint=models.UniqueConstraint(fields=('fornecedor', 'empresa'), name='uniq_fornecedor_empresa')),
        migrations.AddConstraint(model_name='transportadoraempresa', constraint=models.UniqueConstraint(fields=('transportadora', 'empresa'), name='uniq_transportadora_empresa')),
    ]
