from rest_framework import viewsets
from backend.apps.audit.utils import log_audit

class AuditMixin(viewsets.ModelViewSet):
    """Mixin para registrar auditoría en operaciones CRUD.
    Los viewsets que lo hereden deben definir `audit_entity` (string) para identificar la entidad.
    """

    def perform_create(self, serializer):
        obj = serializer.save()
        request = self.request
        log_audit(request, action='create', obj=obj, user=request.user if request.user.is_authenticated else None)
        return obj

    def perform_update(self, serializer):
        obj = serializer.save()
        request = self.request
        log_audit(request, action='update', obj=obj, user=request.user if request.user.is_authenticated else None)
        return obj

    def perform_destroy(self, instance):
        request = self.request
        log_audit(request, action='delete', obj=instance, user=request.user if request.user.is_authenticated else None)
        instance.delete()
