import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { useThemeTokens, useBranding } from '../../contexts/ThemeContext';
import { apiClient } from '../../api/client';
import { Input } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Lock, User, ShieldCheck, Eye, EyeOff, ChevronDown, ChevronUp } from 'lucide-react';
import { LoginResponse } from '../../types';

// Credenciales de demostración por rol (coinciden con create_test_users.py)
const DEMO_CREDENTIALS = [
  { 
    role: 'Super Admin', 
    username: 'superadmin', 
    password: 'SuperAdmin123!', 
    icon: '🛡️',
    color: 'var(--color-primary)',
    description: 'Acceso total al sistema',
    roles: ['super_admin']
  },
  { 
    role: 'Admin Sede', 
    username: 'admin_cen', 
    password: 'Admin123!', 
    icon: '🏢',
    color: 'var(--color-success)',
    description: 'Administra sedes HV-CEN y HV-EST',
    roles: ['admin_sede']
  },
  { 
    role: 'Recepción', 
    username: 'recepcion_cen', 
    password: 'Recepcion123!', 
    icon: '📋',
    color: 'var(--color-info)',
    description: 'Check-in/out de visitantes (Planta Central)',
    roles: ['recepcion']
  },
  { 
    role: 'Seguridad', 
    username: 'seguridad_cen', 
    password: 'Seguridad123!', 
    icon: '🔒',
    color: 'var(--color-warning)',
    description: 'Control vehicular y incidentes (Planta Central)',
    roles: ['seguridad']
  },
  { 
    role: 'Auditor Local', 
    username: 'auditor_cen', 
    password: 'Auditor123!', 
    icon: '📊',
    color: 'var(--color-accent)',
    description: 'Revisa auditoría y novedades (Planta Central)',
    roles: ['auditor']
  },
  { 
    role: 'Anfitrión', 
    username: 'anfitrion_cen', 
    password: 'Anfitrion123!', 
    icon: '👤',
    color: 'var(--color-secondary)',
    description: 'Gestiona sus visitantes (Planta Central)',
    roles: ['anfitrion']
  },
  { 
    role: 'Seguridad Norte', 
    username: 'seguridad_norte', 
    password: 'Seguridad123!', 
    icon: '🔒',
    color: 'var(--color-warning)',
    description: 'Control vehicular y incidentes (Estación Norte)',
    roles: ['seguridad']
  },
  { 
    role: 'Recepción Norte', 
    username: 'recepcion_norte', 
    password: 'Recepcion123!', 
    icon: '📋',
    color: 'var(--color-info)',
    description: 'Check-in/out de visitantes (Estación Norte)',
    roles: ['recepcion']
  },
];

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
  const [showDemoPanel, setShowDemoPanel] = useState(true);
  const [demoMode, setDemoMode] = useState<'login' | 'demo-data'>('login');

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
          } 
        } 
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

  const handleDemoLogin = (cred: typeof DEMO_CREDENTIALS[0]) => {
    setUsername(cred.username);
    setPassword(cred.password);
    setError(null);
  };

  const handleLoadDemoData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await apiClient.post('/demo/load-test-data/');
      setError(null);
      // Mostrar éxito
      alert(`Datos de prueba cargados:\n- ${response.data.visitas} visitas\n- ${response.data.novedades} novedades\n- ${response.data.carnets} carnets\n- ${response.data.puestos} puestos estacionamiento`);
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      const msg = axiosErr.response?.data?.detail || 'Error cargando datos de prueba';
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleClearDemoData = async () => {
    if (!confirm('¿Eliminar TODOS los datos de prueba? Esta acción no se puede deshacer.')) return;
    setIsLoading(true);
    try {
      await apiClient.delete('/demo/clear-test-data/');
      setError(null);
      alert('Datos de prueba eliminados correctamente');
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      const msg = axiosErr.response?.data?.detail || 'Error eliminando datos de prueba';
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

            <div className="relative">
              <Input
                label="Nombre de Usuario"
                placeholder="Ej. admin, recepcion, seguridad..."
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                leftIcon={<User className="w-4 h-4" />}
                autoComplete="username"
                required
              />
            </div>

            <div className="relative">
              <Input
                label="Contraseña"
                type={showPassword ? 'text' : 'password'}
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                leftIcon={<Lock className="w-4 h-4" />}
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-[38px] text-slate-400 hover:text-slate-600 transition-colors"
                aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
              >
                {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
              </button>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              className="w-full mt-2"
              isLoading={isLoading}
            >
              Iniciar Sesión
            </Button>

            {/* Panel de credenciales demo */}
            <div
              className={`overflow-hidden transition-all duration-300 ${showDemoPanel ? '' : 'max-h-0 opacity-0'}`}
              style={{ borderColor: 'var(--color-border)' }}
            >
              <div className="pt-3 border-t" style={{ borderColor: 'var(--color-border)' }}>
                <div className="flex items-center justify-between mb-3">
                  <p className="text-xs font-semibold" style={{ color: 'var(--color-text-secondary)' }}>
                    Modo: {demoMode === 'login' ? '🔐 Acceso Rápido' : '🧪 Datos de Prueba'}
                  </p>
                  <button
                    type="button"
                    onClick={() => setDemoMode(demoMode === 'login' ? 'demo-data' : 'login')}
                    className="text-xs px-2 py-1 rounded transition-colors"
                    style={{
                      backgroundColor: 'var(--color-surface)',
                      borderColor: 'var(--color-border)',
                      borderWidth: '1px',
                      borderStyle: 'solid',
                      color: 'var(--color-text-secondary)',
                    }}
                  >
                    {demoMode === 'login' ? '🧪 Datos Demo' : '🔐 Login'}
                  </button>
                </div>

                {demoMode === 'login' ? (
                  <div>
                    <p className="text-xs font-semibold mb-2" style={{ color: 'var(--color-text-secondary)' }}>
                      Click en un rol para autocompletar credenciales:
                    </p>
                    <div className="grid grid-cols-2 gap-2 mb-3">
                      {DEMO_CREDENTIALS.map((cred) => (
                        <button
                          key={cred.username}
                          type="button"
                          onClick={() => handleDemoLogin(cred)}
                          className="px-2.5 py-2 text-left rounded-lg transition-all border hover:opacity-90 active:scale-95"
                          style={{
                            backgroundColor: 'var(--color-background)',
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
                    <p className="text-[10px] text-center" style={{ color: 'var(--color-text-tertiary)' }}>
                      Contraseñas: <strong>SuperAdmin123!</strong> (superadmin), <strong>Admin123!</strong> (admin_cen), <strong>Recepcion123!</strong> (recepcion_cen/norte), <strong>Seguridad123!</strong> (seguridad_cen/norte), <strong>Auditor123!</strong> (auditor_cen), <strong>Anfitrion123!</strong> (anfitrion_cen)
                    </p>
                  </div>
                ) : (
                  <div>
                    <p className="text-xs font-semibold mb-3" style={{ color: 'var(--color-text-secondary)' }}>
                      Genera datos de prueba para probar todas las funcionalidades del sistema.
                    </p>
                    <div className="space-y-2 mb-3">
                      <Button
                        variant="primary"
                        className="w-full"
                        onClick={handleLoadDemoData}
                        isLoading={isLoading}
                        leftIcon={<ShieldCheck className="w-4 h-4" />}
                      >
                        📥 Cargar Datos de Prueba Completos
                      </Button>
                      <Button
                        variant="danger"
                        className="w-full"
                        onClick={handleClearDemoData}
                        isLoading={isLoading}
                      >
                        🗑️ Eliminar Todos los Datos de Prueba
                      </Button>
                    </div>
                    <p className="text-[10px] text-center" style={{ color: 'var(--color-text-tertiary)' }}>
                      Incluye: visitas, novedades, carnets, puestos, alertas, incidentes, departamentos
                    </p>
                  </div>
                )}

                <button
                  type="button"
                  onClick={() => setShowDemoPanel(!showDemoPanel)}
                  className="w-full text-xs py-1 flex items-center justify-center gap-1 text-slate-500 hover:text-slate-700 transition-colors"
                >
                  {showDemoPanel ? (
                    <>
                      <ChevronUp className="w-4 h-4" /> Ocultar panel
                    </>
                  ) : (
                    <>
                      <ChevronDown className="w-4 h-4" /> Mostrar panel demo
                    </>
                  )}
                </button>
              </div>
            </div>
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