from django.http import JsonResponse
from django.views import View
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from apps.visitors.models import Visita
from apps.badges.models import Carnet
import json


@method_decorator(csrf_exempt, name='dispatch')
class AlertaVerifyView(View):
    """
    Endpoint interno para verificación de alertas por el worker de Rust.
    
    GET /api/internal/alertas/{alerta_id}/verify/
    
    No requiere autenticación (solo red interna).
    Retorna: { "carnet_devuelto": bool, "visita_estado": "string", "carnet_estado": "string" }
    """
    
    def get(self, request, alerta_id):
        try:
            # La alerta_id corresponde al ID de la Visita
            visita = Visita.objects.select_related('carnet').get(codigo_visita=alerta_id)
        except Visita.DoesNotExist:
            return JsonResponse(
                {'error': 'Visita no encontrada'},
                status=404
            )
        
        # Verificar si el carnet fue devuelto
        carnet_devuelto = False
        carnet_estado = 'SIN_CARNET'
        
        if visita.carnet:
            carnet_estado = visita.carnet.estado
            # El carnet se considera devuelto si está en estado DISPONIBLE
            carnet_devuelto = visita.carnet.estado == Carnet.ESTADOS[0][0]  # 'DISPONIBLE'
        
        visita_estado = visita.estado
        
        # La alerta ya no es necesaria si:
        # 1. La visita ya no está EN_INSTALACIONES (salió, fue cancelada, expiró, etc.)
        # 2. El carnet ya está DISPONIBLE (devuelto)
        requires_alert = (visita_estado == 'EN_INSTALACIONES' and not carnet_devuelto)
        
        return JsonResponse({
            'carnet_devuelto': carnet_devuelto,
            'visita_estado': visita_estado,
            'carnet_estado': carnet_estado,
            'requires_alert': requires_alert,
        })


@method_decorator(csrf_exempt, name='dispatch')
class SedesActivasView(View):
    """
    Endpoint interno para obtener sedes activas con configuración.
    
    GET /api/internal/sedes/activas/
    """
    
    def get(self, request):
        from apps.tenants.models import Sede
        
        sedes = Sede.objects.filter(activo=True).values(
            'id', 'nombre', 'codigo', 'zona_horaria', 'tiempo_gracia_minutos'
        )
        
        result = []
        for sede in sedes:
            result.append({
                'id': str(sede['id']),
                'nombre': sede['nombre'],
                'codigo': sede['codigo'],
                'zona_horaria': sede['zona_horaria'],
                'tiempo_gracia_minutos': sede['tiempo_gracia_minutos'],
                'whatsapp': {
                    'phone_id': '',  # Se configura por sede
                    'access_token': '',
                    'api_version': 'v18.0',
                },
                'activo': True,
            })
        
        return JsonResponse({'sedes': result})


@method_decorator(csrf_exempt, name='dispatch')
class SedeConfigView(View):
    """
    Endpoint interno para obtener configuración de una sede específica.
    
    GET /api/internal/sedes/{sede_id}/config/
    """
    
    def get(self, request, sede_id):
        from apps.tenants.models import Sede
        
        try:
            sede = Sede.objects.get(id=sede_id, activo=True)
        except Sede.DoesNotExist:
            return JsonResponse(
                {'error': 'Sede no encontrada'},
                status=404
            )
        
        return JsonResponse({
            'id': str(sede.id),
            'nombre': sede.nombre,
            'codigo': sede.codigo,
            'zona_horaria': sede.zona_horaria,
            'tiempo_gracia_minutos': sede.tiempo_gracia_minutos,
            'whatsapp': {
                'phone_id': getattr(sede, 'whatsapp_phone_id', ''),
                'access_token': getattr(sede, 'whatsapp_access_token', ''),
                'api_version': 'v18.0',
            },
            'activo': sede.activo,
        })


@method_decorator(csrf_exempt, name='dispatch')
class InternalHealthView(View):
    """
    Endpoint de health check interno.
    
    GET /api/internal/health/
    """
    
    def get(self, request):
        return JsonResponse({
            'status': 'healthy',
            'timestamp': timezone.now().isoformat(),
        })