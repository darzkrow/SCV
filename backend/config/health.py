"""
Enhanced Health Checks for SCGV.
Provides detailed health checks for database, Redis, storage, and optional Rust worker.
"""
import time
import redis
import requests
import tempfile
import os
from django.db import connection
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import JsonResponse
import logging

logger = logging.getLogger('scgv.health')


def check_database() -> dict:
    """
    Check database connectivity and connection pool status.
    Returns dict with status, timing, and details.
    """
    start = time.perf_counter()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
        
        # Get connection pool info (PostgreSQL specific)
        pool_info = {}
        if connection.vendor == 'postgresql':
            try:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT 
                            count(*) as total_connections,
                            count(*) FILTER (WHERE state = 'active') as active_connections,
                            count(*) FILTER (WHERE state = 'idle') as idle_connections
                        FROM pg_stat_activity 
                        WHERE datname = current_database();
                    """)
                    row = cursor.fetchone()
                    if row:
                        pool_info = {
                            'total_connections': row[0],
                            'active_connections': row[1],
                            'idle_connections': row[2],
                        }
            except Exception:
                pool_info = {'error': 'Could not fetch pool stats'}
        
        duration_ms = (time.perf_counter() - start) * 1000
        return {
            'status': 'healthy',
            'duration_ms': round(duration_ms, 2),
            'details': {
                'vendor': connection.vendor,
                'pool': pool_info,
            }
        }
    except Exception as e:
        duration_ms = (time.perf_counter() - start) * 1000
        logger.error(f"Database health check failed: {e}")
        return {
            'status': 'unhealthy',
            'duration_ms': round(duration_ms, 2),
            'error': str(e),
        }


def check_redis() -> dict:
    """
    Check Redis connectivity with ping and set/get test.
    Returns dict with status, timing, and details.
    """
    start = time.perf_counter()
    try:

        redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
        r = redis.from_url(redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)
        
        # Ping test
        ping_result = r.ping()
        
        # Set/Get test
        test_key = 'health_check_test'
        test_value = 'ok'
        r.set(test_key, test_value, ex=10)
        get_result = r.get(test_key)
        r.delete(test_key)
        
        duration_ms = (time.perf_counter() - start) * 1000
        
        if ping_result and get_result == test_value:
            return {
                'status': 'healthy',
                'duration_ms': round(duration_ms, 2),
                'details': {
                    'ping': ping_result,
                    'set_get_test': 'passed',
                }
            }
        else:
            return {
                'status': 'degraded',
                'duration_ms': round(duration_ms, 2),
                'details': {
                    'ping': ping_result,
                    'set_get_test': 'failed',
                },
                'error': 'Redis ping or set/get test failed'
            }
    except Exception as e:
        duration_ms = (time.perf_counter() - start) * 1000
        logger.error(f"Redis health check failed: {e}")
        return {
            'status': 'unhealthy',
            'duration_ms': round(duration_ms, 2),
            'error': str(e),
        }


def check_storage() -> dict:
    """
    Check storage (media/filesystem) with write/read/delete test.
    Returns dict with status, timing, and details.
    """
    start = time.perf_counter()
    test_filename = 'health_check_test.txt'
    test_content = 'SCGV health check test'
    
    try:
        # Write test
        path = default_storage.save(test_filename, ContentFile(test_content.encode('utf-8')))
        
        # Read test
        read_content = default_storage.open(path).read()
        if isinstance(read_content, bytes):
            read_content = read_content.decode('utf-8')
        
        # Delete test
        default_storage.delete(path)
        
        duration_ms = (time.perf_counter() - start) * 1000
        
        if read_content == test_content:
            return {
                'status': 'healthy',
                'duration_ms': round(duration_ms, 2),
                'details': {
                    'write_read_delete': 'passed',
                    'storage_backend': default_storage.__class__.__name__,
                }
            }
        else:
            return {
                'status': 'degraded',
                'duration_ms': round(duration_ms, 2),
                'details': {
                    'write_read_delete': 'content_mismatch',
                },
                'error': 'Storage content mismatch after read'
            }
    except Exception as e:
        duration_ms = (time.perf_counter() - start) * 1000
        logger.error(f"Storage health check failed: {e}")
        return {
            'status': 'unhealthy',
            'duration_ms': round(duration_ms, 2),
            'error': str(e),
        }


def check_rust_worker() -> dict:
    """
    Check Rust worker HTTP health endpoint (optional).
    Returns dict with status, timing, and details.
    """
    start = time.perf_counter()
    worker_url = getattr(settings, 'RUST_WORKER_HEALTH_URL', None)
    
    if not worker_url:
        return {
            'status': 'skipped',
            'duration_ms': 0,
            'details': {
                'reason': 'RUST_WORKER_HEALTH_URL not configured'
            }
        }
    
    try:
        response = requests.get(worker_url, timeout=3)
        duration_ms = (time.perf_counter() - start) * 1000
        
        if response.status_code == 200:
            return {
                'status': 'healthy',
                'duration_ms': round(duration_ms, 2),
                'details': {
                    'worker_url': worker_url,
                    'response': response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text[:200],
                }
            }
        else:
            return {
                'status': 'unhealthy',
                'duration_ms': round(duration_ms, 2),
                'details': {
                    'worker_url': worker_url,
                    'status_code': response.status_code,
                },
                'error': f'Worker returned status {response.status_code}'
            }
    except requests.exceptions.Timeout:
        duration_ms = (time.perf_counter() - start) * 1000
        return {
            'status': 'unhealthy',
            'duration_ms': round(duration_ms, 2),
            'error': 'Worker health check timeout',
        }
    except Exception as e:
        duration_ms = (time.perf_counter() - start) * 1000
        logger.error(f"Rust worker health check failed: {e}")
        return {
            'status': 'unhealthy',
            'duration_ms': round(duration_ms, 2),
            'error': str(e),
        }


def comprehensive_health_check(request) -> JsonResponse:
    """
    Comprehensive health check endpoint.
    Runs all checks and returns detailed JSON response.
    """
    start_total = time.perf_counter()
    
    # Run all checks
    checks = {
        'database': check_database(),
        'redis': check_redis(),
        'storage': check_storage(),
        'rust_worker': check_rust_worker(),
    }
    
    # Determine overall status (ignore optional skipped checks)
    active_statuses = [check['status'] for check in checks.values() if check['status'] != 'skipped']
    
    if all(s == 'healthy' for s in active_statuses):
        overall_status = 'healthy'
    elif any(s == 'unhealthy' for s in active_statuses):
        overall_status = 'unhealthy'
    else:
        overall_status = 'degraded'
    
    total_duration_ms = (time.perf_counter() - start_total) * 1000
    
    response_data = {
        'status': overall_status,
        'service': 'scgv-backend',
        'version': '2.0.0',
        'timezone': 'America/Caracas',
        'locale': 'es-ve',
        'timestamp': time.time(),
        'duration_ms': round(total_duration_ms, 2),
        'checks': checks,
    }
    
    status_code = 200 if overall_status == 'healthy' else 503
    
    return JsonResponse(response_data, status=status_code)


def simple_health_check(request) -> JsonResponse:
    """
    Simple health check for load balancers (just DB ping).
    """
    db_check = check_database()
    status_code = 200 if db_check['status'] == 'healthy' else 503
    return JsonResponse({
        'status': db_check['status'],
        'service': 'scgv-backend',
        'database': db_check['status'],
    }, status=status_code)