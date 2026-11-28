# ==============================================================================
# Dockerfile para Microservicio de Alertas en Rust (SCGV)
# Multi-stage: Rust Alpine Builder -> Minimal Alpine Runtime (Hardened)
# ==============================================================================

# --- Etapa 1: Compilación de Rust con caché de dependencias ---
FROM rust:1.78-alpine as builder

WORKDIR /usr/src/rust-alertas

# Instalar dependencias de build con versiones fijadas
RUN apk add --no-cache \
    musl-dev \
    pkgconfig \
    openssl-dev \
    openssl-libs-static

# Crear esqueleto para cachear dependencias de Cargo
COPY rust-alertas/Cargo.toml rust-alertas/Cargo.lock ./
RUN mkdir src && echo "fn main() {}" > src/main.rs
RUN cargo build --release || true

# Copiar código fuente real y compilar binario optimizado
COPY rust-alertas/src ./src
RUN touch src/main.rs && cargo build --release --locked

# --- Etapa 2: Imagen Mínima de Ejecución (Distroless-style) ---
FROM alpine:3.20 as production

WORKDIR /app

# Instalar solo lo estrictamente necesario
RUN apk add --no-cache \
    ca-certificates \
    tzdata \
    curl \
    && rm -rf /var/cache/apk/* /tmp/*

# Crear usuario sin privilegios con shell nologin
RUN addgroup -g 10002 -S rustworker && \
    adduser -u 10002 -G rustworker -s /sbin/nologin -S -D rustworker

# Copiar binario compilado (strip para reducir tamaño y surface de ataque)
COPY --from=builder /usr/src/rust-alertas/target/release/rust-alertas /app/rust-alertas
RUN strip /app/rust-alertas && \
    chown -R rustworker:rustworker /app && \
    chmod 550 /app/rust-alertas

# Configurar variables de entorno de seguridad
ENV RUST_BACKTRACE=0 \
    RUST_LOG=info

# Cambiar a usuario no-root
USER 10002:10002

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Ejecutar con capacidades mínimas (ninguna)
CMD ["/app/rust-alertas"]