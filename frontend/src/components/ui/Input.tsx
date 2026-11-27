import React, { forwardRef } from 'react';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

/**
 * Input Component - Uses CSS Variables for Theming
 */
export const Input = forwardRef<HTMLInputElement, InputProps>(({
  label,
  error,
  helperText,
  leftIcon,
  rightIcon,
  className = '',
  id,
  ...props
}, ref) => {
  const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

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
          className={`input ${leftIcon ? 'pl-10' : ''} ${rightIcon ? 'pr-10' : ''} ${error ? 'input-error' : ''} ${className}`}
          style={{
            padding: 'var(--space-2) var(--space-3)',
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