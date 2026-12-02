"""
Configuración de tests para el módulo Branding.
"""
import pytest
from django.contrib.auth import get_user_model
from apps.tenants.models import Organizacion, Sede, Departamento, Usuario, UsuarioSede
from apps.branding.models import TemaOrganizacion, TemaSede

User = get_user_model()


@pytest.fixture
def organizacion(db):
    """Crea una organización de prueba."""
    return Organizacion.objects.create(
        nombre="Hidroven Test",
        rif="J-12345678-9",
        activa=True,
    )


@pytest.fixture
def sede(db, organizacion):
    """Crea una sede de prueba."""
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
def usuario_super_admin(db, organizacion):
    """Crea un super_admin."""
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
def usuario_admin_sede(db, organizacion, sede):
    """Crea un admin_sede."""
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
def tema_organizacion(db, organizacion):
    """Crea un tema de organización por defecto."""
    return TemaOrganizacion.objects.create(
        organizacion=organizacion,
        nombre_corto="Hidroven",
        nombre_completo="Hidrológica de Venezuela",
        nombre_sistema="SCGV",
        slogan="Energía para el desarrollo",
    )


@pytest.fixture
def tema_sede(db, sede, tema_organizacion):
    """Crea un override de tema para la sede."""
    return TemaSede.objects.create(
        sede=sede,
        color_primary="#2d6a4f",  # Verde personalizado
        nombre_sede_display="HV-Test",
    )