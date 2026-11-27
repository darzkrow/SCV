# 🏷️ Análisis de Preparación White-Label (Multi-Institución)
## SCGV - Sistema de Control y Gestión de Visitantes

**Objetivo:** Evaluar y documentar qué se requiere para que la plataforma pueda desplegarse como solución white-label en **cualquier institución** (universidades, hospitales, corporaciones, gobiernos, etc.) manteniendo un solo código base y deployment.

**Estado Actual:** 🟡 **Arquitectura Multi-Tenant Lista** | **Configuración White-Label Parcial** | **Onboarding Automatizado Faltante**

---

## 1. Madurez White-Label por Capa

| Capa | Estado | % Listo | Gaps Principales |
|------|--------|---------|------------------|
| **Datos / Tenancy** | ✅ Sólido | 95% | Solo falta `OrganizacionConfig` model |
| **Aislamiento / Seguridad** | ✅ Robusto | 100% | RLS + Middleware + RBAC listos |
| **Backend API** | 🟡 Parcial | 40% | Endpoints operativos incompletos |
| **Configuración Dinámica** | 🟡 Base lista | 60% | `ConfiguracionSede` JSONB existe; falta nivel Org |
| **Frontend / Branding** | ❌ No iniciado | 0% | Hardcoded Hidroven; sin theming engine |
| **Plantillas WhatsApp** | 🟡 Diseño listo | 30% | Modelo soporta; falta gestión por org |
| **Dominios / TLS** | ❌ No iniciado | 0% | Nginx genérico; sin ACME/wildcard |
| **Onboarding / Provisioning** | ❌ No iniciado | 0% | Solo manual via Django Admin |
| **i18n / Localización** | ❌ Hardcoded VE | 10% | Solo `es-VE`, timezone Caracas, DNI VE |
| **Documentación / API** | 🟡 Parcial | 50% | OpenAPI existe; sin ejemplos white-label |

---

## 2. Gaps Críticos para White-Label Real

### 2.1 Modelo de Configuración por Organización (REQUERIDO)
```python
# apps/tenants/models.py - AÑADIR
class OrganizacionConfig(UUIDModel):
    """Configuración white-label a nivel organización (tenant raíz)"""
    organizacion = models.OneToOneField(
        Organizacion, on_delete=models.CASCADE, related_name='configuracion_wl'
    )
    
    # === BRANDING ===
    nombre_corto = models.CharField(max_length=50, help_text="Nombre visible en UI header")
    nombre_completo = models.CharField(max_length=150, help_text="Razón social legal")
    logo_url = models.URLField(blank=True, help_text="Logo SVG/PNG transparente, máx 200KB")
    favicon_url = models.URLField(blank=True)
    color_primario = models.CharField(max_length=7, default='#1E3A8A', help_text="Hex #RRGGBB")
    color_secundario = models.CharField(max_length=7, default='#3B82F6')
    color_acento = models.CharField(max_length=7, default='#10B981')
    color_fondo = models.CharField(max_length=7, default='#F8FAFC')
    color_texto = models.CharField(max_length=7, default='#1E293B')
    fuente_url = models.URLField(blank=True, help_text="Google Fonts o self-hosted")
    
    # === DOMINIO PERSONALIZADO ===
    dominio_personalizado = models.CharField(
        max_length=100, blank=True, unique=True,
        help_text="Ej: visitantes.universidad.edu.ve | Requiere DNS CNAME + TLS"
    )
    subdominio_default = models.CharField(
        max_length=50, blank=True,
        help_text="Subdominio en plataforma principal: cliente.scgv.gob.ve"
    )
    
    # === LEGAL / COMPLIANCE ===
    pais_codigo_iso = models.CharField(max_length=2, default='VE', help_text="ISO 3166-1 alpha-2")
    zona_horaria_default = models.CharField(max_length=50, default='America/Caracas')
    formato_hora_12h = models.BooleanField(default=True)
    idiomas_soportados = models.JSONField(default=list, help_text="['es-VE', 'en-US', 'pt-BR']")
    idioma_default = models.CharField(max_length=10, default='es-VE')
    
    # Tipos de documento válidos por país (ej: VE=V/E/J/G/P, CO=CC/CE/PA, MX=INE/RFC)
    tipos_documento_validos = models.JSONField(
        default=dict, 
        help_text='{"V": "Venezolano", "E": "Extranjero", "P": "Pasaporte"}'
    )
    regex_documento_por_tipo = models.JSONField(
        default=dict,
        help_text='{"V": "^V-\\d{7,8}$", "P": "^P-[A-Z0-9]{6,9}$"}'
    )
    prefijos_telefono_permitidos = models.JSONField(
        default=list, help_text='["+58", "+1", "+34"]'
    )
    
    # === RETENCIÓN DE DATOS ===
    retencion_fotos_dias = models.PositiveIntegerField(default=365)
    retencion_visitas_dias = models.PositiveIntegerField(default=2555)  # 7 años
    retencion_auditoria_dias = models.PositiveIntegerField(default=2555)
    anonimizar_despues_retencion = models.BooleanField(default=True)
    
    # === LÍMITES OPERATIVOS ===
    max_visitas_dia_por_sede = models.PositiveIntegerField(default=1000)
    max_carnets_por_sede = models.PositiveIntegerField(default=500)
    tiempo_gracia_alerta_minutos = models.PositiveIntegerField(default=60)
    max_intentos_whatsapp = models.PositiveIntegerField(default=3)
    
    # === INTEGRACIONES ===
    webhook_urls = models.JSONField(default=dict, help_text='{"visita_creada": "https://...", "checkin": "https://..."}')
    api_keys_externas = models.JSONField(default=dict, blank=True)  # Cifradas
    
    # === METADATA ===
    actualizado_en = models.DateTimeField(auto_now=True)
    actualizado_por = models.ForeignKey('Usuario', on_delete=models.SET_NULL, null=True, related_name='+')

    class Meta:
        db_table = 'organizacion_config'
        verbose_name = 'Configuración White-Label Organización'
```

### 2.2 Resolución de Configuración en Cascada
```python
# apps/core/config_resolver.py - NUEVO
from functools import lru_cache
from apps.tenants.models import OrganizacionConfig, ConfiguracionSede

class ConfigResolver:
    """
    Resuelve configuración en orden de prioridad:
    1. Sede (ConfiguracionSede) - Override operativo
    2. Organización (OrganizacionConfig) - Defaults white-label
    3. Hardcoded Fallback - Último recurso
    """
    
    @classmethod
    @lru_cache(maxsize=128)
    def get_org_config(cls, organizacion_id: str) -> dict:
        try:
            config = OrganizacionConfig.objects.select_related('organizacion').get(
                organizacion_id=organizacion_id
            )
            return {
                'branding': {
                    'nombre_corto': config.nombre_corto,
                    'nombre_completo': config.nombre_completo,
                    'logo_url': config.logo_url,
                    'favicon_url': config.favicon_url,
                    'colores': {
                        'primario': config.color_primario,
                        'secundario': config.color_secundario,
                        'acento': config.color_acento,
                        'fondo': config.color_fondo,
                        'texto': config.color_texto,
                    },
                    'fuente_url': config.fuente_url,
                },
                'dominio': {
                    'personalizado': config.dominio_personalizado,
                    'subdominio': config.subdominio_default,
                },
                'localizacion': {
                    'pais': config.pais_codigo_iso,
                    'timezone': config.zona_horaria_default,
                    'hora_12h': config.formato_hora_12h,
                    'idiomas': config.idiomas_soportados,
                    'idioma_default': config.idioma_default,
                    'tipos_documento': config.tipos_documento_validos,
                    'regex_documento': config.regex_documento_por_tipo,
                    'prefijos_telefono': config.prefijos_telefono_permitidos,
                },
                'retencion': {
                    'fotos_dias': config.retencion_fotos_dias,
                    'visitas_dias': config.retencion_visitas_dias,
                    'auditoria_dias': config.retencion_auditoria_dias,
                    'anonimizar': config.anonimizar_despues_retencion,
                },
                'limites': {
                    'max_visitas_dia': config.max_visitas_dia_por_sede,
                    'max_carnets': config.max_carnets_por_sede,
                    'tiempo_gracia_min': config.tiempo_gracia_alerta_minutos,
                    'max_intentos_wa': config.max_intentos_whatsapp,
                },
                'integraciones': {
                    'webhooks': config.webhook_urls,
                },
            }
        except OrganizacionConfig.DoesNotExist:
            return cls._fallback_config()
    
    @classmethod
    def get_sede_config(cls, sede_id: str, clave: str, default=None):
        """Override a nivel sede (JSONB)"""
        try:
            config = ConfiguracionSede.objects.get(sede_id=sede_id, clave=clave)
            return config.valor
        except ConfiguracionSede.DoesNotExist:
            return default
    
    @classmethod
    def get_effective_config(cls, sede_id: str) -> dict:
        """Configuración efectiva combinada para una sede"""
        from apps.tenants.models import Sede
        sede = Sede.objects.select_related('organizacion').get(id=sede_id)
        org_config = cls.get_org_config(str(sede.organizacion_id))
        
        # Overrides de sede (claves conocidas)
        sede_overrides = {}
        for clave in ['tiempo_gracia_minutos', 'plantilla_whatsapp', 'phone_id_whatsapp', 
                      'token_whatsapp', 'retencion_fotos_dias', 'max_visitas_dia']:
            val = cls.get_sede_config(sede_id, clave)
            if val is not None:
                sede_overrides[clave] = val
        
        return {
            **org_config,
            'sede_overrides': sede_overrides,
            'sede_codigo': sede.codigo,
            'sede_nombre': sede.nombre,
        }
    
    @staticmethod
    def _fallback_config() -> dict:
        return {
            'branding': {'nombre_corto': 'SCGV', 'colores': {'primario': '#1E3A8A'}},
            'localizacion': {'pais': 'VE', 'timezone': 'America/Caracas', 'hora_12h': True},
            'retencion': {'fotos_dias': 365},
        }
```

### 2.3 Frontend Theming Engine (Arquitectura)
```typescript
// frontend/src/contexts/ThemeContext.tsx
interface BrandingConfig {
  nombre_corto: string;
  nombre_completo: string;
  logo_url: string;
  favicon_url: string;
  colores: {
    primario: string;
    secundario: string;
    acento: string;
    fondo: string;
    texto: string;
  };
  fuente_url: string;
}

interface ThemeContextValue {
  branding: BrandingConfig | null;
  loading: boolean;
  applyTheme: () => void;
}

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [branding, setBranding] = useState<BrandingConfig | null>(null);
  const [loading, setLoading] = useState(true);
  
  // Cargar config al iniciar (desde API /api/org/branding/ o localStorage cache)
  useEffect(() => {
    const loadBranding = async () => {
      try {
        // 1. Intentar desde localStorage (cache 24h)
        const cached = localStorage.getItem('scgv_branding');
        const cacheTime = localStorage.getItem('scgv_branding_ts');
        if (cached && cacheTime && Date.now() - parseInt(cacheTime) < 24*60*60*1000) {
          setBranding(JSON.parse(cached));
          setLoading(false);
          return;
        }
        
        // 2. Fetch desde API (endpoint público sin auth para branding básico)
        const response = await fetch(`${import.meta.env.VITE_API_BASE_URL}/org/branding/`, {
          headers: { 'X-Subdomain': window.location.hostname.split('.')[0] }
        });
        if (response.ok) {
          const data = await response.json();
          setBranding(data.branding);
          localStorage.setItem('scgv_branding', JSON.stringify(data.branding));
          localStorage.setItem('scgv_branding_ts', Date.now().toString());
        }
      } catch (e) {
        console.warn('Branding load failed, using defaults', e);
      } finally {
        setLoading(false);
      }
    };
    loadBranding();
  }, []);
  
  // Aplicar variables CSS custom properties al document root
  const applyTheme = useCallback(() => {
    if (!branding) return;
    const root = document.documentElement;
    root.style.setProperty('--color-primary', branding.colores.primario);
    root.style.setProperty('--color-secondary', branding.colores.secundario);
    root.style.setProperty('--color-accent', branding.colores.acento);
    root.style.setProperty('--color-background', branding.colores.fondo);
    root.style.setProperty('--color-text', branding.colores.texto);
    if (branding.fuente_url) {
      root.style.setProperty('--font-family', `var(--font-custom), ${branding.fuente_url}`);
    }
    // Favicon dinámico
    if (branding.favicon_url) {
      const link = document.querySelector("link[rel~='icon']") as HTMLLinkElement;
      if (link) link.href = branding.favicon_url;
    }
    // Título página
    document.title = `${branding.nombre_corto} - SCGV`;
  }, [branding]);
  
  useEffect(() => { applyTheme(); }, [applyTheme]);
  
  return (
    <ThemeContext.Provider value={{ branding, loading, applyTheme }}>
      {children}
    </ThemeContext.Provider>
  );
};

// CSS Variables en index.css
:root {
  --color-primary: #1E3A8A;
  --color-secondary: #3B82F6;
  --color-accent: #10B981;
  --color-background: #F8FAFC;
  --color-text: #1E293B;
  --font-custom: 'Inter', system-ui, sans-serif;
}

.btn-primary { background: var(--color-primary); color: white; }
.btn-secondary { background: var(--color-secondary); color: white; }
.header-logo { content: var(--logo-url); }
```

---

## 3. Plantillas WhatsApp por Organización

### 3.1 Modelo y Gestión
```python
# apps/alerts/models.py - EXTENDER
class PlantillaWhatsApp(UUIDModel):
    """Plantillas Meta WhatsApp aprobadas por organización"""
    organizacion = models.ForeignKey('tenants.Organizacion', on_delete=models.CASCADE, related_name='plantillas_whatsapp')
    nombre = models.CharField(max_length=80, help_text="Nombre interno: 'recordatorio_carnet_4h'")
    nombre_meta = models.CharField(max_length=100, help_text="Nombre exacto aprobado en Meta Business Manager")
    categoria = models.CharField(max_length=20, choices=[('UTILITY', 'Utility'), ('MARKETING', 'Marketing')], default='UTILITY')
    idioma = models.CharField(max_length=10, default='es_VE')
    componentes = models.JSONField(help_text="Estructura componentes Meta: header, body, buttons")
    variables_esperadas = models.JSONField(help_text="Lista de variables: ['nombre', 'carnet', 'sede', 'telefono_contacto']")
    activa = models.BooleanField(default=True)
    creada_por = models.ForeignKey('tenants.Usuario', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['organizacion', 'nombre'], name='uq_plantilla_org_nombre')
        ]

# En ConfiguracionSede - referencia a plantilla
# clave = 'plantilla_whatsapp_recordatorio' -> valor = {"plantilla_id": "uuid", "variables_map": {...}}
```

### 3.2 Renderizado Seguro en Rust Worker
```rust
// rust-alertas/src/whatsapp/templates.rs
use serde_json::Value;
use std::collections::HashMap;

pub fn render_template(
    template: &WhatsAppTemplate,
    variables: &HashMap<String, String>,
) -> Result<Vec<Value>, TemplateError> {
    let mut components = Vec::new();
    
    for component in &template.componentes {
        let mut rendered = component.clone();
        
        // Reemplazar variables en text components
        if let Some(text) = rendered.get_mut("text").and_then(|v| v.as_str()) {
            let mut result = text.to_string();
            for (key, value) in variables {
                // Sanitizar: solo alfanumérico + espacios + puntuación básica
                let safe_value = sanitize_whatsapp_param(value);
                result = result.replace(&format!("{{{{{}}}}}", key), &safe_value);
            }
            rendered["text"] = Value::String(result);
        }
        
        components.push(rendered);
    }
    
    Ok(components)
}

fn sanitize_whatsapp_param(input: &str) -> String {
    // WhatsApp template params: max 1024 chars, no newlines, no control chars
    input
        .chars()
        .filter(|c| c.is_alphanumeric() || " .,-_()[]{}@:+/".contains(*c))
        .take(1024)
        .collect()
}
```

---

## 4. Dominios Personalizados y TLS Automatizado

### 4.1 Arquitectura Nginx + ACME
```nginx
# docker/nginx/nginx.conf - TEMPLATE DINÁMICO (generado por entrypoint)
# Se genera en runtime basado en OrganizacionConfig.dominio_personalizado

# Map para routing por host
map $host $org_upstream {
    default backend;
    # Generado dinámicamente:
    # "visitantes.cliente1.com" backend_cliente1;
    # "visitantes.cliente2.com" backend_cliente2;
}

# Server block genérico para dominios personalizados
server {
    listen 443 ssl http2;
    server_name _;  # Catch-all para dominios personalizados
    
    # Certificados generados por ACME (Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/$host/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$host/privkey.pem;
    
    # ... config SSL estándar ...
    
    location /api/ {
        proxy_pass http://$org_upstream;
        # ... headers ...
    }
    
    location / {
        proxy_pass http://frontend;
        # ... headers ...
    }
}
```

### 4.2 EntryPoint Dinámico para Certificados
```bash
# docker/nginx/entrypoint.sh - NUEVO
#!/bin/sh
set -e

echo "==> [Nginx] Generando configuración para dominios personalizados..."

# 1. Consultar API Django para obtener dominios configurados
DOMAINS=$(curl -s -H "Authorization: Bearer $NGINX_CONFIG_TOKEN" \
    http://backend:8000/api/internal/nginx/domains/ | jq -r '.[]')

# 2. Generar map block
cat > /etc/nginx/conf.d/domains_map.conf <<EOF
map \$host \$org_upstream {
    default backend;
EOF

for domain in $DOMAINS; do
    echo "    \"$domain\" backend;" >> /etc/nginx/conf.d/domains_map.conf
done

echo "}" >> /etc/nginx/conf.d/domains_map.conf

# 3. Solicitar/renovar certificados Let's Encrypt (certbot)
for domain in $DOMAINS; do
    if [ ! -f "/etc/letsencrypt/live/$domain/fullchain.pem" ]; then
        echo "==> [Nginx] Solicitando certificado para $domain..."
        certbot certonly --nginx -d "$domain" --non-interactive --agree-tos -m "admin@$domain" || true
    fi
done

# 4. Renovación automática cron
echo "0 3 * * * certbot renew --quiet && nginx -s reload" > /etc/crontabs/root
crond

# 5. Iniciar Nginx
exec nginx -g "daemon off;"
```

---

## 5. Onboarding Automatizado (Self-Service)

### 5.1 API de Provisioning
```python
# apps/tenants/views_onboarding.py - NUEVO
class OrganizacionOnboardingView(APIView):
    """
    POST /api/onboarding/organizacion/
    Permite creación autónoma de tenant (white-label self-service)
    Requiere: API Key de plataforma o invitation token
    """
    permission_classes = [HasPlatformAPIKey]  # Custom permission
    
    def post(self, request):
        serializer = OrganizacionOnboardingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        with transaction.atomic():
            # 1. Crear Organización
            org = Organizacion.objects.create(
                nombre=serializer.validated_data['nombre_completo'],
                rif=serializer.validated_data['rif'],
            )
            
            # 2. Crear Config White-Label
            OrganizacionConfig.objects.create(
                organizacion=org,
                nombre_corto=serializer.validated_data['nombre_corto'],
                nombre_completo=serializer.validated_data['nombre_completo'],
                dominio_personalizado=serializer.validated_data.get('dominio_personalizado', ''),
                subdominio_default=serializer.validated_data.get('subdominio', ''),
                pais_codigo_iso=serializer.validated_data.get('pais', 'VE'),
                zona_horaria_default=serializer.validated_data.get('timezone', 'America/Caracas'),
                idiomas_soportados=serializer.validated_data.get('idiomas', ['es-VE']),
                tipos_documento_validos=serializer.validated_data.get('tipos_documento', {}),
                regex_documento_por_tipo=serializer.validated_data.get('regex_documento', {}),
                prefijos_telefono_permitidos=serializer.validated_data.get('prefijos_telefono', ['+58']),
            )
            
            # 3. Crear Sede Inicial
            sede = Sede.objects.create(
                organizacion=org,
                codigo=serializer.validated_data.get('sede_codigo', 'PRN'),
                nombre=serializer.validated_data.get('sede_nombre', 'Sede Principal'),
                direccion=serializer.validated_data['direccion'],
                ciudad=serializer.validated_data['ciudad'],
                estado=serializer.validated_data['estado'],
                timezone=serializer.validated_data.get('timezone', 'America/Caracas'),
            )
            
            # 4. Crear Departamento Default
            dept = Departamento.objects.create(
                sede=sede,
                codigo='GEN',
                nombre='General',
                activo=True
            )
            
            # 5. Crear Usuario Admin Inicial
            admin_user = Usuario.objects.create_user(
                username=serializer.validated_data['admin_username'],
                email=serializer.validated_data['admin_email'],
                password=serializer.validated_data['admin_password'],
                nombre_completo=serializer.validated_data['admin_nombre'],
                organizacion=org,
                rol_global='admin_sede',  # Admin de su sede
            )
            UsuarioSede.objects.create(
                usuario=admin_user,
                sede=sede,
                rol='admin_sede'
            )
            
            # 6. Crear Lote Inicial de Carnets (configurable)
            cantidad_carnets = serializer.validated_data.get('carnets_iniciales', 100)
            carnets = [
                Carnet(sede=sede, numero=f"{n:04d}", estado='DISPONIBLE', activo=True)
                for n in range(1, cantidad_carnets + 1)
            ]
            Carnet.objects.bulk_create(carnets)
            
            # 7. Configuración Sede Default
            ConfiguracionSede.objects.bulk_create([
                ConfiguracionSede(sede=sede, clave='tiempo_gracia_minutos', valor=60),
                ConfiguracionSede(sede=sede, clave='retencion_fotos_dias', valor=365),
            ])
            
            # 8. Generar credenciales API para integraciones
            api_key = generate_api_key()
            PlatformAPIKey.objects.create(
                organizacion=org,
                nombre='Integración Inicial',
                key_hash=hash_api_key(api_key),
                activa=True
            )
        
        # Auditoría
        log_audit(None, 'ORG_ONBOARDING', 'Organizacion', str(org.id),
                  datos_nuevos={'nombre': org.nombre, 'sede_inicial': sede.codigo})
        
        return Response({
            "data": {
                "organizacion_id": str(org.id),
                "sede_id": str(sede.id),
                "admin_usuario": admin_user.username,
                "api_key": api_key,  # Solo se muestra UNA vez
                "login_url": f"https://{sede.codigo}.scgv.gob.ve" if not org.configuracion_wl.dominio_personalizado else f"https://{org.configuracion_wl.dominio_personalizado}",
                "instrucciones": [
                    "Guarde la API Key de forma segura. No se volverá a mostrar.",
                    "Configure DNS CNAME para su dominio personalizado si aplica.",
                    "Acceda a la URL de login con las credenciales del admin.",
                    "Configure plantillas WhatsApp en Meta Business Manager.",
                    "Suba logo y personalice colores en Configuración > Branding."
                ]
            }
        }, status=201)
```

---

## 6. Internacionalización (i18n) Completa

### 6.1 Estructura de Traducciones
```
frontend/
├── public/
│   └── locales/
│       ├── es-VE/
│       │   ├── common.json
│       │   ├── reception.json
│       │   ├── security.json
│       │   └── admin.json
│       ├── en-US/
│       │   └── ...
│       └── pt-BR/
│           └── ...
```

### 6.2 Backend i18n para Mensajes Sistema
```python
# apps/core/i18n.py
from django.utils.translation import gettext_lazy as _

# Mensajes de error estandarizados con keys de traducción
ERROR_MESSAGES = {
    'FORBIDDEN_SEDE': _('No tiene permisos para operar en la sede solicitada.'),
    'INVALID_SEDE_HEADER': _('La cabecera X-Sede-Id no contiene un UUID válido.'),
    'SEDE_REQUIRED': _('Debe especificar la sede activa mediante la cabecera X-Sede-Id.'),
    'CARNET_NOT_AVAILABLE': _('El carnet seleccionado no está disponible.'),
    'VISITANTE_CONSENTIMIENTO_REQUERIDO': _('El visitante debe dar consentimiento para notificaciones.'),
    'FOTO_INVALIDA': _('El archivo de imagen no es válido o excede el tamaño permitido.'),
    'DNI_FORMATO_INVALIDO': _('Formato de documento de identidad inválido para el país configurado.'),
    'TELEFONO_FORMATO_INVALIDO': _('El teléfono debe estar en formato internacional E.164.'),
}

# En custom_exception_handler usar keys:
def custom_exception_handler(exc, context):
    # ...
    error_code = exc.__class__.__name__.upper()
    message = ERROR_MESSAGES.get(error_code, str(exc))
    # ...
```

---

## 7. Checklist White-Label Go/No-Go

| Requisito | Estado | Bloqueante | Esfuerzo |
|-----------|--------|------------|----------|
| **OrganizacionConfig Model** | ❌ | 🔴 Sí | 3 días |
| **ConfigResolver (cascada Org→Sede)** | ❌ | 🔴 Sí | 2 días |
| **Frontend Theming Engine (CSS vars)** | ❌ | 🔴 Sí | 5 días |
| **Plantillas WhatsApp por Org** | ❌ | 🟡 No (MVP) | 4 días |
| **Dominios Personalizados + ACME** | ❌ | 🟡 No (MVP) | 5 días |
| **Onboarding API Self-Service** | ❌ | 🟡 No (MVP) | 4 días |
| **i18n Frontend + Backend** | ❌ | 🟢 No | 6 días |
| **Validación DNI/Telefono por País** | ❌ | 🔴 Sí (multi-país) | 3 días |
| **Timezone por Organización** | 🟡 Parcial | 🟡 No | 2 días |
| **Branding en Documentos/PDFs** | ❌ | 🟢 No | 3 días |
| **Email Templates por Org** | ❌ | 🟢 No | 2 días |
| **Webhooks Configurables por Org** | ❌ | 🟢 No | 3 días |

**Total Esfuerzo White-Label Completo: ~42 días**

**MVP White-Label (1 organización piloto + config básica): ~15 días**

---

## 8. Estrategia de Despliegue Multi-Institución

### Opción A: Single Deployment, Multi-Tenant (Recomendado Inicio)
- **Un cluster Docker/K8s** sirviendo N organizaciones
- Aislamiento por RLS + Middleware (ya implementado)
- Configuración dinámica via `OrganizacionConfig` + `ConfiguracionSede`
- Dominios personalizados via Nginx map + Let's Encrypt
- **Ventaja:** Costos fijos, updates atómicos, ops simple
- **Límite:** ~50-100 orgs antes de necesitar sharding

### Opción B: Deployment Per Organization (Enterprise)
- Instancia dedicada por cliente grande
- Configuración via Helm values / Docker Compose override
- Base de datos aislada físicamente
- **Ventaja:** Aislamiento total, compliance estricto, customizaciones profundas
- **Costo:** Ops xN, updates manuales

### Opción C: Híbrida
- Plataforma SaaS (Opción A) para PyMEs/Gobiernos pequeños
- Instancias dedicadas (Opción B) para clientes Enterprise (>10 sedes, compliance estricto)
- Código base compartido (monorepo), configuración por deployment

---

## 9. Roadmap White-Label por Fases

| Fase | Objetivo | Entregables Clave | Duración |
|------|----------|-------------------|----------|
| **Fase W1: Config Core** | Configuración dinámica por Org/Sede | `OrganizacionConfig`, `ConfigResolver`, API branding | 2 semanas |
| **Fase W2: Frontend Theming** | UI adaptable sin code changes | CSS Variables, ThemeContext, Logo/Favicon dinámico | 2 semanas |
| **Fase W3: Validación Local** | DNI, Teléfono, Timezone por país | Validators configurables, i18n backend | 1 semana |
| **Fase W4: Onboarding** | Self-service provisioning | API onboarding, carnets iniciales, admin user | 1 semana |
| **Fase W5: Dominios + TLS** | Dominios personalizados automáticos | Nginx dinámico, Certbot/ACME, renovación | 1 semana |
| **Fase W6: Plantillas WA** | WhatsApp templates por Org | CRUD plantillas, renderizado seguro Rust | 1 semana |
| **Fase W7: Hardening** | Tests multi-org, observabilidad | RLS tests cross-org, métricas por org | 1 semana |
| **Fase W8: Piloto Multi-Org** | Validar con 2-3 instituciones reales | Onboarding real, feedback, ajustes | 2 semanas |

**Total: ~11 semanas para White-Label Production Ready**

---

## 10. Consideraciones Legales y Compliance Multi-País

| Aspecto | Venezuela (Actual) | Consideración Multi-País |
|---------|-------------------|-------------------------|
| **Protección Datos** | Art. 60 CRBV, Ley Delitos Informáticos | GDPR (UE), LGPD (BR), CCPA (US), Ley 1581 (CO) |
| **Retención** | 365 días fotos (configurable) | GDPR: "tan corto como posible", derecho al olvido |
| **Consentimiento** | Explícito, auditado (IP, fecha, versión) | GDPR: granular, revocable, registro obligatorio |
| **Biometría** | Foto facial = dato sensible | GDPR Art. 9: prohibido salvo consentimiento explícito |
| **Transferencia** | Nacional | GDPR: SCC, adequacy decisions, BCR |
| **Derechos ARCO** | Acceso, Rectificación, Cancelación, Oposición | GDPR: + Portabilidad, Limitación, Oposición automatizada |
| **DPO** | No obligatorio | GDPR: Obligatorio si procesamiento masivo/sensible |

**Recomendación:** Implementar `PrivacyConfig` por organización con:
- `regimen_legal`: `['VE_LEY_INFORMATICA', 'GDPR', 'LGPD', 'CCPA']`
- `requiere_dpo`: boolean
- `transferencia_internacional_permitida`: boolean
- `clausulas_tipo_aprobadas`: JSON

---

*Este documento define el camino técnico para convertir SCGV en una plataforma white-label verdaderamente multi-institución. La arquitectura base (RLS, Middleware, Tenancy) ya es robusta; el trabajo restante es configuración dinámica, theming, onboarding y validaciones localizadas.*