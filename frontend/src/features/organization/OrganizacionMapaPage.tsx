import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {
  Building2,
  ChevronDown,
  ChevronRight,
  Crosshair,
  GitFork,
  Layers,
  MapPin,
  Map as MapIcon,
  Network,
  Printer,
  RotateCcw,
  Search,
  Users,
} from 'lucide-react';
import {
  getEstructuraOrganizacional,
  updateSedeCoordenadas,
  type EstructuraOrganizacionalResponse,
  type EstructuraPersonal,
  type EstructuraSede,
} from '../../api/estructura';
import {
  OrgChartDiagram,
  type OrgDiagramColumnNode,
  type OrgDiagramRootNode,
} from './OrgChartDiagram';
import { resolveSedeLatLon } from '../../data/venezuelaMap';
import { useAuthStore } from '../../stores/authStore';

interface PersonTreeNode extends EstructuraPersonal {
  children: PersonTreeNode[];
}

function buildPersonTree(people: EstructuraPersonal[]): PersonTreeNode[] {
  const byId = new Map<string, PersonTreeNode>();
  for (const p of people) {
    byId.set(p.id, { ...p, children: [] });
  }
  const roots: PersonTreeNode[] = [];
  for (const node of byId.values()) {
    if (node.jefe_inmediato_id && byId.has(node.jefe_inmediato_id) && node.jefe_inmediato_id !== node.id) {
      byId.get(node.jefe_inmediato_id)!.children.push(node);
    } else {
      roots.push(node);
    }
  }
  return roots;
}

export const OrganizacionMapaPage: React.FC = () => {
  const { user } = useAuthStore();
  const isSuperAdmin = user?.rol_global === 'super_admin';

  const [activeTab, setActiveTab] = useState<'organigrama' | 'mapa'>('organigrama');
  const [orgMode, setOrgMode] = useState<'territorial' | 'unidades' | 'jerarquia'>('territorial');
  const [data, setData] = useState<EstructuraOrganizacionalResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedSedeId, setSelectedSedeId] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [collapsedNodes, setCollapsedNodes] = useState<Record<string, boolean>>({});

  // Mapa interactivo Leaflet
  const [focusedSedeId, setFocusedSedeId] = useState<string | null>(null);
  const [pinningSedeId, setPinningSedeId] = useState<string | null>(null);
  const [savingCoords, setSavingCoords] = useState(false);
  const [tipoFilter, setTipoFilter] = useState<'ALL' | 'PRINCIPAL' | 'SUCURSAL'>('ALL');
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const leafletMapRef = useRef<L.Map | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);
  const pinningSedeRef = useRef<string | null>(null);
  pinningSedeRef.current = pinningSedeId;

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getEstructuraOrganizacional();
      setData(res);
      if (res.sedes.length > 0 && !focusedSedeId) {
        setFocusedSedeId(res.sedes[0].id);
      }
    } catch {
      setError('No se pudo cargar la estructura organizacional.');
    } finally {
      setLoading(false);
    }
  }, [focusedSedeId]);

  useEffect(() => {
    void fetchData();
  }, [fetchData]);

  const toggleNode = (id: string) => {
    setCollapsedNodes((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const sedes = data?.sedes ?? [];
  const personal = data?.personal ?? [];

  const filteredSedes = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return sedes.filter((s) => {
      if (selectedSedeId !== 'ALL' && s.id !== selectedSedeId) return false;
      if (tipoFilter !== 'ALL' && s.tipo_sede !== tipoFilter) return false;
      if (!q) return true;
      return (
        s.nombre.toLowerCase().includes(q) ||
        s.codigo.toLowerCase().includes(q) ||
        s.estado.toLowerCase().includes(q) ||
        s.ciudad.toLowerCase().includes(q) ||
        s.unidades.some((u) => u.nombre_local.toLowerCase().includes(q)) ||
        s.departamentos.some((d) => d.nombre.toLowerCase().includes(q))
      );
    });
  }, [sedes, selectedSedeId, tipoFilter, searchQuery]);

  const filteredPersonal = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return personal.filter((p) => {
      if (selectedSedeId !== 'ALL' && !p.sede_ids.includes(selectedSedeId)) return false;
      if (!q) return true;
      return (
        p.nombre_completo.toLowerCase().includes(q) ||
        p.username.toLowerCase().includes(q) ||
        (p.cargo || '').toLowerCase().includes(q) ||
        (p.departamento_nombre || '').toLowerCase().includes(q)
      );
    });
  }, [personal, selectedSedeId, searchQuery]);

  const personTree = useMemo(() => buildPersonTree(filteredPersonal), [filteredPersonal]);

  const sedesByPrincipal = useMemo(() => {
    const principals = filteredSedes.filter((s) => s.tipo_sede === 'PRINCIPAL' || !s.sede_principal);
    const branchesByParent = new Map<string, EstructuraSede[]>();
    const orphanBranches: EstructuraSede[] = [];
    const principalIds = new Set(principals.map((p) => p.id));

    for (const s of filteredSedes) {
      if (s.tipo_sede === 'SUCURSAL' && s.sede_principal) {
        if (principalIds.has(s.sede_principal)) {
          const list = branchesByParent.get(s.sede_principal) || [];
          list.push(s);
          branchesByParent.set(s.sede_principal, list);
        } else {
          orphanBranches.push(s);
        }
      }
    }
    return { principals, branchesByParent, orphanBranches };
  }, [filteredSedes]);

  const territorialDiagram = useMemo((): {
    root: OrgDiagramRootNode;
    columns: OrgDiagramColumnNode[];
  } => {
    const root: OrgDiagramRootNode = {
      id: data?.organizacion?.id || 'org-root',
      title: data?.organizacion?.nombre || 'Organización Matriz',
      subtitle: 'Sede Corporativa / Matriz',
      meta: `${filteredSedes.length} sede(s) · ${personal.length} usuarios`,
      initials: (data?.organizacion?.nombre || 'SC').slice(0, 2).toUpperCase(),
    };

    const columns: OrgDiagramColumnNode[] = sedesByPrincipal.principals.map((principal) => {
      const branches = sedesByPrincipal.branchesByParent.get(principal.id) || [];
      const childNodes = [
        ...branches.map((b) => ({
          id: b.id,
          title: b.nombre,
          subtitle: `Sucursal · ${b.ciudad}, ${b.estado}`,
          meta: `${b.unidades.length} unidades · ${b.personal_count} usuarios`,
          onClick: () => {
            setFocusedSedeId(b.id);
            setActiveTab('mapa');
          },
        })),
        ...principal.unidades.map((u) => ({
          id: u.id,
          title: u.nombre_local,
          subtitle: `${u.area_codigo} · ${u.area_naturaleza}`,
          meta: u.piso_ubicacion || principal.codigo,
        })),
      ];

      return {
        id: principal.id,
        badge: principal.codigo,
        title: principal.nombre,
        subtitle: `${principal.ciudad}, ${principal.estado}`,
        meta: `${principal.personal_count} usuarios · ${principal.visitas_activas_count} en sede`,
        children: childNodes,
        onClick: () => {
          setFocusedSedeId(principal.id);
          setActiveTab('mapa');
        },
      };
    });

    for (const orphan of sedesByPrincipal.orphanBranches) {
      columns.push({
        id: orphan.id,
        badge: orphan.codigo,
        title: orphan.nombre,
        subtitle: `Sucursal · ${orphan.ciudad}, ${orphan.estado}`,
        meta: `${orphan.personal_count} usuarios`,
        children: orphan.unidades.map((u) => ({
          id: u.id,
          title: u.nombre_local,
          subtitle: `${u.area_codigo} · ${u.area_naturaleza}`,
          meta: u.piso_ubicacion || orphan.codigo,
        })),
        onClick: () => {
          setFocusedSedeId(orphan.id);
          setActiveTab('mapa');
        },
      });
    }

    return { root, columns };
  }, [data?.organizacion, filteredSedes.length, personal.length, sedesByPrincipal]);

  const unidadesDiagram = useMemo((): {
    root: OrgDiagramRootNode;
    columns: OrgDiagramColumnNode[];
  } => {
    const vpGroups: Array<{
      id: string;
      title: string;
      subtitle: string;
      keywords: RegExp;
    }> = [
      {
        id: 'vp-admin',
        title: 'Vicepresidencia de Gestión Administrativa',
        subtitle: 'Gestión Interna, RRHH y Tecnología',
        keywords: /pres|rrhh|recurso|human|finan|admin|tec|tic|inform|jurid|legal|planif/i,
      },
      {
        id: 'vp-comercial',
        title: 'Vicepresidencia de Gestión Comercial',
        subtitle: 'Operación Comercial y Catastro',
        keywords: /comerc|catastro|atenci|ciudadan|factur|recaud|cliente|venta/i,
      },
      {
        id: 'vp-proyectos',
        title: 'Vicepresidencia de Proyectos Estratégicos',
        subtitle: 'Ingeniería, Obras y Proyectos',
        keywords: /proyect|estrateg|ingenier|obra|estudio|desarroll/i,
      },
      {
        id: 'vp-hidrica',
        title: 'Vicepresidencia de Gestión Hídrica',
        subtitle: 'Operaciones Hídricas e Infraestructura',
        keywords: /hidr|operac|mant|infraest|planta|agua|acueduct|producc/i,
      },
    ];

    // Extraer unidades funcionales reales (SedeUnidad + Departamentos sin duplicar)
    const buckets = new Map<string, OrgDiagramColumnNode['children']>(
      vpGroups.map((g) => [g.id, []])
    );
    const seenKeys = new Set<string>();

    for (const s of filteredSedes) {
      for (const u of s.unidades) {
        const text = `${u.area_codigo} ${u.area_nombre} ${u.nombre_local}`;
        const matchedVp = vpGroups.find((g) => g.keywords.test(text)) || vpGroups[0];
        const key = `${matchedVp.id}|${u.area_codigo}|${u.nombre_local}|${s.codigo}`;
        if (seenKeys.has(key)) continue;
        seenKeys.add(key);
        buckets.get(matchedVp.id)!.push({
          id: `${u.id}-${s.id}`,
          title: u.nombre_local,
          subtitle: `${u.area_nombre} (${u.area_naturaleza})`,
          meta: `${s.codigo} · ${s.estado}${u.piso_ubicacion ? ` · ${u.piso_ubicacion}` : ''}`,
          onClick: () => {
            setFocusedSedeId(s.id);
            setActiveTab('mapa');
          },
        });
      }

      for (const d of s.departamentos) {
        const text = `${d.codigo} ${d.nombre}`;
        const matchedVp = vpGroups.find((g) => g.keywords.test(text)) || vpGroups[0];
        const dup = buckets
          .get(matchedVp.id)!
          .some((item) => item.title.toLowerCase() === d.nombre.toLowerCase() && item.meta?.includes(s.codigo));
        if (dup) continue;
        buckets.get(matchedVp.id)!.push({
          id: `dept-${d.id}`,
          title: d.nombre,
          subtitle: `Departamento (${d.codigo})`,
          meta: `${s.codigo} · ${s.ciudad}`,
          onClick: () => {
            setFocusedSedeId(s.id);
            setActiveTab('mapa');
          },
        });
      }
    }

    const root: OrgDiagramRootNode = {
      id: 'presidencia-root',
      title: 'Presidencia y Dirección Ejecutiva',
      subtitle: data?.organizacion?.nombre || 'Organización Matriz',
      meta: `${vpGroups.length} Vicepresidencias · ${filteredSedes.length} sede(s)`,
      initials: 'PE',
    };

    const columns: OrgDiagramColumnNode[] = vpGroups.map((g) => {
      const items = buckets.get(g.id) || [];
      return {
        id: g.id,
        title: g.title,
        subtitle: g.subtitle,
        meta: `${items.length} unidad(es) activa(s)`,
        children: items,
      };
    });

    return { root, columns };
  }, [data?.organizacion?.nombre, filteredSedes]);

  const jerarquiaDiagram = useMemo((): {
    root: OrgDiagramRootNode;
    columns: OrgDiagramColumnNode[];
  } | null => {
    if (personTree.length === 0) return null;
    const top = personTree[0];
    const hasTopChildren = top.children.length > 0;

    if (personTree.length === 1 && hasTopChildren) {
      return {
        root: {
          id: top.id,
          title: top.nombre_completo,
          subtitle: top.cargo || top.rol_principal,
          meta: top.departamento_nombre || 'Dirección General',
          initials: top.nombre_completo.slice(0, 2).toUpperCase(),
        },
        columns: top.children.map((mgr) => ({
          id: mgr.id,
          title: mgr.nombre_completo,
          subtitle: mgr.cargo || mgr.rol_principal,
          meta: mgr.departamento_nombre || `${mgr.children.length} a cargo`,
          children: mgr.children.map((sub) => ({
            id: sub.id,
            title: sub.nombre_completo,
            subtitle: sub.cargo || sub.rol_principal,
            meta: sub.departamento_nombre || 'Equipo',
          })),
        })),
      };
    }

    return {
      root: {
        id: 'org-hierarchy-root',
        title: data?.organizacion?.nombre || 'Dirección General',
        subtitle: 'Estructura de Mando',
        meta: `${filteredPersonal.length} integrante(s)`,
        initials: (data?.organizacion?.nombre || 'SC').slice(0, 2).toUpperCase(),
      },
      columns: personTree.map((node) => ({
        id: node.id,
        title: node.nombre_completo,
        subtitle: node.cargo || node.rol_principal,
        meta: node.departamento_nombre || `${node.children.length} subordinado(s)`,
        children: node.children.map((sub) => ({
          id: sub.id,
          title: sub.nombre_completo,
          subtitle: sub.cargo || sub.rol_principal,
          meta: sub.departamento_nombre || 'Subordinado',
        })),
      })),
    };
  }, [data?.organizacion?.nombre, filteredPersonal.length, personTree]);

  const mapPins = useMemo(() => {
    const cityCounts = new Map<string, number>();
    return filteredSedes.map((s) => {
      const key = `${(s.estado || '').toLowerCase()}|${(s.ciudad || '').toLowerCase()}`;
      const idx = cityCounts.get(key) || 0;
      cityCounts.set(key, idx + 1);
      const pt = resolveSedeLatLon(s, idx);
      return { sede: s, ...pt };
    });
  }, [filteredSedes]);

  const pinsById = useMemo(() => {
    const m = new Map<string, (typeof mapPins)[number]>();
    for (const p of mapPins) m.set(p.sede.id, p);
    return m;
  }, [mapPins]);

  const focusedSede = useMemo(
    () => sedes.find((s) => s.id === focusedSedeId) || filteredSedes[0] || null,
    [sedes, filteredSedes, focusedSedeId]
  );

  // Inicializar y limpiar mapa Leaflet cuando se activa la pestaña Mapa
  useEffect(() => {
    if (activeTab !== 'mapa' || !mapContainerRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: [7.6, -66.2],
      zoom: 6,
      minZoom: 5,
      maxZoom: 18,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    const layerGroup = L.layerGroup().addTo(map);
    leafletMapRef.current = map;
    markersLayerRef.current = layerGroup;

    map.on('click', async (ev: L.LeafletMouseEvent) => {
      const targetId = pinningSedeRef.current;
      if (!targetId) return;
      const lat = Number(ev.latlng.lat.toFixed(6));
      const lon = Number(ev.latlng.lng.toFixed(6));
      setSavingCoords(true);
      try {
        await updateSedeCoordenadas(targetId, lat, lon);
        setData((prev) =>
          prev
            ? {
                ...prev,
                sedes: prev.sedes.map((s) =>
                  s.id === targetId ? { ...s, latitud: lat, longitud: lon } : s
                ),
              }
            : prev
        );
        setFocusedSedeId(targetId);
        setPinningSedeId(null);
      } finally {
        setSavingCoords(false);
      }
    });

    return () => {
      map.remove();
      leafletMapRef.current = null;
      markersLayerRef.current = null;
    };
  }, [activeTab]);

  // Dibujar marcadores y enlaces de red territorial sobre Leaflet
  useEffect(() => {
    if (activeTab !== 'mapa' || !markersLayerRef.current || !leafletMapRef.current) return;
    const layer = markersLayerRef.current;
    layer.clearLayers();

    for (const { sede, lat, lon } of mapPins) {
      if (!sede.sede_principal) continue;
      const parent = pinsById.get(sede.sede_principal);
      if (!parent) continue;
      L.polyline(
        [
          [parent.lat, parent.lon],
          [lat, lon],
        ],
        {
          color: '#38bdf8',
          weight: 2,
          dashArray: '6 5',
          opacity: 0.7,
        }
      ).addTo(layer);
    }

    for (const { sede, lat, lon, exact } of mapPins) {
      const isPrincipal = sede.tipo_sede === 'PRINCIPAL';
      const isSelected = focusedSede?.id === sede.id;
      const color = isPrincipal ? '#2563eb' : '#10b981';
      const size = isPrincipal ? 18 : 14;

      const icon = L.divIcon({
        className: 'scgv-leaflet-pin',
        html: `<div style="width:${size}px;height:${size}px;border-radius:9999px;background:${color};border:2.5px solid #fff;box-shadow:0 0 0 ${isSelected ? '5px rgba(59,130,246,0.35)' : '2px rgba(15,23,42,0.35)'};${!exact ? 'outline:2px dashed ' + color + ';outline-offset:2px;' : ''}"></div>`,
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
      });

      const marker = L.marker([lat, lon], { icon })
        .bindTooltip(`${sede.codigo} · ${sede.nombre} (${sede.ciudad})`, { direction: 'top' })
        .on('click', () => {
          if (pinningSedeRef.current) return;
          setFocusedSedeId(sede.id);
        });
      marker.addTo(layer);
    }
  }, [activeTab, mapPins, pinsById, focusedSede?.id]);

  const handleResetMapView = () => {
    if (!leafletMapRef.current) return;
    if (mapPins.length > 0) {
      const bounds = L.latLngBounds(mapPins.map((p) => [p.lat, p.lon] as [number, number]));
      leafletMapRef.current.fitBounds(bounds, { padding: [45, 45], maxZoom: 11 });
    } else {
      leafletMapRef.current.setView([7.6, -66.2], 6);
    }
  };

  const renderPersonBranch = (node: PersonTreeNode, depth = 0): React.ReactNode => {
    const isCollapsed = !!collapsedNodes[node.id];
    const hasChildren = node.children.length > 0;
    return (
      <div key={node.id} className={depth > 0 ? 'ml-6 pl-4 border-l border-dashed' : ''} style={{ borderColor: 'var(--color-border)' }}>
        <div
          className="flex items-center justify-between gap-3 p-3 rounded-xl border mb-2 transition-colors"
          style={{
            backgroundColor: 'var(--color-surface-card)',
            borderColor: 'var(--color-border)',
          }}
        >
          <div className="flex items-center gap-2.5 min-w-0">
            {hasChildren ? (
              <button
                type="button"
                onClick={() => toggleNode(node.id)}
                className="p-1 rounded-lg hover:opacity-80"
                style={{ color: 'var(--color-text-secondary)' }}
                title={isCollapsed ? 'Expandir' : 'Colapsar'}
              >
                {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>
            ) : (
              <span className="w-6" />
            )}
            <div
              className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
              style={{ backgroundColor: 'var(--color-primary)' }}
            >
              {(node.nombre_completo || node.username).slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold truncate" style={{ color: 'var(--color-text-primary)' }}>
                {node.nombre_completo}
              </p>
              <p className="text-xs truncate" style={{ color: 'var(--color-text-secondary)' }}>
                {node.cargo || node.rol_principal}
                {node.departamento_nombre ? ` · ${node.departamento_nombre}` : ''}
              </p>
            </div>
          </div>
          {hasChildren && (
            <span
              className="text-[11px] font-medium px-2 py-0.5 rounded-full shrink-0"
              style={{ backgroundColor: 'var(--color-surface)', color: 'var(--color-text-secondary)' }}
            >
              {node.children.length} a cargo
            </span>
          )}
        </div>
        {hasChildren && !isCollapsed && (
          <div className="mt-1">{node.children.map((c) => renderPersonBranch(c, depth + 1))}</div>
        )}
      </div>
    );
  };

  const renderSedeCard = (sede: EstructuraSede, isBranch = false) => {
    const isCollapsed = !!collapsedNodes[sede.id];
    const hasDetails = sede.unidades.length > 0 || sede.departamentos.length > 0;
    return (
      <div
        key={sede.id}
        className={`rounded-2xl border p-4 transition-all ${isBranch ? 'ml-6' : ''}`}
        style={{
          backgroundColor: 'var(--color-surface-card)',
          borderColor: focusedSedeId === sede.id ? 'var(--color-primary)' : 'var(--color-border)',
        }}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            {hasDetails && (
              <button
                type="button"
                onClick={() => toggleNode(sede.id)}
                className="p-1 rounded-lg hover:opacity-80"
                style={{ color: 'var(--color-text-secondary)' }}
              >
                {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>
            )}
            <div
              className="w-9 h-9 rounded-xl flex items-center justify-center text-white shrink-0"
              style={{
                backgroundColor: sede.tipo_sede === 'PRINCIPAL' ? 'var(--color-primary)' : 'var(--color-secondary, #0ea5e9)',
              }}
            >
              <Building2 className="w-4 h-4" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-mono px-2 py-0.5 rounded bg-blue-500/15 text-blue-400 font-semibold">
                  {sede.codigo}
                </span>
                <h3 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
                  {sede.nombre}
                </h3>
                <span
                  className="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded-full border"
                  style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
                >
                  {sede.tipo_sede}
                </span>
              </div>
              <p className="text-xs mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                {sede.ciudad}, {sede.estado} · {sede.personal_count} usuarios · {sede.visitas_activas_count} visitas en sede
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              setFocusedSedeId(sede.id);
              setActiveTab('mapa');
            }}
            className="text-xs px-3 py-1.5 rounded-lg border flex items-center gap-1.5 hover:opacity-85 print:hidden"
            style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
          >
            <MapPin className="w-3.5 h-3.5" /> Ver en Mapa
          </button>
        </div>

        {hasDetails && !isCollapsed && (
          <div className="mt-3 pt-3 border-t grid grid-cols-1 md:grid-cols-2 gap-3" style={{ borderColor: 'var(--color-border)' }}>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider mb-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                Unidades Funcionales ({sede.unidades.length})
              </p>
              <div className="flex flex-wrap gap-1.5">
                {sede.unidades.length === 0 ? (
                  <span className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>Sin unidades asignadas</span>
                ) : (
                  sede.unidades.map((u) => (
                    <span
                      key={u.id}
                      className="text-xs px-2.5 py-1 rounded-lg border"
                      style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
                    >
                      {u.nombre_local}
                      {u.piso_ubicacion ? ` (${u.piso_ubicacion})` : ''}
                    </span>
                  ))
                )}
              </div>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider mb-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                Departamentos ({sede.departamentos.length})
              </p>
              <div className="flex flex-wrap gap-1.5">
                {sede.departamentos.length === 0 ? (
                  <span className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>Sin departamentos</span>
                ) : (
                  sede.departamentos.map((d) => (
                    <span
                      key={d.id}
                      className="text-xs px-2.5 py-1 rounded-lg border"
                      style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
                    >
                      {d.codigo} · {d.nombre}
                    </span>
                  ))
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    );
  };

  if (loading) {
    return (
      <div className="p-6 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
        Cargando estructura organizacional y mapa territorial...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="p-6">
        <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 text-red-400 text-sm">
          {error || 'No se encontraron datos organizacionales.'}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Encabezado y controles */}
      <div
        className="rounded-2xl border p-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2">
            <Network className="w-5 h-5" style={{ color: 'var(--color-primary)' }} />
            <h1 className="text-xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
              {data.organizacion?.nombre || 'Estructura Organizacional'}
            </h1>
            {data.organizacion?.rif && (
              <span className="text-xs font-mono px-2 py-0.5 rounded border" style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}>
                {data.organizacion.rif}
              </span>
            )}
          </div>
          <p className="text-xs mt-1" style={{ color: 'var(--color-text-secondary)' }}>
            {sedes.length} sedes activas · {personal.length} integrantes · Distribución territorial en Venezuela
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <div className="inline-flex rounded-xl p-1 border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
            <button
              type="button"
              onClick={() => setActiveTab('organigrama')}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition"
              style={
                activeTab === 'organigrama'
                  ? { backgroundColor: 'var(--color-primary)', color: '#fff' }
                  : { color: 'var(--color-text-secondary)' }
              }
            >
              <GitFork className="w-3.5 h-3.5" /> Organigrama
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('mapa')}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition"
              style={
                activeTab === 'mapa'
                  ? { backgroundColor: 'var(--color-primary)', color: '#fff' }
                  : { color: 'var(--color-text-secondary)' }
              }
            >
              <MapIcon className="w-3.5 h-3.5" /> Mapa de Venezuela
            </button>
          </div>

          <button
            type="button"
            onClick={() => window.print()}
            className="px-3 py-2 rounded-xl border text-xs font-medium flex items-center gap-1.5 hover:opacity-85"
            style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
          >
            <Printer className="w-3.5 h-3.5" /> Exportar PDF
          </button>
        </div>
      </div>

      {/* Barra de filtros */}
      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--color-text-tertiary)' }} />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Buscar sede, estado, unidad, cargo o persona..."
            className="w-full pl-9 pr-3 py-2 rounded-xl border text-sm outline-none"
            style={{
              backgroundColor: 'var(--color-surface-card)',
              borderColor: 'var(--color-border)',
              color: 'var(--color-text-primary)',
            }}
          />
        </div>

        <select
          value={selectedSedeId}
          onChange={(e) => setSelectedSedeId(e.target.value)}
          className="px-3 py-2 rounded-xl border text-sm"
          style={{
            backgroundColor: 'var(--color-surface-card)',
            borderColor: 'var(--color-border)',
            color: 'var(--color-text-primary)',
          }}
        >
          <option value="ALL">Todas las sedes ({sedes.length})</option>
          {sedes.map((s) => (
            <option key={s.id} value={s.id}>
              {s.codigo} — {s.nombre}
            </option>
          ))}
        </select>

        {activeTab === 'organigrama' ? (
          <div className="inline-flex flex-wrap rounded-xl p-1 border" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
            <button
              type="button"
              onClick={() => setOrgMode('territorial')}
              className="px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5"
              style={
                orgMode === 'territorial'
                  ? { backgroundColor: 'var(--color-primary)', color: '#fff' }
                  : { color: 'var(--color-text-secondary)' }
              }
            >
              <Layers className="w-3.5 h-3.5" /> Sedes y Sucursales
            </button>
            <button
              type="button"
              onClick={() => setOrgMode('unidades')}
              className="px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5"
              style={
                orgMode === 'unidades'
                  ? { backgroundColor: 'var(--color-primary)', color: '#fff' }
                  : { color: 'var(--color-text-secondary)' }
              }
            >
              <Building2 className="w-3.5 h-3.5" /> Unidades Funcionales (VPs)
            </button>
            <button
              type="button"
              onClick={() => setOrgMode('jerarquia')}
              className="px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5"
              style={
                orgMode === 'jerarquia'
                  ? { backgroundColor: 'var(--color-primary)', color: '#fff' }
                  : { color: 'var(--color-text-secondary)' }
              }
            >
              <Users className="w-3.5 h-3.5" /> Cadena de Mando
            </button>
          </div>
        ) : (
          <select
            value={tipoFilter}
            onChange={(e) => setTipoFilter(e.target.value as 'ALL' | 'PRINCIPAL' | 'SUCURSAL')}
            className="px-3 py-2 rounded-xl border text-sm"
            style={{
              backgroundColor: 'var(--color-surface-card)',
              borderColor: 'var(--color-border)',
              color: 'var(--color-text-primary)',
            }}
          >
            <option value="ALL">Principales y Sucursales</option>
            <option value="PRINCIPAL">Solo Sedes Principales</option>
            <option value="SUCURSAL">Solo Sucursales</option>
          </select>
        )}
      </div>

      {/* Vista Organigrama */}
      {activeTab === 'organigrama' && (
        <div className="space-y-4">
          {orgMode === 'territorial' && (
            <>
              <OrgChartDiagram root={territorialDiagram.root} columns={territorialDiagram.columns} />
              <div className="space-y-3">
                {sedesByPrincipal.principals.map((principal) => {
                  const branches = sedesByPrincipal.branchesByParent.get(principal.id) || [];
                  return (
                    <div key={principal.id} className="space-y-2.5">
                      {renderSedeCard(principal, false)}
                      {branches.length > 0 && (
                        <div className="space-y-2 border-l-2 ml-4 pl-2" style={{ borderColor: 'var(--color-border)' }}>
                          {branches.map((b) => renderSedeCard(b, true))}
                        </div>
                      )}
                    </div>
                  );
                })}
                {sedesByPrincipal.orphanBranches.map((b) => renderSedeCard(b, false))}
              </div>
            </>
          )}

          {orgMode === 'unidades' && (
            <OrgChartDiagram root={unidadesDiagram.root} columns={unidadesDiagram.columns} />
          )}

          {orgMode === 'jerarquia' && (
            <div className="space-y-4">
              {jerarquiaDiagram ? (
                <>
                  <OrgChartDiagram root={jerarquiaDiagram.root} columns={jerarquiaDiagram.columns} />
                  <div className="space-y-2">
                    {personTree.map((root) => renderPersonBranch(root))}
                  </div>
                </>
              ) : (
                <div className="p-6 text-center text-sm rounded-2xl border" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}>
                  No hay personal que coincida con los filtros seleccionados.
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Vista Mapa de Venezuela */}
      {activeTab === 'mapa' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div
            className="lg:col-span-8 rounded-2xl border p-4 relative overflow-hidden"
            style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
          >
            <div className="flex items-center justify-between mb-3 print:hidden">
              <div className="flex items-center gap-3 text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded-full bg-blue-500 inline-block" /> Sede Principal
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded-full bg-emerald-500 inline-block" /> Sucursal
                </span>
                {pinningSedeId && (
                  <span className="text-amber-400 font-semibold animate-pulse">
                    Haz clic en el mapa para fijar ubicación...
                  </span>
                )}
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={handleResetMapView}
                  className="px-2.5 py-1.5 rounded-lg border text-xs flex items-center gap-1"
                  style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
                  title="Ajustar vista a las sedes"
                >
                  <RotateCcw className="w-3.5 h-3.5" /> Centrar
                </button>
              </div>
            </div>

            <div
              ref={mapContainerRef}
              className={`w-full h-[520px] rounded-xl border overflow-hidden ${pinningSedeId ? 'cursor-crosshair' : ''}`}
              style={{ borderColor: 'var(--color-border)', zIndex: 1 }}
            />
          </div>

          {/* Panel lateral de detalle de la sede seleccionada */}
          <div
            className="lg:col-span-4 rounded-2xl border p-4 space-y-4"
            style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
          >
            {focusedSede ? (
              <>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-mono px-2 py-0.5 rounded bg-blue-500/15 text-blue-400 font-semibold">
                      {focusedSede.codigo}
                    </span>
                    <h3 className="text-base font-bold mt-1.5" style={{ color: 'var(--color-text-primary)' }}>
                      {focusedSede.nombre}
                    </h3>
                    <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                      {focusedSede.ciudad}, {focusedSede.estado}
                    </p>
                  </div>
                  {isSuperAdmin && (
                    <button
                      type="button"
                      disabled={savingCoords}
                      onClick={() =>
                        setPinningSedeId((prev) => (prev === focusedSede.id ? null : focusedSede.id))
                      }
                      className="px-2.5 py-1.5 rounded-lg border text-xs font-medium flex items-center gap-1 print:hidden"
                      style={{
                        borderColor: pinningSedeId === focusedSede.id ? '#f59e0b' : 'var(--color-border)',
                        color: pinningSedeId === focusedSede.id ? '#f59e0b' : 'var(--color-text-primary)',
                      }}
                    >
                      <Crosshair className="w-3.5 h-3.5" />
                      {pinningSedeId === focusedSede.id ? 'Cancelar' : 'Fijar Pin'}
                    </button>
                  )}
                </div>

                <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                  {focusedSede.direccion}
                </p>

                <div className="grid grid-cols-2 gap-2">
                  <div className="p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                    <p className="text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>Personal</p>
                    <p className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>
                      {focusedSede.personal_count}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                    <p className="text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>Visitas en Sede</p>
                    <p className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>
                      {focusedSede.visitas_activas_count}
                    </p>
                  </div>
                </div>

                <div className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
                  Coordenadas:{' '}
                  {focusedSede.latitud !== null && focusedSede.longitud !== null
                    ? `${focusedSede.latitud}, ${focusedSede.longitud} (exactas)`
                    : `Estimadas por ciudad/estado (${focusedSede.ciudad || focusedSede.estado})`}
                </div>

                <div>
                  <p className="text-xs font-semibold mb-1.5" style={{ color: 'var(--color-text-primary)' }}>
                    Unidades Funcionales ({focusedSede.unidades.length})
                  </p>
                  <div className="space-y-1 max-h-40 overflow-y-auto">
                    {focusedSede.unidades.map((u) => (
                      <div
                        key={u.id}
                        className="text-xs px-2.5 py-1.5 rounded-lg border"
                        style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
                      >
                        {u.nombre_local}
                      </div>
                    ))}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setSelectedSedeId(focusedSede.id);
                    setActiveTab('organigrama');
                  }}
                  className="w-full py-2 rounded-xl text-xs font-semibold text-white"
                  style={{ backgroundColor: 'var(--color-primary)' }}
                >
                  Ver Organigrama de esta Sede
                </button>
              </>
            ) : (
              <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                Selecciona una sede en el mapa para ver su ficha.
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
export default OrganizacionMapaPage;
