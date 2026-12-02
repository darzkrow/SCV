// API helpers for Usuarios module
import { apiClient } from './client';
import type { Usuario, UsuarioSede, PaginatedResponseCustom } from '../types';

export const listUsuarios = async (
  params?: {
    q?: string;
    rol_global?: string;
    is_active?: boolean;
    page?: number;
    page_size?: number;
  }
): Promise<PaginatedResponseCustom<Usuario>> =>
  (await apiClient.get(`/usuarios/`, { params })).data;

export const getUsuario = async (
  userId: string
): Promise<Usuario> =>
  (await apiClient.get(`/usuarios/${userId}/`)).data.data;

export const createUsuario = async (
  data: {
    username: string;
    email: string;
    nombre_completo: string;
    cargo?: string;
    jefe_inmediato?: string | null;
    rol_global: string;
    departamento?: string | null;
    password: string;
    sedes?: Array<{ sede_id: string; rol: string; sede_unidad_id?: string | null; tipo_alcance?: string }>;
  }
): Promise<Usuario> =>
  (await apiClient.post(`/usuarios/`, data)).data.data;

export const updateUsuario = async (
  userId: string,
  data: Partial<Usuario>
): Promise<Usuario> =>
  (await apiClient.patch(`/usuarios/${userId}/`, data)).data.data;

export const deleteUsuario = async (userId: string): Promise<void> =>
  await apiClient.delete(`/usuarios/${userId}/`);

export const resetUserPassword = async (
  userId: string,
  newPassword: string
): Promise<{ message: string }> =>
  (await apiClient.post(`/usuarios/${userId}/reset-password/`, { new_password: newPassword })).data.data;

// ==============================================================================
// USUARIO SEDE (ROLES)
// ==============================================================================

export const listUsuarioSedes = async (
  userId: string
): Promise<UsuarioSede[]> =>
  (await apiClient.get(`/usuarios/${userId}/sedes/`)).data.data;

export const createUsuarioSede = async (
  userId: string,
  data: { sede: string; rol: string; permisos_extra?: string[]; permisos_denegados?: string[] }
): Promise<UsuarioSede> =>
  (await apiClient.post(`/usuarios/${userId}/sedes/`, { ...data, usuario: userId })).data.data;

export const updateUsuarioSede = async (
  userId: string,
  sedeId: string,
  data: { rol?: string; permisos_extra?: string[]; permisos_denegados?: string[] }
): Promise<UsuarioSede> =>
  (await apiClient.patch(`/usuarios/${userId}/sedes/${sedeId}/`, data)).data.data;

export const deleteUsuarioSede = async (userId: string, sedeId: string): Promise<void> =>
  await apiClient.delete(`/usuarios/${userId}/sedes/${sedeId}/`);

// ==============================================================================
// ROLES Y PERMISOS PARAMETRIZABLES
// ==============================================================================

export interface RolPermisoItem {
  id: string;
  organizacion: string | null;
  rol: string;
  nombre_display: string;
  descripcion: string;
  permisos: string[];
  es_sistema: boolean;
  actualizado_en: string;
}

export const listRolesPermisos = async (): Promise<RolPermisoItem[]> =>
  (await apiClient.get('/roles-permisos/')).data.data;

export const createRolPermiso = async (data: {
  rol: string;
  nombre_display: string;
  descripcion?: string;
  permisos: string[];
}): Promise<RolPermisoItem> =>
  (await apiClient.post('/roles-permisos/', data)).data.data;

export const updateRolPermiso = async (
  rolId: string,
  data: Partial<Pick<RolPermisoItem, 'nombre_display' | 'descripcion' | 'permisos'>>
): Promise<RolPermisoItem> =>
  (await apiClient.patch(`/roles-permisos/${rolId}/`, data)).data.data;