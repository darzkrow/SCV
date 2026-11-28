"""Tests for Parking app models and basic CRUD operations."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from apps.parking.models import ZonaEstacionamiento, PuestoEstacionamiento, ReservaPuesto

@pytest.mark.django_db
def test_create_zone_and_spot():
    client = APIClient()
    # Create a zone
    zone_data = {"nombre": "Zona A", "descripcion": "Test zone"}
    zone_resp = client.post(reverse('zonaestacionamiento-list'), zone_data, format='json')
    assert zone_resp.status_code == 201
    zone_id = zone_resp.data['id']

    # Create a parking spot in that zone
    spot_data = {"zona": zone_id, "numero": "01", "estado": "DISPONIBLE"}
    spot_resp = client.post(reverse('puestoestacionamiento-list'), spot_data, format='json')
    assert spot_resp.status_code == 201
    spot_id = spot_resp.data['id']

    # Reserve the spot
    reserva_data = {"puesto": spot_id, "usuario": "test@example.com", "estado": "OCUPADO"}
    reserva_resp = client.post(reverse('reservapuesto-list'), reserva_data, format='json')
    assert reserva_resp.status_code == 201
