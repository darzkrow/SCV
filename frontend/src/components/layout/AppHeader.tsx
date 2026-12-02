import React, { useState, useEffect } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { useThemeTokens, useBranding } from '../../contexts/ThemeContext';
import { Clock, Building2, LogOut, User as UserIcon, Palette, HelpCircle } from 'lucide-react';
import { OfflineIndicator } from '../ui/OfflineIndicator';
import { AppearancePanelModal } from '../theme/AppearancePanelModal';
import { HelpCenterModal } from '../help/HelpCenterModal';
import { NotificationsBell } from './NotificationsBell';

export const AppHeader: React.FC = () => {
  const { user, sedes, sedeActiva, setSedeActiva, logout } = useAuthStore();
  // Las sedes ya vienen con la estructura {id, codigo, nombre, rol} directamente
  const sedesList = sedes;
  const tokens = useThemeTokens();
  const branding = useBranding();
  const [currentTime, setCurrentTime] = useState<string>('');
  const [isAppearanceOpen, setIsAppearanceOpen] = useState(false);
  const [isHelpOpen, setIsHelpOpen] = useState(false);

  useEffect(() => {
    const updateTime = () => {
      const now = new Date();
      const formatted = new Intl.DateTimeFormat('es-VE', {
        timeZone: 'America/Caracas',
        hour: 'numeric',
        minute: 'numeric',
        second: 'numeric',
        hour12: true,
      }).format(now);
      setCurrentTime(formatted);
    };

    updateTime();
    const timer = setInterval(updateTime, 1000);
    return () => clearInterval(timer);
  }, []);

  const systemName = branding?.nombre_corto || tokens?.nombreSistema || 'SCGV';
  const orgName = branding?.nombre_completo || tokens?.nombreOrganizacion || 'Hidroven';
  const logoUrl = branding?.logo_url || tokens?.urlLogo;
  const systemInitials = systemName.slice(0, 2).toUpperCase();

  return (
    <header
      className="sticky top-0 z-40 flex h-16 w-full items-center justify-between border-b px-6 shadow-sm"
      style={{
        backgroundColor: 'var(--color-surface-card)',
        borderColor: 'var(--color-border)',
        boxShadow: 'var(--shadow-sm)',
        height: 'var(--header-height)',
      }}
    >
      {/* Identidad del Sistema */}
      <div className="flex items-center gap-3">
        {logoUrl ? (
          <img
            src={logoUrl}
            alt={systemName}
            className="h-10 w-auto"
            style={{ height: '2.5rem' }}
          />
        ) : (
          <div
            className="flex h-10 w-10 items-center justify-center rounded-xl font-bold text-lg shadow-sm"
            style={{
              backgroundColor: 'var(--color-primary)',
              color: 'var(--color-text-on-primary)',
              fontSize: 'var(--font-size-lg)',
            }}
          >
            {systemInitials}
          </div>
        )}
        <div>
          <h1
            className="text-base font-bold tracking-tight leading-tight"
            style={{
              color: 'var(--color-text-primary)',
              fontSize: 'var(--font-size-base)',
            }}
          >
            {systemName} · <span style={{ color: 'var(--color-primary)' }}>{orgName}</span>
          </h1>
          <p
            className="text-xs font-medium hidden sm:block"
            style={{
              color: 'var(--color-text-secondary)',
              fontSize: 'var(--font-size-xs)',
            }}
          >
            Control y Gestión de Visitantes
          </p>
        </div>
      </div>

      {/* Controles: Sede, Hora y Usuario */}
      <div className="flex items-center gap-4 sm:gap-6">
        {/* Selector de Sede Activa */}
        {sedesList.length > 1 ? (
          <div
            className="flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs"
            style={{
              backgroundColor: 'var(--color-surface)',
              borderColor: 'var(--color-border)',
              borderWidth: '1px',
              borderStyle: 'solid',
            }}
          >
            <Building2 className="w-3.5 h-3.5" style={{ color: 'var(--color-text-secondary)' }} />
            <select
              value={sedeActiva?.id || ''}
              onChange={(e) => {
                const s = sedesList.find((item) => item.id === e.target.value);
                if (s) setSedeActiva(s);
              }}
              className="bg-transparent font-medium outline-none cursor-pointer"
              style={{
                color: 'var(--color-text-primary)',
                fontSize: 'var(--font-size-xs)',
              }}
            >
              {sedesList.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.codigo} - {s.nombre}
                </option>
              ))}
            </select>
          </div>
        ) : sedesList.length === 1 && sedeActiva ? (
          <div
            className="hidden md:flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-lg border"
            style={{
              backgroundColor: 'var(--color-surface)',
              borderColor: 'var(--color-border)',
              color: 'var(--color-text-secondary)',
            }}
          >
            <Building2 className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
            <span className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>{sedeActiva.nombre}</span>
          </div>
        ) : null}

        {/* Reloj Oficial (Caracas) */}
        <div className="hidden lg:flex items-center gap-2 border-l pl-4 text-right" style={{ borderColor: 'var(--color-border)' }}>
          <Clock className="w-4 h-4" style={{ color: 'var(--color-text-tertiary)' }} />
          <div>
            <span
              className="block text-[10px] uppercase font-semibold tracking-wider"
              style={{ color: 'var(--color-text-tertiary)' }}
            >
              Hora Oficial
            </span>
            <span
              className="text-xs font-mono font-bold"
              style={{ color: 'var(--color-text-primary)', fontSize: 'var(--font-size-xs)' }}
            >
              {currentTime || '--:--:--'}
            </span>
          </div>
        </div>

        {/* Indicador de Estado de Red (PWA Offline) */}
        <div className="hidden md:block">
          <OfflineIndicator showPendingCount={true} />
        </div>

        {/* Perfil & Logout */}
        <div className="flex items-center gap-3 border-l pl-4" style={{ borderColor: 'var(--color-border)' }}>
          <div className="flex items-center gap-2">
            <div
              className="flex h-8 w-8 items-center justify-center rounded-full"
              style={{
                backgroundColor: 'var(--color-surface)',
                color: 'var(--color-text-secondary)',
              }}
            >
              <UserIcon className="w-4 h-4" />
            </div>
            <div className="hidden md:block text-left">
              <span
                className="block text-xs font-semibold leading-tight"
                style={{ color: 'var(--color-text-primary)', fontSize: 'var(--font-size-xs)' }}
              >
                {user?.nombre_completo || user?.username || 'Usuario'}
              </span>
              <span
                className="block text-[10px] font-medium uppercase tracking-wide"
                style={{ color: 'var(--color-primary)', fontSize: '10px' }}
              >
                {user?.rol_global === 'por_sede'
                  ? sedeActiva?.rol || 'por_sede'
                  : user?.rol_global}
              </span>
            </div>
          </div>

          <NotificationsBell />

          <button
            type="button"
            onClick={() => setIsHelpOpen(true)}
            className="rounded-lg px-2.5 py-1.5 transition-colors flex items-center gap-1.5 text-xs font-semibold border"
            style={{
              color: 'var(--color-text-primary)',
              backgroundColor: 'var(--color-surface)',
              borderColor: 'var(--color-border)',
              borderRadius: 'var(--radius-lg)',
            }}
            title="Autoayuda y Manuales del Módulo"
            aria-label="Ayuda"
          >
            <HelpCircle className="w-4 h-4" style={{ color: 'var(--color-primary)' }} />
            <span className="hidden sm:inline">Ayuda</span>
          </button>

          <button
            type="button"
            onClick={() => setIsAppearanceOpen(true)}
            className="rounded-lg px-2.5 py-1.5 transition-colors flex items-center gap-1.5 text-xs font-semibold border"
            style={{
              color: 'var(--color-text-primary)',
              backgroundColor: 'var(--color-surface)',
              borderColor: 'var(--color-border)',
              borderRadius: 'var(--radius-lg)',
            }}
            title="Personalizar Apariencia"
            aria-label="Personalizar Apariencia"
          >
            <Palette className="w-4 h-4" style={{ color: 'var(--color-primary)' }} />
            <span className="hidden sm:inline">Tema</span>
          </button>

          <button
            onClick={logout}
            className="rounded-lg p-1.5 transition-colors"
            style={{
              color: 'var(--color-text-tertiary)',
              borderRadius: 'var(--radius-lg)',
            }}
            title="Cerrar sesión"
            aria-label="Cerrar sesión"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
      <AppearancePanelModal isOpen={isAppearanceOpen} onClose={() => setIsAppearanceOpen(false)} />
      <HelpCenterModal isOpen={isHelpOpen} onClose={() => setIsHelpOpen(false)} />
    </header>
  );
};

export default AppHeader;