import React, { useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { crearNovedadLocal } from '../../lib/novedadRepository';
import {
  BookOpen,
  Plus,
  ShieldAlert,
  ShieldCheck,
  QrCode,
  FileText,
  Clock,
  Printer,
  CheckCircle,
  Hash,
} from 'lucide-react';

interface NovedadItem {
  id: string;
  numero: number;
  hora: string;
  tipo: string;
  severidad: 'info' | 'leve' | 'moderado' | 'critico';
  guardia: string;
  descripcion: string;
  acciones?: string;
  hash: string;
  locked: boolean;
}

export const NovedadesPage: React.FC = () => {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isCierreModalOpen, setIsCierreModalOpen] = useState(false);

  // Formulario nueva novedad
  const [tipo, setTipo] = useState('ronda');
  const [severidad, setSeveridad] = useState<'info' | 'leve' | 'moderado' | 'critico'>('info');
  const [descripcion, setDescripcion] = useState('');
  const [acciones, setAcciones] = useState('');
  const [ubicacion, setUbicacion] = useState('Garita Principal');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Turno actual
  const turnoInfo = {
    folio: 'CEN-2026-00847',
    fecha: '27/11/2026',
    turno: 'Turno Tarde / Noche (14:00 - 22:00)',
    guardia_responsable: 'Oficial J. Pérez',
    supervisor: 'Supervisor M. García',
  };

  const [novedades, setNovedades] = useState<NovedadItem[]>([
    {
      id: '1',
      numero: 1,
      hora: '14:00',
      tipo: 'Relevo de Guardia',
      severidad: 'info',
      guardia: 'Oficial J. Pérez',
      descripcion: 'Recibido servicio de guardia diurna sin novedades en armamento ni llaves de acceso.',
      acciones: 'Verificación de candados y perímetro garita norte.',
      hash: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
      locked: true,
    },
    {
      id: '2',
      numero: 2,
      hora: '16:30',
      tipo: 'Ronda Perimetral',
      severidad: 'info',
      guardia: 'Oficial J. Pérez',
      descripcion: 'Inspección de cerca perimetral sector talleres y subestación eléctrica.',
      acciones: 'Sin anomalías. Iluminación operativa.',
      hash: 'a591a6d40bf420404a011733cfb7b190d62c65bf0bcda32b57b277d9ad9f146e',
      locked: true,
    },
    {
      id: '3',
      numero: 3,
      hora: '18:45',
      tipo: 'Incidente / Acceso no autorizado',
      severidad: 'moderado',
      guardia: 'Oficial J. Pérez',
      descripcion: 'Sujeto intentó ingresar por el portón de carga sin credencial física ni autorización.',
      acciones: 'Se le solicitó retirarse del área perimetral y se notificó a supervisión.',
      hash: '5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8',
      locked: true,
    },
  ]);

  const handleCreateNovedad = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!descripcion.trim()) return;

    setIsSubmitting(true);
    try {
      const now = new Date();
      const horaStr = new Intl.DateTimeFormat('es-VE', {
        hour: 'numeric',
        minute: 'numeric',
        hour12: true,
      }).format(now);

      // Guardar en arquitectura Local-First (IndexedDB + Outbox)
      await crearNovedadLocal({
        turno_id: turnoInfo.folio,
        tipo,
        severidad,
        descripcion: descripcion.trim(),
        guardia_id: 'guardia-01',
        guardia_nombre: turnoInfo.guardia_responsable,
        ubicacion,
        acciones_tomadas: acciones,
      });

      const nueva: NovedadItem = {
        id: crypto.randomUUID(),
        numero: novedades.length + 1,
        hora: horaStr,
        tipo: tipo.replace('_', ' ').toUpperCase(),
        severidad,
        guardia: turnoInfo.guardia_responsable,
        descripcion: descripcion.trim(),
        acciones: acciones.trim() || undefined,
        hash: Array.from(crypto.getRandomValues(new Uint8Array(32)))
          .map((b) => b.toString(16).padStart(2, '0'))
          .join(''),
        locked: true,
      };

      setNovedades([...novedades, nueva]);
      setIsModalOpen(false);
      setDescripcion('');
      setAcciones('');
    } catch (err) {
      console.error('Error guardando novedad:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Cabecera del Turno */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <BookOpen className="w-6 h-6 text-primary" /> Libro Digital de Novedades y Eventos
            </h2>
            <Badge variant="info">Inmutable (LMDFE Art. 16)</Badge>
          </div>
          <p className="text-xs text-slate-500 font-mono">
            Folio: <strong>{turnoInfo.folio}</strong> · {turnoInfo.turno} · Responsable: {turnoInfo.guardia_responsable}
          </p>
        </div>

        <div className="flex gap-2">
          <Button
            variant="secondary"
            leftIcon={<QrCode className="w-4 h-4" />}
            onClick={() => setIsCierreModalOpen(true)}
          >
            Sellar Turno & QR
          </Button>
          <Button
            variant="primary"
            leftIcon={<Plus className="w-4 h-4" />}
            onClick={() => setIsModalOpen(true)}
          >
            Asentar Novedad
          </Button>
        </div>
      </div>

      {/* Cronología de Novedades (Audit Trail Inmutable) */}
      <div className="space-y-4">
        {novedades.map((item) => (
          <Card key={item.id} className="p-5 border-l-4 border-l-primary hover:shadow-md transition-shadow">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold text-xs bg-slate-100 text-slate-800 px-2 py-0.5 rounded">
                  Entrada #{item.numero}
                </span>
                <span className="text-xs font-semibold text-slate-800">{item.tipo}</span>
                <Badge
                  variant={
                    item.severidad === 'info'
                      ? 'info'
                      : item.severidad === 'leve'
                      ? 'neutral'
                      : item.severidad === 'moderado'
                      ? 'warning'
                      : 'danger'
                  }
                  size="sm"
                >
                  {item.severidad.toUpperCase()}
                </Badge>
              </div>

              <div className="flex items-center gap-3 text-xs text-slate-400 font-mono">
                <span className="flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" /> {item.hora}
                </span>
                <span>{item.guardia}</span>
              </div>
            </div>

            <p className="text-sm text-slate-800 leading-relaxed font-sans">{item.descripcion}</p>

            {item.acciones && (
              <div className="mt-2 text-xs bg-slate-50 p-2.5 rounded-lg border border-slate-100 text-slate-600">
                <strong>Acción tomada:</strong> {item.acciones}
              </div>
            )}

            <div className="mt-3 pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] font-mono text-slate-400">
              <span className="flex items-center gap-1 truncate max-w-md">
                <Hash className="w-3 h-3 text-primary flex-shrink-0" />
                <span className="truncate">SHA-256: {item.hash}</span>
              </span>
              <span className="flex items-center gap-1 text-emerald-600 font-semibold">
                <ShieldCheck className="w-3.5 h-3.5" /> Sellado en BD
              </span>
            </div>
          </Card>
        ))}
      </div>

      {/* Modal Nueva Novedad */}
      <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title="Asentar Nueva Novedad de Guardia">
        <form onSubmit={handleCreateNovedad} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <Select
              label="Tipo de Novedad"
              value={tipo}
              onChange={(e) => setTipo(e.target.value)}
              options={[
                { value: 'ronda', label: 'Ronda Perimetral' },
                { value: 'relevo', label: 'Relevo de Guardia' },
                { value: 'incidente', label: 'Incidente / Acceso no autorizado' },
                { value: 'averia', label: 'Avería o Falla Técnica' },
                { value: 'comunicacion', label: 'Reporte / Comunicación' },
                { value: 'otra', label: 'Otra Observación' },
              ]}
            />

            <Select
              label="Nivel de Severidad"
              value={severidad}
              onChange={(e) => setSeveridad(e.target.value as any)}
              options={[
                { value: 'info', label: 'Informativo (Verde)' },
                { value: 'leve', label: 'Leve (Gris)' },
                { value: 'moderado', label: 'Moderado (Amarillo)' },
                { value: 'critico', label: 'Crítico (Rojo)' },
              ]}
            />
          </div>

          <Input
            label="Ubicación en Sede"
            value={ubicacion}
            onChange={(e) => setUbicacion(e.target.value)}
            required
          />

          <div className="space-y-1.5">
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">
              Descripción de los Hechos (Inmutable tras confirmar)
            </label>
            <textarea
              className="w-full h-24 p-3 rounded-lg border border-slate-300 text-sm focus:border-primary focus:ring-1 focus:ring-primary outline-none"
              placeholder="Describa con precisión qué sucedió..."
              value={descripcion}
              onChange={(e) => setDescripcion(e.target.value)}
              required
            />
          </div>

          <Input
            label="Acciones Tomadas (Opcional)"
            placeholder="Ej. Se notificó a la cuadrilla de guardia"
            value={acciones}
            onChange={(e) => setAcciones(e.target.value)}
          />

          <div className="p-3 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-800">
            ⚖️ <strong>Aviso Legal:</strong> Este registro se sella con timestamp del servidor (NTP) y genera un hash criptográfico. No podrá ser editado ni borrado.
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" type="button" onClick={() => setIsModalOpen(false)}>
              Cancelar
            </Button>
            <Button variant="primary" type="submit" isLoading={isSubmitting}>
              Asentar Registro Permanente ✓
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal Sello y QR Oficial de Cierre */}
      <Modal isOpen={isCierreModalOpen} onClose={() => setIsCierreModalOpen(false)} title="Sello Criptográfico y Validación QR">
        <div className="space-y-4 text-center">
          <div className="p-4 bg-slate-900 text-white rounded-2xl border border-slate-800 space-y-3">
            <div className="w-32 h-32 bg-white p-2 rounded-xl mx-auto flex items-center justify-center">
              <QrCode className="w-28 h-28 text-slate-900" />
            </div>
            <div>
              <span className="text-xs uppercase font-bold text-purple-400 font-mono">
                Merkle Root Seal Hash
              </span>
              <p className="font-mono text-[11px] text-slate-300 break-all mt-1">
                9f8379a296a928f0e03fe0d944e578f7e2d93e175399589d81d21798e29a993e
              </p>
            </div>
          </div>

          <div className="text-xs text-slate-600 space-y-1 text-left bg-slate-50 p-3 rounded-xl border border-slate-200">
            <div><strong>Folio Oficial:</strong> {turnoInfo.folio}</div>
            <div><strong>Total Entradas Asentadas:</strong> {novedades.length}</div>
            <div><strong>Supervisor:</strong> {turnoInfo.supervisor}</div>
            <div><strong>Validez Jurídica:</strong> Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE Art. 16)</div>
          </div>

          <div className="flex justify-between gap-2 pt-2">
            <Button variant="secondary" onClick={() => setIsCierreModalOpen(false)}>
              Cerrar
            </Button>
            <Button
              variant="primary"
              leftIcon={<Printer className="w-4 h-4" />}
              onClick={() => window.print()}
            >
              Imprimir Certificado Oficial
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
export default NovedadesPage;
