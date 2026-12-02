import React from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { usuarioTienePermiso, NAVEGACION_CONFIG } from '../../config/permissions';
import { ErrorPage } from '../errors/ErrorPage';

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
      <ErrorPage
        code={403}
        description={`Su rol (${rolActual}) no tiene privilegios suficientes para acceder a "${navItem.label}".`}
        detail={`Permisos requeridos: ${navItem.permisosRequeridos.join(', ')}`}
      />
    );
  }

  return <Outlet />;
};
