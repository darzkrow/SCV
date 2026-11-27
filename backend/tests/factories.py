"""
Factory Boy factories for SCGV models.
Provides test data generation for all domain models.
"""

import uuid
import factory
from factory.django import DjangoModelFactory
from factory import Faker, LazyAttribute, SubFactory, post_generation, Trait
from datetime import date, time, timedelta
from django.utils import timezone
from django.contrib.auth.hashers import make_password


class OrganizacionFactory(DjangoModelFactory):
    """Factory for Organizacion model."""

    class Meta:
        model = 'tenants.Organizacion'
        django_get_or_create = ('rif',)

    nombre = factory.Sequence(lambda n: f"Organización {n}")
    rif = factory.Sequence(lambda n: f"J-{n:08d}-1")
    activa = True


class SedeFactory(DjangoModelFactory):
    """Factory for Sede model."""

    class Meta:
        model = 'tenants.Sede'
        django_get_or_create = ('organizacion', 'codigo')

    organizacion = SubFactory(OrganizacionFactory)
    codigo = factory.Sequence(lambda n: f"SED{n:03d}")
    nombre = factory.Sequence(lambda n: f"Sede {n}")
    direccion = Faker('street_address', locale='es_VE')
    ciudad = Faker('city', locale='es_VE')
    estado = Faker('state', locale='es_VE')
    timezone = 'America/Caracas'
    activa = True


class DepartamentoFactory(DjangoModelFactory):
    """Factory for Departamento model."""

    class Meta:
        model = 'tenants.Departamento'
        django_get_or_create = ('sede', 'codigo')

    sede = SubFactory(SedeFactory)
    codigo = factory.Sequence(lambda n: f"DEP{n:03d}")
    nombre = factory.Sequence(lambda n: f"Departamento {n}")
    activo = True


class UsuarioFactory(DjangoModelFactory):
    """Factory for Usuario model with proper password hashing."""

    class Meta:
        model = 'tenants.Usuario'
        django_get_or_create = ('username',)

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")
    nombre_completo = Faker('name', locale='es_VE')
    rol_global = 'por_sede'
    is_active = True
    is_staff = False
    password = factory.PostGenerationMethodCall('set_password', 'TestPass123!')

    class Params:
        super_admin = Trait(rol_global='super_admin', is_staff=True)
        auditor_global = Trait(rol_global='auditor_global')
        por_sede = Trait(rol_global='por_sede')

    @post_generation
    def sedes_asignadas(self, create, extracted, **kwargs):
        if not create:
            return
        if extracted:
            for sede in extracted:
                UsuarioSedeFactory(usuario=self, sede=sede)


class UsuarioSedeFactory(DjangoModelFactory):
    """Factory for UsuarioSede model."""

    class Meta:
        model = 'tenants.UsuarioSede'
        django_get_or_create = ('usuario', 'sede')

    usuario = SubFactory(UsuarioFactory)
    sede = SubFactory(SedeFactory)
    rol = factory.Iterator(['admin_sede', 'recepcion', 'seguridad', 'auditor_local', 'anfitrion'])


class VisitanteFactory(DjangoModelFactory):
    """Factory for Visitante model with valid DNI and phone."""

    class Meta:
        model = 'visitors.Visitante'
        django_get_or_create = ('organizacion', 'dni')

    organizacion = SubFactory(OrganizacionFactory)
    tipo_documento = factory.Iterator(['V', 'E', 'J', 'G', 'P'])
    dni = factory.LazyAttribute(lambda obj: _generate_valid_dni(obj.tipo_documento))
    nombre_completo = Faker('name', locale='es_VE')
    telefono_e164 = factory.LazyAttribute(lambda _: _generate_valid_phone())
    foto_storage_path = ''
    foto_hash_sha256 = ''
    foto_actualizada_en = None
    consentimiento_datos = True
    consentimiento_fecha = factory.LazyFunction(timezone.now)
    consentimiento_ip = factory.Faker('ipv4')


class VisitaFactory(DjangoModelFactory):
    """Factory for Visita model with various states."""

    class Meta:
        model = 'visitors.Visita'

    codigo_visita = factory.LazyFunction(lambda: f"VIS-{uuid.uuid4().hex[:6].upper()}")
    sede = SubFactory(SedeFactory)
    visitante = SubFactory(VisitanteFactory, organizacion=factory.SelfAttribute('..sede.organizacion'))
    departamento = SubFactory(DepartamentoFactory, sede=factory.SelfAttribute('..sede'))
    anfitrion_nombre = Faker('name', locale='es_VE')
    fecha_cita = factory.LazyFunction(lambda: date.today() + timedelta(days=1))
    hora_cita_estimada = time(9, 0)
    hora_entrada = None
    hora_salida = None
    estado = 'PRE_REGISTRADO'
    tipo_ingreso = 'PEATONAL'
    numero_acompanantes = 0
    carnet = None
    hora_asignacion_carnet = None
    hora_devolucion_carnet = None
    observaciones_recepcion = ''
    observaciones_seguridad = ''
    creado_por = None
    cerrado_por = None

    class Params:
        pre_registrado = Trait(estado='PRE_REGISTRADO')
        en_instalaciones = Trait(
            estado='EN_INSTALACIONES',
            hora_entrada=factory.LazyFunction(timezone.now)
        )
        finalizada = Trait(
            estado='FINALIZADA',
            hora_entrada=factory.LazyFunction(lambda: timezone.now() - timedelta(hours=2)),
            hora_salida=factory.LazyFunction(timezone.now)
        )
        cancelada = Trait(estado='CANCELADA')
        expirada = Trait(estado='EXPIRADA')
        vehicular = Trait(tipo_ingreso='VEHICULAR')
        con_acompanantes = Trait(numero_acompanantes=2)
        con_carnet = Trait(
            carnet=SubFactory('tests.factories.CarnetFactory', sede=factory.SelfAttribute('..sede'))
        )


class CarnetFactory(DjangoModelFactory):
    """Factory for Carnet model with various states."""

    class Meta:
        model = 'badges.Carnet'
        django_get_or_create = ('sede', 'numero')

    sede = SubFactory(SedeFactory)
    numero = factory.Sequence(lambda n: f"C{n:04d}")
    estado = 'DISPONIBLE'
    activo = True

    class Params:
        disponible = Trait(estado='DISPONIBLE', activo=True)
        asignado = Trait(estado='ASIGNADO', activo=True)
        extraviado = Trait(estado='EXTRAVIADO', activo=False)
        danado = Trait(estado='DAÑADO', activo=False)
        retenido = Trait(estado='RETENIDO', activo=False)


class EstacionamientoFactory(DjangoModelFactory):
    """Factory for Estacionamiento model."""

    class Meta:
        model = 'parking.Estacionamiento'

    visita = SubFactory(VisitaFactory, tipo_ingreso='VEHICULAR', sede=factory.SelfAttribute('..sede'))
    placa = factory.LazyAttribute(lambda _: _generate_valid_placa())
    marca_modelo = factory.Sequence(lambda n: f"Vehicle {n}")
    color = Faker('color_name', locale='es_VE')
    zona = factory.Iterator(['A', 'B', 'C', 'VISITAS'])
    nivel = factory.Iterator(['PB', '1', '2', 'SOTANO'])
    plaza_numero = factory.Sequence(lambda n: f"{n:03d}")
    hora_ingreso = factory.LazyFunction(timezone.now)
    hora_liberacion = None
    estado = 'OCUPADO'

    class Params:
        ocupado = Trait(estado='OCUPADO', hora_liberacion=None)
        liberado = Trait(
            estado='LIBERADO',
            hora_liberacion=factory.LazyFunction(timezone.now)
        )


class AlertaWhatsAppFactory(DjangoModelFactory):
    """Factory for AlertaWhatsApp model."""

    class Meta:
        model = 'alerts.AlertaWhatsApp'

    visita = SubFactory(VisitaFactory, sede=factory.SelfAttribute('..sede'))
    carnet = SubFactory(CarnetFactory, sede=factory.SelfAttribute('..visita.sede'))
    sede = factory.SelfAttribute('visita.sede')
    telefono_destino = factory.LazyAttribute(lambda _: _generate_valid_phone())
    plantilla_nombre = 'carnet_no_devuelto'
    payload_json = factory.LazyAttribute(lambda obj: {
        'codigo_visita': obj.visita.codigo_visita,
        'carnet_numero': obj.carnet.numero,
        'nombre_visitante': obj.visita.visitante.nombre_completo,
    })
    estado = 'PROGRAMADA'
    intentos = 0
    max_intentos = 3
    meta_message_id = ''
    ultimo_error = ''
    programada_para = factory.LazyFunction(lambda: timezone.now() + timedelta(hours=2))
    enviada_en = None
    resuelta_en = None

    class Params:
        programada = Trait(estado='PROGRAMADA')
        enviada = Trait(
            estado='ENVIADA',
            enviada_en=factory.LazyFunction(timezone.now),
            meta_message_id=factory.LazyAttribute(lambda _: f"wamid.{uuid.uuid4().hex}")
        )
        fallida = Trait(
            estado='FALLIDA',
            intentos=3,
            ultimo_error='Timeout connecting to Meta API'
        )
        resuelta_manual = Trait(
            estado='RESUELTA_MANUAL',
            resuelta_en=factory.LazyFunction(timezone.now)
        )
        cancelada = Trait(estado='CANCELADA')


class IncidenteFactory(DjangoModelFactory):
    """Factory for Incidente model."""

    class Meta:
        model = 'audit.Incidente'

    sede = SubFactory(SedeFactory)
    visita = SubFactory(VisitaFactory, sede=factory.SelfAttribute('..sede'))
    descripcion = Faker('text', max_nb_chars=200, locale='es_VE')
    severidad = factory.Iterator(['BAJA', 'MEDIA', 'ALTA', 'CRITICA'])
    reportado_por = SubFactory(UsuarioFactory)

    class Params:
        baja = Trait(severidad='BAJA')
        media = Trait(severidad='MEDIA')
        alta = Trait(severidad='ALTA')
        critica = Trait(severidad='CRITICA')


class AuditoriaFactory(DjangoModelFactory):
    """Factory for Auditoria model."""

    class Meta:
        model = 'audit.Auditoria'

    sede = SubFactory(SedeFactory)
    usuario = SubFactory(UsuarioFactory)
    username = factory.SelfAttribute('usuario.username')
    rol = factory.SelfAttribute('usuario.rol_global')
    accion = factory.Iterator(['CREAR', 'ACTUALIZAR', 'ELIMINAR', 'CONSULTAR', 'LOGIN', 'LOGOUT'])
    entidad = factory.Iterator(['Visita', 'Visitante', 'Carnet', 'Usuario', 'ConfiguracionSede'])
    entidad_id = factory.LazyAttribute(lambda _: str(uuid.uuid4()))
    ip_origen = factory.LazyAttribute(lambda _: Faker('ipv4').generate())
    user_agent = Faker('user_agent')
    datos_anteriores = None
    datos_nuevos = None

    class Params:
        with_changes = Trait(
            datos_anteriores=factory.LazyAttribute(lambda _: {'estado': 'PRE_REGISTRADO'}),
            datos_nuevos=factory.LazyAttribute(lambda _: {'estado': 'EN_INSTALACIONES'})
        )


class ConfiguracionSedeFactory(DjangoModelFactory):
    """Factory for ConfiguracionSede model."""

    class Meta:
        model = 'tenants.ConfiguracionSede'
        django_get_or_create = ('sede', 'clave')

    sede = SubFactory(SedeFactory)
    clave = factory.Iterator([
        'horario_atencion_inicio',
        'horario_atencion_fin',
        'max_acompanantes',
        'duracion_max_visita_horas',
        'alerta_carnet_horas',
        'whatsapp_template_carnet',
        'whatsapp_template_salida',
    ])
    valor = factory.LazyAttribute(lambda obj: _generate_config_valor(obj.clave))
    descripcion = factory.LazyAttribute(lambda obj: f"Configuración {obj.clave}")


# Helper functions for generating valid test data

def _generate_valid_dni(tipo: str) -> str:
    """Generate a valid Venezuelan DNI for the given type."""
    import random
    if tipo in ('V', 'E', 'G'):
        return f"{tipo}-{random.randint(1000000, 99999999):08d}"
    elif tipo == 'J':
        # RIF: J-XXXXXXXX-X
        base = random.randint(10000000, 99999999)
        # Calculate checksum
        pesos = [4, 3, 2, 7, 6, 5, 4, 3, 2]
        digitos = f"{base:08d}"
        suma = sum(int(d) * p for d, p in zip(digitos, pesos))
        resto = suma % 11
        digito = 0 if resto <= 1 else 11 - resto
        return f"J-{base:08d}-{digito}"
    elif tipo == 'P':
        return f"P-{random.randint(100000, 999999999):09d}"
    return f"V-{random.randint(1000000, 99999999):08d}"


def _generate_valid_phone() -> str:
    """Generate a valid Venezuelan E.164 phone number."""
    import random
    # Mobile prefixes
    mobile_prefixes = ['412', '414', '416', '424', '426']
    prefix = random.choice(mobile_prefixes)
    number = random.randint(1000000, 9999999)
    return f"+58{prefix}{number:07d}"


def _generate_valid_placa() -> str:
    """Generate a valid Venezuelan license plate."""
    import random
    import string
    # Old format: AAA123A or new format: AA123AA
    if random.choice([True, False]):
        # Old format
        letters = ''.join(random.choices(string.ascii_uppercase, k=3))
        numbers = random.randint(100, 999)
        suffix = random.choice(string.ascii_uppercase)
        return f"{letters}{numbers}{suffix}"
    else:
        # New format
        letters1 = ''.join(random.choices(string.ascii_uppercase, k=2))
        numbers = random.randint(100, 999)
        letters2 = ''.join(random.choices(string.ascii_uppercase, k=2))
        return f"{letters1}{numbers}{letters2}"


def _generate_config_valor(clave: str):
    """Generate appropriate config value for a given key."""
    configs = {
        'horario_atencion_inicio': '07:00',
        'horario_atencion_fin': '18:00',
        'max_acompanantes': 3,
        'duracion_max_visita_horas': 8,
        'alerta_carnet_horas': 2,
        'whatsapp_template_carnet': 'hsm_carnet_no_devuelto',
        'whatsapp_template_salida': 'hsm_visita_finalizada',
    }
    return configs.get(clave, '{}')