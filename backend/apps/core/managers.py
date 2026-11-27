import contextvars
from django.db import models

# Variable de contexto asíncrono para almacenar la sede activa del request actual
current_sede_var = contextvars.ContextVar('current_sede', default=None)

class SedeScopedQuerySet(models.QuerySet):
    """
    QuerySet que filtra automáticamente por la sede activa inyectada por el middleware.
    """
    def filter_by_current_sede(self):
        sede = current_sede_var.get()
        if sede is not None:
            return self.filter(sede_id=sede.id if hasattr(sede, 'id') else sede)
        return self

class SedeScopedManager(models.Manager):
    """
    Manager predeterminado para todos los modelos dependientes de una sede.
    Garantiza el aislamiento multi-tenant en la capa de aplicación.
    """
    def get_queryset(self):
        qs = SedeScopedQuerySet(self.model, using=self._db)
        sede = current_sede_var.get()
        if sede is not None:
            sede_id = sede.id if hasattr(sede, 'id') else sede
            return qs.filter(sede_id=sede_id)
        return qs

class GlobalManager(models.Manager):
    """
    Manager sin filtrado automático por sede.
    Uso restringido a consultas explícitamente globales (super_admin o reportes consolidados).
    """
    def get_queryset(self):
        return super().get_queryset()
