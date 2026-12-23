# Vendedor externo (Onda 2, Modulo 4): tipo/comissao/empresa no
# Vendedor + carteira de clientes. Campos novos com default seguro:
# todo vendedor existente nasce INTERNO, comissao 0, sem empresa.

from decimal import Decimal

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('comercial', '0050_empresa_multiempresa_obrigatoria'),
    ]

    operations = [
        migrations.AddField(
            model_name='vendedor',
            name='tipo',
            field=models.CharField(
                choices=[('INTERNO', 'Interno'), ('EXTERNO', 'Externo')],
                db_index=True,
                default='INTERNO',
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name='vendedor',
            name='comissao_percentual',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0'),
                help_text='Percentual de comissão sobre o valor faturado (sem frete).',
                max_digits=5,
            ),
        ),
        migrations.AddField(
            model_name='vendedor',
            name='empresa',
            field=models.ForeignKey(
                blank=True,
                help_text='Empresa do vendedor (escopo M1); vazio = legado/sem recorte.',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='vendedores',
                to='cadastros.empresa',
            ),
        ),
        migrations.CreateModel(
            name='CarteiraCliente',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True, primary_key=True, serialize=False,
                    verbose_name='ID',
                )),
                ('ativo', models.BooleanField(default=True)),
                ('desde', models.DateField(auto_now_add=True)),
                ('observacoes', models.TextField(blank=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('cliente', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='carteira_vendedores',
                    to='cadastros.cliente',
                )),
                ('vendedor', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='carteira',
                    to='comercial.vendedor',
                )),
            ],
            options={
                'verbose_name': 'Cliente da carteira',
                'verbose_name_plural': 'Carteiras de clientes',
                'ordering': ['cliente__razao_social'],
                'constraints': [
                    models.UniqueConstraint(
                        fields=('vendedor', 'cliente'),
                        name='carteira_vendedor_cliente_unico',
                    ),
                ],
            },
        ),
    ]
