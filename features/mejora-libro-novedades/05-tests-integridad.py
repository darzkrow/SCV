# 🧪 Tests de Integridad y Seguridad para Libro de Novedades
## backend/apps/novedades/tests/test_integrity.py

import pytest
import hashlib
import hmac
from unittest.mock import patch, MagicMock
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

# Factories
from tests.factories import (
    SedeFactory, UsuarioFactory, UsuarioSedeFactory,
    OrganizacionFactory, OrganizacionConfigFactory
)


# ============================================================
# FIXTURES
# ============================================================

@pytest.fixture
def organizacion():
    return OrganizacionFactory(nombre="Hidroven", rif="J-123456789")

@pytest.fixture
def organizacion_config(organizacion):
    from apps.tenants.models import OrganizacionConfig
    return OrganizacionConfig.objects.create(
        organizacion=organizacion,
        nombre_corto="HIDROVEN",
        nombre_completo="Hidroven C.A.",
        retencion_novedades_dias=1095,
    )

@pytest.fixture
def sede(organizacion):
    return SedeFactory(
        organizacion=organizacion,
        codigo="HVC",
        nombre="Sede Central",
        ciudad="Caracas",
        estado="Distrito Capital"
    )

@pytest.fixture
def guardia(sede):
    user = UsuarioFactory(username="guardia1", email="g1@test.com")
    UsuarioSedeFactory(usuario=user, sede=sede, rol='seguridad')
    return user

@pytest.fixture
def supervisor(sede):
    user = UsuarioFactory(username="super1", email="s1@test.com")
    UsuarioSedeFactory(usuario=user, sede=sede, rol='admin_sede')
    return user

@pytest.fixture
def super_admin(organizacion):
    user = UsuarioFactory(username="superadmin", email="sa@test.com", rol_global='super_admin')
    return user

@pytest.fixture
def auditor(sede):
    user = UsuarioFactory(username="auditor1", email="aud@test.com")
    UsuarioSedeFactory(usuario=user, sede=sede, rol='auditor')
    return user


# ============================================================
# TESTS DE HASH E INMUTABILIDAD
# ============================================================

@pytest.mark.django_db
class TestHashIntegrity:
    """Tests para verificar que hashes detectan alteraciones"""
    
    def test_compute_entry_hash_deterministic(self, guardia, sede):
        """Misma entrada produce mismo hash"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.novedades.services.hash_service import HashService
        
        turno = TurnoGuardia.objects.create(
            sede=sede,
            numero_folio="HVC-2026-00001",
            turno="manana",
            fecha=timezone.now().date(),
            guardia_relevo=guardia
        )
        
        entrada = EntradaNovedad.objects.create(
            turno=turno,
            numero_entrada=1,
            tipo="relevo",
            severidad="info",
            guardia=guardia,
            descripcion="Relevo de guardia normal"
        )
        
        hash1 = HashService.compute_entry_hash(entrada)
        hash2 = HashService.compute_entry_hash(entrada)
        
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex
    
    def test_entry_hash_changes_on_content_modification(self, guardia, sede):
        """Alterar cualquier campo de contenido cambia el hash"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.novedades.services.hash_service import HashService
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00002", turno="tarde",
            fecha=timezone.now().date(), guardia_relevo=guardia
        )
        
        entrada = EntradaNovedad.objects.create(
            turno=turno, numero_entrada=1, tipo="incidente", severidad="moderado",
            guardia=guardia, descripcion="Incidente original"
        )
        
        original_hash = entrada.entry_hash
        
        # Simular alteración directa en BD (bypass save())
        EntradaNovedad.objects.filter(id=entrada.id).update(descripcion="ALTERADO POR DBA")
        entrada.refresh_from_db()
        
        # Verificar que hash almacenado NO cambia (es el original)
        assert entrada.entry_hash == original_hash
        
        # Pero verificación de integridad FALLA
        from apps.novedades.services.hash_service import HashService
        assert not HashService.verify_entry_integrity(entrada)
    
    def test_seal_hash_chain_integrity(self, guardia, sede):
        """Hash acumulado tipo Merkle detecta alteración en medio de la cadena"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.novedades.services.hash_service import HashService
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00003", turno="noche",
            fecha=timezone.now().date(), guardia_relevo=guardia
        )
        
        # Crear 5 entradas
        entradas = []
        for i in range(5):
            entrada = EntradaNovedad.objects.create(
                turno=turno,
                numero_entrada=i+1,
                tipo="ronda" if i % 2 == 0 else "comunicacion",
                severidad="info",
                guardia=guardia,
                descripcion=f"Entrada numero {i+1}"
            )
            entradas.append(entrada)
        
        # Calcular y guardar seal_hash
        from apps.novedades.services.hash_service import HashService
        seal_hash = HashService.compute_seal_hash(entradas)
        turno.seal_hash = seal_hash
        turno.is_closed = True
        turno.save()
        
        # Verificar integridad completa
        assert HashService.verify_turno_integrity(turno)
        
        # Alterar entrada del medio (índice 2)
        EntradaNovedad.objects.filter(id=entradas[2].id).update(
            descripcion="ENTRADA ALTERADA MALICIOSAMENTE"
        )
        
        # Verificar que seal_hash roto
        turno.refresh_from_db()
        assert not HashService.verify_turno_integrity(turno)


# ============================================================
# TESTS DE QR VALIDATION
# ============================================================

@pytest.mark.django_db
class TestQRValidation:
    """Tests para validación offline via QR"""
    
    def test_generate_qr_token(self, guardia, sede):
        """Genera JWT firmado para QR"""
        from apps.novedades.models import TurnoGuardia
        from apps.novedades.services.hash_service import HashService
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00004", turno="manana",
            fecha=timezone.now().date(), guardia_relevo=guardia,
            is_closed=True, seal_hash="a" * 64
        )
        
        token = HashService.generate_qr_token(turno)
        assert isinstance(token, str)
        assert len(token) > 100  # JWT típico
        assert token.count('.') == 2  # JWT tiene 3 partes
    
    def test_verify_qr_token_valid(self, guardia, sede):
        """Verifica token QR válido"""
        from apps.novedades.models import TurnoGuardia
        from apps.novedades.services.hash_service import HashService
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00005", turno="tarde",
            fecha=timezone.now().date(), guardia_relevo=guardia,
            is_closed=True, seal_hash="b" * 64
        )
        
        token = HashService.generate_qr_token(turno)
        payload = HashService.verify_qr_token(token)
        
        assert payload['folio'] == turno.numero_folio
        assert payload['seal'] == turno.seal_hash
        assert 'sede_id' in payload
        assert 'exp' in payload
    
    def test_verify_qr_token_tampered_fails(self, guardia, sede):
        """Token alterado falla verificación"""
        from apps.novedades.models import TurnoGuardia
        from apps.novedades.services.hash_service import HashService
        import jwt
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00006", turno="noche",
            fecha=timezone.now().date(), guardia_relevo=guardia,
            is_closed=True, seal_hash="c" * 64
        )
        
        token = HashService.generate_qr_token(turno)
        
        # Alterar token (cambiar un caracter)
        token_alterado = token[:-5] + "XXXXX"
        
        with pytest.raises(ValueError, match="Token QR inválido"):
            HashService.verify_qr_token(token_alterado)
    
    def test_qr_offline_validation(self, guardia, sede):
        """Validación offline completa"""
        from apps.novedades.models import TurnoGuardia
        from apps.novedades.services.hash_service import HashService
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00007", turno="manana",
            fecha=timezone.now().date(), guardia_relevo=guardia,
            is_closed=True, seal_hash="d" * 64
        )
        
        token = HashService.generate_qr_token(turno)
        result = HashService.verify_qr_offline(token, expected_seal=turno.seal_hash)
        
        assert result['valido'] is True
        assert result['folio'] == turno.numero_folio
        assert result['seal'] == turno.seal_hash


# ============================================================
# TESTS DE INMUTABILIDAD Y RBAC
# ============================================================

@pytest.mark.django_db
class TestImmutabilityAndRBAC:
    """Tests de inmutabilidad de entradas y control de acceso"""
    
    def test_entrada_locked_cannot_be_updated(self, api_client, guardia, sede):
        """Entrada con is_locked=True no se puede modificar via API"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00008", turno="manana",
            fecha=timezone.now().date(), guardia_relevo=guardia
        )
        
        entrada = EntradaNovedad.objects.create(
            turno=turno, numero_entrada=1, tipo="relevo", severidad="info",
            guardia=guardia, descripcion="Original", is_locked=True
        )
        
        api_client.force_authenticate(user=guardia)
        response = api_client.patch(
            f'/api/novedades/entradas/{entrada.id}/',
            {'descripcion': 'Intento de modificación maliciosa'},
            format='json'
        )
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert 'inmutable' in response.json()['error']['message'].lower() or \
               'locked' in response.json()['error']['message'].lower()
    
    def test_no_delete_endpoint_exists(self, api_client, guardia, sede):
        """No existe endpoint DELETE para entradas (solo purga automática)"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00009", turno="manana",
            fecha=timezone.now().date(), guardia_relevo=guardia
        )
        
        entrada = EntradaNovedad.objects.create(
            turno=turno, numero_entrada=1, tipo="relevo", severidad="info",
            guardia=guardia, descripcion="Test"
        )
        
        api_client.force_authenticate(user=guardia)
        response = api_client.delete(f'/api/novedades/entradas/{entrada.id}/')
        
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    
    def test_recepcion_cannot_access_novedades(self, api_client, sede):
        """Rol recepcion no tiene acceso al módulo"""
        from apps.tenants.models import Usuario
        from apps.tenants.models import UsuarioSede
        
        recepcion = Usuario.objects.create_user(
            username="recepcion1", email="rec@test.com", password="TestPass123!",
            rol_global='por_sede'
        )
        UsuarioSedeFactory(usuario=recepcion, sede=sede, rol='recepcion')
        
        api_client.force_authenticate(user=recepcion)
        response = api_client.get('/api/novedades/entradas/')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_super_admin_cross_sede_read_only(self, api_client, super_admin, sede):
        """super_admin puede leer cross-sede pero NO crear"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.tenants.models import Sede
        
        # Crear otra sede
        sede_b = Sede.objects.create(
            organizacion=super_admin.organizacion,
            codigo="HVB", nombre="Sede B", ciudad="Valencia", estado="Carabobo"
        )
        
        turno_b = TurnoGuardia.objects.create(
            sede=sede_b, numero_folio="HVB-2026-00001", turno="manana",
            fecha=timezone.now().date(), guardia_relevo=super_admin
        )
        
        api_client.force_authenticate(user=super_admin)
        
        # LEER cross-sede - DEBE FUNCIONAR
        response = api_client.get(f'/api/novedades/entradas/?turno={turno_b.id}')
        assert response.status_code == status.HTTP_200_OK
        
        # CREAR cross-sede - DEBE FALLAR
        response = api_client.post('/api/novedades/entradas/', {
            'turno': str(turno_b.id),
            'tipo': 'relevo',
            'severidad': 'info',
            'descripcion': 'Intento cross-sede creation'
        }, format='json')
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_auditor_solo_lectura(self, api_client, auditor, sede):
        """Auditor solo puede leer, no crear/modificar"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00010", turno="manana",
            fecha=timezone.now().date(), guardia_relevo=auditor
        )
        
        entrada = EntradaNovedad.objects.create(
            turno=turno, numero_entrada=1, tipo="relevo", severidad="info",
            guardia=auditor, descripcion="Test auditor"
        )
        
        api_client.force_authenticate(user=auditor)
        
        # LEER - OK
        response = api_client.get(f'/api/novedades/entradas/{entrada.id}/')
        assert response.status_code == status.HTTP_200_OK
        
        # CREAR - FORBIDDEN
        response = api_client.post('/api/novedades/entradas/', {
            'turno': str(turno.id), 'tipo': 'relevo', 'severidad': 'info',
            'descripcion': 'Auditor intentando crear'
        }, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN
        
        # ACTUALIZAR - FORBIDDEN
        response = api_client.patch(
            f'/api/novedades/entradas/{entrada.id}/',
            {'descripcion': 'Auditor modificando'}, format='json'
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN


# ============================================================
# TESTS DE CONCURRENCIA (TURNOS)
# ============================================================

@pytest.mark.django_db
class TestTurnoConcurrency(TransactionTestCase):
    """Tests de concurrencia para creación de turnos"""
    
    def test_concurrent_turno_creation_single_active(self):
        """Solo UN turno activo por sede - race condition test"""
        import threading
        from apps.tenants.models import Sede
        from apps.novedades.models import TurnoGuardia
        from tests.factories import UsuarioFactory, SedeFactory
        
        sede = SedeFactory(codigo="HVC")
        guardia = UsuarioFactory()
        
        results = []
        errors = []
        
        def create_turno():
            try:
                from apps.novedades.services.turno_service import TurnoService
                turno = TurnoService.abrir_turno(
                    sede_id=sede.id,
                    guardia_id=guardia.id,
                    turno="manana"
                )
                results.append(('success', str(turno.id)))
            except Exception as e:
                errors.append(('error', str(e)))
        
        # 10 hilos concurrentes intentando crear turno
        threads = [threading.Thread(target=create_turno) for _ in range(10)]
        for t in threads: t.start()
        for t in threads: t.join()
        
        # Solo 1 éxito, 9 errores
        successes = [r for r in results if r[0] == 'success']
        assert len(successes) == 1, f"Esperado 1 éxito, got {len(successes)}"
        assert len(errors) == 9


# ============================================================
# TESTS DE FULL-TEXT SEARCH
# ============================================================

@pytest.mark.django_db
class TestFullTextSearch:
    """Tests para búsqueda full-text en descripciones"""
    
    def test_search_by_descripcion(self, guardia, sede):
        """Búsqueda full-text en descripción funciona"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        
        turno = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00011", turno="manana",
            fecha=timezone.now().date(), guardia_relevo=guardia
        )
        
        EntradaNovedad.objects.create(
            turno=turno, numero_entrada=1, tipo="incidente", severidad="moderado",
            guardia=guardia, descripcion="Persona sospechosa cerca de la entrada principal"
        )
        EntradaNovedad.objects.create(
            turno=turno, numero_entrada=2, tipo="ronda", severidad="info",
            guardia=guardia, descripcion="Ronda perimetral completada sin novedad"
        )
        
        # Buscar por término
        from apps.novedades.filters import EntradaNovedadFilter
        from django.http import QueryDict
        
        queryset = EntradaNovedad.objects.filter(turno=turno)
        filter_set = EntradaNovedadFilter(
            QueryDict('search=sospechosa'), queryset=queryset
        )
        
        results = filter_set.qs
        assert results.count() == 1
        assert "sospechosa" in results.first().descripcion.lower()


# ============================================================
# TESTS DE RETENCIÓN Y PURGA
# ============================================================

@pytest.mark.django_db
class TestRetencionYPurga:
    """Tests para job de purga por retención"""
    
    def test_purga_respeta_retencion_dias(self, guardia, sede, organizacion_config):
        """Purga solo elimina turnos más antiguos que retención"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.novedades.tasks import purga_retencion_novedades
        from apps.core.config_resolver import ConfigResolver
        
        # Configurar retención corta para test (1 día)
        organizacion_config.retencion_novedades_dias = 1
        organizacion_config.save()
        
        # Turno ANTIGUO (2 días) - debe purgarse
        turno_viejo = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00012", turno="manana",
            fecha=timezone.now().date() - timezone.timedelta(days=2),
            guardia_relevo=guardia, is_closed=True,
            hora_fin=timezone.now() - timezone.timedelta(days=2)
        )
        EntradaNovedad.objects.create(
            turno=turno_viejo, numero_entrada=1, tipo="relevo", severidad="info",
            guardia=guardia, descripcion="Viejo"
        )
        
        # Turno RECIENTE (hoy) - NO debe purgarse
        turno_nuevo = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00013", turno="tarde",
            fecha=timezone.now().date(), guardia_relevo=guardia,
            is_closed=True, hora_fin=timezone.now()
        )
        EntradaNovedad.objects.create(
            turno=turno_nuevo, numero_entrada=1, tipo="relevo", severidad="info",
            guardia=guardia, descripcion="Nuevo"
        )
        
        # Ejecutar purga
        result = purga_retencion_novedades()
        
        # Verificar
        assert result['entradas_eliminadas'] == 1
        assert result['turnos_eliminados'] == 1
        
        # Turno viejo eliminado
        assert not TurnoGuardia.objects.filter(id=turno_viejo.id).exists()
        # Turno nuevo permanece
        assert TurnoGuardia.objects.filter(id=turno_nuevo.id).exists()
    
    def test_purga_no_elimina_criticos(self, guardia, sede):
        """Turnos con entradas críticas NUNCA se purgan"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.novedades.tasks import purga_retencion_novedades
        from apps.tenants.models import OrganizacionConfig
        from apps.tenants.models import Organizacion
        
        # Configurar retención 0 días (todo antiguo)
        OrganizacionConfig.objects.filter(organizacion=sede.organizacion).update(
            retencion_novedades_dias=0
        )
        
        # Turno con entrada CRÍTICA - antiguo
        turno_critico = TurnoGuardia.objects.create(
            sede=sede, numero_folio="HVC-2026-00014", turno="noche",
            fecha=timezone.now().date() - timezone.timedelta(days=10),
            guardia_relevo=guardia, is_closed=True,
            hora_fin=timezone.now() - timezone.timedelta(days=10)
        )
        EntradaNovedad.objects.create(
            turno=turno_critico, numero_entrada=1, tipo="incidente", severidad="critico",
            guardia=guardia, descripcion="Incendio en área de servidores"
        )
        
        # Ejecutar purga
        result = purga_retencion_novedades()
        
        # Turno crítico NO debe eliminarse
        assert result['entradas_eliminadas'] == 0
        assert TurnoGuardia.objects.filter(id=turno_critico.id).exists()
        assert EntradaNovedad.objects.filter(turno=turno_critico).exists()


# ============================================================
# TESTS DE INTEGRACIÓN E2E
# ============================================================

@pytest.mark.django_db
class TestNovedadesE2E:
    """Test end-to-end del flujo completo"""
    
    def test_flujo_completo_turno(self, api_client, guardia, supervisor, sede):
        """Flujo: abrir turno -> crear entradas -> cerrar -> generar PDF -> validar QR"""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.novedades.services.hash_service import HashService
        
        api_client.force_authenticate(user=guardia)
        
        # 1. ABRIR TURNO
        response = api_client.post('/api/novedades/turnos/', {
            'turno': 'manana',
        }, format='json')
        assert response.status_code == status.HTTP_201_CREATED
        turno_id = response.json()['data']['id']
        folio = response.json()['data']['numero_folio']
        
        # 2. CREAR ENTRADAS
        for i in range(3):
            response = api_client.post('/api/novedades/entradas/', {
                'turno': turno_id,
                'tipo': 'ronda' if i > 0 else 'relevo',
                'severidad': 'info' if i < 2 else 'moderado',
                'descripcion': f'Entrada de prueba numero {i+1}',
                'acciones_tomadas': 'Ninguna' if i < 2 else 'Verificado',
            }, format='json')
            assert response.status_code == status.HTTP_201_CREATED
        
        # 3. CREAR ENTRADA CRÍTICA (debe disparar alerta)
        response = api_client.post('/api/novedades/entradas/', {
            'turno': turno_id,
            'tipo': 'incidente',
            'severidad': 'critico',
            'descripcion': 'Fuga de gas en tanque principal',
            'acciones_tomadas': 'Evacuación iniciada, bomberos notificados',
        }, format='json')
        assert response.status_code == status.HTTP_201_CREATED
        
        # 4. CERRAR TURNO (supervisor)
        api_client.force_authenticate(user=supervisor)
        response = api_client.patch(f'/api/novedades/turnos/{turno_id}/cerrar/', {})
        assert response.status_code == status.HTTP_200_OK
        assert response.json()['data']['is_closed'] is True
        assert response.json()['data']['seal_hash'] is not None
        
        # 5. VERIFICAR INTEGRIDAD
        turno = TurnoGuardia.objects.get(id=turno_id)
        from apps.novedades.services.hash_service import HashService
        assert HashService.verify_turno_integrity(turno)
        
        # 6. GENERAR PDF
        response = api_client.get(f'/api/novedades/turnos/{turno_id}/pdf/')
        assert response.status_code == status.HTTP_200_OK
        assert response['Content-Type'] == 'application/pdf'
        
        # 7. VALIDAR QR
        response = api_client.get(f'/api/novedades/validate/{folio}/')
        assert response.status_code == status.HTTP_200_OK
        assert response.json()['status'] == 'VÁLIDO'
        
        # 8. VERIFICAR AUDITORÍA
        from apps.audit.models import Auditoria
        audit_logs = Auditoria.objects.filter(
            entidad__in=['TurnoGuardia', 'EntradaNovedad'],
            entidad_id__in=[turno_id] + list(EntradaNovedad.objects.filter(turno_id=turno_id).values_list('id', flat=True))
        )
        assert audit_logs.count() >= 5  # turno.abierto + 4 entradas + turno.cerrado + pdf + qr