import React from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { RolGlobal } from '../../types';

interface ProtectedRouteProps {
  allowedRoles?: RolGlobal[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ allowedRoles }) => {
  const { isAuthenticated, user } = useAuthStore();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && user && !allowedRoles.includes(user.rol_global)) {
    return (
      <div className="p-8 text-center bg-white rounded-xl border border-red-200 my-8">
        <h2 className="text-xl font-bold text-red-600 mb-2">Acceso Restringido</h2>
        <p className="text-sm text-slate-600">
          Su rol ({user.rol_global}) no tiene privilegios suficientes para acceder a este módulo.
        </p>
      </div>
    );
  }

  return <Outlet />;
};
