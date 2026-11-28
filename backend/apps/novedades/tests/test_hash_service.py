"""
Tests para HashService - Integridad criptográfica.
"""
import pytest
import hashlib
import hmac
from apps.novedades.services.hash_service import HashService
from apps.novedades.models import TurnoGuardia, EntradaNovedad


class TestEntryHash:
    """Tests para entry_hash SHA-256."""
    
    def test_compute_entry_hash_deterministico(self, turno_activo, usuario_seguridad):
        """Mismos datos siempre producen mismo hash."""
        hash1 = HashService.compute_entry_hash(
            str(turno_activo.id), 1, 'ronda', 'info',
            str(usuario_seguridad.id), '2026-01-01T10:00:00', 'Ronda test'
        )
        hash2 = HashService.compute_entry_hash(
            str(turno_activo.id), 1, 'ronda', 'info',
            str(usuario_seguridad.id), '2026-01-01T10:00:00', 'Ronda test'
        )
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex
    
    def test_diferentes_datos_diferente_hash(self, turno_activo, usuario_seguridad):
        hash1 = HashService.compute_entry_hash(
            str(turno_activo.id), 1, 'ronda', 'info',
            str(usuario_seguridad.id), '2026-01-01T10:00:00', 'Contenido A'
        )
        hash2 = HashService.compute_entry_hash(
            str(turno_activo.id), 1, 'ronda', 'info',
            str(usuario_seguridad.id), '2026-01-01T10:00:00', 'Contenido B'
        )
        assert hash1 != hash2
    
    def test_verify_entry_integrity(self, turno_activo, usuario_seguridad):
        entrada = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=usuario_seguridad,
            descripcion='Test integridad'
        )
        entrada.entry_hash = entrada.compute_hash()
        entrada.save()
        
        assert HashService.verify_entry_integrity(entrada) is True
    
    def test_verify_entry_integrity_falla_si_alterado(self, turno_activo, usuario_seguridad):
        entrada = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=turno_activo.guardia_relevo,
            descripcion='Original'
        )
        entrada.entry_hash = entrada.compute_hash()
        entrada.save()
        
        # Simular alteración en BD
        entrada.descripcion = 'Alterado'
        entrada.save(update_fields=['descripcion'])
        
        # Verificación debe fallar
        assert HashService.verify_entry_integrity(entrada) is False


class TestSealHash:
    """Tests para seal_hash Merkle-like."""
    
    def test_compute_seal_hash_una_entrada(self, turno_activo, usuario_seguridad):
        entrada = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=usuario_seguridad, descripcion='Test'
        )
        
        seal = HashService.compute_seal_hash([entrada])
        assert seal == entrada.entry_hash
    
    def test_compute_seal_hash_multiple_entradas(self, turno_activo, usuario_seguridad):
        entradas = []
        for i in range(3):
            e = EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=i+1, tipo='ronda',
                severidad='info', guardia=usuario_seguridad,
                descripcion=f'Entrada {i+1}'
            )
            e.entry_hash = e.compute_hash()
            e.save()
            entradas.append(e)
        
        seal = HashService.compute_seal_hash(entradas)
        
        # Verificar cálculo manual: SHA256(hash1 + hash2 + hash3) en cadena
        expected = entradas[0].entry_hash
        for e in entradas[1:]:
            expected = hashlib.sha256((expected + e.entry_hash).encode()).hexdigest()
        
        assert seal == expected
    
    def test_verify_turno_integrity_ok(self, turno_cerrado):
        result = HashService.verify_turno_integrity(turno_cerrado)
        assert result['valid'] is True
        assert result['checked'] == 3
        assert result['errors'] == []
    
    def test_verify_turno_integrity_falla_si_entrada_alterada(self, turno_cerrado):
        # Alterar una entrada
        entrada = turno_cerrado.entradas.first()
        entrada.descripcion = 'ALTERADO'
        entrada.save(update_fields=['descripcion'])
        
        result = HashService.verify_turno_integrity(turno_cerrado)
        assert result['valid'] is False
        assert len(result['errors']) > 0
        assert any(e['error'] == 'ENTRY_HASH_MISMATCH' for e in result['errors'])
    
    def test_verify_turno_integrity_falla_si_seal_alterado(self, turno_cerrado):
        turno_cerrado.seal_hash = '0' * 64
        turno_cerrado.save(update_fields=['seal_hash'])
        
        result = HashService.verify_turno_integrity(turno_cerrado)
        assert result['valid'] is False
        assert any(e['error'] == 'SEAL_HASH_MISMATCH' for e in result['errors'])


import hashlib