from django.contrib import admin
from .models import ZonaEstacionamiento, PuestoEstacionamiento, ReservaPuesto, Estacionamiento


@admin.register(ZonaEstacionamiento)
class ZonaEstacionamientoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'sede', 'descripcion')
    list_filter = ('sede',)
    search_fields = ('nombre', 'sede__codigo', 'sede__nombre')
    autocomplete_fields = ('sede',)


@admin.register(PuestoEstacionamiento)
class PuestoEstacionamientoAdmin(admin.ModelAdmin):
    list_display = ('zona', 'numero', 'nivel', 'estado_actual')
    list_filter = ('estado_actual', 'zona__sede', 'zona')
    search_fields = ('numero', 'zona__nombre')
    autocomplete_fields = ('zona',)


@admin.register(ReservaPuesto)
class ReservaPuestoAdmin(admin.ModelAdmin):
    list_display = ('visita', 'puesto', 'fecha_reserva', 'hora_inicio', 'hora_fin', 'estado')
    list_filter = ('estado', 'puesto__zona__sede')
    search_fields = ('visita__codigo_visita', 'puesto__numero')
    readonly_fields = ('fecha_reserva',)
    autocomplete_fields = ('visita', 'puesto')
    date_hierarchy = 'hora_inicio'


@admin.register(Estacionamiento)
class EstacionamientoAdmin(admin.ModelAdmin):
    list_display = ('placa', 'visita', 'marca_modelo', 'color', 'zona', 'nivel', 'plaza_numero', 'estado', 'hora_ingreso', 'hora_liberacion')
    list_filter = ('estado', 'sede', 'zona')
    search_fields = ('placa', 'visita__codigo_visita', 'visita__visitante__nombre_completo')
    readonly_fields = ('id', 'creado_en', 'actualizado_en', 'hora_ingreso')
    autocomplete_fields = ('visita',)
    list_select_related = ('visita', 'visita__visitante', 'sede')
    date_hierarchy = 'hora_ingreso'