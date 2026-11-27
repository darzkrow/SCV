pub mod backoff;
pub mod circuit_breaker;
pub mod client;
pub mod templates;

pub use backoff::{calcular_proximo_reintento, max_intentos, puede_reintentar};
pub use circuit_breaker::{CircuitBreaker, CircuitState, CircuitBreakerMetrics};
pub use client::{WhatsAppClient, WhatsAppError, WhatsAppMessage, WhatsAppParameter};
pub use templates::TemplateRegistry;