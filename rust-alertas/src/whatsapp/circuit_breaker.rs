use crate::metrics;
use anyhow::Result;
use chrono::{DateTime, Duration, Utc};
use parking_lot::RwLock;
use std::collections::HashMap;
use std::sync::Arc;
use tracing::{error, info, warn};

/// Circuit breaker state for rate limiting
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize)]
pub enum CircuitState {
    Closed,   // Normal operation - requests allowed
    Open,     // Rate limit exceeded - requests blocked
}

/// Per-sede circuit breaker tracking
#[derive(Debug, Clone)]
struct SedeCircuitBreaker {
    sede_id: String,
    sede_nombre: String,
    count: u32,
    window_start: DateTime<Utc>,
    state: CircuitState,
    limit: u32,
}

/// Global circuit breaker tracking
#[derive(Debug, Clone)]
struct GlobalCircuitBreaker {
    count: u32,
    window_start: DateTime<Utc>,
    state: CircuitState,
    limit: u32,
}

/// Circuit breaker manager for WhatsApp rate limiting
pub struct CircuitBreaker {
    sede_breakers: Arc<RwLock<HashMap<String, SedeCircuitBreaker>>>,
    global_breaker: Arc<RwLock<GlobalCircuitBreaker>>,
    max_per_hour_per_sede: u32,
    max_per_hour_global: u32,
}

impl CircuitBreaker {
    /// Create a new circuit breaker with configurable limits
    pub fn new(max_per_hour_per_sede: u32, max_per_hour_global: u32) -> Self {
        let global_breaker = GlobalCircuitBreaker {
            count: 0,
            window_start: Utc::now(),
            state: CircuitState::Closed,
            limit: max_per_hour_global,
        };

        Self {
            sede_breakers: Arc::new(RwLock::new(HashMap::new())),
            global_breaker: Arc::new(RwLock::new(global_breaker)),
            max_per_hour_per_sede,
            max_per_hour_global,
        }
    }

    /// Check if a message can be sent for the given sede
    /// Returns Ok(()) if allowed, Err if rate limited
    pub fn check_and_increment(&self, sede_id: &str, sede_nombre: &str) -> Result<()> {
        let now = Utc::now();

        // Check global limit first
        {
            let mut global = self.global_breaker.write();
            Self::reset_window_if_expired_global(&mut *global, now);
            
            if global.state == CircuitState::Open {
                metrics::record_circuit_breaker_blocked("global", "global");
                error!(
                    "GLOBAL circuit breaker OPEN: {} messages/hour limit reached",
                    global.limit
                );
                return Err(anyhow::anyhow!(
                    "Global rate limit exceeded: {} messages/hour",
                    global.limit
                ));
            }

            global.count += 1;
            
            // Check if we just hit the limit
            if global.count >= global.limit {
                global.state = CircuitState::Open;
                warn!(
                    "GLOBAL circuit breaker OPENED: {} messages sent in current hour window",
                    global.count
                );
                metrics::record_circuit_breaker_opened("global", "global");
            }
        }

        // Check per-sede limit
        {
            let mut sedes = self.sede_breakers.write();
            let sede_breaker = sedes.entry(sede_id.to_string()).or_insert_with(|| {
                SedeCircuitBreaker {
                    sede_id: sede_id.to_string(),
                    sede_nombre: sede_nombre.to_string(),
                    count: 0,
                    window_start: now,
                    state: CircuitState::Closed,
                    limit: self.max_per_hour_per_sede,
                }
            });

            Self::reset_window_if_expired(sede_breaker, now);

            if sede_breaker.state == CircuitState::Open {
                metrics::record_circuit_breaker_blocked(sede_id, sede_nombre);
                error!(
                    "SEDE circuit breaker OPEN for {}: {} messages/hour limit reached",
                    sede_nombre, sede_breaker.limit
                );
                return Err(anyhow::anyhow!(
                    "Sede rate limit exceeded for {}: {} messages/hour",
                    sede_nombre, sede_breaker.limit
                ));
            }

            sede_breaker.count += 1;

            // Check if we just hit the limit
            if sede_breaker.count >= sede_breaker.limit {
                sede_breaker.state = CircuitState::Open;
                warn!(
                    "SEDE circuit breaker OPENED for {}: {} messages sent in current hour window",
                    sede_nombre, sede_breaker.count
                );
                metrics::record_circuit_breaker_opened(sede_id, sede_nombre);
            }
        }

        Ok(())
    }

    /// Decrement counter when a message fails to send (compensation)
    pub fn decrement_on_failure(&self, sede_id: &str) {
        let mut sedes = self.sede_breakers.write();
        if let Some(breaker) = sedes.get_mut(sede_id) {
            if breaker.count > 0 {
                breaker.count -= 1;
                // If we were open and now under limit, close
                if breaker.state == CircuitState::Open && breaker.count < breaker.limit {
                    breaker.state = CircuitState::Closed;
                    info!("SEDE circuit breaker CLOSED for {} after failure compensation", breaker.sede_nombre);
                }
            }
        }

        let mut global = self.global_breaker.write();
        if global.count > 0 {
            global.count -= 1;
            if global.state == CircuitState::Open && global.count < global.limit {
                global.state = CircuitState::Closed;
                info!("GLOBAL circuit breaker CLOSED after failure compensation");
            }
        }
    }

    /// Check if a message can be sent without incrementing (for pre-check)
    pub fn can_send(&self, sede_id: &str) -> bool {
        let now = Utc::now();
        
        // Check global
        {
            let global = self.global_breaker.read();
            if global.state == CircuitState::Open {
                // Check if window has expired
                if Self::is_window_expired(global.window_start, now) {
                    return true; // Would reset anyway
                }
                return false;
            }
        }

        // Check sede
        {
            let sedes = self.sede_breakers.read();
            if let Some(breaker) = sedes.get(sede_id) {
                if breaker.state == CircuitState::Open {
                    if Self::is_window_expired(breaker.window_start, now) {
                        return true; // Would reset anyway
                    }
                    return false;
                }
            }
        }

        true
    }

    /// Get current metrics for monitoring
    pub fn get_metrics(&self) -> CircuitBreakerMetrics {
        let now = Utc::now();
        
        let global = self.global_breaker.read();
        let mut global_metrics = GlobalCircuitMetrics {
            count: global.count,
            limit: global.limit,
            state: global.state,
            window_start: global.window_start,
            window_expired: Self::is_window_expired(global.window_start, now),
        };

        let sedes = self.sede_breakers.read();
        let sede_metrics: Vec<SedeCircuitMetrics> = sedes
            .values()
            .map(|b| {
                SedeCircuitMetrics {
                    sede_id: b.sede_id.clone(),
                    sede_nombre: b.sede_nombre.clone(),
                    count: b.count,
                    limit: b.limit,
                    state: b.state,
                    window_start: b.window_start,
                    window_expired: Self::is_window_expired(b.window_start, now),
                }
            })
            .collect();

        CircuitBreakerMetrics {
            global: global_metrics,
            sedes: sede_metrics,
        }
    }

    /// Reset a specific sede's circuit breaker (admin action)
    pub fn reset_sede(&self, sede_id: &str) {
        let mut sedes = self.sede_breakers.write();
        if let Some(breaker) = sedes.get_mut(sede_id) {
            breaker.count = 0;
            breaker.window_start = Utc::now();
            breaker.state = CircuitState::Closed;
            info!("SEDE circuit breaker manually RESET for {}", breaker.sede_nombre);
        }
    }

    /// Reset global circuit breaker (admin action)
    pub fn reset_global(&self) {
        let mut global = self.global_breaker.write();
        global.count = 0;
        global.window_start = Utc::now();
        global.state = CircuitState::Closed;
        info!("GLOBAL circuit breaker manually RESET");
    }

    fn reset_window_if_expired(breaker: &mut SedeCircuitBreaker, now: DateTime<Utc>) {
        if Self::is_window_expired(breaker.window_start, now) {
            breaker.count = 0;
            breaker.window_start = now;
            breaker.state = CircuitState::Closed;
            info!("SEDE circuit breaker window reset for {}", breaker.sede_nombre);
        }
    }

    fn reset_window_if_expired_global(breaker: &mut GlobalCircuitBreaker, now: DateTime<Utc>) {
        if Self::is_window_expired(breaker.window_start, now) {
            breaker.count = 0;
            breaker.window_start = now;
            breaker.state = CircuitState::Closed;
            info!("GLOBAL circuit breaker window reset");
        }
    }

    fn is_window_expired(window_start: DateTime<Utc>, now: DateTime<Utc>) -> bool {
        now.signed_duration_since(window_start) >= Duration::hours(1)
    }
}

/// Metrics for circuit breaker monitoring
#[derive(Debug, Clone, serde::Serialize)]
pub struct CircuitBreakerMetrics {
    pub global: GlobalCircuitMetrics,
    pub sedes: Vec<SedeCircuitMetrics>,
}

#[derive(Debug, Clone, serde::Serialize)]
pub struct GlobalCircuitMetrics {
    pub count: u32,
    pub limit: u32,
    pub state: CircuitState,
    pub window_start: DateTime<Utc>,
    pub window_expired: bool,
}

#[derive(Debug, Clone, serde::Serialize)]
pub struct SedeCircuitMetrics {
    pub sede_id: String,
    pub sede_nombre: String,
    pub count: u32,
    pub limit: u32,
    pub state: CircuitState,
    pub window_start: DateTime<Utc>,
    pub window_expired: bool,
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::TimeZone;

    #[test]
    fn test_circuit_breaker_allows_within_limit() {
        let cb = CircuitBreaker::new(50, 200);
        
        for i in 1..=50 {
            let result = cb.check_and_increment("sede-1", "Sede Test");
            assert!(result.is_ok(), "Request {} should succeed", i);
        }
    }

    #[test]
    fn test_circuit_breaker_blocks_over_limit() {
        let cb = CircuitBreaker::new(2, 10);
        
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        
        let result = cb.check_and_increment("sede-1", "Sede Test");
        assert!(result.is_err(), "Third request should be blocked");
        assert!(result.unwrap_err().to_string().contains("rate limit exceeded"));
    }

    #[test]
    fn test_global_circuit_breaker() {
        let cb = CircuitBreaker::new(50, 3);
        
        cb.check_and_increment("sede-1", "Sede 1").unwrap();
        cb.check_and_increment("sede-2", "Sede 2").unwrap();
        cb.check_and_increment("sede-3", "Sede 3").unwrap();
        
        let result = cb.check_and_increment("sede-4", "Sede 4");
        assert!(result.is_err(), "Global limit should block");
    }

    #[test]
    fn test_decrement_on_failure() {
        let cb = CircuitBreaker::new(2, 10);
        
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        
        // Should be blocked now
        assert!(cb.check_and_increment("sede-1", "Sede Test").is_err());
        
        // Decrement on failure
        cb.decrement_on_failure("sede-1");
        
        // Should be allowed again
        assert!(cb.check_and_increment("sede-1", "Sede Test").is_ok());
    }

    #[test]
    fn test_can_send_pre_check() {
        let cb = CircuitBreaker::new(2, 10);
        
        assert!(cb.can_send("sede-1"));
        
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        
        assert!(!cb.can_send("sede-1"));
    }

    #[test]
    fn test_metrics() {
        let cb = CircuitBreaker::new(50, 200);
        
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        
        let metrics = cb.get_metrics();
        assert_eq!(metrics.global.count, 2);
        assert_eq!(metrics.sedes.len(), 1);
        assert_eq!(metrics.sedes[0].count, 2);
        assert_eq!(metrics.sedes[0].sede_nombre, "Sede Test");
    }

    #[test]
    fn test_reset_sede() {
        let cb = CircuitBreaker::new(2, 10);
        
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        cb.check_and_increment("sede-1", "Sede Test").unwrap();
        assert!(cb.check_and_increment("sede-1", "Sede Test").is_err());
        
        cb.reset_sede("sede-1");
        
        assert!(cb.check_and_increment("sede-1", "Sede Test").is_ok());
    }
}