import re
from rest_framework import serializers
from .models import Visitante, Visita, Empresa
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.tenants.models import Departamento
from apps.core.validators import venezuelan_dni_validator, e164_phone_validator


class EmpresaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Empresa
        fields = ['id', 'nombre', 'rif', 'activa', 'creado_en']
        read_only_fields = ['id', 'creado_en']


class VisitanteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Visitante
        fields = [
            'id', 'tipo_documento', 'dni', 'nombre_completo',
            'telefono_e164', 'consentimiento_datos', 'creado_en'
        ]


class VisitaSerializer(serializers.ModelSerializer):
    visitante = VisitanteSerializer(read_only=True)
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    sede_nombre = serializers.CharField(source='sede.nombre', read_only=True)
    departamento_codigo = serializers.CharField(source='departamento.codigo', read_only=True)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True)
    carnet_numero = serializers.CharField(source='carnet.numero', read_only=True)

    class Meta:
        model = Visita
        fields = [
            'id', 'codigo_visita', 'visitante',
            'sede', 'sede_codigo', 'sede_nombre',
            'departamento', 'departamento_codigo', 'departamento_nombre',
            'anfitrion_nombre', 'motivo_categoria', 'empresa_procedencia',
            'familiar_de_empleado', 'parentesco', 'fecha_cita', 'hora_cita_estimada', 'hora_entrada',
            'hora_salida', 'estado', 'tipo_ingreso', 'numero_acompanantes',
            'carnet', 'carnet_numero', 'observaciones_recepcion', 'creado_en'
        ]


class PreRegistroSerializer(serializers.Serializer):
    """Serializer para pre-registro de visitante (sin carnet ni puesto)."""
    tipo_documento = serializers.ChoiceField(choices=Visitante.TIPOS_DOC, default='V')
    dni = serializers.CharField(max_length=25, validators=[venezuelan_dni_validator])
    nombre_completo = serializers.CharField(max_length=150)
    telefono_e164 = serializers.CharField(max_length=25, validators=[e164_phone_validator])
    consentimiento_datos = serializers.BooleanField()
    departamento = serializers.UUIDField(required=False, allow_null=True)
    sede_unidad = serializers.UUIDField(required=False, allow_null=True)
    anfitrion_nombre = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    motivo_categoria = serializers.ChoiceField(choices=Visita.MOTIVOS_VISITA, default='PERSONAL')
    empresa = serializers.UUIDField(required=False, allow_null=True)
    empresa_procedencia = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    familiar_de_empleado = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    parentesco = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')
    fecha_cita = serializers.DateField()
    hora_cita_estimada = serializers.TimeField(required=False, allow_null=True)
    tipo_ingreso = serializers.ChoiceField(choices=Visita.TIPOS_INGRESO, default='PEATONAL')
    numero_acompanantes = serializers.IntegerField(min_value=0, max_value=10, default=0)
    observaciones_recepcion = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate_consentimiento_datos(self, value):
        if not value:
            raise serializers.ValidationError("El consentimiento de datos es obligatorio (RF-05, RN-04).")
        return value

    def validate_departamento(self, value):
        """Valida que el departamento pertenezca a la sede y al perfil del usuario si tiene uno asignado."""
        if not value:
            return None
        request = self.context.get('request')
        sede_id = self.context.get('sede_id') or getattr(request, 'sede_id', None)
        if sede_id:
            if not Departamento.objects.filter(id=value, sede_id=sede_id, activo=True).exists():
                raise serializers.ValidationError("El departamento no existe o no pertenece a esta sede.")
        user = getattr(request, 'user', None)
        if user and getattr(user, 'is_authenticated', False):
            if getattr(user, 'rol_global', None) != 'super_admin' and getattr(user, 'departamento_id', None):
                if str(value) != str(user.departamento_id):
                    raise serializers.ValidationError(
                        "Su perfil de usuario solo está autorizado para pre-registrar visitas de su departamento asignado."
                    )
        return value

    def validate_sede_unidad(self, value):
        """Valida que la SedeUnidad exista y pertenezca a la sede física destino."""
        if not value:
            return None
        from apps.tenants.models import SedeUnidad
        request = self.context.get('request')
        sede_id = self.context.get('sede_id') or getattr(request, 'sede_id', None)
        qs = SedeUnidad.objects.filter(id=value, activa=True)
        if sede_id:
            qs = qs.filter(sede_id=sede_id)
        if not qs.exists():
            raise serializers.ValidationError("La oficina/unidad no existe o no está habilitada en esta sede.")
        return value

    def validate(self, attrs):
        """Validación a nivel de objeto: unidad/departamento requerido y unicidad DNI por org + fecha + sede (RN-01)."""
        if not attrs.get('sede_unidad') and not attrs.get('departamento'):
            raise serializers.ValidationError({
                'sede_unidad': "Debe seleccionar una oficina (SedeUnidad) o un departamento destino."
            })
        request = self.context.get('request')
        sede_id = self.context.get('sede_id') or getattr(request, 'sede_id', None)
        if sede_id:
            from apps.tenants.models import Sede
            dni = attrs['dni']
            fecha_cita = attrs['fecha_cita']
            
            # Verificar si ya existe una visita PRE_REGISTRADA o EN_INSTALACIONES para este DNI en esta sede y fecha
            try:
                sede = Sede.objects.get(id=sede_id)
                organizacion = sede.organizacion
                
                visita_existente = Visita.objects.filter(
                    visitante__organizacion=organizacion,
                    visitante__dni=dni,
                    sede=sede,
                    fecha_cita=fecha_cita,
                    estado__in=['PRE_REGISTRADO', 'EN_INSTALACIONES']
                ).exists()
                
                if visita_existente:
                    raise serializers.ValidationError({
                        'dni': f"Ya existe una visita activa o pre-registrada para este DNI en esta sede y fecha (RN-01)."
                    })
            except Sede.DoesNotExist:
                pass

        # Saneamiento en mayúsculas y colapso de espacios para campos nominales
        for field in ('nombre_completo', 'anfitrion_nombre', 'empresa_procedencia', 'familiar_de_empleado', 'parentesco'):
            if attrs.get(field):
                attrs[field] = ' '.join(str(attrs[field]).split()).upper()

        motivo = attrs.get('motivo_categoria', 'PERSONAL')
        if motivo == 'EMPRESA' and not attrs.get('empresa') and not (attrs.get('empresa_procedencia') or '').strip():
            raise serializers.ValidationError({
                'empresa_procedencia': "Debe seleccionar o registrar a qué empresa representa el visitante."
            })
        if motivo == 'MEDICA' and not (attrs.get('familiar_de_empleado') or '').strip():
            raise serializers.ValidationError({
                'familiar_de_empleado': "Debe indicar el nombre del empleado del cual es familiar."
            })
        return attrs


class PreRegistroResponseSerializer(serializers.Serializer):
    """Serializer para respuesta de pre-registro."""
    codigo_visita = serializers.CharField()
    visita = VisitaSerializer()


class CheckInSerializer(serializers.Serializer):
    """Serializer para check-in (multipart/form-data)."""
    carnet_id = serializers.UUIDField(required=False)
    carnet_numero = serializers.CharField(max_length=20, required=False, allow_blank=True)
    sin_carnet = serializers.BooleanField(required=False, default=False)
    auto_asignar_carnet = serializers.BooleanField(required=False, default=False)
    rol_vehiculo = serializers.ChoiceField(
        choices=['N/A', 'CONDUCTOR', 'ACOMPANANTE'], required=False
    )
    foto = serializers.ImageField(required=False, allow_null=True)
    tipo_ingreso = serializers.ChoiceField(
        choices=['PEATONAL', 'VEHICULAR', 'ACOMPAÑADO'], required=False
    )
    observaciones_recepcion = serializers.CharField(required=False, allow_blank=True, max_length=500)
    observaciones_seguridad = serializers.CharField(required=False, allow_blank=True, max_length=500)
    
    # Campos para estacionamiento vehicular
    placa = serializers.CharField(max_length=20, required=False, allow_blank=True)
    marca_modelo = serializers.CharField(max_length=80, required=False, allow_blank=True)
    color = serializers.CharField(max_length=40, required=False, allow_blank=True)
    zona = serializers.CharField(max_length=40, required=False, allow_blank=True)
    nivel = serializers.CharField(max_length=20, required=False, allow_blank=True)
    plaza_numero = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def _resolve_carnet(self, sede_id, carnet_id=None, carnet_numero=None):
        """Resuelve un carnet disponible por UUID o por número/sufijo numérico (ej. '88' -> 'CEN-088')."""
        if carnet_id:
            try:
                return Carnet.objects.get(
                    id=carnet_id, sede_id=sede_id, estado='DISPONIBLE', activo=True
                )
            except Carnet.DoesNotExist:
                raise serializers.ValidationError({
                    'carnet_id': "Carnet no encontrado, no pertenece a esta sede, no está disponible o no está activo."
                })

        raw = (carnet_numero or '').strip().upper()
        if not raw:
            raise serializers.ValidationError({
                'carnet_numero': "Debe indicar el carnet a asignar (número o ID)."
            })

        exact = Carnet.objects.filter(
            sede_id=sede_id, numero__iexact=raw, estado='DISPONIBLE', activo=True
        ).first()
        if exact:
            return exact

        if raw.isdigit():
            target_num = int(raw)
            disponibles = Carnet.objects.filter(
                sede_id=sede_id, estado='DISPONIBLE', activo=True
            ).order_by('numero')
            matches = []
            for c in disponibles:
                m = re.search(r'(\d+)$', c.numero or '')
                if m and int(m.group(1)) == target_num:
                    matches.append(c)
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise serializers.ValidationError({
                    'carnet_numero': f"Múltiples carnets coinciden con '{raw}': {', '.join(c.numero for c in matches[:5])}. Especifique el código completo."
                })

        raise serializers.ValidationError({
            'carnet_numero': f"Carnet '{raw}' no encontrado o no está disponible en esta sede."
        })

    def validate(self, attrs):
        """Validaciones cruzadas para carnet, estacionamiento vehicular y saneamiento."""
        for key in ('placa', 'marca_modelo', 'color', 'zona', 'nivel', 'plaza_numero', 'carnet_numero'):
            if attrs.get(key):
                attrs[key] = ' '.join(str(attrs[key]).split()).upper()

        request = self.context.get('request')
        sede_id = self.context.get('sede_id') or getattr(request, 'sede_id', None)
        visita_id = self.context.get('visita_id')

        if sede_id:
            if attrs.get('sin_carnet'):
                attrs['carnet'] = None
            elif attrs.get('auto_asignar_carnet') and not attrs.get('carnet_id') and not (attrs.get('carnet_numero') or '').strip():
                auto_c = Carnet.objects.filter(
                    sede_id=sede_id, estado='DISPONIBLE', activo=True
                ).order_by('numero').first()
                if not auto_c:
                    raise serializers.ValidationError({
                        'carnet_numero': "No hay carnets disponibles en esta sede para autoasignar."
                    })
                attrs['carnet'] = auto_c
            else:
                attrs['carnet'] = self._resolve_carnet(
                    sede_id,
                    carnet_id=attrs.get('carnet_id'),
                    carnet_numero=attrs.get('carnet_numero'),
                )
        
        if visita_id and sede_id:
            try:
                visita = Visita.objects.get(id=visita_id, sede_id=sede_id)
            except Visita.DoesNotExist:
                raise serializers.ValidationError("Visita no encontrada en esta sede.")
            
            if visita.estado != 'PRE_REGISTRADO':
                raise serializers.ValidationError(f"Solo visitas en estado PRE_REGISTRADO pueden hacer check-in. Estado actual: {visita.get_estado_display()}")
            
            effective_tipo = attrs.get('tipo_ingreso') or visita.tipo_ingreso
            if effective_tipo == 'VEHICULAR':
                if not attrs.get('zona') and attrs.get('plaza_numero'):
                    attrs['zona'] = 'GENERAL'
                required_fields = ['placa', 'zona', 'plaza_numero']
                missing = [f for f in required_fields if not attrs.get(f)]
                if missing:
                    raise serializers.ValidationError({
                        field: "Este campo es obligatorio para ingreso vehicular." for field in missing
                    })
                from apps.parking.services import validar_plaza_en_sede
                try:
                    zona_oficial = validar_plaza_en_sede(sede_id, attrs['plaza_numero'], exclude_visita_id=visita.id)
                    if zona_oficial:
                        attrs['zona'] = zona_oficial
                except ValueError as exc:
                    raise serializers.ValidationError({'plaza_numero': str(exc)})
        
        return attrs


class CheckOutSerializer(serializers.Serializer):
    """Serializer para check-out."""
    ESTADO_CARNET_CHOICES = [
        ('DEVUELTO', 'Devuelto'),
        ('EXTRAVIADO', 'Extraviado'),
        ('DAÑADO', 'Dañado'),
        ('RETENIDO', 'Retenido'),
    ]
    
    estado_carnet = serializers.ChoiceField(choices=ESTADO_CARNET_CHOICES)
    observaciones_seguridad = serializers.CharField(required=False, allow_blank=True, max_length=500)
    incidente_descripcion = serializers.CharField(required=False, allow_blank=True, max_length=1000)

    def validate(self, attrs):
        """Validaciones cruzadas."""
        request = self.context.get('request')
        sede_id = self.context.get('sede_id') or getattr(request, 'sede_id', None)
        visita_id = self.context.get('visita_id')
        
        if visita_id and sede_id:
            try:
                visita = Visita.objects.select_related('carnet').get(id=visita_id, sede_id=sede_id)
            except Visita.DoesNotExist:
                raise serializers.ValidationError("Visita no encontrada en esta sede.")
            
            if visita.estado != 'EN_INSTALACIONES':
                raise serializers.ValidationError(f"Solo visitas EN_INSTALACIONES pueden hacer check-out. Estado actual: {visita.get_estado_display()}")
            
            if not visita.carnet:
                raise serializers.ValidationError("La visita no tiene carnet asignado.")
            
            # Si el carnet no es DEVUELTO, requerir descripción de incidente
            if attrs['estado_carnet'] != 'DEVUELTO' and not attrs.get('incidente_descripcion'):
                raise serializers.ValidationError({
                    'incidente_descripcion': "Obligatorio cuando el carnet no se devuelve en buen estado."
                })
        
        return attrs


class CarnetSerializer(serializers.ModelSerializer):
    """Serializer para CRUD de carnets."""
    class Meta:
        model = Carnet
        fields = ['id', 'numero', 'estado', 'activo']
        read_only_fields = ['id']


class CarnetLoteSerializer(serializers.Serializer):
    """Serializer para creación en lote de carnets."""
    inicio = serializers.IntegerField(min_value=1, max_value=999999)
    cantidad = serializers.IntegerField(min_value=1, max_value=500)
    prefijo = serializers.CharField(max_length=10, required=False, default='')


class FotoSerializer(serializers.Serializer):
    """Serializer para respuesta de foto."""
    width = serializers.IntegerField()
    height = serializers.IntegerField()
    format = serializers.CharField()
    size_bytes = serializers.IntegerField()


class VisitaListSerializer(serializers.ModelSerializer):
    """Serializer optimizado para listas de visitas."""
    visitante_id = serializers.UUIDField(source='visitante.id', read_only=True)
    visitante_nombre = serializers.CharField(source='visitante.nombre_completo', read_only=True)
    visitante_dni = serializers.CharField(source='visitante.dni', read_only=True)
    visitante_tipo_documento = serializers.CharField(source='visitante.tipo_documento', read_only=True)
    tiene_foto = serializers.SerializerMethodField()
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    sede_nombre = serializers.CharField(source='sede.nombre', read_only=True)
    sede_estado = serializers.CharField(source='sede.estado', read_only=True)
    sede_unidad_nombre = serializers.CharField(source='sede_unidad.nombre_local', read_only=True, default=None)
    area_id = serializers.UUIDField(source='sede_unidad.area_id', read_only=True, default=None)
    area_nombre = serializers.CharField(source='sede_unidad.area.nombre', read_only=True, default=None)
    area_naturaleza = serializers.CharField(source='sede_unidad.area.naturaleza', read_only=True, default=None)
    departamento_codigo = serializers.CharField(source='departamento.codigo', read_only=True)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True)
    carnet_numero = serializers.CharField(source='carnet.numero', read_only=True)
    puesto_codigo = serializers.SerializerMethodField()
    placa = serializers.SerializerMethodField()
    vehiculo_marca_modelo = serializers.SerializerMethodField()
    vehiculo_color = serializers.SerializerMethodField()
    notificacion_acuse = serializers.SerializerMethodField()

    class Meta:
        model = Visita
        fields = [
            'id', 'codigo_visita', 'visitante_id', 'visitante_nombre', 'visitante_dni', 'visitante_tipo_documento',
            'tiene_foto', 'sede', 'sede_codigo', 'sede_nombre', 'sede_estado',
            'sede_unidad', 'sede_unidad_nombre', 'area_id', 'area_nombre', 'area_naturaleza',
            'departamento', 'departamento_codigo', 'departamento_nombre', 'anfitrion_nombre',
            'motivo_categoria', 'empresa_procedencia', 'familiar_de_empleado', 'parentesco',
            'fecha_cita', 'hora_cita_estimada',
            'hora_entrada', 'hora_salida', 'estado', 'tipo_ingreso', 'rol_vehiculo', 'numero_acompanantes',
            'carnet_numero', 'puesto_codigo', 'placa', 'vehiculo_marca_modelo', 'vehiculo_color',
            'observaciones_recepcion', 'creado_en', 'notificacion_acuse'
        ]

    def get_puesto_codigo(self, obj):
        est = getattr(obj, 'estacionamiento', None)
        return est.plaza_numero if est else None

    def get_placa(self, obj):
        est = getattr(obj, 'estacionamiento', None)
        return est.placa if est else (obj.placa_vehiculo or None)

    def get_vehiculo_marca_modelo(self, obj):
        est = getattr(obj, 'estacionamiento', None)
        return est.marca_modelo if (est and est.marca_modelo) else (obj.vehiculo_marca_modelo or None)

    def get_vehiculo_color(self, obj):
        est = getattr(obj, 'estacionamiento', None)
        return est.color if (est and est.color) else (obj.vehiculo_color or None)

    def get_tiene_foto(self, obj):
        return bool(getattr(obj.visitante, 'foto_storage_path', None))

    def get_notificacion_acuse(self, obj):
        notif = obj.notificaciones.order_by('-creado_en').first()
        if not notif:
            return None
        return {
            'estado_acuse': notif.estado_acuse,
            'nota_acuse': notif.nota_acuse,
            'acuse_por_nombre': (notif.acuse_por.nombre_completo or notif.acuse_por.username) if notif.acuse_por else '',
        }


class EstacionamientoSerializer(serializers.ModelSerializer):
    """Serializer para estacionamiento."""
    class Meta:
        model = Estacionamiento
        fields = [
            'id', 'placa', 'marca_modelo', 'color', 'zona', 'nivel', 'plaza_numero',
            'hora_ingreso', 'hora_liberacion', 'estado'
        ]
        read_only_fields = ['id', 'hora_ingreso', 'estado']