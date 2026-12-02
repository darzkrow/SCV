import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { usePermissions, useRoutePermission } from './usePermissions';

// Mock the auth store
vi.mock('../stores/authStore', () => ({
  useAuthStore: vi.fn((selector: any) => selector({
    user: null,
    isAuthenticated: false,
    setAuth: vi.fn(),
    setSedeActiva: vi.fn(),
    logout: vi.fn(),
  })),
}));

import { useAuthStore } from '../stores/authStore';

describe('usePermissions hook', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const mockUser = (user: any, sedeActiva: any = null) => {
    (useAuthStore as any).mockImplementation((selector: any) => selector({
      user,
      sedeActiva,
      isAuthenticated: !!user,
      setAuth: vi.fn(),
      setSedeActiva: vi.fn(),
      logout: vi.fn(),
    }));
  };

  it('should return correct permissions for super_admin', () => {
    mockUser({ rol_global: 'super_admin', sedes_asignadas: [] });

    const { result } = renderHook(() => usePermissions());
    
    expect(result.current.esSuperAdmin).toBe(true);
    expect(result.current.tienePermiso('admin.organizacion.editar')).toBe(true);
    expect(result.current.tienePermiso('visitantes.ver')).toBe(true);
  });

  it('should return correct permissions for admin_sede', () => {
    mockUser({ 
      rol_global: 'por_sede', 
      sedes_asignadas: [{ rol: 'admin_sede' }] 
    });

    const { result } = renderHook(() => usePermissions());
    
    expect(result.current.esSuperAdmin).toBe(false);
    expect(result.current.esAdminSede).toBe(true);
    expect(result.current.tienePermiso('admin.config.ver')).toBe(true);
    expect(result.current.tienePermiso('admin.organizacion.editar')).toBe(false);
  });

  it('should return correct permissions for recepcion', () => {
    mockUser({ 
      rol_global: 'por_sede', 
      sedes_asignadas: [{ rol: 'recepcion' }] 
    });

    const { result } = renderHook(() => usePermissions());
    
    expect(result.current.esRecepcion).toBe(true);
    expect(result.current.tienePermiso('visitantes.crear')).toBe(true);
    expect(result.current.tienePermiso('visitantes.checkin')).toBe(true);
    // recepcion has visitantes.checkout permission
    expect(result.current.tienePermiso('visitantes.checkout')).toBe(true);
  });

  it('should handle multiple permissions (OR logic)', () => {
    mockUser({ 
      rol_global: 'por_sede', 
      sedes_asignadas: [{ rol: 'recepcion' }] 
    });

    const { result } = renderHook(() => usePermissions());
    
    expect(result.current.tienePermiso(['visitantes.crear', 'visitantes.checkout'])).toBe(true);
    expect(result.current.tienePermiso(['admin.config.ver', 'admin.organizacion.editar'])).toBe(false);
  });

  it('should return false for unauthenticated user', () => {
    mockUser(null);

    const { result } = renderHook(() => usePermissions());
    
    expect(result.current.tienePermiso('visitantes.ver')).toBe(false);
  });

  it('should scope permissions to sedeActiva when user has multiple sedes', () => {
    mockUser(
      {
        rol_global: 'por_sede',
        sedes_asignadas: [
          { id: 'sede-1', rol: 'admin_sede' },
          { id: 'sede-2', rol: 'anfitrion' },
        ],
      },
      { id: 'sede-2', codigo: 'HV-EST', nombre: 'Estación Norte', rol: 'anfitrion' }
    );

    const { result } = renderHook(() => usePermissions());
    expect(result.current.esAnfitrion).toBe(true);
    expect(result.current.esAdminSede).toBe(false);
    expect(result.current.tienePermiso('admin.config.ver')).toBe(false);
    expect(result.current.tienePermiso('visitantes.ver')).toBe(true);
  });
});

describe('useRoutePermission hook', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const mockUser = (user: any, sedeActiva: any = null) => {
    (useAuthStore as any).mockImplementation((selector: any) => selector({
      user,
      sedeActiva,
      isAuthenticated: !!user,
      setAuth: vi.fn(),
      setSedeActiva: vi.fn(),
      logout: vi.fn(),
    }));
  };

  it('should allow super_admin to access any route', () => {
    mockUser({ rol_global: 'super_admin', sedes_asignadas: [] });

    const { result } = renderHook(() => useRoutePermission('/admin/roles'));
    
    expect(result.current.puedeAcceder).toBe(true);
  });

  it('should deny soloSuperAdmin routes for admin_sede', () => {
    mockUser(
      {
        rol_global: 'por_sede',
        sedes_asignadas: [{ id: 'sede-1', rol: 'admin_sede' }],
      },
      { id: 'sede-1', rol: 'admin_sede' }
    );

    const { result } = renderHook(() => useRoutePermission('/admin/roles'));
    expect(result.current.puedeAcceder).toBe(false);
  });

  it('should check permissions for specific routes', () => {
    mockUser({ 
      rol_global: 'por_sede', 
      sedes_asignadas: [{ rol: 'recepcion' }] 
    });

    const { result } = renderHook(() => useRoutePermission('/recepcion'));
    expect(result.current.puedeAcceder).toBe(true);

    const { result: result2 } = renderHook(() => useRoutePermission('/novedades'));
    expect(result2.current.puedeAcceder).toBe(false);
  });

  it('should allow access for unconfigured routes', () => {
    mockUser({ rol_global: 'por_sede', sedes_asignadas: [] });

    const { result } = renderHook(() => useRoutePermission('/unknown-route'));
    expect(result.current.puedeAcceder).toBe(true);
  });
});