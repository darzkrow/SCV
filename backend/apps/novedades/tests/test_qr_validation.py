"""
Tests para validación QR offline (JWT Ed25519).
"""
import pytest
import time
from apps.novedades.services.hash_service import HashService
from apps.novedades.models import TurnoGuardia


class TestQRValidation:
    """Tests para generación y validación de QR JWT."""
    
    def test_generate_qr_token(self, turno_cerrado):
        token = HashService.generate_qr_token(
            turno_id=str(turno_cerrado.id),
            sede_id=str(turno_cerrado.sede_id),
            folio=turno_cerrado.numero_folio,
            fecha=turno_cerrado.fecha.isoformat(),
            seal_hash=turno_cerrado.seal_hash,
        )
        
        # JWT tiene 3 partes separadas por .
        parts = token.split('.')
        assert len(parts) == 3
        
        # Cada parte es base64url
        for part in parts:
            assert len(part) > 0
    
    def test_verify_qr_offline_valido(self, turno_cerrado):
        token = HashService.generate_qr_token(
            turno_id=str(turno_cerrado.id),
            sede_id=str(turno_cerrado.sede_id),
            folio=turno_cerrado.numero_folio,
            fecha=turno_cerrado.fecha.isoformat(),
            seal_hash=turno_cerrado.seal_hash,
        )
        
        result = HashService.verify_qr_offline(token)
        
        assert result['valid'] is True
        assert 'payload' in result
        assert result['payload']['folio'] == turno_cerrado.numero_folio
        assert result['payload']['seal'] == turno_cerrado.seal_hash
        assert result['payload']['turno_id'] == str(turno_cerrado.id)
    
    def test_verify_qr_offline_falla_si_expirado(self, turno_cerrado):
        # Generar token con expiración en el pasado
        from apps.novedades.services.hash_service import HashService
        import time
        
        # Monkey-patch para generar token expirado
        original = HashService._get_qr_keys
        
        # Generar token con exp en el pasado
        from cryptography.hazmat.primitives.asymmetric import ed25519
        import base64
        import json
        
        private_key, _ = HashService._get_qr_keys()
        
        payload = {
            'v': 1,
            'folio': 'TEST-EXPIRED',
            'sede_id': 'fake-id',
            'fecha': '2020-01-01',
            'seal': 'fake-seal',
            'iat': int(time.time()) - 10000,
            'exp': int(time.time()) - 100,  # Expirado hace 100 seg
            'turno_id': 'fake-turno',
        }
        
        header = {'alg': 'EdDSA', 'typ': 'JWT'}
        header_b64 = base64.urlsafe_b64encode(json.dumps(header, separators=(',', ':')).encode()).decode().rstrip('=')
        payload_b64 = base64.urlsafe_b64encode(json.dumps(payload, separators=(',', ':')).encode()).decode().rstrip('=')
        signing_input = f"{header_b64}.{payload_b64}".encode()
        signature = private_key.sign(signing_input)
        signature_b64 = base64.urlsafe_b64encode(signature).decode().rstrip('=')
        
        expired_token = f"{header_b64}.{payload_b64}.{signature_b64}"
        
        result = HashService.verify_qr_offline(expired_token)
        assert result['valid'] is False
        assert result['error'] == 'TOKEN_EXPIRED'
    
    def test_verify_qr_offline_falla_si_firma_invalida(self, turno_cerrado):
        token = HashService.generate_qr_token(
            turno_id=str(turno_cerrado.id),
            sede_id=str(turno_cerrado.sede_id),
            folio=turno_cerrado.numero_folio,
            fecha=turno_cerrado.fecha.isoformat(),
            seal_hash=turno_cerrado.seal_hash,
        )
        
        # Corromper firma
        parts = token.split('.')
        corrupted = f"{parts[0]}.{parts[1]}.invalida"
        
        result = HashService.verify_qr_offline(corrupted)
        assert result['valid'] is False
        assert result['error'] == 'INVALID_SIGNATURE'
    
    def test_verify_qr_offline_falla_si_formato_invalido(self):
        result = HashService.verify_qr_offline('no-es-un-jwt')
        assert result['valid'] is False
        assert result['error'] == 'INVALID_JWT_FORMAT'
    
    def test_verify_qr_offline_falla_si_seal_no_coincide(self, turno_cerrado):
        # Generar token con seal incorrecto
        token = HashService.generate_qr_token(
            turno_id=str(turno_cerrado.id),
            sede_id=str(turno_cerrado.sede_id),
            folio=turno_cerrado.numero_folio,
            fecha=turno_cerrado.fecha.isoformat(),
            seal_hash='seal_incorrecto_' + '0' * 50,
        )
        
        result = HashService.verify_qr_offline(token)
        assert result['valid'] is True  # JWT válido
        assert result['payload']['seal'] == 'seal_incorrecto_' + '0' * 50
        
        # Pero al validar contra BD, el seal no coincidirá
        from apps.novedades.models import TurnoGuardia
        turno = TurnoGuardia.objects.get(id=turno_cerrado.id)
        payload = result['payload']
        seal_match = payload['seal'] == turno.seal_hash
        assert seal_match is False


class TestQRValidateView:
    """Tests para endpoint de validación QR."""
    
    def test_validar_qr_publico_exitoso(self, client, turno_cerrado):
        from apps.novedades.services.hash_service import HashService
        
        token = HashService.generate_qr_token(
            turno_id=str(turno_cerrado.id),
            sede_id=str(turno_cerrado.sede_id),
            folio=turno_cerrado.numero_folio,
            fecha=turno_cerrado.fecha.isoformat(),
            seal_hash=turno_cerrado.seal_hash,
        )
        
        response = client.get(
            f'/api/novedades/validate/{turno_cerrado.numero_folio}/',
            {'token': token},
            HTTP_X_SEDE_ID=str(turno_cerrado.sede_id)
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data['valid'] is True
        assert data['folio'] == turno_cerrado.numero_folio
        assert data['match'] is True
    
    def test_validar_qr_falla_si_turno_no_cerrado(self, client, turno_activo):
        from apps.novedades.services.hash_service import HashService
        
        token = HashService.generate_qr_token(
            turno_id=str(turno_activo.id),
            sede_id=str(turno_activo.sede_id),
            folio=turno_activo.numero_folio,
            fecha=turno_activo.fecha.isoformat(),
            seal_hash='fake_seal',
        )
        
        response = client.get(
            f'/api/novedades/validate/{turno_activo.numero_folio}/',
            {'token': token},
            HTTP_X_SEDE_ID=str(turno_activo.sede_id)
        )
        
        assert response.status_code == 400
        data = response.json()
        assert data['valid'] is False
        assert data['error'] == 'TURNO_NOT_CLOSED'
    
    def test_validar_qr_falla_si_folio_inexistente(self, client, sede):
        response = client.get(
            '/api/novedades/validate/FOLIO-INEXISTENTE/',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        assert response.status_code == 404