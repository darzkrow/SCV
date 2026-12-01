import React from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { usuarioTienePermiso, NAVEGACION_CONFIG } from '../../config/permissions';

export const ProtectedRoute: React.FC = () => {
  const { isAuthenticated, user } = useAuthStore();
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

  // Verificar permisos usando el sistema centralizado
  const tieneAcceso = usuarioTienePermiso(user, navItem.permisosRequeridos);
  
  if (!tieneAcceso) {
    return (
      <div className="p-8 text-center bg-white rounded-xl border border-red-200 my-8">
        <h2 className="text-xl font-bold text-red-600 mb-2">Acceso Restringido</h2>
        <p className="text-sm text-slate-600">
          Su rol ({user?.rol_global}) no tiene privilegios suficientes para acceder a "{navItem.label}".
          <br />
          Permisos requeridos: {navItem.permisosRequeridos.join(', ')}
        </p>
      </div>
    );
  }

  return <Outlet />;
};
