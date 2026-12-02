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
  Shield,
  UserPlus,
  UserCheck,
  UserMinus,
  Edit,
  Trash2,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import {
  listUsuarios,
  listUsuarioSedes,
  createUsuarioSede,
  updateUsuarioSede,
  deleteUsuarioSede,
} from '../../api/users';
import type { Usuario, UsuarioSede, PaginatedResponseCustom } from '../../types';
import { format } from 'date-fns';
import { es } from 'date-fns/locale';

export const RolesPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';
  const [usuarios, setUsuarios] = useState<Array<Usuario & { roles: UsuarioSede[] }>>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [serverSearchTerm, setServerSearchTerm] = useState('');
  const [pagination, setPagination] = useState({ page: 1, page_size: 20, total: 0, total_pages: 1 });
  const [selectedUsuario, setSelectedUsuario] = useState<any>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState<UsuarioSede | null>(null);
  const [showDeleteModal, setShowDeleteModal] = useState<UsuarioSede | null>(null);
  const [creating, setCreating] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [newRoleData, setNewRoleData] = useState({ usuario_id: '', sede: '', rol: 'recepcion' });
  const [editRoleData, setEditRoleData] = useState({ rol: '' });
  const [sedes, setSedes] = useState<Array<{ id: string; codigo: string; nombre: string }>>([]);

  const fetchSedes = useCallback(async () => {
    if (!sedeId) return;
    try {
      const { listSedes } = await import('../../api/visitors');
      const resp = await listSedes(sedeId, { page_size: 200 });
      setSedes(resp.data || []);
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
        q: serverSearchTerm || undefined,
        page,
        page_size: pagination.page_size,
      });
      // Enriquecer con roles
      const usuariosConRoles = await Promise.all(
        resp.data.map(async (usuario) => {
          const rolesResp = await listUsuarioSedes(usuario.id);
          return { ...usuario, roles: rolesResp || [] };
        })
      );
      setUsuarios(usuariosConRoles);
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
  }, [pagination.page, pagination.page_size]);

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

  const handleCreateRole = async () => {
    if (!newRoleData.usuario_id || !newRoleData.sede) return;
    setCreating(true);
    try {
      await createUsuarioSede(newRoleData.usuario_id, {
        sede: newRoleData.sede,
        rol: newRoleData.rol,
      });
      await fetchUsuarios(pagination.page);
      setShowCreateModal(false);
      setNewRoleData({ usuario_id: '', sede: '', rol: 'recepcion' });
    } catch (err) {
      console.error('Error creando rol:', err);
    } finally {
      setCreating(false);
    }
  };

  const handleEditRole = async (rol: UsuarioSede) => {
    setUpdating(true);
    try {
      const res = await updateUsuarioSede(rol.usuario, rol.id, editRoleData);
      await fetchUsuarios(pagination.page);
      setShowEditModal(null);
    } catch (err) {
      console.error('Error actualizando rol:', err);
    } finally {
      setUpdating(false);
    }
  };

  const handleDeleteRole = async (rol: UsuarioSede) => {
    setDeleting(true);
    try {
      await deleteUsuarioSede(rol.usuario, rol.id);
      await fetchUsuarios(pagination.page);
      setShowDeleteModal(null);
    } catch (err) {
      console.error('Error eliminando rol:', err);
    } finally {
      setDeleting(false);
    }
  };

  const getRolVariant = (rol: string) => {
    switch (rol) {
      case 'admin_sede': return 'warning';
      case 'seguridad': return 'danger';
      case 'auditor_local': return 'info';
      case 'anfitrion': return 'neutral';
      default: return 'success';
    }
  };

  const getRolLabel = (rol: string) => {
    switch (rol) {
      case 'admin_sede': return 'Admin Sede';
      case 'recepcion': return 'Recepcion';
      case 'seguridad': return 'Seguridad';
      case 'auditor_local': return 'Auditor Local';
      case 'anfitrion': return 'Anfitrion';
      default: return rol;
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
              <Users className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Gestion de Roles por Sede
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'N/A'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Asignacion de roles especificos por sede para cada usuario del sistema.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" leftIcon={<Search className="w-4 h-4" />} onClick={() => fetchUsuarios(pagination.page)}>
            Actualizar
          </Button>
        </div>
      </div>

      {/* Filtros */}
      <Card className="p-4" style={{ borderColor: 'var(--color-border)' }}>
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="w-full sm:w-80">
            <Input
              placeholder="Buscar por usuario, email, nombre..."
              value={searchTerm}
              onChange={(e) => {
                const value = e.target.value;
                setSearchTerm(value);
                if (value.length >= 2 || value === '') {
                  setServerSearchTerm(value);
                  fetchUsuarios(1);
                }
              }}
              onKeyDown={(e) => e.key === 'Enter' && (setServerSearchTerm(e.currentTarget.value), fetchUsuarios(1))}
              leftIcon={<Search className="w-4 h-4" style={{ color: 'var(--color-text-tertiary)' }} />}
            />
          </div>
        </div>
        </Card>

        {/* Tabla de Usuarios con Roles */}
        <Card className="overflow-hidden p-0 shadow-sm" style={{ borderColor: 'var(--color-border)' }}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead style={{ backgroundColor: 'var(--color-surface)', borderBottom: '1px solid var(--color-border)' }}>
                <tr className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                  <th className="py-3.5 px-4">Usuario</th>
                  <th className="py-3.5 px-4">Email</th>
                  <th className="py-3.5 px-4">Rol Global</th>
                  <th className="py-3.5 px-4">Roles en Sedes</th>
                  <th className="py-3.5 px-4 w-24">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y" style={{ color: 'var(--color-text-primary)' }}>
                {loading ? (
                  <tr><td colSpan={5} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Cargando...</td></tr>
                ) : (
                  usuarios.length === 0 ? (
                    <tr><td colSpan={5} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>No hay usuarios registrados.</td></tr>
                  ) : (
                    usuarios.map((usuario) => (
                      <tr key={usuario.id} style={{ borderColor: 'var(--color-border)' }}>
                      <td className="py-3 px-4 text-xs font-semibold">{usuario.nombre_completo}</td>
                      <td className="py-3 px-4 text-xs font-mono text-slate-500">{usuario.email}</td>
                      <td className="py-3 px-4">
                        <Badge variant={getRolVariant(usuario.rol_global)} size="sm">{usuario.rol_global}</Badge>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex flex-wrap gap-1.5">
                          {usuario.roles.map((rol) => (
                            <span key={rol.id} className="inline-flex items-center gap-1">
                              <Badge variant={getRolVariant(rol.rol)} size="sm">
                                {getRolLabel(rol.rol)} @ {rol.sede_codigo}
                              </Badge>
                              <button
                                type="button"
                                onClick={() => { setEditRoleData({ rol: rol.rol }); setShowEditModal(rol); }}
                                className="p-0.5 rounded hover:bg-slate-200/60"
                                title={`Editar rol en ${rol.sede_codigo}`}
                                aria-label="Editar rol"
                              >
                                <Edit className="w-3 h-3" />
                              </button>
                              <button
                                type="button"
                                onClick={() => setShowDeleteModal(rol)}
                                className="p-0.5 rounded text-red-600 hover:bg-red-500/10"
                                title={`Eliminar rol en ${rol.sede_codigo}`}
                                aria-label="Eliminar rol"
                              >
                                <Trash2 className="w-3 h-3" />
                              </button>
                            </span>
                          ))}
                          {usuario.roles.length === 0 && (
                            <span className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>Sin roles asignados</span>
                          )}
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            leftIcon={<Plus className="w-3.5 h-3.5" />}
                            onClick={() => {
                              setNewRoleData({
                                usuario_id: usuario.id,
                                sede: sedes[0]?.id || '',
                                rol: 'recepcion',
                              });
                              setShowCreateModal(true);
                            }}
                            aria-label="Asignar rol"
                          />
                        </div>
                      </td>
                    </tr>
                  ))
                )
              )
            }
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

        {/* Modal Crear Rol */}
        <Modal isOpen={showCreateModal} onClose={() => setShowCreateModal(false)} title="Asignar Nuevo Rol" maxWidth="md">
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Usuario <span className="text-red-500">*</span></label>
              <Select value={newRoleData.usuario_id} onChange={(e) => setNewRoleData(prev => ({ ...prev, usuario_id: e.target.value }))} options={usuarios.map(u => ({ value: u.id, label: `${u.nombre_completo} (${u.username})` }))} required />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Sede <span className="text-red-500">*</span></label>
              <Select value={newRoleData.sede} onChange={(e) => setNewRoleData(prev => ({ ...prev, sede: e.target.value }))} options={sedes.map(s => ({ value: s.id, label: `${s.codigo} - ${s.nombre}` }))} required />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Rol <span className="text-red-500">*</span></label>
              <Select value={newRoleData.rol} onChange={(e) => setNewRoleData(prev => ({ ...prev, rol: e.target.value }))} options={[
                { value: 'admin_sede', label: 'Admin Sede' },
                { value: 'recepcion', label: 'Recepcion' },
                { value: 'seguridad', label: 'Seguridad' },
                { value: 'auditor_local', label: 'Auditor Local' },
                { value: 'anfitrion', label: 'Anfitrion' },
              ]} required />
            </div>
            <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <Button variant="secondary" onClick={() => setShowCreateModal(false)}>Cancelar</Button>
              <Button variant="primary" onClick={handleCreateRole} isLoading={creating}>Asignar Rol</Button>
            </div>
          </div>
        </Modal>

        {/* Modal Editar Rol */}
        <Modal isOpen={!!showEditModal} onClose={() => setShowEditModal(null)} title="Editar Rol" maxWidth="md">
          {showEditModal && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Usuario</label>
                <p className="font-semibold">{showEditModal.usuario_nombre} ({showEditModal.usuario_username})</p>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Sede</label>
                <p className="font-semibold">{showEditModal.sede_nombre} ({showEditModal.sede_codigo})</p>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1" style={{ color: 'var(--color-text-secondary)' }}>Nuevo Rol</label>
                <Select value={editRoleData.rol} onChange={(e) => setEditRoleData(prev => ({ ...prev, rol: e.target.value }))} options={[
                  { value: 'admin_sede', label: 'Admin Sede' },
                  { value: 'recepcion', label: 'Recepcion' },
                  { value: 'seguridad', label: 'Seguridad' },
                  { value: 'auditor_local', label: 'Auditor Local' },
                  { value: 'anfitrion', label: 'Anfitrion' },
                ]} />
              </div>
              <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                <Button variant="secondary" onClick={() => setShowEditModal(null)}>Cancelar</Button>
                <Button variant="primary" onClick={() => handleEditRole(showEditModal)} isLoading={updating}>Guardar</Button>
              </div>
            </div>
          )}
        </Modal>

        {/* Modal Eliminar Rol */}
        <Modal isOpen={!!showDeleteModal} onClose={() => setShowDeleteModal(null)} title="Eliminar Rol" maxWidth="md">
          {showDeleteModal && (
            <div className="space-y-4">
              <p style={{ color: 'var(--color-text-primary)' }}>
                Esta seguro de que desea eliminar el rol <strong>{getRolLabel(showDeleteModal.rol)}</strong> para <strong>{showDeleteModal.usuario_nombre}</strong> en <strong>{showDeleteModal.sede_nombre}</strong>?
              </p>
              <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                <Button variant="secondary" onClick={() => setShowDeleteModal(null)}>Cancelar</Button>
                <Button variant="danger" onClick={() => handleDeleteRole(showDeleteModal)} isLoading={deleting}>Eliminar</Button>
              </div>
            </div>
          )}
        </Modal>
      </div>
    );
  };

const getRolVariant = (rol: string) => {
  switch (rol) {
    case 'admin_sede': return 'warning';
    case 'seguridad': return 'danger';
    case 'auditor_local': return 'info';
    case 'anfitrion': return 'neutral';
    default: return 'success';
  }
};

const getRolLabel = (rol: string) => {
  switch (rol) {
    case 'admin_sede': return 'Admin Sede';
    case 'recepcion': return 'Recepcion';
    case 'seguridad': return 'Seguridad';
    case 'auditor_local': return 'Auditor Local';
    case 'anfitrion': return 'Anfitrion';
    default: return rol;
  }
};

export default RolesPage;