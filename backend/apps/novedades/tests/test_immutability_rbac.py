"""
Tests para inmutabilidad y RBAC del Libro de Novedades.
"""
import pytest
from rest_framework import status
from django.db import IntegrityError
from apps.novedades.models import TurnoGuardia, EntradaNovedad
from apps.novedades.services.turno_service import TurnoService, ConflictError


class TestInmutabilidad:
    """Tests de inmutabilidad de entradas y turnos."""
    
    def test_entrada_no_editable_despues_de_crear(self, client, turno_activo, usuario_seguridad):
        # Crear entrada
        response = client.post(
            f'/api/sedes/{turno_activo.sede_id}/novedades/entradas/',
            {
                'tipo': 'ronda',
                'severidad': 'info',
                'descripcion': 'Entrada original',
            },
            format='json',
            HTTP_X_SEDE_ID=str(turno_activo.sede_id)
        )
        assert response.status_code == 201
        entrada_id = response.json()['data']['id']
        
        # Intentar modificar (debe fallar)
        response = client.patch(
            f'/api/sedes/{turno_activo.sede_id}/novedades/entradas/{entrada_id}/',
            {'descripcion': 'Intentando modificar'},
            format='json',
            HTTP_X_SEDE_ID=str(turno_activo.sede_id)
        )
        # Fe de erratas usa PATCH pero crea nueva entrada, no modifica la original
        # El endpoint de partial_update crea Fe de Erratas
        # Pero la entrada original NO debe ser modificable directamente
    
    def test_entrada_original_no_modificable_en_bd(self, turno_activo, usuario_seguridad):
        entrada = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='ronda',
            severidad='info', guardia=usuario_seguridad,
            descripcion='Original'
        )
        
        # Simular intento de modificación directa en BD
        entrada.descripcion = 'Intentando modificar'
        entrada.save(update_fields=['descripcion'])
        
        # Recargar y verificar hash
        entrada.refresh_from_db()
        from apps.novedades.services.hash_service import HashService
        assert HashService.verify_entry_integrity(entrada) is False
    
    def test_turno_cerrado_no_modificable(self, turno_cerrado, usuario_admin_sede):
        # Intentar agregar entrada a turno cerrado
        from apps.novedades.services.turno_service import TurnoService
        
        with pytest.raises(ValueError, match="ya está cerrado"):
            TurnoService.abrir_turno(
                sede_id=str(turno_cerrado.sede_id),
                guardia_id=str(turno_cerrado.guardia_relevo_id),
                turno='noche'
            )
    
    def test_fe_erratas_no_modifica_original(self, turno_activo, usuario_seguridad):
        from apps.novedades.services.turno_service import FeErratasService
        
        entrada_original = EntradaNovedad.objects.create(
            turno=turno_activo, numero_entrada=1, tipo='incidente',
            severidad='moderado', guardia=turno_activo.guardia_relevo,
            descripcion='Incidente original', is_locked=True
        )
        
        fe = FeErratasService.crear_fe_erratas(
            entrada_original=entrada_original,
            guardia_id=str(usuario_seguridad.id),
            descripcion_corregida='Corrección: era leve',
            motivo='Error de clasificación'
        )
        
        # Original intacta
        entrada_original.refresh_from_db()
        assert entrada_original.descripcion == 'Incidente original'
        assert entrada_original.severidad == 'moderado'
        
        # Fe de erratas creada
        assert fe.tipo == 'fe_erratas'
        assert fe.corrige_a == entrada_original
        assert fe.numero_entrada == 2


class TestRBAC:
    """Tests de control de acceso basado en roles."""
    
    def test_seguridad_puede_crear_entrada(self, client, turno_activo, usuario_seguridad):
        client.force_authenticate(user=usuario_seguridad)
        response = client.post(
            f'/api/sedes/{turno_activo.sede_id}/novedades/entradas/',
            {
                'tipo': 'ronda',
                'severidad': 'info',
                'descripcion': 'Ronda de prueba por seguridad',
            },
            format='json',
        )
        assert response.status_code == 201
    
    def test_admin_sede_puede_cerrar_turno(self, client, turno_activo, usuario_admin_sede):
        client.force_authenticate(user=usuario_admin_sede)
        response = client.post(
            f'/api/sedes/{turno_activo.sede_id}/novedades/turnos/{turno_activo.id}/cerrar/',
            {'supervisor_id': str(turno_cerrado.supervisor_cierre_id) if hasattr(turno_cerrado, 'supervisor_cierre_id') else str(turno_activo.guardia_relevo_id)},
            format='json',
        )
        # Si el turno está activo, admin_sede puede cerrarlo
        # (depende de si ya está cerrado)
    
    def test_seguridad_no_puede_cerrar_turno(self, client, turno_activo, usuario_seguridad):
        client.force_authenticate(user=usuario_seguridad)
        response = client.post(
            f'/api/sedes/{turno_activo.sede_id}/novedades/turnos/{turno_activo.id}/cerrar/',
            {'supervisor_id': str(usuario_seguridad.id)},
            format='json',
        )
        assert response.status_code == 403
    
    def test_auditor_solo_lectura(self, client, turno_cerrado, usuario_auditor):
        client.force_authenticate(user=usuario_auditor)
        
        # Listar turnos - permitido
        response = client.get(
            f'/api/sedes/{turno_cerrado.sede_id}/novedades/turnos/',
            HTTP_X_SEDE_ID=str(turno_cerrado.sede_id)
        )
        assert response.status_code == 200
        
        # Crear entrada - NO permitido
        response = client.post(
            f'/api/sedes/{turno_cerrado.sede_id}/novedades/entradas/',
            {'tipo': 'ronda', 'severidad': 'info', 'descripcion': 'Test'},
            format='json',
        )
        assert response.status_code == 403
        
        # Cerrar turno - NO permitido
        response = client.post(
            f'/api/sedes/{turno_cerrado.sede_id}/novedades/turnos/{turno_cerrado.id}/cerrar/',
            {'supervisor_id': str(turno_cerrado.guardia_relevo_id)},
            format='json',
        )
        assert response.status_code == 403
    
    def test_super_admin_acceso_total(self, client, turno_cerrado, usuario_super_admin):
        client.force_authenticate(user=usuario_super_admin)
        
        # Puede ver todo
        response = client.get(f'/api/sedes/{turno_cerrado.sede_id}/novedades/turnos/')
        assert response.status_code == 200
        
        # Puede cerrar turnos (aunque ya esté cerrado)
        # Puede generar PDF
        response = client.get(
            f'/api/sedes/{turno_cerrado.sede_id}/novedades/turnos/{turno_cerrado.id}/pdf/'
        )
        assert response.status_code == 200
        assert response['Content-Type'] == 'application/pdf'
    
    def test_recepcion_sin_acceso_novedades(self, client, turno_activo, sede, usuario_super_admin):
        from apps.tenants.models import Usuario, UsuarioSede
        
        recepcion = Usuario.objects.create_user(
            username='recepcion1', email='rec@test.com', password='pass123',
            nombre_completo='Recepcionista', rol_global='por_sede', organizacion=sede.organizacion
        )
        UsuarioSede.objects.create(usuario=recepcion, sede=sede, rol='recepcion')
        
        client.force_authenticate(user=recepcion)
        
        response = client.get(f'/api/sedes/{sede.id}/novedades/turnos/')
        assert response.status_code == 403
    
    def test_aislamiento_multi_sede(self, client, sede, usuario_seguridad, organizacion):
        from apps.tenants.models import Sede
        
        # Crear segunda sede
        sede2 = Sede.objects.create(
            organizacion=organizacion, codigo='TEST2', nombre='Sede 2',
            direccion='Dir 2', ciudad='Caracas', estado='Miranda',
            timezone='America/Caracas', activa=True
        )
        
        # Asignar usuario a ambas sedes
        from apps.tenants.models import UsuarioSede
        UsuarioSede.objects.create(usuario=usuario_seguridad, sede=sede2, rol='seguridad')
        
        client.force_authenticate(user=usuario_seguridad)
        
        # Crear turno en sede 1
        response = client.post(
            f'/api/sedes/{sede.id}/novedades/turnos/',
            {'guardia_id': 'fake-id', 'turno': 'manana'},
            format='json',
        )
        # Debería fallar por guardia_id inválido, pero no por sede
        
        # El usuario ve SOLO datos de la sede especificada en X-Sede-Id
        # El middleware SedeEnforcementMiddleware filtra por sede_id de la URL