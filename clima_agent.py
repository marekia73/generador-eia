import math
import io
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None


AEMET_BASE_URL = "https://opendata.aemet.es/opendata"


@dataclass
class AemetStation:
    idema: str
    nombre: str = ""
    provincia: str = ""
    altitud: Optional[float] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    raw: Optional[Dict[str, Any]] = None


def sidebar_aemet_api_key_input() -> str:
    if "aemet_api_key" not in st.session_state:
        st.session_state.aemet_api_key = ""
    api_key = st.sidebar.text_input(
        "AEMET OpenData API Key",
        value=st.session_state.aemet_api_key,
        type="password",
        help="Obtén tu API Key en https://opendata.aemet.es/centrodedescargas/altaUsuario",
    )
    st.session_state.aemet_api_key = (api_key or "").strip()
    return st.session_state.aemet_api_key


def _aemet_hateoas_get(api_key: str, path: str, timeout: int = 30) -> Any:
    if not api_key:
        raise ValueError("Falta API Key de AEMET")

    url = f"{AEMET_BASE_URL}{path}"
    r = requests.get(url, params={"api_key": api_key}, timeout=timeout)
    if r.status_code != 200:
        raise ValueError(f"Error AEMET ({r.status_code}): {r.text[:500]}")
    payload = r.json()

    datos_url = payload.get("datos")
    if not datos_url:
        raise ValueError("Respuesta AEMET sin campo 'datos'")

    r2 = requests.get(datos_url, timeout=timeout)
    if r2.status_code != 200:
        raise ValueError(f"Error AEMET datos ({r2.status_code}): {r2.text[:500]}")

    ct = (r2.headers.get("content-type") or "").lower()
    if "application/json" in ct or r2.text.strip().startswith("[") or r2.text.strip().startswith("{"):
        return r2.json()
    return r2.text


def _parse_aemet_coord(value: Any) -> Optional[float]:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None

    try:
        v = float(s)
        if -180.0 <= v <= 180.0:
            return v
    except Exception:
        pass

    s_up = s.upper()
    if len(s_up) < 5:
        return None

    hemi = s_up[-1]
    if hemi not in {"N", "S", "E", "W"}:
        return None

    digits = "".join(ch for ch in s_up[:-1] if ch.isdigit())
    if len(digits) < 4:
        return None

    if len(digits) >= 6:
        deg = int(digits[0:2])
        minutes = int(digits[2:4])
        seconds = int(digits[4:6])
    elif len(digits) == 5:
        deg = int(digits[0:2])
        minutes = int(digits[2:4])
        seconds = 0
    else:
        deg = int(digits[0:2])
        minutes = int(digits[2:4])
        seconds = 0

    dec = deg + minutes / 60.0 + seconds / 3600.0
    if hemi in {"S", "W"}:
        dec = -dec
    return dec


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.asin(math.sqrt(a))


def obtener_estacion_mas_cercana(api_key: str, lat: float, lon: float) -> AemetStation:
    estaciones = _aemet_hateoas_get(api_key, "/api/valores/climatologicos/inventarioestaciones/todasestaciones")
    if not isinstance(estaciones, list) or not estaciones:
        raise ValueError("Inventario de estaciones AEMET vacío o con formato inesperado")

    best: Optional[AemetStation] = None
    best_d: float = float("inf")

    for stn in estaciones:
        if not isinstance(stn, dict):
            continue
        idema = (stn.get("indicativo") or stn.get("idema") or "").strip()
        if not idema:
            continue

        stn_lat = _parse_aemet_coord(stn.get("latitud"))
        stn_lon = _parse_aemet_coord(stn.get("longitud"))
        if stn_lat is None or stn_lon is None:
            continue

        d = _haversine_km(lat, lon, stn_lat, stn_lon)
        if d < best_d:
            best_d = d
            best = AemetStation(
                idema=idema,
                nombre=str(stn.get("nombre") or stn.get("estacion") or ""),
                provincia=str(stn.get("provincia") or ""),
                altitud=float(stn.get("altitud")) if str(stn.get("altitud") or "").strip() else None,
                lat=stn_lat,
                lon=stn_lon,
                raw=stn,
            )

    if best is None:
        raise ValueError("No se pudo determinar una estación AEMET cercana (coordenadas no parseables en inventario)")

    return best


def _listar_estaciones_por_proximidad(api_key: str, lat: float, lon: float) -> List[Tuple[float, AemetStation]]:
    """Devuelve estaciones AEMET ordenadas por distancia al proyecto."""
    estaciones = _aemet_hateoas_get(api_key, "/api/valores/climatologicos/inventarioestaciones/todasestaciones")
    if not isinstance(estaciones, list) or not estaciones:
        raise ValueError("Inventario de estaciones AEMET vacío o con formato inesperado")

    candidatas: List[Tuple[float, AemetStation]] = []
    for stn in estaciones:
        if not isinstance(stn, dict):
            continue
        idema = (stn.get("indicativo") or stn.get("idema") or "").strip()
        if not idema:
            continue
        stn_lat = _parse_aemet_coord(stn.get("latitud"))
        stn_lon = _parse_aemet_coord(stn.get("longitud"))
        if stn_lat is None or stn_lon is None:
            continue

        d = _haversine_km(lat, lon, stn_lat, stn_lon)
        candidatas.append(
            (
                d,
                AemetStation(
                    idema=idema,
                    nombre=str(stn.get("nombre") or stn.get("estacion") or ""),
                    provincia=str(stn.get("provincia") or ""),
                    altitud=float(stn.get("altitud")) if str(stn.get("altitud") or "").strip() else None,
                    lat=stn_lat,
                    lon=stn_lon,
                    raw=stn,
                ),
            )
        )

    candidatas.sort(key=lambda x: x[0])
    return candidatas


def obtener_normales_1991_2020(api_key: str, idema: str) -> pd.DataFrame:
    data = _aemet_hateoas_get(api_key, f"/api/valores/climatologicos/normales/estacion/{idema}")
    if not isinstance(data, list) or not data:
        raise ValueError("Normales 1991-2020: respuesta vacía o con formato inesperado")

    df = pd.DataFrame(data)
    return df


def _to_float(x: Any) -> Optional[float]:
    if x is None:
        return None
    s = str(x).strip()
    if not s:
        return None
    s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return None


def _mes_a_num(m: Any) -> Optional[int]:
    if m is None:
        return None
    s = str(m).strip()
    if not s:
        return None
    try:
        v = int(float(s))
        if 1 <= v <= 12:
            return v
    except Exception:
        pass

    mapa = {
        "ene": 1,
        "enero": 1,
        "feb": 2,
        "febrero": 2,
        "mar": 3,
        "marzo": 3,
        "abr": 4,
        "abril": 4,
        "may": 5,
        "mayo": 5,
        "jun": 6,
        "junio": 6,
        "jul": 7,
        "julio": 7,
        "ago": 8,
        "agosto": 8,
        "sep": 9,
        "sept": 9,
        "septiembre": 9,
        "oct": 10,
        "octubre": 10,
        "nov": 11,
        "noviembre": 11,
        "dic": 12,
        "diciembre": 12,
    }
    key = s.lower()
    return mapa.get(key)


def _normalizar_df_normales(df: pd.DataFrame) -> pd.DataFrame:
    cols = {c.lower(): c for c in df.columns}

    col_mes = cols.get("mes")
    if not col_mes:
        for cand in ["mm", "meses", "month"]:
            if cand in cols:
                col_mes = cols[cand]
                break

    col_t = None
    for cand in [
        "tmed",
        "tm_mes",
        "tm_mes_md",
        "tm_mes_mn",
        "tm_mes_min",
        "tm_mes_max",
        "tmedia",
        "temp_media",
        "temperatura_media",
    ]:
        if cand in cols:
            col_t = cols[cand]
            break

    col_p = None
    for cand in [
        "prec",
        "precip",
        "precipitación",
        "precipitacion",
        "p_mes",
        "p_mes_md",
        "p_mes_mn",
        "p_mes_min",
        "p_mes_max",
    ]:
        if cand in cols:
            col_p = cols[cand]
            break

    if not col_mes or not col_t or not col_p:
        raise ValueError("Normales 1991-2020: no se detectan columnas de mes/temperatura/precipitación")

    out = pd.DataFrame({
        "mes": df[col_mes].apply(_mes_a_num),
        "tmed": df[col_t].apply(_to_float),
        "prec": df[col_p].apply(_to_float),
    })

    out = out.dropna(subset=["mes"]).copy()
    out["mes"] = out["mes"].astype(int)
    out = out[(out["mes"] >= 1) & (out["mes"] <= 12)].copy()
    out = out.sort_values("mes")
    return out


def _normales_son_utiles_para_climograma(df_normales: pd.DataFrame) -> bool:
    """
    Evalúa si las normales permiten un climograma útil.
    Evita estaciones sin datos reales o "planas".
    """
    try:
        df = _normalizar_df_normales(df_normales)
    except Exception:
        return False

    if df.empty:
        return False
    if df["mes"].nunique() < 10:
        return False
    if df["tmed"].notna().sum() < 8 or df["prec"].notna().sum() < 8:
        return False

    t_std = float(df["tmed"].dropna().std()) if df["tmed"].notna().any() else 0.0
    p_std = float(df["prec"].dropna().std()) if df["prec"].notna().any() else 0.0
    p_sum = float(df["prec"].fillna(0).sum())

    # Si temperatura y precipitación son prácticamente constantes, suele ser salida poco útil.
    if t_std < 0.15 and p_std < 1.0:
        return False
    if p_sum <= 0.0:
        return False
    return True


def obtener_estacion_mas_cercana_con_datos(
    api_key: str,
    lat: float,
    lon: float,
    max_intentos: int = 80,
) -> Tuple[AemetStation, pd.DataFrame, float, int]:
    """
    Selecciona la estación más cercana que tenga datos útiles de normales para climograma.

    Returns:
        (estacion, df_normales, distancia_km, orden_intento)
    """
    candidatas = _listar_estaciones_por_proximidad(api_key, lat, lon)
    if not candidatas:
        raise ValueError("No se encontraron estaciones candidatas con coordenadas válidas.")

    ultimo_error: Optional[str] = None
    for idx, (dist_km, estacion) in enumerate(candidatas[:max_intentos], start=1):
        try:
            df_normales = obtener_normales_1991_2020(api_key, estacion.idema)
            if _normales_son_utiles_para_climograma(df_normales):
                return estacion, df_normales, dist_km, idx
            ultimo_error = "normales insuficientes o planas"
        except Exception as e:
            ultimo_error = str(e)
            continue

    raise ValueError(
        "No se encontró una estación cercana con datos climáticos útiles para climograma "
        f"(intentadas {min(len(candidatas), max_intentos)} estaciones). "
        f"Último detalle: {ultimo_error or 'sin detalle'}"
    )


def crear_climograma(df_normales: pd.DataFrame) -> go.Figure:
    df = _normalizar_df_normales(df_normales)

    meses = [
        "Ene",
        "Feb",
        "Mar",
        "Abr",
        "May",
        "Jun",
        "Jul",
        "Ago",
        "Sep",
        "Oct",
        "Nov",
        "Dic",
    ]

    x = [meses[m - 1] for m in df["mes"].tolist()]

    fig = go.Figure()
    fig.add_bar(
        x=x,
        y=df["prec"],
        name="Precipitación (mm)",
        marker_color="#2d5a45",
        opacity=0.75,
        hovertemplate="%{x}<br>Precipitación: %{y:.1f} mm<extra></extra>",
    )

    fig.add_trace(
        go.Scatter(
            x=x,
            y=df["tmed"],
            name="Temperatura media (°C)",
            mode="lines+markers",
            line=dict(color="#d35400", width=3),
            marker=dict(size=7),
            yaxis="y2",
            hovertemplate="%{x}<br>Temperatura: %{y:.1f} °C<extra></extra>",
        )
    )

    fig.update_layout(
        title="Climograma — Valores climatológicos normales (AEMET)",
        barmode="overlay",
        xaxis=dict(title="Mes"),
        yaxis=dict(title="Precipitación (mm)", rangemode="tozero"),
        yaxis2=dict(title="Temperatura (°C)", overlaying="y", side="right"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=40, t=60, b=40),
        template="plotly_white",
    )

    return fig


def obtener_datos_viento_ultimo_anio(api_key: str, idema: str) -> Optional[pd.DataFrame]:
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=365)

    fi = start.strftime("%Y-%m-%dT%H:%M:%SUTC")
    ff = now.strftime("%Y-%m-%dT%H:%M:%SUTC")

    data = _aemet_hateoas_get(
        api_key,
        f"/api/valores/climatologicos/diarios/datos/fechaini/{fi}/fechafin/{ff}/estacion/{idema}",
        timeout=60,
    )

    if not isinstance(data, list) or not data:
        return None

    df = pd.DataFrame(data)
    cols = {c.lower(): c for c in df.columns}

    col_dir = None
    for cand in ["dir", "direccion", "dir_media", "dirviento"]:
        if cand in cols:
            col_dir = cols[cand]
            break

    col_vel = None
    for cand in ["velmedia", "vel", "velocidad", "vmedia", "vv"]:
        if cand in cols:
            col_vel = cols[cand]
            break

    if not col_dir or not col_vel:
        return None

    out = pd.DataFrame({
        "dir": df[col_dir].apply(_to_float),
        "vel": df[col_vel].apply(_to_float),
    })
    out = out.dropna(subset=["dir", "vel"]).copy()
    if out.empty:
        return None

    return out


def crear_rosa_vientos(df_viento: pd.DataFrame) -> go.Figure:
    dirs = df_viento["dir"].astype(float).tolist()
    vels = df_viento["vel"].astype(float).tolist()

    if dirs and max(dirs) <= 99.0:
        dirs = [d * 3.6 for d in dirs]

    labels = [
        "N",
        "NNE",
        "NE",
        "ENE",
        "E",
        "ESE",
        "SE",
        "SSE",
        "S",
        "SSW",
        "SW",
        "WSW",
        "W",
        "WNW",
        "NW",
        "NNW",
    ]
    n = len(labels)
    counts = [0] * n
    mean_speed = [0.0] * n

    for d, v in zip(dirs, vels):
        d = d % 360.0
        idx = int((d + 11.25) // 22.5) % n
        counts[idx] += 1
        mean_speed[idx] += v

    for i in range(n):
        if counts[i] > 0:
            mean_speed[i] /= counts[i]

    fig = go.Figure(
        data=[
            go.Barpolar(
                r=counts,
                theta=labels,
                marker=dict(color=mean_speed, colorscale="Viridis", showscale=True, colorbar=dict(title="Vel (m/s)")),
                hovertemplate="%{theta}<br>Frecuencia: %{r}<br>Vel. media: %{marker.color:.2f} m/s<extra></extra>",
                name="Viento",
            )
        ]
    )

    fig.update_layout(
        title="Rosa de los vientos (último año)",
        template="plotly_white",
        polar=dict(
            angularaxis=dict(direction="clockwise"),
            radialaxis=dict(showticklabels=True, ticksuffix=""),
        ),
        margin=dict(l=40, r=40, t=60, b=40),
    )

    return fig


def _crear_climograma_png_bytes(df_normales: pd.DataFrame) -> Optional[bytes]:
    if plt is None:
        return None
    try:
        df = _normalizar_df_normales(df_normales)
        if df.empty:
            return None
        meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        x = [meses[m - 1] for m in df["mes"].tolist()]

        fig, ax1 = plt.subplots(figsize=(10, 5), dpi=150)
        ax1.bar(x, df["prec"], color="#2d5a45", alpha=0.8, label="Precipitación (mm)")
        ax1.set_ylabel("Precipitación (mm)")
        ax1.set_xlabel("Mes")

        ax2 = ax1.twinx()
        ax2.plot(x, df["tmed"], color="#d35400", marker="o", linewidth=2, label="Temperatura media (°C)")
        ax2.set_ylabel("Temperatura (°C)")
        ax1.set_title("Climograma — Valores climatológicos normales (AEMET)")

        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        return None


def _crear_rosa_png_bytes(df_viento: pd.DataFrame) -> Optional[bytes]:
    if plt is None:
        return None
    try:
        if df_viento is None or df_viento.empty:
            return None
        dirs = df_viento["dir"].astype(float).tolist()
        if dirs and max(dirs) <= 99.0:
            dirs = [d * 3.6 for d in dirs]
        bins = [i * 22.5 for i in range(17)]
        counts = [0] * 16
        for d in dirs:
            d = d % 360.0
            idx = int((d + 11.25) // 22.5) % 16
            counts[idx] += 1
        angles = [math.radians(i * 22.5) for i in range(16)]

        fig = plt.figure(figsize=(6, 6), dpi=150)
        ax = fig.add_subplot(111, projection="polar")
        ax.bar(angles, counts, width=math.radians(22.5), alpha=0.75, color="#1f77b4")
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)
        ax.set_title("Rosa de los vientos (último año)")
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        return None


def indice_lang(df_normales: pd.DataFrame) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    df = _normalizar_df_normales(df_normales)
    if df.empty:
        return (None, None, None)

    p_anual = float(df["prec"].fillna(0).sum())
    t_media = float(df["tmed"].mean()) if df["tmed"].notna().any() else None
    if t_media is None or abs(t_media) < 1e-9:
        return (p_anual, t_media, None)
    return (p_anual, t_media, p_anual / t_media)


def interpretar_aridez_lang(df_normales: pd.DataFrame) -> str:
    p_anual, t_media, lang = indice_lang(df_normales)

    if p_anual is None or t_media is None or lang is None:
        return (
            "Con los datos disponibles de AEMET OpenData no se ha podido calcular el índice de Lang "
            "(precipitación anual / temperatura media anual) de forma fiable para esta estación. "
            "Fuente: AEMET OpenData — Valores climatológicos normales (AEMET)."
        )

    if lang < 20:
        cat = "árida"
    elif lang < 40:
        cat = "semiárida"
    elif lang < 60:
        cat = "subhúmeda"
    else:
        cat = "húmeda"

    return (
        f"A partir de los valores climatológicos normales de la estación seleccionada, la precipitación anual "
        f"estimada es ~{p_anual:.0f} mm y la temperatura media anual ~{t_media:.1f} °C, lo que da un índice de Lang "
        f"~{lang:.1f}. Según este indicador (P/T), el área se clasifica como **{cat}**. "
        "Fuente oficial: AEMET OpenData — Valores climatológicos normales (AEMET)."
    )


def render_climatologia_panel(api_key: str, lat: float, lon: float) -> dict:
    resultados = {
        "texto": "",
        "fig_climograma": None,
        "fig_rosa": None,
        "figuras_png": [],
    }
    st.subheader("Climatología profesional (AEMET)")

    if not api_key:
        st.info("Introduce tu API Key de AEMET en el sidebar para consultar climatología.")
        return resultados

    try:
        with st.spinner("Consultando AEMET OpenData..."):
            estacion, df_normales, dist_km, orden_intento = obtener_estacion_mas_cercana_con_datos(
                api_key,
                lat,
                lon,
                max_intentos=15,
            )
    except Exception as e:
        st.error(f"No se pudo localizar una estación AEMET válida para esas coordenadas: {e}")
        return resultados

    if orden_intento > 1:
        st.info(
            f"La estación más cercana no tenía datos útiles para climograma. "
            f"Se usa la alternativa #{orden_intento} con datos válidos."
        )

    st.markdown(
        f"**Estación más cercana**: {estacion.nombre or estacion.idema} ({estacion.provincia})  "
        f"\n**IDEMA**: `{estacion.idema}`  "
        f"\n**Coordenadas estación**: {estacion.lat:.5f}, {estacion.lon:.5f}  "
        f"\n**Distancia al proyecto**: ~{dist_km:.1f} km"
    )

    if df_normales is not None and not df_normales.empty:
        fig = crear_climograma(df_normales)
        st.plotly_chart(fig, width="stretch")
        resultados["fig_climograma"] = fig
        png_clima = _crear_climograma_png_bytes(df_normales)
        if png_clima:
            resultados["figuras_png"].append(png_clima)
    else:
        st.info("Climograma no disponible para esta estación con los datos actuales de AEMET.")

    df_viento = None
    try:
        with st.spinner("Comprobando datos de viento (último año)..."):
            df_viento = obtener_datos_viento_ultimo_anio(api_key, estacion.idema)
    except Exception:
        df_viento = None

    if df_viento is not None and not df_viento.empty:
        fig_w = crear_rosa_vientos(df_viento)
        st.plotly_chart(fig_w, width="stretch")
        resultados["fig_rosa"] = fig_w
        png_rosa = _crear_rosa_png_bytes(df_viento)
        if png_rosa:
            resultados["figuras_png"].append(png_rosa)
    else:
        st.info("Rosa de vientos no disponible para esta estación o periodo.")

    if df_normales is not None and not df_normales.empty:
        texto_aridez = interpretar_aridez_lang(df_normales)
        resultados["texto"] = texto_aridez
        st.markdown(texto_aridez)
    else:
        texto_fallback = (
            "No se ha podido calcular la aridez (índice de Lang) por falta de normales completas. "
            "Fuente prevista: AEMET OpenData."
        )
        resultados["texto"] = texto_fallback
        st.markdown(texto_fallback)

    return resultados
