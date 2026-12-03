from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView
from apps.core.throttles import LoginRateThrottle
from .serializers import CustomTokenObtainPairSerializer
import logging

logger = logging.getLogger(__name__)

class CustomLoginView(TokenObtainPairView):
    """Endpoint de Login seguro con retorno de sedes autorizadas."""
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [LoginRateThrottle]

    def post(self, request, *args, **kwargs):
        username = request.data.get('username', '<desconocido>') if isinstance(request.data, dict) else '<desconocido>'
        logger.info("Intento de login recibido para usuario=%s (Content-Type: %s)", username, request.content_type)
        return super().post(request, *args, **kwargs)
