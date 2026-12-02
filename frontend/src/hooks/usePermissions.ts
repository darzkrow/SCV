// =============================================================================
// HOOK PARA VERIFICAR PERMISOS EN COMPONENTES
// =============================================================================
import { useAuthStore } from '../stores/authStore';
import {
  NAVEGACION_CONFIG,
  getPermisosUsuario,
  normalizeRolSede,
} from '../config/permissions';
import type { Permiso } from '../config/permissions';

export function usePermissions() {
  const user = useAuthStore(state => state.user);
  const sedeActiva = useAuthStore(state => state.sedeActiva);
  const sedeActivaId = sedeActiva?.id;

  const permisos = getPermisosUsuario(user, sedeActivaId);

  const tienePermiso = (permiso: Permiso | Permiso[]): boolean => {
    if (!user) return false;
    if (user.rol_global === 'super_admin') return true;
    const permisosAVerificar = Array.isArray(permiso) ? permiso : [permiso];
    return permisosAVerificar.some(p => permisos.includes(p));
  };

  const rolesSedeActivos = sedeActiva?.rol
    ? [normalizeRolSede(sedeActiva.rol)]
    : (user?.sedes_asignadas?.map(sa => normalizeRolSede(sa.rol)) || []);

  const esSuperAdmin = user?.rol_global === 'super_admin';
  const esAuditorGlobal = user?.rol_global === 'auditor_global';
  const esAdminSede = rolesSedeActivos.includes('admin_sede');
  const esRecepcion = rolesSedeActivos.includes('recepcion');
  const esSeguridad = rolesSedeActivos.includes('seguridad');
  const esAuditor = esAuditorGlobal || rolesSedeActivos.includes('auditor_local');
  const esAnfitrion = rolesSedeActivos.includes('anfitrion');
  const rolActivo =
    user?.rol_global && user.rol_global !== 'por_sede'
      ? user.rol_global
      : rolesSedeActivos[0] || user?.rol_global || '';

  return {
    permisos,
    tienePermiso,
    esSuperAdmin,
    esAuditorGlobal,
    esAdminSede,
    esRecepcion,
    esSeguridad,
    esAuditor,
    esAnfitrion,
    rolActivo,
    rolGlobal: user?.rol_global,
    rolesSede: rolesSedeActivos,
  };
}

// Hook específico para rutas - verifica si usuario puede acceder a una ruta
export function useRoutePermission(path: string) {
  const { tienePermiso, esSuperAdmin } = usePermissions();

  const navItem = NAVEGACION_CONFIG.find(item => item.path === path);
  if (!navItem) {
    return { puedeAcceder: true, permisosRequeridos: [] as string[] };
  }

  if (navItem.soloSuperAdmin && !esSuperAdmin) {
    return { puedeAcceder: false, permisosRequeridos: navItem.permisosRequeridos };
  }

  const puedeAcceder =
    esSuperAdmin ||
    navItem.permisosRequeridos.length === 0 ||
    navItem.permisosRequeridos.some(p => tienePermiso(p));

  return { puedeAcceder, permisosRequeridos: navItem.permisosRequeridos };
}

export default usePermissions;