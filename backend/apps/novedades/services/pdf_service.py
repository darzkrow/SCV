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

# Lazy import for WeasyPrint (requires GTK/Pango - not available on Windows dev or slim images)
def _restricted_url_fetcher(url: str, timeout: int = 10, ssl_context=None):
    """Permite únicamente URIs data: (QR embebidos) y bloquea file://, http://, https://."""
    if not isinstance(url, str) or not url.lower().startswith('data:'):
        raise ValueError(f"Esquema de URL no permitido en PDF: {str(url)[:32]}")
    from weasyprint import default_url_fetcher
    return default_url_fetcher(url, timeout=timeout, ssl_context=ssl_context)


def _get_weasyprint():
    try:
        from weasyprint import HTML, CSS
        return HTML, CSS
    except (ImportError, OSError) as e:
        logger.warning(f"WeasyPrint no disponible, usando fallback Pillow PDF: {e}")
        return None, None


def _build_pillow_pdf(title: str, subtitle: str, lines: list[str], qr_base64: str | None = None) -> bytes:
    """Genera un PDF A4 válido usando Pillow cuando WeasyPrint no está instalado."""
    import textwrap
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1240, 1754  # A4 @ 150 DPI
    margin_x = 80
    pages: list[Image.Image] = []

    font_title = ImageFont.load_default()
    font_body = ImageFont.load_default()
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
        font_body = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except Exception:
        font_sub = font_body

    def new_page() -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
        img = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(img)
        draw.rectangle([(margin_x, 60), (width - margin_x, 64)], fill="#1e3a8a")
        draw.text((margin_x, 78), title, fill="#1e3a8a", font=font_title)
        draw.text((margin_x, 118), subtitle, fill="#475569", font=font_sub)
        draw.line([(margin_x, 152), (width - margin_x, 152)], fill="#cbd5e1", width=2)
        return img, draw, 175

    img, draw, y = new_page()
    for raw_line in lines:
        wrapped = textwrap.wrap(str(raw_line), width=98) or [""]
        for wline in wrapped:
            if y > height - 180:
                pages.append(img)
                img, draw, y = new_page()
            draw.text((margin_x, y), wline, fill="#0f172a", font=font_body)
            y += 24
        y += 6

    if qr_base64:
        try:
            qr_img = Image.open(BytesIO(base64.b64decode(qr_base64))).convert("RGB").resize((130, 130))
            if y > height - 170:
                pages.append(img)
                img, draw, y = new_page()
            img.paste(qr_img, (width - margin_x - 130, height - 175))
        except Exception:
            pass

    draw.line([(margin_x, height - 60), (width - margin_x, height - 60)], fill="#cbd5e1", width=1)
    draw.text((margin_x, height - 48), "SCGV · Libro Digital de Novedades (LMDFE Art. 16)", fill="#64748b", font=font_sub)
    pages.append(img)

    out = BytesIO()
    pages[0].save(out, format="PDF", resolution=150.0, save_all=True, append_images=pages[1:])
    return out.getvalue()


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
        
        # Generar PDF con WeasyPrint (lazy import) o fallback Pillow
        HTML, CSS = _get_weasyprint()
        if HTML is None:
            from django.utils.html import strip_tags
            lines = [
                f"Folio: {turno.numero_folio}   |   Sede: {branding.get('sedeNombre', '')} ({branding.get('sedeCodigo', '')})",
                f"Turno: {turno.get_turno_display()}   |   Fecha: {turno.fecha.strftime('%d/%m/%Y')}",
                f"Guardia Relevo: {turno.guardia_relevo.get_full_name() or turno.guardia_relevo.username}",
                f"Supervisor Cierre: {(turno.supervisor_cierre.get_full_name() or turno.supervisor_cierre.username) if turno.supervisor_cierre else 'Pendiente'}",
                "-" * 90,
            ]
            for e in entradas:
                vig = e.reportado_por_nombre or e.guardia.get_full_name() or e.guardia.username
                ubic = e.ubicacion.nombre if e.ubicacion else "—"
                lines.append(f"#{e.numero_entrada} [{e.created_at.strftime('%H:%M')}] {e.get_tipo_display()} ({e.get_severidad_display()}) · Ubic: {ubic}")
                lines.append(f"   Vigilante en Ronda: {vig} | Reg: {e.guardia.get_full_name() or e.guardia.username}")
                from django.utils.html import strip_tags
                lines.append(f"   Descripción: {strip_tags(e.descripcion or '')}")
                if e.acciones_tomadas:
                    lines.append(f"   Acciones: {strip_tags(e.acciones_tomadas)}")
                lines.append("")
            lines.append(f"Seal Hash SHA-256: {turno.seal_hash}")
            return _build_pillow_pdf(
                f"{branding.get('nombreSistema', 'SCGV')} · Libro de Novedades",
                f"Folio {turno.numero_folio} — {branding.get('sedeNombre', '')}",
                lines,
                qr_base64=qr_base64,
            )
        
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
        
        HTML(string=html_string, url_fetcher=_restricted_url_fetcher).write_pdf(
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

    @classmethod
    def generate_entrada_pdf(cls, entrada) -> tuple:
        """
        Genera PDF individual de un asiento (EntradaNovedad), incluso con el turno abierto.
        Retorna (pdf_bytes, hmac_hash).
        """
        turno = entrada.turno
        branding = cls._get_branding_tokens(str(turno.sede_id))
        qr_payload = f"{turno.numero_folio}|#{entrada.numero_entrada}|{entrada.entry_hash}"
        qr_base64 = cls._generate_qr_image(qr_payload)

        html_string = render_to_string('novedades/pdf_entrada.html', {
            'turno': turno,
            'entrada': entrada,
            'branding': branding,
            'qr_base64': qr_base64,
            'leyenda_legal': cls.LEYENDA_LEGAL,
            'fecha_generacion': timezone.now(),
        })

        HTML, CSS = _get_weasyprint()
        if HTML is None:
            vig = entrada.reportado_por_nombre or entrada.guardia.get_full_name() or entrada.guardia.username
            reg = entrada.guardia.get_full_name() or entrada.guardia.username
            ubic = entrada.ubicacion.nombre if entrada.ubicacion else "—"
            from django.utils.html import strip_tags
            lines = [
                f"Folio: {turno.numero_folio}   |   Asiento: #{entrada.numero_entrada}",
                f"Sede: {branding.get('sedeNombre', '')} ({branding.get('sedeCodigo', '')})   |   Turno: {turno.get_turno_display()}",
                f"Fecha y Hora: {entrada.created_at.strftime('%d/%m/%Y %H:%M:%S')}",
                f"Tipo: {entrada.get_tipo_display()}   |   Severidad: {entrada.get_severidad_display()}",
                f"Ubicación en Sede: {ubic}",
                f"Vigilante / Personal en Ronda: {vig}" + (f" (DNI: {entrada.reportado_por_dni})" if entrada.reportado_por_dni else ""),
                f"Registrado en Sistema por: {reg}",
                "-" * 90,
                f"Descripción de los Hechos: {strip_tags(entrada.descripcion or '')}",
                f"Acciones Tomadas: {strip_tags(entrada.acciones_tomadas or '') or '—'}",
                "-" * 90,
                f"Hash SHA-256: {entrada.entry_hash}",
                cls.LEYENDA_LEGAL,
            ]
            pdf_content = _build_pillow_pdf(
                f"{branding.get('nombreSistema', 'SCGV')} · Constancia de Asiento #{entrada.numero_entrada}",
                f"Folio {turno.numero_folio} — {branding.get('sedeNombre', '')}",
                lines,
                qr_base64=qr_base64,
            )
            hmac_hash = HashService.compute_pdf_hmac(pdf_content)
            return pdf_content, hmac_hash

        pdf_buffer = BytesIO()
        pdf_css = CSS(string='''
            @page { size: A4; margin: 2cm; }
            body { font-family: "Inter", "Helvetica", sans-serif; font-size: 11pt; }
            .header { border-bottom: 2px solid #1e3a5f; padding-bottom: 10px; margin-bottom: 20px; }
            .footer { border-top: 1px solid #ccc; padding-top: 10px; margin-top: 25px; font-size: 9pt; color: #666; }
            table { width: 100%; border-collapse: collapse; margin: 15px 0; }
            th, td { border: 1px solid #ddd; padding: 9px; text-align: left; font-size: 10pt; vertical-align: top; }
            th { background-color: #f4f6f9; font-weight: bold; }
        ''')
        HTML(string=html_string, url_fetcher=_restricted_url_fetcher).write_pdf(
            pdf_buffer,
            stylesheets=[pdf_css],
            presentational_hints=True,
        )
        pdf_content = pdf_buffer.getvalue()
        hmac_hash = HashService.compute_pdf_hmac(pdf_content)
        return pdf_content, hmac_hash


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