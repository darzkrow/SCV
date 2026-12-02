from django.urls import path
from .views import (
    PushVapidKeyView,
    PushSubscribeView,
    PushUnsubscribeView,
    NotificacionVisitaListView,
    NotificacionVisitaAcuseView,
)

urlpatterns = [
    path('push/vapid-key/', PushVapidKeyView.as_view(), name='push-vapid-key'),
    path('push/subscribe/', PushSubscribeView.as_view(), name='push-subscribe'),
    path('push/unsubscribe/', PushUnsubscribeView.as_view(), name='push-unsubscribe'),
    path('llegadas/', NotificacionVisitaListView.as_view(), name='notificaciones-llegadas'),
    path('llegadas/<uuid:notif_id>/acuse/', NotificacionVisitaAcuseView.as_view(), name='notificaciones-llegada-acuse'),
]
