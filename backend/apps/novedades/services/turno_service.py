"""
TurnoService - Lógica de negocio para gestión de turnos de guardia.
Idempotente, thread-safe, con validaciones de integridad.
"""
import logging
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone
from django.conf import settings
from apps.novedades.models import TurnoGuardia, EntradaNovedad
from apps.novedades.services.hash_service import HashService
from apps.tenants.models import Sede
from apps.novedades.models import TurnoGuardia
from django.db.models import Max
logger = logging.getLogger('scgv.novedades.turno')


class TurnoService:
    """
    Servicio para operaciones de turnos de guardia.
    Garantiza idempotencia y consistencia.
    """
    
    TURNOS_CONFIG = {
        'manana': {'inicio': '06:00', 'fin': '14:00'},
        'tarde': {'inicio': '14:00', 'fin': '22:00'},
        'noche': {'inicio': '22:00', 'fin': '06:00'},
    }
    
    @classmethod
    def get_turno_actual(cls, sede_id: str) -> str:
        """
        Determina el turno actual basado en la hora local de la sede.
        """
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return 'manana'  # default
        
        # Usar timezone de la sede (zoneinfo estándar de Python 3.9+)
        from zoneinfo import ZoneInfo
        try:
            tz = ZoneInfo(sede.timezone or 'America/Caracas')
            ahora = timezone.now().astimezone(tz)
        except Exception:
            ahora = timezone.localtime()
        hora = ahora.hour
        
        if 6 <= hora < 14:
            return 'manana'
        elif 14 <= hora < 22:
            return 'tarde'
        else:
            return 'noche'
    
    @classmethod
    def generar_numero_folio(cls, sede: Sede, fecha) -> str:
        """
        Genera número de folio único: CODIGOSEDE-AAAA-NNNNNN
        Ej: CEN-2026-000847
        """
        
        
        # Contar turnos existentes en la sede para este año
        año = fecha.year
        count = TurnoGuardia.objects.filter(
            sede=sede,
            fecha__year=año
        ).count()
        
        siguiente = count + 1
        return f"{sede.codigo}-{año}-{siguiente:06d}"
    
    @classmethod
    def obtener_inventario_carnets(cls, sede_id: str) -> dict:
        """Retorna el inventario físico actual de carnets activos de la sede."""
        from apps.badges.models import Carnet
        qs = Carnet.objects.filter(sede_id=sede_id, activo=True)
        disponibles = qs.filter(estado='DISPONIBLE').count()
        asignados = qs.filter(estado='ASIGNADO').count()
        extraviados = qs.filter(estado='EXTRAVIADO').count()
        danados = qs.filter(estado='DAÑADO').count()
        retenidos = qs.filter(estado='RETENIDO').count()
        vip = qs.filter(estado='VIP_PERMANENTE').count()
        total = qs.count()
        return {
            'total': total,
            'disponibles': disponibles,
            'asignados': asignados,
            'extraviados': extraviados,
            'danados': danados,
            'retenidos': retenidos,
            'vip': vip,
            'incidencias': extraviados + danados + retenidos,
        }

    @classmethod
    def asentar_entrada_automatica(
        cls,
        sede_id: str,
        usuario_id: str | None,
        tipo: str,
        severidad: str,
        descripcion: str,
        acciones_tomadas: str = '',
        turno: TurnoGuardia | None = None,
    ) -> EntradaNovedad | None:
        """Asienta una entrada automática inmutable (con hash SHA-256) en el turno activo."""
        with transaction.atomic():
            target_turno = turno or cls.get_turno_activo(sede_id)
            if not target_turno:
                return None
            target_turno = TurnoGuardia.objects.select_for_update().get(id=target_turno.id)
            if target_turno.is_closed:
                return None
            guardia_id = usuario_id or target_turno.guardia_relevo_id
            ultimo = target_turno.entradas.aggregate(max_num=Max('numero_entrada'))['max_num'] or 0
            entrada = EntradaNovedad.objects.create(
                sede_id=sede_id,
                turno=target_turno,
                numero_entrada=ultimo + 1,
                tipo=tipo,
                severidad=severidad,
                guardia_id=guardia_id,
                descripcion=descripcion[:2000],
                acciones_tomadas=acciones_tomadas[:1000],
            )
            entrada.entry_hash = entrada.compute_hash()
            entrada.is_locked = True
            entrada.save(update_fields=['entry_hash', 'is_locked'])
            return entrada

    @classmethod
    @transaction.atomic
    def abrir_turno(cls, sede_id: str, guardia_id: str, turno: str | None = None,
                    fecha=None, observaciones: str = '') -> TurnoGuardia:
        """
        Abre un nuevo turno de guardia de forma idempotente.
        Usa SELECT FOR UPDATE para prevenir race conditions.
        
        Args:
            sede_id: UUID de la sede
            guardia_id: UUID del guardia que inicia el turno
            turno: 'manana', 'tarde', 'noche', 'personalizado' (None = auto)
            fecha: date del turno (None = hoy)
            observaciones: notas iniciales
            
        Returns:
            TurnoGuardia creado
            
        Raises:
            ConflictError: Si ya existe turno activo para la sede
            ValueError: Si datos inválidos
        """
    
        
        if fecha is None:
            fecha = timezone.now().date()
        
        if turno is None:
            turno = cls.get_turno_actual(sede_id)
        
        if turno not in cls.TURNOS_CONFIG and turno != 'personalizado':
            raise ValueError(f"Turno inválido: {turno}")
        
        # Verificar sede
        try:
            sede = Sede.objects.get(id=sede_id, activa=True)
        except Sede.DoesNotExist:
            raise ValueError("Sede no encontrada o inactiva")
        
        # BLOQUEO: SELECT FOR UPDATE NOWAIT en turnos activos de la sede
        # Esto previene que dos guardias abran turno simultáneamente
        try:
            with transaction.atomic():
                turno_existente = TurnoGuardia.objects.select_for_update(nowait=True).filter(
                    sede_id=sede_id,
                    is_closed=False
                ).first()
                
                if turno_existente:
                    guardia_nombre = turno_existente.guardia_relevo.nombre_completo or turno_existente.guardia_relevo.username
                    raise ConflictError(
                        f"Ya existe un turno activo para esta sede: {turno_existente.numero_folio} "
                        f"(iniciado por {guardia_nombre})"
                    )
                
                # Generar número de folio
                numero_folio = cls.generar_numero_folio(sede, fecha)
                
                # Crear turno
                nuevo_turno = TurnoGuardia.objects.create(
                    sede=sede,
                    numero_folio=numero_folio,
                    turno=turno,
                    fecha=fecha,
                    guardia_relevo_id=guardia_id,
                    observaciones=observaciones,
                )

                # Asiento automático de recepción de guardia con inventario inicial de carnets
                inv = cls.obtener_inventario_carnets(str(sede.id))
                cls.asentar_entrada_automatica(
                    sede_id=str(sede.id),
                    usuario_id=str(guardia_id),
                    tipo='relevo',
                    severidad='info',
                    descripcion=(
                        f"RECEPCIÓN DE GUARDIA — Apertura de folio {nuevo_turno.numero_folio}. "
                        f"Inventario de carnets al inicio de la jornada: {inv['disponibles']} disponibles, "
                        f"{inv['asignados']} asignados en sitio, {inv['incidencias']} con incidencia "
                        f"(extraviados: {inv['extraviados']}, dañados: {inv['danados']}, retenidos: {inv['retenidos']}) "
                        f"de un total de {inv['total']} carnets activos."
                    ),
                    acciones_tomadas='Inventario inicial de carnets verificado automáticamente.',
                    turno=nuevo_turno,
                )

                logger.info(f"Turno abierto: {nuevo_turno.numero_folio} en sede {sede.codigo} por guardia {guardia_id}")
                
                return nuevo_turno
                
        except (TurnoGuardia.DoesNotExist, OperationalError, IntegrityError):
            raise ConflictError("Otro usuario está abriendo o cerrando un turno simultáneamente. Intente de nuevo.")
    
    @classmethod
    @transaction.atomic
    def cerrar_turno(cls, turno_id: str, supervisor_id: str, observaciones: str = '') -> TurnoGuardia:
        """
        Cierra un turno calculando seal_hash y firmando con supervisor.
        
        Args:
            turno_id: UUID del turno
            supervisor_id: UUID del supervisor que cierra
            observaciones: notas de cierre
            
        Returns:
            TurnoGuardia cerrado
        """
        try:
            turno = TurnoGuardia.objects.select_for_update().get(id=turno_id)
        except TurnoGuardia.DoesNotExist:
            raise ValueError("Turno no encontrado")
        
        if turno.is_closed:
            raise ValueError("El turno ya está cerrado")

        # Asiento automático de entrega de guardia con balance de carnets e incidencias del turno
        from apps.badges.models import Carnet
        from apps.visitors.models import Visita
        inv = cls.obtener_inventario_carnets(str(turno.sede_id))
        carnets_inc = list(
            Carnet.objects.filter(
                sede_id=turno.sede_id,
                activo=True,
                estado__in=['EXTRAVIADO', 'DAÑADO', 'RETENIDO'],
                actualizado_en__gte=turno.hora_inicio,
            )
        )
        detalle_inc = ''
        if carnets_inc:
            items = []
            for c_inc in carnets_inc:
                ult_v = (
                    Visita.objects.filter(carnet=c_inc)
                    .select_related('visitante')
                    .order_by('-hora_entrada')
                    .first()
                )
                quien = f" - {ult_v.visitante.nombre_completo}" if ult_v and ult_v.visitante else ''
                items.append(f"{c_inc.numero} ({c_inc.estado}{quien})")
            detalle_inc = f" Incidencias de carnets en el turno ({len(carnets_inc)}): " + '; '.join(items) + '.'

        cls.asentar_entrada_automatica(
            sede_id=str(turno.sede_id),
            usuario_id=str(supervisor_id),
            tipo='relevo',
            severidad='moderado' if carnets_inc else 'info',
            descripcion=(
                f"ENTREGA DE GUARDIA — Cierre de folio {turno.numero_folio}. "
                f"Balance final de carnets: {inv['disponibles']} disponibles, "
                f"{inv['asignados']} aún asignados en sitio, {inv['incidencias']} con incidencia "
                f"de un total de {inv['total']} carnets activos.{detalle_inc}"
            ),
            acciones_tomadas='Balance de entrega de guardia registrado automáticamente al sellar folio.',
            turno=turno,
        )

        # Calcular seal_hash antes de cerrar
        entradas = list(turno.entradas.all().order_by('numero_entrada'))
        if not entradas:
            logger.warning(f"Cerrando turno {turno.numero_folio} sin entradas")
        
        seal_hash = HashService.compute_seal_hash(entradas)
        
        # Actualizar turno
        turno.is_closed = True
        turno.hora_fin = timezone.now()
        turno.supervisor_cierre_id = supervisor_id
        turno.seal_hash = seal_hash
        if observaciones:
            turno.observaciones = (turno.observaciones + '\n' + observaciones).strip()
        turno.save(update_fields=[
            'is_closed', 'hora_fin', 'supervisor_cierre', 
            'seal_hash', 'observaciones', 'actualizado_en'
        ])
        
        logger.info(f"Turno cerrado: {turno.numero_folio} por supervisor {supervisor_id}, seal: {seal_hash[:16]}...")
        
        return turno
    
    @classmethod
    def get_turno_activo(cls, sede_id: str) -> TurnoGuardia | None:
        """Obtiene el turno activo (no cerrado) de una sede."""
        return TurnoGuardia.objects.filter(
            sede_id=sede_id,
            is_closed=False
        ).first()
    
    @classmethod
    def get_turno_por_folio(cls, sede_id: str, numero_folio: str) -> TurnoGuardia | None:
        """Obtiene un turno por su número de folio."""
        return TurnoGuardia.objects.filter(
            sede_id=sede_id,
            numero_folio=numero_folio
        ).first()


class ConflictError(Exception):
    """Excepción para conflictos de concurrencia."""
    pass


class FeErratasService:
    """
    Servicio para gestión de Fe de Erratas (correcciones inmutables).
    """
    
    @classmethod
    @transaction.atomic
    def crear_fe_erratas(cls, entrada_original: 'EntradaNovedad', guardia_id: str,
                         descripcion_corregida: str, motivo: str = '') -> 'EntradaNovedad':
        """
        Crea una Fe de Erratas vinculada a una entrada original.
        La entrada original NO se modifica (inmutable).
        """
        from apps.novedades.models import EntradaNovedad
        
        if entrada_original.is_locked is False:
            raise ValueError("Solo se puede corregir entradas ya confirmadas (locked)")
        
        if entrada_original.tipo == 'fe_erratas':
            raise ValueError("No se puede hacer Fe de Erratas sobre otra Fe de Erratas")
        
        # Crear nueva entrada tipo Fe de Erratas
        turno = entrada_original.turno
        ultimo_numero = turno.entradas.aggregate(
            max_num=models.Max('numero_entrada')
        )['max_num'] or 0
        
        fe_erratas = EntradaNovedad.objects.create(
            turno=turno,
            numero_entrada=ultimo_numero + 1,
            tipo='fe_erratas',
            severidad='info',
            guardia_id=guardia_id,
            descripcion=f"FE DE ERRATAS: {descripcion_corregida}. "
                       f"Corrige entrada #{entrada_original.numero_entrada}. "
                       f"Motivo: {motivo}",
            acciones_tomadas=f"Corrección de entrada #{entrada_original.numero_entrada}. "
                           f"Contenido original: {entrada_original.descripcion[:200]}...",
            ubicacion=entrada_original.ubicacion,
            corrige_a=entrada_original,
        )
        
        logger.info(f"Fe de Erratas creada: entrada {fe_erratas.numero_entrada} "
                   f"corrige entrada {entrada_original.numero_entrada} en turno {turno.numero_folio}")
        
        return fe_erratas


# Importar models al final
from django.db import models