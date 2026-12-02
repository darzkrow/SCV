// Tipos para el módulo de Auditoría e Incidentes (alineados con AuditoriaListSerializer / IncidenteSerializer)

export interface Auditoria {
  id: string;
  sede_codigo?: string;
  usuario_username?: string;
  username: string;
  rol: string;
  accion: string;
  entidad: string;
  entidad_id: string;
  ip_origen: string;
  timestamp: string;
  correlation_id?: string;
  request_id?: string;
}

export interface AuditoriaPaginada {
  data: Auditoria[];
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
}

export interface Incidente {
  id: string;
  sede: string;
  sede_codigo?: string;
  visita: string;
  visita_codigo?: string;
  visita_visitante?: string;
  descripcion: string;
  severidad: 'BAJA' | 'MEDIA' | 'ALTA' | 'CRITICA' | string;
  reportado_por?: string;
  reportado_por_nombre?: string;
  creado_en: string;
  actualizado_en: string;
}
