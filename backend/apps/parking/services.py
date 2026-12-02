"""
Servicios de dominio para Estacionamiento con anclaje geográfico obligatorio a Sede/Sucursal.
"""
import re
from django.db import transaction

from .models import ZonaEstacionamiento, PuestoEstacionamiento, Estacionamiento, CroquisEstacionamiento


def zona_desde_codigo(codigo: str, zona_declarada: str | None = None) -> str:
    """Deriva el nombre de zona: usa la zona declarada en el croquis o el prefijo del código (A-01 -> 'ZONA A')."""
    if zona_declarada and str(zona_declarada).strip():
        return str(zona_declarada).strip().upper()[:50]
    prefijo = re.split(r'[-_ ]', (codigo or '').strip().upper())[0] or 'GENERAL'
    return f"ZONA {prefijo}"[:50]


def sincronizar_puestos_croquis(sede, documento: dict, croquis_id=None) -> dict:
    """
    Sincroniza los puestos del croquis con ZonaEstacionamiento/PuestoEstacionamiento de la sede.
    - Crea zonas y puestos nuevos.
    - Elimina puestos que ya no existen en el croquis (si no tienen reservas históricas).
    - Rechaza códigos duplicados dentro de la misma sede.
    """
    puestos = documento.get('puestos') or []
    codigos_vistos = set()
    duplicados = set()
    for p in puestos:
        code = str(p.get('code') or '').strip().upper()
        if not code:
            continue
        if code in codigos_vistos:
            duplicados.add(code)
        codigos_vistos.add(code)

    if duplicados:
        raise ValueError(
            f"Códigos de puesto duplicados en el croquis de la sede {sede.codigo}: {', '.join(sorted(duplicados))}."
        )

    creados = 0
    conservados = 0
    with transaction.atomic():
        for p in puestos:
            code = str(p.get('code') or '').strip().upper()
            if not code:
                continue
            zona_nombre = zona_desde_codigo(code, p.get('zona'))
            zona, _ = ZonaEstacionamiento.objects.get_or_create(sede=sede, nombre=zona_nombre)

            existente = PuestoEstacionamiento.objects.filter(zona__sede=sede, numero=code).first()
            if existente:
                if existente.zona_id != zona.id:
                    existente.zona = zona
                    existente.save(update_fields=['zona'])
                conservados += 1
            else:
                PuestoEstacionamiento.objects.create(zona=zona, numero=code)
                creados += 1

        # Conservar puestos que pertenecen a otros sub-estacionamientos activos de la misma sede
        todos_los_codigos_sede = set(codigos_vistos)
        otros_qs = CroquisEstacionamiento.objects.filter(sede=sede, activo=True)
        if croquis_id is not None:
            otros_qs = otros_qs.exclude(id=croquis_id)
        for otro in otros_qs:
            for op in (otro.documento or {}).get('puestos') or []:
                oc = str(op.get('code') or '').strip().upper()
                if oc:
                    todos_los_codigos_sede.add(oc)

        eliminados = 0
        omitidos = []
        for obsoleto in PuestoEstacionamiento.objects.filter(zona__sede=sede).exclude(numero__in=todos_los_codigos_sede):
            if obsoleto.reservas.exists():
                omitidos.append(obsoleto.numero)
                continue
            obsoleto.delete()
            eliminados += 1

        # Limpiar zonas vacías de la sede
        ZonaEstacionamiento.objects.filter(sede=sede, puestos__isnull=True).delete()

    return {
        'creados': creados,
        'conservados': conservados,
        'eliminados': eliminados,
        'omitidos_con_historial': omitidos,
        'total': len(codigos_vistos),
    }


def validar_plaza_en_sede(sede_id, plaza_numero: str, exclude_visita_id=None) -> str:
    """
    Garantiza que el puesto pertenezca geográficamente a la sede y esté libre.
    Retorna el nombre de zona oficial del puesto (o '' si la sede aún no tiene croquis registrado).
    Lanza ValueError con un mensaje claro si no es válido.
    """
    code = (plaza_numero or '').strip().upper()
    if not code:
        raise ValueError("Debe indicar el puesto de estacionamiento.")

    puestos_sede = PuestoEstacionamiento.objects.filter(zona__sede_id=sede_id)
    zona_oficial = ''
    if puestos_sede.exists():
        puesto = puestos_sede.select_related('zona').filter(numero=code).first()
        if not puesto:
            raise ValueError(
                f"El puesto '{code}' no pertenece al croquis de estacionamiento de esta sede/sucursal."
            )
        zona_oficial = puesto.zona.nombre

    ocupado = Estacionamiento.objects.filter(sede_id=sede_id, plaza_numero=code, estado='OCUPADO')
    if exclude_visita_id:
        ocupado = ocupado.exclude(visita_id=exclude_visita_id)
    if ocupado.exists():
        raise ValueError(f"El puesto '{code}' ya está ocupado en esta sede.")

    return zona_oficial
