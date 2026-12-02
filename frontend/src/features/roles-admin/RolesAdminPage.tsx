import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { PERMISOS } from '../../config/permissions';
import { Card, Button, Badge, Input, Select, Modal } from '../../design-system';
import {
  Shield,
  Save,
  Plus,
  Users,
  CheckCircle,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';
import {
  listRolesPermisos,
  updateRolPermiso,
  createRolPermiso,
  listUsuarios,
  listUsuarioSedes,
  updateUsuarioSede,
  type RolPermisoItem,
} from '../../api/users';
import type { Usuario, UsuarioSede } from '../../types';

export const RolesAdminPage: React.FC = () => {
  const { user } = useAuthStore();
  const isSuperAdmin = user?.rol_global === 'super_admin';

  const [tab, setTab] = useState<'roles' | 'usuarios'>('roles');
  const [roles, setRoles] = useState<RolPermisoItem[]>([]);
  const [selectedRolId, setSelectedRolId] = useState<string>('');
  const [draftPermisos, setDraftPermisos] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null);
  const [filtroPermiso, setFiltroPermiso] = useState('');

  // Modal nuevo rol
  const [showNewRol, setShowNewRol] = useState(false);
  const [newRolForm, setNewRolForm] = useState({ rol: '', nombre_display: '', descripcion: '' });

  // Tab 2: Excepciones por usuario en sede
  const [usuarios, setUsuarios] = useState<Usuario[]>([]);
  const [selectedUserId, setSelectedUserId] = useState('');
  const [userSedes, setUserSedes] = useState<UsuarioSede[]>([]);
  const [selectedUsId, setSelectedUsId] = useState('');
  const [extraDraft, setExtraDraft] = useState<string[]>([]);
  const [denegadosDraft, setDenegadosDraft] = useState<string[]>([]);

  const showNotice = (type: 'ok' | 'err', msg: string) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 4000);
  };

  const fetchRoles = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listRolesPermisos();
      const list = Array.isArray(data) ? data : [];
      setRoles(list);
      if (list.length > 0 && !selectedRolId) {
        setSelectedRolId(list[0].id);
        setDraftPermisos(list[0].permisos || []);
      }
    } catch (err: any) {
      showNotice('err', err?.response?.data?.error?.message || 'Error cargando roles desde el servidor.');
    } finally {
      setLoading(false);
    }
  }, [selectedRolId]);

  useEffect(() => {
    if (isSuperAdmin) {
      fetchRoles();
      listUsuarios({ page_size: 100 })
        .then((res) => setUsuarios(res.data || []))
        .catch(() => {});
    }
  }, [isSuperAdmin, fetchRoles]);

  const selectedRol = useMemo(
    () => roles.find((r) => r.id === selectedRolId) || null,
    [roles, selectedRolId]
  );

  const handleSelectRol = (rolItem: RolPermisoItem) => {
    setSelectedRolId(rolItem.id);
    setDraftPermisos([...(rolItem.permisos || [])]);
  };

  const toggleRolPermiso = (perm: string) => {
    setDraftPermisos((prev) =>
      prev.includes(perm) ? prev.filter((p) => p !== perm) : [...prev, perm]
    );
  };

  const handleSaveRol = async () => {
    if (!selectedRol) return;
    setSaving(true);
    try {
      const updated = await updateRolPermiso(selectedRol.id, { permisos: draftPermisos });
      setRoles((prev) => prev.map((r) => (r.id === selectedRol.id ? updated : r)));
      setSelectedRolId(updated.id);
      setDraftPermisos(updated.permisos || []);
      showNotice('ok', `Permisos del rol "${updated.nombre_display}" guardados en base de datos.`);
    } catch (err: any) {
      showNotice('err', err?.response?.data?.error?.message || 'Error guardando permisos del rol.');
    } finally {
      setSaving(false);
    }
  };

  const handleCreateRol = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRolForm.rol.trim() || !newRolForm.nombre_display.trim()) return;
    setSaving(true);
    try {
      const created = await createRolPermiso({
        rol: newRolForm.rol.trim().toLowerCase().replace(/\s+/g, '_'),
        nombre_display: newRolForm.nombre_display.trim(),
        descripcion: newRolForm.descripcion.trim(),
        permisos: ['dashboard.ver', 'visitantes.ver'],
      });
      setRoles((prev) => [...prev, created]);
      setSelectedRolId(created.id);
      setDraftPermisos(created.permisos || []);
      setShowNewRol(false);
      setNewRolForm({ rol: '', nombre_display: '', descripcion: '' });
      showNotice('ok', `Rol "${created.nombre_display}" creado correctamente.`);
    } catch (err: any) {
      showNotice('err', err?.response?.data?.error?.message || 'No se pudo crear el rol.');
    } finally {
      setSaving(false);
    }
  };

  // Cargar sedes de usuario seleccionado en Tab 2
  const handleSelectUser = async (uid: string) => {
    setSelectedUserId(uid);
    setSelectedUsId('');
    setUserSedes([]);
    if (!uid) return;
    try {
      const list = await listUsuarioSedes(uid);
      const arr = Array.isArray(list) ? list : [];
      setUserSedes(arr);
      if (arr.length > 0) {
        setSelectedUsId(arr[0].id);
        setExtraDraft((arr[0] as any).permisos_extra || []);
        setDenegadosDraft((arr[0] as any).permisos_denegados || []);
      }
    } catch {
      showNotice('err', 'Error cargando sedes del usuario.');
    }
  };

  const selectedUs = useMemo(
    () => userSedes.find((us) => us.id === selectedUsId) || null,
    [userSedes, selectedUsId]
  );

  const handleSaveUserOverrides = async () => {
    if (!selectedUserId || !selectedUs) return;
    setSaving(true);
    try {
      const updated = await updateUsuarioSede(selectedUserId, selectedUs.id, {
        permisos_extra: extraDraft,
        permisos_denegados: denegadosDraft,
      });
      setUserSedes((prev) => prev.map((us) => (us.id === updated.id ? updated : us)));
      showNotice('ok', `Excepciones guardadas para el usuario en ${selectedUs.sede_codigo}.`);
    } catch (err: any) {
      showNotice('err', err?.response?.data?.error?.message || 'Error guardando excepciones del usuario.');
    } finally {
      setSaving(false);
    }
  };

  const permisosAgrupados = useMemo(() => {
    const q = filtroPermiso.trim().toLowerCase();
    return Object.entries(PERMISOS).reduce((acc, [key, label]) => {
      if (q && !key.toLowerCase().includes(q) && !label.toLowerCase().includes(q)) return acc;
      const cat = key.split('.')[0];
      if (!acc[cat]) acc[cat] = [];
      acc[cat].push({ permiso: key, label });
      return acc;
    }, {} as Record<string, Array<{ permiso: string; label: string }>>);
  }, [filtroPermiso]);

  if (!isSuperAdmin) {
    return (
      <Card className="p-8 text-center">
        <p className="text-sm font-semibold text-red-600">Acceso restringido a Super Administrador.</p>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <Shield className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Roles y Permisos Parametrizables
            </h2>
            <Badge variant="info">RBAC en Base de Datos</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Personaliza los permisos por rol y define excepciones individuales (+ Extra / - Denegado) por usuario y sede.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={fetchRoles}>
            Actualizar
          </Button>
          <Button variant="primary" size="sm" leftIcon={<Plus className="w-4 h-4" />} onClick={() => setShowNewRol(true)}>
            Nuevo Rol
          </Button>
        </div>
      </div>

      {toast && (
        <div
          className={`p-3 rounded-xl border text-xs font-medium flex items-center gap-2 ${
            toast.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-red-50 border-red-200 text-red-700'
          }`}
        >
          {toast.type === 'ok' ? <CheckCircle className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
          <span>{toast.msg}</span>
        </div>
      )}

      <div className="flex gap-2">
        <Button variant={tab === 'roles' ? 'primary' : 'outline'} size="sm" onClick={() => setTab('roles')}>
          <Shield className="w-4 h-4 mr-1.5" /> Plantillas de Roles
        </Button>
        <Button variant={tab === 'usuarios' ? 'primary' : 'outline'} size="sm" onClick={() => setTab('usuarios')}>
          <Users className="w-4 h-4 mr-1.5" /> Excepciones por Usuario
        </Button>
      </div>

      {tab === 'roles' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card className="lg:col-span-4 space-y-2">
            <h3 className="text-sm font-bold text-slate-800 mb-2">Roles Configurados ({roles.length})</h3>
            {loading ? (
              <p className="text-xs text-slate-400">Cargando roles...</p>
            ) : (
              roles.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => handleSelectRol(r)}
                  className={`w-full text-left p-3 rounded-xl border transition-colors ${
                    r.id === selectedRolId
                      ? 'bg-blue-50 border-blue-400 text-blue-950'
                      : 'bg-white border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm">{r.nombre_display}</span>
                    <Badge variant="neutral" size="sm">{(r.permisos || []).length}</Badge>
                  </div>
                  <div className="text-[11px] font-mono text-slate-500">{r.rol}</div>
                </button>
              ))
            )}
          </Card>

          <Card className="lg:col-span-8 space-y-4">
            {selectedRol ? (
              <>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b pb-3">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">{selectedRol.nombre_display}</h3>
                    <p className="text-xs text-slate-500">{selectedRol.descripcion || selectedRol.rol}</p>
                  </div>
                  <Button
                    variant="primary"
                    size="sm"
                    leftIcon={<Save className="w-4 h-4" />}
                    onClick={handleSaveRol}
                    isLoading={saving}
                  >
                    Guardar Cambios
                  </Button>
                </div>

                <Input
                  placeholder="Filtrar permiso (ej. visitantes, carnets, crear...)"
                  value={filtroPermiso}
                  onChange={(e) => setFiltroPermiso(e.target.value)}
                />

                <div className="space-y-4 max-h-[520px] overflow-y-auto pr-1">
                  {Object.entries(permisosAgrupados).map(([cat, items]) => (
                    <div key={cat} className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                      <div className="text-xs font-bold uppercase tracking-wider text-slate-600">{cat}</div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {items.map(({ permiso, label }) => {
                          const checked = draftPermisos.includes(permiso);
                          return (
                            <label
                              key={permiso}
                              className="flex items-start gap-2 p-2 rounded-lg bg-white border border-slate-200 cursor-pointer hover:border-blue-300 text-xs"
                            >
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() => toggleRolPermiso(permiso)}
                                className="mt-0.5 rounded text-blue-600"
                              />
                              <div>
                                <div className="font-semibold text-slate-800">{label}</div>
                                <div className="font-mono text-[10px] text-slate-400">{permiso}</div>
                              </div>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="text-xs text-slate-400">Seleccione un rol para editar sus permisos.</p>
            )}
          </Card>
        </div>
      ) : (
        <Card className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select
              label="Seleccionar Usuario"
              value={selectedUserId}
              onChange={(val) => handleSelectUser(val)}
              options={[
                { value: '', label: '-- Seleccione un usuario --' },
                ...usuarios.map((u) => ({
                  value: u.id,
                  label: `${u.username} — ${u.nombre_completo || u.email}`,
                })),
              ]}
            />
            <Select
              label="Sede Asignada (Rol Base)"
              value={selectedUsId}
              onChange={(val) => {
                setSelectedUsId(val);
                const found = userSedes.find((x) => x.id === val);
                setExtraDraft((found as any)?.permisos_extra || []);
                setDenegadosDraft((found as any)?.permisos_denegados || []);
              }}
              options={
                userSedes.length > 0
                  ? userSedes.map((us) => ({
                      value: us.id,
                      label: `${us.sede_codigo} - ${us.sede_nombre} (Rol: ${us.rol})`,
                    }))
                  : [{ value: '', label: 'Sin sedes asignadas' }]
              }
            />
          </div>

          {selectedUs && (
            <>
              <div className="flex items-center justify-between border-t pt-3">
                <p className="text-xs text-slate-600">
                  Rol base: <strong className="font-mono">{selectedUs.rol}</strong> · Extra:{' '}
                  <strong className="text-emerald-700">+{extraDraft.length}</strong> · Denegados:{' '}
                  <strong className="text-red-700">-{denegadosDraft.length}</strong>
                </p>
                <Button
                  variant="primary"
                  size="sm"
                  leftIcon={<Save className="w-4 h-4" />}
                  onClick={handleSaveUserOverrides}
                  isLoading={saving}
                >
                  Guardar Excepciones
                </Button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-[460px] overflow-y-auto">
                {Object.entries(PERMISOS).map(([perm, label]) => {
                  const isExtra = extraDraft.includes(perm);
                  const isDenied = denegadosDraft.includes(perm);
                  return (
                    <div
                      key={perm}
                      className="flex items-center justify-between p-2.5 rounded-lg border border-slate-200 bg-slate-50 text-xs"
                    >
                      <div className="pr-2">
                        <div className="font-semibold text-slate-800">{label}</div>
                        <div className="font-mono text-[10px] text-slate-400">{perm}</div>
                      </div>
                      <div className="flex gap-1.5 flex-shrink-0">
                        <button
                          type="button"
                          onClick={() => {
                            setDenegadosDraft((prev) => prev.filter((p) => p !== perm));
                            setExtraDraft((prev) => (isExtra ? prev.filter((p) => p !== perm) : [...prev, perm]));
                          }}
                          className={`px-2 py-1 rounded text-[11px] font-bold border ${
                            isExtra
                              ? 'bg-emerald-600 text-white border-emerald-600'
                              : 'bg-white text-slate-600 border-slate-300'
                          }`}
                        >
                          + Extra
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setExtraDraft((prev) => prev.filter((p) => p !== perm));
                            setDenegadosDraft((prev) => (isDenied ? prev.filter((p) => p !== perm) : [...prev, perm]));
                          }}
                          className={`px-2 py-1 rounded text-[11px] font-bold border ${
                            isDenied
                              ? 'bg-red-600 text-white border-red-600'
                              : 'bg-white text-slate-600 border-slate-300'
                          }`}
                        >
                          - Denegar
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </Card>
      )}

      <Modal isOpen={showNewRol} onClose={() => setShowNewRol(false)} title="Crear Rol Personalizado">
        <form onSubmit={handleCreateRol} className="space-y-4">
          <Input
            label="Código Técnico (ej. recepcion_nocturna)"
            uppercase={false}
            value={newRolForm.rol}
            onChange={(e) => setNewRolForm((f) => ({ ...f, rol: e.target.value }))}
            required
          />
          <Input
            label="Nombre Visible"
            uppercase={false}
            value={newRolForm.nombre_display}
            onChange={(e) => setNewRolForm((f) => ({ ...f, nombre_display: e.target.value }))}
            required
          />
          <Input
            label="Descripción"
            uppercase={false}
            value={newRolForm.descripcion}
            onChange={(e) => setNewRolForm((f) => ({ ...f, descripcion: e.target.value }))}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" type="button" onClick={() => setShowNewRol(false)}>
              Cancelar
            </Button>
            <Button variant="primary" type="submit" isLoading={saving}>
              Crear Rol
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

export default RolesAdminPage;
