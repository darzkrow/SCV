"""
Pytest configuration and fixtures for SCGV backend tests.
"""

import os
import pytest
from unittest.mock import MagicMock, patch
from django.conf import settings
from django.test import override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

# Configure Django settings before importing models
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Import after Django setup
import django
django.setup()

# Disable template rendering for tests to avoid context copy issues
os.environ['DJANGO_DISABLE_TEMPLATE_RENDERING'] = '1'

from apps.tenants.models import Organizacion, Sede, Departamento, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.alerts.models import AlertaWhatsApp
from apps.audit.models import Incidente, Auditoria
from apps.core.managers import current_sede_var
from apps.core.crypto import AESGCMCryptoService
from django.test.signals import template_rendered
from django.test.client import Client
from django.test.utils import instrumented_test_render


# Disable template rendering signal to avoid context copy issues in Django 5.x
# This runs once at module load
template_rendered.receivers = []

# Monkey-patch instrumented_test_render to do nothing
import django.test.utils
django.test.utils.instrumented_test_render = lambda template, context: None

# Also monkey-patch Client to disable template capture
original_client_init = Client.__init__

def patched_client_init(self, *args, **kwargs):
    original_client_init(self, *args, **kwargs)
    # Disable template capture
    self._templates = []

Client.__init__ = patched_client_init


# =============================================================================
# Session-scoped fixtures
# =============================================================================

@pytest.fixture(scope='session')
def django_db_setup():
    """Ensure database is set up for testing."""
    pass


@pytest.fixture(scope='session')
def django_db_keepdb():
    """Keep database between test runs for speed."""
    return True


# =============================================================================
# Database and ORM fixtures
# =============================================================================

@pytest.fixture
def organizacion(db):
    """Create a test organization."""
    return Organizacion.objects.create(
        nombre='Organización Test',
        rif='J-00000000-0',
        activa=True
    )


@pytest.fixture
def sede(db, organizacion):
    """Create a test sede."""
    return Sede.objects.create(
        organizacion=organizacion,
        codigo='TEST',
        nombre='Sede Test',
        direccion='Calle Test 123',
        ciudad='Caracas',
        estado='Distrito Capital',
        timezone='America/Caracas',
        activa=True
    )


@pytest.fixture
def sede2(db, organizacion):
    """Create a second test sede for cross-sede tests."""
    return Sede.objects.create(
        organizacion=organizacion,
        codigo='TEST2',
        nombre='Sede Test 2',
        direccion='Av Test 456',
        ciudad='Maracaibo',
        estado='Zulia',
        timezone='America/Caracas',
        activa=True
    )


@pytest.fixture
def departamento(db, sede):
    """Create a test department."""
    return Departamento.objects.create(
        sede=sede,
        codigo='DEP001',
        nombre='Departamento Test',
        activo=True
    )


@pytest.fixture
def usuario(db, organizacion):
    """Create a test user with unique username."""
    import uuid
    unique_suffix = uuid.uuid4().hex[:8]
    user = Usuario.objects.create_user(
        username=f'testuser_{unique_suffix}',
        email=f'test_{unique_suffix}@example.com',
        password='TestPass123!',
        nombre_completo='Usuario Test',
        rol_global='por_sede',
        organizacion=organizacion
    )
    return user


@pytest.fixture
def super_admin(db, organizacion):
    """Create a super_admin user with unique username."""
    import uuid
    unique_suffix = uuid.uuid4().hex[:8]
    user = Usuario.objects.create_user(
        username=f'superadmin_{unique_suffix}',
        email=f'superadmin_{unique_suffix}@example.com',
        password='TestPass123!',
        nombre_completo='Super Admin',
        rol_global='super_admin',
        is_staff=True,
        organizacion=organizacion
    )
    return user


@pytest.fixture
def usuario_sede(db, usuario, sede):
    """Assign user to a sede with a role."""
    return UsuarioSede.objects.create(
        usuario=usuario,
        sede=sede,
        rol='recepcion'
    )


@pytest.fixture
def usuario_admin_sede(db, usuario, sede):
    """Assign user as admin_sede."""
    return UsuarioSede.objects.create(
        usuario=usuario,
        sede=sede,
        rol='admin_sede'
    )


@pytest.fixture
def usuario_seguridad(db, usuario, sede):
    """Assign user as seguridad."""
    return UsuarioSede.objects.create(
        usuario=usuario,
        sede=sede,
        rol='seguridad'
    )


@pytest.fixture
def usuario_auditor_local(db, usuario, sede):
    """Assign user as auditor_local."""
    return UsuarioSede.objects.create(
        usuario=usuario,
        sede=sede,
        rol='auditor_local'
    )


# =============================================================================
# Visitor domain fixtures
# =============================================================================

@pytest.fixture
def visitante(db, organizacion):
    """Create a test visitor."""
    return Visitante.objects.create(
        organizacion=organizacion,
        tipo_documento='V',
        dni='V-12345678',
        nombre_completo='Juan Pérez',
        telefono_e164='+584121234567',
        consentimiento_datos=True,
        consentimiento_fecha=timezone.now()
    )


@pytest.fixture
def visita_pre_registrado(db, sede, visitante, departamento):
    """Create a pre-registered visit."""
    return Visita.objects.create(
        sede=sede,
        visitante=visitante,
        departamento=departamento,
        anfitrion_nombre='María González',
        fecha_cita=date.today() + timedelta(days=1),
        hora_cita_estimada=time(9, 0),
        estado='PRE_REGISTRADO',
        tipo_ingreso='PEATONAL',
    )


@pytest.fixture
def visita_en_instalaciones(db, sede, visitante, departamento):
    """Create an active visit (checked in)."""
    return Visita.objects.create(
        sede=sede,
        visitante=visitante,
        departamento=departamento,
        anfitrion_nombre='María González',
        fecha_cita=date.today(),
        hora_cita_estimada=time(9, 0),
        hora_entrada=timezone.now() - timedelta(hours=1),
        estado='EN_INSTALACIONES',
        tipo_ingreso='PEATONAL',
    )


@pytest.fixture
def visita_finalizada(db, sede, visitante, departamento):
    """Create a completed visit."""
    return Visita.objects.create(
        sede=sede,
        visitante=visitante,
        departamento=departamento,
        anfitrion_nombre='María González',
        fecha_cita=date.today() - timedelta(days=1),
        hora_cita_estimada=time(9, 0),
        hora_entrada=timezone.now() - timedelta(hours=3),
        hora_salida=timezone.now() - timedelta(hours=1),
        estado='FINALIZADA',
        tipo_ingreso='PEATONAL',
    )


# =============================================================================
# Badges domain fixtures
# =============================================================================

@pytest.fixture
def carnet_disponible(db, sede):
    """Create an available badge."""
    return Carnet.objects.create(
        sede=sede,
        numero='C0001',
        estado='DISPONIBLE',
        activo=True
    )


@pytest.fixture
def carnet_asignado(db, sede):
    """Create an assigned badge."""
    return Carnet.objects.create(
        sede=sede,
        numero='C0002',
        estado='ASIGNADO',
        activo=True
    )


# =============================================================================
# Parking domain fixtures
# =============================================================================

@pytest.fixture
def estacionamiento(db, visita_en_instalaciones):
    """Create a parking record."""
    return Estacionamiento.objects.create(
        visita=visita_en_instalaciones,
        placa='ABC123D',
        marca_modelo='Toyota Corolla',
        color='Blanco',
        zona='VISITAS',
        nivel='PB',
        plaza_numero='001',
        estado='OCUPADO'
    )


# =============================================================================
# Alerts domain fixtures
# =============================================================================

@pytest.fixture
def alerta_whatsapp(db, visita_en_instalaciones, carnet_asignado):
    """Create a WhatsApp alert."""
    return AlertaWhatsApp.objects.create(
        visita=visita_en_instalaciones,
        carnet=carnet_asignado,
        telefono_destino='+584121234567',
        plantilla_nombre='carnet_no_devuelto',
        payload_json={'codigo_visita': visita_en_instalaciones.codigo_visita},
        estado='PROGRAMADA',
        intentos=0,
        max_intentos=3,
        programada_para=timezone.now() + timedelta(hours=2)
    )


# =============================================================================
# Audit domain fixtures
# =============================================================================

@pytest.fixture
def incidente(db, sede, visita_en_instalaciones, usuario):
    """Create a security incident."""
    return Incidente.objects.create(
        sede=sede,
        visita=visita_en_instalaciones,
        descripcion='Visitante intentó acceder a zona restringida',
        severidad='MEDIA',
        reportado_por=usuario
    )


@pytest.fixture
def auditoria(db, sede, usuario):
    """Create an audit record."""
    return Auditoria.objects.create(
        sede=sede,
        usuario=usuario,
        username=usuario.username,
        rol=usuario.rol_global,
        accion='CREAR',
        entidad='Visita',
        entidad_id=str(uuid.uuid4()),
        ip_origen='192.168.1.100',
        user_agent='Mozilla/5.0 Test Agent'
    )


# =============================================================================
# API Client fixtures
# =============================================================================

@pytest.fixture
def api_client():
    """Unauthenticated API client."""
    return APIClient()


@pytest.fixture
def authenticated_client(api_client, usuario):
    """API client authenticated as regular user."""
    refresh = RefreshToken.for_user(usuario)
    api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
    return api_client


@pytest.fixture
def admin_client(api_client, super_admin):
    """API client authenticated as super_admin."""
    refresh = RefreshToken.for_user(super_admin)
    api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
    return api_client


@pytest.fixture
def api_client_with_sede(api_client, usuario, usuario_sede, sede):
    """API client with X-Sede-Id header set."""
    refresh = RefreshToken.for_user(usuario)
    api_client.credentials(
        HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
        HTTP_X_SEDE_ID=str(sede.id)
    )
    return api_client


@pytest.fixture
def api_client_sede2(api_client, usuario, usuario_sede, sede2):
    """API client with X-Sede-Id header set to different sede."""
    refresh = RefreshToken.for_user(usuario)
    api_client.credentials(
        HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
        HTTP_X_SEDE_ID=str(sede2.id)
    )
    return api_client


# =============================================================================
# RLS / Multi-tenant context fixtures
# =============================================================================

@pytest.fixture
def sede_context(sede):
    """
    Context manager to set the current sede for RLS testing.
    Usage:
        with sede_context(sede):
            # queries automatically filtered by sede
            Visita.objects.all()
    """
    class SedeContext:
        def __init__(self, sede_obj):
            self.sede = sede_obj
            self.previous = None

        def __enter__(self):
            self.previous = current_sede_var.get()
            current_sede_var.set(str(self.sede.id))
            return self

        def __exit__(self, *args):
            current_sede_var.set(self.previous)

    return SedeContext(sede)


@pytest.fixture
def pg_rls_context(sede):
    """
    Context manager that sets PostgreSQL RLS context via SET LOCAL.
    Only works with PostgreSQL backend.
    """
    from django.db import connection

    class PgRlsContext:
        def __init__(self, sede_obj):
            self.sede = sede_obj
            self.cursor = None

        def __enter__(self):
            if connection.vendor == 'postgresql':
                self.cursor = connection.cursor()
                self.cursor.execute("SET LOCAL app.current_sede_id = %s;", [str(self.sede.id)])
            return self

        def __exit__(self, *args):
            if self.cursor:
                self.cursor.close()

    return PgRlsContext(sede)


# =============================================================================
# Redis mock fixture
# =============================================================================

@pytest.fixture
def mock_redis():
    """Mock Redis for testing without real Redis instance."""
    mock = MagicMock()
    mock.get.return_value = None
    mock.set.return_value = True
    mock.setex.return_value = True
    mock.delete.return_value = 1
    mock.exists.return_value = False
    mock.incr.return_value = 1
    mock.expire.return_value = True
    mock.pipeline.return_value = mock
    mock.execute.return_value = []
    with patch('django.core.cache.cache._cache', mock):
        yield mock


# =============================================================================
# Crypto fixtures
# =============================================================================

@pytest.fixture
def crypto_service():
    """Provide crypto service instance for testing."""
    return AESGCMCryptoService


@pytest.fixture
def encryption_key():
    """Test encryption key (64 hex chars = 32 bytes)."""
    return '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef'


# =============================================================================
# Time utilities
# =============================================================================

from datetime import date, time, timedelta
from django.utils import timezone


@pytest.fixture
def frozen_time():
    """Provide a frozen time for consistent testing."""
    return timezone.now()


# =============================================================================
# Factory fixtures (for direct factory usage in tests)
# =============================================================================

@pytest.fixture
def organizacion_factory():
    from tests.factories import OrganizacionFactory
    return OrganizacionFactory


@pytest.fixture
def sede_factory():
    from tests.factories import SedeFactory
    return SedeFactory


@pytest.fixture
def departamento_factory():
    from tests.factories import DepartamentoFactory
    return DepartamentoFactory


@pytest.fixture
def usuario_factory():
    from tests.factories import UsuarioFactory
    return UsuarioFactory


@pytest.fixture
def usuario_sede_factory():
    from tests.factories import UsuarioSedeFactory
    return UsuarioSedeFactory


@pytest.fixture
def visitante_factory():
    from tests.factories import VisitanteFactory
    return VisitanteFactory


@pytest.fixture
def visita_factory():
    from tests.factories import VisitaFactory
    return VisitaFactory


@pytest.fixture
def carnet_factory():
    from tests.factories import CarnetFactory
    return CarnetFactory


@pytest.fixture
def estacionamiento_factory():
    from tests.factories import EstacionamientoFactory
    return EstacionamientoFactory


@pytest.fixture
def alerta_whatsapp_factory():
    from tests.factories import AlertaWhatsAppFactory
    return AlertaWhatsAppFactory


@pytest.fixture
def incidente_factory():
    from tests.factories import IncidenteFactory
    return IncidenteFactory


@pytest.fixture
def auditoria_factory():
    from tests.factories import AuditoriaFactory
    return AuditoriaFactory


@pytest.fixture
def configuracion_sede_factory():
    from tests.factories import ConfiguracionSedeFactory
    return ConfiguracionSedeFactory


# =============================================================================
# Helpers for assertions
# =============================================================================

@pytest.fixture
def assert_rls_isolation():
    """
    Helper to assert RLS isolation between sedes.
    Usage:
        assert_rls_isolation(sede1, sede2, Visita.objects.all)
    """
    def _assert(sede_a, sede_b, queryset_factory):
        # Set context to sede_a
        current_sede_var.set(str(sede_a.id))
        results_a = list(queryset_factory())

        # Set context to sede_b
        current_sede_var.set(str(sede_b.id))
        results_b = list(queryset_factory())

        # Clear context
        current_sede_var.set(None)

        # Results should be different (isolated)
        ids_a = {r.id for r in results_a}
        ids_b = {r.id for r in results_b}

        assert ids_a.isdisjoint(ids_b), f"RLS leak: sede_a and sede_b share {ids_a & ids_b}"

        return results_a, results_b

    return _assert


# =============================================================================
# Pytest configuration
# =============================================================================

def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line('markers', 'unit: Unit tests (fast, no database)')
    config.addinivalue_line('markers', 'integration: Integration tests (database, API)')
    config.addinivalue_line('markers', 'rls: Row-Level Security isolation tests')
    config.addinivalue_line('markers', 'security: Security-related tests')
    config.addinivalue_line('markers', 'slow: Slow tests (>5s)')


def pytest_collection_modifyitems(config, items):
    """Auto-mark tests based on path."""
    for item in items:
        if 'security' in str(item.fspath):
            item.add_marker(pytest.mark.security)
        if 'rls' in str(item.fspath) or 'isolation' in str(item.fspath):
            item.add_marker(pytest.mark.rls)
        if 'integration' in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        if 'unit' in str(item.fspath):
            item.add_marker(pytest.mark.unit)


# Import models at module level for fixtures
from django.utils import timezone
from datetime import date, time, timedelta
import uuid