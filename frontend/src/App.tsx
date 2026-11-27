import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './components/ThemeProvider';
import { useFavicon } from './hooks/useFavicon';
import { LoginPage } from './features/auth/LoginPage';
import { ProtectedRoute } from './features/auth/ProtectedRoute';
import { AppLayout } from './components/layout/AppLayout';
import { DashboardPage } from './features/dashboard/DashboardPage';

// Componente placeholder para módulos en desarrollo continuo
const ModulePlaceholder: React.FC<{ title: string; description: string }> = ({ title, description }) => (
  <div className="bg-white p-8 rounded-2xl border border-slate-200 shadow-sm text-center max-w-xl mx-auto my-12" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)', borderRadius: 'var(--radius-2xl)', boxShadow: 'var(--shadow-sm)' }}>
    <div className="w-12 h-12 bg-primary/10 text-primary rounded-xl flex items-center justify-center mx-auto mb-3 font-bold text-lg" style={{ backgroundColor: 'var(--color-primary-light)', color: 'var(--color-primary)', borderRadius: 'var(--radius-xl)' }}>
      ✓
    </div>
    <h2 className="text-xl font-bold text-slate-800 mb-1" style={{ color: 'var(--color-text-primary)', fontSize: 'var(--font-size-xl)', fontWeight: 'var(--font-weight-bold)' }}>{title}</h2>
    <p className="text-sm text-slate-500 mb-4" style={{ color: 'var(--color-text-secondary)', fontSize: 'var(--font-size-sm)' }}>{description}</p>
    <div className="text-xs bg-slate-50 text-slate-600 p-3 rounded-lg border border-slate-100 font-mono" style={{ backgroundColor: 'var(--color-surface)', color: 'var(--color-text-secondary)', borderColor: 'var(--color-border)', borderRadius: 'var(--radius-lg)', fontSize: 'var(--font-size-xs)', fontFamily: 'var(--font-family-mono)' }}>
      Módulo integrado en el Layout Seguro de SCGV
    </div>
  </div>
);

/**
 * App Wrapper with ThemeProvider and Favicon Management
 */
const AppInner: React.FC = () => {
  // Initialize dynamic favicon and title from branding
  useFavicon({ titleSuffix: 'SCGV', includeOrgName: true });

  return (
    <BrowserRouter>
      <Routes>
        {/* Ruta pública de acceso */}
        <Route path="/login" element={<LoginPage />} />

        {/* Rutas protegidas bajo el Layout General */}
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route
              path="/recepcion"
              element={
                <ModulePlaceholder
                  title="Módulo de Recepción y Check-in"
                  description="Búsqueda de pre-registros, validación de DNI y captura fotográfica."
                />
              }
            />
            <Route
              path="/visitantes"
              element={
                <ModulePlaceholder
                  title="Historial de Visitantes"
                  description="Directorio de visitas frecuentes y consulta de expedientes."
                />
              }
            />
            <Route
              path="/carnets"
              element={
                <ModulePlaceholder
                  title="Control de Carnets Físicos"
                  description="Inventario de credenciales por sede y control de asignaciones."
                />
              }
            />
            <Route
              path="/estacionamiento"
              element={
                <ModulePlaceholder
                  title="Control de Estacionamiento y Croquis"
                  description="Mapa interactivo y registro de acceso vehicular."
                />
              }
            />
            <Route
              path="/novedades"
              element={
                <ModulePlaceholder
                  title="Libro Digital de Novedades"
                  description="Bitácora de seguridad perimetral y eventos inmutables."
                />
              }
            />
            <Route
              path="/reportes"
              element={
                <ModulePlaceholder
                  title="Reportes y Estadísticas"
                  description="Métricas operativas y auditoría de accesos."
                />
              }
            />
          </Route>
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  );
};

/**
 * Main App Component
 * Wraps entire application with ThemeProvider for white-label theming
 */
export default function App() {
  return (
    <ThemeProvider>
      <AppInner />
    </ThemeProvider>
  );
}