"""
Módulo de análisis de documentos PDF y Word para Estudios de Impacto Ambiental (EIA).
Extrae datos clave de memorias técnicas usando pdfplumber y python-docx.
"""

import re
import io
from typing import Optional
from dataclasses import dataclass, field

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

try:
    from docx import Document
except ImportError:
    Document = None


@dataclass
class DatosEIA:
    """Estructura para los datos extraídos del EIA."""

    # Datos básicos del proyecto
    nombre_promotor: str = ""
    ubicacion_proyecto: str = ""
    coordenadas_utm: str = ""
    referencia_catastral: str = ""
    clasificacion_ler: str = ""
    consumos_agua_luz: str = ""

    # Datos ampliados para trazabilidad técnica
    maquinaria_equipos: str = ""
    proceso_explotacion: str = ""

    # Estado de la infraestructura (para lógica de fases)
    # Valores esperados: "obra_nueva", "nave_existente", "indeterminado"
    estado_infraestructura: str = ""
    evidencias_estado_infraestructura: str = ""

    def to_dict(self) -> dict:
        return {
            "Nombre del Promotor": self.nombre_promotor or "No encontrado",
            "Ubicación del Proyecto": self.ubicacion_proyecto or "No encontrado",
            "Coordenadas UTM": self.coordenadas_utm or "No encontrado",
            "Referencia Catastral": self.referencia_catastral or "No encontrado",
            "Clasificación LER de residuos": self.clasificacion_ler or "No encontrado",
            "Consumos de agua/luz": self.consumos_agua_luz or "No encontrado",
            "Maquinaria y equipos": self.maquinaria_equipos or "No encontrado",
            "Proceso de explotación": self.proceso_explotacion or "No encontrado",
            "Estado de la infraestructura": self.estado_infraestructura or "No encontrado",
            "Evidencias estado infraestructura": self.evidencias_estado_infraestructura or "No encontrado",
        }


def extraer_texto_pdf(archivo) -> str:
    """
    Extrae todo el texto de un archivo PDF.
    
    Args:
        archivo: Objeto file-like (BytesIO o UploadedFile de Streamlit)
        
    Returns:
        Texto concatenado de todas las páginas
    """
    if pdfplumber is None:
        raise ImportError("Se requiere la librería pdfplumber. Instala con: pip install pdfplumber")
    
    texto_completo = []
    try:
        with pdfplumber.open(archivo) as pdf:
            for pagina in pdf.pages:
                texto = pagina.extract_text()
                if texto:
                    texto_completo.append(texto)
    except Exception as e:
        raise ValueError(f"Error al leer el PDF: {e}") from e
    
    return "\n".join(texto_completo) if texto_completo else ""


def extraer_texto_word(archivo) -> str:
    """
    Extrae todo el texto de un archivo Word (.docx o .doc).
    
    Args:
        archivo: Objeto file-like (BytesIO o UploadedFile de Streamlit)
        
    Returns:
        Texto concatenado de todos los párrafos y tablas
    """
    if Document is None:
        raise ImportError("Se requiere la librería python-docx. Instala con: pip install python-docx")
    
    texto_completo = []
    try:
        # Leer el contenido del archivo en memoria
        contenido = archivo.read()
        archivo.seek(0)  # Resetear para posibles usos posteriores
        
        # Abrir el documento Word desde bytes
        doc = Document(io.BytesIO(contenido))
        
        # Extraer texto de párrafos
        for parrafo in doc.paragraphs:
            texto = parrafo.text.strip()
            if texto:
                texto_completo.append(texto)
        
        # Extraer texto de tablas
        for tabla in doc.tables:
            for fila in tabla.rows:
                celdas_texto = []
                for celda in fila.cells:
                    texto_celda = celda.text.strip()
                    if texto_celda:
                        celdas_texto.append(texto_celda)
                if celdas_texto:
                    texto_completo.append(" | ".join(celdas_texto))
        
    except Exception as e:
        raise ValueError(f"Error al leer el documento Word: {e}") from e
    
    return "\n".join(texto_completo) if texto_completo else ""


def extraer_texto_documento(archivo) -> str:
    """
    Función genérica que extrae texto de un documento PDF o Word.
    Detecta automáticamente el tipo de archivo por su extensión o contenido.
    
    Args:
        archivo: Objeto file-like (BytesIO o UploadedFile de Streamlit) con atributo 'name'
        
    Returns:
        Texto extraído del documento
    """
    # Detectar tipo por nombre de archivo
    nombre = getattr(archivo, 'name', '').lower()
    
    if nombre.endswith('.pdf'):
        return extraer_texto_pdf(archivo)
    elif nombre.endswith(('.docx', '.doc')):
        return extraer_texto_word(archivo)
    else:
        # Intentar detectar por contenido (magic bytes)
        posicion_actual = archivo.tell()
        archivo.seek(0)
        primeros_bytes = archivo.read(4)
        archivo.seek(posicion_actual)
        
        # PDF: %PDF
        if primeros_bytes.startswith(b'%PDF'):
            return extraer_texto_pdf(archivo)
        # DOCX: PK\x03\x04 (ZIP format)
        elif primeros_bytes.startswith(b'PK\x03\x04'):
            return extraer_texto_word(archivo)
        else:
            # Por defecto, intentar como PDF
            try:
                return extraer_texto_pdf(archivo)
            except Exception:
                # Si falla, intentar como Word
                return extraer_texto_word(archivo)


def buscar_datos_eia(texto: str) -> DatosEIA:
    """
    Busca datos específicos del EIA en el texto extraído del PDF.
    
    Args:
        texto: Texto completo extraído del PDF
        
    Returns:
        DatosEIA con los campos encontrados (vacío si no se encuentra)
    """
    datos = DatosEIA()
    texto_limpiado = texto.replace("\r\n", "\n").replace("\r", "\n")
    lineas = texto_limpiado.split("\n")
    
    # Nombre del Promotor
    patrones_promotor = [
        r"(?:Promotor|Peticionario|Titular|Solicitante)[\s:]+([^\n]{5,120})",
        r"(?:el\s+)?(?:promotor|titular|solicitante)\s+(?:del\s+proyecto\s+es\s+)?([^\n.]{5,100})",
    ]
    for patron in patrones_promotor:
        match = re.search(patron, texto_limpiado, re.IGNORECASE | re.DOTALL)
        if match:
            valor = match.group(1).strip()
            valor = re.sub(r"\s+", " ", valor).strip()
            if len(valor) > 3 and len(valor) < 200:
                datos.nombre_promotor = valor[:150]
                break

    # Ubicación del Proyecto
    patrones_ubicacion = [
        r"(?:Emplazamiento|Ubicación|Localización|Situación)[\s:]+([^\n]{10,200})",
        r"(?:P\.?\s*I\.?\s*de\s+[^,\n]+(?:,\s*T\.?\s*M\.?\s*[^,\n]+)?[^\n]{0,100})",
        r"(?:Polígono\s+Industrial\s+[^,\n]+(?:,\s*\d+)?[^\n]{0,150})",
        r"(?:sita\s+en\s+)([^\n.]{10,150})",
        r"(?:emplazamiento[\s:]+)([^\n]{10,150})",
    ]
    for patron in patrones_ubicacion:
        match = re.search(patron, texto_limpiado, re.IGNORECASE)
        if match:
            valor = match.group(1).strip() if match.lastindex else match.group(0)
            valor = re.sub(r"\s+", " ", valor).strip()
            if len(valor) > 10 and len(valor) < 300:
                datos.ubicacion_proyecto = valor[:250]
                break

    # Coordenadas UTM
    patrones_utm = [
        r"(?:UTM|coordenadas)[\s:]*(?:X\s*[=:]?\s*)?(\d{5,8}[.,]?\d*)\s*(?:Y\s*[=:]?\s*|[,;\s]+)\s*(\d{5,8}[.,]?\d*)",
        r"(?:Easting|Este|X)[\s:]*(\d{5,8}[.,]?\d*)[\s,]*(?:Northing|Norte|Y)[\s:]*(\d{5,8}[.,]?\d*)",
        r"(\d{6}[.,]\d{2})\s*,\s*(\d{7}[.,]\d{2})",
        r"UTM\s+(\d{2}[A-Z])\s*[:\s]*(\d{5,8}[.,]?\d*)\s*,\s*(\d{5,8}[.,]?\d*)",
    ]
    for patron in patrones_utm:
        match = re.search(patron, texto_limpiado, re.IGNORECASE)
        if match:
            grupos = match.groups()
            datos.coordenadas_utm = ", ".join(g.strip() for g in grupos if g)
            break
    if not datos.coordenadas_utm:
        match = re.search(
            r"(\d{5,8}[.,]\d{2})\s*[ m]*(?:E|X|Este)\s*[,\s]+\s*(\d{5,8}[.,]\d{2})\s*[ m]*(?:N|Y|Norte)",
            texto_limpiado, re.IGNORECASE
        )
        if match:
            datos.coordenadas_utm = f"X: {match.group(1)}, Y: {match.group(2)}"

    # Referencia Catastral
    patrones_catastral = [
        r"(?:Referencia\s+)?[Cc]atastral[\s:]+([A-Za-z0-9\-\s/]+)",
        r"(\d{5}[A-Z]?\d{5}[A-Z]?\d{4}[A-Z]{2})",
        r"([A-Z]{1,4}\d{1,3}[-\s]?\d{2}[-\s]?[A-Z]?\d{2}[a-z]?)",
        r"(?:Polígono\s+(\d+)[,\s]+(?:Parcela\s+)?(\d+[A-Z]?))",
        r"(\d{5}[A-Z]\d{4}[A-Z]{2}\d{2}[A-Z]\d{4})",
    ]
    for patron in patrones_catastral:
        match = re.search(patron, texto_limpiado)
        if match:
            valor = match.group(1).strip() if match.lastindex else match.group(0)
            if len(valor) >= 5 and len(valor) < 80:
                datos.referencia_catastral = valor[:80]
                break

    # Clasificación LER de residuos
    patrones_ler = [
        r"(?:código\s+)?LER[\s:]*(?:(\d{2}\s?\d{2}\s?\d{2}(?:\s*[-–]\s*\d{2})?))",
        r"(\d{2}\s?\d{2}\s?\d{2}(?:\s*[-–]\s*\d{2})?)\s*(?:LER|código)",
        r"(?:clasificación\s+LER|LER\s+de\s+residuos)[\s:]*([^\n]{5,80})",
        r"(\d{2}[.\s]?\d{2}[.\s]?\d{2}(?:[.\s]?\d{2})?)",
    ]
    encontrados_ler = []
    for patron in patrones_ler[:3]:
        for match in re.finditer(patron, texto_limpiado, re.IGNORECASE):
            valor = match.group(1).strip() if match.lastindex else match.group(0)
            valor_limpio = re.sub(r"\s+", " ", valor)
            if re.match(r"^\d{2}\s?\d{2}\s?\d{2}", valor_limpio) and valor_limpio not in encontrados_ler:
                encontrados_ler.append(valor_limpio[:50])
    if encontrados_ler:
        datos.clasificacion_ler = "; ".join(encontrados_ler[:5])

    # Consumos de agua/luz
    patrones_consumos = [
        r"(?:consumo\s+(?:de\s+)?(?:agua|eléctrico|energía)[\s:]*)([^\n.]{5,100})",
        r"(?:agua[\s:]*)([\d.,]+\s*(?:m³|m3|litros?|L|m³/año)[^\n]{0,50})",
        r"([\d.,]+\s*kWh[^\n]{0,80})",
        r"([\d.,]+\s*(?:m³|m3)\s*(?:de\s+)?agua[^\n]{0,50})",
        r"(?:potencia\s+instalada[\s:]*)([\d.,]+\s*kW[^\n]{0,50})",
        r"(?:suministro\s+eléctrico[\s:]*)([^\n.]{10,80})",
    ]
    consumos_encontrados = []
    for patron in patrones_consumos:
        for match in re.finditer(patron, texto_limpiado, re.IGNORECASE):
            valor = match.group(1).strip() if match.lastindex else match.group(0)
            valor = re.sub(r"\s+", " ", valor).strip()
            if len(valor) > 3 and valor not in consumos_encontrados:
                consumos_encontrados.append(valor[:120])
    if consumos_encontrados:
        datos.consumos_agua_luz = "; ".join(consumos_encontrados[:5])
    
    # Búsqueda adicional de líneas con kWh o m³
    if not datos.consumos_agua_luz:
        for linea in lineas:
            if re.search(r"\d+\s*(?:kWh|kW|m³|m3|litros?)", linea, re.IGNORECASE):
                consumos_encontrados.append(linea.strip()[:100])
        if consumos_encontrados:
            datos.consumos_agua_luz = "; ".join(consumos_encontrados[:3])

    return datos


def analizar_pdf(archivo=None, texto: str = None, es_texto_directo: bool = False) -> DatosEIA:
    """
    Función principal: extrae texto del PDF y busca los datos del EIA.
    
    Args:
        archivo: Archivo PDF (file-like o path). También puede ser un string con texto directo.
        texto: Texto directo a analizar (usado cuando es_texto_directo=True).
        es_texto_directo: Si True, usa 'texto' directamente. Si False y 'archivo' es string, lo trata como texto.
        
    Returns:
        DatosEIA con los datos extraídos
    """
    if es_texto_directo:
        if texto is None:
            raise ValueError("Si es_texto_directo=True, debe proporcionarse 'texto'")
        texto_final = texto
    elif isinstance(archivo, str) and len(archivo) > 1000:
        # Si archivo es un string largo, probablemente es texto directo
        texto_final = archivo
    elif archivo is not None:
        texto_final = extraer_texto_pdf(archivo)
    else:
        raise ValueError("Debe proporcionarse 'archivo' o 'texto' con es_texto_directo=True")
    
    return buscar_datos_eia(texto_final)
