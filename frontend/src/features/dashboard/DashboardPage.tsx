import React, { useEffect, useState } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { usePermissions } from '../../hooks/usePermissions';
import { Card } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Users, CreditCard, Car, ShieldAlert, ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { getVisitasActivas } from '../../api/visitors';
import { getCarnetsDisponibles } from '../../api/badges';
import { getPuestosActivos } from '../../api/parking';
import { getKpisResumen, type KpisResumen } from '../../api/garita';

export const DashboardPage: React.FC = () => {
  const { user, sedeActiva } = useAuthStore();
  const { tienePermiso, rolActivo } = usePermissions();
  const sedeId = sedeActiva?.id || '';
  const canVerVisitas = tienePermiso('visitantes.ver');
  const canVerCarnets = tienePermiso('carnets.ver');
  const canVerParking = tienePermiso('parking.ver');
  const canCheckIn = tienePermiso(['visitantes.crear', 'visitantes.checkin']);
  const canVerNovedades = tienePermiso('novedades.ver');

  const [stats, setStats] = useState({
    visitasActivas: '--',
    carnetsDisponibles: '--',
    vehiculosSitio: '--',
  });
  const [kpiResumen, setKpiResumen] = useState<KpisResumen | null>(null);
  const [scopeLabel, setScopeLabel] = useState<string>('');

  useEffect(() => {
    if (!sedeId) return;
    let cancelled = false;
    Promise.allSettled([
      canVerVisitas ? getVisitasActivas(sedeId) : Promise.resolve(null),
      canVerCarnets ? getCarnetsDisponibles(sedeId) : Promise.resolve(null),
      canVerParking ? getPuestosActivos(sedeId) : Promise.resolve(null),
      canVerVisitas ? getKpisResumen(sedeId) : Promise.resolve(null),
    ]).then(([visitasRes, carnetsRes, parkingRes, kpisRes]) => {
        if (cancelled) return;
        if (canVerVisitas && kpisRes.status === 'fulfilled' && kpisRes.value) {
          setKpiResumen(kpisRes.value.data);
          setScopeLabel(kpisRes.value.scope?.tipo_alcance || '');
        }
        setStats({
          visitasActivas:
            canVerVisitas && visitasRes.status === 'fulfilled' && visitasRes.value !== null
              ? String(Array.isArray(visitasRes.value) ? visitasRes.value.length : (visitasRes.value as any)?.data?.length ?? 0)
              : '--',
          carnetsDisponibles:
            canVerCarnets && carnetsRes.status === 'fulfilled' && carnetsRes.value !== null
              ? String(Array.isArray(carnetsRes.value) ? carnetsRes.value.length : 0)
              : '--',
          vehiculosSitio:
            canVerParking && parkingRes.status === 'fulfilled' && parkingRes.value !== null
              ? String(Array.isArray(parkingRes.value) ? parkingRes.value.length : 0)
              : '--',
        });
      });
return () => {
  cancelled = true;
};
  }, [sedeId, canVerVisitas, canVerCarnets, canVerParking]);

return (
  <div className="space-y-6">
    {/* Bienvenida y Contexto */}
    <div
      className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
      style={{
        backgroundColor: 'var(--color-surface-card)',
        borderColor: 'var(--color-border)',
        borderRadius: 'var(--radius-2xl)',
        boxShadow: 'var(--shadow-sm)',
        padding: 'var(--space-6)',
      }}
    >
      <div>
        <div className="flex items-center gap-2 mb-1">
          <h2
            className="text-xl font-bold"
            style={{
              color: 'var(--color-text-primary)',
              fontSize: 'var(--font-size-xl)',
              fontWeight: 'var(--font-weight-bold)',
            }}
          >
            Bienvenido, {user?.nombre_completo || user?.username}
          </h2>
          <Badge variant="info">{rolActivo || user?.rol_global}</Badge>
        </div>
        <p
          className="text-sm"
          style={{ color: 'var(--color-text-secondary)', fontSize: 'var(--font-size-sm)' }}
        >
          Sede Operativa activa:{' '}
          <span
            className="font-semibold"
            style={{
              color: 'var(--color-text-primary)',
              fontWeight: 'var(--font-weight-semibold)',
            }}
          >
            {sedeActiva ? `${sedeActiva.codigo} - ${sedeActiva.nombre}` : 'Sin sede asignada'}
          </span>
        </p>
      </div>

      {canCheckIn && (
        <div className="flex gap-2">
          <Link to="/recepcion">
            <Button variant="primary" leftIcon={<ArrowUpRight className="w-4 h-4" />}>
              Nuevo Check-in
            </Button>
          </Link>
        </div>
      )}
    </div>

    {/* Tarjetas de Métricas Rápidas */}
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <Card className="flex items-center gap-4" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div
          className="p-3 rounded-xl"
          style={{
            backgroundColor: 'var(--color-primary-light)',
            color: 'var(--color-primary)',
            borderRadius: 'var(--radius-xl)',
            padding: 'var(--space-3)',
          }}
        >
          <Users className="w-6 h-6" />
        </div>
        <div>
          <span
            className="block text-xs font-semibold uppercase tracking-wider"
            style={{
              color: 'var(--color-text-tertiary)',
              fontSize: 'var(--font-size-xs)',
              fontWeight: 'var(--font-weight-semibold)',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
            }}
          >
            Visitas Hoy
          </span>
          <span
            className="text-2xl font-bold"
            style={{
              color: 'var(--color-text-primary)',
              fontSize: 'var(--font-size-2xl)',
              fontWeight: 'var(--font-weight-bold)',
            }}
          >
            {stats.visitasActivas}
          </span>
        </div>
      </Card>

      <Card className="flex items-center gap-4" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div
          className="p-3 rounded-xl"
          style={{
            backgroundColor: 'var(--color-success-light)',
            color: 'var(--color-success)',
            borderRadius: 'var(--radius-xl)',
            padding: 'var(--space-3)',
          }}
        >
          <CreditCard className="w-6 h-6" />
        </div>
        <div>
          <span
            className="block text-xs font-semibold uppercase tracking-wider"
            style={{
              color: 'var(--color-text-tertiary)',
              fontSize: 'var(--font-size-xs)',
              fontWeight: 'var(--font-weight-semibold)',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
            }}
          >
            Carnets Disponibles
          </span>
          <span
            className="text-2xl font-bold"
            style={{
              color: 'var(--color-text-primary)',
              fontSize: 'var(--font-size-2xl)',
              fontWeight: 'var(--font-weight-bold)',
            }}
          >
            {stats.carnetsDisponibles}
          </span>
        </div>
      </Card>

      <Card className="flex items-center gap-4" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div
          className="p-3 rounded-xl"
          style={{
            backgroundColor: 'var(--color-warning-light)',
            color: 'var(--color-warning)',
            borderRadius: 'var(--radius-xl)',
            padding: 'var(--space-3)',
          }}
        >
          <Car className="w-6 h-6" />
        </div>
        <div>
          <span
            className="block text-xs font-semibold uppercase tracking-wider"
            style={{
              color: 'var(--color-text-tertiary)',
              fontSize: 'var(--font-size-xs)',
              fontWeight: 'var(--font-weight-semibold)',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
            }}
          >
            Vehículos en Sitio
          </span>
          <span
            className="text-2xl font-bold"
            style={{
              color: 'var(--color-text-primary)',
              fontSize: 'var(--font-size-2xl)',
              fontWeight: 'var(--font-weight-bold)',
            }}
          >
            {stats.vehiculosSitio}
          </span>
        </div>
      </Card>

      <Card className="flex items-center gap-4" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div
          className="p-3 rounded-xl"
          style={{
            backgroundColor: 'var(--color-danger-light)',
            color: 'var(--color-danger)',
            borderRadius: 'var(--radius-xl)',
            padding: 'var(--space-3)',
          }}
        >
          <ShieldAlert className="w-6 h-6" />
        </div>
        <div>
          <span
            className="block text-xs font-semibold uppercase tracking-wider"
            style={{
              color: 'var(--color-text-tertiary)',
              fontSize: 'var(--font-size-xs)',
              fontWeight: 'var(--font-weight-semibold)',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
            }}
          >
            {kpiResumen?.alerta_estadia_activa === false
              ? 'Alerta Estadía (Apagada)'
              : `Tiempo Excedido (>${kpiResumen?.tiempo_max_visita_min || 120}m)`}
          </span>
          <span
            className="text-2xl font-bold"
            style={{
              color: 'var(--color-text-primary)',
              fontSize: 'var(--font-size-2xl)',
              fontWeight: 'var(--font-weight-bold)',
            }}
          >
            {kpiResumen?.alerta_estadia_activa === false ? 'OFF' : (kpiResumen ? kpiResumen.tiempo_excedido : 0)}
          </span>
        </div>
      </Card>
    </div>

    {/* KPIs Segmentados por Alcance (Redis) */}
    {kpiResumen && (
      <Card className="p-4" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <span className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
            Resumen Operativo del Día (Caché Redis)
          </span>
          {scopeLabel && <Badge variant="info" size="sm">Alcance: {scopeLabel}</Badge>}
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
          <div className="p-2.5 rounded-xl border" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
            <span className="block text-[11px] uppercase font-semibold" style={{ color: 'var(--color-text-tertiary)' }}>Entradas Hoy</span>
            <span className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>{kpiResumen.entradas_hoy}</span>
          </div>
          <div className="p-2.5 rounded-xl border" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
            <span className="block text-[11px] uppercase font-semibold" style={{ color: 'var(--color-text-tertiary)' }}>Citas Hoy</span>
            <span className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>{kpiResumen.pre_registros_hoy}</span>
          </div>
          <div className="p-2.5 rounded-xl border" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
            <span className="block text-[11px] uppercase font-semibold" style={{ color: 'var(--color-text-tertiary)' }}>Contingencias</span>
            <span className="text-lg font-bold" style={{ color: 'var(--color-warning)' }}>{kpiResumen.contingencias_hoy}</span>
          </div>
          <div className="p-2.5 rounded-xl border" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
            <span className="block text-[11px] uppercase font-semibold" style={{ color: 'var(--color-text-tertiary)' }}>
              {kpiResumen.alerta_estadia_activa === false
                ? 'Alerta Estadía'
                : `Tiempo Excedido (>${kpiResumen.tiempo_max_visita_min || 120}m)`}
            </span>
            <span className="text-lg font-bold" style={{ color: kpiResumen.alerta_estadia_activa === false ? 'var(--color-text-tertiary)' : (kpiResumen.tiempo_excedido > 0 ? 'var(--color-danger)' : 'var(--color-text-primary)') }}>
              {kpiResumen.alerta_estadia_activa === false ? 'Apagada' : kpiResumen.tiempo_excedido}
            </span>
          </div>
        </div>
        {kpiResumen.por_motivo_hoy && (
          <div className="mt-3 pt-3 border-t flex flex-wrap items-center justify-between gap-2 text-xs" style={{ borderColor: 'var(--color-border)' }}>
            <span className="font-semibold" style={{ color: 'var(--color-text-secondary)' }}>
              Ingresos de hoy por categoría:
            </span>
            <div className="flex flex-wrap gap-1.5">
              {[
                { key: 'EMPRESA', label: 'Empresas' },
                { key: 'PERSONAL', label: 'Personales' },
                { key: 'MEDICA', label: 'Médicas' },
                { key: 'EX_TRABAJADOR', label: 'Ex-Trabajadores (TH)' },
                { key: 'JUBILADO', label: 'Jubilados' },
              ].map((m) => (
                <Badge key={m.key} variant="info" size="sm">
                  {m.label}: {kpiResumen.por_motivo_hoy?.[m.key] ?? 0}
                </Badge>
              ))}
            </div>
          </div>
        )}
      </Card>
    )}

    {/* Guía Rápida de Operación */}
    <Card
      title="Panel de Control y Acceso Rápido"
      subtitle="Seleccione el módulo operativo correspondiente a su rol"
      style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
    >
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
        {canCheckIn && (
          <Link
            to="/recepcion"
            className="p-4 rounded-xl border transition-all group"
            style={{
              padding: 'var(--space-4)',
              borderRadius: 'var(--radius-xl)',
              borderColor: 'var(--color-border)',
              backgroundColor: 'var(--color-surface)',
            }}
          >
            <h4
              className="font-bold flex items-center justify-between"
              style={{
                color: 'var(--color-text-primary)',
                fontWeight: 'var(--font-weight-bold)',
              }}
            >
              Recepción y Visitantes
              <ArrowUpRight className="w-4 h-4 transition-colors" style={{ color: 'var(--color-text-tertiary)' }} />
            </h4>
            <p
              className="text-xs mt-1"
              style={{
                color: 'var(--color-text-secondary)',
                fontSize: 'var(--font-size-xs)',
                marginTop: 'var(--space-1)',
              }}
            >
              Registro de citas, validación de DNI, captura fotográfica y asignación de credenciales.
            </p>
          </Link>
        )}

        {canVerCarnets && (
          <Link
            to="/carnets"
            className="p-4 rounded-xl border transition-all group"
            style={{
              padding: 'var(--space-4)',
              borderRadius: 'var(--radius-xl)',
              borderColor: 'var(--color-border)',
              backgroundColor: 'var(--color-surface)',
            }}
          >
            <h4
              className="font-bold flex items-center justify-between"
              style={{
                color: 'var(--color-text-primary)',
                fontWeight: 'var(--font-weight-bold)',
              }}
            >
              Gestión de Carnets
              <ArrowUpRight className="w-4 h-4 transition-colors" style={{ color: 'var(--color-text-tertiary)' }} />
            </h4>
            <p
              className="text-xs mt-1"
              style={{
                color: 'var(--color-text-secondary)',
                fontSize: 'var(--font-size-xs)',
                marginTop: 'var(--space-1)',
              }}
            >
              Inventario de credenciales por sede, control de disponibilidad y reporte de pérdidas.
            </p>
          </Link>
        )}

        {canVerNovedades && (
          <Link
            to="/novedades"
            className="p-4 rounded-xl border transition-all group"
            style={{
              padding: 'var(--space-4)',
              borderRadius: 'var(--radius-xl)',
              borderColor: 'var(--color-border)',
              backgroundColor: 'var(--color-surface)',
            }}
          >
            <h4
              className="font-bold flex items-center justify-between"
              style={{
                color: 'var(--color-text-primary)',
                fontWeight: 'var(--font-weight-bold)',
              }}
            >
              Libro de Novedades
              <ArrowUpRight className="w-4 h-4 transition-colors" style={{ color: 'var(--color-text-tertiary)' }} />
            </h4>
            <p
              className="text-xs mt-1"
              style={{
                color: 'var(--color-text-secondary)',
                fontSize: 'var(--font-size-xs)',
                marginTop: 'var(--space-1)',
              }}
            >
              Bitácora digital inmutable de vigilancia, reporte de incidentes y sellado de turnos.
            </p>
          </Link>
        )}

        {canVerVisitas && (
          <Link
            to="/visitantes"
            className="p-4 rounded-xl border transition-all group"
            style={{
              padding: 'var(--space-4)',
              borderRadius: 'var(--radius-xl)',
              borderColor: 'var(--color-border)',
              backgroundColor: 'var(--color-surface)',
            }}
          >
            <h4
              className="font-bold flex items-center justify-between"
              style={{
                color: 'var(--color-text-primary)',
                fontWeight: 'var(--font-weight-bold)',
              }}
            >
              Directorio de Visitantes
              <ArrowUpRight className="w-4 h-4 transition-colors" style={{ color: 'var(--color-text-tertiary)' }} />
            </h4>
            <p
              className="text-xs mt-1"
              style={{
                color: 'var(--color-text-secondary)',
                fontSize: 'var(--font-size-xs)',
                marginTop: 'var(--space-1)',
              }}
            >
              Consulta de destino (sede y departamento) e historial de visitas registradas.
            </p>
          </Link>
        )}
      </div>
    </Card>
  </div>
);
};

export default DashboardPage;