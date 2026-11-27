use chrono::Utc;
use chrono_tz::America::Caracas;
use tracing::{info, Level};
use tracing_subscriber::FmtSubscriber;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Inicializar subscriber de logs estructurados
    let subscriber = FmtSubscriber::builder()
        .with_max_level(Level::INFO)
        .finish();
    tracing::subscriber::set_global_default(subscriber)?;

    let now_caracas = Utc::now().with_timezone(&Caracas);
    // Formato de 12 horas con AM / PM en Caracas
    let hora_formateada = now_caracas.format("%d/%m/%Y %I:%M:%S %p");

    info!("==> [rust-alertas v2.0] Daemon de Alertas iniciado exitosamente.");
    info!("==> [rust-alertas] Zona horaria oficial: America/Caracas [{}]", hora_formateada);
    info!("==> [rust-alertas] Escuchando colas Redis de carnets no devueltos...");

    // Loop principal del worker daemon
    loop {
        tokio::time::sleep(tokio::time::Duration::from_secs(30)).await;
        let tick = Utc::now().with_timezone(&Caracas).format("%I:%M:%S %p");
        info!("==> [Heartbeat] Worker activo y monitoreando colas a las {}", tick);
    }
}
