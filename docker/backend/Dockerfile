# ==============================================================================
# Dockerfile para Backend Django (SCGV)
# Multi-stage build con usuario no-root, Python 3.12 y hardening de seguridad
# ==============================================================================

# --- Etapa 1: Builder de dependencias ---
FROM python:3.12-slim AS builder

WORKDIR /install

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libmagic1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /install/requirements.txt
RUN pip install --no-cache-dir --prefix=/install/package -r /install/requirements.txt \
    && pip install --no-cache-dir --prefix=/install/package gunicorn

# --- Etapa 2: Entorno de Desarrollo (Hot-Reload) ---
FROM python:3.12-slim AS development

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libmagic1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /install/package /usr/local
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# --- Etapa 3: Producción Segura (Hardened) ---
FROM python:3.12-slim AS production

WORKDIR /app

# Instalar solo librerías compartidas de runtime + herramientas de seguridad
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libmagic1 \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Copiar paquetes compilados
COPY --from=builder /install/package /usr/local

# Crear usuario y grupo no-root con UID/GID fijos
RUN groupadd -g 10001 django && \
    useradd -u 10001 -g django -s /sbin/nologin -M django

# Crear directorios necesarios con permisos mínimos
RUN mkdir -p /app/staticfiles /app/media/fotos /app/logs /app/data && \
    chown -R django:django /app/staticfiles /app/media/fotos /app/logs /app/data && \
    chmod 750 /app/staticfiles /app/media/fotos /app/logs /app/data

# Copiar código fuente y entrypoint (solo lo necesario)
COPY --chown=django:django ./backend /app
COPY --chown=django:django ./docker/backend/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Eliminar archivos innecesarios y sensibles
RUN find /app -name "*.pyc" -delete && \
    find /app -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true && \
    rm -rf /app/tests /app/*.md /app/.git* /app/.env* /app/docker /app/docs 2>/dev/null || true

# Cambiar a usuario no-root
USER 10001:10001

# Configuración de seguridad en runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/usr/local/bin:$PATH" \
    # Seguridad Python
    PYTHONHASHSEED=random \
    # Gunicorn security
    GUNICORN_LIMIT_REQUEST_FIELDS=100 \
    GUNICORN_LIMIT_REQUEST_FIELD_SIZE=8190 \
    GUNICORN_LIMIT_REQUEST_LINE=4094

EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:8000/api/health/ || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "2", "--timeout", "60", "--limit-request-fields", "100", "--limit-request-field-size", "8190", "--limit-request-line", "4094", "config.wsgi:application"]
