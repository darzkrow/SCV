import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { useThemeTokens, useBranding } from '../../contexts/ThemeContext';
import { apiClient } from '../../api/client';
import { Input } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Lock, User, ShieldCheck } from 'lucide-react';
import { LoginResponse } from '../../types';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { setAuth } = useAuthStore();
  const tokens = useThemeTokens();
  const branding = useBranding();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!username.trim() || !password) {
      setError('Por favor ingrese su usuario y contraseña');
      return;
    }

    setIsLoading(true);

    try {
      // Petición de autenticación
      const response = await apiClient.post<LoginResponse>('/auth/login/', {
        username: username.trim(),
        password,
      });

      const { access, refresh, user, sedes } = response.data;
      setAuth(access, refresh, user, sedes || []);
      navigate('/dashboard', { replace: true });
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string; error?: string } } };
      const msg =
        axiosErr.response?.data?.detail ||
        axiosErr.response?.data?.error ||
        'Credenciales incorrectas o servidor no disponible';
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const systemName = branding?.nombre_corto || tokens?.nombreSistema || 'SCGV';
  const orgName = branding?.nombre_completo || tokens?.nombreOrganizacion || 'Hidroven';
  const logoUrl = branding?.logo_url || tokens?.urlLogo;

  return (
    <div
      className="min-h-screen flex flex-col justify-center items-center p-4"
      style={{
        backgroundColor: 'var(--color-background)',
        minHeight: '100vh',
        fontFamily: 'var(--font-family)',
      }}
    >
      <div className="w-full max-w-md space-y-6">
        {/* Cabecera institucional */}
        <div className="text-center space-y-2">
          {logoUrl ? (
            <img
              src={logoUrl}
              alt={systemName}
              className="mx-auto h-14 w-auto"
              style={{ height: '3.5rem' }}
            />
          ) : (
            <div
              className="mx-auto w-14 h-14 rounded-2xl flex items-center justify-center shadow-md"
              style={{
                backgroundColor: 'var(--color-primary)',
                color: 'var(--color-text-on-primary)',
                borderRadius: 'var(--radius-2xl)',
                boxShadow: 'var(--shadow-md)',
              }}
            >
              <ShieldCheck className="w-8 h-8" />
            </div>
          )}
          <h1
            className="text-2xl font-bold tracking-tight"
            style={{
              color: 'var(--color-text-primary)',
              fontSize: 'var(--font-size-2xl)',
              fontWeight: 'var(--font-weight-bold)',
            }}
          >
            {systemName} · <span style={{ color: 'var(--color-primary)' }}>{orgName}</span>
          </h1>
          <p
            className="text-xs font-medium"
            style={{
              color: 'var(--color-text-secondary)',
              fontSize: 'var(--font-size-xs)',
            }}
          >
            Acceso Autorizado al Sistema de Control y Gestión de Visitantes
          </p>
        </div>

        {/* Tarjeta de Formulario */}
        <Card className="shadow-lg" style={{ boxShadow: 'var(--shadow-lg)', borderColor: 'var(--color-border)' }}>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div
                className="p-3 text-xs font-medium rounded-lg"
                style={{
                  backgroundColor: 'var(--color-danger-light)',
                  color: 'var(--color-danger)',
                  borderColor: 'var(--color-danger)',
                  borderWidth: '1px',
                  borderStyle: 'solid',
                  borderRadius: 'var(--radius-lg)',
                  padding: 'var(--space-3)',
                  fontSize: 'var(--font-size-xs)',
                  fontWeight: 'var(--font-weight-medium)',
                }}
              >
                {error}
              </div>
            )}

            <Input
              label="Nombre de Usuario"
              placeholder="Ej. operador.recepcion"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              leftIcon={<User className="w-4 h-4" />}
              autoComplete="username"
              required
            />

            <Input
              label="Contraseña"
              type="password"
              placeholder="••••••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              leftIcon={<Lock className="w-4 h-4" />}
              autoComplete="current-password"
              required
            />

            <Button
              type="submit"
              variant="primary"
              size="lg"
              className="w-full mt-2"
              isLoading={isLoading}
            >
              Iniciar Sesión
            </Button>
          </form>
        </Card>

        {/* Pie informativo */}
        <div
          className="text-center text-[11px]"
          style={{
            color: 'var(--color-text-tertiary)',
            fontSize: '11px',
          }}
        >
          Protección con Row-Level Security (RLS) · Acceso estrictamente auditado
        </div>
      </div>
    </div>
  );
};

export default LoginPage;