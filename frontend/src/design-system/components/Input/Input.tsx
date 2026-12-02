import React, { forwardRef } from 'react';
import { cn } from '../../../utils/cn';

export interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'size'> {
  label?: string;
  error?: string;
  hint?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
  variant?: 'default' | 'filled' | 'outlined';
  size?: 'sm' | 'md' | 'lg';
  /** Fuerza mayúsculas automáticamente en inputs de texto (default: true). */
  uppercase?: boolean;
}

const NON_UPPERCASE_TYPES = new Set(['password', 'email', 'url', 'date', 'time', 'datetime-local', 'number', 'hidden', 'file']);

export const Input = forwardRef<HTMLInputElement, InputProps>(
  (
    {
      label,
      error,
      hint,
      leftIcon,
      rightIcon,
      variant = 'default',
      size = 'md',
      uppercase,
      className = '',
      id,
      disabled,
      required,
      type,
      onChange,
      ...props
    },
    ref
  ) => {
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
    const inputId = id || `input-${Math.random().toString(36).substr(2, 9)}`;
    const errorId = error ? `${inputId}-error` : undefined;
    const hintId = hint ? `${inputId}-hint` : undefined;

    const variantStyles = {
      default: `
        border border-slate-300 dark:border-slate-600
        bg-white dark:bg-slate-800
        text-slate-900 dark:text-white
        placeholder:text-slate-400 dark:placeholder:slate-500
        hover:border-slate-400 dark:hover:border-slate-500
        focus:ring-2 focus:ring-blue-500 focus:border-transparent
      `,
      filled: `
        bg-slate-100 dark:bg-slate-800
        border border-transparent
        text-slate-900 dark:text-white
        placeholder:text-slate-400 dark:placeholder:slate-500
        hover:bg-slate-200 dark:hover:bg-slate-700
        focus:ring-2 focus:ring-blue-500
      `,
      outlined: `
        border-2 border-slate-300 dark:border-slate-600
        bg-white dark:bg-slate-800
        text-slate-900 dark:text-white
        placeholder:text-slate-400 dark:placeholder:slate-500
        hover:border-slate-400 dark:hover:border-slate-500
        focus:ring-2 focus:ring-blue-500 focus:border-transparent
      `,
    };

    const sizeStyles = {
      sm: 'px-3 py-1.5 text-sm',
      md: 'px-4 py-2.5 text-sm',
      lg: 'px-4 py-3 text-base',
    };

    return (
      <div className="w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5"
          >
            {label}
            {required && (
              <span className="text-red-500 ml-1" aria-hidden="true">*</span>
            )}
          </label>
        )}

        <div className="relative">
          {leftIcon && (
            <div
              className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none text-slate-400"
              aria-hidden="true"
            >
              {leftIcon}
            </div>
          )}

          <input
            ref={ref}
            id={inputId}
            type={type}
            onChange={handleChange}
            className={cn(
              'w-full rounded-lg transition-all duration-200',
              'placeholder:text-slate-400 dark:placeholder:slate-500',
              'disabled:opacity-50 disabled:cursor-not-allowed',
              'focus:outline-none focus:ring-2 focus:ring-offset-0',
              variantStyles[variant],
              sizeStyles[size],
              leftIcon && 'pl-10',
              rightIcon && 'pr-10',
              error && 'border-red-500 focus:ring-red-500 focus:border-transparent',
              className
            )}
            disabled={disabled}
            required={required}
            aria-invalid={error ? 'true' : 'false'}
            aria-describedby={cn(errorId, hintId)}
            aria-required={required}
            {...props}
          />

          {rightIcon && (
            <div
              className="absolute inset-y-0 right-0 flex items-center pr-3 pointer-events-none text-slate-400"
              aria-hidden="true"
            >
              {rightIcon}
            </div>
          )}

          {error && (
            <div className="absolute -bottom-5 left-0 w-full">
              <p id={errorId} className="text-xs text-red-600 dark:text-red-400" role="alert">
                {error}
              </p>
            </div>
          )}

          {hint && !error && (
            <p id={hintId} className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
              {hint}
            </p>
          )}
        </div>
      </div>
    );
  }
);

Input.displayName = 'Input';

export default Input;