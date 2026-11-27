# 📋 Evaluación de Feature: Libro Digital de Novedades y Eventos
## SCGV - Análisis de Calidad, Arquitectura y Propuestas de Mejora

**Fecha:** 27/11/2026  
**Evaluador:** Análisis Automatizado IA  
**Versión del Feature:** 1.0 (Propuesta)  
**Estado:** Documento de diseño completo, implementación pendiente

---

## 1. Resumen Ejecutivo

| Dimensión | Puntuación (0-100) | Comentario |
|-----------|-------------------|------------|
| **Completitud del Diseño** | 95 | Documento extremadamente detallado, cubre todos los aspectos |
| **Arquitectura y Seguridad** | 98 | Inmutabilidad, hashing, QR, RBAC, auditoría - nivel empresarial |
| **Cumplimiento Normativo** | 100 | ISO 27001, NIST, LMDFE, RFC 3161, COVENIN - exhaustivo |
| **Integración SCGV** | 95 | Herencia RLS, middleware, módulos existentes - bien pensado |
| **API/UX** | 90 | Endpoints claros, UI mockups, PDF/QR - completo |
| **Factibilidad Técnica** | 85 | Dependencias claras (weasyprint, qrcode, django-filter) |
| **Testing Strategy** | 60 | Criterios de aceptación definidos, pero sin tests automatizados diseñados |

**Puntuación Global: 91/100** - **Diseño de alta calidad, listo para implementación**

---

## 2. Fortalezas Destacadas (Lo que está BIEN)

| Área | Detalle |
|------|---------|
| **Inmutabilidad Criptográfica** | `entry_hash` SHA-256 por entrada + `seal_hash` acumulado tipo Merkle - diseño robusto |
| **Validación Offline via QR** | Endpoint público `/validate/` + QR en PDF - valor legal real (LMDFE Art. 16) |
| **Aislamiento Multi-Sede Nativo** | Hereda `SedeMiddleware` + RLS - cero configuración extra |
| **Auditoría Exhaustiva** | 8 tipos de eventos en AuditLog - trazabilidad completa |
| **RBAC Granular** | 6 roles con permisos diferenciados - principio de menor privilegio |
| **Retención Inteligente** | Purga configurable + excepción para críticos - cumplimiento legal |
| **Integración Contextual** | Vinculación opcional con Visita, Vehículo, Alerta - trazabilidad bidireccional |
| **Documento Oficial PDF** | Estructura completa con QR, hash, leyenda legal - listo para uso judicial |
| **Plan de Sprints Realista** | 10 semanas, MVP en 5 - desglose claro |

---

## 3. Gaps y Áreas de Mejora Identificadas

### 🔴 CRÍTICO (Deben resolverse ANTES de implementar)

| # | Gap | Impacto | Propuesta |
|---|-----|---------|-----------|
| 1 | **Falta `AreaSede` model** | El modelo `EntradaNovedad` referencia `tenants.AreaSede` que NO existe en el código actual | Crear model `AreaSede` en `tenants` o usar `Departamento` existente |
| 2 | **Falta `Vehiculo` model** | `vehiculo_ref` referencia `visitors.Vehiculo` que NO existe (solo `Estacionamiento`) | Crear model `Vehiculo` o referenciar `Estacionamiento` |
| 3 | **Falta `Alerta` import correcto** | `alerta_ref` usa `alerts.Alerta` pero el model es `AlertaWhatsApp` | Corregir referencia o crear model genérico `Alerta` |
| 4 | **HMAC Key no rotada automáticamente** | `NOVEDADES_HMAC_KEY` rotación manual cada 6 meses - riesgo operativo | Implementar rotación automática + re-cálculo histórico |
| 5 | **No hay idempotencia en creación de turno** | Race condition si dos requests crean turno simultáneamente | Usar `select_for_update` + unique constraint |

### 🟡 ALTO (Deben resolverse EN implementación)

| # | Gap | Impacto | Propuesta |
|---|-----|---------|-----------|
| 6 | **Full-text search no especificado técnicamente** | PostgreSQL `SearchVector` necesario para RF-NV-05 | Añadir `SearchVectorField` + `GinIndex` en migración |
| 7 | **Adjuntos: límite 3 imgs pero no validación MIME real** | `mime_type` CharField sin validación | Validar MIME real con python-magic |
| 8 | **QR validation endpoint expone info sensible** | `folio`, `sede_id`, `fecha`, `seal` en QR público | Ofuscar `sede_id` (hash) o usar token firmado |
| 9 | **Celery tasks no definidas técnicamente** | `tasks.py` mencionado pero sin código | Definir `purga_retencion`, `alerta_critica`, `generar_pdf` |
| 10 | **WebSocket para tiempo real no implementado** | Polling 30s subóptimo (RNF-07) | Django Channels + Redis para S-7 |

### 🟢 MEDIO (Mejoras de calidad)

| # | Mejora | Justificación |
|---|--------|---------------|
| 11 | **Soft-delete para Fe de Erratas** | Permitir "deshacer" erratas sin romper cadena hash |
| 12 | **Versionado de PDFs** | Regenerar PDF tras Fe de Erratas con versión incremental |
| 13 | **Métricas Prometheus específicas** | `novedades_entradas_total`, `novedades_pdf_generados`, `novedades_qr_validaciones` |
| 14 | **Test automatizados de integridad hash** | Verificar que `entry_hash` y `seal_hash` detectan alteraciones |
| 15 | **Documentación OpenAPI enriquecida** | `@extend_schema` en serializers/views con ejemplos |

---

## 4. Mejoras Arquitectónicas Propuestas (Feature-Level)

### 4.1. Modelo `AreaSede` Requerido (CRÍTICO)
```python
# backend/apps/tenants/models.py - ADD
class AreaSede(UUIDModel):
    """Zonas/áreas físicas dentro de una sede para ubicación de novedades"""
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE, related_name='areas')
    codigo = models.CharField(max_length=20)
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)
    activa = models.BooleanField(default=True)
    
    class Meta:
        unique_together = [('sede', 'codigo')]
        db_table = 'area_sede'
```

### 4.2. Modelo `Vehiculo` Independiente (CRÍTICO)
```python
# backend/apps/visitors/models.py - ADD (separado de Estacionamiento)
class Vehiculo(UUIDModel):
    """Registro de vehículos independiente del estacionamiento"""
    sede = models.ForeignKey('tenants.Sede', on_delete=models.CASCADE, related_name='vehiculos')
    placa = models.CharField(max_length=20)
    marca_modelo = models.CharField(max_length=80, blank=True)
    color = models.CharField(max_length=40, blank=True)
    propietario_nombre = models.CharField(max_length=120, blank=True)
    propietario_documento = models.CharField(max_length=25, blank=True)
    activo = models.BooleanField(default=True)
    
    class Meta:
        unique_together = [('sede', 'placa')]
        db_table = 'vehiculo'
```

### 4.3. Servicio de Hash Inmutable Mejorado
```python
# backend/apps/novedades/services/hash_service.py - NEW
import hashlib
import hmac
from django.conf import settings

class HashService:
    @staticmethod
    def compute_entry_hash(entrada) -> str:
        """SHA-256 determinístico para detectar alteraciones"""
        payload = (
            f"{entrada.turno_id}|{entrada.numero_entrada}|{entrada.tipo}|"
            f"{entrada.severidad}|{entrada.guardia_id}|"
            f"{entrada.created_at.isoformat()}|{entrada.descripcion}"
        )
        return hashlib.sha256(payload.encode()).hexdigest()
    
    @staticmethod
    def compute_seal_hash(entradas) -> str:
        """Hash acumulado tipo cadena Merkle"""
        if not entradas:
            return ""
        seal = HashService.compute_entry_hash(entradas[0])
        for entrada in entradas[1:]:
            seal = hashlib.sha256((seal + HashService.compute_entry_hash(entrada)).encode()).hexdigest()
        return seal
    
    @staticmethod
    def compute_pdf_hmac(pdf_bytes: bytes) -> str:
        """HMAC-SHA256 para validar integridad de PDF"""
        key = settings.NOVEDADES_HMAC_KEY.encode() if isinstance(settings.NOVEDADES_HMAC_KEY, str) else settings.NOVEDADES_HMAC_KEY
        return hmac.new(key, pdf_bytes, hashlib.sha256).hexdigest()
    
    @staticmethod
    def verify_entry_integrity(entrada) -> bool:
        """Verifica que entry_hash coincide con contenido actual"""
        return entrada.entry_hash == HashService.compute_entry_hash(entrada)
    
    @staticmethod
    def verify_turno_integrity(turno) -> bool:
        """Verifica seal_hash de todo el turno"""
        entradas = list(turno.entradas.all().order_by('numero_entrada'))
        return turno.seal_hash == HashService.compute_seal_hash(entradas)
```

### 4.4. Permisos Granulares (RBAC)
```python
# backend/apps/novedades/permissions.py - NEW
from rest_framework import permissions

class IsSeguridadOrAdminSede(permissions.BasePermission):
    """Solo seguridad y admin_sede pueden CREAR"""
    def has_permission(self, request, view):
        return request.user.rol_sede in ('seguridad', 'admin_sede')

class IsAdminSedeOrSuperAdmin(permissions.BasePermission):
    """Solo admin_sede y super_admin pueden CERRAR TURNO"""
    def has_permission(self, request, view):
        return request.user.rol_sede in ('admin_sede', 'super_admin')

class CanReadNovedades(permissions.BasePermission):
    """seguridad, admin_sede, super_admin, auditor pueden LEER"""
    def has_permission(self, request, view):
        return request.user.rol_sede in ('seguridad', 'admin_sede', 'super_admin', 'auditor')

class IsPublicQRValidation(permissions.BasePermission):
    """Endpoint /validate/ es público"""
    def has_permission(self, request, view):
        return True  # Sin autenticación
```

### 4.5. Celery Tasks Definidas
```python
# backend/apps/novedades/tasks.py - NEW
from celery import shared_task
from django.utils import timezone
from django.conf import settings

@shared_task
def purga_retencion_novedades():
    """Ejecuta purga de registros antiguos según retención por sede"""
    from apps.tenants.models import Sede
    from apps.novedades.models import TurnoGuardia, EntradaNovedad
    from apps.audit.models import Auditoria
    
    for sede in Sede.objects.filter(activa=True):
        retention_days = getattr(sede.configuracion_wl, 'retencion_novedades_dias', 1095)
        cutoff = timezone.now() - timezone.timedelta(days=retention_days)
        
        # Solo turnos cerrados y NO críticos
        turnos_viejos = TurnoGuardia.objects.filter(
            sede=sede, is_closed=True, hora_fin__lt=cutoff
        ).exclude(entradas__severidad='critico')
        
        count = 0
        for turno in turnos_viejos:
            # Verificar que NO tenga entradas críticas
            if not turno.entradas.filter(severidad='critico').exists():
                count += turno.entradas.count()
                turno.entradas.all().delete()  # Cascade a adjuntos
                turno.delete()
        
        if count > 0:
            Auditoria.objects.create(
                sede=sede,
                accion='novedad.purga.ejecutada',
                entidad='TurnoGuardia',
                entidad_id=str(sede.id),
                datos_nuevos={'registros_eliminados': count, 'fecha_corte': cutoff.isoformat()},
                ip_origen='127.0.0.1'
            )

@shared_task
def alerta_novedad_critica(entrada_id):
    """Notifica a admin_sede vía Rust worker / email"""
    from apps.novedades.models import EntradaNovedad
    from apps.alerts.views import programar_alerta_carnet  # Reusar infra
    
    entrada = EntradaNovedad.objects.select_related('turno__sede', 'guardia').get(id=entrada_id)
    # TODO: Integrar con Rust worker o enviar email
    pass

@shared_task
def generar_pdf_turno(turno_id):
    """Genera PDF en background y almacena en storage cifrado"""
    from apps.novedades.services.pdf_service import PDFService
    from apps.novedades.models import TurnoGuardia
    
    turno = TurnoGuardia.objects.get(id=turno_id)
    pdf_bytes = PDFService.generate(turno)
    # Almacenar cifrado...
    pass
```

---

## 5. Tests de Integridad Propuestos (Para 100% Cobertura)

### 5.1. Tests de Hash e Inmutabilidad
```python
# backend/apps/novedades/tests/test_hash_integrity.py
import pytest
from apps.novedades.services.hash_service import HashService
from apps.novedades.models import TurnoGuardia, EntradaNovedad
from tests.factories import TurnoGuardiaFactory, EntradaNovedadFactory

class TestHashIntegrity:
    
    def test_entry_hash_detects_modification(self, db):
        """Modificar cualquier campo de contenido cambia el hash"""
        entrada = EntradaNovedadFactory()
        original_hash = entrada.entry_hash
        
        # Simular alteración directa en BD
        entrada.descripcion = "Texto alterado por DBA malicioso"
        entrada.save(update_fields=['descripcion'])
        
        # Verificar que hash ya no coincide
        assert not HashService.verify_entry_integrity(entrada)
        assert entrada.entry_hash == original_hash  # Hash original guardado no cambia
    
    def test_seal_hash_detects_intermediate_tampering(self, db):
        """Alterar entrada intermedia rompe seal_hash final"""
        turno = TurnoGuardiaFactory()
        entradas = EntradaNovedadFactory.create_batch(5, turno=turno)
        turno.calcular_y_guardar_seal_hash()
        original_seal = turno.seal_hash
        
        # Alterar entrada del medio (índice 2)
        entradas[2].descripcion = "Alterado"
        entradas[2].save(update_fields=['descripcion'])
        
        # Verificar seal_hash roto
        assert not HashService.verify_turno_integrity(turno)
    
    def test_fe_erratas_preserves_chain(self, db):
        """Fe de erratas no rompe cadena, crea nueva entrada vinculada"""
        entrada_original = EntradaNovedadFactory(tipo='incidente', descripcion='Dato incorrecto')
        original_hash = entrada_original.entry_hash
        
        # Crear fe de erratas
        fe_erratas = EntradaNovedadFactory(
            turno=entrada_original.turno,
            tipo='fe_erratas',
            descripcion='Corrección: el dato correcto es X',
            corrige_a=entrada_original
        )
        
        # Verificar que ambas existen y hash chain intacta
        assert fe_erratas.corrige_a == entrada_original
        assert HashService.verify_entry_integrity(entrada_original)
        assert HashService.verify_entry_integrity(fe_erratas)
```

### 5.2. Tests de QR Validation
```python
# backend/apps/novedades/tests/test_qr_validation.py
import pytest
from django.test import Client

class TestQRValidation:
    
    def test_valid_qr_returns_valido(self, client, turno_cerrado):
        """QR con seal_hash correcto retorna VÁLIDO"""
        response = client.get(f'/api/novedades/validate/{turno_cerrado.numero_folio}/')
        assert response.status_code == 200
        assert response.json()['status'] == 'VÁLIDO'
    
    def test_invalid_qr_returns_invalido(self, client, turno_cerrado):
        """QR con seal_hash alterado retorna INVÁLIDO"""
        # Manipular seal_hash en BD
        turno_cerrado.seal_hash = 'a' * 64
        turno_cerrado.save()
        
        response = client.get(f'/api/novedades/validate/{turno_cerrado.numero_folio}/')
        assert response.status_code == 200
        assert response.json()['status'] == 'INVÁLIDO'
    
    def test_nonexistent_folio_returns_no_encontrado(self, client):
        """Folio inexistente retorna NO ENCONTRADO"""
        response = client.get('/api/novedades/validate/FOLIO-INEXISTENTE/')
        assert response.status_code == 404  # o 200 con status NO ENCONTRADO
    
    def test_qr_endpoint_is_public_no_auth(self, client, turno_cerrado):
        """Endpoint /validate/ no requiere autenticación"""
        # Sin headers de auth
        response = client.get(f'/api/novedades/validate/{turno_cerrado.numero_folio}/')
        assert response.status_code == 200
        assert 'status' in response.json()
```

### 5.3. Tests de Inmutabilidad y RBAC
```python
# backend/apps/novedades/tests/test_immutability_rbac.py
import pytest
from rest_framework import status

class TestImmutabilityAndRBAC:
    
    def test_entrada_locked_cannot_be_updated(self, api_client, entrada_locked):
        """Entrada con is_locked=True no se puede modificar"""
        api_client.force_authenticate(user=entrada_locked.guardia)
        response = api_client.patch(
            f'/api/novedades/entradas/{entrada_locked.id}/',
            {'descripcion': 'Intento de modificación'}
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_entrada_locked_cannot_be_deleted(self, api_client, entrada_locked):
        """Entrada no se puede eliminar (no existe endpoint DELETE)"""
        api_client.force_authenticate(user=entrada_locked.guardia)
        response = api_client.delete(f'/api/novedades/entradas/{entrada_locked.id}/')
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    
    def test_recepcion_cannot_access_novedades(self, api_client, user_recepcion):
        """Rol recepcion no tiene acceso al módulo"""
        api_client.force_authenticate(user=user_recepcion)
        response = api_client.get('/api/novedades/entradas/')
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_super_admin_cross_sede_read_only(self, api_client, super_admin, turno_sede_b):
        """super_admin puede leer cross-sede pero no crear"""
        api_client.force_authenticate(user=super_admin)
        
        # Leer - OK
        response = api_client.get(f'/api/novedades/entradas/?turno={turno_sede_b.id}')
        assert response.status_code == status.HTTP_200_OK
        
        # Crear - FORBIDDEN
        response = api_client.post('/api/novedades/entradas/', {
            'turno': str(turno_sede_b.id),
            'tipo': 'relevo',
            'severidad': 'info',
            'descripcion': 'Test cross-sede'
        })
        assert response.status_code == status.HTTP_403_FORBIDDEN
```

### 5.4. Tests de Concurrencia (Turno)
```python
# backend/apps/novedades/tests/test_concurrency.py
import pytest
import threading
from django.test import TransactionTestCase

class TestTurnoConcurrency(TransactionTestCase):
    
    def test_concurrent_turno_creation_single_active(self, db):
        """Solo se debe crear UN turno activo por sede"""
        from apps.tenants.models import Sede
        from apps.novedades.models import TurnoGuardia
        from tests.factories import UsuarioFactory, SedeFactory
        
        sede = SedeFactory()
        guardia = UsuarioFactory()
        
        # Simular creación concurrente
        results = []
        def create_turno():
            try:
                turno = TurnoGuardia.objects.create(
                    sede=sede, guardia_relevo=guardia, turno='manana'
                )
                results.append(('success', turno.id))
            except Exception as e:
                results.append(('error', str(e)))
        
        threads = [threading.Thread(target=create_turno) for _ in range(10)]
        for t in threads: t.start()
        for t in threads: t.join()
        
        # Solo 1 debe tener éxito, 9 errores de integridad
        successes = [r for r in results if r[0] == 'success']
        errors = [r for r in results if r[0] == 'error']
        assert len(successes) == 1
        assert len(errors) == 9
```

---

## 6. Plan de Implementación Ajustado (Con Mejoras)

| Sprint | Duración | Entregables Originales | **Mejoras Añadidas** | Prioridad |
|--------|----------|------------------------|----------------------|-----------|
| **S-0: Pre-requisitos** | 3 días | - | Modelos `AreaSede`, `Vehiculo`, migraciones base, HMAC key rotation | 🔴 Crítica |
| **S-1: Modelo y API Base** | 2 sem | Modelos + API básica | HashService, Permisos RBAC, ConfigResolver integration | 🔴 Alta |
| **S-2: Lógica de Integridad** | 1 sem | Hash, seal, cierre turno | `Fe de Erratas` soft-delete, PDF versioning, QR token firmado | 🔴 Alta |
| **S-3: UI React** | 2 sem | Panel + formularios | Full-text search UI, WebSocket polling, Offline PWA stub | 🔴 Alta |
| **S-4: PDF + QR** | 1 sem | weasyprint + QR | HMAC en PDF, QR token firmado (JWT), validación offline | 🟠 Media |
| **S-5: Alertas Críticas** | 1 sem | Rust worker integration | Celery task alerta_critica, métricas Prometheus | 🟠 Media |
| **S-6: Retención y Purga** | 1 sem | Job Celery purga | Purga inteligente (excluye críticos), métricas | 🟠 Media |
| **S-7: Hardening** | 1 sem | Pen-test, docs | Tests integridad hash (100%), concurrency, RLS breach | 🟡 Baja |
| **S-8: Piloto** | 1 sem | Staging + capacitación | Monitoreo métricas, feedback, ajustes finales | 🟡 Baja |

**Duración total ajustada: ~11 semanas** (+1 semana para pre-requisitos críticos)

---

## 7. Checklist de Calidad "Definition of Done" para esta Feature

| Criterio | Verificación | Target |
|----------|--------------|--------|
| **Inmutabilidad** | `entry_hash` + `seal_hash` detectan 100% alteraciones | Tests automatizados passing |
| **QR Validation** | Endpoint público retorna VÁLIDO/INVÁLIDO/NO ENCONTRADO | 3 tests passing |
| **Inmutabilidad API** | PATCH/DELETE en entrada locked → 403 | Tests RBAC passing |
| **RLS Multi-Sede** | Guardia sede A nunca ve datos sede B | RLS breach tests |
| **RBAC** | 6 roles con permisos correctos | Matrix de permisos tests |
| **PDF Generation** | QR + hash + leyenda LMDFE + HMAC | Visual + automated check |
| **Full-text Search** | Búsqueda por descripción funciona | PostgreSQL SearchVector |
| **Retención** | Purga respeta días + excluye críticos | Celery task test |
| **Métricas** | Prometheus counters/histograms expuestos | `/metrics` check |
| **Cobertura Tests** | ≥80% coverage en módulo novedades | `pytest --cov=apps.novedades` |

---

## 8. Conclusión y Recomendación

**VEREDICTO: ✅ APROBADO PARA IMPLEMENTACIÓN CON MEJORAS CRÍTICAS**

La feature está **excelentemente diseñada** (91/100) pero requiere resolver **5 gaps críticos** antes de iniciar S-1:
1. Crear modelos faltantes: `AreaSede`, `Vehiculo`
2. Corregir referencias: `AlertaWhatsApp` vs `Alerta`
3. Implementar rotación automática HMAC key
4. Añadir idempotencia en creación de turno
5. Definir Celery tasks técnicamente

**Inversión estimada pre-S-1: 3 días** para dejar base sólida.

Una vez resueltos, la implementación seguirá el plan ajustado de **11 semanas** con alta confianza de éxito.

---

*Documento de evaluación generado para guiar la implementación robusta del Libro Digital de Novedades.*