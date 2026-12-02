"""
Multi-role RBAC, active-sede isolation, and visitor-detail API tests.
Covers all 7 roles: super_admin, auditor_global, admin_sede, recepcion,
seguridad, auditor_local, anfitrion.
"""
import uuid
from datetime import date, timedelta
from django.utils import timezone
import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.tenants.models import Usuario, UsuarioSede, ConfiguracionSede
from apps.parking.models import Estacionamiento
from apps.alerts.models import AlertaWhatsApp


def make_client(user, sede_id=None):
    client = APIClient()
    if user is not None:
        refresh = RefreshToken.for_user(user)
        kwargs = {'HTTP_AUTHORIZATION': f'Bearer {refresh.access_token}'}
        if sede_id is not None:
            kwargs['HTTP_X_SEDE_ID'] = str(sede_id)
        client.credentials(**kwargs)
    elif sede_id is not None:
        client.credentials(HTTP_X_SEDE_ID=str(sede_id))
    return client


def create_role_user(organizacion, rol_global='por_sede', sedes_roles=None):
    suffix = uuid.uuid4().hex[:8]
    user = Usuario.objects.create_user(
        username=f'rbac_{rol_global}_{suffix}',
        email=f'rbac_{suffix}@example.com',
        password='TestPassword123!',
        nombre_completo=f'Usuario {rol_global}',
        rol_global=rol_global,
        organizacion=organizacion,
    )
    for sede_obj, rol_sede in (sedes_roles or []):
        UsuarioSede.objects.create(usuario=user, sede=sede_obj, rol=rol_sede)
    return user


@pytest.fixture
def role_matrix(db, organizacion, sede, sede2):
    return {
        'super_admin': create_role_user(organizacion, 'super_admin', [(sede, 'admin_sede')]),
        'auditor_global': create_role_user(organizacion, 'auditor_global', []),
        'admin_sede': create_role_user(organizacion, 'por_sede', [(sede, 'admin_sede')]),
        'recepcion': create_role_user(organizacion, 'por_sede', [(sede, 'recepcion')]),
        'seguridad': create_role_user(organizacion, 'por_sede', [(sede, 'seguridad')]),
        'auditor_local': create_role_user(organizacion, 'por_sede', [(sede, 'auditor_local')]),
        'anfitrion': create_role_user(organizacion, 'por_sede', [(sede, 'anfitrion')]),
    }


@pytest.mark.security
class TestLoginContractAndSedeIsolation:
    def test_login_returns_sedes_asignadas_and_normalizes_legacy_auditor(self, api_client, organizacion, sede):
        user = create_role_user(organizacion, 'por_sede', [(sede, 'auditor')])
        resp = api_client.post('/api/auth/login/', {
            'username': user.username,
            'password': 'TestPassword123!',
        }, format='json')
        assert resp.status_code == 200
        body = resp.json()
        assert 'sedes_asignadas' in body['user']
        assert len(body['user']['sedes_asignadas']) == 1
        assert body['user']['sedes_asignadas'][0]['rol'] == 'auditor_local'
        assert body['sedes'][0]['rol'] == 'auditor_local'

    def test_login_auditor_global_receives_org_sedes(self, api_client, organizacion, sede, sede2):
        user = create_role_user(organizacion, 'auditor_global', [])
        resp = api_client.post('/api/auth/login/', {
            'username': user.username,
            'password': 'TestPassword123!',
        }, format='json')
        assert resp.status_code == 200
        body = resp.json()
        sede_ids = {s['id'] for s in body['user']['sedes_asignadas']}
        assert str(sede.id) in sede_ids
        assert str(sede2.id) in sede_ids
        assert all(s['rol'] == 'auditor_local' for s in body['user']['sedes_asignadas'])

    def test_unauthenticated_rejected(self, api_client, sede):
        resp = api_client.get(f'/api/sedes/{sede.id}/visitantes/')
        assert resp.status_code == 401

    def test_cross_sede_access_rejected(self, role_matrix, sede, sede2):
        recepcion = role_matrix['recepcion']
        # Header points to unassigned sede2
        client = make_client(recepcion, sede2.id)
        resp = client.get(f'/api/sedes/{sede2.id}/visitantes/')
        assert resp.status_code == 403
        # Header points to assigned sede, URL spoofs sede2
        client2 = make_client(recepcion, sede.id)
        resp2 = client2.get(f'/api/sedes/{sede2.id}/visitantes/')
        assert resp2.status_code == 403

    def test_multi_sede_differential_role_enforcement(self, organizacion, sede, sede2):
        """User is admin_sede in sede, anfitrion in sede2: allowed to create carnet in sede, forbidden in sede2."""
        user = create_role_user(organizacion, 'por_sede', [(sede, 'admin_sede'), (sede2, 'anfitrion')])
        c_sede1 = make_client(user, sede.id)
        c_sede2 = make_client(user, sede2.id)

        r1 = c_sede1.post(f'/api/sedes/{sede.id}/carnets/', {'numero': 'RBAC-001'}, format='json')
        assert r1.status_code == 201

        r2 = c_sede2.post(f'/api/sedes/{sede2.id}/carnets/', {'numero': 'RBAC-002'}, format='json')
        assert r2.status_code == 403


@pytest.mark.security
class TestVisitorDetailAndRBAC:
    def test_visitor_list_and_history_include_sede_and_departamento(
        self, role_matrix, sede, departamento, visitante, visita_en_instalaciones, carnet_asignado
    ):
        visita_en_instalaciones.carnet = carnet_asignado
        visita_en_instalaciones.save(update_fields=['carnet'])

        for role_name, user in role_matrix.items():
            client = make_client(user, sede.id)
            resp = client.get(f'/api/sedes/{sede.id}/visitantes/')
            assert resp.status_code == 200, f"{role_name} failed visitantes list: {resp.content}"
            data = resp.json()['data']
            assert len(data) == 1
            item = data[0]
            assert item['visitas_totales'] == 1
            assert item['ultima_visita'] is not None
            assert item['consentimiento'] is True
            assert item['ultima_sede_codigo'] == sede.codigo
            assert item['ultima_sede_nombre'] == sede.nombre
            assert item['ultimo_departamento_nombre'] == departamento.nombre
            assert item['ultimo_departamento_codigo'] == departamento.codigo
            assert item['ultimo_anfitrion'] == visita_en_instalaciones.anfitrion_nombre
            assert item['ultimo_estado'] == 'EN_INSTALACIONES'
            assert item['ultimo_carnet'] == carnet_asignado.numero

            hist_resp = client.get(f'/api/sedes/{sede.id}/visitantes/{visitante.id}/visitas/')
            assert hist_resp.status_code == 200, f"{role_name} failed historial"
            hist = hist_resp.json()['data'][0]
            assert hist['sede'] == str(sede.id)
            assert hist['sede_codigo'] == sede.codigo
            assert hist['sede_nombre'] == sede.nombre
            assert hist['departamento'] == str(departamento.id)
            assert hist['departamento_nombre'] == departamento.nombre
            assert hist['departamento_codigo'] == departamento.codigo

    def test_pre_registro_rbac_matrix(self, role_matrix, sede, departamento):
        allowed = {'super_admin', 'admin_sede', 'recepcion'}
        for idx, (role_name, user) in enumerate(role_matrix.items()):
            client = make_client(user, sede.id)
            payload = {
                'tipo_documento': 'V',
                'dni': f'V-{20000000 + idx}',
                'nombre_completo': f'Visitante {role_name}',
                'telefono_e164': '+584121234567',
                'consentimiento_datos': True,
                'departamento': str(departamento.id),
                'anfitrion_nombre': 'Anfitrión Test',
                'fecha_cita': str(date.today() + timedelta(days=idx + 1)),
                'tipo_ingreso': 'PEATONAL',
            }
            resp = client.post(f'/api/sedes/{sede.id}/visitas/pre-registro/', payload, format='json')
            expected = 201 if role_name in allowed else 403
            assert resp.status_code == expected, f"{role_name}: expected {expected}, got {resp.status_code} ({resp.content})"

    def test_checkin_and_checkout_rbac_matrix(
        self, role_matrix, sede, departamento, visitante, carnet_disponible
    ):
        allowed = {'super_admin', 'admin_sede', 'recepcion'}
        for role_name, user in role_matrix.items():
            if role_name in allowed:
                continue
            client = make_client(user, sede.id)
            # Check-in denied
            r_in = client.post(
                f'/api/sedes/{sede.id}/visitas/{uuid.uuid4()}/check-in/',
                {'carnet_id': str(carnet_disponible.id)},
                format='multipart',
            )
            assert r_in.status_code == 403, f"{role_name} check-in should be 403"
            # Check-out denied
            r_out = client.post(
                f'/api/sedes/{sede.id}/visitas/{uuid.uuid4()}/check-out/',
                {'estado_carnet': 'DEVUELTO'},
                format='json',
            )
            assert r_out.status_code == 403, f"{role_name} check-out should be 403"


@pytest.mark.security
class TestOperationalModulesRBAC:
    def test_carnets_rbac(self, role_matrix, sede, carnet_disponible):
        ver_allowed = {'super_admin', 'admin_sede', 'recepcion', 'seguridad'}
        crear_allowed = {'super_admin', 'admin_sede'}

        for role_name, user in role_matrix.items():
            client = make_client(user, sede.id)
            r_list = client.get(f'/api/sedes/{sede.id}/carnets/')
            assert r_list.status_code == (200 if role_name in ver_allowed else 403)

            r_create = client.post(
                f'/api/sedes/{sede.id}/carnets/',
                {'numero': f'T-{role_name[:4].upper()}-99'},
                format='json',
            )
            assert r_create.status_code == (201 if role_name in crear_allowed else 403)

            r_del = client.delete(f'/api/sedes/{sede.id}/carnets/{carnet_disponible.id}/')
            if role_name != 'super_admin':
                assert r_del.status_code == 403

    def test_parking_rbac(self, role_matrix, sede, visita_en_instalaciones):
        estacionamiento = Estacionamiento.objects.create(
            sede=sede,
            visita=visita_en_instalaciones,
            placa='ABC123D',
            marca_modelo='Toyota Corolla',
            color='Blanco',
            zona='VISITAS',
            nivel='PB',
            plaza_numero='001',
            estado='OCUPADO',
        )
        ver_allowed = {'super_admin', 'admin_sede', 'recepcion', 'seguridad'}
        liberar_allowed = {'super_admin', 'admin_sede', 'seguridad'}

        for role_name, user in role_matrix.items():
            client = make_client(user, sede.id)
            r_list = client.get(f'/api/sedes/{sede.id}/estacionamiento/')
            assert r_list.status_code == (200 if role_name in ver_allowed else 403)

            if role_name not in liberar_allowed:
                r_patch = client.patch(
                    f'/api/sedes/{sede.id}/estacionamiento/{estacionamiento.id}/',
                    {'estado_carnet': 'DEVUELTO'},
                    format='json',
                )
                assert r_patch.status_code == 403

    def test_auditoria_and_incidentes_rbac(self, role_matrix, sede, visita_en_instalaciones):
        audit_ver_allowed = {'super_admin', 'auditor_global', 'admin_sede', 'auditor_local'}
        incidente_ver_allowed = {'super_admin', 'auditor_global', 'admin_sede', 'auditor_local', 'seguridad'}
        incidente_create_allowed = {'super_admin', 'admin_sede', 'seguridad'}

        for role_name, user in role_matrix.items():
            client = make_client(user, sede.id)

            r_audit = client.get(f'/api/sedes/{sede.id}/auditoria/')
            assert r_audit.status_code == (200 if role_name in audit_ver_allowed else 403), f"{role_name}: {r_audit.status_code}"

            r_inc_list = client.get(f'/api/sedes/{sede.id}/auditoria/incidentes/')
            assert r_inc_list.status_code == (200 if role_name in incidente_ver_allowed else 403)

            r_inc_create = client.post(
                f'/api/sedes/{sede.id}/auditoria/incidentes/',
                {'visita': str(visita_en_instalaciones.id), 'descripcion': 'Test RBAC', 'severidad': 'BAJA'},
                format='json',
            )
            assert r_inc_create.status_code == (201 if role_name in incidente_create_allowed else 403), f"{role_name}: {r_inc_create.content}"

    def test_admin_usuarios_config_departamentos_rbac(self, role_matrix, sede, departamento):
        cfg = ConfiguracionSede.objects.create(sede=sede, clave='TEST_KEY', valor={'ok': True})

        for role_name, user in role_matrix.items():
            client = make_client(user, sede.id)

            # Usuarios list: super_admin & admin_sede only
            r_users = client.get('/api/usuarios/')
            assert r_users.status_code == (200 if role_name in {'super_admin', 'admin_sede'} else 403)

            # Config list/create/patch
            r_cfg_list = client.get(f'/api/sedes/{sede.id}/config/')
            assert r_cfg_list.status_code == (200 if role_name in {'super_admin', 'admin_sede'} else 403)

            r_cfg_create = client.post(
                f'/api/sedes/{sede.id}/config/',
                {'clave': f'K_{role_name}', 'valor': {'x': 1}},
                format='json',
            )
            assert r_cfg_create.status_code == (201 if role_name in {'super_admin', 'admin_sede'} else 403)

            r_cfg_patch = client.patch(
                f'/api/sedes/{sede.id}/config/{cfg.id}/',
                {'valor': {'ok': False}},
                format='json',
            )
            assert r_cfg_patch.status_code == (200 if role_name in {'super_admin', 'admin_sede'} else 403)

            # Departamentos create
            r_dep_create = client.post(
                f'/api/sedes/{sede.id}/departamentos/',
                {'codigo': f'D_{role_name[:4].upper()}', 'nombre': f'Depto {role_name}'},
                format='json',
            )
            assert r_dep_create.status_code == (201 if role_name in {'super_admin', 'admin_sede'} else 403)

        # Verify Departamento soft-delete works for super_admin without FieldError on actualizado_en
        sa_client = make_client(role_matrix['super_admin'], sede.id)
        r_dep_del = sa_client.delete(f'/api/sedes/{sede.id}/departamentos/{departamento.id}/')
        assert r_dep_del.status_code == 200
