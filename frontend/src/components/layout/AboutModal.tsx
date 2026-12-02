import React from 'react';
import { ShieldCheck, Code2, Cpu, Database, Lock, Globe } from 'lucide-react';
import { Modal } from '../../design-system';

interface AboutModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const AboutModal: React.FC<AboutModalProps> = ({ isOpen, onClose }) => {
  const currentYear = new Date().getFullYear();

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Acerca del Sistema (SCGV)" size="md">
      <div className="space-y-5">
        <div
          className="p-4 rounded-xl border flex items-start gap-3.5"
          style={{
            backgroundColor: 'var(--color-surface)',
            borderColor: 'var(--color-border)',
          }}
        >
          <div
            className="p-2.5 rounded-xl shrink-0 text-white"
            style={{ backgroundColor: 'var(--color-primary)' }}
          >
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-bold" style={{ color: 'var(--color-text-primary)' }}>
              SCGV — Sistema de Control y Gestión de Visitantes
            </h3>
            <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
              Plataforma integral multi-sede para control de acceso peatonal y vehicular, inventario
              de carnets con código QR, libro digital de novedades inmutable y operación Offline-First.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 text-xs">
          <div
            className="p-3 rounded-xl border space-y-1"
            style={{ backgroundColor: 'var(--color-background)', borderColor: 'var(--color-border)' }}
          >
            <div className="flex items-center gap-1.5 font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              <Cpu className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
              Arquitectura
            </div>
            <p style={{ color: 'var(--color-text-secondary)' }}>
              PWA Offline-First · Sincronización Outbox · Multi-Sede
            </p>
          </div>

          <div
            className="p-3 rounded-xl border space-y-1"
            style={{ backgroundColor: 'var(--color-background)', borderColor: 'var(--color-border)' }}
          >
            <div className="flex items-center gap-1.5 font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              <Lock className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
              Seguridad & Auditoría
            </div>
            <p style={{ color: 'var(--color-text-secondary)' }}>
              RBAC Granular · Trazabilidad SHA-256 · Cifrado
            </p>
          </div>

          <div
            className="p-3 rounded-xl border space-y-1"
            style={{ backgroundColor: 'var(--color-background)', borderColor: 'var(--color-border)' }}
          >
            <div className="flex items-center gap-1.5 font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              <Database className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
              Plataforma
            </div>
            <p style={{ color: 'var(--color-text-secondary)' }}>
              React + TypeScript · Django REST · PostgreSQL
            </p>
          </div>

          <div
            className="p-3 rounded-xl border space-y-1"
            style={{ backgroundColor: 'var(--color-background)', borderColor: 'var(--color-border)' }}
          >
            <div className="flex items-center gap-1.5 font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              <Globe className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
              Versión
            </div>
            <p style={{ color: 'var(--color-text-secondary)' }}>
              Edición Empresarial {currentYear}
            </p>
          </div>
        </div>

        <div
          className="p-4 rounded-xl border text-center space-y-1.5"
          style={{
            backgroundColor: 'var(--color-surface)',
            borderColor: 'var(--color-border)',
          }}
        >
          <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-primary)' }}>
            <Code2 className="w-4 h-4" />
            Desarrollado por DarzKrow Tech
          </div>
          <p className="text-xs font-semibold" style={{ color: 'var(--color-text-primary)' }}>
            © {currentYear} DarzKrow Tech. Todos los derechos de desarrollo reservados.
          </p>
          <p className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
            Queda prohibida la reproducción, distribución o modificación no autorizada total o parcial de este software.
          </p>
        </div>
      </div>
    </Modal>
  );
};
