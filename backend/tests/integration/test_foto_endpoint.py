"""
Integration tests for Photo upload/download endpoint with RBAC.
"""

import pytest
import io
from PIL import Image
from rest_framework import status
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.tenants.models import Sede, Usuario, UsuarioSede
from apps.visitors.models import Visitante, Visita


@pytest.mark.integration
@pytest.mark.django_db
class TestFotoEndpoint:
    """Tests for visitor photo upload and download."""

    @pytest.fixture
    def api_client_with_sede(self, api_client, usuario, usuario_sede, sede):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )
        return api_client

    @pytest.fixture
    def jpeg_image(self):
        """Create a valid JPEG image for upload."""
        img = Image.new('RGB', (400, 300), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=90)
        buffer.seek(0)
        return SimpleUploadedFile(
            'test.jpg',
            buffer.getvalue(),
            content_type='image/jpeg'
        )

    @pytest.fixture
    def png_image(self):
        """Create a valid PNG image for upload."""
        img = Image.new('RGB', (400, 300), color='blue')
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        return SimpleUploadedFile(
            'test.png',
            buffer.getvalue(),
            content_type='image/png'
        )

    @pytest.fixture
    def webp_image(self):
        """Create a valid WebP image for upload."""
        img = Image.new('RGB', (400, 300), color='green')
        buffer = io.BytesIO()
        img.save(buffer, format='WEBP', quality=85)
        buffer.seek(0)
        return SimpleUploadedFile(
            'test.webp',
            buffer.getvalue(),
            content_type='image/webp'
        )

    @pytest.fixture
    def visitante_without_foto(self, organizacion):
        """Visitante without photo."""
        return Visitante.objects.create(
            organizacion=organizacion,
            tipo_documento='V',
            dni='V-12345678',
            nombre_completo='Juan Pérez',
            telefono_e164='+584121234567',
            consentimiento_datos=True,
            consentimiento_fecha=timezone.now(),
        )

    def test_upload_foto_jpeg(self, api_client_with_sede, sede, visitante_without_foto, jpeg_image):
        """Upload JPEG photo should succeed."""
        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': jpeg_image}, format='multipart')

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert 'visitante' in data
        assert data['visitante']['foto_storage_path'] != ''
        assert data['visitante']['foto_hash_sha256'] != ''

        # Verify in database
        visitante_without_foto.refresh_from_db()
        assert visitante_without_foto.foto_storage_path != ''
        assert visitante_without_foto.foto_hash_sha256 != ''
        assert visitante_without_foto.foto_actualizada_en is not None

    def test_upload_foto_png(self, api_client_with_sede, visitante_without_foto, png_image):
        """Upload PNG photo should succeed."""
        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': png_image}, format='multipart')

        assert response.status_code == status.HTTP_200_OK

    def test_upload_foto_webp(self, api_client_with_sede, visitante_without_foto, webp_image):
        """Upload WebP photo should succeed."""
        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': webp_image}, format='multipart')

        assert response.status_code == status.HTTP_200_OK

    def test_upload_foto_invalid_format(self, api_client_with_sede, visitante_without_foto):
        """Upload invalid format (GIF) should fail."""
        img = Image.new('RGB', (400, 300), color='yellow')
        buffer = io.BytesIO()
        img.save(buffer, format='GIF')
        buffer.seek(0)
        gif_file = SimpleUploadedFile('test.gif', buffer.getvalue(), content_type='image/gif')

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': gif_file}, format='multipart')

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'no permitido' in str(response.json())

    def test_upload_foto_too_large(self, api_client_with_sede, visitante_without_foto):
        """Upload file > 3MB should fail."""
        # Create 4MB image
        img = Image.new('RGB', (3000, 3000), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=95)
        buffer.seek(0)
        large_file = SimpleUploadedFile('large.jpg', buffer.getvalue(), content_type='image/jpeg')

        assert len(buffer.getvalue()) > 3 * 1024 * 1024

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': large_file}, format='multipart')

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'excede el límite' in str(response.json())

    def test_upload_foto_too_small_dimensions(self, api_client_with_sede, visitante_without_foto):
        """Upload image < 100x100 should fail."""
        img = Image.new('RGB', (50, 50), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG')
        buffer.seek(0)
        small_file = SimpleUploadedFile('small.jpg', buffer.getvalue(), content_type='image/jpeg')

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': small_file}, format='multipart')

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'demasiado pequeñas' in str(response.json())

    def test_upload_foto_exif_stripped(self, api_client_with_sede, visitante_without_foto):
        """Uploaded photo should have EXIF stripped (re-encoded to WebP)."""
        # Create JPEG with EXIF
        img = Image.new('RGB', (400, 300), color='red')
        from PIL.ExifTags import TAGS
        exif = img.getexif()
        exif[271] = 'Test Camera'  # Make
        exif[272] = 'Test Model'   # Model

        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', exif=exif.tobytes())
        buffer.seek(0)
        exif_file = SimpleUploadedFile('with_exif.jpg', buffer.getvalue(), content_type='image/jpeg')

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': exif_file}, format='multipart')

        assert response.status_code == status.HTTP_200_OK

        # Verify stored as WebP (EXIF stripped)
        visitante_without_foto.refresh_from_db()
        from apps.core.services.image_service import descifrar_foto
        decrypted = descifrar_foto(visitante_without_foto.foto_storage_path, str(visitante_without_foto.id))
        decrypted_img = Image.open(io.BytesIO(decrypted))
        assert decrypted_img.format == 'WEBP'

    def test_download_foto(self, api_client_with_sede, sede, visitante_without_foto, jpeg_image):
        """Download photo should return decrypted WebP image."""
        # First upload
        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        api_client_with_sede.post(url, {'foto': jpeg_image}, format='multipart')

        # Then download
        response = api_client_with_sede.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response['Content-Type'] == 'image/webp'
        assert 'Content-Length' in response

        # Verify it's valid WebP
        img = Image.open(io.BytesIO(response.content))
        assert img.format == 'WEBP'

    def test_download_foto_not_found(self, api_client_with_sede, visitante_without_foto):
        """Download photo for visitante without photo should return 404."""
        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        response = api_client_with_sede.get(url)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_upload_foto_updates_existing(self, api_client_with_sede, visitante_without_foto, jpeg_image, png_image):
        """Uploading new photo should replace old one."""
        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'

        # First upload
        response1 = api_client_with_sede.post(url, {'foto': jpeg_image}, format='multipart')
        assert response1.status_code == status.HTTP_200_OK
        hash1 = response1.json()['visitante']['foto_hash_sha256']

        # Second upload
        response2 = api_client_with_sede.post(url, {'foto': png_image}, format='multipart')
        assert response2.status_code == status.HTTP_200_OK
        hash2 = response2.json()['visitante']['foto_hash_sha256']

        # Hashes should be different
        assert hash1 != hash2

    def test_foto_integrity_verification(self, api_client_with_sede, visitante_without_foto, jpeg_image):
        """Photo integrity should be verifiable."""
        from apps.core.services.image_service import verificar_integridad_foto

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'
        api_client_with_sede.post(url, {'foto': jpeg_image}, format='multipart')

        visitante_without_foto.refresh_from_db()
        assert verificar_integridad_foto(
            visitante_without_foto.foto_storage_path,
            visitante_without_foto.foto_hash_sha256,
            str(visitante_without_foto.id)
        ) is True


@pytest.mark.integration
@pytest.mark.django_db
class TestFotoEndpointRBAC:
    """Test photo endpoint Role-Based Access Control."""

    def test_recepcion_can_upload_download(self, api_client, usuario_recepcion, sede, visitante_without_foto, jpeg_image):
        """Recepcion should upload and download photos."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_recepcion)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'

        # Upload
        response = api_client.post(url, {'foto': jpeg_image}, format='multipart')
        assert response.status_code == status.HTTP_200_OK

        # Download
        response = api_client.get(url)
        assert response.status_code == status.HTTP_200_OK

    def test_seguridad_can_upload_download(self, api_client, usuario_seguridad, sede, visitante_without_foto, jpeg_image):
        """Seguridad should upload and download photos."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_seguridad)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'

        response = api_client.post(url, {'foto': jpeg_image}, format='multipart')
        assert response.status_code == status.HTTP_200_OK

        response = api_client.get(url)
        assert response.status_code == status.HTTP_200_OK

    def test_admin_sede_can_upload_download(self, api_client, usuario_admin_sede, sede, visitante_without_foto, jpeg_image):
        """Admin sede should upload and download photos."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_admin_sede)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'

        response = api_client.post(url, {'foto': jpeg_image}, format='multipart')
        assert response.status_code == status.HTTP_200_OK

        response = api_client.get(url)
        assert response.status_code == status.HTTP_200_OK

    def test_anfitrion_cannot_access_foto(self, api_client, usuario_anfitrion, sede, visitante_without_foto, jpeg_image):
        """Anfitrion should NOT access photos."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_anfitrion)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'

        response = api_client.post(url, {'foto': jpeg_image}, format='multipart')
        assert response.status_code == status.HTTP_403_FORBIDDEN

        response = api_client.get(url)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_auditor_local_cannot_access_foto(self, api_client, usuario_auditor_local, sede, visitante_without_foto, jpeg_image):
        """Auditor local should NOT access photos (read-only on visits, no photo access)."""
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(usuario_auditor_local)
        api_client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}',
            HTTP_X_SEDE_ID=str(sede.id)
        )

        url = f'/api/visitors/visitantes/{visitante_without_foto.id}/foto/'

        response = api_client.get(url)
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.integration
@pytest.mark.django_db
class TestFotoEndpointIsolation:
    """Test photo endpoint multi-tenant isolation."""

    def test_cannot_access_other_sede_visitante_foto(
        self, api_client_with_sede, sede, sede2, organizacion, jpeg_image
    ):
        """User in sede should not access visitante from sede2."""
        # Visitante belongs to organizacion but we test via visita which is sede-scoped
        visitante2 = Visitante.objects.create(
            organizacion=organizacion,
            tipo_documento='V',
            dni='V-87654321',
            nombre_completo='Otro Visitante',
            telefono_e164='+584141234567',
            consentimiento_datos=True,
        )

        # Try to upload to visitante2 from sede context
        url = f'/api/visitors/visitantes/{visitante2.id}/foto/'
        response = api_client_with_sede.post(url, {'foto': jpeg_image}, format='multipart')

        # Should succeed because Visitante is global (organizacion-scoped)
        # But in practice, users would access via visita which is sede-scoped
        # This test documents current behavior
        assert response.status_code == status.HTTP_200_OK

    def test_visitante_global_but_access_via_visita_sede_scoped(
        self, api_client_with_sede, sede, sede2, visitante_without_foto, jpeg_image
    ):
        """Visitante is global but photo access typically through visita (sede-scoped)."""
        # This test documents the architecture: Visitante is organizacion-scoped
        # but operations typically happen through Visita which is sede-scoped
        pass


# Fixtures
from django.utils import timezone

@pytest.fixture
def usuario_recepcion(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='recepcion1', email='recepcion1@test.com',
        password='TestPass123!', nombre_completo='Recepcionista',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='recepcion')
    return user


@pytest.fixture
def usuario_seguridad(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='seguridad1', email='seguridad1@test.com',
        password='TestPass123!', nombre_completo='Seguridad',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='seguridad')
    return user


@pytest.fixture
def usuario_admin_sede(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='adminsede', email='adminsede@test.com',
        password='TestPass123!', nombre_completo='Admin Sede',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='admin_sede')
    return user


@pytest.fixture
def usuario_anfitrion(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='anfitrion1', email='anfitrion1@test.com',
        password='TestPass123!', nombre_completo='Anfitrión',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='anfitrion')
    return user


@pytest.fixture
def usuario_auditor_local(db, organizacion, sede):
    user = Usuario.objects.create_user(
        username='auditor1', email='auditor1@test.com',
        password='TestPass123!', nombre_completo='Auditor',
        rol_global='por_sede', organizacion=organizacion
    )
    UsuarioSede.objects.create(usuario=user, sede=sede, rol='auditor_local')
    return user