"""
Unit tests for SedeEnforcementMiddleware.
"""

import pytest
import uuid
from unittest.mock import patch, MagicMock, PropertyMock
from django.http import HttpRequest, JsonResponse
from django.db import connection

from apps.core.middleware import SedeEnforcementMiddleware
from apps.core.managers import current_sede_var
from apps.tenants.models import Usuario, UsuarioSede, Sede, Organizacion


class TestSedeEnforcementMiddleware:
    """Tests for SedeEnforcementMiddleware."""

    @pytest.fixture
    def middleware(self):
        """Create middleware instance with mock get_response."""
        def get_response(request):
            return JsonResponse({'status': 'ok'})
        return SedeEnforcementMiddleware(get_response)

    @pytest.fixture
    def request_factory(self):
        """Create mock request objects."""
        def make_request(path='/api/visitors/visitas/', headers=None, user=None):
            request = HttpRequest()
            request.path = path
            request.method = 'GET'
            request.META = {}
            if headers:
                for k, v in headers.items():
                    request.META[f'HTTP_{k.upper().replace("-", "_")}'] = v
            request.user = user or MagicMock(is_authenticated=False)
            return request
        return make_request

    def test_exempt_paths_bypass_sede_check(self, middleware, request_factory):
        """Exempt paths should bypass sede enforcement."""
        exempt_paths = [
            '/api/auth/login/',
            '/api/health/',
            '/api/schema/',
            '/api/docs/',
            '/admin/',
            '/static/css/style.css',
        ]

        for path in exempt_paths:
            request = request_factory(path=path)
            response = middleware(request)
            # Should pass through without sede check
            assert response.status_code == 200

    def test_unauthenticated_user_on_non_exempt_path(self, middleware, request_factory):
        """Unauthenticated user on protected path - middleware behavior."""
        request = request_factory(
            path='/api/visitors/visitas/',
            user=MagicMock(is_authenticated=False)
        )

        response = middleware(request)
        # Currently middleware only checks sede if user is authenticated
        # For unauthenticated, it passes through (auth handled by DRF)
        assert response.status_code == 200

    def test_valid_sede_header_sets_context(self, middleware, request_factory, sede, usuario, usuario_sede):
        """Valid X-Sede-Id should set request.sede_id and context var."""
        from rest_framework_simplejwt.tokens import RefreshToken

        # Create authenticated user mock
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.filter.return_value.exists.return_value = True

        request = request_factory(
            path='/api/visitors/visitas/',
            headers={'X-Sede-Id': str(sede.id)},
            user=user
        )

        response = middleware(request)

        assert response.status_code == 200
        assert hasattr(request, 'sede_id')
        assert request.sede_id == str(sede.id)
        assert current_sede_var.get() == str(sede.id)

    def test_invalid_uuid_header_returns_400(self, middleware, request_factory, usuario):
        """Invalid UUID in X-Sede-Id should return 400."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.filter.return_value.exists.return_value = True

        request = request_factory(
            path='/api/visitors/visitas/',
            headers={'X-Sede-Id': 'not-a-uuid'},
            user=user
        )

        response = middleware(request)

        assert response.status_code == 400
        assert response.json()['error']['code'] == 'INVALID_SEDE_HEADER'

    def test_sede_without_user_permission_returns_403(self, middleware, request_factory, sede, sede2, usuario):
        """User without access to requested sede should get 403."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        # User has access to sede, but requests sede2
        user.sedes_asignadas.filter.return_value.exists.return_value = False

        request = request_factory(
            path='/api/visitors/visitas/',
            headers={'X-Sede-Id': str(sede2.id)},
            user=user
        )

        response = middleware(request)

        assert response.status_code == 403
        assert response.json()['error']['code'] == 'FORBIDDEN_SEDE'

    def test_super_admin_bypass_with_valid_sede(self, middleware, request_factory, super_admin, sede2):
        """Super admin should access any sede with valid UUID."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'super_admin'

        request = request_factory(
            path='/api/visitors/visitas/',
            headers={'X-Sede-Id': str(sede2.id)},
            user=user
        )

        response = middleware(request)

        assert response.status_code == 200
        assert request.sede_id == str(sede2.id)

    def test_super_admin_without_sede_header(self, middleware, request_factory, super_admin):
        """Super admin without X-Sede-Id - should this be allowed?"""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'super_admin'

        request = request_factory(
            path='/api/visitors/visitas/',
            user=user  # No X-Sede-Id
        )

        response = middleware(request)

        # Current implementation: super_admin needs X-Sede-Id to proceed
        # Returns 400 SEDE_REQUIRED
        assert response.status_code == 400
        assert response.json()['error']['code'] == 'SEDE_REQUIRED'

    def test_user_with_single_sede_auto_select(self, middleware, request_factory, usuario, sede):
        """User with only one sede should get it auto-selected."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.values_list.return_value = [sede.id]

        request = request_factory(
            path='/api/visitors/visitas/',
            user=user  # No X-Sede-Id
        )

        response = middleware(request)

        assert response.status_code == 200
        assert request.sede_id == str(sede.id)

    def test_user_with_multiple_sedes_requires_header(self, middleware, request_factory, usuario, sede, sede2):
        """User with multiple sedes must provide X-Sede-Id."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.values_list.return_value = [sede.id, sede2.id]

        request = request_factory(
            path='/api/visitors/visitas/',
            user=user  # No X-Sede-Id
        )

        response = middleware(request)

        assert response.status_code == 400
        assert response.json()['error']['code'] == 'SEDE_REQUIRED'

    def test_context_var_cleared_after_request(self, middleware, request_factory, sede, usuario, usuario_sede):
        """Context variable should be cleared after request."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.filter.return_value.exists.return_value = True

        request = request_factory(
            path='/api/visitors/visitas/',
            headers={'X-Sede-Id': str(sede.id)},
            user=user
        )

        # Set some initial value
        current_sede_var.set('initial-value')

        response = middleware(request)

        assert response.status_code == 200
        # Context should be cleared
        assert current_sede_var.get() is None

    def test_postgresql_set_local_called(self, middleware, request_factory, sede, usuario, usuario_sede):
        """Should call SET LOCAL on PostgreSQL."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.filter.return_value.exists.return_value = True

        request = request_factory(
            path='/api/visitors/visitas/',
            headers={'X-Sede-Id': str(sede.id)},
            user=user
        )

        with patch.object(connection, 'vendor', 'postgresql'):
            with patch.object(connection, 'cursor') as mock_cursor:
                mock_cursor.return_value.__enter__.return_value = MagicMock()
                response = middleware(request)

                # Verify SET LOCAL was called
                mock_cursor.return_value.__enter__.return_value.execute.assert_called()
                call_args = mock_cursor.return_value.__enter__.return_value.execute.call_args
                assert 'SET LOCAL app.current_sede_id' in call_args[0][0]
                assert call_args[0][1] == [str(sede.id)]

    def test_non_postgresql_skips_set_local(self, middleware, request_factory, sede, usuario, usuario_sede):
        """Should skip SET LOCAL on non-PostgreSQL (e.g., SQLite)."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.filter.return_value.exists.return_value = True

        request = request_factory(
            path='/api/visitors/visitas/',
            headers={'X-Sede-Id': str(sede.id)},
            user=user
        )

        with patch.object(connection, 'vendor', 'sqlite'):
            with patch.object(connection, 'cursor') as mock_cursor:
                response = middleware(request)

                # Cursor should not be used for SET LOCAL
                mock_cursor.assert_not_called()

    def test_exempt_paths_list(self):
        """Verify exempt paths are correctly configured."""
        middleware = SedeEnforcementMiddleware(lambda r: None)

        # These should be exempt
        assert middleware._is_exempt('/api/auth/login/')
        assert middleware._is_exempt('/api/health/')
        assert middleware._is_exempt('/api/schema/')
        assert middleware._is_exempt('/api/docs/')
        assert middleware._is_exempt('/admin/')
        assert middleware._is_exempt('/static/file.css')

        # These should NOT be exempt
        assert not middleware._is_exempt('/api/visitors/visitas/')
        assert not middleware._is_exempt('/api/badges/carnets/')
        assert not middleware._is_exempt('/api/parking/estacionamientos/')

    def test_activate_sede_sets_request_attribute(self, middleware, sede):
        """_activate_sede should set request.sede_id."""
        request = MagicMock()
        middleware._activate_sede(request, str(sede.id))

        assert request.sede_id == str(sede.id)

    def test_activate_sede_sets_context_var(self, middleware, sede):
        """_activate_sede should set current_sede_var."""
        current_sede_var.set(None)
        request = MagicMock()

        middleware._activate_sede(request, str(sede.id))

        assert current_sede_var.get() == str(sede.id)

    def test_activate_sede_with_uuid_object(self, middleware, sede):
        """_activate_sede should handle UUID object."""
        current_sede_var.set(None)
        request = MagicMock()

        middleware._activate_sede(request, sede.id)  # UUID object

        assert current_sede_var.get() == str(sede.id)


class TestMiddlewareEdgeCases:
    """Edge case tests for middleware."""

    def test_case_insensitive_header(self, middleware, request_factory, sede, usuario, usuario_sede):
        """Header should be case-insensitive."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.filter.return_value.exists.return_value = True

        # Test different header cases
        for header_name in ['X-Sede-Id', 'x-sede-id', 'X-SEDE-ID']:
            request = request_factory(
                path='/api/visitors/visitas/',
                user=user
            )
            request.META[f'HTTP_{header_name.upper().replace("-", "_")}'] = str(sede.id)

            response = middleware(request)
            assert response.status_code == 200

    def test_whitespace_in_header(self, middleware, request_factory, sede, usuario, usuario_sede):
        """Header with whitespace should be handled."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.filter.return_value.exists.return_value = True

        request = request_factory(
            path='/api/visitors/visitas/',
            user=user
        )
        request.META['HTTP_X_SEDE_ID'] = f'  {sede.id}  '

        response = middleware(request)

        # UUID parsing should handle whitespace
        assert response.status_code == 200

    def test_empty_header_treated_as_missing(self, middleware, request_factory, usuario, sede, sede2):
        """Empty X-Sede-Id should be treated as missing."""
        user = MagicMock()
        user.is_authenticated = True
        user.rol_global = 'por_sede'
        user.sedes_asignadas.values_list.return_value = [sede.id, sede2.id]

        request = request_factory(
            path='/api/visitors/visitas/',
            user=user
        )
        request.META['HTTP_X_SEDE_ID'] = ''

        response = middleware(request)

        assert response.status_code == 400
        assert response.json()['error']['code'] == 'SEDE_REQUIRED'


# Import models for fixtures
from apps.tenants.models import Sede, Organizacion, Usuario, UsuarioSede