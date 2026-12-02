import React, { forwardRef } from 'react';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
  uppercase?: boolean;
}

const NON_UPPERCASE_TYPES = new Set(['password', 'email', 'url', 'date', 'time', 'datetime-local', 'number', 'hidden', 'file']);

/**
 * Input Component - Uses CSS Variables for Theming
 */
export const Input = forwardRef<HTMLInputElement, InputProps>(({
  label,
  error,
  helperText,
  leftIcon,
  rightIcon,
  uppercase,
  type,
  onChange,
  className = '',
  id,
  ...props
}, ref) => {
  const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);
  const shouldUppercase = uppercase !== undefined ? uppercase : !NON_UPPERCASE_TYPES.has(type || 'text');

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (shouldUppercase && typeof e.target.value === 'string') {
      const start = e.target.selectionStart;
      const end = e.target.selectionEnd;
      const upper = e.target.value.toUpperCase();
      if (upper !== e.target.value) {
        e.target.value = upper;
        if (start !== null && end !== null) {
          try { e.target.setSelectionRange(start, end); } catch { /* ignore */ }
        }
      }
    }
    onChange?.(e);
  };

  return (
    <div className="w-full space-y-1.5" style={{ gap: 'var(--space-1)' }}>
      {label && (
        <label htmlFor={inputId} className="label" style={{ fontSize: 'var(--font-size-xs)', color: 'var(--color-text-secondary)' }}>
          {label}
        </label>
      )}
      <div className="relative rounded-lg shadow-sm" style={{ borderRadius: 'var(--radius-lg)' }}>
        {leftIcon && (
          <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none" style={{ color: 'var(--color-text-tertiary)' }}>
            {leftIcon}
          </div>
        )}
        <input
          ref={ref}
          id={inputId}
          type={type}
          onChange={handleChange}
          className={`input ${error ? 'input-error' : ''} ${className}`}
          style={{
            paddingTop: 'var(--space-2)',
            paddingBottom: 'var(--space-2)',
            paddingLeft: leftIcon ? '2.5rem' : 'var(--space-3)',
            paddingRight: rightIcon ? '2.5rem' : 'var(--space-3)',
            fontSize: 'var(--font-size-sm)',
            color: 'var(--color-text-primary)',
            backgroundColor: 'var(--color-surface-card)',
            borderColor: error ? 'var(--color-border-error)' : 'var(--color-border)',
            borderRadius: 'var(--radius-lg)',
            width: '100%',
          }}
          {...props}
        />
        {rightIcon && (
          <div className="absolute inset-y-0 right-0 pr-3 flex items-center" style={{ color: 'var(--color-text-tertiary)' }}>
            {rightIcon}
          </div>
        )}
      </div>
      {error && <p className="error-text" style={{ color: 'var(--color-danger)', fontSize: 'var(--font-size-xs)' }}>{error}</p>}
      {helperText && !error && <p className="helper-text" style={{ color: 'var(--color-text-tertiary)', fontSize: 'var(--font-size-xs)' }}>{helperText}</p>}
    </div>
  );
});

Input.displayName = 'Input';

export default Input;