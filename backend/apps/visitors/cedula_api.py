"""
Cliente de la API Cedula.com.ve con caché local en SQLite y límite por hora.

Orden de resolución (ver SeedNacionalLookupView):
    Redis -> SeedNacionalPadron -> directorio de visitantes -> ESTE módulo
    (SQLite local -> API remota solo si hay cupo horario).

- La base SQLite es un archivo independiente de PostgreSQL (settings.CEDULA_CACHE_DB_PATH).
- El token nunca se registra en logs.
- El plan permite N consultas por hora (settings.CEDULA_API_HOURLY_LIMIT, 70 por defecto).
  Solo las consultas reales a la API consumen cupo; los aciertos de caché no.
"""
import logging
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger('scgv.cedula_api')

# Resultados de lookup_cedula()
FOUND = 'FOUND'
NOT_FOUND = 'NOT_FOUND'
RATE_LIMITED = 'RATE_LIMITED'
UNAVAILABLE = 'UNAVAILABLE'   # sin credenciales, error de red/API
INVALID = 'INVALID'

NEGATIVE_TTL_DAYS = 7  # no reconsultar cédulas inexistentes durante una semana

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cedula_cache (
    nacionalidad    TEXT NOT NULL,
    cedula          TEXT NOT NULL,
    encontrado      INTEGER NOT NULL DEFAULT 1,
    primer_nombre   TEXT NOT NULL DEFAULT '',
    segundo_nombre  TEXT NOT NULL DEFAULT '',
    primer_apellido TEXT NOT NULL DEFAULT '',
    segundo_apellido TEXT NOT NULL DEFAULT '',
    rif             TEXT NOT NULL DEFAULT '',
    consultado_en   TEXT NOT NULL,
    PRIMARY KEY (nacionalidad, cedula)
);
"""


def parse_cedula(raw: str):
    """'V-12345678' / '12345678' / 'E12345678' -> ('V', '12345678') o None."""
    clean = (raw or '').strip().upper().replace(' ', '')
    m = re.match(r'^([VE])?-?(\d{4,10})$', clean)
    if not m:
        return None
    return (m.group(1) or 'V', str(int(m.group(2))))


def _connect():
    conn = sqlite3.connect(settings.CEDULA_CACHE_DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute(_SCHEMA)
    return conn


def _row_to_data(row, nac, ced):
    nombres = ' '.join(p for p in (row['primer_nombre'], row['segundo_nombre']) if p)
    apellidos = ' '.join(p for p in (row['primer_apellido'], row['segundo_apellido']) if p)
    return {
        'cedula': f'{nac}-{ced}',
        'tipo_doc': nac,
        'nombres': nombres,
        'apellidos': apellidos,
        'nombre_completo': f'{nombres} {apellidos}'.strip(),
    }


def get_from_sqlite(nac: str, ced: str):
    """Devuelve (estado, data|None). estado: FOUND, NOT_FOUND (negativo vigente) o None si no hay caché útil."""
    with closing(_connect()) as conn:
        row = conn.execute(
            'SELECT * FROM cedula_cache WHERE nacionalidad=? AND cedula=?', (nac, ced)
        ).fetchone()
    if not row:
        return None, None
    if row['encontrado']:
        return FOUND, _row_to_data(row, nac, ced)
    consultado = datetime.fromisoformat(row['consultado_en'])
    if timezone.now() - consultado < timedelta(days=NEGATIVE_TTL_DAYS):
        return NOT_FOUND, None
    return None, None  # negativo vencido: se puede reintentar


def _save_to_sqlite(nac: str, ced: str, data: dict | None):
    d = data or {}
    with closing(_connect()) as conn:
        conn.execute(
            """INSERT OR REPLACE INTO cedula_cache
               (nacionalidad, cedula, encontrado, primer_nombre, segundo_nombre,
                primer_apellido, segundo_apellido, rif, consultado_en)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                nac, ced, 1 if data else 0,
                (d.get('primer_nombre') or '').strip(),
                (d.get('segundo_nombre') or '').strip(),
                (d.get('primer_apellido') or '').strip(),
                (d.get('segundo_apellido') or '').strip(),
                (d.get('rif') or '').strip(),
                timezone.now().isoformat(),
            ),
        )
        conn.commit()


def count_cached() -> int:
    with closing(_connect()) as conn:
        return conn.execute('SELECT COUNT(*) FROM cedula_cache WHERE encontrado=1').fetchone()[0]


# ── Límite por hora ───────────────────────────────────────────────────────────

def _hour_key() -> str:
    return f"cedula_api:hora:{timezone.now().strftime('%Y%m%d%H')}"


def consumed_this_hour() -> int:
    return cache.get(_hour_key(), 0)


def _reserve_slot() -> bool:
    """Reserva atómicamente un cupo de la hora en curso. False si ya se alcanzó el límite."""
    limit = settings.CEDULA_API_HOURLY_LIMIT
    key = _hour_key()
    cache.add(key, 0, timeout=3700)
    try:
        used = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=3700)
        used = 1
    if used is None:  # Redis caído (IGNORE_EXCEPTIONS): se protege el cupo y no se consulta
        return False
    return used <= limit


# ── Consulta principal ────────────────────────────────────────────────────────

def lookup_cedula(raw_cedula: str):
    """
    Resuelve una cédula usando SQLite local y, si falta, la API remota.
    Retorna (estado, data|None, fuente).
    """
    parsed = parse_cedula(raw_cedula)
    if not parsed:
        return INVALID, None, ''
    nac, ced = parsed

    estado, data = get_from_sqlite(nac, ced)
    if estado == FOUND:
        return FOUND, data, 'cedula_sqlite'
    if estado == NOT_FOUND:
        return NOT_FOUND, None, 'cedula_sqlite'

    if not (settings.CEDULA_API_APP_ID and settings.CEDULA_API_TOKEN):
        return UNAVAILABLE, None, ''

    if not _reserve_slot():
        logger.warning('Límite horario de API de cédulas alcanzado (%s/h)', settings.CEDULA_API_HOURLY_LIMIT)
        return RATE_LIMITED, None, ''

    try:
        resp = requests.get(
            settings.CEDULA_API_URL,
            params={
                'app_id': settings.CEDULA_API_APP_ID,
                'token': settings.CEDULA_API_TOKEN,
                'nacionalidad': nac,
                'cedula': ced,
            },
            timeout=settings.CEDULA_API_TIMEOUT,
        )
        payload = resp.json()
    except (requests.RequestException, ValueError) as exc:
        # No se loguea la URL (contiene el token)
        logger.error('Fallo consultando API de cédulas: %s', type(exc).__name__)
        return UNAVAILABLE, None, ''

    error_str = payload.get('error_str')
    api_data = payload.get('data')

    if not payload.get('error') and api_data:
        _save_to_sqlite(nac, ced, api_data)
        _, data = get_from_sqlite(nac, ced)
        return FOUND, data, 'cedula_api'

    if error_str == 'RECORD_NOT_FOUND':
        _save_to_sqlite(nac, ced, None)
        return NOT_FOUND, None, 'cedula_api'

    if error_str == 'MAX_NUM_REQUEST':
        # El proveedor dice que se agotó el cupo: bloquea el resto de la hora.
        cache.set(_hour_key(), settings.CEDULA_API_HOURLY_LIMIT + 1, timeout=3700)
        return RATE_LIMITED, None, ''

    logger.error('API de cédulas respondió error_str=%s', error_str)
    return UNAVAILABLE, None, ''
