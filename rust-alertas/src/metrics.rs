use lazy_static::lazy_static;
use prometheus::{
    register_counter_vec, register_gauge_vec, register_histogram_vec, register_int_gauge,
    CounterVec, GaugeVec, HistogramVec, IntGauge,
};
use std::time::Duration;

lazy_static! {
    pub static ref ALERTAS_PROCESADAS_TOTAL: CounterVec = register_counter_vec!(
        "alertas_procesadas_total",
        "Total number of processed alerts",
        &["sede", "resultado"]
    ).expect("Failed to create alertas_procesadas_total metric");

    pub static ref ALERTAS_DURACION_SEGUNDOS: HistogramVec = register_histogram_vec!(
        "alertas_duracion_segundos",
        "Duration of alert processing in seconds",
        &["sede"],
        vec![0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
    ).expect("Failed to create alertas_duracion_segundos metric");

    pub static ref ALERTAS_EN_COLA: GaugeVec = register_gauge_vec!(
        "alertas_en_cola",
        "Number of alerts currently in queue",
        &["sede"]
    ).expect("Failed to create alertas_en_cola metric");

    pub static ref REDIS_CONEXIONES_ACTIVAS: IntGauge = register_int_gauge!(
        "redis_conexiones_activas",
        "Number of active Redis connections"
    ).expect("Failed to create redis_conexiones_activas metric");

    pub static ref DJANGO_VERIFICACION_DURACION_SEGUNDOS: HistogramVec = register_histogram_vec!(
        "django_verificacion_duracion_segundos",
        "Duration of Django verification calls in seconds",
        &["sede"],
        vec![0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0]
    ).expect("Failed to create django_verificacion_duracion_segundos metric");

    pub static ref WHATSAPP_ENVIOS_TOTAL: CounterVec = register_counter_vec!(
        "whatsapp_envios_total",
        "Total number of WhatsApp messages sent",
        &["sede", "template", "resultado"]
    ).expect("Failed to create whatsapp_envios_total metric");

    pub static ref WORKER_TICK_DURACION_SEGUNDOS: HistogramVec = register_histogram_vec!(
        "worker_tick_duracion_segundos",
        "Duration of worker tick cycle in seconds",
        &[],
        vec![0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
    ).expect("Failed to create worker_tick_duracion_segundos metric");

    pub static ref CIRCUIT_BREAKER_OPENED: CounterVec = register_counter_vec!(
        "circuit_breaker_opened_total",
        "Total number of times circuit breaker opened",
        &["scope", "identifier"]
    ).expect("Failed to create circuit_breaker_opened_total metric");

    pub static ref CIRCUIT_BREAKER_BLOCKED: CounterVec = register_counter_vec!(
        "circuit_breaker_blocked_total",
        "Total number of requests blocked by circuit breaker",
        &["scope", "identifier"]
    ).expect("Failed to create circuit_breaker_blocked_total metric");

    pub static ref CIRCUIT_BREAKER_CURRENT_COUNT: GaugeVec = register_gauge_vec!(
        "circuit_breaker_current_count",
        "Current message count in circuit breaker window",
        &["scope", "identifier"]
    ).expect("Failed to create circuit_breaker_current_count metric");
}

pub fn record_alerta_procesada(sede: &str, resultado: &str) {
    ALERTAS_PROCESADAS_TOTAL
        .with_label_values(&[sede, resultado])
        .inc();
}

pub fn record_alerta_duracion(sede: &str, duracion: Duration) {
    ALERTAS_DURACION_SEGUNDOS
        .with_label_values(&[sede])
        .observe(duracion.as_secs_f64());
}

pub fn set_alertas_en_cola(sede: &str, count: i64) {
    ALERTAS_EN_COLA.with_label_values(&[sede]).set(count as f64);
}

pub fn set_redis_conexiones_activas(count: i64) {
    REDIS_CONEXIONES_ACTIVAS.set(count);
}

pub fn record_django_verificacion_duracion(sede: &str, duracion: Duration) {
    DJANGO_VERIFICACION_DURACION_SEGUNDOS
        .with_label_values(&[sede])
        .observe(duracion.as_secs_f64());
}

pub fn record_whatsapp_envio(sede: &str, template: &str, resultado: &str) {
    WHATSAPP_ENVIOS_TOTAL
        .with_label_values(&[sede, template, resultado])
        .inc();
}

pub fn record_worker_tick_duracion(duracion: Duration) {
    WORKER_TICK_DURACION_SEGUNDOS
        .with_label_values(&[])
        .observe(duracion.as_secs_f64());
}

pub fn record_circuit_breaker_opened(scope: &str, identifier: &str) {
    CIRCUIT_BREAKER_OPENED
        .with_label_values(&[scope, identifier])
        .inc();
}

pub fn record_circuit_breaker_blocked(scope: &str, identifier: &str) {
    CIRCUIT_BREAKER_BLOCKED
        .with_label_values(&[scope, identifier])
        .inc();
}

pub fn set_circuit_breaker_count(scope: &str, identifier: &str, count: u32) {
    CIRCUIT_BREAKER_CURRENT_COUNT
        .with_label_values(&[scope, identifier])
        .set(count as f64);
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    #[test]
    fn test_metrics_registration() {
        record_alerta_procesada("test-sede", "exito");
        record_alerta_duracion("test-sede", Duration::from_secs(1));
        set_alertas_en_cola("test-sede", 10);
        set_redis_conexiones_activas(5);
        record_django_verificacion_duracion("test-sede", Duration::from_millis(100));
        record_whatsapp_envio("test-sede", "alerta_carnets_no_devueltos", "exito");
        record_worker_tick_duracion(Duration::from_secs(2));
        record_circuit_breaker_opened("sede", "test-sede");
        record_circuit_breaker_blocked("global", "global");
        set_circuit_breaker_count("sede", "test-sede", 10);
    }
}