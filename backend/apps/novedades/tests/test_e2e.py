"""
Test End-to-End completo del flujo del Libro de Novedades.
"""
import pytest
from django.utils import timezone
from apps.novedades.services.turno_service import TurnoService, FeErratasService
from apps.novedades.services.hash_service import HashService
from apps.novedades.services.pdf_service import PDFService
from apps.novedades.services.notification_service import NotificationService
from apps.novedades.models import TurnoGuardia, EntradaNovedad, AdjuntoNovedad
from apps.novedades.tasks import notificar_novedad_critica_task


@pytest.mark.django_db
class TestFlujoCompletoLibroNovedades:
    """Test E2E del flujo completo: abrir turno -> entradas -> cerrar -> PDF -> validar QR."""
    
    def test_flujo_completo_turno(self, sede, usuario_seguridad, usuario_admin_sede, area_sede):
        """
        Flujo completo:
        1. Guardia abre turno
        2. Registra varias entradas (ronda, incidente, comunicación)
        3. Sube adjunto a una entrada
        4. Supervisor cierra turno (calcula seal_hash)
        5. Genera PDF oficial
        6. Valida QR offline
        6. Verifica integridad criptográfica
        """
        # === 1. ABRIR TURNO ===
        turno = TurnoService.abrir_turno(
            sede_id=str(sede.id),
            guardia_id=str(usuario_seguridad.id),
            turno='manana',
            observaciones='Inicio de turno sin novedades previas'
        )
        
        assert turno.is_closed is False
        assert turno.numero_folio.startswith(f"{sede.codigo}-")
        assert turno.guardia_relevo == usuario_seguridad
        
        # === 2. REGISTRAR ENTRADAS ===
        # 2.1 Ronda perimetral
        entrada1 = EntradaNovedad.objects.create(
            turno=turno, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=usuario_seguridad,
            descripcion='Ronda perimetral completa en sectores A, B y C. Sin novedades.',
            acciones_tomadas='Verificación de candados perimetrales y iluminación.',
            ubicacion=area_sede
        )
        entrada1.entry_hash = entrada1.compute_hash()
        entrada1.is_locked = True
        entrada1.save(update_fields=['entry_hash', 'is_locked'])
        
        # 2.2 Incidente moderado
        entrada2 = EntradaNovedad.objects.create(
            turno=turno, numero_entrada=2, tipo='incidente',
            severidad='moderado', guardia=usuario_seguridad,
            descripcion='Persona no autorizada intentó acceso por portón trasero.',
            acciones_tomadas='Se le solicitó retirar del área. Se notificó a supervisión.',
            ubicacion=area_sede
        )
        entrada2.entry_hash = entrada2.compute_hash()
        entrada2.is_locked = True
        entrada2.save(update_fields=['entry_hash', 'is_locked'])
        
        # 2.3 Comunicación
        entrada3 = EntradaNovedad.objects.create(
            turno=turno, numero_entrada=3, tipo='comunicacion',
            severidad='info', guardia=usuario_seguridad,
            descripcion='Llamada de supervisión solicitando reporte de novedades.',
            acciones_tomadas='Se informó estado actual: sin novedades mayores.',
        )
        entrada3.entry_hash = entrada3.compute_hash()
        entrada3.is_locked = True
        entrada3.save(update_fields=['entry_hash', 'is_locked'])
        
        # Verificar hashes
        for e in [entrada1, entrada2, entrada3]:
            assert HashService.verify_entry_integrity(e) is True
        
        # === 3. ADJUNTO (simulado - sin archivo real) ===
        # En test real subiríamos archivo, aquí solo verificamos modelo
        adjunto = AdjuntoNovedad.objects.create(
            entrada=entrada2,
            archivo='incidente_foto.jpg',
            mime_type='image/jpeg',
            tamano_bytes=102400,
            checksum='sha256checksumhere'
        )
        assert adjunto.entrada == entrada2
        
        # === 4. CERRAR TURNO ===
        turno_cerrado = TurnoService.cerrar_turno(
            turno_id=str(turno.id),
            supervisor_id=str(usuario_admin_sede.id),  # admin_sede cierra
            observaciones='Turno finalizado sin novedades mayores. Próximo turno informado.'
        )
        
        assert turno_cerrado.is_closed is True
        assert turno_cerrado.supervisor_cierre_id == str(usuario_admin_sede.id)
        assert turno_cerrado.seal_hash != ''
        assert len(turno_cerrado.seal_hash) == 64
        
        # Verificar seal_hash
        entradas = list(turno_cerrado.entradas.all().order_by('numero_entrada'))
        seal_esperado = HashService.compute_seal_hash(entradas)
        assert turno_cerrado.seal_hash == seal_esperado
        
        # Verificar integridad completa
        verificacion = HashService.verify_turno_integrity(turno_cerrado)
        assert verificacion['valid'] is True
        assert verificacion['checked'] == 3
        assert verificacion['errors'] == []
        
        # === 5. GENERAR PDF ===
        pdf_bytes, hmac_hash = PDFService.generate_pdf_with_hmac_metadata(turno_cerrado)
        
        assert len(pdf_bytes) > 1000  # PDF razonable
        assert hmac_hash != ''
        assert len(hmac_hash) == 64
        
        # Verificar HMAC
        assert HashService.verify_pdf_hmac(pdf_bytes, hmac_hash) is True
        
        # === 6. VALIDAR QR OFFLINE ===
        qr_token = HashService.generate_qr_token(
            turno_id=str(turno_cerrado.id),
            sede_id=str(turno_cerrado.sede_id),
            folio=turno_cerrado.numero_folio,
            fecha=turno_cerrado.fecha.isoformat(),
            seal_hash=turno_cerrado.seal_hash,
        )
        
        # Verificar JWT
        result = HashService.verify_qr_offline(qr_token)
        assert result['valid'] is True
        assert result['payload']['folio'] == turno_cerrado.numero_folio
        assert result['payload']['seal'] == turno_cerrado.seal_hash
        
        # Validar contra BD (simula endpoint público)
        from apps.novedades.models import TurnoGuardia
        turno_bd = TurnoGuardia.objects.get(id=turno_cerrado.id)
        payload = HashService.verify_qr_offline(qr_token)['payload']
        seal_match = hmac.compare_digest(payload['seal'], turno_bd.seal_hash)
        assert seal_match is True
        
        # === 7. FE DE ERRATAS (bonus) ===
        from apps.novedades.services.turno_service import FeErratasService
        from apps.novedades.models import EntradaNovedad
        
        fe = FeErratasService.crear_fe_erratas(
            entrada_original=entrada2,  # incidente moderado
            guardia_id=turno_cerrado.guardia_relevo_id,
            descripcion_corregida='Corrección: severidad era LEVE no MODERADO. Persona era visitante autorizado.',
            motivo='Revisión de credenciales posterior confirmó autorización.'
        )
        
        assert fe.tipo == 'fe_erratas'
        assert fe.corrige_a == entrada2
        assert fe.numero_entrada == 4
        
        # Original intacta
        entrada2.refresh_from_db()
        assert entrada2.severidad == 'moderado'
        assert 'Persona no autorizada' in entrada2.descripcion
        
        # === 8. VERIFICACIÓN FINAL DE INTEGRIDAD ===
        # Verificar turno completo con Fe de Erratas
        verificacion_final = HashService.verify_turno_integrity(turno_cerrado)
        assert verificacion_final['valid'] is True
        assert verificacion_final['checked'] == 4  # 3 originales + 1 fe erratas
        
        print("\n✅ FLUJO E2E COMPLETO EXITOSO")
        print(f"   Folio: {turno_cerrado.numero_folio}")
        print(f"   Entradas: {verificacion_final['checked']}")
        print(f"   Seal Hash: {turno_cerrado.seal_hash[:16]}...")
        print(f"   PDF: {len(pdf_bytes)} bytes, HMAC: {hmac_hash[:16]}...")
        print(f"   QR Token: {qr_token[:50]}...")


class TestCasosEdgeE2E:
    """Tests de casos edge en flujo completo."""
    
    def test_turno_sin_entradas_se_puede_cerrar(self, sede, usuario_seguridad, usuario_admin_sede):
        """Turno sin entradas se puede cerrar (seal_hash vacío)."""
        turno = TurnoService.abrir_turno(
            sede_id=str(sede.id), guardia_id=usuario_seguridad.id, turno='tarde'
        )
        
        turno_cerrado = TurnoService.cerrar_turno(
            turno_id=str(turno.id), supervisor_id=str(usuario_admin_sede.id)
        )
        
        assert turno_cerrado.is_closed is True
        assert turno_cerrado.seal_hash == ''  # Sin entradas
        assert turno_cerrado.entradas.count() == 0
    
    def test_fe_erratas_en_turno_cerrado(self, turno_cerrado, usuario_seguridad):
        """Fe de Erratas se puede agregar a turno ya cerrado."""
        from apps.novedades.services.turno_service import FeErratasService
        from apps.novedades.models import EntradaNovedad
        
        # Buscar una entrada del turno cerrado
        entrada = turno_cerrado.entradas.first()
        assert entrada.is_locked is True
        
        fe = FeErratasService.crear_fe_erratas(
            entrada_original=entrada,
            guardia_id=str(usuario_seguridad.id),
            descripcion_corregida='Corrección de prueba en turno cerrado',
            motivo='Test E2E'
        )
        
        assert fe.turno == turno_cerrado
        assert fe.numero_entrada == turno_cerrado.entradas.count() + 1  # Secuencial
        
        # Turno sigue cerrado
        turno_cerrado.refresh_from_db()
        assert turno_cerrado.is_closed is True
    
    def test_adjuntos_multiples(self, turno_activo, usuario_seguridad):
        """Múltiples adjuntos en una entrada (máx 3)."""
        from apps.novedades.models import EntradaNovedad, AdjuntoNovedad
        import hashlib
        
        entrada = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='incidente',
            severidad='moderado', guardia=usuario_seguridad,
            descripcion='Incidente con fotos'
        )
        
        # Simular 3 adjuntos
        for i in range(3):
            adjunto = AdjuntoNovedad.objects.create(
                entrada=entrada,
                archivo=f'foto_{i}.jpg',
                mime_type='image/jpeg',
                tamano_bytes=50000 + i * 1000,
                checksum=hashlib.sha256(f'fake_{i}'.encode()).hexdigest()
            )
        
        assert entrada.adjuntos.count() == 3
        
        # 4to adjunto debe fallar (validación en serializer/view)
        # En modelo se permite, pero view/serializer limita a 3
    
    def test_notificacion_critica_async(self, turno_activo, usuario_seguridad):
        """Notificación crítica se dispara async via Celery task."""
        from apps.novedades.tasks import notificar_novedad_critica_task
        from apps.novedades.models import EntradaNovedad
        
        entrada_critica = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=99, tipo='incidente',
            severidad='critico', guardia=turno_activo.guardia_relevo,
            descripcion='Incendio en depósito de químicos'
        )
        
        # Ejecutar task sincrónicamente (en test Celery eager)
        result = notificar_novedad_critica_task(entrada_critica.id)
        
        # Debe haber intentado notificar
        assert 'sent' in result
        # En test sin configuración real, puede fallar envío pero task se ejecuta