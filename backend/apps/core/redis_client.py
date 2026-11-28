"""
Centralized Redis client for SCGV.
Provides a single, reusable Redis connection with connection pooling.
Eliminates duplicated get_redis_client() functions across modules.
"""
import redis
from django.conf import settings
from functools import lru_cache
import logging

logger = logging.getLogger('scgv.core.redis')


@lru_cache(maxsize=1)
def get_redis_client() -> redis.Redis:
    """
    Returns a singleton Redis client with connection pooling.
    
    Uses Django settings REDIS_URL or constructs from individual components.
    Configured with sensible defaults for production use.
    
    Returns:
        redis.Redis: Configured Redis client instance
        
    Raises:
        RuntimeError: If Redis connection fails
    """
    try:
        redis_url = getattr(settings, 'REDIS_URL', None)
        
        if redis_url:
            # Parse URL if it contains password
            client = redis.from_url(
                redis_url,
                decode_responses=True,
                max_connections=50,
                retry_on_timeout=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                socket_keepalive=True,
                socket_keepalive_options={},
                health_check_interval=30,
            )
        else:
            # Fallback to individual components
            host = getattr(settings, 'REDIS_HOST', 'localhost')
            port = getattr(settings, 'REDIS_PORT', 6379)
            password = getattr(settings, 'REDIS_PASSWORD', None)
            db = getattr(settings, 'REDIS_DB', 0)
            
            client = redis.Redis(
                host=host,
                port=port,
                password=password,
                db=db,
                decode_responses=True,
                max_connections=50,
                retry_on_timeout=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                socket_keepalive=True,
                health_check_interval=30,
            )
        
        # Test connection
        client.ping()
        logger.info("Redis client initialized successfully")
        return client
        
    except redis.ConnectionError as e:
        logger.error(f"Failed to connect to Redis: {e}")
        raise RuntimeError(f"Redis connection failed: {e}") from e
    except Exception as e:
        logger.error(f"Unexpected error initializing Redis client: {e}")
        raise RuntimeError(f"Redis initialization failed: {e}") from e


def get_redis_client_for_testing() -> redis.Redis:
    """
    Returns a Redis client configured for testing.
    Uses a separate database (DB 15) to avoid polluting main data.
    """
    try:
        redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
        # Switch to DB 15 for testing
        if '/0' in redis_url:
            test_url = redis_url.replace('/0', '/15')
        elif redis_url.endswith('/'):
            test_url = redis_url + '15'
        else:
            test_url = redis_url + '/15'
            
        client = redis.from_url(
            test_url,
            decode_responses=True,
            max_connections=10,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        client.ping()
        return client
    except Exception as e:
        logger.warning(f"Could not create test Redis client: {e}")
        # Return a mock-like client that fails gracefully
        return None


# Convenience functions for common operations
def redis_zadd(key: str, mapping: dict, **kwargs):
    """Wrapper for ZADD with automatic client management."""
    client = get_redis_client()
    return client.zadd(key, mapping, **kwargs)


def redis_zrem(key: str, *values):
    """Wrapper for ZREM with automatic client management."""
    client = get_redis_client()
    return client.zrem(key, *values)


def redis_zrange(key: str, start: int, end: int, **kwargs):
    """Wrapper for ZRANGE with automatic client management."""
    client = get_redis_client()
    return client.zrange(key, start, end, **kwargs)


def redis_zcard(key: str):
    """Wrapper for ZCARD with automatic client management."""
    client = get_redis_client()
    return client.zcard(key)


def redis_set(key: str, value, ex=None, **kwargs):
    """Wrapper for SET with automatic client management."""
    client = get_redis_client()
    return client.set(key, value, ex=ex, **kwargs)


def redis_get(key: str):
    """Wrapper for GET with automatic client management."""
    client = get_redis_client()
    return client.get(key)


def redis_delete(*keys):
    """Wrapper for DELETE with automatic client management."""
    client = get_redis_client()
    return client.delete(*keys)


def redis_incr(key: str, amount=1):
    """Wrapper for INCR with automatic client management."""
    client = get_redis_client()
    return client.incr(key, amount)


def redis_expire(key: str, seconds: int):
    """Wrapper for EXPIRE with automatic client management."""
    client = get_redis_client()
    return client.expire(key, seconds)


def redis_keys(pattern: str):
    """Wrapper for KEYS with automatic client management. Use with caution in production."""
    client = get_redis_client()
    return client.keys(pattern)


def redis_scan_iter(match: str = None, count: int = 100):
    """Wrapper for SCAN_ITER with automatic client management. Preferred over KEYS."""
    client = get_redis_client()
    return client.scan_iter(match=match, count=count)