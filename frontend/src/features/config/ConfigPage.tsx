import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { Select } from '../../components/ui/Select';
import {
  Settings,
  Plus,
  Edit,
  Trash2,
  Search,
  Shield,
  Database,
  RefreshCw,
  Clock,
} from 'lucide-react';
import {
  listConfigSede,
  createConfigSede,
  updateConfigSede,
  deleteConfigSede,
  listDepartamentos,
  createDepartamento,
  updateDepartamento,
  deleteDepartamento,
  listAreas,
  createArea,
  listSedeUnidades,
  createSedeUnidad,
  deleteSedeUnidad,
  getAlertaEstadiaConfig,
  updateAlertaEstadiaConfig,
  type AlertaEstadiaConfig,
} from '../../api/config';
import type { ConfiguracionSede, Departamento, PaginatedResponseCustom, AreaFuncional, SedeUnidad } from '../../types';
import { swalToast } from '../../utils/swal';

export const ConfigPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';

  // Tabs
  const [activeTab, setActiveTab] = useState<'config' | 'departamentos' | 'matriz' | 'estadia'>('config');

  // ===== ALERTA DE ESTADÍA =====
  const [estadiaCfg, setEstadiaCfg] = useState<AlertaEstadiaConfig | null>(null);
  const [estadiaMins, setEstadiaMins] = useState<number>(120);
  const [estadiaLoading, setEstadiaLoading] = useState(false);
  const [estadiaSaving, setEstadiaSaving] = useState(false);

  // ===== MATRIZ TERRITORIAL / FUNCIONAL =====
  const [areas, setAreas] = useState<AreaFuncional[]>([]);
  const [unidades, setUnidades] = useState<SedeUnidad[]>([]);
  const [matrizLoading, setMatrizLoading] = useState(false);
  const [newArea, setNewArea] = useState({ codigo: '', nombre: '', naturaleza: 'CENTRAL' });
  const [newUnidad, setNewUnidad] = useState({ area: '', nombre_local: '', piso_ubicacion: '' });

  // ===== CONFIGURACIÓN SEDE =====
  const [configs, setConfigs] = useState<ConfiguracionSede[]>([]);
  const [configLoading, setConfigLoading] = useState(true);
  const [showConfigModal, setShowConfigModal] = useState(false);
  const [editingConfig, setEditingConfig] = useState<ConfiguracionSede | null>(null);
  const [deletingConfig, setDeletingConfig] = useState<ConfiguracionSede | null>(null);
  const [configForm, setConfigForm] = useState({ clave: '', valor: '', descripcion: '' });
  const [configSubmitting, setConfigSubmitting] = useState(false);

  // ===== DEPARTAMENTOS =====
  const [departamentos, setDepartamentos] = useState<Departamento[]>([]);
  const [deptoLoading, setDeptoLoading] = useState(true);
  const [searchDepto, setSearchDepto] = useState('');
  const [showDeptoModal, setShowDeptoModal] = useState(false);
  const [editingDepto, setEditingDepto] = useState<Departamento | null>(null);
  const [deletingDepto, setDeletingDepto] = useState<Departamento | null>(null);
  const [deptoForm, setDeptoForm] = useState({ codigo: '', nombre: '', activo: true });
  const [deptoSubmitting, setDeptoSubmitting] = useState(false);

  // Cargar configs
  const fetchConfigs = useCallback(async () => {
    if (!sedeId) return;
    try {
      const data = await listConfigSede(sedeId);
      setConfigs(data);
    } catch (err) {
      console.error('Error cargando configuraciones:', err);
    } finally {
      setConfigLoading(false);
    }
  }, [sedeId]);

  // Cargar departamentos
  const fetchDepartamentos = useCallback(async () => {
    if (!sedeId) return;
    try {
      const resp = await listDepartamentos(sedeId);
      setDepartamentos(resp.data);
    } catch (err) {
      console.error('Error cargando departamentos:', err);
    } finally {
      setDeptoLoading(false);
    }
  }, [sedeId]);

  useEffect(() => {
    fetchConfigs();
    fetchDepartamentos();
  }, [fetchConfigs, fetchDepartamentos]);

  // ----- CONFIG ACCIONES -----
  const parseConfigValor = (raw: string): any => {
    const trimmed = (raw || '').trim();
    if (!trimmed) return '';
    try {
      return JSON.parse(trimmed);
    } catch {
      return raw;
    }
  };

  const handleCreateConfig = async () => {
    setConfigSubmitting(true);
    try {
      const payload = { ...configForm, valor: parseConfigValor(configForm.valor) };
      const res = await createConfigSede(sedeId, payload);
      setConfigs(prev => [res, ...prev]);
      setShowConfigModal(false);
      setConfigForm({ clave: '', valor: '', descripcion: '' });
    } catch (err: any) {
      alert(err?.response?.data?.error?.message || 'Error creando configuración.');
    } finally {
      setConfigSubmitting(false);
    }
  };

  const handleEditConfig = async (config: ConfiguracionSede) => {
    setConfigSubmitting(true);
    try {
      const payload = { ...configForm, valor: parseConfigValor(configForm.valor) };
      const res = await updateConfigSede(sedeId, config.id, payload);
      setConfigs(prev => prev.map(c => c.id === config.id ? res : c));
      setEditingConfig(null);
      setShowConfigModal(false);
    } catch (err: any) {
      alert(err?.response?.data?.error?.message || 'Error actualizando configuración.');
    } finally {
      setConfigSubmitting(false);
    }
  };

  const handleDeleteConfig = async (config: ConfiguracionSede) => {
    try {
      await deleteConfigSede(sedeId, config.id);
      setConfigs(prev => prev.filter(c => c.id !== config.id));
      setDeletingConfig(null);
    } catch (err: any) {
      alert(err?.response?.data?.error?.message || 'Error eliminando configuración.');
    }
  };

  const openCreateConfig = () => {
    setEditingConfig(null);
    setConfigForm({ clave: '', valor: '', descripcion: '' });
    setShowConfigModal(true);
  };

  const openEditConfig = (config: ConfiguracionSede) => {
    setConfigForm({ clave: config.clave, valor: JSON.stringify(config.valor, null, 2), descripcion: config.descripcion || '' });
    setEditingConfig(config);
    setShowConfigModal(true);
  };

  // ----- DEPARTAMENTO ACCIONES -----
  const handleCreateDepto = async () => {
    setDeptoSubmitting(true);
    try {
      const res = await createDepartamento(sedeId, deptoForm);
      setDepartamentos(prev => [res, ...prev]);
      setShowDeptoModal(false);
      setDeptoForm({ codigo: '', nombre: '', activo: true });
    } catch (err: any) {
      alert(err?.response?.data?.error?.message || 'Error creando departamento.');
    } finally {
      setDeptoSubmitting(false);
    }
  };

  const handleEditDepto = async (depto: Departamento) => {
    setDeptoSubmitting(true);
    try {
      const res = await updateDepartamento(sedeId, depto.id, deptoForm);
      setDepartamentos(prev => prev.map(d => d.id === depto.id ? res : d));
      setEditingDepto(null);
      setShowDeptoModal(false);
    } catch (err: any) {
      alert(err?.response?.data?.error?.message || 'Error actualizando departamento.');
    } finally {
      setDeptoSubmitting(false);
    }
  };

  const handleDeleteDepto = async (depto: Departamento) => {
    try {
      await deleteDepartamento(sedeId, depto.id);
      setDepartamentos(prev => prev.filter(d => d.id !== depto.id));
      setDeletingDepto(null);
    } catch (err: any) {
      alert(err?.response?.data?.error?.message || 'Error eliminando departamento.');
    }
  };

  const openCreateDepto = () => {
    setDeptoForm({ codigo: '', nombre: '', activo: true });
    setShowDeptoModal(true);
  };

  const openEditDepto = (depto: Departamento) => {
    setDeptoForm({ codigo: depto.codigo, nombre: depto.nombre, activo: depto.activo });
    setEditingDepto(depto);
    setShowDeptoModal(true);
  };

  // Render
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <Settings className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Administración de Sede
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'N/A'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Configuración de parámetros, departamentos y ajustes operativos por sede.
          </p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b" style={{ borderColor: 'var(--color-border)' }}>
        <button
          onClick={() => setActiveTab('config')}
          className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
            activeTab === 'config'
              ? 'border-primary text-primary'
              : 'border-transparent text-slate-500 hover:text-slate-700'
          }`}
        >
          <Database className="w-4 h-4 inline mr-2" /> Configuración
        </button>
        <button
          onClick={() => setActiveTab('departamentos')}
          className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
            activeTab === 'departamentos'
              ? 'border-primary text-primary'
              : 'border-transparent text-slate-500 hover:text-slate-700'
          }`}
        >
          <Shield className="w-4 h-4 inline mr-2" /> Departamentos
        </button>
        <button
          onClick={() => {
            setActiveTab('matriz');
            setMatrizLoading(true);
            Promise.all([listAreas(), sedeId ? listSedeUnidades(sedeId) : Promise.resolve([])])
              .then(([aList, uList]) => {
                setAreas(aList || []);
                setUnidades(uList || []);
                if (aList?.length && !newUnidad.area) {
                  setNewUnidad((u) => ({ ...u, area: aList[0].id }));
                }
              })
              .finally(() => setMatrizLoading(false));
          }}
          className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
            activeTab === 'matriz'
              ? 'border-primary text-primary'
              : 'border-transparent text-slate-500 hover:text-slate-700'
          }`}
        >
          <Settings className="w-4 h-4 inline mr-2" /> Áreas y Oficinas (Matriz)
        </button>
        <button
          onClick={() => {
            setActiveTab('estadia');
            if (!sedeId) return;
            setEstadiaLoading(true);
            getAlertaEstadiaConfig(sedeId)
              .then((res) => {
                setEstadiaCfg(res);
                setEstadiaMins(res.tiempo_max_minutos);
              })
              .finally(() => setEstadiaLoading(false));
          }}
          className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
            activeTab === 'estadia'
              ? 'border-primary text-primary'
              : 'border-transparent text-slate-500 hover:text-slate-700'
          }`}
        >
          <Clock className="w-4 h-4 inline mr-2" /> Alerta de Estadía
        </button>
      </div>

      {/* ===== TAB CONFIGURACIÓN ===== */}
      {activeTab === 'config' && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" leftIcon={<Plus className="w-4 h-4" />} onClick={openCreateConfig}>
              Nueva Configuración
            </Button>
            <Button variant="secondary" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={fetchConfigs} isLoading={configLoading}>
              Actualizar
            </Button>
          </div>

          <Card className="overflow-hidden p-0 shadow-sm" style={{ borderColor: 'var(--color-border)' }}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm border-collapse">
                <thead style={{ backgroundColor: 'var(--color-surface)', borderBottom: '1px solid var(--color-border)' }}>
                  <tr className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                    <th className="py-3.5 px-4">Clave</th>
                    <th className="py-3.5 px-4">Valor (JSON)</th>
                    <th className="py-3.5 px-4">Descripción</th>
                    <th className="py-3.5 px-4">Actualizado</th>
                    <th className="py-3.5 px-4 w-24">Acciones</th>
                  </tr>
                </thead>
                <tbody className="divide-y" style={{ color: 'var(--color-text-primary)' }}>
                  {configLoading ? (
                    <tr><td colSpan={5} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Cargando...</td></tr>
                  ) : configs.length === 0 ? (
                    <tr><td colSpan={5} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Sin configuraciones</td></tr>
                  ) : (
                    configs.map((config) => (
                      <tr key={config.id} style={{ borderColor: 'var(--color-border)' }}>
                        <td className="py-3 px-4 text-xs font-mono font-bold">{config.clave}</td>
                        <td className="py-3 px-4 text-xs font-mono max-w-xs truncate" style={{ color: 'var(--color-text-secondary)' }}>
                          {JSON.stringify(config.valor)}
                        </td>
                        <td className="py-3 px-4 text-xs" style={{ color: 'var(--color-text-secondary)' }}>{config.descripcion || '—'}</td>
                        <td className="py-3 px-4 text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                          {config.actualizado_en ? new Date(config.actualizado_en).toLocaleString('es-VE') : '—'}
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex gap-1">
                            <Button variant="ghost" size="sm" leftIcon={<Edit className="w-3.5 h-3.5" />} onClick={() => openEditConfig(config)} aria-label="Editar" />
                            <Button variant="ghost" size="sm" leftIcon={<Trash2 className="w-3.5 h-3.5" />} onClick={() => setDeletingConfig(config)} aria-label="Eliminar" className="text-red-600" />
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* ===== TAB DEPARTAMENTOS ===== */}
      {activeTab === 'departamentos' && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <div className="w-full sm:w-64">
              <Input
                placeholder="Buscar por código, nombre..."
                value={searchDepto}
                onChange={(e) => setSearchDepto(e.target.value)}
                leftIcon={<Search className="w-4 h-4" style={{ color: 'var(--color-text-tertiary)' }} />}
              />
            </div>
            <Button variant="primary" leftIcon={<Plus className="w-4 h-4" />} onClick={openCreateDepto}>
              Nuevo Departamento
            </Button>
            <Button variant="secondary" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={fetchDepartamentos} isLoading={deptoLoading}>
              Actualizar
            </Button>
          </div>

          <Card className="overflow-hidden p-0 shadow-sm" style={{ borderColor: 'var(--color-border)' }}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm border-collapse">
                <thead style={{ backgroundColor: 'var(--color-surface)', borderBottom: '1px solid var(--color-border)' }}>
                  <tr className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                    <th className="py-3.5 px-4">Código</th>
                    <th className="py-3.5 px-4">Nombre</th>
                    <th className="py-3.5 px-4">Estado</th>
                    <th className="py-3.5 px-4 w-24">Acciones</th>
                  </tr>
                </thead>
                <tbody className="divide-y" style={{ color: 'var(--color-text-primary)' }}>
                  {deptoLoading ? (
                    <tr><td colSpan={4} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Cargando...</td></tr>
                  ) : departamentos.filter(d => 
                    d.codigo.toLowerCase().includes(searchDepto.toLowerCase()) ||
                    d.nombre.toLowerCase().includes(searchDepto.toLowerCase())
                  ).length === 0 ? (
                    <tr><td colSpan={4} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Sin departamentos</td></tr>
                  ) : (
                    departamentos
                      .filter(d => 
                        d.codigo.toLowerCase().includes(searchDepto.toLowerCase()) ||
                        d.nombre.toLowerCase().includes(searchDepto.toLowerCase())
                      )
                      .map((depto) => (
                        <tr key={depto.id} style={{ borderColor: 'var(--color-border)' }}>
                          <td className="py-3 px-4 text-xs font-mono font-bold">{depto.codigo}</td>
                          <td className="py-3 px-4 text-xs font-semibold">{depto.nombre}</td>
                          <td className="py-3 px-4">
                            <Badge variant={depto.activo ? 'success' : 'danger'} size="sm">
                              {depto.activo ? 'Activo' : 'Inactivo'}
                            </Badge>
                          </td>
                          <td className="py-3 px-4">
                            <div className="flex gap-1">
                              <Button variant="ghost" size="sm" leftIcon={<Edit className="w-3.5 h-3.5" />} onClick={() => openEditDepto(depto)} aria-label="Editar" />
                              <Button variant="ghost" size="sm" leftIcon={<Trash2 className="w-3.5 h-3.5" />} onClick={() => setDeletingDepto(depto)} aria-label="Eliminar" className="text-red-600" />
                            </div>
                          </td>
                        </tr>
                      ))
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* ===== TAB MATRIZ TERRITORIAL / FUNCIONAL ===== */}
      {activeTab === 'matriz' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Catálogo Maestro de Áreas Funcionales */}
          <Card className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold" style={{ color: 'var(--color-text-primary)' }}>
                Áreas Funcionales (Catálogo Orgánico)
              </h3>
              <Badge variant="info">{areas.length} áreas</Badge>
            </div>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!newArea.codigo.trim() || !newArea.nombre.trim()) return;
                const created = await createArea({
                  codigo: newArea.codigo.trim().toUpperCase(),
                  nombre: newArea.nombre.trim(),
                  naturaleza: newArea.naturaleza,
                });
                setAreas((prev) => [...prev, created]);
                setNewArea({ codigo: '', nombre: '', naturaleza: 'CENTRAL' });
              }}
              className="grid grid-cols-1 sm:grid-cols-4 gap-2 items-end"
            >
              <Input
                label="Código"
                placeholder="RRHH"
                value={newArea.codigo}
                onChange={(e) => setNewArea((a) => ({ ...a, codigo: e.target.value.toUpperCase() }))}
                required
              />
              <div className="sm:col-span-2">
                <Input
                  label="Nombre"
                  placeholder="Recursos Humanos"
                  value={newArea.nombre}
                  onChange={(e) => setNewArea((a) => ({ ...a, nombre: e.target.value }))}
                  required
                />
              </div>
              <Select
                label="Naturaleza"
                value={newArea.naturaleza}
                onChange={(e) => setNewArea((a) => ({ ...a, naturaleza: e.target.value }))}
                options={[
                  { value: 'CENTRAL', label: 'Central' },
                  { value: 'DESCONCENTRADA', label: 'Desconcentrada' },
                  { value: 'DESCENTRALIZADA', label: 'Descentralizada' },
                  { value: 'ADJUNTA', label: 'Adjunta' },
                ]}
              />
              <Button type="submit" variant="primary" size="sm" leftIcon={<Plus className="w-4 h-4" />}>
                Agregar Área
              </Button>
            </form>
            <div className="divide-y" style={{ borderColor: 'var(--color-border)' }}>
              {matrizLoading ? (
                <p className="text-xs py-6 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Cargando...</p>
              ) : areas.map((a) => (
                <div key={a.id} className="py-2.5 flex items-center justify-between text-sm">
                  <div>
                    <span className="font-mono text-xs font-bold mr-2">{a.codigo}</span>
                    <span style={{ color: 'var(--color-text-primary)' }}>{a.nombre}</span>
                  </div>
                  <Badge variant="neutral">{a.naturaleza}</Badge>
                </div>
              ))}
            </div>
          </Card>

          {/* Oficinas Habilitadas en la Sede Activa (SedeUnidad) */}
          <Card className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold" style={{ color: 'var(--color-text-primary)' }}>
                Oficinas en {sedeActiva?.nombre || 'Sede Activa'} (SedeUnidad)
              </h3>
              <Badge variant="info">{unidades.length} oficinas</Badge>
            </div>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!sedeId || !newUnidad.area || !newUnidad.nombre_local.trim()) return;
                const created = await createSedeUnidad(sedeId, {
                  area: newUnidad.area,
                  nombre_local: newUnidad.nombre_local.trim(),
                  piso_ubicacion: newUnidad.piso_ubicacion.trim(),
                });
                setUnidades((prev) => [...prev, created]);
                setNewUnidad((u) => ({ ...u, nombre_local: '', piso_ubicacion: '' }));
              }}
              className="grid grid-cols-1 sm:grid-cols-3 gap-2 items-end"
            >
              <Select
                label="Área Funcional"
                value={newUnidad.area}
                onChange={(e) => setNewUnidad((u) => ({ ...u, area: e.target.value }))}
                options={areas.map((a) => ({ value: a.id, label: `${a.codigo} - ${a.nombre}` }))}
              />
              <Input
                label="Nombre Local en Sede"
                placeholder="RRHH - Oficina Desconcentrada"
                value={newUnidad.nombre_local}
                onChange={(e) => setNewUnidad((u) => ({ ...u, nombre_local: e.target.value }))}
                required
              />
              <Input
                label="Piso / Ubicación"
                placeholder="Piso 2"
                value={newUnidad.piso_ubicacion}
                onChange={(e) => setNewUnidad((u) => ({ ...u, piso_ubicacion: e.target.value }))}
              />
              <Button type="submit" variant="primary" size="sm" leftIcon={<Plus className="w-4 h-4" />}>
                Habilitar Oficina
              </Button>
            </form>
            <div className="divide-y" style={{ borderColor: 'var(--color-border)' }}>
              {unidades.length === 0 ? (
                <p className="text-xs py-6 text-center" style={{ color: 'var(--color-text-tertiary)' }}>
                  No hay oficinas habilitadas en esta sede.
                </p>
              ) : unidades.map((u) => (
                <div key={u.id} className="py-2.5 flex items-center justify-between text-sm">
                  <div>
                    <div className="font-medium" style={{ color: 'var(--color-text-primary)' }}>{u.nombre_local}</div>
                    <div className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                      Área: {u.area_nombre} ({u.area_naturaleza}) {u.piso_ubicacion ? `· ${u.piso_ubicacion}` : ''}
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={async () => {
                      await deleteSedeUnidad(sedeId, u.id);
                      setUnidades((prev) => prev.filter((x) => x.id !== u.id));
                    }}
                  >
                    <Trash2 className="w-4 h-4 text-red-500" />
                  </Button>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* ===== TAB ALERTA DE ESTADÍA ===== */}
      {activeTab === 'estadia' && (
        <div className="space-y-6">
          <Card className="p-6 space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b" style={{ borderColor: 'var(--color-border)' }}>
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>
                    Control de Alerta de Estadía ({sedeActiva?.codigo || 'Sede'})
                  </h3>
                  <Badge variant={estadiaCfg?.activa ? 'success' : 'neutral'}>
                    {estadiaCfg?.activa ? 'ACTIVA' : 'APAGADA'}
                  </Badge>
                </div>
                <p className="text-xs mt-1" style={{ color: 'var(--color-text-secondary)' }}>
                  Active o apague la notificación y el conteo de tiempo excedido en reuniones prolongadas sin interrumpir a los visitantes.
                </p>
              </div>
              <Button
                variant={estadiaCfg?.activa ? 'danger' : 'primary'}
                isLoading={estadiaSaving}
                onClick={async () => {
                  if (!sedeId) return;
                  setEstadiaSaving(true);
                  try {
                    const updated = await updateAlertaEstadiaConfig(sedeId, {
                      activa: !(estadiaCfg?.activa ?? true),
                    });
                    setEstadiaCfg(updated);
                    setEstadiaMins(updated.tiempo_max_minutos);
                    swalToast(
                      updated.activa ? 'Alerta de estadía activada' : 'Alerta de estadía apagada',
                      'success'
                    );
                  } finally {
                    setEstadiaSaving(false);
                  }
                }}
              >
                {estadiaCfg?.activa ? 'Apagar Alerta de Estadía' : 'Activar Alerta de Estadía'}
              </Button>
            </div>

            {estadiaLoading ? (
              <p className="text-sm py-4" style={{ color: 'var(--color-text-tertiary)' }}>Cargando configuración...</p>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-end gap-3">
                  <div className="w-56">
                    <Input
                      label="Umbral Máximo (minutos)"
                      type="number"
                      min={15}
                      max={1440}
                      value={String(estadiaMins)}
                      onChange={(e) => setEstadiaMins(Number(e.target.value) || 120)}
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {[
                      { label: '2h (120m)', mins: 120 },
                      { label: '4h (240m)', mins: 240 },
                      { label: '8h (480m)', mins: 480 },
                      { label: '12h (720m)', mins: 720 },
                    ].map((preset) => (
                      <Button
                        key={preset.mins}
                        type="button"
                        variant={estadiaMins === preset.mins ? 'primary' : 'secondary'}
                        size="sm"
                        onClick={() => setEstadiaMins(preset.mins)}
                      >
                        {preset.label}
                      </Button>
                    ))}
                  </div>
                  <Button
                    variant="primary"
                    isLoading={estadiaSaving}
                    onClick={async () => {
                      if (!sedeId) return;
                      setEstadiaSaving(true);
                      try {
                        const updated = await updateAlertaEstadiaConfig(sedeId, {
                          tiempo_max_minutos: Math.max(15, Math.min(1440, estadiaMins)),
                        });
                        setEstadiaCfg(updated);
                        setEstadiaMins(updated.tiempo_max_minutos);
                      } finally {
                        setEstadiaSaving(false);
                      }
                    }}
                  >
                    Guardar Umbral
                  </Button>
                </div>

                {!estadiaCfg?.activa ? (
                  <div className="p-4 rounded-xl border text-sm" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}>
                    La alerta de estadía está <strong>APAGADA</strong> en esta sede. No se programarán notificaciones por tiempo excedido al hacer check-in ni se marcarán visitas como excedidas en el panel.
                  </div>
                ) : (
                  <div className="space-y-2">
                    <h4 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
                      Visitas que superan {estadiaCfg.tiempo_max_minutos} min ({estadiaCfg.visitas_excedidas.length})
                    </h4>
                    {estadiaCfg.visitas_excedidas.length === 0 ? (
                      <p className="text-xs py-2" style={{ color: 'var(--color-text-tertiary)' }}>
                        No hay visitantes excediendo el umbral configurado actualmente.
                      </p>
                    ) : (
                      <div className="divide-y rounded-xl border" style={{ borderColor: 'var(--color-border)' }}>
                        {estadiaCfg.visitas_excedidas.map((v) => (
                          <div key={v.id} className="p-3 flex items-center justify-between text-sm">
                            <div>
                              <span className="font-mono text-xs font-bold text-blue-600 mr-2">{v.codigo_visita}</span>
                              <span className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>{v.visitante_nombre}</span>
                              <span className="text-xs ml-2" style={{ color: 'var(--color-text-secondary)' }}>({v.oficina})</span>
                            </div>
                            <Badge variant="danger">{v.minutos_estadia} min</Badge>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Modal Config */}
      <Modal isOpen={showConfigModal} onClose={() => { setShowConfigModal(false); setEditingConfig(null); }} title={editingConfig ? 'Editar Configuración' : 'Nueva Configuración'} maxWidth="lg">
        <form onSubmit={(e) => { e.preventDefault(); editingConfig ? handleEditConfig(editingConfig) : handleCreateConfig(); }} className="space-y-4">
          <Input label="Clave" value={configForm.clave} onChange={(e) => setConfigForm(prev => ({ ...prev, clave: e.target.value }))} required disabled={!!editingConfig} />
          <div>
            <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Valor (JSON)</label>
            <textarea
              className="w-full h-32 p-3 rounded-lg border text-sm resize-y font-mono"
              style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)', color: 'var(--color-text-primary)' }}
              value={configForm.valor}
              onChange={(e) => setConfigForm(prev => ({ ...prev, valor: e.target.value }))}
              placeholder='{"ejemplo": "valor"}'
              required
            />
          </div>
          <Input label="Descripción" value={configForm.descripcion} onChange={(e) => setConfigForm(prev => ({ ...prev, descripcion: e.target.value }))} />
          <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
            <Button variant="secondary" type="button" onClick={() => { setShowConfigModal(false); setEditingConfig(null); }}>Cancelar</Button>
            <Button variant="primary" type="submit" isLoading={configSubmitting}>{editingConfig ? 'Guardar' : 'Crear'}</Button>
          </div>
        </form>
      </Modal>

      {/* Modal Confirm Delete Config */}
      <Modal isOpen={!!deletingConfig} onClose={() => setDeletingConfig(null)} title="Eliminar Configuración" maxWidth="md">
        {deletingConfig && (
          <div className="space-y-4">
            <p style={{ color: 'var(--color-text-primary)' }}>¿Eliminar la configuración <strong>{deletingConfig.clave}</strong>?</p>
            <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <Button variant="secondary" onClick={() => setDeletingConfig(null)}>Cancelar</Button>
              <Button variant="danger" onClick={() => handleDeleteConfig(deletingConfig)}>Eliminar</Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Modal Departamento */}
      <Modal isOpen={showDeptoModal} onClose={() => { setShowDeptoModal(false); setEditingDepto(null); }} title={editingDepto ? 'Editar Departamento' : 'Nuevo Departamento'} maxWidth="md">
        <form onSubmit={(e) => { e.preventDefault(); editingDepto ? handleEditDepto(editingDepto) : handleCreateDepto(); }} className="space-y-4">
          <Input label="Código" value={deptoForm.codigo} onChange={(e) => setDeptoForm(prev => ({ ...prev, codigo: e.target.value.toUpperCase() }))} required disabled={!!editingDepto} />
          <Input label="Nombre" value={deptoForm.nombre} onChange={(e) => setDeptoForm(prev => ({ ...prev, nombre: e.target.value }))} required />
          <div className="flex items-center gap-2">
            <input type="checkbox" id="activo" checked={deptoForm.activo} onChange={(e) => setDeptoForm(prev => ({ ...prev, activo: e.target.checked }))} className="rounded" />
            <label htmlFor="activo" className="text-sm">Activo</label>
          </div>
          <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
            <Button variant="secondary" type="button" onClick={() => { setShowDeptoModal(false); setEditingDepto(null); }}>Cancelar</Button>
            <Button variant="primary" type="submit" isLoading={deptoSubmitting}>{editingDepto ? 'Guardar' : 'Crear'}</Button>
          </div>
        </form>
      </Modal>

      {/* Modal Confirm Delete Depto */}
      <Modal isOpen={!!deletingDepto} onClose={() => setDeletingDepto(null)} title="Eliminar Departamento" maxWidth="md">
        {deletingDepto && (
          <div className="space-y-4">
            <p style={{ color: 'var(--color-text-primary)' }}>¿Eliminar el departamento <strong>{deletingDepto.codigo} - {deletingDepto.nombre}</strong>?</p>
            <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <Button variant="secondary" onClick={() => setDeletingDepto(null)}>Cancelar</Button>
              <Button variant="danger" onClick={() => handleDeleteDepto(deletingDepto)}>Eliminar</Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default ConfigPage;