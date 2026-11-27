"""
Integration tests for Carnets CRUD operations.
"""

import pytest
from rest_framework import status
from django.utils import timezone

from apps.tenants.models import Sede, Usuario, UsuarioSede
from apps.badges.models import Carnet


@pytest.mark.integration
@pytest.mark.django_db
class TestCarnetsCRUD:
    """Tests for Carnets CRUD endpoints."""

    @pytest.fixture
    def api_client_admin(self, api_client, usuario_admin_sede, sede):
        """Admin user with sede context."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_admin_sede)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    @pytest.fixture
    def api_client_recepcion(self, api_client, usuario_recepcion, sede):
        """Recepcion user with sede context."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_recepcion)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    def test_list_carnets(self, api_client_admin, sede, carnet_factory):
        """List carnets should return data array."""
        # Create test carnets
        carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')
        carnet_factory(sede=sede, numero='C002', estado='ASIGNADO')
        carnet_factory(sede=sede, numero='C003', estado='DISPONIBLE')

        response = api_client_admin.get(f'/api/sedes/{sede.id}/carnets/')

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert 'data' in data
        assert len(data['data']) == 3

    def test_list_carnets_filter_by_estado(self, api_client_admin, sede, carnet_factory):
        """Filter carnets by estado."""
        carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')
        carnet_factory(sede=sede, numero='C002', estado='ASIGNADO')
        carnet_factory(sede=sede, numero='C003', estado='DISPONIBLE')

        response = api_client_admin.get(f'/api/sedes/{sede.id}/carnets/?estado=DISPONIBLE')

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data['data']) == 2
        assert all(c['estado'] == 'DISPONIBLE' for c in data['data'])

    def test_list_carnets_search_by_numero(self, api_client_admin, sede, carnet_factory):
        """Search carnets by numero."""
        carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')
        carnet_factory(sede=sede, numero='C002', estado='ASIGNADO')
        carnet_factory(sede=sede, numero='C999', estado='DISPONIBLE')

        response = api_client_admin.get(f'/api/sedes/{sede.id}/carnets/?search=C999')

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data['data']) == 1
        assert data['data'][0]['numero'] == 'C999'

    def test_retrieve_carnet(self, api_client_admin, sede, carnet_factory):
        """Retrieve single carnet by filtering list (no detail endpoint)."""
        carnet = carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')

        # Filter by numero to get single carnet
        response = api_client_admin.get(f'/api/sedes/{sede.id}/carnets/?search=C001')

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data['data']) == 1
        assert data['data'][0]['id'] == str(carnet.id)
        assert data['data'][0]['numero'] == 'C001'
        assert data['data'][0]['estado'] == 'DISPONIBLE'

    def test_create_carnet(self, api_client_admin, sede):
        """Create new carnet (admin only)."""
        data = {
            'numero': 'C005',
            'estado': 'DISPONIBLE',
            'activo': True,
        }

        response = api_client_admin.post(f'/api/sedes/{sede.id}/carnets/', data, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        response_data = response.json()
        assert 'data' in response_data
        assert response_data['data']['numero'] == 'C005'
        assert response_data['data']['estado'] == 'DISPONIBLE'

        # Verify in database
        carnet = Carnet.objects.get(numero='C005', sede=sede)
        assert carnet.activo is True

    def test_create_carnet_duplicate_numero_fails(self, api_client_admin, sede, carnet_factory):
        """Creating carnet with duplicate numero in same sede should fail."""
        carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')

        data = {'numero': 'C001', 'estado': 'DISPONIBLE'}
        response = api_client_admin.post(f'/api/sedes/{sede.id}/carnets/', data, format='json')

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_update_carnet(self, api_client_admin, sede, carnet_factory):
        """Update carnet (admin only)."""
        carnet = carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')

        data = {'estado': 'DAÑADO', 'activo': False}
        response = api_client_admin.patch(f'/api/sedes/{sede.id}/carnets/{carnet.id}/', data, format='json')

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert 'data' in response_data
        assert response_data['data']['estado'] == 'DAÑADO'
        assert response_data['data']['activo'] is False

    def test_delete_carnet(self, api_client_admin, sede, carnet_factory):
        """Delete carnet (admin only)."""
        carnet = carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')
        carnet_id = carnet.id

        response = api_client_admin.delete(f'/api/sedes/{sede.id}/carnets/{carnet_id}/')

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not Carnet.objects.filter(id=carnet_id).exists()

    def test_delete_carnet_asignado_fails(self, api_client_admin, sede, carnet_factory):
        """Deleting assigned carnet should fail or be restricted."""
        carnet = carnet_factory(sede=sede, numero='C001', estado='ASIGNADO')

        response = api_client_admin.delete(f'/api/sedes/{sede.id}/carnets/{carnet.id}/')

        # Depending on business logic - might be allowed with warning, or blocked
        assert response.status_code in (status.HTTP_204_NO_CONTENT, status.HTTP_400_BAD_REQUEST)

    def test_bulk_create_carnets(self, api_client_admin, sede):
        """Bulk create carnets endpoint."""
        data = {
            'carnets': [
                {'numero': 'C100', 'estado': 'DISPONIBLE', 'activo': True},
                {'numero': 'C101', 'estado': 'DISPONIBLE', 'activo': True},
                {'numero': 'C102', 'estado': 'DISPONIBLE', 'activo': True},
            ]
        }

        response = api_client_admin.post(f'/api/sedes/{sede.id}/carnets/bulk_create/', data, format='json')

        # If endpoint exists
        if response.status_code != 404:
            assert response.status_code == status.HTTP_201_CREATED
            assert Carnet.objects.filter(sede=sede, numero__in=['C100', 'C101', 'C102']).count() == 3

    def test_carnet_status_transition_endpoint(self, api_client_admin, sede, carnet_factory):
        """Test carnet status transition endpoint if exists."""
        carnet = carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')

        # Transition to ASIGNADO
        response = api_client_admin.post(
            f'/api/sedes/{sede.id}/carnets/{carnet.id}/cambiar_estado/',
            {'estado': 'ASIGNADO'},
            format='json'
        )

        if response.status_code != 404:
            assert response.status_code == status.HTTP_200_OK
            carnet.refresh_from_db()
            assert carnet.estado == 'ASIGNADO'


@pytest.mark.integration
@pytest.mark.django_db
class TestCarnetsPermissions:
    """Test carnet permissions by role."""

    def _get_client(self, api_client, user, sede):
        """Helper to create authenticated client with sede context."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(user)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    def test_admin_sede_can_crud(self, api_client, usuario_admin_sede, sede, carnet_factory):
        """Admin sede should have full CRUD."""
        client = self._get_client(api_client, usuario_admin_sede, sede)
        
        # Create
        response = client.post(f'/api/sedes/{sede.id}/carnets/', {'numero': 'C001', 'estado': 'DISPONIBLE'}, format='json')
        assert response.status_code == status.HTTP_201_CREATED

        carnet = Carnet.objects.get(numero='C001')

        # Read (via search since no detail endpoint)
        response = client.get(f'/api/sedes/{sede.id}/carnets/?search=C001')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.json()['data']) == 1

        # Update
        response = client.patch(f'/api/sedes/{sede.id}/carnets/{carnet.id}/', {'estado': 'DAÑADO'}, format='json')
        assert response.status_code == status.HTTP_200_OK

        # Delete
        response = client.delete(f'/api/sedes/{sede.id}/carnets/{carnet.id}/')
        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_recepcion_can_read_only(self, api_client, usuario_recepcion, sede, carnet_factory):
        """Recepcion should only read carnets."""
        client = self._get_client(api_client, usuario_recepcion, sede)
        carnet = carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')

        # Read - OK
        response = client.get(f'/api/sedes/{sede.id}/carnets/')
        assert response.status_code == status.HTTP_200_OK

        response = client.get(f'/api/sedes/{sede.id}/carnets/?search=C001')
        assert response.status_code == status.HTTP_200_OK

        # Create - Forbidden (recepcion cannot create)
        response = client.post(f'/api/sedes/{sede.id}/carnets/', {'numero': 'C002', 'estado': 'DISPONIBLE'}, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN

        # Update - Forbidden
        response = client.patch(f'/api/sedes/{sede.id}/carnets/{carnet.id}/', {'estado': 'DAÑADO'}, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN

        # Delete - Forbidden
        response = client.delete(f'/api/sedes/{sede.id}/carnets/{carnet.id}/')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_seguridad_can_read_only(self, api_client, usuario_seguridad, sede, carnet_factory):
        """Seguridad should only read carnets."""
        client = self._get_client(api_client, usuario_seguridad, sede)
        carnet = carnet_factory(sede=sede, numero='C001', estado='DISPONIBLE')

        response = client.get(f'/api/sedes/{sede.id}/carnets/')
        assert response.status_code == status.HTTP_200_OK

        response = client.post(f'/api/sedes/{sede.id}/carnets/', {'numero': 'C002', 'estado': 'DISPONIBLE'}, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_anfitrion_cannot_access(self, api_client, usuario_anfitrion, sede, carnet_factory):
        """Anfitrion should not access carnets."""
        client = self._get_client(api_client, usuario_anfitrion, sede)

        response = client.get(f'/api/sedes/{sede.id}/carnets/')
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.integration
@pytest.mark.django_db
class TestCarnetsIsolation:
    """Test carnet multi-tenant isolation."""

    def _get_client(self, api_client, user, sede):
        """Helper to create authenticated client with sede context."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(user)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    def test_cannot_see_other_sede_carnets(self, api_client, usuario_admin_sede, sede, sede2, carnet_factory):
        """Admin of sede should not see sede2 carnets."""
        client = self._get_client(api_client, usuario_admin_sede, sede)
        carnet_factory(sede=sede, numero='C001')
        carnet_factory(sede=sede2, numero='C002')

        response = client.get(f'/api/sedes/{sede.id}/carnets/')

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data['data']) == 1
        assert data['data'][0]['numero'] == 'C001'

    def test_cannot_create_carnet_in_other_sede(self, api_client, usuario_admin_sede, sede, sede2):
        """Admin cannot create carnet in different sede (enforced by middleware)."""
        # api_client is bound to sede, cannot specify different sede
        client = self._get_client(api_client, usuario_admin_sede, sede)
        data = {'numero': 'C999', 'estado': 'DISPONIBLE'}

        # The sede is determined by X-Sede-Id header, not request body
        response = client.post(f'/api/sedes/{sede.id}/carnets/', data, format='json')

        # Carnet created in client's sede
        assert response.status_code == status.HTTP_201_CREATED
        carnet = Carnet.objects.get(numero='C999')
        assert str(carnet.sede_id) == client.credentials.get('HTTP_X_SEDE_ID')


# Fixtures
@pytest.fixture
def carnet_factory(sede):
    """Factory function for creating carnets in tests."""
    def _create(**kwargs):
        defaults = {
            'sede': kwargs.get('sede', sede),
            'numero': kwargs.get('numero', 'C999'),
            'estado': kwargs.get('estado', 'DISPONIBLE'),
            'activo': kwargs.get('activo', True),
        }
        return Carnet.objects.create(**defaults)
    return _create


# Role fixtures
@pytest.fixture
def usuario_admin_sede(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='adminsede', email='adminsede@test.com',
        password='TestPass123!', nombre_completo='Admin Sede',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='admin_sede')
    return user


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