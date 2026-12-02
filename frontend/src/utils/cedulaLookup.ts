import { lookupSeedNacional } from '../api/garita';

export type CedulaLookupStatus = 'ok' | 'not_found' | 'rate_limited' | 'error';

export interface CedulaLookupResult {
  status: CedulaLookupStatus;
  nombre?: string;
  source?: string;
}

/** Solo consulta cédulas venezolanas/extranjeras (V/E) con al menos 6 dígitos. */
export const isCedulaConsultable = (tipo: string, raw: string): boolean => {
  const digits = (raw || '').replace(/\D/g, '');
  return (tipo === 'V' || tipo === 'E') && digits.length >= 6 && digits.length <= 10;
};

export async function lookupCedulaNombre(
  sedeId: string,
  tipo: string,
  raw: string
): Promise<CedulaLookupResult> {
  const digits = (raw || '').replace(/\D/g, '');
  try {
    const res = await lookupSeedNacional(sedeId, `${tipo}-${digits}`);
    const nombre = res?.data?.nombre_completo?.trim();
    return nombre ? { status: 'ok', nombre, source: res.source } : { status: 'not_found' };
  } catch (err: any) {
    const code = err?.response?.status;
    if (code === 404) return { status: 'not_found' };
    if (code === 429) return { status: 'rate_limited' };
    return { status: 'error' };
  }
}

export const CEDULA_STATUS_TEXT: Record<CedulaLookupStatus | 'loading', string> = {
  loading: 'Buscando cédula…',
  ok: 'Datos completados automáticamente. Verifique el nombre.',
  not_found: 'Cédula no encontrada. Ingrese el nombre manualmente.',
  rate_limited: 'Límite horario de consultas alcanzado. Ingrese el nombre manualmente.',
  error: 'No se pudo consultar la cédula. Ingrese el nombre manualmente.',
};
