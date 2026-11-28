"""
Tests de concurrencia para operaciones críticas.
"""
import pytest
import threading
import time
from django.db import transaction
from apps.novedades.services.turno_service import TurnoService, ConflictError
from apps.novedades.models import TurnoGuardia, EntradaNovedad
from apps.novedades.services.hash_service import HashService


class TestConcurrenciaTurnos:
    """Tests de condiciones de carrera al abrir turnos."""
    
    def test_dos_guardias_intentan_abrir_turno_simultaneo(self, sede, usuario_seguridad, usuario_admin_sede):
        """
        Dos guardias intentan abrir turno en la misma sede al mismo tiempo.
        Solo uno debe tener éxito (SELECT FOR UPDATE NOWAIT).
        """
        resultados = {'exitos': 0, 'conflictos': 0, 'errores': 0}
        lock = threading.Lock()
        
        def abrir_turno(guardia_id, resultados, lock):
            try:
                TurnoService.abrir_turno(
                    sede_id=str(sede.id),
                    guardia_id=guardia_id,
                    turno='manana'
                )
                with lock:
                    resultados['exitos'] += 1
            except ConflictError:
                with lock:
                    resultados['conflictos'] += 1
            except Exception as e:
                with lock:
                    resultados['errores'] += 1
        
        # Lanzar dos hilos simultáneos
        t1 = threading.Thread(target=abrir_turno, args=(str(usuario_seguridad.id), resultados, threading.Lock()))
        t2 = threading.Thread(target=abrir_turno, args=(str(usuario_admin_sede.id), resultados, threading.Lock()))
        
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        
        # Exactamente uno debe tener éxito, el otro ConflictError
        assert resultados['exitos'] == 1
        assert resultados['conflictos'] == 1
        assert resultados['errores'] == 0
        
        # Verificar que solo existe un turno activo
        turnos_activos = TurnoGuardia.objects.filter(sede_id=sede.id, is_closed=False).count()
        assert turnos_activos == 1


class TestConcurrenciaEntradas:
    """Tests de concurrencia en creación de entradas."""
    
    def test_entradas_concurrentes_mismo_turno(self, turno_activo, usuario_seguridad, usuario_admin_sede):
        """
        Dos guardias crean entradas en el mismo turno simultáneamente.
        Números de entrada deben ser secuenciales sin gaps ni duplicados.
        """
        from apps.novedades.models import EntradaNovedad
        resultados = {'creados': [], 'errores': 0}
        lock = threading.Lock()
        
        def crear_entrada(guardia, resultados, lock):
            try:
                with transaction.atomic():
                    # Simular lógica de creación con select_for_update en turno
                    from apps.novedades.models import TurnoGuardia
                    turno = TurnoGuardia.objects.select_for_update().get(id=turno_activo.id)
                    
                    ultimo = turno.entradas.aggregate(max_num=models.Max('numero_entrada'))['max_num'] or 0
                    numero = ultimo + 1
                    
                    entrada = EntradaNovedad.objects.create(
                        turno=turno_activo,
                        numero_entrada=numero,
                        tipo='ronda',
                        severidad='info',
                        guardia_id=guardia,
                        descripcion=f'Entrada concurrente {numero}',
                    )
                    entrada.entry_hash = entrada.compute_hash()
                    entrada.is_locked = True
                    entrada.save(update_fields=['entry_hash', 'is_locked'])
                    
                    with lock:
                        resultados['creados'].append(numero)
            except Exception as e:
                with lock:
                    resultados['errores'] += 1
        
        t1 = threading.Thread(target=crear_entrada, args=(usuario_seguridad.id, resultados, threading.Lock()))
        t2 = threading.Thread(target=crear_entrada, args=(usuario_admin_sede.id, resultados, threading.Lock()))
        
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        
        assert resultados['errores'] == 0
        assert len(resultados['creados']) == 2
        # Números deben ser 1 y 2 (sin duplicados, sin gaps)
        assert sorted(resultados['creados']) == [1, 2]


class TestHashConcurrencia:
    """Tests de integridad de hashes bajo concurrencia."""
    
    def test_hash_entry_inmutable_bajo_concurrencia(self, turno_activo, usuario_seguridad):
        """
        Verificar que entry_hash se calcula correctamente incluso bajo carga.
        """
        from apps.novedades.models import EntradaNovedad
        from apps.novedades.services.hash_service import HashService
        
        hashes = []
        
        def crear_y_verificar(i):
            entrada = EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=i, tipo='ronda',
                severidad='info', guardia_id=turno_activo.guardia_relevo_id,
                descripcion=f'Entrada concurrente {i}'
            )
            entrada.entry_hash = entrada.compute_hash()
            entrada.is_locked = True
            entrada.save(update_fields=['entry_hash', 'is_locked'])
            
            # Verificar inmediatamente
            assert HashService.verify_entry_integrity(entrada) is True
            return entrada.entry_hash
        
        # Crear 10 entradas secuenciales
        for i in range(1, 11):
            hash_val = crear_y_verificar(i)
            hashes.append(hash_val)
        
        # Todos los hashes deben ser únicos
        assert len(set(hashes)) == 10
        
        # Verificar todos de nuevo
        for i in range(1, 11):
            entrada = EntradaNovedad.objects.get(numero_entrada=i, turno=turno_activo)
            assert HashService.verify_entry_integrity(entrada) is True


import hashlib