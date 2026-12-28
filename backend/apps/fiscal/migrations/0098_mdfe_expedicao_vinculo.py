from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    """Fase 2 do redesenho fiscal: MDF-e ligado à expedição/motorista."""

    dependencies = [
        ('expedicao', '0012_coordenada_endereco_melhor_rota'),
        ('fiscal', '0097_alter_movimentacaoestoquemanual_tipo_ordemcorte_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='mdfe',
            name='expedicao',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='mdfes',
                to='expedicao.expedicao',
            ),
        ),
    ]
