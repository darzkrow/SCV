import React, { useState, useEffect, useRef } from 'react';
import { Palette, Sun, Moon, Monitor, Check, Sparkles } from 'lucide-react';
import { Modal, Button } from '../../design-system';
import { useUserTheme } from '../../contexts/ThemeContext';
import {
  THEME_PRESETS,
  getContrastText,
  generateHarmonicPalette,
  resolveSystemDark,
  type BorderRadiusPreset,
  type ThemeMode,
  type UserThemePreferences,
  type VisualDensity,
} from '../../config/themePresets';

interface AppearancePanelModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const AppearancePanelModal: React.FC<AppearancePanelModalProps> = ({ isOpen, onClose }) => {
  const { userTheme, previewUserTheme, persistUserTheme } = useUserTheme();
  const [draft, setDraft] = useState<UserThemePreferences>(userTheme);
  const [original, setOriginal] = useState<UserThemePreferences>(userTheme);
  const [saving, setSaving] = useState(false);
  const [previewSwitch, setPreviewSwitch] = useState(true);
  const wasOpenRef = useRef(false);

  useEffect(() => {
    if (isOpen && !wasOpenRef.current) {
      setDraft(userTheme);
      setOriginal(userTheme);
    }
    wasOpenRef.current = isOpen;
  }, [isOpen, userTheme]);

  const updateDraft = (patch: Partial<UserThemePreferences>) => {
    const next = { ...draft, ...patch };
    setDraft(next);
    previewUserTheme(next);
  };

  const handleCancel = () => {
    previewUserTheme(original);
    onClose();
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await persistUserTheme(draft);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  const isDarkPreview = resolveSystemDark(draft.mode);
  const pal = generateHarmonicPalette(draft.primary_color, isDarkPreview, draft.preset_id);
  const contrastColor = getContrastText(draft.primary_color);

  const radiusPreview =
    draft.border_radius === 'sm' ? '4px' : draft.border_radius === 'lg' ? '20px' : '12px';

  return (
    <Modal isOpen={isOpen} onClose={handleCancel} title="Personalizar Apariencia" size="lg">
      <div className="space-y-5">
        {/* 1. Modo Claro / Oscuro / Sistema */}
        <div>
          <label className="block text-xs font-bold uppercase tracking-wider mb-2" style={{ color: 'var(--color-text-secondary)' }}>
            Modo de Color (Confort Visual)
          </label>
          <div className="grid grid-cols-3 gap-2">
            {(
              [
                { id: 'light', label: 'Claro', icon: <Sun className="w-4 h-4" /> },
                { id: 'dark', label: 'Oscuro', icon: <Moon className="w-4 h-4" /> },
                { id: 'system', label: 'Sistema', icon: <Monitor className="w-4 h-4" /> },
              ] as Array<{ id: ThemeMode; label: string; icon: React.ReactNode }>
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => updateDraft({ mode: opt.id })}
                className="flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl border text-xs font-semibold transition-all"
                style={{
                  backgroundColor: draft.mode === opt.id ? 'var(--color-primary)' : 'var(--color-surface)',
                  color: draft.mode === opt.id ? 'var(--color-text-on-primary)' : 'var(--color-text-primary)',
                  borderColor: draft.mode === opt.id ? 'var(--color-primary)' : 'var(--color-border)',
                }}
              >
                {opt.icon}
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* 2. Plantillas (Presets) + Color Libre */}
        <div>
          <label className="block text-xs font-bold uppercase tracking-wider mb-2" style={{ color: 'var(--color-text-secondary)' }}>
            Plantillas de Tema y Color Personalizado
          </label>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {THEME_PRESETS.map((preset) => {
              const active = draft.preset_id === preset.id;
              return (
                <button
                  key={preset.id}
                  type="button"
                  onClick={() => updateDraft({ preset_id: preset.id, primary_color: preset.primary })}
                  className="flex items-center gap-2.5 p-2.5 rounded-xl border text-left transition-all"
                  style={{
                    backgroundColor: 'var(--color-surface)',
                    borderColor: active ? preset.primary : 'var(--color-border)',
                    boxShadow: active ? `0 0 0 2px ${preset.primary}33` : 'none',
                  }}
                >
                  <span
                    className="w-6 h-6 rounded-full shrink-0 flex items-center justify-center"
                    style={{ backgroundColor: preset.primary, color: getContrastText(preset.primary) }}
                  >
                    {active && <Check className="w-3.5 h-3.5" />}
                  </span>
                  <div className="min-w-0">
                    <div className="text-xs font-bold truncate" style={{ color: 'var(--color-text-primary)' }}>
                      {preset.name}
                    </div>
                    <div className="text-[10px] truncate" style={{ color: 'var(--color-text-tertiary)' }}>
                      {preset.description}
                    </div>
                  </div>
                </button>
              );
            })}

            {/* Color Picker Libre */}
            <label
              className="flex items-center gap-2.5 p-2.5 rounded-xl border cursor-pointer"
              style={{
                backgroundColor: 'var(--color-surface)',
                borderColor: draft.preset_id === 'custom' ? draft.primary_color : 'var(--color-border)',
              }}
            >
              <input
                type="color"
                value={draft.primary_color}
                onChange={(e) => updateDraft({ preset_id: 'custom', primary_color: e.target.value })}
                className="w-7 h-7 rounded cursor-pointer border-0 bg-transparent p-0"
              />
              <div>
                <div className="text-xs font-bold flex items-center gap-1" style={{ color: 'var(--color-text-primary)' }}>
                  <Palette className="w-3 h-3" /> Color Libre
                </div>
                <div className="text-[10px] font-mono" style={{ color: 'var(--color-text-tertiary)' }}>
                  {draft.primary_color.toUpperCase()} · WCAG {contrastColor === '#ffffff' ? 'Claro' : 'Oscuro'}
                </div>
              </div>
            </label>
          </div>
        </div>

        {/* 3. Radio de Bordes y Densidad Visual */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider mb-2" style={{ color: 'var(--color-text-secondary)' }}>
              Radio de Bordes
            </label>
            <div className="grid grid-cols-3 gap-1.5">
              {(
                [
                  { id: 'sm', label: 'Recto (4px)' },
                  { id: 'md', label: 'Moderno (12px)' },
                  { id: 'lg', label: 'Suave (20px)' },
                ] as Array<{ id: BorderRadiusPreset; label: string }>
              ).map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => updateDraft({ border_radius: r.id })}
                  className="py-2 px-2 rounded-lg border text-[11px] font-semibold"
                  style={{
                    backgroundColor: draft.border_radius === r.id ? 'var(--color-primary)' : 'var(--color-surface)',
                    color: draft.border_radius === r.id ? 'var(--color-text-on-primary)' : 'var(--color-text-primary)',
                    borderColor: draft.border_radius === r.id ? 'var(--color-primary)' : 'var(--color-border)',
                  }}
                >
                  {r.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider mb-2" style={{ color: 'var(--color-text-secondary)' }}>
              Densidad Visual
            </label>
            <div className="grid grid-cols-2 gap-1.5">
              {(
                [
                  { id: 'compact', label: 'Compacta (Datos)' },
                  { id: 'spacious', label: 'Espaciosa' },
                ] as Array<{ id: VisualDensity; label: string }>
              ).map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => updateDraft({ density: d.id })}
                  className="py-2 px-2 rounded-lg border text-[11px] font-semibold"
                  style={{
                    backgroundColor: draft.density === d.id ? 'var(--color-primary)' : 'var(--color-surface)',
                    color: draft.density === d.id ? 'var(--color-text-on-primary)' : 'var(--color-text-primary)',
                    borderColor: draft.density === d.id ? 'var(--color-primary)' : 'var(--color-border)',
                  }}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* 4. Vista Previa en Tiempo Real */}
        <div
          className="p-4 border"
          style={{
            backgroundColor: pal.surface,
            borderColor: pal.border,
            borderRadius: radiusPreview,
          }}
        >
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-bold uppercase tracking-wider flex items-center gap-1" style={{ color: pal.textSecondary }}>
              <Sparkles className="w-3.5 h-3.5" style={{ color: pal.primary }} /> Vista Previa en Tiempo Real
            </span>
            <span
              className="px-2 py-0.5 text-[11px] font-bold"
              style={{ backgroundColor: pal.primary, color: pal.onPrimary, borderRadius: radiusPreview }}
            >
              Contraste WCAG Automático
            </span>
          </div>

          <div
            className="p-3.5 border flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            style={{
              backgroundColor: pal.surfaceCard,
              borderColor: pal.border,
              borderRadius: radiusPreview,
            }}
          >
            <div>
              <div className="text-sm font-bold" style={{ color: pal.textPrimary }}>
                Tarjeta de Ejemplo · Control de Acceso
              </div>
              <div className="text-xs" style={{ color: pal.textSecondary }}>
                Elevación por contraste y densidad {draft.density === 'compact' ? 'compacta' : 'espaciosa'}.
              </div>
            </div>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setPreviewSwitch(!previewSwitch)}
                className="w-10 h-5 rounded-full p-0.5 transition-colors flex items-center"
                style={{
                  backgroundColor: previewSwitch ? pal.primary : pal.borderStrong,
                  justifyContent: previewSwitch ? 'flex-end' : 'flex-start',
                }}
              >
                <span className="w-4 h-4 rounded-full bg-white shadow" />
              </button>
              <span
                className="px-3 py-1.5 text-xs font-bold"
                style={{
                  backgroundColor: pal.primary,
                  color: pal.onPrimary,
                  borderRadius: radiusPreview,
                }}
              >
                Botón Primario
              </span>
            </div>
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={handleCancel}>
            Cancelar
          </Button>
          <Button type="button" variant="primary" onClick={handleSave} isLoading={saving}>
            Guardar Apariencia
          </Button>
        </div>
      </div>
    </Modal>
  );
};
