import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button, Badge, Input } from '../../design-system';
import {
  BookOpen,
  Search,
  Lightbulb,
  CheckCircle2,
  ArrowRight,
  ArrowLeft,
  Printer,
  HelpCircle,
  LayoutDashboard,
  Zap,
  UserCheck,
  CalendarPlus,
  History,
  CreditCard,
  Car,
  BarChart3,
  Shield,
  Settings,
  LayoutGrid,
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

const MODULE_ICONS: Record<string, React.ReactNode> = {
  dashboard: <LayoutDashboard className="w-5 h-5" />,
  garita: <Zap className="w-5 h-5" />,
  recepcion: <UserCheck className="w-5 h-5" />,
  'pre-registro': <CalendarPlus className="w-5 h-5" />,
  visitantes: <History className="w-5 h-5" />,
  carnets: <CreditCard className="w-5 h-5" />,
  estacionamiento: <Car className="w-5 h-5" />,
  novedades: <BookOpen className="w-5 h-5" />,
  reportes: <BarChart3 className="w-5 h-5" />,
  auditoria: <Shield className="w-5 h-5" />,
  admin: <Settings className="w-5 h-5" />,
};

export const HelpCenterPage: React.FC = () => {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<'Todas' | HelpCategory>('Todas');
  const [activeWindowId, setActiveWindowId] = useState<string | null>(null);
  const [activeStepIdx, setActiveStepIdx] = useState(0);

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

  const activeIndex = activeWindowId
    ? MODULE_HELP_GUIDES.findIndex((g) => g.id === activeWindowId)
    : -1;
  const activeGuide: ModuleHelpGuide | null =
    activeIndex >= 0 ? MODULE_HELP_GUIDES[activeIndex] : null;

  const openWindow = (id: string) => {
    setActiveWindowId(id);
    setActiveStepIdx(0);
  };

  const goAdjacentWindow = (delta: -1 | 1) => {
    if (activeIndex < 0) return;
    const nextIdx = (activeIndex + delta + MODULE_HELP_GUIDES.length) % MODULE_HELP_GUIDES.length;
    openWindow(MODULE_HELP_GUIDES[nextIdx].id);
  };

  return (
    <div className="space-y-5">
      {/* Cabecera */}
      <Card className="p-5 space-y-4" style={{ borderColor: 'var(--color-border)' }}>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div
              className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0 shadow-sm"
              style={{
                backgroundColor: 'var(--color-primary)',
                color: 'var(--color-text-on-primary)',
              }}
            >
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold tracking-tight" style={{ color: 'var(--color-text-primary)' }}>
                Centro de Ayuda — Ventana por Ventana
              </h1>
              <p className="text-xs mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                Seleccione cualquier ventana del sistema para ver su tutorial interactivo paso a paso.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {activeGuide && (
              <Button
                variant="secondary"
                size="sm"
                leftIcon={<LayoutGrid className="w-4 h-4" />}
                onClick={() => setActiveWindowId(null)}
                className="whitespace-nowrap border"
              >
                Todas las ventanas
              </Button>
            )}
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Printer className="w-4 h-4" />}
              onClick={() => window.print()}
              className="whitespace-nowrap border"
            >
              Imprimir
            </Button>
          </div>
        </div>

        {!activeGuide && (
          <div
            className="flex flex-col md:flex-row md:items-center gap-3 pt-3 border-t"
            style={{ borderColor: 'var(--color-border)' }}
          >
            <div className="flex-1">
              <Input
                placeholder="Buscar ventana, módulo, cédula, offline, PDF, croquis..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                leftIcon={<Search className="w-4 h-4" />}
                uppercase={false}
              />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {CATEGORIES.map((cat) => {
                const active = category === cat;
                return (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setCategory(cat)}
                    className="px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all whitespace-nowrap"
                    style={
                      active
                        ? {
                            backgroundColor: 'var(--color-primary)',
                            color: 'var(--color-text-on-primary)',
                            borderColor: 'var(--color-primary)',
                          }
                        : {
                            backgroundColor: 'var(--color-surface)',
                            color: 'var(--color-text-secondary)',
                            borderColor: 'var(--color-border)',
                          }
                    }
                  >
                    {cat}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </Card>

      {/* MODO 1: Galería limpia de ventanas */}
      {!activeGuide ? (
        filtered.length === 0 ? (
          <Card
            className="p-10 text-center text-xs"
            style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-tertiary)' }}
          >
            No se encontraron ventanas para &quot;{query}&quot;.
          </Card>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {filtered.map((g, idx) => (
              <button
                key={g.id}
                type="button"
                onClick={() => openWindow(g.id)}
                className="p-5 rounded-2xl border text-left transition-all hover:shadow-md flex flex-col justify-between gap-4 group"
                style={{
                  backgroundColor: 'var(--color-surface-card)',
                  borderColor: 'var(--color-border)',
                }}
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div
                      className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
                      style={{
                        backgroundColor: 'var(--color-surface)',
                        color: 'var(--color-primary)',
                      }}
                    >
                      {MODULE_ICONS[g.id] || <BookOpen className="w-5 h-5" />}
                    </div>
                    <span
                      className="text-[11px] font-mono px-2 py-0.5 rounded-md border"
                      style={{
                        borderColor: 'var(--color-border)',
                        color: 'var(--color-text-tertiary)',
                        backgroundColor: 'var(--color-surface)',
                      }}
                    >
                      {g.route}
                    </span>
                  </div>

                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider mb-0.5" style={{ color: 'var(--color-primary)' }}>
                      Ventana {idx + 1} · {g.category}
                    </div>
                    <h3 className="text-base font-extrabold group-hover:underline" style={{ color: 'var(--color-text-primary)' }}>
                      {g.title}
                    </h3>
                    <p className="text-xs mt-1 line-clamp-2 leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                      {g.subtitle}
                    </p>
                  </div>
                </div>

                <div
                  className="pt-3 border-t flex items-center justify-between text-xs font-semibold"
                  style={{ borderColor: 'var(--color-border)' }}
                >
                  <span style={{ color: 'var(--color-text-tertiary)' }}>
                    {g.steps.length} pasos · {g.tips.length} tips
                  </span>
                  <span className="inline-flex items-center gap-1" style={{ color: 'var(--color-primary)' }}>
                    Ver guía <ArrowRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5" />
                  </span>
                </div>
              </button>
            ))}
          </div>
        )
      ) : (
        /* MODO 2: Vista individual Ventana por Ventana */
        <div className="space-y-4">
          {/* Barra tipo navegador de ventana */}
          <Card className="overflow-hidden p-0" style={{ borderColor: 'var(--color-border)' }}>
            <div
              className="px-5 py-3 border-b flex flex-wrap items-center justify-between gap-3"
              style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
            >
              <div className="flex items-center gap-3 min-w-0">
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className="w-2.5 h-2.5 rounded-full bg-red-400" />
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-400" />
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />
                </div>
                <span
                  className="text-xs font-mono px-2.5 py-1 rounded-lg border truncate"
                  style={{
                    backgroundColor: 'var(--color-surface-card)',
                    borderColor: 'var(--color-border)',
                    color: 'var(--color-text-secondary)',
                  }}
                >
                  {activeGuide.route}
                </span>
                <Badge variant="info" size="sm">
                  Ventana {activeIndex + 1} de {MODULE_HELP_GUIDES.length}
                </Badge>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <Button
                  variant="secondary"
                  size="sm"
                  leftIcon={<ArrowLeft className="w-3.5 h-3.5" />}
                  onClick={() => goAdjacentWindow(-1)}
                  className="whitespace-nowrap border"
                >
                  Anterior
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
                  onClick={() => goAdjacentWindow(1)}
                  className="whitespace-nowrap border"
                >
                  Siguiente
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
                  onClick={() => navigate(activeGuide.route)}
                  className="whitespace-nowrap"
                >
                  Ir a la ventana
                </Button>
              </div>
            </div>

            <div className="p-6 space-y-6">
              {/* Descripción de la ventana */}
              <div className="flex items-start gap-4">
                <div
                  className="w-12 h-12 rounded-2xl flex items-center justify-center shrink-0"
                  style={{
                    backgroundColor: 'var(--color-surface)',
                    color: 'var(--color-primary)',
                  }}
                >
                  {MODULE_ICONS[activeGuide.id] || <BookOpen className="w-6 h-6" />}
                </div>
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h2 className="text-2xl font-extrabold tracking-tight" style={{ color: 'var(--color-text-primary)' }}>
                      {activeGuide.title}
                    </h2>
                    <span
                      className="text-[11px] font-medium px-2.5 py-0.5 rounded-full border"
                      style={{
                        borderColor: 'var(--color-border)',
                        color: 'var(--color-text-secondary)',
                        backgroundColor: 'var(--color-surface)',
                      }}
                    >
                      Roles: {activeGuide.roles.join(', ')}
                    </span>
                  </div>
                  <p className="text-sm leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                    {activeGuide.summary}
                  </p>
                </div>
              </div>

              {/* Recorrido interactivo paso a paso */}
              <div
                className="p-5 rounded-2xl border space-y-4"
                style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                    Cómo usar esta ventana · Paso {activeStepIdx + 1} de {activeGuide.steps.length}
                  </span>
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {activeGuide.steps.map((s, idx) => (
                      <button
                        key={s.title}
                        type="button"
                        onClick={() => setActiveStepIdx(idx)}
                        className="w-7 h-7 rounded-full text-xs font-bold transition-all border"
                        style={
                          idx === activeStepIdx
                            ? {
                                backgroundColor: 'var(--color-primary)',
                                color: 'var(--color-text-on-primary)',
                                borderColor: 'var(--color-primary)',
                              }
                            : {
                                backgroundColor: 'var(--color-surface-card)',
                                color: 'var(--color-text-secondary)',
                                borderColor: 'var(--color-border)',
                              }
                        }
                        title={s.title}
                      >
                        {idx + 1}
                      </button>
                    ))}
                  </div>
                </div>

                {activeGuide.steps[activeStepIdx] && (
                  <div
                    className="p-4 rounded-xl border space-y-2"
                    style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
                  >
                    <div className="text-base font-extrabold" style={{ color: 'var(--color-primary)' }}>
                      {activeStepIdx + 1}. {activeGuide.steps[activeStepIdx].title}
                    </div>
                    <p className="text-sm leading-relaxed" style={{ color: 'var(--color-text-primary)' }}>
                      {activeGuide.steps[activeStepIdx].detail}
                    </p>
                  </div>
                )}

                <div className="flex items-center justify-between pt-1">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={activeStepIdx === 0}
                    onClick={() => setActiveStepIdx((i) => Math.max(0, i - 1))}
                    leftIcon={<ArrowLeft className="w-3.5 h-3.5" />}
                  >
                    Paso anterior
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={activeStepIdx >= activeGuide.steps.length - 1}
                    onClick={() => setActiveStepIdx((i) => Math.min(activeGuide.steps.length - 1, i + 1))}
                    rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
                  >
                    Siguiente paso
                  </Button>
                </div>
              </div>

              {/* Tips y Preguntas Frecuentes en dos columnas */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {activeGuide.tips.length > 0 && (
                  <div
                    className="p-4 rounded-2xl border space-y-2.5"
                    style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
                  >
                    <div className="text-xs font-bold flex items-center gap-1.5" style={{ color: 'var(--color-primary)' }}>
                      <Lightbulb className="w-4 h-4" /> Consejos y Atajos Operativos
                    </div>
                    <ul className="space-y-2">
                      {activeGuide.tips.map((tip) => (
                        <li key={tip} className="text-xs flex items-start gap-2" style={{ color: 'var(--color-text-secondary)' }}>
                          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                          <span>{tip}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {activeGuide.faqs.length > 0 && (
                  <div
                    className="p-4 rounded-2xl border space-y-2.5"
                    style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
                  >
                    <div className="text-xs font-bold flex items-center gap-1.5" style={{ color: 'var(--color-primary)' }}>
                      <HelpCircle className="w-4 h-4" /> Preguntas Frecuentes
                    </div>
                    <div className="space-y-2">
                      {activeGuide.faqs.map((faq) => (
                        <div key={faq.q} className="text-xs space-y-0.5">
                          <div className="font-bold" style={{ color: 'var(--color-text-primary)' }}>{faq.q}</div>
                          <div style={{ color: 'var(--color-text-secondary)' }}>{faq.a}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};

export default HelpCenterPage;
