"""
Integration tests for Libro de Novedades (turnos/entradas/cerrar) and Demo endpoints.
"""
import uuid
import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.tenants.models import Usuario, UsuarioSede


def _auth_client(user, sede_id=None):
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


def _create_user(organizacion, sede, rol_sede, rol_global='por_sede'):
    suffix = uuid.uuid4().hex[:8]
    user = Usuario.objects.create_user(
        username=f'nov_{rol_sede}_{suffix}',
        email=f'nov_{suffix}@example.com',
        password='TestPassword123!',
        nombre_completo=f'Guardia {rol_sede}',
        rol_global=rol_global,
        organizacion=organizacion,
    )
    if sede:
        UsuarioSede.objects.create(usuario=user, sede=sede, rol=rol_sede)
    return user


@pytest.mark.integration
class TestNovedadesFlow:
    def test_abrir_turno_crear_entrada_y_cerrar_con_rbac(self, db, organizacion, sede):
        seguridad = _create_user(organizacion, sede, 'seguridad')
        admin_sede = _create_user(organizacion, sede, 'admin_sede')
        recepcion = _create_user(organizacion, sede, 'recepcion')

        c_seg = _auth_client(seguridad, sede.id)
        c_adm = _auth_client(admin_sede, sede.id)
        c_rec = _auth_client(recepcion, sede.id)

        # Recepción puede consultar turnos y entradas (novedades.ver), pero no abrir turno (403)
        r_rec_get = c_rec.get(f'/api/sedes/{sede.id}/novedades/turnos/')
        assert r_rec_get.status_code == 200
        r_rec = c_rec.post(f'/api/sedes/{sede.id}/novedades/turnos/', {}, format='json')
        assert r_rec.status_code == 403

        # Seguridad abre turno con guardia_id vacío (default a request.user)
        r_open = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/turnos/',
            {'guardia_id': '', 'observaciones': 'Inicio de turno'},
            format='json',
        )
        assert r_open.status_code == 201, r_open.content
        turno_data = r_open.json()['data']
        turno_id = turno_data['id']
        assert turno_data['guardia_relevo_nombre'] == 'Guardia seguridad'
        assert turno_data['is_closed'] is False

        # Seguridad asienta entrada con ubicacion como texto ('Garita Principal')
        r_ent = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/entradas/',
            {
                'tipo': 'ronda',
                'severidad': 'info',
                'descripcion': 'Ronda perimetral sin novedades en el sector norte.',
                'acciones_tomadas': 'Verificación completa.',
                'ubicacion': 'Garita Principal',
            },
            format='multipart',
        )
        assert r_ent.status_code == 201, r_ent.content
        ent_data = r_ent.json()['data']
        assert ent_data['ubicacion_nombre'] == 'Garita Principal'
        assert len(ent_data['entry_hash']) == 64

        # Seguridad NO puede cerrar turno (403)
        r_close_seg = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/turnos/{turno_id}/cerrar/',
            {'supervisor_id': ''},
            format='json',
        )
        assert r_close_seg.status_code == 403

        # Admin sede SÍ puede cerrar turno con supervisor_id vacío (default a request.user)
        r_close_adm = c_adm.post(
            f'/api/sedes/{sede.id}/novedades/turnos/{turno_id}/cerrar/',
            {'supervisor_id': ''},
            format='json',
        )
        assert r_close_adm.status_code == 200, r_close_adm.content
        closed = r_close_adm.json()['data']
        assert closed['is_closed'] is True
        assert closed['supervisor_cierre_nombre'] == 'Guardia admin_sede'
        assert len(closed['seal_hash']) == 64

    def test_inventario_carnets_automatico_apertura_incidencia_y_cierre(self, db, organizacion, sede):
        from apps.badges.models import Carnet
        from apps.tenants.models import Departamento
        from apps.visitors.models import Visitante, Visita
        from apps.novedades.models import EntradaNovedad, TurnoGuardia
        from django.utils import timezone

        seguridad = _create_user(organizacion, sede, 'seguridad')
        admin_sede = _create_user(organizacion, sede, 'admin_sede')
        recepcion = _create_user(organizacion, sede, 'recepcion')
        c_seg = _auth_client(seguridad, sede.id)
        c_adm = _auth_client(admin_sede, sede.id)
        c_rec = _auth_client(recepcion, sede.id)

        # Crear 3 carnets iniciales disponibles
        carnets = [
            Carnet.objects.create(sede=sede, numero=f'C-00{i}', estado='DISPONIBLE')
            for i in range(1, 4)
        ]

        # 1. Abrir turno -> debe generar entrada automática de RECEPCIÓN DE GUARDIA con 3 disponibles
        r_open = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/turnos/',
            {'guardia_id': '', 'observaciones': 'Inicio con inventario'},
            format='json',
        )
        assert r_open.status_code == 201, r_open.content
        turno_id = r_open.json()['data']['id']

        entradas_open = EntradaNovedad.objects.filter(turno_id=turno_id).order_by('numero_entrada')
        assert entradas_open.count() == 1
        assert 'RECEPCIÓN DE GUARDIA' in entradas_open[0].descripcion
        assert '3 disponibles' in entradas_open[0].descripcion

        # 2. Simular visita activa con carnet C-001 y checkout marcando carnet EXTRAVIADO
        visitante = Visitante.objects.create(
            organizacion=organizacion,
            dni='V-20999888',
            nombre_completo='Fulano De Tal',
            telefono_e164='+584140001122',
        )
        carnets[0].estado = 'ASIGNADO'
        carnets[0].save(update_fields=['estado'])
        dept = Departamento.objects.create(sede=sede, nombre='Operaciones', activo=True)
        visita = Visita.objects.create(
            sede=sede,
            departamento=dept,
            visitante=visitante,
            carnet=carnets[0],
            estado='EN_INSTALACIONES',
            fecha_cita=timezone.localdate(),
            hora_entrada=timezone.now(),
        )
        r_out = c_rec.post(
            f'/api/sedes/{sede.id}/visitas/{visita.id}/check-out/',
            {
                'estado_carnet': 'EXTRAVIADO',
                'incidente_descripcion': 'Visitante se llevó el carnet sin devolverlo',
                'observaciones_salida': 'Se llevó el carnet',
            },
            format='json',
        )
        assert r_out.status_code == 200, r_out.content

        # Debe existir entrada automática de incidencia en el libro
        entradas_inc = EntradaNovedad.objects.filter(turno_id=turno_id, tipo='incidente')
        assert entradas_inc.count() == 1
        assert 'C-001' in entradas_inc[0].descripcion
        assert 'Fulano De Tal' in entradas_inc[0].descripcion

        # 3. Cerrar turno -> debe generar entrada automática de ENTREGA DE GUARDIA con 2 disponibles y detalle de C-001
        r_close = c_adm.post(
            f'/api/sedes/{sede.id}/novedades/turnos/{turno_id}/cerrar/',
            {'supervisor_id': ''},
            format='json',
        )
        assert r_close.status_code == 200, r_close.content

        entradas_close = EntradaNovedad.objects.filter(turno_id=turno_id).order_by('numero_entrada')
        assert entradas_close.count() == 3
        ultima = entradas_close.last()
        assert 'ENTREGA DE GUARDIA' in ultima.descripcion
        assert '2 disponibles' in ultima.descripcion
        assert '1 con incidencia' in ultima.descripcion
        assert 'C-001' in ultima.descripcion
        assert 'Fulano De Tal' in ultima.descripcion
        assert TurnoGuardia.objects.get(id=turno_id).is_closed is True

    def test_cronograma_guardia_y_en_turno(self, db, organizacion, sede):
        seguridad = _create_user(organizacion, sede, 'seguridad')
        recepcion = _create_user(organizacion, sede, 'recepcion')
        c_seg = _auth_client(seguridad, sede.id)
        c_rec = _auth_client(recepcion, sede.id)

        # Consultar turno actual
        r_now = c_seg.get(f'/api/sedes/{sede.id}/novedades/cronograma/en-turno/')
        assert r_now.status_code == 200, r_now.content
        now_data = r_now.json()['data']
        fecha_hoy = now_data['fecha']
        turno_actual = now_data['turno_actual']

        # Crear guardia externo para el turno actual
        r_ext = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/cronograma/',
            {
                'fecha': fecha_hoy,
                'turno': turno_actual,
                'guardia_nombre': 'Vigilante Externo Prueba',
                'guardia_dni': 'V-19111222',
                'guardia_telefono': '+584141112233',
                'puesto': 'Garita Norte',
            },
            format='json',
        )
        assert r_ext.status_code == 201, r_ext.content
        ext_id = r_ext.json()['data']['id']

        # Crear guardia usuario del sistema
        r_sys = c_seg.post(
            f'/api/sedes/{sede.id}/novedades/cronograma/',
            {
                'fecha': fecha_hoy,
                'turno': turno_actual,
                'guardia_usuario': str(seguridad.id),
                'guardia_nombre': seguridad.nombre_completo,
                'guardia_telefono': '+584129998877',
                'puesto': 'Garita Principal',
            },
            format='json',
        )
        assert r_sys.status_code == 201, r_sys.content

        # Verificar que ambos aparecen en en-turno
        r_now2 = c_seg.get(f'/api/sedes/{sede.id}/novedades/cronograma/en-turno/')
        assert r_now2.status_code == 200
        en_ahora = r_now2.json()['data']['en_turno_ahora']
        assert len(en_ahora) == 2
        assert any(g['guardia_telefono'] == '+584141112233' for g in en_ahora)

        # Recepción no tiene acceso a cronograma de novedades (403)
        r_rec = c_rec.get(f'/api/sedes/{sede.id}/novedades/cronograma/')
        assert r_rec.status_code == 403

        # Eliminar uno
        r_del = c_seg.delete(f'/api/sedes/{sede.id}/novedades/cronograma/{ext_id}/')
        assert r_del.status_code == 204


@pytest.mark.integration
class TestAutoridadVIPFlow:
    def test_vip_carnet_permanente_pase_y_salida_directa(self, db, organizacion, sede):
        from apps.badges.models import Carnet
        from apps.tenants.models import Departamento

        recepcion = _create_user(organizacion, sede, 'recepcion')
        seguridad = _create_user(organizacion, sede, 'seguridad')
        c_rec = _auth_client(recepcion, sede.id)
        c_seg = _auth_client(seguridad, sede.id)

        Departamento.objects.create(sede=sede, nombre='Despacho Ministerial', activo=True)
        carnet = Carnet.objects.create(sede=sede, numero='VIP-001', estado='DISPONIBLE')

        # Crear autoridad VIP con carnet permanente
        r_create = c_rec.post(
            f'/api/sedes/{sede.id}/vip/',
            {
                'tipo_documento': 'V',
                'dni': '99887766',
                'nombre_completo': 'Dr. Carlos Ministro',
                'cargo_institucional': 'Ministro',
                'telefono_e164': '+584140001122',
                'carnet_id': str(carnet.id),
            },
            format='json',
        )
        assert r_create.status_code == 201, r_create.content
        vip = r_create.json()['data']
        assert vip['cargo_institucional'] == 'MINISTRO'
        assert vip['carnet_permanente_numero'] == 'VIP-001'
        assert vip['en_instalaciones'] is False

        carnet.refresh_from_db()
        assert carnet.estado == 'VIP_PERMANENTE'

        # Pase directo (1 clic) sin planilla
        r_in = c_rec.post(f'/api/sedes/{sede.id}/vip/{vip["id"]}/ingreso-directo/', {}, format='json')
        assert r_in.status_code == 201, r_in.content
        in_data = r_in.json()['data']
        assert in_data['vip']['en_instalaciones'] is True
        assert in_data['visita']['carnet_numero'] == 'VIP-001'

        # Seguridad sin permiso visitantes.checkout recibe 403; Recepción sí puede registrar salida directa
        r_out_seg = c_seg.post(f'/api/sedes/{sede.id}/vip/{vip["id"]}/salida-directa/', {}, format='json')
        assert r_out_seg.status_code == 403

        r_out = c_rec.post(f'/api/sedes/{sede.id}/vip/{vip["id"]}/salida-directa/', {}, format='json')
        assert r_out.status_code == 200, r_out.content
        out_data = r_out.json()['data']
        assert out_data['en_instalaciones'] is False

        # El carnet permanente permanece asignado al VIP tras la salida
        carnet.refresh_from_db()
        assert carnet.estado == 'VIP_PERMANENTE'
