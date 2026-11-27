from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView
from .serializers import CustomTokenObtainPairSerializer

class CustomLoginView(TokenObtainPairView):
    """Endpoint de Login seguro con retorno de sedes autorizadas."""
    serializer_class = CustomTokenObtainPairSerializer
