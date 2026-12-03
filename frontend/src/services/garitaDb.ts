import {
  syncOutboxBatch,
  type GaritaBundle,
  type GaritaCarnet,
  type GaritaPreRegistro,
  type GaritaSedeUnidad,
  type GaritaVisitaActiva,
  type OutboxEventoPayload,
  type SeedNacionalRecord,
} from '../api/garita';

const DB_NAME = 'scv_garita_v1';
const DB_VERSION = 1;

export interface OutboxQueueItem extends OutboxEventoPayload {
  sede_id: string;
  estado: 'PENDING' | 'SYNCED' | 'CONFLICT' | 'REJECTED';
  detalle?: string;
  intentos: number;
}

const STORES = [
  'meta_dispositivo',
  'pre_registros',
  'visitas_activas',
  'carnets_sede',
  'sede_unidades',
  'departamentos',
  'seed_nacional_local',
  'outbox_eventos',
] as const;

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB no disponible en este entorno'));
      return;
    }
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains('meta_dispositivo')) {
        db.createObjectStore('meta_dispositivo', { keyPath: 'sede_id' });
      }
      if (!db.objectStoreNames.contains('pre_registros')) {
        db.createObjectStore('pre_registros', { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains('visitas_activas')) {
        db.createObjectStore('visitas_activas', { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains('carnets_sede')) {
        db.createObjectStore('carnets_sede', { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains('sede_unidades')) {
        db.createObjectStore('sede_unidades', { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains('departamentos')) {
        db.createObjectStore('departamentos', { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains('seed_nacional_local')) {
        db.createObjectStore('seed_nacional_local', { keyPath: 'cedula' });
      }
      if (!db.objectStoreNames.contains('outbox_eventos')) {
        db.createObjectStore('outbox_eventos', { keyPath: 'evento_id' });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function replaceStore<T>(storeName: (typeof STORES)[number], items: T[]): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, 'readwrite');
    const store = tx.objectStore(storeName);
    store.clear();
    for (const item of items) {
      store.put(item);
    }
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

async function getAllStore<T>(storeName: (typeof STORES)[number]): Promise<T[]> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, 'readonly');
    const req = tx.objectStore(storeName).getAll();
    req.onsuccess = () => resolve((req.result as T[]) || []);
    req.onerror = () => reject(req.error);
  });
}

export async function putStoreItem<T>(storeName: (typeof STORES)[number], item: T): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, 'readwrite');
    tx.objectStore(storeName).put(item);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function deleteStoreItem(storeName: (typeof STORES)[number], key: string): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, 'readwrite');
    tx.objectStore(storeName).delete(key);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function saveGaritaBundle(bundle: GaritaBundle): Promise<void> {
  await Promise.all([
    putStoreItem('meta_dispositivo', {
      sede_id: bundle.sede.id,
      sede_codigo: bundle.sede.codigo,
      sede_nombre: bundle.sede.nombre,
      sync_ts: bundle.sync_ts,
    }),
    replaceStore('pre_registros', bundle.pre_registros_hoy),
    replaceStore('visitas_activas', bundle.visitas_activas),
    replaceStore('carnets_sede', bundle.carnets),
    replaceStore('sede_unidades', bundle.sede_unidades),
    replaceStore('departamentos', bundle.departamentos),
    replaceStore('seed_nacional_local', bundle.seed_local),
  ]);
}

export async function loadLocalBundle(): Promise<{
  pre_registros: GaritaPreRegistro[];
  visitas_activas: GaritaVisitaActiva[];
  carnets: GaritaCarnet[];
  sede_unidades: GaritaSedeUnidad[];
  departamentos: Array<{ id: string; sede_id: string; nombre: string }>;
  seed_local: SeedNacionalRecord[];
  outbox: OutboxQueueItem[];
}> {
  const [pre_registros, visitas_activas, carnets, sede_unidades, departamentos, seed_local, outbox] =
    await Promise.all([
      getAllStore<GaritaPreRegistro>('pre_registros'),
      getAllStore<GaritaVisitaActiva>('visitas_activas'),
      getAllStore<GaritaCarnet>('carnets_sede'),
      getAllStore<GaritaSedeUnidad>('sede_unidades'),
      getAllStore<{ id: string; sede_id: string; nombre: string }>('departamentos'),
      getAllStore<SeedNacionalRecord>('seed_nacional_local'),
      getAllStore<OutboxQueueItem>('outbox_eventos'),
    ]);
  return { pre_registros, visitas_activas, carnets, sede_unidades, departamentos, seed_local, outbox };
}

export async function enqueueOutboxEvent(
  sedeId: string,
  tipo_evento: OutboxEventoPayload['tipo_evento'],
  payload: Record<string, any>
): Promise<OutboxQueueItem> {
  const item: OutboxQueueItem = {
    evento_id: crypto.randomUUID(),
    sede_id: sedeId,
    tipo_evento,
    timestamp_local: new Date().toISOString(),
    payload,
    estado: 'PENDING',
    intentos: 0,
  };
  await putStoreItem('outbox_eventos', item);
  return item;
}

const OUTBOX_CHUNK_SIZE = 100;

export async function clearSensitiveGaritaStores(): Promise<void> {
  if (typeof indexedDB === 'undefined') return;
  try {
    const db = await openDb();
    await new Promise<void>((resolve, reject) => {
      const storesToClear = ['pre_registros', 'visitas_activas', 'seed_nacional_local'] as const;
      const existing = storesToClear.filter((s) => db.objectStoreNames.contains(s));
      if (existing.length === 0) {
        resolve();
        return;
      }
      const tx = db.transaction(existing, 'readwrite');
      for (const storeName of existing) {
        tx.objectStore(storeName).clear();
      }
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // Best-effort cleanup on logout
  }
}

export async function flushOutbox(sedeId: string): Promise<{ synced: number; conflicts: number }> {
  const all = await getAllStore<OutboxQueueItem>('outbox_eventos');
  const pending = all
    .filter((e) => e.sede_id === sedeId && e.estado === 'PENDING')
    .sort((a, b) => a.timestamp_local.localeCompare(b.timestamp_local));

  if (pending.length === 0) return { synced: 0, conflicts: 0 };

  let synced = 0;
  let conflicts = 0;

  for (let i = 0; i < pending.length; i += OUTBOX_CHUNK_SIZE) {
    const chunk = pending.slice(i, i + OUTBOX_CHUNK_SIZE);
    const resultados = await syncOutboxBatch(
      sedeId,
      chunk.map(({ evento_id, tipo_evento, timestamp_local, payload }) => ({
        evento_id,
        tipo_evento,
        timestamp_local,
        payload,
      }))
    );

    for (const res of resultados) {
      const orig = chunk.find((p) => p.evento_id === res.evento_id);
      if (!orig) continue;
      if (res.estado === 'SYNCED') {
        synced += 1;
        await deleteStoreItem('outbox_eventos', orig.evento_id);
      } else {
        conflicts += 1;
        await putStoreItem('outbox_eventos', {
          ...orig,
          estado: res.estado,
          detalle: res.detalle,
          intentos: orig.intentos + 1,
        });
      }
    }
  }
  return { synced, conflicts };
}
