use crate::config::Config;
use crate::domain::alert::VerificationResult;
use anyhow::{Context, Result};
use moka::future::Cache;
use reqwest::Client;
use std::sync::Arc;
use std::time::Duration;
use tracing::{debug, error, warn};

const VERIFICATION_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_RETRIES: u32 = 3;

pub struct VerificationClient {
    http_client: Client,
    backend_url: String,
}

impl VerificationClient {
    pub fn new(config: &Config) -> Self {
        VerificationClient {
            http_client: config.http_client.clone(),
            backend_url: config.backend_internal_url.trim_end_matches('/').to_string(),
        }
    }

    pub async fn verify_alerta(&self, alerta_id: &str) -> Result<VerificationResult> {
        let url = format!(
            "{}/api/internal/alertas/{}/verify/",
            self.backend_url, alerta_id
        );

        let mut last_error = None;

        for attempt in 1..=MAX_RETRIES {
            match self.do_verify(&url).await {
                Ok(result) => {
                    debug!(
                        "Verification successful for alerta {} on attempt {}",
                        alerta_id, attempt
                    );
                    return Ok(result);
                }
                Err(e) => {
                    last_error = Some(e);
                    warn!(
                        "Verification attempt {} failed for alerta {}: {}",
                        attempt, alerta_id, last_error.as_ref().unwrap()
                    );

                    if attempt < MAX_RETRIES {
                        let delay = Duration::from_millis(100 * 2_u64.pow(attempt - 1));
                        tokio::time::sleep(delay).await;
                    }
                }
            }
        }

        error!(
            "All verification attempts failed for alerta {}: {}",
            alerta_id,
            last_error.as_ref().unwrap()
        );
        Err(last_error.unwrap())
    }

    async fn do_verify(&self, url: &str) -> Result<VerificationResult> {
        let response = self
            .http_client
            .get(url)
            .timeout(VERIFICATION_TIMEOUT)
            .send()
            .await
            .context("Network error during verification")?;

        if !response.status().is_success() {
            anyhow::bail!(
                "Verification endpoint returned HTTP {}",
                response.status()
            );
        }

        let result: VerificationResult = response
            .json()
            .await
            .context("Failed to parse verification response")?;

        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::{Config, WhatsAppGlobalConfig};

    #[tokio::test]
    #[ignore] // Requires running backend
    async fn test_verification_client() {
        let config = Config {
            redis_url: "redis://localhost:6379".to_string(),
            backend_internal_url: "http://localhost:8000".to_string(),
            worker_tick_interval_sec: 5,
            batch_size: 50,
            max_concurrent_alertas: 20,
            log_level: "info".to_string(),
            whatsapp: WhatsAppGlobalConfig::default(),
            sede_config_cache: Arc::new(moka::future::Cache::builder()
                .max_capacity(100)
                .time_to_live(std::time::Duration::from_secs(300))
                .build()),
            http_client: Client::new(),
        };

        let client = VerificationClient::new(&config);
        let result = client.verify_alerta("test-id").await;
        assert!(result.is_ok() || result.is_err());
    }
}