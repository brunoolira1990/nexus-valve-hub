# Seed das tabelas legais 2025 e rubricas padrão (Módulo 12 — Folha/RH).
# Dados congelados na migration; o service também garante o seed de forma
# idempotente (garantir_tabelas_legais/garantir_rubricas) para bases novas.

from datetime import date

from django.db import migrations

OBSERVACAO = 'conferir tabela vigente — cálculo gerencial'

TABELAS = {
    'INSS': {
        'faixas': [
            {'ate': '1518.00', 'aliquota': '7.5'},
            {'ate': '2793.88', 'aliquota': '9'},
            {'ate': '4190.83', 'aliquota': '12'},
            {'ate': '8157.41', 'aliquota': '14'},
        ],
        'parametros': {},
    },
    'IRRF': {
        'faixas': [
            {'ate': '2428.80', 'aliquota': '0', 'deducao': '0'},
            {'ate': '2826.65', 'aliquota': '7.5', 'deducao': '182.16'},
            {'ate': '3751.05', 'aliquota': '15', 'deducao': '394.16'},
            {'ate': '4664.68', 'aliquota': '22.5', 'deducao': '675.49'},
            {'ate': None, 'aliquota': '27.5', 'deducao': '908.73'},
        ],
        'parametros': {'dependente': '189.59', 'desconto_simplificado': '607.20'},
    },
    'FGTS': {
        'faixas': [],
        'parametros': {'aliquota': '8', 'aprendiz': '2'},
    },
    'PARAMETROS': {
        'faixas': [],
        'parametros': {
            'inss_patronal': '20',
            'rat': '2',
            'terceiros': '5.8',
            'multa_fgts': '40',
            'hora_extra': '50',
            'adicional_noturno': '20',
            'adiantamento_percentual': '40',
        },
    },
}

RUBRICAS = [
    ('SALARIO', 'Salário', 'PROVENTO', True, True, True),
    ('HORA_EXTRA', 'Hora extra', 'PROVENTO', True, True, True),
    ('ADICIONAL_NOTURNO', 'Adicional noturno', 'PROVENTO', True, True, True),
    ('FERIAS', 'Férias', 'PROVENTO', True, True, True),
    ('TERCO_FERIAS', 'Terço constitucional de férias', 'PROVENTO', True, True, True),
    ('DECIMO_TERCEIRO', '13º salário', 'PROVENTO', True, True, True),
    ('AVISO_PREVIO', 'Aviso prévio indenizado', 'PROVENTO', False, False, True),
    ('INSS', 'INSS', 'DESCONTO', False, False, False),
    ('IRRF', 'IRRF', 'DESCONTO', False, False, False),
    ('FGTS', 'FGTS (depósito — memo)', 'DESCONTO', False, False, False),
    ('VT_DESCONTO', 'Vale-transporte (desconto)', 'DESCONTO', False, False, False),
    ('VR_DESCONTO', 'Vale-refeição/alimentação (desconto)', 'DESCONTO', False, False, False),
    ('PLANO_SAUDE', 'Plano de saúde (desconto)', 'DESCONTO', False, False, False),
    ('FALTA', 'Faltas/atrasos', 'DESCONTO', True, True, True),
    ('ADIANTAMENTO', 'Adiantamento salarial', 'DESCONTO', False, False, False),
]


def seed(apps, schema_editor):
    TabelaLegal = apps.get_model('folha_rh', 'TabelaLegal')
    Rubrica = apps.get_model('folha_rh', 'Rubrica')
    for tipo, dados in TABELAS.items():
        TabelaLegal.objects.get_or_create(
            tipo=tipo,
            vigencia_inicio=date(2025, 1, 1),
            defaults={
                'faixas': dados['faixas'],
                'parametros': dados['parametros'],
                'observacao': OBSERVACAO,
            },
        )
    for codigo, nome, tipo, inss, irrf, fgts in RUBRICAS:
        Rubrica.objects.get_or_create(
            codigo=codigo,
            defaults={
                'nome': nome,
                'tipo': tipo,
                'incide_inss': inss,
                'incide_irrf': irrf,
                'incide_fgts': fgts,
            },
        )


def unseed(apps, schema_editor):
    TabelaLegal = apps.get_model('folha_rh', 'TabelaLegal')
    Rubrica = apps.get_model('folha_rh', 'Rubrica')
    TabelaLegal.objects.filter(
        tipo__in=list(TABELAS), vigencia_inicio=date(2025, 1, 1),
    ).delete()
    Rubrica.objects.filter(codigo__in=[r[0] for r in RUBRICAS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('folha_rh', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
