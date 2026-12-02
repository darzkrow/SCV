import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.visitors import cedula_api

OK_PAYLOAD = {
    "error": False,
    "error_str": False,
    "data": {
        "nacionalidad": "V", "cedula": 12345678,
        "primer_nombre": "JUAN", "segundo_nombre": "CARLOS",
        "primer_apellido": "PEREZ", "segundo_apellido": "GOMEZ",
    },
}


class FakeResp:
    def __init__(self, payload):
        self._p = payload

    def json(self):
        return self._p


@pytest.fixture
def api(tmp_path, settings, monkeypatch):
    settings.CEDULA_CACHE_DB_PATH = str(tmp_path / 'c.sqlite3')
    settings.CEDULA_API_APP_ID = '1'
    settings.CEDULA_API_TOKEN = 'tok'
    settings.CEDULA_API_HOURLY_LIMIT = 3
    cache.clear()
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append(params)
        return FakeResp(fake_get.payload)

    fake_get.payload = OK_PAYLOAD
    monkeypatch.setattr(cedula_api.requests, 'get', fake_get)
    return fake_get, calls


def test_parse_cedula():
    assert cedula_api.parse_cedula('V-012345678') == ('V', '12345678')
    assert cedula_api.parse_cedula('e12345678') == ('E', '12345678')
    assert cedula_api.parse_cedula('abc') is None


def test_api_hit_is_cached_in_sqlite_and_not_requeried(api):
    _, calls = api
    estado, data, fuente = cedula_api.lookup_cedula('V-12345678')
    assert (estado, fuente) == (cedula_api.FOUND, 'cedula_api')
    assert data['nombre_completo'] == 'JUAN CARLOS PEREZ GOMEZ'
    estado, data, fuente = cedula_api.lookup_cedula('12345678')
    assert (estado, fuente) == (cedula_api.FOUND, 'cedula_sqlite')
    assert len(calls) == 1
    assert cedula_api.count_cached() == 1


def test_hourly_limit_blocks_api_but_not_cached(api):
    fake, calls = api
    for n in (11111111, 22222222, 33333333):
        assert cedula_api.lookup_cedula(str(n))[0] == cedula_api.FOUND
    assert cedula_api.lookup_cedula('44444444')[0] == cedula_api.RATE_LIMITED
    assert len(calls) == 3
    assert cedula_api.lookup_cedula('11111111')[0] == cedula_api.FOUND  # caché no consume cupo


def test_not_found_is_negative_cached(api):
    fake, calls = api
    fake.payload = {"error": True, "error_str": "RECORD_NOT_FOUND", "data": False}
    assert cedula_api.lookup_cedula('55555555')[0] == cedula_api.NOT_FOUND
    assert cedula_api.lookup_cedula('55555555')[0] == cedula_api.NOT_FOUND
    assert len(calls) == 1


def test_provider_max_num_request_blocks_rest_of_hour(api):
    fake, calls = api
    fake.payload = {"error": True, "error_str": "MAX_NUM_REQUEST", "data": False}
    assert cedula_api.lookup_cedula('66666666')[0] == cedula_api.RATE_LIMITED
    assert cedula_api.lookup_cedula('77777777')[0] == cedula_api.RATE_LIMITED
    assert len(calls) == 1


def test_without_credentials_is_unavailable(api, settings):
    settings.CEDULA_API_TOKEN = ''
    assert cedula_api.lookup_cedula('12345678')[0] == cedula_api.UNAVAILABLE
