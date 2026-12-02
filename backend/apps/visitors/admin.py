from django.contrib import admin
from .models import Visitante, Visita, Vehiculo


@admin.register(Visitante)
class VisitanteAdmin(admin.ModelAdmin):
    list_display = ('tipo_documento', 'dni', 'nombre_completo', 'telefono_e164', 'organizacion', 'consentimiento_datos', 'foto_actualizada_en')
    list_filter = ('tipo_documento', 'consentimiento_datos', 'organizacion')
    search_fields = ('dni', 'nombre_completo', 'telefono_e164')
    readonly_fields = ('creado_en', 'actualizado_en', 'foto_storage_path', 'foto_hash_sha256', 'foto_actualizada_en', 'consentimiento_fecha', 'consentimiento_ip')
    autocomplete_fields = ('organizacion',)
    fieldsets = (
        ('Identificación', {'fields': ('organizacion', 'tipo_documento', 'dni', 'nombre_completo', 'telefono_e164')}),
        ('Foto Biométrica', {'fields': ('foto_storage_path', 'foto_hash_sha256', 'foto_actualizada_en')}),
        ('Consentimiento', {'fields': ('consentimiento_datos', 'consentimiento_fecha', 'consentimiento_ip')}),
        ('Fechas', {'fields': ('creado_en', 'actualizado_en')}),
    )


@admin.register(Visita)
class VisitaAdmin(admin.ModelAdmin):
    list_display = ('codigo_visita', 'visitante', 'departamento', 'anfitrion_nombre', 'fecha_cita', 'estado', 'tipo_ingreso', 'carnet', 'hora_entrada', 'hora_salida')
    list_filter = ('estado', 'tipo_ingreso', 'sede', 'fecha_cita', 'departamento')
    search_fields = ('codigo_visita', 'visitante__nombre_completo', 'visitante__dni', 'anfitrion_nombre')
    readonly_fields = ('id', 'creado_en', 'actualizado_en', 'codigo_visita', 'hora_asignacion_carnet', 'hora_devolucion_carnet')
    autocomplete_fields = ('visitante', 'departamento', 'carnet', 'creado_por', 'cerrado_por')
    list_select_related = ('visitante', 'departamento', 'carnet', 'sede')
    date_hierarchy = 'fecha_cita'
    fieldsets = (
        ('Información de la Visita', {
            'fields': ('sede', 'codigo_visita', 'visitante', 'departamento', 'anfitrion_nombre', 'fecha_cita', 'hora_cita_estimada')
        }),
        ('Estado y Tipo', {
            'fields': ('estado', 'tipo_ingreso', 'numero_acompanantes')
        }),
        ('Control de Acceso', {
            'fields': ('carnet', 'hora_asignacion_carnet', 'hora_devolucion_carnet')
        }),
        ('Tiempos', {
            'fields': ('hora_entrada', 'hora_salida')
        }),
        ('Observaciones', {
            'fields': ('observaciones_recepcion', 'observaciones_seguridad')
        }),
        ('Auditoría', {
            'fields': ('creado_por', 'cerrado_por', 'creado_en', 'actualizado_en')
        }),
    )


@admin.register(Vehiculo)
class VehiculoAdmin(admin.ModelAdmin):
    list_display = ('placa', 'marca_modelo', 'color', 'tipo', 'propietario', 'organizacion', 'activo')
    list_filter = ('activo', 'tipo', 'organizacion')
    search_fields = ('placa', 'marca_modelo', 'propietario')
    readonly_fields = ('id',)
    autocomplete_fields = ('organizacion',)