"""
Audit logging helper for SCGV.
Provides a consistent function to log audit entries across all critical operations.

Features:
- Correlation ID tracking across requests
- Structured audit events for all sensitive operations
- Audit log integrity verification (hash chain)
- Automated alerting for suspicious patterns
"""
import hashlib
import json
import logging
import uuid
from typing import Optional, Any, Dict, List
from django.http import HttpRequest
from django.db import transaction, connection
from django.conf import settings
from apps.audit.models import Auditoria
from apps.tenants.models import Usuario
from apps.core.middleware import request_id_var

# Logger para alertas de seguridad
security_logger = logging.getLogger('scgv.security')
audit_logger = logging.getLogger('scgv.audit')

# ==============================================================================
# CONSTANTES DE ACCIONES DE AUDITORÍA ESTANDARIZADAS
# ==============================================================================

class AuditAction:
    """Acciones estandarizadas para auditoría."""
    # Autenticación
    LOGIN_SUCCESS = 'LOGIN_SUCCESS'
    LOGIN_FAILED = 'LOGIN_FAILED'
    LOGOUT = 'LOGOUT'
    TOKEN_REFRESH = 'TOKEN_REFRESH'
    PASSWORD_CHANGE = 'PASSWORD_CHANGE'
    PASSWORD_RESET_REQUEST = 'PASSWORD_RESET_REQUEST'
    PASSWORD_RESET_COMPLETE = 'PASSWORD_RESET_COMPLETE'
    
    # Gestión de usuarios
    USER_CREATE = 'USER_CREATE'
    USER_UPDATE = 'USER_UPDATE'
    USER_DELETE = 'USER_DELETE'
    USER_ROLE_CHANGE = 'USER_ROLE_CHANGE'
    USER_SEDE_ASSIGN = 'USER_SEDE_ASSIGN'
    USER_SEDE_REMOVE = 'USER_SEDE_REMOVE'
    
    # Visitantes
    VISITANTE_CREATE = 'VISITANTE_CREATE'
    VISITANTE_UPDATE = 'VISITANTE_UPDATE'
    VISITANTE_DELETE = 'VISITANTE_DELETE'
    VISITANTE_VIEW_SENSITIVE = 'VISITANTE_VIEW_SENSITIVE'  # Ver datos biométricos/PII
    
    # Visitas
    PRE_REGISTRO_CREATE = 'PRE_REGISTRO_CREATE'
    PRE_REGISTRO_UPDATE = 'PRE_REGISTRO_UPDATE'
    PRE_REGISTRO_CANCEL = 'PRE_REGISTRO_CANCEL'
    CHECK_IN = 'CHECK_IN'
    CHECK_OUT = 'CHECK_OUT'
    VISITA_ESTADO_CHANGE = 'VISITA_ESTADO_CHANGE'
    VISITA_EXTEND = 'VISITA_EXTEND'
    
    # Carnets
    CARNET_CREATE = 'CARNET_CREATE'
    CARNET_UPDATE = 'CARNET_UPDATE'
    CARNET_REVOKE = 'CARNET_REVOKE'
    CARNET_REPRINT = 'CARNET_REPRINT'
    CARNET_VERIFY = 'CARNET_VERIFY'
    
    # Fotos/Biométricos
    FOTO_UPLOAD = 'FOTO_UPLOAD'
    FOTO_VIEW = 'FOTO_VIEW'
    FOTO_DELETE = 'FOTO_DELETE'
    FOTO_DECRYPT = 'FOTO_DECRYPT'  # Acceso a foto descifrada
    
    # Alertas
    ALERTA_CREATE = 'ALERTA_CREATE'
    ALERTA_ACKNOWLEDGE = 'ALERTA_ACKNOWLEDGE'
    ALERTA_ESCALATE = 'ALERTA_ESCALATE'
    ALERTA_RESOLVE = 'ALERTA_RESOLVE'
    
    # Configuración
    SEDE_CREATE = 'SEDE_CREATE'
    SEDE_UPDATE = 'SEDE_UPDATE'
    CONFIG_CREATE = 'CONFIG_CREATE'
    CONFIG_UPDATE = 'CONFIG_UPDATE'
    CONFIG_DELETE = 'CONFIG_DELETE'
    CONFIG_CHANGE = 'CONFIG_CHANGE'
    BRANDING_UPDATE = 'BRANDING_UPDATE'
    
    # Usuario/Roles
    ROLE_ASSIGN = 'ROLE_ASSIGN'
    ROLE_UPDATE = 'ROLE_UPDATE'
    ROLE_REMOVE = 'ROLE_REMOVE'
    USER_CREATE = 'USER_CREATE'
    USER_UPDATE = 'USER_UPDATE'
    USER_DELETE = 'USER_DELETE'
    USER_ROLE_CHANGE = 'USER_ROLE_CHANGE'
    USER_SEDE_ASSIGN = 'USER_SEDE_ASSIGN'
    USER_SEDE_REMOVE = 'USER_SEDE_REMOVE'
    
    # Departamento
    DEPARTAMENTO_CREATE = 'DEPARTAMENTO_CREATE'
    DEPARTAMENTO_UPDATE = 'DEPARTAMENTO_UPDATE'
    DEPARTAMENTO_DELETE = 'DEPARTAMENTO_DELETE'
    
    # Auditoría/Sistema
    AUDIT_EXPORT = 'AUDIT_EXPORT'
    AUDIT_INTEGRITY_CHECK = 'AUDIT_INTEGRITY_CHECK'
    AUDIT_INTEGRITY_FAILED = 'AUDIT_INTEGRITY_FAILED'
    BACKUP_CREATE = 'BACKUP_CREATE'
    BACKUP_RESTORE = 'BACKUP_RESTORE'
    
    # Seguridad
    RATE_LIMIT_EXCEEDED = 'RATE_LIMIT_EXCEEDED'
    SQL_INJECTION_ATTEMPT = 'SQL_INJECTION_ATTEMPT'
    XSS_ATTEMPT = 'XSS_ATTEMPT'
    PATH_TRAVERSAL_ATTEMPT = 'PATH_TRAVERSAL_ATTEMPT'
    XXE_ATTEMPT = 'XXE_ATTEMPT'
    UNAUTHORIZED_ACCESS = 'UNAUTHORIZED_ACCESS'
    PERMISSION_DENIED = 'PERMISSION_DENIED'
    SUSPICIOUS_PATTERN = 'SUSPICIOUS_PATTERN'


class AuditEntity:
    """Entidades estandarizadas para auditoría."""
    USUARIO = 'Usuario'
    VISITANTE = 'Visitante'
    VISITA = 'Visita'
    CARNET = 'Carnet'
    SEDE = 'Sede'
    DEPARTAMENTO = 'Departamento'
    ORGANIZACION = 'Organizacion'
    FOTO = 'Foto'
    ALERTA = 'Alerta'
    INCIDENTE = 'Incidente'
    CONFIGURACION = 'Configuracion'
    AUDITORIA = 'Auditoria'
    SISTEMA = 'Sistema'


def get_client_ip(request: HttpRequest | None) -> str:
    """Obtiene la IP real del cliente."""
    if request is None:
        return '127.0.0.1'
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def get_correlation_id(request: HttpRequest) -> str:
    """
    Obtiene o genera correlation ID para trazabilidad distribuida.
    
    Prioridad:
    1. X-Correlation-Id header (para tracing distribuido)
    2. X-Request-Id header (request ID actual)
    3. Generar nuevo UUID
    """
    if request is None:
        return str(uuid.uuid4())
    correlation_id = request.headers.get('X-Correlation-Id')
    if correlation_id:
        return correlation_id
    
    # Usar request_id si está disponible
    request_id = getattr(request, 'request_id', None)
    if request_id:
        return request_id
    
    # Generar nuevo
    return str(uuid.uuid4())


def get_user_role(user: Usuario, sede_id: Optional[str]) -> str:
    """Obtiene el rol del usuario en la sede especificada."""
    if not user or not user.is_authenticated:
        return ''
    
    if user.rol_global == 'super_admin':
        return 'super_admin'
    
    if sede_id:
        usuario_sede = user.sedes_asignadas.filter(sede_id=sede_id).first()
        if usuario_sede:
            return usuario_sede.rol
    
    return user.rol_global


def _compute_integrity_hash(audit_record: Auditoria, previous_hash: str = '') -> str:
    """
    Calcula hash de integridad para el registro de auditoría.
    
    Hash chain: hash(actual) = SHA256(hash(anterior) + datos_actuales)
    Esto permite detectar modificaciones o eliminaciones de registros.
    """
    # Datos que componen el hash
    hash_data = {
        'id': str(audit_record.id),
        'timestamp': audit_record.timestamp.isoformat() if audit_record.timestamp else '',
        'sede_id': str(audit_record.sede_id) if audit_record.sede_id else '',
        'username': audit_record.username or '',
        'accion': audit_record.accion or '',
        'entidad': audit_record.entidad or '',
        'entidad_id': audit_record.entidad_id or '',
        'ip_origen': str(audit_record.ip_origen) if audit_record.ip_origen else '',
        'datos_anteriores': audit_record.datos_anteriores or {},
        'datos_nuevos': audit_record.datos_nuevos or {},
        'previous_hash': previous_hash,
    }
    
    # Serializar determinísticamente
    serialized = json.dumps(hash_data, sort_keys=True, separators=(',', ':'))
    
    # SHA256
    return hashlib.sha256(serialized.encode('utf-8')).hexdigest()


def _get_last_integrity_hash(sede_id: Optional[str]) -> str:
    """Obtiene el hash del último registro de auditoría para la cadena de integridad."""
    try:
        last_audit = Auditoria.objects.filter(sede_id=sede_id).order_by('-timestamp').first()
        if last_audit and hasattr(last_audit, 'integrity_hash') and last_audit.integrity_hash:
            return last_audit.integrity_hash
    except Exception:
        pass
    return ''


def _check_suspicious_patterns(request: HttpRequest, action: str, entidad: str, user: Optional[Usuario]) -> List[str]:
    """
    Detecta patrones sospechosos que requieren alerta.
    
    Returns:
        Lista de patrones detectados (vacía si ninguno)
    """
    patterns = []
    
    # 1. Múltiples fallos de login en poco tiempo
    if action == AuditAction.LOGIN_FAILED:
        recent_failures = Auditoria.objects.filter(
            accion=AuditAction.LOGIN_FAILED,
            ip_origen=get_client_ip(request),
            timestamp__gte=timezone.now() - timedelta(minutes=15)
        ).count()
        if recent_failures >= 5:
            patterns.append('BRUTE_FORCE_LOGIN')
    
    # 2. Acceso a datos sensibles fuera de horario
    if action in (AuditAction.VISITANTE_VIEW_SENSITIVE, AuditAction.FOTO_DECRYPT, AuditAction.FOTO_VIEW):
        from django.utils import timezone
        now = timezone.now()
        if now.hour < 6 or now.hour > 22:  # Fuera de horario 6AM-10PM
            patterns.append('OFF_HOURS_SENSITIVE_ACCESS')
    
    # 3. Usuario accediendo a sede no habitual
    if user and user.is_authenticated and hasattr(request, 'sede_id') and request.sede_id:
        habitual_sedes = set(user.sedes_asignadas.values_list('sede_id', flat=True))
        if str(request.sede_id) not in habitual_sedes:
            patterns.append('UNUSUAL_SEDE_ACCESS')
    
    # 4. Exportación masiva de auditoría
    if action == AuditAction.AUDIT_EXPORT:
        patterns.append('AUDIT_EXPORT_DETECTED')
    
    # 5. Cambios de configuración crítica
    if action in (AuditAction.CONFIG_CHANGE, AuditAction.USER_ROLE_CHANGE, AuditAction.SEDE_CREATE):
        patterns.append('CRITICAL_CONFIG_CHANGE')
    
    # 6. Múltiples alertas no resueltas
    if action == AuditAction.ALERTA_CREATE:
        from apps.alerts.models import Alerta
        pending = Alerta.objects.filter(resuelta=False).count()
        if pending > 50:
            patterns.append('HIGH_ALERT_BACKLOG')
    
    return patterns


def _trigger_security_alert(request: HttpRequest, action: str, patterns: List[str], user: Optional[Usuario]):
    """Dispara alerta de seguridad para patrones sospechosos."""
    if not patterns:
        return
    
    for pattern in patterns:
        security_logger.warning(
            f"PATRÓN SOSPECHOSO DETECTADO: {pattern}",
            extra={
                'correlation_id': get_correlation_id(request),
                'request_id': getattr(request, 'request_id', None),
                'pattern': pattern,
                'action': action,
                'user': user.username if user else 'anonymous',
                'ip': get_client_ip(request),
                'user_agent': request.META.get('HTTP_USER_AGENT', '') if request is not None else 'celery',
                'sede_id': getattr(request, 'sede_id', None),
            }
        )
        
        # Aquí se podría integrar con sistema de alertas (email, Slack, PagerDuty, etc.)
        # _send_alert_notification(pattern, request, user)


def log_audit(
    request: HttpRequest,
    action: str,
    entidad: str,
    entidad_id: Any,
    datos_anteriores: Optional[dict] = None,
    datos_nuevos: Optional[dict] = None,
    sede_id: Optional[str] = None,
    user: Optional[Usuario] = None,
    correlation_id: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> Auditoria:
    """
    Registra una entrada en la bitácora de auditoría forense con integridad.
    
    Args:
        request: HttpRequest object (para IP, user-agent, request_id)
        action: Acción ejecutada (usar AuditAction.*)
        entidad: Nombre de la entidad afectada (usar AuditEntity.*)
        entidad_id: ID de la entidad afectada
        datos_anteriores: Diccionario con los datos antes del cambio (opcional)
        datos_nuevos: Diccionario con los datos después del cambio (opcional)
        sede_id: ID de la sede (opcional, se extrae del request si no se proporciona)
        user: Usuario que ejecuta la acción (opcional, se extrae del request si no se proporciona)
        correlation_id: ID de correlación para tracing distribuido (opcional)
        metadata: Metadatos adicionales (opcional)
    
    Returns:
        Auditoria: El registro de auditoría creado
    """
    from django.utils import timezone
    
    # Resolver usuario
    if user is None and request is not None:
        user = request.user if request.user.is_authenticated else None

    username = user.username if user else ('system' if request is None else 'anonymous')
    
    # Resolver sede_id
    if sede_id is None:
        sede_id = getattr(request, 'sede_id', None)
    
    # Resolver rol
    rol = get_user_role(user, sede_id) if user else ''
    
    # Correlation ID
    if correlation_id is None:
        correlation_id = get_correlation_id(request)
    
    # Request ID
    request_id = getattr(request, 'request_id', None)
    
    # Calcular hash de integridad ANTES de crear (para incluirlo en el create)
    previous_hash = _get_last_integrity_hash(sede_id)
    
    # Crear registro de auditoría en transacción atómica con hash precalculado
    with transaction.atomic():
        # Calcular hash provisional para incluir en el create
        temp_audit = Auditoria(
            sede_id=sede_id,
            usuario=user,
            username=username,
            rol=rol,
            accion=action,
            entidad=entidad,
            entidad_id=str(entidad_id),
            ip_origen=get_client_ip(request) if request is not None else '127.0.0.1',
            user_agent=request.META.get('HTTP_USER_AGENT', '') if request is not None else 'celery',
            datos_anteriores=datos_anteriores,
            datos_nuevos=datos_nuevos,
            correlation_id=correlation_id,
            request_id=request_id,
            metadata=metadata or {},
        )
        # Calcular hash real
        integrity_hash = _compute_integrity_hash(temp_audit, _get_last_integrity_hash(sede_id))
        
        # Crear registro con hash ya calculado
        audit_record = Auditoria.objects.create(
            sede_id=sede_id,
            usuario=user,
            username=username,
            rol=rol,
            accion=action,
            entidad=entidad,
            entidad_id=str(entidad_id),
            ip_origen=get_client_ip(request) if request is not None else '127.0.0.1',
            user_agent=request.META.get('HTTP_USER_AGENT', '') if request is not None else 'celery',
            datos_anteriores=datos_anteriores,
            datos_nuevos=datos_nuevos,
            correlation_id=correlation_id,
            request_id=request_id,
            metadata=metadata or {},
            integrity_hash=integrity_hash,
        )
    
    # Log estructurado para SIEM/log aggregation
    audit_logger.info(
        f"AUDIT: {action} | {entidad} | {entidad_id} | {username}",
        extra={
            'audit_id': str(audit_record.id),
            'correlation_id': correlation_id,
            'request_id': request_id,
            'action': action,
            'entity': entidad,
            'entity_id': str(entidad_id),
            'username': username,
            'role': rol,
            'sede_id': str(sede_id) if sede_id else None,
            'ip': get_client_ip(request),
            'integrity_hash': integrity_hash,
            'previous_hash': previous_hash,
            'metadata': metadata or {},
        }
    )
    
    # Verificar patrones sospechosos y alertar
    suspicious_patterns = _check_suspicious_patterns(request, action, entidad, user)
    if suspicious_patterns:
        _trigger_security_alert(request, action, suspicious_patterns, user)
        
        # Log adicional para patrones sospechosos
        audit_logger.warning(
            f"SUSPICIOUS PATTERNS: {', '.join(suspicious_patterns)}",
            extra={
                'audit_id': str(audit_record.id),
                'correlation_id': correlation_id,
                'patterns': suspicious_patterns,
                'action': action,
                'entity': entidad,
                'username': username,
            }
        )
    
    return audit_record


def verify_audit_integrity(sede_id: Optional[str] = None, limit: int = 1000) -> Dict[str, Any]:
    """
    Verifica la integridad de la cadena de hashes de auditoría.
    
    Args:
        sede_id: Filtrar por sede (None = todas)
        limit: Máximo de registros a verificar (desde el más reciente)
    
    Returns:
        Dict con resultado: {'valid': bool, 'checked': int, 'errors': list, 'last_hash': str}
    """
    queryset = Auditoria.objects.all().order_by('-timestamp')
    if sede_id:
        queryset = queryset.filter(sede_id=sede_id)
    
    records = list(queryset[:limit])
    if not records:
        return {'valid': True, 'checked': 0, 'errors': [], 'last_hash': ''}
    
    # Verificar en orden cronológico (más antiguo primero)
    records.reverse()
    
    errors = []
    previous_hash = ''
    
    for record in records:
        if not hasattr(record, 'integrity_hash') or not record.integrity_hash:
            errors.append({
                'audit_id': str(record.id),
                'error': 'MISSING_INTEGRITY_HASH',
                'timestamp': record.timestamp.isoformat() if record.timestamp else None,
            })
            continue
        
        expected_hash = _compute_integrity_hash(record, previous_hash)
        if record.integrity_hash != expected_hash:
            errors.append({
                'audit_id': str(record.id),
                'error': 'HASH_MISMATCH',
                'expected': expected_hash,
                'actual': record.integrity_hash,
                'timestamp': record.timestamp.isoformat() if record.timestamp else None,
            })
        
        previous_hash = record.integrity_hash
    
    result = {
        'valid': len(errors) == 0,
        'checked': len(records),
        'errors': errors,
        'last_hash': previous_hash,
    }
    
    # Log resultado
    if result['valid']:
        audit_logger.info(
            f"Integridad de auditoría verificada: {len(records)} registros OK",
            extra={'sede_id': str(sede_id) if sede_id else 'all', 'last_hash': previous_hash}
        )
    else:
        audit_logger.error(
            f"FALLO DE INTEGRIDAD DE AUDITORÍA: {len(errors)} errores en {len(records)} registros",
            extra={'sede_id': str(sede_id) if sede_id else 'all', 'errors': errors}
        )
        # Alerta crítica
        security_logger.critical(
            "INTEGRIDAD DE AUDITORÍA COMPROMETIDA",
            extra={'errors': errors, 'sede_id': str(sede_id) if sede_id else 'all'}
        )
    
    return result


class AuditLogger:
    """
    Context manager for audit logging with automatic datos_anteriores capture.
    
    Usage:
        with AuditLogger(request, 'UPDATE', 'Visita', visita.id) as audit:
            visita.estado = 'EN_INSTALACIONES'
            visita.save()
            audit.set_nuevos({'estado': 'EN_INSTALACIONES'})
    """
    
    def __init__(
        self,
        request: HttpRequest,
        action: str,
        entidad: str,
        entidad_id: Any,
        datos_anteriores: Optional[dict] = None,
        sede_id: Optional[str] = None,
        user: Optional[Usuario] = None,
        correlation_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ):
        self.request = request
        self.action = action
        self.entidad = entidad
        self.entidad_id = entidad_id
        self.datos_anteriores = datos_anteriores
        self.datos_nuevos = None
        self.sede_id = sede_id
        self.user = user
        self.correlation_id = correlation_id
        self.metadata = metadata
        self._audit_record = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            # No exception, commit audit log
            self._audit_record = log_audit(
                request=self.request,
                action=self.action,
                entidad=self.entidad,
                entidad_id=self.entidad_id,
                datos_anteriores=self.datos_anteriores,
                datos_nuevos=self.datos_nuevos,
                sede_id=self.sede_id,
                user=self.user,
                correlation_id=self.correlation_id,
                metadata=self.metadata,
            )
        else:
            # Log failed attempt for sensitive operations
            if self.action in (
                AuditAction.LOGIN_SUCCESS, AuditAction.CHECK_IN, AuditAction.CHECK_OUT,
                AuditAction.FOTO_DECRYPT, AuditAction.USER_ROLE_CHANGE, AuditAction.CONFIG_CHANGE
            ):
                log_audit(
                    request=self.request,
                    action=f"{self.action}_FAILED",
                    entidad=self.entidad,
                    entidad_id=self.entidad_id,
                    datos_anteriores=self.datos_anteriores,
                    datos_nuevos={'error': str(exc_val)},
                    sede_id=self.sede_id,
                    user=self.user,
                    correlation_id=self.correlation_id,
                    metadata={'exception': str(exc_type.__name__), **(self.metadata or {})},
                )
        return False
    
    def set_nuevos(self, datos_nuevos: dict):
        """Set the new data for the audit record."""
        self.datos_nuevos = datos_nuevos
    
    def set_anteriores(self, datos_anteriores: dict):
        """Set the previous data for the audit record."""
        self.datos_anteriores = datos_anteriores
    
    def set_metadata(self, metadata: dict):
        """Set additional metadata."""
        if self.metadata is None:
            self.metadata = {}
        self.metadata.update(metadata)
    
    @property
    def audit_record(self) -> Optional[Auditoria]:
        """Get the created audit record (after __exit__)."""
        return self._audit_record


# Importar al final para evitar circular imports
from django.utils import timezone
from datetime import timedelta