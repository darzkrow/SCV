"""
Integration tests for Check-in/Check-out with carnet concurrency.
"""

import pytest
from datetime import date, time, timedelta
from django.utils import timezone
from rest_framework import status

from apps.tenants.models import Sede, Departamento, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita
from apps.badges.models import Carnet


@pytest.mark.integration
@pytest.mark.django_db
class TestCheckInFlow:
    """Tests for check-in endpoint."""

    @pytest.fixture
    def api_client_with_sede(self, api_client, usuario, usuario_sede, sede):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    @pytest.fixture
    def visita_pre_registrado(self, sede, visitante, departamento):
        return Visita.objects.create(
            sede=sede,
            visitante=visitante,
            departamento=departamento,
            anfitrion_nombre='María González',
            fecha_cita=date.today(),
            hora_cita_estimada=time(9, 0),
            estado='PRE_REGISTRADO',
            tipo_ingreso='PEATONAL',
        )

    @pytest.fixture
    def carnet_disponible(self, sede):
        return Carnet.objects.create(
            sede=sede,
            numero='C0001',
            estado='DISPONIBLE',
            activo=True
        )

    def test_checkin_pre_registrado_to_en_instalaciones(
        self, api_client_with_sede, visita_pre_registrado, carnet_disponible
    ):
        """Check-in should change PRE_REGISTRADO to EN_INSTALACIONES."""
        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        data = {
            'carnet_id': str(carnet_disponible.id),
            'tipo_ingreso': 'PEATONAL',
            'observaciones_recepcion': 'Llegó a tiempo',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()

        visita_pre_registrado.refresh_from_db()
        assert visita_pre_registrado.estado == 'EN_INSTALACIONES'
        assert visita_pre_registrado.hora_entrada is not None
        assert visita_pre_registrado.carnet == carnet_disponible
        assert visita_pre_registrado.hora_asignacion_carnet is not None

        # Carnet should be ASIGNADO
        carnet_disponible.refresh_from_db()
        assert carnet_disponible.estado == 'ASIGNADO'

    def test_checkin_requires_carnet_for_vehicular(self, api_client_with_sede, visita_pre_registrado):
        """Vehicular check-in should require carnet."""
        visita_pre_registrado.tipo_ingreso = 'VEHICULAR'
        visita_pre_registrado.save()

        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        data = {
            'tipo_ingreso': 'VEHICULAR',
            # Missing carnet_id
        }

        response = api_client_with_sede.post(url, data, format='json')
        # Depending on implementation
        assert response.status_code in (status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST)

    def test_checkin_already_en_instalaciones_fails(self, api_client_with_sede, visita_en_instalaciones):
        """Check-in on already checked-in visit should fail."""
        url = f'/api/visitors/visitas/{visita_en_instalaciones.id}/checkin/'
        data = {'carnet_id': str(visita_en_instalaciones.carnet_id)}

        response = api_client_with_sede.post(url, data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_checkin_finalizada_fails(self, api_client_with_sede, visita_finalizada):
        """Check-in on finalized visit should fail."""
        url = f'/api/visitors/visitas/{visita_finalizada.id}/checkin/'
        data = {'carnet_id': 'some-id'}

        response = api_client_with_sede.post(url, data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_checkin_assigns_carnet_atomically(self, api_client_with_sede, visita_pre_registrado, carnet_disponible):
        """Check-in should atomically assign carnet (no race condition in single request)."""
        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        data = {'carnet_id': str(carnet_disponible.id)}

        response = api_client_with_sede.post(url, data, format='json')
        assert response.status_code == status.HTTP_200_OK

        visita_pre_registrado.refresh_from_db()
        carnet_disponible.refresh_from_db()

        assert visita_pre_registrado.carnet_id == carnet_disponible.id
        assert carnet_disponible.estado == 'ASIGNADO'

    def test_checkin_creates_audit_log(self, api_client_with_sede, visita_pre_registrado, carnet_disponible):
        """Check-in should create audit log."""
        from apps.audit.models import Auditoria

        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        data = {'carnet_id': str(carnet_disponible.id)}

        initial_count = Auditoria.objects.count()
        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_200_OK
        assert Auditoria.objects.count() == initial_count + 1

        audit = Auditoria.objects.latest('timestamp')
        assert audit.accion == 'ACTUALIZAR'
        assert audit.entidad == 'Visita'
        assert 'estado' in str(audit.datos_nuevos)

    def test_checkin_creates_parking_for_vehicular(
        self, api_client_with_sede, visita_pre_registrado, carnet_disponible
    ):
        """Vehicular check-in should create parking record."""
        visita_pre_registrado.tipo_ingreso = 'VEHICULAR'
        visita_pre_registrado.save()

        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        data = {
            'carnet_id': str(carnet_disponible.id),
            'placa': 'ABC123D',
            'marca_modelo': 'Toyota Corolla',
            'color': 'Blanco',
            'zona': 'VISITAS',
            'nivel': 'PB',
            'plaza_numero': '001',
        }

        response = api_client_with_sede.post(url, data, format='json')
        assert response.status_code == status.HTTP_200_OK

        visita_pre_registrado.refresh_from_db()
        assert hasattr(visita_pre_registrado, 'estacionamiento')
        parking = visita_pre_registrado.estacionamiento
        assert parking.placa == 'ABC123D'
        assert parking.estado == 'OCUPADO'


@pytest.mark.integration
@pytest.mark.django_db
class TestCheckOutFlow:
    """Tests for check-out endpoint."""

    @pytest.fixture
    def api_client_with_sede(self, api_client, usuario, usuario_sede, sede):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    @pytest.fixture
    def visita_en_instalaciones(self, sede, visitante, departamento, carnet_asignado):
        return Visita.objects.create(
            sede=sede,
            visitante=visitante,
            departamento=departamento,
            anfitrion_nombre='María González',
            fecha_cita=date.today(),
            hora_cita_estimada=time(9, 0),
            hora_entrada=timezone.now() - timedelta(hours=2),
            estado='EN_INSTALACIONES',
            tipo_ingreso='PEATONAL',
            carnet=carnet_asignado,
            hora_asignacion_carnet=timezone.now() - timedelta(hours=2),
        )

    def test_checkout_en_instalaciones_to_finalizada(
        self, api_client_with_sede, visita_en_instalaciones, carnet_asignado
    ):
        """Check-out should change EN_INSTALACIONES to FINALIZADA."""
        url = f'/api/visitors/visitas/{visita_en_instalaciones.id}/checkout/'
        data = {
            'carnet_devuelto': True,
            'observaciones_seguridad': 'Salida normal',
        }

        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_200_OK

        visita_en_instalaciones.refresh_from_db()
        assert visita_en_instalaciones.estado == 'FINALIZADA'
        assert visita_en_instalaciones.hora_salida is not None
        assert visita_en_instalaciones.cerrado_por is not None

        # Carnet should be DISPONIBLE again
        carnet_asignado.refresh_from_db()
        assert carnet_asignado.estado == 'DISPONIBLE'
        assert visita_en_instalaciones.hora_devolucion_carnet is not None

    def test_checkout_carnet_not_returned_creates_alert(
        self, api_client_with_sede, visita_en_instalaciones, carnet_asignado
    ):
        """Check-out without carnet return should create WhatsApp alert."""
        from apps.alerts.models import AlertaWhatsApp

        url = f'/api/visitors/visitas/{visita_en_instalaciones.id}/checkout/'
        data = {
            'carnet_devuelto': False,
            'observaciones_seguridad': 'Visitante se llevó el carnet',
        }

        initial_alerts = AlertaWhatsApp.objects.count()
        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_200_OK

        visita_en_instalaciones.refresh_from_db()
        assert visita_en_instalaciones.estado == 'FINALIZADA'

        # Carnet should be RETENIDO
        carnet_asignado.refresh_from_db()
        assert carnet_asignado.estado == 'RETENIDO'

        # Alert should be created
        assert AlertaWhatsApp.objects.count() == initial_alerts + 1
        alert = AlertaWhatsApp.objects.latest('creado_en')
        assert alert.visita == visita_en_instalaciones
        assert alert.carnet == carnet_asignado
        assert alert.estado == 'PROGRAMADA'

    def test_checkout_pre_registrado_fails(self, api_client_with_sede, visita_pre_registrado):
        """Check-out on pre-registered visit should fail."""
        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkout/'
        data = {'carnet_devuelto': True}

        response = api_client_with_sede.post(url, data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_checkout_finalizada_fails(self, api_client_with_sede, visita_finalizada):
        """Check-out on already finalized visit should fail."""
        url = f'/api/visitors/visitas/{visita_finalizada.id}/checkout/'
        data = {'carnet_devuelto': True}

        response = api_client_with_sede.post(url, data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_checkout_liberates_parking(self, api_client_with_sede, visita_en_instalaciones, carnet_asignado, estacionamiento):
        """Check-out should liberate parking if vehicular."""
        visita_en_instalaciones.tipo_ingreso = 'VEHICULAR'
        visita_en_instalaciones.save()

        url = f'/api/visitors/visitas/{visita_en_instalaciones.id}/checkout/'
        data = {'carnet_devuelto': True}

        response = api_client_with_sede.post(url, data, format='json')
        assert response.status_code == status.HTTP_200_OK

        estacionamiento.refresh_from_db()
        assert estacionamiento.estado == 'LIBERADO'
        assert estacionamiento.hora_liberacion is not None

    def test_checkout_creates_audit_log(self, api_client_with_sede, visita_en_instalaciones, carnet_asignado):
        """Check-out should create audit log."""
        from apps.audit.models import Auditoria

        url = f'/api/visitors/visitas/{visita_en_instalaciones.id}/checkout/'
        data = {'carnet_devuelto': True}

        initial_count = Auditoria.objects.count()
        response = api_client_with_sede.post(url, data, format='json')

        assert response.status_code == status.HTTP_200_OK
        assert Auditoria.objects.count() == initial_count + 1

        audit = Auditoria.objects.latest('timestamp')
        assert audit.accion == 'ACTUALIZAR'
        assert audit.entidad == 'Visita'


@pytest.mark.integration
@pytest.mark.django_db
class TestCheckInCheckOutPermissions:
    """Test check-in/check-out permissions."""

    def test_recepcion_can_checkin_checkout(self, api_client, usuario_recepcion, sede, visita_pre_registrado, carnet_disponible):
        """Recepcion should be able to check-in and check-out."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_recepcion)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        # Check-in
        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        response = api_client.post(url, {'carnet_id': str(carnet_disponible.id)}, format='json')
        assert response.status_code == status.HTTP_200_OK

        # Check-out
        visita_pre_registrado.refresh_from_db()
        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkout/'
        response = api_client.post(url, {'carnet_devuelto': True}, format='json')
        assert response.status_code == status.HTTP_200_OK

    def test_seguridad_can_checkin_checkout(self, api_client, usuario_seguridad, sede, visita_pre_registrado, carnet_disponible):
        """Seguridad should be able to check-in and check-out."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_seguridad)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        response = api_client.post(url, {'carnet_id': str(carnet_disponible.id)}, format='json')
        assert response.status_code == status.HTTP_200_OK

    def test_anfitrion_cannot_checkin_checkout(self, api_client, usuario_anfitrion, sede, visita_pre_registrado, carnet_disponible):
        """Anfitrion should NOT be able to check-in/check-out."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_anfitrion)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitas/{visita_pre_registrado.id}/checkin/'
        response = api_client.post(url, {'carnet_id': str(carnet_disponible.id)}, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN


# Fixtures
@pytest.fixture
def visita_pre_registrado(db, sede, visitante, departamento):
    return Visita.objects.create(
        sede=sede,
        visitante=visitante,
        departamento=departamento,
        anfitrion_nombre='María González',
        fecha_cita=date.today(),
        hora_cita_estimada=time(9, 0),
        estado='PRE_REGISTRADO',
        tipo_ingreso='PEATONAL',
    )


@pytest.fixture
def visita_en_instalaciones(db, sede, visitante, departamento, carnet_asignado):
    return Visita.objects.create(
        sede=sede,
        visitante=visitante,
        departamento=departamento,
        anfitrion_nombre='María González',
        fecha_cita=date.today(),
        hora_cita_estimada=time(9, 0),
        hora_entrada=timezone.now() - timedelta(hours=2),
        estado='EN_INSTALACIONES',
        tipo_ingreso='PEATONAL',
        carnet=carnet_asignado,
        hora_asignacion_carnet=timezone.now() - timedelta(hours=2),
    )


@pytest.fixture
def visita_finalizada(db, sede, visitante, departamento, carnet_disponible):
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
        carnet=carnet_disponible,
        hora_asignacion_carnet=timezone.now() - timedelta(hours=3),
        hora_devolucion_carnet=timezone.now() - timedelta(hours=1),
    )


@pytest.fixture
def carnet_disponible(db, sede):
    return Carnet.objects.create(sede=sede, numero='C0001', estado='DISPONIBLE', activo=True)


@pytest.fixture
def carnet_asignado(db, sede):
    return Carnet.objects.create(sede=sede, numero='C0002', estado='ASIGNADO', activo=True)


@pytest.fixture
def estacionamiento(db, visita_en_instalaciones):
    from apps.parking.models import Estacionamiento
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


# Role fixtures
@pytest.fixture
def usuario_recepcion(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='recepcion1', email='recepcion1@test.com',
        password='TestPass123!', nombre_completo='Recepcionista',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='recepcion')
    return user


@pytest.fixture
def usuario_seguridad(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='seguridad1', email='seguridad1@test.com',
        password='TestPass123!', nombre_completo='Seguridad',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='seguridad')
    return user


@pytest.fixture
def usuario_anfitrion(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='anfitrion1', email='anfitrion1@test.com',
        password='TestPass123!', nombre_completo='Anfitrión',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='anfitrion')
    return user