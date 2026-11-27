use std::time::Duration;

/// Calcula el próximo reintento basado en el número de intento actual
/// Retorna None cuando se supera el límite máximo (3 intentos)
pub fn calcular_proximo_reintento(intento_actual: u32) -> Option<Duration> {
    match intento_actual {
        1 => Some(Duration::from_secs(5 * 60)),    // 5 min
        2 => Some(Duration::from_secs(15 * 60)),   // 15 min
        3 => Some(Duration::from_secs(60 * 60)),   // 60 min
        _ => None,  // Límite superado → marcar FALLIDA definitiva
    }
}

/// Verifica si se puede reintentar (no ha superado el límite de 3 intentos)
pub fn puede_reintentar(intento_actual: u32) -> bool {
    calcular_proximo_reintento(intento_actual).is_some()
}

/// Obtiene el número máximo de intentos permitidos
pub fn max_intentos() -> u32 {
    3
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_calcular_proximo_reintento() {
        assert_eq!(calcular_proximo_reintento(1), Some(Duration::from_secs(300)));
        assert_eq!(calcular_proximo_reintento(2), Some(Duration::from_secs(900)));
        assert_eq!(calcular_proximo_reintento(3), Some(Duration::from_secs(3600)));
        assert_eq!(calcular_proximo_reintento(4), None);
        assert_eq!(calcular_proximo_reintento(5), None);
    }

    #[test]
    fn test_puede_reintentar() {
        assert!(puede_reintentar(1));
        assert!(puede_reintentar(2));
        assert!(puede_reintentar(3));
        assert!(!puede_reintentar(4));
        assert!(!puede_reintentar(5));
    }

    #[test]
    fn test_max_intentos() {
        assert_eq!(max_intentos(), 3);
    }
}