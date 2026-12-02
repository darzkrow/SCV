"""
Genera la versión descargable en PowerPoint (presentacion_proyecto.pptx)
con las 9 diapositivas ejecutivas y las capturas reales en docs/presentation/assets/.
"""
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
OUT_PATH = BASE_DIR / "presentacion_proyecto.pptx"

BG_DARK = RGBColor(11, 18, 32)
CARD_BG = RGBColor(23, 35, 59)
TEXT_LIGHT = RGBColor(241, 245, 249)
TEXT_MUTED = RGBColor(148, 163, 184)
ACCENT_BLUE = RGBColor(59, 130, 246)
ACCENT_GREEN = RGBColor(16, 185, 129)


def set_bg(slide):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG_DARK


def add_title(slide, eyebrow: str, title: str, subtitle: str = ""):
    tb_e = slide.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12.0), Inches(0.35))
    tf_e = tb_e.text_frame
    p_e = tf_e.paragraphs[0]
    p_e.text = eyebrow.upper()
    p_e.font.size = Pt(11)
    p_e.font.bold = True
    p_e.font.color.rgb = ACCENT_GREEN

    tb_t = slide.shapes.add_textbox(Inches(0.6), Inches(0.68), Inches(12.0), Inches(0.75))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    p_t = tf_t.paragraphs[0]
    p_t.text = title
    p_t.font.size = Pt(30)
    p_t.font.bold = True
    p_t.font.color.rgb = TEXT_LIGHT

    if subtitle:
        tb_s = slide.shapes.add_textbox(Inches(0.6), Inches(1.42), Inches(12.0), Inches(0.6))
        tf_s = tb_s.text_frame
        tf_s.word_wrap = True
        p_s = tf_s.paragraphs[0]
        p_s.text = subtitle
        p_s.font.size = Pt(15)
        p_s.font.color.rgb = TEXT_MUTED


def add_card(slide, left, top, width, height, heading: str, body: str):
    shape = slide.shapes.add_shape(1, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = CARD_BG
    shape.line.color.rgb = RGBColor(51, 65, 85)

    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.2)
    tf.margin_right = Inches(0.2)
    tf.margin_top = Inches(0.18)

    p1 = tf.paragraphs[0]
    p1.text = heading
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_LIGHT

    p2 = tf.add_paragraph()
    p2.text = body
    p2.space_before = Pt(8)
    p2.font.size = Pt(13)
    p2.font.color.rgb = TEXT_MUTED


def add_bullets(slide, left, top, width, items: list[str]):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(4.8))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, text in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"• {text}"
        p.space_after = Pt(16)
        p.font.size = Pt(15)
        p.font.color.rgb = TEXT_LIGHT


def add_img(slide, filename: str, left, top, width):
    path = ASSETS_DIR / filename
    if path.exists():
        slide.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1 - Portada
    s1 = prs.slides.add_slide(blank)
    set_bg(s1)
    add_title(
        s1,
        "Presentación Ejecutiva de Plataforma · HIDROVEN",
        "SCGV · Sistema de Control y Gestión de Visitantes",
        "v2.0.0 · React 18 · TypeScript · Django 5 · DRF 3.17 · PostgreSQL 16 · Redis 7 · PWA Offline-First",
    )
    add_card(s1, 0.6, 2.5, 3.8, 2.2, "4 Sedes Activas", "HV-ADM, HV-OPE, HV-ANX (Distrito Capital) y VAL-OPE (Carabobo).")
    add_card(s1, 4.75, 2.5, 3.8, 2.2, "Motor de Temas WCAG", "5 plantillas + Color Picker libre, modo claro/oscuro/sistema y sincronización por usuario.")
    add_card(s1, 8.9, 2.5, 3.8, 2.2, "Calidad Verificada", "28 tests backend, 108 unitarios frontend y 7 flujos E2E reales en Chromium.")

    # Slide 2 - Propósito y Problema
    s2 = prs.slides.add_slide(blank)
    set_bg(s2)
    add_title(s2, "01 · Propósito y Problema", "¿Qué necesidad operativa resuelve SCGV?")
    add_card(s2, 0.6, 2.0, 3.8, 3.6, "1. Lentitud y Cortes de Red", "Garita Rápida 10s autocompleta con Seed Nacional, opera offline en IndexedDB y sincroniza vía Outbox.")
    add_card(s2, 4.75, 2.0, 3.8, 3.6, "2. Oficinas Desconcentradas", "Modelo Matricial que separa Estado -> Sede física de Área Funcional mediante SedeUnidad y 5 alcances.")
    add_card(s2, 8.9, 2.0, 3.8, 3.6, "3. Bitácoras y Fatiga Visual", "Libro de folios inmutable SHA-256 + Fe de Erratas y Motor de Temas adaptativo sin negro puro.")

    # Slide 3 - Arquitectura y Stack
    s3 = prs.slides.add_slide(blank)
    set_bg(s3)
    add_title(s3, "02 · Arquitectura y Stack", "Arquitectura Desacoplada, Offline-First y Multi-Sede")
    add_card(s3, 0.6, 2.0, 2.85, 3.8, "Frontend PWA", "React 18.3, TypeScript 5.4, Tailwind 3.4, Zustand, SweetAlert2, IndexedDB (idb), ThemeProvider sin FOUC.")
    add_card(s3, 3.7, 2.0, 2.85, 3.8, "Gateway & API", "Nginx TLS, Django 5.0.14, DRF 3.17.2, SimpleJWT, RBAC por Sede, Scope Engine y Celery.")
    add_card(s3, 6.8, 2.0, 2.85, 3.8, "Datos & Caché", "PostgreSQL 16 + pgcrypto, triggers inmutables de auditoría, Redis 7 (KPIs + ZSET alertas), Pillow PDF.")
    add_card(s3, 9.9, 2.0, 2.85, 3.8, "Persistencia Usuario", "localStorage por user_id + UserThemeConfig (/api/usuarios/me/tema/), croquis local y AES-256-GCM en fotos.")

    # Slide 4 - Garita Rápida y Pre-registro
    s4 = prs.slides.add_slide(blank)
    set_bg(s4)
    add_title(s4, "03 · Módulo Operativo", "Garita Rápida (10s) y Pre-Registro en Cascada")
    add_bullets(s4, 0.6, 1.9, 5.2, [
        "Entrada en 10s y salida en 3–5s con Seed Nacional, SedeUnidad y salida grupal.",
        "Operación 100% offline en IndexedDB con sincronización automática /sync/outbox/.",
        "Pre-registro en cascada Estado -> Sede Física -> Oficina (SedeUnidad).",
    ])
    add_img(s4, "garita_rapida.png", 6.1, 1.75, 6.6)
    add_img(s4, "preregistro_cascada.png", 6.1, 4.45, 6.6)

    # Slide 5 - Libro de Novedades
    s5 = prs.slides.add_slide(blank)
    set_bg(s5)
    add_title(s5, "04 · Módulo de Seguridad", "Libro Digital de Novedades (Folio Inmutable)")
    add_bullets(s5, 0.6, 1.9, 5.2, [
        "Asientos sellados con SHA-256; las correcciones solo se asientan por Fe de Erratas.",
        "Permite registrar al usuario activo o al vigilante en ronda reportando al supervisor.",
        "Ver Detalle del Asiento e imprimir PDF oficial individual o de folio (QR + HMAC).",
    ])
    add_img(s5, "novedades_detalle.png", 6.0, 1.85, 6.7)

    # Slide 6 - Estacionamiento y Alerta de Estadía
    s6 = prs.slides.add_slide(blank)
    set_bg(s6)
    add_title(s6, "05 · Infraestructura y Confort", "Sub-Estacionamientos y Alerta de Estadía")
    add_bullets(s6, 0.6, 1.9, 5.2, [
        "Múltiples sub-estacionamientos por sede/sucursal (Sótano, Patio, Edificio, Anexo).",
        "Croquis vectorial SVG por área con sincronización de puestos en PostgreSQL.",
        "Módulo de Alerta de Estadía para apagar/activar y ajustar umbral (120m–720m).",
    ])
    add_img(s6, "estacionamiento_subs.png", 6.0, 1.85, 6.7)

    # Slide 7 - Sistema de Temas y Confort Visual
    s7 = prs.slides.add_slide(blank)
    set_bg(s7)
    add_title(s7, "06 · Design System", "Motor de Temas Dinámico, WCAG y Confort Visual")
    add_img(s7, "dashboard_light.png", 0.6, 1.7, 5.9)
    add_img(s7, "dashboard_dark.png", 6.8, 1.7, 5.9)
    add_img(s7, "appearance_modal.png", 0.6, 4.55, 5.9)
    add_img(s7, "dashboard_amber.png", 6.8, 4.55, 5.9)

    # Slide 8 - Seguridad y Persistencia
    s8 = prs.slides.add_slide(blank)
    set_bg(s8)
    add_title(s8, "07 · Seguridad y Persistencia", "Configuración Individual y Protección de Datos")
    add_card(s8, 0.6, 2.0, 3.8, 3.6, "Persistencia Sin FOUC", "localStorage por user_id + sincronización en PostgreSQL (UserThemeConfig) vía /api/usuarios/me/tema/.")
    add_card(s8, 4.75, 2.0, 3.8, 3.6, "RBAC y Alcance Matricial", "5 alcances (GLOBAL, ESTADO, SEDE, AREA_FUNCIONAL, OFICINA_LOCAL) en APIs y KPIs.")
    add_card(s8, 8.9, 2.0, 3.8, 3.6, "Integridad Criptográfica", "Auditoría inmutable, fotos cifradas AES-256-GCM y PDFs firmados HMAC-SHA256 + QR Ed25519.")

    # Slide 9 - Cierre / Próximos Pasos
    s9 = prs.slides.add_slide(blank)
    set_bg(s9)
    add_title(s9, "08 · Cierre y Hoja de Ruta", "Plataforma Lista para Operación Multi-Sede")
    add_bullets(s9, 0.6, 1.9, 5.2, [
        "Validación completa: 28 tests backend, 108 unitarios frontend y 7 flujos E2E Playwright.",
        "7 contenedores Docker listos con seed institucional de HIDROVEN.",
        "Próximos pasos: lectores físicos de cédula/QR, analítica inter-estados y respaldo S3/GCS.",
    ])
    add_img(s9, "dashboard_emerald.png", 6.0, 1.85, 6.7)

    prs.save(str(OUT_PATH))
    print(f"PPTX generado exitosamente: {OUT_PATH}")


if __name__ == "__main__":
    build()
