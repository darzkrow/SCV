"""
Structured JSON Logging for SCGV.
Provides JSON formatter with Request-ID and custom log filters.
"""
import json
import logging
import sys
import uuid
from datetime import datetime
from typing import Optional

from django.conf import settings


class RequestIdFilter(logging.Filter):
    """Filter that adds request_id to log records from the request context."""

    def filter(self, record: logging.LogRecord) -> bool:
        # Try to get request_id from thread-local storage or context
        request_id = getattr(record, 'request_id', None)
        if request_id is None:
            # Try to get from contextvar if available
            try:
                from apps.core.middleware import request_id_var
                request_id = request_id_var.get()
            except (ImportError, LookupError):
                request_id = '-'
        record.request_id = request_id or '-'
        return True


class JSONFormatter(logging.Formatter):
    """
    JSON log formatter with structured fields.
    
    Fields:
    - timestamp: ISO 8601 timestamp
    - level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    - logger: Logger name
    - message: Log message
    - request_id: Request correlation ID
    - user_id: Authenticated user ID (if available)
    - sede_id: Active sede ID (if available)
    - action: Action being performed (optional)
    - duration_ms: Request/operation duration in milliseconds (optional)
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hostname = self._get_hostname()

    def _get_hostname(self) -> str:
        import socket
        try:
            return socket.gethostname()
        except Exception:
            return 'unknown'

    def format(self, record: logging.LogRecord) -> str:
        # Base log data
        log_data = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'request_id': getattr(record, 'request_id', '-'),
            'hostname': self.hostname,
        }

        # Add optional fields if present
        optional_fields = [
            'user_id', 'sede_id', 'action', 'duration_ms',
            'method', 'path', 'status_code', 'ip',
        ]
        for field in optional_fields:
            value = getattr(record, field, None)
            if value is not None:
                log_data[field] = value

        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)

        # Add extra fields from record.__dict__ that are not standard
        standard_attrs = {
            'name', 'msg', 'args', 'created', 'filename', 'funcName',
            'levelname', 'levelno', 'lineno', 'module', 'msecs',
            'message', 'pathname', 'process', 'processName', 'relativeCreated',
            'thread', 'threadName', 'exc_info', 'exc_text', 'stack_info',
            'request_id', 'user_id', 'sede_id', 'action', 'duration_ms',
            'method', 'path', 'status_code', 'ip', 'hostname',
        }
        for key, value in record.__dict__.items():
            if key not in standard_attrs and not key.startswith('_'):
                # Skip non-serializable objects (like request objects)
                try:
                    json.dumps(value)
                    log_data[key] = value
                except (TypeError, ValueError):
                    # Store type name instead of the object
                    log_data[key] = f"<{type(value).__name__}>"

        return json.dumps(log_data, ensure_ascii=False)


class ConsoleFormatter(logging.Formatter):
    """Human-readable console formatter for development."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.json_formatter = JSONFormatter()

    def format(self, record: logging.LogRecord) -> str:
        # In development, use a more readable format
        if getattr(settings, 'DEBUG', False):
            request_id = getattr(record, 'request_id', '-')
            return (
                f"[{record.levelname}] {record.name} | "
                f"request_id={request_id} | "
                f"{record.getMessage()}"
            )
        return self.json_formatter.format(record)


def get_request_id() -> str:
    """Get current request ID from context variable."""
    try:
        from apps.core.middleware import request_id_var
        return request_id_var.get() or '-'
    except (ImportError, LookupError):
        return '-'


def set_request_id(request_id: str) -> None:
    """Set request ID in context variable."""
    try:
        from apps.core.middleware import request_id_var
        request_id_var.set(request_id)
    except (ImportError, LookupError):
        pass


def clear_request_id() -> None:
    """Clear request ID from context variable."""
    try:
        from apps.core.middleware import request_id_var
        request_id_var.set(None)
    except (ImportError, LookupError):
        pass