"""
Serializers para el Libro Digital de Novedades.
"""
from rest_framework import serializers
from django.db import models
from .models import TurnoGuardia, EntradaNovedad, AdjuntoNovedad
from .permissions import NovedadesPermissionMixin
from apps.branding.services import SYSTEM_DEFAULTS


class AdjuntoNovedadSerializer(serializers.ModelSerializer):
    """Serializer para adjuntos de novedad."""
    url = serializers.SerializerMethodField()
    
    class Meta:
        model = AdjuntoNovedad
        fields = ['id', 'archivo', 'url', 'mime_type', 'tamano_bytes', 'checksum', 'creado_en']
        read_only_fields = ['id', 'checksum', 'creado_en', 'url']
    
    def get_url(self, obj):
        return obj.archivo.url if obj.archivo else ''


class EntradaNovedadSerializer(serializers.ModelSerializer):
    """Serializer completo para EntradaNovedad."""
    guardia_nombre = serializers.CharField(source='guardia.get_full_name', read_only=True)
    guardia_username = serializers.CharField(source='guardia.username', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    severidad_display = serializers.CharField(source='get_severidad_display', read_only=True)
    adjuntos = AdjuntoNovedadSerializer(many=True, read_only=True)
    corrige_a_numero = serializers.IntegerField(source='corrige_a.numero_entrada', read_only=True)
    hash_valido = serializers.SerializerMethodField()
    
    class Meta:
        model = EntradaNovedad
        fields = [
            'id', 'turno', 'numero_entrada', 'tipo', 'tipo_display',
            'severidad', 'severidad_display', 'guardia', 'guardia_nombre', 'guardia_username',
            'created_at', 'descripcion', 'acciones_tomadas', 'ubicacion',
            'visita_ref', 'vehiculo_ref', 'alerta_ref',
            'corrige_a', 'corrige_a_numero', 'is_locked', 'entry_hash', 'hash_valido',
            'adjuntos',
        ]
        read_only_fields = ['id', 'turno', 'numero_entrada', 'guardia', 'created_at',
                           'entry_hash', 'is_locked', 'hash_valido']
    
    def get_hash_valido(self, obj):
        from apps.novedades.services.hash_service import HashService
        return HashService.verify_entry_integrity(obj)
    
    def validate_descripcion(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("La descripción debe tener al menos 10 caracteres.")
        if len(value) > 2000:
            raise serializers.ValidationError("La descripción no puede exceder 2000 caracteres.")
        return value.strip()
    
    def validate_acciones_tomadas(self, value):
        if value and len(value) > 1000:
            raise serializers.ValidationError("Las acciones tomadas no pueden exceder 1000 caracteres.")
        return value


class EntradaNovedadCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear nueva entrada (usa guardia del request)."""
    adjuntos = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        write_only=True,
        help_text="Hasta 3 imágenes (PNG/JPG, máx 2MB c/u)"
    )
    
    class Meta:
        model = EntradaNovedad
        fields = [
            'tipo', 'severidad', 'descripcion', 'acciones_tomadas',
            'ubicacion', 'visita_ref', 'vehiculo_ref', 'alerta_ref', 'adjuntos',
        ]
    
    def validate_adjuntos(self, files):
        if len(files) > 3:
            raise serializers.ValidationError("Máximo 3 adjuntos permitidos.")
        for f in files:
            if f.size > 2 * 1024 * 1024:  # 2MB
                raise serializers.ValidationError(f"Archivo {f.name} excede 2MB.")
            if f.content_type not in ['image/png', 'image/jpeg', 'image/jpg']:
                raise serializers.ValidationError("Solo PNG/JPG permitidos.")
        return files


class EntradaNovedadListSerializer(serializers.ModelSerializer):
    """Serializer optimizado para listados."""
    guardia_nombre = serializers.CharField(source='guardia.get_full_name', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    severidad_display = serializers.CharField(source='get_severidad_display', read_only=True)
    
    class Meta:
        model = EntradaNovedad
        fields = [
            'id', 'numero_entrada', 'tipo', 'tipo_display',
            'severidad', 'severidad_display', 'guardia_nombre',
            'created_at', 'descripcion', 'is_locked',
        ]


class TurnoGuardiaSerializer(serializers.ModelSerializer):
    """Serializer completo para TurnoGuardia."""
    guardia_relevo_nombre = serializers.CharField(source='guardia_relevo.get_full_name', read_only=True)
    supervisor_cierre_nombre = serializers.CharField(source='supervisor_cierre.get_full_name', read_only=True)
    turno_display = serializers.CharField(source='get_turno_display', read_only=True)
    total_entradas = serializers.SerializerMethodField()
    tiene_criticas = serializers.SerializerMethodField()
    integridad = serializers.SerializerMethodField()
    
    class Meta:
        model = TurnoGuardia
        fields = [
            'id', 'sede', 'numero_folio', 'turno', 'turno_display', 'fecha',
            'hora_inicio', 'hora_fin', 'guardia_relevo', 'guardia_relevo_nombre',
            'supervisor_cierre', 'supervisor_cierre_nombre',
            'is_closed', 'seal_hash', 'observaciones',
            'total_entradas', 'tiene_criticas', 'integridad',
            'creado_en', 'actualizado_en',
        ]
        read_only_fields = ['id', 'sede', 'numero_folio', 'hora_inicio', 'hora_fin',
                           'seal_hash', 'creado_en', 'actualizado_en']
    
    def get_total_entradas(self, obj):
        return obj.entradas.count()
    
    def get_tiene_criticas(self, obj):
        return obj.entradas.filter(severidad='critico').exists()
    
    def get_integridad(self, obj):
        from apps.novedades.services.hash_service import HashService
        return HashService.verify_turno_integrity(obj)


class TurnoGuardiaListSerializer(serializers.ModelSerializer):
    """Serializer optimizado para listados de turnos."""
    guardia_relevo_nombre = serializers.CharField(source='guardia_relevo.get_full_name', read_only=True)
    supervisor_cierre_nombre = serializers.CharField(source='supervisor_cierre.get_full_name', read_only=True)
    turno_display = serializers.CharField(source='get_turno_display', read_only=True)
    total_entradas = serializers.SerializerMethodField()
    
    class Meta:
        model = TurnoGuardia
        fields = [
            'id', 'numero_folio', 'turno', 'turno_display', 'fecha',
            'hora_inicio', 'hora_fin', 'guardia_relevo_nombre',
            'supervisor_cierre_nombre', 'is_closed', 'total_entradas',
        ]
    
    def get_total_entradas(self, obj):
        return obj.entradas.count()


class TurnoAbrirSerializer(serializers.Serializer):
    """Serializer para abrir turno."""
    guardia_id = serializers.UUIDField()
    turno = serializers.ChoiceField(choices=TurnoGuardia.TURNOS, required=False)
    fecha = serializers.DateField(required=False)
    observaciones = serializers.CharField(required=False, allow_blank=True)


class TurnoCerrarSerializer(serializers.Serializer):
    """Serializer para cerrar turno."""
    supervisor_id = serializers.UUIDField()
    observaciones = serializers.CharField(required=False, allow_blank=True)


class AdjuntoUploadSerializer(serializers.Serializer):
    """Serializer para upload de adjuntos."""
    archivos = serializers.ListField(
        child=serializers.FileField(),
        max_length=3,
        help_text="Hasta 3 imágenes (PNG/JPG, máx 2MB c/u)"
    )
    
    def validate_archivos(self, files):
        if len(files) > 3:
            raise serializers.ValidationError("Máximo 3 adjuntos permitidos.")
        for f in files:
            if f.size > 2 * 1024 * 1024:
                raise serializers.ValidationError(f"Archivo {f.name} excede 2MB.")
            if f.content_type not in ['image/png', 'image/jpeg', 'image/jpg']:
                raise serializers.ValidationError("Solo PNG/JPG permitidos.")
        return files


class QRValidateSerializer(serializers.Serializer):
    """Serializer para respuesta de validación QR."""
    valid = serializers.BooleanField()
    payload = serializers.DictField(required=False)
    error = serializers.CharField(required=False)


class PDFGenerateSerializer(serializers.Serializer):
    """Serializer para respuesta de generación PDF."""
    pdf_url = serializers.URLField()
    hmac = serializers.CharField()
    size_bytes = serializers.IntegerField()


class StatsSerializer(serializers.Serializer):
    """Serializer para estadísticas del libro de novedades."""
    total_turnos = serializers.IntegerField()
    turnos_abiertos = serializers.IntegerField()
    turnos_cerrados = serializers.IntegerField()
    total_entradas = serializers.IntegerField()
    entradas_por_tipo = serializers.DictField()
    entradas_por_severidad = serializers.DictField()
    entradas_por_guardia = serializers.DictField()
    turnos_sin_cerrar = serializers.ListField(child=serializers.DictField())