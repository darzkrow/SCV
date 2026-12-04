// Mapa vectorial nativo de Venezuela (24 entidades federales) + proyector geográfico (lat, lon -> SVG)
export const VENEZUELA_VIEWBOX = { width: 900, height: 740 };

const GEO_BOUNDS = {
  minLon: -73.6,
  maxLon: -59.5,
  minLat: 0.4,
  maxLat: 12.4,
};

export function projectLatLon(lat: number, lon: number): { x: number; y: number } {
  const padX = 36;
  const padY = 28;
  const usableW = VENEZUELA_VIEWBOX.width - padX * 2;
  const usableH = VENEZUELA_VIEWBOX.height - padY * 2;
  const x = padX + ((lon - GEO_BOUNDS.minLon) / (GEO_BOUNDS.maxLon - GEO_BOUNDS.minLon)) * usableW;
  const y = padY + ((GEO_BOUNDS.maxLat - lat) / (GEO_BOUNDS.maxLat - GEO_BOUNDS.minLat)) * usableH;
  return { x, y };
}

export function unprojectSvgPoint(x: number, y: number): { lat: number; lon: number } {
  const padX = 36;
  const padY = 28;
  const usableW = VENEZUELA_VIEWBOX.width - padX * 2;
  const usableH = VENEZUELA_VIEWBOX.height - padY * 2;
  const lon = GEO_BOUNDS.minLon + ((x - padX) / usableW) * (GEO_BOUNDS.maxLon - GEO_BOUNDS.minLon);
  const lat = GEO_BOUNDS.maxLat - ((y - padY) / usableH) * (GEO_BOUNDS.maxLat - GEO_BOUNDS.minLat);
  return {
    lat: Math.max(GEO_BOUNDS.minLat, Math.min(GEO_BOUNDS.maxLat, Number(lat.toFixed(6)))),
    lon: Math.max(GEO_BOUNDS.minLon, Math.min(GEO_BOUNDS.maxLon, Number(lon.toFixed(6)))),
  };
}

export interface VenezuelaEstado {
  id: string;
  nombre: string;
  aliases: string[];
  lat: number;
  lon: number;
  // Polígono simplificado en coordenadas geográficas [lon, lat]
  coords: Array<[number, number]>;
}

function coordsToPath(coords: Array<[number, number]>): string {
  return (
    coords
      .map(([lon, lat], idx) => {
        const { x, y } = projectLatLon(lat, lon);
        return `${idx === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ') + ' Z'
  );
}

export const VENEZUELA_ESTADOS: Array<VenezuelaEstado & { path: string }> = (
  [
    {
      id: 'VE-A',
      nombre: 'Distrito Capital',
      aliases: ['distrito capital', 'caracas', 'dc'],
      lat: 10.4806,
      lon: -66.9036,
      coords: [
        [-67.18, 10.56], [-66.78, 10.55], [-66.78, 10.38], [-67.18, 10.40],
      ],
    },
    {
      id: 'VE-X',
      nombre: 'La Guaira',
      aliases: ['la guaira', 'vargas'],
      lat: 10.599,
      lon: -66.933,
      coords: [
        [-67.35, 10.58], [-66.40, 10.64], [-66.40, 10.55], [-67.35, 10.53],
      ],
    },
    {
      id: 'VE-M',
      nombre: 'Miranda',
      aliases: ['miranda', 'los teques', 'guarenas', 'guatire'],
      lat: 10.25,
      lon: -66.42,
      coords: [
        [-67.15, 10.45], [-66.40, 10.58], [-65.45, 10.20], [-65.85, 9.95], [-66.85, 10.02],
      ],
    },
    {
      id: 'VE-D',
      nombre: 'Aragua',
      aliases: ['aragua', 'maracay'],
      lat: 10.12,
      lon: -67.42,
      coords: [
        [-67.85, 10.52], [-67.15, 10.52], [-67.05, 9.90], [-67.75, 9.88],
      ],
    },
    {
      id: 'VE-G',
      nombre: 'Carabobo',
      aliases: ['carabobo', 'valencia', 'puerto cabello'],
      lat: 10.162,
      lon: -68.007,
      coords: [
        [-68.38, 10.55], [-67.80, 10.52], [-67.75, 9.95], [-68.32, 9.95],
      ],
    },
    {
      id: 'VE-U',
      nombre: 'Yaracuy',
      aliases: ['yaracuy', 'san felipe'],
      lat: 10.34,
      lon: -68.74,
      coords: [
        [-69.25, 10.65], [-68.38, 10.55], [-68.42, 9.98], [-69.18, 10.08],
      ],
    },
    {
      id: 'VE-K',
      nombre: 'Lara',
      aliases: ['lara', 'barquisimeto'],
      lat: 10.064,
      lon: -69.357,
      coords: [
        [-70.85, 10.60], [-69.18, 10.65], [-69.10, 9.65], [-70.55, 9.68],
      ],
    },
    {
      id: 'VE-I',
      nombre: 'Falcón',
      aliases: ['falcon', 'falcón', 'coro', 'punto fijo'],
      lat: 11.2,
      lon: -69.85,
      coords: [
        [-71.25, 11.15], [-70.25, 12.18], [-69.65, 11.95], [-68.25, 10.95], [-68.45, 10.55], [-70.85, 10.60],
      ],
    },
    {
      id: 'VE-V',
      nombre: 'Zulia',
      aliases: ['zulia', 'maracaibo', 'cabimas'],
      lat: 10.2,
      lon: -71.95,
      coords: [
        [-72.95, 11.85], [-71.35, 11.80], [-70.85, 10.60], [-70.95, 9.25], [-72.85, 8.90], [-73.35, 10.40],
      ],
    },
    {
      id: 'VE-T',
      nombre: 'Trujillo',
      aliases: ['trujillo', 'valera'],
      lat: 9.37,
      lon: -70.43,
      coords: [
        [-71.00, 9.80], [-70.05, 9.75], [-70.05, 8.95], [-71.05, 9.05],
      ],
    },
    {
      id: 'VE-L',
      nombre: 'Mérida',
      aliases: ['merida', 'mérida'],
      lat: 8.59,
      lon: -71.14,
      coords: [
        [-71.95, 9.05], [-70.75, 9.10], [-70.55, 8.15], [-71.85, 8.05],
      ],
    },
    {
      id: 'VE-S',
      nombre: 'Táchira',
      aliases: ['tachira', 'táchira', 'san cristobal', 'san cristóbal'],
      lat: 7.77,
      lon: -72.22,
      coords: [
        [-72.55, 8.65], [-71.65, 8.55], [-71.50, 7.45], [-72.48, 7.35],
      ],
    },
    {
      id: 'VE-P',
      nombre: 'Portuguesa',
      aliases: ['portuguesa', 'guanare', 'acarigua'],
      lat: 9.04,
      lon: -69.5,
      coords: [
        [-70.15, 9.70], [-68.85, 9.65], [-68.80, 8.55], [-70.05, 8.60],
      ],
    },
    {
      id: 'VE-H',
      nombre: 'Cojedes',
      aliases: ['cojedes', 'san carlos'],
      lat: 9.4,
      lon: -68.45,
      coords: [
        [-68.95, 10.00], [-67.95, 9.95], [-67.85, 8.65], [-68.85, 8.65],
      ],
    },
    {
      id: 'VE-E',
      nombre: 'Barinas',
      aliases: ['barinas'],
      lat: 8.35,
      lon: -70.1,
      coords: [
        [-71.45, 8.90], [-69.10, 8.70], [-67.95, 7.80], [-70.95, 7.45],
      ],
    },
    {
      id: 'VE-C',
      nombre: 'Apure',
      aliases: ['apure', 'san fernando'],
      lat: 7.2,
      lon: -68.6,
      coords: [
        [-72.25, 7.45], [-67.50, 7.95], [-66.35, 6.25], [-69.75, 6.05], [-72.05, 6.95],
      ],
    },
    {
      id: 'VE-J',
      nombre: 'Guárico',
      aliases: ['guarico', 'guárico', 'san juan de los morros'],
      lat: 8.8,
      lon: -66.6,
      coords: [
        [-67.95, 9.90], [-65.05, 9.95], [-65.25, 7.75], [-67.85, 7.80],
      ],
    },
    {
      id: 'VE-B',
      nombre: 'Anzoátegui',
      aliases: ['anzoategui', 'anzoátegui', 'barcelona', 'puerto la cruz', 'el tigre'],
      lat: 9.25,
      lon: -64.45,
      coords: [
        [-65.45, 10.25], [-63.75, 10.20], [-63.35, 8.05], [-65.25, 7.75],
      ],
    },
    {
      id: 'VE-R',
      nombre: 'Sucre',
      aliases: ['sucre', 'cumana', 'cumaná', 'carupano'],
      lat: 10.45,
      lon: -63.4,
      coords: [
        [-64.55, 10.55], [-61.85, 10.72], [-62.05, 10.10], [-64.25, 10.05],
      ],
    },
    {
      id: 'VE-O',
      nombre: 'Nueva Esparta',
      aliases: ['nueva esparta', 'margarita', 'porlamar'],
      lat: 11.0,
      lon: -63.95,
      coords: [
        [-64.40, 11.15], [-63.78, 11.15], [-63.78, 10.88], [-64.40, 10.88],
      ],
    },
    {
      id: 'VE-N',
      nombre: 'Monagas',
      aliases: ['monagas', 'maturin', 'maturín'],
      lat: 9.45,
      lon: -63.05,
      coords: [
        [-63.85, 10.18], [-62.25, 10.10], [-62.10, 8.45], [-63.65, 8.35],
      ],
    },
    {
      id: 'VE-Y',
      nombre: 'Delta Amacuro',
      aliases: ['delta amacuro', 'tucupita'],
      lat: 8.95,
      lon: -61.55,
      coords: [
        [-62.35, 9.95], [-60.05, 9.35], [-59.85, 7.95], [-62.15, 8.35],
      ],
    },
    {
      id: 'VE-F',
      nombre: 'Bolívar',
      aliases: ['bolivar', 'bolívar', 'ciudad bolivar', 'ciudad guayana', 'puerto ordaz'],
      lat: 6.5,
      lon: -63.5,
      coords: [
        [-66.95, 7.80], [-61.20, 8.55], [-60.35, 5.15], [-64.85, 4.05], [-66.85, 6.20],
      ],
    },
    {
      id: 'VE-Z',
      nombre: 'Amazonas',
      aliases: ['amazonas', 'puerto ayacucho'],
      lat: 3.4,
      lon: -65.9,
      coords: [
        [-67.85, 6.15], [-64.85, 5.10], [-64.15, 1.85], [-66.85, 0.70], [-67.85, 2.30],
      ],
    },
  ] as VenezuelaEstado[]
).map((e) => ({ ...e, path: coordsToPath(e.coords) }));

const CITY_COORDS: Record<string, [number, number]> = {
  caracas: [10.4806, -66.9036],
  maracaibo: [10.6427, -71.6125],
  valencia: [10.162, -68.0077],
  barquisimeto: [10.0647, -69.357],
  maracay: [10.2469, -67.5958],
  barcelona: [10.1333, -64.6833],
  'puerto la cruz': [10.2167, -64.6167],
  maturin: [9.7457, -63.1832],
  'ciudad guayana': [8.3106, -62.7128],
  'puerto ordaz': [8.2969, -62.725],
  'ciudad bolivar': [8.1292, -63.5409],
  'san cristobal': [7.7669, -72.225],
  merida: [8.5897, -71.1561],
  cumana: [10.454, -64.1667],
  coro: [11.4045, -69.6734],
  'punto fijo': [11.6914, -70.1994],
  barinas: [8.6226, -70.2075],
  guanare: [9.0418, -69.7421],
  'san carlos': [9.6612, -68.5827],
  'san felipe': [10.3399, -68.7425],
  'los teques': [10.3445, -67.0433],
  'la guaira': [10.599, -66.933],
  porlamar: [10.9577, -63.849],
  tucupita: [9.0622, -62.05],
  'puerto ayacucho': [5.6639, -67.6236],
  'san fernando': [7.8878, -67.4724],
  'san juan de los morros': [9.9115, -67.3538],
  valera: [9.3178, -70.6036],
  trujillo: [9.3667, -70.4333],
};

function normalizeText(v: string): string {
  return v
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

export function findEstadoMatch(estadoName: string) {
  const norm = normalizeText(estadoName);
  return VENEZUELA_ESTADOS.find(
    (e) => normalizeText(e.nombre) === norm || e.aliases.some((a) => normalizeText(a) === norm)
  );
}

export function resolveSedeLatLon(
  sede: { latitud: number | null; longitud: number | null; estado: string; ciudad: string },
  overlapIndex = 0
): { lat: number; lon: number; exact: boolean } {
  if (sede.latitud !== null && sede.longitud !== null) {
    return { lat: sede.latitud, lon: sede.longitud, exact: true };
  }

  const cityKey = normalizeText(sede.ciudad || '');
  const cityCoord = CITY_COORDS[cityKey];
  const estadoMatch = findEstadoMatch(sede.estado || '');

  const baseLat = cityCoord ? cityCoord[0] : estadoMatch ? estadoMatch.lat : 8.2;
  const baseLon = cityCoord ? cityCoord[1] : estadoMatch ? estadoMatch.lon : -66.2;

  if (overlapIndex === 0) return { lat: baseLat, lon: baseLon, exact: false };

  const angle = overlapIndex * 2.1;
  const offsetDeg = 0.04 + overlapIndex * 0.015;
  return {
    lat: Number((baseLat + Math.sin(angle) * offsetDeg).toFixed(6)),
    lon: Number((baseLon + Math.cos(angle) * offsetDeg).toFixed(6)),
    exact: false,
  };
}

export function resolveSedeSvgPoint(
  sede: { latitud: number | null; longitud: number | null; estado: string; ciudad: string },
  overlapIndex = 0
): { x: number; y: number; exact: boolean } {
  if (sede.latitud !== null && sede.longitud !== null) {
    const pt = projectLatLon(sede.latitud, sede.longitud);
    return { ...pt, exact: true };
  }

  const cityKey = normalizeText(sede.ciudad || '');
  const cityCoord = CITY_COORDS[cityKey];
  const estadoMatch = findEstadoMatch(sede.estado || '');

  const baseLat = cityCoord ? cityCoord[0] : estadoMatch ? estadoMatch.lat : 8.2;
  const baseLon = cityCoord ? cityCoord[1] : estadoMatch ? estadoMatch.lon : -66.2;

  const pt = projectLatLon(baseLat, baseLon);
  if (overlapIndex === 0) return { ...pt, exact: false };

  // Desplazamiento en espiral para sedes en la misma ciudad sin coordenadas exactas
  const angle = overlapIndex * 2.1;
  const radius = 12 + overlapIndex * 4;
  return {
    x: pt.x + Math.cos(angle) * radius,
    y: pt.y + Math.sin(angle) * radius,
    exact: false,
  };
}
