"""
Integration tests verifying end-to-end backend-frontend workflow contracts:
- Novedades QR validation (per-sede & global)
- CheckOut sin_carnet vehicular releasing Estacionamiento (hora_liberacion)
- SalidaGrupalView & OutboxSyncView INCIDENCIA_CARNET multi-occupant + parking release
- UsuarioSedeViewSet partial_update for permisos_extra / permisos_denegados without rol
"""
import uuid
import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.tenants.models import Departamento, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita


def _client_for(user, sede_id=None):
    c = APIClient()
    refresh = RefreshToken.for_user(user)
    headers = {'HTTP_AUTHORIZATION': f'Bearer {refresh.access_token}'}
    if sede_id:
        headers['HTTP_X_SEDE_ID'] = str(sede_id)
    c.credentials(**headers)
    return c


def _make_user(organizacion, sede, rol_sede='recepcion', rol_global='por_sede'):
    suffix = uuid.uuid4().hex[:8]
    u = Usuario.objects.create_user(
        username=f'wf_{rol_sede}_{suffix}',
        email=f'wf_{suffix}@example.com',
        password='TestPassword123!',
        nombre_completo=f'Operador {rol_sede}',
        rol_global=rol_global,
        organizacion=organizacion,
    )
    if sede:
        UsuarioSede.objects.create(usuario=u, sede=sede, rol=rol_sede)
    return u


@pytest.mark.integration
class TestWorkflowContracts:
    def test_novedades_qr_validation_folio_only(self, db, organizacion, sede, sede2):
        seg = _make_user(organizacion, sede, 'seguridad')
        adm = _make_user(organizacion, sede, 'admin_sede')
        c_seg = _client_for(seg, sede.id)
        c_adm = _client_for(adm, sede.id)

        r_open = c_seg.post(f'/api/sedes/{sede.id}/novedades/turnos/', {'guardia_id': ''}, format='json')
        assert r_open.status_code == 201
        turno = r_open.json()['data']
        folio = turno['numero_folio']

        r_close = c_adm.post(f'/api/sedes/{sede.id}/novedades/turnos/{turno["id"]}/cerrar/', {'supervisor_id': ''}, format='json')
        assert r_close.status_code == 200

        r_val = c_seg.get(f'/api/sedes/{sede.id}/novedades/validate/{folio}/')
        assert r_val.status_code == 200, r_val.content
        body = r_val.json()
        assert body['valid'] is True
        assert body['data']['turno']['numero_folio'] == folio

        # Anónimo sin token -> 401
        r_anon = APIClient().get(f'/api/sedes/{sede.id}/novedades/validate/{folio}/')
        assert r_anon.status_code == 401

        # Usuario de otra sede sin token -> 403
        otro_seg = _make_user(organizacion, sede2, 'seguridad')
        r_cross = _client_for(otro_seg, sede2.id).get(f'/api/sedes/{sede.id}/novedades/validate/{folio}/')
        assert r_cross.status_code == 403

    def test_checkout_sin_carnet_vehicular_releases_estacionamiento(self, db, organizacion, sede):
        rec = _make_user(organizacion, sede, 'recepcion')
        c_rec = _client_for(rec, sede.id)
        dept = Departamento.objects.create(sede=sede, nombre='Logística', activo=True)
        vis = Visitante.objects.create(
            organizacion=organizacion, dni='V-15111222', nombre_completo='Conductor Prueba', telefono_e164='+584141112233'
        )
        visita = Visita.objects.create(
            sede=sede,
            departamento=dept,
            visitante=vis,
            estado='EN_INSTALACIONES',
            tipo_ingreso='VEHICULAR',
            placa_vehiculo='XYZ-123',
            fecha_cita=timezone.localdate(),
            hora_entrada=timezone.now(),
        )
        est = Estacionamiento.objects.create(
            sede=sede,
            visita=visita,
            placa='XYZ-123',
            marca_modelo='Toyota',
            color='Blanco',
            zona='VISITAS',
            nivel='PB',
            plaza_numero='A-01',
            estado='OCUPADO',
        )

        r_out = c_rec.post(
            f'/api/sedes/{sede.id}/visitas/{visita.id}/check-out/',
            {'estado_carnet': 'DEVUELTO'},
            format='json',
        )
        assert r_out.status_code == 200, r_out.content
        est.refresh_from_db()
        assert est.estado == 'LIBERADO'
        assert est.hora_liberacion is not None

    def test_salida_grupal_y_outbox_incidencia_multi_ocupante(self, db, organizacion, sede):
        rec = _make_user(organizacion, sede, 'recepcion')
        c_rec = _client_for(rec, sede.id)
        dept = Departamento.objects.create(sede=sede, nombre='Presidencia', activo=True)

        c1 = Carnet.objects.create(sede=sede, numero='G-001', estado='ASIGNADO')
        c2 = Carnet.objects.create(sede=sede, numero='G-002', estado='ASIGNADO')
        v1_p = Visitante.objects.create(organizacion=organizacion, dni='V-11111111', nombre_completo='Ocupante Uno', telefono_e164='+584141111111')
        v2_p = Visitante.objects.create(organizacion=organizacion, dni='V-22222222', nombre_completo='Ocupante Dos', telefono_e164='+584142222222')

        v1 = Visita.objects.create(
            sede=sede, departamento=dept, visitante=v1_p, carnet=c1,
            estado='EN_INSTALACIONES', tipo_ingreso='VEHICULAR', placa_vehiculo='GRP-01',
            fecha_cita=timezone.localdate(), hora_entrada=timezone.now(),
        )
        v2 = Visita.objects.create(
            sede=sede, departamento=dept, visitante=v2_p, carnet=c2,
            estado='EN_INSTALACIONES', tipo_ingreso='VEHICULAR', placa_vehiculo='GRP-01',
            fecha_cita=timezone.localdate(), hora_entrada=timezone.now(),
        )
        est = Estacionamiento.objects.create(
            sede=sede, visita=v1, placa='GRP-01', marca_modelo='Ford', color='Gris',
            zona='VISITAS', nivel='PB', plaza_numero='B-02', estado='OCUPADO',
        )

        r_sync = c_rec.post(
            f'/api/sedes/{sede.id}/sync/outbox/',
            {
                'eventos': [
                    {
                        'evento_id': str(uuid.uuid4()),
                        'tipo_evento': 'INCIDENCIA_CARNET',
                        'timestamp_local': timezone.now().isoformat(),
                        'payload': {'visita_ids': [str(v1.id), str(v2.id)], 'visita_id': str(v1.id)},
                    }
                ]
            },
            format='json',
        )
        assert r_sync.status_code == 200, r_sync.content
        v1.refresh_from_db()
        v2.refresh_from_db()
        c1.refresh_from_db()
        c2.refresh_from_db()
        est.refresh_from_db()

        assert v1.estado == 'FINALIZADA'
        assert v2.estado == 'FINALIZADA'
        assert c1.estado == 'EXTRAVIADO'
        assert c2.estado == 'EXTRAVIADO'
        assert est.estado == 'LIBERADO'

    def test_usuario_sede_partial_update_permisos_sin_rol(self, db, organizacion, sede):
        super_adm = _make_user(organizacion, None, rol_sede='admin_sede', rol_global='super_admin')
        operador = _make_user(organizacion, sede, rol_sede='recepcion')
        us = UsuarioSede.objects.get(usuario=operador, sede=sede)

        c_sup = _client_for(super_adm)
        r_patch = c_sup.patch(
            f'/api/usuarios/{operador.id}/sedes/{us.id}/',
            {'permisos_extra': ['carnets.crear'], 'permisos_denegados': ['visitantes.checkout']},
            format='json',
        )
        assert r_patch.status_code == 200, r_patch.content
        us.refresh_from_db()
        assert us.rol == 'recepcion'
        assert us.permisos_extra == ['carnets.crear']
        assert us.permisos_denegados == ['visitantes.checkout']

        # admin_sede NO puede escalar permisos_extra -> 403
        adm = _make_user(organizacion, sede, rol_sede='admin_sede')
        r_adm = _client_for(adm, sede.id).patch(
            f'/api/usuarios/{operador.id}/sedes/{us.id}/',
            {'permisos_extra': ['auditoria.integridad']},
            format='json',
        )
        assert r_adm.status_code == 403

        # Tipo inválido -> 400
        r_bad = c_sup.patch(
            f'/api/usuarios/{operador.id}/sedes/{us.id}/',
            {'permisos_extra': 123},
            format='json',
        )
        assert r_bad.status_code == 400

    def test_salida_grupal_directa_releases_estacionamiento(self, db, organizacion, sede):
        rec = _make_user(organizacion, sede, 'recepcion')
        c_rec = _client_for(rec, sede.id)
        dept = Departamento.objects.create(sede=sede, nombre='Operaciones', activo=True)
        carnet = Carnet.objects.create(sede=sede, numero='SG-001', estado='ASIGNADO')
        vis = Visitante.objects.create(organizacion=organizacion, dni='V-18888777', nombre_completo='Grupal Uno', telefono_e164='+584148887777')
        visita = Visita.objects.create(
            sede=sede, departamento=dept, visitante=vis, carnet=carnet,
            estado='EN_INSTALACIONES', tipo_ingreso='VEHICULAR', placa_vehiculo='SAL-999',
            fecha_cita=timezone.localdate(), hora_entrada=timezone.now(),
        )
        est = Estacionamiento.objects.create(
            sede=sede, visita=visita, placa='SAL-999', marca_modelo='Chevrolet', color='Negro',
            zona='VISITAS', nivel='PB', plaza_numero='C-03', estado='OCUPADO',
        )
        r_sg = c_rec.post(
            f'/api/sedes/{sede.id}/visitas/salida-grupal/',
            {'visita_ids': [str(visita.id)]},
            format='json',
        )
        assert r_sg.status_code == 200, r_sg.content
        est.refresh_from_db()
        carnet.refresh_from_db()
        assert est.estado == 'LIBERADO'
        assert est.hora_liberacion is not None
        assert carnet.estado == 'DISPONIBLE'

    def test_org_config_restricts_non_super_admin_and_encrypts_api_keys(self, db, organizacion, sede):
        rec = _make_user(organizacion, sede, 'recepcion')
        r_rec = _client_for(rec, sede.id).get('/api/organizacion/config/')
        assert r_rec.status_code == 403

        sup = _make_user(organizacion, None, 'admin_sede', rol_global='super_admin')
        c_sup = _client_for(sup)
        r_patch = c_sup.patch(
            '/api/organizacion/config/',
            {'api_keys_externas': {'cedula_ve': 'SECRET_TOKEN_123456'}},
            format='json',
        )
        assert r_patch.status_code == 200, r_patch.content
        r_get = c_sup.get('/api/organizacion/config/')
        assert r_get.status_code == 200
        assert r_get.json()['api_keys_externas']['cedula_ve'] == 'enc:****'

    def test_reportes_metricas_global_y_sede(self, db, organizacion, sede, sede2):
        sup = _make_user(organizacion, None, 'admin_sede', rol_global='super_admin')
        dept = Departamento.objects.create(sede=sede, nombre='Tecnología', activo=True)
        vis = Visitante.objects.create(organizacion=organizacion, dni='V-19123456', nombre_completo='Métrica Test', telefono_e164='+584141234567')
        Visita.objects.create(
            sede=sede, departamento=dept, visitante=vis,
            estado='EN_INSTALACIONES', tipo_ingreso='VEHICULAR',
            fecha_cita=timezone.localdate(), hora_entrada=timezone.now(),
        )
        c_sup = _client_for(sup, sede.id)
        for alcance in ('GLOBAL', 'SEDE'):
            for periodo in ('HOY', 'SEMANA', 'MES'):
                r = c_sup.get(f'/api/sedes/{sede.id}/reportes/metricas/?alcance={alcance}&periodo={periodo}')
                assert r.status_code == 200, r.content
                data = r.json()['data']
                assert data['kpis']['total'] >= 1
                assert len(data['hourly']) == 11
                assert len(data['por_sede']) >= 1

    def test_custom_error_pages_html_and_json(self, db):
        from pathlib import Path
        from django.conf import settings
        from django.test import RequestFactory
        from config.error_views import custom_400, custom_403, custom_404, custom_500

        rf = RequestFactory()
        templates_dir = Path(settings.BASE_DIR) / 'templates'
        assert 'DarzKrow Tech' in (templates_dir / 'errors' / 'base_error.html').read_text(encoding='utf-8')

        for fn, code in ((custom_400, 400), (custom_403, 403), (custom_404, 404), (custom_500, 500)):
            tpl_text = (templates_dir / f'{code}.html').read_text(encoding='utf-8')
            assert str(code) in tpl_text

            req_html = rf.get('/ruta-inexistente/')
            resp_html = fn(req_html)
            assert resp_html.status_code == code
            assert resp_html['Content-Type'].startswith('text/html')

            req_api = rf.get('/api/ruta-inexistente/')
            resp_api = fn(req_api)
            assert resp_api.status_code == code
            assert resp_api['Content-Type'].startswith('application/json')

    def test_notificacion_llegada_automatica_y_acuse(self, db, organizacion, sede):
        from apps.notifications.models import NotificacionVisita
        rec = _make_user(organizacion, sede, 'recepcion')
        anf = _make_user(organizacion, sede, 'anfitrion')
        c_rec = _client_for(rec, sede.id)
        c_anf = _client_for(anf, sede.id)

        dept = Departamento.objects.create(sede=sede, nombre='Talento Humano', activo=True)
        carnet = Carnet.objects.create(sede=sede, numero='N-001', estado='DISPONIBLE')
        vis = Visitante.objects.create(
            organizacion=organizacion, dni='V-17654321', nombre_completo='Visitante Notif', telefono_e164='+584147654321'
        )
        visita = Visita.objects.create(
            sede=sede, departamento=dept, visitante=vis,
            estado='PRE_REGISTRADO', anfitrion_nombre='Analista TH',
            fecha_cita=timezone.localdate(),
        )

        r_in = c_rec.post(
            f'/api/sedes/{sede.id}/visitas/{visita.id}/check-in/',
            {'carnet_id': str(carnet.id)},
            format='multipart',
        )
        assert r_in.status_code == 200, r_in.content

        r_list = c_anf.get(f'/api/sedes/{sede.id}/notificaciones/llegadas/')
        assert r_list.status_code == 200, r_list.content
        items = r_list.json()['data']['items']
        assert len(items) == 1
        assert items[0]['estado_acuse'] == 'PENDIENTE'

        r_acuse = c_anf.post(
            f'/api/sedes/{sede.id}/notificaciones/llegadas/{items[0]["id"]}/acuse/',
            {'estado_acuse': 'EN_CAMINO', 'nota_acuse': 'Subiendo a recepción'},
            format='json',
        )
        assert r_acuse.status_code == 200, r_acuse.content
        notif = NotificacionVisita.objects.get(id=items[0]['id'])
        assert notif.estado_acuse == 'EN_CAMINO'
        assert notif.nota_acuse == 'Subiendo a recepción'

    def test_crear_usuario_con_perfil_oficina_y_jefe_inmediato_anfitrion(self, db, organizacion, sede):
        from apps.tenants.models import AreaFuncional, SedeUnidad, UsuarioSede
        admin = Usuario.objects.create_user(
            username=f'sadmin_{uuid.uuid4().hex[:6]}',
            email=f'sadmin_{uuid.uuid4().hex[:6]}@test.local',
            password='TestPassword123!',
            nombre_completo='Super Admin',
            rol_global='super_admin',
            organizacion=organizacion,
        )
        c_admin = _client_for(admin, sede.id)
        dept = Departamento.objects.create(sede=sede, codigo='VP', nombre='Vicepresidencia', activo=True)
        area = AreaFuncional.objects.create(
            organizacion=organizacion, codigo='VP', nombre='Vicepresidencia', naturaleza='DESCONCENTRADA'
        )
        unidad = SedeUnidad.objects.create(
            sede=sede, area=area, nombre_local='Vicepresidencia - Piso 4', piso_ubicacion='P4'
        )

        # 1. Crear Jefe (Vicepresidente)
        r_jefe = c_admin.post(
            '/api/usuarios/',
            {
                'username': f'vp_{uuid.uuid4().hex[:6]}',
                'email': f'vp_{uuid.uuid4().hex[:6]}@test.local',
                'nombre_completo': 'Dra. Carmen Mendoza',
                'cargo': 'Vicepresidenta Ejecutiva',
                'rol_global': 'por_sede',
                'password': 'TestPassword123!',
                'sedes': [{'sede_id': str(sede.id), 'rol': 'anfitrion', 'sede_unidad_id': str(unidad.id)}],
            },
            format='json',
        )
        assert r_jefe.status_code == 201, r_jefe.content
        jefe_id = r_jefe.json()['data']['id']

        # 2. Crear Asistente con perfil anfitrion, oficina en sede principal y jefe_inmediato
        asist_username = f'asist_{uuid.uuid4().hex[:6]}'
        r_asist = c_admin.post(
            '/api/usuarios/',
            {
                'username': asist_username,
                'email': f'{asist_username}@test.local',
                'nombre_completo': 'Laura Asistente',
                'cargo': 'Asistente de Vicepresidencia',
                'jefe_inmediato': jefe_id,
                'rol_global': 'por_sede',
                'departamento': str(dept.id),
                'password': 'TestPassword123!',
                'sedes': [{'sede_id': str(sede.id), 'rol': 'anfitrion', 'sede_unidad_id': str(unidad.id)}],
            },
            format='json',
        )
        assert r_asist.status_code == 201, r_asist.content
        asist_data = r_asist.json()['data']
        assert asist_data['cargo'] == 'Asistente de Vicepresidencia'
        assert asist_data['jefe_inmediato_nombre'] == 'Dra. Carmen Mendoza'
        assert asist_data['sedes_asignadas'][0]['rol'] == 'anfitrion'
        assert asist_data['sedes_asignadas'][0]['sede_unidad_id'] == str(unidad.id)

        us = UsuarioSede.objects.get(usuario_id=asist_data['id'], sede=sede)
        assert us.sede_unidad_id == unidad.id
        assert us.tipo_alcance == 'OFICINA_LOCAL'

        # 3. Al pre-registrar sin anfitrion_nombre explícito, usa al Jefe Inmediato como Anfitrión
        asist_user = Usuario.objects.get(id=asist_data['id'])
        c_asist = _client_for(asist_user, sede.id)
        r_pre = c_asist.post(
            f'/api/sedes/{sede.id}/visitas/pre-registro/',
            {
                'dni': 'V-16222333',
                'nombre_completo': 'Visitante VP',
                'telefono_e164': '+584142223344',
                'consentimiento_datos': True,
                'departamento': str(dept.id),
                'sede_unidad': str(unidad.id),
                'fecha_cita': str(timezone.localdate()),
            },
            format='json',
        )
        assert r_pre.status_code == 201, r_pre.content
        vis_creada = Visita.objects.get(sede=sede, visitante__dni='V-16222333')
        assert vis_creada.anfitrion_nombre == 'Dra. Carmen Mendoza'

    def test_celery_beat_tasks_execute_without_field_errors(self, db, organizacion, sede):
        from datetime import timedelta
        from apps.visitors.tasks import purge_visitor_photos
        from apps.audit.tasks import purge_old_audit_logs, verify_audit_integrity
        from apps.audit.models import Auditoria
        from apps.parking.models import PuestoEstacionamiento, ReservaPuesto, ZonaEstacionamiento
        from apps.parking.tasks import expire_parking_reservations, check_parking_overstay
        from apps.novedades.tasks import rotar_hmac_keys

        # Crear reserva vencida + puesto ocupado para ejercitar el update real de estado_actual
        zona = ZonaEstacionamiento.objects.create(sede=sede, nombre='Zona A')
        puesto = PuestoEstacionamiento.objects.create(
            zona=zona, numero='T-01', estado_actual='OCUPADO'
        )
        vis = Visitante.objects.create(organizacion=organizacion, dni='V-15000111', nombre_completo='Test Park')
        dept = Departamento.objects.create(sede=sede, codigo='PK', nombre='Parking', activo=True)
        visita = Visita.objects.create(
            sede=sede, departamento=dept, visitante=vis, estado='EN_SEDE',
            anfitrion_nombre='Admin', fecha_cita=timezone.localdate(),
        )
        past = timezone.now() - timedelta(hours=2)
        reserva = ReservaPuesto.objects.create(
            visita=visita, puesto=puesto, fecha_reserva=past - timedelta(hours=1),
            hora_inicio=past - timedelta(hours=1), hora_fin=past, estado='OCUPADO',
        )
        Auditoria.objects.create(
            sede=sede, username='test', rol='admin_sede', accion='TEST',
            entidad='Visita', entidad_id=str(visita.id), ip_origen='127.0.0.1',
        )

        assert isinstance(purge_visitor_photos(), dict)
        assert isinstance(purge_old_audit_logs(), dict)
        res_int = verify_audit_integrity()
        assert res_int['sedes_checked'] >= 1
        assert res_int['total_checked'] >= 1
        res_exp = expire_parking_reservations()
        assert res_exp['expired'] >= 1
        puesto.refresh_from_db()
        reserva.refresh_from_db()
        assert reserva.estado == 'LIBERADO'
        assert puesto.estado_actual == 'DISPONIBLE'
        assert isinstance(check_parking_overstay(), dict)
        assert isinstance(rotar_hmac_keys(), dict)

    def test_security_hardening_reset_password_and_query_param_validation(self, db, organizacion, sede):
        super_u = Usuario.objects.create_user(
            username=f'sa_{uuid.uuid4().hex[:6]}',
            email=f'sa_{uuid.uuid4().hex[:6]}@test.local',
            password='SuperStrongPassword123!',
            nombre_completo='Super Admin',
            rol_global='super_admin',
            organizacion=organizacion,
        )
        UsuarioSede.objects.create(usuario=super_u, sede=sede, rol='admin_sede')
        adm_sede = _make_user(organizacion, sede, 'admin_sede')
        rec = _make_user(organizacion, sede, 'recepcion')
        c_adm = _client_for(adm_sede, sede.id)
        c_sa = _client_for(super_u, sede.id)

        # admin_sede NO puede resetear contraseña de super_admin (403)
        r_esc = c_adm.post(
            f'/api/usuarios/{super_u.id}/reset-password/',
            {'new_password': 'AnotherStrongPassword123!'},
            format='json',
        )
        assert r_esc.status_code == 403

        # Contraseña débil rechazada por AUTH_PASSWORD_VALIDATORS (400)
        r_weak = c_adm.post(
            f'/api/usuarios/{rec.id}/reset-password/',
            {'new_password': '12345678'},
            format='json',
        )
        assert r_weak.status_code == 400

        # Query params inválidos devuelven 400 en lugar de 500
        assert c_sa.get('/api/usuarios/?page=abc').status_code == 400
        assert c_sa.get('/api/usuarios/?page=-1').status_code == 400
        assert c_sa.get(f'/api/sedes/{sede.id}/auditoria/?page=abc').status_code == 400
        assert c_sa.get(f'/api/sedes/{sede.id}/auditoria/?ip_origen=not-an-ip').status_code == 400
        assert c_sa.get(f'/api/sedes/{sede.id}/novedades/turnos/?page=0').status_code == 400

    def test_throttle_fail_open_login_rate_ssrf_push_and_svg_foreign_object(self, db, organizacion, sede):
        from unittest.mock import patch
        from rest_framework.test import APIRequestFactory
        from apps.core.throttles import LoginRateThrottle
        from apps.tenants.views_auth import CustomLoginView
        from apps.branding.validators import SVG_ALLOWED_TAGS

        assert LoginRateThrottle in CustomLoginView.throttle_classes
        assert 'foreignObject' not in SVG_ALLOWED_TAGS

        # RedisThrottleBase fail-open cuando cache.get retorna None (Redis caído)
        rf = APIRequestFactory()
        req = rf.post('/api/auth/login/', {'username': 'u1'}, format='json')
        req.data = {'username': 'u1'}
        thr = LoginRateThrottle()
        with patch('apps.core.throttles.cache.get', return_value=None):
            assert thr.allow_request(req, None) is True

        # wait() no falla en LocMemCache sin .ttl()
        thr.throttled_key = 'k_test'
        assert isinstance(thr.wait(), int)

        # PushSubscribeView bloquea endpoints internos/HTTP (anti-SSRF)
        anf = _make_user(organizacion, sede, 'anfitrion')
        c_anf = _client_for(anf, sede.id)
        for bad_ep in [
            'http://push.example.test/sub',
            'https://127.0.0.1/sub',
            'https://169.254.169.254/latest/meta-data/',
            'https://backend/api/internal',
        ]:
            r_bad = c_anf.post(
                f'/api/sedes/{sede.id}/notificaciones/push/subscribe/',
                {'endpoint': bad_ep, 'keys': {'p256dh': 'k1', 'auth': 'k2'}},
                format='json',
            )
            assert r_bad.status_code == 400, (bad_ep, r_bad.content)

    def test_ultra_strict_privilege_scoping_outbox_limit_and_path_traversal(self, db, organizacion, sede):
        from apps.core.services.image_service import descifrar_foto
        from apps.notifications.models import PushSuscripcion
        from apps.notifications.webpush import _dispatch_to_subscriptions, is_safe_push_endpoint
        from apps.tenants.models import Sede

        sede_b = Sede.objects.create(
            organizacion=organizacion, codigo=f'SB-{uuid.uuid4().hex[:4]}', nombre='Sede B', tipo_sede='REGIONAL'
        )
        adm_a = _make_user(organizacion, sede, 'admin_sede')
        target = _make_user(organizacion, sede, 'recepcion')
        UsuarioSede.objects.create(usuario=target, sede=sede_b, rol='recepcion')
        c_adm_a = _client_for(adm_a, sede.id)

        # 1. admin_sede NO puede escalar is_staff=True (403)
        r_staff = c_adm_a.patch(f'/api/usuarios/{adm_a.id}/', {'is_staff': True}, format='json')
        assert r_staff.status_code == 403

        # 2. UsuarioCreateSerializer aplica validate_password (400 en contraseña débil)
        sa = Usuario.objects.create_user(
            username=f'sa2_{uuid.uuid4().hex[:6]}', email=f'sa2_{uuid.uuid4().hex[:6]}@test.local',
            password='SuperStrongPassword123!', nombre_completo='SA2', rol_global='super_admin', organizacion=organizacion,
        )
        c_sa = _client_for(sa, sede.id)
        r_weak_create = c_sa.post(
            '/api/usuarios/',
            {
                'username': f'wk_{uuid.uuid4().hex[:6]}',
                'email': f'wk_{uuid.uuid4().hex[:6]}@test.local',
                'nombre_completo': 'Weak User',
                'rol_global': 'por_sede',
                'password': '123',
            },
            format='json',
        )
        assert r_weak_create.status_code == 400

        # 3. admin_sede A al editar sedes en A NO borra asignación en B
        r_upd = c_adm_a.patch(
            f'/api/usuarios/{target.id}/',
            {'sedes': [{'sede_id': str(sede.id), 'rol': 'anfitrion'}]},
            format='json',
        )
        assert r_upd.status_code == 200, r_upd.content
        assert UsuarioSede.objects.filter(usuario=target, sede=sede, rol='anfitrion').exists()
        assert UsuarioSede.objects.filter(usuario=target, sede=sede_b, rol='recepcion').exists()

        # 4. SSRF fail-closed en DNS inexistente y re-validación en _dispatch_to_subscriptions
        assert is_safe_push_endpoint('https://nonexistent.invalid.tld/push') is False
        bad_sub = PushSuscripcion.objects.create(
            usuario=target, sede=sede, endpoint='https://127.0.0.1/evil', p256dh='k1', auth='k2', activa=True
        )
        res_push = _dispatch_to_subscriptions([bad_sub], f'ev-{uuid.uuid4().hex}', {'type': 'TEST'})
        assert res_push['sent'] == 0 and res_push['failed'] == 1

        # 5. OutboxSyncView limita lotes > 200 eventos (400)
        r_dos = c_sa.post(f'/api/sedes/{sede.id}/sync/outbox/', {'eventos': [{}] * 201}, format='json')
        assert r_dos.status_code == 400

        # 6. descifrar_foto bloquea Path Traversal
        with pytest.raises(ValueError, match='fuera del directorio permitido'):
            descifrar_foto('../../etc/passwd', str(target.id))

    def test_xss_bleach_foto_idor_org_access_and_aes_fail_closed(self, db, organizacion, sede):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from apps.core.crypto import AESGCMCryptoService
        from apps.novedades.serializers import EntradaNovedadSerializer
        from apps.tenants.models import Organizacion, Sede

        # 1. XSS en EntradaNovedadSerializer y EntradaNovedadCreateSerializer
        ser = EntradaNovedadSerializer()
        dirty = '<p>Hola</p><img src=x onerror=alert(1)><svg onload=alert(1)><b>OK</b>'
        cleaned = ser._sanitize_rich_html(dirty)
        assert 'onerror' not in cleaned and '<img' not in cleaned and '<svg' not in cleaned
        assert '<p>Hola</p>' in cleaned and '<b>OK</b>' in cleaned

        from apps.novedades.serializers import EntradaNovedadCreateSerializer
        create_ser = EntradaNovedadCreateSerializer()
        cleaned_create = create_ser.validate_descripcion('<p>Entrada válida de prueba</p><img src=x onerror=alert(1)>')
        assert 'onerror' not in cleaned_create and '<img' not in cleaned_create

        # 1b. End-to-end POST y PATCH (Fe de Erratas) en /novedades/entradas/ sanitizan HTML
        seg = _make_user(organizacion, sede, 'seguridad')
        c_seg = _client_for(seg, sede.id)
        r_turno = c_seg.post(f'/api/sedes/{sede.id}/novedades/turnos/', {}, format='json')
        assert r_turno.status_code == 201, r_turno.content
        r_ent = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/entradas/',
            {
                'tipo': 'ronda',
                'severidad': 'info',
                'descripcion': '<p>Ronda normal sin novedad</p><svg onload=alert(1)>',
                'acciones_tomadas': '<b>Verificado</b><img src=x onerror=alert(2)>',
            },
            format='multipart',
        )
        assert r_ent.status_code == 201, r_ent.content
        ent_id = r_ent.json()['data']['id']
        assert '<svg' not in r_ent.json()['data']['descripcion']
        assert 'onerror' not in r_ent.json()['data']['acciones_tomadas']

        r_fe = c_seg.patch(
            f'/api/sedes/{sede.id}/novedades/entradas/{ent_id}/',
            {
                'descripcion': '<p>Corrección oficial de ronda</p><img src=x onerror=alert(3)>',
                'motivo': 'Ajuste de texto<script>alert(4)</script>',
            },
            format='json',
        )
        assert r_fe.status_code == 201, r_fe.content
        assert '<img' not in r_fe.json()['data']['descripcion']
        assert '<script' not in r_fe.json()['data']['descripcion']

        # 2. IDOR en FotoVisitanteView.post (otra organización -> 404) & OrganizacionInfoView (400 / 403)
        otra_org = Organizacion.objects.create(nombre='Org Externa', rif='J-99999999-9', activa=True)
        otra_sede = Sede.objects.create(organizacion=otra_org, codigo='EXT-01', nombre='Sede Ext', tipo_sede='PRINCIPAL')
        vis_ext = Visitante.objects.create(organizacion=otra_org, dni='V-99111222', nombre_completo='Externo')
        rec = _make_user(organizacion, sede, 'recepcion')
        c_rec = _client_for(rec, sede.id)

        fake_img = SimpleUploadedFile('foto.png', b'\x89PNG\r\n\x1a\n', content_type='image/png')
        r_idor = c_rec.post(f'/api/sedes/{sede.id}/visitantes/{vis_ext.id}/foto/', {'foto': fake_img}, format='multipart')
        assert r_idor.status_code == 404

        c_rec_org = _client_for(rec)
        assert c_rec_org.get('/api/organizacion/', HTTP_X_SEDE_ID='not-a-uuid').status_code == 400
        assert c_rec_org.get('/api/organizacion/', HTTP_X_SEDE_ID=str(otra_sede.id)).status_code == 403

        # 3. AESGCMCryptoService.get_key fail-closed si DEBUG=False y clave inválida
        with override_settings(DEBUG=False, FOTOS_ENCRYPTION_KEY=''):
            with pytest.raises(RuntimeError):
                AESGCMCryptoService.get_key()

    def test_ficherobyte_db_webp_upload_download_and_purge(self, db, organizacion, sede):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.core.models import FicheroByte
        from apps.visitors.tasks import purge_visitor_photos

        rec = _make_user(organizacion, sede, 'recepcion')
        c_rec = _client_for(rec, sede.id)
        dept = Departamento.objects.create(sede=sede, codigo='FB', nombre='Fichero', activo=True)
        vis = Visitante.objects.create(organizacion=organizacion, dni='V-88111222', nombre_completo='Foto DB')
        Visita.objects.create(
            sede=sede, departamento=dept, visitante=vis, estado='EN_SEDE',
            anfitrion_nombre='Recep', fecha_cita=timezone.localdate(),
        )

        # Subir PNG válido >= 100x100 -> convierte a WebP y guarda en tabla ficherobyte
        buf = io.BytesIO()
        Image.new('RGB', (160, 160), color=(30, 120, 200)).save(buf, format='PNG')
        png_file = SimpleUploadedFile('avatar.png', buf.getvalue(), content_type='image/png')
        r_up = c_rec.post(f'/api/sedes/{sede.id}/visitantes/{vis.id}/foto/', {'foto': png_file}, format='multipart')
        assert r_up.status_code == 200, r_up.content

        vis.refresh_from_db()
        assert vis.foto_storage_path.startswith('db://ficherobyte/')
        fb = FicheroByte.objects.get(entidad_tipo='visitante_foto', entidad_id=vis.id)
        assert fb.mime_type == 'image/webp'

        # Descarga devuelve WebP descifrado desde ficherobyte
        r_get = c_rec.get(f'/api/sedes/{sede.id}/visitantes/{vis.id}/foto/')
        assert r_get.status_code == 200
        assert r_get['Content-Type'] == 'image/webp'
        body = b''.join(r_get.streaming_content)
        assert body[:4] == b'RIFF' and body[8:12] == b'WEBP'

        # Purga elimina la fila de ficherobyte
        vis.foto_actualizada_en = timezone.now() - timezone.timedelta(days=400)
        vis.save(update_fields=['foto_actualizada_en'])
        res_purge = purge_visitor_photos()
        assert res_purge['purged'] >= 1
        assert not FicheroByte.objects.filter(id=fb.id).exists()

    def test_novedades_adjunto_ficherobyte_url_download_ownership_and_purge(self, db, organizacion, sede):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.core.models import FicheroByte
        from apps.core.services.image_service import descifrar_foto
        from apps.novedades.models import EntradaNovedad
        from apps.novedades.tasks import purga_novedades_retencion
        from apps.tenants.models import Sede

        seg = _make_user(organizacion, sede, 'seguridad')
        c_seg = _client_for(seg, sede.id)
        sede_b = Sede.objects.create(
            organizacion=organizacion, codigo=f'SB2-{uuid.uuid4().hex[:4]}', nombre='Sede B2', tipo_sede='REGIONAL'
        )
        seg_b = _make_user(organizacion, sede_b, 'seguridad')
        c_seg_b = _client_for(seg_b, sede_b.id)

        assert c_seg.post(f'/api/sedes/{sede.id}/novedades/turnos/', {}, format='json').status_code == 201
        buf = io.BytesIO()
        Image.new('RGB', (140, 140), color=(200, 80, 30)).save(buf, format='PNG')
        png_adj = SimpleUploadedFile('evidencia.png', buf.getvalue(), content_type='image/png')

        r_ent = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/entradas/',
            {
                'tipo': 'ronda',
                'severidad': 'info',
                'descripcion': 'Ronda con evidencia fotográfica adjunta.',
                'adjuntos': [png_adj],
            },
            format='multipart',
        )
        assert r_ent.status_code == 201, r_ent.content
        ent_data = r_ent.json()['data']
        adj = ent_data['adjuntos'][0]
        assert adj['mime_type'] == 'image/webp'
        assert adj['url'] == f"/api/sedes/{sede.id}/novedades/adjuntos/{adj['id']}/"

        fb = FicheroByte.objects.get(entidad_tipo='novedad_adjunto', entidad_id=ent_data['id'])
        assert adj['tamano_bytes'] == fb.tamano_bytes

        # Descarga autenticada devuelve WebP; otra sede recibe 403
        r_dl = c_seg.get(adj['url'])
        assert r_dl.status_code == 200
        assert r_dl['Content-Type'] == 'image/webp'
        body = b''.join(r_dl.streaming_content)
        assert body[:4] == b'RIFF' and body[8:12] == b'WEBP'
        assert c_seg_b.get(adj['url']).status_code == 403

        # Ownership check en descifrar_foto rechaza entidad_id ajeno
        with pytest.raises(ValueError):
            descifrar_foto(f"db://ficherobyte/{fb.id}", str(uuid.uuid4()))

        # Purga de novedades elimina FicheroByte asociado
        ent_obj = EntradaNovedad.objects.get(id=ent_data['id'])
        ent_obj.turno.is_closed = True
        ent_obj.turno.save(update_fields=['is_closed'])
        EntradaNovedad.objects.filter(id=ent_obj.id).update(created_at=timezone.now() - timezone.timedelta(days=1200))
        res_purga = purga_novedades_retencion()
        assert res_purga['purged'] >= 1
        assert not FicheroByte.objects.filter(id=fb.id).exists()

    def test_decompression_bomb_400_headers_and_checksum_validation(self, db, organizacion, sede):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.core.services.image_service import descifrar_foto

        assert Image.MAX_IMAGE_PIXELS == 2_000_000

        rec = _make_user(organizacion, sede, 'recepcion')
        c_rec = _client_for(rec, sede.id)
        vis = Visitante.objects.create(organizacion=organizacion, dni='V-77111222', nombre_completo='Bomb Test')

        # 1. Imagen con dimensiones > 1280x720 devuelve 400 VALIDATION_ERROR (no 500)
        buf_big = io.BytesIO()
        Image.new('RGB', (1600, 1600), color=(10, 20, 30)).save(buf_big, format='PNG')
        big_png = SimpleUploadedFile('big.png', buf_big.getvalue(), content_type='image/png')
        r_big = c_rec.post(f'/api/sedes/{sede.id}/visitantes/{vis.id}/foto/', {'foto': big_png}, format='multipart')
        assert r_big.status_code == 400

        # 2. descifrar_foto con UUID inválido lanza ValueError limpio (captura Django ValidationError)
        with pytest.raises(ValueError):
            descifrar_foto('db://ficherobyte/not-a-uuid', str(vis.id))

        # 3. Cabeceras de seguridad en descarga de foto
        dept = Departamento.objects.create(sede=sede, codigo='HD', nombre='Headers', activo=True)
        Visita.objects.create(
            sede=sede, departamento=dept, visitante=vis, estado='EN_SEDE',
            anfitrion_nombre='Recep', fecha_cita=timezone.localdate(),
        )
        buf_ok = io.BytesIO()
        Image.new('RGB', (150, 150), color=(50, 100, 150)).save(buf_ok, format='PNG')
        ok_png = SimpleUploadedFile('ok.png', buf_ok.getvalue(), content_type='image/png')
        assert c_rec.post(f'/api/sedes/{sede.id}/visitantes/{vis.id}/foto/', {'foto': ok_png}, format='multipart').status_code == 200
        r_get = c_rec.get(f'/api/sedes/{sede.id}/visitantes/{vis.id}/foto/')
        assert r_get.status_code == 200
        assert r_get['X-Content-Type-Options'] == 'nosniff'
        assert r_get['Content-Disposition'] == 'inline; filename="imagen.webp"'

    def test_svg_xxe_and_malicious_tags_rejected(self):
        """BrandingImageValidator bloquea XXE, scripts, event handlers y href externos en SVG."""
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.branding.validators import BrandingImageValidator

        validator = BrandingImageValidator('logo')

        valid_svg = SimpleUploadedFile(
            'logo.svg',
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="#1e3a5f"/></svg>',
            content_type='image/svg+xml',
        )
        validator(valid_svg)

        xxe_svg = SimpleUploadedFile(
            'xxe.svg',
            b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><text>&xxe;</text></svg>',
            content_type='image/svg+xml',
        )
        with pytest.raises(ValidationError):
            validator(xxe_svg)

        xss_svg = SimpleUploadedFile(
            'xss.svg',
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><script>alert(1)</script><rect width="10" height="10"/></svg>',
            content_type='image/svg+xml',
        )
        with pytest.raises(ValidationError):
            validator(xss_svg)

        onload_svg = SimpleUploadedFile(
            'onload.svg',
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" onload="alert(1)"><rect width="10" height="10"/></svg>',
            content_type='image/svg+xml',
        )
        with pytest.raises(ValidationError):
            validator(onload_svg)

        ext_href_svg = SimpleUploadedFile(
            'ext.svg',
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><image href="https://evil.example/track.png" width="10" height="10"/></svg>',
            content_type='image/svg+xml',
        )
        with pytest.raises(ValidationError):
            validator(ext_href_svg)

    def test_weasyprint_restricted_url_fetcher(self):
        """PDFService._restricted_url_fetcher solo permite data: y bloquea file:// o http(s)://."""
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        from apps.novedades.services.pdf_service import _restricted_url_fetcher

        for bad_url in ('file:///etc/passwd', 'http://169.254.169.254/latest/meta-data/', 'https://evil.example/a.css'):
            with pytest.raises(ValueError):
                _restricted_url_fetcher(bad_url)

        fake_wp = SimpleNamespace(
            default_url_fetcher=lambda url, timeout=10, ssl_context=None: {'mime_type': 'text/plain', 'url': url}
        )
        with patch.dict(sys.modules, {'weasyprint': fake_wp}):
            data_res = _restricted_url_fetcher('data:text/plain;base64,SGVsbG8=')
            assert data_res['mime_type'] == 'text/plain'

    def test_notifications_and_config_without_whatsapp_or_rust(self, organizacion, sede):
        """Notificaciones y ConfigResolver operan sin canales WhatsApp ni worker Rust."""
        from apps.core.config_resolver import ConfigResolver
        from apps.notifications.service import send_notification

        cfg = ConfigResolver.get_effective_config(str(sede.id))
        assert 'max_intentos_wa' not in cfg.get('limites', {})
        assert not any(k in cfg.get('sede_overrides', {}) for k in ('plantilla_whatsapp', 'phone_id_whatsapp', 'token_whatsapp'))

        res = send_notification('+584121234567', 'Prueba operativa')
        assert res['channel'] in ('sms', 'none')
        assert res['success'] is True

    def test_preregistro_rejects_cross_sede_or_inactive_departamento(self, organizacion, sede):
        """PreRegistroView.post rechaza Departamento de otra sede o inactivo con 400 VALIDATION_ERROR."""
        from apps.tenants.models import Departamento, Sede

        otra_sede = Sede.objects.create(
            organizacion=organizacion, codigo='OTR', nombre='Sede Otra', activa=True,
        )
        dept_otra = Departamento.objects.create(
            sede=otra_sede, codigo='D-OTR', nombre='Dept Otra Sede', activo=True,
        )
        dept_inactivo = Departamento.objects.create(
            sede=sede, codigo='D-INA', nombre='Dept Inactivo', activo=False,
        )

        rec = _make_user(organizacion, sede, 'recepcion')
        c_rec = _client_for(rec, sede.id)

        base_payload = {
            'tipo_documento': 'V',
            'dni': 'V-99111222',
            'nombre_completo': 'Test Cross Sede',
            'telefono_e164': '+584121112233',
            'motivo_categoria': 'OTROS',
            'anfitrion_nombre': 'Anfitrion',
            'fecha_cita': str(timezone.localdate()),
            'consentimiento_datos': True,
        }

        r_cross = c_rec.post(
            f'/api/sedes/{sede.id}/visitas/pre-registro/',
            {**base_payload, 'departamento': str(dept_otra.id)},
            format='json',
        )
        assert r_cross.status_code == 400
        assert r_cross.json()['error']['code'] == 'VALIDATION_ERROR'

        r_inactive = c_rec.post(
            f'/api/sedes/{sede.id}/visitas/pre-registro/',
            {**base_payload, 'departamento': str(dept_inactivo.id)},
            format='json',
        )
        assert r_inactive.status_code == 400
        assert r_inactive.json()['error']['code'] == 'VALIDATION_ERROR'

    def test_internal_metrics_and_health_exempt_from_ssl_redirect(self, db, settings):
        """/metrics y /api/health/ responden sin 301 ni DisallowedHost para scraping interno."""
        from django.test import Client

        assert 'backend' in settings.ALLOWED_HOSTS
        settings.SECURE_SSL_REDIRECT = True
        settings.SECURE_REDIRECT_EXEMPT = [r'^metrics/?$', r'^api/health/?$']

        client = Client(HTTP_HOST='backend:8000')
        r_health = client.get('/api/health/')
        assert r_health.status_code == 200
        r_metrics = client.get('/metrics')
        assert r_metrics.status_code == 200

    def test_estructura_organizacional_y_coordenadas_sede(self, organizacion, sede):
        """GET /api/organizacion/estructura/ y PATCH latitud/longitud respetan scoping y sin PII."""
        from apps.tenants.models import AreaFuncional, Sede, SedeUnidad

        otra_sede = Sede.objects.create(
            organizacion=organizacion, codigo='ZUL-01', nombre='Sede Zulia',
            estado='Zulia', ciudad='Maracaibo', direccion='Av. 5 de Julio', activa=True,
        )
        area = AreaFuncional.objects.create(
            organizacion=organizacion, codigo='TEC', nombre='Tecnología', naturaleza='CENTRAL', activa=True,
        )
        SedeUnidad.objects.create(sede=sede, area=area, nombre_local='Gerencia TIC', piso_ubicacion='Piso 3', activa=True)

        sup = _make_user(organizacion, sede, 'super_admin', rol_global='super_admin')
        rec = _make_user(organizacion, sede, 'recepcion')
        c_sup = _client_for(sup, sede.id)
        c_rec = _client_for(rec, sede.id)

        # Super admin actualiza coordenadas válidas y recibe 400 si están fuera de rango
        r_bad = c_sup.patch(f'/api/organizacion/sedes/{sede.id}/', {'latitud': 120.0}, format='json')
        assert r_bad.status_code == 400

        r_patch = c_sup.patch(
            f'/api/organizacion/sedes/{sede.id}/',
            {'latitud': '10.480594', 'longitud': '-66.903600'},
            format='json',
        )
        assert r_patch.status_code == 200
        assert float(r_patch.json()['data']['latitud']) == pytest.approx(10.480594, abs=1e-5)

        # Estructura global para super_admin
        r_est = c_sup.get('/api/organizacion/estructura/')
        assert r_est.status_code == 200
        payload = r_est.json()['data']
        assert len(payload['sedes']) >= 2
        sede_payload = next(s for s in payload['sedes'] if s['id'] == str(sede.id))
        assert len(sede_payload['unidades']) == 1
        assert all('email' not in p and 'password' not in p for p in payload['personal'])

        # Scoping: recepcion solo ve su sede asignada y recibe 403 en otra_sede
        r_rec = c_rec.get('/api/organizacion/estructura/')
        assert r_rec.status_code == 200
        assert [s['id'] for s in r_rec.json()['data']['sedes']] == [str(sede.id)]
        assert c_rec.get(f'/api/organizacion/estructura/?sede_id={otra_sede.id}').status_code == 403
