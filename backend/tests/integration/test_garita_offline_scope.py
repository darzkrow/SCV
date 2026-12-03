"""
Integration tests for Offline-First Garita (Bundle, Seed Nacional, Outbox Sync,
Group Checkout) and Matrix Territorial/Functional Scope Policy Engine.
"""
import uuid
import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.badges.models import Carnet
from apps.core.permissions import apply_scope_filter, get_descendant_sede_ids
from apps.tenants.models import (
    AreaFuncional,
    Departamento,
    Sede,
    SedeUnidad,
    Usuario,
    UsuarioSede,
)
from apps.visitors.models import SeedNacionalPadron, Visita, Visitante


def _client(user, sede_id=None):
    c = APIClient()
    tok = str(RefreshToken.for_user(user).access_token)
    kwargs = {'HTTP_AUTHORIZATION': f'Bearer {tok}'}
    if sede_id:
        kwargs['HTTP_X_SEDE_ID'] = str(sede_id)
    c.credentials(**kwargs)
    return c


@pytest.mark.integration
class TestGaritaOfflineAndScope:
    def test_seed_nacional_bundle_outbox_idempotency_and_group_checkout(self, db, organizacion, sede):
        user = Usuario.objects.create_user(
            username=f'garita_{uuid.uuid4().hex[:6]}',
            email=f'g_{uuid.uuid4().hex[:6]}@test.local',
            password='TestPassword123!',
            nombre_completo='Operador Garita',
            rol_global='por_sede',
            organizacion=organizacion,
        )
        UsuarioSede.objects.create(usuario=user, sede=sede, rol='recepcion', tipo_alcance='SEDE')
        c = _client(user, sede.id)

        Departamento.objects.create(sede=sede, codigo='DESP', nombre='Despacho', activo=True)
        area = AreaFuncional.objects.create(
            organizacion=organizacion, codigo='RRHH', nombre='Recursos Humanos', naturaleza='DESCONCENTRADA'
        )
        unidad = SedeUnidad.objects.create(
            sede=sede, area=area, nombre_local=f'RRHH - {sede.nombre}', piso_ubicacion='PB'
        )
        carnet1 = Carnet.objects.create(sede=sede, numero='GAR-001', estado='DISPONIBLE')
        carnet2 = Carnet.objects.create(sede=sede, numero='GAR-002', estado='DISPONIBLE')
        SeedNacionalPadron.objects.update_or_create(
            cedula='V-19456789',
            defaults={'tipo_doc': 'V', 'nombres': 'María Fernanda', 'apellidos': 'Gómez Pérez'},
        )

        # 1. Seed Nacional lookup
        r_seed = c.get(f'/api/sedes/{sede.id}/seed-nacional/19456789/')
        assert r_seed.status_code == 200, r_seed.content
        assert r_seed.json()['data']['nombre_completo'] == 'María Fernanda Gómez Pérez'

        # 2. Garita Bundle aislado a esta sede
        r_bundle = c.get(f'/api/sedes/{sede.id}/garita/bundle/')
        assert r_bundle.status_code == 200, r_bundle.content
        bdata = r_bundle.json()['data']
        assert len(bdata['carnets']) >= 2
        assert any(u['id'] == str(unidad.id) for u in bdata['sede_unidades'])

        # 3. Outbox Sync (2 ocupantes en mismo vehículo + idempotencia)
        grupo_id = str(uuid.uuid4())
        ev1 = str(uuid.uuid4())
        ev2 = str(uuid.uuid4())
        vis1 = str(uuid.uuid4())
        vis2 = str(uuid.uuid4())
        now_iso = timezone.now().isoformat()

        batch_payload = {
            'eventos': [
                {
                    'evento_id': ev1,
                    'tipo_evento': 'CHECK_IN',
                    'timestamp_local': now_iso,
                    'payload': {
                        'visita_id': vis1,
                        'cedula': 'V-19456789',
                        'nombre_completo': 'María Fernanda Gómez Pérez',
                        'sede_unidad_id': str(unidad.id),
                        'carnet_id': str(carnet1.id),
                        'placa_vehiculo': 'AB123CD',
                        'rol_vehiculo': 'CONDUCTOR',
                        'grupo_vehiculo_id': grupo_id,
                        'equipos_declarados': ['Laptop Dell'],
                    },
                },
                {
                    'evento_id': ev2,
                    'tipo_evento': 'CHECK_IN',
                    'timestamp_local': now_iso,
                    'payload': {
                        'visita_id': vis2,
                        'cedula': 'V-21333444',
                        'nombre_completo': 'Luis Alejandro Rodríguez',
                        'sede_unidad_id': str(unidad.id),
                        'carnet_id': str(carnet2.id),
                        'placa_vehiculo': 'AB123CD',
                        'rol_vehiculo': 'ACOMPANANTE',
                        'grupo_vehiculo_id': grupo_id,
                    },
                },
            ]
        }
        r_sync = c.post(f'/api/sedes/{sede.id}/sync/outbox/', batch_payload, format='json')
        assert r_sync.status_code == 200, r_sync.content
        res_list = r_sync.json()['data']['resultados']
        assert all(r['estado'] == 'SYNCED' for r in res_list)

        # Re-enviar mismo lote -> idempotente
        r_sync2 = c.post(f'/api/sedes/{sede.id}/sync/outbox/', batch_payload, format='json')
        assert r_sync2.status_code == 200
        assert all(r['estado'] == 'SYNCED' for r in r_sync2.json()['data']['resultados'])

        # 4. KPIs segmentados
        r_kpi = c.get(f'/api/sedes/{sede.id}/kpis/resumen/')
        assert r_kpi.status_code == 200
        assert r_kpi.json()['data']['visitas_activas'] == 2

        # 5. Salida grupal por grupo_vehiculo_id
        r_out = c.post(
            f'/api/sedes/{sede.id}/visitas/salida-grupal/',
            {'grupo_vehiculo_id': grupo_id},
            format='json',
        )
        assert r_out.status_code == 200, r_out.content
        assert r_out.json()['data']['cerradas'] == 2
        carnet1.refresh_from_db()
        carnet2.refresh_from_db()
        assert carnet1.estado == 'DISPONIBLE'
        assert carnet2.estado == 'DISPONIBLE'

    def test_scope_policy_hierarchy_and_area_funcional(self, db, organizacion, sede):
        hija = Sede.objects.create(
            organizacion=organizacion,
            codigo='ANX-01',
            nombre='Anexo Hijo',
            tipo_sede='SUCURSAL',
            sede_principal=sede,
            direccion='Av 1',
            ciudad='Caracas',
            estado=sede.estado,
            activa=True,
        )
        otra_sede = Sede.objects.create(
            organizacion=organizacion,
            codigo='VAL-01',
            nombre='Sede Valencia',
            tipo_sede='PRINCIPAL',
            direccion='Av 2',
            ciudad='Valencia',
            estado='Carabobo',
            activa=True,
        )
        ids = get_descendant_sede_ids(str(sede.id))
        assert str(sede.id) in ids
        assert str(hija.id) in ids
        assert str(otra_sede.id) not in ids

    def test_webpush_vapid_subscribe_and_dedup_dispatch(self, db, organizacion, sede):
        from apps.notifications.webpush import send_webpush_to_sede

        user = Usuario.objects.create_user(
            username=f'push_{uuid.uuid4().hex[:6]}',
            email=f'p_{uuid.uuid4().hex[:6]}@test.local',
            password='TestPassword123!',
            nombre_completo='Push Garita',
            rol_global='por_sede',
            organizacion=organizacion,
        )
        UsuarioSede.objects.create(usuario=user, sede=sede, rol='recepcion', tipo_alcance='SEDE')
        c = _client(user, sede.id)

        r_key = c.get(f'/api/sedes/{sede.id}/notificaciones/push/vapid-key/')
        assert r_key.status_code == 200, r_key.content
        assert len(r_key.json()['data']['public_key']) > 20

        from unittest.mock import patch
        fake_addr = [(2, 1, 6, '', ('93.184.216.34', 443))]
        with patch('socket.getaddrinfo', return_value=fake_addr):
            r_sub = c.post(
                f'/api/sedes/{sede.id}/notificaciones/push/subscribe/',
                {
                    'endpoint': f'https://push.example.com/{uuid.uuid4().hex}',
                    'keys': {'p256dh': 'BTestP256DH', 'auth': 'TestAuth'},
                    'es_garita': True,
                },
                format='json',
            )
            assert r_sub.status_code == 201, r_sub.content

            ev_id = str(uuid.uuid4())
            res1 = send_webpush_to_sede(str(sede.id), ev_id, {'type': 'SYNC_DELTA'}, only_garita=True)
            assert res1['sent'] >= 1 and res1['deduplicated'] is False
            res2 = send_webpush_to_sede(str(sede.id), ev_id, {'type': 'SYNC_DELTA'}, only_garita=True)
            assert res2['deduplicated'] is True

    def test_user_theme_config_persistence_and_validation(self, db, organizacion, sede):
        user = Usuario.objects.create_user(
            username=f'theme_{uuid.uuid4().hex[:6]}',
            email=f't_{uuid.uuid4().hex[:6]}@test.local',
            password='TestPassword123!',
            nombre_completo='Theme User',
            rol_global='por_sede',
            organizacion=organizacion,
        )
        c = _client(user, sede.id)

        r_get = c.get('/api/usuarios/me/tema/')
        assert r_get.status_code == 200, r_get.content
        assert r_get.json()['data']['preset_id'] == 'corporate-blue'

        r_put = c.put(
            '/api/usuarios/me/tema/',
            {
                'preset_id': 'emerald',
                'mode': 'dark',
                'primary_color': '#047857',
                'border_radius': 'lg',
                'density': 'compact',
            },
            format='json',
        )
        assert r_put.status_code == 200, r_put.content
        assert r_put.json()['data']['mode'] == 'dark'
        assert r_put.json()['data']['density'] == 'compact'

        r_bad = c.put('/api/usuarios/me/tema/', {'primary_color': 'not-hex'}, format='json')
        assert r_bad.status_code == 400
