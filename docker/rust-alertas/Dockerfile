# ==============================================================================
# Dockerfile para Microservicio de Alertas en Rust (SCGV)
# Multi-stage: Rust Alpine Builder -> Minimal Alpine Runtime
# ==============================================================================

# --- Etapa 1: Compilación de Rust con caché de dependencias ---
FROM rust:1.78-alpine3.19 as builder

WORKDIR /usr/src/rust-alertas

RUN apk add --no-cache musl-dev pkgconfig openssl-dev openssl-libs-static

# Crear esqueleto para cachear dependencias de Cargo
COPY rust-alertas/Cargo.toml rust-alertas/Cargo.lock ./
RUN mkdir src && echo "fn main() {}" > src/main.rs
RUN cargo build --release || true

# Copiar código fuente real y compilar binario optimizado
COPY rust-alertas/src ./src
RUN touch src/main.rs && cargo build --release

# --- Etapa 2: Imagen Mínima de Ejecución ---
FROM alpine:3.19 as production

WORKDIR /app

# Instalar certificados CA y librerías mínimas
RUN apk add --no-cache ca-certificates tzdata curl && \
    rm -rf /var/cache/apk/*

# Crear usuario sin privilegios
RUN addgroup -g 10002 rustworker && \
    adduser -u 10002 -G rustworker -s /bin/sh -D rustworker

# Copiar binario compilado
COPY --from=builder /usr/src/rust-alertas/target/release/rust-alertas /app/rust-alertas
RUN chown -R rustworker:rustworker /app

USER rustworker

CMD ["/app/rust-alertas"]
