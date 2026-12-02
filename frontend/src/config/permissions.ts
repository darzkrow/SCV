// =============================================================================
// SISTEMA CENTRALIZADO DE PERMISOS Y ROLES
// =============================================================================
// Define roles, permisos y navegación en un solo lugar para fácil mantenimiento.
// Para agregar un nuevo rol: 1) Agregar a ROLES, 2) Definir sus permisos en PERMISOS_POR_ROL
// =============================================================================

export type RolGlobal = 'super_admin' | 'auditor_global' | 'por_sede';

export type RolSede = 
  | 'admin_sede' 
  | 'recepcion' 
  | 'recepcion_lectura'
  | 'seguridad' 
  | 'auditor_local' 
  | 'anfitrion';

export type Rol = RolGlobal | RolSede;

// ---- CATÁLOGO DE PERMISOS (Acciones granulares) ----
export const PERMISOS = {
  // Visitantes
  'visitantes.ver': 'Ver historial de visitantes',
  'visitantes.preregistrar': 'Pre-registrar visitas de su departamento',
  'visitantes.crear': 'Crear registros de visitas',
  'visitantes.checkin': 'Realizar check-in de visitas',
  'visitantes.checkout': 'Realizar check-out de visitas',
  'visitantes.foto': 'Ver fotos de visitantes',
  
  // Carnets
  'carnets.ver': 'Ver inventario de carnets',
  'carnets.crear': 'Crear carnets (individual/lote)',
  'carnets.editar': 'Editar estado de carnets',
  'carnets.eliminar': 'Eliminar carnets',
  
  // Estacionamiento
  'parking.ver': 'Ver ocupación de estacionamiento',
  'parking.ocupar': 'Registrar ingreso vehicular',
  'parking.liberar': 'Liberar puesto de estacionamiento',
  
  // Novedades
  'novedades.ver': 'Ver libro de novedades',
  'novedades.crear': 'Asentar novedades',
  'novedades.cerrar': 'Cerrar/sellar turnos',
  'novedades.pdf': 'Generar PDF de turnos',
  
  // Alertas
  'alertas.ver': 'Ver alertas WhatsApp',
  'alertas.resolver': 'Resolver alertas manualmente',
  
  // Notificaciones
  'notificaciones.ver': 'Ver notificaciones SMS',
  'notificaciones.enviar': 'Enviar notificaciones',
  
  // Auditoría
  'auditoria.ver': 'Ver bitácora de auditoría',
  'auditoria.exportar': 'Exportar auditoría a CSV',
  'auditoria.integridad': 'Verificar integridad de auditoría',
  'incidentes.ver': 'Ver incidentes',
  'incidentes.crear': 'Crear incidentes',
  'incidentes.editar': 'Editar incidentes',
  
  // Administración
  'admin.usuarios.ver': 'Ver lista de usuarios',
  'admin.usuarios.crear': 'Crear usuarios',
  'admin.usuarios.editar': 'Editar usuarios',
  'admin.usuarios.eliminar': 'Eliminar usuarios',
  'admin.roles.ver': 'Ver roles por sede',
  'admin.roles.asignar': 'Asignar roles por sede',
  'admin.roles.editar': 'Editar roles por sede',
  'admin.roles.eliminar': 'Eliminar roles por sede',
  'admin.config.ver': 'Ver configuración de sede',
  'admin.config.crear': 'Crear configuración',
  'admin.config.editar': 'Editar configuración',
  'admin.config.eliminar': 'Eliminar configuración',
  'admin.departamentos.ver': 'Ver departamentos',
  'admin.departamentos.crear': 'Crear departamentos',
  'admin.departamentos.editar': 'Editar departamentos',
  'admin.departamentos.eliminar': 'Eliminar departamentos',
  'admin.organizacion.ver': 'Ver organización',
  'admin.organizacion.editar': 'Editar organización (branding, dominio, legal, etc.)',
  'admin.sedes.ver': 'Ver gestión de sedes',
  'admin.sedes.crear': 'Crear sedes',
  'admin.sedes.editar': 'Editar sedes',
  'admin.sedes.eliminar': 'Eliminar sedes',
  
  // Dashboard y Reportes
  'dashboard.ver': 'Ver panel principal',
  'reportes.ver': 'Ver reportes y métricas',
} as const;

export type Permiso = keyof typeof PERMISOS;

// ---- PERMISOS POR ROL ----
// Define qué permisos tiene cada rol. Fácil de modificar/extender.
export const PERMISOS_POR_ROL: Record<Rol, Permiso[]> = {
  // ---- ROLES GLOBALES ----
  super_admin: [
    // Acceso total a todo
    'visitantes.ver', 'visitantes.preregistrar', 'visitantes.crear', 'visitantes.checkin', 'visitantes.checkout', 'visitantes.foto',
    'carnets.ver', 'carnets.crear', 'carnets.editar', 'carnets.eliminar',
    'parking.ver', 'parking.ocupar', 'parking.liberar',
    'novedades.ver', 'novedades.crear', 'novedades.cerrar', 'novedades.pdf',
    'alertas.ver', 'alertas.resolver',
    'notificaciones.ver', 'notificaciones.enviar',
    'auditoria.ver', 'auditoria.exportar', 'auditoria.integridad', 'incidentes.ver', 'incidentes.crear', 'incidentes.editar',
    'admin.usuarios.ver', 'admin.usuarios.crear', 'admin.usuarios.editar', 'admin.usuarios.eliminar',
    'admin.roles.ver', 'admin.roles.asignar', 'admin.roles.editar', 'admin.roles.eliminar',
    'admin.config.ver', 'admin.config.crear', 'admin.config.editar', 'admin.config.eliminar',
    'admin.departamentos.ver', 'admin.departamentos.crear', 'admin.departamentos.editar', 'admin.departamentos.eliminar',
    'admin.organizacion.ver', 'admin.organizacion.editar',
    'admin.sedes.ver', 'admin.sedes.crear', 'admin.sedes.editar', 'admin.sedes.eliminar',
    'dashboard.ver', 'reportes.ver',
  ],
  
  auditor_global: [
    'visitantes.ver',
    'novedades.ver',
    'alertas.ver',
    'auditoria.ver', 'auditoria.exportar', 'auditoria.integridad', 'incidentes.ver',
    'dashboard.ver', 'reportes.ver',
  ],
  
  por_sede: [
    // Sin permisos directos; hereda de rol de sede
  ],
  
  // ---- ROLES DE SEDE ----
  admin_sede: [
    'visitantes.ver', 'visitantes.preregistrar', 'visitantes.crear', 'visitantes.checkin', 'visitantes.checkout', 'visitantes.foto',
    'carnets.ver', 'carnets.crear', 'carnets.editar',
    'parking.ver', 'parking.ocupar', 'parking.liberar',
    'novedades.ver', 'novedades.crear', 'novedades.cerrar', 'novedades.pdf',
    'alertas.ver', 'alertas.resolver',
    'notificaciones.ver', 'notificaciones.enviar',
    'auditoria.ver', 'auditoria.exportar', 'incidentes.ver', 'incidentes.crear', 'incidentes.editar',
    'admin.usuarios.ver', 'admin.usuarios.crear', 'admin.usuarios.editar',
    'admin.roles.ver', 'admin.roles.asignar', 'admin.roles.editar',
    'admin.config.ver', 'admin.config.crear', 'admin.config.editar',
    'admin.departamentos.ver', 'admin.departamentos.crear', 'admin.departamentos.editar',
    'dashboard.ver', 'reportes.ver',
  ],
  
  recepcion: [
    'visitantes.ver', 'visitantes.preregistrar', 'visitantes.crear', 'visitantes.checkin', 'visitantes.checkout', 'visitantes.foto',
    'carnets.ver',
    'parking.ver', 'parking.ocupar',
    'alertas.ver',
    'notificaciones.ver', 'notificaciones.enviar',
    'dashboard.ver',
  ],
  recepcion_lectura: [
    'visitantes.ver',
    'carnets.ver',
    'parking.ver',
    'alertas.ver',
    'dashboard.ver',
  ],
  
  seguridad: [
    'visitantes.ver', 'visitantes.foto',
    'carnets.ver',
    'parking.ver', 'parking.ocupar', 'parking.liberar',
    'novedades.ver', 'novedades.crear', 'novedades.cerrar',
    'alertas.ver', 'alertas.resolver',
    'notificaciones.ver',
    'incidentes.ver', 'incidentes.crear',
    'dashboard.ver',
  ],
  
  auditor_local: [
    'visitantes.ver',
    'novedades.ver',
    'alertas.ver',
    'auditoria.ver', 'auditoria.exportar', 'incidentes.ver',
    'dashboard.ver', 'reportes.ver',
  ],
  
  anfitrion: [
    // Solo ve sus visitas/departamento
    'visitantes.ver',
    'dashboard.ver',
  ],
};

// ---- ESTRUCTURA DE NAVEGACIÓN CON PERMISOS REQUERIDOS ----
// Cada item define qué permiso(s) se necesitan para verlo.
// Si el usuario tiene AL MENOS UNO de los permisos listados, ve el item.
export interface NavItemConfig {
  label: string;
  path: string;
  icon: React.ReactNode;
  permisosRequeridos: Permiso[]; // Array de permisos (OR lógico)
  soloSuperAdmin?: boolean; // Shortcut para super_admin
}

export const NAVEGACION_CONFIG: NavItemConfig[] = [
  {
    label: 'Panel Principal',
    path: '/dashboard',
    icon: null, // Se define en el componente
    permisosRequeridos: ['dashboard.ver'],
  },
  {
    label: 'Portal Pre-Registro',
    path: '/pre-registro',
    icon: null,
    permisosRequeridos: ['visitantes.preregistrar', 'visitantes.crear'],
  },
  {
    label: 'Recepción & Check-in',
    path: '/recepcion',
    icon: null,
    permisosRequeridos: ['visitantes.crear', 'visitantes.checkin'],
  },
  {
    label: 'Garita Rápida (Offline)',
    path: '/garita',
    icon: null,
    permisosRequeridos: ['visitantes.crear', 'visitantes.checkin'],
  },
  {
    label: 'Historial de Visitantes',
    path: '/visitantes',
    icon: null,
    permisosRequeridos: ['visitantes.ver'],
  },
  {
    label: 'Control de Carnets',
    path: '/carnets',
    icon: null,
    permisosRequeridos: ['carnets.ver'],
  },
  {
    label: 'Control Vehicular',
    path: '/estacionamiento',
    icon: null,
    permisosRequeridos: ['parking.ver'],
  },
  {
    label: 'Libro de Novedades',
    path: '/novedades',
    icon: null,
    permisosRequeridos: ['novedades.ver'],
  },
  {
    label: 'Reportes y Métricas',
    path: '/reportes',
    icon: null,
    permisosRequeridos: ['reportes.ver'],
  },
  {
    label: 'Alertas WhatsApp',
    path: '/alertas',
    icon: null,
    permisosRequeridos: ['alertas.ver'],
  },
  {
    label: 'Notificaciones (SMS)',
    path: '/notificaciones',
    icon: null,
    permisosRequeridos: ['notificaciones.ver'],
  },
  {
    label: 'Auditoría e Incidentes',
    path: '/auditoria',
    icon: null,
    permisosRequeridos: ['auditoria.ver'],
  },
  {
    label: 'Gestión de Usuarios',
    path: '/usuarios',
    icon: null,
    permisosRequeridos: ['admin.usuarios.ver'],
  },
  {
    label: 'Roles por Sede',
    path: '/roles',
    icon: null,
    permisosRequeridos: ['admin.roles.ver'],
  },
  {
    label: 'Configuración Sede',
    path: '/configuracion',
    icon: null,
    permisosRequeridos: ['admin.config.ver'],
  },
  {
    label: 'Organización',
    path: '/organizacion',
    icon: null,
    permisosRequeridos: ['admin.organizacion.ver'],
    soloSuperAdmin: true,
  },
  {
    label: 'Administración de Roles',
    path: '/admin/roles',
    icon: null,
    permisosRequeridos: ['admin.roles.ver', 'admin.roles.asignar', 'admin.roles.editar'],
    soloSuperAdmin: true,
  },
  {
    label: 'Gestión de Sedes',
    path: '/sedes',
    icon: null,
    permisosRequeridos: ['admin.sedes.ver'],
    soloSuperAdmin: true,
  },
];

// ---- UTILIDADES ----

export function normalizeRolSede(rol: string): RolSede {
  if (rol === 'auditor') return 'auditor_local';
  return rol as RolSede;
}

type UserLike = {
  rol_global: RolGlobal;
  sedes_asignadas?: Array<{ id?: string; sede?: string; rol: RolSede | string; permisos?: string[] }>;
  sedes?: Array<{ id?: string; sede?: string; rol: RolSede | string; permisos?: string[] }>;
} | null;

/**
 * Obtiene todos los permisos de un usuario basándose en los permisos resueltos por el backend
 * (con overrides por usuario-sede) o en el fallback local PERMISOS_POR_ROL.
 */
export function getPermisosUsuario(user: UserLike, sedeActivaId?: string): Permiso[] {
  if (!user) return [];

  const asignaciones = user.sedes_asignadas ?? user.sedes ?? [];
  const entriesWithId = asignaciones.filter(sa => Boolean(sa.id || sa.sede));
  const filtered =
    sedeActivaId && entriesWithId.length > 0
      ? asignaciones.filter(sa => sa.id === sedeActivaId || sa.sede === sedeActivaId)
      : asignaciones;

  // Si el backend entregó permisos efectivos calculados desde BD, usarlos como fuente única
  const hasServerPerms = filtered.some(sa => Array.isArray(sa.permisos));
  if (hasServerPerms) {
    const serverSet = new Set<Permiso>();
    filtered.forEach(sa => {
      if (Array.isArray(sa.permisos)) {
        sa.permisos.forEach(p => serverSet.add(p as Permiso));
      }
    });
    return Array.from(serverSet);
  }

  const permisos = new Set<Permiso>();

  // Fallback local: Permisos del rol global
  const globalPermisos = PERMISOS_POR_ROL[user.rol_global] || [];
  globalPermisos.forEach(p => permisos.add(p));

  // Permisos de roles de sede
  filtered.forEach(sa => {
    const rolNorm = normalizeRolSede(sa.rol);
    const sedePermisos = PERMISOS_POR_ROL[rolNorm] || [];
    sedePermisos.forEach(p => permisos.add(p));
  });

  return Array.from(permisos);
}

/**
 * Verifica si un usuario tiene al menos uno de los permisos requeridos
 */
export function usuarioTienePermiso(
  user: UserLike,
  permisosRequeridos: Permiso | Permiso[],
  sedeActivaId?: string
): boolean {
  if (!user) return false;

  // Super admin tiene acceso a todo
  if (user.rol_global === 'super_admin') return true;

  const userPermisos = getPermisosUsuario(user, sedeActivaId);
  const perms = Array.isArray(permisosRequeridos) ? permisosRequeridos : [permisosRequeridos];
  return perms.some(p => userPermisos.includes(p));
}

/**
 * Filtra items de navegación según permisos del usuario
 */
export function filtrarNavegacion(
  user: UserLike,
  navConfig: NavItemConfig[] = NAVEGACION_CONFIG,
  sedeActivaId?: string
): NavItemConfig[] {
  return navConfig.filter(item => {
    if (item.soloSuperAdmin && user?.rol_global !== 'super_admin') return false;
    return usuarioTienePermiso(user, item.permisosRequeridos, sedeActivaId);
  });
}

// Los tipos ya se exportan arriba con `export type`