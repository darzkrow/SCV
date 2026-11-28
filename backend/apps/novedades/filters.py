"""
Filtros avanzados para el Libro de Novedades.
Incluye full-text search en PostgreSQL.
"""
import django_filters
from django.db.models import Q
from .models import TurnoGuardia, EntradaNovedad


class TurnoGuardiaFilter(django_filters.FilterSet):
    """Filtros para TurnoGuardia."""
    fecha_inicio = django_filters.DateFilter(field_name='fecha', lookup_expr='gte')
    fecha_fin = django_filters.DateFilter(field_name='fecha', lookup_expr='lte')
    turno = django_filters.ChoiceFilter(choices=TurnoGuardia.TURNOS)
    is_closed = django_filters.BooleanFilter()
    guardia_relevo = django_filters.UUIDFilter(field_name='guardia_relevo_id')
    supervisor_cierre = django_filters.UUIDFilter(field_name='supervisor_cierre_id')
    numero_folio = django_filters.CharFilter(lookup_expr='icontains')
    
    class Meta:
        model = TurnoGuardia
        fields = ['fecha_inicio', 'fecha_fin', 'turno', 'is_closed', 
                  'guardia_relevo', 'supervisor_cierre', 'numero_folio']


class EntradaNovedadFilter(django_filters.FilterSet):
    """Filtros avanzados para EntradaNovedad con full-text search."""
    
    # Filtros básicos
    turno = django_filters.UUIDFilter(field_name='turno_id')
    tipo = django_filters.ChoiceFilter(choices=EntradaNovedad.TIPOS)
    severidad = django_filters.ChoiceFilter(choices=EntradaNovedad.SEVERIDADES)
    guardia = django_filters.UUIDFilter(field_name='guardia_id')
    ubicacion = django_filters.UUIDFilter(field_name='ubicacion_id')
    
    # Filtros de fecha
    fecha_inicio = django_filters.IsoDateTimeFilter(field_name='created_at', lookup_expr='gte')
    fecha_fin = django_filters.IsoDateTimeFilter(field_name='created_at', lookup_expr='lte')
    
    # Filtros de vinculación
    visita_ref = django_filters.UUIDFilter(field_name='visita_ref_id')
    vehiculo_ref = django_filters.UUIDFilter(field_name='vehiculo_ref_id')
    alerta_ref = django_filters.UUIDFilter(field_name='alerta_ref_id')
    
    # Filtro de Fe de Erratas
    es_fe_erratas = django_filters.BooleanFilter(field_name='corrige_a', lookup_expr='isnull', exclude=True)
    corrige_a = django_filters.UUIDFilter(field_name='corrige_a_id')
    
    # Filtro de estado
    is_locked = django_filters.BooleanFilter()
    
    # Búsqueda full-text en descripción y acciones
    search = django_filters.CharFilter(method='filter_search', label='Búsqueda texto libre')
    
    # Búsqueda en múltiples campos
    q = django_filters.CharFilter(method='filter_q', label='Búsqueda general')
    
    class Meta:
        model = EntradaNovedad
        fields = [
            'turno', 'tipo', 'severidad', 'guardia', 'ubicacion',
            'fecha_inicio', 'fecha_fin', 'visita_ref', 'vehiculo_ref',
            'alerta_ref', 'es_fe_erratas', 'corrige_a', 'is_locked',
            'search', 'q',
        ]
    
    def filter_search(self, queryset, name, value):
        """
        Full-text search en PostgreSQL usando SearchVector.
        Busca en descripcion y acciones_tomadas.
        """
        if not value:
            return queryset
        
        from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
        
        vector = SearchVector('descripcion', weight='A') + \
                 SearchVector('acciones_tomadas', weight='B')
        query = SearchQuery(value, config='spanish')
        
        return queryset.annotate(
            search=vector,
            rank=SearchRank(vector, query)
        ).filter(search=query).order_by('-rank')
    
    def filter_q(self, queryset, name, value):
        """
        Búsqueda general combinada: texto en descripción, acciones, tipo, guardia, etc.
        """
        if not value:
            return queryset
        
        # Búsqueda simple combinada (OR) para compatibilidad
        return queryset.filter(
            Q(descripcion__icontains=value) |
            Q(acciones_tomadas__icontains=value) |
            Q(tipo__icontains=value) |
            Q(guardia__username__icontains=value) |
            Q(guardia__first_name__icontains=value) |
            Q(guardia__last_name__icontains=value) |
            Q(guardia__nombre_completo__icontains=value) |
            Q(corrige_a__descripcion__icontains=value)
        ).distinct()


class TurnoGuardiaStatsFilter(django_filters.FilterSet):
    """Filtros para estadísticas."""
    fecha_inicio = django_filters.DateFilter(field_name='fecha', lookup_expr='gte')
    fecha_fin = django_filters.DateFilter(field_name='fecha', lookup_expr='lte')
    guardia_relevo = django_filters.UUIDFilter(field_name='guardia_relevo_id')
    
    class Meta:
        model = TurnoGuardia
        fields = ['fecha_inicio', 'fecha_fin', 'guardia_relevo']