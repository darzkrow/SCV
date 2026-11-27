import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { useThemeTokens } from '../../contexts/ThemeContext';
import {
  LayoutDashboard,
  UserCheck,
  Users,
  CreditCard,
  Car,
  BookOpen,
  BarChart3,
} from 'lucide-react';

interface NavItem {
  label: string;
  path: string;
  icon: React.ReactNode;
  allowedRoles?: string[];
}

export const Sidebar: React.FC = () => {
  const { user } = useAuthStore();
  const tokens = useThemeTokens();
  const userRole = user?.rol_global || '';

  const navItems: NavItem[] = [
    {
      label: 'Panel Principal',
      path: '/dashboard',
      icon: <LayoutDashboard className="w-5 h-5" />,
    },
    {
      label: 'Recepción & Check-in',
      path: '/recepcion',
      icon: <UserCheck className="w-5 h-5" />,
      allowedRoles: ['super_admin', 'admin_sede', 'recepcion'],
    },
    {
      label: 'Historial de Visitantes',
      path: '/visitantes',
      icon: <Users className="w-5 h-5" />,
      allowedRoles: ['super_admin', 'admin_sede', 'recepcion', 'auditor'],
    },
    {
      label: 'Control de Carnets',
      path: '/carnets',
      icon: <CreditCard className="w-5 h-5" />,
      allowedRoles: ['super_admin', 'admin_sede', 'recepcion', 'seguridad'],
    },
    {
      label: 'Control Vehicular',
      path: '/estacionamiento',
      icon: <Car className="w-5 h-5" />,
      allowedRoles: ['super_admin', 'admin_sede', 'recepcion', 'seguridad'],
    },
    {
      label: 'Libro de Novedades',
      path: '/novedades',
      icon: <BookOpen className="w-5 h-5" />,
      allowedRoles: ['super_admin', 'admin_sede', 'seguridad', 'auditor'],
    },
    {
      label: 'Reportes y Métricas',
      path: '/reportes',
      icon: <BarChart3 className="w-5 h-5" />,
      allowedRoles: ['super_admin', 'admin_sede', 'auditor'],
    },
  ];

  const visibleItems = navItems.filter((item) => {
    if (!item.allowedRoles) return true;
    return item.allowedRoles.includes(userRole);
  });

  return (
    <aside
      className="w-64 flex-shrink-0 border-r min-h-[calc(100vh-4rem)] p-4 flex flex-col justify-between"
      style={{
        width: 'var(--sidebar-width)',
        borderColor: 'var(--color-border)',
        backgroundColor: 'var(--color-surface-card)',
        minHeight: `calc(100vh - var(--header-height))`,
      }}
    >
      <div className="space-y-1">
        <span
          className="block px-3 py-2 text-[10px] font-bold uppercase tracking-wider"
          style={{ color: 'var(--color-text-tertiary)' }}
        >
          Navegación Operativa
        </span>
        {visibleItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? 'text-white shadow-sm'
                  : 'hover:text-slate-900'
              }`
            }
            style={({ isActive }) => ({
              color: isActive
                ? 'var(--color-text-on-primary)'
                : 'var(--color-text-secondary)',
              backgroundColor: isActive
                ? 'var(--color-primary)'
                : 'transparent',
              borderRadius: 'var(--radius-lg)',
              fontSize: 'var(--font-size-sm)',
              fontWeight: 'var(--font-weight-medium)',
            })}
          >
            <span style={{ color: 'inherit' }}>{item.icon}</span>
            <span>{item.label}</span>
          </NavLink>
        ))}
      </div>

      <div
        className="border-t pt-3 px-3 text-[11px]"
        style={{
          borderColor: 'var(--color-border)',
          color: 'var(--color-text-tertiary)',
        }}
      >
        {tokens?.nombreSistema || 'SCGV'} v2.0 · Plataforma Segura
      </div>
    </aside>
  );
};

export default Sidebar;