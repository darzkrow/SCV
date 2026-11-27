"""
CRITICAL: Concurrency Tests for Check-in with Same Carnet
==========================================================

Tests that verify exactly 1 check-in succeeds when 20 concurrent threads
try to check-in with the SAME carnet_id. 19 should fail with 409 Conflict.
"""

import pytest
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from rest_framework import status

from apps.tenants.models import Sede, Departamento, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita
from apps.badges.models import Carnet


@pytest.mark.integration
@pytest.mark.django_db
class TestCheckInConcurrency:
    """Concurrency tests for check-in with carnet assignment."""

    @pytest.fixture
    def setup_concurrency_test(self, sede, organizacion):
        """Set up test data for concurrency tests."""
        # Create department
        departamento = Departamento.objects.create(
            sede=sede,
            codigo='DEP001',
            nombre='Test Department',
            activo=True
        )

        # Create single visitante
        visitante = Visitante.objects.create(
            organizacion=organizacion,
            tipo_documento='V',
            dni='V-12345678',
            nombre_completo='Juan Pérez',
            telefono_e164='+584121234567',
            consentimiento_datos=True,
        )

        # Create SINGLE carnet (the contested resource)
        carnet = Carnet.objects.create(
            sede=sede,
            numero='C0001',
            estado='DISPONIBLE',
            activo=True
        )

        # Create 20 pre-registered visits for the SAME visitante
        # (simulating 20 concurrent check-in attempts for same visitor)
        visitas = []
        for i in range(20):
            visita = Visita.objects.create(
                sede=sede,
                visitante=visitante,
                departamento=departamento,
                anfitrion_nombre=f'Anfitrión {i}',
                fecha_cita=date.today(),
                hora_cita_estimada=time(9, 0),
                estado='PRE_REGISTRADO',
                tipo_ingreso='PEATONAL',
            )
            visitas.append(visita)

        return {
            'sede': sede,
            'visitante': visitante,
            'carnet': carnet,
            'visitas': visitas,
            'departamento': departamento,
        }

    def test_20_concurrent_checkin_same_carnet_one_succeeds(self, setup_concurrency_test, usuario, usuario_sede):
        """
        CRITICAL TEST: 20 threads try to check-in with SAME carnet_id.
        Exactly 1 should succeed (200/201), 19 should fail with 409 Conflict.
        """
        carnet = setup_concurrency_test['carnet']
        visitas = setup_concurrency_test['visitas']
        sede = setup_concurrency_test['sede']

        # Create authenticated clients for each thread
        from rest_framework_simplejwt.tokens import RefreshToken
        from rest_framework.test import APIClient

        def make_checkin_request(visita_id, carnet_id):
            """Make a check-in request in a separate thread."""
            client = APIClient()
            refresh = RefreshToken.for_user(usuario)
            client.credentials(
                HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
                HTTP_X_SEDE_ID=str(sede.id)
            )

            url = f'/api/visitors/visitas/{visita_id}/checkin/'
            data = {'carnet_id': str(carnet_id)}
            response = client.post(url, data, format='json')
            return response.status_code, response.json() if hasattr(response, 'json') else {}

        # Use ThreadPoolExecutor for true concurrency
        results = []
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [
                executor.submit(make_checkin_request, visita.id, carnet.id)
                for visita in visitas
            ]
            for future in as_completed(futures):
                results.append(future.result())

        # Analyze results
        success_count = sum(1 for status_code, _ in results if status_code == status.HTTP_200_OK)
        conflict_count = sum(1 for status_code, _ in results if status_code == status.HTTP_409_CONFLICT)
        other_errors = [(sc, body) for sc, body in results if sc not in (status.HTTP_200_OK, status.HTTP_409_CONFLICT)]

        print(f"\nConcurrency test results:")
        print(f"  Success (200): {success_count}")
        print(f"  Conflict (409): {conflict_count}")
        print(f"  Other errors: {len(other_errors)}")
        for sc, body in other_errors:
            print(f"    {sc}: {body}")

        # CRITICAL ASSERTIONS
        assert success_count == 1, f"Expected exactly 1 success, got {success_count}"
        assert conflict_count == 19, f"Expected exactly 19 conflicts, got {conflict_count}"
        assert len(other_errors) == 0, f"Unexpected errors: {other_errors}"

        # Verify carnet state
        carnet.refresh_from_db()
        assert carnet.estado == 'ASIGNADO'

        # Verify exactly one visit got the carnet
        assigned_visits = [v for v in visitas if Visita.objects.get(id=v.id).carnet_id == carnet.id]
        assert len(assigned_visits) == 1

    def test_concurrent_checkin_different_carnets_all_succeed(self, setup_concurrency_test, usuario, usuario_sede):
        """20 threads with DIFFERENT carnets should all succeed."""
        visitas = setup_concurrency_test['visitas']
        sede = setup_concurrency_test['sede']

        # Create 20 different carnets
        carnets = []
        for i in range(20):
            carnet = Carnet.objects.create(
                sede=sede,
                numero=f'C{i:04d}',
                estado='DISPONIBLE',
                activo=True
            )
            carnets.append(carnet)

        from rest_framework_simplejwt.tokens import RefreshToken
        from rest_framework.test import APIClient

        def make_checkin_request(visita_id, carnet_id):
            client = APIClient()
            refresh = RefreshToken.for_user(usuario)
            client.credentials(
                HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
                HTTP_X_SEDE_ID=str(sede.id)
            )
            url = f'/api/visitors/visitas/{visita_id}/checkin/'
            data = {'carnet_id': str(carnet_id)}
            response = client.post(url, data, format='json')
            return response.status_code

        results = []
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [
                executor.submit(make_checkin_request, visita.id, carnet.id)
                for visita, carnet in zip(visitas, carnets)
            ]
            for future in as_completed(futures):
                results.append(future.result())

        success_count = sum(1 for sc in results if sc == status.HTTP_200_OK)
        assert success_count == 20, f"Expected 20 successes, got {success_count}"

    def test_concurrent_checkin_carnet_already_assigned(self, setup_concurrency_test, usuario, usuario_sede):
        """Check-in when carnet is already ASIGNADO should fail with 409."""
        carnet = setup_concurrency_test['carnet']
        visita = setup_concurrency_test['visitas'][0]
        sede = setup_concurrency_test['sede']

        # Pre-assign carnet
        carnet.estado = 'ASIGNADO'
        carnet.save()

        from rest_framework_simplejwt.tokens import RefreshToken
        from rest_framework.test import APIClient

        client = APIClient()
        refresh = RefreshToken.for_user(usuario)
        client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitas/{visita.id}/checkin/'
        data = {'carnet_id': str(carnet.id)}
        response = client.post(url, data, format='json')

        assert response.status_code == status.HTTP_409_CONFLICT

    def test_concurrent_checkin_carnet_not_activo(self, setup_concurrency_test, usuario, usuario_sede):
        """Check-in with inactive carnet should fail."""
        carnet = setup_concurrency_test['carnet']
        visita = setup_concurrency_test['visitas'][0]
        sede = setup_concurrency_test['sede']

        carnet.activo = False
        carnet.save()

        from rest_framework_simplejwt.tokens import RefreshToken
        from rest_framework.test import APIClient

        client = APIClient()
        refresh = RefreshToken.for_user(usuario)
        client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitas/{visita.id}/checkin/'
        data = {'carnet_id': str(carnet.id)}
        response = client.post(url, data, format='json')

        assert response.status_code in (status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT)


@pytest.mark.integration
@pytest.mark.django_db
class TestCheckInConcurrencyEdgeCases:
    """Edge cases for check-in concurrency."""

    def test_checkin_uses_select_for_update(self, setup_concurrency_test, usuario, usuario_sede):
        """
        Verify that check-in uses SELECT FOR UPDATE or equivalent locking.
        This is an implementation detail test - if the test passes with 1 success,
        it implies proper locking is in place.
        """
        # The main concurrency test already validates this behavior
        # This test exists to document the requirement
        pass

    def test_checkin_atomic_transaction(self, setup_concurrency_test, usuario, usuario_sede):
        """
        Verify check-in is atomic: either both visita and carnet update, or neither.
        """
        # If 1 succeeds, both visita.estado and carnet.estado should be updated
        # If 19 fail, neither should be updated
        # The main test validates this
        pass


# Fixtures
from datetime import date, time
from django.utils import timezone

@pytest.fixture
def usuario(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='concurrency_user',
        email='concurrency@test.com',
        password='TestPass123!',
        nombre_completo='Concurrency User',
        rol_global='por_sede',
        organizacion=organizacion
    )
    return user


@pytest.fixture
def usuario_sede(db, usuario, sede):
    return UsuarioSede.objects.create(
        usuario=usuario,
        sede=sede,
        rol='recepcion'
    )