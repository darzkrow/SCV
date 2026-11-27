"""
Unit tests for managers: SedeScopedManager, GlobalManager.
"""

import pytest
from unittest.mock import patch, MagicMock
from django.db import models

from apps.core.managers import (
    SedeScopedManager,
    GlobalManager,
    SedeScopedQuerySet,
    current_sede_var,
)


class TestCurrentSedeVar:
    """Tests for the context variable."""

    def test_default_is_none(self):
        """Context var should default to None."""
        current_sede_var.set(None)
        assert current_sede_var.get() is None

    def test_set_and_get(self):
        """Should be able to set and get value."""
        test_id = '123e4567-e89b-12d3-a456-426614174000'
        current_sede_var.set(test_id)
        assert current_sede_var.get() == test_id

    def test_context_isolation(self):
        """ContextVar should isolate between contexts."""
        import contextvars

        # Create a new context
        ctx = contextvars.Context()
        result = {}

        def get_in_context():
            result['value'] = current_sede_var.get()

        # Set in main context
        current_sede_var.set('main-context')

        # Run in different context
        ctx.run(get_in_context)

        # Main context unchanged
        assert current_sede_var.get() == 'main-context'
        # New context has default
        assert result['value'] is None


class TestSedeScopedQuerySet:
    """Tests for SedeScopedQuerySet."""

    def test_filter_by_current_sede_with_context(self, sede, visita_factory):
        """Should filter by current sede when context is set."""
        v1 = visita_factory(sede=sede, codigo_visita='VIS-001')
        v2 = visita_factory(sede=sede, codigo_visita='VIS-002')

        # Create another sede's visit
        from tests.factories import SedeFactory
        sede2 = SedeFactory(codigo='SED2')
        v3 = visita_factory(sede=sede2, codigo_visita='VIS-003')

        current_sede_var.set(str(sede.id))

        # Mock queryset
        qs = SedeScopedQuerySet(model=Visita)
        filtered = qs.filter_by_current_sede()

        results = list(filtered)
        assert len(results) == 2
        assert {r.codigo_visita for r in results} == {'VIS-001', 'VIS-002'}

    def test_filter_by_current_sede_without_context(self, sede, visita_factory):
        """Should return unfiltered when no context."""
        v1 = visita_factory(sede=sede)

        current_sede_var.set(None)

        qs = SedeScopedQuerySet(model=Visita)
        filtered = qs.filter_by_current_sede()

        # Returns unfiltered queryset
        results = list(filtered)
        assert len(results) >= 1

    def test_filter_by_current_sede_handles_uuid_object(self, sede, visita_factory):
        """Should handle sede UUID object (not just string)."""
        v1 = visita_factory(sede=sede)

        # Set context with UUID object
        current_sede_var.set(sede.id)

        qs = SedeScopedQuerySet(model=Visita)
        filtered = qs.filter_by_current_sede()

        results = list(filtered)
        assert len(results) == 1


class TestSedeScopedManager:
    """Tests for SedeScopedManager."""

    def test_get_queryset_filters_by_sede(self, sede, visita_factory):
        """Manager's get_queryset should filter by current sede."""
        v1 = visita_factory(sede=sede, codigo_visita='VIS-001')
        v2 = visita_factory(sede=sede, codigo_visita='VIS-002')

        from tests.factories import SedeFactory
        sede2 = SedeFactory(codigo='SED2')
        v3 = visita_factory(sede=sede2, codigo_visita='VIS-003')

        current_sede_var.set(str(sede.id))

        manager = SedeScopedManager()
        manager.model = Visita

        qs = manager.get_queryset()
        results = list(qs)

        assert len(results) == 2
        assert all(r.sede_id == sede.id for r in results)

    def test_get_queryset_no_filter_when_none(self, sede, visita_factory):
        """Manager should not filter when context is None."""
        v1 = visita_factory(sede=sede)

        current_sede_var.set(None)

        manager = SedeScopedManager()
        manager.model = Visita

        qs = manager.get_queryset()
        results = list(qs)

        # Should return all (unfiltered)
        assert len(results) >= 1

    def test_manager_works_with_different_models(self, sede, carnet_factory, alerta_whatsapp_factory, visita_factory):
        """Manager should work with all SedeModelBase models."""
        current_sede_var.set(str(sede.id))

        # Create test data
        c1 = carnet_factory(sede=sede, numero='C001')
        c2 = carnet_factory(sede=sede, numero='C002')

        from tests.factories import SedeFactory
        sede2 = SedeFactory(codigo='SED2')
        c3 = carnet_factory(sede=sede2, numero='C003')

        # Test Carnet manager
        carnet_qs = Carnet.objects.all()
        carnet_results = list(carnet_qs)
        assert len(carnet_results) == 2
        assert all(r.sede_id == sede.id for r in carnet_results)


class TestGlobalManager:
    """Tests for GlobalManager."""

    def test_get_queryset_no_filter(self, sede, visita_factory):
        """GlobalManager should never filter by sede."""
        v1 = visita_factory(sede=sede)

        from tests.factories import SedeFactory
        sede2 = SedeFactory(codigo='SED2')
        v2 = visita_factory(sede=sede2)

        current_sede_var.set(str(sede.id))

        manager = GlobalManager()
        manager.model = Visita

        qs = manager.get_queryset()
        results = list(qs)

        assert len(results) == 2

    def test_all_objects_alias_works(self, sede, visita_factory):
        """Model.all_objects should return GlobalManager queryset."""
        v1 = visita_factory(sede=sede)
        v2 = visita_factory(sede=sede)  # Same sede

        from tests.factories import SedeFactory
        sede2 = SedeFactory(codigo='SED2')
        v3 = visita_factory(sede=sede2)

        current_sede_var.set(str(sede.id))

        # Default manager filters
        filtered = list(Visita.objects.all())
        assert len(filtered) == 2

        # all_objects bypasses filter
        all_results = list(Visita.all_objects.all())
        assert len(all_results) == 3


class TestManagerIntegration:
    """Integration tests with actual model managers."""

    def test_visita_objects_is_sede_scoped(self):
        """Visita.objects should be SedeScopedManager."""
        assert isinstance(Visita.objects, SedeScopedManager)

    def test_visita_all_objects_is_global(self):
        """Visita.all_objects should be GlobalManager."""
        assert isinstance(Visita.all_objects, GlobalManager)

    def test_carnet_objects_is_sede_scoped(self):
        """Carnet.objects should be SedeScopedManager."""
        assert isinstance(Carnet.objects, SedeScopedManager)

    def test_estacionamiento_objects_is_sede_scoped(self):
        """Estacionamiento.objects should be SedeScopedManager."""
        assert isinstance(Estacionamiento.objects, SedeScopedManager)

    def test_alerta_whatsapp_objects_is_sede_scoped(self):
        """AlertaWhatsApp.objects should be SedeScopedManager."""
        assert isinstance(AlertaWhatsApp.objects, SedeScopedManager)

    def test_incidente_objects_is_sede_scoped(self):
        """Incidente.objects should be SedeScopedManager."""
        assert isinstance(Incidente.objects, SedeScopedManager)

    def test_configuracion_sede_objects_is_default(self):
        """ConfiguracionSede.objects uses default Manager (inherits from UUIDModel, not SedeModelBase)."""
        # ConfiguracionSede has sede FK but uses UUIDModel base, not SedeModelBase
        assert isinstance(ConfiguracionSede.objects, models.Manager)
        assert not isinstance(ConfiguracionSede.objects, SedeScopedManager)

    def test_auditoria_objects_is_default(self):
        """Auditoria.objects should be default Manager (not sede-scoped)."""
        # Auditoria uses UUIDModel, not SedeModelBase
        assert isinstance(Auditoria.objects, models.Manager)
        assert not isinstance(Auditoria.objects, SedeScopedManager)


# Import models at module level
from apps.visitors.models import Visita
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.alerts.models import AlertaWhatsApp
from apps.audit.models import Incidente, Auditoria
from apps.tenants.models import ConfiguracionSede