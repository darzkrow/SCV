from typing import Any
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import Organizacion, Sede, AreaFuncional, SedeUnidad, Departamento, Usuario, UsuarioSede, ConfiguracionSede, RolPermiso
from apps.core.permissions import normalize_role, get_user_permissions

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Serializer de Login JWT enriquecido:
    Retorna el par de tokens (access, refresh) junto con la lista de sedes
    autorizadas para el usuario y su rol específico en cada una.
    """
    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        data: dict[str, Any] = super().validate(attrs)
        user = self.user
        if user is None:
            return data

        asignaciones = {
            us.sede_id: normalize_role(us.rol)
            for us in user.sedes_asignadas.select_related('sede').filter(sede__activa=True)
        }

        sedes_data = []
        if user.rol_global in ('super_admin', 'auditor_global'):
            sedes_qs = Sede.objects.select_related('sede_principal').filter(activa=True).order_by('codigo')
            if user.organizacion_id:
                sedes_qs = sedes_qs.filter(organizacion_id=user.organizacion_id)
            default_rol = 'admin_sede' if user.rol_global == 'super_admin' else 'auditor_local'
            for s in sedes_qs:
                sedes_data.append({
                    "id": str(s.id),
                    "codigo": s.codigo,
                    "nombre": s.nombre,
                    "tipo_sede": s.tipo_sede,
                    "sede_principal_id": str(s.sede_principal_id) if s.sede_principal_id else None,
                    "prefijo_carnet": s.prefijo_carnet,
                    "rol": asignaciones.get(s.id, default_rol),
                    "permisos": sorted(list(get_user_permissions(user, s.id))),
                })
        else:
            for us in user.sedes_asignadas.select_related('sede', 'sede__sede_principal', 'sede_unidad').filter(sede__activa=True):
                sedes_data.append({
                    "id": str(us.sede.id),
                    "codigo": us.sede.codigo,
                    "nombre": us.sede.nombre,
                    "tipo_sede": us.sede.tipo_sede,
                    "sede_principal_id": str(us.sede.sede_principal_id) if us.sede.sede_principal_id else None,
                    "prefijo_carnet": us.sede.prefijo_carnet,
                    "rol": normalize_role(us.rol),
                    "sede_unidad_id": str(us.sede_unidad_id) if us.sede_unidad_id else None,
                    "sede_unidad_nombre": us.sede_unidad.nombre_local if us.sede_unidad else None,
                    "piso_ubicacion": us.sede_unidad.piso_ubicacion if us.sede_unidad else None,
                    "permisos": sorted(list(get_user_permissions(user, us.sede.id))),
                })

        jefe_nombre = (
            (user.jefe_inmediato.nombre_completo or user.jefe_inmediato.username)
            if user.jefe_inmediato else None
        )
        data['user'] = {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "nombre_completo": user.nombre_completo,
            "cargo": user.cargo,
            "jefe_inmediato_id": str(user.jefe_inmediato_id) if user.jefe_inmediato_id else None,
            "jefe_inmediato_nombre": jefe_nombre,
            "rol_global": user.rol_global,
            "departamento_id": str(user.departamento_id) if user.departamento_id else None,
            "departamento_codigo": user.departamento.codigo if user.departamento else None,
            "departamento_nombre": user.departamento.nombre if user.departamento else None,
            "sedes_asignadas": sedes_data,
            "sedes": sedes_data,
        }
        # También incluir sedes a nivel superior para compatibilidad con frontend
        data['sedes'] = sedes_data
        return data

class SedeSerializer(serializers.ModelSerializer):
    sede_principal_codigo = serializers.CharField(source='sede_principal.codigo', read_only=True, default=None)
    sede_principal_nombre = serializers.CharField(source='sede_principal.nombre', read_only=True, default=None)
    sucursales_count = serializers.SerializerMethodField()

    class Meta:
        model = Sede
        fields = [
            'id', 'codigo', 'nombre', 'tipo_sede',
            'sede_principal', 'sede_principal_codigo', 'sede_principal_nombre',
            'prefijo_carnet', 'sucursales_count',
            'direccion', 'ciudad', 'estado', 'latitud', 'longitud', 'timezone', 'activa',
        ]

    def get_sucursales_count(self, obj):
        return obj.sucursales.filter(activa=True).count()

    def validate(self, attrs):
        tipo_sede = attrs.get('tipo_sede', getattr(self.instance, 'tipo_sede', 'PRINCIPAL'))
        sede_principal = attrs.get('sede_principal', getattr(self.instance, 'sede_principal', None))
        if tipo_sede == 'SUCURSAL' and not sede_principal:
            raise serializers.ValidationError({'sede_principal': 'Una sucursal debe asociarse a una sede principal.'})
        if sede_principal and self.instance and sede_principal.id == self.instance.id:
            raise serializers.ValidationError({'sede_principal': 'Una sede no puede ser su propia sede principal.'})
        lat = attrs.get('latitud')
        lon = attrs.get('longitud')
        if lat is not None and (lat < -90 or lat > 90):
            raise serializers.ValidationError({'latitud': 'Latitud debe estar entre -90 y 90.'})
        if lon is not None and (lon < -180 or lon > 180):
            raise serializers.ValidationError({'longitud': 'Longitud debe estar entre -180 y 180.'})
        return attrs

class DepartamentoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Departamento
        fields = ['id', 'codigo', 'nombre', 'activo']

class DepartamentoCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Departamento
        fields = ['codigo', 'nombre', 'activo']

# ==============================================================================
# USUARIO SERIALIZERS
# ==============================================================================

def _sync_usuario_sedes(user: Usuario, sedes_data: list[dict[str, Any]]) -> None:
    """Crea asignaciones UsuarioSede con perfil/rol y oficina local (SedeUnidad) opcional."""
    for sede_data in sedes_data:
        sede_id = sede_data.get('sede_id')
        if not sede_id:
            continue
        sede = Sede.objects.filter(id=sede_id, activa=True).first()
        if not sede:
            continue
        rol = normalize_role(sede_data.get('rol') or 'recepcion')
        sede_unidad_id = sede_data.get('sede_unidad_id') or None
        unidad = None
        area = None
        if sede_unidad_id:
            unidad = SedeUnidad.objects.select_related('area').filter(
                id=sede_unidad_id, sede=sede, activa=True
            ).first()
            if unidad:
                area = unidad.area
        tipo_alcance = sede_data.get('tipo_alcance') or (
            'OFICINA_LOCAL' if (unidad and rol == 'anfitrion') else 'SEDE'
        )
        UsuarioSede.objects.create(
            usuario=user,
            sede=sede,
            rol=rol,
            tipo_alcance=tipo_alcance,
            area=area,
            sede_unidad=unidad,
        )


class UsuarioSerializer(serializers.ModelSerializer):
    """Serializer completo para Usuario (lectura)."""
    sedes_asignadas = serializers.SerializerMethodField()
    departamento_codigo = serializers.CharField(source='departamento.codigo', read_only=True, default=None)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True, default=None)
    jefe_inmediato_nombre = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = [
            'id', 'username', 'email', 'nombre_completo', 'cargo',
            'jefe_inmediato', 'jefe_inmediato_nombre',
            'rol_global', 'departamento', 'departamento_codigo', 'departamento_nombre',
            'is_active', 'is_staff', 'creado_en', 'organizacion', 'sedes_asignadas'
        ]
        read_only_fields = ['id', 'creado_en', 'organizacion']

    def get_jefe_inmediato_nombre(self, obj):
        if not obj.jefe_inmediato:
            return None
        return obj.jefe_inmediato.nombre_completo or obj.jefe_inmediato.username

    def get_sedes_asignadas(self, obj):
        sedes = obj.sedes_asignadas.select_related('sede', 'sede_unidad').filter(sede__activa=True)
        return [
            {
                'id': str(us.sede.id),
                'codigo': us.sede.codigo,
                'nombre': us.sede.nombre,
                'rol': us.rol,
                'tipo_alcance': us.tipo_alcance,
                'sede_unidad_id': str(us.sede_unidad_id) if us.sede_unidad_id else None,
                'sede_unidad_nombre': us.sede_unidad.nombre_local if us.sede_unidad else None,
                'piso_ubicacion': us.sede_unidad.piso_ubicacion if us.sede_unidad else None,
            }
            for us in sedes
        ]


class UsuarioCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear usuario (solo super_admin / admin_sede)."""
    password = serializers.CharField(write_only=True, required=True)
    sedes = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        help_text="Lista de sedes con rol y oficina: [{'sede_id': '...', 'rol': 'anfitrion', 'sede_unidad_id': '...'}]"
    )

    class Meta:
        model = Usuario
        fields = [
            'username', 'email', 'nombre_completo', 'cargo', 'jefe_inmediato',
            'rol_global', 'departamento', 'password', 'sedes'
        ]

    def validate_password(self, value: str) -> str:
        from django.contrib.auth.password_validation import validate_password as django_validate_password
        django_validate_password(value)
        return value

    def create(self, validated_data):
        sedes_data = validated_data.pop('sedes', [])
        password = validated_data.pop('password')
        user = Usuario.objects.create_user(**validated_data, password=password)
        _sync_usuario_sedes(user, sedes_data)
        return user


class UsuarioUpdateSerializer(serializers.ModelSerializer):
    """Serializer para actualizar usuario."""
    sedes = serializers.ListField(
        child=serializers.DictField(),
        required=False
    )

    class Meta:
        model = Usuario
        fields = [
            'email', 'nombre_completo', 'cargo', 'jefe_inmediato',
            'rol_global', 'departamento', 'is_active', 'is_staff', 'sedes'
        ]

    def update(self, instance, validated_data):
        sedes_data = validated_data.pop('sedes', None)
        request = self.context.get('request')
        if request is not None and getattr(request.user, 'rol_global', None) != 'super_admin':
            validated_data.pop('is_staff', None)
            validated_data.pop('is_superuser', None)
            validated_data.pop('rol_global', None)

        user = super().update(instance, validated_data)
        if sedes_data is not None:
            allowed_sede_ids = self.context.get('allowed_sede_ids')
            if allowed_sede_ids is not None:
                allowed_set = {str(sid) for sid in allowed_sede_ids}
                user.sedes_asignadas.filter(sede_id__in=allowed_set).delete()
                scoped_sedes = [s for s in sedes_data if str(s.get('sede_id', '')) in allowed_set]
                _sync_usuario_sedes(user, scoped_sedes)
            else:
                user.sedes_asignadas.all().delete()
                _sync_usuario_sedes(user, sedes_data)
        return user


class UsuarioListSerializer(serializers.ModelSerializer):
    """Serializer ligero para listados."""
    sedes_count = serializers.SerializerMethodField()
    sedes_asignadas = serializers.SerializerMethodField()
    departamento_codigo = serializers.CharField(source='departamento.codigo', read_only=True, default=None)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True, default=None)
    jefe_inmediato_nombre = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = [
            'id', 'username', 'email', 'nombre_completo', 'cargo',
            'jefe_inmediato', 'jefe_inmediato_nombre',
            'rol_global', 'departamento', 'departamento_codigo', 'departamento_nombre',
            'is_active', 'creado_en', 'sedes_count', 'sedes_asignadas'
        ]

    def get_jefe_inmediato_nombre(self, obj):
        if not obj.jefe_inmediato:
            return None
        return obj.jefe_inmediato.nombre_completo or obj.jefe_inmediato.username

    def get_sedes_count(self, obj):
        return obj.sedes_asignadas.filter(sede__activa=True).count()

    def get_sedes_asignadas(self, obj):
        sedes = obj.sedes_asignadas.select_related('sede', 'sede_unidad').filter(sede__activa=True)
        return [
            {
                'id': str(us.sede.id),
                'codigo': us.sede.codigo,
                'nombre': us.sede.nombre,
                'rol': us.rol,
                'sede_unidad_id': str(us.sede_unidad_id) if us.sede_unidad_id else None,
                'sede_unidad_nombre': us.sede_unidad.nombre_local if us.sede_unidad else None,
                'piso_ubicacion': us.sede_unidad.piso_ubicacion if us.sede_unidad else None,
            }
            for us in sedes
        ]

# ==============================================================================
# USUARIO SEDE SERIALIZERS
# ==============================================================================

class UsuarioSedeSerializer(serializers.ModelSerializer):
    """Serializer para UsuarioSede (lectura)."""
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    sede_nombre = serializers.CharField(source='sede.nombre', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    usuario_nombre = serializers.CharField(source='usuario.nombre_completo', read_only=True)
    area_nombre = serializers.CharField(source='area.nombre', read_only=True, default=None)
    sede_unidad_nombre = serializers.CharField(source='sede_unidad.nombre_local', read_only=True, default=None)

    class Meta:
        model = UsuarioSede
        fields = [
            'id', 'usuario', 'usuario_username', 'usuario_nombre',
            'sede', 'sede_codigo', 'sede_nombre', 'rol',
            'tipo_alcance', 'estado_alcance',
            'area', 'area_nombre', 'sede_unidad', 'sede_unidad_nombre',
            'permisos_extra', 'permisos_denegados',
        ]
        read_only_fields = ['id']


class UsuarioSedeCreateSerializer(serializers.ModelSerializer):
    """Serializer para asignar rol de usuario en sede."""
    class Meta:
        model = UsuarioSede
        fields = [
            'usuario', 'sede', 'rol',
            'tipo_alcance', 'estado_alcance', 'area', 'sede_unidad',
            'permisos_extra', 'permisos_denegados',
        ]


class RolPermisoSerializer(serializers.ModelSerializer):
    """Serializer para plantillas parametrizables de roles y permisos."""
    class Meta:
        model = RolPermiso
        fields = ['id', 'organizacion', 'rol', 'nombre_display', 'descripcion', 'permisos', 'es_sistema', 'actualizado_en']
        read_only_fields = ['id', 'organizacion', 'es_sistema', 'actualizado_en']

# ==============================================================================
# CONFIGURACION SEDE SERIALIZERS
# ==============================================================================

class ConfiguracionSedeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConfiguracionSede
        fields = ['id', 'clave', 'valor', 'descripcion', 'actualizado_en']
        read_only_fields = ['id', 'actualizado_en']

class ConfiguracionSedeCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConfiguracionSede
        fields = ['clave', 'valor', 'descripcion']

# ==============================================================================
# ORGANIZACION SERIALIZERS
# ==============================================================================

class OrganizacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organizacion
        fields = ['id', 'nombre', 'rif', 'activa', 'creado_en', 'actualizado_en']
        read_only_fields = ['id', 'creado_en', 'actualizado_en']

class OrganizacionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organizacion
        fields = ['nombre', 'rif', 'activa']


# ==============================================================================
# MATRIZ TERRITORIAL / FUNCIONAL SERIALIZERS
# ==============================================================================

class AreaFuncionalSerializer(serializers.ModelSerializer):
    class Meta:
        model = AreaFuncional
        fields = ['id', 'organizacion', 'codigo', 'nombre', 'naturaleza', 'activa']
        read_only_fields = ['id', 'organizacion']


class SedeUnidadSerializer(serializers.ModelSerializer):
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    sede_nombre = serializers.CharField(source='sede.nombre', read_only=True)
    sede_estado = serializers.CharField(source='sede.estado', read_only=True)
    area_codigo = serializers.CharField(source='area.codigo', read_only=True)
    area_nombre = serializers.CharField(source='area.nombre', read_only=True)
    area_naturaleza = serializers.CharField(source='area.naturaleza', read_only=True)

    class Meta:
        model = SedeUnidad
        fields = [
            'id', 'sede', 'sede_codigo', 'sede_nombre', 'sede_estado',
            'area', 'area_codigo', 'area_nombre', 'area_naturaleza',
            'nombre_local', 'piso_ubicacion', 'activa',
        ]
        read_only_fields = ['id', 'sede']
