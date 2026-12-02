import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { useAuthStore } from '../../stores/authStore';

vi.mock('../../stores/authStore', () => ({
  useAuthStore: vi.fn(),
}));

vi.mock('../../config/permissions', () => ({
  NAVEGACION_CONFIG: [
    { label: 'Dashboard', path: '/dashboard', icon: null, permisosRequeridos: ['dashboard.ver'] },
    { label: 'Recepción', path: '/recepcion', icon: null, permisosRequeridos: ['visitantes.crear'] },
    { label: 'Usuarios', path: '/usuarios', icon: null, permisosRequeridos: ['admin.usuarios.ver'] },
  ],
  filtrarNavegacion: vi.fn(),
}));

import { useAuthStore } from '../../stores/authStore';
import { filtrarNavegacion } from '../../config/permissions';

const renderSidebar = (user: any) => {
  (useAuthStore as vi.Mock).mockReturnValue({ user });
  return render(
    <MemoryRouter initialEntries={['/dashboard']}>
      <Sidebar />
    </MemoryRouter>
  );
};

describe('Sidebar component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders navigation items for super_admin', () => {
    (filtrarNavegacion as vi.Mock).mockReturnValue([
      { label: 'Dashboard', path: '/dashboard', icon: null, permisosRequeridos: ['dashboard.ver'] },
      { label: 'Recepción', path: '/recepcion', icon: null, permisosRequeridos: ['visitantes.crear'] },
      { label: 'Usuarios', path: '/usuarios', icon: null, permisosRequeridos: ['admin.usuarios.ver'] },
    ]);

    renderSidebar({ rol_global: 'super_admin', sedes_asignadas: [] });
    expect(screen.getByText('Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Recepción')).toBeInTheDocument();
    expect(screen.getByText('Usuarios')).toBeInTheDocument();
  });

  it('filters items for recepcion role', () => {
    (filtrarNavegacion as vi.Mock).mockReturnValue([
      { label: 'Dashboard', path: '/dashboard', icon: null, permisosRequeridos: ['dashboard.ver'] },
      { label: 'Recepción', path: '/recepcion', icon: null, permisosRequeridos: ['visitantes.crear'] },
    ]);

    renderSidebar({ rol_global: 'por_sede', sedes_asignadas: [{ rol: 'recepcion' }] });
    expect(screen.getByText('Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Recepción')).toBeInTheDocument();
    expect(screen.queryByText('Usuarios')).not.toBeInTheDocument();
  });

  it('shows correct label for navigation', () => {
    (filtrarNavegacion as vi.Mock).mockReturnValue([
      { label: 'Dashboard', path: '/dashboard', icon: null, permisosRequeridos: ['dashboard.ver'] },
    ]);

    renderSidebar({ rol_global: 'super_admin', sedes_asignadas: [] });
    expect(screen.getByText('Navegación Operativa')).toBeInTheDocument();
  });
});