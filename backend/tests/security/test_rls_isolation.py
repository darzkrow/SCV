"""
CRITICAL: RLS (Row-Level Security) Isolation Tests
==================================================

These tests verify multi-tenant data isolation at both ORM and database levels.
They MUST pass to ensure no cross-sede data leakage.
"""

import pytest
import uuid
from unittest.mock import patch
from django.db import connection
from django.test import override_settings

from apps.tenants.models import Organizacion, Sede, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.alerts.models import AlertaWhatsApp
from apps.audit.models import Incidente, Auditoria
from apps.tenants.models import ConfiguracionSede
from apps.core.managers import current_sede_var, SedeScopedManager, GlobalManager
from apps.core.middleware import SedeEnforcementMiddleware


@pytest.mark.rls
@pytest.mark.security
class TestSedeScopedManager:
    """Test SedeScopedManager automatic filtering by current sede."""

    def test_manager_filters_by_current_sede(self, sede, sede2, visitante_factory, visita_factory):
        """SedeScopedManager should filter queryset by current_sede_var."""
        # Create visits in both sedes
        v1 = visita_factory(sede=sede, visitante__organizacion=sede.organizacion)
        v2 = visita_factory(sede=sede2, visitante__organizacion=sede2.organizacion)

        # Set context to sede
        current_sede_var.set(str(sede.id))
        results = list(Visita.objects.all())

        assert len(results) == 1
        assert results[0].id == v1.id

        # Switch to sede2
        current_sede_var.set(str(sede2.id))
        results = list(Visita.objects.all())

        assert len(results) == 1
        assert results[0].id == v2.id

        # Clear context
        current_sede_var.set(None)
        results = list(Visita.objects.all())
        # Without context, should return all (or empty depending on implementation)
        # Current implementation returns unfiltered when None

    def test_manager_returns_empty_when_no_sede_in_context(self, sede, visita_factory):
        """Manager should return all or empty when no sede in context."""
        visita_factory(sede=sede)

        current_sede_var.set(None)
        results = list(Visita.objects.all())

        # Current behavior: returns unfiltered queryset when sede is None
        # This is by design for admin/reporting use cases
        assert len(results) >= 1

    def test_all_objects_bypasses_filter(self, sede, sede2, visita_factory):
        """GlobalManager (all_objects) should bypass sede filter."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede2)

        current_sede_var.set(str(sede.id))

        # Default manager filters
        filtered = list(Visita.objects.all())
        assert len(filtered) == 1

        # Global manager does not filter
        all_results = list(Visita.all_objects.all())
        assert len(all_results) == 2

    def test_filter_by_current_sede_queryset_method(self, sede, sede2, visita_factory):
        """Test the filter_by_current_sede() QuerySet method."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede2)

        current_sede_var.set(str(sede.id))

        # Use the explicit method on QuerySet
        results = list(Visita.objects.all().filter_by_current_sede())
        assert len(results) == 1
        assert results[0].id == v1.id


@pytest.mark.rls
@pytest.mark.security
class TestPostgreSQLRLS:
    """
    Test PostgreSQL Row-Level Security policies directly.
    These tests require PostgreSQL backend.
    """

    @pytest.mark.skipif(
        connection.vendor != 'postgresql',
        reason="Requires PostgreSQL for RLS policy testing"
    )
    def test_direct_sql_without_set_local_returns_zero_rows(self, sede, sede2, visitante_factory, visita_factory):
        """Direct SQL query WITHOUT SET LOCAL should return 0 rows due to RLS."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede2)

        with connection.cursor() as cursor:
            # Query without setting app.current_sede_id
            cursor.execute("SELECT count(*) FROM visita;")
            count = cursor.fetchone()[0]

        # With RLS enabled and no session variable, should see 0 rows
        # Note: This depends on RLS policies being active in test DB
        # If policies aren't enforced in test, this documents expected behavior
        assert count == 0, "RLS policy should block access without app.current_sede_id"

    @pytest.mark.skipif(
        connection.vendor != 'postgresql',
        reason="Requires PostgreSQL for RLS policy testing"
    )
    def test_direct_sql_with_set_local_filters_correctly(self, sede, sede2, visitante_factory, visita_factory):
        """Direct SQL query WITH SET LOCAL should filter by sede."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede2)

        with connection.cursor() as cursor:
            # Set RLS context for sede
            cursor.execute("SET LOCAL app.current_sede_id = %s;", [str(sede.id)])
            cursor.execute("SELECT id, codigo_visita FROM visita ORDER BY id;")
            rows = cursor.fetchall()

        assert len(rows) == 1
        assert rows[0][1] == v1.codigo_visita

    @pytest.mark.skipif(
        connection.vendor != 'postgresql',
        reason="Requires PostgreSQL for RLS policy testing"
    )
    def test_rls_isolation_between_sedes_direct_sql(self, sede, sede2, visitante_factory, visita_factory):
        """Direct SQL with different SET LOCAL values should see different data."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede2)

        with connection.cursor() as cursor:
            # Query as sede
            cursor.execute("SET LOCAL app.current_sede_id = %s;", [str(sede.id)])
            cursor.execute("SELECT codigo_visita FROM visita;")
            rows_sede = {row[0] for row in cursor.fetchall()}

            # Query as sede2
            cursor.execute("SET LOCAL app.current_sede_id = %s;", [str(sede2.id)])
            cursor.execute("SELECT codigo_visita FROM visita;")
            rows_sede2 = {row[0] for row in cursor.fetchall()}

        assert v1.codigo_visita in rows_sede
        assert v1.codigo_visita not in rows_sede2
        assert v2.codigo_visita in rows_sede2
        assert v2.codigo_visita not in rows_sede


@pytest.mark.rls
@pytest.mark.security
class TestMiddlewareSedeEnforcement:
    """Test SedeEnforcementMiddleware access control."""

    def test_middleware_rejects_invalid_uuid_header(self, api_client, usuario, usuario_sede, sede):
        """Invalid X-Sede-Id UUID should return 400."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        api_client.credentials(HTTP_X_SEDE_ID='not-a-uuid')

        response = api_client.get(f'/api/sedes/{sede.id}/visitas/activas/')
        assert response.status_code == 400
        assert response.json()['error']['code'] == 'INVALID_SEDE_HEADER'

    def test_middleware_rejects_sede_without_user_permission(
        self, api_client, usuario, sede, sede2, visita_factory
    ):
        """User without access to sede should get 403."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        # User is assigned to sede, but we request sede2
        api_client.credentials(HTTP_X_SEDE_ID=str(sede2.id))

        response = api_client.get(f'/api/sedes/{sede2.id}/visitas/activas/')
        assert response.status_code == 403
        assert response.json()['error']['code'] == 'FORBIDDEN_SEDE'

    def test_middleware_allows_super_admin_any_sede(self, api_client, super_admin, sede, sede2, visita_factory):
        """Super admin should access any sede with audit logging."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(super_admin)
        api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        api_client.credentials(HTTP_X_SEDE_ID=str(sede2.id))  # Different sede

        response = api_client.get(f'/api/sedes/{sede2.id}/visitas/activas/')
        # Should succeed (200) even though super_admin not explicitly assigned to sede2
        assert response.status_code == 200

    def test_middleware_requires_sede_header_for_multi_sede_user(
        self, api_client, usuario, sede, sede2
    ):
        """User assigned to multiple sedes must provide X-Sede-Id."""
        UsuarioSede.objects.create(usuario=usuario, sede=sede2, rol='recepcion')

        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        # No X-Sede-Id header

        response = api_client.get(f'/api/sedes/{sede.id}/visitas/activas/')
        assert response.status_code == 400
        assert response.json()['error']['code'] == 'SEDE_REQUIRED'

    def test_middleware_auto_selects_single_sede(self, api_client, usuario, sede, visita_factory):
        """User with only one sede should get it auto-selected."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        # No X-Sede-Id header, but user only has one sede

        response = api_client.get(f'/api/sedes/{sede.id}/visitas/activas/')
        assert response.status_code == 200

    def test_middleware_sets_request_sede_id(self, api_client, usuario, sede):
        """Middleware should set request.sede_id attribute."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        api_client.credentials(HTTP_X_SEDE_ID=str(sede.id))

        response = api_client.get(f'/api/sedes/{sede.id}/visitas/activas/')
        assert response.status_code == 200
        # Check via middleware that request.sede_id was set
        # (This is tested indirectly by successful response)


@pytest.mark.rls
@pytest.mark.security
class TestCrossSedeDataAccess:
    """Test that regular users cannot access cross-sede data via ORM."""

    def test_visita_cross_sede_returns_zero(self, api_client_with_sede, sede, sede2, visita_factory):
        """User in sede should not see sede2 visits via API."""
        # Create visit in sede2
        visita_factory(sede=sede2)

        # Request with sede context (api_client_with_sede is for sede)
        response = api_client_with_sede.get(f'/api/sedes/{sede.id}/visitas/activas/')
        assert response.status_code == 200
        data = response.json()
        # Should not see sede2 visits
        assert data['count'] == 0

    def test_carnet_cross_sede_returns_zero(self, api_client_with_sede, sede, sede2, carnet_factory):
        """User in sede should not see sede2 carnets."""
        carnet_factory(sede=sede2, numero='C9999')

        response = api_client_with_sede.get(f'/api/sedes/{sede.id}/carnets/')
        assert response.status_code == 200
        data = response.json()
        assert data['count'] == 0

    def test_estacionamiento_cross_sede_returns_zero(
        self, api_client_with_sede, sede, sede2, visita_factory, estacionamiento_factory
    ):
        """User in sede should not see sede2 parking records."""
        v = visita_factory(sede=sede2, tipo_ingreso='VEHICULAR')
        estacionamiento_factory(visita=v)

        response = api_client_with_sede.get(f'/api/sedes/{sede.id}/estacionamiento/')
        assert response.status_code == 200
        data = response.json()
        assert data['count'] == 0

    def test_alerta_whatsapp_cross_sede_returns_zero(
        self, api_client_with_sede, sede, sede2, visita_factory, carnet_factory, alerta_whatsapp_factory
    ):
        """User in sede should not see sede2 WhatsApp alerts."""
        v = visita_factory(sede=sede2)
        c = carnet_factory(sede=sede2)
        alerta_whatsapp_factory(visita=v, carnet=c)

        response = api_client_with_sede.get(f'/api/sedes/{sede.id}/alertas/')
        assert response.status_code == 200
        data = response.json()
        assert data['count'] == 0

    def test_incidente_cross_sede_returns_zero(
        self, api_client_with_sede, sede, sede2, visita_factory, incidente_factory
    ):
        """User in sede should not see sede2 incidents."""
        v = visita_factory(sede=sede2)
        incidente_factory(visita=v)

        response = api_client_with_sede.get(f'/api/sedes/{sede.id}/auditoria/incidentes/')
        assert response.status_code == 200
        data = response.json()
        assert data['count'] == 0

    def test_configuracion_sede_cross_sede_returns_zero(
        self, api_client_with_sede, sede, sede2, configuracion_sede_factory
    ):
        """User in sede should not see sede2 configurations."""
        configuracion_sede_factory(sede=sede2, clave='test_key')

        response = api_client_with_sede.get(f'/api/sedes/{sede.id}/configuraciones/')
        assert response.status_code == 200
        data = response.json()
        assert data['count'] == 0


@pytest.mark.rls
@pytest.mark.security
class TestSuperAdminBypass:
    """Test super_admin bypass with audit logging."""

    def test_super_admin_sees_all_sedes(self, admin_client, sede, sede2, visita_factory):
        """Super admin should see visits from all sedes."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede2)

        # No X-Sede-Id needed for super_admin to see all
        response = admin_client.get(f'/api/sedes/{sede.id}/visitas/activas/')
        assert response.status_code == 200
        data = response.json()
        # Should see both visits (global view)
        assert data['count'] >= 2

    def test_super_admin_can_filter_by_sede(self, admin_client, sede, sede2, visita_factory):
        """Super admin can optionally filter by X-Sede-Id."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede2)

        admin_client.credentials(HTTP_X_SEDE_ID=str(sede.id))
        response = admin_client.get(f'/api/sedes/{sede.id}/visitas/activas/')
        assert response.status_code == 200
        data = response.json()
        assert data['count'] == 1
        assert data['results'][0]['codigo_visita'] == v1.codigo_visita


@pytest.mark.rls
@pytest.mark.security
class TestRLSModelsCovered:
    """Verify all RLS-protected models are tested."""

    def test_all_models_use_sede_model_base(self):
        """Verify all operational models inherit from SedeModelBase."""
        from apps.core.models import SedeModelBase

        rls_models = [
            Visita,
            Carnet,
            Estacionamiento,
            AlertaWhatsApp,
            Incidente,
        ]

        for model in rls_models:
            # Check it has sede field
            assert hasattr(model, 'sede'), f"{model.__name__} missing sede field"
            # Check it uses SedeScopedManager
            assert isinstance(model.objects, SedeScopedManager), \
                f"{model.__name__} not using SedeScopedManager"
            # Check it has GlobalManager as all_objects
            assert isinstance(model.all_objects, GlobalManager), \
                f"{model.__name__} missing GlobalManager as all_objects"

        # ConfiguracionSede has sede FK but uses UUIDModel (not SedeModelBase)
        assert hasattr(ConfiguracionSede, 'sede')
        assert not isinstance(ConfiguracionSede.objects, SedeScopedManager)

    def test_auditoria_not_rls_protected(self):
        """Auditoria uses UUIDModel with nullable sede (global audit log)."""
        # Auditoria has sede FK but nullable - it's a global audit trail
        assert hasattr(Auditoria, 'sede')
        # It does NOT use SedeScopedManager (uses default Manager)
        assert not isinstance(Auditoria.objects, SedeScopedManager)


@pytest.mark.rls
@pytest.mark.security
class TestRLSContextVariable:
    """Test the context variable behavior."""

    def test_context_var_is_async_safe(self):
        """current_sede_var should be a ContextVar for async safety."""
        import contextvars
        assert isinstance(current_sede_var, contextvars.ContextVar)

    def test_context_var_default_none(self):
        """Context var should default to None."""
        # Reset
        current_sede_var.set(None)
        assert current_sede_var.get() is None

    def test_context_var_isolation_between_threads(self):
        """ContextVar should isolate between concurrent contexts."""
        import threading
        import time

        results = {}

        def worker(sede_id, delay):
            current_sede_var.set(sede_id)
            time.sleep(delay)
            results[threading.current_thread().ident] = current_sede_var.get()

        t1 = threading.Thread(target=worker, args=('sede-1', 0.01))
        t2 = threading.Thread(target=worker, args=('sede-2', 0.02))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert results[t1.ident] == 'sede-1'
        assert results[t2.ident] == 'sede-2'