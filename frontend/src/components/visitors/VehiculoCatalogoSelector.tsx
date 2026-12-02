import React, { useEffect, useMemo, useState } from 'react';
import { Input, Select } from '../../design-system';
import {
  getVehiculoCatalogo,
  type VehiculoCatalogoResponse,
  type VehiculoTipoCode,
} from '../../api/visitors';

interface VehiculoCatalogoSelectorProps {
  sedeId?: string;
  value: string;
  onChange: (value: string) => void;
  catalog?: VehiculoCatalogoResponse | null;
  labelPrefix?: string;
}

const DEFAULT_FALLBACK_CATALOG: VehiculoCatalogoResponse = {
  tipos: [
    { value: 'AUTOMOVIL', label: 'Automóvil' },
    { value: 'CAMIONETA', label: 'Camioneta / Pickup' },
    { value: 'SUV', label: 'SUV / Rústico' },
    { value: 'MOTO', label: 'Motocicleta' },
    { value: 'CARGA', label: 'Carga / Camión' },
    { value: 'OTRO', label: 'Otro' },
  ],
  marcas: [
    {
      id: 'fb-toyota-auto',
      tipo_vehiculo: 'AUTOMOVIL',
      nombre: 'Toyota',
      modelos: [
        { id: 'fb-corolla', nombre: 'Corolla' },
        { id: 'fb-yaris', nombre: 'Yaris' },
      ],
    },
    {
      id: 'fb-chevrolet-auto',
      tipo_vehiculo: 'AUTOMOVIL',
      nombre: 'Chevrolet',
      modelos: [
        { id: 'fb-aveo', nombre: 'Aveo' },
        { id: 'fb-optra', nombre: 'Optra' },
      ],
    },
    {
      id: 'fb-toyota-cam',
      tipo_vehiculo: 'CAMIONETA',
      nombre: 'Toyota',
      modelos: [{ id: 'fb-hilux', nombre: 'Hilux' }],
    },
    {
      id: 'fb-bera-moto',
      tipo_vehiculo: 'MOTO',
      nombre: 'Bera',
      modelos: [
        { id: 'fb-sbr', nombre: 'SBR 150' },
        { id: 'fb-br200', nombre: 'BR-200' },
      ],
    },
    {
      id: 'fb-empire-moto',
      tipo_vehiculo: 'MOTO',
      nombre: 'Empire Keeway',
      modelos: [
        { id: 'fb-horse', nombre: 'Horse 150' },
        { id: 'fb-tx200', nombre: 'TX 200' },
      ],
    },
  ],
};

let moduleCatalogCache: VehiculoCatalogoResponse | null = null;

export const VehiculoCatalogoSelector: React.FC<VehiculoCatalogoSelectorProps> = ({
  sedeId,
  value,
  onChange,
  catalog,
}) => {
  const [remoteCatalog, setRemoteCatalog] = useState<VehiculoCatalogoResponse | null>(
    catalog || moduleCatalogCache
  );
  const [tipo, setTipo] = useState<VehiculoTipoCode>('AUTOMOVIL');
  const [marcaNombre, setMarcaNombre] = useState<string>('');
  const [modeloNombre, setModeloNombre] = useState<string>('');
  const [customText, setCustomText] = useState<string>('');

  useEffect(() => {
    if (catalog && catalog.marcas?.length) {
      moduleCatalogCache = catalog;
      setRemoteCatalog(catalog);
      return;
    }
    if (!sedeId) return;
    if (moduleCatalogCache?.marcas?.length) {
      setRemoteCatalog(moduleCatalogCache);
      return;
    }
    let cancelled = false;
    getVehiculoCatalogo(sedeId)
      .then((res) => {
        if (!cancelled && res?.marcas?.length) {
          moduleCatalogCache = res;
          setRemoteCatalog(res);
        }
      })
      .catch(() => {
        // Fallback silencioso para modo offline
      });
    return () => {
      cancelled = true;
    };
  }, [sedeId, catalog]);

  // Sincronizar reset externo cuando value se limpia
  useEffect(() => {
    if (!value) {
      setMarcaNombre('');
      setModeloNombre('');
      setCustomText('');
    }
  }, [value]);

  const activeCatalog = useMemo(() => {
    if (catalog?.marcas?.length) return catalog;
    if (remoteCatalog?.marcas?.length) return remoteCatalog;
    return DEFAULT_FALLBACK_CATALOG;
  }, [catalog, remoteCatalog]);

  const tiposOptions = useMemo(
    () => activeCatalog.tipos.map((t) => ({ value: t.value, label: t.label })),
    [activeCatalog]
  );

  const marcasFiltradas = useMemo(
    () => activeCatalog.marcas.filter((m) => m.tipo_vehiculo === tipo),
    [activeCatalog, tipo]
  );

  const marcaOptions = useMemo(
    () => [
      { value: '', label: '-- Seleccionar marca --' },
      ...marcasFiltradas.map((m) => ({ value: m.nombre, label: m.nombre })),
      { value: '__CUSTOM__', label: '+ Otra marca / modelo manual' },
    ],
    [marcasFiltradas]
  );

  const modelosFiltrados = useMemo(() => {
    const found = marcasFiltradas.find((m) => m.nombre === marcaNombre);
    return found?.modelos ?? [];
  }, [marcasFiltradas, marcaNombre]);

  const modeloOptions = useMemo(
    () => [
      { value: '', label: '-- Seleccionar modelo --' },
      ...modelosFiltrados.map((mod) => ({ value: mod.nombre, label: mod.nombre })),
      { value: '__CUSTOM__', label: '+ Otro modelo manual' },
    ],
    [modelosFiltrados]
  );

  const emitFormatted = (t: VehiculoTipoCode, marca: string, modelo: string) => {
    const base = [marca.trim(), modelo.trim()].filter(Boolean).join(' ');
    if (!base) {
      onChange('');
      return;
    }
    onChange(t === 'MOTO' ? `${base} (Moto)` : base);
  };

  const handleTipoChange = (newTipoRaw: string) => {
    const newTipo = newTipoRaw as VehiculoTipoCode;
    setTipo(newTipo);
    setMarcaNombre('');
    setModeloNombre('');
    setCustomText('');
    if (newTipo !== 'OTRO') {
      onChange('');
    }
  };

  const handleMarcaChange = (newMarca: string) => {
    setMarcaNombre(newMarca);
    setModeloNombre('');
    setCustomText('');
    if (!newMarca || newMarca === '__CUSTOM__') {
      onChange('');
      return;
    }
    emitFormatted(tipo, newMarca, '');
  };

  const handleModeloChange = (newModelo: string) => {
    setModeloNombre(newModelo);
    setCustomText('');
    if (!newModelo) {
      emitFormatted(tipo, marcaNombre, '');
      return;
    }
    if (newModelo === '__CUSTOM__') {
      return;
    }
    emitFormatted(tipo, marcaNombre, newModelo);
  };

  const isManualMode = tipo === 'OTRO' || marcaNombre === '__CUSTOM__' || modeloNombre === '__CUSTOM__';

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <Select
          label="Tipo de Vehículo"
          value={tipo}
          onChange={handleTipoChange}
          options={tiposOptions}
        />
        {tipo !== 'OTRO' && (
          <Select
            label="Marca"
            value={marcaNombre}
            onChange={handleMarcaChange}
            options={marcaOptions}
          />
        )}
        {tipo !== 'OTRO' && marcaNombre && marcaNombre !== '__CUSTOM__' && (
          <Select
            label="Modelo"
            value={modeloNombre}
            onChange={handleModeloChange}
            options={modeloOptions}
          />
        )}
      </div>

      {isManualMode && (
        <Input
          label={
            modeloNombre === '__CUSTOM__' && marcaNombre !== '__CUSTOM__'
              ? `Especificar modelo (${marcaNombre})`
              : 'Especificar Marca y Modelo'
          }
          placeholder={tipo === 'MOTO' ? 'Ej: Bera SBR 150' : 'Ej: Toyota Corolla'}
          value={customText}
          onChange={(e) => {
            const val = e.target.value;
            setCustomText(val);
            if (modeloNombre === '__CUSTOM__' && marcaNombre && marcaNombre !== '__CUSTOM__') {
              emitFormatted(tipo, marcaNombre, val);
            } else {
              onChange(tipo === 'MOTO' && val.trim() ? `${val.trim()} (Moto)` : val);
            }
          }}
        />
      )}
    </div>
  );
};
