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
} from '../../api/config';
import type { ConfiguracionSede, Departamento, PaginatedResponseCustom } from '../../types';

export const ConfigPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';

  // Tabs
  const [activeTab, setActiveTab] = useState<'config' | 'departamentos'>('config');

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
  const handleCreateConfig = async () => {
    setConfigSubmitting(true);
    try {
      const res = await createConfigSede(sedeId, configForm);
      setConfigs(prev => [res, ...prev]);
      setShowConfigModal(false);
      setConfigForm({ clave: '', valor: '', descripcion: '' });
    } catch (err) {
      console.error('Error creando config:', err);
    } finally {
      setConfigSubmitting(false);
    }
  };

  const handleEditConfig = async (config: ConfiguracionSede) => {
    setConfigSubmitting(true);
    try {
      const res = await updateConfigSede(sedeId, config.id, configForm);
      setConfigs(prev => prev.map(c => c.id === config.id ? res : c));
      setEditingConfig(null);
    } catch (err) {
      console.error('Error actualizando config:', err);
    } finally {
      setConfigSubmitting(false);
    }
  };

  const handleDeleteConfig = async (config: ConfiguracionSede) => {
    try {
      await deleteConfigSede(sedeId, config.id);
      setConfigs(prev => prev.filter(c => c.id !== config.id));
      setDeletingConfig(null);
    } catch (err) {
      console.error('Error eliminando config:', err);
    }
  };

  const openCreateConfig = () => {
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
    } catch (err) {
      console.error('Error creando depto:', err);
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
    } catch (err) {
      console.error('Error actualizando depto:', err);
    } finally {
      setDeptoSubmitting(false);
    }
  };

  const handleDeleteDepto = async (depto: Departamento) => {
    try {
      await deleteDepartamento(sedeId, depto.id);
      setDepartamentos(prev => prev.filter(d => d.id !== depto.id));
      setDeletingDepto(null);
    } catch (err) {
      console.error('Error eliminando depto:', err);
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