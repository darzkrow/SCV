from django.contrib import admin
from .models import TemaOrganizacion, TemaSede


@admin.register(TemaOrganizacion)
class TemaOrganizacionAdmin(admin.ModelAdmin):
    list_display = ('organizacion', 'nombre_corto', 'nombre_completo', 'color_primary', 'fuente_principal', 'modo_oscuro_default')
    search_fields = ('organizacion__nombre', 'nombre_corto', 'nombre_completo')
    readonly_fields = ('id', 'creado_en', 'actualizado_en', 'actualizado_por')
    autocomplete_fields = ('organizacion', 'actualizado_por')
    fieldsets = (
        ('Identidad Textual', {
            'fields': ('organizacion', 'nombre_corto', 'nombre_completo', 'nombre_sistema', 'slogan')
        }),
        ('Paleta de Colores', {
            'fields': (
                'color_primary', 'color_primary_dark', 'color_primary_light',
                'color_surface', 'color_surface_card', 'color_text_primary', 'color_text_secondary',
                'color_border', 'color_danger', 'color_success', 'color_warning'
            )
        }),
        ('Tipografía', {
            'fields': ('fuente_principal', 'tamano_base_px')
        }),
        ('Modo Oscuro', {
            'fields': ('modo_oscuro_default',)
        }),
        ('Imágenes de Marca', {
            'fields': ('logo_principal', 'logo_reducido', 'favicon', 'bg_login'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('actualizado_por', 'creado_en', 'actualizado_en'),
            'classes': ('collapse',)
        }),
    )


@admin.register(TemaSede)
class TemaSedeAdmin(admin.ModelAdmin):
    list_display = ('sede', 'nombre_sede_display', 'color_primary', 'logo_principal')
    search_fields = ('sede__codigo', 'sede__nombre', 'nombre_sede_display')
    readonly_fields = ('id', 'creado_en', 'actualizado_en', 'actualizado_por')
    autocomplete_fields = ('sede', 'actualizado_por')
    fieldsets = (
        ('Sede', {
            'fields': ('sede', 'nombre_sede_display')
        }),
        ('Sobrescrituras de Colores', {
            'fields': ('color_primary', 'color_primary_dark', 'color_primary_light', 'color_surface'),
            'description': 'Dejar vacío para heredar del Tema de Organización'
        }),
        ('Logo Propio', {
            'fields': ('logo_principal',)
        }),
        ('Metadata', {
            'fields': ('actualizado_por', 'creado_en', 'actualizado_en'),
            'classes': ('collapse',)
        }),
    )