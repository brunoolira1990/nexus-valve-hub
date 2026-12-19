# Códigos de receita SP/ES confirmados em fonte oficial (18/12/2026):
# reespelha a tabela em código (fonte de verdade) nas linhas do banco.

from django.db import migrations


def popular_config_ufs(apps, schema_editor):
    """Repopula as 27 UFs a partir da tabela em código (fonte de verdade)."""
    from apps.fiscal.guia_difal_config_uf import CONFIG_PADRAO_POR_UF

    Config = apps.get_model('fiscal', 'ConfiguracaoGuiaDifalUf')
    for cfg in CONFIG_PADRAO_POR_UF.values():
        Config.objects.update_or_create(uf=cfg['uf'], defaults=cfg)


class Migration(migrations.Migration):

    dependencies = [
        ('fiscal', '0088_guias_difal_fcp_etapa4'),
    ]

    operations = [
        migrations.RunPython(popular_config_ufs, migrations.RunPython.noop),
    ]
