import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button, Badge, Input } from '../../design-system';
import {
  BookOpen,
  Search,
  Lightbulb,
  CheckCircle2,
  ArrowRight,
  Printer,
  HelpCircle,
} from 'lucide-react';
import {
  MODULE_HELP_GUIDES,
  type HelpCategory,
  type ModuleHelpGuide,
} from '../../config/helpContent';

const CATEGORIES: Array<'Todas' | HelpCategory> = [
  'Todas',
  'Garita y Acceso',
  'Visitas y Citas',
  'Seguridad y Recursos',
  'Reportes y Auditoría',
  'Administración',
];

export const HelpCenterPage: React.FC = () => {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<'Todas' | HelpCategory>('Todas');
  const [selectedId, setSelectedId] = useState<string>(MODULE_HELP_GUIDES[0].id);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return MODULE_HELP_GUIDES.filter((g) => {
      if (category !== 'Todas' && g.category !== category) return false;
      if (!q) return true;
      return (
        g.title.toLowerCase().includes(q) ||
        g.subtitle.toLowerCase().includes(q) ||
        g.summary.toLowerCase().includes(q) ||
        g.steps.some((s) => s.title.toLowerCase().includes(q) || s.detail.toLowerCase().includes(q)) ||
        g.tips.some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [query, category]);

  const activeGuide: ModuleHelpGuide = useMemo(
    () => filtered.find((g) => g.id === selectedId) || filtered[0] || MODULE_HELP_GUIDES[0],
    [filtered, selectedId]
  );

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
            <BookOpen className="w-6 h-6" style={{ color: 'var(--color-primary)' }} />
            Centro de Ayuda y Manuales de Uso
          </h1>
          <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
            Guías paso a paso, atajos operativos y preguntas frecuentes de cada módulo del sistema.
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          leftIcon={<Printer className="w-4 h-4" />}
          onClick={() => window.print()}
        >
          Imprimir Guía
        </Button>
      </div>

      {/* Buscador y filtros */}
      <Card className="p-4 space-y-3" style={{ borderColor: 'var(--color-border)' }}>
        <Input
          placeholder="Buscar por módulo, procedimiento, cédula, offline, PDF, croquis, puestos..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          leftIcon={<Search className="w-4 h-4" />}
          uppercase={false}
        />
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((cat) => {
            const active = category === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold border transition-colors ${
                  active ? 'bg-blue-600 text-white border-blue-600' : ''
                }`}
                style={!active ? { borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' } : undefined}
              >
                {cat}
              </button>
            );
          })}
        </div>
      </Card>

      {/* Contenido maestro-detalle */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Lista de manuales */}
        <div className="lg:col-span-4 space-y-2">
          {filtered.length === 0 ? (
            <Card className="p-6 text-center text-xs" style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-tertiary)' }}>
              No se encontraron manuales para &quot;{query}&quot;.
            </Card>
          ) : (
            filtered.map((g) => {
              const isSelected = activeGuide.id === g.id;
              return (
                <button
                  key={g.id}
                  type="button"
                  onClick={() => setSelectedId(g.id)}
                  className="w-full p-3.5 rounded-xl border text-left transition-all"
                  style={{
                    backgroundColor: isSelected ? 'var(--color-surface-card)' : 'var(--color-surface)',
                    borderColor: isSelected ? 'var(--color-primary)' : 'var(--color-border)',
                    boxShadow: isSelected ? 'var(--shadow-sm)' : undefined,
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold" style={{ color: isSelected ? 'var(--color-primary)' : 'var(--color-text-primary)' }}>
                      {g.title}
                    </span>
                    <Badge variant="info" size="sm">
                      {g.steps.length} pasos
                    </Badge>
                  </div>
                  <p className="text-xs mt-1 line-clamp-2" style={{ color: 'var(--color-text-secondary)' }}>
                    {g.subtitle}
                  </p>
                </button>
              );
            })
          )}
        </div>

        {/* Detalle del manual seleccionado */}
        <div className="lg:col-span-8">
          <Card className="p-6 space-y-6" style={{ borderColor: 'var(--color-border)' }}>
            <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 pb-4 border-b" style={{ borderColor: 'var(--color-border)' }}>
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <Badge variant="info" size="sm">{activeGuide.category}</Badge>
                  <span className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                    Roles: {activeGuide.roles.join(', ')}
                  </span>
                </div>
                <h2 className="text-xl font-extrabold" style={{ color: 'var(--color-text-primary)' }}>
                  {activeGuide.title}
                </h2>
                <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                  {activeGuide.summary}
                </p>
              </div>
              <Button
                variant="primary"
                size="sm"
                rightIcon={<ArrowRight className="w-4 h-4" />}
                onClick={() => navigate(activeGuide.route)}
              >
                Ir al módulo
              </Button>
            </div>

            {/* Pasos */}
            <div className="space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                Tutorial de Uso Paso a Paso
              </h3>
              <div className="space-y-2.5">
                {activeGuide.steps.map((step, i) => (
                  <div
                    key={step.title}
                    className="p-3.5 rounded-xl border flex items-start gap-3"
                    style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
                  >
                    <span
                      className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold shrink-0"
                      style={{
                        backgroundColor: 'var(--color-primary)',
                        color: 'var(--color-text-on-primary)',
                      }}
                    >
                      {i + 1}
                    </span>
                    <div className="space-y-1">
                      <div className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
                        {step.title}
                      </div>
                      <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                        {step.detail}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Consejos */}
            {activeGuide.tips.length > 0 && (
              <div
                className="p-4 rounded-xl border space-y-2"
                style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
              >
                <div className="text-xs font-bold flex items-center gap-1.5" style={{ color: 'var(--color-primary)' }}>
                  <Lightbulb className="w-4 h-4" /> Consejos y Atajos Operativos
                </div>
                <ul className="space-y-1.5">
                  {activeGuide.tips.map((tip) => (
                    <li key={tip} className="text-xs flex items-start gap-2" style={{ color: 'var(--color-text-secondary)' }}>
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                      <span>{tip}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* FAQs */}
            {activeGuide.faqs.length > 0 && (
              <div className="space-y-2.5">
                <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: 'var(--color-text-tertiary)' }}>
                  <HelpCircle className="w-4 h-4" /> Preguntas Frecuentes
                </h3>
                <div className="space-y-2">
                  {activeGuide.faqs.map((faq) => (
                    <div key={faq.q} className="p-3.5 rounded-xl border text-xs space-y-1" style={{ borderColor: 'var(--color-border)' }}>
                      <div className="font-bold" style={{ color: 'var(--color-text-primary)' }}>{faq.q}</div>
                      <div style={{ color: 'var(--color-text-secondary)' }}>{faq.a}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
};

export default HelpCenterPage;
