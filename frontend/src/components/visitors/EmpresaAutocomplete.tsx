import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Building2, Check, Plus } from 'lucide-react';
import { Input, Button } from '../../design-system';
import { createEmpresa, listEmpresas, type EmpresaItem } from '../../api/visitors';

interface EmpresaOption {
  id: string;
  nombre: string;
  rif?: string;
}

interface EmpresaAutocompleteProps {
  sedeId?: string;
  empresas: EmpresaOption[];
  empresaId: string;
  empresaNombre: string;
  onSelect: (id: string, nombre: string) => void;
  onCreated?: (created: EmpresaItem) => void;
  allowOfflineFallback?: boolean;
}

export const EmpresaAutocomplete: React.FC<EmpresaAutocompleteProps> = ({
  sedeId,
  empresas,
  empresaId,
  empresaNombre,
  onSelect,
  onCreated,
  allowOfflineFallback = false,
}) => {
  const [query, setQuery] = useState(empresaNombre || '');
  const [open, setOpen] = useState(false);
  const [showRif, setShowRif] = useState(false);
  const [rif, setRif] = useState('');
  const [creating, setCreating] = useState(false);
  const [remoteList, setRemoteList] = useState<EmpresaOption[]>(empresas);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setRemoteList(empresas);
  }, [empresas]);

  useEffect(() => {
    setQuery(empresaNombre || '');
  }, [empresaNombre]);

  useEffect(() => {
    const onOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onOutside);
    return () => document.removeEventListener('mousedown', onOutside);
  }, []);

  // Búsqueda en servidor con debounce si está online y hay texto
  useEffect(() => {
    const q = query.trim();
    if (!sedeId || !navigator.onLine || q.length < 2) return;
    const t = setTimeout(() => {
      listEmpresas(sedeId, q)
        .then((res) => {
          if (Array.isArray(res) && res.length > 0) {
            setRemoteList((prev) => {
              const map = new Map<string, EmpresaOption>();
              for (const item of prev) map.set(item.id, item);
              for (const item of res) map.set(item.id, item);
              return Array.from(map.values());
            });
          }
        })
        .catch(() => {});
    }, 300);
    return () => clearTimeout(t);
  }, [query, sedeId]);

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return remoteList.slice(0, 12);
    return remoteList
      .filter(
        (e) =>
          e.nombre.toLowerCase().includes(q) ||
          (e.rif || '').toLowerCase().includes(q)
      )
      .slice(0, 12);
  }, [remoteList, query]);

  const exactMatch = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return null;
    return remoteList.find((e) => e.nombre.trim().toLowerCase() === q) || null;
  }, [remoteList, query]);

  const handleRegisterNew = async () => {
    const cleanName = query.trim();
    if (!cleanName) return;
    if (!sedeId || !navigator.onLine) {
      if (allowOfflineFallback) {
        onSelect('', cleanName);
        setOpen(false);
        setShowRif(false);
      }
      return;
    }

    setCreating(true);
    try {
      const created = await createEmpresa(sedeId, { nombre: cleanName, rif: rif.trim() });
      setRemoteList((prev) => [created, ...prev]);
      onCreated?.(created);
      onSelect(created.id, created.nombre);
      setQuery(created.nombre);
      setRif('');
      setShowRif(false);
      setOpen(false);
    } catch (err: any) {
      const dup = err?.response?.data?.data;
      if (err?.response?.status === 409 && dup) {
        onSelect(dup.id, dup.nombre);
        setQuery(dup.nombre);
        setShowRif(false);
        setOpen(false);
      } else if (allowOfflineFallback) {
        onSelect('', cleanName);
        setOpen(false);
      }
    } finally {
      setCreating(false);
    }
  };

  return (
    <div ref={containerRef} className="relative space-y-2">
      <Input
        label="Empresa que Representa"
        placeholder="Escriba el nombre o RIF de la empresa para buscar..."
        value={query}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          const val = e.target.value;
          setQuery(val);
          setOpen(true);
          onSelect('', val);
        }}
        leftIcon={<Building2 className="w-4 h-4 text-slate-400" />}
      />

      {empresaId && (
        <div className="flex items-center gap-1.5 text-[11px] font-semibold text-emerald-700">
          <Check className="w-3.5 h-3.5" /> Empresa seleccionada del catálogo
        </div>
      )}

      {open && (
        <div className="absolute z-40 left-0 right-0 mt-1 rounded-xl border border-slate-200 bg-white shadow-lg max-h-60 overflow-y-auto">
          {matches.map((em) => (
            <button
              key={em.id}
              type="button"
              onMouseDown={(e) => {
                e.preventDefault();
                setQuery(em.nombre);
                onSelect(em.id, em.nombre);
                setOpen(false);
                setShowRif(false);
              }}
              className={`w-full px-3 py-2 text-left text-xs flex items-center justify-between hover:bg-blue-50 transition-colors ${
                empresaId === em.id ? 'bg-blue-50 font-bold text-blue-700' : 'text-slate-700'
              }`}
            >
              <span className="truncate">{em.nombre}</span>
              {em.rif && <span className="text-[11px] font-mono text-slate-400 ml-2 shrink-0">{em.rif}</span>}
            </button>
          ))}

          {query.trim().length >= 2 && !exactMatch && (
            <div className="p-2.5 border-t border-slate-100 bg-slate-50 space-y-2">
              {!showRif ? (
                <button
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    setShowRif(true);
                  }}
                  className="w-full flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white hover:bg-blue-700"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Registrar &quot;{query.trim()}&quot; como nueva empresa
                </button>
              ) : (
                <div className="space-y-2">
                  <Input
                    label="RIF / NIT (Opcional)"
                    placeholder="Ej: J-12345678-9"
                    value={rif}
                    onChange={(e) => setRif(e.target.value)}
                  />
                  <div className="flex justify-end gap-2">
                    <Button type="button" size="sm" variant="secondary" onClick={() => setShowRif(false)}>
                      Cancelar
                    </Button>
                    <Button type="button" size="sm" variant="primary" isLoading={creating} onClick={handleRegisterNew}>
                      Guardar y Seleccionar
                    </Button>
                  </div>
                </div>
              )}
            </div>
          )}

          {matches.length === 0 && query.trim().length < 2 && (
            <div className="p-3 text-center text-xs text-slate-400">
              Escriba al menos 2 letras para buscar o registrar una empresa.
            </div>
          )}
        </div>
      )}
    </div>
  );
};
