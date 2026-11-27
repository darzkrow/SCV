# 🛠️ Recomendaciones Técnicas Detalladas para Robustez del Backend
## SCGV - Sistema de Control y Gestión de Visitantes

**Objetivo:** Transformar el backend actual (arquitectura sólida, endpoints incompletos) en una plataforma **robusta, auditable, escalable y white-label-ready** lista para producción en Hidroven y desplegable en cualquier institución.

---

## 1. Seguridad y Criptografía (Prioridad CRÍTICA)

### 1.1 JWT Asimétrico - Implementación Inmediata
```python
# backend/config/settings.py - CAMBIOS REQUERIDOS
import os
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

# Generar claves (una vez, guardar en vault/env)
# PRIVATE_KEY_PEM = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(...)
# PUBLIC_KEY_PEM = private_key.public_key().public_bytes(...)

SIMPLE_JWT = {
    'ALGORITHM': 'RS256',  # O 'EdDSA' para Ed25519
    'SIGNING_KEY': os.environ.get('JWT_PRIVATE_KEY_PEM'),  # Solo backend firma
    'VERIFYING_KEY': os.environ.get('JWT_PUBLIC_KEY_PEM'),  # Microservicios verifican
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    'TOKEN_TYPE_CLAIM': 'token_type',
    'JTI_CLAIM': 'jti',
    # ... resto config existente
}

# JWKS Endpoint para rotación de claves
# GET /api/auth/.well-known/jwks.json
```

**Checklist Implementación:**
- [ ] Generar par claves RSA-2048 o Ed25519 (una vez, almacenar en Vault/1Password)
- [ ] Añadir `JWT_PRIVATE_KEY_PEM` y `JWT_PUBLIC_KEY_PEM` a `.env.example` y secrets manager
- [ ] Configurar `simplejwt` con `SIGNING_KEY`/`VERIFYING_KEY` separados
- [ ] Implementar endpoint JWKS (`apps/tenants/views_auth.py`)
- [ ] Actualizar Rust worker para verificación con clave pública
- [ ] Documentar procedimiento rotación semestral

### 1.2 Triggers SQL Auditoría Inmutable - Migración Obligatoria
```sql
-- apps/audit/migrations/0002_audit_immutability.sql
-- Ejecutar via RunSQL en migración Django

-- 1. Revocar permisos peligrosos al usuario de la app
REVOKE UPDATE, DELETE, TRUNCATE ON TABLE auditoria FROM scgv_app_user;
-- Solo INSERT y SELECT permitidos
GRANT INSERT, SELECT ON TABLE auditoria TO scgv_app_user;

-- 2. Función de bloqueo
CREATE OR REPLACE FUNCTION bloquear_modificacion_auditoria()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'CRITICAL SECURITY VIOLATION: Los registros de auditoría son inmutables. Intento: % %', TG_OP, current_user;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- 3. Trigger BEFORE UPDATE/DELETE
DROP TRIGGER IF EXISTS trg_inmutabilidad_auditoria ON auditoria;
CREATE TRIGGER trg_inmutabilidad_auditoria
BEFORE UPDATE OR DELETE ON auditoria
FOR EACH ROW EXECUTE FUNCTION bloquear_modificacion_auditoria();

-- 4. Particionamiento mensual (pg_partman recomendado)
-- Ver ADR-013 pendiente
```

### 1.3 Índice Único Parcial Carnet Activo - Migración Obligatoria
```sql
-- apps/visitors/migrations/XXXX_carnet_unique_active.sql
-- O apps/badges/migrations/XXXX_carnet_unique_active.sql

CREATE UNIQUE INDEX uq_visita_activa_carnet 
ON visita (carnet_id) 
WHERE estado = 'EN_INSTALACIONES';

-- Verificar:
-- INSERT INTO visita (..., carnet_id=X, estado='EN_INSTALACIONES') -- OK primera vez
-- INSERT INTO visita (..., carnet_id=X, estado='EN_INSTALACIONES') -- ERROR duplicate key
-- INSERT INTO visita (..., carnet_id=X, estado='FINALIZADA') -- OK (estado distinto)
```

### 1.4 Sanitización Fotográfica Completa en View
```python
# apps/core/services/image_service.py - NUEVO ARCHIVO
import io
import hashlib
from PIL import Image, ImageFile
from django.core.exceptions import ValidationError
from .crypto import AESGCMCryptoService

ImageFile.LOAD_TRUNCATED_IMAGES = False  # Seguridad: rechazar truncados

MAX_FILE_SIZE = 3 * 1024 * 1024  # 3 MB
MAX_DIMENSION = (1280, 720)
ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP'}

def sanitizar_y_cifrar_foto(uploaded_file, visitor_uuid: str) -> tuple[bytes, str]:
    """
    Retorna: (encrypted_bytes, sha256_hash_hex)
    Lanza ValidationError si falla validación.
    """
    # 1. Validar tamaño
    if uploaded_file.size > MAX_FILE_SIZE:
        raise ValidationError(f"Archivo excede {MAX_FILE_SIZE/1024/1024} MB")
    
    # 2. Verificar formato real (no confiar en content-type)
    try:
        img = Image.open(uploaded_file)
        img.verify()  # Valida integridad headers
        uploaded_file.seek(0)
        img = Image.open(uploaded_file)
        if img.format not in ALLOWED_FORMATS:
            raise ValidationError(f"Formato no permitido: {img.format}. Permitidos: {ALLOWED_FORMATS}")
    except Exception as e:
        raise ValidationError(f"Archivo de imagen inválido: {e}")
    
    # 3. Prevenir Decompression Bomb / Pixel Flood
    if img.width > MAX_DIMENSION[0] or img.height > MAX_DIMENSION[1]:
        img.thumbnail(MAX_DIMENSION, Image.Resampling.LANCZOS)
    
    # 4. Re-encodeo completo (destruye EXIF, metadata, payloads maliciosos)
    # Convertir a RGB (elimina canal alpha, paletas, etc.)
    if img.mode != 'RGB':
        img = img.convert('RGB')
    
    buffer = io.BytesIO()
    img.save(buffer, format='WEBP', quality=85, method=6)  # method=6 = mejor compresión
    raw_bytes = buffer.getvalue()
    
    # 5. Hash SHA-256 para integridad (guardar en BD)
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    
    # 6. Cifrado AES-256-GCM con AAD = visitor_uuid
    encrypted = AESGCMCryptoService.cifrar(raw_bytes, associated_data=visitor_uuid)
    
    return encrypted, sha256_hash

def descifrar_foto(encrypted_bytes: bytes, visitor_uuid: str) -> bytes:
    """Para servir la foto en endpoint GET /foto/"""
    return AESGCMCryptoService.descifrar(encrypted_bytes, associated_data=visitor_uuid)
```

**Uso en View Check-in:**
```python
# apps/visitors/views.py - CheckInView
from apps.core.services.image_service import sanitizar_y_cifrar_foto

class CheckInView(APIView):
    def post(self, request, sede_id, visita_id):
        foto_file = request.FILES.get('foto')
        if not foto_file:
            return error_response("Foto obligatoria", 400)
        
        visita = get_object_or_404(Visita, id=visita_id, sede_id=sede_id)
        visitante = visita.visitante
        
        try:
            encrypted_bytes, foto_hash = sanitizar_y_cifrar_foto(foto_file, str(visitante.id))
        except ValidationError as e:
            return error_response(str(e), 400)
        
        # Guardar archivo cifrado
        filename = f"{visitante.id}/{uuid.uuid4().hex}.webp.enc"
        path = default_storage.save(f"fotos/{filename}", ContentFile(encrypted_bytes))
        
        # Actualizar visitante
        visitante.foto_storage_path = path
        visitante.foto_hash_sha256 = foto_hash
        visitante.foto_actualizada_en = timezone.now()
        visitante.save(update_fields=['foto_storage_path', 'foto_hash_sha256', 'foto_actualizada_en'])
        
        # Auditoría
        log_audit(request.user, 'FOTO_UPLOAD', 'Visitante', str(visitante.id), 
                  datos_nuevos={'hash': foto_hash, 'path': path})
        
        return success_response({'foto_hash': foto_hash})
```

### 1.5 Validación DNI Venezolano + Teléfono E.164
```python
# apps/core/validators.py - NUEVO ARCHIVO
import re
from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible

@deconstructible
class VenezuelanDNIValidator:
    """
    Valida formatos: V-12345678, E-12345678, J-123456789, G-12345678, P-123456789
    """
    PATTERNS = {
        'V': r'^V-\d{7,8}$',      # Venezolano
        'E': r'^E-\d{7,8}$',      # Extranjero
        'J': r'^J-\d{9}$',        # Jurídico
        'G': r'^G-\d{7,8}$',      # Gubernamental
        'P': r'^P-[A-Z0-9]{6,9}$', # Pasaporte (alfanumérico)
    }
    
    def __call__(self, value: str):
        value = value.strip().upper()
        if not value:
            raise ValidationError("DNI requerido")
        
        tipo = value[0] if len(value) > 2 and value[1] == '-' else None
        if tipo not in self.PATTERNS:
            raise ValidationError("Tipo de documento inválido. Use V, E, J, G o P seguido de guión.")
        
        if not re.match(self.PATTERNS[tipo], value):
            raise ValidationError(f"Formato DNI {tipo} inválido. Ejemplo: {self._ejemplo(tipo)}")
    
    def _ejemplo(self, tipo):
        ejemplos = {'V': 'V-12345678', 'E': 'E-12345678', 'J': 'J-123456789', 
                    'G': 'G-12345678', 'P': 'P-A1B2C3D4'}
        return ejemplos.get(tipo, '')

@deconstructible
class E164PhoneValidator:
    """Valida formato E.164: +[country code][national number] - máx 15 dígitos"""
    PATTERN = r'^\+[1-9]\d{1,14}$'  # ITU-T E.164
    
    # Prefijos permitidos por país (lista blanca anti-fraude)
    ALLOWED_PREFIXES = {
        '+58',   # Venezuela
        # Añadir según necesidades white-label
    }
    
    def __call__(self, value: str):
        value = value.strip()
        if not re.match(self.PATTERN, value):
            raise ValidationError("Teléfono debe estar en formato E.164 internacional. Ej: +584121234567")
        
        # Validar prefijo permitido
        if not any(value.startswith(p) for p in self.ALLOWED_PREFIXES):
            raise ValidationError(f"Prefijo telefónico no permitido. Países autorizados: {', '.join(sorted(self.ALLOWED_PREFIXES))}")

# En models.py - Visitante
class Visitante(TimeStampedModel):
    dni = models.CharField(
        max_length=25, 
        validators=[VenezuelanDNIValidator()],
        verbose_name='DNI / Cédula / Pasaporte'
    )
    telefono_e164 = models.CharField(
        max_length=25, 
        validators=[E164PhoneValidator()],
        verbose_name='Teléfono Internacional E.164'
    )
```

---

## 2. Endpoints Operativos MVP - Implementación Prioritaria

### 2.1 Pre-registro de Visita
```python
# apps/visitors/views.py
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from .models import Visitante, Visita
from .serializers import PreRegistroSerializer, VisitaSerializer
from apps.core.exceptions import ConflictError

class PreRegistroView(APIView):
    """
    POST /api/sedes/{sede_id}/visitas/pre-registro/
    {
        "tipo_documento": "V",
        "dni": "V-12345678",
        "nombre_completo": "Juan Pérez",
        "telefono_e164": "+584121234567",
        "departamento_id": "uuid-de-departamento",
        "anfitrion_nombre": "María González",
        "fecha_cita": "2026-11-28",
        "hora_cita_estimada": "10:00 AM",
        "tipo_ingreso": "PEATONAL",
        "numero_acompanantes": 0,
        "consentimiento": true
    }
    """
    
    def post(self, request, sede_id):
        serializer = PreRegistroSerializer(data=request.data, context={'sede_id': sede_id, 'request': request})
        serializer.is_valid(raise_exception=True)
        
        with transaction.atomic():
            # Buscar o crear visitante global (org-level)
            visitante, created = Visitante.objects.get_or_create(
                organizacion=request.user.organizacion,
                dni=serializer.validated_data['dni'],
                defaults={
                    'tipo_documento': serializer.validated_data['tipo_documento'],
                    'nombre_completo': serializer.validated_data['nombre_completo'],
                    'telefono_e164': serializer.validated_data['telefono_e164'],
                    'consentimiento_datos': serializer.validated_data['consentimiento'],
                    'consentimiento_fecha': timezone.now(),
                    'consentimiento_ip': get_client_ip(request),
                }
            )
            
            if not created:
                # Actualizar datos si cambiaron (teléfono, nombre)
                updated = False
                for field in ['nombre_completo', 'telefono_e164']:
                    if getattr(visitante, field) != serializer.validated_data[field]:
                        setattr(visitante, field, serializer.validated_data[field])
                        updated = True
                if serializer.validated_data['consentimiento'] and not visitante.consentimiento_datos:
                    visitante.consentimiento_datos = True
                    visitante.consentimiento_fecha = timezone.now()
                    visitante.consentimiento_ip = get_client_ip(request)
                    updated = True
                if updated:
                    visitante.save()
            
            # RN-01: Validar unicidad visita activa en esta sede
            if Visita.objects.filter(
                visitante=visitante, 
                sede_id=sede_id, 
                estado__in=['PRE_REGISTRADO', 'EN_INSTALACIONES']
            ).exists():
                raise ConflictError("El visitante ya tiene una visita activa o pre-registrada en esta sede.")
            
            # Crear visita
            visita = Visita.objects.create(
                sede_id=sede_id,
                visitante=visitante,
                departamento_id=serializer.validated_data['departamento_id'],
                anfitrion_nombre=serializer.validated_data['anfitrion_nombre'],
                fecha_cita=serializer.validated_data['fecha_cita'],
                hora_cita_estimada=serializer.validated_data.get('hora_cita_estimada'),
                tipo_ingreso=serializer.validated_data.get('tipo_ingreso', 'PEATONAL'),
                numero_acompanantes=serializer.validated_data.get('numero_acompanantes', 0),
                creado_por=request.user,
                estado='PRE_REGISTRADO'
            )
            
            # Auditoría
            log_audit(request.user, 'PRE_REGISTRO', 'Visita', str(visita.id), 
                      datos_nuevos=VisitaSerializer(visita).data)
        
        return Response({
            "data": {
                "id": str(visita.id),
                "codigo_visita": visita.codigo_visita,
                "visitante": {"id": str(visitante.id), "nombre": visitante.nombre_completo},
                "mensaje": "Pre-registro creado exitosamente"
            }
        }, status=status.HTTP_201_CREATED)
```

### 2.2 Check-in Transaccional con Bloqueo Pesimista
```python
# apps/visitors/views.py
class CheckInView(APIView):
    """
    POST /api/sedes/{sede_id}/visitas/{id}/check-in/
    Content-Type: multipart/form-data
    Fields: foto (file), carnet_id (uuid), tipo_ingreso (PEATONAL|VEHICULAR|ACOMPAÑADO),
            vehiculo_placa, vehiculo_marca_modelo, vehiculo_color, zona_estacionamiento, nivel, plaza_numero
    """
    
    def post(self, request, sede_id, visita_id):
        visita = get_object_or_404(Visita, id=visita_id, sede_id=sede_id)
        
        if visita.estado != 'PRE_REGISTRADO':
            return error_response("Solo visitas PRE_REGISTRADO pueden hacer check-in", 409)
        
        carnet_id = request.data.get('carnet_id')
        if not carnet_id:
            return error_response("carnet_id es obligatorio", 400)
        
        tipo_ingreso = request.data.get('tipo_ingreso', 'PEATONAL')
        foto_file = request.FILES.get('foto')
        
        if not foto_file:
            return error_response("Foto facial es obligatoria", 400)
        
        try:
            with transaction.atomic():
                # 1. Bloquear carnet (SELECT FOR UPDATE NOWAIT)
                carnet = Carnet.objects.select_for_update(nowait=True).get(
                    id=carnet_id, sede_id=sede_id, activo=True
                )
                
                if carnet.estado != 'DISPONIBLE':
                    return error_response(
                        f"Carnet {carnet.numero} no está disponible (estado: {carnet.get_estado_display()})", 
                        409
                    )
                
                # 2. Sanitizar y cifrar foto
                encrypted_bytes, foto_hash = sanitizar_y_cifrar_foto(foto_file, str(visita.visitante.id))
                filename = f"{visita.visitante.id}/{uuid.uuid4().hex}.webp.enc"
                path = default_storage.save(f"fotos/{filename}", ContentFile(encrypted_bytes))
                
                # 3. Actualizar visitante con foto
                visita.visitante.foto_storage_path = path
                visita.visitante.foto_hash_sha256 = foto_hash
                visita.visitante.foto_actualizada_en = timezone.now()
                visita.visitante.save(update_fields=['foto_storage_path', 'foto_hash_sha256', 'foto_actualizada_en'])
                
                # 4. Asignar carnet
                carnet.estado = 'ASIGNADO'
                carnet.save(update_fields=['estado', 'actualizado_en'])
                
                # 5. Actualizar visita
                visita.estado = 'EN_INSTALACIONES'
                visita.hora_entrada = timezone.now()
                visita.carnet = carnet
                visita.hora_asignacion_carnet = timezone.now()
                visita.tipo_ingreso = tipo_ingreso
                visita.cerrado_por = None  # Por si venía de un intento previo
                
                if tipo_ingreso in ['VEHICULAR', 'ACOMPAÑADO']:
                    visita.numero_acompanantes = int(request.data.get('numero_acompanantes', 0))
                
                visita.save()
                
                # 6. Estacionamiento si aplica
                if tipo_ingreso == 'VEHICULAR':
                    Estacionamiento.objects.create(
                        sede_id=sede_id,
                        visita=visita,
                        placa=request.data['vehiculo_placa'].upper(),
                        marca_modelo=request.data.get('vehiculo_marca_modelo', ''),
                        color=request.data.get('vehiculo_color', ''),
                        zona=request.data['zona_estacionamiento'],
                        nivel=request.data.get('nivel', ''),
                        plaza_numero=request.data['plaza_numero'],
                        estado='OCUPADO'
                    )
                
                # 7. Programar alerta WhatsApp (enqueue en Redis ZSET)
                programar_alerta_carnet(visita, carnet)
                
                # 8. Auditoría
                log_audit(request.user, 'CHECK_IN', 'Visita', str(visita.id),
                          datos_nuevos={
                              'estado': 'EN_INSTALACIONES',
                              'carnet': carnet.numero,
                              'foto_hash': foto_hash,
                              'tipo_ingreso': tipo_ingreso
                          })
        
        except Carnet.DoesNotExist:
            return error_response("Carnet no encontrado en esta sede", 404)
        except ValidationError as e:
            return error_response(str(e), 400)
        except Exception as e:
            logger.exception("Error en check-in")
            return error_response("Error interno en check-in", 500)
        
        return Response({
            "data": VisitaSerializer(visita).data,
            "meta": {"message": "Check-in realizado exitosamente"}
        })
```

### 2.3 Check-out con Validación Estado Carnet
```python
# apps/visitors/views.py
class CheckOutView(APIView):
    """
    POST /api/sedes/{sede_id}/visitas/{id}/check-out/
    {
        "estado_carnet": "DEVUELTO|EXTRAVIADO|DAÑADO|RETENIDO",
        "observaciones": "Opcional"
    }
    """
    
    ESTADOS_CARNET_VALIDOS = ['DEVUELTO', 'EXTRAVIADO', 'DAÑADO', 'RETENIDO']
    
    def post(self, request, sede_id, visita_id):
        visita = get_object_or_404(Visita, id=visita_id, sede_id=sede_id)
        
        if visita.estado != 'EN_INSTALACIONES':
            return error_response(f"Visita no está en instalaciones (estado: {visita.get_estado_display()})", 409)
        
        if not visita.carnet:
            return error_response("Visita no tiene carnet asignado", 400)
        
        estado_carnet = request.data.get('estado_carnet')
        if estado_carnet not in self.ESTADOS_CARNET_VALIDOS:
            return error_response(f"estado_carnet inválido. Valores: {self.ESTADOS_CARNET_VALIDOS}", 400)
        
        observaciones = request.data.get('observaciones', '')
        
        with transaction.atomic():
            carnet = visita.carnet
            hora_salida = timezone.now()
            
            # Actualizar visita
            visita.estado = 'FINALIZADA'
            visita.hora_salida = hora_salida
            visita.hora_devolucion_carnet = hora_salida
            visita.cerrado_por = request.user
            visita.observaciones_seguridad = observaciones
            visita.save()
            
            # Actualizar carnet según estado
            if estado_carnet == 'DEVUELTO':
                carnet.estado = 'DISPONIBLE'
                carnet.save(update_fields=['estado', 'actualizado_en'])
                # Cancelar alerta programada si existe
                cancelar_alerta_carnet(visita)
            else:
                carnet.estado = {'EXTRAVIADO': 'EXTRAVIADO', 'DAÑADO': 'DAÑADO', 'RETENIDO': 'RETENIDO'}[estado_carnet]
                carnet.save(update_fields=['estado', 'actualizado_en'])
                
                # Crear incidente de seguridad
                Incidente.objects.create(
                    sede_id=sede_id,
                    visita=visita,
                    descripcion=f"Carnet {carnet.numero} reportado como {estado_carnet}. {observaciones}",
                    severidad='ALTA' if estado_carnet in ['EXTRAVIADO', 'RETENIDO'] else 'MEDIA',
                    reportado_por=request.user
                )
                
                # Marcar alertas pendientes como RESUELTA_MANUAL
                AlertaWhatsApp.objects.filter(visita=visita, estado='PROGRAMADA').update(
                    estado='RESUELTA_MANUAL', resuelta_en=hora_salida
                )
            
            # Liberar estacionamiento si existe
            if hasattr(visita, 'estacionamiento'):
                visita.estacionamiento.hora_liberacion = hora_salida
                visita.estacionamiento.estado = 'LIBERADO'
                visita.estacionamiento.save(update_fields=['hora_liberacion', 'estado'])
            
            # Auditoría
            log_audit(request.user, 'CHECK_OUT', 'Visita', str(visita.id),
                      datos_anteriores={'estado': 'EN_INSTALACIONES', 'carnet_estado': 'ASIGNADO'},
                      datos_nuevos={'estado': 'FINALIZADA', 'carnet_estado': estado_carnet})
        
        return Response({
            "data": VisitaSerializer(visita).data,
            "meta": {"message": "Check-out realizado exitosamente"}
        })
```

---

## 3. Rust Worker Alertas - Arquitectura Completa

### 3.1 Estructura de Proyecto Recomendada
```toml
# rust-alertas/Cargo.toml - DEPENDENCIAS COMPLETAS
[package]
name = "rust-alertas"
version = "2.0.0"
edition = "2021"

[dependencies]
tokio = { version = "1.38", features = ["full", "tracing"] }
redis = { version = "0.25", features = ["tokio-comp", "connection-manager", "scripts"] }
reqwest = { version = "0.12", features = ["json", "rustls-tls", "gzip"] }
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
chrono = { version = "0.4", features = ["serde"] }
chrono-tz = "0.9"
tracing = "0.1"
tracing-subscriber = { version = "0.3", features = ["env-filter", "json"] }
anyhow = "1.0"
thiserror = "1.0"
dotenvy = "0.15"
prometheus = "0.13"
prometheus-exporter = "0.4"
clap = { version = "4.5", features = ["derive"] }
uuid = { version = "1.8", features = ["serde", "v4"] }
```

### 3.2 Componentes Críticos (Resumen Implementación)

**`src/redis/queue.lua` - Lua Script Pop Atómico:**
```lua
-- KEYS[1] = alertas:{sede_id}:programadas (ZSET)
-- KEYS[2] = alertas:{sede_id}:en_proceso (SET)
-- ARGV[1] = max_score (timestamp now)
-- ARGV[2] = max_count (batch size)
-- Retorna array de alert_ids movidos

local alerts = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1], 'LIMIT', 0, ARGV[2])
if #alerts > 0 then
    redis.call('ZREM', KEYS[1], unpack(alerts))
    redis.call('SADD', KEYS[2], unpack(alerts))
end
return alerts
```

**`src/whatsapp/client.rs` - Cliente Meta API:**
```rust
pub struct WhatsAppClient {
    client: reqwest::Client,
    base_url: String,  // https://graph.facebook.com/v18.0
}

impl WhatsAppClient {
    pub async fn send_template(
        &self,
        phone_id: &str,
        access_token: &str,
        to: &str,
        template_name: &str,
        language_code: &str,
        components: Vec<serde_json::Value>,
    ) -> Result<String, WhatsAppError> {
        let url = format!("{}/{}/messages", self.base_url, phone_id);
        let body = serde_json::json!({
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": { "code": language_code },
                "components": components
            }
        });
        
        let resp = self.client
            .post(&url)
            .bearer_auth(access_token)
            .json(&body)
            .send()
            .await?;
        
        match resp.status() {
            StatusCode::OK => {
                let json: serde_json::Value = resp.json().await?;
                Ok(json["messages"][0]["id"].as_str().unwrap_or("").to_string())
            }
            StatusCode::TOO_MANY_REQUESTS | StatusCode::INTERNAL_SERVER_ERROR | StatusCode::BAD_GATEWAY | StatusCode::SERVICE_UNAVAILABLE | StatusCode::GATEWAY_TIMEOUT => {
                Err(WhatsAppError::Retryable(resp.status()))
            }
            _ => {
                let err_text = resp.text().await?;
                Err(WhatsAppError::Permanent(err_text))
            }
        }
    }
}
```

**`src/backoff.rs` - Backoff Exponencial:**
```rust
pub fn calcular_proximo_reintento(intento_actual: u32) -> Option<Duration> {
    match intento_actual {
        1 => Some(Duration::from_secs(5 * 60)),    // 5 min
        2 => Some(Duration::from_secs(15 * 60)),   // 15 min
        3 => Some(Duration::from_secs(60 * 60)),   // 60 min
        _ => None,  // Límite superado
    }
}

pub fn reagendar_alerta(redis: &mut RedisConnection, sede_id: &str, alerta_id: &str, intento: u32) -> Result<(), anyhow::Error> {
    if let Some(delay) = calcular_proximo_reintento(intento) {
        let nuevo_score = (Utc::now() + delay).timestamp();
        // ZADD alertas:{sede_id}:programadas nuevo_score alerta_id
        redis.zadd(format!("alertas:{}:programadas", sede_id), alerta_id, nuevo_score).await?;
        // SREM alertas:{sede_id}:en_proceso alerta_id
        redis.srem(format!("alertas:{}:en_proceso", sede_id), alerta_id).await?;
    } else {
        // Marcar FALLIDA definitiva + notificar admin
        marcial_alerta_fallida_definitiva(redis, sede_id, alerta_id).await?;
    }
    Ok(())
}
```

---

## 4. Testing Strategy - Implementación Obligatoria

### 4.1 Configuración pytest
```ini
# backend/pytest.ini
[pytest]
DJANGO_SETTINGS_MODULE = config.settings
python_files = tests.py test_*.py *_tests.py
python_classes = Test*
python_functions = test_*
addopts = 
    --strict-markers
    --strict-config
    -v
    --tb=short
    --cov=apps
    --cov-report=term-missing
    --cov-report=html:htmlcov
    --cov-fail-under=80
markers =
    unit: Unit tests rápidos
    integration: Tests de integración con BD
    rls: Tests de aislamiento multi-tenant (RLS)
    security: Tests de seguridad
    slow: Tests lentos (>5s)
```

### 4.2 Factories (factory_boy)
```python
# backend/tests/factories.py
import factory
from factory.django import DjangoModelFactory
from apps.tenants.models import Organizacion, Sede, Departamento, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita
from apps.badges.models import Carnet
import uuid

class OrganizacionFactory(DjangoModelFactory):
    class Meta:
        model = Organizacion
    nombre = factory.Sequence(lambda n: f"Organización {n}")
    rif = factory.LazyAttribute(lambda _: f"J-{uuid.uuid4().hex[:9].upper()}")

class SedeFactory(DjangoModelFactory):
    class Meta:
        model = Sede
    organizacion = factory.SubFactory(OrganizacionFactory)
    codigo = factory.Sequence(lambda n: f"SED{n:03d}")
    nombre = factory.Sequence(lambda n: f"Sede {n}")
    direccion = factory.Faker('street_address')
    ciudad = factory.Faker('city')
    estado = factory.Faker('state')

class UsuarioFactory(DjangoModelFactory):
    class Meta:
        model = Usuario
    organizacion = factory.SubFactory(OrganizacionFactory)
    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda o: f"{o.username}@example.com")
    nombre_completo = factory.Faker('name')
    rol_global = 'por_sede'
    password = factory.PostGenerationMethodCall('set_password', 'TestPass123!')

class UsuarioSedeFactory(DjangoModelFactory):
    class Meta:
        model = UsuarioSede
    usuario = factory.SubFactory(UsuarioFactory)
    sede = factory.SubFactory(SedeFactory)
    rol = 'recepcion'

class VisitanteFactory(DjangoModelFactory):
    class Meta:
        model = Visitante
    organizacion = factory.SubFactory(OrganizacionFactory)
    tipo_documento = 'V'
    dni = factory.Sequence(lambda n: f"V-{10000000+n}")
    nombre_completo = factory.Faker('name')
    telefono_e164 = factory.LazyAttribute(lambda _: f"+58412{uuid.uuid4().int % 10000000:07d}")

class VisitaFactory(DjangoModelFactory):
    class Meta:
        model = Visita
    sede = factory.SubFactory(SedeFactory)
    visitante = factory.SubFactory(VisitanteFactory)
    departamento = factory.SubFactory(DepartamentoFactory)
    anfitrion_nombre = factory.Faker('name')
    fecha_cita = factory.LazyAttribute(lambda _: timezone.now().date())
    estado = 'PRE_REGISTRADO'
    creado_por = factory.SubFactory(UsuarioFactory)

class CarnetFactory(DjangoModelFactory):
    class Meta:
        model = Carnet
    sede = factory.SubFactory(SedeFactory)
    numero = factory.Sequence(lambda n: f"{n:03d}")
    estado = 'DISPONIBLE'
```

### 4.3 Tests RLS Breach (Obligatorios)
```python
# backend/tests/security/test_rls_isolation.py
import pytest
from django.db import connection
from apps.visitors.models import Visita
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from tests.factories import SedeFactory, UsuarioFactory, UsuarioSedeFactory, VisitaFactory, CarnetFactory

@pytest.mark.rls
@pytest.mark.django_db
class TestRLSIsolation:
    """Tests que verifican aislamiento multi-tenant a nivel ORM y DB"""
    
    def setup_method(self):
        # Crear dos sedes
        self.sede_a = SedeFactory(codigo='SEA')
        self.sede_b = SedeFactory(codigo='SEB')
        
        # Usuario solo en sede A
        self.user = UsuarioFactory()
        UsuarioSedeFactory(usuario=self.user, sede=self.sede_a, rol='recepcion')
        
        # Datos en sede A
        self.visita_a = VisitaFactory(sede=self.sede_a)
        self.carnet_a = CarnetFactory(sede=self.sede_a)
        
        # Datos en sede B
        self.visita_b = VisitaFactory(sede=self.sede_b)
        self.carnet_b = CarnetFactory(sede=self.sede_b)
    
    def test_orm_manager_filtra_por_sede_activa(self):
        """SedeScopedManager debe filtrar automáticamente por sede en contexto"""
        from apps.core.managers import current_sede_var
        
        # Sin sede en contexto -> 0 resultados
        current_sede_var.set(None)
        assert Visita.objects.count() == 0
        assert Carnet.objects.count() == 0
        
        # Con sede A -> solo datos sede A
        current_sede_var.set(self.sede_a.id)
        assert Visita.objects.count() == 1
        assert Visita.objects.first().id == self.visita_a.id
        assert Carnet.objects.count() == 1
        assert Carnet.objects.first().id == self.carnet_a.id
        
        # Con sede B -> solo datos sede B
        current_sede_var.set(self.sede_b.id)
        assert Visita.objects.count() == 1
        assert Visita.objects.first().id == self.visita_b.id
    
    def test_rls_database_level_sin_contexto_retorna_cero(self):
        """Consulta SQL directa SIN SET LOCAL app.current_sede_id debe retornar 0 filas"""
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM visita;")
            count = cursor.fetchone()[0]
            assert count == 0, f"RLS falló: consulta sin contexto retornó {count} filas"
    
    def test_rls_database_level_con_contexto_filtra_correcto(self):
        """Consulta SQL CON SET LOCAL app.current_sede_id filtra por sede"""
        with connection.cursor() as cursor:
            # Contexto sede A
            cursor.execute("SET LOCAL app.current_sede_id = %s;", [str(self.sede_a.id)])
            cursor.execute("SELECT COUNT(*) FROM visita;")
            count_a = cursor.fetchone()[0]
            assert count_a == 1
            
            # Rollback para limpiar contexto
            connection.rollback()
            
            # Contexto sede B
            cursor.execute("SET LOCAL app.current_sede_id = %s;", [str(self.sede_b.id)])
            cursor.execute("SELECT COUNT(*) FROM visita;")
            count_b = cursor.fetchone()[0]
            assert count_b == 1
    
    def test_middleware_rechaza_sede_ajena_403(self, api_client):
        """Middleware debe rechazar X-Sede-Id de sede sin permisos"""
        api_client.force_authenticate(user=self.user)
        
        # Intentar acceder a datos sede B
        response = api_client.get(
            f'/api/sedes/{self.sede_b.id}/visitas/activas/',
            HTTP_X_SEDE_ID=str(self.sede_b.id)
        )
        assert response.status_code == 403
        assert response.json()['error']['code'] == 'FORBIDDEN_SEDE'
    
    def test_super_admin_bypass_rls(self, api_client):
        """super_admin puede acceder a cualquier sede con X-Sede-Id válido"""
        super_admin = UsuarioFactory(rol_global='super_admin')
        api_client.force_authenticate(user=super_admin)
        
        response = api_client.get(
            f'/api/sedes/{self.sede_b.id}/visitas/activas/',
            HTTP_X_SEDE_ID=str(self.sede_b.id)
        )
        assert response.status_code == 200
        # Debe registrar auditoría de acceso cross-sede
```

### 4.4 k6 Load Test Script
```javascript
// tests/load/checkin_flow.js
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

export const options = {
    stages: [
        { duration: '30s', target: 10 },  // Ramp up
        { duration: '1m', target: 30 },   // Sustained 30 VUs
        { duration: '30s', target: 0 },   // Ramp down
    ],
    thresholds: {
        'http_req_duration{type:checkin}': ['p(95)<1500'],  // p95 < 1.5s
        'http_req_failed{type:checkin}': ['rate<0.01'],     // <1% errors
        'checks{type:checkin}': ['rate>0.99'],
    },
};

const BASE_URL = __ENV.BASE_URL || 'https://localhost/api';
const TOKEN = __ENV.JWT_TOKEN;
const SEDE_ID = __ENV.SEDE_ID;

const checkinTrend = new Trend('checkin_duration');
const errorRate = new Rate('checkin_errors');

export default function () {
    const headers = {
        'Authorization': `Bearer ${TOKEN}`,
        'X-Sede-Id': SEDE_ID,
        'Content-Type': 'application/json',
    };
    
    // 1. Pre-registro
    const preregPayload = JSON.stringify({
        tipo_documento: 'V',
        dni: `V-${Math.floor(Math.random() * 90000000) + 10000000}`,
        nombre_completo: `Visitante Test ${__VU}-${__ITER}`,
        telefono_e164: `+58412${Math.floor(Math.random() * 9000000) + 1000000}`,
        departamento_id: __ENV.DEPARTAMENTO_ID,
        anfitrion_nombre: 'Test Anfitrión',
        fecha_cita: new Date().toISOString().split('T')[0],
        hora_cita_estimada: '10:00 AM',
        tipo_ingreso: 'PEATONAL',
        consentimiento: true,
    });
    
    const preregRes = http.post(`${BASE_URL}/sedes/${SEDE_ID}/visitas/pre-registro/`, preregPayload, { headers, tags: { type: 'preregistro' } });
    check(preregRes, { 'pre-registro 201': (r) => r.status === 201 });
    
    if (preregRes.status !== 201) {
        errorRate.add(1);
        return;
    }
    
    const visitaId = preregRes.json('data.id');
    const carnetId = __ENV.CARNET_ID;  // Pre-creado DISPONIBLE
    
    // 2. Check-in (multipart - k6 requiere workaround)
    // Usar endpoint alternativo JSON para test de carga o mock foto
    const checkinPayload = JSON.stringify({
        carnet_id: carnetId,
        tipo_ingreso: 'PEATONAL',
        foto_base64: 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==', // 1x1 transparent PNG
    });
    
    const checkinRes = http.post(`${BASE_URL}/sedes/${SEDE_ID}/visitas/${visitaId}/check-in/`, checkinPayload, { 
        headers: { ...headers, 'Content-Type': 'application/json' }, 
        tags: { type: 'checkin' } 
    });
    
    const checkinOk = check(checkinRes, { 
        'check-in 200': (r) => r.status === 200,
        'estado EN_INSTALACIONES': (r) => r.json('data.estado') === 'EN_INSTALACIONES',
    });
    
    checkinTrend.add(checkinRes.timings.duration);
    errorRate.add(!checkinOk);
    
    sleep(1);
}
```

---

## 5. Observabilidad y Operabilidad

### 5.1 Logging Estructurado JSON
```python
# backend/config/settings.py - LOGGING CONFIG
import json_logging

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': {
            '()': 'json_logging.JSONFormatter',
            'fmt': '%(asctime)s %(levelname)s %(name)s %(message)s',
        },
        'console': {
            'format': '[%(asctime)s] %(levelname)s %(name)s: %(message)s',
        },
    },
    'filters': {
        'request_id': {
            '()': 'apps.core.logging.RequestIdFilter',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'json' if not DEBUG else 'console',
            'filters': ['request_id'],
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        'apps': {'handlers': ['console'], 'level': 'DEBUG', 'propagate': False},
        'scgv.security': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
        'scgv.audit': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
    },
}

# Middleware para Request-ID
# apps/core/middleware.py - AÑADIR
class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        request_id = request.headers.get('X-Request-Id') or uuid.uuid4().hex
        request.request_id = request_id
        # Añadir a response headers
        response = self.get_response(request)
        response['X-Request-Id'] = request_id
        return response
```

### 5.2 Métricas Prometheus
```python
# backend/config/settings.py
INSTALLED_APPS += ['django_prometheus']

MIDDLEWARE = [
    'django_prometheus.middleware.PrometheusBeforeMiddleware',
    # ... middleware existente
    'django_prometheus.middleware.PrometheusAfterMiddleware',
]

# Métricas personalizadas
# apps/core/metrics.py
from prometheus_client import Counter, Histogram, Gauge

VISITAS_CHECKIN_TOTAL = Counter('scgv_visitas_checkin_total', 'Total check-ins', ['sede', 'status'])
VISITAS_CHECKIN_DURATION = Histogram('scgv_visitas_checkin_duration_seconds', 'Check-in duration', ['sede'])
CARNETS_DISPONIBLES = Gauge('scgv_carnets_disponibles', 'Carnets disponibles por sede', ['sede'])
ALERTAS_PROGRAMADAS = Gauge('scgv_alertas_programadas', 'Alertas en cola por sede', ['sede'])
```

### 5.3 Health Checks Completos
```python
# backend/config/health.py - NUEVO
from django.db import connection
from django.core.cache import cache
import redis

def health_check(request):
    checks = {
        'database': False,
        'redis': False,
        'storage': False,
    }
    
    # DB
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
        checks['database'] = True
    except Exception:
        pass
    
    # Redis
    try:
        cache.set('health_check', 'ok', 10)
        checks['redis'] = cache.get('health_check') == 'ok'
    except Exception:
        pass
    
    # Storage (volumen fotos)
    try:
        from django.core.files.storage import default_storage
        test_file = default_storage.save('health_test.txt', ContentFile('ok'))
        default_storage.delete(test_file)
        checks['storage'] = True
    except Exception:
        pass
    
    healthy = all(checks.values())
    status_code = 200 if healthy else 503
    
    return JsonResponse({
        'status': 'healthy' if healthy else 'unhealthy',
        'service': 'scgv-backend',
        'version': '2.0.0',
        'checks': checks,
        'timestamp': timezone.now().isoformat(),
    }, status=status_code)
```

---

## 6. CI/CD Pipeline - GitHub Actions

```yaml
# .github/workflows/ci.yml
name: CI/CD Pipeline

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  # 1. Linting y Type Checking
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with: { python-version: '3.12' }
      - name: Install dependencies
        run: |
          pip install -r backend/requirements.txt
          pip install bandit pip-audit pyright
      - name: Bandit SAST
        run: bandit -r backend/apps/ -ll -f json -o bandit-report.json || true
      - name: Pip Audit SCA
        run: pip-audit --format=json --output=pip-audit-report.json || true
      - name: Pyright Type Checking
        run: pyright backend/
      - name: Upload SAST/SCA Reports
        uses: actions/upload-artifact@v4
        with: { name: security-reports, path: *-report.json }

  # 2. Tests Backend
  test-backend:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16-alpine
        env: { POSTGRES_DB: test_db, POSTGRES_USER: test, POSTGRES_PASSWORD: test }
        ports: [5432:5432]
        options: >-
          --health-cmd "pg_isready -U test -d test_db"
          --health-interval 10s --health-timeout 5s --health-retries 5
      redis:
        image: redis:7.2-alpine
        ports: [6379:6379]
        options: --health-cmd "redis-cli ping" --health-interval 10s --health-timeout 5s --health-retries 5
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with: { python-version: '3.12' }
      - name: Install dependencies
        run: pip install -r backend/requirements.txt pytest pytest-django factory-boy coverage
      - name: Run Migrations
        run: cd backend && python manage.py migrate --noinput
      - name: Run Tests with Coverage
        run: |
          cd backend
          pytest --cov=apps --cov-fail-under=80 --cov-report=xml
          pytest tests/security/test_rls_isolation.py -v
      - name: Upload Coverage
        uses: codecov/codecov-action@v4

  # 3. Tests Rust
  test-rust:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Rust
        uses: dtolnay/rust-toolchain@stable
      - name: Cache Cargo
        uses: actions/cache@v4
        with: { path: ~/.cargo, key: ${{ runner.os }}-cargo-${{ hashFiles('**/Cargo.lock') }} }
      - name: Build Rust
        run: cd rust-alertas && cargo build --release
      - name: Clippy Lints
        run: cd rust-alertas && cargo clippy -- -D warnings
      - name: Cargo Audit
        run: cargo install cargo-audit && cd rust-alertas && cargo audit
      - name: Test Rust
        run: cd rust-alertas && cargo test

  # 4. Build Docker Images
  build:
    needs: [lint, test-backend, test-rust]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3
      - name: Login to GHCR
        uses: docker/login-action@v3
        with: { registry: ghcr.io, username: ${{ github.actor }}, password: ${{ secrets.GITHUB_TOKEN }} }
      - name: Build and Push Backend
        uses: docker/build-push-action@v5
        with:
          context: .
          file: docker/backend/Dockerfile
          push: true
          tags: ghcr.io/${{ github.repository }}/backend:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
      - name: Build and Push Rust Alertas
        uses: docker/build-push-action@v5
        with:
          context: .
          file: docker/rust-alertas/Dockerfile
          push: true
          tags: ghcr.io/${{ github.repository }}/rust-alertas:${{ github.sha }}
      - name: Build and Push Frontend
        uses: docker/build-push-action@v5
        with:
          context: .
          file: docker/frontend/Dockerfile
          push: true
          tags: ghcr.io/${{ github.repository }}/frontend:${{ github.sha }}

  # 5. Deploy Staging (manual approval)
  deploy-staging:
    needs: build
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - name: Deploy to Staging
        run: |
          # SSH to staging server + docker compose pull + up -d
          # Run smoke tests
          pass
```

---

## 7. Checklist de Robustez para Producción

| Categoría | Check | Implementado | Pendiente |
|-----------|-------|--------------|-----------|
| **Seguridad** | JWT RS256/Ed25519 | ❌ | 🔴 Crítico |
| **Seguridad** | Triggers Auditoría Inmutable | ❌ | 🔴 Crítico |
| **Seguridad** | Índice Único Parcial Carnet | ❌ | 🔴 Crítico |
| **Seguridad** | Sanitización Foto Completa | ❌ | 🔴 Crítico |
| **Seguridad** | Validación DNI/E.164 | ❌ | 🔴 Crítico |
| **Seguridad** | Rate Limiting DRF + Nginx | 🟡 Parcial | 🟡 Alto |
| **Seguridad** | Secrets en Vault/Manager | ❌ | 🔴 Crítico |
| **Funcionalidad** | Pre-registro API | ❌ | 🔴 Crítico |
| **Funcionalidad** | Check-in Transaccional | ❌ | 🔴 Crítico |
| **Funcionalidad** | Check-out + Estados Carnet | ❌ | 🔴 Crítico |
| **Funcionalidad** | Foto Upload/Download + AES | ❌ | 🔴 Crítico |
| **Funcionalidad** | CRUD Carnets/Estacionamiento | ❌ | 🟡 Alto |
| **Funcionalidad** | Alertas Rust Worker Completo | ❌ | 🔴 Crítico |
| **Funcionalidad** | Purga Fotos Automática | ❌ | 🟡 Alto |
| **Testing** | Unit Tests ≥80% | ❌ | 🔴 Crítico |
| **Testing** | RLS Breach Tests | ❌ | 🔴 Crítico |
| **Testing** | k6 Load Tests | ❌ | 🟡 Alto |
| **Testing** | CI/CD Pipeline | ❌ | 🔴 Crítico |
| **Observabilidad** | Logging JSON + Request-ID | ❌ | 🟡 Alto |
| **Observabilidad** | Prometheus Metrics | ❌ | 🟡 Alto |
| **Observabilidad** | Health Checks Completos | ❌ | 🟡 Alto |
| **White-Label** | OrganizacionConfig Model | ❌ | 🟢 Medio |
| **White-Label** | i18n Structure | ❌ | 🟢 Medio |
| **White-Label** | Plantillas WhatsApp/Org | ❌ | 🟢 Medio |
| **White-Label** | Onboarding API | ❌ | 🟢 Medio |

---

*Este documento es la guía técnica de implementación. Cada ítem pendiente debe convertirse en ticket/tarea con estimación y owner.*