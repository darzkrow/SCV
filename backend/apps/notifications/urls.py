from django.urls import path
from .views import SendNotificationView, NotificationConfigView

urlpatterns = [
    path('enviar/', SendNotificationView.as_view(), name='notificacion-enviar'),
    path('config/', NotificationConfigView.as_view(), name='notificacion-config'),
]
