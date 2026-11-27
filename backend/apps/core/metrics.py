"""
Prometheus Metrics for SCGV.
Defines custom metrics for HTTP requests, check-ins, carnets, alerts, and active visits.
"""
from prometheus_client import Counter, Histogram, Gauge

# HTTP Request Metrics
scgv_http_requests_total = Counter(
    'scgv_http_requests_total',
    'Total number of HTTP requests',
    ['method', 'endpoint', 'status']
)

scgv_http_request_duration_seconds = Histogram(
    'scgv_http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
)

# Visitas Check-in Metrics
scgv_visitas_checkin_total = Counter(
    'scgv_visitas_checkin_total',
    'Total number of visit check-ins',
    ['sede', 'status']  # status: success, conflict, error, invalid_state
)

scgv_visitas_checkin_duration_seconds = Histogram(
    'scgv_visitas_checkin_duration_seconds',
    'Visit check-in duration in seconds',
    ['sede'],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0)
)

# Carnet Metrics
scgv_carnets_disponibles = Gauge(
    'scgv_carnets_disponibles',
    'Number of available carnets (badges) per sede',
    ['sede']
)

# Alertas Metrics
scgv_alertas_programadas = Gauge(
    'scgv_alertas_programadas',
    'Number of scheduled alerts in Redis ZSET per sede',
    ['sede']
)

# Active Visits Metrics
scgv_active_visitas = Gauge(
    'scgv_active_visitas',
    'Number of active visits (EN_INSTALACIONES) per sede',
    ['sede']
)


# Helper functions for updating metrics

def record_http_request(method: str, endpoint: str, status: int, duration: float):
    """Record HTTP request metrics."""
    scgv_http_requests_total.labels(
        method=method,
        endpoint=endpoint,
        status=str(status)
    ).inc()
    scgv_http_request_duration_seconds.labels(
        method=method,
        endpoint=endpoint
    ).observe(duration)


def record_checkin(sede: str, status: str, duration: float):
    """Record check-in metrics."""
    scgv_visitas_checkin_total.labels(sede=sede, status=status).inc()
    scgv_visitas_checkin_duration_seconds.labels(sede=sede).observe(duration)


def update_carnets_disponibles(sede: str, count: int):
    """Update available carnets gauge."""
    scgv_carnets_disponibles.labels(sede=sede).set(count)


def update_alertas_programadas(sede: str, count: int):
    """Update scheduled alerts gauge."""
    scgv_alertas_programadas.labels(sede=sede).set(count)


def update_active_visitas(sede: str, count: int):
    """Update active visits gauge."""
    scgv_active_visitas.labels(sede=sede).set(count)


def get_carnets_disponibles_count(sede_id: str) -> int:
    """Get count of available carnets for a sede."""
    from apps.badges.models import Carnet
    return Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).count()


def get_active_visitas_count(sede_id: str) -> int:
    """Get count of active visits for a sede."""
    from apps.visitors.models import Visita
    return Visita.objects.filter(sede_id=sede_id, estado='EN_INSTALACIONES').count()


def get_alertas_programadas_count(sede_id: str) -> int:
    """Get count of scheduled alerts for a sede from Redis."""
    try:
        import redis
        from django.conf import settings
        redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
        r = redis.from_url(redis_url, decode_responses=True)
        key = f"alertas:carnets:{sede_id}"
        return r.zcard(key)
    except Exception:
        return 0


def refresh_all_gauges():
    """Refresh all gauge metrics from database/Redis. Call periodically."""
    from apps.tenants.models import Sede
    for sede in Sede.objects.filter(activo=True).only('id'):
        sede_id = str(sede.id)
        update_carnets_disponibles(sede_id, get_carnets_disponibles_count(sede_id))
        update_active_visitas(sede_id, get_active_visitas_count(sede_id))
        update_alertas_programadas(sede_id, get_alertas_programadas_count(sede_id))