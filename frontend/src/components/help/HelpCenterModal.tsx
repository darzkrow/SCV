import React, { useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Modal, Button, Badge, Input } from '../../design-system';
import {
  BookOpen,
  HelpCircle,
  Lightbulb,
  Search,
  ExternalLink,
  CheckCircle2,
  ChevronRight,
} from 'lucide-react';
import {
  MODULE_HELP_GUIDES,
  findHelpGuideByPath,
  type ModuleHelpGuide,
} from '../../config/helpContent';

interface HelpCenterModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const HelpCenterModal: React.FC<HelpCenterModalProps> = ({ isOpen, onClose }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const contextualGuide = useMemo(
    () => findHelpGuideByPath(location.pathname),
    [location.pathname]
  );

  const [tab, setTab] = useState<'actual' | 'todos'>('actual');
  const [selectedGuide, setSelectedGuide] = useState<ModuleHelpGuide | null>(null);
  const [query, setQuery] = useState('');

  const activeGuide = tab === 'actual' ? contextualGuide : selectedGuide || contextualGuide;

  const filteredGuides = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return MODULE_HELP_GUIDES;
    return MODULE_HELP_GUIDES.filter(
      (g) =>
        g.title.toLowerCase().includes(q) ||
        g.subtitle.toLowerCase().includes(q) ||
        g.summary.toLowerCase().includes(q) ||
        g.steps.some((s) => s.title.toLowerCase().includes(q) || s.detail.toLowerCase().includes(q))
    );
  }, [query]);

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Autoayuda y Centro de Manuales"
      size="lg"
    >
      <div className="space-y-4">
        {/* Pestañas superiores */}
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b" style={{ borderColor: 'var(--color-border)' }}>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant={tab === 'actual' ? 'primary' : 'secondary'}
              leftIcon={<HelpCircle className="w-4 h-4" />}
              onClick={() => setTab('actual')}
            >
              Ayuda de esta pantalla
            </Button>
            <Button
              type="button"
              size="sm"
              variant={tab === 'todos' ? 'primary' : 'secondary'}
              leftIcon={<BookOpen className="w-4 h-4" />}
              onClick={() => {
                setTab('todos');
                setSelectedGuide(null);
              }}
            >
              Todos los Manuales ({MODULE_HELP_GUIDES.length})
            </Button>
          </div>

          <button
            type="button"
            onClick={() => {
              onClose();
              navigate('/ayuda');
            }}
            className="inline-flex items-center gap-1 text-xs font-semibold hover:underline"
            style={{ color: 'var(--color-primary)' }}
          >
            Abrir Centro de Ayuda completo <ExternalLink className="w-3.5 h-3.5" />
          </button>
        </div>

        {tab === 'todos' && !selectedGuide ? (
          <div className="space-y-3">
            <Input
              placeholder="Buscar manual, módulo, atajo o procedimiento..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              leftIcon={<Search className="w-4 h-4" />}
              uppercase={false}
            />
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-h-[55vh] overflow-y-auto pr-1">
              {filteredGuides.map((g) => (
                <button
                  key={g.id}
                  type="button"
                  onClick={() => setSelectedGuide(g)}
                  className="p-3 rounded-xl border text-left transition-all hover:shadow-sm flex items-start justify-between gap-2"
                  style={{
                    backgroundColor: 'var(--color-surface)',
                    borderColor: 'var(--color-border)',
                  }}
                >
                  <div className="space-y-1 min-w-0">
                    <div className="text-xs font-bold truncate" style={{ color: 'var(--color-text-primary)' }}>
                      {g.title}
                    </div>
                    <div className="text-[11px] line-clamp-2" style={{ color: 'var(--color-text-secondary)' }}>
                      {g.subtitle}
                    </div>
                    <Badge variant="info" size="sm">
                      {g.category}
                    </Badge>
                  </div>
                  <ChevronRight className="w-4 h-4 shrink-0 mt-1" style={{ color: 'var(--color-text-tertiary)' }} />
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="space-y-4 max-h-[60vh] overflow-y-auto pr-1">
            {tab === 'todos' && selectedGuide && (
              <button
                type="button"
                onClick={() => setSelectedGuide(null)}
                className="text-xs font-semibold hover:underline"
                style={{ color: 'var(--color-primary)' }}
              >
                ← Volver a la lista de manuales
              </button>
            )}

            {/* Encabezado de la guía */}
            <div
              className="p-4 rounded-xl border space-y-1.5"
              style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <h4 className="text-base font-extrabold" style={{ color: 'var(--color-text-primary)' }}>
                  {activeGuide.title}
                </h4>
                <Badge variant="info" size="sm">
                  {activeGuide.category}
                </Badge>
              </div>
              <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                {activeGuide.summary}
              </p>
            </div>

            {/* Tutorial paso a paso */}
            <div className="space-y-2">
              <h5 className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                Tutorial Paso a Paso
              </h5>
              <div className="space-y-2">
                {activeGuide.steps.map((s, idx) => (
                  <div
                    key={s.title}
                    className="p-3 rounded-xl border flex items-start gap-3 text-xs"
                    style={{ borderColor: 'var(--color-border)' }}
                  >
                    <span
                      className="w-6 h-6 rounded-full flex items-center justify-center font-bold shrink-0 text-[11px]"
                      style={{
                        backgroundColor: 'var(--color-primary)',
                        color: 'var(--color-text-on-primary)',
                      }}
                    >
                      {idx + 1}
                    </span>
                    <div className="space-y-0.5">
                      <div className="font-bold" style={{ color: 'var(--color-text-primary)' }}>
                        {s.title}
                      </div>
                      <p style={{ color: 'var(--color-text-secondary)' }}>{s.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Tips y Atajos */}
            {activeGuide.tips.length > 0 && (
              <div
                className="p-3.5 rounded-xl border space-y-1.5 text-xs"
                style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
              >
                <div className="font-bold flex items-center gap-1.5" style={{ color: 'var(--color-primary)' }}>
                  <Lightbulb className="w-4 h-4" /> Consejos Rápidos y Atajos
                </div>
                <ul className="space-y-1">
                  {activeGuide.tips.map((tip) => (
                    <li key={tip} className="flex items-start gap-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                      <span>{tip}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Preguntas frecuentes */}
            {activeGuide.faqs.length > 0 && (
              <div className="space-y-2">
                <h5 className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                  Preguntas Frecuentes
                </h5>
                {activeGuide.faqs.map((faq) => (
                  <div key={faq.q} className="p-3 rounded-xl border text-xs space-y-1" style={{ borderColor: 'var(--color-border)' }}>
                    <div className="font-bold" style={{ color: 'var(--color-text-primary)' }}>
                      {faq.q}
                    </div>
                    <div style={{ color: 'var(--color-text-secondary)' }}>{faq.a}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
};
