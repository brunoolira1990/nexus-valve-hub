from django.urls import path

from apps.auditoria.views import (
    AuditoriaCapacidadeView,
    AuditoriaEventoDetalheView,
    AuditoriaEventosView,
    AuditoriaFiltrosView,
    AuditoriaObjetoHistoricoView,
)

urlpatterns = [
    path('capacidade/', AuditoriaCapacidadeView.as_view(), name='auditoria-capacidade'),
    # Módulo Auditoria (leitura central): lista com filtros, opções e detalhe.
    path('eventos/', AuditoriaEventosView.as_view(), name='auditoria-eventos'),
    path(
        'eventos/<int:evento_id>/',
        AuditoriaEventoDetalheView.as_view(),
        name='auditoria-evento-detalhe',
    ),
    path('filtros/', AuditoriaFiltrosView.as_view(), name='auditoria-filtros'),
    # slug restringe caracteres; entidades fora do MVP retornam 404 na view.
    path(
        'objetos/<slug:app_label>/<slug:model_name>/<int:object_id>/',
        AuditoriaObjetoHistoricoView.as_view(),
        name='auditoria-objeto-historico',
    ),
]
