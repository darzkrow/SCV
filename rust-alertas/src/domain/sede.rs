use crate::config::WhatsAppConfig;
use chrono_tz::Tz;
use serde::{Deserialize, Serialize};
use std::str::FromStr;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SedeConfig {
    pub id: String,
    pub nombre: String,
    pub zona_horaria: String,
    pub tiempo_gracia_minutos: i64,
    pub whatsapp: WhatsAppConfig,
    pub activo: bool,
}

impl SedeConfig {
    pub fn get_timezone(&self) -> Tz {
        Tz::from_str(&self.zona_horaria).unwrap_or(chrono_tz::America::Caracas)
    }

    pub fn tiempo_gracia_seconds(&self) -> i64 {
        self.tiempo_gracia_minutos * 60
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SedeConfigResponse {
    pub sede: SedeConfig,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_sede_config_timezone() {
        let sede = SedeConfig {
            id: "1".to_string(),
            nombre: "Test".to_string(),
            zona_horaria: "America/Caracas".to_string(),
            tiempo_gracia_minutos: 30,
            whatsapp: WhatsAppConfig {
                phone_id: "123".to_string(),
                access_token: "token".to_string(),
                api_version: "v18.0".to_string(),
            },
            activo: true,
        };

        assert_eq!(sede.get_timezone(), chrono_tz::America::Caracas);
        assert_eq!(sede.tiempo_gracia_seconds(), 1800);
    }

    #[test]
    fn test_sede_config_invalid_timezone_fallback() {
        let sede = SedeConfig {
            id: "1".to_string(),
            nombre: "Test".to_string(),
            zona_horaria: "Invalid/Timezone".to_string(),
            tiempo_gracia_minutos: 30,
            whatsapp: WhatsAppConfig {
                phone_id: "123".to_string(),
                access_token: "token".to_string(),
                api_version: "v18.0".to_string(),
            },
            activo: true,
        };

        assert_eq!(sede.get_timezone(), chrono_tz::America::Caracas);
    }
}