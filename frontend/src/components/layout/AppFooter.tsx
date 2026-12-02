import React, { useState } from 'react';
import { Info, Code2 } from 'lucide-react';
import { AboutModal } from './AboutModal';

export const AppFooter: React.FC<{ className?: string }> = ({ className = '' }) => {
  const [isAboutOpen, setIsAboutOpen] = useState(false);
  const currentYear = new Date().getFullYear();

  return (
    <>
      <footer
        className={`w-full border-t px-4 sm:px-6 py-3 text-xs flex flex-col sm:flex-row items-center justify-between gap-2 ${className}`}
        style={{
          backgroundColor: 'var(--color-surface)',
          borderColor: 'var(--color-border)',
          color: 'var(--color-text-secondary)',
        }}
      >
        <div className="flex items-center gap-2 text-center sm:text-left">
          <Code2 className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--color-primary)' }} />
          <span>
            © {currentYear}{' '}
            <strong style={{ color: 'var(--color-text-primary)' }}>DarzKrow Tech</strong> — Todos
            los derechos de desarrollo reservados.
          </span>
        </div>

        <div className="flex items-center gap-3">
          <span className="hidden md:inline text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
            SCGV · Control y Gestión de Visitantes
          </span>
          <button
            type="button"
            onClick={() => setIsAboutOpen(true)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs font-semibold transition-colors hover:opacity-90"
            style={{
              backgroundColor: 'var(--color-background)',
              borderColor: 'var(--color-border)',
              color: 'var(--color-text-primary)',
            }}
          >
            <Info className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
            Acerca de
          </button>
        </div>
      </footer>

      <AboutModal isOpen={isAboutOpen} onClose={() => setIsAboutOpen(false)} />
    </>
  );
};
