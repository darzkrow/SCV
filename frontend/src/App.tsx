import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { LoginPage } from './features/auth/LoginPage';
import { ProtectedRoute } from './features/auth/ProtectedRoute';
import { AppLayout } from './components/layout/AppLayout';
import { DashboardPage } from './features/dashboard/DashboardPage';
import { ReceptionPage } from './features/reception/ReceptionPage';
import { GaritaRapidaPage } from './features/reception/GaritaRapidaPage';
import { PreRegistroPortalPage } from './features/visitors/PreRegistroPortalPage';
import { VisitorsPage } from './features/visitors/VisitorsPage';
import { BadgesPage } from './features/badges/BadgesPage';
import { ParkingPage } from './features/parking/ParkingPage';
import { NovedadesPage } from './features/novedades/NovedadesPage';
import { ReportsPage } from './features/reports/ReportsPage';
import { AlertsPage } from './features/alerts/AlertsPage';
import { NotificationsPage } from './features/notifications/NotificationsPage';
import { AuditPage } from './features/audit/AuditPage';
import { UsuariosPage } from './features/users/UsuariosPage';
import { RolesPage } from './features/users/RolesPage';
import { ConfigPage } from './features/config/ConfigPage';
import { OrganizationPage } from './features/organization/OrganizationPage';
import { RolesAdminPage } from './features/roles-admin/RolesAdminPage';
import { SedesPage } from './features/sedes/SedesPage';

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
            <Route path="/pre-registro" element={<PreRegistroPortalPage />} />
            <Route path="/recepcion" element={<ReceptionPage />} />
            <Route path="/garita" element={<GaritaRapidaPage />} />
            <Route path="/visitantes" element={<VisitorsPage />} />
            <Route path="/carnets" element={<BadgesPage />} />
            <Route path="/estacionamiento" element={<ParkingPage />} />
            <Route path="/novedades" element={<NovedadesPage />} />
            <Route path="/reportes" element={<ReportsPage />} />
            <Route path="/alertas" element={<AlertsPage />} />
            <Route path="/notificaciones" element={<NotificationsPage />} />
            <Route path="/auditoria" element={<AuditPage />} />
            <Route path="/usuarios" element={<UsuariosPage />} />
            <Route path="/roles" element={<RolesPage />} />
            <Route path="/configuracion" element={<ConfigPage />} />
            <Route path="/organizacion" element={<OrganizationPage />} />
            <Route path="/admin/roles" element={<RolesAdminPage />} />
            <Route path="/sedes" element={<SedesPage />} />
          </Route>
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
