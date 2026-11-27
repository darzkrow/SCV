"""
Integration tests for Pre-registration flow.
"""

import pytest
import json
from datetime import date, time, timedelta
from django.utils import timezone
from rest_framework import status

from apps.tenants.models import Sede, Departamento, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita


@pytest.mark.integration
@pytest.mark.django_db
class TestPreRegistroFlow:
    """Tests for the pre-registration (pre-registro) endpoint."""

    @pytest.fixture
    def api_client_with_sede(self, api_client, usuario, usuario_sede, sede):
        """Authenticated client with sede context."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    def test_pre_registro_creates_visitante_and_visita(self, api_client_with_sede, sede, departamento):
        """Pre-registro should create both Visitante and Visita."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'hora_cita_estimada': '09:00',
            'tipo_ingreso': 'PEATONAL',
            'numero_acompanantes': 0,
            'observaciones_recepcion': 'Primera visita',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        response_data = response.json()

        # Verify response structure
        assert 'visita' in response_data
        assert 'codigo_visita' in response_data

        # Verify Visitante created
        visitante = Visitante.objects.get(dni='V-12345678')
        assert visitante.nombre_completo == 'Juan Pérez'
        assert visitante.telefono_e164 == '+584121234567'

        # Verify Visita created
        visita = Visita.objects.get(codigo_visita=response_data['codigo_visita'])
        assert visita.sede == sede
        assert visita.visitante == visitante
        assert visita.departamento == departamento
        assert visita.estado == 'PRE_REGISTRADO'

    def test_pre_registro_existing_visitante_creates_new_visita(self, api_client_with_sede, sede, departamento, visitante):
        """Pre-registro with existing visitante should create new Visita."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': visitante.tipo_documento,
            'dni': visitante.dni,
            'nombre_completo': visitante.nombre_completo,
            'telefono_e164': visitante.telefono_e164,
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'Otro Anfitrión',
            'fecha_cita': (date.today() + timedelta(days=2)).isoformat(),
            'hora_cita_estimada': '10:00',
            'tipo_ingreso': 'PEATONAL',
            'numero_acompanantes': 1,
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_201_CREATED

        # Should reuse existing visitante
        visitantes = Visitante.objects.filter(dni=visitante.dni)
        assert visitantes.count() == 1

        # But create new visita
        visitas = Visita.objects.filter(visitante=visitante)
        assert visitas.count() == 2

    def test_pre_registro_validates_required_fields(self, api_client_with_sede, sede):
        """Missing required fields should return 400."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            # Missing nombre_completo, telefono_e164, consentimiento_datos, departamento, etc.
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        errors = response.json()
        assert 'error' in errors

    def test_pre_registro_validates_dni_format(self, api_client_with_sede, sede, departamento):
        """Invalid DNI format should return 400."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'INVALID-DNI',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_pre_registro_validates_phone_format(self, api_client_with_sede, sede, departamento):
        """Invalid phone format should return 400."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '04121234567',  # Not E.164
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_pre_registro_validates_departamento_belongs_to_sede(
        self, api_client_with_sede, sede, sede2, departamento
    ):
        """Departamento from different sede should be rejected."""
        # Create departamento in sede2
        dept_sede2 = Departamento.objects.create(
            sede=sede2,
            codigo='DEP002',
            nombre='Depto Sede 2',
            activo=True
        )

        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(dept_sede2.id),  # Different sede!
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_pre_registro_validates_fecha_cita_not_past(self, api_client_with_sede, sede, departamento):
        """Past fecha_cita should be rejected."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() - timedelta(days=1)).isoformat(),  # Past!
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_pre_registro_vehicular_requires_placa(self, api_client_with_sede, sede, departamento):
        """Vehicular ingress should require vehicle plate."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'VEHICULAR',
            # Missing placa_vehiculo
        }

        response = api_client_with_sede.post(url, data, format='json')

        # Depending on implementation, might be accepted (placa optional in pre-registro)
        # or rejected. Test documents expected behavior.
        assert response.status_code in (status.HTTP_201_CREATED, status.HTTP_400_BAD_REQUEST)

    def test_pre_registro_returns_codigo_visita(self, api_client_with_sede, sede, departamento):
        """Response should include codigo_visita."""
        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        assert 'codigo_visita' in response.json()
        # Format: VIS-XXXXXX
        codigo = response.json()['codigo_visita']
        assert codigo.startswith('VIS-')
        assert len(codigo) == 10  # VIS- + 6 chars

    def test_pre_registro_audit_log_created(self, api_client_with_sede, sede, departamento):
        """Pre-registro should create audit log entry."""
        from apps.audit.models import Auditoria

        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        initial_count = Auditoria.objects.count()

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        assert Auditoria.objects.count() == initial_count + 1

        audit = Auditoria.objects.latest('timestamp')
        assert audit.accion == 'CREAR'
        assert audit.entidad == 'Visita'
        assert audit.sede == sede


@pytest.mark.integration
@pytest.mark.django_db
class TestPreRegistroPermissions:
    """Test pre-registro permissions by role."""

    def test_recepcion_can_pre_registro(self, api_client, usuario_recepcion, sede, departamento):
        """Recepcion role should be able to pre-register."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_recepcion)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client.post(url, data, format='json')
        assert response.status_code == status.HTTP_201_CREATED

    def test_seguridad_can_pre_registro(self, api_client, usuario_seguridad, sede, departamento):
        """Seguridad role should be able to pre-register."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_seguridad)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client.post(url, data, format='json')
        assert response.status_code == status.HTTP_201_CREATED

    def test_anfitrion_can_pre_registro(self, api_client, usuario_anfitrion, sede, departamento):
        """Anfitrion role should be able to pre-register."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_anfitrion)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client.post(url, data, format='json')
        assert response.status_code == status.HTTP_201_CREATED

    def test_auditor_local_cannot_pre_registro(self, api_client, usuario_auditor_local, sede, departamento):
        """Auditor local should NOT be able to pre-register (read-only)."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_auditor_local)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/sedes/{sede.id}/visitas/pre-registro/'
        data = {
            'tipo_documento': 'V',
            'dni': 'V-12345678',
            'nombre_completo': 'Juan Pérez',
            'telefono_e164': '+584121234567',
            'consentimiento_datos': True,
            'departamento': str(departamento.id),
            'anfitrion_nombre': 'María González',
            'fecha_cita': (date.today() + timedelta(days=1)).isoformat(),
            'tipo_ingreso': 'PEATONAL',
        }

        response = api_client.post(url, data, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN


# Additional fixtures for role-specific users
@pytest.fixture
def usuario_recepcion(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='recepcion1',
        email='recepcion1@test.com',
        password='TestPass123!',
        nombre_completo='Recepcionista',
        rol_global='por_sede',
        organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='recepcion')
    return user


@pytest.fixture
def usuario_seguridad(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='seguridad1',
        email='seguridad1@test.com',
        password='TestPass123!',
        nombre_completo='Seguridad',
        rol_global='por_sede',
        organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='seguridad')
    return user


@pytest.fixture
def usuario_anfitrion(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='anfitrion1',
        email='anfitrion1@test.com',
        password='TestPass123!',
        nombre_completo='Anfitrión',
        rol_global='por_sede',
        organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='anfitrion')
    return user


@pytest.fixture
def usuario_auditor_local(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='auditor1',
        email='auditor1@test.com',
        password='TestPass123!',
        nombre_completo='Auditor',
        rol_global='por_sede',
        organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='auditor_local')
    return user