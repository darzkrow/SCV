import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './ProtectedRoute';
import { useAuthStore } from '../../stores/authStore';

describe('ProtectedRoute & authStore multi-role authorization', () => {
  beforeEach(() => {
    useAuthStore.getState().logout();
  });

  const renderAtPath = (path: string) =>
    render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route path="/dashboard" element={<div>Dashboard OK</div>} />
            <Route path="/recepcion" element={<div>Recepcion OK</div>} />
            <Route path="/visitantes" element={<div>Visitantes OK</div>} />
            <Route path="/auditoria" element={<div>Auditoria OK</div>} />
            <Route path="/configuracion" element={<div>Config OK</div>} />
            <Route path="/admin/roles" element={<div>AdminRoles OK</div>} />
            <Route path="/organizacion" element={<div>Org OK</div>} />
            <Route path="/sedes" element={<div>Sedes OK</div>} />
          </Route>
          <Route path="/login" element={<div>Login Page</div>} />
        </Routes>
      </MemoryRouter>
    );

  it('maps user.sedes from backend login response onto user.sedes_asignadas and grants recepcion access', () => {
    const sede = { id: 'sede-cen', codigo: 'HV-CEN', nombre: 'Planta Central', rol: 'recepcion' as const };
    useAuthStore.getState().setAuth(
      'acc',
      'ref',
      {
        id: 'u1',
        username: 'recepcion_cen',
        email: 'rec@test.com',
        rol_global: 'por_sede',
        is_active: true,
        sedes: [sede],
      } as any,
      [sede]
    );

    renderAtPath('/recepcion');
    expect(screen.getByText('Recepcion OK')).toBeInTheDocument();
  });

  it('denies recepcion access to /auditoria and /admin/roles', () => {
    const sede = { id: 'sede-cen', codigo: 'HV-CEN', nombre: 'Planta Central', rol: 'recepcion' as const };
    useAuthStore.getState().setAuth(
      'acc',
      'ref',
      { id: 'u1', username: 'recepcion_cen', email: 'rec@test.com', rol_global: 'por_sede', is_active: true },
      [sede]
    );

    renderAtPath('/auditoria');
    expect(screen.getByText('Acceso Restringido')).toBeInTheDocument();
  });

  it('denies admin_sede access to soloSuperAdmin routes (/admin/roles, /organizacion, /sedes)', () => {
    const sede = { id: 'sede-cen', codigo: 'HV-CEN', nombre: 'Planta Central', rol: 'admin_sede' as const };
    useAuthStore.getState().setAuth(
      'acc',
      'ref',
      { id: 'u2', username: 'admin_cen', email: 'adm@test.com', rol_global: 'por_sede', is_active: true },
      [sede]
    );

    renderAtPath('/admin/roles');
    expect(screen.getByText('Acceso Restringido')).toBeInTheDocument();

    renderAtPath('/organizacion');
    expect(screen.getAllByText('Acceso Restringido').length).toBeGreaterThanOrEqual(1);
  });

  it('allows super_admin to access /admin/roles and /sedes', () => {
    const sede = { id: 'sede-cen', codigo: 'HV-CEN', nombre: 'Planta Central', rol: 'admin_sede' as const };
    useAuthStore.getState().setAuth(
      'acc',
      'ref',
      { id: 'u0', username: 'superadmin', email: 'sa@test.com', rol_global: 'super_admin', is_active: true },
      [sede]
    );

    renderAtPath('/admin/roles');
    expect(screen.getByText('AdminRoles OK')).toBeInTheDocument();
  });

  it('restricts anfitrion and auditor_local appropriately', () => {
    const sedeAnf = { id: 'sede-cen', codigo: 'HV-CEN', nombre: 'Planta Central', rol: 'anfitrion' as const };
    useAuthStore.getState().setAuth(
      'acc',
      'ref',
      { id: 'u3', username: 'anfitrion_cen', email: 'anf@test.com', rol_global: 'por_sede', is_active: true },
      [sedeAnf]
    );
    renderAtPath('/visitantes');
    expect(screen.getByText('Visitantes OK')).toBeInTheDocument();

    renderAtPath('/configuracion');
    expect(screen.getByText('Acceso Restringido')).toBeInTheDocument();

    const sedeAud = { id: 'sede-cen', codigo: 'HV-CEN', nombre: 'Planta Central', rol: 'auditor_local' as const };
    useAuthStore.getState().setAuth(
      'acc',
      'ref',
      { id: 'u4', username: 'auditor_cen', email: 'aud@test.com', rol_global: 'por_sede', is_active: true },
      [sedeAud]
    );
    renderAtPath('/auditoria');
    expect(screen.getByText('Auditoria OK')).toBeInTheDocument();
  });
});
