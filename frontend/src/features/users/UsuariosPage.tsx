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
  getUsuario,
  createUsuario,
  updateUsuario,
  deleteUsuario,
  resetUserPassword,
} from '../../api/users';
import type { Usuario, UsuarioCreate, UsuarioUpdate, PaginatedResponseCustom } from '../../types';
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
    rol_global: 'por_sede',
    password: '',
    sedes: [],
  });
  const [editUserData, setEditUserData] = useState<UsuarioUpdate>({});
  const [sedes, setSedes] = useState<Array<{ id: string; codigo: string; nombre: string }>>([]);
  const [departamentos, setDepartamentos] = useState<Array<{ id: string; codigo: string; nombre: string }>>([]);

  const fetchSedes = useCallback(async () => {
    if (!sedeId) return;
    try {
      const [{ listSedes }, { listDepartamentos }] = await Promise.all([
        import('../../api/visitors'),
        import('../../api/config'),
      ]);
      const [resp, depResp] = await Promise.all([
        listSedes(sedeId, { page_size: 200 }),
        listDepartamentos(sedeId, { page_size: 200 }).catch(() => ({ data: [] })),
      ]);
      setSedes(resp.data || []);
      const dList = Array.isArray(depResp) ? depResp : (depResp as any)?.data || [];
      setDepartamentos(dList.filter((d: any) => d.activo !== false));
    } catch (err) {
      console.error('Error cargando sedes:', err);
    }
  }, [sedeId]);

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
      setNewUserData({ username: '', email: '', nombre_completo: '', rol_global: 'por_sede', password: '', sedes: [] });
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
                    <td className="py-3 px-4 text-xs font-semibold">{usuario.nombre_completo}</td>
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
                      {usuario.sedes_count !== undefined ? (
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
                            setEditUserData({
                              nombre_completo: usuario.nombre_completo,
                              email: usuario.email,
                              rol_global: usuario.rol_global,
                              is_active: usuario.is_active,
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
          <Input label="Nombre Completo" value={newUserData.nombre_completo} onChange={(e) => setNewUserData(prev => ({ ...prev, nombre_completo: e.target.value }))} required />
          <div className="grid grid-cols-2 gap-3">
            <Select label="Rol Global" value={newUserData.rol_global} onChange={(e) => setNewUserData(prev => ({ ...prev, rol_global: e.target.value }))} options={[
              { value: 'por_sede', label: 'Operador por Sede' },
              { value: 'auditor_global', label: 'Auditor Global' },
              { value: 'super_admin', label: 'Super Administrador Global' },
            ]} required />
            <Input label="Contraseña" type="password" value={newUserData.password} onChange={(e) => setNewUserData(prev => ({ ...prev, password: e.target.value }))} required />
          </div>
          <Select
            label="Departamento del Perfil (Restringe Pre-Registro)"
            value={newUserData.departamento || ''}
            onChange={(e) => setNewUserData(prev => ({ ...prev, departamento: e.target.value || null }))}
            options={[
              { value: '', label: '-- Sin departamento fijo (Acceso general) --' },
              ...departamentos.map(d => ({ value: d.id, label: `${d.codigo} - ${d.nombre}` })),
            ]}
          />
          <div>
            <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Asignar Sedes (Opcional)</label>
            <div className="space-y-2">
              {sedes.map(sede => (
                <label key={sede.id} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={newUserData.sedes?.some(s => s.sede_id === sede.id)}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setNewUserData(prev => ({ ...prev, sedes: [...(prev.sedes || []), { sede_id: sede.id, rol: 'recepcion' }] }));
                      } else {
                        setNewUserData(prev => ({ ...prev, sedes: (prev.sedes || []).filter(s => s.sede_id !== sede.id) }));
                      }
                    }}
                  />
                  <span className="text-sm">{sede.codigo} - {sede.nombre}</span>
                </label>
              ))}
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
              <Input label="Email" type="email" value={editUserData.email} onChange={(e) => setEditUserData(prev => ({ ...prev, email: e.target.value }))} />
              <Input label="Nombre Completo" value={editUserData.nombre_completo} onChange={(e) => setEditUserData(prev => ({ ...prev, nombre_completo: e.target.value }))} />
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
              label="Departamento del Perfil (Restringe Pre-Registro)"
              value={(editUserData.departamento !== undefined ? editUserData.departamento : showEditModal.departamento) || ''}
              onChange={(e) => setEditUserData(prev => ({ ...prev, departamento: e.target.value || null }))}
              options={[
                { value: '', label: '-- Sin departamento fijo (Acceso general) --' },
                ...departamentos.map(d => ({ value: d.id, label: `${d.codigo} - ${d.nombre}` })),
              ]}
            />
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