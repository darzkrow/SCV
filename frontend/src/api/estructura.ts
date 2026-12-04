import { apiClient } from './client';

export interface EstructuraUnidad {
  id: string;
  area_id: string;
  area_codigo: string;
  area_nombre: string;
  area_naturaleza: string;
  nombre_local: string;
  piso_ubicacion: string;
}

export interface EstructuraDepartamento {
  id: string;
  codigo: string;
  nombre: string;
}

export interface EstructuraSede {
  id: string;
  codigo: string;
  nombre: string;
  tipo_sede: 'PRINCIPAL' | 'SUCURSAL';
  sede_principal: string | null;
  estado: string;
  ciudad: string;
  direccion: string;
  latitud: number | null;
  longitud: number | null;
  personal_count: number;
  visitas_activas_count: number;
  unidades: EstructuraUnidad[];
  departamentos: EstructuraDepartamento[];
}

export interface EstructuraPersonal {
  id: string;
  username: string;
  nombre_completo: string;
  cargo: string;
  rol_global: string;
  departamento_id: string | null;
  departamento_nombre: string | null;
  jefe_inmediato_id: string | null;
  sede_ids: string[];
  rol_principal: string;
}

export interface EstructuraOrganizacionalResponse {
  organizacion: {
    id: string;
    nombre: string;
    rif: string;
  } | null;
  sedes: EstructuraSede[];
  personal: EstructuraPersonal[];
}

export async function getEstructuraOrganizacional(
  sedeId?: string
): Promise<EstructuraOrganizacionalResponse> {
  const params = sedeId ? { sede_id: sedeId } : undefined;
  const response = await apiClient.get<{ data: EstructuraOrganizacionalResponse }>(
    '/organizacion/estructura/',
    { params }
  );
  return response.data.data;
}

export async function updateSedeCoordenadas(
  sedeId: string,
  latitud: number,
  longitud: number
): Promise<void> {
  await apiClient.patch(`/organizacion/sedes/${sedeId}/`, {
    latitud: Number(latitud.toFixed(6)),
    longitud: Number(longitud.toFixed(6)),
  });
}
