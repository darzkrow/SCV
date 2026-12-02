<#
.SYNOPSIS
    Inicia SCGV completo en Docker (Desarrollo o Producción)

.DESCRIPTION
    Script para levantar todos los servicios SCGV usando Docker Compose.
    Usa docker-compose.full.yml como base y docker-compose.override.yml para desarrollo.

.PARAMETER Mode
    "dev" para desarrollo con hot-reload (default)
    "prod" para producción con nginx reverse proxy

.PARAMETER Build
    Fuerza rebuild de las imágenes

.EXAMPLE
    .\start-docker.ps1 -Mode dev
    .\start-docker.ps1 -Mode prod -Build
#>

param(
    [ValidateSet("dev", "prod")]
    [string]$Mode = "dev",
    [switch]$Build
)

$ErrorActionPreference = "Stop"

Write-Host "=== SCGV Docker Startup ($Mode mode) ===" -ForegroundColor Cyan

# Verificar .env
if (-not (Test-Path ".env")) {
    Write-Warning "No existe .env, copiando desde .env.example..."
    Copy-Item ".env.example" ".env"
    Write-Host "Por favor edita .env con tus valores y vuelve a ejecutar." -ForegroundColor Yellow
    exit 1
}

# Cargar variables de .env
$envVars = Get-Content ".env" | Where-Object { $_ -match '^[^#]' } | ForEach-Object {
    $parts = $_.Split("=", 2)
    if ($parts.Length -eq 2) {
        [Environment]::SetEnvironmentVariable($parts[0], $parts[1])
    }
}

# Verificar claves JWT en producción
if ($Mode -eq "prod") {
    if (-not $env:JWT_PRIVATE_KEY_HEX -or -not $env:JWT_PUBLIC_KEY_HEX) {
        Write-Error "JWT_PRIVATE_KEY_HEX y JWT_PUBLIC_KEY_HEX son requeridos en producción"
        Write-Host "Generar con: python -c \"import secrets, ed25519; k=ed25519.Ed25519PrivateKey.generate(); print('JWT_PRIVATE_KEY_HEX=', k.private_bytes_raw().hex()); print('JWT_PUBLIC_KEY_HEX=', k.public_key().public_bytes_raw().hex())\""
        exit 1
    }
}

# Construir comando
$composeFiles = "-f docker-compose.full.yml"
if ($Mode -eq "dev") {
    $composeFiles += " -f docker-compose.override.yml"
    Write-Host "Modo DESARROLLO: Hot-reload activado, puertos expuestos: 5173 (frontend), 8000 (backend), 5432 (postgres), 6379 (redis)" -ForegroundColor Green
} else {
    Write-Host "Modo PRODUCCIÓN: Nginx reverse proxy en puertos 80/443" -ForegroundColor Green
}

$cmd = "docker compose $composeFiles up"
if ($Build) { $cmd += " --build" }
if ($Mode -eq "dev") { $cmd += " --remove-orphans" } else { $cmd += " -d" }

Write-Host "Ejecutando: $cmd" -ForegroundColor Cyan
Invoke-Expression $cmd

if ($Mode -eq "prod") {
    Write-Host ""
    Write-Host "=== Servicios disponibles ===" -ForegroundColor Cyan
    Write-Host "Frontend + API: https://localhost (puerto 443)" -ForegroundColor White
    Write-Host "Health check:   https://localhost/healthz" -ForegroundColor White
}