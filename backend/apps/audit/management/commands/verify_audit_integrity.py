"""
Management command to verify audit log integrity (hash chain).
Usage: python manage.py verify_audit_integrity [--sede SEDE_ID] [--limit N]
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from apps.audit.models import Auditoria
import hashlib
import json


class Command(BaseCommand):
    help = 'Verifica la integridad de la cadena de hashes de auditoría'

    def add_arguments(self, parser):
        parser.add_argument(
            '--sede',
            type=str,
            help='ID de la sede para filtrar (opcional, verifica todas si no se especifica)',
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=10000,
            help='Máximo de registros a verificar (default: 10000)',
        )
        parser.add_argument(
            '--fix',
            action='store_true',
            help='Intentar reparar hashes inválidos (SOLO DESARROLLO - requiere permisos UPDATE)',
        )

    def handle(self, *args, **options):
        sede_id = options['sede']
        limit = options['limit']
        fix_mode = options['fix']

        if connection.vendor != 'postgresql':
            self.stdout.write(
                self.style.WARNING('Verificación de integridad solo disponible en PostgreSQL')
            )
            return

        self.stdout.write(f'Iniciando verificación de integridad de auditoría...')
        if sede_id:
            self.stdout.write(f'Filtrando por sede: {sede_id}')
        self.stdout.write(f'Límite de registros: {limit}')

        # Obtener registros ordenados cronológicamente (más antiguo primero)
        queryset = Auditoria.objects.all().order_by('timestamp')
        if sede_id:
            queryset = queryset.filter(sede_id=sede_id)
        
        records = list(queryset[:limit])
        
        if not records:
            self.stdout.write(self.style.SUCCESS('No hay registros de auditoría para verificar'))
            return

        self.stdout.write(f'Verificando {len(records)} registros...')

        errors = []
        previous_hash = ''
        fixed_count = 0

        for i, record in enumerate(records):
            # Calcular hash esperado
            expected_hash = self._compute_hash(record, previous_hash)
            
            if record.integrity_hash != expected_hash:
                error_info = {
                    'index': i,
                    'audit_id': str(record.id),
                    'timestamp': record.timestamp.isoformat() if record.timestamp else None,
                    'expected': expected_hash,
                    'actual': record.integrity_hash,
                    'previous_hash': previous_hash,
                }
                errors.append(error_info)
                
                self.stdout.write(
                    self.style.ERROR(
                        f'  ✗ REGISTRO {i+1}/{len(records)}: Hash mismatch '
                        f'(ID: {record.id}, Esperado: {expected_hash[:16]}..., '
                        f'Actual: {record.integrity_hash[:16] if record.integrity_hash else "NULL"}...)'
                    )
                )
                
                if fix_mode:
                    # Intentar corregir (requiere permisos UPDATE en tabla)
                    try:
                        with connection.cursor() as cursor:
                            cursor.execute(
                                "UPDATE auditoria SET integrity_hash = %s WHERE id = %s",
                                [expected_hash, str(record.id)]
                            )
                        fixed_count += 1
                        self.stdout.write(
                            self.style.WARNING(f'    → Hash corregido')
                        )
                    except Exception as e:
                        self.stdout.write(
                            self.style.ERROR(f'    → Error corrigiendo: {e}')
                        )
            else:
                if i % 1000 == 0 and i > 0:
                    self.stdout.write(f'  ✓ {i}/{len(records)} registros verificados...')
            
            previous_hash = record.integrity_hash or expected_hash

        # Resumen
        self.stdout.write('')
        self.stdout.write('=' * 60)
        self.stdout.write('RESUMEN DE VERIFICACIÓN')
        self.stdout.write('=' * 60)
        self.stdout.write(f'Registros verificados: {len(records)}')
        self.stdout.write(f'Errores encontrados: {len(errors)}')
        
        if fix_mode:
            self.stdout.write(f'Registros corregidos: {fixed_count}')
        
        if errors:
            self.stdout.write(self.style.ERROR(f'\n❌ INTEGRIDAD COMPROMETIDA: {len(errors)} inconsistencias'))
            if not fix_mode:
                self.stdout.write('Ejecute con --fix para intentar reparar (requiere permisos UPDATE)')
            return 1
        else:
            self.stdout.write(self.style.SUCCESS('\n✅ INTEGRIDAD VÁLIDA: Todos los hashes coinciden'))
            return 0

    def _compute_hash(self, record, previous_hash):
        """Calcula el hash de integridad esperado para un registro."""
        hash_data = {
            'id': str(record.id),
            'timestamp': record.timestamp.isoformat() if record.timestamp else '',
            'sede_id': str(record.sede_id) if record.sede_id else '',
            'username': record.username or '',
            'accion': record.accion or '',
            'entidad': record.entidad or '',
            'entidad_id': record.entidad_id or '',
            'ip_origen': str(record.ip_origen) if record.ip_origen else '',
            'datos_anteriores': record.datos_anteriores or {},
            'datos_nuevos': record.datos_nuevos or {},
            'previous_hash': previous_hash,
        }
        
        serialized = json.dumps(hash_data, sort_keys=True, separators=(',', ':'))
        return hashlib.sha256(serialized.encode('utf-8')).hexdigest()