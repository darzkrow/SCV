mod config;
mod domain;
mod health;
mod metrics;
mod redis;
mod verification;
mod whatsapp;

use crate::config::{Config, WhatsAppConfig, WhatsAppGlobalConfig};
use crate::domain::alert::{Alerta, AlertaEstado, AlertaStateMachine};
use crate::domain::sede::SedeConfig;
use crate::health::{HealthState, run_health_server};
use crate::metrics::*;
use crate::redis::pool::RedisPool;
use crate::redis::queue::AlertaQueue;
use crate::verification::VerificationClient;
use crate::whatsapp::circuit_breaker::CircuitBreaker;
use crate::whatsapp::client::{WhatsAppClient, WhatsAppError};
use crate::whatsapp::templates::TemplateRegistry;
use anyhow::{Context, Result};
use axum::{routing::get, Router, extract::State, Json};
use clap::Parser;
use prometheus::{Encoder, TextEncoder};
use std::collections::HashMap;
use std::sync::Arc;
use std::time::Duration;
use tokio::signal;
use tokio::sync::{RwLock, Semaphore};
use tokio::time::Instant;
use tracing::{debug, error, info, warn};
use uuid::Uuid;

#[derive(Parser, Debug)]
#[command(name = "rust-alertas", version, about = "SCGV Alertas Worker")]
struct Args {
    #[arg(long, default_value = "5")]
    tick_interval: u64,

    #[arg(long, default_value = "50")]
    batch_size: usize,

    #[arg(long, default_value = "20")]
    max_concurrent: usize,

    #[arg(long, default_value = "9090")]
    metrics_port: u16,

    #[arg(long, default_value = "8080")]
    health_port: u16,
}

#[tokio::main]
async fn main() -> Result<()> {
    let args = Args::parse();

    init_tracing();

    info!("==> [rust-alertas v2.0] Iniciando motor de alertas...");

    let config = Config::load().await.context("Failed to load configuration")?;
    info!("Configuración cargada: Redis={}, Backend={}", 
        mask_url(&config.redis_url), config.backend_internal_url);

    let redis_pool = Arc::new(
        RedisPool::new(&config.redis_url, 10)
            .await
            .context("Failed to create Redis pool")?,
    );

    let alerta_queue = AlertaQueue::new((*redis_pool).clone());
    let verification_client = VerificationClient::new(&config);
    
    // Create global WhatsApp config for all clients
    let whatsapp_global_config = Arc::new(config.whatsapp.clone());
    
    // Create template registry
    let template_registry = Arc::new(TemplateRegistry::new(&config));
    
    // Create circuit breaker for rate limiting
    let circuit_breaker = Arc::new(CircuitBreaker::new(
        config.whatsapp.circuit_breaker_max_per_hour_per_sede,
        config.whatsapp.circuit_breaker_max_per_hour_global,
    ));
    
    // Create per-sede WhatsApp clients (will be populated as sedes are discovered)
    let whatsapp_clients: Arc<RwLock<HashMap<String, Arc<WhatsAppClient>>>> = 
        Arc::new(RwLock::new(HashMap::new()));

    let semaphore = Arc::new(Semaphore::new(config.max_concurrent_alertas));

    let health_state = HealthState {
        redis_pool: redis_pool.clone(),
        config: Arc::new(config.clone()),
    };

    let metrics_handle = tokio::spawn(run_metrics_server(args.metrics_port, circuit_breaker.clone()));
    let health_handle = tokio::spawn(run_health_server(health_state, args.health_port));

    let worker_config = Arc::new(config);
    let worker_handle = tokio::spawn(run_worker_loop(
        worker_config,
        redis_pool.clone(),
        Arc::new(alerta_queue),
        Arc::new(verification_client),
        whatsapp_clients,
        template_registry,
        circuit_breaker,
        semaphore.clone(),
        args.tick_interval,
        args.batch_size,
    ));

    // Cross-platform signal handling
    #[cfg(unix)]
    let sigterm = async {
        signal::unix::signal(signal::unix::SignalKind::terminate())
            .expect("Failed to install SIGTERM handler")
            .recv()
            .await;
    };

    #[cfg(not(unix))]
    let sigterm = async {
        // On Windows, we only handle Ctrl+C
        std::future::pending::<()>().await;
    };

    tokio::select! {
        _ = signal::ctrl_c() => {
            info!("Señal SIGINT recibida, iniciando apagado graceful...");
        }
        _ = sigterm => {
            info!("Señal SIGTERM recibida, iniciando apagado graceful...");
        }
        _ = worker_handle => {
            error!("Worker loop terminó inesperadamente");
        }
        _ = metrics_handle => {
            error!("Metrics server terminó inesperadamente");
        }
        _ = health_handle => {
            error!("Health server terminó inesperadamente");
        }
    }

    info!("Apagando servicios...");

    info!("==> [rust-alertas] Apagado completado");
    Ok(())
}

fn init_tracing() {
    use tracing_subscriber::{fmt, EnvFilter};

    let filter = EnvFilter::try_from_default_env()
        .unwrap_or_else(|_| EnvFilter::new("info,rust_alertas=debug"));

    fmt::Subscriber::builder()
        .with_env_filter(filter)
        .json()
        .init();
}

async fn run_metrics_server(port: u16, circuit_breaker: Arc<CircuitBreaker>) -> Result<()> {
    let app = Router::new()
        .route("/metrics", get(metrics_handler))
        .route("/metrics/circuit-breaker", get(circuit_breaker_metrics_handler))
        .with_state(circuit_breaker);

    let listener = tokio::net::TcpListener::bind(format!("0.0.0.0:{}", port)).await?;
    info!("Metrics server escuchando en puerto {}", port);
    axum::serve(listener, app).await?;
    Ok(())
}

async fn metrics_handler() -> String {
    let encoder = TextEncoder::new();
    let metric_families = prometheus::gather();
    let mut buffer = Vec::new();
    encoder.encode(&metric_families, &mut buffer).unwrap();
    String::from_utf8(buffer).unwrap()
}

async fn circuit_breaker_metrics_handler(
    axum::extract::State(circuit_breaker): axum::extract::State<Arc<CircuitBreaker>>,
) -> axum::Json<crate::whatsapp::circuit_breaker::CircuitBreakerMetrics> {
    axum::Json(circuit_breaker.get_metrics())
}

async fn run_worker_loop(
    config: Arc<Config>,
    redis_pool: Arc<RedisPool>,
    queue: Arc<AlertaQueue>,
    verification_client: Arc<VerificationClient>,
    whatsapp_clients: Arc<RwLock<HashMap<String, Arc<WhatsAppClient>>>>,
    template_registry: Arc<TemplateRegistry>,
    circuit_breaker: Arc<CircuitBreaker>,
    semaphore: Arc<Semaphore>,
    tick_interval_sec: u64,
    batch_size: usize,
) -> Result<()> {
    let mut interval = tokio::time::interval(Duration::from_secs(tick_interval_sec));

    loop {
        interval.tick().await;
        let tick_start = Instant::now();

        if let Err(e) = process_tick(
            &config,
            &redis_pool,
            &queue,
            &verification_client,
            &whatsapp_clients,
            &template_registry,
            &circuit_breaker,
            &semaphore,
            batch_size,
        ).await {
            error!("Error en tick del worker: {}", e);
        }

        let tick_duration = tick_start.elapsed();
        record_worker_tick_duracion(tick_duration);
        
        if tick_duration > Duration::from_secs(tick_interval_sec) {
            warn!("Tick tardó {}s (intervalo configurado: {}s)", tick_duration.as_secs(), tick_interval_sec);
        }
    }
}

async fn process_tick(
    config: &Config,
    redis_pool: &RedisPool,
    queue: &Arc<AlertaQueue>,
    verification_client: &Arc<VerificationClient>,
    whatsapp_clients: &Arc<RwLock<HashMap<String, Arc<WhatsAppClient>>>>,
    template_registry: &Arc<TemplateRegistry>,
    circuit_breaker: &Arc<CircuitBreaker>,
    semaphore: &Arc<Semaphore>,
    batch_size: usize,
) -> Result<()> {
    let sede_ids = fetch_active_sede_ids(redis_pool, config).await?;
    let now = chrono::Utc::now().timestamp();

    for sede_id in sede_ids {
        let sede_config = match config.get_sede_config(&sede_id).await {
            Ok(c) => c,
            Err(e) => {
                error!("No se pudo obtener config para sede {}: {}", sede_id, e);
                continue;
            }
        };

        if !sede_config.activo {
            continue;
        }

        // Register templates for this sede
        if let Err(e) = template_registry.register_sede_templates(&sede_config).await {
            warn!("Failed to register templates for sede {}: {}", sede_id, e);
        }

        // Get or create WhatsApp client for this sede
        let whatsapp_client = get_or_create_whatsapp_client(
            whatsapp_clients,
            &config.whatsapp,
            &sede_config,
            config.http_client.clone(),
        ).await;

        let alertas = queue
            .pop_alertas_pendientes(&sede_id, now, batch_size)
            .await?;

        set_alertas_en_cola(&sede_id, alertas.len() as i64);

        if alertas.is_empty() {
            continue;
        }

        info!("Procesando {} alertas para sede {}", alertas.len(), sede_id);

        for alerta_data in alertas {
            let permit = semaphore.clone().acquire_owned().await?;
            let queue = queue.clone();
            let verification_client = verification_client.clone();
            let whatsapp_client = whatsapp_client.clone();
            let template_registry = template_registry.clone();
            let circuit_breaker = circuit_breaker.clone();
            let sede_config = sede_config.clone();
            let sede_id = sede_id.clone();

            tokio::spawn(async move {
                let _permit = permit;
                if let Err(e) = process_alerta(
                    &queue,
                    &verification_client,
                    &whatsapp_client,
                    &template_registry,
                    &circuit_breaker,
                    &sede_config,
                    &sede_id,
                    &alerta_data,
                ).await {
                    error!("Error procesando alerta {}: {}", alerta_data, e);
                }
            });
        }
    }

    Ok(())
}

/// Get existing WhatsApp client for sede or create a new one
async fn get_or_create_whatsapp_client(
    whatsapp_clients: &Arc<RwLock<HashMap<String, Arc<WhatsAppClient>>>>,
    global_config: &WhatsAppGlobalConfig,
    sede_config: &SedeConfig,
    http_client: reqwest::Client,
) -> Arc<WhatsAppClient> {
    // Try read lock first
    {
        let clients = whatsapp_clients.read().await;
        if let Some(client) = clients.get(&sede_config.id) {
            return client.clone();
        }
    }

    // Need to create new client - acquire write lock
    let mut clients = whatsapp_clients.write().await;
    
    // Double-check after acquiring write lock
    if let Some(client) = clients.get(&sede_config.id) {
        return client.clone();
    }

    // Create new client with sede-specific config
    let sede_whatsapp_config = WhatsAppConfig {
        phone_id: sede_config.whatsapp.phone_id.clone(),
        access_token: sede_config.whatsapp.access_token.clone(),
        api_version: sede_config.whatsapp.api_version.clone(),
    };

    let global_config_arc = Arc::new(global_config.clone());
    let client = Arc::new(WhatsAppClient::new(
        sede_whatsapp_config,
        global_config_arc,
        http_client,
    ));

    info!("Created new WhatsApp client for sede: {} (phone_id: {})", sede_config.nombre, client.phone_id());
    
    clients.insert(sede_config.id.clone(), client.clone());
    client
}

async fn fetch_active_sede_ids(redis_pool: &RedisPool, config: &Config) -> Result<Vec<String>> {
    let mut sede_ids = redis_pool.get_active_sede_ids().await?;

    if sede_ids.is_empty() {
        let url = format!("{}/api/internal/sedes/activas/", config.backend_internal_url.trim_end_matches('/'));
        if let Ok(response) = config.http_client.get(&url).send().await {
            if response.status().is_success() {
                if let Ok(sedes) = response.json::<Vec<SedeConfig>>().await {
                    sede_ids = sedes.into_iter().map(|s| s.id).collect();
                }
            }
        }
    }

    Ok(sede_ids)
}

async fn process_alerta(
    queue: &AlertaQueue,
    verification_client: &VerificationClient,
    whatsapp_client: &WhatsAppClient,
    template_registry: &TemplateRegistry,
    circuit_breaker: &CircuitBreaker,
    sede_config: &SedeConfig,
    sede_id: &str,
    alerta_data: &str,
) -> Result<()> {
    let start = Instant::now();
    let mut alerta = Alerta::from_redis_data(Uuid::new_v4().to_string(), alerta_data)?;

    AlertaStateMachine::transition(&mut alerta, AlertaEstado::EnProceso)?;
    queue.marcar_en_proceso(sede_id, &alerta.id.to_string()).await?;

    let verification_result = match verification_client.verify_alerta(&alerta.id.to_string()).await {
        Ok(result) => result,
        Err(e) => {
            error!("Verificación falló para alerta {}: {}", alerta.id, e);
            record_alerta_procesada(sede_id, "error_verificacion");
            return Err(e);
        }
    };

    if !verification_result.requires_alert() {
        AlertaStateMachine::transition(&mut alerta, AlertaEstado::Resuelta)?;
        queue.marcar_resuelta(sede_id, &alerta.id.to_string()).await?;
        record_alerta_procesada(sede_id, "resuelta_sin_alerta");
        record_alerta_duracion(sede_id, start.elapsed());
        return Ok(());
    }

    // Check circuit breaker BEFORE attempting to send
    if let Err(e) = circuit_breaker.check_and_increment(sede_id, &sede_config.nombre) {
        warn!("Circuit breaker blocked message for sede {}: {}", sede_config.nombre, e);
        record_whatsapp_envio(sede_id, "alerta_carnets_no_devueltos", "circuit_breaker_blocked");
        
        // Schedule retry with backoff
        AlertaStateMachine::schedule_retry(&mut alerta)?;
        
        if AlertaStateMachine::is_terminal_state(&alerta.estado) {
            queue.marcar_resuelta(sede_id, &alerta.id.to_string()).await?;
            record_whatsapp_envio(sede_id, "alerta_carnets_no_devueltos", "fallido_definitivo");
            record_alerta_procesada(sede_id, "fallida_definitiva");
        } else {
            let delay_secs = alerta.proximo_reintento
                .map(|t| (t - chrono::Utc::now()).num_seconds().max(0) as i64)
                .unwrap_or(300);
            queue.reagendar_alerta(sede_id, &alerta.id.to_string(), chrono::Utc::now().timestamp() + delay_secs).await?;
            record_whatsapp_envio(sede_id, "alerta_carnets_no_devueltos", "reintentando");
        }
        record_alerta_duracion(sede_id, start.elapsed());
        return Ok(());
    }

    let params = template_registry
        .build_message_parameters(
            sede_id,
            "alerta_carnets_no_devueltos",
            &alerta.visitante_nombre,
            &alerta.sede_nombre,
            &format!("{} min", sede_config.tiempo_gracia_minutos),
            Some(alerta.intento_actual + 1),
        )
        .await?;

    match whatsapp_client
        .send_template_message(
            &alerta.visitante_telefono,
            "alerta_carnets_no_devueltos",
            "es",
            params,
        )
        .await
    {
        Ok(msg_id) => {
            AlertaStateMachine::transition(&mut alerta, AlertaEstado::Enviada)?;
            record_whatsapp_envio(sede_id, "alerta_carnets_no_devueltos", "exito");
            info!("WhatsApp message sent successfully for alerta {}: {}", alerta.id, msg_id);
        }
        Err(e) => {
            // On send failure, decrement circuit breaker counter (compensation)
            circuit_breaker.decrement_on_failure(sede_id);
            
            error!("Error enviando WhatsApp para alerta {}: {}", alerta.id, e);
            AlertaStateMachine::schedule_retry(&mut alerta)?;
            
            // Check if error is rate limiting from WhatsApp API
            let is_rate_limited = matches!(e, WhatsAppError::RateLimited { .. });
            let result_label = if is_rate_limited { "rate_limited" } else { "error" };
            record_whatsapp_envio(sede_id, "alerta_carnets_no_devueltos", result_label);
            
            if AlertaStateMachine::is_terminal_state(&alerta.estado) {
                queue.marcar_resuelta(sede_id, &alerta.id.to_string()).await?;
                record_whatsapp_envio(sede_id, "alerta_carnets_no_devueltos", "fallido_definitivo");
                record_alerta_procesada(sede_id, "fallida_definitiva");
            } else {
                let delay_secs = alerta.proximo_reintento
                    .map(|t| (t - chrono::Utc::now()).num_seconds().max(0) as i64)
                    .unwrap_or(300);
                queue.reagendar_alerta(sede_id, &alerta.id.to_string(), chrono::Utc::now().timestamp() + delay_secs).await?;
                record_whatsapp_envio(sede_id, "alerta_carnets_no_devueltos", "reintentando");
            }
            record_alerta_duracion(sede_id, start.elapsed());
            return Ok(());
        }
    }

    queue.marcar_resuelta(sede_id, &alerta.id.to_string()).await?;
    record_alerta_procesada(sede_id, "enviada");
    record_alerta_duracion(sede_id, start.elapsed());
    Ok(())
}

fn mask_url(url: &str) -> String {
    if let Some(at_pos) = url.find('@') {
        let prefix = &url[..url.find("://").map(|i| i + 3).unwrap_or(0)];
        format!("{}://****@{}", prefix, &url[at_pos + 1..])
    } else {
        url.to_string()
    }
}