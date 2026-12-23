# Multiempresa (Onda 2, Modulo 1) — gerado manualmente seguindo o padrao da spec:
# campo nasce null -> backfill (data migration) -> campo obrigatorio.

from django.db import migrations, models
import django.db.models.deletion

from apps.core.empresa_escopo import empresa_padrao_pk


def campo_empresa(related_name):
    return models.ForeignKey(
        'cadastros.Empresa',
        blank=True,
        default=empresa_padrao_pk,
        null=True,
        on_delete=django.db.models.deletion.PROTECT,
        related_name=related_name,
    )


class Migration(migrations.Migration):
    dependencies = [
        ('cadastros', '0018_alter_colaborador_options_colaborador_bairro_and_more'),
        ('financeiro', '0012_guias_difal_fcp_etapa4'),
    ]

    operations = [
        migrations.AddField(model_name='contafinanceira', name='empresa', field=campo_empresa('contas_financeiras')),
        migrations.AddField(model_name='titulofinanceiro', name='empresa', field=campo_empresa('titulos_financeiros')),
        migrations.AddField(model_name='creditofinanceiro', name='empresa', field=campo_empresa('creditos_financeiros')),
        migrations.AddField(model_name='baixafinanceira', name='empresa', field=campo_empresa('baixas_financeiras')),
        migrations.AddField(model_name='parcelafinanceira', name='empresa', field=campo_empresa('parcelas_financeiras')),
        migrations.AddField(model_name='rateiofinanceiro', name='empresa', field=campo_empresa('rateios_financeiros')),
        migrations.AddField(model_name='extratobancario', name='empresa', field=campo_empresa('extratos_bancarios')),
        migrations.AddField(model_name='lancamentoextrato', name='empresa', field=campo_empresa('lancamentos_extrato')),
    ]
