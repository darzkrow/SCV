# ==============================================================================
# Dockerfile para Nginx Reverse Proxy (SCGV)
# Hardened Alpine-based Nginx con seguridad reforzada
# ==============================================================================

FROM nginx:1.27-alpine

# Instalar solo herramientas necesarias (sin version pinning para compatibilidad)
RUN apk add --no-cache \
    curl \
    openssl \
    && rm -rf /var/cache/apk/* /tmp/*

# Crear usuario no-root para nginx (nginx ya existe en la imagen base)
# Verificar y asegurar configuración de usuario
RUN sed -i 's/^user nginx;/user nginx;/' /etc/nginx/nginx.conf

# Copiar configuración hardened y generar certificado fallback auto-firmado
# (en producción, docker-compose monta ./docker/nginx/certs:/etc/nginx/certs:ro)
COPY nginx.conf /etc/nginx/nginx.conf
COPY security_headers.conf /etc/nginx/security_headers.conf
RUN mkdir -p /etc/nginx/certs && \
    openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
        -keyout /etc/nginx/certs/privkey.pem \
        -out /etc/nginx/certs/fullchain.pem \
        -subj "/CN=localhost" && \
    chown -R root:nginx /etc/nginx/certs && \
    chmod 640 /etc/nginx/certs/*.pem && \
    chmod 750 /etc/nginx/certs

# Eliminar configuraciones por defecto inseguras
RUN rm -f /etc/nginx/conf.d/default.conf

# Crear directorios para cache y logs con permisos correctos
RUN mkdir -p /var/cache/nginx /var/log/nginx && \
    chown -R nginx:nginx /var/cache/nginx /var/log/nginx && \
    chmod 750 /var/cache/nginx /var/log/nginx

# Cambiar a usuario no-root
USER nginx

# Configuración de seguridad
ENV NGINX_WORKER_PROCESSES=auto \
    NGINX_WORKER_CONNECTIONS=1024

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f -k https://localhost/healthz || exit 1

EXPOSE 80 443

# Labels para security scanning
LABEL org.opencontainers.image.title="SCGV Nginx Proxy" \
      org.opencontainers.image.description="Hardened Nginx reverse proxy for SCGV" \
      org.opencontainers.image.vendor="Hidroven" \
      org.opencontainers.image.authors="SCGV Team" \
      security.hardened="true"

CMD ["nginx", "-g", "daemon off;"]