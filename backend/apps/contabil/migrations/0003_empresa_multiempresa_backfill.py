# Multiempresa (Onda 2, Modulo 1) — gerado manualmente seguindo o padrao da spec:
# campo nasce null -> backfill (data migration) -> campo obrigatorio.

from django.db import migrations

def empresa_nexus_pk(apps):
    """Empresa operante: CNPJ da Nexus (normalizado); senao, menor pk."""
    import re

    Empresa = apps.get_model('cadastros', 'Empresa')
    for emp in Empresa.objects.order_by('pk').only('pk', 'cnpj'):
        if re.sub(r'\D', '', emp.cnpj or '') == '03999102000150':
            return emp.pk
    primeira = Empresa.objects.order_by('pk').first()
    return primeira.pk if primeira else None



def backfill(apps, schema_editor):
    nexus_pk = empresa_nexus_pk(apps)
    if nexus_pk is None:
        return
    Lancamento = apps.get_model('contabil', 'Lancamento')
    Lancamento.objects.filter(empresa__isnull=True).update(empresa_id=nexus_pk)


class Migration(migrations.Migration):
    dependencies = [
        ('contabil', '0002_empresa_multiempresa_null'),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
