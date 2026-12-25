from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.emails.views import (
    AdminCaixasView,
    AdminCaixaApagarView,
    AdminCaixaSenhaView,
    AdminRedirecionamentoApagarView,
    AdminRedirecionamentosView,
    AdminStatusView,
    AnexoDownloadView,
    CaixaEmailViewSet,
    EnviarEmailView,
    MensagemAcaoView,
    MensagemDetalheView,
    MensagensView,
    PastasView,
    RascunhoEmailView,
    ResumoEmailsView,
)

router = DefaultRouter()
router.register(r'caixas', CaixaEmailViewSet, basename='emails-caixa')

urlpatterns = [
    path('resumo/', ResumoEmailsView.as_view(), name='emails-resumo'),
    path('mensagens/', MensagensView.as_view(), name='emails-mensagens'),
    path('caixas/<int:caixa_id>/pastas/', PastasView.as_view(), name='emails-pastas'),
    path(
        'caixas/<int:caixa_id>/mensagens/<str:uid>/',
        MensagemDetalheView.as_view(), name='emails-mensagem',
    ),
    path(
        'caixas/<int:caixa_id>/mensagens/<str:uid>/acao/',
        MensagemAcaoView.as_view(), name='emails-mensagem-acao',
    ),
    path(
        'caixas/<int:caixa_id>/mensagens/<str:uid>/anexos/<int:indice>/',
        AnexoDownloadView.as_view(), name='emails-anexo',
    ),
    path('enviar/', EnviarEmailView.as_view(), name='emails-enviar'),
    path('rascunho/', RascunhoEmailView.as_view(), name='emails-rascunho'),
    path('admin/status/', AdminStatusView.as_view(), name='emails-admin-status'),
    path('admin/caixas/', AdminCaixasView.as_view(), name='emails-admin-caixas'),
    path('admin/caixas/senha/', AdminCaixaSenhaView.as_view(), name='emails-admin-senha'),
    path('admin/caixas/apagar/', AdminCaixaApagarView.as_view(), name='emails-admin-apagar'),
    path(
        'admin/redirecionamentos/', AdminRedirecionamentosView.as_view(),
        name='emails-admin-redirecionamentos',
    ),
    path(
        'admin/redirecionamentos/apagar/', AdminRedirecionamentoApagarView.as_view(),
        name='emails-admin-redirecionamento-apagar',
    ),
    path('', include(router.urls)),
]
