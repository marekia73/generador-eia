"""
Módulo para integrar servicios web oficiales españoles relevantes para EIA.
Incluye: GRAFCAN (Canarias), SNCZI (inundabilidad), IGME (geología), SIGPAC, etc.
"""

import requests
from typing import Optional, Dict, List, Tuple, Any
import streamlit as st


# === SERVICIOS WEB OFICIALES ===

SERVICIOS_DISPONIBLES = {
    "grafcan_canarias": {
        "nombre": "GRAFCAN (Canarias)",
        "url_base": "https://visor.grafcan.es/",
        "descripcion": "Referencias catastrales, coordenadas, mapas y cartografía para Canarias",
        "tipo": "visor_web",
        "wms_available": True,
    },
    "snczi_inundabilidad": {
        "nombre": "SNCZI - Sistema Nacional de Cartografía de Zonas Inundables",
        "url_base": "https://sig.miteco.gob.es/snczi/",
        "descripcion": "Mapas de riesgo de inundación (DPHZI)",
        "tipo": "visor_wms",
        "wms_url": "https://sig.miteco.gob.es/arcgis/services/SNCZI/MapServer/WMSServer",
    },
    "aemet_clima": {
        "nombre": "AEMET OpenData",
        "url_base": "https://opendata.aemet.es/",
        "descripcion": "Datos climáticos oficiales",
        "tipo": "api",
        "implementado": True,  # Ya implementado en clima_agent.py
    },
    "pnoa_ortofoto": {
        "nombre": "PNOA Ortofoto (IGN)",
        "url_base": "https://pnoa.ign.es/",
        "descripcion": "Ortofotografía aérea oficial",
        "tipo": "wms",
        "wms_url": "https://www.ign.es/wms-inspire/pnoa-ma",
        "implementado": True,  # Ya implementado en mapas.py
    },
    "red_natura_2000": {
        "nombre": "Red Natura 2000 (MITECO)",
        "url_base": "https://www.miteco.gob.es/es/biodiversidad/servicios/banco-datos-naturaleza/",
        "descripcion": "Espacios protegidos Red Natura 2000",
        "tipo": "wms",
        "wms_url": "https://wms.mapama.gob.es/sig/Biodiversidad/RedNatura",
        "implementado": True,  # Ya implementado en mapas.py
    },
    "catastro": {
        "nombre": "Catastro (Hacienda)",
        "url_base": "https://www.sedecatastro.gob.es/",
        "descripcion": "Cartografía catastral oficial",
        "tipo": "wms",
        "wms_url": "https://ovc.catastro.meh.es/cartografia/INSPIRE/spadgcwms.aspx",
        "implementado": True,  # Ya implementado en mapas.py
    },
    "igme_geologia": {
        "nombre": "IGME - Geología",
        "url_base": "https://info.igme.es/visor/",
        "descripcion": "Información geológica, litología, riesgos geológicos",
        "tipo": "visor_wms",
        "wms_url": "https://mapas.igme.es/arcgis/services/geologia/",
    },
    "sigpac_agrario": {
        "nombre": "SIGPAC - Usos del Suelo",
        "url_base": "https://sigpac.mapa.es/fega/visor/",
        "descripcion": "Sistema de Información Geográfica de Parcelas Agrícolas",
        "tipo": "visor_web",
    },
    "calidad_aire": {
        "nombre": "Calidad del Aire (MITECO)",
        "url_base": "https://www.miteco.gob.es/es/calidad-y-evaluacion-ambiental/temas/atmosfera-y-calidad-del-aire/",
        "descripcion": "Datos oficiales de calidad del aire",
        "tipo": "visor_web",
    },
    "mer_ruido": {
        "nombre": "MER - Mapas Estratégicos de Ruido",
        "url_base": "https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/calidad-y-evaluacion-ambiental/mer.html",
        "descripcion": "Mapas estratégicos de ruido",
        "tipo": "descarga",
    },
    "ide_andalucia": {
        "nombre": "IDEAndalucía",
        "url_base": "https://www.ideandalucia.es/visor/",
        "descripcion": "Infraestructura de Datos Espaciales de Andalucía",
        "tipo": "visor_web",
    },
    "rediam": {
        "nombre": "REDIAM - Red de Información Ambiental de Andalucía",
        "url_base": "https://portalrediam.cica.es/VisorRediam",
        "descripcion": "Mapas temáticos ambientales de Andalucía",
        "tipo": "visor_wms",
    },
    "sabia_eia": {
        "nombre": "SABIA - Sistema de Acceso a la Información Ambiental",
        "url_base": "https://sabia.miteco.gob.es/",
        "descripcion": "Consulta de expedientes EIA oficiales y georeferenciación",
        "tipo": "consulta_web",
    },
}


def obtener_servicios_por_comunidad(comunidad: str) -> List[str]:
    """
    Devuelve los servicios web más relevantes según la comunidad autónoma.
    
    Args:
        comunidad: Nombre de la comunidad autónoma (ej: "Canarias", "Andalucía")
        
    Returns:
        Lista de claves de servicios recomendados
    """
    servicios = []
    
    comunidad_lower = comunidad.lower()
    
    if "canarias" in comunidad_lower or "canaria" in comunidad_lower:
        servicios.extend(["grafcan_canarias", "aemet_clima", "snczi_inundabilidad"])
    
    if "andalucía" in comunidad_lower or "andalucia" in comunidad_lower:
        servicios.extend(["ide_andalucia", "rediam", "aemet_clima", "snczi_inundabilidad"])
    
    # Servicios comunes a todas las comunidades
    servicios.extend([
        "pnoa_ortofoto",
        "red_natura_2000",
        "catastro",
        "aemet_clima",
        "snczi_inundabilidad",
        "igme_geologia",
    ])
    
    # Eliminar duplicados manteniendo orden
    return list(dict.fromkeys(servicios))


def obtener_info_servicio(clave: str) -> Optional[Dict[str, Any]]:
    """Obtiene información de un servicio por su clave."""
    return SERVICIOS_DISPONIBLES.get(clave)


def listar_servicios_disponibles() -> Dict[str, Dict[str, Any]]:
    """Lista todos los servicios disponibles."""
    return SERVICIOS_DISPONIBLES


def detectar_comunidad_por_coordenadas(lat: float, lon: float) -> Optional[str]:
    """
    Detecta la comunidad autónoma aproximada por coordenadas.
    Básico: solo Canarias y Andalucía por ahora.
    """
    # Canarias: lat ~28-29, lon ~-13 a -18
    if 27.5 < lat < 29.5 and -18.5 < lon < -13.0:
        return "Canarias"
    
    # Andalucía: lat ~36-38, lon ~-7 a -2
    if 35.5 < lat < 38.5 and -7.5 < lon < -1.5:
        return "Andalucía"
    
    return None


def generar_enlaces_servicios(comunidad: Optional[str] = None, lat: Optional[float] = None, lon: Optional[float] = None) -> str:
    """
    Genera un texto con enlaces a servicios web relevantes para el proyecto.
    Útil para incluir en el informe EIA como "Fuentes de información".
    """
    if comunidad is None and lat is not None and lon is not None:
        comunidad = detectar_comunidad_por_coordenadas(lat, lon)
    
    servicios_claves = obtener_servicios_por_comunidad(comunidad) if comunidad else list(SERVICIOS_DISPONIBLES.keys())
    
    texto = "## Fuentes de Información y Servicios Web Oficiales\n\n"
    texto += "Para la elaboración de este Estudio de Impacto Ambiental se han consultado las siguientes fuentes oficiales:\n\n"
    
    for clave in servicios_claves:
        servicio = SERVICIOS_DISPONIBLES.get(clave)
        if servicio:
            texto += f"- **{servicio['nombre']}**: {servicio['url_base']}\n"
            texto += f"  - {servicio['descripcion']}\n"
    
    return texto
