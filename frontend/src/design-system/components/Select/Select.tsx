import React, { forwardRef, useState, useRef, useEffect, useImperativeHandle } from 'react';
import { cn } from '../../../utils/cn';
import { ChevronDown, X } from 'lucide-react';

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps {
  label?: string;
  error?: string;
  hint?: string;
  placeholder?: string;
  options: SelectOption[];
  searchable?: boolean;
  clearable?: boolean;
  maxHeight?: number;
  value?: string;
  onChange?: (value: string) => void;
  disabled?: boolean;
  required?: boolean;
  id?: string;
  className?: string;
}

interface SelectRef {
  focus: () => void;
  open: () => void;
  close: () => void;
}

export const Select = forwardRef<SelectRef, SelectProps>(
  (
    {
      label,
      error,
      hint,
      placeholder = 'Seleccionar...',
      options = [],
      searchable = false,
      clearable = false,
      maxHeight = 200,
      className = '',
      disabled = false,
      required = false,
      id,
      value,
      onChange,
      ...props
    },
    ref
  ) => {
    const [isOpen, setIsOpen] = useState(false);
    const [searchQuery, setSearchQuery] = useState('');
    const [highlightedIndex, setHighlightedIndex] = useState(-1);
    const selectRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLInputElement>(null);
    const optionsRef = useRef<HTMLDivElement>(null);

    const inputId = id || `select-${Math.random().toString(36).substr(2, 9)}`;
    const labelId = `${inputId}-label`;
    const errorId = error ? `${inputId}-error` : undefined;
    const hintId = hint ? `${inputId}-hint` : undefined;

    const selectedOption = options.find((opt) => opt.value === value);
    const selectedValue = value;

    const filteredOptions = options.filter((opt) =>
      opt.label.toLowerCase().includes(searchQuery.toLowerCase())
    );

    const open = () => setIsOpen(true);
    const close = () => {
      setIsOpen(false);
      setSearchQuery('');
      setHighlightedIndex(-1);
    };

    const toggle = () => (isOpen ? close() : open());

    const handleKeyDown = (e: React.KeyboardEvent) => {
      if (!isOpen) {
        if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown') {
          e.preventDefault();
          open();
        }
        return;
      }

      switch (e.key) {
        case 'Escape':
          close();
          break;
        case 'ArrowDown':
          e.preventDefault();
          setHighlightedIndex((prev) =>
            Math.min(prev + 1, filteredOptions.length - 1)
          );
          break;
        case 'ArrowUp':
          e.preventDefault();
          setHighlightedIndex((prev) =>
            Math.max(prev - 1, 0)
          );
          break;
        case 'Enter':
        case ' ':
          e.preventDefault();
          if (highlightedIndex >= 0) {
            const option = filteredOptions[highlightedIndex];
            if (option && !option.disabled) {
              onChange?.(option.value);
              close();
            }
          }
          break;
        case 'Tab':
          close();
          break;
        default:
          if (searchable && e.key.length === 1) {
            setSearchQuery((prev) => prev + e.key);
          }
          break;
      }
    };

    const handleClear = (e: React.MouseEvent) => {
      e.stopPropagation();
      onChange?.('');
      close();
    };

    const handleOptionClick = (optionValue: string) => {
      onChange?.(optionValue);
      close();
    };

    const handleBlur = () => {
      // Delay to allow click events to fire
      setTimeout(() => close(), 100);
    };

    const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
      setSearchQuery(e.target.value);
      setHighlightedIndex(0);
    };

    // Close on outside click
    useEffect(() => {
      const handleClickOutside = (event: MouseEvent) => {
        if (selectRef.current && !selectRef.current.contains(event.target as Node)) {
          close();
        }
      };

      if (isOpen) {
        document.addEventListener('mousedown', handleClickOutside);
      }

      return () => {
        document.removeEventListener('mousedown', handleClickOutside);
      };
    }, [isOpen]);

    // Expose methods via ref
    useImperativeHandle(ref, () => ({
      focus: () => {
        selectRef.current?.focus();
      },
      open,
      close,
    }));

    return (
      <div className="w-full" ref={selectRef}>
        {label && (
          <label
            id={labelId}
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
          <div className={cn('relative w-full', className)}>
            <button
              type="button"
              onClick={toggle}
              onKeyDown={handleKeyDown}
              aria-haspopup="listbox"
              aria-expanded={isOpen}
              aria-labelledby={label ? labelId : undefined}
              className={cn(
                'w-full flex items-center justify-between px-4 py-2.5 rounded-lg border transition-all duration-200',
                'bg-white dark:bg-slate-800',
                'text-slate-900 dark:text-white',
                'placeholder:text-slate-400 dark:placeholder:slate-500',
                'focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent',
                disabled && 'opacity-50 cursor-not-allowed',
                'border border-slate-300 dark:border-slate-600',
                'rounded-lg',
                'bg-white dark:bg-slate-800',
                'text-slate-900 dark:text-white',
                'placeholder:text-slate-400 dark:placeholder:slate-500'
              )}
              disabled={disabled}
            >
              <span className="flex-1 truncate text-left">
                {selectedOption?.label || placeholder}
              </span>
              <div className="flex items-center gap-2">
                {clearable && value && (
                  <button
                    type="button"
                    onClick={handleClear}
                    className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
                    aria-label="Limpiar selección"
                  >
                    <X className="w-4 h-4 text-slate-400" />
                  </button>
                )}
                <ChevronDown className={cn(
                  'w-5 h-5 text-slate-400 transition-transform duration-200',
                  isOpen && 'rotate-180'
                )} />
              </div>
            </button>

            {isOpen && (
              <div
                ref={optionsRef}
                className="absolute z-50 mt-1 w-full overflow-y-auto rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 shadow-lg"
                style={{ maxHeight: `${maxHeight}px` }}
                role="listbox"
                aria-label="Opciones"
              >
                {searchable && (
                  <div className="p-2 border-b border-slate-200 dark:border-slate-700">
                    <input
                      ref={inputRef}
                      type="text"
                      placeholder="Buscar..."
                      className="w-full px-3 py-1.5 text-sm rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                      onChange={handleInputChange}
                      onKeyDown={(e) => e.stopPropagation()}
                      autoFocus
                    />
                  </div>
                )}
                {filteredOptions.length === 0 ? (
                  <div className="px-4 py-3 text-center text-slate-500 dark:text-slate-400 text-sm">
                    No se encontraron opciones
                  </div>
                ) : (
                  filteredOptions.map((option, index) => (
                    <button
                      key={option.value}
                      type="button"
                      onMouseDown={(e) => {
                        e.preventDefault();
                        if (!option.disabled) handleOptionClick(option.value);
                      }}
                      onClick={() => {
                        if (!option.disabled) handleOptionClick(option.value);
                      }}
                      className={cn(
                        'w-full px-4 py-2.5 text-sm text-left transition-colors',
                        'flex items-center gap-2',
                        selectedValue === option.value
                          ? 'bg-blue-50 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400'
                          : 'text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700',
                        option.disabled && 'opacity-50 cursor-not-allowed'
                      )}
                      role="option"
                      aria-selected={selectedValue === option.value}
                      aria-disabled={option.disabled}
                    >
                      {option.label}
                    </button>
                  ))
                )}
              </div>
            )}
          </div>
          {error && (
            <p id={errorId} className="mt-1.5 text-xs text-red-600 dark:text-red-400" role="alert">
              {error}
            </p>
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

Select.displayName = 'Select';

export default Select;