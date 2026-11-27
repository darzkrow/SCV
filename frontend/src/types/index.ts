// Tipos globales del Frontend SCGV

export type RolGlobal = 'super_admin' | 'admin_sede' | 'recepcion' | 'seguridad' | 'auditor' | 'anfitrion';

export interface Usuario {
  id: string;
  username: string;
  email: string;
  nombre_completo?: string;
  rol_global: RolGlobal;
  is_active: boolean;
}

export interface Sede {
  id: string;
  codigo: string;
  nombre: string;
  direccion?: string;
  ciudad?: string;
  estado?: string;
  timezone: string;
  activa: boolean;
}

export interface SedeAsignada {
  id: string;
  sede: Sede;
  rol: RolGlobal;
  es_sede_principal: boolean;
}

export interface AuthTokens {
  access: string;
  refresh?: string;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: Usuario;
  sedes: Sede[];
}

export interface TokenRefreshResponse {
  access: string;
}

// ==========================================
// Módulo Visitantes y Visitas
// ==========================================
export type TipoDocumento = 'V' | 'E' | 'J' | 'G' | 'P';

export interface Visitante {
  id: string;
  tipo_documento: TipoDocumento;
  dni: string;
  nombre_completo: string;
  telefono_e164: string;
  foto_actualizada_en?: string;
  consentimiento_datos: boolean;
}

export type EstadoVisita = 
  | 'PRE_REGISTRADO' 
  | 'EN_INSTALACIONES' 
  | 'FINALIZADA' 
  | 'CANCELADA' 
  | 'EXPIRADA';

export type TipoIngreso = 'PEATONAL' | 'VEHICULAR' | 'ACOMPAÑADO';

export interface Visita {
  id: string;
  codigo_visita: string;
  visitante: Visitante;
  sede: string;
  departamento: {
    id: string;
    nombre: string;
    codigo: string;
  };
  anfitrion_nombre: string;
  fecha_cita: string;
  hora_cita_estimada?: string;
  hora_entrada?: string;
  hora_salida?: string;
  estado: EstadoVisita;
  tipo_ingreso: TipoIngreso;
  numero_acompanantes: number;
  carnet_id?: string;
  carnet_numero?: string;
  observaciones_recepcion?: string;
  observaciones_seguridad?: string;
}

// ==========================================
// Módulo Carnets / Credenciales
// ==========================================
export type EstadoCarnet = 
  | 'DISPONIBLE' 
  | 'ASIGNADO' 
  | 'EXTRAVIADO' 
  | 'DAÑADO' 
  | 'RETENIDO';

export interface Carnet {
  id: string;
  sede: string;
  numero: string;
  estado: EstadoCarnet;
  activo: boolean;
  creado_en: string;
}

// ==========================================
// Módulo Estacionamiento
// ==========================================
export type EstadoPuesto = 'LIBRE' | 'OCUPADO' | 'RESERVADO' | 'INACTIVO';

export interface PuestoEstacionamiento {
  id: string;
  codigo: string;
  zona: string;
  nivel?: string;
  tipo: 'regular' | 'reservado' | 'discapacidad' | 'vip' | 'moto' | 'carga';
  estado: EstadoPuesto;
  croquis_x: number;
  croquis_y: number;
  croquis_w: number;
  croquis_h: number;
}

// ==========================================
// Módulo Libro de Novedades (Seguridad)
// ==========================================
export type SeveridadNovedad = 'info' | 'leve' | 'moderado' | 'critico';
export type TipoNovedad = 
  | 'relevo' 
  | 'incidente' 
  | 'acceso_no_auth' 
  | 'comunicacion' 
  | 'averia' 
  | 'visita_imprevista' 
  | 'ronda' 
  | 'fe_erratas' 
  | 'otra';

export interface EntradaNovedad {
  id: string;
  turno_id: string;
  numero_entrada: number;
  tipo: TipoNovedad;
  severidad: SeveridadNovedad;
  guardia_nombre: string;
  created_at: string;
  descripcion: string;
  acciones_tomadas?: string;
  ubicacion_nombre?: string;
  is_locked: boolean;
  entry_hash: string;
}

// ==========================================
// Branding y Temas (from branding.ts)
// ==========================================
export type {
  BrandingConfig,
  BrandingColors,
  ThemeTokens,
  ThemeContextValue,
  ThemeCacheEntry,
} from './branding';

export { DEFAULT_THEME_TOKENS, DEFAULT_BRANDING_CONFIG, CACHE_TTL_MS, CSS_VARIABLES } from './branding';

// ==========================================
// Respuestas Genéricas API
// ==========================================
export interface ApiError {
  detail?: string;
  error?: string;
  message?: string;
  [key: string]: unknown;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
