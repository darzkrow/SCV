"""
Tests para purga de retención y retención configurable.
"""
import pytest
from datetime import timedelta
from django.utils import timezone
from apps.novedades.models import EntradaNovedad, TurnoGuardia
from apps.novedades.tasks import purga_novedades_retencion
from apps.tenants.models import OrganizacionConfig


class TestRetencionPurga:
    """Tests para purga automática por retención."""
    
    @pytest.fixture
    def entradas_antiguas_y_nuevas(self, turno_activo, usuario_seguridad, organizacion):
        """Crea entradas antiguas (candidatas a purga) y nuevas."""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        from apps.novedades.services.hash_service import HashService
        
        # Configurar retención corta para test (30 días)
        from apps.tenants.models import OrganizacionConfig
        OrganizacionConfig.objects.update_or_create(
            organizacion=organizacion,
            defaults={'retencion_novedades_dias': 30}
        )
        
        # Turno cerrado antiguo (40 días)
        import uuid
        fecha_antigua = timezone.now().date() - timedelta(days=40)
        turno_antiguo = TurnoGuardia.objects.create(
            sede=turno_activo.sede,
            numero_folio=f"TEST-{fecha_antigua.year}-{uuid.uuid4().hex[:6]}",
            turno='manana',
            fecha=fecha_antigua,
            hora_inicio=timezone.make_aware(timezone.datetime.combine(fecha_antigua, timezone.datetime.min.time())),
            guardia_relevo=turno_activo.guardia_relevo,
            is_closed=True,
            seal_hash='abc123',
        )
        
        # Entradas antiguas (varias severidades)
        for i in range(3):
            e = EntradaNovedad.objects.create(
                turno=turno_antiguo, numero_entrada=i+1, tipo='ronda',
                severidad=['info', 'leve', 'moderado'][i], guardia=turno_activo.guardia_relevo,
                descripcion=f'Entrada antigua {i+1}', created_at=timezone.now() - timedelta(days=40)
            )
            e.entry_hash = e.compute_hash()
            e.is_locked = True
            e.save(update_fields=['entry_hash', 'is_locked', 'created_at'])
        
        # Entrada CRÍTICA antigua (NO debe purgarse)
        e_critica = EntradaNovedad.objects.create(
            turno=turno_antiguo, numero_entrada=4, tipo='incidente',
            severidad='critico', guardia=turno_activo.guardia_relevo,
            descripcion='Incidente crítico antiguo', created_at=timezone.now() - timedelta(days=40)
        )
        e_critica.entry_hash = e_critica.compute_hash()
        e_critica.is_locked = True
        e_critica.save(update_fields=['entry_hash', 'is_locked', 'created_at'])
        
        # Turno nuevo (no debe purgarse)
        for i in range(2):
            e = EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=i+1, tipo='ronda',
                severidad='info', guardia=turno_activo.guardia_relevo,
                descripcion=f'Entrada nueva {i+1}'
            )
            e.entry_hash = e.compute_hash()
            e.is_locked = True
            e.save(update_fields=['entry_hash', 'is_locked'])
        
        return {
            'turno_antiguo': turno_antiguo,
            'entradas_antiguas': EntradaNovedad.objects.filter(turno=turno_antiguo),
            'entrada_critica': e_critica,
        }
    
    def test_purga_elimina_entradas_antiguas_no_criticas(self, entradas_antiguas_y_nuevas):
        """Purga debe eliminar entradas antiguas no críticas."""
        from apps.novedades.tasks import purga_novedades_retencion
        
        # Ejecutar purga
        result = purga_novedades_retencion()
        
        # Debe purgar 3 entradas antiguas (info, leve, moderado)
        # NO debe purgar la crítica ni las nuevas
        assert result['purged'] == 3
        
        # Verificar que crítica sigue existiendo
        from apps.novedades.models import EntradaNovedad
        critica = EntradaNovedad.objects.filter(id=entradas_antiguas_y_nuevas['entrada_critica'].id).first()
        assert critica is not None
        assert critica.severidad == 'critico'
    
    def test_purga_respeta_retencion_por_organizacion(self, entradas_antiguas_y_nuevas, organizacion):
        """Purga respeta retención configurada por organización."""
        from apps.tenants.models import OrganizacionConfig
        
        # Cambiar retención a 60 días
        OrganizacionConfig.objects.update_or_create(
            organizacion=organizacion,
            defaults={'retencion_novedades_dias': 60}
        )
        
        # Las entradas de 40 días ya NO deben purgarse
        from apps.novedades.tasks import purga_novedades_retencion
        result = purga_novedades_retencion()
        
        assert result['purged'] == 0  # Nada que purgar con 60 días
    
    def test_purga_no_afecta_turnos_no_cerrados(self, entradas_antiguas_y_nuevas):
        """Purga no elimina entradas de turnos no cerrados."""
        from apps.novedades.models import TurnoGuardia, EntradaNovedad
        
        # Crear turno NO cerrado con entrada antigua
        turno_abierto = TurnoGuardia.objects.create(
            sede=entradas_antiguas_y_nuevas['turno_antiguo'].sede,
            numero_folio="TEST-2026-999999",
            turno='tarde',
            fecha=timezone.now().date() - timedelta(days=40),
            guardia_relevo=entradas_antiguas_y_nuevas['turno_antiguo'].guardia_relevo,
            is_closed=False,
        )
        
        e_abierta = EntradaNovedad.objects.create(
            turno=turno_abierto, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=turno_abierto.guardia_relevo,
            descripcion='Entrada en turno abierto antiguo',
            created_at=timezone.now() - timedelta(days=40)
        )
        e_abierta.entry_hash = e_abierta.compute_hash()
        e_abierta.is_locked = True
        e_abierta.save(update_fields=['entry_hash', 'is_locked', 'created_at'])
        
        from apps.novedades.tasks import purga_novedades_retencion
        result = purga_novedades_retencion()
        
        # Entrada en turno abierto NO debe purgarse aunque sea antigua
        e_abierta.refresh_from_db()
        assert e_abierta.id is not None
    
    def test_purga_registra_en_auditoria(self, entradas_antiguas_y_nuevas):
        """Purga registra acción en AuditLog."""
        from apps.novedades.tasks import purga_novedades_retencion
        from apps.audit.models import Auditoria
        
        count_antes = Auditoria.objects.filter(accion='CONFIG_CHANGE', entidad='Configuracion').count()
        
        purga_novedades_retencion()
        
        count_despues = Auditoria.objects.filter(accion='CONFIG_CHANGE', entidad='Configuracion').count()
        # Debería haber un registro de auditoría adicional
        assert count_despues > count_antes


class TestRetencionConfigurable:
    """Tests para retención configurable por organización."""
    
    def test_retencion_default_3_anos(self, organizacion):
        """Por defecto retención es 3 años (1095 días)."""
        from apps.tenants.models import OrganizacionConfig
        
        config = OrganizacionConfig.objects.filter(organizacion=organizacion).first()
        if config:
            assert config.retencion_novedades_dias == 1095
        else:
            # Default en modelo
            assert OrganizacionConfig._meta.get_field('retencion_novedades_dias').default == 1095
    
    def test_retencion_personalizada(self, organizacion):
        """Se puede configurar retención personalizada."""
        from apps.tenants.models import OrganizacionConfig
        
        config = OrganizacionConfig.objects.create(
            organizacion=organizacion,
            retencion_novedades_dias=30,  # 30 días
        )
        
        assert config.retencion_novedades_dias == 30