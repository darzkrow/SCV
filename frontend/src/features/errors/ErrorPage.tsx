import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ShieldAlert, FileQuestion, ServerCrash, AlertTriangle, ArrowLeft, Home, RefreshCw } from 'lucide-react';
import { Button } from '../../components/ui/Button';

export type ErrorCode = 400 | 403 | 404 | 500;

interface ErrorPageProps {
  code?: ErrorCode;
  title?: string;
  description?: string;
  detail?: string;
  onRetry?: () => void;
}

const ERROR_CONFIG: Record<
  ErrorCode,
  {
    badge: string;
    title: string;
    description: string;
    color: string;
    bg: string;
    Icon: React.FC<{ className?: string }>;
  }
> = {
  400: {
    badge: 'Solicitud Inválida',
    title: 'Parámetros o solicitud incorrecta',
    description: 'La petición no cumple con el formato esperado. Verifique los datos ingresados e intente nuevamente.',
    color: '#d97706',
    bg: 'rgba(245, 158, 11, 0.12)',
    Icon: AlertTriangle,
  },
  403: {
    badge: 'Acceso Restringido',
    title: 'No tiene permisos para acceder a esta sección',
    description: 'Su rol actual o sede activa no cuenta con autorización para visualizar este módulo.',
    color: '#dc2626',
    bg: 'rgba(239, 68, 68, 0.12)',
    Icon: ShieldAlert,
  },
  404: {
    badge: 'Ruta No Encontrada',
    title: 'La página solicitada no existe',
    description: 'El enlace puede haber sido movido, eliminado o no corresponde a un módulo válido del sistema.',
    color: 'var(--color-primary)',
    bg: 'rgba(30, 58, 138, 0.1)',
    Icon: FileQuestion,
  },
  500: {
    badge: 'Error de Aplicación',
    title: 'Ocurrió un error inesperado al renderizar la vista',
    description: 'El incidente fue contenido de forma segura para evitar pérdida de sesión. Puede recargar la página o volver al Panel Principal.',
    color: '#991b1b',
    bg: 'rgba(153, 27, 27, 0.12)',
    Icon: ServerCrash,
  },
};

export const ErrorPage: React.FC<ErrorPageProps> = ({
  code = 404,
  title,
  description,
  detail,
  onRetry,
}) => {
  const navigate = useNavigate();
  const cfg = ERROR_CONFIG[code] || ERROR_CONFIG[404];
  const Icon = cfg.Icon;
  const currentYear = new Date().getFullYear();

  return (
    <div className="min-h-[65vh] flex items-center justify-center p-4">
      <div
        className="w-full max-w-lg rounded-2xl border shadow-lg overflow-hidden"
        style={{
          backgroundColor: 'var(--color-surface-card)',
          borderColor: 'var(--color-border)',
        }}
      >
        <div
          className="px-6 py-3 flex items-center justify-between text-xs font-bold uppercase tracking-wider text-white"
          style={{ background: 'linear-gradient(135deg, #0f172a 0%, #1e3a8a 65%, #0284c7 100%)' }}
        >
          <span>SCGV · Control de Visitantes</span>
          <span>HTTP {code}</span>
        </div>

        <div className="p-8 text-center space-y-4">
          <div
            className="w-16 h-16 mx-auto rounded-2xl flex items-center justify-center"
            style={{ backgroundColor: cfg.bg, color: cfg.color }}
          >
            <Icon className="w-8 h-8" />
          </div>

          <div
            className="inline-block px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider"
            style={{ backgroundColor: cfg.bg, color: cfg.color }}
          >
            {cfg.badge}
          </div>

          <div className="text-5xl font-black tracking-tight" style={{ color: cfg.color }}>
            {code}
          </div>

          <h2 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>
            {title || cfg.title}
          </h2>

          <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
            {description || cfg.description}
          </p>

          {detail && (
            <div
              className="p-3 rounded-xl border text-[11px] font-mono break-words"
              style={{
                backgroundColor: 'var(--color-surface)',
                borderColor: 'var(--color-border)',
                color: 'var(--color-text-tertiary)',
              }}
            >
              {detail}
            </div>
          )}

          <div className="pt-2 flex flex-wrap items-center justify-center gap-2.5">
            <Link to="/dashboard">
              <Button variant="primary" leftIcon={<Home className="w-4 h-4" />}>
                Panel Principal
              </Button>
            </Link>
            <Button
              variant="secondary"
              leftIcon={<ArrowLeft className="w-4 h-4" />}
              onClick={() => navigate(-1)}
            >
              Regresar
            </Button>
            {(code === 500 || onRetry) && (
              <Button
                variant="outline"
                leftIcon={<RefreshCw className="w-4 h-4" />}
                onClick={onRetry || (() => window.location.reload())}
              >
                Recargar
              </Button>
            )}
          </div>
        </div>

        <div
          className="px-6 py-3 border-t text-center text-[11px]"
          style={{
            backgroundColor: 'var(--color-surface)',
            borderColor: 'var(--color-border)',
            color: 'var(--color-text-tertiary)',
          }}
        >
          © {currentYear} <strong>DarzKrow Tech</strong> — Todos los derechos de desarrollo reservados.
        </div>
      </div>
    </div>
  );
};
