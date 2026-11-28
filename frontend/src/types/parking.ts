// Types for Parking module

export interface ZonaEstacionamiento {
  id: number;
  nombre: string;
  descripcion?: string;
}

export type EstadoPuesto = 'DISPONIBLE' | 'OCUPADO' | 'RESERVADO';

export interface PuestoEstacionamiento {
  id: number;
  zona: number; // reference to ZonaEstacionamiento.id
  numero: string;
  estado: EstadoPuesto;
  placa?: string;
  visitante?: string;
  hora_ingreso?: string;
  tiempo?: string;
}

export interface ReservaPuesto {
  id: number;
  puesto: number; // PuestoEstacionamiento.id
  usuario: string;
  estado: 'OCUPADO' | 'LIBERADO';
  inicio?: string;
  fin?: string;
}
