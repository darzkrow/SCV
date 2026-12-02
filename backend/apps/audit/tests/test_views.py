"""
Tests para vistas del módulo Audit.
"""
import pytest
from rest_framework import status
from rest_framework.test import APIClient
from django.utils import timezone
from apps.audit.models import Auditoria, Incidente
from apps.core.audit import verify_audit_integrity
from apps.core.metrics import update_alertas_programadas


@pytest.fixture
def api_client():
    return APIClient()


class TestAuditoriaViewSet:
    """Tests para AuditoriaViewSet."""

    def test_list_auditoria_basico(self, api_client, auditoria, usuario_seguridad):
        api_client.force_authenticate(user=usuario_seguridad)
        response = api_client.get(
            f'/api/sedes/{auditoria.sede_id}/auditoria/',
            HTTP_X_SEDE_ID=str(auditoria.sede_id)
        )
        assert response.status_code == 200
        assert response.json()["pagination"]["total"] >= 1

    def test_list_auditoria_con_filtros(self, api_client, auditoria, usuario_seguridad):
        api_client.force_authenticate(user=usuario_seguridad)
        response = api_client.get(
            f'/api/sedes/{auditoria.sede_id}/auditoria/',
            {'accion': auditoria.accion},
            HTTP_X_SEDE_ID=str(auditoria.sede_id)
        )
        assert response.status_code == 200

    def test_list_auditoria_busqueda_texto(self, api_client, auditoria, usuario_seguridad):
        api_client.force_authenticate(user=usuario_seguridad)
        response = api_client.get(
            f'/api/sedes/{auditoria.sede_id}/auditoria/',
            {'search': 'TEST'},
            HTTP_X_SEDE_ID=str(auditoria.sede_id)
        )
        assert response.status_code == 200

    def test_retrieve_auditoria(self, api_client, auditoria, usuario_seguridad):
        api_client.force_authenticate(user=usuario_seguridad)
        response = api_client.get(
            f'/api/sedes/{auditoria.sede_id}/auditoria/{auditoria.id}/',
            HTTP_X_SEDE_ID=str(auditoria.sede_id)
        )
        assert response.status_code == 200
        assert response.json()["data"]["id"] == str(auditoria.id)

    def test_export_auditoria_csv(self, api_client, auditoria, usuario_seguridad):
        api_client.force_authenticate(user=usuario_seguridad)
        response = api_client.get(
            f'/api/sedes/{auditoria.sede_id}/auditoria/export/',
            {'fecha_inicio': (timezone.now() - timezone.timedelta(days=1)).isoformat()},
            HTTP_X_SEDE_ID=str(auditoria.sede_id)
        )
        assert response.status_code == 200
        assert response['Content-Type'] == 'text/csv; charset=utf-8'

    def test_integridad_auditoria_super_admin(self, api_client, auditoria, usuario_super_admin):
        api_client.force_authenticate(user=usuario_super_admin)
        response = api_client.get(
            f'/api/sedes/{auditoria.sede_id}/auditoria/integridad/',
            HTTP_X_SEDE_ID=str(auditoria.sede_id)
        )
        assert response.status_code == 200
        assert "valid" in response.json()["data"]


class TestIncidenteViewSet:
    """Tests para IncidenteViewSet."""

    def test_list_incidentes(self, api_client, incidente, usuario_admin_sede):
        api_client.force_authenticate(user=usuario_admin_sede)
        response = api_client.get(
            f'/api/sedes/{incidente.sede_id}/auditoria/incidentes/',
            HTTP_X_SEDE_ID=str(incidente.sede_id)
        )
        assert response.status_code == 200
        assert response.json()["pagination"]["total"] >= 1

    def test_create_incidente(self, api_client, sede, visita, usuario_seguridad):
        api_client.force_authenticate(user=usuario_seguridad)
        response = api_client.post(
            f'/api/sedes/{sede.id}/auditoria/incidentes/',
            {
                'visita': str(visita.id),
                'descripcion': 'Incidente de prueba via API',
                'severidad': 'MEDIA',
            },
            format='json',
            HTTP_X_SEDE_ID=str(sede.id),
        )
        assert response.status_code == 201
        assert response.json()["data"]["descripcion"] == "Incidente de prueba via API"

    def test_retrieve_incidente(self, api_client, incidente, usuario_admin_sede):
        api_client.force_authenticate(user=usuario_admin_sede)
        response = api_client.get(
            f'/api/sedes/{incidente.sede_id}/auditoria/incidentes/{incidente.id}/',
            HTTP_X_SEDE_ID=str(incidente.sede_id)
        )
        assert response.status_code == 200
        assert response.json()["data"]["id"] == str(incidente.id)

    def test_partial_update_incidente(self, api_client, incidente, usuario_admin_sede):
        api_client.force_authenticate(user=usuario_admin_sede)
        response = api_client.patch(
            f'/api/sedes/{incidente.sede_id}/auditoria/incidentes/{incidente.id}/',
            {'severidad': 'ALTA', 'descripcion': 'Actualizado'},
            format='json',
            HTTP_X_SEDE_ID=str(incidente.sede_id)
        )
        assert response.status_code == 200
        assert response.json()["data"]["severidad"] == "ALTA"


class TestAuditIntegrity:
    """Tests de integridad de auditoría."""

    def test_verify_audit_integrity_funcion(self, auditoria):
        from apps.core.audit import verify_audit_integrity
        result = verify_audit_integrity(sede_id=str(auditoria.sede_id), limit=100)
        assert result["valid"] is True
        assert result["checked"] >= 1

    def test_integridad_falla_si_alterado(self, auditoria):
        from apps.core.audit import verify_audit_integrity
        # Alterar registro
        auditoria.accion = "ALTERADO"
        auditoria.save(update_fields=['accion'])

        from apps.core.audit import verify_audit_integrity
        result = verify_audit_integrity(sede_id=str(auditoria.sede_id), limit=100)
        assert result["valid"] is False
        assert len(result["errors"]) > 0
        assert any(e["error"] == "HASH_MISMATCH" for e in result["errors"])