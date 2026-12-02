import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { Select } from '../../components/ui/Select';
import { PaginationBar } from '../../components/ui/PaginationBar';
import {
  Users,
  Search,
  Plus,
  Edit,
  Trash2,
  Shield,
  UserPlus,
  UserCog,
  ChevronLeft,
  ChevronRight,
  KeyRound,
} from 'lucide-react';
import {
  listUsuarios,
  createUsuario,
  updateUsuario,
  deleteUsuario,
  resetUserPassword,
  listRolesPermisos,
} from '../../api/users';
import type { Usuario, UsuarioCreate, UsuarioUpdate, UsuarioSedeInput, SedeUnidad } from '../../types';
import { format } from 'date-fns';
import { es } from 'date-fns/locale';

export const UsuariosPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';
  const [usuarios, setUsuarios] = useState<Usuario[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [serverSearchTerm, setServerSearchTerm] = useState('');
  const [pagination, setPagination] = useState({ page: 1, page_size: 20, total: 0, total_pages: 1 });
  const [filters, setFilters] = useState({
    rol_global: '',
    is_active: undefined as boolean | undefined,
  });
  const [showFilters, setShowFilters] = useState(false);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState<Usuario | null>(null);
  const [showDeleteModal, setShowDeleteModal] = useState<Usuario | null>(null);
  const [showResetModal, setShowResetModal] = useState<Usuario | null>(null);
  const [resetPasswordVal, setResetPasswordVal] = useState('');
  const [resetting, setResetting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [newUserData, setNewUserData] = useState<UsuarioCreate>({
    username: '',
    email: '',
    nombre_completo: '',
    cargo: '',
    jefe_inmediato: null,
    rol_global: 'por_sede',
    password: '',
    sedes: [],
  });
  const [editUserData, setEditUserData] = useState<UsuarioUpdate>({});
  const [sedes, setSedes] = useState<Array<{ id: string; codigo: string; nombre: string }>>([]);
  const [departamentos, setDepartamentos] = useState<Array<{ id: string; codigo: string; nombre: string }>>([]);
  const [rolesOptions, setRolesOptions] = useState<Array<{ value: string; label: string }>>([
    { value: 'recepcion', label: 'Recepción / Mostrador' },
    { value: 'recepcion_lectura', label: 'Recepción (Solo Lectura)' },
    { value: 'anfitrion', label: 'Anfitrión de Departamento' },
    { value: 'seguridad', label: 'Seguridad y Vigilancia' },
    { value: 'auditor_local', label: 'Auditor Local' },
    { value: 'admin_sede', label: 'Administrador de Sede' },
  ]);
  const [unidadesBySede, setUnidadesBySede] = useState<Record<string, SedeUnidad[]>>({});
  const [jefeOptions, setJefeOptions] = useState<Usuario[]>([]);

  const loadUnidadesForSede = useCallback(async (targetSedeId: string) => {
    if (!targetSedeId) return;
    setUnidadesBySede((prev) => {
      if (prev[targetSedeId]) return prev;
      import('../../api/config').then(({ listSedeUnidades }) =>
        listSedeUnidades(targetSedeId)
          .then((list) => {
            setUnidadesBySede((curr) => ({ ...curr, [targetSedeId]: (list || []).filter((u) => u.activa !== false) }));
          })
          .catch(() => {
            setUnidadesBySede((curr) => ({ ...curr, [targetSedeId]: [] }));
          })
      );
      return prev;
    });
  }, []);

  const fetchSedes = useCallback(async () => {
    if (!sedeId) return;
    try {
      const [{ listSedes }, { listDepartamentos }] = await Promise.all([
        import('../../api/visitors'),
        import('../../api/config'),
      ]);
      const [resp, depResp, rolesResp, jefesResp] = await Promise.all([
        listSedes(sedeId, { page_size: 200 }),
        listDepartamentos(sedeId, { page_size: 200 }).catch(() => ({ data: [] })),
        listRolesPermisos().catch(() => []),
        listUsuarios({ is_active: true, page_size: 200 }).catch(() => ({ data: [] })),
      ]);
      const sedesList = resp.data || [];
      setSedes(sedesList);
      const dList = Array.isArray(depResp) ? depResp : (depResp as any)?.data || [];
      setDepartamentos(dList.filter((d: any) => d.activo !== false));
      if (Array.isArray(rolesResp) && rolesResp.length > 0) {
        setRolesOptions(rolesResp.map((r) => ({ value: r.rol, label: r.nombre_display || r.rol })));
      }
      setJefeOptions((jefesResp as any)?.data || []);
      if (sedeId) loadUnidadesForSede(sedeId);
    } catch (err) {
      console.error('Error cargando sedes:', err);
    }
  }, [sedeId, loadUnidadesForSede]);

  useEffect(() => {
    fetchSedes();
  }, [fetchSedes]);

  const fetchUsuarios = useCallback(async (page = 1) => {
    setLoading(true);
    try {
      const resp = await listUsuarios({
        ...filters,
        q: serverSearchTerm || undefined,
        page,
        page_size: pagination.page_size,
      });
      setUsuarios(resp.data || []);
      setPagination(prev => ({
        ...prev,
        page: resp.pagination.page,
        total: resp.pagination.total,
        total_pages: resp.pagination.total_pages,
      }));
    } catch (err) {
      console.error('Error cargando usuarios:', err);
    } finally {
      setLoading(false);
    }
  }, [filters, serverSearchTerm, pagination.page_size]);

  const fetchData = useCallback(() => {
    fetchUsuarios(pagination.page);
  }, [fetchUsuarios, pagination.page]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setSearchTerm(value);
    if (value.length >= 2 || value === '') {
      setServerSearchTerm(value);
      fetchUsuarios(1);
    }
  };

  const handleFilterChange = (key: string, value: string) => {
    if (key === 'is_active') {
      setFilters(prev => ({ ...prev, [key]: value === 'true' ? true : value === 'false' ? false : undefined }));
    } else {
      setFilters(prev => ({ ...prev, [key]: value }));
    }
    fetchUsuarios(1);
  };

  const handleCreateUser = async () => {
    setCreating(true);
    setFormError(null);
    try {
      const res = await createUsuario(newUserData);
      setUsuarios(prev => [res, ...prev]);
      setShowCreateModal(false);
      setNewUserData({
        username: '',
        email: '',
        nombre_completo: '',
        cargo: '',
        jefe_inmediato: null,
        rol_global: 'por_sede',
        password: '',
        sedes: [],
      });
      setToastMsg(`Usuario ${res.username} creado correctamente.`);
      setTimeout(() => setToastMsg(null), 4000);
    } catch (err: any) {
      console.error('Error creando usuario:', err);
      const details = err?.response?.data?.error?.details;
      const detailText = Array.isArray(details)
        ? details.map((d: any) => `${d.field}: ${Array.isArray(d.issue) ? d.issue.join(', ') : d.issue}`).join(' | ')
        : '';
      setFormError(detailText || err?.response?.data?.error?.message || 'Error al crear el usuario.');
    } finally {
      setCreating(false);
    }
  };

  const handleEditUser = async (usuario: Usuario) => {
    setUpdating(true);
    setFormError(null);
    try {
      const updateData = {
        ...editUserData,
        rol_global: editUserData.rol_global as Usuario['rol_global'] | undefined,
      };
      const res = await updateUsuario(usuario.id, updateData);
      setUsuarios(prev => prev.map(u => u.id === usuario.id ? res : u));
      setShowEditModal(null);
      setToastMsg(`Usuario ${usuario.username} actualizado.`);
      setTimeout(() => setToastMsg(null), 4000);
    } catch (err: any) {
      console.error('Error actualizando usuario:', err);
      setFormError(err?.response?.data?.error?.message || 'Error al actualizar el usuario.');
    } finally {
      setUpdating(false);
    }
  };

  const handleResetPassword = async (usuario: Usuario) => {
    setResetting(true);
    setFormError(null);
    try {
      const res = await resetUserPassword(usuario.id, resetPasswordVal);
      setShowResetModal(null);
      setResetPasswordVal('');
      setToastMsg(res?.message || `Contraseña de ${usuario.username} restablecida.`);
      setTimeout(() => setToastMsg(null), 4500);
    } catch (err: any) {
      setFormError(err?.response?.data?.error?.message || 'Error al restablecer la contraseña.');
    } finally {
      setResetting(false);
    }
  };

  const handleDeleteUser = async (usuario: Usuario) => {
    setDeleting(true);
    try {
      await deleteUsuario(usuario.id);
      setUsuarios(prev => prev.filter(u => u.id !== usuario.id));
      setShowDeleteModal(null);
    } catch (err) {
      console.error('Error eliminando usuario:', err);
    } finally {
      setDeleting(false);
    }
  };

  const getRolVariant = (rol: string) => {
    switch (rol) {
      case 'super_admin': return 'danger';
      case 'admin_sede': return 'warning';
      case 'por_sede': return 'info';
      default: return 'neutral';
    }
  };

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <Users className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Gestión de Usuarios
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'N/A'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Administración de usuarios del sistema con roles y sedes asignadas.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" leftIcon={<UserPlus className="w-4 h-4" />} onClick={() => { setFormError(null); setShowCreateModal(true); }}>
            Nuevo Usuario
          </Button>
          <Button variant="secondary" leftIcon={<Search className="w-4 h-4" />} onClick={() => fetchUsuarios(1)}>
            Actualizar
          </Button>
        </div>
      </div>

      {toastMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-medium text-emerald-800">
          {toastMsg}
        </div>
      )}

      {/* Filtros */}
      <Card className="p-4" style={{ borderColor: 'var(--color-border)' }}>
        <Button variant="ghost" size="sm" leftIcon={<Search className="w-4 h-4" />} onClick={() => setShowFilters(!showFilters)} className="mb-3">
          {showFilters ? 'Ocultar' : 'Mostrar'} filtros
        </Button>
        {showFilters && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>
                Buscar
              </label>
              <input
                className="w-full pl-10 pr-3 py-2 rounded-lg border text-sm"
                style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}
                placeholder="Buscar por nombre, email, usuario..."
                value={serverSearchTerm}
                onChange={(e) => {
                  const value = e.target.value;
                  setSearchTerm(value);
                  if (value.length >= 2 || value === '') {
                    setServerSearchTerm(value);
                    fetchUsuarios(1);
                  }
                }}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>
                Rol Global
              </label>
              <Select
                value={filters.rol_global}
                onChange={(e) => handleFilterChange('rol_global', e.target.value)}
                options={[
                  { value: '', label: 'Todos' },
                  { value: 'super_admin', label: 'Super Admin' },
                  { value: 'auditor_global', label: 'Auditor Global' },
                  { value: 'por_sede', label: 'Operador por Sede' },
                ]}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>
                Estado
              </label>
              <Select
                value={filters.is_active === true ? 'true' : filters.is_active === false ? 'false' : ''}
                onChange={(e) => handleFilterChange('is_active', e.target.value)}
                options={[
                  { value: '', label: 'Todos' },
                  { value: 'true', label: 'Activo' },
                  { value: 'false', label: 'Inactivo' },
                ]}
              />
            </div>
          </div>
        )}
      </Card>

      {/* Tabla de Usuarios */}
      <Card className="overflow-hidden p-0 shadow-sm" style={{ borderColor: 'var(--color-border)' }}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead style={{ backgroundColor: 'var(--color-surface)', borderBottom: '1px solid var(--color-border)' }}>
              <tr className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                <th className="py-3.5 px-4">Usuario</th>
                <th className="py-3.5 px-4">Nombre</th>
                <th className="py-3.5 px-4">Email</th>
                <th className="py-3.5 px-4">Rol Global</th>
                <th className="py-3.5 px-4">Estado</th>
                <th className="py-3.5 px-4">Sedes</th>
                <th className="py-3.5 px-4 w-24">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ color: 'var(--color-text-primary)' }}>
              {loading ? (
                <tr><td colSpan={7} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Cargando...</td></tr>
              ) : usuarios.length === 0 ? (
                <tr><td colSpan={7} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>No hay usuarios registrados.</td></tr>
              ) : (
                usuarios.map((usuario) => (
                  <tr key={usuario.id} style={{ borderColor: 'var(--color-border)' }}>
                    <td className="py-3 px-4 text-xs font-mono font-bold">{usuario.username}</td>
                    <td className="py-3 px-4 text-xs">
                      <div className="font-semibold">{usuario.nombre_completo}</div>
                      {usuario.cargo && (
                        <div className="text-[11px] text-slate-500">{usuario.cargo}</div>
                      )}
                      {usuario.jefe_inmediato_nombre && (
                        <div className="text-[11px] text-indigo-600 font-medium">
                          Jefe / Anfitrión: {usuario.jefe_inmediato_nombre}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-4 text-xs font-mono text-slate-500">{usuario.email}</td>
                    <td className="py-3 px-4">
                      <Badge variant={getRolVariant(usuario.rol_global)} size="sm">
                        {usuario.rol_global}
                      </Badge>
                    </td>
                    <td className="py-3 px-4">
                      <Badge variant={usuario.is_active ? 'success' : 'danger'} size="sm">
                        {usuario.is_active ? 'Activo' : 'Inactivo'}
                      </Badge>
                    </td>
                    <td className="py-3 px-4 text-xs">
                      {usuario.sedes_asignadas && usuario.sedes_asignadas.length > 0 ? (
                        <div className="flex flex-col gap-1">
                          {usuario.sedes_asignadas.map((sa: any) => (
                            <div key={sa.id} className="inline-flex flex-wrap items-center gap-1">
                              <Badge variant="info" size="sm">{sa.codigo} · {sa.rol}</Badge>
                              {sa.sede_unidad_nombre && (
                                <span className="text-[11px] text-slate-500">
                                  {sa.sede_unidad_nombre}{sa.piso_ubicacion ? ` (${sa.piso_ubicacion})` : ''}
                                </span>
                              )}
                            </div>
                          ))}
                        </div>
                      ) : usuario.sedes_count !== undefined ? (
                        <Badge variant="info" size="sm">{usuario.sedes_count} sedes</Badge>
                      ) : (
                        <span style={{ color: 'var(--color-text-tertiary)' }}>—</span>
                      )}
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          leftIcon={<Edit className="w-3.5 h-3.5" />}
                          onClick={() => {
                            setFormError(null);
                            const mappedSedes: UsuarioSedeInput[] = (usuario.sedes_asignadas || []).map((sa: any) => {
                              loadUnidadesForSede(sa.id);
                              return {
                                sede_id: sa.id,
                                rol: sa.rol || 'recepcion',
                                sede_unidad_id: sa.sede_unidad_id || null,
                              };
                            });
                            setEditUserData({
                              nombre_completo: usuario.nombre_completo,
                              email: usuario.email,
                              cargo: usuario.cargo || '',
                              jefe_inmediato: usuario.jefe_inmediato || null,
                              rol_global: usuario.rol_global,
                              departamento: usuario.departamento || null,
                              is_active: usuario.is_active,
                              sedes: mappedSedes,
                            });
                            setShowEditModal(usuario);
                          }}
                          aria-label="Editar"
                          title="Editar usuario"
                        />
                        <Button variant="ghost" size="sm" leftIcon={<KeyRound className="w-3.5 h-3.5" />} onClick={() => { setFormError(null); setResetPasswordVal(''); setShowResetModal(usuario); }} aria-label="Resetear contraseña" title="Resetear contraseña" className="text-amber-600" />
                        <Button variant="ghost" size="sm" leftIcon={<Trash2 className="w-3.5 h-3.5" />} onClick={() => setShowDeleteModal(usuario)} aria-label="Eliminar" title="Eliminar usuario" className="text-red-600" />
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div className="p-3 border-t" style={{ borderColor: 'var(--color-border)' }}>
          <PaginationBar
            page={pagination.page}
            totalPages={pagination.total_pages}
            totalItems={pagination.total}
            pageSize={pagination.page_size}
            pageSizeOptions={[10, 20, 50]}
            onPageChange={(nextPage) => fetchUsuarios(nextPage)}
            onPageSizeChange={(nextSize) => setPagination(prev => ({ ...prev, page: 1, page_size: nextSize }))}
            itemLabel="usuarios"
          />
        </div>
      </Card>

      {/* Modal Crear Usuario */}
      <Modal isOpen={showCreateModal} onClose={() => setShowCreateModal(false)} title="Crear Nuevo Usuario" maxWidth="lg">
        <form onSubmit={(e) => { e.preventDefault(); handleCreateUser(); }} className="space-y-4">
          {formError && (
            <div className="p-2.5 text-xs bg-red-50 text-red-700 border border-red-200 rounded-lg">{formError}</div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <Input label="Usuario" uppercase={false} value={newUserData.username} onChange={(e) => setNewUserData(prev => ({ ...prev, username: e.target.value }))} required />
            <Input label="Email" type="email" value={newUserData.email} onChange={(e) => setNewUserData(prev => ({ ...prev, email: e.target.value }))} required />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Input label="Nombre Completo" value={newUserData.nombre_completo} onChange={(e) => setNewUserData(prev => ({ ...prev, nombre_completo: e.target.value }))} required />
            <Input label="Cargo / Puesto (Opcional)" placeholder="Ej. Asistente de Vicepresidencia" value={newUserData.cargo || ''} onChange={(e) => setNewUserData(prev => ({ ...prev, cargo: e.target.value }))} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Select label="Rol Global" value={newUserData.rol_global} onChange={(e) => setNewUserData(prev => ({ ...prev, rol_global: e.target.value }))} options={[
              { value: 'por_sede', label: 'Operador por Sede' },
              { value: 'auditor_global', label: 'Auditor Global' },
              { value: 'super_admin', label: 'Super Administrador Global' },
            ]} required />
            <Input label="Contraseña" type="password" value={newUserData.password} onChange={(e) => setNewUserData(prev => ({ ...prev, password: e.target.value }))} required />
          </div>
          <div>
            <Select
              label="Jefe Inmediato (Anfitrión por defecto para Asistentes)"
              value={newUserData.jefe_inmediato || ''}
              onChange={(e) => setNewUserData(prev => ({ ...prev, jefe_inmediato: e.target.value || null }))}
              options={[
                { value: '', label: '-- Sin jefe inmediato (Es anfitrión propio) --' },
                ...jefeOptions.map(j => ({
                  value: j.id,
                  label: `${j.nombre_completo || j.username}${j.cargo ? ` (${j.cargo})` : ''} — @${j.username}`,
                })),
              ]}
            />
            <p className="text-[11px] mt-1" style={{ color: 'var(--color-text-tertiary)' }}>
              Si es asistente (ej. Vicepresidencia, Gerencia, Presidencia), su Jefe Inmediato figurará automáticamente como Anfitrión.
            </p>
          </div>
          <Select
            label="Departamento del Perfil (Opcional)"
            value={newUserData.departamento || ''}
            onChange={(e) => setNewUserData(prev => ({ ...prev, departamento: e.target.value || null }))}
            options={[
              { value: '', label: '-- Sin departamento fijo (Acceso general) --' },
              ...departamentos.map(d => ({ value: d.id, label: `${d.codigo} - ${d.nombre}` })),
            ]}
          />
          <div>
            <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--color-text-secondary)' }}>
              Sedes, Perfil Asignado y Oficina en Edificio
            </label>
            <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
              {sedes.map(sede => {
                const selected = newUserData.sedes?.find(s => s.sede_id === sede.id);
                const sedeUnidades = unidadesBySede[sede.id] || [];
                return (
                  <div key={sede.id} className="p-2.5 rounded-lg border space-y-2" style={{ borderColor: 'var(--color-border)', backgroundColor: selected ? 'var(--color-surface)' : 'transparent' }}>
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={!!selected}
                        onChange={(e) => {
                          if (e.target.checked) {
                            loadUnidadesForSede(sede.id);
                            setNewUserData(prev => ({
                              ...prev,
                              sedes: [...(prev.sedes || []), { sede_id: sede.id, rol: 'anfitrion', sede_unidad_id: null }],
                            }));
                          } else {
                            setNewUserData(prev => ({
                              ...prev,
                              sedes: (prev.sedes || []).filter(s => s.sede_id !== sede.id),
                            }));
                          }
                        }}
                      />
                      <span className="text-sm font-medium">{sede.codigo} - {sede.nombre}</span>
                    </label>
                    {selected && (
                      <div className="grid grid-cols-2 gap-2 pl-6">
                        <Select
                          label="Perfil / Rol en Sede"
                          value={selected.rol}
                          onChange={(e) => setNewUserData(prev => ({
                            ...prev,
                            sedes: (prev.sedes || []).map(s => s.sede_id === sede.id ? { ...s, rol: e.target.value } : s),
                          }))}
                          options={rolesOptions}
                        />
                        <Select
                          label="Oficina / Unidad en Edificio"
                          value={selected.sede_unidad_id || ''}
                          onChange={(e) => setNewUserData(prev => ({
                            ...prev,
                            sedes: (prev.sedes || []).map(s => s.sede_id === sede.id ? { ...s, sede_unidad_id: e.target.value || null } : s),
                          }))}
                          options={[
                            { value: '', label: '-- Toda la sede / Sin oficina --' },
                            ...sedeUnidades.map(u => ({
                              value: u.id,
                              label: `${u.nombre_local}${u.piso_ubicacion ? ` (${u.piso_ubicacion})` : ''}`,
                            })),
                          ]}
                        />
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
            <Button variant="secondary" type="button" onClick={() => setShowCreateModal(false)}>Cancelar</Button>
            <Button variant="primary" type="submit" isLoading={creating}>Crear Usuario</Button>
          </div>
        </form>
      </Modal>

      {/* Modal Editar Usuario */}
      <Modal isOpen={!!showEditModal} onClose={() => setShowEditModal(null)} title="Editar Usuario" maxWidth="lg">
        {showEditModal && (
          <form onSubmit={(e) => { e.preventDefault(); handleEditUser(showEditModal); }} className="space-y-4">
            {formError && (
              <div className="p-2.5 text-xs bg-red-50 text-red-700 border border-red-200 rounded-lg">{formError}</div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <Input label="Email" type="email" value={editUserData.email || ''} onChange={(e) => setEditUserData(prev => ({ ...prev, email: e.target.value }))} />
              <Input label="Nombre Completo" value={editUserData.nombre_completo || ''} onChange={(e) => setEditUserData(prev => ({ ...prev, nombre_completo: e.target.value }))} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Input label="Cargo / Puesto" value={editUserData.cargo || ''} onChange={(e) => setEditUserData(prev => ({ ...prev, cargo: e.target.value }))} />
              <Select
                label="Jefe Inmediato (Anfitrión)"
                value={editUserData.jefe_inmediato || ''}
                onChange={(e) => setEditUserData(prev => ({ ...prev, jefe_inmediato: e.target.value || null }))}
                options={[
                  { value: '', label: '-- Sin jefe inmediato --' },
                  ...jefeOptions
                    .filter(j => j.id !== showEditModal.id)
                    .map(j => ({
                      value: j.id,
                      label: `${j.nombre_completo || j.username}${j.cargo ? ` (${j.cargo})` : ''}`,
                    })),
                ]}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Select label="Rol Global" value={editUserData.rol_global || ''} onChange={(e) => setEditUserData(prev => ({ ...prev, rol_global: e.target.value }))} options={[
                { value: 'por_sede', label: 'Operador por Sede' },
                { value: 'auditor_global', label: 'Auditor Global' },
                { value: 'super_admin', label: 'Super Administrador Global' },
              ]} />
              <Select label="Estado" value={editUserData.is_active !== undefined ? String(editUserData.is_active) : ''} onChange={(e) => setEditUserData(prev => ({ ...prev, is_active: e.target.value === 'true' }))} options={[
                { value: 'true', label: 'Activo' },
                { value: 'false', label: 'Inactivo' },
              ]} />
            </div>
            <Select
              label="Departamento del Perfil (Opcional)"
              value={(editUserData.departamento !== undefined ? editUserData.departamento : showEditModal.departamento) || ''}
              onChange={(e) => setEditUserData(prev => ({ ...prev, departamento: e.target.value || null }))}
              options={[
                { value: '', label: '-- Sin departamento fijo (Acceso general) --' },
                ...departamentos.map(d => ({ value: d.id, label: `${d.codigo} - ${d.nombre}` })),
              ]}
            />
            <div>
              <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                Sedes, Perfil Asignado y Oficina en Edificio
              </label>
              <div className="space-y-2 max-h-52 overflow-y-auto pr-1">
                {sedes.map(sede => {
                  const selected = editUserData.sedes?.find(s => s.sede_id === sede.id);
                  const sedeUnidades = unidadesBySede[sede.id] || [];
                  return (
                    <div key={sede.id} className="p-2.5 rounded-lg border space-y-2" style={{ borderColor: 'var(--color-border)', backgroundColor: selected ? 'var(--color-surface)' : 'transparent' }}>
                      <label className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={!!selected}
                          onChange={(e) => {
                            if (e.target.checked) {
                              loadUnidadesForSede(sede.id);
                              setEditUserData(prev => ({
                                ...prev,
                                sedes: [...(prev.sedes || []), { sede_id: sede.id, rol: 'anfitrion', sede_unidad_id: null }],
                              }));
                            } else {
                              setEditUserData(prev => ({
                                ...prev,
                                sedes: (prev.sedes || []).filter(s => s.sede_id !== sede.id),
                              }));
                            }
                          }}
                        />
                        <span className="text-sm font-medium">{sede.codigo} - {sede.nombre}</span>
                      </label>
                      {selected && (
                        <div className="grid grid-cols-2 gap-2 pl-6">
                          <Select
                            label="Perfil / Rol en Sede"
                            value={selected.rol}
                            onChange={(e) => setEditUserData(prev => ({
                              ...prev,
                              sedes: (prev.sedes || []).map(s => s.sede_id === sede.id ? { ...s, rol: e.target.value } : s),
                            }))}
                            options={rolesOptions}
                          />
                          <Select
                            label="Oficina / Unidad en Edificio"
                            value={selected.sede_unidad_id || ''}
                            onChange={(e) => setEditUserData(prev => ({
                              ...prev,
                              sedes: (prev.sedes || []).map(s => s.sede_id === sede.id ? { ...s, sede_unidad_id: e.target.value || null } : s),
                            }))}
                            options={[
                              { value: '', label: '-- Toda la sede / Sin oficina --' },
                              ...sedeUnidades.map(u => ({
                                value: u.id,
                                label: `${u.nombre_local}${u.piso_ubicacion ? ` (${u.piso_ubicacion})` : ''}`,
                              })),
                            ]}
                          />
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <Button variant="secondary" type="button" onClick={() => setShowEditModal(null)}>Cancelar</Button>
              <Button variant="primary" type="submit" isLoading={updating}>Guardar Cambios</Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Modal Resetear Contraseña */}
      <Modal isOpen={!!showResetModal} onClose={() => setShowResetModal(null)} title={`Resetear Contraseña — ${showResetModal?.username || ''}`} maxWidth="md">
        {showResetModal && (
          <form onSubmit={(e) => { e.preventDefault(); handleResetPassword(showResetModal); }} className="space-y-4">
            {formError && (
              <div className="p-2.5 text-xs bg-red-50 text-red-700 border border-red-200 rounded-lg">{formError}</div>
            )}
            <Input
              label="Nueva Contraseña (mínimo 8 caracteres)"
              type="password"
              value={resetPasswordVal}
              onChange={(e) => setResetPasswordVal(e.target.value)}
              minLength={8}
              required
            />
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" type="button" onClick={() => setShowResetModal(null)}>Cancelar</Button>
              <Button variant="primary" type="submit" isLoading={resetting}>Restablecer Contraseña</Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Modal Eliminar Usuario */}
      <Modal isOpen={!!showDeleteModal} onClose={() => setShowDeleteModal(null)} title="Eliminar Usuario" maxWidth="md">
        {showDeleteModal && (
          <div className="space-y-4">
            <p style={{ color: 'var(--color-text-primary)' }}>
              ¿Está seguro de que desea eliminar al usuario <strong>{showDeleteModal.username}</strong>?
              Esta acción no se puede deshacer.
            </p>
            <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <Button variant="secondary" onClick={() => setShowDeleteModal(null)}>Cancelar</Button>
              <Button variant="danger" onClick={() => handleDeleteUser(showDeleteModal)} isLoading={deleting}>
                Eliminar
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default UsuariosPage;