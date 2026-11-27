from django.urls import path
from .views import CarnetViewSet, CarnetsDisponiblesView

# CarnetViewSet no usa router estándar porque solo implementamos list, create, partial_update, destroy
# Definimos las rutas manualmente para tener control total

carnet_list_create = CarnetViewSet.as_view({
    'get': 'list',
    'post': 'create',
})

carnet_detail = CarnetViewSet.as_view({
    'patch': 'partial_update',
    'delete': 'destroy',
})

urlpatterns = [
    # CRUD carnets
    path('', carnet_list_create, name='carnet-list-create'),
    path('<uuid:pk>/', carnet_detail, name='carnet-detail'),
    
    # Endpoint existente: carnets disponibles
    path('disponibles/', CarnetsDisponiblesView.as_view(), name='carnets-disponibles'),
]