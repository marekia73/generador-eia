from __future__ import annotations

from typing import Dict

import streamlit as st


RIESGOS_KEYS = [
    "Inundaciones",
    "Incendios Forestales",
    "Riesgo Sísmico",
]

NIVELES = ["Bajo", "Medio", "Alto"]


def _init_state(key: str) -> None:
    if "riesgos" not in st.session_state:
        st.session_state.riesgos = {}
    if key not in st.session_state.riesgos:
        st.session_state.riesgos[key] = {
            "nivel": "Bajo",
            "medidas": "",
        }


def generar_texto_riesgos(riesgos: Dict[str, Dict[str, str]]) -> str:
    def _linea(nombre: str) -> str:
        r = (riesgos or {}).get(nombre, {})
        nivel = (r.get("nivel") or "").strip() or "No indicado"
        medidas = (r.get("medidas") or "").strip() or "No se han especificado medidas adicionales."
        return f"- **{nombre}**: Nivel {nivel}. Medidas de prevención: {medidas}"

    texto = (
        "Se ha analizado la vulnerabilidad del proyecto frente a accidentes graves y catástrofes "
        "según el artículo 35 de la Ley 21/2013, de evaluación ambiental. "
        "En particular, se han considerado los riesgos más relevantes para el ámbito del proyecto "
        "(inundaciones, incendios forestales y riesgo sísmico) y se han definido medidas preventivas y de reducción "
        "de la vulnerabilidad.\n\n"
        "**Resumen de riesgos y medidas:**\n"
        f"{_linea('Inundaciones')}\n"
        f"{_linea('Incendios Forestales')}\n"
        f"{_linea('Riesgo Sísmico')}\n"
    )
    return texto


def render_riesgos_panel(state_key: str = "riesgos") -> str:
    st.subheader("Riesgos y catástrofes (Ley 21/2013, art. 35)")

    st.markdown(
        "Consulta el riesgo de inundación en el visor oficial del MITECO (SNCZI):\n"
        "https://sig.miteco.gob.es/snczi/"
    )

    for k in RIESGOS_KEYS:
        _init_state(k)

    col1, col2 = st.columns(2)
    with col1:
        for k in RIESGOS_KEYS:
            nivel = st.selectbox(
                f"{k} - Nivel",
                options=NIVELES,
                index=NIVELES.index(st.session_state.riesgos[k]["nivel"]) if st.session_state.riesgos[k]["nivel"] in NIVELES else 0,
                key=f"riesgo_{k}_nivel",
            )
            st.session_state.riesgos[k]["nivel"] = nivel

    with col2:
        for k in RIESGOS_KEYS:
            medidas = st.text_area(
                f"{k} - Medidas de Prevención",
                value=st.session_state.riesgos[k]["medidas"],
                height=90,
                key=f"riesgo_{k}_medidas",
                placeholder="Describe medidas concretas (p.ej., drenaje, planes de emergencia, fajas auxiliares, diseño sismo-resistente, etc.)",
            )
            st.session_state.riesgos[k]["medidas"] = (medidas or "").strip()

    texto = generar_texto_riesgos(st.session_state.riesgos)
    st.session_state.riesgos_texto = texto

    st.markdown("### Texto automático para el informe")
    st.markdown(texto)

    return texto
