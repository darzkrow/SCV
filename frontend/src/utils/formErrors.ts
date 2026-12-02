/**
 * Traduce errores técnicos de validación (backend o cliente) a mensajes
 * comprensibles para el usuario final. Nunca se muestran nombres de campo
 * internos, formatos regex ni mensajes en inglés/DRF al usuario.
 */

export const FIELD_LABELS: Record<string, string> = {
  dni: 'Cédula',
  tipo_documento: 'Tipo de documento',
  nombre_completo: 'Nombre',
  telefono_e164: 'Teléfono',
  empresa: 'Empresa',
  empresa_procedencia: 'Empresa',
  departamento: 'Destino',
  sede_unidad: 'Oficina de destino',
  anfitrion_nombre: 'Responsable / Anfitrión',
  fecha_cita: 'Fecha de la cita',
  hora_cita_estimada: 'Hora de la cita',
  placa_vehiculo: 'Placa del vehículo',
};

const FIELD_FRIENDLY: Record<string, string> = {
  dni: 'Revise la cédula: debe tener entre 7 y 8 números, sin puntos ni letras.',
  telefono_e164: 'Escriba el teléfono completo con código de país, por ejemplo +58 412 1234567.',
  empresa: 'Seleccione la empresa de procedencia de la lista o regístrela con "Nueva empresa".',
  empresa_procedencia: 'Seleccione la empresa de procedencia de la lista o regístrela con "Nueva empresa".',
  nombre_completo: 'Escriba el nombre y apellido del visitante.',
  departamento: 'Seleccione la oficina o departamento que recibirá al visitante.',
  sede_unidad: 'Seleccione la oficina o departamento que recibirá al visitante.',
  anfitrion_nombre: 'Indique la persona responsable de recibir al visitante.',
  fecha_cita: 'Indique una fecha de cita válida.',
  hora_cita_estimada: 'Indique una hora de cita válida.',
};

/** Convierte `details` del backend en una lista de frases amigables (sin duplicados). */
export function friendlyBackendErrors(details: any, fallback: string): string[] {
  if (!Array.isArray(details) || details.length === 0) return [fallback];
  const out = new Set<string>();
  for (const d of details) {
    const field = String(d?.field || '');
    const known = FIELD_FRIENDLY[field];
    if (known) {
      out.add(known);
    } else {
      const label = FIELD_LABELS[field];
      out.add(label ? `Revise el campo "${label}".` : fallback);
    }
  }
  return Array.from(out);
}

export interface PreRegistroFormLike {
  tipo_documento: string;
  dni: string;
  nombre_completo: string;
  telefono_e164: string;
  motivo_categoria: string;
  empresa: string;
}

/** Validación previa al envío: devuelve frases amigables, vacío si todo está bien. */
export function validatePreRegistro(f: PreRegistroFormLike): string[] {
  const errs: string[] = [];
  const digits = f.dni.replace(/\D/g, '');
  if (!digits) {
    errs.push('Ingrese la cédula del visitante.');
  } else if (['V', 'E', 'G'].includes(f.tipo_documento) && (digits.length < 7 || digits.length > 8)) {
    errs.push(FIELD_FRIENDLY.dni);
  }
  if (!f.nombre_completo.trim()) errs.push(FIELD_FRIENDLY.nombre_completo);
  const phone = f.telefono_e164.replace(/[\s-]/g, '');
  if (!/^\+\d{10,15}$/.test(phone)) errs.push(FIELD_FRIENDLY.telefono_e164);
  if (f.motivo_categoria === 'EMPRESA' && !f.empresa) errs.push(FIELD_FRIENDLY.empresa);
  return errs;
}
