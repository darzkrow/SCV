from django.contrib import admin
from .models import AlertaWhatsApp


@admin.register(AlertaWhatsApp)
class AlertaWhatsAppAdmin(admin.ModelAdmin):
    list_display = ('visita', 'carnet', 'telefono_destino', 'plantilla_nombre', 'estado', 'intentos', 'programada_para', 'enviada_en')
    list_filter = ('estado', 'sede', 'plantilla_nombre')
    search_fields = ('visita__codigo_visita', 'visita__visitante__nombre_completo', 'telefono_destino', 'carnet__numero')
    readonly_fields = ('id', 'creado_en', 'actualizado_en', 'enviada_en', 'resuelta_en', 'meta_message_id')
    autocomplete_fields = ('visita', 'carnet')
    list_select_related = ('visita', 'visita__visitante', 'carnet', 'sede')
    date_hierarchy = 'programada_para'
    fieldsets = (
        ('Información de la Alerta', {
            'fields': ('sede', 'visita', 'carnet', 'telefono_destino', 'plantilla_nombre', 'payload_json')
        }),
        ('Estado y Reintentos', {
            'fields': ('estado', 'intentos', 'max_intentos', 'ultimo_error')
        }),
        ('Tiempos', {
            'fields': ('programada_para', 'enviada_en', 'resuelta_en', 'meta_message_id')
        }),
        ('Auditoría', {
            'fields': ('creado_en', 'actualizado_en')
        }),
    )