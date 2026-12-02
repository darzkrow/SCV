import React from 'react';
import { Link, Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { usuarioTienePermiso, NAVEGACION_CONFIG } from '../../config/permissions';

export const ProtectedRoute: React.FC = () => {
  const { isAuthenticated, user, sedeActiva } = useAuthStore();
  const location = useLocation();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  // Super admin tiene acceso a todo
  if (user?.rol_global === 'super_admin') {
    return <Outlet />;
  }

  // Encontrar configuración de navegación para la ruta actual
  const navItem = NAVEGACION_CONFIG.find(item => item.path === location.pathname);
  
  // Si no hay configuración específica, permitir acceso (ej. rutas anidadas)
  if (!navItem) {
    return <Outlet />;
  }

  // Verificar restricción exclusiva de super_admin y permisos por sede activa
  const tieneAcceso =
    !navItem.soloSuperAdmin &&
    usuarioTienePermiso(user, navItem.permisosRequeridos, sedeActiva?.id);

  const rolActual =
    user?.rol_global === 'por_sede'
      ? sedeActiva?.rol || 'por_sede'
      : user?.rol_global;
  
  if (!tieneAcceso) {
    return (
      <div className="p-8 text-center bg-white rounded-xl border border-red-200 my-8 space-y-4">
        <h2 className="text-xl font-bold text-red-600">Acceso Restringido</h2>
        <p className="text-sm text-slate-600">
          Su rol (<strong>{rolActual}</strong>) no tiene privilegios suficientes para acceder a &quot;{navItem.label}&quot;.
          <br />
          Permisos requeridos: {navItem.permisosRequeridos.join(', ')}
        </p>
        <div>
          <Link
            to="/dashboard"
            className="inline-flex items-center px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors"
          >
            Volver al Panel Principal
          </Link>
        </div>
      </div>
    );
  }

  return <Outlet />;
};
