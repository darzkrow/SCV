from django.contrib import admin
from .models import Carnet


@admin.register(Carnet)
class CarnetAdmin(admin.ModelAdmin):
    list_display = ('numero', 'sede', 'estado', 'activo')
    list_filter = ('estado', 'activo', 'sede')
    search_fields = ('numero', 'sede__codigo', 'sede__nombre')
    readonly_fields = ('id', 'creado_en', 'actualizado_en')
    autocomplete_fields = ('sede',)
    list_select_related = ('sede',)
    actions = ['marcar_disponible', 'marcar_asignado', 'marcar_extraviado', 'marcar_danado', 'marcar_retenido']

    @admin.action(description='Marcar como Disponible')
    def marcar_disponible(self, request, queryset):
        queryset.update(estado='DISPONIBLE', activo=True)

    @admin.action(description='Marcar como Asignado')
    def marcar_asignado(self, request, queryset):
        queryset.update(estado='ASIGNADO')

    @admin.action(description='Marcar como Extraviado')
    def marcar_extraviado(self, request, queryset):
        queryset.update(estado='EXTRAVIADO', activo=False)

    @admin.action(description='Marcar como Dañado')
    def marcar_danado(self, request, queryset):
        queryset.update(estado='DAÑADO', activo=False)

    @admin.action(description='Marcar como Retenido')
    def marcar_retenido(self, request, queryset):
        queryset.update(estado='RETENIDO', activo=False)