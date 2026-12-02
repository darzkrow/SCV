import React, { useState, useRef, useEffect } from 'react';
import { HelpCircle } from 'lucide-react';

interface HelpTooltipProps {
  title?: string;
  text: string;
  position?: 'top' | 'bottom' | 'left' | 'right';
}

export const HelpTooltip: React.FC<HelpTooltipProps> = ({
  title,
  text,
  position = 'top',
}) => {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onOutside = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    if (open) document.addEventListener('mousedown', onOutside);
    return () => document.removeEventListener('mousedown', onOutside);
  }, [open]);

  const posClass =
    position === 'bottom'
      ? 'top-full left-1/2 -translate-x-1/2 mt-2'
      : position === 'left'
      ? 'right-full top-1/2 -translate-y-1/2 mr-2'
      : position === 'right'
      ? 'left-full top-1/2 -translate-y-1/2 ml-2'
      : 'bottom-full left-1/2 -translate-x-1/2 mb-2';

  return (
    <div
      ref={ref}
      className="relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        className="p-0.5 rounded-full transition-colors hover:opacity-80 focus:outline-none"
        style={{ color: 'var(--color-primary)' }}
        aria-label={title ? `Ayuda: ${title}` : 'Ayuda'}
      >
        <HelpCircle className="w-4 h-4" />
      </button>

      {open && (
        <div
          role="tooltip"
          className={`absolute z-50 w-64 p-3 rounded-xl border shadow-lg text-xs leading-relaxed ${posClass}`}
          style={{
            backgroundColor: 'var(--color-surface-card)',
            borderColor: 'var(--color-border)',
            color: 'var(--color-text-primary)',
          }}
        >
          {title && (
            <div className="font-bold mb-1" style={{ color: 'var(--color-primary)' }}>
              {title}
            </div>
          )}
          <div style={{ color: 'var(--color-text-secondary)' }}>{text}</div>
        </div>
      )}
    </div>
  );
};
