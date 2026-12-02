import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { Select } from '../../components/ui/Select';
import {
  Building2,
  Edit,
  Shield,
  Globe,
  Key,
  RefreshCw,
} from 'lucide-react';
import { apiClient } from '../../api/client';
import type { Organizacion, OrganizacionConfig } from '../../types';
import { swalError, swalSuccess } from '../../utils/swal';

export const OrganizationPage: React.FC = () => {
  const { sedeActiva, accessToken, isAuthenticated } = useAuthStore();
  const user = useAuthStore.getState().user;
  const isSuperAdmin = user?.rol_global === 'super_admin';

  const [org, setOrg] = useState<Organizacion | null>(null);
  const [config, setConfig] = useState<OrganizacionConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const [activeSection, setActiveSection] = useState<'branding' | 'dominio' | 'legal' | 'retencion' | 'limites' | 'integraciones'>('branding');

  // Formulario config
  const [configForm, setConfigForm] = useState<Partial<OrganizacionConfig>>({});

  const fetchData = useCallback(async () => {
    if (!accessToken || !isAuthenticated) {
      console.warn('No auth token available, skipping organization fetch');
      setLoading(false);
      return;
    }

    try {
      const [orgRes, configRes] = await Promise.all([
        apiClient.get('/organizacion/'),
        apiClient.get('/organizacion/config/'),
      ]);
      setOrg(orgRes.data);
      setConfig(configRes.data);
      setConfigForm(configRes.data || {});
    } catch (err) {
      console.error('Error cargando organización:', err);
    } finally {
      setLoading(false);
    }
  }, [accessToken, isAuthenticated]);

  useEffect(() => {
    if (accessToken && isAuthenticated) {
      fetchData();
    } else {
      setLoading(false);
    }
  }, [fetchData, accessToken, isAuthenticated]);

  const [jsonDrafts, setJsonDrafts] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!config) return;
    setJsonDrafts({
      tipos_documento_validos: JSON.stringify(config.tipos_documento_validos || {}, null, 2),
      regex_documento_por_tipo: JSON.stringify(config.regex_documento_por_tipo || {}, null, 2),
      prefijos_telefono_permitidos: JSON.stringify(config.prefijos_telefono_permitidos || [], null, 2),
      webhook_urls: JSON.stringify(config.webhook_urls || {}, null, 2),
      api_keys_externas: JSON.stringify(config.api_keys_externas || {}, null, 2),
    });
  }, [config]);

  const handleJsonChange = (field: string, raw: string) => {
    setJsonDrafts(prev => ({ ...prev, [field]: raw }));
    try {
      const parsed = JSON.parse(raw);
      setConfigForm(prev => ({ ...prev, [field]: parsed }));
    } catch {
      // Permite editar JSON parcial sin lanzar excepción
    }
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    try {
      const payload: Record<string, any> = { ...configForm };
      for (const field of ['tipos_documento_validos', 'regex_documento_por_tipo', 'prefijos_telefono_permitidos', 'webhook_urls', 'api_keys_externas']) {
        if (jsonDrafts[field] !== undefined) {
          payload[field] = JSON.parse(jsonDrafts[field] || (field === 'prefijos_telefono_permitidos' ? '[]' : '{}'));
        }
      }
      await apiClient.patch('/organizacion/config/', payload);
      setConfig(prev => prev ? { ...prev, ...payload } : null);
      setSaveMsg('Configuración guardada correctamente.');
      swalSuccess('Configuración guardada', 'Los cambios institucionales se aplicaron correctamente.');
    } catch (err) {
      console.error('Error guardando config:', err);
      setSaveMsg('Error al guardar la configuración (verifique que los campos JSON sean válidos).');
      swalError('Error', 'No se pudo guardar la configuración. Verifique que los campos JSON sean válidos.');
    } finally {
      setSaving(false);
    }
  };

  const sections = [
    { id: 'branding' as const, label: 'Branding', icon: <Shield className="w-4 h-4" /> },
    { id: 'dominio' as const, label: 'Dominio', icon: <Globe className="w-4 h-4" /> },
    { id: 'legal' as const, label: 'Legal', icon: <Shield className="w-4 h-4" /> },
    { id: 'retencion' as const, label: 'Retención', icon: <Key className="w-4 h-4" /> },
    { id: 'limites' as const, label: 'Límites', icon: <Key className="w-4 h-4" /> },
    { id: 'integraciones' as const, label: 'Integraciones', icon: <Key className="w-4 h-4" /> },
  ];

  if (loading) {
    return (
      <div className="space-y-6">
        <Card className="p-8 text-center">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto"></div>
          <p className="mt-2" style={{ color: 'var(--color-text-tertiary)' }}>Cargando organización...</p>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <Building2 className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Organización
            </h2>
            <Badge variant="info">{org?.nombre || 'N/A'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Configuración global de la organización (solo Super Admin)
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={fetchData} isLoading={loading}>
            Actualizar
          </Button>
        </div>
      </div>

      {org && (
        <Card className="p-6" style={{ borderColor: 'var(--color-border)' }}>
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div className="sm:col-span-2">
              <dt className="text-xs font-medium" style={{ color: 'var(--color-text-tertiary)' }}>Nombre</dt>
              <dd className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>{org.nombre}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium" style={{ color: 'var(--color-text-tertiary)' }}>RIF</dt>
              <dd style={{ color: 'var(--color-text-primary)' }}>{org.rif}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium" style={{ color: 'var(--color-text-tertiary)' }}>Estado</dt>
              <dd>
                <Badge variant={org.activa ? 'success' : 'danger'}>{org.activa ? 'Activa' : 'Inactiva'}</Badge>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium" style={{ color: 'var(--color-text-tertiary)' }}>Creada</dt>
              <dd style={{ color: 'var(--color-text-secondary)' }}>{org.creado_en ? new Date(org.creado_en).toLocaleDateString('es-VE') : '—'}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium" style={{ color: 'var(--color-text-tertiary)' }}>Actualizada</dt>
              <dd style={{ color: 'var(--color-text-secondary)' }}>{org.actualizado_en ? new Date(org.actualizado_en).toLocaleDateString('es-VE') : '—'}</dd>
            </div>
          </dl>
        </Card>
      )}

      {/* Config Tabs - Solo Super Admin */}
      {isSuperAdmin && config && (
        <div className="space-y-4">
          {saveMsg && (
            <div className="p-3 rounded-xl border text-xs font-medium" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}>
              {saveMsg}
            </div>
          )}
          <div className="flex flex-wrap gap-1 p-1 bg-slate-100 rounded-xl" style={{ backgroundColor: 'var(--color-surface)' }}>
            {sections.map(s => (
              <button
                key={s.id}
                onClick={() => setActiveSection(s.id)}
                className={`px-4 py-2 text-sm font-medium rounded-lg transition-colors flex items-center gap-2 ${
                  activeSection === s.id
                    ? 'bg-white text-primary shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {s.icon} {s.label}
              </button>
            ))}
          </div>

          <Card className="p-6" style={{ borderColor: 'var(--color-border)' }}>
            {activeSection === 'branding' && (
              <form onSubmit={handleSaveConfig} className="space-y-6">
                <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Branding</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input label="Nombre Corto" value={configForm.nombre_corto || ''} onChange={e => setConfigForm(prev => ({ ...prev, nombre_corto: e.target.value }))} />
                  <Input label="Nombre Completo" value={configForm.nombre_completo || ''} onChange={e => setConfigForm(prev => ({ ...prev, nombre_completo: e.target.value }))} />
                  <Input label="Logo URL" value={configForm.logo_url || ''} onChange={e => setConfigForm(prev => ({ ...prev, logo_url: e.target.value }))} />
                  <Input label="Favicon URL" value={configForm.favicon_url || ''} onChange={e => setConfigForm(prev => ({ ...prev, favicon_url: e.target.value }))} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <Input label="Color Primario" value={configForm.color_primario || ''} onChange={e => setConfigForm(prev => ({ ...prev, color_primario: e.target.value }))} />
                  <Input label="Color Secundario" value={configForm.color_secundario || ''} onChange={e => setConfigForm(prev => ({ ...prev, color_secundario: e.target.value }))} />
                  <Input label="Color Acento" value={configForm.color_acento || ''} onChange={e => setConfigForm(prev => ({ ...prev, color_acento: e.target.value }))} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <Input label="Color Fondo" value={configForm.color_fondo || ''} onChange={e => setConfigForm(prev => ({ ...prev, color_fondo: e.target.value }))} />
                  <Input label="Color Texto" value={configForm.color_texto || ''} onChange={e => setConfigForm(prev => ({ ...prev, color_texto: e.target.value }))} />
                  <Input label="Fuente URL" value={configForm.fuente_url || ''} onChange={e => setConfigForm(prev => ({ ...prev, fuente_url: e.target.value }))} />
                </div>
                <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                  <Button variant="secondary" type="button" onClick={() => setConfigForm(config || {})}>Resetear</Button>
                  <Button variant="primary" type="submit" isLoading={saving}>Guardar Branding</Button>
                </div>
              </form>
            )}

            {activeSection === 'dominio' && (
              <form onSubmit={handleSaveConfig} className="space-y-6">
                <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Dominio Personalizado</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input label="Dominio Personalizado" value={configForm.dominio_personalizado || ''} onChange={e => setConfigForm(prev => ({ ...prev, dominio_personalizado: e.target.value }))} placeholder="visitantes.miorg.edu.ve" />
                  <Input label="Subdominio Default" value={configForm.subdominio_default || ''} onChange={e => setConfigForm(prev => ({ ...prev, subdominio_default: e.target.value }))} placeholder="mi-sede" />
                </div>
                <p className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>Requiere DNS CNAME apuntando a la plataforma + certificado TLS.</p>
                <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                  <Button variant="primary" type="submit" isLoading={saving}>Guardar Dominio</Button>
                </div>
              </form>
            )}

            {activeSection === 'legal' && (
              <form onSubmit={handleSaveConfig} className="space-y-6">
                <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Legal / Compliance</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Select label="País (ISO)" value={configForm.pais_codigo_iso || 'VE'} onChange={e => setConfigForm(prev => ({ ...prev, pais_codigo_iso: e.target.value }))} options={[
                    { value: 'VE', label: 'Venezuela (VE)' },
                    { value: 'CO', label: 'Colombia (CO)' },
                    { value: 'PE', label: 'Perú (PE)' },
                    { value: 'MX', label: 'México (MX)' },
                    { value: 'AR', label: 'Argentina (AR)' },
                    { value: 'CL', label: 'Chile (CL)' },
                    { value: 'EC', label: 'Ecuador (EC)' },
                  ]} />
                  <Input label="Zona Horaria" value={configForm.zona_horaria_default || ''} onChange={e => setConfigForm(prev => ({ ...prev, zona_horaria_default: e.target.value }))} />
                  <Select label="Idioma Default" value={configForm.idioma_default || 'es-VE'} onChange={e => setConfigForm(prev => ({ ...prev, idioma_default: e.target.value }))} options={[
                    { value: 'es-VE', label: 'Español (Venezuela)' },
                    { value: 'es-ES', label: 'Español (España)' },
                    { value: 'en-US', label: 'English (US)' },
                    { value: 'pt-BR', label: 'Portugués (Brasil)' },
                  ]} />
                  <div className="flex items-center gap-2">
                    <input type="checkbox" id="formato_12h" checked={configForm.formato_hora_12h} onChange={e => setConfigForm(prev => ({ ...prev, formato_hora_12h: e.target.checked }))} />
                    <label htmlFor="formato_12h">Formato 12 horas</label>
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input uppercase={false} label="Tipos Documento (JSON)" value={jsonDrafts.tipos_documento_validos ?? JSON.stringify(configForm.tipos_documento_validos || {}, null, 2)} onChange={e => handleJsonChange('tipos_documento_validos', e.target.value)} />
                  <Input uppercase={false} label="Regex por Tipo (JSON)" value={jsonDrafts.regex_documento_por_tipo ?? JSON.stringify(configForm.regex_documento_por_tipo || {}, null, 2)} onChange={e => handleJsonChange('regex_documento_por_tipo', e.target.value)} />
                </div>
                <Input uppercase={false} label="Prefijos Teléfono (JSON)" value={jsonDrafts.prefijos_telefono_permitidos ?? JSON.stringify(configForm.prefijos_telefono_permitidos || [], null, 2)} onChange={e => handleJsonChange('prefijos_telefono_permitidos', e.target.value)} />
                <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                  <Button variant="primary" type="submit" isLoading={saving}>Guardar Legal</Button>
                </div>
              </form>
            )}

            {activeSection === 'retencion' && (
              <form onSubmit={handleSaveConfig} className="space-y-6">
                <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Retención de Datos</h3>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <Input type="number" label="Fotos (días)" value={configForm.retencion_fotos_dias || 365} onChange={e => setConfigForm(prev => ({ ...prev, retencion_fotos_dias: parseInt(e.target.value) }))} />
                  <Input type="number" label="Visitas (días)" value={configForm.retencion_visitas_dias || 2555} onChange={e => setConfigForm(prev => ({ ...prev, retencion_visitas_dias: parseInt(e.target.value) }))} />
                  <Input type="number" label="Auditoría (días)" value={configForm.retencion_auditoria_dias || 2555} onChange={e => setConfigForm(prev => ({ ...prev, retencion_auditoria_dias: parseInt(e.target.value) }))} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input type="number" label="Novedades (días)" value={configForm.retencion_novedades_dias || 1095} onChange={e => setConfigForm(prev => ({ ...prev, retencion_novedades_dias: parseInt(e.target.value) }))} />
                  <div className="flex items-center gap-2">
                    <input type="checkbox" id="anonimizar" checked={configForm.anonimizar_despues_retencion} onChange={e => setConfigForm(prev => ({ ...prev, anonimizar_despues_retencion: e.target.checked }))} />
                    <label htmlFor="anonimizar">Anonimizar después de retención</label>
                  </div>
                </div>
                <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                  <Button variant="primary" type="submit" isLoading={saving}>Guardar Retención</Button>
                </div>
              </form>
            )}

            {activeSection === 'limites' && (
              <form onSubmit={handleSaveConfig} className="space-y-6">
                <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Límites Operativos</h3>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <Input type="number" label="Máx Visitas/Día/Sede" value={configForm.max_visitas_dia_por_sede || 1000} onChange={e => setConfigForm(prev => ({ ...prev, max_visitas_dia_por_sede: parseInt(e.target.value) }))} />
                  <Input type="number" label="Máx Carnets/Sede" value={configForm.max_carnets_por_sede || 500} onChange={e => setConfigForm(prev => ({ ...prev, max_carnets_por_sede: parseInt(e.target.value) }))} />
                  <Input type="number" label="Tiempo Gracia Alerta (min)" value={configForm.tiempo_gracia_alerta_minutos || 60} onChange={e => setConfigForm(prev => ({ ...prev, tiempo_gracia_alerta_minutos: parseInt(e.target.value) }))} />
                </div>
                <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                  <Button variant="primary" type="submit" isLoading={saving}>Guardar Límites</Button>
                </div>
              </form>
            )}

            {activeSection === 'integraciones' && (
              <form onSubmit={handleSaveConfig} className="space-y-6">
                <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Integraciones</h3>
                <Input uppercase={false} label="Webhook URLs (JSON)" value={jsonDrafts.webhook_urls ?? JSON.stringify(configForm.webhook_urls || {}, null, 2)} onChange={e => handleJsonChange('webhook_urls', e.target.value)} />
                <Input uppercase={false} label="API Keys Externas (JSON)" value={jsonDrafts.api_keys_externas ?? JSON.stringify(configForm.api_keys_externas || {}, null, 2)} onChange={e => handleJsonChange('api_keys_externas', e.target.value)} />
                <p className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>Las API Keys se almacenan cifradas.</p>
                <div className="flex justify-end gap-2 pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
                  <Button variant="primary" type="submit" isLoading={saving}>Guardar Integraciones</Button>
                </div>
              </form>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};

export default OrganizationPage;