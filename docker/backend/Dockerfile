# ==============================================================================
# Dockerfile para Backend Django (SCGV)
# Multi-stage build con usuario no-root y Python 3.12
# ==============================================================================

# --- Etapa 1: Builder de dependencias ---
FROM python:3.12-slim as builder

WORKDIR /install

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /install/requirements.txt
RUN pip install --no-cache-dir --prefix=/install/package -r /install/requirements.txt \
    && pip install --no-cache-dir --prefix=/install/package gunicorn

# --- Etapa 2: Entorno de Desarrollo (Hot-Reload) ---
FROM python:3.12-slim as development

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /install/package /usr/local
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# --- Etapa 3: Producción Segura (Distroless / Minimal) ---
FROM python:3.12-slim as production

WORKDIR /app

# Instalar solo librerías compartidas de runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copiar paquetes compilados
COPY --from=builder /install/package /usr/local

# Crear usuario y grupo no-root
RUN groupadd -g 10001 django && \
    useradd -u 10001 -g django -s /bin/false -m django

# Crear directorios para estáticos y fotos con permisos
RUN mkdir -p /app/staticfiles /app/media/fotos && \
    chown -R django:django /app

# Copiar código fuente y entrypoint
COPY --chown=django:django ./backend /app
COPY --chown=django:django ./docker/backend/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

USER django

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/usr/local/bin:$PATH"

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "2", "--timeout", "60", "config.wsgi:application"]
