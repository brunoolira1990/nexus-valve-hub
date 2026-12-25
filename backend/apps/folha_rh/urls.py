"""Rotas REST do Módulo 12 — Folha / RH (/api/rh/)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BeneficioViewSet,
    FeriasViewSet,
    FolhaMensalViewSet,
    HoleriteViewSet,
    MeusHoleritesView,
    ObrigacaoRhViewSet,
    PainelRhView,
    ProvisaoRhViewSet,
    RegistroPontoViewSet,
    RubricaViewSet,
    TabelaLegalViewSet,
    VinculoEmpregoViewSet,
)

router = DefaultRouter()
router.register(r'vinculos', VinculoEmpregoViewSet, basename='rh-vinculo')
router.register(r'rubricas', RubricaViewSet, basename='rh-rubrica')
router.register(r'tabelas-legais', TabelaLegalViewSet, basename='rh-tabela-legal')
router.register(r'folhas', FolhaMensalViewSet, basename='rh-folha')
router.register(r'holerites', HoleriteViewSet, basename='rh-holerite')
router.register(r'ferias', FeriasViewSet, basename='rh-ferias')
router.register(r'ponto', RegistroPontoViewSet, basename='rh-ponto')
router.register(r'beneficios', BeneficioViewSet, basename='rh-beneficio')
router.register(r'provisoes', ProvisaoRhViewSet, basename='rh-provisao')
router.register(r'obrigacoes', ObrigacaoRhViewSet, basename='rh-obrigacao')

urlpatterns = [
    path('painel/', PainelRhView.as_view(), name='rh-painel'),
    path('meus-holerites/', MeusHoleritesView.as_view(), name='rh-meus-holerites'),
    path('', include(router.urls)),
]
