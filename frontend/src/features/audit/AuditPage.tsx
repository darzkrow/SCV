import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { usePermissions } from '../../hooks/usePermissions';
import { Button, Card, Badge, Modal, Select, DataTable, Input } from '../../design-system';
import { PaginationBar } from '../../components/ui/PaginationBar';
import {
  Shield,
  Search as SearchIcon,
  Clock,
  User,
  FileText,
  RefreshCcw,
  ShieldCheck,
  Download,
  Plus,
  AlertTriangle,
  X,
  Edit,
  Eye,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import {
  listAuditorias,
  exportAuditoriasCsv,
  verificarIntegridadAuditoria,
  listIncidentes,
  getIncidente,
  updateIncidente,
  createIncidente,
} from '../../api/audit';
import { listVisitas } from '../../api/visitors';
import type { Auditoria, Incidente } from '../../types/audit';
import type { Visita } from '../../types';
import { format } from 'date-fns';
import { es } from 'date-fns/locale';

interface PaginatedResponseCustom<T> {
  data: T[];
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
}

export const AuditPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const { tienePermiso } = usePermissions();
  const canCreateIncidente = tienePermiso('incidentes.crear');
  const canEditIncidente = tienePermiso('incidentes.editar');
  const canExportAudit = tienePermiso('auditoria.exportar');
  const canVerifyIntegrity = tienePermiso('auditoria.integridad');
  const sedeId = sedeActiva?.id || '';
  const [tab, setTab] = useState<'logs' | 'incidentes'>('logs');
  const [logs, setLogs] = useState<Auditoria[]>([]);
  const [incidentes, setIncidentes] = useState<Incidente[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [serverSearchTerm, setServerSearchTerm] = useState('');
  const [integridadMsg, setIntegridadMsg] = useState<string | null>(null);
  const [showCreateIncidenteModal, setShowCreateIncidenteModal] = useState(false);
  const [showIncidenteDetailModal, setShowIncidenteDetailModal] = useState<Incidente | null>(null);
  const [pagination, setPagination] = useState({ page: 1, page_size: 25, total: 0, total_pages: 1 });
  const [filters, setFilters] = useState({
    accion: '',
    entidad: '',
    fecha_inicio: '',
    fecha_fin: '',
  });
  const [showFilters, setShowFilters] = useState(false);
  const [creatingIncidente, setCreatingIncidente] = useState(false);
  const [updatingIncidente, setUpdatingIncidente] = useState(false);
  const [newIncidenteData, setNewIncidenteData] = useState({
    visita: '',
    descripcion: '',
    severidad: 'MEDIA',
  });
  const [editIncidenteData, setEditIncidenteData] = useState({
    severidad: '',
    descripcion: '',
  });
  const [visitas, setVisitas] = useState<Visita[]>([]);

  // Style constants to avoid TS parsing issues with inline style objects
  const inputStyle = { borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' };
  const labelStyle = { color: 'var(--color-text-secondary)' };
  const borderStyle = { borderColor: 'var(--color-border)' };
  const surfaceStyle = { backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' };
  const primaryTextStyle = { color: 'var(--color-text-primary)' };
  const secondaryTextStyle = { color: 'var(--color-text-secondary)' };
  const tertiaryTextStyle = { color: 'var(--color-text-tertiary)' };
  const searchIconStyle = { color: 'var(--color-text-tertiary)' };

  const fetchVisitas = useCallback(async () => {
    if (!sedeId) return;
    try {
      const resp = await listVisitas(sedeId, { page_size: 200 });
      setVisitas(resp.data || []);
    } catch (err) {
      console.error('Error cargando visitas:', err);
    }
  }, [sedeId]);

  useEffect(() => {
    fetchVisitas();
  }, [fetchVisitas]);

  const fetchLogs = async (page = 1) => {
    if (!sedeId) return;
    setLoading(true);
    try {
      const resp = await listAuditorias(sedeId, {
        ...filters,
        search: serverSearchTerm || undefined,
        page,
        page_size: pagination.page_size,
      });
      setLogs(resp.data || []);
      setPagination(prev => ({
        ...prev,
        page: resp.pagination.page,
        total: resp.pagination.total,
        total_pages: resp.pagination.total_pages,
      }));
    } catch (err) {
      console.error('Error cargando auditoría:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchIncidentes = async () => {
    if (!sedeId) return;
    try {
      const resp = await listIncidentes(sedeId);
      setIncidentes(resp.data || []);
    } catch (err) {
      console.error('Error cargando incidentes:', err);
    }
  };

  const fetchData = useCallback(() => {
    fetchLogs(pagination.page);
    fetchIncidentes();
  }, [pagination.page, filters, serverSearchTerm]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleVerificarIntegridad = async () => {
    if (!sedeId) return;
    try {
      const res = await verificarIntegridadAuditoria(sedeId);
      setIntegridadMsg(
        res.valid
          ? `Integridad verificada (${res.checked ?? 0} registros válidos)`
          : `Alerta de integridad: ${res.errors.length > 0 ? res.errors[0].error : 'revisar cadena'}`
      );
      setTimeout(() => setIntegridadMsg(null), 5000);
    } catch (err) {
      console.error('Error verificando integridad:', err);
    }
  };

  const handleExportCsv = async () => {
    if (!sedeId) return;
    try {
      const blob = await exportAuditoriasCsv(sedeId, filters);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `auditoria_${format(new Date(), 'yyyyMMdd_HHmmss')}.csv`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      console.error('Error exportando CSV:', err);
    }
  };

  const handleCreateIncidente = async () => {
    setCreatingIncidente(true);
    try {
      const res = await createIncidente(sedeId, newIncidenteData);
      setIncidentes(prev => [res.data, ...prev]);
      setShowCreateIncidenteModal(false);
      setNewIncidenteData({ visita: '', descripcion: '', severidad: 'MEDIA' });
    } catch (err) {
      console.error('Error creando incidente:', err);
    } finally {
      setCreatingIncidente(false);
    }
  };

  const handleEditIncidente = async (incidente: Incidente) => {
    setUpdatingIncidente(true);
    try {
      const res = await updateIncidente(sedeId, incidente.id, editIncidenteData);
      setIncidentes(prev => prev.map(i => i.id === incidente.id ? res.data : i));
      setShowIncidenteDetailModal(null);
    } catch (err) {
      console.error('Error actualizando incidente:', err);
    } finally {
      setUpdatingIncidente(false);
    }
  };

  const handleOpenIncidenteDetail = async (incidente: Incidente) => {
    try {
      const res = await getIncidente(sedeId, incidente.id);
      setShowIncidenteDetailModal(res.data);
      setEditIncidenteData({
        severidad: res.data.severidad,
        descripcion: res.data.descripcion,
      });
    } catch (err) {
      console.error('Error cargando detalle de incidente:', err);
    }
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setSearchTerm(value);
    if (value.length >= 2 || value === '') {
      setPagination(prev => ({ ...prev, page: 1 }));
      setServerSearchTerm(value);
    }
  };

  const handleFilterChange = (key: string, value: string) => {
    setPagination(prev => ({ ...prev, page: 1 }));
    setFilters(prev => ({ ...prev, [key]: value }));
  };

  const getSeverityVariant = (severidad: string) => {
    const s = severidad?.toUpperCase();
    if (s === 'ALTA' || s === 'CRITICA') return 'danger';
    if (s === 'MEDIA') return 'warning';
    return 'info';
  };

  const logColumns = [
    { key: 'timestamp', header: 'Timestamp', accessor: (row: Auditoria) => (
      <span className="text-xs font-mono">
        <Clock className="w-3.5 h-3.5 inline mr-1" />
        {format(new Date(row.timestamp), 'PPpp', { locale: es })}
      </span>
    )},
    { key: 'usuario', header: 'Usuario', accessor: (row: Auditoria) => (
      <span className="text-xs">
        <User className="w-3.5 h-3.5 inline mr-1" />
        {row.username || row.usuario_username} <span className="opacity-60">({row.rol})</span>
      </span>
    )},
    { key: 'accion', header: 'Acción', accessor: (row: Auditoria) => (
      <span className="text-xs font-semibold">{row.accion}</span>
    )},
    { key: 'entidad', header: 'Entidad', accessor: (row: Auditoria) => (
      <span className="text-xs">
        <FileText className="w-3.5 h-3.5 inline mr-1" />
        {row.entidad} <span className="font-mono opacity-60">{row.entidad_id}</span>
      </span>
    )},
    { key: 'ip', header: 'IP', accessor: (row: Auditoria) => (
      <span className="text-xs font-mono">{row.ip_origen}</span>
    )},
  ];

  const incidenteColumns = [
    { key: 'visita', header: 'Visita / Visitante', accessor: (row: Incidente) => (
      <div>
        <div className="text-xs font-semibold">{row.visita_visitante || '—'}</div>
        <div className="font-mono opacity-60">{row.visita_codigo}</div>
      </div>
    )},
    { key: 'descripcion', header: 'Descripción', accessor: (row: Incidente) => (
      <span className="text-xs">{row.descripcion}</span>
    )},
    { key: 'severidad', header: 'Severidad', accessor: (row: Incidente) => (
      <Badge variant={getSeverityVariant(row.severidad)} size="sm">
        {row.severidad}
      </Badge>
    )},
    { key: 'reportado', header: 'Reportado por', accessor: (row: Incidente) => (
      <span className="text-xs">{row.reportado_por_nombre || '—'}</span>
    )},
    { key: 'fecha', header: 'Fecha', accessor: (row: Incidente) => (
      <span className="text-xs font-mono">{format(new Date(row.creado_en), 'PPpp', { locale: es })}</span>
    )},
  ];

  return (
    <div className="space-y-6">
      {integridadMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold flex items-center gap-2">
          <ShieldCheck className="w-4 h-4" /> {integridadMsg}
        </div>
      )}

      <div style={surfaceStyle} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={primaryTextStyle}>
              <Shield className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Auditoría del Sistema
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'Inmutable'}</Badge>
          </div>
          <p className="text-xs" style={secondaryTextStyle}>
            Registro inmutable de todas las operaciones del sistema. Trazabilidad completa con hash de integridad.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {tab === 'incidentes' && canCreateIncidente && (
            <Button
              variant="primary"
              leftIcon={<Plus className="w-4 h-4" />}
              onClick={() => setShowCreateIncidenteModal(true)}
            >
              Nuevo Incidente
            </Button>
          )}
          {canExportAudit && (
            <Button variant="outline" leftIcon={<Download className="w-4 h-4" />} onClick={handleExportCsv}>
              Exportar CSV
            </Button>
          )}
          {canVerifyIntegrity && (
            <Button variant="outline" leftIcon={<ShieldCheck className="w-4 h-4" />} onClick={handleVerificarIntegridad}>
              Verificar Integridad
            </Button>
          )}
          <Button variant="secondary" leftIcon={<RefreshCcw className="w-4 h-4" />} onClick={() => fetchData()}>
            Actualizar
          </Button>
        </div>
      </div>

      {tab === 'logs' && (
        <Card className="p-4" style={borderStyle}>
          <Button
            variant="ghost"
            size="sm"
            leftIcon={<SearchIcon className="w-4 h-4" />}
            onClick={() => setShowFilters(!showFilters)}
            className="mb-3"
          >
            {showFilters ? 'Ocultar' : 'Mostrar'} filtros avanzados
          </Button>
          {showFilters && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div>
                <label className="block text-xs font-medium mb-1" style={labelStyle}>
                  Buscar (acción, usuario, entidad)
                </label>
                <div className="relative">
                  <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4" style={searchIconStyle} />
                  <input
                    className="w-full pl-10 pr-3 py-2 rounded-lg border text-sm"
                    style={inputStyle}
                    placeholder="Buscar..."
                    value={serverSearchTerm}
                    onChange={handleSearchChange}
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1" style={labelStyle}>
                  Acción
                </label>
                <input
                  className="w-full pl-3 pr-3 py-2 rounded-lg border text-sm"
                  style={inputStyle}
                  placeholder="Acción exacta..."
                  value={filters.accion}
                  onChange={(e) => handleFilterChange('accion', e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1" style={labelStyle}>
                  Entidad
                </label>
                <input
                  className="w-full pl-3 pr-3 py-2 rounded-lg border text-sm"
                  style={inputStyle}
                  placeholder="Entidad exacta..."
                  value={filters.entidad}
                  onChange={(e) => handleFilterChange('entidad', e.target.value)}
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium mb-1" style={labelStyle}>
                    Fecha inicio
                  </label>
                  <input
                    type="date"
                    className="w-full pl-3 pr-3 py-2 rounded-lg border text-sm"
                    style={inputStyle}
                    value={filters.fecha_inicio}
                    onChange={(e) => handleFilterChange('fecha_inicio', e.target.value)}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1" style={labelStyle}>
                    Fecha fin
                  </label>
                  <input
                    type="date"
                    className="w-full pl-3 pr-3 py-2 rounded-lg border text-sm"
                    style={inputStyle}
                    value={filters.fecha_fin}
                    onChange={(e) => handleFilterChange('fecha_fin', e.target.value)}
                  />
                </div>
              </div>
            </div>
          )}
        </Card>
      )}

      <div className="flex gap-2 border-b pb-2" style={borderStyle}>
        {(['logs', 'incidentes'] as const).map((t) => (
          <button
            key={t}
            onClick={() => { setTab(t); if (t === 'logs') fetchLogs(1); }}
            className="px-4 py-2 rounded-lg text-xs font-bold transition-colors"
            style={{
              backgroundColor: tab === t ? 'var(--color-primary)' : 'var(--color-surface)',
              color: tab === t ? 'var(--color-text-on-primary)' : 'var(--color-text-secondary)',
            }}
          >
            {t === 'logs' ? `Registros de Auditoría (${pagination.total})` : `Incidentes (${incidentes.length})`}
          </button>
        ))}
      </div>

      {tab === 'logs' ? (
        <div className="space-y-3">
          <Card className="overflow-hidden p-0 shadow-sm" style={borderStyle}>
            <DataTable
              columns={logColumns}
              data={logs}
              keyAccessor="id"
              searchable={false}
              loading={loading}
              emptyMessage="No hay registros de auditoría."
            />
          </Card>
          <PaginationBar
            page={pagination.page}
            totalPages={pagination.total_pages}
            totalItems={pagination.total}
            pageSize={pagination.page_size}
            onPageChange={(nextPage) => fetchLogs(nextPage)}
            itemLabel="registros"
          />
        </div>
      ) : (
        <Card className="overflow-hidden p-0 shadow-sm" style={borderStyle}>
          <DataTable
            columns={incidenteColumns}
            data={incidentes}
            keyAccessor="id"
            pagination={{
              enabled: true,
              pageSize: 15,
              showPageSize: true,
              showTotal: true,
            }}
            actions={{
              render: (row: Incidente) => (
                <div className="flex gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    leftIcon={<Eye className="w-3.5 h-3.5" />}
                    onClick={() => handleOpenIncidenteDetail(row)}
                    aria-label="Ver detalle"
                  />
                  {canEditIncidente && (
                    <Button
                      variant="ghost"
                      size="sm"
                      leftIcon={<Edit className="w-3.5 h-3.5" />}
                      onClick={() => handleOpenIncidenteDetail(row)}
                      aria-label="Editar"
                    />
                  )}
                </div>
              ),
            }}
            emptyMessage="No hay incidentes registrados."
          />
        </Card>
      )}

      <Modal
        isOpen={showCreateIncidenteModal}
        onClose={() => setShowCreateIncidenteModal(false)}
        title="Registrar Nuevo Incidente"
        size="md"
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium mb-1" style={labelStyle}>
              Visita <span className="text-red-500">*</span>
            </label>
            <Select
              value={newIncidenteData.visita}
              onChange={(value) => setNewIncidenteData(prev => ({ ...prev, visita: value }))}
              options={visitas.map(v => ({
                value: v.id,
                label: `${v.codigo_visita} - ${v.visitante?.nombre_completo || 'Sin visitante'}`,
              }))}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1" style={labelStyle}>
              Severidad <span className="text-red-500">*</span>
            </label>
            <Select
              value={newIncidenteData.severidad}
              onChange={(value) => setNewIncidenteData(prev => ({ ...prev, severidad: value }))}
              options={[
                { value: 'BAJA', label: 'Baja' },
                { value: 'MEDIA', label: 'Media' },
                { value: 'ALTA', label: 'Alta' },
                { value: 'CRITICA', label: 'Crítica' },
              ]}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1" style={labelStyle}>
              Descripción <span className="text-red-500">*</span>
            </label>
            <textarea
              className="w-full pl-3 pr-3 py-2 rounded-lg border text-sm min-h-[100px] resize-y"
              style={inputStyle}
              placeholder="Describa el incidente..."
              value={newIncidenteData.descripcion}
              onChange={(e) => setNewIncidenteData(prev => ({ ...prev, descripcion: e.target.value }))}
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-4 border-t" style={borderStyle}>
            <Button variant="secondary" onClick={() => setShowCreateIncidenteModal(false)}>Cancelar</Button>
            <Button variant="primary" onClick={handleCreateIncidente} isLoading={creatingIncidente}>
              Crear Incidente
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={!!showIncidenteDetailModal}
        onClose={() => setShowIncidenteDetailModal(null)}
        title="Detalle del Incidente"
        size="lg"
      >
        {showIncidenteDetailModal && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium mb-1" style={labelStyle}>
                  Visita
                </label>
                <p className="text-sm font-semibold">{showIncidenteDetailModal.visita_visitante}</p>
                <p className="text-xs font-mono opacity-60">{showIncidenteDetailModal.visita_codigo}</p>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1" style={labelStyle}>
                  Severidad
                </label>
                <Badge variant={getSeverityVariant(showIncidenteDetailModal.severidad)}>
                  {showIncidenteDetailModal.severidad}
                </Badge>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1" style={labelStyle}>
                  Reportado por
                </label>
                <p className="text-sm">{showIncidenteDetailModal.reportado_por_nombre || '—'}</p>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1" style={labelStyle}>
                  Fecha
                </label>
                <p className="text-sm font-mono">{format(new Date(showIncidenteDetailModal.creado_en), 'PPpp', { locale: es })}</p>
              </div>
            </div>
            <div className="border-t pt-4" style={borderStyle}>
              <label className="block text-xs font-medium mb-1" style={labelStyle}>
                Descripción
              </label>
              <p className="text-sm whitespace-pre-wrap" style={primaryTextStyle}>
                {showIncidenteDetailModal.descripcion}
              </p>
            </div>
            <div className="border-t pt-4" style={borderStyle}>
              <label className="block text-xs font-medium mb-1" style={labelStyle}>
                Editar severidad y descripción
              </label>
              <div className="space-y-3">
                <div>
                  <label className="block text-xs font-medium mb-1" style={labelStyle}>
                    Severidad
                  </label>
                  <Select
                    value={editIncidenteData.severidad}
                    onChange={(value) => setEditIncidenteData(prev => ({ ...prev, severidad: value }))}
                    options={[
                      { value: 'BAJA', label: 'Baja' },
                      { value: 'MEDIA', label: 'Media' },
                      { value: 'ALTA', label: 'Alta' },
                      { value: 'CRITICA', label: 'Crítica' },
                    ]}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1" style={labelStyle}>
                    Descripción
                  </label>
                  <textarea
                    className="w-full pl-3 pr-3 py-2 rounded-lg border text-sm min-h-[80px] resize-y"
                    style={inputStyle}
                    value={editIncidenteData.descripcion}
                    onChange={(e) => setEditIncidenteData(prev => ({ ...prev, descripcion: e.target.value }))}
                  />
                </div>
                <div className="flex justify-end">
                  <Button variant="primary" onClick={() => handleEditIncidente(showIncidenteDetailModal)} isLoading={updatingIncidente}>
                    Guardar Cambios
                  </Button>
                </div>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default AuditPage;