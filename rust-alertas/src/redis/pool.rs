use anyhow::{Context, Result};
use redis::aio::ConnectionManager;
use redis::Client as RedisClient;
use std::time::Duration;
use tracing::{error, info, warn};

#[derive(Clone)]
pub struct RedisPool {
    manager: ConnectionManager,
}

impl RedisPool {
    pub async fn new(redis_url: &str, pool_size: usize) -> Result<Self> {
        let client = RedisClient::open(redis_url)
            .context("Failed to create Redis client")?;

        let manager = ConnectionManager::new(client)
            .await
            .context("Failed to create Redis connection manager")?;

        info!("Redis connection pool initialized with size {}", pool_size);

        Ok(RedisPool { manager })
    }

    pub fn get_connection(&self) -> ConnectionManager {
        self.manager.clone()
    }

    pub async fn health_check(&self) -> Result<()> {
        let mut conn = self.manager.clone();
        redis::cmd("PING")
            .query_async::<_, String>(&mut conn)
            .await
            .context("Redis health check failed")?;
        Ok(())
    }

    pub async fn get_active_sede_ids(&self) -> Result<Vec<String>> {
        let mut conn = self.manager.clone();
        let pattern = "alertas:*:programadas";
        let keys: Vec<String> = redis::cmd("KEYS")
            .arg(pattern)
            .query_async(&mut conn)
            .await?;

        let mut sede_ids = Vec::new();
        for key in keys {
            if let Some(sede_id) = key.strip_prefix("alertas:").and_then(|s| s.strip_suffix(":programadas")) {
                sede_ids.push(sede_id.to_string());
            }
        }
        Ok(sede_ids)
    }

    pub async fn run_health_checks(&self, interval_sec: u64) {
        let mut interval = tokio::time::interval(Duration::from_secs(interval_sec));
        loop {
            interval.tick().await;
            if let Err(e) = self.health_check().await {
                error!("Redis health check failed: {}", e);
            } else {
                tracing::debug!("Redis health check passed");
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    #[ignore] // Requires running Redis
    async fn test_redis_pool_creation() {
        let pool = RedisPool::new("redis://localhost:6379", 5).await;
        assert!(pool.is_ok());
    }
}