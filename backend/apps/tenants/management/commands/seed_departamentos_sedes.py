"""
Management command para precargar el organigrama estándar de departamentos por cada Sede/Sucursal.
Ejemplo:
  - Sede DC-01 (Distrito Capital): DC-RRHH -> Talento Humano / Recursos Humanos (Distrito Capital)
  - Sede AM-01 (Amazonas):         AM-RRHH -> Talento Humano / Recursos Humanos (Amazonas)
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.tenants.models import Sede, Departamento


ORGANIGRAMA_BASE = [
    ('PRES', 'Presidencia / Dirección General'),
    ('GG', 'Gerencia General'),
    ('RRHH', 'Talento Humano / Recursos Humanos'),
    ('ADM', 'Administración y Finanzas'),
    ('TI', 'Tecnología e Informática'),
    ('SEG', 'Seguridad Física y Resguardo'),
    ('OPE', 'Operaciones y Mantenimiento'),
    ('JUR', 'Consultoría Jurídica'),
    ('MED', 'Servicio Médico / Salud Ocupacional'),
    ('ATC', 'Atención al Ciudadano'),
]


def derivar_prefijo_sede(sede: Sede) -> str:
    """Obtiene el prefijo corto de la sede (ej. DC-01 -> DC, AM-01 -> AM, HV-CEN -> HVCEN)."""
    codigo = (sede.codigo or '').strip().upper()
    if '-' in codigo:
        partes = codigo.split('-', 1)
        if partes[1] == '01':
            return partes[0]
        return codigo.replace('-', '')
    return codigo[:8] or 'SEDE'


class Command(BaseCommand):
    help = 'Precarga el organigrama completo de departamentos con prefijo propio para cada Sede/Sucursal.'

    def handle(self, *args, **options):
        sedes = Sede.objects.filter(activa=True).order_by('codigo')
        creados = 0
        existentes = 0

        with transaction.atomic():
            for sede in sedes:
                prefijo = derivar_prefijo_sede(sede)
                ubicacion = sede.estado or sede.ciudad or sede.nombre
                for sufijo, nombre_base in ORGANIGRAMA_BASE:
                    dep_codigo = f"{prefijo}-{sufijo}"[:20]
                    dep_nombre = f"{nombre_base} ({ubicacion})"[:100]
                    _, created = Departamento.objects.get_or_create(
                        sede=sede,
                        codigo=dep_codigo,
                        defaults={'nombre': dep_nombre, 'activo': True},
                    )
                    if created:
                        creados += 1
                    else:
                        existentes += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Organigrama precargado en {sedes.count()} sedes: {creados} departamentos creados, {existentes} ya existentes."
            )
        )
