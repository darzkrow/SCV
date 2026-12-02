"""
Comando idempotente para poblar toda la configuración institucional de HIDROVEN:
Organización, OrganizacionConfig, Branding (TemaOrganizacion / TemaSede),
Sedes (HV-ADM Administrativa, HV-OPE Operativa, HV-ANX Anexo),
ConfiguracionSede, Departamentos, AreasFuncionales, SedeUnidades, AreaSede,
Usuarios por rol con alcances, SeedNacional, Empresas, Vehículos, Carnets,
Autoridades VIP, Visitas (Citas/Activas/Multi-ocupante/Excedidas/Finalizadas),
Estacionamiento, AlertasWhatsApp, Incidentes, Libro de Novedades y Cronograma.
Uso: python manage.py seed_presentacion
"""
import uuid
from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.audit.models import Incidente
from apps.badges.models import Carnet
from apps.branding.models import TemaOrganizacion, TemaSede
from apps.novedades.models import CronogramaGuardia, EntradaNovedad
from apps.novedades.services.turno_service import TurnoService
from apps.parking.models import Estacionamiento, PuestoEstacionamiento, ZonaEstacionamiento
from apps.tenants.models import (
    AreaFuncional,
    AreaSede,
    ConfiguracionSede,
    Departamento,
    Organizacion,
    OrganizacionConfig,
    Sede,
    SedeUnidad,
    RolPermiso,
    UserThemeConfig,
    Usuario,
    UsuarioSede,
)
from apps.visitors.models import Empresa, MarcaVehiculo, ModeloVehiculo, SeedNacionalPadron, Vehiculo, Visita, Visitante


class Command(BaseCommand):
    help = 'Carga la configuración completa de HIDROVEN (Sede Administrativa, Operativa, Anexos y datos dummy).'

    def add_arguments(self, parser):
        parser.add_argument('--sede', type=str, default='', help='Código específico de sede adicional')

    def handle(self, *args, **options):
        with transaction.atomic():
            # 0. Cargar roles/permisos base si la BD fue recién migrada
            if RolPermiso.objects.count() == 0:
                call_command('loaddata', 'roles_permisos_default')

            # 1. Organización principal HIDROVEN y superadmin
            super_u = Usuario.objects.filter(username='superadmin').select_related('organizacion').first()
            if super_u and super_u.organizacion:
                org = super_u.organizacion
                org.nombre = 'HIDROVEN'
                org.activa = True
                org.save(update_fields=['nombre', 'activa'])
            else:
                org, _ = Organizacion.objects.get_or_create(
                    rif='J-12345678-9',
                    defaults={'nombre': 'HIDROVEN', 'activa': True},
                )
                if not super_u:
                    super_u = Usuario.objects.create(
                        username='superadmin',
                        email='superadmin@hidroven.gob.ve',
                        nombre_completo='Super Administrador HIDROVEN',
                        rol_global='super_admin',
                        organizacion=org,
                        is_staff=True,
                        is_superuser=True,
                        is_active=True,
                    )
                    super_u.set_password('SuperAdmin123!')
                    super_u.save()

            # 2. OrganizacionConfig & TemaOrganizacion
            OrganizacionConfig.objects.update_or_create(
                organizacion=org,
                defaults={
                    'nombre_corto': 'SCGV',
                    'nombre_completo': 'C.A. Hidrológica de Venezuela (HIDROVEN)',
                    'color_primario': '#1e3a8a',
                    'color_secundario': '#3b82f6',
                    'color_acento': '#06b6d4',
                    'dominio_personalizado': 'visitantes.hidroven.gob.ve',
                    'subdominio_default': 'hidroven',
                    'tipos_documento_validos': ['V', 'E', 'J', 'G', 'P'],
                    'prefijos_telefono_permitidos': ['+58'],
                    'retencion_fotos_dias': 180,
                    'retencion_visitas_dias': 365,
                    'retencion_auditoria_dias': 1825,
                    'retencion_novedades_dias': 1095,
                    'max_visitas_dia_por_sede': 500,
                    'max_carnets_por_sede': 200,
                    'tiempo_gracia_alerta_minutos': 15,
                    'actualizado_por': super_u,
                },
            )
            TemaOrganizacion.objects.update_or_create(
                organizacion=org,
                defaults={
                    'nombre_corto': 'HIDROVEN',
                    'nombre_completo': 'C.A. Hidrológica de Venezuela',
                    'nombre_sistema': 'SCGV',
                    'slogan': 'Control y Gestión de Visitantes Institucional',
                    'color_primary': '#1e3a8a',
                    'color_primary_dark': '#172554',
                    'color_primary_light': '#dbeafe',
                    'actualizado_por': super_u,
                },
            )

            # 3. Sedes Principales: Administrativa, Operativa y Anexo hijo
            sede_adm, _ = Sede.objects.update_or_create(
                organizacion=org,
                codigo='HV-ADM',
                defaults={
                    'nombre': 'Sede Administrativa Hidroven',
                    'tipo_sede': 'PRINCIPAL',
                    'prefijo_carnet': 'ADM',
                    'direccion': 'Av. Principal de Los Cortijos, Edificio Hidroven',
                    'ciudad': 'Caracas',
                    'estado': 'Distrito Capital',
                    'timezone': 'America/Caracas',
                    'activa': True,
                },
            )
            sede_ope, _ = Sede.objects.update_or_create(
                organizacion=org,
                codigo='HV-OPE',
                defaults={
                    'nombre': 'Sede Operativa Hidroven',
                    'tipo_sede': 'PRINCIPAL',
                    'prefijo_carnet': 'OPE',
                    'direccion': 'Complejo Hidráulico Nacional, Sector Operaciones',
                    'ciudad': 'Caracas',
                    'estado': 'Distrito Capital',
                    'timezone': 'America/Caracas',
                    'activa': True,
                },
            )
            Sede.objects.update_or_create(
                organizacion=org,
                codigo='HV-ANX',
                defaults={
                    'nombre': 'Anexo Tecnológico y Atención al Ciudadano',
                    'tipo_sede': 'SUCURSAL',
                    'sede_principal': sede_adm,
                    'prefijo_carnet': 'ANX',
                    'direccion': 'Torre Anexa Piso 1-4, Los Cortijos',
                    'ciudad': 'Caracas',
                    'estado': 'Distrito Capital',
                    'timezone': 'America/Caracas',
                    'activa': True,
                },
            )
            sede_val, _ = Sede.objects.update_or_create(
                organizacion=org,
                codigo='VAL-OPE',
                defaults={
                    'nombre': 'Sede Regional Carabobo',
                    'tipo_sede': 'PRINCIPAL',
                    'prefijo_carnet': 'VAL',
                    'direccion': 'Av. Bolívar Norte, Torre Hidrológica Valencia',
                    'ciudad': 'Valencia',
                    'estado': 'Carabobo',
                    'timezone': 'America/Caracas',
                    'activa': True,
                },
            )

            # 4. Áreas Funcionales transversales
            area_map = {}
            for cod, nom, nat in [
                ('PRES', 'Presidencia y Despacho', 'CENTRAL'),
                ('RRHH', 'Recursos Humanos', 'DESCONCENTRADA'),
                ('FIN', 'Administración y Finanzas', 'CENTRAL'),
                ('OTEC', 'Oficina de Tecnología', 'CENTRAL'),
                ('OPER', 'Gerencia de Operaciones Hídricas', 'DESCONCENTRADA'),
                ('MANT', 'Mantenimiento e Infraestructura', 'ADJUNTA'),
            ]:
                a, _ = AreaFuncional.objects.update_or_create(
                    organizacion=org,
                    codigo=cod,
                    defaults={'nombre': nom, 'naturaleza': nat, 'activa': True},
                )
                area_map[cod] = a

            # 5. Seed Nacional (12 personas) + Empresas (4) + Vehículos (3)
            padron_data = [
                ('V-19456789', 'V', 'María Fernanda', 'Gómez Pérez'),
                ('V-21333444', 'V', 'Luis Alejandro', 'Rodríguez Silva'),
                ('V-17890123', 'V', 'Andrea Carolina', 'Mendoza Rojas'),
                ('V-24555666', 'V', 'Pedro José', 'Castillo Navarro'),
                ('V-15222333', 'V', 'Carmen Elena', 'Vargas Morales'),
                ('V-26111222', 'V', 'Gabriel Eduardo', 'Salazar León'),
                ('V-18999000', 'V', 'Sofía Valentina', 'Hernández Díaz'),
                ('V-20444555', 'V', 'Ricardo Antonio', 'Peña Contreras'),
                ('V-16777888', 'V', 'Daniela Patricia', 'Torres Márquez'),
                ('V-22888999', 'V', 'Javier Enrique', 'Ortega Méndez'),
                ('V-14111222', 'V', 'Héctor Manuel', 'Brito Quintero'),
                ('V-25777888', 'V', 'Valeria Alejandra', 'Ramos Guzmán'),
            ]
            for ced, td, nom, ape in padron_data:
                SeedNacionalPadron.objects.update_or_create(
                    cedula=ced, defaults={'tipo_doc': td, 'nombres': nom, 'apellidos': ape}
                )

            empresas = []
            for nom, norm, rif in [
                ('Corporación Tecnológica Andina C.A.', 'CORPORACION TECNOLOGICA ANDINA CA', 'J-30123456-7'),
                ('Servicios Hídricos Nacionales S.A.', 'SERVICIOS HIDRICOS NACIONALES SA', 'J-40987654-1'),
                ('Ingeniería y Bombas del Centro C.A.', 'INGENIERIA Y BOMBAS DEL CENTRO CA', 'J-31555666-2'),
                ('Suministros Industriales Venezuela C.A.', 'SUMINISTROS INDUSTRIALES VENEZUELA CA', 'J-29888777-5'),
            ]:
                e, _ = Empresa.objects.get_or_create(
                    organizacion=org, nombre_normalizado=norm, defaults={'nombre': nom, 'rif': rif, 'activa': True}
                )
                empresas.append(e)

            for placa, marca, color, tipo, prop in [
                ('AB123CD', 'Toyota Hilux 4x4', 'Blanco', 'Camioneta', 'Flota Operativa Hidroven'),
                ('AC456XY', 'Ford Explorer', 'Gris', 'SUV', 'Contratista Servicios Hídricos'),
                ('AD789ZZ', 'Chevrolet NPR', 'Azul', 'Camión', 'Mantenimiento Plantas'),
            ]:
                Vehiculo.objects.get_or_create(
                    organizacion=org,
                    placa=placa,
                    defaults={'marca_modelo': marca, 'color': color, 'tipo': tipo, 'propietario': prop, 'activo': True},
                )

            # 6. Configurar y poblar cada sede principal (HV-ADM y HV-OPE)
            sedes_cfg = [
                (
                    sede_adm,
                    '#1e3a8a',
                    'Sede Administrativa Hidroven',
                    [
                        ('PRES', 'Presidencia', 'PRES', 'Presidencia - Despacho Central', 'Piso 6'),
                        ('RRHH', 'Recursos Humanos', 'RRHH', 'RRHH - Dirección Nacional', 'Piso 4'),
                        ('FIN', 'Administración y Finanzas', 'FIN', 'Administración - Taquilla Proveedores', 'Piso 2'),
                        ('OTEC', 'Oficina de Tecnología', 'OTEC', 'Tecnología - Centro de Datos', 'Piso 3'),
                    ],
                    [
                        ('GAR-ADM', 'Garita Principal Administrativa'),
                        ('LOB-ADM', 'Recepción / Lobby Ejecutivo'),
                        ('SOT-ADM', 'Sótano / Estacionamiento'),
                        ('GAR1-ADM', 'Garita 1 - Entrada Estacionamiento'),
                    ],
                ),
                (
                    sede_ope,
                    '#047857',
                    'Sede Operativa Hidroven',
                    [
                        ('OPER', 'Gerencia de Operaciones Hídricas', 'OPER', 'Operaciones - Sala de Control', 'PB'),
                        ('MANT', 'Mantenimiento e Infraestructura', 'MANT', 'Mantenimiento - Taller Central', 'Nave A'),
                        ('RRHH', 'Recursos Humanos Operativo', 'RRHH', 'RRHH - Oficina Desconcentrada Operativa', 'Piso 1'),
                        ('OTEC', 'Telemetría y SCADA', 'OTEC', 'Tecnología - Unidad SCADA', 'Piso 2'),
                    ],
                    [
                        ('GAR-OPE', 'Garita Operativa Portón 1'),
                        ('REC-OPE', 'Recepción Operativa'),
                        ('PAT-OPE', 'Patio de Maniobras'),
                        ('EST-OPE', 'Garita Entrada Estacionamiento'),
                    ],
                ),
            ]

            for sede, color_sede, display_sede, dep_list, area_sede_list in sedes_cfg:
                TemaSede.objects.update_or_create(
                    sede=sede,
                    defaults={'nombre_sede_display': display_sede, 'color_primary': color_sede, 'actualizado_por': super_u},
                )
                for cfg_k, cfg_v, cfg_desc in [
                    ('HORARIO_APERTURA', '07:00', 'Hora de apertura operativa de garita'),
                    ('HORARIO_CIERRE', '18:00', 'Hora de cierre operativo regular'),
                    ('ALERTA_ESTADIA_ACTIVA', 'true', 'Activa o apaga las alertas de estadía excedida'),
                    ('TIEMPO_MAX_VISITA_MIN', '120', 'Tiempo máximo estándar de estadía en minutos'),
                    ('REQUIERE_FOTO_CHECKIN', 'false', 'Exigir foto biométrica obligatoria'),
                ]:
                    ConfiguracionSede.objects.update_or_create(
                        sede=sede, clave=cfg_k, defaults={'valor': cfg_v, 'descripcion': cfg_desc}
                    )
                sede_areas_map = {}
                for a_cod, a_nom in area_sede_list:
                    a_obj, _ = AreaSede.objects.get_or_create(
                        sede=sede, codigo=a_cod, defaults={'nombre': a_nom, 'activo': True}
                    )
                    sede_areas_map[a_cod] = a_obj

                deptos = []
                unidades = []
                for cod, nom, area_cod, nom_local, piso in dep_list:
                    d, _ = Departamento.objects.get_or_create(sede=sede, codigo=cod, defaults={'nombre': nom, 'activo': True})
                    deptos.append(d)
                    u, _ = SedeUnidad.objects.get_or_create(
                        sede=sede,
                        area=area_map[area_cod],
                        defaults={'nombre_local': nom_local, 'piso_ubicacion': piso, 'activa': True},
                    )
                    unidades.append(u)

                # Usuarios por sede
                pref = 'adm' if sede.codigo == 'HV-ADM' else 'ope'
                users_local = {}
                for uname, full_nom, rol_s, alc, preset in [
                    (f'admin_{pref}', f'Administrador {sede.codigo}', 'admin_sede', 'SEDE', 'emerald'),
                    (f'recep_{pref}', f'Recepción {sede.codigo}', 'recepcion', 'SEDE', 'corporate-blue'),
                    (f'seg_{pref}', f'Seguridad {sede.codigo}', 'seguridad', 'SEDE', 'warm-amber'),
                    (f'anfitrion_{pref}', f'Anfitrión {sede.codigo}', 'anfitrion', 'OFICINA_LOCAL', 'tech-violet'),
                ]:
                    usr, created = Usuario.objects.get_or_create(
                        username=uname,
                        defaults={
                            'email': f'{uname}@hidroven.gob.ve',
                            'nombre_completo': full_nom,
                            'rol_global': 'por_sede',
                            'organizacion': org,
                            'departamento': deptos[0],
                            'is_active': True,
                        },
                    )
                    if created:
                        usr.set_password('DemoPass123!')
                        usr.save()
                    UsuarioSede.objects.get_or_create(
                        usuario=usr,
                        sede=sede,
                        defaults={
                            'rol': rol_s,
                            'tipo_alcance': alc,
                            'sede_unidad': unidades[0] if alc == 'OFICINA_LOCAL' else None,
                        },
                    )
                    UserThemeConfig.objects.get_or_create(
                        usuario=usr,
                        defaults={'preset_id': preset, 'mode': 'light', 'border_radius': 'md', 'density': 'spacious'},
                    )
                    users_local[rol_s] = usr

                recep_u = users_local['recepcion']
                seg_u = users_local['seguridad']

                # Carnets por sede
                carnets_disp = []
                for i in range(1, 16):
                    c, _ = Carnet.objects.get_or_create(
                        sede=sede,
                        numero=f'{sede.prefijo_carnet}-{i:03d}',
                        defaults={'estado': 'DISPONIBLE', 'activo': True},
                    )
                    if c.estado == 'DISPONIBLE':
                        carnets_disp.append(c)

                vip_carnets = []
                for i in range(1, 4):
                    vc, _ = Carnet.objects.get_or_create(
                        sede=sede,
                        numero=f'{sede.prefijo_carnet}-VIP-{i:02d}',
                        defaults={'estado': 'VIP_PERMANENTE', 'activo': True},
                    )
                    vip_carnets.append(vc)

                # VIPs (solo asignar carnet permanente de sede_adm por defecto si es HV-ADM)
                vip_list = [
                    ('V-10111222', 'Dr. Rafael Ernesto Torres', 'MINISTRO', vip_carnets[0]),
                    ('V-11222333', 'Ing. Beatriz Elena Suárez', 'PRESIDENTA HIDROVEN', vip_carnets[1]),
                    ('V-12333444', 'Ing. Oswaldo José Blanco', 'VICEPRESIDENTE OPERACIONES', vip_carnets[2]),
                ]
                vip_objs = []
                for dni, nom, cargo, vc in vip_list:
                    v, _ = Visitante.objects.get_or_create(
                        organizacion=org,
                        dni=dni,
                        defaults={
                            'tipo_documento': 'V',
                            'nombre_completo': nom.upper(),
                            'telefono_e164': '+584140001122',
                            'consentimiento_datos': True,
                            'es_vip': True,
                            'cargo_institucional': cargo,
                            'carnet_permanente': vc,
                        },
                    )
                    vip_objs.append(v)

                now = timezone.now()
                hoy = timezone.localdate()

                # 1 VIP dentro en sede_adm
                if sede.codigo == 'HV-ADM' and not Visita.objects.filter(sede=sede, visitante=vip_objs[1], estado='EN_INSTALACIONES').exists():
                    Visita.objects.create(
                        sede=sede,
                        visitante=vip_objs[1],
                        departamento=deptos[0],
                        sede_unidad=unidades[0],
                        anfitrion_nombre='DESPACHO / PRESIDENTA HIDROVEN',
                        origen='VIP_DIRECTO',
                        motivo_categoria='PERSONAL',
                        fecha_cita=hoy,
                        hora_entrada=now - timedelta(minutes=40),
                        estado='EN_INSTALACIONES',
                        tipo_ingreso='PEATONAL',
                        carnet=vip_carnets[1],
                        hora_asignacion_carnet=now - timedelta(minutes=40),
                        observaciones_recepcion='ACCESO DIRECTO AUTORIDAD VIP (PRESIDENTA HIDROVEN)',
                        creado_por=recep_u,
                    )

                # Visitas regulares en esta sede
                reg_rows = [
                    ('V-19456789', 'MARÍA FERNANDA GÓMEZ PÉREZ', 'PRE_REGISTRADO', 'PEATONAL', '', 0),
                    ('V-21333444', 'LUIS ALEJANDRO RODRÍGUEZ SILVA', 'PRE_REGISTRADO', 'VEHICULAR', 'AC456XY', 1),
                    ('V-17890123', 'ANDREA CAROLINA MENDOZA ROJAS', 'EN_INSTALACIONES', 'PEATONAL', '', 2),
                    ('V-24555666', 'PEDRO JOSÉ CASTILLO NAVARRO', 'EN_INSTALACIONES', 'VEHICULAR', 'AB123CD', 3),
                    ('V-15222333', 'CARMEN ELENA VARGAS MORALES', 'EN_INSTALACIONES', 'VEHICULAR', 'AB123CD', 3),
                    ('V-26111222', 'GABRIEL EDUARDO SALAZAR LEÓN', 'FINALIZADA', 'PEATONAL', '', 0),
                ]
                grupo_veh = uuid.uuid4()
                visita_excedida = None
                for idx, (dni, nom, est, t_ing, placa, dep_idx) in enumerate(reg_rows):
                    vis_obj, _ = Visitante.objects.get_or_create(
                        organizacion=org,
                        dni=dni,
                        defaults={
                            'tipo_documento': 'V',
                            'nombre_completo': nom,
                            'telefono_e164': f'+58414100000{idx}',
                            'consentimiento_datos': True,
                        },
                    )
                    if est == 'EN_INSTALACIONES' and Visita.objects.filter(sede=sede, visitante=vis_obj, estado='EN_INSTALACIONES').exists():
                        continue
                    if est == 'PRE_REGISTRADO' and Visita.objects.filter(sede=sede, visitante=vis_obj, estado='PRE_REGISTRADO', fecha_cita=hoy).exists():
                        continue

                    carnet_use = None
                    if est == 'EN_INSTALACIONES' and carnets_disp:
                        carnet_use = carnets_disp.pop(0)
                        carnet_use.estado = 'ASIGNADO'
                        carnet_use.save(update_fields=['estado'])

                    h_ent = None
                    if est == 'EN_INSTALACIONES':
                        h_ent = now - timedelta(hours=2, minutes=35) if idx == 2 else now - timedelta(minutes=20)
                    elif est == 'FINALIZADA':
                        h_ent = now - timedelta(hours=4)

                    vis_created = Visita.objects.create(
                        sede=sede,
                        visitante=vis_obj,
                        departamento=deptos[dep_idx % len(deptos)],
                        sede_unidad=unidades[dep_idx % len(unidades)],
                        anfitrion_nombre='Ing. Roberto Méndez',
                        motivo_categoria='EMPRESA' if idx % 2 == 0 else 'PERSONAL',
                        empresa=empresas[idx % len(empresas)],
                        empresa_procedencia=empresas[idx % len(empresas)].nombre,
                        origen='PREREGISTRO',
                        fecha_cita=hoy,
                        hora_cita_estimada=(now + timedelta(hours=1)).time(),
                        hora_entrada=h_ent,
                        hora_salida=(now - timedelta(hours=2)) if est == 'FINALIZADA' else None,
                        estado=est,
                        tipo_ingreso=t_ing,
                        placa_vehiculo=placa,
                        rol_vehiculo='CONDUCTOR' if idx == 3 else ('ACOMPANANTE' if idx == 4 else 'N/A'),
                        grupo_vehiculo_id=grupo_veh if placa == 'AB123CD' else None,
                        equipos_declarados=['Laptop Dell Latitude'] if idx == 2 else [],
                        carnet=carnet_use,
                        hora_asignacion_carnet=h_ent if carnet_use else None,
                        creado_por=recep_u,
                    )
                    if idx == 2:
                        visita_excedida = vis_created

                # Incidente de ejemplo
                if visita_excedida:
                    Incidente.objects.get_or_create(
                        sede=sede,
                        visita=visita_excedida,
                        defaults={
                            'descripcion': 'Visitante superó tiempo máximo de estadía de 120 minutos; anfitrión notificado.',
                            'severidad': 'LEVE',
                            'reportado_por': seg_u,
                        },
                    )

                # Estacionamiento
                zona, _ = ZonaEstacionamiento.objects.get_or_create(
                    sede=sede, nombre=f'Estacionamiento {sede.codigo}', defaults={'descripcion': 'Visitantes y Flota'}
                )
                for p_num in range(1, 9):
                    PuestoEstacionamiento.objects.get_or_create(
                        zona=zona,
                        numero=f'E-{p_num:02d}',
                        defaults={'nivel': 'PB', 'estado_actual': 'OCUPADO' if p_num == 1 else 'LIBRE'},
                    )
                if not Estacionamiento.objects.filter(sede=sede, estado='ACTIVO').exists():
                    veh_vis = Visita.objects.filter(sede=sede, estado='EN_INSTALACIONES', placa_vehiculo='AB123CD').first()
                    if veh_vis:
                        Estacionamiento.objects.create(
                            sede=sede,
                            visita=veh_vis,
                            placa='AB123CD',
                            marca_modelo='Toyota Hilux 4x4',
                            color='Blanco',
                            zona=zona.nombre,
                            nivel='PB',
                            plaza_numero='E-01',
                            estado='ACTIVO',
                        )

                # Novedades & Cronograma
                turno = TurnoService.get_turno_activo(str(sede.id))
                if not turno:
                    turno = TurnoService.abrir_turno(
                        sede_id=str(sede.id),
                        guardia_id=str(seg_u.id),
                        observaciones=f'Apertura de turno operativo en {sede.nombre}.',
                    )
                if turno.entradas.count() == 0:
                    for i, (t_nov, sev, desc) in enumerate([
                        ('ronda', 'info', f'Ronda de verificación en {sede.nombre} completada sin novedad.'),
                        ('incidente', 'leve', 'Revisión de equipo portátil declarado en garita.'),
                        ('entrega_relevo', 'info', 'Inventario de carnets físicos completo y verificado.'),
                    ], start=1):
                        ent = EntradaNovedad.objects.create(
                            sede=sede,
                            turno=turno,
                            numero_entrada=i,
                            tipo=t_nov,
                            severidad=sev,
                            guardia=seg_u,
                            descripcion=desc,
                            acciones_tomadas='Registrado en libro digital.',
                        )
                        ent.entry_hash = ent.compute_hash()
                        ent.is_locked = True
                        ent.save(update_fields=['entry_hash', 'is_locked'])

                puesto_0 = area_sede_list[0]
                puesto_1 = area_sede_list[1] if len(area_sede_list) > 1 else puesto_0
                puesto_2 = area_sede_list[2] if len(area_sede_list) > 2 else puesto_0
                puesto_3 = area_sede_list[3] if len(area_sede_list) > 3 else puesto_0

                for tr, g_usr, g_nom, g_dni, g_tel, p_tuple in [
                    ('manana', seg_u, seg_u.nombre_completo, 'V-18000002', '+584141234567', puesto_0),
                    ('manana', None, 'César Ramírez', 'V-17234561', '+584142223344', puesto_2),
                    ('manana', None, 'Carlos Mendoza', 'V-19345672', '+584123334455', puesto_1),
                    ('manana', None, 'Juan Pérez', 'V-20456783', '+584164445566', puesto_3),
                    ('tarde', None, 'Sargento Luis Márquez', 'V-16543210', '+584129876543', puesto_0),
                    ('tarde', None, 'César Ramírez', 'V-17234561', '+584142223344', puesto_2),
                    ('tarde', None, 'Carlos Mendoza', 'V-19345672', '+584123334455', puesto_1),
                    ('noche', None, 'Oficial José Gregorio Rivas', 'V-19222333', '+584165554433', puesto_0),
                ]:
                    p_area = sede_areas_map.get(p_tuple[0])
                    CronogramaGuardia.objects.update_or_create(
                        sede=sede,
                        fecha=hoy,
                        turno=tr,
                        guardia_nombre=g_nom,
                        defaults={
                            'guardia_usuario': g_usr,
                            'guardia_dni': g_dni,
                            'guardia_telefono': g_tel,
                            'puesto_area': p_area,
                            'puesto': p_tuple[1],
                            'observaciones': f'Cobertura en {p_tuple[1]}.',
                            'activo': True,
                            'creado_por': seg_u,
                        },
                    )

        # Unidades en Sede Regional Carabobo + Director Nacional RRHH (alcance AREA_FUNCIONAL)
        for a_cod, nom_local, piso in [
            ('RRHH', 'RRHH - Oficina Desconcentrada Valencia', 'Piso 2'),
            ('OPER', 'Operaciones - Hidrológica del Centro', 'PB'),
        ]:
            SedeUnidad.objects.get_or_create(
                sede=sede_val,
                area=area_map[a_cod],
                defaults={'nombre_local': nom_local, 'piso_ubicacion': piso, 'activa': True},
            )
        Departamento.objects.get_or_create(
            sede=sede_val, codigo='RRHH', defaults={'nombre': 'RRHH - Oficina Desconcentrada Valencia', 'activo': True}
        )
        for num_c in range(1, 11):
            Carnet.objects.get_or_create(
                sede=sede_val, numero=f'VAL-{num_c:03d}', defaults={'estado': 'DISPONIBLE', 'activo': True}
            )
        dir_rrhh, dir_created = Usuario.objects.get_or_create(
            username='dir_rrhh',
            defaults={
                'email': 'dir_rrhh@hidroven.gob.ve',
                'nombre_completo': 'Directora Nacional de RRHH',
                'rol_global': 'por_sede',
                'organizacion': org,
                'is_active': True,
            },
        )
        if dir_created:
            dir_rrhh.set_password('Hidroven2026!')
            dir_rrhh.save()
        UsuarioSede.objects.update_or_create(
            usuario=dir_rrhh,
            sede=sede_adm,
            defaults={
                'rol': 'admin_sede',
                'tipo_alcance': 'AREA_FUNCIONAL',
                'area': area_map['RRHH'],
            },
        )

        # Usuarios estándar de acceso rápido / demostración por rol (para LoginPage)
        demo_users = [
            ('admin_cen', 'Admin123!', 'Administrador Sede Central', 'por_sede', 'admin_sede', sede_adm),
            ('recepcion_cen', 'Recepcion123!', 'Operador de Recepción', 'por_sede', 'recepcion', sede_adm),
            ('seguridad_cen', 'Seguridad123!', 'Oficial de Seguridad', 'por_sede', 'seguridad', sede_adm),
            ('auditor_cen', 'Auditor123!', 'Auditor Local de Sede', 'por_sede', 'auditor_local', sede_adm),
            ('anfitrion_cen', 'Anfitrion123!', 'Anfitrión de Gerencia', 'por_sede', 'anfitrion', sede_adm),
            ('auditor_global', 'AuditorGlobal123!', 'Auditor Global Corporativo', 'auditor_global', None, None),
        ]
        for uname, upass, unom, rglobal, rsede, target_sede in demo_users:
            u_obj, _ = Usuario.objects.update_or_create(
                username=uname,
                defaults={
                    'email': f'{uname}@hidroven.gob.ve',
                    'nombre_completo': unom,
                    'rol_global': rglobal,
                    'organizacion': org,
                    'is_active': True,
                },
            )
            u_obj.set_password(upass)
            u_obj.save(update_fields=['password'])
            if target_sede and rsede:
                UsuarioSede.objects.update_or_create(
                    usuario=u_obj,
                    sede=target_sede,
                    defaults={'rol': rsede, 'tipo_alcance': 'SEDE'},
                )

        # Catálogo estructurado de vehículos (Tipo -> Marca -> Modelo)
        catalogo_vehiculos = {
            'AUTOMOVIL': {
                'Toyota': ['Corolla', 'Yaris', 'Starlet', 'Camry'],
                'Chevrolet': ['Aveo', 'Optra', 'Spark', 'Cruze', 'Corsa'],
                'Ford': ['Fiesta', 'Focus', 'Fusion', 'Laser'],
                'Hyundai': ['Accent', 'Elantra', 'Getz', 'Sonata'],
                'Kia': ['Rio', 'Cerato', 'Picanto', 'Optima'],
                'Chery': ['Arauca', 'Orinoco', 'QQ', 'Arrizo 5'],
                'Mitsubishi': ['Lancer', 'Signo', 'Mirage'],
                'Renault': ['Logan', 'Symbol', 'Megane', 'Clio'],
                'Fiat': ['Palio', 'Siena', 'Uno', 'Cronos'],
                'Volkswagen': ['Gol', 'Fox', 'Jetta', 'Polo'],
            },
            'CAMIONETA': {
                'Toyota': ['Hilux', 'Hilux Kavak', 'Tacoma', 'Tundra'],
                'Chevrolet': ['Silverado', 'Luv D-Max', 'Colorado', 'Cheyenne'],
                'Ford': ['F-150', 'Ranger', 'Super Duty F-250', 'F-350'],
                'Mitsubishi': ['L200', 'Sportero'],
                'Nissan': ['Frontier', 'Navara', 'NP300'],
                'JAC': ['T6', 'T8', 'Frison'],
                'Dongfeng': ['Rich 6', 'ZNA'],
            },
            'SUV': {
                'Toyota': ['Fortuner', '4Runner', 'Land Cruiser', 'Prado', 'Autana', 'Rav4', 'Terios'],
                'Ford': ['Explorer', 'EcoSport', 'Escape', 'Expedition'],
                'Chevrolet': ['Tahoe', 'TrailBlazer', 'Captiva', 'Grand Vitara'],
                'Jeep': ['Grand Cherokee', 'Cherokee', 'Wrangler', 'Compass'],
                'Hyundai': ['Tucson', 'Santa Fe', 'Creta'],
                'Kia': ['Sportage', 'Sorento'],
                'Chery': ['Tiggo 2', 'Tiggo 4', 'Tiggo 7', 'Tiggo 8', 'Grand Tiger'],
                'Mitsubishi': ['Montero', 'Montero Sport', 'Outlander'],
            },
            'MOTO': {
                'Bera': ['SBR 150', 'BR-200', 'Socialista 150', 'Corvette', 'Meru', 'DT-200', 'Kavak'],
                'Empire Keeway': ['Horse 150', 'Horse II', 'TX 200', 'Owen 150', 'Superlight 200', 'RKV 200', 'Arsenal 150', 'Outlook 150'],
                'Suzuki': ['GN 125', 'EN 125', 'DR 650', 'AX 100', 'V-Strom'],
                'Yamaha': ['FZ 150', 'XTZ 125', 'XTZ 250', 'YBR 125', 'DT 175', 'MT-03'],
                'Honda': ['XR 150L', 'CB 190R', 'CGL 125', 'Tornado 250', 'Navi'],
                'Toro': ['Rex 150', 'Jaguar 150', 'Leon 200'],
                'MD': ['Águila 150', 'Lechuza 200', 'Trepador'],
                'Haojue': ['KA 150', 'NK 150', 'HJ 125'],
                'Kawasaki': ['KLR 650', 'KLX 150', 'Ninja 400'],
            },
            'CARGA': {
                'Ford': ['Cargo 815', 'Cargo 1721', 'F-350 Plataforma', 'Tritón'],
                'Chevrolet': ['NPR', 'NKR', 'NHR', 'Kodiak'],
                'Iveco': ['Daily', 'Eurocargo', 'Stralis'],
                'Mitsubishi': ['Canter FE', 'Fuso'],
                'JAC': ['HFC 1040', 'Gallop'],
                'Mack': ['Granite', 'Vision'],
            },
        }
        for tipo_v, marcas_dict in catalogo_vehiculos.items():
            for marca_nom, modelos_list in marcas_dict.items():
                marca_obj, _ = MarcaVehiculo.objects.get_or_create(
                    tipo_vehiculo=tipo_v,
                    nombre=marca_nom,
                    defaults={'activa': True},
                )
                for mod_nom in modelos_list:
                    ModeloVehiculo.objects.get_or_create(
                        marca=marca_obj,
                        nombre=mod_nom,
                        defaults={'activo': True},
                    )

        self.stdout.write(self.style.SUCCESS(
            f"Configuración total HIDROVEN cargada: "
            f"Org={org.nombre}, Sedes=[HV-ADM, HV-OPE, HV-ANX, VAL-OPE], "
            f"Areas={AreaFuncional.objects.filter(organizacion=org).count()}, "
            f"SeedNacional={SeedNacionalPadron.objects.count()}, "
            f"VIPs={Visitante.objects.filter(organizacion=org, es_vip=True).count()}, "
            f"VisitasActivas(ADM+OPE)={Visita.objects.filter(sede__in=[sede_adm, sede_ope], estado='EN_INSTALACIONES').count()}"
        ))
