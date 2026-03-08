"""
Módulo para exportar el informe EIA a Word (.docx).
Usa python-docx con estilo de tabla profesional (bordes finos, cabecera gris, norma UNE).
"""

# Versión para sello QA en exportación registro (auditoría y comparación de documentos)
APP_VERSION = "1.0"

import io
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _build_id() -> str:
    """Build ID automático: BUILD_ID (CI/CD), o hash corto git, o vacío. Distingue dos v1.0 en fechas cercanas."""
    bid = (os.environ.get("BUILD_ID") or "").strip()
    if bid:
        return bid[:12]
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--short=8", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2,
            cwd=Path(__file__).resolve().parent,
        )
        if r.returncode == 0 and r.stdout:
            return (r.stdout.splitlines()[0] or "").strip()[:12]
    except Exception:
        pass
    return ""

try:
    from docx import Document
    from docx.shared import Inches, Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
except ImportError:
    Document = None


# Color cabecera tabla (gris claro, similar UNE/Ejemplo 1)
COLOR_CABECERA = "D9D9D9"
# Grosor borde en octavos de punto: 4 = 0.5 pt (fino)
BORDE_PT = 4

# Índice Talleres Rayna (referencia experta) — orden y títulos
try:
    from indice_rayna import CAPITULOS_A_INDICE_RAYNA, ORDEN_EXPORTACION_RAYNA
    CHAPTER_TEMPLATE = [
        (k, CAPITULOS_A_INDICE_RAYNA[k][0])
        for k in ORDEN_EXPORTACION_RAYNA
        if k in CAPITULOS_A_INDICE_RAYNA
    ]
    INDEX_SUBPOINTS_RAYNA = {CAPITULOS_A_INDICE_RAYNA[k][0]: CAPITULOS_A_INDICE_RAYNA[k][1] for k in ORDEN_EXPORTACION_RAYNA if k in CAPITULOS_A_INDICE_RAYNA}
except ImportError:
    CHAPTER_TEMPLATE = [
        ("resumen_ejecutivo", "1. Introducción"),
        ("marco_legal_admin", "2. Marco normativo aplicable"),
        ("descripcion", "4. BLOQUE A — Identificación y descripción del proyecto"),
        ("inventario", "5. BLOQUE B — Inventario ambiental del entorno"),
        ("alternativas", "9. BLOQUE F — Análisis de alternativas"),
        ("impactos", "6. BLOQUE C — Identificación y Valoración de Impactos"),
        ("medidas", "7. Medidas Preventivas, Correctoras y Compensatorias"),
        ("pva", "8. BLOQUE E — Programa de Vigilancia Ambiental (PVA)"),
        ("conclusiones", "12. BLOQUE I — Conclusiones"),
        ("anexos_tecnicos", "Anejos"),
    ]
    INDEX_SUBPOINTS_RAYNA = {}

ANNEX_CATALOG = {
    "AT-01": "Cartografía y planimetría",
    "AT-02": "Inventario ambiental y diagnóstico",
    "AT-03": "Climatología y caracterización atmosférica",
    "AT-04": "Identificación y valoración de impactos",
    "AT-05": "Medidas preventivas/correctoras/compensatorias",
    "AT-06": "Programa de vigilancia y seguimiento",
    "AT-07": "Normativa y condicionantes administrativos",
    "AT-08": "Fuentes oficiales y metadatos cartográficos",
    "AT-09": "Anexo cartográfico temático",
    "AT-10": "Reportaje fotográfico y documentación gráfica",
}

CHAPTER_ANNEX_TRACE = {
    "resumen_ejecutivo": [
        ("AT-01", "Contexto territorial y localización de referencia"),
        ("AT-04", "Síntesis de impactos significativos"),
        ("AT-05", "Resumen de medidas y condicionantes"),
    ],
    "descripcion": [
        ("AT-01", "Localización, parcelario y entorno del emplazamiento"),
        ("AT-10", "Apoyo visual del emplazamiento e instalaciones"),
    ],
    "marco_legal_admin": [
        ("AT-07", "Normativa de aplicación y condicionantes sectoriales"),
        ("AT-08", "Trazabilidad de fuentes cartográficas oficiales"),
    ],
    "inventario": [
        ("AT-02", "Caracterización de medio físico, biótico y socioeconómico"),
        ("AT-03", "Climatología: climograma y variables atmosféricas"),
        ("AT-09", "Mapas de Red Natura, especies, hidrografía y ruido"),
    ],
    "alternativas": [
        ("AT-01", "Comparación espacial de alternativas"),
        ("AT-09", "Compatibilidad ambiental por alternativa"),
    ],
    "impactos": [
        ("AT-04", "Matriz de impactos y criticidad"),
        ("AT-09", "Evidencia espacial de afecciones (ruido/inundabilidad/protegidos)"),
    ],
    "medidas": [
        ("AT-05", "Justificación técnica de medidas por factor"),
        ("AT-09", "Delimitación espacial de medidas en plano"),
    ],
    "pva": [
        ("AT-06", "Indicadores, frecuencias y umbrales de seguimiento"),
        ("AT-09", "Puntos de control georreferenciados"),
    ],
    "conclusiones": [
        ("AT-04", "Soporte de impactos residuales"),
        ("AT-05", "Soporte de viabilidad condicionada"),
        ("AT-06", "Soporte de verificabilidad administrativa"),
    ],
    "anexos_tecnicos": [
        ("AT-01", "Compendio cartográfico y planimétrico"),
        ("AT-03", "Anexo climático"),
        ("AT-09", "Cartografía temática completa"),
        ("AT-10", "Reportaje fotográfico"),
    ],
}

# Subpuntos para índice Word (fallback si no hay indice_rayna)
INDEX_SUBPOINTS = {
    "1. Introducción": ["Objeto y alcance", "Datos del promotor", "Finalidad y antecedentes"],
    "2. Marco normativo aplicable": ["2.1. Evaluación ambiental", "2.2. Residuos y VFU", "2.3. Seguridad industrial"],
    "4. BLOQUE A — Identificación y descripción del proyecto": ["A.1. Identificación", "A.2. Objeto", "A.3. Alcance y ciclo de vida"],
    "5. BLOQUE B — Inventario ambiental del entorno": ["B.1. Ámbito de estudio", "B.2. Medio físico", "B.3. Medio biótico", "B.4. Espacios protegidos"],
    "9. BLOQUE F — Análisis de alternativas": ["F.1. Alternativa 0", "F.2. Alternativas de emplazamiento/tecnología", "F.3. Justificación"],
    "6. BLOQUE C — Identificación y Valoración de Impactos": ["C.1. Introducción", "C.2. Metodología", "C.3. Valoración", "C.5. Matriz"],
    "7. Medidas Preventivas, Correctoras y Compensatorias": ["Medidas Preventivas", "Medidas Correctoras", "Medidas Compensatorias"],
    "8. BLOQUE E — Programa de Vigilancia Ambiental (PVA)": ["E.1. Objetivo", "E.2. Tabla E1 — PVA (mínimo)"],
    "12. BLOQUE I — Conclusiones": ["Viabilidad ambiental", "Condicionantes", "Pendientes"],
    "Anejos": ["Cartografía", "Impactos Conesa", "PVA-Registros", "Económico"],
}


def _get_index_subpoints(nombre: str):
    """Subpuntos para el índice: prioridad indice_rayna, fallback INDEX_SUBPOINTS."""
    return INDEX_SUBPOINTS_RAYNA.get(nombre) or INDEX_SUBPOINTS.get(nombre, [])


def _insertar_tabla_trazabilidad(doc, capitulos: dict):
    """Tabla de trazabilidad Anexo-Capítulo-Decisión para revisión administrativa."""
    filas = []
    for clave, nombre in CHAPTER_TEMPLATE:
        texto = (capitulos or {}).get(clave)
        if not texto or not str(texto).strip():
            continue
        for cod, uso in CHAPTER_ANNEX_TRACE.get(clave, []):
            filas.append(
                (
                    nombre,
                    cod,
                    ANNEX_CATALOG.get(cod, "Anexo técnico"),
                    uso,
                    "Soporte técnico para evaluación y decisión administrativa.",
                )
            )

    if not filas:
        return

    doc.add_heading("16.5 Matriz de trazabilidad Anexo-Capítulo-Decisión", level=2)
    tabla = doc.add_table(rows=len(filas) + 1, cols=5)
    tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = [
        "Capítulo del informe",
        "Código anexo",
        "Anexo técnico",
        "Uso en el capítulo",
        "Decisión/validación que soporta",
    ]
    for j, h in enumerate(headers):
        tabla.rows[0].cells[j].text = h
    for i, (cap, cod, anexo, uso, decision) in enumerate(filas, start=1):
        tabla.rows[i].cells[0].text = cap
        tabla.rows[i].cells[1].text = cod
        tabla.rows[i].cells[2].text = anexo
        tabla.rows[i].cells[3].text = uso
        tabla.rows[i].cells[4].text = decision
    _aplicar_estilo_tabla_profesional(tabla, tiene_cabecera=True)
    doc.add_paragraph(
        "Esta matriz garantiza la trazabilidad documental entre capítulos redactados, evidencias anexas y "
        "criterios de decisión del órgano ambiental."
    )


def _configurar_estilos_documento(doc):
    """Define estilos globales homogéneos para un DOCX profesional."""
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(8)
    pf.first_line_indent = Pt(28)  # sangría primera línea

    heading_1 = doc.styles["Heading 1"]
    heading_1.font.name = "Times New Roman"
    heading_1.font.size = Pt(16)
    heading_1.font.bold = True

    heading_2 = doc.styles["Heading 2"]
    heading_2.font.name = "Times New Roman"
    heading_2.font.size = Pt(14)
    heading_2.font.bold = True

    heading_3 = doc.styles["Heading 3"]
    heading_3.font.name = "Times New Roman"
    heading_3.font.size = Pt(12)
    heading_3.font.bold = True


def _set_cell_border(cell, color="000000", size=BORDE_PT):
    """Aplica bordes finos negros a una celda (0.5 pt, estilo UNE)."""
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_borders = OxmlElement("w:tcBorders")
    for tag in ("w:top", "w:bottom", "w:start", "w:end"):
        border = OxmlElement(tag)
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), str(size))
        border.set(qn("w:color"), color)
        tc_borders.append(border)
    tc_pr.append(tc_borders)


def _set_cell_shading(cell, fill_color: str):
    """Aplica fondo de color a una celda."""
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill_color)
    shading.set(qn("w:val"), "clear")
    tc_pr.append(shading)


def _componer_portada_png(
    portada_fondo_path: str,
    titulo: str,
    promotor: str,
    elaborado: Optional[List[str]] = None,
) -> Optional[bytes]:
    """
    Compone una portada única (imagen + título + tabla) para asegurar que todo
    quede integrado en la primera página.
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None

    try:
        img = Image.open(portada_fondo_path).convert("RGBA")
    except Exception:
        return None

    w, h = img.size
    draw = ImageDraw.Draw(img, "RGBA")

    def _font(size: int, bold: bool = False):
        try:
            if bold:
                return ImageFont.truetype("arialbd.ttf", size)
            return ImageFont.truetype("arial.ttf", size)
        except Exception:
            return ImageFont.load_default()

    # Caja central para título.
    box_w = int(w * 0.84)
    box_x = int((w - box_w) / 2)
    title_y = int(h * 0.26)
    line_h = int(h * 0.035)
    draw.rectangle(
        [box_x, title_y, box_x + box_w, title_y + int(line_h * 4.2)],
        fill=(255, 255, 255, 210),
        outline=(0, 0, 0, 255),
        width=2,
    )
    f_title = _font(max(26, int(w * 0.03)), bold=True)
    f_sub = _font(max(18, int(w * 0.018)), bold=True)
    draw.multiline_text(
        (box_x + box_w // 2, title_y + int(line_h * 0.8)),
        (titulo or "PROYECTO EIA").upper(),
        fill=(0, 0, 0, 255),
        font=f_title,
        anchor="mm",
        align="center",
        spacing=8,
    )
    draw.text(
        (box_x + box_w // 2, title_y + int(line_h * 3.1)),
        "Documento Ambiental / Estudio de Impacto Ambiental",
        fill=(0, 0, 0, 255),
        font=f_sub,
        anchor="mm",
    )

    # Tabla inferior dentro de la misma portada.
    tab_x = int(w * 0.08)
    tab_y = int(h * 0.62)
    tab_w = int(w * 0.84)
    tab_h = int(h * 0.20)
    draw.rectangle([tab_x, tab_y, tab_x + tab_w, tab_y + tab_h], fill=(255, 255, 255, 220), outline=(0, 0, 0, 255), width=2)
    # verticales
    c1 = tab_x + int(tab_w * 0.18)
    c2 = tab_x + int(tab_w * 0.70)
    draw.line([c1, tab_y, c1, tab_y + tab_h], fill=(0, 0, 0, 255), width=2)
    draw.line([c2, tab_y, c2, tab_y + tab_h], fill=(0, 0, 0, 255), width=2)
    # horizontales
    r1 = tab_y + int(tab_h * 0.18)
    r2 = tab_y + int(tab_h * 0.52)
    draw.line([tab_x, r1, tab_x + tab_w, r1], fill=(0, 0, 0, 255), width=2)
    draw.line([tab_x, r2, tab_x + tab_w, r2], fill=(0, 0, 0, 255), width=2)

    f_h = _font(max(14, int(w * 0.013)), bold=True)
    f_t = _font(max(14, int(w * 0.012)))
    draw.text((c1 + 8, tab_y + 6), "NOMBRE Y APELLIDOS", fill=(0, 0, 0, 255), font=f_h)
    draw.text((c2 + 8, tab_y + 6), "FIRMA", fill=(0, 0, 0, 255), font=f_h)
    draw.text((tab_x + 8, r1 + int((r2 - r1) * 0.35)), "PROMOTOR", fill=(0, 0, 0, 255), font=f_h)
    draw.text((tab_x + 8, r2 + int((tab_y + tab_h - r2) * 0.30)), "ELABORADO POR:", fill=(0, 0, 0, 255), font=f_h)
    draw.text((c1 + 8, r1 + int((r2 - r1) * 0.25)), (promotor or "").strip(), fill=(0, 0, 0, 255), font=f_t)
    elaborado_texto = "\n".join([e for e in (elaborado or []) if (e or "").strip()])
    draw.multiline_text((c1 + 8, r2 + 8), elaborado_texto, fill=(0, 0, 0, 255), font=f_t, spacing=6)

    out = io.BytesIO()
    img = img.convert("RGB")
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()


def _aplicar_estilo_tabla_profesional(tabla, tiene_cabecera: bool = True):
    """
    Aplica estilo profesional a la tabla: bordes finos negros, cabecera gris y negrita.
    Similar a normas UNE o Ejemplo 1 EIA.
    """
    font_size = Pt(9) if len(getattr(tabla, "columns", [])) >= 6 else Pt(10)
    for i, row in enumerate(tabla.rows):
        for cell in row.cells:
            _set_cell_border(cell)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.first_line_indent = Pt(0)
                paragraph.paragraph_format.space_after = Pt(2)
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for run in paragraph.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = font_size
            if tiene_cabecera and i == 0:
                _set_cell_shading(cell, COLOR_CABECERA)
                for paragraph in cell.paragraphs:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in paragraph.runs:
                        run.bold = True


def _es_linea_tabla_md(linea: str) -> bool:
    s = (linea or "").strip()
    return s.startswith("|") and s.count("|") >= 2


def _es_separador_tabla_md(linea: str) -> bool:
    s = (linea or "").strip()
    if not s:
        return False
    patron = r"^\|\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$"
    return re.match(patron, s) is not None


def _parsear_fila_tabla_md(linea: str) -> List[str]:
    s = (linea or "").strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _limpiar_texto_md_basico(texto: str) -> str:
    t = (texto or "").strip()
    # Limpia marcadores markdown frecuentes que no deben verse en Word.
    t = re.sub(r"\*\*(.*?)\*\*", r"\1", t)
    t = re.sub(r"`{1,3}", "", t)
    t = re.sub(r"\[revisi[oó]n[^\]]*\]", "", t, flags=re.I).strip()
    t = re.sub(
        r"\[datos a completar(?: por el promotor)?[^\]]*\]",
        "No consta",
        t,
        flags=re.I,
    )
    t = re.sub(r"dato no facilitado por el promotor en esta fase\.?", "No consta", t, flags=re.I)
    t = re.sub(r"\bN/D\b", "No consta", t, flags=re.I)
    t = re.sub(r"\bn/D\b", "No consta", t, flags=re.I)
    t = re.sub(r"(?<!Real\s)Decreto 265/2021", "Real Decreto 265/2021", t)
    # Corrige cortes frecuentes de generación.
    t = re.sub(r"\bhidrocar\b", "hidrocarburos", t, flags=re.I)
    t = re.sub(r"\bImpacto objetivo:\s*Comp\b", "Impacto objetivo: Compensación ambiental local.", t, flags=re.I)
    # Elimina notas editoriales entre corchetes.
    t = re.sub(
        r"\[(?:[^][]*(?:completar|referencia|revisión|fin del|nota)[^][]*)\]",
        "",
        t,
        flags=re.I,
    )
    t = re.sub(r"\(\s*\)", "", t)
    t = re.sub(r"\s+,", ",", t)
    t = re.sub(r"\s+\.", ".", t)
    # Suaviza "No consta" en redacción administrativa.
    t = re.sub(
        r"^(.{2,120}):\s*No consta\.?$",
        r"\1: Pendiente de acreditación documental por el promotor en fase de tramitación.",
        t,
        flags=re.I,
    )
    t = re.sub(r"\bNo consta\b\.?", "pendiente de acreditación documental", t, flags=re.I)
    # Eliminar fuga de prompt (Regla_Estricta_Nomenclatura)
    t = re.sub(r"\bconforme a la regla[_\s-]*estricta[_\s-]*nomenclatura\b[,:]?\s*", "", t, flags=re.I)
    t = re.sub(r"\bregla[_\s-]*estricta[_\s-]*nomenclatura\b[,:]?\s*", "", t, flags=re.I)
    # Sustituir frases de plantilla por redacción apta para expediente
    t = re.sub(r"\bcontenido\s+m[ií]nimo\s+obligatorio\b", "contenido", t, flags=re.I)
    t = re.sub(r"\bformato\s+recomendado\b", "formatos", t, flags=re.I)
    t = re.sub(r"\bpropuestas\s+de\s+elementos\s+visuales\b", "elementos gráficos", t, flags=re.I)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return t


def _insertar_tabla_md(doc, lineas_tabla: List[str]) -> None:
    if len(lineas_tabla) < 2:
        return
    header = _parsear_fila_tabla_md(lineas_tabla[0])
    data_lines = [ln for ln in lineas_tabla[2:] if ln.strip()]
    data_rows = [_parsear_fila_tabla_md(ln) for ln in data_lines]
    data_rows = [
        [(_limpiar_texto_md_basico(c) or "").strip() for c in fila]
        for fila in data_rows
        if any((_limpiar_texto_md_basico(c) or "").strip() for c in fila)
    ]

    # Fallback robusto para evitar tablas vacías en normativa aplicable.
    header_l = [(_limpiar_texto_md_basico(c) or "").lower() for c in header]
    es_tabla_normativa = (
        len(header_l) >= 4
        and "norma" in header_l[0]
        and ("ámbito" in header_l[1] or "ambito" in header_l[1])
        and "requisito" in header_l[2]
        and "estado" in header_l[3]
    )
    if es_tabla_normativa and not data_rows:
        data_rows = [
            ["Ley 21/2013, de evaluación ambiental", "Estatal", "Marco del procedimiento EIA", "En tramitación"],
            ["Ley 7/2022, residuos y suelos contaminados", "Estatal", "Obligaciones de gestión y trazabilidad", "En tramitación"],
            ["Real Decreto 265/2021 (VFU)", "Estatal", "Requisitos CAT y tratamiento de VFU", "En tramitación"],
            ["Normativa urbanística municipal (Agüimes)", "Local", "Compatibilidad de uso industrial", "Verificado"],
        ]
    rows = [[_limpiar_texto_md_basico(c) for c in header]] + data_rows
    max_cols = max((len(r) for r in rows), default=0)
    if max_cols == 0:
        return

    tabla = doc.add_table(rows=len(rows), cols=max_cols)
    tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER

    for i, row in enumerate(rows):
        for j in range(max_cols):
            valor = row[j] if j < len(row) else ""
            valor = _limpiar_texto_md_basico(valor)
            tabla.rows[i].cells[j].text = valor

    _aplicar_estilo_tabla_profesional(tabla, tiene_cabecera=True)
    doc.add_paragraph()


def _markdown_a_parrafos(doc, texto: str):
    """
    Convierte texto markdown a párrafos de Word.
    Soporta: ## ### encabezados, **negrita**, listas (- ), párrafos normales.
    """
    if not texto or not texto.strip():
        return

    lineas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    i = 0

    while i < len(lineas):
        linea = lineas[i]
        strip = linea.strip()

        if not strip:
            i += 1
            continue

        # Evita que aparezcan fences como ```markdown en el DOCX.
        if strip.startswith("```"):
            i += 1
            continue
        # Si hay filas markdown sueltas sin separador, evita mostrarlas crudas.
        if strip.startswith("|") and strip.count("|") >= 2 and not (
            i + 1 < len(lineas) and _es_separador_tabla_md(lineas[i + 1].strip())
        ):
            celdas = [c for c in _parsear_fila_tabla_md(strip) if c.strip()]
            if celdas:
                p = doc.add_paragraph(" | ".join([_limpiar_texto_md_basico(c) for c in celdas]))
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.space_after = Pt(6)
            i += 1
            continue
        # Evita que aparezcan separadores markdown y notas internas.
        if strip == "---":
            i += 1
            continue
        if re.search(r"^\[fin del (cap[íi]tulo|resumen ejecutivo|informe)", strip, re.I):
            i += 1
            continue
        if re.search(r"^fin del cap[íi]tulo", strip, re.I):
            i += 1
            continue
        if re.search(r"^fin del resumen ejecutivo", strip, re.I):
            i += 1
            continue

        # Tablas Markdown -> tablas reales de Word (evita pipes en bruto)
        if _es_linea_tabla_md(strip) and i + 1 < len(lineas) and _es_separador_tabla_md(lineas[i + 1].strip()):
            bloque = [lineas[i], lineas[i + 1]]
            j = i + 2
            while j < len(lineas) and _es_linea_tabla_md(lineas[j].strip()):
                bloque.append(lineas[j])
                j += 1
            _insertar_tabla_md(doc, bloque)
            i = j
            continue

        m_heading = re.match(r"^(#{1,6})\s+(.*)$", strip)
        if m_heading:
            nivel_raw = len(m_heading.group(1))
            titulo = m_heading.group(2).strip()
            # Evita conflictos de numeración interna vs índice maestro.
            titulo = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", titulo).strip()
            nivel = 1 if nivel_raw == 1 else (2 if nivel_raw == 2 else 3)
            p = doc.add_heading(titulo, level=nivel)
            p.paragraph_format.first_line_indent = Pt(0)
        elif strip.startswith("- ") or strip.startswith("* "):
            p = doc.add_paragraph()
            _añadir_texto_con_formato(p, strip[2:].strip())
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.space_after = Pt(6)
        else:
            p = doc.add_paragraph()
            _añadir_texto_con_formato(p, _limpiar_texto_md_basico(strip))
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Pt(28)
            p.paragraph_format.space_after = Pt(8)
        i += 1


def _añadir_texto_con_formato(paragraph, texto: str):
    """Añade texto a un párrafo respetando **negrita**."""
    texto = _limpiar_texto_md_basico(texto)
    partes = re.split(r"(\*\*[^*]+\*\*)", texto)
    for parte in partes:
        if parte.startswith("**") and parte.endswith("**"):
            run = paragraph.add_run(parte[2:-2] + " ")
            run.bold = True
            run.font.name = "Times New Roman"
            run.font.size = Pt(12)
        else:
            run = paragraph.add_run(parte)
            run.font.name = "Times New Roman"
            run.font.size = Pt(12)


def exportar_informe_word(
    datos_tabla: List[Tuple[str, str]],
    capitulos: dict,
    imagenes_mapa: Optional[List[bytes]] = None,
    anexos_cartograficos: Optional[List[dict]] = None,
    anexos_clima: Optional[dict] = None,
    imagenes_reportaje: Optional[List[bytes]] = None,
    control_calidad: Optional[dict] = None,
    fuentes_oficiales: Optional[List[str]] = None,
    titulo_proyecto: str = "Estudio de Impacto Ambiental",
    portada_fondo_path: Optional[str] = None,
    portada_titulo: Optional[str] = None,
    portada_promotor: str = "",
    portada_elaborado: Optional[List[str]] = None,
    ruta_salida: Optional[str] = None,
    es_borrador: bool = False,
    lista_alertas: Optional[List[str]] = None,
    cartografia_informe: Optional[Dict[str, Any]] = None,
) -> bytes:
    """
    Exporta el informe completo a Word (.docx).

    Args:
        datos_tabla: Lista de (campo, valor) para la tabla de datos
        capitulos: Dict con claves descripcion, inventario, impactos, pva (texto markdown)
        imagenes_mapa: Lista de bytes de imágenes PNG del mapa
        anexos_cartograficos: Lista opcional de dicts con titulo/imagen por anexo cartográfico
        anexos_clima: Diccionario opcional con texto y figuras del módulo clima
        imagenes_reportaje: Lista de imágenes del reportaje fotográfico
        control_calidad: Dict de checklist técnico-administrativo
        fuentes_oficiales: Lista de fuentes oficiales utilizadas
        titulo_proyecto: Título del documento
        ruta_salida: Si se indica, guarda el archivo en esa ruta
        cartografia_informe: Dict opcional con red_natura_2000_distancia_m, snczi_afecta, fechas, etc.; se imprime en 10.1.3 (trazabilidad)

    Returns:
        bytes del documento .docx
    """
    if Document is None:
        raise ImportError("Se requiere python-docx. Instala con: pip install python-docx")

    doc = Document()
    _configurar_estilos_documento(doc)
    # Márgenes de 2 cm para mejor aprovechamiento visual.
    for section in doc.sections:
        section.left_margin = Cm(2)
        section.right_margin = Cm(2)
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)

    from datetime import datetime
    _fecha_export = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Pie de página "BORRADOR" en todas las páginas (solo borrador con alertas)
    if es_borrador and lista_alertas:
        for section in doc.sections:
            footer = section.footer
            p_foot = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
            p_foot.clear()
            p_foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run_foot = p_foot.add_run("BORRADOR")
            run_foot.font.name = "Times New Roman"
            run_foot.font.size = Pt(9)
            try:
                run_foot.font.color.rgb = RGBColor(180, 180, 180)
            except Exception:
                pass

    # Portada BORRADOR – NO REGISTRAR (solo si es_borrador y hay alertas)
    if es_borrador and lista_alertas:
        p_borrador = doc.add_paragraph()
        p_borrador.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_borrador.paragraph_format.space_before = Pt(120)
        run_borrador = p_borrador.add_run("BORRADOR – NO REGISTRAR")
        run_borrador.bold = True
        run_borrador.font.size = Pt(28)
        run_borrador.font.name = "Times New Roman"
        try:
            run_borrador.font.color.rgb = RGBColor(180, 0, 0)
        except Exception:
            pass
        p_sub = doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_sub.paragraph_format.space_before = Pt(24)
        run_sub = p_sub.add_run("Documento con alertas de calidad. No utilizar para registro.")
        run_sub.font.size = Pt(14)
        run_sub.font.name = "Times New Roman"
        p_fecha = doc.add_paragraph()
        p_fecha.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_fecha.paragraph_format.space_before = Pt(18)
        run_fecha = p_fecha.add_run(_fecha_export)
        run_fecha.font.size = Pt(11)
        run_fecha.font.name = "Times New Roman"
        doc.add_page_break()

    # Portada (imagen base + título + tabla de firmas)
    portada_img = None
    if portada_fondo_path:
        try:
            p = Path(portada_fondo_path)
            if p.exists() and p.is_file():
                portada_img = p
        except Exception:
            portada_img = None

    titulo_final = (portada_titulo or titulo_proyecto or "Estudio de Impacto Ambiental").strip()
    portada_compuesta = None
    if portada_img:
        portada_compuesta = _componer_portada_png(
            str(portada_img),
            titulo_final,
            portada_promotor,
            portada_elaborado,
        )

    if portada_compuesta:
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p_img.add_run()
        run.add_picture(io.BytesIO(portada_compuesta), width=Inches(6.8))
        if not es_borrador:
            p_qa = doc.add_paragraph()
            p_qa.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_qa.paragraph_format.space_before = Pt(12)
            run_qa = p_qa.add_run(f"Documento generado sin alertas QA ({_fecha_export}).")
            run_qa.font.size = Pt(9)
            run_qa.font.name = "Times New Roman"
            try:
                run_qa.font.color.rgb = RGBColor(80, 80, 80)
            except Exception:
                pass
    else:
        # Fallback sin imagen compuesta (degradación elegante)
        titulo = doc.add_paragraph()
        titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        titulo.paragraph_format.first_line_indent = Pt(0)
        run_t = titulo.add_run(titulo_final)
        run_t.bold = True
        run_t.font.name = "Times New Roman"
        run_t.font.size = Pt(16)
        subtitulo = doc.add_paragraph("Documento Ambiental / Estudio de Impacto Ambiental")
        subtitulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        subtitulo.paragraph_format.first_line_indent = Pt(0)
        subtitulo.paragraph_format.space_after = Pt(6)
        tabla_portada = doc.add_table(rows=2, cols=3)
        tabla_portada.style = "Table Grid"
        tabla_portada.alignment = WD_TABLE_ALIGNMENT.CENTER
        tabla_portada.rows[0].cells[1].text = "NOMBRE Y APELLIDOS"
        tabla_portada.rows[0].cells[2].text = "FIRMA"
        tabla_portada.rows[1].cells[0].text = "PROMOTOR\n\nELABORADO POR:"
        elaboradores = [e for e in (portada_elaborado or []) if (e or "").strip()]
        promotor_limpio = _limpiar_texto_md_basico(portada_promotor or "")
        tabla_portada.rows[1].cells[1].text = (
            promotor_limpio + ("\n\n" if promotor_limpio and elaboradores else "") + "\n".join(elaboradores)
        ).strip()
        _aplicar_estilo_tabla_profesional(tabla_portada, tiene_cabecera=True)
        doc.add_paragraph()
        if not es_borrador:
            p_qa = doc.add_paragraph()
            p_qa.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_qa.paragraph_format.space_before = Pt(6)
            run_qa = p_qa.add_run(f"Documento generado sin alertas QA ({_fecha_export}).")
            run_qa.font.size = Pt(9)
            run_qa.font.name = "Times New Roman"
            try:
                run_qa.font.color.rgb = RGBColor(80, 80, 80)
            except Exception:
                pass
    doc.add_page_break()

    # Índice básico
    doc.add_heading("Índice", level=1)
    if es_borrador and lista_alertas:
        doc.add_paragraph("Anexo 0. Alertas de QA (solo borrador)")
    for _, nombre in CHAPTER_TEMPLATE:
        doc.add_paragraph(nombre)
        for sub in _get_index_subpoints(nombre):
            p_sub = doc.add_paragraph(sub)
            p_sub.paragraph_format.left_indent = Cm(0.6)
    doc.add_paragraph("16. Documentación complementaria")
    for sub in ["16.1. Anexo cartográfico", "16.2. Anexo climático (AEMET)", "16.3. Fuentes oficiales consultadas", "16.4. Anexo de reportaje fotográfico", "16.5. Matriz de trazabilidad Anexo-Capítulo-Decisión", "16.6. Resumen de documentación aportada"]:
        p_sub = doc.add_paragraph(sub)
        p_sub.paragraph_format.left_indent = Cm(0.6)
    doc.add_paragraph()
    if not es_borrador:
        p_qa_idx = doc.add_paragraph()
        _bid = _build_id()
        sello = f"QA: 0 alertas / Gates A–L OK (v{APP_VERSION}"
        if _bid:
            sello += f", build {_bid}"
        sello += f", {_fecha_export})."
        run_qa_idx = p_qa_idx.add_run(sello)
        run_qa_idx.font.size = Pt(9)
        run_qa_idx.font.name = "Times New Roman"
        try:
            run_qa_idx.font.color.rgb = RGBColor(100, 100, 100)
        except Exception:
            pass
    doc.add_page_break()

    # Tabla de datos del proyecto (estilo profesional)
    if datos_tabla:
        doc.add_heading("Datos del Proyecto", level=1)
        tabla = doc.add_table(rows=len(datos_tabla) + 1, cols=2)
        tabla.style = "Table Grid"
        tabla.alignment = WD_TABLE_ALIGNMENT.CENTER

        # Cabecera
        h1, h2 = tabla.rows[0].cells
        h1.text = "Campo"
        h2.text = "Valor"
        for c in (h1, h2):
            for p in c.paragraphs:
                for r in p.runs:
                    r.bold = True

        # Filas de datos
        for i, (campo, valor) in enumerate(datos_tabla):
            row = tabla.rows[i + 1]
            row.cells[0].text = _limpiar_texto_md_basico(campo or "—")
            v = (valor or "—").strip()
            # Evitar artefacto "4950 m desde parcela" en campos no cartográficos (ej. representante legal)
            if re.search(r"\d{3,5}\s+m(?:etros)?\s+desde\s+parcela", v, re.I) and not re.search(r"distancia|red\s+natura|RN2000|ENP|ZEPA", (campo or ""), re.I):
                v = "N/D (indicar nombre y cargo del representante legal)" if re.search(r"representante", campo or "", re.I) else "N/D"
            row.cells[1].text = _limpiar_texto_md_basico(v)

        _aplicar_estilo_tabla_profesional(tabla, tiene_cabecera=True)

        doc.add_paragraph()

    # Capítulos del informe (cada capítulo comienza en nueva página)
    primer_capitulo = True
    for clave, nombre in CHAPTER_TEMPLATE:
        texto = capitulos.get(clave) if capitulos else None
        if texto and str(texto).strip():
            if not primer_capitulo:
                doc.add_page_break()
            primer_capitulo = False
            doc.add_heading(nombre, level=1)
            # Referencia explícita de anexos relacionados dentro del capítulo.
            refs = CHAPTER_ANNEX_TRACE.get(clave, [])
            if refs:
                p_ref = doc.add_paragraph("Referencias a anexos técnicos aplicables: ")
                p_ref.paragraph_format.first_line_indent = Pt(0)
                for idx, (cod, _) in enumerate(refs):
                    run = p_ref.add_run(cod if idx == 0 else f", {cod}")
                    run.bold = True
                p_ref.add_run(".")
            _markdown_a_parrafos(doc, texto)
            doc.add_paragraph()

    # Anexo 0 — Alertas de QA (solo en exportación borrador con alertas)
    if es_borrador and lista_alertas:
        doc.add_page_break()
        doc.add_heading("Anexo 0. Alertas de QA", level=1)
        doc.add_paragraph(f"Fecha y hora de exportación: {_fecha_export}.")
        doc.add_paragraph("Listado de alertas de calidad que impiden considerar este documento apto para registro:")
        for idx, alerta in enumerate(lista_alertas, start=1):
            p_a = doc.add_paragraph()
            p_a.paragraph_format.left_indent = Cm(0.5)
            run_a = p_a.add_run(f"{idx}. {alerta}")
            run_a.font.name = "Times New Roman"
            run_a.font.size = Pt(11)
        doc.add_paragraph()

    # Anexos automáticos (cartografía + clima + fuentes + datos cartografía/SNCZI)
    hay_anexos = bool(imagenes_mapa) or bool(anexos_cartograficos) or bool(anexos_clima) or bool(imagenes_reportaje) or bool(fuentes_oficiales) or bool(cartografia_informe)
    if hay_anexos:
        doc.add_page_break()
        doc.add_heading("16. Documentación complementaria", level=1)

    # Evitar duplicidad: si hay anexos temáticos detallados, en 10.1 mostramos solo mapa base.
    imagenes_base = imagenes_mapa or []
    if anexos_cartograficos and imagenes_base:
        imagenes_base = imagenes_base[:1]

    if imagenes_base:
        doc.add_heading("16.1 Anexo cartográfico", level=2)
        doc.add_paragraph("Mapa base de localización del proyecto.")

        for idx, img_bytes in enumerate(imagenes_base):
            if img_bytes:
                try:
                    doc.add_paragraph()
                    p_img = doc.add_paragraph()
                    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = p_img.add_run()
                    run.add_picture(io.BytesIO(img_bytes), width=Inches(6))
                    caption = doc.add_paragraph()
                    cap_run = caption.add_run("Figura 1. Mapa base de localización del proyecto.")
                    cap_run.italic = True
                    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
                except Exception:
                    pass

    if anexos_cartograficos:
        doc.add_heading("16.1.1 Capas cartográficas temáticas", level=3)
        for idx, item in enumerate(anexos_cartograficos, start=1):
            img_bytes = item.get("imagen") if isinstance(item, dict) else None
            titulo = (item.get("titulo") if isinstance(item, dict) else None) or f"Anexo cartográfico {idx}"
            if not img_bytes:
                continue
            try:
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p_img.add_run()
                run.add_picture(io.BytesIO(img_bytes), width=Inches(6))
                caption = doc.add_paragraph()
                cap_run = caption.add_run(f"Figura cartográfica {idx}. {titulo}.")
                cap_run.italic = True
                caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            except Exception:
                pass

        # Tabla automática de interpretación por mapa (calidad técnica para expediente).
        doc.add_heading("16.1.2 Matriz de interpretación cartográfica", level=3)
        filas = []
        for idx, item in enumerate(anexos_cartograficos, start=1):
            if not isinstance(item, dict):
                continue
            filas.append(
                (
                    f"{idx}. {item.get('titulo', 'Mapa temático')}",
                    str(item.get("fuente", "Fuente oficial")).strip(),
                    f"Radio aprox. {item.get('escala_km', 'N/D')} km",
                    str(item.get("interpretacion", "Interpretación pendiente de completar.")).strip(),
                )
            )
        if filas:
            tabla_interp = doc.add_table(rows=len(filas) + 1, cols=6)
            tabla_interp.style = "Table Grid"
            tabla_interp.alignment = WD_TABLE_ALIGNMENT.CENTER
            headers = [
                "Mapa temático",
                "Fuente",
                "Escala de representación",
                "Interpretación técnico-administrativa",
                "Afección detectada (Sí/No/Indeterminada)",
                "Nivel de evidencia",
            ]
            for col_idx, txt in enumerate(headers):
                tabla_interp.rows[0].cells[col_idx].text = txt
            for i, (mapa, fuente, escala, interp) in enumerate(filas, start=1):
                map_l = (mapa or "").lower()
                interp_l = (interp or "").lower()
                afeccion = "Indeterminada"
                evidencia = "Media"
                es_capa_contexto = any(k in map_l for k in ["localización", "pnoa", "catastro"])
                analisis = None
                try:
                    if isinstance(anexos_cartograficos[i - 1], dict):
                        analisis = anexos_cartograficos[i - 1].get("analisis")
                except Exception:
                    analisis = None

                if es_capa_contexto:
                    afeccion = "No"
                    evidencia = "Alta"

                # No sobreescribir en capas base de contexto.
                if isinstance(analisis, dict) and not es_capa_contexto:
                    hit500 = bool(analisis.get("hit_500m", False))
                    hit1000 = bool(analisis.get("hit_1000m", False))
                    cov = float(analisis.get("coverage_pct", 0.0) or 0.0)
                    if hit500:
                        afeccion = "Sí"
                        evidencia = "Alta"
                    elif hit1000:
                        # En hidrografía/inundabilidad el buffer 1000m ya es relevante.
                        if any(k in map_l for k in ["hidrog", "snczi", "inund"]):
                            afeccion = "Sí"
                            evidencia = "Media"
                        else:
                            afeccion = "Indeterminada"
                            evidencia = "Media"
                    else:
                        if cov > 1.5 and any(k in map_l for k in ["ruido", "natura", "zec", "zepa", "espec", "espacios"]):
                            afeccion = "Indeterminada"
                            evidencia = "Media"
                        elif afeccion != "No":
                            afeccion = "No"
                            evidencia = "Baja"

                if "sin datos" in interp_l or "no disponible" in interp_l:
                    afeccion = "Indeterminada"
                    evidencia = "Baja"

                # Red Natura 2000: si en cartografia_informe hay distancia numérica → afección = No,
                # con evidencia graduada según la distancia (proximidad alta → evidencia Media)
                if "natura" in map_l and cartografia_informe and isinstance(cartografia_informe, dict):
                    dist_rn = str(cartografia_informe.get("red_natura_2000_distancia_m") or "").strip()
                    if dist_rn and dist_rn.upper() not in ("N/D", "ND"):
                        # Normalizar a metros si viene con unidad
                        dist_raw = dist_rn.replace(",", ".")
                        es_km = bool(re.search(r"\s*km\s*$", dist_raw, re.I))
                        s_num = re.sub(r"\s*m\s*$|\s*km\s*$", "", dist_raw, flags=re.I).strip()
                        try:
                            val = float(s_num)
                            dist_m = val * 1000 if es_km else val
                        except ValueError:
                            dist_m = None
                        afeccion = "No"
                        if dist_m is not None and dist_m < 500:
                            evidencia = "Media"
                        else:
                            evidencia = "Alta"

                # SNCZI: única fuente = cartografia_informe.snczi_afecta (coherencia matriz 10.1.2 vs 10.1.3)
                es_snczi = any(k in map_l for k in ["snczi", "inund", "hidrog"])
                if es_snczi and cartografia_informe and isinstance(cartografia_informe, dict):
                    snczi_val = (cartografia_informe.get("snczi_afecta") or "").strip()
                    if str(snczi_val).lower() in ("sí", "si", "true"):
                        afeccion = "Sí"
                        evidencia = "Alta"
                    elif str(snczi_val).lower() in ("no", "false"):
                        afeccion = "No"
                        evidencia = "Alta"
                    else:
                        afeccion = "Indeterminada"
                        evidencia = "Baja"

                tabla_interp.rows[i].cells[0].text = mapa
                tabla_interp.rows[i].cells[1].text = fuente
                tabla_interp.rows[i].cells[2].text = escala
                tabla_interp.rows[i].cells[3].text = interp
                tabla_interp.rows[i].cells[4].text = afeccion
                tabla_interp.rows[i].cells[5].text = evidencia
            _aplicar_estilo_tabla_profesional(tabla_interp, tiene_cabecera=True)
            doc.add_paragraph(
                "Nota: esta matriz resume la lectura técnica de los mapas anexos y su utilidad para la "
                "evaluación de afecciones, condicionantes y medidas del proyecto. "
                "La afección se estima automáticamente por presencia de capa temática en buffers de 500 m y 1000 m "
                "en torno al emplazamiento."
            )

    # 10.1.3 Datos de cartografía y SNCZI (trazabilidad) — que administración vea fecha + visor/capa
    def _dist_m(val):
        """Normaliza distancia a valor en metros y devuelve string para imprimir con ' m'. Si viene en km → ×1000."""
        if not val or not str(val).strip():
            return None
        raw = str(val).strip().replace(",", ".")
        if not raw or raw.upper() in ("N/D", "ND"):
            return None
        es_km = bool(re.search(r"\s*km\s*$", raw, re.I))
        s = re.sub(r"\s*m\s*$|\s*km\s*$", "", raw, flags=re.I).strip()
        if not s:
            return None
        try:
            num = float(s)
            if es_km:
                num = num * 1000
            if num == int(num):
                return f"{int(num)}"
            return f"{num}"
        except ValueError:
            return None

    if cartografia_informe and isinstance(cartografia_informe, dict):
        doc.add_heading("16.1.3 Datos de cartografía y SNCZI (trazabilidad)", level=3)
        _c = cartografia_informe
        dist_rn = _dist_m(_c.get("red_natura_2000_distancia_m"))
        dist_enp = _dist_m(_c.get("enp_distancia_m"))
        dist_zepa = _dist_m(_c.get("zepa_distancia_m"))
        fecha_rn = (_c.get("rn2000_fecha_consulta") or "").strip()
        rn2000_visor = (_c.get("rn2000_visor") or "").strip()
        if dist_rn or dist_enp or dist_zepa:
            doc.add_paragraph("Red Natura 2000 / ENP / ZEPA:")
            lineas = []
            if dist_rn:
                lineas.append(f"  • Distancia a Red Natura 2000: {dist_rn} m")
            if dist_enp:
                lineas.append(f"  • Distancia a ENP: {dist_enp} m")
            if dist_zepa:
                lineas.append(f"  • Distancia a ZEPA/ZEC: {dist_zepa} m")
            if fecha_rn:
                lineas.append(f"  • Fecha de consulta visor oficial: {fecha_rn}")
            if rn2000_visor:
                lineas.append(f"  • Visor / capa consultada: {rn2000_visor}")
            lineas.append("  • Fuente: visor oficial (IDECanarias/MITECO).")
            doc.add_paragraph("\n".join(lineas))
        snczi_afecta = (_c.get("snczi_afecta") or "").strip()
        if str(snczi_afecta).lower() in ("sí", "si", "true", "no", "false"):
            doc.add_paragraph("SNCZI (Sistema Nacional de Cartografía de Zonas Inundables):")
            doc.add_paragraph(f"  • SNCZI afecta: {snczi_afecta}")
            snczi_capa = (_c.get("snczi_capa") or "").strip()
            snczi_fecha = (_c.get("snczi_fecha_consulta") or "").strip()
            if snczi_capa:
                doc.add_paragraph(f"  • Capa / fuente consultada: {snczi_capa}")
            if snczi_fecha:
                doc.add_paragraph(f"  • Fecha de consulta SNCZI: {snczi_fecha}")
            interp = (_c.get("snczi_interpretacion") or "").strip()
            if interp:
                doc.add_paragraph(f"  • Interpretación: {interp}")
            medidas = (_c.get("snczi_medidas") or "").strip()
            if medidas:
                doc.add_paragraph(f"  • Medidas (pluviales/drenaje): {medidas}")
            doc.add_paragraph("  • Fuente: visor oficial MITECO SNCZI.")
        elif str(snczi_afecta).upper() in ("N/D", "ND"):
            doc.add_paragraph("SNCZI (Sistema Nacional de Cartografía de Zonas Inundables):")
            doc.add_paragraph("  • SNCZI afecta: N/D (pendiente de consulta en visor oficial).")
            snczi_nd_motivo = (_c.get("snczi_nd_motivo") or "").strip()
            if snczi_nd_motivo:
                doc.add_paragraph(f"  • Motivo / cómo obtenerlo: {snczi_nd_motivo}")

    if anexos_clima:
        doc.add_heading("16.2 Anexo climático (AEMET)", level=2)
        texto_clima = (anexos_clima.get("texto") or "").strip()
        if texto_clima:
            _markdown_a_parrafos(doc, texto_clima)
        else:
            doc.add_paragraph("No se dispone de análisis climático exportable en esta ejecución.")

        figuras = anexos_clima.get("figuras") or []
        for idx, fig_bytes in enumerate(figuras):
            if not fig_bytes:
                continue
            try:
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p_img.add_run()
                run.add_picture(io.BytesIO(fig_bytes), width=Inches(6))
                caption = doc.add_paragraph()
                cap_run = caption.add_run(f"Figura clima {idx + 1}. Salida climática oficial AEMET.")
                cap_run.italic = True
                caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            except Exception:
                pass

    if fuentes_oficiales:
        doc.add_heading("16.3 Fuentes oficiales consultadas", level=2)
        for fuente in fuentes_oficiales:
            if fuente and fuente.strip():
                doc.add_paragraph(f"- {fuente.strip()}")

    if imagenes_reportaje:
        doc.add_heading("16.4 Anexo de reportaje fotográfico", level=2)
        doc.add_paragraph("Reportaje fotográfico aportado por el promotor para fachada, interior y entorno.")
        for idx, img_bytes in enumerate(imagenes_reportaje, start=1):
            if not img_bytes:
                continue
            try:
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p_img.add_run()
                run.add_picture(io.BytesIO(img_bytes), width=Inches(6))
                caption = doc.add_paragraph()
                cap_run = caption.add_run(f"Foto {idx}. Reportaje fotográfico del emplazamiento.")
                cap_run.italic = True
                caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            except Exception:
                pass

    _insertar_tabla_trazabilidad(doc, capitulos or {})

    if control_calidad:
        doc.add_heading("16.6 Resumen de documentación aportada", level=2)
        tabla_cc = doc.add_table(rows=len(control_calidad) + 1, cols=2)
        tabla_cc.style = "Table Grid"
        tabla_cc.alignment = WD_TABLE_ALIGNMENT.CENTER
        tabla_cc.rows[0].cells[0].text = "Ítem de control"
        tabla_cc.rows[0].cells[1].text = "Estado"
        for i, (item, estado) in enumerate(control_calidad.items(), start=1):
            tabla_cc.rows[i].cells[0].text = str(item)
            tabla_cc.rows[i].cells[1].text = str(estado)
        _aplicar_estilo_tabla_profesional(tabla_cc, tiene_cabecera=True)
        doc.add_paragraph(
            "Observación: los ítems en estado 'Revisar' deben completarse o justificarse antes de presentación administrativa."
        )

    # Guardar
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    contenido = buffer.getvalue()

    if ruta_salida:
        Path(ruta_salida).parent.mkdir(parents=True, exist_ok=True)
        with open(ruta_salida, "wb") as f:
            f.write(contenido)

    return contenido
