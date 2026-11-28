"""
PDFService - Generación de PDF oficial del Libro de Novedades.
Usa WeasyPrint para renderizado HTML/CSS -> PDF.
Incluye QR JWT, HMAC, branding dinámico y leyenda legal LMDFE.
"""
import logging
import base64
import qrcode
from io import BytesIO
from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone
from apps.novedades.services.hash_service import HashService

logger = logging.getLogger('scgv.novedades.pdf')

# Lazy import for WeasyPrint (requires GTK/Pango - not available on Windows dev)
def _get_weasyprint():
    try:
        from weasyprint import HTML, CSS
        return HTML, CSS
    except OSError as e:
        logger.warning(f"WeasyPrint no disponible (requiere GTK/Pango): {e}")
        return None, None


class PDFService:
    """
    Servicio para generación de PDFs oficiales del Libro de Novedades.
    """
    
    # Configuración
    TEMPLATE_NAME = 'novedades/pdf_turno.html'
    QR_VERSION = 1
    QR_ERROR_CORRECTION = qrcode.constants.ERROR_CORRECT_Q  # 25% corrección
    QR_BOX_SIZE = 10
    QR_BORDER = 4
    
    # Leyenda legal LMDFE
    LEYENDA_LEGAL = (
        "Documento generado electrónicamente con valor equivalente al manuscrito "
        "según Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE) Art. 16."
    )
    
    @classmethod
    def _generate_qr_image(cls, qr_token: str) -> str:
        """
        Genera imagen QR como base64 PNG.
        """
        qr = qrcode.QRCode(
            version=cls.QR_VERSION,
            error_correction=cls.QR_ERROR_CORRECTION,
            box_size=cls.QR_BOX_SIZE,
            border=cls.QR_BORDER,
        )
        qr.add_data(qr_token)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        return base64.b64encode(buffer.getvalue()).decode()
    
    @classmethod
    def _get_branding_tokens(cls, sede_id: str) -> dict:
        """Obtiene tokens de branding resueltos para la sede."""
        try:
            from apps.branding.services import resolve_tema
            return resolve_tema(sede_id)
        except Exception:
            # Fallback a defaults
            from apps.branding.services import SYSTEM_DEFAULTS
            return SYSTEM_DEFAULTS
    
    @classmethod
    def generate_turno_pdf(cls, turno) -> bytes:
        """
        Genera PDF oficial del turno de guardia.
        Retorna bytes del PDF.
        """
        from apps.novedades.models import EntradaNovedad
        
        # Obtener entradas ordenadas
        entradas = list(turno.entradas.all().order_by('numero_entrada'))
        
        # Verificar que el turno esté cerrado
        if not turno.is_closed:
            raise ValueError("Solo turnos cerrados pueden generar PDF")
        
        # Verificar seal_hash
        seal_verification = HashService.verify_turno_integrity(turno)
        if not seal_verification['valid']:
            logger.warning(f"Generando PDF para turno con integridad comprometida: {turno.id}")
        
        # Generar QR token
        qr_token = HashService.generate_qr_token(
            turno_id=str(turno.id),
            sede_id=str(turno.sede_id),
            folio=turno.numero_folio,
            fecha=turno.fecha.isoformat(),
            seal_hash=turno.seal_hash,
        )
        
        # Generar QR imagen
        qr_base64 = cls._generate_qr_image(qr_token)
        
        # Obtener branding
        branding = cls._get_branding_tokens(str(turno.sede_id))
        
        # Preparar contexto para template
        context = {
            'turno': turno,
            'entradas': entradas,
            'qr_base64': qr_base64,
            'qr_token': qr_token,
            'seal_hash': turno.seal_hash,
            'branding': branding,
            'leyenda_legal': cls.LEYENDA_LEGAL,
            'fecha_generacion': timezone.now(),
            'validate_url': f"{getattr(settings, 'NOVEDADES_QR_VALIDATE_BASE_URL', '')}{turno.numero_folio}/",
        }
        
        # Renderizar HTML
        html_string = render_to_string(cls.TEMPLATE_NAME, context)
        
        # Generar PDF con WeasyPrint (lazy import)
        HTML, CSS = _get_weasyprint()
        if HTML is None:
            raise RuntimeError("WeasyPrint no disponible. Requiere GTK/Pango. Ejecutar en entorno Linux/Docker.")
        
        pdf_buffer = BytesIO()
        
        # CSS adicional para impresión
        pdf_css = CSS(string='''
            @page {
                size: A4;
                margin: 2cm;
                @top-center {
                    content: "LIBRO DE NOVEDADES - " attr(data-folio);
                    font-size: 10pt;
                    color: #666;
                }
                @bottom-center {
                    content: "Página " counter(page) " de " counter(pages);
                    font-size: 9pt;
                    color: #999;
                }
            }
            body { font-family: "Inter", "Helvetica", sans-serif; font-size: 11pt; }
            .header { border-bottom: 2px solid #1e3a5f; padding-bottom: 10px; margin-bottom: 20px; }
            .footer { border-top: 1px solid #ccc; padding-top: 10px; margin-top: 30px; font-size: 9pt; color: #666; }
            .qr-container { text-align: center; margin: 20px 0; }
            .qr-container img { max-width: 150px; }
            table { width: 100%; border-collapse: collapse; margin: 15px 0; }
            th, td { border: 1px solid #ddd; padding: 8px; text-align: left; font-size: 10pt; }
            th { background-color: #f0f0f0; font-weight: bold; }
            .severidad-critico { background-color: #fee2e2; color: #dc2626; }
            .severidad-moderado { background-color: #fef3c7; color: #d97706; }
            .severidad-leve { background-color: #f3f4f6; color: #6b7280; }
            .severidad-info { background-color: #dbeafe; color: #2563eb; }
        ''')
        
        HTML(string=html_string).write_pdf(
            pdf_buffer,
            stylesheets=[pdf_css],
            presentational_hints=True
        )
        
        pdf_content = pdf_buffer.getvalue()
        
        # Calcular y agregar HMAC al PDF (metadata)
        hmac_hash = HashService.compute_pdf_hmac(pdf_content)
        
        # Agregar HMAC como metadata del PDF (opcional: embed en PDF)
        # WeasyPrint no soporta metadata embedding directo fácilmente
        # Se puede agregar como campo en el template o guardar por separado
        
        return pdf_content
    
    @classmethod
    def generate_pdf_with_hmac_metadata(cls, turno) -> tuple:
        """
        Genera PDF y retorna (pdf_bytes, hmac_hash).
        """
        pdf_bytes = cls.generate_turno_pdf(turno)
        hmac_hash = HashService.compute_pdf_hmac(pdf_bytes)
        return pdf_bytes, hmac_hash


# Template HTML para el PDF (se puede mover a archivo .html separado)
PDF_TEMPLATE_HTML = '''
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Libro de Novedades - {{ turno.numero_folio }}</title>
</head>
<body>
    <div class="header">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <div>
                {% if branding.urlLogoPrincipal %}
                    <img src="{{ branding.urlLogoPrincipal }}" alt="Logo" style="height: 60px;">
                {% else %}
                    <h1 style="margin: 0; color: {{ branding.colorPrimary }};">{{ branding.nombreSistema }} · {{ branding.nombreCorto }}</h1>
                {% endif %}
            </div>
            <div style="text-align: right; font-size: 10pt;">
                <strong>Folio:</strong> {{ turno.numero_folio }}<br>
                <strong>Sede:</strong> {{ branding.sedeNombre }} ({{ branding.sedeCodigo }})<br>
                <strong>Turno:</strong> {{ turno.get_turno_display }}<br>
                <strong>Fecha:</strong> {{ turno.fecha|date:"d/m/Y" }}<br>
                <strong>Guardia:</strong> {{ turno.guardia_relevo.get_full_name|default:turno.guardia_relevo.username }}
            </div>
        </div>
    </div>

    <table>
        <thead>
            <tr>
                <th style="width: 5%;">N°</th>
                <th style="width: 12%;">Hora</th>
                <th style="width: 18%;">Tipo</th>
                <th style="width: 12%;">Severidad</th>
                <th style="width: 12%;">Guardia</th>
                <th style="width: 41%;">Descripción</th>
            </tr>
        </thead>
        <tbody>
            {% for entrada in entradas %}
            <tr class="severidad-{{ entrada.severidad }}">
                <td>{{ entrada.numero_entrada }}</td>
                <td>{{ entrada.created_at|time:"H:i" }}</td>
                <td>{{ entrada.get_tipo_display }}</td>
                <td><strong>{{ entrada.get_severidad_display }}</strong></td>
                <td>{{ entrada.guardia.get_full_name|default:entrada.guardia.username }}</td>
                <td>{{ entrada.descripcion }}{% if entrada.acciones_tomadas %} — <em>Acciones:</em> {{ entrada.acciones_tomadas }}{% endif %}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>

    <div class="footer">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;">
            <div>
                <strong>Cierre de Turno:</strong><br>
                Supervisor: {{ turno.supervisor_cierre.get_full_name|default:turno.supervisor_cierre.username|default:"Pendiente" }}<br>
                Fecha/Hora: {{ turno.hora_fin|date:"d/m/Y H:i"|default:"No cerrado" }}
            </div>
            <div class="qr-container">
                <img src="data:image/png;base64,{{ qr_base64 }}" alt="QR Validación">
                <br><small>Escanee para validar integridad</small>
            </div>
            <div style="text-align: right;">
                <strong>Hash de Integridad (SHA-256):</strong><br>
                <code style="font-size: 8pt; word-break: break-all;">{{ seal_hash }}</code><br>
                <small>Validar en: {{ validate_url }}</small>
            </div>
        </div>
        <hr style="margin: 15px 0; border-color: #ddd;">
        <p style="text-align: center; font-size: 9pt; color: #666; margin: 0;">
            {{ leyenda_legal }}<br>
            Documento generado: {{ fecha_generacion|date:"d/m/Y H:i" }} · Sistema {{ branding.nombreSistema }} v1.0
        </p>
    </div>
</body>
</html>
'''

# Guardar template si no existe
import os
from django.conf import settings

template_dir = os.path.join(settings.BASE_DIR, 'apps', 'novedades', 'templates', 'novedades')
os.makedirs(template_dir, exist_ok=True)
template_path = os.path.join(template_dir, 'pdf_turno.html')

if not os.path.exists(template_path):
    with open(template_path, 'w', encoding='utf-8') as f:
        f.write(PDF_TEMPLATE_HTML)
    logger.info(f"Template PDF creado en {template_path}")