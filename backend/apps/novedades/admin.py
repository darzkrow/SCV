from django.contrib import admin
from .models import TurnoGuardia, EntradaNovedad, AdjuntoNovedad


class EntradaNovedadInline(admin.TabularInline):
    model = EntradaNovedad
    extra = 0
    readonly_fields = ('id', 'numero_entrada', 'tipo', 'severidad', 'guardia', 'created_at', 'is_locked', 'entry_hash')
    fields = ('numero_entrada', 'tipo', 'severidad', 'guardia', 'created_at', 'descripcion', 'is_locked', 'entry_hash')
    can_delete = False
    show_change_link = True


@admin.register(TurnoGuardia)
class TurnoGuardiaAdmin(admin.ModelAdmin):
    list_display = ('numero_folio', 'turno', 'fecha', 'guardia_relevo', 'supervisor_cierre', 'is_closed', 'hora_inicio', 'hora_fin', 'total_entradas')
    list_filter = ('turno', 'is_closed', 'sede', 'fecha')
    search_fields = ('numero_folio', 'guardia_relevo__username', 'supervisor_cierre__username')
    readonly_fields = ('id', 'creado_en', 'actualizado_en', 'numero_folio', 'hora_inicio', 'hora_fin', 'seal_hash')
    autocomplete_fields = ('guardia_relevo', 'supervisor_cierre')
    list_select_related = ('guardia_relevo', 'supervisor_cierre', 'sede')
    date_hierarchy = 'fecha'
    inlines = [EntradaNovedadInline]


@admin.register(EntradaNovedad)
class EntradaNovedadAdmin(admin.ModelAdmin):
    list_display = ('turno', 'numero_entrada', 'tipo', 'severidad', 'guardia', 'created_at', 'is_locked', 'entry_hash')
    list_filter = ('tipo', 'severidad', 'is_locked', 'turno__sede', 'turno__fecha')
    search_fields = ('descripcion', 'acciones_tomadas', 'turno__numero_folio', 'guardia__username')
    readonly_fields = ('id', 'turno', 'numero_entrada', 'guardia', 'created_at', 'entry_hash', 'is_locked', 'hash_valido')
    autocomplete_fields = ('turno', 'guardia', 'ubicacion', 'visita_ref', 'vehiculo_ref', 'alerta_ref', 'corrige_a')
    list_select_related = ('turno', 'guardia', 'ubicacion', 'corrige_a')
    date_hierarchy = 'created_at'
    
    def hash_valido(self, obj):
        from apps.novedades.services.hash_service import HashService
        return '✓ Válido' if HashService.verify_entry_integrity(obj) else '✗ Inválido'
    hash_valido.short_description = 'Integridad'


@admin.register(AdjuntoNovedad)
class AdjuntoNovedadAdmin(admin.ModelAdmin):
    list_display = ('entrada', 'mime_type', 'tamano_bytes', 'creado_en')
    list_filter = ('mime_type',)
    search_fields = ('entrada__turno__numero_folio', 'entrada__numero_entrada')
    readonly_fields = ('id', 'creado_en', 'actualizado_en', 'checksum')
    autocomplete_fields = ('entrada',)