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
    NFeSaida = apps.get_model('fiscal', 'NFeSaida')
    # NF-e herda do pedido de venda vinculado quando houver; fallback = Nexus.
    restantes = []
    for nf in NFeSaida.objects.filter(empresa_emitente__isnull=True):
        alvo = None
        pedido = getattr(nf, 'pedido_venda', None)
        if pedido is not None and pedido.empresa_emitente_id:
            alvo = pedido.empresa_emitente_id
        if alvo:
            NFeSaida.objects.filter(pk=nf.pk).update(empresa_emitente_id=alvo)
        else:
            restantes.append(nf.pk)
    if restantes:
        NFeSaida.objects.filter(pk__in=restantes).update(empresa_emitente_id=nexus_pk)


class Migration(migrations.Migration):
    dependencies = [
        ('fiscal', '0089_guia_difal_sp_es_confirmados'),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
