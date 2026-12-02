"""
Serializers para el módulo de Estacionamiento (Parking).
"""
from rest_framework import serializers
from .models import Estacionamiento, ZonaEstacionamiento, PuestoEstacionamiento, ReservaPuesto
from apps.visitors.models import Visita
from apps.badges.models import Carnet
from apps.tenants.models import Sede


class EstacionamientoSerializer(serializers.ModelSerializer):
    """Serializer completo para Estacionamiento (lectura)."""
    visita_codigo = serializers.CharField(source='visita.codigo_visita', read_only=True)
    visitante_nombre = serializers.CharField(source='visita.visitante.nombre_completo', read_only=True)
    visitante_dni = serializers.CharField(source='visita.visitante.dni', read_only=True)
    carnet_numero = serializers.CharField(source='visita.carnet.numero', read_only=True)
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    
    class Meta:
        model = Estacionamiento
        fields = [
            'id', 'visita', 'visita_codigo', 'visitante_nombre', 'visitante_dni',
            'carnet_numero', 'placa', 'marca_modelo', 'color',
            'zona', 'nivel', 'plaza_numero',
            'hora_ingreso', 'hora_liberacion', 'estado',
            'sede', 'sede_codigo',
            'creado_en', 'actualizado_en',
        ]
        read_only_fields = ['id', 'sede', 'creado_en', 'actualizado_en']


class EstacionamientoCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear Estacionamiento (check-in vehicular)."""
    visita_id = serializers.UUIDField(write_only=True)
    carnet_id = serializers.UUIDField(write_only=True, required=False)
    
    class Meta:
        model = Estacionamiento
        fields = [
            'visita_id', 'carnet_id',
            'placa', 'marca_modelo', 'color',
            'zona', 'nivel', 'plaza_numero',
        ]
    
    def validate_placa(self, value):
        """Normaliza la placa a mayúsculas sin espacios."""
        return value.upper().replace(' ', '').replace('-', '')
    
    def validate(self, attrs):
        """Validaciones cruzadas."""
        visita_id = attrs.get('visita_id')
        sede_id = self.context.get('sede_id')
        
        # Validar que la visita existe y está en la sede correcta
        try:
            visita = Visita.objects.select_related('carnet').get(id=visita_id, sede_id=sede_id)
        except Visita.DoesNotExist:
            raise serializers.ValidationError({'visita_id': 'Visita no encontrada en esta sede.'})
        
        if visita.estado != 'EN_INSTALACIONES':
            raise serializers.ValidationError({'visita_id': 'La visita debe estar en estado EN_INSTALACIONES.'})
        
        if visita.tipo_ingreso != 'VEHICULAR':
            raise serializers.ValidationError({'visita_id': 'La visita no es de tipo vehicular.'})
        
        # Validar carnet si se proporciona
        carnet_id = attrs.get('carnet_id')
        if carnet_id:
            from apps.badges.models import Carnet
            try:
                carnet = Carnet.objects.get(id=carnet_id, sede_id=sede_id, estado='DISPONIBLE', activo=True)
            except Carnet.DoesNotExist:
                raise serializers.ValidationError({'carnet_id': 'Carnet no disponible.'})
        else:
            # Usar el carnet de la visita si existe
            carnet = visita.carnet
            if not carnet or carnet.estado != 'DISPONIBLE':
                raise serializers.ValidationError({'carnet_id': 'No hay carnet disponible para esta visita.'})
        
        # Validar puesto en la sede/sucursal
        from .services import validar_plaza_en_sede
        try:
            zona_oficial = validar_plaza_en_sede(sede_id, attrs.get('plaza_numero', ''), exclude_visita_id=visita.id)
            if zona_oficial:
                attrs['zona'] = zona_oficial
        except ValueError as exc:
            raise serializers.ValidationError({'plaza_numero': str(exc)})

        attrs['visita'] = visita
        attrs['carnet'] = carnet
        return attrs


class EstacionamientoLiberarSerializer(serializers.Serializer):
    """Serializer para liberar un estacionamiento (check-out)."""
    estado_carnet = serializers.ChoiceField(
        choices=['DEVUELTO', 'EXTRAVIADO', 'RETENIDO', 'DAÑADO'],
        help_text="Estado final del carnet al liberar"
    )
    observaciones_seguridad = serializers.CharField(required=False, allow_blank=True)


class ZonaEstacionamientoSerializer(serializers.ModelSerializer):
    """Serializer para ZonaEstacionamiento."""
    puestos_count = serializers.SerializerMethodField()
    puestos_libres = serializers.SerializerMethodField()
    puestos_ocupados = serializers.SerializerMethodField()
    
    class Meta:
        model = ZonaEstacionamiento
        fields = [
            'id', 'nombre', 'descripcion', 'nivel', 'color_mapa', 'orden',
            'puestos_count', 'puestos_libres', 'puestos_ocupados',
            'creado_en', 'actualizado_en',
        ]
        read_only_fields = ['id', 'creado_en', 'actualizado_en']
    
    def get_puestos_count(self, obj):
        return obj.puestos.filter(activo=True).count()
    
    def get_puestos_libres(self, obj):
        return obj.puestos.filter(activo=True).exclude(
            estacionamientos__estado='OCUPADO'
        ).count()
    
    def get_puestos_ocupados(self, obj):
        return obj.puestos.filter(
            estacionamientos__estado='OCUPADO'
        ).distinct().count()


class PuestoEstacionamientoSerializer(serializers.ModelSerializer):
    """Serializer completo para PuestoEstacionamiento."""
    zona_nombre = serializers.CharField(source='zona.nombre', read_only=True)
    zona_nivel = serializers.CharField(source='zona.nivel', read_only=True)
    estado_actual = serializers.SerializerMethodField()
    ocupacion_actual = serializers.SerializerMethodField()
    
    class Meta:
        model = PuestoEstacionamiento
        fields = [
            'id', 'codigo', 'tipo', 'capacidad', 'activo', 'notas',
            'zona', 'zona_nombre', 'zona_nivel',
            'croquis_x', 'croquis_y', 'croquis_w', 'croquis_h', 'croquis_rot',
            'estado_actual', 'ocupacion_actual',
            'creado_en', 'actualizado_en',
        ]
        read_only_fields = ['id', 'creado_en', 'actualizado_en']
    
    def get_estado_actual(self, obj):
        return obj.estado_actual
    
    def get_ocupacion_actual(self, obj):
        if obj.estado_actual == 'OCUPADO':
            est = obj.estacionamientos.filter(estado='OCUPADO').first()
            if est:
                return {
                    'placa': est.placa,
                    'visitante': est.visita.visitante.nombre_completo,
                    'hora_ingreso': est.hora_ingreso,
                    'visita_id': str(est.visita.id),
                }
        elif obj.estado_actual == 'RESERVADO':
            from django.utils import timezone
            now = timezone.now()
            reserva = obj.reservas.filter(
                fecha_inicio__lte=now, fecha_fin__gte=now, cancelado=False
            ).first()
            if reserva:
                return {
                    'motivo': reserva.motivo,
                    'beneficiario': reserva.beneficiario,
                    'fecha_fin': reserva.fecha_fin,
                }
        return None


class PuestoEstacionamientoCroquisSerializer(serializers.ModelSerializer):
    """Serializer optimizado para el croquis (solo campos necesarios para el SVG)."""
    estado_actual = serializers.SerializerMethodField()
    ocupacion = serializers.SerializerMethodField()
    
    class Meta:
        model = PuestoEstacionamiento
        fields = [
            'id', 'codigo', 'tipo', 'activo',
            'croquis_x', 'croquis_y', 'croquis_w', 'croquis_h', 'croquis_rot',
            'estado_actual', 'ocupacion',
        ]
    
    def get_estado_actual(self, obj):
        return obj.estado_actual
    
    def get_ocupacion(self, obj):
        if obj.estado_actual == 'OCUPADO':
            est = obj.estacionamientos.filter(estado='OCUPADO').first()
            if est:
                return {
                    'placa': est.placa,
                    'visitante': est.visita.visitante.nombre_completo,
                    'hora_ingreso': est.hora_ingreso.isoformat() if est.hora_ingreso else None,
                }
        elif obj.estado_actual == 'RESERVADO':
            from django.utils import timezone
            now = timezone.now()
            reserva = obj.reservas.filter(
                fecha_inicio__lte=now, fecha_fin__gte=now, cancelado=False
            ).first()
            if reserva:
                return {
                    'motivo': reserva.motivo,
                    'beneficiario': reserva.beneficiario,
                    'fecha_fin': reserva.fecha_fin.isoformat(),
                }
        return None


class ReservaPuestoSerializer(serializers.ModelSerializer):
    """Serializer para ReservaPuesto."""
    puesto_codigo = serializers.CharField(source='puesto.codigo', read_only=True)
    creado_por_nombre = serializers.CharField(source='creado_por.nombre_completo', read_only=True)
    
    class Meta:
        model = ReservaPuesto
        fields = [
            'id', 'puesto', 'puesto_codigo', 'motivo', 'beneficiario',
            'fecha_inicio', 'fecha_fin', 'creado_por', 'creado_por_nombre',
            'cancelado', 'creado_en', 'actualizado_en',
        ]
        read_only_fields = ['id', 'creado_por', 'creado_en', 'actualizado_en', 'cancelado']


class ReservaPuestoCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear ReservaPuesto."""
    class Meta:
        model = ReservaPuesto
        fields = ['puesto', 'motivo', 'beneficiario', 'fecha_inicio', 'fecha_fin']
    
    def validate(self, attrs):
        puesto = attrs['puesto']
        fecha_inicio = attrs['fecha_inicio']
        fecha_fin = attrs['fecha_fin']
        
        if fecha_inicio >= fecha_fin:
            raise serializers.ValidationError({'fecha_fin': 'La fecha fin debe ser posterior a la fecha inicio.'})
        
        # Verificar solapamiento con otras reservas activas
        from django.utils import timezone
        solapadas = ReservaPuesto.objects.filter(
            puesto=puesto,
            cancelado=False,
            fecha_inicio__lt=fecha_fin,
            fecha_fin__gt=fecha_inicio,
        )
        if solapadas.exists():
            raise serializers.ValidationError({'puesto': 'El puesto ya tiene una reserva en ese rango horario.'})
        
        # Verificar que el puesto esté activo
        if not puesto.activo:
            raise serializers.ValidationError({'puesto': 'No se puede reservar un puesto inactivo.'})
        
        return attrs


class AsignarPuestoSerializer(serializers.Serializer):
    """Serializer para asignar puesto a visita (endpoint /asignar/)."""
    visita_id = serializers.UUIDField()
    puesto_id = serializers.UUIDField()
    
    def validate(self, attrs):
        sede_id = self.context.get('sede_id')
        visita_id = attrs['visita_id']
        puesto_id = attrs['puesto_id']
        
        # Validar visita
        try:
            visita = Visita.objects.select_related('carnet').get(id=visita_id, sede_id=sede_id)
        except Visita.DoesNotExist:
            raise serializers.ValidationError({'visita_id': 'Visita no encontrada en esta sede.'})
        
        if visita.estado != 'EN_INSTALACIONES':
            raise serializers.ValidationError({'visita_id': 'La visita debe estar en estado EN_INSTALACIONES.'})
        
        if visita.tipo_ingreso != 'VEHICULAR':
            raise serializers.ValidationError({'visita_id': 'La visita no es de tipo vehicular.'})
        
        # Validar puesto
        try:
            puesto = PuestoEstacionamiento.objects.select_related('zona').get(id=puesto_id, sede_id=sede_id, activo=True)
        except PuestoEstacionamiento.DoesNotExist:
            raise serializers.ValidationError({'puesto_id': 'Puesto no encontrado o inactivo.'})
        
        if puesto.estado_actual != 'LIBRE':
            raise serializers.ValidationError({'puesto_id': f'El puesto {puesto.codigo} no está disponible (estado: {puesto.estado_actual}).'})
        
        # Validar carnet
        carnet = visita.carnet
        if not carnet or carnet.estado != 'DISPONIBLE':
            raise serializers.ValidationError({'visita_id': 'No hay carnet disponible para esta visita.'})
        
        attrs['visita'] = visita
        attrs['puesto'] = puesto
        attrs['carnet'] = carnet
        return attrs


class LiberarPuestoSerializer(serializers.Serializer):
    """Serializer para liberar puesto (endpoint /liberar/)."""
    estado_carnet = serializers.ChoiceField(
        choices=['DEVUELTO', 'EXTRAVIADO', 'RETENIDO', 'DAÑADO'],
        help_text="Estado final del carnet"
    )
    observaciones = serializers.CharField(required=False, allow_blank=True)


class PuestoHistorialSerializer(serializers.ModelSerializer):
    """Serializer para historial de ocupaciones de un puesto."""
    visitante_nombre = serializers.CharField(source='visita.visitante.nombre_completo', read_only=True)
    visitante_dni = serializers.CharField(source='visita.visitante.dni', read_only=True)
    duracion_minutos = serializers.SerializerMethodField()
    
    class Meta:
        model = Estacionamiento
        fields = [
            'id', 'placa', 'marca_modelo', 'color',
            'visitante_nombre', 'visitante_dni',
            'hora_ingreso', 'hora_liberacion', 'estado', 'duracion_minutos',
        ]
    
    def get_duracion_minutos(self, obj):
        if obj.hora_ingreso and obj.hora_liberacion:
            delta = obj.hora_liberacion - obj.hora_ingreso
            return int(delta.total_seconds() / 60)
        return None


class ParkingEstadisticasSerializer(serializers.Serializer):
    """Serializer para estadísticas de parking."""
    total_puestos = serializers.IntegerField()
    libres = serializers.IntegerField()
    ocupados = serializers.IntegerField()
    reservados = serializers.IntegerField()
    inactivos = serializers.IntegerField()
    por_zona = serializers.ListField(child=serializers.DictField())
    ocupacion_por_hora = serializers.ListField(child=serializers.DictField(), required=False)
    puestos_mas_usados = serializers.ListField(child=serializers.DictField(), required=False)
    tiempo_promedio_estancia = serializers.IntegerField(required=False)  # en minutos