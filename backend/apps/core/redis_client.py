"""Centralised Redis client helper for the SCGV project.

Usage::
    from apps.core.redis_client import get_redis_client
    r = get_redis_client()
    r.set('key', 'value')
"""

from django.conf import settings
from django_redis import get_redis_connection

def get_redis_client():
    """Return a Redis connection instance using the Django ``redis`` cache configuration.

    The project configures a single Redis instance (used for cache and Celery broker).
    This helper abstracts the underlying library so other modules import a single
    function and avoid duplicated ``get_redis_connection`` calls.
    """
    # The default cache name is ``'default'`` – matches settings.CACHES configuration.
    return get_redis_connection("default")
