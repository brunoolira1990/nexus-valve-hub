from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core'
    verbose_name = 'Core'

    def ready(self):
        # RBAC (Onda 2, Modulo 2): signals que mantem o estado de
        # acesso memoizado na instancia do usuario.
        from apps.core.rbac import registrar_signals_rbac

        registrar_signals_rbac()
