use crate::config::Config;
use crate::redis::pool::RedisPool;
use anyhow::Result;
use axum::{
    extract::State,
    http::StatusCode,
    response::Json,
    routing::get,
    Router,
};
use serde::Serialize;
use std::sync::Arc;
use tokio::net::TcpListener;
use tracing::{error, info};

#[derive(Debug, Serialize)]
pub struct HealthResponse {
    pub status: String,
    pub redis: bool,
    pub django: bool,
    pub timestamp: String,
}

#[derive(Clone)]
pub struct HealthState {
    pub redis_pool: Arc<RedisPool>,
    pub config: Arc<Config>,
}

pub async fn health_check(State(state): State<HealthState>) -> (StatusCode, Json<HealthResponse>) {
    let mut redis_healthy = false;
    let mut django_healthy = false;

    if let Ok(_) = state.redis_pool.health_check().await {
        redis_healthy = true;
    } else {
        error!("Health check: Redis ping failed");
    }

    let django_url = format!(
        "{}/api/internal/health/",
        state.config.backend_internal_url.trim_end_matches('/')
    );

    let client = &state.config.http_client;
    if let Ok(response) = client.get(&django_url).timeout(std::time::Duration::from_secs(3)).send().await {
        if response.status().is_success() {
            django_healthy = true;
        }
    } else {
        error!("Health check: Django endpoint unreachable");
    }

    let status = if redis_healthy && django_healthy {
        "healthy"
    } else {
        "unhealthy"
    };

    let http_status = if redis_healthy && django_healthy {
        StatusCode::OK
    } else {
        StatusCode::SERVICE_UNAVAILABLE
    };

    let response = HealthResponse {
        status: status.to_string(),
        redis: redis_healthy,
        django: django_healthy,
        timestamp: chrono::Utc::now().to_rfc3339(),
    };

    (http_status, Json(response))
}

pub async fn run_health_server(state: HealthState, port: u16) -> Result<()> {
    let app = Router::new()
        .route("/health", get(health_check))
        .with_state(state);

    let listener = TcpListener::bind(format!("0.0.0.0:{}", port)).await?;
    info!("Health check server listening on port {}", port);
    axum::serve(listener, app).await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_health_endpoint_structure() {
        let response = HealthResponse {
            status: "healthy".to_string(),
            redis: true,
            django: true,
            timestamp: chrono::Utc::now().to_rfc3339(),
        };
        assert_eq!(response.status, "healthy");
        assert!(response.redis);
        assert!(response.django);
    }
}