from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView
from .serializers import CustomTokenObtainPairSerializer
import logging

logger = logging.getLogger(__name__)

class CustomLoginView(TokenObtainPairView):
    """Endpoint de Login seguro con retorno de sedes autorizadas."""
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        logger.info(f"Login request received - Content-Type: {request.content_type}")
        logger.info(f"Login request body: {request.body}")
        logger.info(f"Login request data: {request.data}")
        return super().post(request, *args, **kwargs)
