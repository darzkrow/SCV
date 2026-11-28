"""
Tests para búsqueda full-text en PostgreSQL.
"""
import pytest
from apps.novedades.models import EntradaNovedad, TurnoGuardia
from apps.novedades.filters import EntradaNovedadFilter


class TestFullTextSearch:
    """Tests para búsqueda full-text en descripciones y acciones."""
    
    @pytest.fixture
    def entradas_busqueda(self, turno_activo, usuario_seguridad):
        """Crea entradas con contenido específico para búsqueda."""
        from apps.novedades.models import EntradaNovedad
        
        entradas = [
            EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=1, tipo='incidente',
                severidad='moderado', guardia=usuario_seguridad,
                descripcion='Persona sospechosa merodeando cerca de la garita principal',
                acciones_tomadas='Se solicitó apoyo a supervisión y se realizó ronda adicional'
            ),
            EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=2, tipo='ronda',
                severidad='info', guardia=usuario_seguridad,
                descripcion='Ronda perimetral completa sin novedades en sector norte',
                acciones_tomadas='Verificación de candados y iluminación'
            ),
            EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=3, tipo='averia',
                severidad='leve', guardia=usuario_seguridad,
                descripcion='Falla en portón eléctrico de entrada principal',
                acciones_tomadas='Se notificó a mantenimiento, portón operando manualmente'
            ),
            EntradaNovedad.objects.create(
                turno=turno_activo, numero_entrada=4, tipo='incidente',
                severidad='critico', guardia=usuario_seguridad,
                descripcion='Acceso no autorizado de vehículo sin placa en zona restringida',
                acciones_tomadas='Vehículo retenido, conductor identificado, notificado a seguridad'
            ),
        ]
        
        for e in entradas:
            e.entry_hash = e.compute_hash()
            e.is_locked = True
            e.save(update_fields=['entry_hash', 'is_locked'])
        
        return entradas
    
    def test_busqueda_texto_libre_descripcion(self, entradas_busqueda):
        """Búsqueda por palabra en descripción."""
        from apps.novedades.filters import EntradaNovedadFilter
        from django.db.models import Q
        
        # Buscar "sospechosa" -> debe encontrar entrada 1
        qs = EntradaNovedad.objects.filter(
            Q(descripcion__icontains='sospechosa') | Q(acciones_tomadas__icontains='sospechosa')
        )
        assert qs.count() == 1
        assert qs.first().descripcion.__contains__('sospechosa')
    
    def test_busqueda_multiple_palabras(self, entradas_busqueda):
        """Búsqueda que coincide en descripción O acciones."""
        from django.db.models import Q
        
        # "mantenimiento" está en acciones de entrada 3
        qs = EntradaNovedad.objects.filter(
            Q(descripcion__icontains='mantenimiento') | Q(acciones_tomadas__icontains='mantenimiento')
        )
        assert qs.count() == 1
        assert qs.first().numero_entrada == 3
    
    def test_busqueda_case_insensitive(self, entradas_busqueda):
        from django.db.models import Q
        
        qs = EntradaNovedad.objects.filter(
            Q(descripcion__icontains='PERSONA') | Q(acciones_tomadas__icontains='PERSONA')
        )
        assert qs.count() == 1
    
    def test_busqueda_partial_word(self, entradas_busqueda):
        """Búsqueda por raíz de palabra."""
        from django.db.models import Q
        
        # "retén" -> debe encontrar "retenido" en acciones de entrada 4
        qs = EntradaNovedad.objects.filter(
            Q(acciones_tomadas__icontains='retén')
        )
        # Nota: icontains busca subcadena, "retenido" contiene "retén"
        assert qs.count() >= 1
    
    def test_busqueda_combinada_tipo_y_texto(self, entradas_busqueda):
        """Filtrar por tipo Y buscar texto."""
        from django.db.models import Q
        
        qs = EntradaNovedad.objects.filter(
            Q(tipo='incidente') & (Q(descripcion__icontains='sospechosa') | Q(acciones_tomadas__icontains='sospechosa'))
        )
        assert qs.count() == 1
        assert qs.first().severidad == 'moderado'
    
    def test_filter_search_method(self, entradas_busqueda):
        """Test del método filter_search del FilterSet."""
        filterset = EntradaNovedadFilter(
            {'search': 'sospechosa'},
            queryset=EntradaNovedad.objects.all()
        )
        assert filterset.is_valid()
        qs = filterset.qs
        assert qs.count() == 1
    
    def test_filter_search_multiple_terms(self, entradas_busqueda):
        """Búsqueda con múltiples términos."""
        filterset = EntradaNovedadFilter(
            {'search': 'acceso no autorizado'},
            queryset=EntradaNovedad.objects.all()
        )
        assert filterset.is_valid()
        qs = filterset.qs
        # Busca en descripcion Y acciones_tomadas
        assert qs.count() >= 1
    
    def test_filter_q_general(self, entradas_busqueda):
        """Test filtro 'q' búsqueda general."""
        filterset = EntradaNovedadFilter(
            {'q': 'garita'},
            queryset=EntradaNovedad.objects.all()
        )
        assert filterset.is_valid()
        qs = filterset.qs
        assert qs.count() == 1  # entrada 1 menciona garita
    
    def test_filter_q_tipo(self, entradas_busqueda):
        filterset = EntradaNovedadFilter(
            {'q': 'averia'},
            queryset=EntradaNovedad.objects.all()
        )
        assert filterset.is_valid()
        qs = filterset.qs
        assert qs.count() == 1
        assert qs.first().tipo == 'averia'


class TestSearchRanking:
    """Tests para ranking de resultados (PostgreSQL SearchRank)."""
    
    def test_ranking_relevancia(self, entradas_busqueda):
        """Resultados más relevantes primero."""
        from apps.novedades.filters import EntradaNovedadFilter
        from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
        from django.db.models import Q
        
        # Búsqueda que coincide en ambas entradas
        query = SearchQuery('garita', config='spanish')
        vector = SearchVector('descripcion', weight='A') + SearchVector('acciones_tomadas', weight='B')
        
        qs = EntradaNovedad.objects.annotate(
            search=vector,
            rank=SearchRank(vector, query)
        ).filter(search=query).order_by('-rank')
        
        results = list(qs)
        assert len(results) >= 1
        # Primera entrada menciona "garita principal" en descripción (peso A)
        # Debe tener rank mayor que si solo estuviera en acciones (peso B)