"""
Configuración de tests para el módulo Audit.
"""
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.tenants.models import Organizacion, Sede, Departamento, Usuario, UsuarioSede
from apps.audit.models import Auditoria, Incidente
from apps.visitors.models import Visita, Visitante
from apps.badges.models import Carnet

User = get_user_model()


@pytest.fixture
def organizacion(db):
    return Organizacion.objects.create(
        nombre="Hidroven Test",
        rif="J-12345678-9",
        activa=True,
    )


@pytest.fixture
def sede(db, organizacion):
    return Sede.objects.create(
        organizacion=organizacion,
        codigo="TEST",
        nombre="Sede Test",
        direccion="Calle Test 123",
        ciudad="Caracas",
        estado="Miranda",
        timezone="America/Caracas",
        activa=True,
    )


@pytest.fixture
def departamento(db, sede):
    return Departamento.objects.create(
        sede=sede,
        codigo="RH",
        nombre="Recursos Humanos",
        activo=True,
    )


@pytest.fixture
def visitante(db, organizacion):
    return Visitante.objects.create(
        organizacion=organizacion,
        tipo_documento="V",
        dni="12345678",
        nombre_completo="Juan Pérez",
        telefono_e164="+584121234567",
        consentimiento_datos=True,
    )


@pytest.fixture
def visita(db, sede, visitante, departamento):
    return Visita.objects.create(
        sede=sede,
        visitante=visitante,
        departamento=departamento,
        anfitrion_nombre="María González",
        fecha_cita=timezone.now().date(),
        hora_cita_estimada=timezone.now().time(),
        tipo_ingreso="PEATONAL",
        estado="PRE_REGISTRADO",
    )


@pytest.fixture
def carnet(db, sede):
    return Carnet.objects.create(
        sede=sede,
        numero="TEST-001",
        estado="DISPONIBLE",
        activo=True,
    )


@pytest.fixture
def usuario_seguridad(db, organizacion, sede):
    user = User.objects.create_user(
        username="seguridad1",
        email="seguridad@test.com",
        password="testpass123",
        nombre_completo="Oficial Seguridad",
        rol_global="por_sede",
        organizacion=organizacion,
    )
    from apps.tenants.models import UsuarioSede
    UsuarioSede.objects.create(
        usuario=user,
        sede=sede,
        rol="seguridad",
    )
    return user


@pytest.fixture
def usuario_admin_sede(db, organizacion, sede):
    user = User.objects.create_user(
        username="adminsede",
        email="adminsede@test.com",
        password="testpass123",
        nombre_completo="Admin Sede",
        rol_global="por_sede",
        organizacion=organizacion,
    )
    from apps.tenants.models import UsuarioSede
    UsuarioSede.objects.create(
        usuario=user,
        sede=sede,
        rol="admin_sede",
    )
    return user


@pytest.fixture
def usuario_super_admin(db, organizacion):
    user = User.objects.create_user(
        username="superadmin",
        email="super@test.com",
        password="testpass123",
        nombre_completo="Super Admin",
        rol_global="super_admin",
        organizacion=organizacion,
    )
    return user


@pytest.fixture
def auditoria(db, sede, usuario_seguridad):
    from apps.audit.models import Auditoria
    from apps.core.audit import _compute_integrity_hash, _get_last_integrity_hash
    
    # Obtener el hash anterior para la cadena de integridad
    previous_hash = _get_last_integrity_hash(str(sede.id))
    
    # Crear el registro
    audit = Auditoria.objects.create(
        sede=sede,
        usuario=usuario_seguridad,
        username=usuario_seguridad.username,
        rol="seguridad",
        accion="TEST_ACTION",
        entidad="TEST_ENTITY",
        entidad_id="test-123",
        ip_origen="127.0.0.1",
        user_agent="test-agent",
        datos_anteriores={"campo": "valor_anterior"},
        datos_nuevos={"campo": "valor_nuevo"},
    )
    
    # Calcular y guardar hash de integridad
    integrity_hash = _compute_integrity_hash(audit, previous_hash)
    Auditoria.objects.filter(pk=audit.pk).update(integrity_hash=integrity_hash)
    audit.integrity_hash = integrity_hash
    
    return audit


@pytest.fixture
def incidente(db, sede, visita, usuario_seguridad):
    return Incidente.objects.create(
        sede=sede,
        visita=visita,
        descripcion="Incidente de prueba",
        severidad="MEDIA",
        reportado_por=usuario_seguridad,
    )