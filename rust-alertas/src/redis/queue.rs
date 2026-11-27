use crate::redis::pool::RedisPool;
use anyhow::{Context, Result};
use redis::Script;
use std::time::{SystemTime, UNIX_EPOCH};

const POP_ALERTAS_LUA: &str = r#"
local programadas_key = KEYS[1]
local en_proceso_key = KEYS[2]
local max_score = tonumber(ARGV[1])
local batch_size = tonumber(ARGV[2])

local alertas = redis.call('ZRANGEBYSCORE', programadas_key, '-inf', max_score, 'LIMIT', 0, batch_size)
if #alertas > 0 then
    redis.call('ZREM', programadas_key, unpack(alertas))
    redis.call('SADD', en_proceso_key, unpack(alertas))
end
return alertas
"#;

const REAGENDAR_ALERTA_LUA: &str = r#"
local programadas_key = KEYS[1]
local en_proceso_key = KEYS[2]
local alerta_id = ARGV[1]
local nuevo_score = tonumber(ARGV[2])

redis.call('SREM', en_proceso_key, alerta_id)
redis.call('ZADD', programadas_key, nuevo_score, alerta_id)
return 1
"#;

const MARCAR_EN_PROCESO_LUA: &str = r#"
local en_proceso_key = KEYS[1]
local alerta_id = ARGV[1]

redis.call('SADD', en_proceso_key, alerta_id)
return 1
"#;

const MARCAR_RESUELTA_LUA: &str = r#"
local en_proceso_key = KEYS[1]
local resueltas_key = KEYS[2]
local alerta_id = ARGV[1]

redis.call('SREM', en_proceso_key, alerta_id)
redis.call('SADD', resueltas_key, alerta_id)
return 1
"#;

pub struct AlertaQueue {
    pool: RedisPool,
    pop_script: Script,
    reagendar_script: Script,
    marcar_en_proceso_script: Script,
    marcar_resuelta_script: Script,
}

impl AlertaQueue {
    pub fn new(pool: RedisPool) -> Self {
        AlertaQueue {
            pool,
            pop_script: Script::new(POP_ALERTAS_LUA),
            reagendar_script: Script::new(REAGENDAR_ALERTA_LUA),
            marcar_en_proceso_script: Script::new(MARCAR_EN_PROCESO_LUA),
            marcar_resuelta_script: Script::new(MARCAR_RESUELTA_LUA),
        }
    }

    pub async fn pop_alertas_pendientes(
        &self,
        sede_id: &str,
        max_score: i64,
        batch_size: usize,
    ) -> Result<Vec<String>> {
        let mut conn = self.pool.get_connection();
        let programadas_key = format!("alertas:{}:programadas", sede_id);
        let en_proceso_key = format!("alertas:{}:en_proceso", sede_id);

        let alertas: Vec<String> = self
            .pop_script
            .key(&programadas_key)
            .key(&en_proceso_key)
            .arg(max_score)
            .arg(batch_size as i64)
            .invoke_async(&mut conn)
            .await
            .with_context(|| format!("Failed to pop alertas for sede {}", sede_id))?;

        Ok(alertas)
    }

    pub async fn reagendar_alerta(
        &self,
        sede_id: &str,
        alerta_id: &str,
        nuevo_score: i64,
    ) -> Result<()> {
        let mut conn = self.pool.get_connection();
        let programadas_key = format!("alertas:{}:programadas", sede_id);
        let en_proceso_key = format!("alertas:{}:en_proceso", sede_id);

        self.reagendar_script
            .key(&programadas_key)
            .key(&en_proceso_key)
            .arg(alerta_id)
            .arg(nuevo_score)
            .invoke_async::<_, ()>(&mut conn)
            .await
            .with_context(|| format!("Failed to reschedule alerta {} for sede {}", alerta_id, sede_id))?;

        Ok(())
    }

    pub async fn marcar_en_proceso(&self, sede_id: &str, alerta_id: &str) -> Result<()> {
        let mut conn = self.pool.get_connection();
        let en_proceso_key = format!("alertas:{}:en_proceso", sede_id);

        self.marcar_en_proceso_script
            .key(&en_proceso_key)
            .arg(alerta_id)
            .invoke_async::<_, ()>(&mut conn)
            .await
            .with_context(|| format!("Failed to mark alerta {} as en_proceso for sede {}", alerta_id, sede_id))?;

        Ok(())
    }

    pub async fn marcar_resuelta(&self, sede_id: &str, alerta_id: &str) -> Result<()> {
        let mut conn = self.pool.get_connection();
        let en_proceso_key = format!("alertas:{}:en_proceso", sede_id);
        let resueltas_key = format!("alertas:{}:resueltas", sede_id);

        self.marcar_resuelta_script
            .key(&en_proceso_key)
            .key(&resueltas_key)
            .arg(alerta_id)
            .invoke_async::<_, ()>(&mut conn)
            .await
            .with_context(|| format!("Failed to mark alerta {} as resuelta for sede {}", alerta_id, sede_id))?;

        Ok(())
    }

    pub async fn get_queue_size(&self, sede_id: &str) -> Result<u64> {
        let mut conn = self.pool.get_connection();
        let programadas_key = format!("alertas:{}:programadas", sede_id);

        let size: u64 = redis::cmd("ZCARD")
            .arg(&programadas_key)
            .query_async(&mut conn)
            .await
            .with_context(|| format!("Failed to get queue size for sede {}", sede_id))?;

        Ok(size)
    }

    fn current_timestamp() -> i64 {
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_secs() as i64
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    #[ignore] // Requires running Redis
    async fn test_pop_alertas_pendientes() {
        let pool = RedisPool::new("redis://localhost:6379", 5).await.unwrap();
        let queue = AlertaQueue::new(pool);

        let now = chrono::Utc::now().timestamp();
        let alertas = queue.pop_alertas_pendientes("test-sede", now, 10).await;
        assert!(alertas.is_ok());
    }
}