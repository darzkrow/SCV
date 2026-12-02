"""
Management command idempotente para precargar las primeras 24 sedes
(una por cada estado de Venezuela) con su prefijo oficial para carnets.

Uso:
    python manage.py seed_sedes_venezuela
    python manage.py seed_sedes_venezuela --with-carnets 10
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.tenants.models import Organizacion, Sede, ConfiguracionSede
from apps.badges.models import Carnet


ESTADOS_VENEZUELA = [
    {"estado": "Distrito Capital", "prefijo": "DC", "ciudad": "Caracas"},
    {"estado": "Amazonas", "prefijo": "AM", "ciudad": "Puerto Ayacucho"},
    {"estado": "Anzoátegui", "prefijo": "AN", "ciudad": "Barcelona"},
    {"estado": "Apure", "prefijo": "AP", "ciudad": "San Fernando de Apure"},
    {"estado": "Aragua", "prefijo": "AR", "ciudad": "Maracay"},
    {"estado": "Barinas", "prefijo": "BA", "ciudad": "Barinas"},
    {"estado": "Bolívar", "prefijo": "BO", "ciudad": "Ciudad Bolívar"},
    {"estado": "Carabobo", "prefijo": "CA", "ciudad": "Valencia"},
    {"estado": "Cojedes", "prefijo": "CO", "ciudad": "San Carlos"},
    {"estado": "Delta Amacuro", "prefijo": "DA", "ciudad": "Tucupita"},
    {"estado": "Falcón", "prefijo": "FA", "ciudad": "Coro"},
    {"estado": "Guárico", "prefijo": "GU", "ciudad": "San Juan de los Morros"},
    {"estado": "La Guaira", "prefijo": "LG", "ciudad": "La Guaira"},
    {"estado": "Lara", "prefijo": "LA", "ciudad": "Barquisimeto"},
    {"estado": "Mérida", "prefijo": "ME", "ciudad": "Mérida"},
    {"estado": "Miranda", "prefijo": "MI", "ciudad": "Los Teques"},
    {"estado": "Monagas", "prefijo": "MO", "ciudad": "Maturín"},
    {"estado": "Nueva Esparta", "prefijo": "NE", "ciudad": "La Asunción"},
    {"estado": "Portuguesa", "prefijo": "PO", "ciudad": "Guanare"},
    {"estado": "Sucre", "prefijo": "SU", "ciudad": "Cumaná"},
    {"estado": "Táchira", "prefijo": "TA", "ciudad": "San Cristóbal"},
    {"estado": "Trujillo", "prefijo": "TR", "ciudad": "Trujillo"},
    {"estado": "Yaracuy", "prefijo": "YA", "ciudad": "San Felipe"},
    {"estado": "Zulia", "prefijo": "ZU", "ciudad": "Maracaibo"},
]


class Command(BaseCommand):
    help = "Precarga las primeras 24 sedes (1 por estado) con sus prefijos de carnet."

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-carnets",
            type=int,
            default=0,
            help="Cantidad de carnets iniciales a crear por sede (ej: 10 -> DC-001..DC-010).",
        )

    def handle(self, *args, **options):
        carnets_por_sede = max(0, options["with_carnets"])

        with transaction.atomic():
            org = Organizacion.objects.filter(activa=True).first()
            if not org:
                org = Organizacion.objects.create(
                    nombre="Presidencia Hidroven",
                    rif="J-12345678-9",
                    activa=True,
                )
                self.stdout.write(self.style.SUCCESS(f"Organización creada: {org}"))

            creadas = 0
            actualizadas = 0
            carnets_creados = 0

            for item in ESTADOS_VENEZUELA:
                prefijo = item["prefijo"]
                estado = item["estado"]
                ciudad = item["ciudad"]
                codigo_sede = f"{prefijo}-01"

                sede, created = Sede.objects.get_or_create(
                    organizacion=org,
                    codigo=codigo_sede,
                    defaults={
                        "nombre": f"Sede {estado}",
                        "tipo_sede": "PRINCIPAL",
                        "sede_principal": None,
                        "prefijo_carnet": prefijo,
                        "direccion": f"Sede Principal, {ciudad}, {estado}",
                        "ciudad": ciudad,
                        "estado": estado,
                        "timezone": "America/Caracas",
                        "activa": True,
                    },
                )
                if created:
                    creadas += 1
                else:
                    if not sede.prefijo_carnet:
                        sede.prefijo_carnet = prefijo
                        sede.tipo_sede = sede.tipo_sede or "PRINCIPAL"
                        sede.save(update_fields=["prefijo_carnet", "tipo_sede"])
                    actualizadas += 1

                ConfiguracionSede.objects.update_or_create(
                    sede=sede,
                    clave="PREFIJO_CARNET",
                    defaults={
                        "valor": {"prefijo": prefijo, "estado": estado},
                        "descripcion": f"Prefijo oficial de carnets para {estado}",
                    },
                )

                if carnets_por_sede > 0:
                    for i in range(1, carnets_por_sede + 1):
                        numero = f"{prefijo}-{i:03d}"
                        _, c_created = Carnet.objects.get_or_create(
                            sede=sede,
                            numero=numero,
                            defaults={"estado": "DISPONIBLE", "activo": True},
                        )
                        if c_created:
                            carnets_creados += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed completado: {creadas} sedes creadas, {actualizadas} ya existentes, "
                f"{carnets_creados} carnets creados."
            )
        )
