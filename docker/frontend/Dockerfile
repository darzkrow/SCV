# ==============================================================================
# Dockerfile para Frontend React (Vite + TypeScript)
# Multi-stage: Node 20 para compilar -> Nginx Alpine para servir
# ==============================================================================

# --- Etapa 1: Base de Node y dependencias ---
FROM node:20-alpine AS base

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# --- Etapa 2: Entorno de Desarrollo (Hot-Reload) ---
FROM base AS development

COPY frontend/ ./
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]

# --- Etapa 3: Build de Producción ---
FROM base AS builder

COPY frontend/ ./
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

# --- Etapa 4: Servidor Nginx Estático Mínimo ---
FROM nginx:1.25-alpine AS production

# Reemplazar configuración predeterminada de Nginx
COPY docker/frontend/nginx.conf /etc/nginx/conf.d/default.conf

# Copiar bundle compilado desde builder
COPY --from=builder /app/dist /usr/share/nginx/html

# Permisos y directorio cache para nginx
RUN mkdir -p /var/cache/nginx/client_temp && \
    chown -R nginx:nginx /usr/share/nginx/html /var/cache/nginx && \
    chmod -R 755 /usr/share/nginx/html /var/cache/nginx

USER nginx

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
CMD ["nginx", "-g", "daemon off;"]
