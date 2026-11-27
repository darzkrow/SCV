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