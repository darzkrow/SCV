"""
Módulo Core: Modelos base, middleware de sede y utilidades de seguridad
"""

from apps.core.validators import (
    VenezuelanDNIValidator,
    E164PhoneValidator,
    venezuelan_dni_validator,
    e164_phone_validator,
    normalizar_dni_venezolano,
    normalizar_telefono_e164,
)

# Observability modules - use lazy imports to avoid circular dependencies during Django startup
__all__ = [
    'VenezuelanDNIValidator',
    'E164PhoneValidator',
    'venezuelan_dni_validator',
    'e164_phone_validator',
    'normalizar_dni_venezolano',
    'normalizar_telefono_e164',
    # Logging (lazy loaded)
    'JSONFormatter',
    'ConsoleFormatter',
    'RequestIdFilter',
    'get_request_id',
    'set_request_id',
    'clear_request_id',
    # Metrics (lazy loaded)
    'scgv_http_requests_total',
    'scgv_http_request_duration_seconds',
    'scgv_visitas_checkin_total',
    'scgv_visitas_checkin_duration_seconds',
    'scgv_carnets_disponibles',
    'scgv_alertas_programadas',
    'scgv_active_visitas',
    'record_http_request',
    'record_checkin',
    'update_carnets_disponibles',
    'update_alertas_programadas',
    'update_active_visitas',
    'get_carnets_disponibles_count',
    'get_active_visitas_count',
    'get_alertas_programadas_count',
    'refresh_all_gauges',
    # Audit (lazy loaded)
    'log_audit',
    'AuditLogger',
    'get_client_ip',
    'get_user_role',
]


def __getattr__(name):
    """Lazy load observability modules to avoid circular imports during Django startup."""
    if name in {
        'JSONFormatter', 'ConsoleFormatter', 'RequestIdFilter',
        'get_request_id', 'set_request_id', 'clear_request_id',
    }:
        from apps.core.logging import (
            JSONFormatter,
            ConsoleFormatter,
            RequestIdFilter,
            get_request_id,
            set_request_id,
            clear_request_id,
        )
        globals().update({
            'JSONFormatter': JSONFormatter,
            'ConsoleFormatter': ConsoleFormatter,
            'RequestIdFilter': RequestIdFilter,
            'get_request_id': get_request_id,
            'set_request_id': set_request_id,
            'clear_request_id': clear_request_id,
        })
        return globals()[name]
    
    if name in {
        'scgv_http_requests_total', 'scgv_http_request_duration_seconds',
        'scgv_visitas_checkin_total', 'scgv_visitas_checkin_duration_seconds',
        'scgv_carnets_disponibles', 'scgv_alertas_programadas', 'scgv_active_visitas',
        'record_http_request', 'record_checkin', 'update_carnets_disponibles',
        'update_alertas_programadas', 'update_active_visitas',
        'get_carnets_disponibles_count', 'get_active_visitas_count',
        'get_alertas_programadas_count', 'refresh_all_gauges',
    }:
        from apps.core.metrics import (
            scgv_http_requests_total,
            scgv_http_request_duration_seconds,
            scgv_visitas_checkin_total,
            scgv_visitas_checkin_duration_seconds,
            scgv_carnets_disponibles,
            scgv_alertas_programadas,
            scgv_active_visitas,
            record_http_request,
            record_checkin,
            update_carnets_disponibles,
            update_alertas_programadas,
            update_active_visitas,
            get_carnets_disponibles_count,
            get_active_visitas_count,
            get_alertas_programadas_count,
            refresh_all_gauges,
        )
        globals().update({
            'scgv_http_requests_total': scgv_http_requests_total,
            'scgv_http_request_duration_seconds': scgv_http_request_duration_seconds,
            'scgv_visitas_checkin_total': scgv_visitas_checkin_total,
            'scgv_visitas_checkin_duration_seconds': scgv_visitas_checkin_duration_seconds,
            'scgv_carnets_disponibles': scgv_carnets_disponibles,
            'scgv_alertas_programadas': scgv_alertas_programadas,
            'scgv_active_visitas': scgv_active_visitas,
            'record_http_request': record_http_request,
            'record_checkin': record_checkin,
            'update_carnets_disponibles': update_carnets_disponibles,
            'update_alertas_programadas': update_alertas_programadas,
            'update_active_visitas': update_active_visitas,
            'get_carnets_disponibles_count': get_carnets_disponibles_count,
            'get_active_visitas_count': get_active_visitas_count,
            'get_alertas_programadas_count': get_alertas_programadas_count,
            'refresh_all_gauges': refresh_all_gauges,
        })
        return globals()[name]
    
    if name in {
        'log_audit', 'AuditLogger', 'get_client_ip', 'get_user_role',
    }:
        from apps.core.audit import (
            log_audit,
            AuditLogger,
            get_client_ip,
            get_user_role,
        )
        globals().update({
            'log_audit': log_audit,
            'AuditLogger': AuditLogger,
            'get_client_ip': get_client_ip,
            'get_user_role': get_user_role,
        })
        return globals()[name]
    
    raise AttributeError(f"module 'apps.core' has no attribute '{name}'")