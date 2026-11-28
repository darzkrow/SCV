import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { LoginPage } from './features/auth/LoginPage';
import { ProtectedRoute } from './features/auth/ProtectedRoute';
import { AppLayout } from './components/layout/AppLayout';
import { DashboardPage } from './features/dashboard/DashboardPage';
import { ReceptionPage } from './features/reception/ReceptionPage';
import { VisitorsPage } from './features/visitors/VisitorsPage';
import { BadgesPage } from './features/badges/BadgesPage';
import { ParkingPage } from './features/parking/ParkingPage';
import { NovedadesPage } from './features/novedades/NovedadesPage';
import { ReportsPage } from './features/reports/ReportsPage';

export default function App() {
  return (
    <BrowserRouter
      future={{
        v7_startTransition: true,
        v7_relativeSplatPath: true,
      }}
    >
      <Routes>
        {/* Ruta pública de acceso */}
        <Route path="/login" element={<LoginPage />} />

        {/* Rutas protegidas bajo el Layout General con Soporte PWA */}
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/recepcion" element={<ReceptionPage />} />
            <Route path="/visitantes" element={<VisitorsPage />} />
            <Route path="/carnets" element={<BadgesPage />} />
            <Route path="/estacionamiento" element={<ParkingPage />} />
            <Route path="/novedades" element={<NovedadesPage />} />
            <Route path="/reportes" element={<ReportsPage />} />
          </Route>
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
