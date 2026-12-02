import { describe, it, expect } from 'vitest';
import { PERMISOS, PERMISOS_POR_ROL, getPermisosUsuario, usuarioTienePermiso, filtrarNavegacion } from './permissions';

describe('Permissions System', () => {
  describe('PERMISOS catalog', () => {
    it('should have all required permission categories', () => {
      const categories = new Set(Object.keys(PERMISOS).map(k => k.split('.')[0]));
      expect(categories.has('visitantes')).toBe(true);
      expect(categories.has('carnets')).toBe(true);
      expect(categories.has('parking')).toBe(true);
      expect(categories.has('novedades')).toBe(true);
      expect(categories.has('alertas')).toBe(true);
      expect(categories.has('notificaciones')).toBe(true);
      expect(categories.has('auditoria')).toBe(true);
      expect(categories.has('admin')).toBe(true);
      expect(categories.has('dashboard')).toBe(true);
      expect(categories.has('reportes')).toBe(true);
    });

    it('should have all core permissions defined', () => {
      expect(PERMISOS['visitantes.ver']).toBeDefined();
      expect(PERMISOS['visitantes.crear']).toBeDefined();
      expect(PERMISOS['visitantes.checkin']).toBeDefined();
      expect(PERMISOS['visitantes.checkout']).toBeDefined();
      expect(PERMISOS['carnets.ver']).toBeDefined();
      expect(PERMISOS['carnets.crear']).toBeDefined();
      expect(PERMISOS['parking.ver']).toBeDefined();
      expect(PERMISOS['parking.ocupar']).toBeDefined();
      expect(PERMISOS['parking.liberar']).toBeDefined();
      expect(PERMISOS['novedades.ver']).toBeDefined();
      expect(PERMISOS['novedades.crear']).toBeDefined();
      expect(PERMISOS['novedades.cerrar']).toBeDefined();
      expect(PERMISOS['alertas.ver']).toBeDefined();
      expect(PERMISOS['alertas.resolver']).toBeDefined();
      expect(PERMISOS['auditoria.ver']).toBeDefined();
      expect(PERMISOS['admin.usuarios.ver']).toBeDefined();
      expect(PERMISOS['admin.roles.ver']).toBeDefined();
      expect(PERMISOS['admin.config.ver']).toBeDefined();
      expect(PERMISOS['dashboard.ver']).toBeDefined();
      expect(PERMISOS['reportes.ver']).toBeDefined();
    });
  });

  describe('PERMISOS_POR_ROL', () => {
    it('should have super_admin with all permissions', () => {
      const superAdminPerms = PERMISOS_POR_ROL.super_admin;
      const allPerms = Object.keys(PERMISOS);
      expect(superAdminPerms.length).toBe(allPerms.length);
      allPerms.forEach(p => expect(superAdminPerms).toContain(p));
    });

    it('should have admin_sede with appropriate permissions', () => {
      const adminSedePerms = PERMISOS_POR_ROL.admin_sede;
      expect(adminSedePerms).toContain('visitantes.ver');
      expect(adminSedePerms).toContain('visitantes.crear');
      expect(adminSedePerms).toContain('visitantes.checkin');
      expect(adminSedePerms).toContain('visitantes.checkout');
      expect(adminSedePerms).toContain('carnets.ver');
      expect(adminSedePerms).toContain('carnets.crear');
      expect(adminSedePerms).toContain('parking.ver');
      expect(adminSedePerms).toContain('parking.ocupar');
      expect(adminSedePerms).toContain('parking.liberar');
      expect(adminSedePerms).toContain('novedades.ver');
      expect(adminSedePerms).toContain('novedades.crear');
      expect(adminSedePerms).toContain('novedades.cerrar');
      expect(adminSedePerms).toContain('alertas.ver');
      expect(adminSedePerms).toContain('alertas.resolver');
      expect(adminSedePerms).toContain('auditoria.ver');
      expect(adminSedePerms).toContain('admin.usuarios.ver');
      expect(adminSedePerms).toContain('admin.roles.ver');
      expect(adminSedePerms).toContain('admin.config.ver');
      expect(adminSedePerms).not.toContain('admin.organizacion.editar');
    });

    it('should have recepcion with limited permissions', () => {
      const recepcionPerms = PERMISOS_POR_ROL.recepcion;
      expect(recepcionPerms).toContain('visitantes.ver');
      expect(recepcionPerms).toContain('visitantes.crear');
      expect(recepcionPerms).toContain('visitantes.checkin');
      expect(recepcionPerms).toContain('visitantes.checkout');
      expect(recepcionPerms).toContain('visitantes.foto');
      expect(recepcionPerms).toContain('carnets.ver');
      expect(recepcionPerms).toContain('parking.ver');
      expect(recepcionPerms).toContain('parking.ocupar');
      expect(recepcionPerms).toContain('alertas.ver');
      expect(recepcionPerms).toContain('notificaciones.ver');
      expect(recepcionPerms).toContain('notificaciones.enviar');
      expect(recepcionPerms).toContain('dashboard.ver');
      expect(recepcionPerms).not.toContain('parking.liberar');
    });

    it('should have seguridad with security permissions', () => {
      const seguridadPerms = PERMISOS_POR_ROL.seguridad;
      expect(seguridadPerms).toContain('visitantes.ver');
      expect(seguridadPerms).toContain('visitantes.foto');
      expect(seguridadPerms).toContain('carnets.ver');
      expect(seguridadPerms).toContain('parking.ver');
      expect(seguridadPerms).toContain('parking.ocupar');
      expect(seguridadPerms).toContain('parking.liberar');
      expect(seguridadPerms).toContain('novedades.ver');
      expect(seguridadPerms).toContain('novedades.crear');
      expect(seguridadPerms).toContain('novedades.cerrar');
      expect(seguridadPerms).toContain('alertas.ver');
      expect(seguridadPerms).toContain('alertas.resolver');
      expect(seguridadPerms).toContain('notificaciones.ver');
      expect(seguridadPerms).toContain('incidentes.ver');
      expect(seguridadPerms).toContain('incidentes.crear');
    });

    it('should have auditor_local with read-only permissions', () => {
      const auditorPerms = PERMISOS_POR_ROL.auditor_local;
      expect(auditorPerms).toContain('visitantes.ver');
      expect(auditorPerms).toContain('novedades.ver');
      expect(auditorPerms).toContain('alertas.ver');
      expect(auditorPerms).toContain('auditoria.ver');
      expect(auditorPerms).toContain('auditoria.exportar');
      expect(auditorPerms).toContain('incidentes.ver');
      expect(auditorPerms).not.toContain('visitantes.crear');
      expect(auditorPerms).not.toContain('novedades.crear');
    });

    it('should have anfitrion with minimal permissions', () => {
      const anfitrionPerms = PERMISOS_POR_ROL.anfitrion;
      expect(anfitrionPerms).toContain('visitantes.ver');
      expect(anfitrionPerms.length).toBeLessThan(5);
    });
  });

  describe('getPermisosUsuario', () => {
    it('should return empty array for null user', () => {
      expect(getPermisosUsuario(null)).toEqual([]);
    });

    it('should return super_admin permissions', () => {
      const user = { rol_global: 'super_admin', sedes_asignadas: [] };
      const perms = getPermisosUsuario(user);
      expect(perms.length).toBe(Object.keys(PERMISOS).length);
    });

    it('should combine global and sede roles', () => {
      const user = {
        rol_global: 'por_sede',
        sedes_asignadas: [{ rol: 'admin_sede' }, { rol: 'recepcion' }],
      };
      const perms = getPermisosUsuario(user);
      expect(perms).toContain('visitantes.crear');
      expect(perms).toContain('admin.config.ver');
    });

    it('should deduplicate permissions', () => {
      const user = {
        rol_global: 'auditor_global',
        sedes_asignadas: [{ rol: 'auditor_local' }],
      };
      const perms = getPermisosUsuario(user);
      const unique = new Set(perms);
      expect(perms.length).toBe(unique.size);
    });

    it('should scope permissions to sedeActivaId when provided', () => {
      const user = {
        rol_global: 'por_sede' as const,
        sedes_asignadas: [
          { id: 'sede-1', rol: 'admin_sede' as const },
          { id: 'sede-2', rol: 'anfitrion' as const },
        ],
      };
      const permsSede1 = getPermisosUsuario(user, 'sede-1');
      const permsSede2 = getPermisosUsuario(user, 'sede-2');
      expect(permsSede1).toContain('admin.config.ver');
      expect(permsSede2).not.toContain('admin.config.ver');
      expect(permsSede2).toContain('visitantes.ver');
    });

    it('should support user.sedes fallback and normalize legacy auditor role', () => {
      const user = {
        rol_global: 'por_sede' as const,
        sedes: [{ id: 'sede-1', rol: 'auditor' }],
      };
      const perms = getPermisosUsuario(user, 'sede-1');
      expect(perms).toContain('auditoria.ver');
      expect(perms).toContain('reportes.ver');
      expect(perms).not.toContain('visitantes.crear');
    });
  });

  describe('usuarioTienePermiso', () => {
    it('should return true for super_admin', () => {
      const user = { rol_global: 'super_admin', sedes_asignadas: [] };
      expect(usuarioTienePermiso(user, ['admin.organizacion.editar'])).toBe(true);
    });

    it('should check permissions correctly', () => {
      const user = { rol_global: 'por_sede', sedes_asignadas: [{ rol: 'recepcion' }] };
      expect(usuarioTienePermiso(user, ['visitantes.crear'])).toBe(true);
      // recepcion has visitantes.checkout permission
      expect(usuarioTienePermiso(user, ['visitantes.checkout'])).toBe(true);
      // but not checkout for parking
      expect(usuarioTienePermiso(user, ['parking.liberar'])).toBe(false);
    });

    it('should check multiple permissions (OR logic)', () => {
      const user = { rol_global: 'por_sede', sedes_asignadas: [{ rol: 'recepcion' }] };
      expect(usuarioTienePermiso(user, ['visitantes.crear', 'visitantes.checkout'])).toBe(true);
      expect(usuarioTienePermiso(user, ['admin.config.ver', 'admin.organizacion.editar'])).toBe(false);
    });
  });

  describe('filtrarNavegacion', () => {
    it('should filter navigation for super_admin', () => {
      const user = { rol_global: 'super_admin', sedes_asignadas: [] };
      const nav = filtrarNavegacion(user);
      expect(nav.length).toBeGreaterThan(0);
    });

    it('should filter navigation for recepcion', () => {
      const user = { rol_global: 'por_sede', sedes_asignadas: [{ rol: 'recepcion' }] };
      const nav = filtrarNavegacion(user);
      const paths = nav.map(n => n.path);
      expect(paths).toContain('/recepcion');
      expect(paths).toContain('/visitantes');
      expect(paths).toContain('/carnets');
      expect(paths).not.toContain('/admin/roles');
    });

    it('should respect soloSuperAdmin flag', () => {
      const user = { rol_global: 'por_sede', sedes_asignadas: [{ rol: 'admin_sede' }] };
      const nav = filtrarNavegacion(user);
      const paths = nav.map(n => n.path);
      expect(paths).not.toContain('/admin/roles');
      expect(paths).not.toContain('/organizacion');
    });
  });
});