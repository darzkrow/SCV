from django.contrib import admin
from .models import Auditoria, Incidente


@admin.register(Auditoria)
class AuditoriaAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'username', 'rol', 'accion', 'entidad', 'entidad_id', 'sede', 'ip_origen')
    list_filter = ('accion', 'entidad', 'sede', 'rol')
    search_fields = ('username', 'entidad_id', 'correlation_id', 'request_id', 'ip_origen')
    readonly_fields = (
        'id', 'timestamp', 'sede', 'usuario', 'username', 'rol', 'accion', 'entidad', 'entidad_id',
        'ip_origen', 'user_agent', 'datos_anteriores', 'datos_nuevos',
        'correlation_id', 'request_id', 'metadata', 'integrity_hash'
    )
    date_hierarchy = 'timestamp'
    list_select_related = ('sede', 'usuario')
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Incidente)
class IncidenteAdmin(admin.ModelAdmin):
    list_display = ('visita', 'severidad', 'reportado_por', 'creado_en')
    list_filter = ('severidad', 'sede')
    search_fields = ('visita__codigo_visita', 'descripcion', 'reportado_por__username')
    readonly_fields = ('id', 'creado_en', 'actualizado_en')
    autocomplete_fields = ('visita', 'reportado_por')
    list_select_related = ('visita', 'visita__visitante', 'reportado_por', 'sede')
    date_hierarchy = 'creado_en'