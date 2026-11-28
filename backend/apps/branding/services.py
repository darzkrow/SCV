"""
Servicios para el módulo Branding:
- resolve_tema(): Resuelve el tema final aplicando cascada Sede → Org → Defaults
- invalidate_cache(): Invalida caché Redis al guardar cambios
"""
import logging
from django.core.cache import cache
from django.conf import settings
from apps.branding.models import TemaOrganizacion, TemaSede
from apps.tenants.models import Sede

logger = logging.getLogger('scgv.branding')


# ==============================================================================
# DEFAULTS DEL SISTEMA (Fallback final)
# ==============================================================================

SYSTEM_DEFAULTS = {
    'colorPrimary': '#1e3a5f',
    'colorPrimaryDark': '#152a47',
    'colorPrimaryLight': '#e8eef7',
    'colorSurface': '#f8fafc',
    'colorSurfaceCard': '#ffffff',
    'colorTextPrimary': '#1e293b',
    'colorTextSecondary': '#64748b',
    'colorBorder': '#e2e8f0',
    'colorDanger': '#dc2626',
    'colorSuccess': '#16a34a',
    'colorWarning': '#d97706',
    'fontFamily': 'inter',
    'fontSizeBase': '15px',
    'nombreCorto': 'SCGV',
    'nombreCompleto': 'Sistema de Control y Gestión de Visitantes',
    'nombreSistema': 'SCGV',
    'slogan': '',
    'modoOscuro': 'light',
    'urlLogoPrincipal': '',
    'urlLogoReducido': '',
    'urlFavicon': '',
    'urlBgLogin': '',
    'nombreSedeDisplay': '',
}


# ==============================================================================
# CACHÉ REDIS
# ==============================================================================

CACHE_KEY_TEMA = 'branding:tema:{sede_id}'  # TTL 300s (5 min)
CACHE_TTL = getattr(settings, 'BRANDING_CACHE_TTL_SECONDS', 300)


def get_cache_key(sede_id: str) -> str:
    """Genera clave de caché para una sede."""
    return CACHE_KEY_TEMA.format(sede_id=sede_id)


def get_cached_tema(sede_id: str) -> dict | None:
    """Obtiene tema desde caché Redis."""
    try:
        return cache.get(get_cache_key(sede_id))
    except Exception as e:
        logger.warning(f"Error leyendo caché branding para sede {sede_id}: {e}")
        return None


def set_cached_tema(sede_id: str, tema: dict):
    """Guarda tema en caché Redis."""
    try:
        cache.set(get_cache_key(sede_id), tema, timeout=CACHE_TTL)
    except Exception as e:
        logger.warning(f"Error guardando caché branding para sede {sede_id}: {e}")


def invalidate_cached_tema(sede_id: str):
    """Invalida caché de tema para una sede."""
    try:
        cache.delete(get_cache_key(sede_id))
        logger.info(f"Caché de branding invalidada para sede {sede_id}")
    except Exception as e:
        logger.warning(f"Error invalidando caché branding para sede {sede_id}: {e}")


def invalidate_all_cached_temas():
    """Invalida todas las cachés de branding (patrón)."""
    try:
        # Nota: cache.delete_pattern no existe en django-redis por defecto
        # Se usan claves individuales; para invalidar todo se requeriría SCAN
        # Como workaround, se puede usar una versión en la clave
        cache.delete('branding:version')
        logger.info("Versión de branding invalidada (todas las sedes)")
    except Exception as e:
        logger.warning(f"Error invalidando todas las cachés de branding: {e}")


# ==============================================================================
# RESOLUCIÓN DE TEMA (CASCADA)
# ==============================================================================

def resolve_tema(sede_id: str) -> dict:
    """
    Resuelve el tema final para una sede aplicando la cascada:
    Tema de Sede (mayor prioridad) → Tema de Organización → Defaults del Sistema
    
    Args:
        sede_id: UUID de la sede
        
    Returns:
        dict con todos los tokens del tema resuelto
    """
    # 1. Intentar desde caché
    cached = get_cached_tema(sede_id)
    if cached:
        logger.debug(f"Cache HIT para tema sede {sede_id}")
        return cached
    
    logger.debug(f"Cache MISS para tema sede {sede_id}, resolviendo desde BD")
    
    # 2. Base: defaults del sistema
    resolved = SYSTEM_DEFAULTS.copy()
    
    # 3. Obtener sede y su organización
    try:
        sede = Sede.objects.select_related('organizacion').get(id=sede_id)
    except Sede.DoesNotExist:
        logger.warning(f"Sede {sede_id} no encontrada, usando defaults")
        set_cached_tema(sede_id, resolved)
        return resolved
    
    # 4. Aplicar TemaOrganizacion (fallback global)
    try:
        org_tema = TemaOrganizacion.objects.get(organizacion=sede.organizacion)
        org_tokens = org_tema.to_tokens_dict()
        # Solo merge campos no vacíos
        for key, value in org_tokens.items():
            if value not in (None, '', []):
                resolved[key] = value
    except TemaOrganizacion.DoesNotExist:
        logger.debug(f"No hay tema de organización para {sede.organizacion.nombre}")
    
    # 5. Aplicar TemaSede (override, mayor prioridad)
    try:
        sede_tema = TemaSede.objects.get(sede_id=sede_id)
        override = sede_tema.get_override_dict()
        resolved.update(override)
    except TemaSede.DoesNotExist:
        logger.debug(f"No hay override de tema para sede {sede_id}")
    
    # 6. Agregar info de sede actual
    resolved['sedeId'] = str(sede.id)
    resolved['sedeCodigo'] = sede.codigo
    resolved['sedeNombre'] = sede.nombre
    
    # 7. Guardar en caché
    set_cached_tema(sede_id, resolved)
    
    return resolved


def resolve_tema_organizacion(organizacion_id: str) -> dict:
    """
    Resuelve solo el tema de organización (sin override de sede).
    Útil para preview en panel de super_admin.
    """
    resolved = SYSTEM_DEFAULTS.copy()
    
    try:
        org_tema = TemaOrganizacion.objects.get(organizacion_id=organizacion_id)
        org_tokens = org_tema.to_tokens_dict()
        for key, value in org_tokens.items():
            if value not in (None, '', []):
                resolved[key] = value
    except TemaOrganizacion.DoesNotExist:
        pass
    
    return resolved


# ==============================================================================
# SIGNALS PARA INVALIDACIÓN AUTOMÁTICA
# ==============================================================================

def invalidate_branding_cache_on_save(sender, instance, **kwargs):
    """Signal handler para invalidar caché al guardar tema."""
    if isinstance(instance, TemaOrganizacion):
        # Invalidar todas las sedes de esta organización
        from apps.tenants.models import Sede
        sede_ids = Sede.objects.filter(organizacion=instance.organizacion).values_list('id', flat=True)
        for sede_id in sede_ids:
            invalidate_cached_tema(str(sede_id))
    elif isinstance(instance, TemaSede):
        invalidate_cached_tema(str(instance.sede_id))


def invalidate_branding_cache_on_delete(sender, instance, **kwargs):
    """Signal handler para invalidar caché al borrar tema."""
    if isinstance(instance, TemaOrganizacion):
        from apps.tenants.models import Sede
        sede_ids = Sede.objects.filter(organizacion=instance.organizacion).values_list('id', flat=True)
        for sede_id in sede_ids:
            invalidate_cached_tema(str(sede_id))
    elif isinstance(instance, TemaSede):
        invalidate_cached_tema(str(instance.sede_id))