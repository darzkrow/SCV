import React, { useState } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import {
  MessageSquare,
  Send,
  CheckCircle,
  XCircle,
  Settings,
  Phone,
  Smartphone,
} from 'lucide-react';
import { sendNotification, getNotificationConfig } from '../../api/notifications';
import type { NotificationConfig, NotificationResult } from '../../api/notifications';

export const NotificationsPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';

  // Formulario de envío
  const [to, setTo] = useState('');
  const [body, setBody] = useState('');
  const [preferWhatsapp, setPreferWhatsapp] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [result, setResult] = useState<NotificationResult | null>(null);

  // Config
  const [config, setConfig] = useState<NotificationConfig | null>(null);
  const [configLoading, setConfigLoading] = useState(false);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!to.trim() || !body.trim() || !sedeId) return;

    setIsSending(true);
    setResult(null);
    try {
      const res = await sendNotification(sedeId, {
        to: to.trim(),
        body: body.trim(),
        prefer_whatsapp: preferWhatsapp,
      });
      setResult(res);
    } catch (err: any) {
      setResult({
        channel: 'none',
        success: false,
        message_id: null,
        error: err?.response?.data?.error || err?.message || 'Error desconocido',
      });
    } finally {
      setIsSending(false);
    }
  };

  const handleLoadConfig = async () => {
    if (!sedeId) return;
    setConfigLoading(true);
    try {
      const cfg = await getNotificationConfig(sedeId);
      setConfig(cfg);
    } catch (err) {
      console.error('Error cargando config:', err);
    } finally {
      setConfigLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <MessageSquare className="w-6 h-6" style={{ color: 'var(--color-primary)' }} />
              Centro de Notificaciones
            </h2>
            <Badge variant="info">SMS / WhatsApp</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Envío parametrizable de mensajes con fallback automático WhatsApp → SMS. Configurable por proveedor.
          </p>
        </div>
        <Button
          variant="secondary"
          leftIcon={<Settings className="w-4 h-4" />}
          onClick={handleLoadConfig}
          isLoading={configLoading}
        >
          Ver Configuración
        </Button>
      </div>

      {/* Panel de Config */}
      {config && (
        <Card className="p-5" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
          <h3 className="text-sm font-bold mb-3" style={{ color: 'var(--color-text-primary)' }}>
            <Settings className="w-4 h-4 inline mr-1" /> Estado de Canales
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
            <div className="flex items-center gap-2">
              <span style={{ color: 'var(--color-text-secondary)' }}>WhatsApp (Alertas):</span>
              <Badge variant={config.alerts_enabled ? 'success' : 'neutral'}>
                {config.alerts_enabled ? 'HABILITADO' : 'DESHABILITADO'}
              </Badge>
            </div>
            <div className="flex items-center gap-2">
              <span style={{ color: 'var(--color-text-secondary)' }}>SMS:</span>
              <Badge variant={config.sms_enabled ? 'success' : 'neutral'}>
                {config.sms_enabled ? 'HABILITADO' : 'DESHABILITADO'}
              </Badge>
            </div>
            <div className="flex items-center gap-2">
              <span style={{ color: 'var(--color-text-secondary)' }}>Proveedor SMS:</span>
              <Badge variant="info">{config.sms_provider}</Badge>
            </div>
          </div>
        </Card>
      )}

      {/* Formulario de envío */}
      <Card style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <form onSubmit={handleSend} className="space-y-4">
          <h3 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
            <Send className="w-4 h-4 inline mr-1" /> Enviar Notificación
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Número Destino (E.164)"
              placeholder="+584121234567"
              value={to}
              onChange={(e) => setTo(e.target.value)}
              leftIcon={<Phone className="w-4 h-4" />}
              required
            />
            <div className="flex items-end gap-3">
              <label className="flex items-center gap-2 text-sm cursor-pointer" style={{ color: 'var(--color-text-secondary)' }}>
                <input
                  type="checkbox"
                  checked={preferWhatsapp}
                  onChange={(e) => setPreferWhatsapp(e.target.checked)}
                  className="rounded"
                />
                <Smartphone className="w-4 h-4" /> Preferir WhatsApp
              </label>
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="block text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--color-text-secondary)' }}>
              Mensaje
            </label>
            <textarea
              className="w-full h-24 p-3 rounded-lg border text-sm focus:ring-1 outline-none"
              style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}
              placeholder="Escriba el mensaje a enviar..."
              value={body}
              onChange={(e) => setBody(e.target.value)}
              required
            />
          </div>

          <div className="flex justify-end gap-2">
            <Button variant="primary" type="submit" isLoading={isSending} leftIcon={<Send className="w-4 h-4" />}>
              Enviar Notificación
            </Button>
          </div>
        </form>
      </Card>

      {/* Resultado */}
      {result && (
        <Card
          className="p-5"
          style={{
            backgroundColor: result.success ? 'var(--color-success-light)' : 'var(--color-danger-light)',
            borderColor: result.success ? 'var(--color-success)' : 'var(--color-danger)',
          }}
        >
          <div className="flex items-center gap-3">
            {result.success ? (
              <CheckCircle className="w-6 h-6" style={{ color: 'var(--color-success)' }} />
            ) : (
              <XCircle className="w-6 h-6" style={{ color: 'var(--color-danger)' }} />
            )}
            <div className="text-sm">
              <div className="font-bold" style={{ color: result.success ? 'var(--color-success)' : 'var(--color-danger)' }}>
                {result.success ? 'Notificación enviada con éxito' : 'Error al enviar la notificación'}
              </div>
              <div className="text-xs mt-1" style={{ color: 'var(--color-text-secondary)' }}>
                Canal: <strong>{result.channel}</strong>
                {result.message_id && <> · ID: <span className="font-mono">{result.message_id}</span></>}
                {result.error && <> · Error: {result.error}</>}
              </div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
};

export default NotificationsPage;
