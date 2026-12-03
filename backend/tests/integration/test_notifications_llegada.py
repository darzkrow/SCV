"""
Integration tests for automatic arrival notifications (Check-In & Garita Outbox),
In-App Notification Bell API, Web Push subscriptions, and Reception Acuse workflow.
"""
import uuid
from unittest.mock import patch
import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.badges.models import Carnet
from apps.notifications.models import NotificacionVisita, PushSuscripcion
from apps.notifications.webpush import notificar_llegada_en_sede
from apps.tenants.models import (
    AreaFuncional,
    Departamento,
    Sede,
    SedeUnidad,
    Usuario,
    UsuarioSede,
)
from apps.visitors.models import Visita, Visitante


def _make_user(organizacion, sede, rol='recepcion', nombre=None):
    uid = uuid.uuid4().hex[:6]
    u = Usuario.objects.create_user(
        username=f'{rol}_{uid}',
        email=f'{rol}_{uid}@test.local',
        password='TestPassword123!',
        nombre_completo=nombre or f'Usuario {rol} {uid}',
        rol_global='por_sede',
        organizacion=organizacion,
    )
    UsuarioSede.objects.create(usuario=u, sede=sede, rol=rol, tipo_alcance='SEDE')
    return u


def _client_for(user, sede_id=None):
    c = APIClient()
    tok = str(RefreshToken.for_user(user).access_token)
    kwargs = {'HTTP_AUTHORIZATION': f'Bearer {tok}'}
    if sede_id:
        kwargs['HTTP_X_SEDE_ID'] = str(sede_id)
    c.credentials(**kwargs)
    return c


@pytest.mark.integration
class TestNotificacionLlegadaIntegracionCompleta:
    def test_checkin_triggers_push_bell_acuse_and_visita_serializer(self, db, organizacion, sede):
        rec = _make_user(organizacion, sede, 'recepcion', 'María Recepción')
        anf = _make_user(organizacion, sede, 'anfitrion', 'Carlos Analista')
        c_rec = _client_for(rec, sede.id)
        c_anf = _client_for(anf, sede.id)

        dept = Departamento.objects.create(sede=sede, codigo='TECH', nombre='Tecnología', activo=True)
        area = AreaFuncional.objects.create(
            organizacion=organizacion, codigo='TECH', nombre='Tecnología', naturaleza='DESCONCENTRADA'
        )
        unidad = SedeUnidad.objects.create(
            sede=sede, area=area, nombre_local='Tecnología - Piso 2', piso_ubicacion='P2'
        )
        carnet = Carnet.objects.create(sede=sede, numero='PUSH-01', estado='DISPONIBLE')
        visitante = Visitante.objects.create(
            organizacion=organizacion,
            dni='V-18111222',
            nombre_completo='Elena Gómez',
            telefono_e164='+584141112233',
        )
        visita = Visita.objects.create(
            sede=sede,
            departamento=dept,
            sede_unidad=unidad,
            visitante=visitante,
            estado='PRE_REGISTRADO',
            anfitrion_nombre='Carlos Analista',
            fecha_cita=timezone.localdate(),
        )

        with patch('apps.notifications.webpush.send_webpush_to_unidad') as mock_unidad, \
             patch('apps.notifications.webpush.send_webpush_to_sede') as mock_sede:
            r_in = c_rec.post(
                f'/api/sedes/{sede.id}/visitas/{visita.id}/check-in/',
                {'carnet_id': str(carnet.id)},
                format='multipart',
            )
            assert r_in.status_code == 200, r_in.content
            assert mock_unidad.called
            assert mock_sede.called

        # Idempotency check: calling notificar_llegada_en_sede again does not duplicate
        visita.refresh_from_db()
        notificar_llegada_en_sede(visita)
        assert NotificacionVisita.objects.filter(visita=visita).count() == 1

        # 1. Host lists pending notifications
        r_list = c_anf.get(f'/api/sedes/{sede.id}/notificaciones/llegadas/')
        assert r_list.status_code == 200, r_list.content
        payload = r_list.json()['data']
        assert payload['pending_count'] == 1
        assert len(payload['items']) == 1
        item = payload['items'][0]
        assert item['visita_id'] == str(visita.id)
        assert item['visitante_nombre'] == 'Elena Gómez'
        assert item['estado_acuse'] == 'PENDIENTE'
        assert item['leida'] is False

        # 2. Reception sees notificacion_acuse=PENDIENTE on visita list
        r_vis = c_rec.get(f'/api/sedes/{sede.id}/visitas/')
        assert r_vis.status_code == 200
        vis_rows = r_vis.json()['data']
        row = next(v for v in vis_rows if v['id'] == str(visita.id))
        assert row['notificacion_acuse']['estado_acuse'] == 'PENDIENTE'

        # 3. Host sends acuse EN_CAMINO -> ESPERA -> ATENDIDO
        with patch('apps.notifications.webpush.send_webpush_to_sede') as mock_acuse_push:
            r_acuse1 = c_anf.post(
                f'/api/sedes/{sede.id}/notificaciones/llegadas/{item["id"]}/acuse/',
                {'estado_acuse': 'EN_CAMINO', 'nota_acuse': 'Bajando por ascensor'},
                format='json',
            )
            assert r_acuse1.status_code == 200, r_acuse1.content
            assert r_acuse1.json()['data']['estado_acuse'] == 'EN_CAMINO'
            assert r_acuse1.json()['data']['acuse_por_nombre'] == 'Carlos Analista'
            assert mock_acuse_push.called

        # pending_count drops to 0 after acuse
        r_list2 = c_anf.get(f'/api/sedes/{sede.id}/notificaciones/llegadas/')
        assert r_list2.json()['data']['pending_count'] == 0
        assert r_list2.json()['data']['items'][0]['leida'] is True

        # Update acuse to ATENDIDO
        r_acuse2 = c_anf.post(
            f'/api/sedes/{sede.id}/notificaciones/llegadas/{item["id"]}/acuse/',
            {'estado_acuse': 'ATENDIDO', 'nota_acuse': 'Ya en oficina'},
            format='json',
        )
        assert r_acuse2.status_code == 200

        # 4. Reception sees updated acuse on visita list
        r_vis2 = c_rec.get(f'/api/sedes/{sede.id}/visitas/')
        row2 = next(v for v in r_vis2.json()['data'] if v['id'] == str(visita.id))
        assert row2['notificacion_acuse']['estado_acuse'] == 'ATENDIDO'
        assert row2['notificacion_acuse']['nota_acuse'] == 'Ya en oficina'
        assert row2['notificacion_acuse']['acuse_por_nombre'] == 'Carlos Analista'

    def test_garita_outbox_checkin_creates_notification(self, db, organizacion, sede):
        rec = _make_user(organizacion, sede, 'recepcion', 'Garita Operador')
        c_rec = _client_for(rec, sede.id)

        dept = Departamento.objects.create(sede=sede, codigo='OPS', nombre='Operaciones', activo=True)
        carnet = Carnet.objects.create(sede=sede, numero='GAR-PUSH-1', estado='DISPONIBLE')
        vis_id = str(uuid.uuid4())
        ev_id = str(uuid.uuid4())

        with patch('apps.notifications.webpush.send_webpush_to_unidad'), \
             patch('apps.notifications.webpush.send_webpush_to_sede'):
            r_sync = c_rec.post(
                f'/api/sedes/{sede.id}/sync/outbox/',
                {
                    'eventos': [
                        {
                            'evento_id': ev_id,
                            'tipo_evento': 'CHECK_IN',
                            'timestamp_local': timezone.now().isoformat(),
                            'payload': {
                                'visita_id': vis_id,
                                'cedula': 'V-20555666',
                                'nombre_completo': 'Pedro Offline',
                                'departamento_id': str(dept.id),
                                'carnet_id': str(carnet.id),
                            },
                        }
                    ]
                },
                format='json',
            )
            assert r_sync.status_code == 200, r_sync.content
            assert r_sync.json()['data']['resultados'][0]['estado'] == 'SYNCED'

        notif = NotificacionVisita.objects.filter(visita_id=vis_id).first()
        assert notif is not None
        assert notif.estado_acuse == 'PENDIENTE'
        assert 'PEDRO OFFLINE' in notif.titulo.upper()

    def test_validation_rbac_cross_sede_and_push_subscription(self, db, organizacion, sede):
        sede_otra = Sede.objects.create(
            organizacion=organizacion,
            codigo=f'OTRA-{uuid.uuid4().hex[:4]}',
            nombre='Sede Otra',
            tipo_sede='REGIONAL',
        )
        anf_a = _make_user(organizacion, sede, 'anfitrion', 'Anfitrión A')
        anf_b = _make_user(organizacion, sede_otra, 'anfitrion', 'Anfitrión B')
        c_a = _client_for(anf_a, sede.id)
        c_b = _client_for(anf_b, sede_otra.id)

        dept = Departamento.objects.create(sede=sede, codigo='ADM', nombre='Administración', activo=True)
        visitante = Visitante.objects.create(
            organizacion=organizacion, dni='V-19888777', nombre_completo='Visitante Test'
        )
        visita = Visita.objects.create(
            sede=sede, departamento=dept, visitante=visitante,
            estado='EN_SEDE', anfitrion_nombre='Anfitrión A', fecha_cita=timezone.localdate(),
        )
        notificar_llegada_en_sede(visita)
        notif = NotificacionVisita.objects.filter(visita=visita).first()
        assert notif is not None

        # Invalid estado_acuse -> 400
        r_bad = c_a.post(
            f'/api/sedes/{sede.id}/notificaciones/llegadas/{notif.id}/acuse/',
            {'estado_acuse': 'INVALIDO'},
            format='json',
        )
        assert r_bad.status_code == 400

        # Non-existent notif -> 404
        r_404 = c_a.post(
            f'/api/sedes/{sede.id}/notificaciones/llegadas/{uuid.uuid4()}/acuse/',
            {'estado_acuse': 'EN_CAMINO'},
            format='json',
        )
        assert r_404.status_code == 404

        # Cross-sede isolation -> 403
        r_cross_list = c_b.get(f'/api/sedes/{sede.id}/notificaciones/llegadas/')
        assert r_cross_list.status_code == 403
        r_cross_acuse = c_b.post(
            f'/api/sedes/{sede.id}/notificaciones/llegadas/{notif.id}/acuse/',
            {'estado_acuse': 'EN_CAMINO'},
            format='json',
        )
        assert r_cross_acuse.status_code == 403

        # Push subscription lifecycle
        r_vapid = c_a.get(f'/api/sedes/{sede.id}/notificaciones/push/vapid-key/')
        assert r_vapid.status_code == 200
        assert 'public_key' in r_vapid.json()['data']

        endpoint = f'https://push.example.com/{uuid.uuid4().hex}'
        with patch('socket.getaddrinfo', return_value=[(2, 1, 6, '', ('93.184.216.34', 443))]):
            r_sub = c_a.post(
                f'/api/sedes/{sede.id}/notificaciones/push/subscribe/',
                {'endpoint': endpoint, 'keys': {'p256dh': 'key_p256dh', 'auth': 'key_auth'}},
                format='json',
            )
            assert r_sub.status_code == 201
        assert PushSuscripcion.objects.filter(endpoint=endpoint, activa=True).exists()

        r_unsub = c_a.post(
            f'/api/sedes/{sede.id}/notificaciones/push/unsubscribe/',
            {'endpoint': endpoint},
            format='json',
        )
        assert r_unsub.status_code == 200
        assert PushSuscripcion.objects.filter(endpoint=endpoint, activa=False).exists()
