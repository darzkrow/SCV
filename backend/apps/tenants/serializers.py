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
            for us in user.sedes_asignadas.select_related('sede', 'sede__sede_principal').filter(sede__activa=True):
                sedes_data.append({
                    "id": str(us.sede.id),
                    "codigo": us.sede.codigo,
                    "nombre": us.sede.nombre,
                    "tipo_sede": us.sede.tipo_sede,
                    "sede_principal_id": str(us.sede.sede_principal_id) if us.sede.sede_principal_id else None,
                    "prefijo_carnet": us.sede.prefijo_carnet,
                    "rol": normalize_role(us.rol),
                    "permisos": sorted(list(get_user_permissions(user, us.sede.id))),
                })

        data['user'] = {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "nombre_completo": user.nombre_completo,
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
            'direccion', 'ciudad', 'estado', 'timezone', 'activa',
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

class UsuarioSerializer(serializers.ModelSerializer):
    """Serializer completo para Usuario (lectura)."""
    sedes_asignadas = serializers.SerializerMethodField()
    departamento_codigo = serializers.CharField(source='departamento.codigo', read_only=True, default=None)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True, default=None)
    
    class Meta:
        model = Usuario
        fields = [
            'id', 'username', 'email', 'nombre_completo', 'rol_global',
            'departamento', 'departamento_codigo', 'departamento_nombre',
            'is_active', 'is_staff', 'creado_en', 'organizacion', 'sedes_asignadas'
        ]
        read_only_fields = ['id', 'creado_en', 'organizacion']
    
    def get_sedes_asignadas(self, obj):
        sedes = obj.sedes_asignadas.select_related('sede').filter(sede__activa=True)
        return [
            {
                'id': str(us.sede.id),
                'codigo': us.sede.codigo,
                'nombre': us.sede.nombre,
                'rol': us.rol
            }
            for us in sedes
        ]

class UsuarioCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear usuario (solo super_admin)."""
    password = serializers.CharField(write_only=True, required=True)
    sedes = serializers.ListField(
        child=serializers.DictField(child=serializers.CharField()),
        required=False,
        help_text="Lista de sedes con rol: [{'sede_id': '...', 'rol': 'admin_sede'}]"
    )
    
    class Meta:
        model = Usuario
        fields = ['username', 'email', 'nombre_completo', 'rol_global', 'departamento', 'password', 'sedes']
    
    def create(self, validated_data):
        sedes_data = validated_data.pop('sedes', [])
        password = validated_data.pop('password')
        user = Usuario.objects.create_user(**validated_data, password=password)
        
        # Asignar sedes si se proporcionaron
        for sede_data in sedes_data:
            from .models import UsuarioSede, Sede
            sede_id = sede_data.get('sede_id')
            rol = sede_data.get('rol', 'recepcion')
            try:
                sede = Sede.objects.get(id=sede_id, activa=True)
                UsuarioSede.objects.create(usuario=user, sede=sede, rol=rol)
            except Sede.DoesNotExist:
                pass
        
        return user

class UsuarioUpdateSerializer(serializers.ModelSerializer):
    """Serializer para actualizar usuario."""
    sedes = serializers.ListField(
        child=serializers.DictField(child=serializers.CharField()),
        required=False
    )
    
    class Meta:
        model = Usuario
        fields = ['email', 'nombre_completo', 'rol_global', 'departamento', 'is_active', 'is_staff', 'sedes']
    
    def update(self, instance, validated_data):
        sedes_data = validated_data.pop('sedes', None)
        user = super().update(instance, validated_data)
        
        if sedes_data is not None:
            # Eliminar asignaciones existentes y crear nuevas
            from .models import UsuarioSede, Sede
            user.sedes_asignadas.all().delete()
            for sede_data in sedes_data:
                sede_id = sede_data.get('sede_id')
                rol = sede_data.get('rol', 'recepcion')
                try:
                    sede = Sede.objects.get(id=sede_id, activa=True)
                    UsuarioSede.objects.create(usuario=user, sede=sede, rol=rol)
                except Sede.DoesNotExist:
                    pass
        
        return user

class UsuarioListSerializer(serializers.ModelSerializer):
    """Serializer ligero para listados."""
    sedes_count = serializers.SerializerMethodField()
    departamento_codigo = serializers.CharField(source='departamento.codigo', read_only=True, default=None)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True, default=None)
    
    class Meta:
        model = Usuario
        fields = [
            'id', 'username', 'email', 'nombre_completo', 'rol_global',
            'departamento', 'departamento_codigo', 'departamento_nombre',
            'is_active', 'creado_en', 'sedes_count'
        ]
    
    def get_sedes_count(self, obj):
        return obj.sedes_asignadas.filter(sede__activa=True).count()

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
