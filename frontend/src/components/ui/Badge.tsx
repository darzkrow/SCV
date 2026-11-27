import React from 'react';

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'success' | 'danger' | 'warning' | 'info' | 'neutral';
  size?: 'sm' | 'md';
}

/**
 * Badge Component - Uses CSS Variables for Theming
 */
export const Badge: React.FC<BadgeProps> = ({
  children,
  variant = 'neutral',
  size = 'md',
  className = '',
  style,
  ...props
}) => {
  const sizeStyles = {
    sm: { padding: 'var(--space-1) var(--space-2)', fontSize: 'var(--font-size-xs)' },
    md: { padding: 'var(--space-1) var(--space-2-5)', fontSize: 'var(--font-size-xs)' },
  };

  const variantStyles = {
    success: {
      backgroundColor: 'var(--color-success-light)',
      color: 'var(--color-success)',
      borderColor: 'var(--color-success)',
    },
    danger: {
      backgroundColor: 'var(--color-danger-light)',
      color: 'var(--color-danger)',
      borderColor: 'var(--color-danger)',
    },
    warning: {
      backgroundColor: 'var(--color-warning-light)',
      color: 'var(--color-warning)',
      borderColor: 'var(--color-warning)',
    },
    info: {
      backgroundColor: 'var(--color-primary-light)',
      color: 'var(--color-primary)',
      borderColor: 'var(--color-primary)',
    },
    neutral: {
      backgroundColor: 'var(--color-surface)',
      color: 'var(--color-text-secondary)',
      borderColor: 'var(--color-border)',
    },
  };

  return (
    <span
      className={`badge ${size === 'sm' ? 'badge-sm' : 'badge-md'} ${className}`}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        fontFamily: 'var(--font-family)',
        fontWeight: 'var(--font-weight-semibold)',
        borderRadius: 'var(--radius-full)',
        border: '1px solid',
        borderColor: variantStyles[variant].borderColor,
        backgroundColor: variantStyles[variant].backgroundColor,
        color: variantStyles[variant].color,
        whiteSpace: 'nowrap',
        ...sizeStyles[size],
        ...style,
      }}
      {...props}
    >
      {children}
    </span>
  );
};

export default Badge;