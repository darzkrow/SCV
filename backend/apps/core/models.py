import uuid
from django.db import models
from .managers import SedeScopedManager, GlobalManager

class UUIDModel(models.Model):
    """Modelo base abstracto que utiliza UUID v4 como clave primaria."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True

class TimeStampedModel(UUIDModel):
    """Modelo abstracto con timestamps de auditoría temporal."""
    creado_en = models.DateTimeField(auto_now_add=True, verbose_name='Creado en')
    actualizado_en = models.DateTimeField(auto_now=True, verbose_name='Actualizado en')

    class Meta:
        abstract = True


class Perfil(models.Model):
    """Perfil extendido del usuario."""
    user = models.OneToOneField(
        'tenants.Usuario',
        on_delete=models.CASCADE,
        related_name='perfil',
        verbose_name='Usuario'
    )
    telefono = models.CharField(max_length=20, blank=True, null=True)
    direccion = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = 'Perfil de Usuario'
        verbose_name_plural = 'Perfiles de Usuario'

    def __str__(self):
        return f"Perfil de {self.user.username}"


class SedeModelBase(TimeStampedModel):
    """
    Modelo abstracto para todas las entidades operativas de una sede.
    Incorpora el campo sede_id y el manager de aislamiento multi-tenant.
    """
    sede = models.ForeignKey(
        'tenants.Sede',
        on_delete=models.CASCADE,
        related_name='%(class)s_set',
        verbose_name='Sede Operativa'
    )

    # Manager con filtrado automático por sede activa
    objects = SedeScopedManager()
    # Manager global sin filtro para reportes y bypass administrativo
    all_objects = GlobalManager()

    class Meta:
        abstract = True
        indexes = [
            models.Index(fields=['sede', 'creado_en'], name='%(app_label)s_%(class)s_idx'),
        ]


class FicheroByte(TimeStampedModel):
    """
    Almacén binario en PostgreSQL para fotografías y adjuntos sanitizados en WebP
    y cifrados con AES-256-GCM.
    """
    ENTIDAD_CHOICES = [
        ('visitante_foto', 'Foto de Visitante'),
        ('novedad_adjunto', 'Adjunto de Novedad'),
    ]

    entidad_tipo = models.CharField(
        max_length=50,
        choices=ENTIDAD_CHOICES,
        default='visitante_foto',
        db_index=True,
    )
    entidad_id = models.UUIDField(db_index=True)
    mime_type = models.CharField(max_length=50, default='image/webp')
    tamano_bytes = models.PositiveIntegerField(default=0)
    hash_sha256 = models.CharField(max_length=64)
    contenido_cifrado = models.BinaryField()

    class Meta(TimeStampedModel.Meta):
        db_table = 'ficherobyte'
        verbose_name = 'Fichero Binario WebP'
        verbose_name_plural = 'Ficheros Binarios WebP'
        indexes = [
            models.Index(fields=['entidad_tipo', 'entidad_id'], name='ficherobyte_entidad_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['entidad_tipo', 'entidad_id'],
                condition=models.Q(entidad_tipo='visitante_foto'),
                name='uq_ficherobyte_visitante_foto',
            ),
        ]

    def __str__(self):
        return f"FicheroByte({self.entidad_tipo}:{self.entidad_id}, {self.mime_type}, {self.tamano_bytes}B)"
