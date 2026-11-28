import React, { useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { Users, Search, Calendar, Phone, CheckCircle, Shield, FileText } from 'lucide-react';

interface VisitanteItem {
  id: string;
  dni: string;
  tipo_doc: string;
  nombre: string;
  telefono: string;
  visitas_totales: number;
  ultima_visita: string;
  consentimiento: boolean;
  bloqueado: boolean;
}

export const VisitorsPage: React.FC = () => {
  const [searchTerm, setSearchTerm] = useState('');

  const [visitantes] = useState<VisitanteItem[]>([
    {
      id: '1',
      dni: '18.452.981',
      tipo_doc: 'V',
      nombre: 'Carlos Eduardo Mendoza',
      telefono: '+58 412 8847123',
      visitas_totales: 8,
      ultima_visita: 'Hoy, 08:15 AM',
      consentimiento: true,
      bloqueado: false,
    },
    {
      id: '2',
      dni: '21.094.332',
      tipo_doc: 'V',
      nombre: 'Mariana Coromoto Valero',
      telefono: '+58 414 3321908',
      visitas_totales: 3,
      ultima_visita: 'Hoy, 09:05 AM',
      consentimiento: true,
      bloqueado: false,
    },
    {
      id: '3',
      dni: '14.887.201',
      tipo_doc: 'V',
      nombre: 'José Gregorio Hernández',
      telefono: '+58 416 9901124',
      visitas_totales: 14,
      ultima_visita: 'Ayer, 02:40 PM',
      consentimiento: true,
      bloqueado: false,
    },
    {
      id: '4',
      dni: '10.551.402',
      tipo_doc: 'E',
      nombre: 'Alejandro Morales Rossi',
      telefono: '+58 424 5519800',
      visitas_totales: 1,
      ultima_visita: '22/11/2026',
      consentimiento: true,
      bloqueado: false,
    },
  ]);

  const filtrados = visitantes.filter(
    (v) =>
      v.nombre.toLowerCase().includes(searchTerm.toLowerCase()) ||
      v.dni.includes(searchTerm) ||
      v.telefono.includes(searchTerm)
  );

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <Users className="w-6 h-6 text-primary" /> Directorio Global de Visitantes
            </h2>
            <Badge variant="info">Ficha Única</Badge>
          </div>
          <p className="text-xs text-slate-500">
            Padrón unificado a nivel de Organización. Reconocimiento de visitantes recurrentes en cualquier sede.
          </p>
        </div>

        <div className="w-full sm:w-80">
          <Input
            placeholder="Buscar por cédula, nombre..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            leftIcon={<Search className="w-4 h-4 text-slate-400" />}
          />
        </div>
      </div>

      {/* Grid de Fichas de Visitantes */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filtrados.map((v) => (
          <Card key={v.id} className="space-y-4 hover:shadow-md transition-shadow">
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-3">
              <div>
                <span className="text-xs font-mono font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded">
                  {v.tipo_doc}-{v.dni}
                </span>
                <h3 className="font-bold text-slate-900 text-sm mt-1">{v.nombre}</h3>
              </div>
              <Badge variant={v.bloqueado ? 'danger' : 'success'}>
                {v.bloqueado ? 'Observado' : 'Habilitado'}
              </Badge>
            </div>

            <div className="space-y-1.5 text-xs text-slate-600">
              <div className="flex items-center gap-2">
                <Phone className="w-3.5 h-3.5 text-slate-400" />
                <span>{v.telefono}</span>
              </div>
              <div className="flex items-center gap-2">
                <Calendar className="w-3.5 h-3.5 text-slate-400" />
                <span>Último acceso: <strong>{v.ultima_visita}</strong></span>
              </div>
              <div className="flex items-center gap-2">
                <FileText className="w-3.5 h-3.5 text-slate-400" />
                <span>Visitas acumuladas: <strong>{v.visitas_totales}</strong></span>
              </div>
            </div>

            <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
              <span className="flex items-center gap-1 text-emerald-600">
                <CheckCircle className="w-3 h-3" /> Consentimiento CRBV 60
              </span>
              <button className="text-blue-600 font-semibold hover:underline">
                Ver Historial ➔
              </button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
};
export default VisitorsPage;
