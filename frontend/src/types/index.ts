// Tipos globales del Frontend SCGV

export type RolGlobal = 'super_admin' | 'auditor_global' | 'por_sede';

export type RolSede = 'admin_sede' | 'recepcion' | 'seguridad' | 'auditor_local' | 'anfitrion';

export interface Usuario {
  id: string;
  username: string;
  email: string;
  nombre_completo?: string;
  cargo?: string;
  jefe_inmediato?: string | null;
  jefe_inmediato_id?: string | null;
  jefe_inmediato_nombre?: string | null;
  rol_global: RolGlobal;
  departamento?: string | null;
  departamento_id?: string | null;
  departamento_codigo?: string | null;
  departamento_nombre?: string | null;
  is_active: boolean;
  is_staff?: boolean;
  creado_en?: string;
  organizacion?: string;
  sedes_asignadas?: UsuarioSede[];
  sedes_count?: number;
}

export interface Sede {
  id: string;
  codigo: string;
  nombre: string;
  tipo_sede?: 'PRINCIPAL' | 'SUCURSAL';
  sede_principal?: string | null;
  sede_principal_codigo?: string | null;
  sede_principal_nombre?: string | null;
  prefijo_carnet?: string;
  sucursales_count?: number;
  direccion?: string;
  ciudad?: string;
  estado?: string;
  timezone: string;
  activa: boolean;
}

/**
 * Sede asignada a un usuario - matches API response from CustomTokenObtainPairSerializer
 * API returns: { id, codigo, nombre, rol } directly (not nested)
 */
export interface SedeAsignada {
  id: string;
  codigo: string;
  nombre: string;
  tipo_sede?: 'PRINCIPAL' | 'SUCURSAL';
  sede_principal_id?: string | null;
  prefijo_carnet?: string;
  rol: RolSede;
  sede_unidad_id?: string | null;
  sede_unidad_nombre?: string | null;
  piso_ubicacion?: string | null;
  es_sede_principal?: boolean;
}

export interface AuthTokens {
  access: string;
  refresh?: string;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: Usuario;
  sedes: SedeAsignada[];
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
  visitas_totales?: number;
  ultima_visita?: string | null;
  consentimiento?: boolean;
  bloqueado?: boolean;
  ultima_sede_id?: string | null;
  ultima_sede_codigo?: string | null;
  ultima_sede_nombre?: string | null;
  ultimo_departamento_id?: string | null;
  ultimo_departamento_nombre?: string | null;
  ultimo_departamento_codigo?: string | null;
  ultimo_anfitrion?: string | null;
  ultimo_estado?: EstadoVisita | null;
  ultimo_carnet?: string | null;
}

export type EstadoVisita = 
  | 'PRE_REGISTRADO' 
  | 'EN_INSTALACIONES' 
  | 'FINALIZADA' 
  | 'CANCELADA' 
  | 'EXPIRADA';

export type TipoIngreso = 'PEATONAL' | 'VEHICULAR' | 'ACOMPAÑADO';

export type NaturalezaArea = 'CENTRAL' | 'DESCONCENTRADA' | 'DESCENTRALIZADA' | 'ADJUNTA';

export interface AreaFuncional {
  id: string;
  organizacion: string;
  codigo: string;
  nombre: string;
  naturaleza: NaturalezaArea;
  activa: boolean;
}

export interface SedeUnidad {
  id: string;
  sede: string;
  sede_codigo?: string;
  sede_nombre?: string;
  sede_estado?: string;
  area: string;
  area_codigo?: string;
  area_nombre?: string;
  area_naturaleza?: NaturalezaArea;
  nombre_local: string;
  piso_ubicacion?: string;
  activa?: boolean;
}

export interface TerritorioSede {
  id: string;
  codigo: string;
  nombre: string;
  estado: string;
  tipo_sede: string;
  sede_principal: string | null;
  unidades: SedeUnidad[];
}

export interface TerritorioEstado {
  estado: string;
  sedes: TerritorioSede[];
}

export interface Visita {
  id: string;
  codigo_visita: string;
  visitante?: Visitante;
  visitante_nombre?: string;
  visitante_dni?: string;
  visitante_tipo_documento?: string;
  sede: string;
  sede_codigo?: string;
  sede_nombre?: string;
  sede_estado?: string;
  sede_unidad?: string | null;
  sede_unidad_nombre?: string | null;
  area_id?: string | null;
  area_nombre?: string | null;
  area_naturaleza?: string | null;
  departamento: string | {
    id: string;
    nombre: string;
    codigo?: string;
  };
  departamento_nombre?: string;
  departamento_codigo?: string;
  anfitrion_nombre: string;
  motivo_categoria?: string;
  empresa_procedencia?: string;
  familiar_de_empleado?: string;
  parentesco?: string;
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
  | 'VIP_PERMANENTE'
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
  reportado_por_nombre?: string;
  reportado_por_dni?: string;
  created_at: string;
  descripcion: string;
  acciones_tomadas?: string;
  ubicacion_nombre?: string;
  is_locked: boolean;
  entry_hash: string;
}

export interface TurnoGuardia {
  id: string;
  numero_folio: string;
  turno: string;
  turno_display: string;
  fecha: string;
  hora_inicio: string;
  hora_fin: string | null;
  guardia_relevo_nombre: string;
  supervisor_cierre_nombre: string | null;
  is_closed: boolean;
  seal_hash: string | null;
  total_entradas: number;
  created_at: string;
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

// Formato de paginación personalizado usado por el backend SCGV
export interface PaginatedResponseCustom<T> {
  data: T[];
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
}

// ==============================================================================
// MÓDULO USUARIOS Y ROLES
// ==============================================================================

export interface UsuarioSede {
  id: string;
  usuario: string;
  usuario_username: string;
  usuario_nombre: string;
  sede: string;
  sede_codigo: string;
  sede_nombre: string;
  rol: RolSede;
  creado_en?: string;
}

export interface UsuarioSedeInput {
  sede_id: string;
  rol: string;
  sede_unidad_id?: string | null;
  tipo_alcance?: string;
}

export interface UsuarioCreate {
  username: string;
  email: string;
  nombre_completo: string;
  cargo?: string;
  jefe_inmediato?: string | null;
  rol_global: string;
  departamento?: string | null;
  password: string;
  sedes?: UsuarioSedeInput[];
}

export interface UsuarioUpdate {
  email?: string;
  nombre_completo?: string;
  cargo?: string;
  jefe_inmediato?: string | null;
  rol_global?: string;
  departamento?: string | null;
  is_active?: boolean;
  is_staff?: boolean;
  sedes?: UsuarioSedeInput[];
}

// ==============================================================================
// CONFIGURACIÓN SEDE
// ==============================================================================

export interface ConfiguracionSede {
  id: string;
  clave: string;
  valor: any;
  descripcion?: string;
  actualizado_en: string;
}

// ==============================================================================
// DEPARTAMENTOS
// ==============================================================================

export interface Departamento {
  id: string;
  codigo: string;
  nombre: string;
  activo: boolean;
  sede?: string;
}

// ==============================================================================
// ORGANIZACIÓN
// ==============================================================================

export interface Organizacion {
  id: string;
  nombre: string;
  rif: string;
  activa: boolean;
  creado_en: string;
  actualizado_en: string;
}

export interface OrganizacionConfig {
  nombre_corto: string;
  nombre_completo: string;
  logo_url: string;
  favicon_url: string;
  color_primario: string;
  color_secundario: string;
  color_acento: string;
  color_fondo: string;
  color_texto: string;
  fuente_url: string;
  dominio_personalizado: string;
  subdominio_default: string;
  pais_codigo_iso: string;
  zona_horaria_default: string;
  formato_hora_12h: boolean;
  idiomas_soportados: string[];
  idioma_default: string;
  tipos_documento_validos: Record<string, string>;
  regex_documento_por_tipo: Record<string, string>;
  prefijos_telefono_permitidos: string[];
  retencion_fotos_dias: number;
  retencion_visitas_dias: number;
  retencion_auditoria_dias: number;
  retencion_novedades_dias: number;
  anonimizar_despues_retencion: boolean;
  max_visitas_dia_por_sede: number;
  max_carnets_por_sede: number;
  tiempo_gracia_alerta_minutos: number;
  max_intentos_whatsapp: number;
  webhook_urls: Record<string, string>;
  api_keys_externas: Record<string, string>;
}
