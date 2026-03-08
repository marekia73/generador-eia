"""
Módulo para cargar documentos de referencia (normativa, ejemplos) y usarlos como contexto en GPT.
"""

import os
from pathlib import Path
from typing import List, Optional, Dict
import streamlit as st

try:
    from analista import extraer_texto_documento
except ImportError:
    extraer_texto_documento = None


CARPETA_REFERENCIAS = Path("docs_referencia")
CARPETA_NORMATIVA = CARPETA_REFERENCIAS / "normativa"
CARPETA_EJEMPLOS = CARPETA_REFERENCIAS / "ejemplos"


def inicializar_carpetas_referencias():
    """Crea las carpetas de referencias si no existen."""
    CARPETA_REFERENCIAS.mkdir(exist_ok=True)
    CARPETA_NORMATIVA.mkdir(exist_ok=True)
    CARPETA_EJEMPLOS.mkdir(exist_ok=True)


def cargar_texto_normativa() -> Optional[str]:
    """
    Carga el texto de la normativa principal (Ley 21/2013).
    Busca PDFs en la carpeta de normativa y docs_referencia.
    """
    inicializar_carpetas_referencias()
    
    # Buscar PDFs de normativa
    archivos_normativa = []
    
    # Buscar en docs_referencia raíz
    for archivo in CARPETA_REFERENCIAS.glob("*.pdf"):
        nombre_lower = archivo.name.lower()
        if "normativa" in nombre_lower or "ley" in nombre_lower or "boe" in nombre_lower or "eia" in nombre_lower:
            archivos_normativa.append(archivo)
    
    # Buscar en carpeta normativa
    for archivo in CARPETA_NORMATIVA.glob("*.pdf"):
        archivos_normativa.append(archivo)
    
    if not archivos_normativa:
        return None
    
    # Cargar el primer archivo encontrado (asumimos que es la normativa principal)
    archivo_normativa = archivos_normativa[0]
    
    try:
        if extraer_texto_documento:
            with open(archivo_normativa, "rb") as f:
                texto = extraer_texto_documento(f)
            return texto
    except Exception as e:
        st.warning(f"No se pudo cargar la normativa: {e}")
        return None
    
    return None


def extraer_anexo_vi_normativa(texto_normativa: str) -> str:
    """
    Extrae el contenido del ANEXO VI (contenido del Estudio de Impacto Ambiental) de la normativa.
    """
    if not texto_normativa:
        return ""
    
    # Buscar ANEXO VI
    inicio = texto_normativa.find("ANEXO VI")
    if inicio == -1:
        inicio = texto_normativa.find("ANEXO 6")
    if inicio == -1:
        inicio = texto_normativa.find("contenido del estudio de impacto ambiental")
    
    if inicio == -1:
        return ""
    
    # Extraer hasta el siguiente anexo o hasta el final si es el último
    texto_restante = texto_normativa[inicio:]
    
    # Buscar siguiente anexo o final del documento
    fin = texto_restante.find("ANEXO VII")
    if fin == -1:
        fin = texto_restante.find("ANEXO 7")
    if fin == -1:
        fin = texto_restante.find("BOLETÍN OFICIAL DEL ESTADO", inicio + 1000)
    
    if fin > 0:
        texto_anexo = texto_restante[:fin]
    else:
        texto_anexo = texto_restante[:5000]  # Limitar a 5000 caracteres si no encontramos fin
    
    return texto_anexo


def extraer_articulo_35_normativa(texto_normativa: str) -> str:
    """
    Extrae el Artículo 35 (Estudio de impacto ambiental) de la normativa.
    """
    if not texto_normativa:
        return ""
    
    # Buscar Artículo 35
    inicio = texto_normativa.find("Artículo 35")
    if inicio == -1:
        inicio = texto_normativa.find("Artículo 35.")
    
    if inicio == -1:
        return ""
    
    # Extraer hasta el siguiente artículo
    texto_restante = texto_normativa[inicio:]
    fin = texto_restante.find("Artículo 36")
    if fin == -1:
        fin = texto_restante.find("Artículo 36.")
    
    if fin > 0:
        texto_articulo = texto_restante[:fin]
    else:
        texto_articulo = texto_restante[:2000]
    
    return texto_articulo


def obtener_contexto_normativa() -> Dict[str, str]:
    """
    Obtiene el contexto de normativa para usar en los prompts de GPT.
    
    Returns:
        Diccionario con:
        - "anexo_vi": Contenido del ANEXO VI (estructura del EIA)
        - "articulo_35": Artículo 35 (Estudio de impacto ambiental)
        - "normativa_completa": Texto completo de la normativa (limitado)
    """
    texto_normativa = cargar_texto_normativa()
    
    if not texto_normativa:
        return {
            "anexo_vi": "",
            "articulo_35": "",
            "normativa_completa": "",
        }
    
    anexo_vi = extraer_anexo_vi_normativa(texto_normativa)
    articulo_35 = extraer_articulo_35_normativa(texto_normativa)
    
    # Limitar texto completo a primeros 10000 caracteres para no exceder límites de tokens
    normativa_completa = texto_normativa[:10000] if len(texto_normativa) > 10000 else texto_normativa
    
    return {
        "anexo_vi": anexo_vi,
        "articulo_35": articulo_35,
        "normativa_completa": normativa_completa,
    }


def extraer_secciones_relevantes_ejemplo(texto: str) -> str:
    """
    Extrae secciones relevantes de un ejemplo de EIA (capítulos principales).
    Busca encabezados comunes y extrae esas secciones.
    """
    if not texto:
        return ""
    
    texto_lower = texto.lower()
    secciones_relevantes = []
    
    # Buscar capítulos comunes en EIA
    capitulos_buscar = [
        "descripción del proyecto",
        "descripcion del proyecto",
        "inventario ambiental",
        "identificación de impactos",
        "evaluación de impactos",
        "medidas preventivas",
        "medidas correctoras",
        "programa de vigilancia",
        "programa de seguimiento",
    ]
    
    # Buscar cada capítulo y extraer su contenido
    for capitulo in capitulos_buscar:
        inicio = texto_lower.find(capitulo)
        if inicio != -1:
            # Extraer desde el inicio hasta el siguiente capítulo o 2000 caracteres
            texto_restante = texto[inicio:]
            # Buscar siguiente capítulo
            siguiente_inicio = len(texto_restante)
            for otro_cap in capitulos_buscar:
                if otro_cap != capitulo:
                    pos = texto_restante.lower().find(otro_cap, 100)  # Buscar después de 100 caracteres
                    if pos != -1 and pos < siguiente_inicio:
                        siguiente_inicio = pos
            
            # Extraer sección (máximo 3000 caracteres por sección)
            seccion = texto_restante[:min(siguiente_inicio, 3000)]
            if len(seccion) > 200:  # Solo añadir si tiene contenido suficiente
                secciones_relevantes.append(f"--- {capitulo.upper()} ---\n{seccion}")
    
    # Si no encontramos capítulos específicos, tomar primeros 8000 caracteres
    if not secciones_relevantes:
        return texto[:8000]
    
    return "\n\n".join(secciones_relevantes[:3])  # Máximo 3 secciones


def cargar_ejemplos_eia() -> List[tuple]:
    """
    Carga textos de ejemplos de EIA de la carpeta de ejemplos.
    Extrae secciones relevantes de cada ejemplo (capítulos principales).
    Retorna lista de tuplas (texto, es_top) donde es_top=True para el Ejemplo 1 TOP.
    """
    inicializar_carpetas_referencias()
    
    ejemplos = []
    ejemplo_top = None
    
    # Primero buscar el Ejemplo 1 TOP (prioritario)
    for archivo in CARPETA_REFERENCIAS.glob("*.pdf"):
        nombre_lower = archivo.name.lower()
        # Buscar específicamente el Ejemplo 1 TOP
        if ("ejemplo 1" in nombre_lower or "ejemplo1" in nombre_lower) and "eia" in nombre_lower:
            try:
                if extraer_texto_documento:
                    with open(archivo, "rb") as f:
                        texto = extraer_texto_documento(f)
                        # Para el ejemplo TOP, extraer más contenido (hasta 5 secciones)
                        secciones = extraer_secciones_relevantes_ejemplo(texto, max_secciones=5)
                        if secciones:
                            ejemplo_top = (secciones, True, archivo.name)
            except Exception as e:
                print(f"Error cargando ejemplo TOP {archivo.name}: {e}")
                pass
    
    # Buscar otros ejemplos (excluyendo normativa y el ejemplo TOP ya cargado)
    for archivo in CARPETA_REFERENCIAS.glob("*.pdf"):
        nombre_lower = archivo.name.lower()
        # Excluir normativa y el ejemplo TOP ya procesado
        if "normativa" in nombre_lower or "ley" in nombre_lower or "boe" in nombre_lower:
            continue
        if ("ejemplo 1" in nombre_lower or "ejemplo1" in nombre_lower) and "eia" in nombre_lower:
            continue  # Ya procesado como TOP
        # Incluir otros ejemplos
        if "ejemplo" in nombre_lower or ("eia" in nombre_lower and "documento" in nombre_lower):
            try:
                if extraer_texto_documento:
                    with open(archivo, "rb") as f:
                        texto = extraer_texto_documento(f)
                        secciones = extraer_secciones_relevantes_ejemplo(texto)
                        if secciones:
                            ejemplos.append((secciones, False, archivo.name))
            except Exception as e:
                print(f"Error cargando ejemplo {archivo.name}: {e}")
                pass
    
    # Buscar en carpeta ejemplos
    for archivo in CARPETA_EJEMPLOS.glob("*.pdf"):
        try:
            if extraer_texto_documento:
                with open(archivo, "rb") as f:
                    texto = extraer_texto_documento(f)
                    secciones = extraer_secciones_relevantes_ejemplo(texto)
                    if secciones:
                        ejemplos.append((secciones, False, archivo.name))
        except Exception:
            pass
    
    # Priorizar el ejemplo TOP al principio de la lista
    resultado = []
    if ejemplo_top:
        resultado.append(ejemplo_top)
    resultado.extend(ejemplos)
    
    return resultado


def extraer_secciones_relevantes_ejemplo(texto: str, max_secciones: int = 3) -> str:
    """
    Extrae secciones relevantes de un ejemplo de EIA (capítulos principales).
    Busca encabezados comunes y extrae esas secciones.
    
    Args:
        texto: Texto completo del ejemplo
        max_secciones: Número máximo de secciones a extraer (más para ejemplos TOP)
    """
    if not texto:
        return ""
    
    texto_lower = texto.lower()
    secciones_relevantes = []
    
    # Buscar capítulos comunes en EIA (ordenados por importancia)
    capitulos_buscar = [
        "descripción del proyecto",
        "descripcion del proyecto",
        "inventario ambiental",
        "identificación de impactos",
        "evaluación de impactos",
        "medidas preventivas",
        "medidas correctoras",
        "programa de vigilancia",
        "programa de seguimiento",
        "medidas compensatorias",
        "análisis de alternativas",
        "marco legal",
    ]
    
    # Buscar cada capítulo y extraer su contenido
    for capitulo in capitulos_buscar:
        inicio = texto_lower.find(capitulo)
        if inicio != -1:
            # Extraer desde el inicio hasta el siguiente capítulo o límite de caracteres
            texto_restante = texto[inicio:]
            # Buscar siguiente capítulo
            siguiente_inicio = len(texto_restante)
            for otro_cap in capitulos_buscar:
                if otro_cap != capitulo:
                    pos = texto_restante.lower().find(otro_cap, 100)  # Buscar después de 100 caracteres
                    if pos != -1 and pos < siguiente_inicio:
                        siguiente_inicio = pos
            
            # Extraer sección (máximo 4000 caracteres por sección para ejemplos TOP, 3000 para otros)
            limite_caracteres = 4000 if max_secciones > 3 else 3000
            seccion = texto_restante[:min(siguiente_inicio, limite_caracteres)]
            if len(seccion) > 200:  # Solo añadir si tiene contenido suficiente
                secciones_relevantes.append(f"--- {capitulo.upper()} ---\n{seccion}")
    
    # Si no encontramos capítulos específicos, tomar primeros caracteres (más para TOP)
    if not secciones_relevantes:
        limite_inicial = 12000 if max_secciones > 3 else 8000
        return texto[:limite_inicial]
    
    return "\n\n".join(secciones_relevantes[:max_secciones])


def generar_contexto_para_prompt(max_length: int = 5000) -> str:
    """
    Genera un texto de contexto combinando normativa y ejemplos para incluir en prompts de GPT.
    
    Args:
        max_length: Longitud máxima del contexto (para evitar exceder límites de tokens)
    """
    contexto_normativa = obtener_contexto_normativa()
    ejemplos = cargar_ejemplos_eia()
    
    texto_contexto = ""
    longitud_actual = 0
    
    # Añadir ANEXO VI (estructura del EIA) - limitado
    if contexto_normativa["anexo_vi"] and longitud_actual < max_length:
        anexo_vi_limitado = contexto_normativa["anexo_vi"][:min(2000, max_length - longitud_actual)]
        texto_contexto += f"""
**NORMATIVA OFICIAL - ANEXO VI (Ley 21/2013):**
{anexo_vi_limitado}...

"""
        longitud_actual += len(texto_contexto)
    
    # Añadir Artículo 35 - limitado
    if contexto_normativa["articulo_35"] and longitud_actual < max_length:
        espacio_disponible = max_length - longitud_actual
        articulo_limitado = contexto_normativa["articulo_35"][:min(1500, espacio_disponible)]
        texto_contexto += f"""
**NORMATIVA OFICIAL - Artículo 35 (Ley 21/2013):**
{articulo_limitado}

"""
        longitud_actual = len(texto_contexto)
    
    # Añadir ejemplos (priorizando el Ejemplo 1 TOP) - limitado
    if ejemplos and longitud_actual < max_length:
        texto_contexto += "\n**EJEMPLOS DE EIA APROBADOS POR LA ADMINISTRACIÓN:**\n"
        texto_contexto += "Estos ejemplos han pasado la validación administrativa y deben servir como referencia de calidad y estructura.\n\n"
        longitud_actual = len(texto_contexto)
        
        # Separar ejemplo TOP de otros ejemplos
        ejemplo_top_encontrado = None
        otros_ejemplos = []
        
        for ejemplo_data in ejemplos:
            if isinstance(ejemplo_data, tuple):
                texto_ejemplo, es_top, nombre = ejemplo_data
                if es_top:
                    ejemplo_top_encontrado = (texto_ejemplo, nombre)
                else:
                    otros_ejemplos.append((texto_ejemplo, nombre))
            else:
                # Compatibilidad con formato antiguo
                otros_ejemplos.append((ejemplo_data, f"Ejemplo {len(otros_ejemplos) + 1}"))
        
        # Priorizar el ejemplo TOP
        if ejemplo_top_encontrado and longitud_actual < max_length:
            texto_ejemplo, nombre = ejemplo_top_encontrado
            espacio_disponible = max_length - longitud_actual
            # Para el ejemplo TOP, permitir más contenido pero limitado
            ejemplo_limitado = texto_ejemplo[:min(4000, espacio_disponible - 200)]
            texto_contexto += f"\n--- ⭐ EJEMPLO TOP APROBADO: {nombre} ⭐ (extracto) ---\n"
            texto_contexto += "Este es un ejemplo de máxima calidad que debe servir como referencia principal.\n\n"
            texto_contexto += f"{ejemplo_limitado}\n\n"
            longitud_actual = len(texto_contexto)
        
        # Añadir otros ejemplos solo si hay espacio
        if otros_ejemplos and longitud_actual < max_length:
            espacio_disponible = max_length - longitud_actual
            texto_ejemplo, nombre = otros_ejemplos[0]
            ejemplo_limitado = texto_ejemplo[:min(2000, espacio_disponible - 200)]
            texto_contexto += f"\n--- Ejemplo Aprobado: {nombre} (extracto) ---\n{ejemplo_limitado}\n"
    
    return texto_contexto
