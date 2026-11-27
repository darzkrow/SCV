from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from apps.core.config_resolver import ConfigResolver
from apps.tenants.models import Organizacion


class OrganizacionBrandingView(APIView):
    """
    GET /api/org/branding/
    Endpoint PÚBLICO (sin auth) para obtener branding básico por subdominio/dominio
    Headers opcionales: X-Subdomain, X-Domain
    """
    permission_classes = []  # Público
    
    def get(self, request):
        # Resolver organización por subdominio o dominio personalizado
        subdomain = request.headers.get('X-Subdomain')
        domain = request.headers.get('X-Domain')
        
        # TODO: Resolver organización por dominio/subdominio
        # Por ahora, retornar config de la primera organización activa
        org = Organizacion.objects.filter(activa=True).first()
        if not org:
            return Response({'branding': ConfigResolver._fallback_config()['branding']})
        
        config = ConfigResolver.get_org_config(str(org.id))
        return Response({'branding': config['branding']})


class ConfiguracionEfectivaView(APIView):
    """
    GET /api/sedes/{sede_id}/configuracion-efectiva/
    Endpoint PRIVADO (requiere auth + X-Sede-Id) para obtener config completa efectiva
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, sede_id):
        config = ConfigResolver.get_effective_config(sede_id)
        return Response({'config': config})