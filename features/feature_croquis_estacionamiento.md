# 🅿️ Feature: Croquis Interactivo y Gestión de Puestos de Estacionamiento

**Sistema:** Control y Gestión de Visitantes (SCGV)  
**Versión del Documento:** 1.0  
**Fecha:** 2026-11-27  
**Clasificación:** Técnico — Mejora del Módulo de Acceso Vehicular  
**Categoría:** Mejora Futura (planificada para v1.5)  
**Estado:** Propuesta para revisión

---

## Tabla de Contenidos

1. [Diagnóstico del Estado Actual](#1-diagnóstico-del-estado-actual)
2. [Definición del Problema](#2-definición-del-problema)
3. [Alcance de la Feature](#3-alcance-de-la-feature)
4. [Actores y Roles](#4-actores-y-roles)
5. [Requerimientos Funcionales](#5-requerimientos-funcionales)
6. [Requerimientos No Funcionales](#6-requerimientos-no-funcionales)
7. [Modelo de Datos — Cambios al Backend](#7-modelo-de-datos--cambios-al-backend)
8. [Lógica de Asignación de Puestos](#8-lógica-de-asignación-de-puestos)
9. [Croquis Visual — Arquitectura del Componente](#9-croquis-visual--arquitectura-del-componente)
10. [API REST — Endpoints](#10-api-rest--endpoints)
11. [Flujo de Trabajo Completo](#11-flujo-de-trabajo-completo)
12. [Plan de Implementación (Sprints)](#12-plan-de-implementación-sprints)
13. [Criterios de Aceptación](#13-criterios-de-aceptación)
14. [Riesgos y Mitigaciones](#14-riesgos-y-mitigaciones)
15. [Dependencias Técnicas](#15-dependencias-técnicas)
16. [Mejoras Futuras (Roadmap)](#16-mejoras-futuras-roadmap)

---

## 1. Diagnóstico del Estado Actual

### 1.1. Modelo Actual (`backend/apps/parking/models.py`)

```python
# ESTADO ACTUAL — modelo simplificado con campos de texto libre
class Estacionamiento(SedeModelBase):
    visita       = models.OneToOneField('visitors.Visita', ...)
    placa        = models.CharField(max_length=20)
    marca_modelo = models.CharField(max_length=80, blank=True)
    color        = models.CharField(max_length=40, blank=True)
    zona         = models.CharField(max_length=40)        # ← texto libre
    nivel        = models.CharField(max_length=20, blank=True)  # ← texto libre
    plaza_numero = models.CharField(max_length=20)        # ← texto libre
    hora_ingreso    = models.DateTimeField(auto_now_add=True)
    hora_liberacion = models.DateTimeField(null=True, blank=True)
    estado       = models.CharField(choices=[('OCUPADO',…),('LIBERADO',…)])
```

### 1.2. Problemas Identificados

| Problema | Consecuencia Operativa |
|----------|----------------------|
| `zona`, `nivel`, `plaza_numero` son **texto libre** | No hay un catálogo de puestos; el recepcionista puede escribir cualquier cosa, con errores tipográficos o puestos inexistentes |
| No existe entidad `Puesto` | Es imposible saber cuántos puestos hay, cuáles están libres, cuáles están reservados |
| No hay verificación de disponibilidad | Dos visitas pueden asignarse al mismo puesto simultáneamente (sin restricción a nivel BD) |
| No hay distinción entre puestos **reservados** y **de libre asignación** | No se puede reservar un puesto para un visitante VIP, gerente o discapacitado |
| Sin vista gráfica | El personal de seguridad no puede ver el estado del estacionamiento de un vistazo; debe consultar tabla por tabla |
| Sin historial de ocupación por puesto | No se puede saber cuántas veces estuvo ocupado el puesto A-07 el mes pasado |

### 1.3. Requisitos ya documentados en v1.0

Los siguientes RF del SRS (doc `01-requerimientos-y-alcance.md`) están parcialmente cubiertos y esta feature los completa:

- **RF-15:** Marcar la bandera de estacionamiento en check-in. ✅ Cubierto.
- **RF-16:** Registrar ubicación exacta asignando zona, nivel y número de plaza. ⚠️ Cubierto con texto libre; esta feature lo convierte en FK a un catálogo real.
- **RF-17:** Auditar hora exacta de ingreso y liberación. ✅ Cubierto.
- **RF-18:** Vista de "Vehículos en Instalaciones" con filtro por tiempo y ubicación. ⚠️ Existe como lista; esta feature agrega el mapa visual.

---

## 2. Definición del Problema

> **¿Cómo garantizar que cada puesto de estacionamiento de una sede sea una entidad del sistema con estado conocido en tiempo real, que el recepcionista asigne puestos desde un mapa visual (croquis), que nunca se produzcan colisiones de asignación, y que el personal de seguridad pueda ver de un vistazo quién está en qué puesto, desde cuándo y si tiene permiso para estar ahí?**

La respuesta es:
1. Convertir el catálogo de puestos en **entidades de base de datos reales** con estado, tipo y posición en el croquis.
2. Agregar un componente visual de **croquis interactivo** en la UI de React que muestre el mapa del estacionamiento con cada puesto coloreado según su estado.
3. Garantizar a nivel transaccional que solo un vehículo puede ocupar un puesto en un momento dado.
4. Permitir al `admin_sede` diseñar el layout del estacionamiento (zonas, niveles, número y posición de puestos) directamente desde la UI.

---

## 3. Alcance de la Feature

### 3.1. Dentro del Alcance (In-Scope v1.5)

- **Catálogo de Puestos:** Entidad `PuestoEstacionamiento` con zona, nivel, número, tipo, coordenadas en el croquis y estado.
- **Tipos de puesto:** Regular, Reservado permanente, Discapacitado, Gerencia/VIP, Moto, Carga/Descarga.
- **Croquis visual interactivo (React SVG):** Mapa del estacionamiento renderizado como SVG donde cada puesto es un rectángulo clickeable con color según estado.
- **Editor de croquis** (admin_sede): Crear zonas, agregar/quitar puestos, definir posición en el mapa de la sede.
- **Asignación guiada:** Durante el check-in vehicular, el recepcionista hace click en un puesto libre del croquis para asignarlo.
- **Panel en tiempo real:** Vista del croquis con estado actualizado cada 30 segundos (o WebSocket).
- **Control de colisión a nivel BD:** `UNIQUE CONSTRAINT` y select-for-update para evitar doble asignación.
- **Reserva de puestos:** `admin_sede` puede marcar un puesto como RESERVADO (sin visita vinculada) con motivo y duración.
- **Historial de ocupación por puesto:** Consulta del historial de quién ocupó cada puesto, cuándo y por cuánto tiempo.
- **Integración con el modelo `Estacionamiento` existente:** `plaza_numero`, `zona` y `nivel` pasan de texto libre a FK al `PuestoEstacionamiento`.
- **Alertas de permanencia prolongada:** Si un vehículo supera el tiempo máximo configurado, el sistema notifica (ya existe lógica similar en el Rust Worker para carnets).

### 3.2. Fuera del Alcance (Out-of-Scope v1.5)

- Integración con sensores físicos de detección de presencia (IoT / ultrasonido).
- Cobro o tarifación del estacionamiento.
- Lectura automática de placas por cámara (OCR/LPR).
- Aplicación móvil para el vigilante de la playa de estacionamiento.
- Integración con barreras o plumas electromecánicas.

---

## 4. Actores y Roles

| Rol | Permisos sobre Estacionamiento |
|-----|-------------------------------|
| `admin_sede` | Configurar el catálogo de puestos y zonas. Diseñar el croquis (editor). Reservar puestos. Ver historial completo. Configurar tiempo máximo de permanencia. |
| `recepcion` | Ver el croquis en tiempo real. Asignar un puesto libre a una visita vehicular durante el check-in. Liberar el puesto en el check-out. |
| `seguridad` | Ver el croquis en tiempo real (solo lectura). Ver detalle de quién ocupa cada puesto. Recibir alertas de permanencia prolongada. |
| `super_admin` | Acceso de lectura global cross-sede. Configuración de políticas de retención de historial. |
| `auditor` | Solo lectura del historial de ocupación. Sin operaciones de escritura. |

---

## 5. Requerimientos Funcionales

### RF-PK-01 — Catálogo de Puestos de Estacionamiento

- El sistema debe gestionar un catálogo de puestos por sede con los siguientes atributos:
  - **Código del puesto:** identificador único dentro de la sede (ej. `A-01`, `B-12`, `VIP-01`).
  - **Zona:** agrupación lógica de puestos (ej. Zona A, Zona B, Zona Gerencia).
  - **Nivel / Piso:** para estacionamientos de varios niveles (ej. P1, P2, Sótano).
  - **Tipo de puesto:** Regular, Reservado, Discapacitado, VIP/Gerencia, Moto, Carga.
  - **Capacidad:** normalmente 1 vehículo; puede ser 2 para motos en tándem.
  - **Estado base:** Activo / Inactivo (un puesto inactivo no aparece disponible; ej. puesto dañado o en mantenimiento).
  - **Posición en el croquis:** coordenadas `(x, y)` en el sistema SVG del mapa de la sede (tipo: `float`).
  - **Dimensiones en el croquis:** `ancho` y `alto` para el rectángulo visual del puesto.
  - **Notas:** campo libre para observaciones del administrador.
- El administrador puede crear, editar e inactivar puestos desde la UI.
- No se puede eliminar un puesto con historial de ocupación (solo inactivar).

### RF-PK-02 — Estado en Tiempo Real de cada Puesto

- El estado operativo de cada puesto se deriva de los datos de ocupación, no es un campo estático:
  
  | Estado | Condición | Color en Croquis |
  |--------|-----------|-----------------|
  | **LIBRE** | No hay `Estacionamiento` activo vinculado | 🟢 Verde |
  | **OCUPADO** | Existe `Estacionamiento` con `estado=OCUPADO` | 🔴 Rojo |
  | **RESERVADO** | Existe una `ReservaPuesto` vigente sin visita | 🟡 Amarillo |
  | **PRÓXIMO A VENCER** | Ocupado y supera el 80% del tiempo máximo | 🟠 Naranja |
  | **TIEMPO VENCIDO** | Supera el tiempo máximo configurado | 🔴 Rojo parpadeante (animado) |
  | **INACTIVO** | `PuestoEstacionamiento.activo = False` | ⬛ Gris oscuro |

### RF-PK-03 — Croquis Visual Interactivo

- La UI de React muestra un **croquis SVG del estacionamiento** con:
  - Cada puesto renderizado como un rectángulo en la posición configurada.
  - Color según estado (ver tabla RF-PK-02).
  - Código del puesto visible dentro del rectángulo.
  - Tooltip al hacer hover: placa, nombre del visitante, hora de ingreso, tiempo transcurrido.
  - Click en puesto libre: inicia el flujo de asignación a una visita.
  - Click en puesto ocupado: muestra el detalle de la visita vinculada.
- El croquis es responsive y soporta zoom (scroll) y pan (arrastrar) para estacionamientos grandes.
- Leyenda de colores siempre visible en el mapa.
- Contador de resumen en el encabezado: `Libres: 12 | Ocupados: 8 | Reservados: 2 | Total: 22`.

### RF-PK-04 — Editor de Croquis (admin_sede)

- El `admin_sede` accede al editor de croquis desde `Configuración → Estacionamiento`.
- El editor permite:
  - Configurar el fondo del croquis (dimensiones del área total en metros o unidades relativas).
  - Cargar una imagen de fondo opcional (plano de planta de la sede) como referencia visual.
  - Agregar puestos arrastrando y soltando (drag & drop) sobre el área.
  - Mover, redimensionar y rotar puestos dentro del mapa.
  - Cambiar el tipo y código de cada puesto.
  - Agrupar puestos en zonas (el editor colorea cada zona con un tono diferenciado).
  - Guardar el layout como JSON de coordenadas.
- El editor tiene un botón **PUBLICAR** para activar el nuevo layout sin afectar las asignaciones en curso.
- **El editor es no-destructivo:** cambiar la posición de un puesto en el mapa no afecta su historial de ocupación.

### RF-PK-05 — Asignación de Puesto en Check-in

- Durante el check-in vehicular (flujo existente en el módulo de Recepción):
  - Se muestra el croquis interactivo con solo los puestos disponibles (LIBRE) resaltados.
  - El recepcionista hace click en el puesto deseado.
  - El sistema verifica en ese instante, con `SELECT FOR UPDATE`, que el puesto sigue libre.
  - Si está libre: crea el `Estacionamiento` con FK al `PuestoEstacionamiento` seleccionado.
  - Si otro recepcionista lo tomó en ese instante: muestra error "Puesto ocupado por otra visita" y actualiza el mapa.
- **Como alternativa** al croquis, existe un dropdown ordenado por zona/puesto para ingreso rápido desde teclado (accesibilidad).

### RF-PK-06 — Reserva de Puestos

- El `admin_sede` puede reservar un puesto (sin vincularlo a una visita) con:
  - Motivo de la reserva (texto libre, máx. 100 chars).
  - Fecha/hora de inicio y fin de la reserva (duración finita).
  - Nombre del beneficiario de la reserva (ej. "Visita Institucional - Director Regional").
- Un puesto reservado aparece en amarillo en el croquis y no puede asignarse por recepción.
- Al vencer la fecha/hora fin, la reserva expira automáticamente (Celery Beat job).
- Una reserva puede cancelarse manualmente antes de su vencimiento.

### RF-PK-07 — Liberación de Puesto en Check-out

- Durante el check-out de una visita vehicular:
  - El sistema detecta automáticamente el puesto asignado a la visita.
  - Registra `hora_liberacion` en el `Estacionamiento` y cambia estado a `LIBERADO`.
  - El puesto vuelve a estado LIBRE en el croquis inmediatamente.
- Si la visita sale sin registrar check-out (caso de fuerza mayor), el `admin_sede` puede liberar el puesto manualmente con una justificación.

### RF-PK-08 — Alertas de Permanencia

- Integra con el sistema de alertas existente (Rust Worker + Redis):
  - **Alerta tipo 1 (Aviso):** Cuando un vehículo supera el 80% del tiempo máximo configurado → notificación al `admin_sede`.
  - **Alerta tipo 2 (Crítica):** Cuando supera el 100% del tiempo máximo → notificación urgente al `admin_sede` y al `seguridad`.
- El tiempo máximo es configurable por sede (`PARKING_MAX_TIEMPO_MINUTOS`, default 480 min = 8 h).
- El puesto aparece en naranja (Alerta tipo 1) o rojo parpadeante (Alerta tipo 2) en el croquis.

### RF-PK-09 — Historial de Ocupación por Puesto

- El sistema debe mantener el historial completo de ocupaciones de cada puesto.
- Consulta disponible con filtros:
  - Por puesto (código).
  - Por zona.
  - Por rango de fechas.
  - Por estado (OCUPADO / LIBERADO).
- Métricas disponibles por puesto:
  - Tiempo promedio de ocupación.
  - Número de ocupaciones en un período.
  - Puestos más usados (ranking).
  - Puestos nunca usados en los últimos N días.

### RF-PK-10 — Vista "Vehículos en Instalaciones" (Mejora RF-18)

- El panel existente de "Vehículos en Instalaciones" se reemplaza por el croquis interactivo.
- Incluye:
  - Vista de lista (tabla) como alternativa al croquis para sedes sin pantalla grande.
  - Filtro por zona, nivel, tipo de puesto, estado, tiempo de permanencia.
  - Ordenamiento por "más tiempo en instalaciones" para detectar vehículos olvidados.
  - Botón de exportación CSV del estado actual.

---

## 6. Requerimientos No Funcionales

| ID | Categoría | Requisito |
|----|-----------|-----------|
| **RNF-PK-01** | Consistencia | La asignación de puesto usa `SELECT FOR UPDATE` para prevenir condición de carrera. Es imposible asignar el mismo puesto dos veces simultáneamente. |
| **RNF-PK-02** | Rendimiento | El croquis carga en < 1 segundo para estacionamientos de hasta 500 puestos. El estado de los puestos se actualiza en < 500 ms. |
| **RNF-PK-03** | Escalabilidad | El modelo soporta múltiples zonas y niveles. No hay límite de puestos por sede (el límite práctico es el rendimiento SVG del browser, estimado en ~1000 puestos). |
| **RNF-PK-04** | Aislamiento | Los puestos y su historial pertenecen a una sola sede. El RLS de PostgreSQL impide el acceso cruzado. |
| **RNF-PK-05** | Auditabilidad | Toda asignación, liberación, reserva y cambio de configuración queda en `AuditLog`. |
| **RNF-PK-06** | Compatibilidad | El croquis SVG funciona en Chrome/Edge moderno y en tablets (pantalla ≥ 768px). |
| **RNF-PK-07** | Accesibilidad | El croquis tiene alternativa de lista (tabla) para operadores que no pueden usar pantalla táctil. |

---

## 7. Modelo de Datos — Cambios al Backend

### 7.1. Nuevas Entidades

```python
# backend/apps/parking/models.py — VERSIÓN EXTENDIDA

class ZonaEstacionamiento(SedeModelBase):
    """Zona o sector dentro del estacionamiento de una sede."""
    nombre      = models.CharField(max_length=50)      # "Zona A", "Gerencia", "Sótano P1"
    descripcion = models.CharField(max_length=200, blank=True)
    nivel       = models.CharField(max_length=20, blank=True)  # "P1", "P2", "Planta Baja"
    color_mapa  = models.CharField(max_length=7, default='#e2e8f0')  # Color de fondo en el croquis
    orden       = models.PositiveSmallIntegerField(default=0)  # Orden de visualización
    
    class Meta(SedeModelBase.Meta):
        db_table = 'zona_estacionamiento'
        ordering = ['orden', 'nombre']


class PuestoEstacionamiento(SedeModelBase):
    """
    Puesto individual de estacionamiento — ENTIDAD REAL, no texto libre.
    Reemplaza los campos zona/nivel/plaza_numero del modelo Estacionamiento actual.
    """
    TIPOS = [
        ('regular',      'Regular'),
        ('reservado',    'Reservado Permanente'),
        ('discapacidad', 'Discapacitado / Accesible'),
        ('vip',          'Gerencia / VIP'),
        ('moto',         'Motocicleta'),
        ('carga',        'Carga y Descarga'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    zona        = models.ForeignKey(ZonaEstacionamiento, on_delete=models.PROTECT,
                                    related_name='puestos')
    codigo      = models.CharField(max_length=10)      # "A-01", "VIP-03", "D-02"
    tipo        = models.CharField(max_length=15, choices=TIPOS, default='regular')
    capacidad   = models.PositiveSmallIntegerField(default=1)  # 1 coche, 2 motos
    activo      = models.BooleanField(default=True)
    notas       = models.TextField(blank=True)
    
    # Posición en el croquis SVG (coordenadas relativas 0–100 sobre el area del mapa)
    croquis_x   = models.FloatField(default=0.0)
    croquis_y   = models.FloatField(default=0.0)
    croquis_w   = models.FloatField(default=5.0)   # ancho en % del área total
    croquis_h   = models.FloatField(default=4.0)   # alto  en % del área total
    croquis_rot = models.FloatField(default=0.0)   # rotación en grados

    class Meta(SedeModelBase.Meta):
        db_table = 'puesto_estacionamiento'
        unique_together = [('sede', 'codigo')]       # Código único por sede
        indexes = [
            models.Index(fields=['sede', 'zona', 'activo']),
            models.Index(fields=['sede', 'tipo']),
        ]

    @property
    def estado_actual(self) -> str:
        """Derivado de los registros de Estacionamiento y ReservaPuesto."""
        from django.utils import timezone
        ahora = timezone.now()
        if self.estacionamientos.filter(estado='OCUPADO').exists():
            return 'OCUPADO'
        if self.reservas.filter(
            fecha_inicio__lte=ahora, fecha_fin__gte=ahora
        ).exists():
            return 'RESERVADO'
        return 'LIBRE'


class ReservaPuesto(SedeModelBase):
    """Reserva temporal de un puesto sin visita vinculada."""
    puesto          = models.ForeignKey(PuestoEstacionamiento, on_delete=models.PROTECT,
                                        related_name='reservas')
    motivo          = models.CharField(max_length=100)
    beneficiario    = models.CharField(max_length=100, blank=True)
    fecha_inicio    = models.DateTimeField()
    fecha_fin       = models.DateTimeField()
    creado_por      = models.ForeignKey('core.Usuario', on_delete=models.PROTECT,
                                        related_name='reservas_creadas')
    cancelado       = models.BooleanField(default=False)
    
    class Meta(SedeModelBase.Meta):
        db_table = 'reserva_puesto'
        indexes = [models.Index(fields=['puesto', 'fecha_inicio', 'fecha_fin'])]


# MODELO EXISTENTE — MODIFICACIÓN (migración con FK)
class Estacionamiento(SedeModelBase):
    """Ocupación activa o histórica de un puesto."""
    # ... campos existentes (placa, marca_modelo, color, etc.) ...
    
    # CAMBIO: plaza_numero, zona, nivel → FK al PuestoEstacionamiento
    puesto      = models.ForeignKey(
        PuestoEstacionamiento,
        on_delete=models.PROTECT,
        related_name='estacionamientos',
        null=True,   # null=True durante la migración; será NOT NULL tras la migración de datos
    )
    
    # DEPRECADOS (se mantienen en la migración de datos, luego se eliminan en v2.0):
    # zona, nivel, plaza_numero → reemplazados por puesto FK
    
    class Meta(SedeModelBase.Meta):
        db_table = 'estacionamiento'
        # NUEVA RESTRICCIÓN: un puesto solo puede tener UN estacionamiento OCUPADO
        constraints = [
            models.UniqueConstraint(
                fields=['puesto'],
                condition=models.Q(estado='OCUPADO'),
                name='unique_puesto_ocupado'
            )
        ]
```

### 7.2. Diagrama Entidad-Relación

```mermaid
erDiagram
    Sede ||--o{ ZonaEstacionamiento : "tiene zonas"
    ZonaEstacionamiento ||--|{ PuestoEstacionamiento : "contiene puestos"
    PuestoEstacionamiento ||--o{ Estacionamiento : "registra ocupaciones"
    PuestoEstacionamiento ||--o{ ReservaPuesto : "puede ser reservado"
    Estacionamiento }o--|| Visita : "pertenece a visita"
    ReservaPuesto }o--|| Usuario : "creado_por"
    
    PuestoEstacionamiento {
        uuid id PK
        string codigo "A-01, VIP-03"
        string tipo "regular|reservado|vip..."
        bool activo
        float croquis_x
        float croquis_y
        float croquis_w
        float croquis_h
    }
    
    ZonaEstacionamiento {
        uuid id PK
        string nombre
        string nivel "P1, P2"
        string color_mapa
    }
    
    Estacionamiento {
        uuid id PK
        string placa
        string estado "OCUPADO|LIBERADO"
        datetime hora_ingreso
        datetime hora_liberacion
    }
    
    ReservaPuesto {
        uuid id PK
        string motivo
        datetime fecha_inicio
        datetime fecha_fin
        bool cancelado
    }
```

---

## 8. Lógica de Asignación de Puestos

### 8.1. Prevención de Colisión (SELECT FOR UPDATE)

```python
# backend/apps/parking/services.py

from django.db import transaction

@transaction.atomic
def asignar_puesto(visita_id: uuid.UUID, puesto_id: uuid.UUID, recepcion_user) -> Estacionamiento:
    """
    Asigna un puesto a una visita de forma atómica.
    Lanza PuestoNoDisponible si el puesto fue tomado en el instante entre
    que el recepcionista lo vio libre y lo confirmó.
    """
    # Bloqueo a nivel fila: ninguna otra transacción puede leer/escribir
    # este puesto hasta que esta transacción termine
    puesto = PuestoEstacionamiento.objects.select_for_update().get(
        id=puesto_id, sede=recepcion_user.sede, activo=True
    )
    
    # Verificación post-bloqueo
    if puesto.estado_actual != 'LIBRE':
        raise PuestoNoDisponible(
            f"El puesto {puesto.codigo} ya no está disponible."
        )
    
    # Crear el registro de ocupación
    estacionamiento = Estacionamiento.objects.create(
        visita_id=visita_id,
        puesto=puesto,
        placa=...,
        estado='OCUPADO',
    )
    
    # Registrar en AuditLog
    audit_action(recepcion_user, 'parking.puesto.asignado', {
        'puesto': puesto.codigo,
        'visita': str(visita_id),
    })
    
    return estacionamiento
```

### 8.2. Estrategia de Migración de Datos

El campo `plaza_numero` (texto libre) existente se migra en 3 pasos:

```
Paso 1: Crear ZonaEstacionamiento y PuestoEstacionamiento con los datos únicos
        existentes en zona + plaza_numero de la tabla estacionamiento.

Paso 2: Ejecutar script de migración de datos para vincular cada registro
        Estacionamiento con su PuestoEstacionamiento correspondiente.

Paso 3: Agregar la restricción NOT NULL en puesto_id y el UniqueConstraint.
        Los campos zona, nivel, plaza_numero quedan como campos de auditoría
        (deprecated) hasta v2.0 cuando se eliminan.
```

---

## 9. Croquis Visual — Arquitectura del Componente

### 9.1. Tecnología de Renderizado

El croquis se implementa como **SVG nativo renderizado por React** (sin dependencias de librerías de diagramas de terceros). Esta decisión se basa en:

- El SVG nativo tiene mejor rendimiento para < 500 elementos que Canvas o librerías como D3/Konva para este caso de uso.
- Control total del estilo vía Tailwind CSS y CSS Custom Properties del Design System.
- Accesibilidad nativa: `role`, `aria-label` en cada puesto.
- Sin lock-in a librerías de terceros.

> [!TIP]
> Si la sede tiene > 500 puestos (caso raro), se puede migrar el renderer a Canvas o WebGL en v2.0 sin cambiar la API del componente.

### 9.2. Estructura del Componente React

```typescript
// frontend/src/components/parking/CroquisEstacionamiento.tsx

interface CroquisProps {
  sede_id: string;
  modo: 'asignacion' | 'monitoreo' | 'editor';
  onPuestoClick?: (puesto: PuestoEstado) => void;
}

// Estado en tiempo real de un puesto (recibido de la API)
interface PuestoEstado {
  id: string;
  codigo: string;
  tipo: TipoPuesto;
  estado: 'LIBRE' | 'OCUPADO' | 'RESERVADO' | 'PROXIMO_VENCER' | 'VENCIDO' | 'INACTIVO';
  croquis: { x: number; y: number; w: number; h: number; rot: number };
  ocupacion?: {
    placa: string;
    visitante: string;
    hora_ingreso: string;
    minutos_ocupado: number;
  };
  reserva?: {
    motivo: string;
    beneficiario: string;
    hasta: string;
  };
}

// Paleta de colores según estado (usa tokens del Design System)
const COLORES_ESTADO: Record<string, string> = {
  LIBRE:           'var(--color-success)',      // Verde
  OCUPADO:         'var(--color-danger)',        // Rojo
  RESERVADO:       'var(--color-warning)',       // Amarillo
  PROXIMO_VENCER:  '#f97316',                   // Naranja
  VENCIDO:         'var(--color-danger)',        // Rojo (con animación CSS pulse)
  INACTIVO:        '#6b7280',                   // Gris
};
```

### 9.3. Wireframe del Croquis

```
┌────────────────────────────────────────────────────────────────────┐
│  🅿️ CROQUIS ESTACIONAMIENTO — Sede HV-Central                     │
│  Libres: 14 🟢 | Ocupados: 6 🔴 | Reservados: 2 🟡 | Total: 22   │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│   ══════════════ ZONA A ══════════════                             │
│   ┌───┐ ┌───┐ ┌───┐ ┌───┐ ┌───┐ ┌───┐                           │
│   │A-1│ │A-2│ │A-3│ │A-4│ │A-5│ │A-6│                           │
│   │ 🟢│ │ 🔴│ │ 🟢│ │ 🟢│ │ 🟡│ │ 🟢│                           │
│   └───┘ └───┘ └───┘ └───┘ └───┘ └───┘                           │
│                                                                    │
│   ══ ZONA VIP ══     ══════════ ZONA B ════════════               │
│   ┌───┐ ┌───┐        ┌───┐ ┌───┐ ┌───┐ ┌───┐                    │
│   │V-1│ │V-2│        │B-1│ │B-2│ │B-3│ │B-4│                    │
│   │ 🔴│ │ 🔴│        │ 🟢│ │🔴 │ │ 🟢│ │ ⬛│                    │
│   └───┘ └───┘        └───┘ └───┘ └───┘ └───┘                    │
│            (B-4: Inactivo — en mantenimiento)                     │
├────────────────────────────────────────────────────────────────────┤
│  LEYENDA: 🟢 Libre  🔴 Ocupado  🟡 Reservado  🟠 Por vencer  ⬛Inactivo │
└────────────────────────────────────────────────────────────────────┘
```

### 9.4. Tooltip al Hover sobre Puesto Ocupado

```
┌─────────────────────────────┐
│ 🔴 Puesto A-02              │
│ Placa: ABC-1234             │
│ Visitante: Juan Pérez       │
│ Ingresó: 09:15 AM           │
│ Tiempo: 2h 47min            │
│ Destino: Dpto. RRHH         │
│ [Ver detalle] [Liberar]     │
└─────────────────────────────┘
```

---

## 10. API REST — Endpoints

| Método | Endpoint | Rol mínimo | Descripción |
|--------|----------|-----------|-------------|
| `GET` | `/api/parking/zonas/` | `recepcion` | Listar zonas de la sede activa |
| `POST` | `/api/parking/zonas/` | `admin_sede` | Crear zona |
| `GET` | `/api/parking/puestos/` | `recepcion` | Listar todos los puestos con su estado actual |
| `GET` | `/api/parking/puestos/croquis/` | `recepcion` | Puestos con coordenadas del croquis (usado por el componente SVG) |
| `POST` | `/api/parking/puestos/` | `admin_sede` | Crear un nuevo puesto |
| `PATCH` | `/api/parking/puestos/{id}/` | `admin_sede` | Editar puesto (tipo, notas, inactivar) |
| `PATCH` | `/api/parking/puestos/{id}/posicion/` | `admin_sede` | Actualizar posición en el croquis (editor) |
| `GET` | `/api/parking/puestos/{id}/historial/` | `admin_sede` | Historial de ocupaciones de un puesto |
| `POST` | `/api/parking/asignar/` | `recepcion` | Asignar puesto a visita (SELECT FOR UPDATE) |
| `POST` | `/api/parking/liberar/{estacionamiento_id}/` | `recepcion` | Liberar puesto en check-out |
| `GET` | `/api/parking/reservas/` | `admin_sede` | Listar reservas activas |
| `POST` | `/api/parking/reservas/` | `admin_sede` | Crear reserva de puesto |
| `DELETE` | `/api/parking/reservas/{id}/` | `admin_sede` | Cancelar una reserva |
| `GET` | `/api/parking/estadisticas/` | `admin_sede` | Métricas de ocupación por zona/período |
| `GET` | `/api/parking/en-instalaciones/` | `seguridad` | Lista de vehículos actualmente en el estacionamiento |

---

## 11. Flujo de Trabajo Completo

### 11.1. Check-in Vehicular con Croquis

```mermaid
flowchart TD
    A["Recepcionista inicia\ncheck-in vehicular"] --> B["Se muestra el Croquis\ncon puestos LIBRES resaltados"]
    B --> C{"¿Recepcionista selecciona\nun puesto en el croquis?"}
    C -- Click en puesto --> D["API POST /api/parking/asignar/\ncon SELECT FOR UPDATE"]
    D --> E{"¿Puesto sigue libre?"}
    E -- Sí --> F["Crea Estacionamiento\nestado=OCUPADO"]
    F --> G["Croquis actualiza el puesto\na color ROJO"]
    G --> H["Check-in completado\ncon número de puesto confirmado"]
    E -- No, tomado en el instante --> I["Error: 'Puesto A-02 ya está ocupado'\nCroquis se refresca automáticamente"]
    I --> B
    C -- Dropdown manual --> J["Recepcionista escribe/selecciona\nel código del puesto"]
    J --> D
```

### 11.2. Check-out y Liberación

```mermaid
flowchart LR
    A["Check-out de visita\nvehicular"] --> B["Sistema detecta\nEstacionamiento OCUPADO vinculado"]
    B --> C["Registra hora_liberacion\nestado = LIBERADO"]
    C --> D["Puesto vuelve a LIBRE\nen el croquis (tiempo real)"]
    D --> E["AuditLog registra\nliberación"]
    E --> F{"¿Estaba en alerta\nde permanencia?"}
    F -- Sí --> G["Cancela la alerta\nen Redis/Rust Worker"]
    F -- No --> H["Fin del flujo"]
    G --> H
```

---

## 12. Plan de Implementación (Sprints)

> [!IMPORTANT]
> Esta feature es una **mejora futura (v1.5)**. Se planifica para comenzar después de que el MVP v1.0 (módulos de Recepción, Visitantes, Carnets y Alertas) esté en producción y estable.

| Sprint | Duración | Entregables | Prioridad |
|--------|----------|-------------|-----------|
| **S-1: Modelos y Migración** | 2 semanas | `ZonaEstacionamiento`, `PuestoEstacionamiento`, `ReservaPuesto`. Migración de datos desde texto libre a FK. Script de migración validado con datos de staging. Nuevas restricciones de integridad. | 🔴 Alta (una vez en v1.5) |
| **S-2: API REST y Lógica de Negocio** | 1 semana | Todos los endpoints listados. `asignar_puesto()` con SELECT FOR UPDATE. `liberar_puesto()`. Service de estado calculado por puesto. | 🔴 Alta |
| **S-3: Componente Croquis (React SVG)** | 2 semanas | `CroquisEstacionamiento.tsx`: renderizado SVG, colores por estado, tooltips, zoom/pan, modo monitoreo y modo asignación. `useParking` hook. Polling cada 30s. | 🔴 Alta |
| **S-4: Editor de Croquis** | 2 semanas | `EditorCroquis.tsx`: drag & drop de puestos, redimensionado, agrupación por zonas, carga de imagen de fondo, botón Publicar. | 🟠 Media |
| **S-5: Reservas y Alertas** | 1 semana | Panel de reservas de puestos. Integración con Rust Worker para alertas de permanencia. Job Celery de expiración de reservas. | 🟠 Media |
| **S-6: Estadísticas e Historial** | 1 semana | Panel de historial por puesto. Dashboard de métricas de ocupación. Exportación CSV. | 🟡 Baja |
| **S-7: Hardening y Pruebas** | 1 semana | Tests de carga del croquis SVG (500 puestos). Tests de concurrencia (asignación simultánea). Revisión de accesibilidad. | 🟡 Baja |

**Duración total estimada:** 10 semanas (en paralelo con otras features de v1.5).  
**Dependencia:** Requiere que el modelo `Estacionamiento` existente tenga datos suficientes para la migración de datos piloto.

---

## 13. Criterios de Aceptación

### CA-PK-01 — Sin Doble Asignación
> ✅ **Dado** que dos recepcionistas intentan asignar el mismo puesto simultáneamente,  
> **cuando** ambos confirman al mismo tiempo,  
> **entonces** exactamente uno de ellos tiene éxito (HTTP 201) y el otro recibe un error claro (HTTP 409 "Puesto no disponible") sin que el puesto quede en estado inconsistente.

### CA-PK-02 — Croquis Refleja Estado Real
> ✅ **Dado** que un vehículo es asignado al puesto B-03,  
> **cuando** el croquis se actualiza (máx. 30 segundos),  
> **entonces** el puesto B-03 aparece en color rojo y el tooltip muestra la placa y el nombre del visitante.

### CA-PK-03 — Puestos Inactivos No Asignables
> ✅ **Dado** que el puesto A-04 está marcado como Inactivo,  
> **cuando** el recepcionista intenta asignarlo desde el croquis o el dropdown,  
> **entonces** el sistema rechaza la asignación (HTTP 400) y el puesto aparece en gris en el croquis.

### CA-PK-04 — Reserva Bloquea Asignación
> ✅ **Dado** que el puesto V-01 tiene una reserva activa,  
> **cuando** el recepcionista intenta asignarlo a una visita,  
> **entonces** el sistema rechaza la asignación con el mensaje "Puesto reservado hasta [fecha/hora]".

### CA-PK-05 — Migración No Destructiva
> ✅ **Dado** que existen N registros de `Estacionamiento` con `plaza_numero` como texto libre,  
> **cuando** se ejecuta la migración de datos,  
> **entonces** todos los registros tienen un `puesto_id` válido y no se pierde ningún registro histórico.

### CA-PK-06 — Alerta de Permanencia
> ✅ **Dado** que un vehículo lleva en el estacionamiento el 80% del tiempo máximo configurado,  
> **cuando** el job de Celery evalúa los tiempos,  
> **entonces** el `admin_sede` recibe la notificación configurada y el puesto aparece en naranja en el croquis.

---

## 14. Riesgos y Mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|-------------|---------|-----------|
| **Migración de texto libre falla** | Media | Alto | Script de migración validado en staging con datos reales antes de producción. Rollback planificado. |
| **Performance del SVG con muchos puestos** | Baja (< 500 puestos) | Medio | Virtualización SVG (render solo los puestos visibles en el viewport) si se supera el umbral. Fallback a tabla. |
| **Condición de carrera en asignación** | Baja (SELECT FOR UPDATE) | Crítico | El SELECT FOR UPDATE a nivel BD es la garantía definitiva; no hay workaround necesario, es la mitigación. |
| **Coordenadas del croquis inconsistentes** | Media | Bajo | El editor valida que los puestos no se superpongan antes de publicar. Los cambios en el layout no afectan la asignación. |
| **Adopción: recepcionistas prefieren texto libre** | Media | Medio | El croquis es más rápido que escribir texto libre; capacitación práctica de 30 minutos es suficiente. El dropdown es el fallback para quienes no dominan la UI visual. |
| **Plano de estacionamiento cambia físicamente** | Baja | Bajo | El editor permite reorganizar el croquis sin afectar el historial. Los puestos eliminados físicamente se inactivan en el sistema. |

---

## 15. Dependencias Técnicas

### 15.1. Frontend — sin dependencias nuevas

El croquis SVG se implementa con React puro (SVG nativo). No se requieren librerías de diagramas como D3, Konva, React-Flow o similares.

**Opcionales para el editor de croquis (drag & drop):**
```json
{
  "@dnd-kit/core": "^6.x",        // Drag & drop accesible (ya puede estar en el proyecto)
  "@dnd-kit/sortable": "^8.x"     // Si se necesita reordenar zonas
}
```

### 15.2. Backend Python — sin dependencias nuevas

Toda la lógica usa Django ORM, transacciones atómicas y `select_for_update()` nativos. No se requieren paquetes adicionales.

### 15.3. Variables de Entorno (agregar a `.env`)

```env
# Estacionamiento
PARKING_MAX_TIEMPO_MINUTOS=480
PARKING_ALERTA_PORCENTAJE=80
PARKING_MAX_PUESTOS_POR_SEDE=1000
```

---

## 16. Mejoras Futuras (Roadmap)

| ID | Mejora | Justificación | Versión |
|----|--------|--------------|---------|
| **MF-PK-01** | **Integración con sensores IoT de presencia** | Sensor ultrasónico o magnético en cada puesto actualiza el estado automáticamente, sin intervención humana. | v3.0 |
| **MF-PK-02** | **Lectura automática de placas (LPR/OCR)** | Cámara en la entrada del estacionamiento reconoce la placa y sugiere la visita vinculada automáticamente. | v3.0 |
| **MF-PK-03** | **App móvil para vigilante de playa** | El vigilante recorre el estacionamiento con su móvil y puede reportar puestos ocupados/libres y vehículos sospechosos. | v2.0 |
| **MF-PK-04** | **Puestos con múltiples turnos reservados** | Agenda de reservas: el mismo puesto puede tener múltiples reservas en distintos bloques horarios del día. | v2.0 |
| **MF-PK-05** | **Mapa de calor de uso histórico** | Visualización de qué puestos se ocupan más (overlay de color en el croquis según el % de tiempo ocupado en el período). | v2.0 |
| **MF-PK-06** | **Notificación al visitante** | WhatsApp/email al visitante con la ubicación de su puesto asignado (ej. "Su vehículo está en el Puesto A-07, Zona A"). | v2.0 |
| **MF-PK-07** | **Integración con barreras electromecánicas** | El sistema autoriza la apertura de la pluma o torniquete vehicular al detectar una asignación válida. | v3.0 |

---

## Estado vs. Modelo Actual — Comparativa

| Aspecto | v1.0 Actual | v1.5 con esta Feature |
|---------|------------|----------------------|
| Catálogo de puestos | Texto libre (`zona`, `plaza_numero`) | Entidad `PuestoEstacionamiento` con FK |
| Verificación de disponibilidad | No existe | SELECT FOR UPDATE + UniqueConstraint |
| Colisión de asignación | Posible | Imposible a nivel BD |
| Vista del estado | Lista de texto | Croquis SVG interactivo con colores |
| Puestos reservados | No existe | `ReservaPuesto` con vigencia temporal |
| Puestos inactivos/mantenimiento | No existe | Campo `activo` en `PuestoEstacionamiento` |
| Historial por puesto | Consulta general de la tabla | Historial directo por código de puesto |
| Alertas de permanencia | Integradas con Rust Worker (genéricas) | Vinculadas al puesto específico con tooltip en croquis |

---

*Documento generado el 2026-11-27. Esta feature es una mejora planificada para la versión 1.5 del SCGV, diseñada para complementar el módulo de acceso vehicular existente sin romper compatibilidad con el modelo de datos actual.*
