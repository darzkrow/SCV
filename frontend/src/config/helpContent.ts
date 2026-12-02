export type HelpCategory =
  | 'Garita y Acceso'
  | 'Visitas y Citas'
  | 'Seguridad y Recursos'
  | 'Reportes y Auditoría'
  | 'Administración';

export interface HelpStep {
  title: string;
  detail: string;
}

export interface ModuleHelpGuide {
  id: string;
  route: string;
  title: string;
  subtitle: string;
  category: HelpCategory;
  roles: string[];
  summary: string;
  steps: HelpStep[];
  tips: string[];
  faqs: Array<{ q: string; a: string }>;
}

export const MODULE_HELP_GUIDES: ModuleHelpGuide[] = [
  {
    id: 'dashboard',
    route: '/dashboard',
    title: 'Panel Principal',
    subtitle: 'Resumen operativo en tiempo real de la sede activa',
    category: 'Garita y Acceso',
    roles: ['Todos los roles'],
    summary:
      'Muestra los indicadores clave del día: visitantes en instalaciones, citas programadas, carnets disponibles, puestos de estacionamiento ocupados y alertas activas.',
    steps: [
      {
        title: 'Verifique la sede activa',
        detail:
          'En la barra superior confirme en qué sede está operando. Si tiene múltiples sedes asignadas, puede cambiarla desde el selector.',
      },
      {
        title: 'Revise los KPIs del turno y categorías',
        detail:
          'Consulte el aforo actual dentro de la sede, los ingresos vehiculares, alertas de estadía excedida y el conteo cuantificado del día por motivo (Empresas, Personales, Médicas, Ex-Trabajadores TH y Jubilados).',
      },
      {
        title: 'Acceda rápido a cada módulo',
        detail:
          'Use los accesos directos o el menú lateral para ir a Garita Rápida, Recepción, Estacionamiento o Libro de Novedades.',
      },
    ],
    tips: [
      'Puede personalizar colores, modo claro/oscuro y tamaño de fuente desde el botón "Tema" en la cabecera.',
      'El indicador de red en la cabecera confirma si está conectado o trabajando en modo offline.',
    ],
    faqs: [
      {
        q: '¿Por qué los números cambian al cambiar de sede?',
        a: 'Cada sede está aislada por seguridad (Row-Level Security) y muestra únicamente sus propios visitantes, carnets y puestos.',
      },
    ],
  },
  {
    id: 'garita',
    route: '/garita',
    title: 'Garita Rápida (Offline-First)',
    subtitle: 'Control de entrada en 10 segundos y salida en 3–5 segundos, incluso sin internet',
    category: 'Garita y Acceso',
    roles: ['Recepción', 'Seguridad', 'Admin Sede', 'Super Admin'],
    summary:
      'Diseñada para puntos de acceso de alto tráfico. Almacena localmente las citas del día, carnets disponibles y padrón de cédulas para operar sin interrupciones aunque falle la red.',
    steps: [
      {
        title: 'Escanee, busque o use las listas de 1 clic',
        detail:
          'En la pantalla inicial puede escanear cédula, código QR de cita (VIS-...), QR de carnet (CARNET:...) o placa, o hacer clic directo en "Ingresar" / "Salida" en las listas de Citas Hoy y Visitantes en Sede.',
      },
      {
        title: 'Verifique el semáforo de ingreso',
        detail:
          'Verde indica visitante con cita pre-registrada; Amarillo indica visitante sin cita previa (autocompleta el nombre si está en caché/API); Rojo activa salida rápida si ya está dentro.',
      },
      {
        title: 'Asigne destino, motivo, empresa, carnet y vehículo',
        detail:
          'Seleccione la oficina destino y el motivo (Personal, Empresa —con buscador/registro rápido—, Médica, Ex-Trabajador o Jubilado). Asigne carnet o marque "Solo Conductor / Sin carnet". Si trae vehículo o moto, indique placa y Tipo → Marca → Modelo, además de equipos o foto opcional.',
      },
      {
        title: 'Confirme entrada o agregue acompañante',
        detail:
          'Pulse "Confirmar Entrada (10s)" para registrar de forma instantánea. Si vienen varios ocupantes en el mismo vehículo, use "+ Agregar acompañante".',
      },
      {
        title: 'Salida rápida por QR de carnet o Cierre Masivo',
        detail:
          'Al salir, escanee la cédula o el QR del carnet físico (CARNET:...) sin pedir cédula. Al final de la tarde use "Cierre Jornada" para dar salida simultánea a todas las visitas abiertas.',
      },
    ],
    tips: [
      'Atajo F2: vuelve inmediatamente al modo de escaneo de entrada.',
      'Atajo F4: cambia directamente a Salida Rápida.',
      'Si está sin internet, las operaciones quedan en cola y se sincronizan automáticamente al volver la conexión.',
    ],
    faqs: [
      {
        q: '¿Qué pasa si la cédula no aparece en la búsqueda?',
        a: 'Puede escribir el nombre completo manualmente; al confirmar el ingreso quedará guardado para futuras visitas.',
      },
      {
        q: '¿Es obligatorio tomar foto en garita?',
        a: 'No. El botón "Tomar foto (Opcional)" le permite capturar o subir una foto solo cuando sea necesario sin retrasar el flujo.',
      },
    ],
  },
  {
    id: 'recepcion',
    route: '/recepcion',
    title: 'Recepción & Check-In',
    subtitle: 'Registro completo de visitas con validación de cita, foto, vehículo y equipos',
    category: 'Garita y Acceso',
    roles: ['Recepción', 'Admin Sede', 'Super Admin'],
    summary:
      'Flujo guiado en 2 pasos para recepción formal, gestión de autoridades VIP con pase directo y control de visitas activas y finalizadas.',
    steps: [
      {
        title: 'Escáner QR Rápido o Nuevo Check-In',
        detail:
          'Use la barra "Escáner QR Rápido" para leer un pase de cita (VIS-...) —autocompleta los datos y autoasigna el primer carnet disponible— o pulse "Nuevo Check-in (F2)" para ingreso manual.',
      },
      {
        title: 'Captura fotográfica (opcional)',
        detail:
          'Puede tomar fotografía con la cámara web, subir una imagen o pulsar "Omitir foto" para continuar sin cámara.',
      },
      {
        title: 'Paso 2: Destino, motivo, carnet/conductor, vehículo y equipos',
        detail:
          'Elija departamento, anfitrión y motivo (Personal, Empresa —buscando o registrando al escribir—, Médica, Ex-Trabajador o Jubilado). Asigne carnet o marque "Conductor en área externa (Sin carnet)", e indique vehículo/equipos si aplica.',
      },
      {
        title: 'Salida por QR de Carnet y Cierre Masivo',
        detail:
          'Escanee el QR del carnet físico en la barra superior para abrir su salida sin pedir cédula. Al final del día use "Cierre Jornada" para cerrar todas las visitas activas en 1 clic.',
      },
    ],
    tips: [
      'Use la pestaña "Autoridades / Pase VIP" para registrar entradas y salidas de 1 clic para directivos con carnet permanente.',
      'Si una empresa no aparece en la lista, use "+ Registrar nueva empresa" dentro del mismo formulario.',
    ],
    faqs: [
      {
        q: '¿Dónde veo la foto de un visitante que ya ingresó?',
        a: 'Haga clic en el botón de detalle (ícono de ojo) en la fila de la visita o en el módulo Historial de Visitantes.',
      },
    ],
  },
  {
    id: 'pre-registro',
    route: '/pre-registro',
    title: 'Pre-Registro de Citas',
    subtitle: 'Autorización anticipada de visitas por parte de gerencias y anfitriones',
    category: 'Visitas y Citas',
    roles: ['Anfitrión', 'Recepción', 'Admin Sede', 'Super Admin'],
    summary:
      'Permite a funcionarios y gerencias autorizar con antelación a sus visitantes, generando un código de cita para agilizar su entrada en recepción o garita.',
    steps: [
      {
        title: 'Abra el modal "+ Nueva Autorización"',
        detail:
          'En la vista de citas pendientes pulse "+ Nueva Autorización". Seleccione tipo de documento y cédula (el nombre se autocompleta automáticamente si está disponible) y teléfono +58...',
      },
      {
        title: 'Seleccione ubicación, motivo y empresa',
        detail:
          'Elija Estado → Sede → Oficina Destino, y el motivo (Empresa —buscando o registrando al escribir—, Personal, Médica, Ex-Trabajador TH o Jubilado), fecha/hora y acompañantes si aplica.',
      },
      {
        title: 'Genere y comparta el Pase QR',
        detail:
          'Al autorizar la visita se genera su código y su Pase QR descargable/imprimible. También puede abrirlo luego desde el botón "Pase QR" en cualquier fila de la lista.',
      },
    ],
    tips: [
      'El teléfono debe incluir código de país (ej. +584121234567).',
      'Si el motivo es "Representando a una Empresa", seleccione la empresa de la lista o créela con "+ Nueva empresa".',
    ],
    faqs: [
      {
        q: '¿Por qué un guardia de garita no ve este módulo?',
        a: 'El pre-registro es una autorización previa emitida por el anfitrión o recepción; la garita recibe esas citas ya aprobadas.',
      },
    ],
  },
  {
    id: 'visitantes',
    route: '/visitantes',
    title: 'Historial de Visitantes',
    subtitle: 'Directorio maestro, fotografía e historial completo de visitas',
    category: 'Visitas y Citas',
    roles: ['Todos los roles con acceso de lectura'],
    summary:
      'Permite buscar cualquier visitante por nombre, cédula o teléfono, consultar su fotografía, su destino actual/último y el historial detallado de ingresos.',
    steps: [
      {
        title: 'Busque al visitante',
        detail:
          'Escriba cédula, nombre o teléfono en la barra de búsqueda y presione Enter o el botón Buscar.',
      },
      {
        title: 'Consulte su ficha e historial',
        detail:
          'Haga clic en "Ver Detalle" para abrir el modal con su fotografía, sede destino, departamento, anfitrión, carnet y tabla cronológica de visitas.',
      },
    ],
    tips: [
      'La ficha muestra el último destino y estado del visitante sin tener que revisar cada visita una por una.',
    ],
    faqs: [
      {
        q: '¿Quién puede ver la fotografía del visitante?',
        a: 'Por protección de datos, solo roles autorizados (Recepción, Seguridad, Admin Sede y Super Admin) visualizan la foto descifrada.',
      },
    ],
  },
  {
    id: 'carnets',
    route: '/carnets',
    title: 'Control de Carnets',
    subtitle: 'Inventario físico, asignación, extravíos y reposición de pases',
    category: 'Seguridad y Recursos',
    roles: ['Recepción', 'Seguridad', 'Admin Sede', 'Super Admin'],
    summary:
      'Administra el ciclo de vida de los carnets físicos de la sede: disponibles, asignados a visitas activas, extraviados o inactivos.',
    steps: [
      {
        title: 'Monitoree disponibilidad y códigos QR',
        detail:
          'Revise qué carnets están libres o asignados y use el botón "QR" en cada tarjeta para descargar o imprimir la etiqueta CARNET:<NUMERO> del pase físico.',
      },
      {
        title: 'Registre nuevos lotes o incidencias',
        detail:
          'Cree carnets con el prefijo de la sede o marque como extraviado/dañado un pase que no fue devuelto.',
      },
    ],
    tips: [
      'Al registrar la salida de un visitante, el carnet vuelve automáticamente a estado Disponible.',
    ],
    faqs: [
      {
        q: '¿Qué hago si un visitante perdió el carnet?',
        a: 'Al dar salida marque la opción de carnet extraviado; quedará registrado en auditoría y el carnet se bloqueará para no reasignarse.',
      },
    ],
  },
  {
    id: 'estacionamiento',
    route: '/estacionamiento',
    title: 'Control Vehicular y Croquis',
    subtitle: 'Mapa interactivo por zonas, sótanos y control de puestos',
    category: 'Seguridad y Recursos',
    roles: ['Seguridad', 'Recepción', 'Admin Sede', 'Super Admin'],
    summary:
      'Visualiza en tiempo real la ocupación de cada sub-estacionamiento (Planta Baja, Sótano, Visitantes) sobre un croquis editable e interactivo.',
    steps: [
      {
        title: 'Seleccione el estacionamiento o cree uno nuevo',
        detail:
          'Use las pestañas superiores para alternar entre los distintos estacionamientos o sótanos de la sede, o pulse "+ Nuevo Estacionamiento".',
      },
      {
        title: 'Asigne o libere puestos en modo Operación',
        detail:
          'Haga clic en un puesto libre para asignar placa, vehículo (Tipo → Marca → Modelo) y conductor; o en un puesto ocupado para registrar su salida.',
      },
      {
        title: 'Diseñe el plano en modo Edición',
        detail:
          'Cambie a "Editar Croquis" para agregar puestos, vías, muros o etiquetas, mover elementos y guardar el plano.',
      },
    ],
    tips: [
      'Cada sede y cada sub-estacionamiento mantiene su propio croquis independiente.',
      'Puede buscar rápidamente una placa para ubicar en qué puesto está estacionado un vehículo.',
    ],
    faqs: [
      {
        q: '¿Puedo tener más de un estacionamiento por sede?',
        a: 'Sí. Puede crear múltiples zonas o sótanos (ej. Estacionamiento Principal, Sótano 1, Patio de Carga), cada uno con su mapa.',
      },
    ],
  },
  {
    id: 'novedades',
    route: '/novedades',
    title: 'Libro de Novedades y Puestos de Vigilancia',
    subtitle: 'Folios inmutables SHA-256, turnos y cobertura por puesto',
    category: 'Seguridad y Recursos',
    roles: ['Seguridad', 'Auditor Local', 'Admin Sede', 'Super Admin'],
    summary:
      'Digitaliza el libro físico de novedades con folios inmutables, verificación criptográfica, PDF oficial por asiento o turno y control de guardias distribuidos en múltiples puestos.',
    steps: [
      {
        title: 'Supervise los puestos en turno',
        detail:
          'El tablero superior muestra cada puesto de la sede (Garita 1, Recepción, Sótano, etc.), si está cubierto o sin asignar, el teléfono del vigilante y acceso rápido "+ Novedad".',
      },
      {
        title: 'Asiente novedades inmutables con texto enriquecido',
        detail:
          'Con un turno abierto, haga clic en "+ Asentar Novedad" (o "+ Novedad" desde un puesto). Puede dar formato profesional usando negritas, cursivas, listas con viñetas, numeración y citas en la descripción y acciones tomadas.',
      },
      {
        title: 'Control automático de inventario de carnets',
        detail:
          'Al abrir un turno se registra automáticamente el inventario inicial de carnets. Si ocurre un extravío o incidencia durante la jornada, se asienta en el libro; al sellar el turno se genera el balance final auditable con el detalle de incidencias.',
      },
      {
        title: 'Consulte detalles, PDF o Fe de Erratas',
        detail:
          'Los asientos no pueden borrarse ni editarse. Puede ver su sello SHA-256, descargar el PDF del asiento o registrar una Fe de Erratas que lo corrige.',
      },
      {
        title: 'Gestione Puestos y Cronograma',
        detail:
          'En la pestaña "Cronograma de Guardia" use "Puestos" para definir los puntos de vigilancia de la sede y "Asignar Guardia" para programar cada turno.',
      },
    ],
    tips: [
      'Use los filtros por puesto encima de la tabla para revisar únicamente las novedades de Sótano, Garita 1 o Recepción.',
      'Al cerrar un turno se sella todo el folio y se habilita el PDF consolidado con código QR verificable.',
    ],
    faqs: [
      {
        q: '¿Por qué no se puede editar ni eliminar una novedad?',
        a: 'Al igual que un libro físico de seguridad foliado, cada asiento queda sellado con hash SHA-256. Si hubo un error se asienta una Fe de Erratas.',
      },
    ],
  },
  {
    id: 'reportes',
    route: '/reportes',
    title: 'Reportes y Métricas',
    subtitle: 'Estadísticas operativas, afluencia y exportación',
    category: 'Reportes y Auditoría',
    roles: ['Admin Sede', 'Auditor Local', 'Auditor Global', 'Super Admin'],
    summary:
      'Consolida métricas en tiempo real a nivel Global (todas las sedes) o por Sede Actual, incluyendo flujo por hora, departamentos más concurridos, motivos de visita (incluidos Ex-Trabajadores y Jubilados) y comparativa por sede.',
    steps: [
      {
        title: 'Elija el alcance (Global o Sede Actual) y período',
        detail: 'Alterne entre vista Global (o filtre una sede específica) y Sede Actual, junto con los rangos HOY, SEMANA o MES.',
      },
      {
        title: 'Analice comparativas y exporte a CSV',
        detail: 'Revise el flujo horario (07h–17h), motivos de visita, la tabla paginada de Resumen Operativo por Sede y exporte los datos en CSV.',
      },
    ],
    tips: [
      'Los auditores globales pueden alternar entre sedes desde el selector superior para comparar métricas.',
    ],
    faqs: [],
  },
  {
    id: 'auditoria',
    route: '/auditoria',
    title: 'Auditoría e Incidentes',
    subtitle: 'Bitácora forense de acciones e incidentes de seguridad',
    category: 'Reportes y Auditoría',
    roles: ['Auditor Local', 'Auditor Global', 'Admin Sede', 'Super Admin'],
    summary:
      'Registra cada acción sensible del sistema (accesos, check-in/out, visualización de fotos, cambios de configuración) e incidentes reportados.',
    steps: [
      {
        title: 'Filtre eventos o incidentes',
        detail: 'Use los filtros por tipo de acción, usuario o fecha para auditar eventos específicos.',
      },
      {
        title: 'Verifique trazabilidad',
        detail: 'Consulte los detalles del evento incluyendo usuario responsable, fecha exacta y entidad afectada.',
      },
    ],
    tips: ['La bitácora de auditoría es de solo lectura para garantizar integridad probatoria.'],
    faqs: [],
  },
  {
    id: 'admin',
    route: '/usuarios',
    title: 'Administración, Sedes, Roles y Configuración',
    subtitle: 'Gestión de usuarios, permisos por sede y parámetros operativos',
    category: 'Administración',
    roles: ['Admin Sede', 'Super Admin'],
    summary:
      'Permite administrar la organización, crear sedes y sucursales, configurar parámetros operativos (horarios, tiempos máximos), gestionar usuarios y asignar permisos por rol.',
    steps: [
      {
        title: 'Organización y Sedes',
        detail: 'Defina los datos institucionales, sedes principales y anexos dependientes.',
      },
      {
        title: 'Usuarios y Roles por Sede',
        detail: 'Cree usuarios, asígneles rol por sede y ajuste permisos granulares según su función.',
      },
      {
        title: 'Configuración de Sede',
        detail: 'Ajuste parámetros como tiempo máximo de visita o requerimiento de fotografía.',
      },
    ],
    tips: [
      'Un mismo usuario puede tener roles distintos en diferentes sedes.',
    ],
    faqs: [],
  },
];

export function findHelpGuideByPath(pathname: string): ModuleHelpGuide {
  const clean = (pathname || '').toLowerCase();
  if (clean.startsWith('/organizacion') || clean.startsWith('/sedes') || clean.startsWith('/configuracion') || clean.startsWith('/roles') || clean.startsWith('/admin/roles') || clean.startsWith('/usuarios')) {
    return MODULE_HELP_GUIDES.find((g) => g.id === 'admin')!;
  }
  const exact = MODULE_HELP_GUIDES.find((g) => clean.startsWith(g.route));
  return exact || MODULE_HELP_GUIDES[0];
}
