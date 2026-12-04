import React, { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';

export interface OrgDiagramChildNode {
  id: string;
  title: string;
  subtitle?: string;
  meta?: string;
  badge?: string;
  onClick?: () => void;
}

export interface OrgDiagramColumnNode {
  id: string;
  title: string;
  subtitle?: string;
  meta?: string;
  badge?: string;
  children: OrgDiagramChildNode[];
  onClick?: () => void;
}

export interface OrgDiagramRootNode {
  id: string;
  title: string;
  subtitle?: string;
  meta?: string;
  initials?: string;
}

interface OrgChartDiagramProps {
  root: OrgDiagramRootNode;
  columns: OrgDiagramColumnNode[];
}

export const OrgChartDiagram: React.FC<OrgChartDiagramProps> = ({ root, columns }) => {
  const [collapsedCols, setCollapsedCols] = useState<Record<string, boolean>>({});

  const toggleCol = (id: string) => {
    setCollapsedCols((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div
      className="rounded-2xl border p-6 overflow-x-auto"
      style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
    >
      <div className="min-w-max flex flex-col items-center">
        {/* Nivel 0: Nodo Raíz (Morado) */}
        <div className="w-64 rounded-xl border-2 border-purple-500/70 overflow-hidden shadow-sm">
          <div className="bg-purple-500/20 px-4 py-2.5 text-center border-b border-purple-500/30">
            {root.initials && (
              <div className="w-9 h-9 rounded-full bg-purple-600 text-white text-xs font-bold flex items-center justify-center mx-auto mb-1.5 shadow">
                {root.initials}
              </div>
            )}
            <p className="text-sm font-bold text-purple-400 leading-tight">{root.title}</p>
          </div>
          <div className="px-3 py-2.5 text-center" style={{ backgroundColor: 'var(--color-surface)' }}>
            {root.subtitle && (
              <p className="text-xs font-medium" style={{ color: 'var(--color-text-primary)' }}>
                {root.subtitle}
              </p>
            )}
            {root.meta && (
              <p className="text-[11px] mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                {root.meta}
              </p>
            )}
          </div>
        </div>

        {columns.length > 0 && (
          <>
            {/* Tallo vertical desde la raíz */}
            <div className="w-0.5 h-6 bg-slate-400/60" />

            {/* Nivel 1: Columnas con conector horizontal superior */}
            <div className="flex items-start justify-center gap-6 relative">
              {columns.map((col, idx) => {
                const isCollapsed = !!collapsedCols[col.id];
                const isFirst = idx === 0;
                const isLast = idx === columns.length - 1;
                const isOnly = columns.length === 1;

                return (
                  <div key={col.id} className="flex flex-col items-center relative">
                    {/* Línea horizontal superior del bus */}
                    {!isOnly && (
                      <div
                        className="h-0.5 bg-slate-400/60 absolute top-0"
                        style={{
                          left: isFirst ? '50%' : '-12px',
                          right: isLast ? '50%' : '-12px',
                        }}
                      />
                    )}
                    {/* Bajada vertical a la caja Nivel 1 */}
                    <div className="w-0.5 h-6 bg-slate-400/60" />

                    {/* Caja Nivel 1 (Azul) */}
                    <div
                      onClick={col.onClick}
                      className={`w-56 rounded-xl border-2 border-blue-500/70 overflow-hidden shadow-sm relative ${
                        col.onClick ? 'cursor-pointer hover:border-blue-400' : ''
                      }`}
                    >
                      <div className="bg-blue-500/20 px-3 py-2.5 text-center border-b border-blue-500/30">
                        {col.badge && (
                          <span className="inline-block text-[10px] font-mono px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 mb-1">
                            {col.badge}
                          </span>
                        )}
                        <p className="text-xs font-bold text-blue-400 leading-snug">{col.title}</p>
                      </div>
                      <div className="px-3 py-2 text-center" style={{ backgroundColor: 'var(--color-surface)' }}>
                        {col.subtitle && (
                          <p className="text-xs font-medium leading-snug" style={{ color: 'var(--color-text-primary)' }}>
                            {col.subtitle}
                          </p>
                        )}
                        {col.meta && (
                          <p className="text-[11px] mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                            {col.meta}
                          </p>
                        )}
                      </div>

                      {col.children.length > 0 && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            toggleCol(col.id);
                          }}
                          className="w-full py-1 flex items-center justify-center border-t text-[11px] hover:opacity-80"
                          style={{
                            borderColor: 'var(--color-border)',
                            backgroundColor: 'var(--color-surface-card)',
                            color: 'var(--color-text-secondary)',
                          }}
                          title={isCollapsed ? 'Mostrar unidades' : 'Ocultar unidades'}
                        >
                          {isCollapsed ? (
                            <ChevronDown className="w-3.5 h-3.5" />
                          ) : (
                            <ChevronUp className="w-3.5 h-3.5" />
                          )}
                        </button>
                      )}
                    </div>

                    {/* Nivel 2: Cajas apiladas con línea troncal izquierda y conectores horizontales */}
                    {col.children.length > 0 && !isCollapsed && (
                      <div className="mt-0 flex flex-col items-start self-start ml-7 pt-4 relative">
                        {col.children.map((child, cIdx) => {
                          const isLastChild = cIdx === col.children.length - 1;
                          return (
                            <div key={child.id} className="relative pl-6 pb-3 last:pb-0">
                              {/* Troncal vertical izquierda */}
                              <div
                                className="w-0.5 bg-slate-400/60 absolute left-0 top-0"
                                style={{ height: isLastChild ? '28px' : '100%' }}
                              />
                              {/* Conector horizontal hacia la caja Nivel 2 */}
                              <div className="w-6 h-0.5 bg-slate-400/60 absolute left-0 top-7" />

                              {/* Caja Nivel 2 (Ámbar) */}
                              <div
                                onClick={child.onClick}
                                className={`w-48 rounded-xl border-2 border-amber-500/70 overflow-hidden shadow-sm ${
                                  child.onClick ? 'cursor-pointer hover:border-amber-400' : ''
                                }`}
                              >
                                <div className="bg-amber-500/20 px-3 py-1.5 text-center border-b border-amber-500/30">
                                  <p className="text-xs font-bold text-amber-400 leading-snug">
                                    {child.title}
                                  </p>
                                </div>
                                <div className="px-2.5 py-2 text-center" style={{ backgroundColor: 'var(--color-surface)' }}>
                                  {child.subtitle && (
                                    <p className="text-[11px] font-medium leading-snug" style={{ color: 'var(--color-text-primary)' }}>
                                      {child.subtitle}
                                    </p>
                                  )}
                                  {child.meta && (
                                    <p className="text-[10px] mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                                      {child.meta}
                                    </p>
                                  )}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </>
        )}
      </div>
    </div>
  );
};
