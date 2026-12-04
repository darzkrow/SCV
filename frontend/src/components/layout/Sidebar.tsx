import React, { useState, useEffect, useMemo } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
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
  Bell,
  MessageSquare,
  Shield,
  UserCog,
  Settings,
  Database,
  Building2,
  CalendarPlus,
  ChevronDown,
  ShieldAlert,
  ClipboardList,
  Globe,
  MapPin,
  DoorOpen,
  Zap,
  History,
  HelpCircle,
  Network,
} from 'lucide-react';
import { NAVEGACION_CONFIG, filtrarNavegacion } from '../../config/permissions';

const ICONOS: Record<string, React.ReactNode> = {
  '/dashboard': <LayoutDashboard className="w-5 h-5" />,
  '/pre-registro': <CalendarPlus className="w-4 h-4" />,
  '/recepcion': <UserCheck className="w-4 h-4" />,
  '/garita': <Zap className="w-4 h-4" />,
  '/visitantes': <History className="w-4 h-4" />,
  '/carnets': <CreditCard className="w-4 h-4" />,
  '/estacionamiento': <Car className="w-4 h-4" />,
  '/novedades': <BookOpen className="w-4 h-4" />,
  '/reportes': <BarChart3 className="w-4 h-4" />,
  '/alertas': <Bell className="w-4 h-4" />,
  '/notificaciones': <MessageSquare className="w-4 h-4" />,
  '/auditoria': <Shield className="w-4 h-4" />,
  '/usuarios': <UserCog className="w-4 h-4" />,
  '/roles': <UserCheck className="w-4 h-4" />,
  '/configuracion': <Database className="w-4 h-4" />,
  '/organizacion': <Globe className="w-4 h-4" />,
  '/estructura': <Network className="w-4 h-4" />,
  '/admin/roles': <Shield className="w-4 h-4" />,
  '/sedes': <MapPin className="w-4 h-4" />,
};

interface NavItemExtended {
  label: string;
  path: string;
  icon: React.ReactNode;
  permisosRequeridos: string[];
  soloSuperAdmin?: boolean;
}

interface SidebarCategory {
  id: string;
  label: string;
  icon: React.ReactNode;
  paths: string[];
}

// Orden por flujo de trabajo: lo que se usa a diario en garita va primero;
// la gestión de citas, reportes y administración quedan agrupadas aparte.
// Cada usuario solo ve los items que su rol permite (filtrarNavegacion).
const CATEGORIAS_SIDEBAR: SidebarCategory[] = [
  {
    id: 'garita',
    label: 'Garita y Acceso',
    icon: <DoorOpen className="w-5 h-5" />,
    paths: ['/garita', '/recepcion', '/estacionamiento', '/carnets', '/novedades'],
  },
  {
    id: 'visitas',
    label: 'Visitas y Citas',
    icon: <Users className="w-5 h-5" />,
    paths: ['/pre-registro', '/visitantes'],
  },
  {
    id: 'reportes',
    label: 'Reportes y Auditoría',
    icon: <ClipboardList className="w-5 h-5" />,
    paths: ['/reportes', '/auditoria'],
  },
  {
    id: 'estructura',
    label: 'Estructura y Sedes',
    icon: <Building2 className="w-5 h-5" />,
    paths: ['/organizacion', '/sedes', '/configuracion'],
  },
  {
    id: 'usuarios_roles',
    label: 'Usuarios y Roles',
    icon: <UserCog className="w-5 h-5" />,
    paths: ['/usuarios', '/roles', '/admin/roles'],
  },
];

export const Sidebar: React.FC = () => {
  const { user, sedeActiva } = useAuthStore();
  const tokens = useThemeTokens();
  const location = useLocation();

  // Filtrar navegación usando el sistema centralizado de permisos
  const navItems = useMemo(
    () =>
      filtrarNavegacion(user, NAVEGACION_CONFIG, sedeActiva?.id).map((item) => ({
        ...item,
        icon: ICONOS[item.path] || null,
      })) as NavItemExtended[],
    [user, sedeActiva?.id]
  );

  const dashboardItem = navItems.find((i) => i.path === '/dashboard');

  const categorizedGroups = useMemo(() => {
    const assigned = new Set<string>(['/dashboard']);
    const groups = CATEGORIAS_SIDEBAR.map((cat) => {
      const items = navItems.filter((item) => cat.paths.includes(item.path));
      items.forEach((i) => assigned.add(i.path));
      return { ...cat, items };
    }).filter((g) => g.items.length > 0);

    const extras = navItems.filter((item) => !assigned.has(item.path));
    if (extras.length > 0) {
      groups.push({
        id: 'otros',
        label: 'Otros Módulos',
        icon: <LayoutDashboard className="w-5 h-5" />,
        paths: extras.map((e) => e.path),
        items: extras,
      });
    }
    return groups;
  }, [navItems]);

  const [openCategories, setOpenCategories] = useState<Record<string, boolean>>(() => {
    const initial: Record<string, boolean> = {};
    const activeCat = CATEGORIAS_SIDEBAR.find((c) => c.paths.some((p) => location.pathname.startsWith(p)));
    if (activeCat) {
      initial[activeCat.id] = true;
    } else {
      // Sin ruta activa: abrir el primer grupo que el usuario realmente puede ver
      const first = CATEGORIAS_SIDEBAR.find((c) => c.paths.some((p) => navItems.some((n) => n.path === p)));
      if (first) initial[first.id] = true;
    }
    return initial;
  });

  useEffect(() => {
    const activeCat = categorizedGroups.find((g) =>
      g.items.some((item) => location.pathname.startsWith(item.path))
    );
    if (activeCat) {
      setOpenCategories((prev) => (prev[activeCat.id] ? prev : { ...prev, [activeCat.id]: true }));
    }
  }, [location.pathname, categorizedGroups]);

  const toggleCategory = (catId: string) => {
    setOpenCategories((prev) => ({ ...prev, [catId]: !prev[catId] }));
  };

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
      <div className="space-y-1.5">
        <span
          className="block px-3 py-2 text-[10px] font-bold uppercase tracking-wider"
          style={{ color: 'var(--color-text-tertiary)' }}
        >
          Navegación Operativa
        </span>

        {dashboardItem && (
          <NavLink
            key={dashboardItem.path}
            to={dashboardItem.path}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${isActive ? 'text-white shadow-sm' : 'hover:bg-slate-100 hover:text-slate-900'
              }`
            }
            style={({ isActive }) => ({
              color: isActive ? 'var(--color-text-on-primary)' : 'var(--color-text-secondary)',
              backgroundColor: isActive ? 'var(--color-primary)' : 'transparent',
              borderRadius: 'var(--radius-lg)',
              fontSize: 'var(--font-size-sm)',
              fontWeight: 'var(--font-weight-medium)',
            })}
          >
            <span style={{ color: 'inherit' }}>{dashboardItem.icon}</span>
            <span>{dashboardItem.label}</span>
          </NavLink>
        )}

        {categorizedGroups.map((group) => {
          const isOpen = !!openCategories[group.id];
          const hasActiveChild = group.items.some((item) => location.pathname.startsWith(item.path));

          return (
            <div key={group.id} className="pt-1">
              <button
                type="button"
                onClick={() => toggleCategory(group.id)}
                aria-expanded={isOpen}
                className={`w-full flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-sm font-semibold transition-colors ${hasActiveChild
                    ? 'bg-slate-100 text-slate-900'
                    : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
                  }`}
                style={{
                  borderRadius: 'var(--radius-lg)',
                  color: hasActiveChild ? 'var(--color-primary)' : 'var(--color-text-secondary)',
                }}
              >
                <span className="flex items-center gap-3 min-w-0">
                  <span className="flex-shrink-0">{group.icon}</span>
                  <span className="truncate">{group.label}</span>
                </span>
                <ChevronDown
                  className={`w-4 h-4 flex-shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-180' : 'rotate-0'
                    }`}
                />
              </button>

              <div
                className={`grid transition-all duration-200 ease-in-out ${isOpen ? 'grid-rows-[1fr] opacity-100 mt-1' : 'grid-rows-[0fr] opacity-0'
                  }`}
              >
                <div className="overflow-hidden">
                  <div
                    className="ml-4 pl-3 border-l space-y-1 py-0.5"
                    style={{ borderColor: 'var(--color-border)' }}
                  >
                    {group.items.map((item) => (
                      <NavLink
                        key={item.path}
                        to={item.path}
                        className={({ isActive }) =>
                          `flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${isActive
                            ? 'text-white shadow-sm'
                            : 'hover:bg-slate-100 hover:text-slate-900'
                          }`
                        }
                        style={({ isActive }) => ({
                          color: isActive
                            ? 'var(--color-text-on-primary)'
                            : 'var(--color-text-secondary)',
                          backgroundColor: isActive
                            ? 'var(--color-primary)'
                            : 'transparent',
                          borderRadius: 'var(--radius-md)',
                        })}
                      >
                        <span style={{ color: 'inherit' }}>{item.icon}</span>
                        <span className="truncate">{item.label}</span>
                      </NavLink>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <div
        className="border-t pt-3 space-y-2"
        style={{
          borderColor: 'var(--color-border)',
          color: 'var(--color-text-tertiary)',
        }}
      >
        <NavLink
          to="/ayuda"
          className={({ isActive }) =>
            `flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-semibold transition-colors ${
              isActive ? 'text-white shadow-sm' : 'hover:bg-slate-100 hover:text-slate-900'
            }`
          }
          style={({ isActive }) => ({
            color: isActive ? 'var(--color-text-on-primary)' : 'var(--color-text-secondary)',
            backgroundColor: isActive ? 'var(--color-primary)' : 'transparent',
            borderRadius: 'var(--radius-md)',
          })}
        >
          <HelpCircle className="w-4 h-4 shrink-0" />
          <span>Centro de Ayuda y Manuales</span>
        </NavLink>
        <div className="px-3 text-[11px]">
          {tokens?.nombreSistema || 'SCGV'} v2.0 · Plataforma Segura
        </div>
      </div>
    </aside>
  );
};

export default Sidebar;