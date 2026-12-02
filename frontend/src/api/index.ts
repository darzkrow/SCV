// Barrel export for all API modules
export { apiClient } from './client';
export { offlineApiClient, useOfflineApi, initOfflineSync } from './offlineClient';

// Auth
export { login, refreshToken, logout } from './auth';

// Visitors
export {
  getVisitasActivas,
  buscarVisitas,
  preRegistrarVisita,
  checkIn,
  checkOut,
  subirFotoVisitante,
} from './visitors';

// Badges (Carnets)
export {
  listCarnets,
  createCarnet,
  createCarnetLote,
  updateCarnet,
  deleteCarnet,
  getCarnetsDisponibles,
} from './badges';

// Parking
export {
  listPuestos,
  getPuestosActivos,
  ocuparPuesto,
  liberarPuesto,
} from './parking';

// Alerts
export type { Alerta, AlertaPaginada } from './alerts';
export {
  listAlertas,
  getAlerta,
  resolverAlerta,
  getAlertasActivas,
} from './alerts';

// Novedades
export type { TurnoGuardia } from './novedades';
export {
  listTurnos,
  getTurno,
  crearTurno,
  listEntradas,
  crearEntrada,
  validarQR,
} from './novedades';

// Notifications (SMS/WhatsApp)
export type { NotificationConfig, NotificationResult } from './notifications';
export { sendNotification, getNotificationConfig } from './notifications';

// Branding
export { getBrandingActivo, getConfigEfectiva } from './branding';

// Audit
export {
  listAuditorias,
  verificarIntegridadAuditoria,
  listIncidentes,
  createIncidente,
} from './audit';
