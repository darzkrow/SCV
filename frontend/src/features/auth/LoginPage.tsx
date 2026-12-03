import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { useThemeTokens, useBranding } from '../../contexts/ThemeContext';
import { apiClient } from '../../api/client';
import { Input } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import {
  Lock,
  User,
  ShieldCheck,
  Eye,
  EyeOff,
  ChevronDown,
  ChevronUp,
  Zap,
  BookOpen,
  Building2,
  CheckCircle2,
} from 'lucide-react';
import { LoginResponse } from '../../types';

// Credenciales de demostración por rol (solo en entorno de desarrollo)
const DEMO_CREDENTIALS = import.meta.env.DEV
  ? [
      {
        role: 'Super Admin',
        username: 'superadmin',
        password: 'SuperAdmin123!',
        icon: '🛡️',
        color: 'var(--color-primary)',
      },
      {
        role: 'Admin Sede',
        username: 'admin_cen',
        password: 'Admin123!',
        icon: '🏢',
        color: 'var(--color-success)',
      },
      {
        role: 'Recepción',
        username: 'recepcion_cen',
        password: 'Recepcion123!',
        icon: '📋',
        color: 'var(--color-info)',
      },
      {
        role: 'Seguridad',
        username: 'seguridad_cen',
        password: 'Seguridad123!',
        icon: '🔒',
        color: 'var(--color-warning)',
      },
      {
        role: 'Auditor Local',
        username: 'auditor_cen',
        password: 'Auditor123!',
        icon: '📊',
        color: 'var(--color-accent)',
      },
      {
        role: 'Auditor Global',
        username: 'auditor_global',
        password: 'AuditorGlobal123!',
        icon: '🌐',
        color: 'var(--color-accent)',
      },
      {
        role: 'Anfitrión',
        username: 'anfitrion_cen',
        password: 'Anfitrion123!',
        icon: '👤',
        color: 'var(--color-secondary)',
      },
    ]
  : [];

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { setAuth } = useAuthStore();
  const tokens = useThemeTokens();
  const branding = useBranding();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showDemoPanel, setShowDemoPanel] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!username.trim() || !password) {
      setError('Por favor ingrese su usuario y contraseña');
      return;
    }

    setIsLoading(true);

    try {
      const response = await apiClient.post<LoginResponse>('/auth/login/', {
        username: username.trim(),
        password,
      });

      const { access, refresh, user, sedes } = response.data;
      setAuth(access, refresh, user, sedes || []);
      navigate('/dashboard', { replace: true });
    } catch (err: unknown) {
      const axiosErr = err as {
        response?: {
          data?: {
            detail?: string;
            error?: string | { code?: string; message?: string; details?: unknown[] };
            message?: string;
          };
        };
      };

      let msg = 'Credenciales incorrectas o servidor no disponible';
      if (axiosErr.response?.data) {
        const data = axiosErr.response.data;
        if (typeof data.detail === 'string') msg = data.detail;
        else if (typeof data.message === 'string') msg = data.message;
        else if (typeof data.error === 'string') msg = data.error;
        else if (data.error && typeof data.error === 'object' && data.error.message) msg = data.error.message;
      }
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDemoLogin = (cred: (typeof DEMO_CREDENTIALS)[0]) => {
    setUsername(cred.username);
    setPassword(cred.password);
    setError(null);
  };

  const systemName = branding?.nombre_corto || tokens?.nombreSistema || 'SCGV';
  const orgName = branding?.nombre_completo || tokens?.nombreOrganizacion || 'HIDROVEN';
  const logoUrl = branding?.logo_url || tokens?.urlLogo;

  return (
    <div
      className="min-h-screen w-full grid grid-cols-1 lg:grid-cols-12 relative overflow-hidden"
      style={{
        backgroundColor: 'var(--color-background)',
        fontFamily: 'var(--font-family)',
      }}
    >
      {/* Bloque Izquierdo: Panel Institucional con Ondas SVG */}
      <div
        className="hidden lg:flex lg:col-span-6 xl:col-span-7 relative flex-col justify-between p-12 text-white overflow-hidden"
        style={{
          background: 'linear-gradient(140deg, #0f172a 0%, #1e3a8a 52%, #0284c7 100%)',
        }}
      >
        {/* Círculos difuminados decorativos */}
        <div
          className="absolute -top-24 -left-24 w-96 h-96 rounded-full opacity-20 blur-3xl pointer-events-none"
          style={{ background: '#38bdf8' }}
        />
        <div
          className="absolute top-1/3 right-12 w-72 h-72 rounded-full opacity-15 blur-3xl pointer-events-none"
          style={{ background: '#60a5fa' }}
        />

        {/* Ondas SVG inferiores en capas */}
        <svg
          viewBox="0 0 1440 320"
          preserveAspectRatio="none"
          className="absolute bottom-0 left-0 w-full h-44 pointer-events-none opacity-25"
        >
          <path
            fill="#ffffff"
            d="M0,192L60,176C120,160,240,128,360,138.7C480,149,600,203,720,213.3C840,224,960,192,1080,165.3C1200,139,1320,117,1380,106.7L1440,96L1440,320L0,320Z"
          />
        </svg>
        <svg
          viewBox="0 0 1440 320"
          preserveAspectRatio="none"
          className="absolute bottom-0 left-0 w-full h-32 pointer-events-none opacity-20"
        >
          <path
            fill="#bae6fd"
            d="M0,256L80,234.7C160,213,320,171,480,176C640,181,800,235,960,245.3C1120,256,1280,224,1360,208L1440,192L1440,320L0,320Z"
          />
        </svg>

        {/* Marca superior */}
        <div className="relative z-10 flex items-center gap-3.5">
          {logoUrl ? (
            <img src={logoUrl} alt={systemName} className="h-12 w-auto rounded-xl bg-white/10 p-1.5 backdrop-blur-sm" />
          ) : (
            <div className="w-12 h-12 rounded-2xl bg-white/15 backdrop-blur-md border border-white/20 flex items-center justify-center shadow-lg">
              <ShieldCheck className="w-7 h-7 text-sky-200" />
            </div>
          )}
          <div>
            <div className="text-lg font-extrabold tracking-wide uppercase">{systemName}</div>
            <div className="text-xs text-sky-200/90 font-medium">{orgName}</div>
          </div>
        </div>

        {/* Mensaje central y pilares operativos */}
        <div className="relative z-10 max-w-xl space-y-6 my-auto py-8">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-xs font-semibold text-sky-100 backdrop-blur-sm">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            Plataforma Segura Multi-Sede · v2.0
          </div>
          <h1 className="text-4xl xl:text-5xl font-extrabold leading-tight tracking-tight">
            Control y Gestión Integral de Visitantes
          </h1>
          <p className="text-sm xl:text-base text-sky-100/85 leading-relaxed">
            Registro ágil en garita, verificación automática de identidad, control vehicular por croquis y libro digital de novedades con trazabilidad criptográfica.
          </p>

          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              { icon: Zap, title: 'Garita Offline-First', desc: 'Registro continuo sin cortes de red' },
              { icon: BookOpen, title: 'Libro Inmutable', desc: 'Folios sellados con hash SHA-256' },
              { icon: Building2, title: 'Multi-Sede RLS', desc: 'Aislamiento por sede y unidad' },
              { icon: CheckCircle2, title: 'Cédula Verificada', desc: 'Autocompletado y caché local' },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="p-3.5 rounded-2xl bg-white/10 border border-white/15 backdrop-blur-md space-y-1"
                >
                  <div className="flex items-center gap-2 text-xs font-bold text-white">
                    <Icon className="w-4 h-4 text-sky-300 shrink-0" />
                    <span>{item.title}</span>
                  </div>
                  <p className="text-[11px] text-sky-100/80">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Pie izquierdo */}
        <div className="relative z-10 text-xs text-sky-200/80 flex items-center justify-between">
          <span>Protección con Row-Level Security (RLS)</span>
          <span>Auditoría continua · ISO 27001</span>
        </div>
      </div>

      {/* Bloque Derecho: Formulario de Acceso */}
      <div className="lg:col-span-6 xl:col-span-5 relative flex flex-col justify-center items-center p-6 sm:p-10">
        {/* Onda superior visible en móvil */}
        <div
          className="lg:hidden absolute top-0 left-0 right-0 h-40 pointer-events-none overflow-hidden"
          style={{ background: 'linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #0284c7 100%)' }}
        >
          <svg viewBox="0 0 1440 320" preserveAspectRatio="none" className="absolute bottom-0 w-full h-16">
            <path
              fill="var(--color-background)"
              d="M0,192L80,208C160,224,320,256,480,240C640,224,800,160,960,149.3C1120,139,1280,181,1360,202.7L1440,224L1440,320L0,320Z"
            />
          </svg>
        </div>

        <div className="w-full max-w-md relative z-10 space-y-6">
          {/* Cabecera compacta móvil */}
          <div className="lg:hidden text-center space-y-2 pt-4">
            <div className="mx-auto w-14 h-14 rounded-2xl bg-white shadow-lg flex items-center justify-center border border-slate-200">
              <ShieldCheck className="w-8 h-8" style={{ color: 'var(--color-primary)' }} />
            </div>
            <h2 className="text-xl font-extrabold" style={{ color: 'var(--color-text-primary)' }}>
              {systemName} · <span style={{ color: 'var(--color-primary)' }}>{orgName}</span>
            </h2>
          </div>

          <div
            className="p-7 sm:p-8 rounded-3xl border shadow-xl space-y-6"
            style={{
              backgroundColor: 'var(--color-surface-card)',
              borderColor: 'var(--color-border)',
            }}
          >
            <div className="space-y-1">
              <h2 className="text-2xl font-extrabold tracking-tight" style={{ color: 'var(--color-text-primary)' }}>
                Iniciar Sesión
              </h2>
              <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                Ingrese sus credenciales institucionales para acceder al panel operativo.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div
                  className="p-3 text-xs font-medium rounded-xl border"
                  style={{
                    backgroundColor: 'var(--color-danger-light)',
                    color: 'var(--color-danger)',
                    borderColor: 'var(--color-danger)',
                  }}
                >
                  {error}
                </div>
              )}

              <Input
                label="Nombre de Usuario"
                placeholder="Ej. admin, recepcion, seguridad..."
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                leftIcon={<User className="w-4 h-4" />}
                autoComplete="username"
                uppercase={false}
                required
              />

              <Input
                label="Contraseña"
                type={showPassword ? 'text' : 'password'}
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                leftIcon={<Lock className="w-4 h-4" />}
                rightIcon={
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="text-slate-400 hover:text-slate-600 transition-colors"
                    aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                }
                autoComplete="current-password"
                uppercase={false}
                required
              />

              <Button type="submit" variant="primary" size="lg" className="w-full" isLoading={isLoading}>
                Iniciar Sesión
              </Button>
            </form>

            {/* Acceso rápido demo colapsable (solo en desarrollo) */}
            {import.meta.env.DEV && DEMO_CREDENTIALS.length > 0 && (
              <div className="pt-3 border-t" style={{ borderColor: 'var(--color-border)' }}>
                <button
                  type="button"
                  onClick={() => setShowDemoPanel((v) => !v)}
                  className="w-full text-xs py-1 flex items-center justify-center gap-1.5 font-medium transition-colors hover:opacity-80"
                  style={{ color: 'var(--color-text-secondary)' }}
                >
                  {showDemoPanel ? (
                    <>
                      <ChevronUp className="w-4 h-4" /> Ocultar acceso rápido de prueba
                    </>
                  ) : (
                    <>
                      <ChevronDown className="w-4 h-4" /> Acceso rápido de prueba (Demo)
                    </>
                  )}
                </button>

                {showDemoPanel && (
                  <div className="mt-3 space-y-2.5">
                    <div className="grid grid-cols-2 gap-2">
                      {DEMO_CREDENTIALS.map((cred) => (
                        <button
                          key={cred.username}
                          type="button"
                          onClick={() => handleDemoLogin(cred)}
                          className="px-2.5 py-2 text-left rounded-xl transition-all border hover:opacity-90 active:scale-95"
                          style={{
                            backgroundColor: 'var(--color-surface)',
                            borderColor: 'var(--color-border)',
                          }}
                        >
                          <span className="font-bold block text-xs" style={{ color: cred.color }}>
                            {cred.icon} {cred.role}
                          </span>
                          <span className="text-[11px] font-mono block truncate" style={{ color: 'var(--color-text-tertiary)' }}>
                            {cred.username}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <p className="text-center text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
            {systemName} · Acceso estrictamente auditado · © {new Date().getFullYear()} DarzKrow Tech
          </p>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
