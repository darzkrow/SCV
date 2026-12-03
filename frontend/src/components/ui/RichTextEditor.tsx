import React, { useEffect, useRef, useState } from 'react';
import {
  Bold,
  Italic,
  Underline,
  List,
  ListOrdered,
  Quote,
  RemoveFormatting,
} from 'lucide-react';

const ALLOWED_TAGS = new Set([
  'P',
  'BR',
  'STRONG',
  'B',
  'EM',
  'I',
  'U',
  'UL',
  'OL',
  'LI',
  'BLOCKQUOTE',
  'DIV',
]);

/** Sanitiza HTML enriquecido eliminando scripts, atributos peligrosos y etiquetas no permitidas. */
export function sanitizeRichHtml(input: string): string {
  if (!input) return '';
  if (typeof window === 'undefined' || typeof DOMParser === 'undefined') {
    return input.replace(/<[^>]+>/g, '');
  }
  const doc = new DOMParser().parseFromString(input, 'text/html');

  const cleanNode = (node: Node): Node | null => {
    if (node.nodeType === Node.TEXT_NODE) {
      return document.createTextNode(node.textContent || '');
    }
    if (node.nodeType !== Node.ELEMENT_NODE) {
      return null;
    }
    const el = node as HTMLElement;
    const tag = el.tagName.toUpperCase();
    if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'IFRAME' || tag === 'OBJECT' || tag === 'EMBED') {
      return null;
    }
    const fragment = document.createDocumentFragment();
    Array.from(el.childNodes).forEach((child) => {
      const cleaned = cleanNode(child);
      if (cleaned) fragment.appendChild(cleaned);
    });
    if (!ALLOWED_TAGS.has(tag)) {
      return fragment;
    }
    const safeEl = document.createElement(tag.toLowerCase());
    safeEl.appendChild(fragment);
    return safeEl;
  };

  const container = document.createElement('div');
  Array.from(doc.body.childNodes).forEach((child) => {
    const cleaned = cleanNode(child);
    if (cleaned) container.appendChild(cleaned);
  });
  return container.innerHTML;
}

/** Extrae texto plano sin etiquetas HTML para validaciones de longitud y contadores. */
export function stripHtmlToText(html: string): string {
  if (!html) return '';
  if (typeof window === 'undefined' || typeof DOMParser === 'undefined') {
    return html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  }
  const doc = new DOMParser().parseFromString(html, 'text/html');
  return (doc.body.textContent || '').replace(/\s+/g, ' ').trim();
}

interface RichTextEditorProps {
  label?: string;
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
  minHeight?: string;
  maxChars?: number;
  required?: boolean;
}

export const RichTextEditor: React.FC<RichTextEditorProps> = ({
  label,
  value,
  onChange,
  placeholder = 'Escriba aquí...',
  minHeight = '130px',
  maxChars = 4000,
  required = false,
}) => {
  const editorRef = useRef<HTMLDivElement>(null);
  const [focused, setFocused] = useState(false);

  useEffect(() => {
    const el = editorRef.current;
    if (!el) return;
    const safe = sanitizeRichHtml(value || '');
    if (el.innerHTML !== safe) {
      el.innerHTML = safe;
    }
  }, [value]);

  const execCmd = (command: string, val?: string) => {
    editorRef.current?.focus();
    document.execCommand(command, false, val);
    if (editorRef.current) {
      onChange(sanitizeRichHtml(editorRef.current.innerHTML));
    }
  };

  const plainLength = stripHtmlToText(value).length;

  const toolbarButtons = [
    { icon: Bold, title: 'Negrita (Ctrl+B)', action: () => execCmd('bold') },
    { icon: Italic, title: 'Cursiva (Ctrl+I)', action: () => execCmd('italic') },
    { icon: Underline, title: 'Subrayado (Ctrl+U)', action: () => execCmd('underline') },
    { icon: List, title: 'Lista con viñetas', action: () => execCmd('insertUnorderedList') },
    { icon: ListOrdered, title: 'Lista numerada', action: () => execCmd('insertOrderedList') },
    { icon: Quote, title: 'Cita / Destacado', action: () => execCmd('formatBlock', 'blockquote') },
    { icon: RemoveFormatting, title: 'Limpiar formato', action: () => execCmd('removeFormat') },
  ];

  return (
    <div className="space-y-1.5">
      {label && (
        <label
          className="block text-xs font-semibold uppercase tracking-wider"
          style={{ color: 'var(--color-text-secondary)' }}
        >
          {label} {required && <span className="text-red-500">*</span>}
        </label>
      )}

      <div
        className="rounded-xl border overflow-hidden transition-all"
        style={{
          borderColor: focused ? 'var(--color-primary)' : 'var(--color-border)',
          backgroundColor: 'var(--color-surface)',
          boxShadow: focused ? '0 0 0 2px rgba(30, 58, 138, 0.12)' : 'none',
        }}
      >
        {/* Barra de herramientas estilo CKEditor */}
        <div
          className="flex flex-wrap items-center justify-between gap-2 px-2.5 py-1.5 border-b"
          style={{
            backgroundColor: 'var(--color-background)',
            borderColor: 'var(--color-border)',
          }}
        >
          <div className="flex flex-wrap items-center gap-1">
            {toolbarButtons.map((btn, idx) => {
              const Icon = btn.icon;
              return (
                <button
                  key={idx}
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    btn.action();
                  }}
                  title={btn.title}
                  className="p-1.5 rounded-lg border border-transparent hover:border-slate-300 transition-colors"
                  style={{ color: 'var(--color-text-primary)' }}
                >
                  <Icon className="w-3.5 h-3.5" />
                </button>
              );
            })}
          </div>
          <span className="text-[11px] font-mono" style={{ color: 'var(--color-text-tertiary)' }}>
            {plainLength} / {maxChars} caracteres
          </span>
        </div>

        {/* Área editable */}
        <div className="relative">
          {plainLength === 0 && !focused && (
            <div
              className="pointer-events-none absolute top-3 left-3 text-sm select-none"
              style={{ color: 'var(--color-text-tertiary)' }}
            >
              {placeholder}
            </div>
          )}
          <div
            ref={editorRef}
            contentEditable
            suppressContentEditableWarning
            onFocus={() => setFocused(true)}
            onBlur={() => {
              setFocused(false);
              if (editorRef.current) {
                onChange(sanitizeRichHtml(editorRef.current.innerHTML));
              }
            }}
            onInput={() => {
              if (editorRef.current) {
                onChange(editorRef.current.innerHTML);
              }
            }}
            className="w-full p-3 text-sm outline-none overflow-y-auto [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_blockquote]:border-l-4 [&_blockquote]:pl-3 [&_blockquote]:italic [&_blockquote]:opacity-85"
            style={{
              minHeight,
              maxHeight: '260px',
              color: 'var(--color-text-primary)',
            }}
          />
        </div>
      </div>
    </div>
  );
};
