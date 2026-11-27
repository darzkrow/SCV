use crate::domain::sede::SedeConfig;
use anyhow::{Context, Result};
use dotenvy::dotenv;
use moka::future::Cache;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use std::time::Duration;

#[derive(Debug, Clone, Serialize)]
pub struct Config {
    pub redis_url: String,
    pub backend_internal_url: String,
    pub worker_tick_interval_sec: u64,
    pub batch_size: usize,
    pub max_concurrent_alertas: usize,
    pub log_level: String,
    pub whatsapp: WhatsAppGlobalConfig,
    #[serde(skip)]
    pub sede_config_cache: Arc<Cache<String, SedeConfig>>,
    #[serde(skip)]
    pub http_client: Client,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppConfig {
    pub phone_id: String,
    pub access_token: String,
    pub api_version: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppGlobalConfig {
    pub api_version: String,
    pub graph_url: String,
    pub circuit_breaker_max_per_hour_per_sede: u32,
    pub circuit_breaker_max_per_hour_global: u32,
}

impl Default for WhatsAppGlobalConfig {
    fn default() -> Self {
        Self {
            api_version: std::env::var("WHATSAPP_API_VERSION")
                .unwrap_or_else(|_| "v18.0".to_string()),
            graph_url: std::env::var("WHATSAPP_GRAPH_URL")
                .unwrap_or_else(|_| "https://graph.facebook.com".to_string()),
            circuit_breaker_max_per_hour_per_sede: std::env::var("CIRCUIT_BREAKER_MAX_PER_HOUR_PER_SEDE")
                .unwrap_or_else(|_| "50".to_string())
                .parse()
                .unwrap_or(50),
            circuit_breaker_max_per_hour_global: std::env::var("CIRCUIT_BREAKER_MAX_PER_HOUR_GLOBAL")
                .unwrap_or_else(|_| "200".to_string())
                .parse()
                .unwrap_or(200),
        }
    }
}

impl Config {
    pub async fn load() -> Result<Self> {
        dotenv().ok();

        let redis_url = std::env::var("REDIS_URL")
            .context("REDIS_URL environment variable is required")?;
        let backend_internal_url = std::env::var("BACKEND_INTERNAL_URL")
            .context("BACKEND_INTERNAL_URL environment variable is required")?;
        let worker_tick_interval_sec = std::env::var("WORKER_TICK_INTERVAL_SEC")
            .unwrap_or_else(|_| "5".to_string())
            .parse()
            .context("WORKER_TICK_INTERVAL_SEC must be a valid integer")?;
        let batch_size = std::env::var("BATCH_SIZE")
            .unwrap_or_else(|_| "50".to_string())
            .parse()
            .context("BATCH_SIZE must be a valid integer")?;
        let max_concurrent_alertas = std::env::var("MAX_CONCURRENT_ALERTAS")
            .unwrap_or_else(|_| "20".to_string())
            .parse()
            .context("MAX_CONCURRENT_ALERTAS must be a valid integer")?;
        let log_level = std::env::var("RUST_LOG")
            .unwrap_or_else(|_| "info".to_string());

        let whatsapp = WhatsAppGlobalConfig::default();

        let http_client = Client::builder()
            .timeout(Duration::from_secs(5))
            .pool_max_idle_per_host(10)
            .build()
            .context("Failed to create HTTP client")?;

        let sede_config_cache = Cache::builder()
            .max_capacity(100)
            .time_to_live(Duration::from_secs(300)) // 5 minutes TTL
            .build();

        Ok(Config {
            redis_url,
            backend_internal_url,
            worker_tick_interval_sec,
            batch_size,
            max_concurrent_alertas,
            log_level,
            whatsapp,
            sede_config_cache: Arc::new(sede_config_cache),
            http_client,
        })
    }

    pub async fn get_sede_config(&self, sede_id: &str) -> Result<SedeConfig> {
        if let Some(config) = self.sede_config_cache.get(sede_id).await {
            return Ok(config);
        }

        let url = format!(
            "{}/api/internal/sedes/{}/config/",
            self.backend_internal_url.trim_end_matches('/'),
            sede_id
        );

        let response = self
            .http_client
            .get(&url)
            .send()
            .await
            .with_context(|| format!("Failed to fetch sede config for {}", sede_id))?;

        if !response.status().is_success() {
            anyhow::bail!(
                "Failed to fetch sede config: HTTP {}",
                response.status()
            );
        }

        let sede_config: SedeConfig = response
            .json()
            .await
            .with_context(|| format!("Failed to parse sede config for {}", sede_id))?;

        self.sede_config_cache
            .insert(sede_id.to_string(), sede_config.clone())
            .await;

        Ok(sede_config)
    }
}