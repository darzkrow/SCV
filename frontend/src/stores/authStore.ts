import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { Usuario, SedeAsignada } from '../types';
import { clearSensitiveGaritaStores } from '../services/garitaDb';

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: Usuario | null;
  sedes: SedeAsignada[];
  sedeActiva: SedeAsignada | null;
  isAuthenticated: boolean;
  isLoading: boolean;

  // Acciones
  setAuth: (access: string, refresh: string, user: Usuario, sedes: SedeAsignada[]) => void;
  setAccessToken: (access: string) => void;
  setTokens: (access: string, refresh?: string) => void;
  setSedeActiva: (sede: SedeAsignada) => void;
  logout: () => void;
  setLoading: (loading: boolean) => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      sedes: [],
      sedeActiva: null,
      isAuthenticated: false,
      isLoading: false,

      setAuth: (access, refresh, user, sedes) => {
        const rawUserSedes = (user as any)?.sedes_asignadas || (user as any)?.sedes || [];
        const normalizedSedes: SedeAsignada[] = sedes && sedes.length > 0 ? sedes : rawUserSedes;
        const userWithSedes: Usuario = {
          ...user,
          sedes_asignadas:
            user.sedes_asignadas && user.sedes_asignadas.length > 0
              ? user.sedes_asignadas
              : (normalizedSedes as any),
        };

        const prevSede = get().sedeActiva;
        const defaultSede = normalizedSedes.find((s) => s.id === prevSede?.id) || normalizedSedes[0] || null;

        set({
          accessToken: access,
          refreshToken: refresh,
          user: userWithSedes,
          sedes: normalizedSedes,
          sedeActiva: defaultSede,
          isAuthenticated: true,
          isLoading: false,
        });
      },

      setAccessToken: (access: string) => {
        set({ accessToken: access });
      },

      setTokens: (access: string, refresh?: string) => {
        set((state) => ({
          accessToken: access,
          refreshToken: refresh || state.refreshToken,
        }));
      },

      setSedeActiva: (sede: SedeAsignada) => {
        set({ sedeActiva: sede });
      },

      logout: () => {
        if (typeof caches !== 'undefined') {
          void caches.delete('api-cache');
        }
        void clearSensitiveGaritaStores();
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
    }),
    {
      name: 'scgv-auth-session',
      storage: createJSONStorage(() => sessionStorage),
      partialize: (state) => ({
        refreshToken: state.refreshToken,
        user: state.user,
        sedes: state.sedes,
        sedeActiva: state.sedeActiva,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
