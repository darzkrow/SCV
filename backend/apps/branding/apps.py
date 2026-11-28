from django.apps import AppConfig


class BrandingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.branding'
    verbose_name = 'Sistema de Diseño y Temas'

    def ready(self):
        # Importar signals si se crean
        pass