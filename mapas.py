"""
Módulo para mapas interactivos con Folium.
Incluye capas WMS oficiales de España: PNOA (IGN), Red Natura 2000 (MITECO), Catastro.
"""

import re
import tempfile
import os
from typing import Optional, Tuple
import requests
import math
try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    Image = None

try:
    import folium
    from folium import plugins
    from folium.raster_layers import WmsTileLayer
except ImportError:
    folium = None

# Conversión UTM -> WGS84
try:
    from pyproj import Transformer
    PYPROJ_AVAILABLE = True
except ImportError:
    PYPROJ_AVAILABLE = False


# Capas WMS oficiales España
WMS_PNOA = {
    "url": "https://www.ign.es/wms-inspire/pnoa-ma",
    "layers": "OI.OrthoimageCoverage",
    "name": "PNOA Ortofoto (IGN)",
    "attribution": "© IGN España",
    "opacity": 1.0,
}

WMS_RED_NATURA = {
    "url": "https://wms.mapama.gob.es/sig/Biodiversidad/RedNatura",
    "layers": "PS.ProtectedSite",  # Capa Inspire compatible
    "name": "Red Natura 2000 (MITECO)",
    "attribution": "© MITECO",
    "opacity": 0.6,
}

WMS_CATASTRO = {
    "url": "https://ovc.catastro.meh.es/cartografia/INSPIRE/spadgcwms.aspx",
    "layers": "CP.CadastralParcel",
    "name": "Catastro",
    "attribution": "© Catastro España",
    "opacity": 0.7,
}

WMS_SNCZI_INUNDABILIDAD = {
    "url": "https://sig.mapama.gob.es/arcgis/services/25830/WMS_AguaZI/MapServer/WMSServer",
    "layers": "Z.I._con_probabilidad_media_u_ocasional",  # ZI T=100 años
    "name": "SNCZI - Inundabilidad (MITECO)",
    "attribution": "© MITECO - SNCZI",
    "opacity": 0.5,
}

WMS_IGME_GEOLOGIA = {
    "url": "https://mapas.igme.es/arcgis/services/geologia/",
    "layers": "GEODE",  # Geología Digital
    "name": "IGME - Geología",
    "attribution": "© IGME",
    "opacity": 0.6,
}

WMS_GRAFCAN_IDEC = {
    # Servicio de referencia Canarias (puede variar por disponibilidad)
    "url": "https://idecan2.grafcan.es/ServicioWMS/OrtoExpress",
    "layers": "ortoexpress",
    "name": "IDECanarias GRAFCAN - Orto",
    "attribution": "© GRAFCAN",
    "opacity": 0.7,
}

WMS_GRAFCAN_ESP_NAT = {
    "url": "https://idecan2.grafcan.es/ServicioWMS/EspNat",
    "layers": "EENN",
    "name": "GRAFCAN - Espacios Naturales Protegidos",
    "attribution": "© IDECanarias / GRAFCAN",
    "opacity": 0.65,
}

WMS_GRAFCAN_ZEC = {
    "url": "https://idecan2.grafcan.es/ServicioWMS/ZEC",
    "layers": "ZEC",
    "name": "GRAFCAN - ZEC",
    "attribution": "© IDECanarias / GRAFCAN",
    "opacity": 0.65,
}

WMS_GRAFCAN_ZEPA = {
    "url": "https://idecan2.grafcan.es/ServicioWMS/ZEPA",
    "layers": "ZEPA_terrestre_2022",
    "name": "GRAFCAN - ZEPA",
    "attribution": "© IDECanarias / GRAFCAN",
    "opacity": 0.65,
}

WMS_GRAFCAN_ESPECIES = {
    "url": "https://idecan2.grafcan.es/ServicioWMS/EspeciesProtegidas",
    "layers": "ESPECIES",
    "name": "GRAFCAN - Especies Protegidas",
    "attribution": "© IDECanarias / GRAFCAN",
    "opacity": 0.65,
}

WMS_GRAFCAN_RUIDO = {
    "url": "https://idecan2.grafcan.es/ServicioWMS/MapaRuido",
    "layers": "IC_LDEN",
    "name": "GRAFCAN - Ruido Estratégico (LDEN)",
    "attribution": "© IDECanarias / GRAFCAN",
    "opacity": 0.6,
}

WMS_MITECO_RUIDO = {
    "url": "https://sig.mapama.gob.es/arcgis/services/25830/WMS_CalidadAmbiental/MapServer/WMSServer",
    "layers": "Carreteras_Lden",
    "name": "Mapa de Ruido (MITECO Lden Carreteras)",
    "attribution": "© MITECO",
    "opacity": 0.6,
}

WMS_IGR_HIDROGRAFIA = {
    "url": "https://servicios.idee.es/wms-inspire/hidrografia",
    "layers": "HY.PhysicalWaters.Waterbodies",
    "name": "IGR - Hidrografía",
    "attribution": "© IGN",
    "opacity": 0.6,
}

# Centro por defecto (España)
DEFAULT_CENTER = (40.4, -3.7)
DEFAULT_ZOOM = 6


def inferir_zona_utm(coordenadas_utm: Optional[str], default: int = 30) -> int:
    """
    Intenta inferir la zona UTM (28-31) a partir de coordenadas/texto.
    Útil para evitar descentrados por selección de zona incorrecta.
    """
    if not coordenadas_utm:
        return default
    t = str(coordenadas_utm).lower()
    if any(k in t for k in ["canarias", "tenerife", "gran canaria", "fuerteventura", "lanzarote", "agüimes", "aguimes"]):
        return 28
    if re.search(r"\b28\b", t):
        return 28
    if re.search(r"\b29\b", t):
        return 29
    if re.search(r"\b31\b", t):
        return 31
    xy = _extraer_numeros_utm(t)
    if xy and 3050000 < xy[1] < 3200000:
        return 28
    latlon = _extraer_lat_lon_decimal(t)
    if latlon:
        _, lon = latlon
        if lon < -12:
            return 28
        if lon < -6:
            return 29
        if lon < 0:
            return 30
        return 31
    return default


def _extraer_numeros_utm(texto: str) -> Optional[Tuple[float, float]]:
    """
    Extrae coordenadas UTM (X, Y) de un texto.
    Acepta múltiples formatos:
    - "X: 339421.94, Y: 3103691.83"
    - "339421,94 3103691,83"
    - "339.421,94 3.103.691,83" (europeo: punto miles, coma decimal)
    - "UTM: 339421.94 / 3103691.83"
    - "Coordenadas: 339421.94, 3103691.83"
    """
    if not texto or not str(texto).strip():
        return None
    
    texto_orig = str(texto).strip()
    texto_up = texto_orig.upper()
    
    # Buscar patrones explícitos con X/Y o E/N
    patron_xy = re.search(r"(?:X|E)\s*[:=]\s*([\d.,]+).*?(?:Y|N)\s*[:=]\s*([\d.,]+)", texto_up)
    if patron_xy:
        x_str, y_str = patron_xy.groups()
        try:
            x = float(x_str.replace(".", "").replace(",", "."))
            y = float(y_str.replace(".", "").replace(",", "."))
            if 100000 < x < 900000 and 3000000 < y < 4800000:
                return (x, y)
        except ValueError:
            pass

    # Buscar pares numéricos adyacentes para evitar confundir otros números del texto.
    matches = re.finditer(r"(\d[\d.,]{4,})\D{1,20}(\d[\d.,]{5,})", texto_orig)
    for m in matches:
        a_raw, b_raw = m.group(1), m.group(2)
        try:
            a = float(a_raw.replace(".", "").replace(",", "."))
            b = float(b_raw.replace(".", "").replace(",", "."))
        except Exception:
            continue
        # Ordenar como (X, Y)
        x, y = (a, b) if a < b else (b, a)
        if 100000 < x < 900000 and 3000000 < y < 4800000:
            return (x, y)

    return None


def _extraer_lat_lon_decimal(texto: str) -> Optional[Tuple[float, float]]:
    """Extrae lat/lon en grados decimales si vienen en lugar de UTM."""
    if not texto or not str(texto).strip():
        return None

    # Normalizar variantes de signo menos y separadores.
    s = str(texto).strip()
    s = s.replace("−", "-").replace("–", "-").replace(";", ",")

    # 1) Intento explícito por etiquetas lat/lon (más fiable).
    m_exp = re.search(
        r"(?:lat(?:itud)?)[^\d-]*(-?\d{1,2}[.,]\d{2,18}).*?"
        r"(?:lon(?:gitud)?)[^\d-]*(-?\d{1,3}[.,]\d{2,18})",
        s,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if m_exp:
        try:
            lat = float(m_exp.group(1).replace(",", "."))
            lon = float(m_exp.group(2).replace(",", "."))
            if 27 <= lat <= 45 and -19 <= lon <= 5:
                return (lat, lon)
        except Exception:
            pass

    # 2) Intento genérico: dos decimales cercanos (admite alta precisión).
    # Ojo: no consumir el signo "-" de la longitud en el separador.
    cand = re.finditer(r"(-?\d{1,2}[.,]\d{2,18})[^0-9\-]{1,40}(-?\d{1,3}[.,]\d{2,18})", s)
    for m in cand:
        a = float(m.group(1).replace(",", "."))
        b = float(m.group(2).replace(",", "."))
        # España aprox: lat 27..45, lon -19..5
        if 27 <= a <= 45 and -19 <= b <= 5:
            return (a, b)
        if 27 <= b <= 45 and -19 <= a <= 5:
            return (b, a)
    return None


def geocodificar_ubicacion(ubicacion_texto: Optional[str]) -> Optional[Tuple[float, float]]:
    """
    Fallback por dirección textual (Nominatim OSM) cuando no hay coordenadas válidas.
    """
    if not ubicacion_texto or not str(ubicacion_texto).strip():
        return None
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": str(ubicacion_texto),
                "format": "jsonv2",
                "countrycodes": "es",
                "limit": 1,
            },
            headers={"User-Agent": "eia-app/1.0"},
            timeout=12,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        if not isinstance(data, list) or not data:
            return None
        lat = float(data[0].get("lat"))
        lon = float(data[0].get("lon"))
        if 27 <= lat <= 45 and -19 <= lon <= 5:
            return (lat, lon)
    except Exception:
        return None
    return None


def utm_a_wgs84(x: float, y: float, zona: int = 30, hemisferio: str = "N") -> Tuple[float, float]:
    """
    Convierte coordenadas UTM a WGS84 (lat, lon).
    zona: 28-31 para España (28 Canarias, 29-31 Península)
    hemisferio: "N" para norte
    """
    if not PYPROJ_AVAILABLE:
        # Fallback: asumir que ya están en grados (por si se pasan lon, lat por error)
        if 35 < x < 45 and -20 < y < 5:
            return (x, y)
        raise ImportError("Se requiere pyproj para conversión UTM. Instala con: pip install pyproj")
    proj_utm = f"+proj=utm +zone={zona} +{hemisferio} +ellps=WGS84 +datum=WGS84 +units=m +no_defs"
    transformer = Transformer.from_crs(proj_utm, "EPSG:4326")
    lat, lon = transformer.transform(x, y)
    return (lat, lon)


def parsear_centro(
    coordenadas_utm: Optional[str],
    zona_utm: int = 30,
    ubicacion_texto: Optional[str] = None,
) -> Tuple[float, float]:
    """
    Obtiene (lat, lon) para centrar el mapa a partir del texto de coordenadas UTM.
    Si no se pueden parsear, devuelve el centro por defecto de España.
    """
    if not coordenadas_utm:
        geo = geocodificar_ubicacion(ubicacion_texto)
        return geo if geo else DEFAULT_CENTER
    latlon = _extraer_lat_lon_decimal(coordenadas_utm)
    if latlon:
        return latlon
    xy = _extraer_numeros_utm(coordenadas_utm)
    if not xy:
        geo = geocodificar_ubicacion(ubicacion_texto)
        return geo if geo else DEFAULT_CENTER
    try:
        # Detectar zona: canarias suele usar 28N
        if re.search(r"\b28\b|canarias|tenerife|gran canaria|lanzarote|fuerteventura|la palma", coordenadas_utm.lower()):
            zona_utm = 28
        elif 3050000 < xy[1] < 3200000:
            zona_utm = 28
        return utm_a_wgs84(xy[0], xy[1], zona=zona_utm)
    except Exception:
        geo = geocodificar_ubicacion(ubicacion_texto)
        return geo if geo else DEFAULT_CENTER


def crear_mapa_interactivo(
    centro: Optional[Tuple[float, float]] = None,
    zoom: int = 15,
    coordenadas_utm: Optional[str] = None,
    zona_utm: int = 30,
    ubicacion_texto: Optional[str] = None,
    capas_activas: Optional[list] = None,
) -> "folium.Map":
    """
    Crea un mapa Folium con capas WMS: PNOA, Red Natura 2000 y Catastro.
    """
    if folium is None:
        raise ImportError("Se requiere folium. Instala con: pip install folium")

    if centro is None and coordenadas_utm:
        centro = parsear_centro(coordenadas_utm, zona_utm, ubicacion_texto=ubicacion_texto)
    if centro is None and ubicacion_texto:
        geo = geocodificar_ubicacion(ubicacion_texto)
        if geo:
            centro = geo
    if centro is None:
        centro = DEFAULT_CENTER

    m = folium.Map(
        location=centro,
        zoom_start=zoom,
        tiles=None,
        control_scale=True,
    )

    # Capa base: OpenStreetMap (si se desactivan las WMS)
    # Nota: "OpenStreetMap" (sin espacio) evita tratarlo como tile custom sin attribution.
    folium.TileLayer(
        "OpenStreetMap",
        name="OpenStreetMap",
        overlay=False,
        control=True,
    ).add_to(m)

    def _add_wms_safe(cfg: dict) -> None:
        """Añade capa WMS sin romper el mapa completo si falla."""
        try:
            WmsTileLayer(
                url=cfg["url"],
                layers=cfg["layers"],
                name=cfg["name"],
                attribution=cfg.get("attribution", ""),
                overlay=True,
                control=True,
                transparent=True,
                opacity=cfg.get("opacity", 0.7),
                format="image/png",
            ).add_to(m)
        except Exception:
            # Las capas opcionales pueden fallar por servicio externo; no detenemos el render.
            return

    capas_set = set(capas_activas or [])

    def _permitida(clave: str) -> bool:
        return not capas_set or clave in capas_set

    # 1. PNOA Ortofoto IGN
    if _permitida("pnoa"):
        _add_wms_safe(WMS_PNOA)

    # 2. Red Natura 2000 MITECO
    if _permitida("red_natura"):
        _add_wms_safe(WMS_RED_NATURA)

    # 3. Catastro
    if _permitida("catastro"):
        _add_wms_safe(WMS_CATASTRO)

    # 4. SNCZI - Inundabilidad (MITECO)
    if _permitida("snczi"):
        _add_wms_safe(WMS_SNCZI_INUNDABILIDAD)

    # 5. IGME - Geología (opcional, puede fallar según zona)
    if _permitida("igme_geologia"):
        _add_wms_safe(WMS_IGME_GEOLOGIA)

    # 6. IDECanarias / GRAFCAN (especialmente útil en Canarias)
    if _permitida("grafcan"):
        _add_wms_safe(WMS_GRAFCAN_IDEC)

    # 7. IGR - Hidrografía
    if _permitida("igr_hidrografia"):
        _add_wms_safe(WMS_IGR_HIDROGRAFIA)

    # Marcador en el centro del proyecto
    folium.Marker(
        location=centro,
        popup="Ubicación del proyecto",
        icon=folium.Icon(color="red", icon="info-sign"),
    ).add_to(m)

    folium.LayerControl(position="topright", collapsed=False).add_to(m)
    plugins.Fullscreen().add_to(m)

    return m


def guardar_mapa_como_imagen(mapa: "folium.Map", ruta_salida: str) -> bool:
    """
    Guarda el mapa como imagen PNG usando Selenium.
    Requiere: selenium, webdriver-manager (Chrome/Chromium).
    """
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
    except ImportError:
        return False

    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False) as f:
            mapa.save(f.name)
            html_path = f.name

        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--window-size=1200,800")

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.get(f"file://{os.path.abspath(html_path)}")
        driver.implicitly_wait(5)
        import time
        time.sleep(4)  # Esperar carga de capas WMS
        driver.save_screenshot(ruta_salida)
        driver.quit()
        os.unlink(html_path)
        return True
    except Exception:
        return False


def descargar_capa_wms_png(
    lat: float,
    lon: float,
    cfg: dict,
    width: int = 1400,
    height: int = 900,
    radio_km: float = 3.0,
) -> Optional[bytes]:
    """
    Descarga una imagen PNG de una capa WMS centrada en coordenadas.
    Se usa para anexos cartográficos realmente distintos por capa.
    """
    if lat is None or lon is None:
        return None
    if not cfg or "url" not in cfg or "layers" not in cfg:
        return None

    # Convertir radio aprox en grados para bbox local.
    dlat = radio_km / 111.0
    dlon = radio_km / max(1e-6, 111.0 * math.cos(math.radians(lat)))
    minx = lon - dlon
    maxx = lon + dlon
    miny = lat - dlat
    maxy = lat + dlat

    intentos = [
        # WMS 1.3.0 con CRS (ejes lat/lon en EPSG:4326 según servidor)
        {
            "VERSION": "1.3.0",
            "CRS": "EPSG:4326",
            "BBOX": f"{miny},{minx},{maxy},{maxx}",
        },
        # WMS 1.1.1 con SRS (ejes lon/lat)
        {
            "VERSION": "1.1.1",
            "SRS": "EPSG:4326",
            "BBOX": f"{minx},{miny},{maxx},{maxy}",
        },
    ]

    base = {
        "SERVICE": "WMS",
        "REQUEST": "GetMap",
        "LAYERS": cfg["layers"],
        "STYLES": "",
        "FORMAT": "image/png",
        "TRANSPARENT": "TRUE",
        "WIDTH": str(width),
        "HEIGHT": str(height),
    }

    for intento in intentos:
        params = dict(base)
        params.update(intento)
        try:
            r = requests.get(cfg["url"], params=params, timeout=20)
            if r.status_code == 200 and r.content and len(r.content) > 800:
                ct = (r.headers.get("content-type") or "").lower()
                if "image" in ct or r.content.startswith(b"\x89PNG"):
                    return r.content
        except Exception:
            continue
    return None


def combinar_png_base_tematica(base_png: Optional[bytes], overlay_png: Optional[bytes]) -> Optional[bytes]:
    """
    Combina una base (p.ej. ortofoto) con una capa temática transparente.
    """
    if not base_png and not overlay_png:
        return None
    if Image is None:
        return overlay_png or base_png
    try:
        from io import BytesIO
        if base_png:
            base = Image.open(BytesIO(base_png)).convert("RGBA")
        else:
            base = None
        if overlay_png:
            over = Image.open(BytesIO(overlay_png)).convert("RGBA")
        else:
            over = None

        if base is None:
            out = over
        elif over is None:
            out = base
        else:
            if over.size != base.size:
                over = over.resize(base.size)
            # Quitar blanco casi puro del overlay para que no tape la ortofoto.
            pix = over.getdata()
            clean = []
            for r, g, b, a in pix:
                if r > 248 and g > 248 and b > 248:
                    clean.append((r, g, b, 0))
                else:
                    clean.append((r, g, b, a))
            over.putdata(clean)
            out = Image.alpha_composite(base, over)

        bio = BytesIO()
        out.save(bio, format="PNG")
        return bio.getvalue()
    except Exception:
        return overlay_png or base_png


def decorar_png_cartografico(
    png_bytes: Optional[bytes],
    lat: float,
    lon: float,
    radio_km: float = 3.0,
    incluir_marcador: bool = True,
    titulo: str = "Mapa temático",
    fuente: str = "Fuentes oficiales",
    sistema_ref: str = "ETRS89/WGS84",
    anillos_m: Optional[list] = None,
    texto_leyenda: Optional[str] = None,
) -> Optional[bytes]:
    """
    Añade elementos cartográficos mínimos: marcador, flecha norte y escala.
    """
    if not png_bytes or Image is None:
        return png_bytes
    try:
        from io import BytesIO
        img = Image.open(BytesIO(png_bytes)).convert("RGBA")
        w, h = img.size
        draw = ImageDraw.Draw(img)

        def _font(size: int):
            for candidate in ["arial.ttf", "segoeui.ttf", "calibri.ttf"]:
                try:
                    return ImageFont.truetype(candidate, size=size)
                except Exception:
                    continue
            return ImageFont.load_default()

        f_title = _font(22)
        f_meta = _font(16)
        f_small = _font(14)

        # Franja superior para título/metadata.
        cab_h = 64
        draw.rectangle((0, 0, w, cab_h), fill=(245, 245, 245, 230), outline=(30, 30, 30, 255), width=1)
        draw.text((16, 12), str(titulo)[:90], fill=(10, 10, 10, 255), font=f_title)
        draw.text((w - 430, 14), f"Fuente: {str(fuente)[:48]}", fill=(20, 20, 20, 255), font=f_meta)

        # Mapeo coordenada->pixel con el mismo bbox de descarga.
        dlat = radio_km / 111.0
        dlon = radio_km / max(1e-6, 111.0 * math.cos(math.radians(lat)))
        minx = lon - dlon
        maxx = lon + dlon
        miny = lat - dlat
        maxy = lat + dlat
        px = int((lon - minx) / (maxx - minx) * (w - 1))
        py = int((maxy - lat) / (maxy - miny) * (h - 1))
        px = max(0, min(w - 1, px))
        py = max(cab_h + 1, min(h - 1, py))

        # Marco cartográfico.
        draw.rectangle((12, cab_h + 8, w - 12, h - 20), outline=(20, 20, 20, 255), width=2)

        if incluir_marcador:
            r1 = max(8, int(min(w, h) * 0.012))
            r2 = max(3, int(r1 * 0.4))
            draw.ellipse((px - r1, py - r1, px + r1, py + r1), fill=(220, 20, 20, 220), outline=(255, 255, 255, 255), width=2)
            draw.ellipse((px - r2, py - r2, px + r2, py + r2), fill=(255, 255, 255, 255))

        # Anillos de distancia (útiles para ruido/proximidad a receptores).
        if anillos_m:
            total_m = max(1.0, 2.0 * radio_km * 1000.0)
            px_por_m = w / total_m
            for dist_m in sorted([float(v) for v in anillos_m if float(v) > 0]):
                rpx = int(dist_m * px_por_m)
                if rpx < 3 or rpx > max(w, h):
                    continue
                draw.ellipse(
                    (px - rpx, py - rpx, px + rpx, py + rpx),
                    outline=(255, 165, 0, 220),
                    width=2,
                )
                draw.text((px + rpx + 6, py - 10), f"{int(dist_m)} m", fill=(120, 80, 0, 255), font=f_small)

        # Flecha norte (arriba derecha)
        nx = w - 70
        ny = cab_h + 30
        draw.polygon([(nx, ny - 18), (nx - 10, ny + 10), (nx + 10, ny + 10)], fill=(20, 20, 20, 220))
        draw.text((nx - 6, ny + 14), "N", fill=(20, 20, 20, 255), font=f_meta)

        # Escala gráfica (abajo izquierda)
        escala_candidata_m = [100, 200, 500, 1000, 2000]
        total_m = int(2 * radio_km * 1000)
        objetivo_m = int(total_m * 0.25)
        escala_m = min(escala_candidata_m, key=lambda v: abs(v - objetivo_m))
        px_por_m = w / max(1, total_m)
        barra_px = int(escala_m * px_por_m)
        x0, y0 = 40, h - 40
        x1 = x0 + max(60, barra_px)
        draw.rectangle((x0, y0 - 12, x1, y0), outline=(0, 0, 0, 255), fill=(255, 255, 255, 220), width=2)
        draw.rectangle((x0, y0 - 12, x0 + (x1 - x0) // 2, y0), outline=(0, 0, 0, 255), fill=(0, 0, 0, 255), width=1)
        draw.text((x0, y0 - 34), f"Escala {escala_m} m", fill=(0, 0, 0, 255), font=f_meta)

        # Etiquetas de coordenadas de borde (aprox) y sistema de referencia.
        draw.text((14, h - 20), f"Lon {minx:.5f} .. {maxx:.5f}", fill=(20, 20, 20, 255), font=f_small)
        draw.text((w - 300, h - 20), f"Lat {miny:.5f} .. {maxy:.5f}", fill=(20, 20, 20, 255), font=f_small)
        draw.text((14, cab_h + 10), f"Sistema: {sistema_ref}", fill=(20, 20, 20, 255), font=f_meta)
        if texto_leyenda:
            lx0, ly0 = 14, cab_h + 30
            draw.rectangle((lx0 - 4, ly0 - 2, w - 14, ly0 + 24), fill=(255, 255, 255, 185))
            draw.text((lx0, ly0), str(texto_leyenda)[:140], fill=(35, 35, 35, 255), font=f_meta)

        bio = BytesIO()
        img.save(bio, format="PNG")
        return bio.getvalue()
    except Exception:
        return png_bytes


def superponer_marcador_en_png(
    png_bytes: Optional[bytes],
    lat: float,
    lon: float,
    radio_km: float = 3.0,
) -> Optional[bytes]:
    """
    Superpone un punto rojo de localización sobre PNG WMS descargado.
    """
    return decorar_png_cartografico(
        png_bytes,
        lat,
        lon,
        radio_km=radio_km,
        incluir_marcador=True,
    )


def analizar_capa_tematica_png(
    png_bytes: Optional[bytes],
    lat: float,
    lon: float,
    radio_km: float = 3.0,
) -> dict:
    """
    Calcula métricas simples de evidencia espacial sobre la capa temática:
    - cobertura (%) de pixeles temáticos no blancos/transparentes
    - presencia en buffers 500m y 1000m alrededor del emplazamiento
    """
    resultado = {
        "coverage_pct": 0.0,
        "hit_500m": False,
        "hit_1000m": False,
        "ratio_500m": 0.0,
        "ratio_1000m": 0.0,
    }
    if not png_bytes or Image is None:
        return resultado
    try:
        from io import BytesIO
        img = Image.open(BytesIO(png_bytes)).convert("RGBA")
        w, h = img.size
        px = img.load()

        thematic_mask = [[False] * w for _ in range(h)]
        thematic_count = 0
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                is_thematic = a > 20 and not (r > 248 and g > 248 and b > 248)
                thematic_mask[y][x] = is_thematic
                if is_thematic:
                    thematic_count += 1

        total = max(1, w * h)
        coverage_pct = (thematic_count / total) * 100.0
        resultado["coverage_pct"] = round(coverage_pct, 4)

        # Centro del proyecto en pixel con el mismo bbox de render.
        dlat = radio_km / 111.0
        dlon = radio_km / max(1e-6, 111.0 * math.cos(math.radians(lat)))
        minx = lon - dlon
        maxx = lon + dlon
        miny = lat - dlat
        maxy = lat + dlat
        cx = int((lon - minx) / (maxx - minx) * (w - 1))
        cy = int((maxy - lat) / (maxy - miny) * (h - 1))
        cx = max(0, min(w - 1, cx))
        cy = max(0, min(h - 1, cy))

        px_per_m = w / max(1.0, 2.0 * radio_km * 1000.0)

        def _ratio_en_buffer(dist_m: float) -> float:
            rad = max(1, int(dist_m * px_per_m))
            x0, x1 = max(0, cx - rad), min(w - 1, cx + rad)
            y0, y1 = max(0, cy - rad), min(h - 1, cy + rad)
            rr = rad * rad
            num = 0
            den = 0
            for yy in range(y0, y1 + 1):
                dy = yy - cy
                for xx in range(x0, x1 + 1):
                    dx = xx - cx
                    if dx * dx + dy * dy <= rr:
                        den += 1
                        if thematic_mask[yy][xx]:
                            num += 1
            return (num / den) if den else 0.0

        r500 = _ratio_en_buffer(500.0)
        r1000 = _ratio_en_buffer(1000.0)
        resultado["ratio_500m"] = round(r500, 5)
        resultado["ratio_1000m"] = round(r1000, 5)
        resultado["hit_500m"] = r500 > 0.002
        resultado["hit_1000m"] = r1000 > 0.001
        return resultado
    except Exception:
        return resultado
