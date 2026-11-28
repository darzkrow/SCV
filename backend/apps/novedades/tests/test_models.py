"""
Tests unitarios para modelos del Libro de Novedades.
"""
import pytest
from unittest import mock
from datetime import datetime, timezone
from django.db import IntegrityError
from apps.novedades.models import TurnoGuardia, EntradaNovedad, AdjuntoNovedad


class TestTurnoGuardiaModel:
    """Tests para el modelo TurnoGuardia."""
    
    def test_crear_turno_basico(self, turno_activo):
        assert turno_activo.numero_folio.startswith("TEST-")
        assert turno_activo.turno == 'manana'
        assert turno_activo.is_closed is False
        assert turno_activo.seal_hash == ''
    
    def test_numero_folio_unico_por_sede(self, sede, usuario_seguridad):
        from apps.novedades.services.turno_service import TurnoService, ConflictError
        
        # Crear primer turno
        TurnoService.abrir_turno(
            sede_id=str(sede.id), guardia_id=str(usuario_seguridad.id), turno='manana'
        )
        
        # Intentar crear segundo turno en la misma sede - debe fallar
        with pytest.raises(ConflictError):
            TurnoService.abrir_turno(
                sede_id=str(sede.id), guardia_id=str(usuario_seguridad.id), turno='tarde'
            )
    
    def test_numero_folio_formato(self, turno_activo):
        # Formato: CODIGOSEDE-AAAA-NNNNNN
        parts = turno_activo.numero_folio.split('-')
        assert len(parts) == 3
        assert parts[0] == "TEST"
        assert len(parts[1]) == 4  # año
        assert len(parts[2]) == 6  # secuencial
        assert parts[2].isdigit()


class TestEntradaNovedadModel:
    """Tests para el modelo EntradaNovedad."""
    
    def test_crear_entrada_basica(self, turno_activo, usuario_seguridad):
        entrada = EntradaNovedad.objects.create(
            turno=turno_activo,
            numero_entrada=1,
            tipo='ronda',
            severidad='info',
            guardia=usuario_seguridad,
            descripcion='Ronda perimetral sin novedades.',
        )
        
        # Forzar guardado para asegurar que se calculen hash y is_locked
        entrada.refresh_from_db()
        
        assert entrada.numero_entrada == 1
        assert entrada.tipo == 'ronda'
        assert entrada.severidad == 'info'
        assert entrada.is_locked is True
        assert entrada.entry_hash != ''
        assert len(entrada.entry_hash) == 64  # SHA-256 hex
    
    def test_entry_hash_deterministico(self, turno_activo, usuario_seguridad):
        fixed_time = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        
        with mock.patch('django.utils.timezone.now', return_value=fixed_time):
            entrada1 = EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=1, tipo='ronda',
                severidad='info', guardia=usuario_seguridad,
                descripcion='Test hash'
            )
        
        # Mismos datos -> mismo hash
        hash_calculado = entrada1.compute_hash()
        assert entrada1.entry_hash == hash_calculado
        assert len(entrada1.entry_hash) == 64
    
    def test_entry_hash_diferente_por_contenido(self, turno_activo, usuario_seguridad):
        fixed_time = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        
        with mock.patch('django.utils.timezone.now', return_value=fixed_time):
            entrada1 = EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=1, tipo='ronda',
                severidad='info', guardia=usuario_seguridad,
                descripcion='Contenido A'
            )
            
            entrada2 = EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=2, tipo='ronda',
                severidad='info', guardia=usuario_seguridad,
                descripcion='Contenido B'
            )
        
        assert entrada1.entry_hash != entrada2.entry_hash
        assert len(entrada1.entry_hash) == 64
        assert len(entrada2.entry_hash) == 64
    
    def test_unicidad_numero_entrada_por_turno(self, turno_activo, usuario_seguridad):
        EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=usuario_seguridad, descripcion='Test 1'
        )
        
        with pytest.raises(IntegrityError):
            EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=1, tipo='ronda',
                severidad='info', guardia=usuario_seguridad, descripcion='Test 2'
            )
    
    def test_fe_erratas_vinculo(self, turno_activo, usuario_seguridad):
        entrada_original = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='incidente',
            severidad='moderado', guardia=usuario_seguridad,
            descripcion='Incidente original'
        )
        entrada_original.is_locked = True
        entrada_original.save()
        
        fe_erratas = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=2,
            tipo='fe_erratas', severidad='info',
            guardia=usuario_seguridad,
            descripcion='Corrección: era leve no moderado',
            corrige_a=entrada_original
        )
        
        assert fe_erratas.tipo == 'fe_erratas'
        assert fe_erratas.corrige_a == entrada_original
        assert fe_erratas.numero_entrada == 2


class TestTurnoGuardiaCerrar:
    """Tests para cierre de turnos."""
    
    def test_cerrar_turno_genera_seal_hash(self, turno_activo, usuario_admin_sede):
        from apps.novedades.services.turno_service import TurnoService
        from apps.novedades.models import EntradaNovedad
        from apps.novedades.services.hash_service import HashService
        
        # Agregar entradas
        for i in range(3):
            EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=i+1, tipo='ronda',
                severidad='info', guardia=turno_activo.guardia_relevo,
                descripcion=f'Ronda {i+1}', is_locked=True
            )
        
        turno_cerrado = TurnoService.cerrar_turno(
            turno_id=str(turno_activo.id),
            supervisor_id=str(usuario_admin_sede.id)
        )
        
        assert turno_cerrado.is_closed is True
        assert turno_cerrado.hora_fin is not None
        assert turno_cerrado.supervisor_cierre == usuario_admin_sede
        assert turno_cerrado.seal_hash != ''
        assert len(turno_cerrado.seal_hash) == 64  # SHA-256 hex
        
        # Verificar que seal_hash coincide con cálculo
        entradas = list(turno_cerrado.entradas.all().order_by('numero_entrada'))
        seal_esperado = HashService.compute_seal_hash(entradas)
        assert turno_cerrado.seal_hash == seal_esperado
    
    def test_no_puede_cerrar_turno_ya_cerrado(self, turno_cerrado, usuario_admin_sede):
        from apps.novedades.services.turno_service import TurnoService
        from apps.novedades.services.turno_service import ConflictError
        
        with pytest.raises(ValueError, match="ya está cerrado"):
            TurnoService.cerrar_turno(
                turno_id=str(turno_cerrado.id),
                supervisor_id=str(usuario_admin_sede.id)
            )
    
    def test_no_puede_abrir_dos_turnos_simultaneos(self, sede, usuario_seguridad, usuario_admin_sede):
        from apps.novedades.services.turno_service import TurnoService, ConflictError
        
        TurnoService.abrir_turno(
            sede_id=str(sede.id), guardia_id=str(usuario_seguridad.id), turno='manana'
        )
        
        with pytest.raises(ConflictError):
            TurnoService.abrir_turno(
                sede_id=str(sede.id), guardia_id=str(usuario_admin_sede.id), turno='tarde'
            )


class TestAdjuntoNovedad:
    """Tests para adjuntos."""
    
    def test_crear_adjunto(self, turno_activo, usuario_seguridad):
        entrada = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=usuario_seguridad, descripcion='Test'
        )
        
        adjunto = AdjuntoNovedad.objects.create(
            entrada=entrada,
            archivo='test.jpg',
            mime_type='image/jpeg',
            tamano_bytes=1024,
            checksum='abc123'
        )
        
        assert adjunto.entrada == entrada
        assert adjunto.mime_type == 'image/jpeg'