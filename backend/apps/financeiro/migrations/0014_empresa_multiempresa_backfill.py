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
    Conta = apps.get_model('financeiro', 'ContaFinanceira')
    Titulo = apps.get_model('financeiro', 'TituloFinanceiro')
    Credito = apps.get_model('financeiro', 'CreditoFinanceiro')
    Baixa = apps.get_model('financeiro', 'BaixaFinanceira')
    Parcela = apps.get_model('financeiro', 'ParcelaFinanceira')
    Rateio = apps.get_model('financeiro', 'RateioFinanceiro')
    Extrato = apps.get_model('financeiro', 'ExtratoBancario')
    LancExtrato = apps.get_model('financeiro', 'LancamentoExtrato')

    Conta.objects.filter(empresa__isnull=True).update(empresa_id=nexus_pk)
    Titulo.objects.filter(empresa__isnull=True).update(empresa_id=nexus_pk)
    Credito.objects.filter(empresa__isnull=True).update(empresa_id=nexus_pk)
    Extrato.objects.filter(empresa__isnull=True).update(empresa_id=nexus_pk)

    # Derivados herdam da entidade-mae; fallback = empresa Nexus.
    for baixa in Baixa.objects.filter(empresa__isnull=True).select_related('titulo', 'conta_financeira', 'credito'):
        alvo = (
            (baixa.titulo.empresa_id if baixa.titulo_id else None)
            or (baixa.conta_financeira.empresa_id if baixa.conta_financeira_id else None)
            or (baixa.credito.empresa_id if baixa.credito_id else None)
            or nexus_pk
        )
        Baixa.objects.filter(pk=baixa.pk).update(empresa_id=alvo)
    for parcela in Parcela.objects.filter(empresa__isnull=True).select_related('titulo'):
        alvo = (parcela.titulo.empresa_id if parcela.titulo_id else None) or nexus_pk
        Parcela.objects.filter(pk=parcela.pk).update(empresa_id=alvo)
    for rateio in Rateio.objects.filter(empresa__isnull=True).select_related('titulo'):
        alvo = (rateio.titulo.empresa_id if rateio.titulo_id else None) or nexus_pk
        Rateio.objects.filter(pk=rateio.pk).update(empresa_id=alvo)
    for lanc in LancExtrato.objects.filter(empresa__isnull=True).select_related('extrato'):
        alvo = (lanc.extrato.empresa_id if lanc.extrato_id else None) or nexus_pk
        LancExtrato.objects.filter(pk=lanc.pk).update(empresa_id=alvo)


class Migration(migrations.Migration):
    dependencies = [
        ('financeiro', '0013_empresa_multiempresa_null'),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
