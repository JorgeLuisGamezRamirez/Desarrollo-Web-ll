"""
reports.py
----------
Funciones para generar reportes en PDF y Excel.

Reportes disponibles:
  1. Clientes  → lista de todos los clientes con sus mascotas
  2. Citas     → citas en un rango de fechas (con filtro opcional de estado)
"""

from io import BytesIO
from typing import List
from datetime import date as DateType

# ── ReportLab (PDF) ───────────────────────────────────────────────────────────
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, HRFlowable
)

# ── OpenPyXL (Excel) ──────────────────────────────────────────────────────────
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, GradientFill
)
from openpyxl.utils import get_column_letter


# ══════════════════════════════════════════════════════════════════════════════
# COLORES Y ESTILOS COMPARTIDOS
# ══════════════════════════════════════════════════════════════════════════════

VERDE_OSCURO  = colors.HexColor("#065f46")   # header principal
VERDE_MEDIO   = colors.HexColor("#d1fae5")   # filas pares
GRIS_LINEA    = colors.HexColor("#e2e8f0")
BLANCO        = colors.white

styles = getSampleStyleSheet()

ESTILO_TITULO = ParagraphStyle(
    "Titulo",
    parent=styles["Heading1"],
    fontSize=18,
    textColor=VERDE_OSCURO,
    spaceAfter=4,
    fontName="Helvetica-Bold",
)
ESTILO_SUBTITULO = ParagraphStyle(
    "Subtitulo",
    parent=styles["Normal"],
    fontSize=10,
    textColor=colors.HexColor("#475569"),
    spaceAfter=2,
)
ESTILO_CELDA = ParagraphStyle(
    "Celda",
    parent=styles["Normal"],
    fontSize=8,
    leading=11,
)


def _header_table_style(num_cols: int) -> TableStyle:
    """Estilo base reutilizable para las tablas de reporte."""
    return TableStyle([
        # Header
        ("BACKGROUND",   (0, 0), (num_cols - 1, 0), VERDE_OSCURO),
        ("TEXTCOLOR",    (0, 0), (num_cols - 1, 0), BLANCO),
        ("FONTNAME",     (0, 0), (num_cols - 1, 0), "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (num_cols - 1, 0), 9),
        ("ALIGN",        (0, 0), (num_cols - 1, 0), "CENTER"),
        ("BOTTOMPADDING",(0, 0), (num_cols - 1, 0), 8),
        ("TOPPADDING",   (0, 0), (num_cols - 1, 0), 8),
        # Filas de datos
        ("FONTNAME",     (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",     (0, 1), (-1, -1), 8),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [BLANCO, VERDE_MEDIO]),
        ("TOPPADDING",   (0, 1), (-1, -1), 5),
        ("BOTTOMPADDING",(0, 1), (-1, -1), 5),
        ("LEFTPADDING",  (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("GRID",         (0, 0), (-1, -1), 0.4, GRIS_LINEA),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
    ])


# ══════════════════════════════════════════════════════════════════════════════
# EXCEL — helpers
# ══════════════════════════════════════════════════════════════════════════════

XL_VERDE       = "065F46"
XL_VERDE_CLARO = "D1FAF0"
XL_GRIS_CLARO  = "F8FAFC"
XL_BORDE_COLOR = "CBD5E1"


def _xl_border():
    thin = Side(style="thin", color=XL_BORDE_COLOR)
    return Border(left=thin, right=thin, top=thin, bottom=thin)


def _xl_header_font():
    return Font(bold=True, color="FFFFFF", size=10, name="Calibri")


def _xl_header_fill():
    return PatternFill("solid", fgColor=XL_VERDE)


def _xl_body_font(bold=False):
    return Font(bold=bold, size=9, name="Calibri", color="1E293B")


def _set_xl_header_row(ws, row: int, headers: list):
    """Escribe y estiliza la fila de encabezados en una hoja de Excel."""
    for col, text in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=text)
        cell.font   = _xl_header_font()
        cell.fill   = _xl_header_fill()
        cell.border = _xl_border()
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 20


def _xl_title_row(ws, row: int, title: str, max_col: int):
    """Escribe el título del reporte y lo fusiona en la hoja."""
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=max_col)
    cell = ws.cell(row=row, column=1, value=title)
    cell.font      = Font(bold=True, size=14, color=XL_VERDE, name="Calibri")
    cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[row].height = 24


def _xl_subtitle_row(ws, row: int, subtitle: str, max_col: int):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=max_col)
    cell = ws.cell(row=row, column=1, value=subtitle)
    cell.font      = Font(size=9, color="64748B", name="Calibri", italic=True)
    cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[row].height = 16


# ══════════════════════════════════════════════════════════════════════════════
# REPORTE DE CLIENTES — PDF
# ══════════════════════════════════════════════════════════════════════════════

def generar_pdf_clientes(clientes: list) -> BytesIO:
    """
    Genera un PDF con la lista de todos los clientes y sus mascotas.
    Retorna un BytesIO listo para ser enviado como respuesta HTTP.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    elementos = []

    # ── Encabezado ──
    elementos.append(Paragraph("🐾 PetCare Veterinaria", ESTILO_TITULO))
    elementos.append(Paragraph("Reporte de Clientes Registrados", ESTILO_SUBTITULO))
    elementos.append(Paragraph(
        f"Generado: {DateType.today().strftime('%d/%m/%Y')} · Total clientes: {len(clientes)}",
        ESTILO_SUBTITULO,
    ))
    elementos.append(Spacer(1, 0.3 * cm))
    elementos.append(HRFlowable(width="100%", thickness=1.5, color=VERDE_OSCURO))
    elementos.append(Spacer(1, 0.4 * cm))

    # ── Tabla ──
    headers = ["#", "Nombre", "Teléfono", "Email", "Mascotas", "Registro"]
    col_widths = [1 * cm, 4.5 * cm, 3 * cm, 5 * cm, 4 * cm, 3 * cm]

    filas = [headers]
    for idx, c in enumerate(clientes, start=1):
        mascotas_str = ", ".join(
            f"{m.nombre} ({m.especie})" for m in (c.mascotas or [])
        ) or "—"
        registro = (
            c.created_at.strftime("%d/%m/%Y") if c.created_at else "—"
        )
        filas.append([
            str(idx),
            c.nombre,
            c.telefono,
            c.email,
            Paragraph(mascotas_str, ESTILO_CELDA),
            registro,
        ])

    tabla = Table(filas, colWidths=col_widths, repeatRows=1)
    tabla.setStyle(_header_table_style(len(headers)))
    elementos.append(tabla)

    doc.build(elementos)
    buf.seek(0)
    return buf


# ══════════════════════════════════════════════════════════════════════════════
# REPORTE DE CLIENTES — EXCEL
# ══════════════════════════════════════════════════════════════════════════════

def generar_excel_clientes(clientes: list) -> BytesIO:
    """Genera un Excel (.xlsx) con la lista de clientes y sus mascotas."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Clientes"

    headers = ["#", "Nombre", "Teléfono", "Email", "Mascotas", "Registro"]
    col_widths = [5, 28, 18, 32, 36, 14]

    # Título y subtítulo
    _xl_title_row(ws, 1, "🐾 PetCare Veterinaria — Reporte de Clientes", len(headers))
    _xl_subtitle_row(
        ws, 2,
        f"Generado: {DateType.today().strftime('%d/%m/%Y')}  ·  Total clientes: {len(clientes)}",
        len(headers),
    )
    ws.append([])  # fila 3 en blanco

    # Headers
    _set_xl_header_row(ws, 4, headers)

    # Datos
    for idx, c in enumerate(clientes, start=1):
        mascotas_str = ", ".join(
            f"{m.nombre} ({m.especie})" for m in (c.mascotas or [])
        ) or "—"
        registro = c.created_at.strftime("%d/%m/%Y") if c.created_at else "—"
        row_data = [idx, c.nombre, c.telefono, c.email, mascotas_str, registro]
        row_num  = 4 + idx

        for col, val in enumerate(row_data, start=1):
            cell = ws.cell(row=row_num, column=col, value=val)
            cell.font   = _xl_body_font()
            cell.border = _xl_border()
            cell.alignment = Alignment(vertical="center", wrap_text=(col == 5))
            # filas alternas
            if idx % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=XL_VERDE_CLARO)

    # Ancho de columnas
    for i, ancho in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.row_dimensions[4].height = 20

    ws.freeze_panes = "A5"

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ══════════════════════════════════════════════════════════════════════════════
# REPORTE DE CITAS — PDF
# ══════════════════════════════════════════════════════════════════════════════

ESTADO_COLOR = {
    "pendiente":  colors.HexColor("#fbbf24"),
    "confirmada": colors.HexColor("#10b981"),
    "cancelada":  colors.HexColor("#f87171"),
}


def generar_pdf_citas(citas: list, desde: str, hasta: str) -> BytesIO:
    """
    Genera un PDF con las citas en un rango de fechas.
    Retorna un BytesIO listo para ser enviado como respuesta HTTP.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    elementos = []

    # ── Encabezado ──
    elementos.append(Paragraph("🐾 PetCare Veterinaria", ESTILO_TITULO))
    elementos.append(Paragraph(
        f"Reporte de Citas  ·  Del {desde} al {hasta}", ESTILO_SUBTITULO
    ))
    elementos.append(Paragraph(
        f"Generado: {DateType.today().strftime('%d/%m/%Y')} · Total citas: {len(citas)}",
        ESTILO_SUBTITULO,
    ))
    elementos.append(Spacer(1, 0.3 * cm))
    elementos.append(HRFlowable(width="100%", thickness=1.5, color=VERDE_OSCURO))
    elementos.append(Spacer(1, 0.4 * cm))

    # ── Tabla ──
    headers = ["#", "Cliente", "Teléfono", "Mascota", "Especie", "Fecha", "Hora", "Motivo", "Estado"]
    col_widths = [0.8*cm, 4*cm, 3*cm, 3*cm, 2.5*cm, 2.8*cm, 1.8*cm, 5*cm, 2.5*cm]

    filas = [headers]
    for idx, c in enumerate(citas, start=1):
        filas.append([
            str(idx),
            c.cliente.nombre   if c.cliente  else "—",
            c.cliente.telefono if c.cliente  else "—",
            c.mascota.nombre   if c.mascota  else "—",
            c.mascota.especie  if c.mascota  else "—",
            str(c.fecha),
            c.hora,
            Paragraph(c.motivo or "—", ESTILO_CELDA),
            c.estado,
        ])

    tabla = Table(filas, colWidths=col_widths, repeatRows=1)
    style = _header_table_style(len(headers))

    # Color de estado en la columna 8 (índice)
    for row_idx, cita in enumerate(citas, start=1):
        estado = cita.estado
        color  = ESTADO_COLOR.get(estado, GRIS_LINEA)
        style.add("BACKGROUND", (8, row_idx), (8, row_idx), color)
        style.add("TEXTCOLOR",  (8, row_idx), (8, row_idx), BLANCO)
        style.add("FONTNAME",   (8, row_idx), (8, row_idx), "Helvetica-Bold")

    tabla.setStyle(style)
    elementos.append(tabla)

    doc.build(elementos)
    buf.seek(0)
    return buf


# ══════════════════════════════════════════════════════════════════════════════
# REPORTE DE CITAS — EXCEL
# ══════════════════════════════════════════════════════════════════════════════

XL_ESTADO_COLOR = {
    "pendiente":  "FCD34D",
    "confirmada": "6EE7B7",
    "cancelada":  "FCA5A5",
}


def generar_excel_citas(citas: list, desde: str, hasta: str) -> BytesIO:
    """Genera un Excel (.xlsx) con las citas de un rango de fechas."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Citas"

    headers   = ["#", "Cliente", "Teléfono", "Mascota", "Especie", "Fecha", "Hora", "Motivo", "Estado"]
    col_widths = [5,   26,        16,          18,        14,        13,      8,      36,        14]

    _xl_title_row(ws, 1, f"🐾 PetCare Veterinaria — Reporte de Citas ({desde} → {hasta})", len(headers))
    _xl_subtitle_row(
        ws, 2,
        f"Generado: {DateType.today().strftime('%d/%m/%Y')}  ·  Total citas: {len(citas)}",
        len(headers),
    )
    ws.append([])  # fila 3 vacía
    _set_xl_header_row(ws, 4, headers)

    for idx, c in enumerate(citas, start=1):
        row_num   = 4 + idx
        estado    = c.estado
        row_data  = [
            idx,
            c.cliente.nombre   if c.cliente else "—",
            c.cliente.telefono if c.cliente else "—",
            c.mascota.nombre   if c.mascota else "—",
            c.mascota.especie  if c.mascota else "—",
            str(c.fecha),
            c.hora,
            c.motivo or "—",
            estado,
        ]
        est_fill = PatternFill("solid", fgColor=XL_ESTADO_COLOR.get(estado, "E2E8F0"))

        for col, val in enumerate(row_data, start=1):
            cell = ws.cell(row=row_num, column=col, value=val)
            cell.font   = _xl_body_font(bold=(col == 9))
            cell.border = _xl_border()
            cell.alignment = Alignment(vertical="center", wrap_text=(col == 8))
            if col == 9:
                cell.fill = est_fill
            elif idx % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=XL_VERDE_CLARO)

    for i, ancho in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.row_dimensions[4].height = 20
    ws.freeze_panes = "A5"

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
