use crate::config::Config;
use crate::domain::sede::SedeConfig;
use crate::whatsapp::client::WhatsAppParameter;
use anyhow::{Context, Result};
use moka::future::Cache;
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use std::time::Duration;
use tracing::{debug, error, info, warn};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TemplateConfig {
    pub nombre: String,
    pub language_code: String,
    pub parametros: Vec<String>,
    pub categoria: Option<String>, // "UTILITY", "MARKETING", "AUTHENTICATION"
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct SedeTemplatesResponse {
    templates: Vec<TemplateConfig>,
}

/// Registry for managing WhatsApp templates with per-sede caching
pub struct TemplateRegistry {
    /// Cache of templates per sede_id
    template_cache: Arc<Cache<String, Vec<TemplateConfig>>>,
    /// HTTP client for fetching templates from Django API
    http_client: reqwest::Client,
    /// Base URL for Django internal API
    backend_internal_url: String,
    /// Cache TTL (5 minutes default)
    cache_ttl: Duration,
}

impl TemplateRegistry {
    /// Create a new template registry
    pub fn new(config: &Config) -> Self {
        let template_cache = Cache::builder()
            .max_capacity(200) // Max 200 sedes
            .time_to_live(Duration::from_secs(300)) // 5 minutes TTL
            .build();

        Self {
            template_cache: Arc::new(template_cache),
            http_client: config.http_client.clone(),
            backend_internal_url: config.backend_internal_url.clone(),
            cache_ttl: Duration::from_secs(300),
        }
    }

    /// Create a new template registry with custom cache TTL
    pub fn with_ttl(config: &Config, ttl: Duration) -> Self {
        let template_cache = Cache::builder()
            .max_capacity(200)
            .time_to_live(ttl)
            .build();

        Self {
            template_cache: Arc::new(template_cache),
            http_client: config.http_client.clone(),
            backend_internal_url: config.backend_internal_url.clone(),
            cache_ttl: ttl,
        }
    }

    /// Get a template by name for a specific sede
    pub async fn get_template(&self, sede_id: &str, template_name: &str) -> Option<TemplateConfig> {
        let templates = self.get_sede_templates(sede_id).await?;
        templates.into_iter().find(|t| t.nombre == template_name)
    }

    /// Get all templates for a sede (from cache or Django API)
    pub async fn get_sede_templates(&self, sede_id: &str) -> Option<Vec<TemplateConfig>> {
        // Try cache first
        if let Some(cached) = self.template_cache.get(sede_id).await {
            debug!("Template cache hit for sede: {}", sede_id);
            return Some(cached);
        }

        // Fetch from Django API
        debug!("Template cache miss for sede: {}, fetching from Django API", sede_id);
        match self.fetch_templates_from_django(sede_id).await {
            Ok(templates) => {
                info!("Fetched {} templates for sede {} from Django API", templates.len(), sede_id);
                self.template_cache.insert(sede_id.to_string(), templates.clone()).await;
                Some(templates)
            }
            Err(e) => {
                error!("Failed to fetch templates for sede {}: {}", sede_id, e);
                None
            }
        }
    }

    /// Fetch templates for a sede from Django internal API
    async fn fetch_templates_from_django(&self, sede_id: &str) -> Result<Vec<TemplateConfig>> {
        let url = format!(
            "{}/api/internal/sedes/{}/whatsapp-templates/",
            self.backend_internal_url.trim_end_matches('/'),
            sede_id
        );

        let response = self
            .http_client
            .get(&url)
            .send()
            .await
            .with_context(|| format!("Failed to fetch templates for sede {}", sede_id))?;

        if !response.status().is_success() {
            let status = response.status();
            let text = response.text().await.unwrap_or_default();
            anyhow::bail!("Django API error {}: {}", status, text);
        }

        let sede_templates: SedeTemplatesResponse = response
            .json()
            .await
            .with_context(|| format!("Failed to parse templates response for sede {}", sede_id))?;

        // Validate templates
        let validated: Vec<TemplateConfig> = sede_templates
            .templates
            .into_iter()
            .filter(|t| self.validate_template(t))
            .collect();

        Ok(validated)
    }

    /// Validate a template has required fields
    fn validate_template(&self, template: &TemplateConfig) -> bool {
        if template.nombre.is_empty() {
            warn!("Template missing nombre, skipping");
            return false;
        }
        if template.language_code.is_empty() {
            warn!("Template '{}' missing language_code, skipping", template.nombre);
            return false;
        }
        if template.parametros.is_empty() {
            warn!("Template '{}' has no parameters, skipping", template.nombre);
            return false;
        }
        // Ensure category is UTILITY for our use case
        if let Some(cat) = &template.categoria {
            if cat != "UTILITY" {
                warn!("Template '{}' has category '{}', expected UTILITY", template.nombre, cat);
                // Don't reject, just warn
            }
        }
        true
    }

    /// Register/refresh templates for a sede (called when sede config is loaded)
    pub async fn register_sede_templates(&self, sede: &SedeConfig) -> Result<()> {
        info!("Registering/refreshing WhatsApp templates for sede: {}", sede.nombre);
        
        // Invalidate cache to force refresh
        self.template_cache.invalidate(&sede.id).await;
        
        // Fetch and cache
        let _ = self.get_sede_templates(&sede.id).await;
        
        Ok(())
    }

    /// Build message parameters for a template with validation
    pub async fn build_message_parameters(
        &self,
        sede_id: &str,
        template_name: &str,
        visitante_nombre: &str,
        sede_nombre: &str,
        tiempo_transcurrido: &str,
        intento: Option<u32>,
    ) -> Result<Vec<WhatsAppParameter>> {
        let template = self
            .get_template(sede_id, template_name)
            .await
            .ok_or_else(|| anyhow::anyhow!("Template not found: {} for sede {}", template_name, sede_id))?;

        // Validate required parameters
        self.validate_parameters(&template, visitante_nombre, sede_nombre, tiempo_transcurrido, intento)?;

        let mut parameters = Vec::with_capacity(template.parametros.len());

        for (idx, param_template) in template.parametros.iter().enumerate() {
            let value = match idx {
                0 => visitante_nombre.to_string(),      // {{1}} - Visitante nombre
                1 => sede_nombre.to_string(),            // {{2}} - Sede nombre
                2 => tiempo_transcurrido.to_string(),    // {{3}} - Tiempo transcurrido
                3 => intento.map(|i| i.to_string()).unwrap_or_else(|| "1".to_string()), // {{4}} - Número de reintento
                _ => {
                    warn!("Template '{}' has more parameters ({}) than expected, using empty string", template_name, template.parametros.len());
                    String::new()
                }
            };

            parameters.push(WhatsAppParameter {
                param_type: "text".to_string(),
                text: Some(value),
            });
        }

        Ok(parameters)
    }

    /// Validate that all required parameter values are provided
    fn validate_parameters(
        &self,
        template: &TemplateConfig,
        visitante_nombre: &str,
        sede_nombre: &str,
        tiempo_transcurrido: &str,
        intento: Option<u32>,
    ) -> Result<()> {
        if visitante_nombre.trim().is_empty() {
            anyhow::bail!("visitante_nombre is required but empty");
        }
        if sede_nombre.trim().is_empty() {
            anyhow::bail!("sede_nombre is required but empty");
        }
        if tiempo_transcurrido.trim().is_empty() {
            anyhow::bail!("tiempo_transcurrido is required but empty");
        }
        
        // Check if template expects intento parameter (4th parameter)
        if template.parametros.len() > 3 && intento.is_none() {
            anyhow::bail!("Template '{}' requires intento parameter but none provided", template.nombre);
        }

        Ok(())
    }

    /// Invalidate cache for a specific sede
    pub async fn invalidate_sede(&self, sede_id: &str) {
        self.template_cache.invalidate(sede_id).await;
        debug!("Invalidated template cache for sede: {}", sede_id);
    }

    /// Clear all template caches
    pub async fn invalidate_all(&self) {
        self.template_cache.invalidate_all();
        info!("Invalidated all template caches");
    }

    /// Get cache stats for monitoring
    pub fn cache_stats(&self) -> CacheStats {
        CacheStats {
            entry_count: self.template_cache.entry_count(),
            weighted_size: self.template_cache.weighted_size(),
        }
    }
}

/// Cache statistics for monitoring
#[derive(Debug, Clone, serde::Serialize)]
pub struct CacheStats {
    pub entry_count: u64,
    pub weighted_size: u64,
}

impl Default for TemplateRegistry {
    fn default() -> Self {
        // This default is only for tests - in production use TemplateRegistry::new(&config)
        let template_cache = Cache::builder()
            .max_capacity(10)
            .time_to_live(Duration::from_secs(60))
            .build();

        Self {
            template_cache: Arc::new(template_cache),
            http_client: reqwest::Client::new(),
            backend_internal_url: "http://localhost:8000".to_string(),
            cache_ttl: Duration::from_secs(60),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use wiremock::matchers::{method, path};
    use wiremock::{Mock, MockServer, ResponseTemplate};

    #[tokio::test]
    async fn test_template_registry_default() {
        let registry = TemplateRegistry::default();
        let template = registry.get_template("test-sede", "alerta_carnets_no_devueltos").await;
        assert!(template.is_none()); // No cache, no Django API
    }

    #[tokio::test]
    async fn test_build_message_parameters() {
        let registry = TemplateRegistry::default();
        
        // Manually insert a template for testing
        let template = TemplateConfig {
            nombre: "alerta_carnets_no_devueltos".to_string(),
            language_code: "es".to_string(),
            parametros: vec!["{{1}}".to_string(), "{{2}}".to_string(), "{{3}}".to_string()],
            categoria: Some("UTILITY".to_string()),
        };
        registry.template_cache.insert("test-sede".to_string(), vec![template]).await;

        let params = registry
            .build_message_parameters(
                "test-sede",
                "alerta_carnets_no_devueltos",
                "Juan Pérez",
                "Sede Central",
                "2 horas",
                None,
            )
            .await
            .unwrap();

        assert_eq!(params.len(), 3);
        assert_eq!(params[0].text, Some("Juan Pérez".to_string()));
        assert_eq!(params[1].text, Some("Sede Central".to_string()));
        assert_eq!(params[2].text, Some("2 horas".to_string()));
    }

    #[tokio::test]
    async fn test_build_message_parameters_with_intento() {
        let registry = TemplateRegistry::default();
        
        let template = TemplateConfig {
            nombre: "alerta_carnets_no_devueltos_recordatorio".to_string(),
            language_code: "es".to_string(),
            parametros: vec![
                "{{1}}".to_string(), 
                "{{2}}".to_string(), 
                "{{3}}".to_string(),
                "{{4}}".to_string(),
            ],
            categoria: Some("UTILITY".to_string()),
        };
        registry.template_cache.insert("test-sede".to_string(), vec![template]).await;

        let params = registry
            .build_message_parameters(
                "test-sede",
                "alerta_carnets_no_devueltos_recordatorio",
                "Juan Pérez",
                "Sede Central",
                "2 horas",
                Some(2),
            )
            .await
            .unwrap();

        assert_eq!(params.len(), 4);
        assert_eq!(params[3].text, Some("2".to_string()));
    }

    #[tokio::test]
    async fn test_validate_parameters_missing_intento() {
        let registry = TemplateRegistry::default();
        
        let template = TemplateConfig {
            nombre: "alerta_carnets_no_devueltos_recordatorio".to_string(),
            language_code: "es".to_string(),
            parametros: vec![
                "{{1}}".to_string(), 
                "{{2}}".to_string(), 
                "{{3}}".to_string(),
                "{{4}}".to_string(),
            ],
            categoria: Some("UTILITY".to_string()),
        };
        registry.template_cache.insert("test-sede".to_string(), vec![template]).await;

        let result = registry
            .build_message_parameters(
                "test-sede",
                "alerta_carnets_no_devueltos_recordatorio",
                "Juan Pérez",
                "Sede Central",
                "2 horas",
                None, // Missing intento
            )
            .await;

        assert!(result.is_err());
        assert!(result.unwrap_err().to_string().contains("requires intento parameter"));
    }

    #[tokio::test]
    async fn test_fetch_templates_from_django() {
        let mock_server = MockServer::start().await;
        
        let config = Config {
            redis_url: "redis://localhost:6379".to_string(),
            backend_internal_url: mock_server.uri(),
            worker_tick_interval_sec: 5,
            batch_size: 50,
            max_concurrent_alertas: 20,
            log_level: "info".to_string(),
            whatsapp: crate::config::WhatsAppGlobalConfig::default(),
            sede_config_cache: Arc::new(Cache::builder().max_capacity(10).build()),
            http_client: reqwest::Client::new(),
        };
        
        let registry = TemplateRegistry::new(&config);

        let response_body = r#"{
            "templates": [
                {
                    "nombre": "alerta_carnets_no_devueltos",
                    "language_code": "es",
                    "parametros": ["{{1}}", "{{2}}", "{{3}}"],
                    "categoria": "UTILITY"
                },
                {
                    "nombre": "alerta_carnets_no_devueltos_recordatorio",
                    "language_code": "es",
                    "parametros": ["{{1}}", "{{2}}", "{{3}}", "{{4}}"],
                    "categoria": "UTILITY"
                }
            ]
        }"#;
        
        Mock::given(method("GET"))
            .and(path("/api/internal/sedes/test-sede/whatsapp-templates/"))
            .respond_with(ResponseTemplate::new(200).set_body_string(response_body))
            .mount(&mock_server)
            .await;

        let templates = registry.get_sede_templates("test-sede").await.unwrap();
        assert_eq!(templates.len(), 2);
        assert_eq!(templates[0].nombre, "alerta_carnets_no_devueltos");
        assert_eq!(templates[1].nombre, "alerta_carnets_no_devueltos_recordatorio");
    }

    #[tokio::test]
    async fn test_template_cache_ttl() {
        let mock_server = MockServer::start().await;
        
        let config = Config {
            redis_url: "redis://localhost:6379".to_string(),
            backend_internal_url: mock_server.uri(),
            worker_tick_interval_sec: 5,
            batch_size: 50,
            max_concurrent_alertas: 20,
            log_level: "info".to_string(),
            whatsapp: crate::config::WhatsAppGlobalConfig::default(),
            sede_config_cache: Arc::new(Cache::builder().max_capacity(10).build()),
            http_client: reqwest::Client::new(),
        };
        
        let registry = TemplateRegistry::with_ttl(&config, Duration::from_millis(100));

        let response_body = r#"{"templates": [{"nombre": "test", "language_code": "es", "parametros": ["{{1}}"], "categoria": "UTILITY"}]}"#;
        
        Mock::given(method("GET"))
            .and(path("/api/internal/sedes/test-sede/whatsapp-templates/"))
            .respond_with(ResponseTemplate::new(200).set_body_string(response_body))
            .mount(&mock_server)
            .await;

        // First call - fetches from Django
        let templates1 = registry.get_sede_templates("test-sede").await.unwrap();
        assert_eq!(templates1.len(), 1);

        // Second call - should use cache
        let templates2 = registry.get_sede_templates("test-sede").await.unwrap();
        assert_eq!(templates2.len(), 1);

        // Wait for cache to expire
        tokio::time::sleep(Duration::from_millis(150)).await;

        // Third call - should fetch again
        let templates3 = registry.get_sede_templates("test-sede").await.unwrap();
        assert_eq!(templates3.len(), 1);
    }
}