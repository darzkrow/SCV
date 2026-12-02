import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Button, Card, Input, Badge, Modal, DataTable, Select } from '../../design-system';
import {
  Building2,
  Plus,
  Edit,
  Trash2,
  MapPin,
  ShieldCheck,
  RefreshCw,
  Search,
  X,
} from 'lucide-react';
import { apiClient } from '../../api/client';
import type { Sede } from '../../types';
import { swalConfirm, swalError, swalToast } from '../../utils/swal';

interface SedeFormData {
  codigo: string;
  nombre: string;
  tipo_sede: 'PRINCIPAL' | 'SUCURSAL';
  sede_principal: string;
  prefijo_carnet: string;
  direccion: string;
  ciudad: string;
  estado: string;
  timezone: string;
  activa: boolean;
}

export const SedesPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const [sedes, setSedes] = useState<Sede[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [tipoFilter, setTipoFilter] = useState<'TODAS' | 'PRINCIPAL' | 'SUCURSAL'>('TODAS');
  const [showModal, setShowModal] = useState(false);
  const [editingSede, setEditingSede] = useState<Sede | null>(null);
  const [deletingSede, setDeletingSede] = useState<Sede | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [formData, setFormData] = useState<SedeFormData>({
    codigo: '',
    nombre: '',
    tipo_sede: 'PRINCIPAL',
    sede_principal: '',
    prefijo_carnet: '',
    direccion: '',
    ciudad: '',
    estado: '',
    timezone: 'America/Caracas',
    activa: true,
  });

  const fetchSedes = useCallback(async () => {
    setLoading(true);
    try {
      const response = await apiClient.get('/organizacion/sedes/');
      setSedes(response.data.data || response.data);
    } catch (err) {
      console.error('Error cargando sedes:', err);
      // Fallback: try organizacion endpoint
      try {
        const orgResponse = await apiClient.get('/organizacion/');
        if (orgResponse.data?.sedes) {
          setSedes(orgResponse.data.sedes);
        }
      } catch (e) {
        console.error('Error fallback:', e);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSedes();
  }, [fetchSedes]);

  const handleCreateSede = async () => {
    setEditingSede(null);
    setFormError(null);
    setFormData({
      codigo: '',
      nombre: '',
      tipo_sede: 'PRINCIPAL',
      sede_principal: '',
      prefijo_carnet: '',
      direccion: '',
      ciudad: '',
      estado: '',
      timezone: 'America/Caracas',
      activa: true,
    });
    setShowModal(true);
  };

  const handleCreateHijo = (parentSede: Sede) => {
    setEditingSede(null);
    setFormError(null);
    setFormData({
      codigo: '',
      nombre: '',
      tipo_sede: 'SUCURSAL',
      sede_principal: parentSede.id,
      prefijo_carnet: '',
      direccion: parentSede.direccion || '',
      ciudad: parentSede.ciudad || '',
      estado: parentSede.estado || '',
      timezone: parentSede.timezone || 'America/Caracas',
      activa: true,
    });
    setShowModal(true);
  };

  const handleEditSede = (sede: Sede) => {
    setEditingSede(sede);
    setFormError(null);
    setFormData({
      codigo: sede.codigo,
      nombre: sede.nombre,
      tipo_sede: (sede.tipo_sede as 'PRINCIPAL' | 'SUCURSAL') || 'PRINCIPAL',
      sede_principal: (sede as any).sede_principal || (sede as any).sede_principal_id || '',
      prefijo_carnet: sede.prefijo_carnet || '',
      direccion: sede.direccion || '',
      ciudad: sede.ciudad || '',
      estado: sede.estado || '',
      timezone: sede.timezone,
      activa: sede.activa,
    });
    setShowModal(true);
  };

  const handleDeleteSede = async (sede: Sede) => {
    const ok = await swalConfirm(
      '¿Desactivar sede?',
      `Se desactivará "${sede.codigo} - ${sede.nombre}".`,
      'Sí, desactivar',
      'warning'
    );
    if (!ok) return;
    setIsSubmitting(true);
    try {
      await apiClient.delete(`/organizacion/sedes/${sede.id}/`);
      setSedes(sedes.filter(s => s.id !== sede.id));
      swalToast(`Sede ${sede.codigo} desactivada`, 'success');
    } catch (err) {
      console.error('Error eliminando sede:', err);
      swalError('Error', 'No se pudo desactivar la sede.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.codigo.trim() || !formData.nombre.trim()) return;

    setIsSubmitting(true);
    setFormError(null);
    try {
      const payload = {
        ...formData,
        sede_principal: formData.tipo_sede === 'SUCURSAL' ? formData.sede_principal || null : null,
      };
      if (editingSede) {
        const response = await apiClient.patch(`/organizacion/sedes/${editingSede.id}/`, payload);
        setSedes(sedes.map(s => s.id === editingSede.id ? response.data.data : s));
        swalToast('Sede actualizada correctamente', 'success');
      } else {
        const response = await apiClient.post('/organizacion/sedes/', payload);
        setSedes([...sedes, response.data.data]);
        swalToast('Sede creada correctamente', 'success');
      }
      setShowModal(false);
      setEditingSede(null);
      setFormData({
        codigo: '',
        nombre: '',
        tipo_sede: 'PRINCIPAL',
        sede_principal: '',
        prefijo_carnet: '',
        direccion: '',
        ciudad: '',
        estado: '',
        timezone: 'America/Caracas',
        activa: true,
      });
    } catch (err: any) {
      console.error('Error guardando sede:', err);
      const details = err?.response?.data?.error?.details;
      const detailText = Array.isArray(details)
        ? details.map((d: any) => `${d.field}: ${Array.isArray(d.issue) ? d.issue.join(', ') : d.issue}`).join(' | ')
        : '';
      setFormError(detailText || err?.response?.data?.error?.message || 'Error al guardar la sede.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const { name, value, type } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? (e.target as HTMLInputElement).checked : value,
    }));
  };

  const principalesCount = sedes.filter(s => s.tipo_sede !== 'SUCURSAL').length;
  const sucursalesCount = sedes.filter(s => s.tipo_sede === 'SUCURSAL').length;
  const estadosCount = new Set(sedes.map(s => (s.estado || '').trim()).filter(Boolean)).size;

  const sedesFiltradas = sedes.filter(s => {
    const matchesTipo =
      tipoFilter === 'TODAS' ||
      (tipoFilter === 'SUCURSAL' ? s.tipo_sede === 'SUCURSAL' : s.tipo_sede !== 'SUCURSAL');
    const q = searchTerm.toLowerCase();
    const matchesSearch =
      !q ||
      s.nombre.toLowerCase().includes(q) ||
      s.codigo.toLowerCase().includes(q) ||
      (s.ciudad || '').toLowerCase().includes(q) ||
      (s.estado || '').toLowerCase().includes(q);
    return matchesTipo && matchesSearch;
  });

  const sedeColumns = [
    {
      key: 'codigo',
      header: 'Código',
      width: '120px',
      accessor: 'codigo',
      render: (_val: unknown, row: Sede) => (
        <span
          className="inline-block whitespace-nowrap font-mono text-xs font-bold px-2.5 py-1 rounded-lg border"
          style={{
            backgroundColor: 'var(--color-surface)',
            borderColor: 'var(--color-border)',
            color: 'var(--color-text-primary)',
          }}
        >
          {row.codigo}
        </span>
      ),
    },
    {
      key: 'nombre',
      header: 'Sede / Sucursal',
      minWidth: '280px',
      accessor: 'nombre',
      render: (_val: unknown, row: Sede) => (
        <div className={row.tipo_sede === 'SUCURSAL' ? 'pl-3 border-l-2' : ''} style={row.tipo_sede === 'SUCURSAL' ? { borderColor: 'var(--color-warning)' } : undefined}>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-semibold text-sm" style={{ color: 'var(--color-text-primary)' }}>
              {row.nombre}
            </span>
            <Badge variant={row.tipo_sede === 'SUCURSAL' ? 'warning' : 'info'} size="sm">
              {row.tipo_sede === 'SUCURSAL' ? 'SUCURSAL / ANEXO' : 'PRINCIPAL'}
            </Badge>
          </div>
          {row.tipo_sede === 'SUCURSAL' && (row as any).sede_principal_nombre && (
            <div className="text-[11px] mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
              ↳ Adscrita a: <strong>{(row as any).sede_principal_codigo} - {(row as any).sede_principal_nombre}</strong>
            </div>
          )}
          {row.tipo_sede !== 'SUCURSAL' && ((row as any).sucursales_count ?? 0) > 0 && (
            <div className="text-[11px] mt-0.5 font-medium" style={{ color: 'var(--color-primary)' }}>
              {(row as any).sucursales_count} sucursal(es) hija(s)
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'ubicacion',
      header: 'Ubicación Física',
      minWidth: '230px',
      accessor: 'ciudad',
      render: (_val: unknown, row: Sede) => (
        <div className="text-xs space-y-0.5">
          <div className="flex items-center gap-1.5 font-medium" style={{ color: 'var(--color-text-primary)' }}>
            <MapPin className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--color-primary)' }} />
            <span>{[row.ciudad, row.estado].filter(Boolean).join(', ') || '—'}</span>
          </div>
          {row.direccion && (
            <div className="pl-5 line-clamp-1" style={{ color: 'var(--color-text-tertiary)' }}>
              {row.direccion}
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'prefijo',
      header: 'Prefijo',
      width: '100px',
      accessor: 'prefijo_carnet',
      render: (_val: unknown, row: Sede) => (
        <span
          className="inline-block whitespace-nowrap text-xs font-mono font-semibold px-2 py-0.5 rounded"
          style={{ backgroundColor: 'var(--color-surface)', color: 'var(--color-text-secondary)' }}
        >
          {row.prefijo_carnet || '—'}
        </span>
      ),
    },
    {
      key: 'estado',
      header: 'Estado',
      width: '100px',
      accessor: 'activa',
      render: (_val: unknown, row: Sede) => (
        <Badge variant={row.activa ? 'success' : 'danger'}>
          {row.activa ? 'Activa' : 'Inactiva'}
        </Badge>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      {/* Header */}
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-5 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <Building2 className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Gestión de Sedes
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'Super Admin'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Red física de sedes principales, sub-sedes y anexos con control de acceso.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={fetchSedes} isLoading={loading}>
            Actualizar
          </Button>
          <Button variant="primary" leftIcon={<Plus className="w-4 h-4" />} onClick={handleCreateSede}>
            Nueva Sede
          </Button>
        </div>
      </div>

      {/* KPIs Resumen */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="p-4 flex items-center justify-between" style={{ borderColor: 'var(--color-border)' }}>
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider block" style={{ color: 'var(--color-text-tertiary)' }}>
              Sedes Principales
            </span>
            <span className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>{principalesCount}</span>
          </div>
          <div className="p-2.5 rounded-xl" style={{ backgroundColor: 'var(--color-surface)' }}>
            <Building2 className="w-5 h-5" style={{ color: 'var(--color-primary)' }} />
          </div>
        </Card>
        <Card className="p-4 flex items-center justify-between" style={{ borderColor: 'var(--color-border)' }}>
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider block" style={{ color: 'var(--color-text-tertiary)' }}>
              Sucursales / Anexos
            </span>
            <span className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>{sucursalesCount}</span>
          </div>
          <div className="p-2.5 rounded-xl" style={{ backgroundColor: 'var(--color-surface)' }}>
            <ShieldCheck className="w-5 h-5" style={{ color: 'var(--color-warning)' }} />
          </div>
        </Card>
        <Card className="p-4 flex items-center justify-between" style={{ borderColor: 'var(--color-border)' }}>
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider block" style={{ color: 'var(--color-text-tertiary)' }}>
              Estados Cubiertos
            </span>
            <span className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>{estadosCount}</span>
          </div>
          <div className="p-2.5 rounded-xl" style={{ backgroundColor: 'var(--color-surface)' }}>
            <MapPin className="w-5 h-5" style={{ color: 'var(--color-success)' }} />
          </div>
        </Card>
      </div>

      {/* Barra de búsqueda + filtros + Tabla */}
      <Card className="overflow-hidden p-0 shadow-sm" style={{ borderColor: 'var(--color-border)' }}>
        <div
          className="p-4 border-b flex flex-col sm:flex-row sm:items-center justify-between gap-3"
          style={{ borderColor: 'var(--color-border)' }}
        >
          <div className="relative w-full sm:w-80">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: 'var(--color-text-tertiary)' }} />
            <input
              type="text"
              placeholder="Buscar por nombre, código, ciudad, estado..."
              className="w-full pl-9 pr-4 py-2 rounded-xl border text-sm"
              style={{
                borderColor: 'var(--color-border)',
                backgroundColor: 'var(--color-surface)',
                color: 'var(--color-text-primary)',
              }}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
          <div className="flex items-center gap-1.5">
            {(['TODAS', 'PRINCIPAL', 'SUCURSAL'] as const).map((t) => (
              <Button
                key={t}
                type="button"
                size="sm"
                variant={tipoFilter === t ? 'primary' : 'secondary'}
                onClick={() => setTipoFilter(t)}
              >
                {t === 'TODAS' ? `Todas (${sedes.length})` : t === 'PRINCIPAL' ? `Principales (${principalesCount})` : `Sucursales (${sucursalesCount})`}
              </Button>
            ))}
          </div>
        </div>

        <DataTable
          columns={sedeColumns}
          data={sedesFiltradas}
          keyAccessor="id"
          searchable={false}
          emptyMessage="No hay sedes registradas."
          loading={loading}
          pagination={{
            enabled: true,
            pageSize: 12,
            showPageSize: true,
            showTotal: true,
          }}
          actions={{
            column: 'Acciones',
            render: (row: Sede) => (
              <div className="flex items-center justify-end gap-1.5 whitespace-nowrap">
                {row.tipo_sede !== 'SUCURSAL' && (
                  <Button
                    variant="outline"
                    size="sm"
                    className="whitespace-nowrap"
                    leftIcon={<Plus className="w-3.5 h-3.5" />}
                    onClick={() => handleCreateHijo(row)}
                    title="Crear sucursal / sede hija dependiente de esta sede"
                  >
                    Sucursal
                  </Button>
                )}
                <Button variant="ghost" size="sm" aria-label="Editar" onClick={() => handleEditSede(row)}>
                  <Edit className="w-4 h-4" />
                </Button>
                <Button variant="ghost" size="sm" aria-label="Eliminar" className="text-red-600" onClick={() => handleDeleteSede(row)}>
                  <Trash2 className="w-4 h-4" />
                </Button>
              </div>
            ),
          }}
        />
      </Card>

      {/* Modal Form */}
      <Modal
        isOpen={showModal}
        onClose={() => { setShowModal(false); setEditingSede(null); setFormError(null); }}
        title={
          editingSede
            ? 'Editar Sede'
            : formData.tipo_sede === 'SUCURSAL'
            ? 'Nueva Sucursal / Sede Hija'
            : 'Nueva Sede'
        }
        size="lg"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
              {formError}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Select
              label="Tipo de Sede"
              value={formData.tipo_sede}
              onChange={(value) =>
                setFormData((prev) => ({
                  ...prev,
                  tipo_sede: value as 'PRINCIPAL' | 'SUCURSAL',
                  sede_principal: value === 'PRINCIPAL' ? '' : prev.sede_principal,
                }))
              }
              options={[
                { value: 'PRINCIPAL', label: 'Sede Principal (Padre)' },
                { value: 'SUCURSAL', label: 'Sucursal / Oficina (Hijo)' },
              ]}
            />
            {formData.tipo_sede === 'SUCURSAL' ? (
              <Select
                label="Sede Principal (Padre)"
                value={formData.sede_principal}
                onChange={(value) => setFormData((prev) => ({ ...prev, sede_principal: value }))}
                options={[
                  { value: '', label: '-- Seleccione sede principal --' },
                  ...sedes
                    .filter((s) => s.tipo_sede !== 'SUCURSAL' && s.id !== editingSede?.id)
                    .map((s) => ({ value: s.id, label: `${s.codigo} - ${s.nombre}` })),
                ]}
                required
              />
            ) : (
              <Input
                label="Prefijo de Carnet (Opcional)"
                name="prefijo_carnet"
                placeholder="Ej. CEN, DC"
                value={formData.prefijo_carnet}
                onChange={handleChange}
                maxLength={10}
              />
            )}
          </div>

          {formData.tipo_sede === 'SUCURSAL' && (
            <Input
              label="Prefijo de Carnet (Opcional)"
              name="prefijo_carnet"
              placeholder="Ej. SUC1, LARA"
              value={formData.prefijo_carnet}
              onChange={handleChange}
              maxLength={10}
            />
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Código (Ej. CEN, MAR)"
              name="codigo"
              value={formData.codigo}
              onChange={handleChange}
              required
              maxLength={10}
              disabled={!!editingSede}
            />
            <Input
              label="Nombre"
              name="nombre"
              value={formData.nombre}
              onChange={handleChange}
              required
              maxLength={120}
            />
          </div>
          <Input
            label="Dirección"
            name="direccion"
            value={formData.direccion}
            onChange={handleChange}
            maxLength={500}
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Ciudad"
              name="ciudad"
              value={formData.ciudad}
              onChange={handleChange}
              maxLength={80}
            />
            <Input
              label="Estado / Región"
              name="estado"
              value={formData.estado}
              onChange={handleChange}
              maxLength={80}
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Select
              label="Zona Horaria"
              value={formData.timezone}
              onChange={(value) => setFormData(prev => ({ ...prev, timezone: value }))}
              options={[
                { value: 'America/Caracas', label: 'America/Caracas (Venezuela)' },
                { value: 'America/Bogota', label: 'America/Bogota (Colombia)' },
                { value: 'America/Lima', label: 'America/Lima (Perú)' },
                { value: 'America/Mexico_City', label: 'America/Mexico_City (México)' },
                { value: 'America/Argentina/Buenos_Aires', label: 'America/Argentina/Buenos_Aires (Argentina)' },
                { value: 'America/Santiago', label: 'America/Santiago (Chile)' },
                { value: 'America/Guayaquil', label: 'America/Guayaquil (Ecuador)' },
                { value: 'UTC', label: 'UTC' },
              ]}
            />
            <div className="flex items-center gap-2 pt-6">
              <input
                type="checkbox"
                id="activa"
                name="activa"
                checked={formData.activa}
                onChange={handleChange}
                className="mt-1 rounded text-primary focus:ring-primary"
              />
              <label htmlFor="activa" className="text-sm font-medium" style={{ color: 'var(--color-text-primary)' }}>
                Sede Activa
              </label>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
            <Button variant="secondary" type="button" onClick={() => { setShowModal(false); setEditingSede(null); }}>Cancelar</Button>
            <Button variant="primary" type="submit" isLoading={isSubmitting}>
              {editingSede ? 'Actualizar Sede' : 'Crear Sede'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

export default SedesPage;