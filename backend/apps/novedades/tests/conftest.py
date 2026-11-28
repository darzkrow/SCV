"""
Configuración de tests para el módulo Novedades.
"""
import pytest
from django.contrib.auth import get_user_model
from apps.tenants.models import Organizacion, Sede, Departamento, Usuario, UsuarioSede
from apps.novedades.models import TurnoGuardia, EntradaNovedad, AreaSede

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
def departamento(db, sede):
    """Crea un departamento de prueba."""
    return Departamento.objects.create(
        sede=sede,
        codigo="RH",
        nombre="Recursos Humanos",
        activo=True,
    )


@pytest.fixture
def area_sede(db, sede):
    """Crea un área de sede para ubicaciones."""
    return AreaSede.objects.create(
        sede=sede,
        nombre="Garita Principal",
        codigo="GP-01",
        activo=True,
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
    UsuarioSede.objects.create(
        usuario=user,
        sede=sede,
        rol="admin_sede",
    )
    return user


@pytest.fixture
def usuario_seguridad(db, organizacion, sede):
    """Crea un usuario de seguridad."""
    user = User.objects.create_user(
        username="seguridad1",
        email="seguridad@test.com",
        password="testpass123",
        nombre_completo="Oficial Seguridad",
        rol_global="por_sede",
        organizacion=organizacion,
    )
    UsuarioSede.objects.create(
        usuario=user,
        sede=sede,
        rol="seguridad",
    )
    return user


@pytest.fixture
def usuario_auditor(db, organizacion, sede):
    """Crea un auditor local."""
    user = User.objects.create_user(
        username="auditor1",
        email="auditor@test.com",
        password="testpass123",
        nombre_completo="Auditor Local",
        rol_global="por_sede",
        organizacion=organizacion,
    )
    UsuarioSede.objects.create(
        usuario=user,
        sede=sede,
        rol="auditor_local",
    )
    return user


@pytest.fixture
def turno_activo(db, sede, usuario_seguridad):
    """Crea un turno activo de prueba."""
    from apps.novedades.services.turno_service import TurnoService
    return TurnoService.abrir_turno(
        sede_id=str(sede.id),
        guardia_id=str(usuario_seguridad.id),
        turno='manana',
    )


@pytest.fixture
def turno_cerrado(db, sede, usuario_seguridad, usuario_admin_sede):
    """Crea un turno cerrado con entradas."""
    from apps.novedades.services.turno_service import TurnoService
    from apps.novedades.models import EntradaNovedad
    from apps.novedades.services.hash_service import HashService
    
    turno = TurnoService.abrir_turno(
        sede_id=str(sede.id),
        guardia_id=str(usuario_seguridad.id),
        turno='tarde',
    )
    
    # Agregar algunas entradas
    for i in range(3):
        entrada = EntradaNovedad.objects.create(
            turno=turno,
            numero_entrada=i + 1,
            tipo='ronda',
            severidad='info',
            guardia=usuario_seguridad,
            descripcion=f'Ronda perimetral {i+1} sin novedades.',
            acciones_tomadas='Verificación completa.',
        )
        entrada.entry_hash = entrada.compute_hash()
        entrada.is_locked = True
        entrada.save(update_fields=['entry_hash', 'is_locked'])
    
    # Cerrar turno
    TurnoService.cerrar_turno(
        turno_id=str(turno.id),
        supervisor_id=str(usuario_admin_sede.id),
    )
    
    return turno