use crate::whatsapp::backoff::calcular_proximo_reintento;
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use std::fmt;
use std::time::Duration;
use thiserror::Error;
use uuid::Uuid;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub enum AlertaEstado {
    Pendiente,
    EnProceso,
    Enviada,
    Reintentando,
    Resuelta,
    Fallida,
}

impl fmt::Display for AlertaEstado {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            AlertaEstado::Pendiente => write!(f, "Pendiente"),
            AlertaEstado::EnProceso => write!(f, "EnProceso"),
            AlertaEstado::Enviada => write!(f, "Enviada"),
            AlertaEstado::Reintentando => write!(f, "Reintentando"),
            AlertaEstado::Resuelta => write!(f, "Resuelta"),
            AlertaEstado::Fallida => write!(f, "Fallida"),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Alerta {
    pub id: Uuid,
    pub sede_id: String,
    pub visitante_id: Uuid,
    pub visitante_nombre: String,
    pub visitante_telefono: String,
    pub sede_nombre: String,
    pub carnet_id: Option<Uuid>,
    pub estado: AlertaEstado,
    pub intento_actual: u32,
    pub proximo_reintento: Option<DateTime<Utc>>,
    pub creado_en: DateTime<Utc>,
    pub actualizado_en: DateTime<Utc>,
    pub resuelto_en: Option<DateTime<Utc>>,
}

impl Alerta {
    pub fn new(
        sede_id: String,
        visitante_id: Uuid,
        visitante_nombre: String,
        visitante_telefono: String,
        sede_nombre: String,
        carnet_id: Option<Uuid>,
    ) -> Self {
        let now = Utc::now();
        Alerta {
            id: Uuid::new_v4(),
            sede_id,
            visitante_id,
            visitante_nombre,
            visitante_telefono,
            sede_nombre,
            carnet_id,
            estado: AlertaEstado::Pendiente,
            intento_actual: 0,
            proximo_reintento: None,
            creado_en: now,
            actualizado_en: now,
            resuelto_en: None,
        }
    }

    pub fn from_redis_data(id: String, data: &str) -> Result<Self, AlertaError> {
        let parts: Vec<&str> = data.split('|').collect();
        if parts.len() < 7 {
            return Err(AlertaError::InvalidFormat);
        }

        Ok(Alerta {
            id: Uuid::parse_str(&parts[0]).map_err(|_| AlertaError::InvalidUuid)?,
            sede_id: parts[1].to_string(),
            visitante_id: Uuid::parse_str(&parts[2]).map_err(|_| AlertaError::InvalidUuid)?,
            visitante_nombre: parts[3].to_string(),
            visitante_telefono: parts[4].to_string(),
            sede_nombre: parts[5].to_string(),
            carnet_id: if parts[6].is_empty() {
                None
            } else {
                Some(Uuid::parse_str(&parts[6]).map_err(|_| AlertaError::InvalidUuid)?)
            },
            estado: AlertaEstado::Pendiente,
            intento_actual: 0,
            proximo_reintento: None,
            creado_en: Utc::now(),
            actualizado_en: Utc::now(),
            resuelto_en: None,
        })
    }

    pub fn to_redis_string(&self) -> String {
        format!(
            "{}|{}|{}|{}|{}|{}|{}",
            self.id,
            self.sede_id,
            self.visitante_id,
            self.visitante_nombre,
            self.visitante_telefono,
            self.sede_nombre,
            self.carnet_id.map(|c| c.to_string()).unwrap_or_default()
        )
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VerificationResult {
    pub carnet_devuelto: bool,
    pub visita_estado: String,
    pub carnet_estado: String,
}

impl VerificationResult {
    pub fn requires_alert(&self) -> bool {
        // Alert is needed if the visita is still EN_INSTALACIONES AND the carnet is NOT returned
        self.visita_estado == "EN_INSTALACIONES" && self.carnet_estado != "DISPONIBLE"
    }
}

#[derive(Debug, Error)]
pub enum AlertaError {
    #[error("Invalid alert format")]
    InvalidFormat,
    #[error("Invalid UUID")]
    InvalidUuid,
    #[error("Invalid state transition: {0} -> {1}")]
    InvalidTransition(AlertaEstado, AlertaEstado),
}

pub struct AlertaStateMachine;

impl AlertaStateMachine {
    pub fn transition(alerta: &mut Alerta, new_state: AlertaEstado) -> Result<(), AlertaError> {
        let valid = match (alerta.estado.clone(), new_state.clone()) {
            (AlertaEstado::Pendiente, AlertaEstado::EnProceso) => true,
            (AlertaEstado::EnProceso, AlertaEstado::Enviada) => true,
            (AlertaEstado::EnProceso, AlertaEstado::Resuelta) => true,
            (AlertaEstado::Enviada, AlertaEstado::Resuelta) => true,
            (AlertaEstado::Enviada, AlertaEstado::Reintentando) => true,
            (AlertaEstado::Reintentando, AlertaEstado::EnProceso) => true,
            (AlertaEstado::Reintentando, AlertaEstado::Reintentando) => true, // Self-transition for retries
            (AlertaEstado::Reintentando, AlertaEstado::Resuelta) => true,
            (AlertaEstado::Reintentando, AlertaEstado::Fallida) => true,
            (AlertaEstado::Fallida, AlertaEstado::Fallida) => true,
            _ => false,
        };

        if !valid {
            return Err(AlertaError::InvalidTransition(
                alerta.estado.clone(),
                new_state,
            ));
        }

        alerta.estado = new_state;
        alerta.actualizado_en = Utc::now();

        if matches!(alerta.estado, AlertaEstado::Resuelta) {
            alerta.resuelto_en = Some(Utc::now());
        }

        Ok(())
    }

    pub fn handle_verification_result(
        alerta: &mut Alerta,
        result: &VerificationResult,
    ) -> Result<(), AlertaError> {
        if result.requires_alert() {
            if matches!(alerta.estado, AlertaEstado::Pendiente | AlertaEstado::Reintentando) {
                Self::transition(alerta, AlertaEstado::EnProceso)?;
            }
        } else {
            Self::transition(alerta, AlertaEstado::Resuelta)?;
        }
        Ok(())
    }

    pub fn handle_send_result(
        alerta: &mut Alerta,
        success: bool,
    ) -> Result<(), AlertaError> {
        if success {
            Self::transition(alerta, AlertaEstado::Enviada)?;
        } else {
            Self::schedule_retry(alerta)?;
        }
        Ok(())
    }

    pub fn schedule_retry(alerta: &mut Alerta) -> Result<(), AlertaError> {
        alerta.intento_actual += 1;

        if let Some(delay) = calcular_proximo_reintento(alerta.intento_actual) {
            alerta.proximo_reintento = Some(Utc::now() + delay);
            Self::transition(alerta, AlertaEstado::Reintentando)?;
        } else {
            Self::transition(alerta, AlertaEstado::Fallida)?;
        }
        Ok(())
    }

    pub fn is_terminal_state(estado: &AlertaEstado) -> bool {
        matches!(estado, AlertaEstado::Resuelta | AlertaEstado::Fallida)
    }

    pub fn can_retry(alerta: &Alerta) -> bool {
        matches!(alerta.estado, AlertaEstado::Reintentando)
            && alerta.proximo_reintento.map_or(false, |t| t <= Utc::now())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    fn create_test_alerta() -> Alerta {
        Alerta::new(
            "sede-1".to_string(),
            Uuid::new_v4(),
            "Juan Pérez".to_string(),
            "+584121234567".to_string(),
            "Sede Central".to_string(),
            Some(Uuid::new_v4()),
        )
    }

    #[test]
    fn test_valid_transitions() {
        let mut alerta = create_test_alerta();
        assert!(AlertaStateMachine::transition(&mut alerta, AlertaEstado::EnProceso).is_ok());
        assert!(AlertaStateMachine::transition(&mut alerta, AlertaEstado::Enviada).is_ok());
        assert!(AlertaStateMachine::transition(&mut alerta, AlertaEstado::Resuelta).is_ok());
    }

    #[test]
    fn test_invalid_transition() {
        let mut alerta = create_test_alerta();
        assert!(AlertaStateMachine::transition(&mut alerta, AlertaEstado::Resuelta).is_err());
    }

    #[test]
    fn test_verification_requires_alert() {
        // Alert needed: visita in EN_INSTALACIONES AND carnet NOT returned (not DISPONIBLE)
        let result = VerificationResult {
            carnet_devuelto: false,
            visita_estado: "EN_INSTALACIONES".to_string(),
            carnet_estado: "ASIGNADO".to_string(), // Not returned
        };
        assert!(result.requires_alert());

        // Alert NOT needed: visita not in EN_INSTALACIONES (already left)
        let result2 = VerificationResult {
            carnet_devuelto: false,
            visita_estado: "FINALIZADA".to_string(),
            carnet_estado: "ASIGNADO".to_string(),
        };
        assert!(!result2.requires_alert());

        // Alert NOT needed: carnet returned (DISPONIBLE)
        let result3 = VerificationResult {
            carnet_devuelto: true,
            visita_estado: "EN_INSTALACIONES".to_string(),
            carnet_estado: "DISPONIBLE".to_string(),
        };
        assert!(!result3.requires_alert());
    }

    #[test]
    fn test_schedule_retry() {
        let mut alerta = create_test_alerta();
        alerta.estado = AlertaEstado::Enviada;

        AlertaStateMachine::schedule_retry(&mut alerta).unwrap();
        assert_eq!(alerta.intento_actual, 1);
        assert_eq!(alerta.estado, AlertaEstado::Reintentando);
        assert!(alerta.proximo_reintento.is_some());

        // 2nd retry
        AlertaStateMachine::schedule_retry(&mut alerta).unwrap();
        assert_eq!(alerta.intento_actual, 2);

        // 3rd retry
        AlertaStateMachine::schedule_retry(&mut alerta).unwrap();
        assert_eq!(alerta.intento_actual, 3);

        // 4th retry -> should be Fallida
        AlertaStateMachine::schedule_retry(&mut alerta).unwrap();
        assert_eq!(alerta.estado, AlertaEstado::Fallida);
    }
}