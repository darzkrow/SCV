import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { useAuthStore } from '../stores/authStore';

// Generador de UUID v4 para cabecera de correlación X-Request-Id
function generateRequestId(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Flag y cola para evitar múltiples llamadas de refresh simultáneas
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (value?: unknown) => void;
  reject: (reason?: unknown) => void;
}> = [];

const processQueue = (error: Error | null, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

// =========================================================================
// Interceptor de Peticiones: Inyección de Token y Contexto de Sede
// =========================================================================
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const { accessToken, sedeActiva } = useAuthStore.getState();

    // 1. Inyección de JWT en memoria (si existe)
    if (accessToken && !config.headers.Authorization) {
      config.headers.Authorization = `Bearer ${accessToken}`;
    }

    // 2. Inyección de cabecera de aislamiento multi-tenant
    if (sedeActiva?.id && !config.headers['X-Sede-Id']) {
      config.headers['X-Sede-Id'] = sedeActiva.id;
    }

    // 3. Inyección de Correlation ID para trazabilidad
    config.headers['X-Request-Id'] = generateRequestId();

    return config;
  },
  (error) => Promise.reject(error)
);

// =========================================================================
// Interceptor de Respuestas: Manejo 401 y Rotación Transparente (Silent Refresh)
// =========================================================================
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };

    // Si recibimos 401 y no hemos reintentado aún esta petición
    if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
      const { refreshToken, logout, setTokens } = useAuthStore.getState();

      // Si no tenemos refresh token, cerramos sesión directamente
      if (!refreshToken) {
        logout();
        return Promise.reject(error);
      }

      if (isRefreshing) {
        // Encolar peticiones concurrentes mientras se renueva el token
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return apiClient(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        // Petición directa sin interceptores para refrescar
        const response = await axios.post<{ access: string; refresh?: string }>('/api/auth/refresh/', {
          refresh: refreshToken,
        });

        const newAccessToken = response.data.access;
        setTokens(newAccessToken, response.data.refresh);

        originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
        processQueue(null, newAccessToken);

        return apiClient(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError as Error, null);
        logout();
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);
