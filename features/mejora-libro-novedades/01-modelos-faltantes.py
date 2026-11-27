# 🔧 Modelos Faltantes Críticos para Libro de Novedades
## Para agregar a los modelos existentes del SCGV

---

## 1. AreaSede - En backend/apps/tenants/models.py

```python
class AreaSede(UUIDModel):
    """Zonas/áreas físicas dentro de una sede para ubicación de novedades"""
    sede = models.ForeignKey(
        'Sede', 
        on_delete=models.CASCADE, 
        related_name='areas'
    )
    codigo = models.CharField(max_length=20, verbose_name='Código de Área')
    nombre = models.CharField(max_length=100, verbose_name='Nombre del Área')
    descripcion = models.TextField(blank=True, verbose_name='Descripción')
    activa = models.BooleanField(default=True, verbose_name='Activa')
    
    class Meta:
        db_table = 'area_sede'
        verbose_name = 'Área de Sede'
        verbose_name_plural = 'Áreas de Sede'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'codigo'], name='uq_area_sede_codigo')
        ]
        indexes = [
            models.Index(fields=['sede', 'activa']),
        ]

    def __str__(self):
        return f"{self.sede.codigo} - {self.codigo}: {self.nombre}"
```

---

## 2. Vehiculo - En backend/apps/visitors/models.py (separado de Estacionamiento)

```python
class Vehiculo(UUIDModel):
    """Registro de vehículos independiente del estacionamiento - para vinculación en novedades"""
    sede = models.ForeignKey(
        'tenants.Sede', 
        on_delete=models.CASCADE, 
        related_name='vehiculos'
    )
    placa = models.CharField(max_length=20, verbose_name='Placa / Matrícula')
    marca_modelo = models.CharField(max_length=80, blank=True, verbose_name='Marca y Modelo')
    color = models.CharField(max_length=40, blank=True, verbose_name='Color')
    propietario_nombre = models.CharField(max_length=120, blank=True, verbose_name='Nombre del Propietario')
    propietario_documento = models.CharField(max_length=25, blank=True, verbose_name='Documento del Propietario')
    activo = models.BooleanField(default=True, verbose_name='Activo')
    
    class Meta:
        db_table = 'vehiculo'
        verbose_name = 'Vehículo Registrado'
        verbose_name_plural = 'Vehículos Registrados'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'placa'], name='uq_vehiculo_sede_placa')
        ]
        indexes = [
            models.Index(fields=['sede', 'activo']),
            models.Index(fields=['placa']),
        ]

    def __str__(self):
        return f"{self.sede.codigo} - {self.placa}"
```

---

## 3. Corrección en EntradaNovedad - Referencia a AlertaWhatsApp

En el modelo `EntradaNovedad` (feature document línea 352-353), cambiar:

```python
# ANTES (incorrecto - no existe model Alerta)
alerta_ref = models.ForeignKey('alerts.Alerta', on_delete=models.SET_NULL, ...)

# DESPUÉS (correcto - usa AlertaWhatsApp existente)
alerta_ref = models.ForeignKey(
    'alerts.AlertaWhatsApp', 
    on_delete=models.SET_NULL,
    null=True, blank=True,
    related_name='novedades_vinculadas',
    verbose_name='Alerta WhatsApp Relacionada'
)
```

---

## 4. Migraciones Requeridas

```bash
# Crear migraciones para los nuevos modelos
python manage.py makemigrations tenants --name add_area_sede
python manage.py makemigrations visitors --name add_vehiculo
python manage.py makemigrations novedades --name inicial  # Cuando se cree la app
python manage.py migrate
```

---

## 5. Actualización de .env.example

```env
# Libro de Novedades
NOVEDADES_HMAC_KEY=base64:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
NOVEDADES_RETENTION_DAYS=1095
NOVEDADES_ADJUNTOS_MAX_SIZE_MB=2
NOVEDADES_QR_VALIDATE_BASE_URL=https://scgv.hidroven.gob.ve/api/novedades/validate/

# Rotación automática de HMAC (días)
NOVEDADES_HMAC_ROTATION_DAYS=180
```

---

## 6. Dependencias Python (requirements.txt)

```txt
# Libro de Novedades
qrcode[pil]==8.x          # Generación de QR
weasyprint==62.x          # PDF desde HTML/CSS
django-filter>=23.x       # Filtros avanzados en DRF
python-magic==0.4.27      # Validación real de MIME type adjuntos
```

---

*Este archivo contiene los modelos faltantes críticos que deben implementarse ANTES de iniciar Sprint 1 del Libro de Novedades.*