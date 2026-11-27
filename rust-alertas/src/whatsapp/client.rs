use crate::config::{WhatsAppConfig, WhatsAppGlobalConfig};
use anyhow::{Context, Result};
use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use std::time::Duration;
use thiserror::Error;
use tokio::time::sleep;
use tracing::{debug, error, info, warn};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppMessage {
    pub to: String,
    pub template_name: String,
    pub language_code: String,
    pub components: Vec<WhatsAppComponent>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppComponent {
    #[serde(rename = "type")]
    pub component_type: String,
    pub parameters: Vec<WhatsAppParameter>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppParameter {
    #[serde(rename = "type")]
    pub param_type: String,
    pub text: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppResponse {
    pub messages: Vec<WhatsAppMessageResponse>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppMessageResponse {
    pub id: String,
}

/// Error response from WhatsApp API
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppApiError {
    pub error: WhatsAppErrorDetail,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhatsAppErrorDetail {
    pub message: String,
    pub code: Option<u32>,
    #[serde(rename = "type")]
    pub error_type: Option<String>,
    #[serde(rename = "error_subcode")]
    pub error_subcode: Option<u32>,
    #[serde(rename = "fbtrace_id")]
    pub fbtrace_id: Option<String>,
}

#[derive(Debug, thiserror::Error)]
pub enum WhatsAppError {
    #[error("Network error: {0}")]
    Network(#[from] reqwest::Error),
    
    #[error("API error: {status} - {message}")]
    ApiError { status: u16, message: String },
    
    #[error("Rate limited (429): retry after {retry_after_secs} seconds")]
    RateLimited { retry_after_secs: u64 },
    
    #[error("Invalid response: {0}")]
    InvalidResponse(String),
    
    #[error("Template not found or invalid: {0}")]
    TemplateError(String),
    
    #[error("Authentication failed: {0}")]
    AuthError(String),
    
    #[error("Phone number invalid or not registered: {0}")]
    InvalidPhoneNumber(String),
    
    #[error("Max retries exceeded: {0}")]
    MaxRetriesExceeded(String),
}

/// Configuration for retry behavior
#[derive(Debug, Clone)]
pub struct RetryConfig {
    pub max_retries: u32,
    pub base_delay: Duration,
    pub max_delay: Duration,
    pub backoff_multiplier: f32,
}

impl Default for RetryConfig {
    fn default() -> Self {
        Self {
            max_retries: 3,
            base_delay: Duration::from_secs(1),
            max_delay: Duration::from_secs(60),
            backoff_multiplier: 2.0,
        }
    }
}

/// WhatsApp Client for sending template messages via Meta Cloud API
pub struct WhatsAppClient {
    http_client: Client,
    sede_config: WhatsAppConfig,
    global_config: Arc<WhatsAppGlobalConfig>,
    base_url: String,
    retry_config: RetryConfig,
}

impl WhatsAppClient {
    /// Create a new WhatsApp client for a specific sede
    pub fn new(
        sede_config: WhatsAppConfig,
        global_config: Arc<WhatsAppGlobalConfig>,
        http_client: Client,
    ) -> Self {
        let base_url = format!(
            "{}/{}/{}",
            global_config.graph_url.trim_end_matches('/'),
            global_config.api_version.trim_start_matches('/'),
            sede_config.phone_id
        );
        
        WhatsAppClient {
            http_client,
            sede_config,
            global_config,
            base_url,
            retry_config: RetryConfig::default(),
        }
    }

    /// Create a new WhatsApp client with custom retry config
    pub fn with_retry_config(
        sede_config: WhatsAppConfig,
        global_config: Arc<WhatsAppGlobalConfig>,
        http_client: Client,
        retry_config: RetryConfig,
    ) -> Self {
        let base_url = format!(
            "{}/{}/{}",
            global_config.graph_url.trim_end_matches('/'),
            global_config.api_version.trim_start_matches('/'),
            sede_config.phone_id
        );
        
        WhatsAppClient {
            http_client,
            sede_config,
            global_config,
            base_url,
            retry_config,
        }
    }

    /// Send a template message with retry logic and rate limit handling
    pub async fn send_template_message(
        &self,
        to: &str,
        template_name: &str,
        language_code: &str,
        parameters: Vec<WhatsAppParameter>,
    ) -> Result<String, WhatsAppError> {
        let url = format!("{}/messages", self.base_url);

        let components = vec![WhatsAppComponent {
            component_type: "body".to_string(),
            parameters,
        }];

        let message = WhatsAppMessage {
            to: to.to_string(),
            template_name: template_name.to_string(),
            language_code: language_code.to_string(),
            components,
        };

        let mut attempt = 0;
        let mut delay = self.retry_config.base_delay;

        loop {
            attempt += 1;
            debug!(
                "Sending WhatsApp message (attempt {}/{}) to {} using template {}",
                attempt, self.retry_config.max_retries, to, template_name
            );

            let response = self
                .http_client
                .post(&url)
                .bearer_auth(&self.sede_config.access_token)
                .json(&message)
                .send()
                .await;

            match response {
                Ok(resp) => {
                    let status = resp.status();
                    let response_text = resp.text().await?;
                    
                    if status.is_success() {
                        let whatsapp_response: WhatsAppResponse = serde_json::from_str(&response_text)
                            .map_err(|e| WhatsAppError::InvalidResponse(e.to_string()))?;

                        let message_id = whatsapp_response
                            .messages
                            .first()
                            .map(|m| m.id.clone())
                            .ok_or_else(|| WhatsAppError::InvalidResponse("No message ID in response".to_string()))?;

                        info!("WhatsApp message sent successfully: {} (attempt {})", message_id, attempt);
                        return Ok(message_id);
                    }

                    // Handle specific error status codes
                    match status.as_u16() {
                        429 => {
                            // Rate limited - extract retry-after header or use default
                            let retry_after = self.extract_retry_after(&response_text).unwrap_or(60);
                            warn!(
                                "WhatsApp rate limited (429) for template {}: retry after {}s (attempt {})",
                                template_name, retry_after, attempt
                            );
                            
                            if attempt >= self.retry_config.max_retries {
                                return Err(WhatsAppError::MaxRetriesExceeded(
                                    format!("Rate limited after {} attempts", attempt)
                                ));
                            }
                            
                            sleep(Duration::from_secs(retry_after)).await;
                            continue;
                        }
                        400 => {
                            // Check for specific error types
                            if let Ok(api_error) = serde_json::from_str::<WhatsAppApiError>(&response_text) {
                                let error_msg = api_error.error.message;
                                
                                if error_msg.contains("Invalid parameter") || error_msg.contains("template") {
                                    error!("Template error: {}", error_msg);
                                    return Err(WhatsAppError::TemplateError(error_msg));
                                }
                                if error_msg.contains("phone number") || error_msg.contains("recipient") {
                                    error!("Invalid phone number: {}", error_msg);
                                    return Err(WhatsAppError::InvalidPhoneNumber(error_msg));
                                }
                                if error_msg.contains("access token") || error_msg.contains("OAuth") {
                                    error!("Auth error: {}", error_msg);
                                    return Err(WhatsAppError::AuthError(error_msg));
                                }
                            }
                            error!("WhatsApp API error 400: {}", response_text);
                            return Err(WhatsAppError::ApiError { status: 400, message: response_text });
                        }
                        401 | 403 => {
                            error!("WhatsApp auth error: {}", response_text);
                            return Err(WhatsAppError::AuthError(response_text));
                        }
                        500 | 502 | 503 | 504 => {
                            warn!(
                                "WhatsApp server error {} (attempt {}): {}",
                                status, attempt, response_text
                            );
                            if attempt >= self.retry_config.max_retries {
                                return Err(WhatsAppError::ApiError {
                                    status: status.as_u16(),
                                    message: response_text,
                                });
                            }
                        }
                        _ => {
                            error!("WhatsApp API error {}: {}", status, response_text);
                            return Err(WhatsAppError::ApiError {
                                status: status.as_u16(),
                                message: response_text,
                            });
                        }
                    }
                }
                Err(e) => {
                    warn!("Network error sending WhatsApp (attempt {}): {}", attempt, e);
                    if attempt >= self.retry_config.max_retries {
                        return Err(WhatsAppError::Network(e));
                    }
                }
            }

            // Exponential backoff with jitter
            if attempt < self.retry_config.max_retries {
                let jitter = rand::random::<f32>() * 0.3 + 0.85; // 0.85-1.15
                let delay_with_jitter = Duration::from_secs_f32(delay.as_secs_f32() * jitter);
                debug!("Backing off for {:?} before retry", delay_with_jitter);
                sleep(delay_with_jitter).await;
                
                // Increase delay for next attempt
                delay = Duration::from_secs_f32(
                    (delay.as_secs_f32() * self.retry_config.backoff_multiplier)
                        .min(self.retry_config.max_delay.as_secs_f32())
                );
            } else {
                break;
            }
        }

        Err(WhatsAppError::MaxRetriesExceeded(
            format!("Max retries ({}) exceeded", self.retry_config.max_retries)
        ))
    }

    /// Extract retry-after from response headers or body
    fn extract_retry_after(&self, response_text: &str) -> Option<u64> {
        // Try to parse from error response body
        if let Ok(api_error) = serde_json::from_str::<WhatsAppApiError>(response_text) {
            if let Some(subcode) = api_error.error.error_subcode {
                // Subcode 2445020 = rate limit
                if subcode == 2445020 {
                    return Some(60); // Default 60 seconds
                }
            }
        }
        None
    }

    /// Get the phone ID this client is configured for
    pub fn phone_id(&self) -> &str {
        &self.sede_config.phone_id
    }

    /// Get the sede's WhatsApp config
    pub fn sede_config(&self) -> &WhatsAppConfig {
        &self.sede_config
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use wiremock::matchers::{method, path, header, body_json};
    use wiremock::{Mock, MockServer, ResponseTemplate};

    #[tokio::test]
    async fn test_whatsapp_client_creation() {
        let config = WhatsAppConfig {
            phone_id: "123456789".to_string(),
            access_token: "test_token".to_string(),
            api_version: "v18.0".to_string(),
        };
        let global_config = Arc::new(WhatsAppGlobalConfig::default());
        let client = Client::new();
        let whatsapp = WhatsAppClient::new(config.clone(), global_config.clone(), client);
        
        assert!(whatsapp.base_url.contains("v18.0"));
        assert!(whatsapp.base_url.contains("123456789"));
        assert_eq!(whatsapp.phone_id(), "123456789");
    }

    #[tokio::test]
    async fn test_send_template_success() {
        let mock_server = MockServer::start().await;
        
        let config = WhatsAppConfig {
            phone_id: "123456789".to_string(),
            access_token: "test_token".to_string(),
            api_version: "v18.0".to_string(),
        };
        let global_config = Arc::new(WhatsAppGlobalConfig {
            graph_url: mock_server.uri(),
            api_version: "v18.0".to_string(),
            circuit_breaker_max_per_hour_per_sede: 50,
            circuit_breaker_max_per_hour_global: 200,
        });
        let client = Client::new();
        let whatsapp = WhatsAppClient::new(config, global_config, client);

        let response_body = r#"{"messages": [{"id": "wamid.test123"}]}"#;
        
        Mock::given(method("POST"))
            .and(path("/v18.0/123456789/messages"))
            .and(header("Authorization", "Bearer test_token"))
            .respond_with(ResponseTemplate::new(200).set_body_string(response_body))
            .mount(&mock_server)
            .await;

        let params = vec![
            WhatsAppParameter {
                param_type: "text".to_string(),
                text: Some("Juan".to_string()),
            },
        ];

        let result = whatsapp.send_template_message(
            "584121234567",
            "test_template",
            "es",
            params,
        ).await;

        assert!(result.is_ok());
        assert_eq!(result.unwrap(), "wamid.test123");
    }

    #[tokio::test]
    async fn test_send_template_rate_limited() {
        let mock_server = MockServer::start().await;
        
        let config = WhatsAppConfig {
            phone_id: "123456789".to_string(),
            access_token: "test_token".to_string(),
            api_version: "v18.0".to_string(),
        };
        let global_config = Arc::new(WhatsAppGlobalConfig {
            graph_url: mock_server.uri(),
            api_version: "v18.0".to_string(),
            circuit_breaker_max_per_hour_per_sede: 50,
            circuit_breaker_max_per_hour_global: 200,
        });
        let retry_config = RetryConfig {
            max_retries: 2,
            base_delay: Duration::from_millis(10),
            max_delay: Duration::from_secs(1),
            backoff_multiplier: 1.0,
        };
        let client = Client::new();
        let whatsapp = WhatsAppClient::with_retry_config(config, global_config, client, retry_config);

        let rate_limit_response = r#"{"error": {"message": "Rate limit hit", "code": 429, "error_subcode": 2445020}}"#;
        
        Mock::given(method("POST"))
            .and(path("/v18.0/123456789/messages"))
            .respond_with(ResponseTemplate::new(429).set_body_string(rate_limit_response))
            .mount(&mock_server)
            .await;

        let params = vec![
            WhatsAppParameter {
                param_type: "text".to_string(),
                text: Some("Juan".to_string()),
            },
        ];

        let result = whatsapp.send_template_message(
            "584121234567",
            "test_template",
            "es",
            params,
        ).await;

        assert!(result.is_err());
        matches!(result.unwrap_err(), WhatsAppError::MaxRetriesExceeded(_));
    }

    #[tokio::test]
    async fn test_send_template_auth_error() {
        let mock_server = MockServer::start().await;
        
        let config = WhatsAppConfig {
            phone_id: "123456789".to_string(),
            access_token: "invalid_token".to_string(),
            api_version: "v18.0".to_string(),
        };
        let global_config = Arc::new(WhatsAppGlobalConfig {
            graph_url: mock_server.uri(),
            api_version: "v18.0".to_string(),
            circuit_breaker_max_per_hour_per_sede: 50,
            circuit_breaker_max_per_hour_global: 200,
        });
        let client = Client::new();
        let whatsapp = WhatsAppClient::new(config, global_config, client);

        let auth_error = r#"{"error": {"message": "Invalid access token", "code": 401}}"#;
        
        Mock::given(method("POST"))
            .and(path("/v18.0/123456789/messages"))
            .respond_with(ResponseTemplate::new(401).set_body_string(auth_error))
            .mount(&mock_server)
            .await;

        let params = vec![
            WhatsAppParameter {
                param_type: "text".to_string(),
                text: Some("Juan".to_string()),
            },
        ];

        let result = whatsapp.send_template_message(
            "584121234567",
            "test_template",
            "es",
            params,
        ).await;

        assert!(result.is_err());
        matches!(result.unwrap_err(), WhatsAppError::AuthError(_));
    }

    #[tokio::test]
    async fn test_send_template_invalid_phone() {
        let mock_server = MockServer::start().await;
        
        let config = WhatsAppConfig {
            phone_id: "123456789".to_string(),
            access_token: "test_token".to_string(),
            api_version: "v18.0".to_string(),
        };
        let global_config = Arc::new(WhatsAppGlobalConfig {
            graph_url: mock_server.uri(),
            api_version: "v18.0".to_string(),
            circuit_breaker_max_per_hour_per_sede: 50,
            circuit_breaker_max_per_hour_global: 200,
        });
        let client = Client::new();
        let whatsapp = WhatsAppClient::new(config, global_config, client);

        let phone_error = r#"{"error": {"message": "Invalid phone number", "code": 400}}"#;
        
        Mock::given(method("POST"))
            .and(path("/v18.0/123456789/messages"))
            .respond_with(ResponseTemplate::new(400).set_body_string(phone_error))
            .mount(&mock_server)
            .await;

        let params = vec![
            WhatsAppParameter {
                param_type: "text".to_string(),
                text: Some("Juan".to_string()),
            },
        ];

        let result = whatsapp.send_template_message(
            "invalid_phone",
            "test_template",
            "es",
            params,
        ).await;

        assert!(result.is_err());
        matches!(result.unwrap_err(), WhatsAppError::InvalidPhoneNumber(_));
    }
}