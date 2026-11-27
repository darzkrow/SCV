from rest_framework import serializers
from .models import Visitante, Visita
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.tenants.models import Departamento
from apps.core.validators import venezuelan_dni_validator, e164_phone_validator


class VisitanteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Visitante
        fields = [
            'id', 'tipo_documento', 'dni', 'nombre_completo',
            'telefono_e164', 'consentimiento_datos', 'creado_en'
        ]


class VisitaSerializer(serializers.ModelSerializer):
    visitante = VisitanteSerializer(read_only=True)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True)
    carnet_numero = serializers.CharField(source='carnet.numero', read_only=True)

    class Meta:
        model = Visita
        fields = [
            'id', 'codigo_visita', 'visitante', 'departamento', 'departamento_nombre',
            'anfitrion_nombre', 'fecha_cita', 'hora_cita_estimada', 'hora_entrada',
            'hora_salida', 'estado', 'tipo_ingreso', 'numero_acompanantes',
            'carnet', 'carnet_numero', 'observaciones_recepcion', 'creado_en'
        ]


class PreRegistroSerializer(serializers.Serializer):
    """Serializer para pre-registro de visitante."""
    tipo_documento = serializers.ChoiceField(choices=Visitante.TIPOS_DOC, default='V')
    dni = serializers.CharField(max_length=25, validators=[venezuelan_dni_validator])
    nombre_completo = serializers.CharField(max_length=150)
    telefono_e164 = serializers.CharField(max_length=25, validators=[e164_phone_validator])
    consentimiento_datos = serializers.BooleanField()
    departamento = serializers.UUIDField()
    anfitrion_nombre = serializers.CharField(max_length=120)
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
        """Valida que el departamento pertenezca a la sede del request."""
        request = self.context.get('request')
        if request and hasattr(request, 'sede_id'):
            if not Departamento.objects.filter(id=value, sede_id=request.sede_id, activo=True).exists():
                raise serializers.ValidationError("El departamento no existe o no pertenece a esta sede.")
        return value

    def validate(self, attrs):
        """Validación a nivel de objeto: unicidad DNI por org + fecha + sede (RN-01)."""
        request = self.context.get('request')
        if request and hasattr(request, 'sede_id'):
            from django.utils import timezone
            from apps.tenants.models import Sede
            
            sede_id = request.sede_id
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
        return attrs


class PreRegistroResponseSerializer(serializers.Serializer):
    """Serializer para respuesta de pre-registro."""
    codigo_visita = serializers.CharField()
    visita = VisitaSerializer()


class CheckInSerializer(serializers.Serializer):
    """Serializer para check-in (multipart/form-data)."""
    carnet_id = serializers.UUIDField()
    foto = serializers.ImageField(required=True)
    observaciones_recepcion = serializers.CharField(required=False, allow_blank=True, max_length=500)
    observaciones_seguridad = serializers.CharField(required=False, allow_blank=True, max_length=500)
    
    # Campos para estacionamiento vehicular
    placa = serializers.CharField(max_length=20, required=False, allow_blank=True)
    marca_modelo = serializers.CharField(max_length=80, required=False, allow_blank=True)
    color = serializers.CharField(max_length=40, required=False, allow_blank=True)
    zona = serializers.CharField(max_length=40, required=False, allow_blank=True)
    nivel = serializers.CharField(max_length=20, required=False, allow_blank=True)
    plaza_numero = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def validate_carnet_id(self, value):
        """Valida que el carnet exista, pertenezca a la sede y esté DISPONIBLE.
        Nota: El bloqueo select_for_update(nowait=True) se hace en la vista dentro de la transacción.
        """
        request = self.context.get('request')
        if request and hasattr(request, 'sede_id'):
            try:
                carnet = Carnet.objects.get(
                    id=value, sede_id=request.sede_id, estado='DISPONIBLE', activo=True
                )
            except Carnet.DoesNotExist:
                raise serializers.ValidationError("Carnet no encontrado, no pertenece a esta sede, no está disponible o no está activo.")
        return value

    def validate(self, attrs):
        """Validaciones cruzadas para estacionamiento vehicular."""
        request = self.context.get('request')
        visita_id = self.context.get('visita_id')
        
        if visita_id:
            try:
                visita = Visita.objects.get(id=visita_id, sede_id=request.sede_id)
            except Visita.DoesNotExist:
                raise serializers.ValidationError("Visita no encontrada en esta sede.")
            
            if visita.estado != 'PRE_REGISTRADO':
                raise serializers.ValidationError(f"Solo visitas en estado PRE_REGISTRADO pueden hacer check-in. Estado actual: {visita.get_estado_display()}")
            
            # Validar campos de estacionamiento si tipo_ingreso es VEHICULAR
            if visita.tipo_ingreso == 'VEHICULAR':
                required_fields = ['placa', 'zona', 'plaza_numero']
                missing = [f for f in required_fields if not attrs.get(f)]
                if missing:
                    raise serializers.ValidationError({
                        field: "Este campo es obligatorio para ingreso vehicular." for field in missing
                    })
        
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
        visita_id = self.context.get('visita_id')
        
        if visita_id:
            try:
                visita = Visita.objects.select_related('carnet').get(id=visita_id, sede_id=request.sede_id)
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
    visitante_nombre = serializers.CharField(source='visitante.nombre_completo', read_only=True)
    visitante_dni = serializers.CharField(source='visitante.dni', read_only=True)
    visitante_tipo_documento = serializers.CharField(source='visitante.tipo_documento', read_only=True)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True)
    carnet_numero = serializers.CharField(source='carnet.numero', read_only=True)

    class Meta:
        model = Visita
        fields = [
            'id', 'codigo_visita', 'visitante_nombre', 'visitante_dni', 'visitante_tipo_documento',
            'departamento', 'departamento_nombre', 'anfitrion_nombre', 'fecha_cita', 'hora_cita_estimada',
            'hora_entrada', 'hora_salida', 'estado', 'tipo_ingreso', 'numero_acompanantes',
            'carnet_numero', 'observaciones_recepcion', 'creado_en'
        ]


class EstacionamientoSerializer(serializers.ModelSerializer):
    """Serializer para estacionamiento."""
    class Meta:
        model = Estacionamiento
        fields = [
            'id', 'placa', 'marca_modelo', 'color', 'zona', 'nivel', 'plaza_numero',
            'hora_ingreso', 'hora_liberacion', 'estado'
        ]
        read_only_fields = ['id', 'hora_ingreso', 'estado']