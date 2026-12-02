from django.urls import path
from .views import (
    SendNotificationView,
    NotificationConfigView,
    PushVapidKeyView,
    PushSubscribeView,
    PushUnsubscribeView,
)

urlpatterns = [
    path('enviar/', SendNotificationView.as_view(), name='notificacion-enviar'),
    path('config/', NotificationConfigView.as_view(), name='notificacion-config'),
    path('push/vapid-key/', PushVapidKeyView.as_view(), name='push-vapid-key'),
    path('push/subscribe/', PushSubscribeView.as_view(), name='push-subscribe'),
    path('push/unsubscribe/', PushUnsubscribeView.as_view(), name='push-unsubscribe'),
]
