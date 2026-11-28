from django.apps import AppConfig


class NovedadesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.novedades'
    verbose_name = 'Libro Digital de Novedades'

    def ready(self):
        # Importar signals para invalidación de caché y auditoría
        import apps.novedades.signals  # noqa