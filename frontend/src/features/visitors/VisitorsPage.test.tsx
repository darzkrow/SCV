import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { VisitorsPage } from './VisitorsPage';
import { useAuthStore } from '../../stores/authStore';

vi.mock('../../api/visitors', () => ({
  buscarVisitantes: vi.fn(),
  getHistorialVisitante: vi.fn(),
}));

import { buscarVisitantes, getHistorialVisitante } from '../../api/visitors';

describe('VisitorsPage (Sede & Departamento visibility)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.getState().setAuth(
      'acc',
      'ref',
      { id: 'u1', username: 'recepcion_cen', email: 'rec@test.com', rol_global: 'por_sede', is_active: true },
      [{ id: 'sede-1', codigo: 'HV-CEN', nombre: 'Planta Central', rol: 'recepcion' }]
    );

    (buscarVisitantes as any).mockResolvedValue({
      data: [
        {
          id: 'vis-1',
          tipo_documento: 'V',
          dni: 'V-18452981',
          nombre_completo: 'CARLOS MENDOZA',
          telefono_e164: '+584121234567',
          visitas_totales: 4,
          ultima_visita: '2026-12-01T14:30:00Z',
          consentimiento: true,
          consentimiento_datos: true,
          bloqueado: false,
          ultima_sede_id: 'sede-1',
          ultima_sede_codigo: 'HV-CEN',
          ultima_sede_nombre: 'Planta Central',
          ultimo_departamento_id: 'dep-1',
          ultimo_departamento_codigo: 'ING-MT',
          ultimo_departamento_nombre: 'Ingeniería y Mantenimiento',
          ultimo_anfitrion: 'MARÍA GONZÁLEZ',
          ultimo_estado: 'EN_INSTALACIONES',
          ultimo_carnet: 'CEN-012',
        },
      ],
      pagination: { page: 1, page_size: 20, total: 1, total_pages: 1 },
    });

    (getHistorialVisitante as any).mockResolvedValue({
      data: [
        {
          id: 'v-100',
          codigo_visita: 'VIS-ABC123',
          visitante_nombre: 'CARLOS MENDOZA',
          visitante_dni: 'V-18452981',
          visitante_tipo_documento: 'V',
          sede: 'sede-1',
          sede_codigo: 'HV-CEN',
          sede_nombre: 'Planta Central',
          departamento: 'dep-1',
          departamento_codigo: 'ING-MT',
          departamento_nombre: 'Ingeniería y Mantenimiento',
          anfitrion_nombre: 'MARÍA GONZÁLEZ',
          fecha_cita: '28/11/2026',
          hora_entrada: '28/11/2026 02:30 PM',
          hora_salida: '28/11/2026 04:15 PM',
          estado: 'FINALIZADA',
          tipo_ingreso: 'PEATONAL',
          numero_acompanantes: 0,
          carnet_numero: 'CEN-012',
        },
      ],
      pagination: { page: 1, page_size: 10, total: 1, total_pages: 1 },
    });
  });

  it('renders visitor cards with sede, departamento, visitas_totales and opens detail modal cleanly', async () => {
    render(<VisitorsPage />);

    await waitFor(() => {
      expect(screen.getByText('CARLOS MENDOZA')).toBeInTheDocument();
    });

    expect(screen.getByText('HV-CEN — Planta Central')).toBeInTheDocument();
    expect(screen.getByText('Ingeniería y Mantenimiento')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Ver Detalle \/ Historial/i }));

    await waitFor(() => {
      expect(screen.getByText(/Detalle e Historial — CARLOS MENDOZA/i)).toBeInTheDocument();
      expect(screen.getByText('28/11/2026')).toBeInTheDocument();
    });

    expect(screen.getAllByText('HV-CEN — Planta Central').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('Ingeniería y Mantenimiento').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/02:30 PM/)).toBeInTheDocument();
    expect(screen.getByText(/04:15 PM/)).toBeInTheDocument();
  });
});
