import React, { forwardRef } from 'react';

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  options: SelectOption[];
}

/**
 * Select Component - Uses CSS Variables for Theming
 */
export const Select = forwardRef<HTMLSelectElement, SelectProps>(({
  label,
  error,
  options,
  className = '',
  id,
  ...props
}, ref) => {
  const selectId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

  return (
    <div className="w-full space-y-1.5" style={{ gap: 'var(--space-1)' }}>
      {label && (
        <label htmlFor={selectId} className="label" style={{ fontSize: 'var(--font-size-xs)', color: 'var(--color-text-secondary)' }}>
          {label}
        </label>
      )}
      <select
        ref={ref}
        id={selectId}
        className={`select input ${error ? 'input-error' : ''} ${className}`}
        style={{
          padding: 'var(--space-2) var(--space-3)',
          fontSize: 'var(--font-size-sm)',
          color: 'var(--color-text-primary)',
          backgroundColor: 'var(--color-surface-card)',
          borderColor: error ? 'var(--color-border-error)' : 'var(--color-border)',
          borderRadius: 'var(--radius-lg)',
          width: '100%',
          paddingRight: 'var(--space-10)',
        }}
        {...props}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      {error && <p className="error-text" style={{ color: 'var(--color-danger)', fontSize: 'var(--font-size-xs)' }}>{error}</p>}
    </div>
  );
});

Select.displayName = 'Select';

export default Select;