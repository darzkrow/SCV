from django.contrib import admin
from .models import (
    Organizacion,
    Sede,
    Departamento,
    Usuario,
    UsuarioSede,
    ConfiguracionSede,
    OrganizacionConfig,
    AreaSede,
)


@admin.register(Organizacion)
class OrganizacionAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'rif', 'activa', 'creado_en')
    list_filter = ('activa',)
    search_fields = ('nombre', 'rif')
    readonly_fields = ('creado_en', 'actualizado_en')


@admin.register(Sede)
class SedeAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'ciudad', 'estado', 'timezone', 'activa', 'organizacion')
    list_filter = ('activa', 'organizacion', 'estado')
    search_fields = ('codigo', 'nombre', 'ciudad')
    readonly_fields = ('creado_en', 'actualizado_en')
    list_select_related = ('organizacion',)


@admin.register(Departamento)
class DepartamentoAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'sede', 'activo')
    list_filter = ('activo', 'sede')
    search_fields = ('codigo', 'nombre')
    readonly_fields = ('id',)
    list_select_related = ('sede',)


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'nombre_completo', 'rol_global', 'is_active', 'is_staff', 'organizacion')
    list_filter = ('rol_global', 'is_active', 'is_staff', 'organizacion')
    search_fields = ('username', 'email', 'nombre_completo')
    readonly_fields = ('id', 'creado_en')
    filter_horizontal = ('groups', 'user_permissions')
    fieldsets = (
        (None, {'fields': ('username', 'email', 'password')}),
        ('Información Personal', {'fields': ('nombre_completo', 'organizacion')}),
        ('Permisos', {'fields': ('rol_global', 'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Fechas', {'fields': ('creado_en',)}),
    )


class UsuarioSedeInline(admin.TabularInline):
    model = UsuarioSede
    extra = 1
    verbose_name = 'Rol en Sede'
    verbose_name_plural = 'Roles en Sedes'
    autocomplete_fields = ('sede',)


@admin.register(UsuarioSede)
class UsuarioSedeAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'sede', 'rol')
    list_filter = ('rol', 'sede')
    search_fields = ('usuario__username', 'usuario__email', 'sede__codigo', 'sede__nombre')
    autocomplete_fields = ('usuario', 'sede')


@admin.register(ConfiguracionSede)
class ConfiguracionSedeAdmin(admin.ModelAdmin):
    list_display = ('sede', 'clave', 'descripcion', 'actualizado_en')
    list_filter = ('sede',)
    search_fields = ('clave', 'descripcion')
    readonly_fields = ('id', 'actualizado_en')
    autocomplete_fields = ('sede',)


@admin.register(OrganizacionConfig)
class OrganizacionConfigAdmin(admin.ModelAdmin):
    list_display = ('organizacion', 'nombre_corto', 'nombre_completo', 'color_primario', 'dominio_personalizado')
    search_fields = ('nombre_corto', 'nombre_completo', 'organizacion__nombre')
    readonly_fields = ('actualizado_en', 'actualizado_por')
    autocomplete_fields = ('organizacion', 'actualizado_por')
    fieldsets = (
        ('Branding', {
            'fields': (
                'organizacion', 'nombre_corto', 'nombre_completo', 'logo_url', 'favicon_url',
                'color_primario', 'color_secundario', 'color_acento', 'color_fondo', 'color_texto',
                'fuente_url',
            )
        }),
        ('Dominio Personalizado', {
            'fields': ('dominio_personalizado', 'subdominio_default'),
        }),
        ('Legal / Compliance', {
            'fields': (
                'pais_codigo_iso', 'zona_horaria_default', 'formato_hora_12h',
                'idiomas_soportados', 'idioma_default',
                'tipos_documento_validos', 'regex_documento_por_tipo', 'prefijos_telefono_permitidos',
            )
        }),
        ('Retención de Datos', {
            'fields': (
                'retencion_fotos_dias', 'retencion_visitas_dias', 'retencion_auditoria_dias',
                'retencion_novedades_dias', 'anonimizar_despues_retencion',
            )
        }),
        ('Límites Operativos', {
            'fields': (
                'max_visitas_dia_por_sede', 'max_carnets_por_sede',
                'tiempo_gracia_alerta_minutos', 'max_intentos_whatsapp',
            )
        }),
        ('Integraciones', {
            'fields': ('webhook_urls', 'api_keys_externas'),
        }),
        ('Metadata', {
            'fields': ('actualizado_en', 'actualizado_por'),
        }),
    )


@admin.register(AreaSede)
class AreaSedeAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'codigo', 'sede', 'activo')
    list_filter = ('activo', 'sede')
    search_fields = ('nombre', 'codigo')
    readonly_fields = ('id',)
    autocomplete_fields = ('sede',)