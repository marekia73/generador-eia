import io
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

try:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
    from docx.table import Table
except ImportError:
    Document = None


def crear_indice_automatico(doc):
    paragraph = doc.add_paragraph()
    run = paragraph.add_run("ÍNDICE")
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = COLOR_TITULO
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph()
    
    # Create a simple table of contents
    toc_items = [
        ("Marco Legal", 2),
        ("Datos del Proyecto", 3),
        ("1. Descripción del Proyecto", 4),
        ("2. Inventario Ambiental", 5),
        ("3. Identificación y Evaluación de Impactos", 6),
        ("4. Programa de Vigilancia Ambiental (PVA)", 7),
        ("Tablas", 8),
        ("Anexo climatológico", 9),
        ("Anexo cartográfico", 10),
        ("Figuras", 11),
        ("Índice de Anejos", 12),
    ]
    
    for title, page_num in toc_items:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.5)
        p.add_run(f"{title}")
        p.add_run(f".................................................. {page_num}")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    
    doc.add_paragraph()


COLOR_TITULO = RGBColor(0x1F, 0x4E, 0x79)
COLOR_CABECERA = "D9D9D9"
BORDE_PT = 4


def _set_cell_border(cell, color: str = "000000", size: int = BORDE_PT) -> None:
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


def _set_cell_shading(cell, fill_color: str) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill_color)
    shading.set(qn("w:val"), "clear")
    tc_pr.append(shading)


def _apply_table_style(tabla, header: bool = True) -> None:
    for i, row in enumerate(tabla.rows):
        for cell in row.cells:
            _set_cell_border(cell)
            if header and i == 0:
                _set_cell_shading(cell, COLOR_CABECERA)
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.bold = True


def configurar_estilos(doc) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11)

    if "EIA_Titulo" not in [s.name for s in doc.styles]:
        titulo_style = doc.styles.add_style("EIA_Titulo", 1)
        titulo_style.base_style = doc.styles["Heading 1"]
    else:
        titulo_style = doc.styles["EIA_Titulo"]

    titulo_style.font.name = "Arial"
    titulo_style.font.size = Pt(12)
    titulo_style.font.bold = True
    titulo_style.font.color.rgb = COLOR_TITULO

    if "EIA_Titulo2" not in [s.name for s in doc.styles]:
        titulo2_style = doc.styles.add_style("EIA_Titulo2", 2)
        titulo2_style.base_style = doc.styles["Heading 2"]
    else:
        titulo2_style = doc.styles["EIA_Titulo2"]

    titulo2_style.font.name = "Arial"
    titulo2_style.font.size = Pt(12)
    titulo2_style.font.bold = True
    titulo2_style.font.color.rgb = COLOR_TITULO

    if "EIA_PieFigura" not in [s.name for s in doc.styles]:
        pie_style = doc.styles.add_style("EIA_PieFigura", 1)
        pie_style.base_style = doc.styles["Normal"]
    else:
        pie_style = doc.styles["EIA_PieFigura"]

    pie_style.font.name = "Arial"
    pie_style.font.size = Pt(10)
    pie_style.font.italic = True


def _parrafo_normal(doc, texto: str):
    p = doc.add_paragraph(texto)
    try:
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    except Exception:
        pass
    return p


def _add_texto_con_negrita(paragraph, texto: str) -> None:
    partes = re.split(r"(\*\*[^*]+\*\*)", texto)
    for parte in partes:
        if parte.startswith("**") and parte.endswith("**"):
            run = paragraph.add_run(parte[2:-2])
            run.bold = True
        else:
            paragraph.add_run(parte)


def add_markdown_basico(doc, texto: str) -> None:
    if not texto or not str(texto).strip():
        return

    lineas = str(texto).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for linea in lineas:
        s = linea.strip()
        if not s:
            continue
        if s.startswith("### "):
            doc.add_paragraph(s[4:].strip(), style="EIA_Titulo2")
        elif s.startswith("## "):
            doc.add_paragraph(s[3:].strip(), style="EIA_Titulo2")
        elif s.startswith("# "):
            doc.add_paragraph(s[2:].strip(), style="EIA_Titulo")
        elif s.startswith("- ") or s.startswith("* "):
            p = doc.add_paragraph()
            _add_texto_con_negrita(p, s[2:].strip())
            p.paragraph_format.left_indent = Inches(0.25)
        else:
            p = doc.add_paragraph()
            _add_texto_con_negrita(p, s)
            try:
                p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            except Exception:
                pass


def crear_tabla_profesional(doc, df: pd.DataFrame, titulo: Optional[str] = None):
    if titulo:
        doc.add_paragraph(titulo, style="EIA_Titulo2")

    df2 = df.copy()
    df2 = df2.fillna("")

    tabla = doc.add_table(rows=len(df2) + 1, cols=len(df2.columns))
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER

    for j, col in enumerate(df2.columns):
        tabla.cell(0, j).text = str(col)

    for i in range(len(df2)):
        for j, col in enumerate(df2.columns):
            tabla.cell(i + 1, j).text = str(df2.iloc[i, j])

    _apply_table_style(tabla, header=True)
    doc.add_paragraph()
    return tabla


def insertar_figura(
    doc,
    img_bytes: bytes,
    caption: str,
    width_inches: float = 6.0,
) -> None:
    if not img_bytes:
        return

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p_img.add_run()
    run.add_picture(io.BytesIO(img_bytes), width=Inches(width_inches))

    p_cap = doc.add_paragraph(caption, style="EIA_PieFigura")
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER


def _normalizar_caption(caption: str, numero: int) -> str:
    cap = (caption or "").strip()
    if not cap:
        return f"Figura {numero}."
    if re.match(r"^Figura\s+\d+\.", cap, flags=re.IGNORECASE):
        return cap
    if cap.lower().startswith("figura"):
        return cap
    return f"Figura {numero}. {cap}"


def generar_borrador_eia(
    datos_tabla: Sequence[Tuple[str, str]],
    capitulos: Dict[str, str],
    tablas: Optional[Dict[str, pd.DataFrame]] = None,
    figuras: Optional[List[Tuple[bytes, str]]] = None,
    titulo_proyecto: str = "Estudio de Impacto Ambiental",
    ruta_salida: Optional[str] = None,
) -> bytes:
    if Document is None:
        raise ImportError("Se requiere python-docx. Instala con: pip install python-docx")

    doc = Document()
    configurar_estilos(doc)

    t = doc.add_paragraph(titulo_proyecto, style="EIA_Titulo")
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()

    # Índice automático (Tabla de Contenidos)
    crear_indice_automatico(doc)

    # Marco Legal (automático)
    doc.add_paragraph("Marco Legal", style="EIA_Titulo")
    texto_legal = (
        "El presente Estudio de Impacto Ambiental se enmarca en la siguiente normativa vigente:\n\n"
        "- **Ley 21/2013, de 9 de diciembre, de evaluación ambiental**: Establece el marco general para la evaluación de proyectos, incluyendo el artículo 35 sobre accidentes graves y catástrofes.\n\n"
        "- **Real Decreto 445/2023, de 13 de junio**: modifica los anexos I, II y III de la Ley 21/2013, de evaluación ambiental, actualizando las tipologías y umbrales de proyectos sometidos a evaluación ordinaria o simplificada y los criterios del Anexo III.\n\n"
        "- **Ley 7/2022, de 8 de abril, de residuos y suelos contaminados para una economía circular**: Establece los principios jerárquicos de gestión de residuos y obligaciones de los productores.\n\n"
        "Esta normativa es de aplicación obligatoria y define los contenidos mínimos, plazos y responsabilidades del promotor en el proceso de evaluación ambiental."
    )
    add_markdown_basico(doc, texto_legal)
    doc.add_paragraph()

    doc.add_paragraph("Datos del Proyecto", style="EIA_Titulo")
    if datos_tabla:
        df_datos = pd.DataFrame(datos_tabla, columns=["Campo", "Valor"])
        crear_tabla_profesional(doc, df_datos)

    orden = [
        ("descripcion", "1. Descripción del Proyecto"),
        ("inventario", "2. Inventario Ambiental"),
        ("impactos", "3. Identificación y Evaluación de Impactos"),
        ("pva", "4. Programa de Vigilancia Ambiental (PVA)"),
    ]

    for clave, nombre in orden:
        txt = (capitulos or {}).get(clave)
        if txt and str(txt).strip():
            doc.add_paragraph(nombre, style="EIA_Titulo")
            add_markdown_basico(doc, txt)
            doc.add_paragraph()

    if tablas:
        doc.add_paragraph("Tablas", style="EIA_Titulo")
        for nombre, df in tablas.items():
            if df is not None and not df.empty:
                crear_tabla_profesional(doc, df, titulo=nombre)

    if figuras:
        figs = [(img, cap or "") for img, cap in figuras if img]

        figs_map = [(img, cap) for img, cap in figs if "IGN" in cap.upper() or "CATASTRO" in cap.upper() or "MITECO" in cap.upper()]
        figs_aemet = [(img, cap) for img, cap in figs if "AEMET" in cap.upper()]
        figs_other = [(img, cap) for img, cap in figs if (img, cap) not in figs_map and (img, cap) not in figs_aemet]

        fig_num = 1

        if figs_aemet:
            doc.add_paragraph("Anexo climatológico", style="EIA_Titulo")
            p = doc.add_paragraph("Gráficas climatológicas generadas a partir de AEMET OpenData.")
            try:
                p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            except Exception:
                pass
            for img, cap in figs_aemet:
                insertar_figura(doc, img, _normalizar_caption(cap, fig_num))
                fig_num += 1

        if figs_map:
            doc.add_paragraph("Anexo cartográfico", style="EIA_Titulo")
            p = doc.add_paragraph("Mapa de situación y cartografía oficial de apoyo (WMS).")
            try:
                p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            except Exception:
                pass
            for img, cap in figs_map:
                insertar_figura(doc, img, _normalizar_caption(cap, fig_num))
                fig_num += 1

        if figs_other:
            doc.add_paragraph("Figuras", style="EIA_Titulo")
            for img, cap in figs_other:
                insertar_figura(doc, img, _normalizar_caption(cap, fig_num))
                fig_num += 1

    # Índice de Anejos (marcadores para adjuntar)
    doc.add_paragraph("Índice de Anejos", style="EIA_Titulo")
    p = doc.add_paragraph("A continuación se detallan los anejos que deben adjuntarse al presente Estudio de Impacto Ambiental:")
    try:
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    except Exception:
        pass
    doc.add_paragraph()

    anejos = [
        "Anejo 1: Cartografía (planos de situación, emplazamiento y detalle) *",
        "Anejo 2: Informe de Patrimonio Cultural (arqueológico y etnográfico) *",
        "Anejo 3: Gestión de Residuos (plan de gestión y estimación) *",
        "Anejo 4: Estudio de la Fauna y Flora (inventario y medidas de protección)",
        "Anejo 5: Análisis Acústico (mapas de ruido y medidas correctoras)",
        "Anejo 6: Plan de Restauración y Fin de Obra",
        "Anejo 7: Documentación Administrativa (licencias, autorizaciones)",
    ]

    for anejo in anejos:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        run = p.add_run(f"• {anejo}")
        run.font.name = "Arial"
        run.font.size = Pt(11)

    doc.add_paragraph()
    p = doc.add_paragraph("Nota: Los anejos marcados con (*) son obligatorios según la normativa vigente.")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.runs[0]
    run.italic = True
    run.font.size = Pt(10)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    contenido = buffer.getvalue()

    if ruta_salida:
        Path(ruta_salida).parent.mkdir(parents=True, exist_ok=True)
        with open(ruta_salida, "wb") as f:
            f.write(contenido)

    return contenido
