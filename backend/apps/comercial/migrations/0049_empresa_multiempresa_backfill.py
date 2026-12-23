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
    Proposta = apps.get_model('comercial', 'Proposta')
    PedidoVenda = apps.get_model('comercial', 'PedidoVenda')
    Proposta.objects.filter(empresa_emitente__isnull=True).update(empresa_emitente_id=nexus_pk)
    # Pedido herda da proposta quando houver; fallback = Nexus.
    for pedido in PedidoVenda.objects.filter(empresa_emitente__isnull=True).select_related('proposta'):
        alvo = (pedido.proposta.empresa_emitente_id if pedido.proposta_id else None) or nexus_pk
        PedidoVenda.objects.filter(pk=pedido.pk).update(empresa_emitente_id=alvo)


class Migration(migrations.Migration):
    dependencies = [
        ('comercial', '0048_proposta_oportunidade'),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
