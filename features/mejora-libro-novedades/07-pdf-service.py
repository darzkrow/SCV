# 📄 PDFService - Generación de Documento Oficial para Libro de Novedades
## backend/apps/novedades/services/pdf_service.py

import os
import base64
from io import BytesIO
from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

try:
    from weasyprint import HTML, CSS
    from weasyprint.text.fonts import FontConfiguration
    WEASYPRINT_AVAILABLE = True
except ImportError:
    WEASYPRINT_AVAILABLE = False

try:
    import qrcode
    from qrcode.image.styledpil import StyledPilImage
    from qrcode.image.styles.moduledrawers import RoundedModuleDrawer
    QRCODE_AVAILABLE = True
except ImportError:
    QRCODE_AVAILABLE = False


class PDFService:
    """
    Servicio para generación de Documento Oficial PDF del Libro de Novedades.
    Cumple requisitos LMDFE Art. 16: valor probatorio equivalente al manuscrito.
    """
    
    # Configuración
    PAGE_SIZE = 'A4'
    MARGIN_TOP = '2cm'
    MARGIN_BOTTOM = '2cm'
    MARGIN_LEFT = '2cm'
    MARGIN_RIGHT = '2cm'
    
    # Colores institucionales (defaults, override via OrganizacionConfig)
    COLOR_PRIMARIO = '#1E3A8A'
    COLOR_SECUNDARIO = '#3B82F6'
    COLOR_TEXTO = '#1E293B'
    COLOR_FONDO = '#F8FAFC'
    COLOR_BORDE = '#E2E8F0'
    
    @classmethod
    def generate(cls, turno) -> bytes:
        """
        Genera PDF completo del turno de guardia.
        
        Args:
            turno: Instancia de TurnoGuardia (debe tener is_closed=True)
            
        Returns:
            bytes: PDF generado
            
        Raises:
            ValueError: Si turno no está cerrado o weasyprint no disponible
        """
        if not WEASYPRINT_AVAILABLE:
            raise ValueError("weasyprint no está instalado. Ejecutar: pip install weasyprint")
        
        if not turno.is_closed:
            raise ValueError("Solo se puede generar PDF de turnos cerrados")
        
        if not turno.seal_hash:
            raise ValueError("Turno no tiene seal_hash (no fue cerrado correctamente)")
        
        # Obtener configuración de branding
        branding = cls._get_branding(turno)
        
        # Preparar contexto para template
        context = cls._build_context(turno, branding)
        
        # Renderizar HTML
        html_string = render_to_string('novedades/pdf/turno_oficial.html', context)
        
        # Generar PDF con weasyprint
        font_config = FontConfiguration()
        html = HTML(string=html_string, base_url=settings.STATIC_URL)
        
        css = CSS(string=cls._get_css(branding), font_config=font_config)
        
        pdf_bytes = html.write_pdf(
            stylesheets=[css],
            font_config=font_config,
            presentational_hints=True
        )
        
        return pdf_bytes
    
    @classmethod
    def generate_qr_image(cls, turno, size: int = 200) -> str:
        """
        Genera código QR como base64 PNG para embeber en PDF.
        
        Returns:
            str: base64 encoded PNG data URI
        """
        if not QRCODE_AVAILABLE:
            raise ValueError("qrcode[pil] no está instalado")
        
        from apps.novedades.services.hash_service import HashService
        
        # Generar token JWT para QR
        qr_token = HashService.generate_qr_token(turno)
        
        # Generar QR con corrección de errores Q (25%)
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_Q,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_token)
        qr.make(fit=True)
        
        # Imagen estilizada
        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=RoundedModuleDrawer(),
            fill_color='#1E3A8A',
            back_color='white'
        )
        
        # Redimensionar
        img = img.resize((size, size))
        
        # Convertir a base64
        buffered = BytesIO()
        img.save(buffered, format='PNG')
        img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        return f"data:image/png;base64,{img_base64}"
    
    @classmethod
    def _build_context(cls, turno, branding: dict) -> dict:
        """Construye contexto completo para template HTML"""
        from apps.novedades.services.hash_service import HashService
        
        # Obtener entradas ordenadas
        entradas = list(turno.entradas.all().order_by('numero_entrada'))
        
        # Verificar integridad antes de generar
        if not HashService.verify_turno_integrity(turno):
            # Log warning pero continuar (para forensia)
            import logging
            logging.getLogger('novedades.pdf').warning(
                f"Turno {turno.numero_folio} tiene integridad comprometida al generar PDF"
            )
        
        # Preparar datos de entradas para tabla
        entradas_data = []
        for entrada in entradas:
            entradas_data.append({
                'numero': f"{entrada.numero_entrada:03d}",
                'hora': entrada.created_at.astimezone(timezone.get_current_timezone()).strftime('%H:%M'),
                'tipo': entrada.get_tipo_display(),
                'severidad': entrada.get_severidad_display(),
                'severidad_class': cls._severidad_css_class(entrada.severidad),
                'guardia': entrada.guardia.nombre_completo,
                'ubicacion': entrada.ubicacion.nombre if entrada.ubicacion else '—',
                'descripcion': entrada.descripcion,
                'acciones': entrada.acciones_tomadas or '—',
                'entry_hash': entrada.entry_hash[:16] + '...',  # Truncado para visualización
                'es_fe_erratas': entrada.tipo == 'fe_erratas',
                'corrige_a': entrada.corrige_a.numero_entrada if entrada.corrige_a else None,
            })
        
        # Estadísticas
        stats = {
            'total': len(entradas),
            'por_tipo': {},
            'por_severidad': {},
        }
        for e in entradas:
            stats['por_tipo'][e.get_tipo_display()] = stats['por_tipo'].get(e.get_tipo_display(), 0) + 1
            stats['por_severidad'][e.get_severidad_display()] = stats['por_severidad'].get(e.get_severidad_display(), 0) + 1
        
        return {
            'turno': {
                'folio': turno.numero_folio,
                'fecha': turno.fecha.strftime('%d/%m/%Y'),
                'turno': turno.get_turno_display(),
                'hora_inicio': turno.hora_inicio.astimezone(timezone.get_current_timezone()).strftime('%H:%M'),
                'hora_fin': turno.hora_fin.astimezone(timezone.get_current_timezone()).strftime('%H:%M') if turno.hora_fin else '—',
                'guardia': turno.guardia_relevo.nombre_completo,
                'supervisor': turno.supervisor_cierre.nombre_completo if turno.supervisor_cierre else 'Pendiente',
                'seal_hash': turno.seal_hash,
                'seal_hash_short': turno.seal_hash[:16] + '...' if turno.seal_hash else '—',
                'observaciones': turno.observaciones or '—',
            },
            'sede': {
                'codigo': turno.sede.codigo,
                'nombre': turno.sede.nombre,
                'direccion': turno.sede.direccion,
                'ciudad': turno.sede.ciudad,
            },
            'organizacion': {
                'nombre': turno.sede.organizacion.nombre,
                'rif': turno.sede.organizacion.rif,
            },
            'branding': branding,
            'entradas': entradas_data,
            'stats': stats,
            'qr_code': cls.generate_qr_image(turno),
            'fecha_generacion': timezone.now().astimezone(timezone.get_current_timezone()).strftime('%d/%m/%Y %I:%M %p'),
            'leyenda_legal': (
                "Documento generado electrónicamente con valor equivalente al manuscrito "
                "según Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE) Art. 16. "
                f"Verificar en: {settings.NOVEDADES_QR_VALIDATE_BASE_URL}{turno.numero_folio}/"
            ),
        }
    
    @classmethod
    def _get_branding(cls, turno) -> dict:
        """Obtiene branding desde OrganizacionConfig o usa defaults"""
        from apps.core.config_resolver import ConfigResolver
        
        try:
            config = ConfigResolver.get_org_config(str(turno.sede.organizacion_id))
            branding = config.get('branding', {})
            
            return {
                'nombre_corto': branding.get('nombre_corto', 'SCGV'),
                'nombre_completo': branding.get('nombre_completo', 'Sistema de Control y Gestión de Visitantes'),
                'logo_url': branding.get('logo_url', ''),
                'favicon_url': branding.get('favicon_url', ''),
                'colores': branding.get('colores', {
                    'primario': cls.COLOR_PRIMARIO,
                    'secundario': cls.COLOR_SECUNDARIO,
                    'acento': '#10B981',
                    'fondo': cls.COLOR_FONDO,
                    'texto': cls.COLOR_TEXTO,
                }),
                'fuente_url': branding.get('fuente_url', 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap'),
            }
        except Exception:
            return {
                'nombre_corto': 'SCGV',
                'nombre_completo': 'Sistema de Control y Gestión de Visitantes',
                'logo_url': '',
                'favicon_url': '',
                'colores': {
                    'primario': cls.COLOR_PRIMARIO,
                    'secundario': cls.COLOR_SECUNDARIO,
                    'acento': '#10B981',
                    'fondo': cls.COLOR_FONDO,
                    'texto': cls.COLOR_TEXTO,
                },
                'fuente_url': 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap',
            }
    
    @classmethod
    def _severidad_css_class(cls, severidad: str) -> str:
        """Clase CSS para badge de severidad"""
        mapping = {
            'info': 'severidad-info',
            'leve': 'severidad-leve',
            'moderado': 'severidad-moderado',
            'critico': 'severidad-critico',
        }
        return mapping.get(severidad, 'severidad-info')
    
    @classmethod
    def _get_css(cls, branding: dict) -> str:
        """CSS para PDF con branding dinámico"""
        colores = branding.get('colores', {})
        primario = colores.get('primario', '#1E3A8A')
        secundario = colores.get('secundario', '#3B82F6')
        texto = colores.get('texto', '#1E293B')
        fondo = colores.get('fondo', '#F8FAFC')
        acento = colores.get('acento', '#10B981')
        
        return f"""
        @page {{
            size: A4;
            margin: 2cm;
            @top-center {{
                content: "{branding.get('nombre_corto', 'SCGV')} - Libro de Novedades";
                font-size: 8pt;
                color: #94A3B8;
            }}
            @bottom-center {{
                content: "Página " counter(page) " de " counter(pages);
                font-size: 8pt;
                color: #94A3B8;
            }}
        }}
        
        * {{
            font-family: 'Inter', 'DejaVu Sans', sans-serif;
            box-sizing: border-box;
        }}
        
        body {{
            font-size: 10pt;
            line-height: 1.5;
            color: {texto};
            background: {fondo};
        }}
        
        .header {{
            border-bottom: 3px solid {primario};
            padding-bottom: 12px;
            margin-bottom: 20px;
        }}
        
        .header-title {{
            font-size: 18pt;
            font-weight: 700;
            color: {primario};
            margin: 0;
        }}
        
        .header-subtitle {{
            font-size: 10pt;
            color: #64748B;
            margin: 4px 0 0;
        }}
        
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 12px;
            margin-bottom: 20px;
        }}
        
        .info-item {{
            background: white;
            border: 1px solid #E2E8F0;
            border-radius: 6px;
            padding: 10px;
        }}
        
        .info-label {{
            font-size: 7pt;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: #94A3B8;
            font-weight: 600;
        }}
        
        .info-value {{
            font-size: 10pt;
            font-weight: 500;
            color: {texto};
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 16px;
            font-size: 8.5pt;
        }}
        
        thead {{
            background: {primario};
            color: white;
        }}
        
        th {{
            padding: 8px 6px;
            text-align: left;
            font-weight: 600;
            font-size: 7.5pt;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        
        td {{
            padding: 6px 6px;
            border-bottom: 1px solid #E2E8F0;
            vertical-align: top;
        }}
        
        tr:last-child td {{
            border-bottom: none;
        }}
        
        tr:hover td {{
            background: #F8FAFC;
        }}
        
        .severidad-info {{ background: #DBEAFE; color: #1E40AF; }}
        .severidad-leve {{ background: #FEF3C7; color: #92400E; }}
        .severidad-moderado {{ background: #FFEDD5; color: #C2410C; }}
        .severidad-critico {{ background: #FEE2E2; color: #991B1B; }}
        
        .severidad-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 9999px;
            font-size: 6.5pt;
            font-weight: 600;
            text-transform: uppercase;
        }}
        
        .qr-section {{
            text-align: center;
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid #E2E8F0;
        }}
        
        .qr-code {{
            margin: 0 auto 12px;
        }}
        
        .legal-notice {{
            font-size: 7pt;
            color: #64748B;
            text-align: center;
            margin-top: 16px;
            padding-top: 12px;
            border-top: 1px dashed #E2E8F0;
        }}
        
        .footer-signature {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 40px;
            margin-top: 30px;
            padding-top: 20px;
            border-top: 2px solid {primario};
        }}
        
        .signature-block {{
            text-align: center;
        }}
        
        .signature-line {{
            border-top: 1px solid #94A3B8;
            width: 200px;
            margin: 40px auto 8px;
        }}
        
        .hash-display {{
            font-family: 'Monospace', monospace;
            font-size: 7pt;
            color: #64748B;
            word-break: break-all;
        }}
        
        .fe-erratas-row {{
            background: #FEF3C7 !important;
        }}
        
        .fe-erratas-row td:first-child::before {{
            content: "✎ ";
            color: #D97706;
        }}
        """