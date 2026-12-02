import React, { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { cn } from '../../../utils/cn';
import { X } from 'lucide-react';

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  description?: string;
  children: React.ReactNode;
  size?: 'sm' | 'md' | 'lg' | 'xl' | 'full';
  maxWidth?: 'sm' | 'md' | 'lg' | 'xl' | 'full';
  showCloseButton?: boolean;
  closeOnOverlayClick?: boolean;
  closeOnEscape?: boolean;
  className?: string;
}

export const Modal: React.FC<ModalProps> = ({
  isOpen,
  onClose,
  title,
  description,
  children,
  size,
  maxWidth,
  showCloseButton = true,
  closeOnOverlayClick = true,
  closeOnEscape = true,
  className = '',
}) => {
  const effectiveSize = size || maxWidth || 'md';
  const modalRef = useRef<HTMLDivElement>(null);
  const previousActiveElement = useRef<HTMLElement | null>(null);

  // Handle focus trap
  useEffect(() => {
    if (!isOpen) return;

    // Save current focus
    previousActiveElement.current = document.activeElement as HTMLElement;

    // Prevent body scroll
    document.body.style.overflow = 'hidden';

    // Focus first focusable element in modal BODY (skip header close button)
    const focusFirstInput = () => {
      if (!modalRef.current) return;
      const modalContent = modalRef.current.querySelector('[role="dialog"]');
      if (!modalContent) return;
      
      // Find all focusable elements but prioritize inputs in the body
      const focusableElements = modalContent.querySelectorAll<HTMLElement>(
        'input, select, textarea, button:not([aria-label="Cerrar modal"]), [href], [tabindex]:not([tabindex="-1"])'
      );
      
      // Try to find an input/select/textarea first (form fields)
      const formFields = Array.from(focusableElements).filter(el => 
        el.tagName === 'INPUT' || el.tagName === 'SELECT' || el.tagName === 'TEXTAREA'
      );
      
      if (formFields.length > 0) {
        formFields[0].focus();
      } else if (focusableElements.length > 0) {
        focusableElements[0].focus();
      }
    };

    // Small delay to ensure DOM is ready
    setTimeout(focusFirstInput, 0);

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && closeOnEscape) {
        onClose();
        return;
      }

      // Tab trap - exclude close button from tab cycle
      if (e.key === 'Tab' && modalRef.current) {
        const modalContent = modalRef.current.querySelector('[role="dialog"]');
        if (!modalContent) return;
        
        const focusableElements = Array.from(modalContent.querySelectorAll<HTMLElement>(
          'input, select, textarea, button:not([aria-label="Cerrar modal"]), [href], [tabindex]:not([tabindex="-1"])'
        ));
        
        if (focusableElements.length === 0) return;
        
        const firstElement = focusableElements[0];
        const lastElement = focusableElements[focusableElements.length - 1];

        if (e.shiftKey && document.activeElement === firstElement) {
          e.preventDefault();
          lastElement?.focus();
        } else if (!e.shiftKey && document.activeElement === lastElement) {
          e.preventDefault();
          firstElement?.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);

    return () => {
      document.body.style.overflow = 'unset';
      document.removeEventListener('keydown', handleKeyDown);
      // Restore focus
      previousActiveElement.current?.focus();
    };
  }, [isOpen, closeOnEscape]);

  // Close on overlay click
  const handleOverlayClick = (e: React.MouseEvent) => {
    if (e.target === e.currentTarget && closeOnOverlayClick) {
      onClose();
    }
  };

  if (!isOpen) return null;

  const sizeStyles = {
    sm: 'max-w-md',
    md: 'max-w-2xl',
    lg: 'max-w-4xl',
    xl: 'max-w-5xl',
    full: 'max-w-7xl',
  };

  const modalContent = (
    <div
      className="fixed inset-0 z-50 overflow-y-auto"
      aria-modal="true"
      role="dialog"
    >
      {/* Overlay */}
      <div
        className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm transition-opacity"
        onClick={handleOverlayClick}
        aria-hidden="true"
      />

      {/* Modal Container */}
      <div className="flex min-h-full items-center justify-center p-4 sm:p-6">
        <div
          ref={modalRef}
          role="dialog"
          aria-modal="true"
          aria-labelledby={title ? 'modal-title' : undefined}
          aria-describedby={description ? 'modal-description' : undefined}
          className={cn(
            'relative w-full flex flex-col max-h-[90vh] transform overflow-hidden border shadow-2xl transition-all',
            sizeStyles[effectiveSize],
            className
          )}
          style={{
            backgroundColor: 'var(--color-surface-card)',
            borderColor: 'var(--color-border)',
            borderRadius: 'var(--radius-2xl)',
            boxShadow: 'var(--shadow-xl)',
          }}
        >
          {/* Header */}
          {(title || description) && (
            <div
              className="flex items-center justify-between px-6 py-4 border-b"
              style={{
                borderColor: 'var(--color-border)',
                backgroundColor: 'var(--color-surface-card)',
                borderRadius: 'var(--radius-2xl)  var(--radius-2xl) 0 0',
              }}
            >
              <div>
                {title && (
                  <h2
                    id="modal-title"
                    className="text-lg font-semibold"
                    style={{
                      color: 'var(--color-text-primary)',
                    }}
                  >
                    {title}
                  </h2>
                )}
                {description && (
                  <p
                    id="modal-description"
                    className="mt-1 text-sm"
                    style={{ color: 'var(--color-text-secondary)' }}
                  >
                    {description}
                  </p>
                )}
              </div>
              {showCloseButton && (
                <button
                  type="button"
                  onClick={onClose}
                  className="p-2 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                  aria-label="Cerrar modal"
                >
                  <X className="w-5 h-5" />
                </button>
              )}
            </div>
          )}

          {/* Body */}
          <div
            className="p-6 overflow-y-auto"
            style={{
              padding: 'var(--space-6)',
              overflowY: 'auto',
              flex: '1',
            }}
          >
            {children}
          </div>
        </div>
      </div>
    </div>
  );

  if (typeof window === 'undefined') return null;

  return createPortal(modalContent, document.body);
};

export default Modal;