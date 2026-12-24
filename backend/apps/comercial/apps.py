from django.apps import AppConfig


class ComercialConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.comercial'
    verbose_name = 'Comercial'

    def ready(self):
        # Vendedor externo (Onda 2, M4/M8): cache memoizado no usuário.
        from apps.comercial.vendedor_externo import (
            registrar_signals_vendedor_externo,
        )

        registrar_signals_vendedor_externo()
