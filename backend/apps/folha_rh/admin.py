from django.contrib import admin

from .models import (
    Beneficio,
    Ferias,
    FolhaMensal,
    Holerite,
    ObrigacaoRh,
    ProvisaoRh,
    RegistroPonto,
    Rubrica,
    TabelaLegal,
    VinculoEmprego,
)

for modelo in (
    TabelaLegal, VinculoEmprego, Rubrica, FolhaMensal, Holerite, Ferias,
    RegistroPonto, Beneficio, ProvisaoRh, ObrigacaoRh,
):
    admin.site.register(modelo)
