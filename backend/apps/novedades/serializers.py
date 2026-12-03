"""
Serializers para el Libro Digital de Novedades.
"""
from rest_framework import serializers
from django.db import models
from .models import TurnoGuardia, EntradaNovedad, AdjuntoNovedad, CronogramaGuardia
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
        if not obj.archivo:
            return ''
        archivo_str = str(obj.archivo)
        if archivo_str.startswith('db://ficherobyte/'):
            sede_id = obj.entrada.turno.sede_id if obj.entrada_id and obj.entrada.turno_id else ''
            return f"/api/sedes/{sede_id}/novedades/adjuntos/{obj.id}/"
        return obj.archivo.url


class EntradaNovedadSerializer(serializers.ModelSerializer):
    """Serializer completo para EntradaNovedad."""
    guardia_nombre = serializers.CharField(source='guardia.get_full_name', read_only=True)
    guardia_username = serializers.CharField(source='guardia.username', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    severidad_display = serializers.CharField(source='get_severidad_display', read_only=True)
    adjuntos = AdjuntoNovedadSerializer(many=True, read_only=True)
    corrige_a_numero = serializers.IntegerField(source='corrige_a.numero_entrada', read_only=True)
    ubicacion_nombre = serializers.CharField(source='ubicacion.nombre', read_only=True, default='')
    hash_valido = serializers.SerializerMethodField()
    
    class Meta:
        model = EntradaNovedad
        fields = [
            'id', 'turno', 'numero_entrada', 'tipo', 'tipo_display',
            'severidad', 'severidad_display', 'guardia', 'guardia_nombre', 'guardia_username',
            'reportado_por_nombre', 'reportado_por_dni',
            'created_at', 'descripcion', 'acciones_tomadas', 'ubicacion', 'ubicacion_nombre',
            'visita_ref', 'vehiculo_ref', 'alerta_ref',
            'corrige_a', 'corrige_a_numero', 'is_locked', 'entry_hash', 'hash_valido',
            'adjuntos',
        ]
        read_only_fields = ['id', 'turno', 'numero_entrada', 'guardia', 'created_at',
                           'entry_hash', 'is_locked', 'hash_valido']
    
    def get_hash_valido(self, obj):
        from apps.novedades.services.hash_service import HashService
        return HashService.verify_entry_integrity(obj)

    def _sanitize_rich_html(self, value: str) -> str:
        return sanitize_rich_html(value)

    def validate_descripcion(self, value):
        return validate_rich_descripcion(value)

    def validate_acciones_tomadas(self, value):
        return validate_rich_acciones(value)


def sanitize_rich_html(value: str) -> str:
    """Sanitiza HTML enriquecido usando bleach con lista blanca estricta."""
    import bleach
    allowed_tags = ['p', 'br', 'b', 'strong', 'i', 'em', 'u', 'ul', 'ol', 'li', 'blockquote']
    return bleach.clean(value or '', tags=allowed_tags, attributes={}, strip=True).strip()


def validate_rich_descripcion(value: str) -> str:
    from django.utils.html import strip_tags
    cleaned = sanitize_rich_html(value)
    plain = strip_tags(cleaned).strip()
    if len(plain) < 10:
        raise serializers.ValidationError("La descripción debe tener al menos 10 caracteres.")
    if len(cleaned) > 5000:
        raise serializers.ValidationError("La descripción no puede exceder 5000 caracteres.")
    return cleaned


def validate_rich_acciones(value: str) -> str:
    if not value:
        return ''
    cleaned = sanitize_rich_html(value)
    if len(cleaned) > 2500:
        raise serializers.ValidationError("Las acciones tomadas no pueden exceder 2500 caracteres.")
    return cleaned


class EntradaNovedadCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear nueva entrada (usa guardia del request)."""
    ubicacion = serializers.CharField(required=False, allow_blank=True, allow_null=True)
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
            'ubicacion', 'reportado_por_nombre', 'reportado_por_dni',
            'visita_ref', 'vehiculo_ref', 'alerta_ref', 'adjuntos',
        ]

    def validate_descripcion(self, value):
        return validate_rich_descripcion(value)

    def validate_acciones_tomadas(self, value):
        return validate_rich_acciones(value)

    def validate_ubicacion(self, value):
        if value is None:
            return None
        raw = str(value).strip()
        if not raw:
            return None
        from apps.tenants.models import AreaSede
        import uuid
        sede_id = self.context.get('sede_id')
        try:
            area_uuid = uuid.UUID(raw)
            qs = AreaSede.objects.filter(id=area_uuid, activo=True)
            if sede_id:
                qs = qs.filter(sede_id=sede_id)
            area = qs.first()
            if area:
                return area
        except (ValueError, TypeError):
            pass

        if not sede_id:
            return None
        area = AreaSede.objects.filter(sede_id=sede_id, nombre__iexact=raw).first()
        if area:
            return area
        import re
        base_code = re.sub(r'[^A-Z0-9]+', '', raw.upper())[:12] or 'AREA'
        code = base_code
        idx = 1
        while AreaSede.objects.filter(sede_id=sede_id, codigo=code).exists():
            code = f"{base_code[:9]}{idx:02d}"
            idx += 1
        return AreaSede.objects.create(sede_id=sede_id, nombre=raw[:100], codigo=code, activo=True)
    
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
    ubicacion_nombre = serializers.CharField(source='ubicacion.nombre', read_only=True, default='')
    
    class Meta:
        model = EntradaNovedad
        fields = [
            'id', 'numero_entrada', 'tipo', 'tipo_display',
            'severidad', 'severidad_display', 'guardia_nombre',
            'reportado_por_nombre', 'reportado_por_dni',
            'created_at', 'descripcion', 'acciones_tomadas',
            'ubicacion_nombre', 'entry_hash', 'is_locked',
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
    guardia_id = serializers.UUIDField(required=False, allow_null=True)
    turno = serializers.ChoiceField(choices=TurnoGuardia.TURNOS, required=False)
    fecha = serializers.DateField(required=False)
    observaciones = serializers.CharField(required=False, allow_blank=True)


class TurnoCerrarSerializer(serializers.Serializer):
    """Serializer para cerrar turno."""
    supervisor_id = serializers.UUIDField(required=False, allow_null=True)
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


class CronogramaGuardiaSerializer(serializers.ModelSerializer):
    """Serializer para Cronograma de Guardia (usuarios del sistema o vigilantes externos)."""
    turno_display = serializers.CharField(source='get_turno_display', read_only=True)
    guardia_usuario_username = serializers.CharField(source='guardia_usuario.username', read_only=True, default=None)
    puesto_area_nombre = serializers.CharField(source='puesto_area.nombre', read_only=True, default=None)

    class Meta:
        model = CronogramaGuardia
        fields = [
            'id', 'sede', 'fecha', 'turno', 'turno_display',
            'guardia_usuario', 'guardia_usuario_username',
            'guardia_nombre', 'guardia_dni', 'guardia_telefono',
            'puesto_area', 'puesto_area_nombre', 'puesto',
            'observaciones', 'activo', 'creado_en',
        ]
        read_only_fields = ['id', 'sede', 'creado_en']

    def validate(self, attrs):
        guardia_usuario = attrs.get('guardia_usuario', getattr(self.instance, 'guardia_usuario', None))
        guardia_nombre = (attrs.get('guardia_nombre') or getattr(self.instance, 'guardia_nombre', '') or '').strip()
        if guardia_usuario and not guardia_nombre:
            attrs['guardia_nombre'] = guardia_usuario.get_full_name()
        elif not guardia_nombre:
            raise serializers.ValidationError({
                'guardia_nombre': 'Debe indicar el nombre del guardia o seleccionar un usuario.'
            })
        telefono = (attrs.get('guardia_telefono') or getattr(self.instance, 'guardia_telefono', '') or '').strip()
        if not telefono:
            raise serializers.ValidationError({
                'guardia_telefono': 'El número de teléfono del guardia es obligatorio.'
            })
        attrs['guardia_telefono'] = telefono
        puesto_area = attrs.get('puesto_area', getattr(self.instance, 'puesto_area', None))
        if puesto_area:
            attrs['puesto'] = puesto_area.nombre
        return attrs