import React from 'react';
import { cn } from '../../../utils/cn';

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'outlined' | 'elevated' | 'filled';
  padding?: 'none' | 'sm' | 'md' | 'lg';
  hoverable?: boolean;
  header?: React.ReactNode;
  footer?: React.ReactNode;
}

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  (
    {
      children,
      variant = 'default',
      padding = 'md',
      hoverable = false,
      header,
      footer,
      className = '',
      ...props
    },
    ref
  ) => {
    const baseStyles = `
      rounded-xl border transition-all duration-200
      bg-white dark:bg-slate-800
    `;

    const variantStyles = {
      default: 'border border-slate-200 dark:border-slate-700',
      outlined: 'border-2 border-slate-300 dark:border-slate-600',
      elevated: 'shadow-lg border-none',
      filled: 'bg-slate-50 dark:bg-slate-900/50 border-none',
    };

    const paddingStyles = {
      none: '',
      sm: 'p-4',
      md: 'p-6',
      lg: 'p-8',
    };

    const hoverStyles = hoverable
      ? 'hover:shadow-lg hover:-translate-y-0.5 transition-all duration-200 cursor-pointer'
      : '';

    return (
      <div
        ref={ref}
        className={cn(
          'rounded-xl transition-all duration-200',
          baseStyles,
          variantStyles[variant],
          paddingStyles[padding],
          hoverStyles,
          className
        )}
        {...props}
      >
        {header && (
          <div
            className="px-6 py-4 border-b border-slate-200 dark:border-slate-700"
          >
            {header}
          </div>
        )}
        <div className={cn('flex-1', paddingStyles[padding])}>
          {children}
        </div>
        {footer && (
          <div
            className="px-6 py-4 border-t border-slate-200 dark:border-slate-700"
          >
            {footer}
          </div>
        )}
      </div>
    );
  }
);

Card.displayName = 'Card';

export interface CardHeaderProps extends React.HTMLAttributes<HTMLDivElement> {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
}

export const CardHeader = React.forwardRef<HTMLDivElement, CardHeaderProps>(
  ({ title, subtitle, action, className = '', children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={cn(
          'px-6 py-4 border-b border-slate-200 dark:border-slate-700',
          className
        )}
        {...props}
      >
        {children || (
          <div className="flex items-center justify-between">
            <div>
              {title && (
                <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
                  {title}
                </h3>
              )}
              {subtitle && (
                <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
                  {subtitle}
                </p>
              )}
            </div>
            {action && <div>{action}</div>}
          </div>
        )}
      </div>
    );
  }
);

CardHeader.displayName = 'CardHeader';

export interface CardContentProps extends React.HTMLAttributes<HTMLDivElement> {
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

export const CardContent = React.forwardRef<
  HTMLDivElement,
  CardContentProps
>(({ padding = 'md', className = '', children, ...props }, ref) => {
  const paddingStyles = {
    none: '',
    sm: 'p-4',
    md: 'p-6',
    lg: 'p-8',
  };

  return (
    <div
      ref={ref}
      className={cn('flex-1', paddingStyles[padding], className)}
      {...props}
    >
      {children}
    </div>
  );
});

CardContent.displayName = 'CardContent';

export interface CardFooterProps extends React.HTMLAttributes<HTMLDivElement> {
  align?: 'start' | 'center' | 'end' | 'between';
}

export const CardFooter = React.forwardRef<HTMLDivElement, CardFooterProps>(
  ({ align = 'end', className = '', children, ...props }, ref) => {
    const alignStyles = {
      start: 'justify-start',
      center: 'justify-center',
      end: 'justify-end',
      between: 'justify-between',
    };

    return (
      <div
        ref={ref}
        className={cn(
          'px-6 py-4 border-t border-slate-200 dark:border-slate-700 flex items-center gap-3',
          alignStyles[align],
          className
        )}
        {...props}
      >
        {children}
      </div>
    );
  }
);

CardFooter.displayName = 'CardFooter';

export default Card;