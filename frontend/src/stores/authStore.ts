import { create } from 'zustand';
import { Usuario, Sede, SedeAsignada } from '../types';

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: Usuario | null;
  sedes: SedeAsignada[];
  sedeActiva: Sede | null;
  isAuthenticated: boolean;
  isLoading: boolean;

  // Acciones
  setAuth: (access: string, refresh: string, user: Usuario, sedes: SedeAsignada[]) => void;
  setAccessToken: (access: string) => void;
  setSedeActiva: (sede: Sede) => void;
  logout: () => void;
  setLoading: (loading: boolean) => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: null,
  refreshToken: null,
  user: null,
  sedes: [],
  sedeActiva: null,
  isAuthenticated: false,
  isLoading: false,

  setAuth: (access, refresh, user, sedes) => {
    // Si la sede activa previa sigue siendo válida, mantenerla; de lo contrario, usar la primera
    const prevSede = get().sedeActiva;
    // API returns sedes with id, codigo, nombre, rol directly (not nested in sede object)
    const defaultSede = sedes.find(s => s.id === prevSede?.id) || sedes[0] || null;

    set({
      accessToken: access,
      refreshToken: refresh,
      user,
      sedes,
      sedeActiva: defaultSede,
      isAuthenticated: true,
      isLoading: false,
    });
  },

  setAccessToken: (access: string) => {
    set({ accessToken: access });
  },

  setSedeActiva: (sede: Sede) => {
    set({ sedeActiva: sede });
  },

  logout: () => {
    set({
      accessToken: null,
      refreshToken: null,
      user: null,
      sedes: [],
      sedeActiva: null,
      isAuthenticated: false,
      isLoading: false,
    });
  },

  setLoading: (loading: boolean) => {
    set({ isLoading: loading });
  },
}));
