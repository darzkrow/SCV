import React, { useEffect, useState } from 'react';
import { User } from 'lucide-react';
import { apiClient } from '../../api/client';

interface VisitanteFotoAvatarProps {
  sedeId?: string;
  visitanteId?: string | null;
  nombre?: string;
  size?: 'md' | 'lg';
}

export const VisitanteFotoAvatar: React.FC<VisitanteFotoAvatarProps> = ({
  sedeId,
  visitanteId,
  nombre = '',
  size = 'lg',
}) => {
  const [src, setSrc] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    setSrc(null);

    if (!sedeId || !visitanteId) return;

    setLoading(true);
    apiClient
      .get(`/sedes/${sedeId}/visitantes/${visitanteId}/foto/`, { responseType: 'blob' })
      .then((res) => {
        if (!active || !res?.data || res.data.size === 0) return;
        objectUrl = URL.createObjectURL(res.data);
        setSrc(objectUrl);
      })
      .catch(() => {
        // El visitante no tiene foto registrada o sin permisos; mostrar avatar de iniciales
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [sedeId, visitanteId]);

  const dimClass = size === 'lg' ? 'w-20 h-20' : 'w-14 h-14';
  const initials = (nombre || '')
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('');

  if (src) {
    return (
      <img
        src={src}
        alt={nombre || 'Foto del visitante'}
        className={`${dimClass} rounded-xl object-cover border shrink-0 shadow-sm`}
        style={{ borderColor: 'var(--color-border)' }}
      />
    );
  }

  return (
    <div
      className={`${dimClass} rounded-xl border shrink-0 flex flex-col items-center justify-center gap-0.5`}
      style={{
        backgroundColor: 'var(--color-surface)',
        borderColor: 'var(--color-border)',
        color: 'var(--color-text-tertiary)',
      }}
      title={loading ? 'Cargando foto...' : 'Sin fotografía registrada'}
    >
      {initials ? (
        <span className="text-base font-bold">{initials}</span>
      ) : (
        <User className="w-6 h-6 opacity-60" />
      )}
      <span className="text-[9px] uppercase tracking-wider opacity-70">
        {loading ? 'Cargando' : 'Sin foto'}
      </span>
    </div>
  );
};
