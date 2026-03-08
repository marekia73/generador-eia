from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import pandas as pd
import streamlit as st


@dataclass(frozen=True)
class IndicadorControl:
    impacto: str
    indicador: str
    umbral: str
    metodo_medicion: str = ""
    periodicidad: str = ""


def indicadores_por_defecto() -> Dict[str, IndicadorControl]:
    return {
        "Ruido Maquinaria": IndicadorControl(
            impacto="Ruido Maquinaria",
            indicador="Nivel de presión sonora (dB(A))",
            umbral="65 dB(A) en horario diurno; 55 dB(A) en horario nocturno",
            metodo_medicion="Sonómetro integrador tipo I, según UNE-EN 61672-1",
            periodicidad="Continua (medidas en obra)",
        ),
        "Calidad del Aire (PM10)": IndicadorControl(
            impacto="Calidad del Aire (PM10)",
            indicador="Concentración de PM10 (µg/m³)",
            umbral="50 µg/m³ (media diaria) según RD 102/2011",
            metodo_medicion="Muestreador de alto volumen, gravimetría",
            periodicidad="Trimestral (informes de seguimiento)",
        ),
        "Vertidos Aguas Residuales": IndicadorControl(
            impacto="Vertidos Aguas Residuales",
            indicador="DBO5, DQO, sólidos en suspensión",
            umbral="DBO5 < 25 mg/L; DQO < 125 mg/L (límites generales)",
            metodo_medicion="Análisis en laboratorio acreditado (EN ISO)",
            periodicidad="Mensual (muestreo en obra)",
        ),
        "Ocupación del Suelo": IndicadorControl(
            impacto="Ocupación del Suelo",
            indicador="Superficie ocupada (ha)",
            umbral="No superar la superficie autorizada en la DIA",
            metodo_medicion="Topografía GPS/GNSS",
            periodicidad="Inicial y final de obra",
        ),
        "Paisaje": IndicadorControl(
            impacto="Paisaje",
            indicador="Visibilidad y calidad visual",
            umbral="Cumplir medidas de integración y restauración",
            metodo_medicion="Inspección visual y fotográfica",
            periodicidad="Trimestral (informes de seguimiento)",
        ),
        "Fauna": IndicadorControl(
            impacto="Fauna",
            indicador="Presencia de especies protegidas y alteración del hábitat",
            umbral="No detectar impactos significativos en especies protegidas",
            metodo_medicion="Observación directa, transectos, cámaras trampa",
            periodicidad="Estacional (informes de seguimiento)",
        ),
        "Flora": IndicadorControl(
            impacto="Flora",
            indicador="Superficie de vegetación afectada",
            umbral="No superar la superficie de vegetación autorizada",
            metodo_medicion="Cartografía de vegetación (SIG)",
            periodicidad="Inicial y final de obra",
        ),
        "Hidrología Superficial": IndicadorControl(
            impacto="Hidrología Superficial",
            indicador="Caudales y calidad del agua superficial",
            umbral="No alterar el régimen hidrológico natural",
            metodo_medicion="Aforos y análisis de calidad (EN ISO)",
            periodicidad="Trimestral (informes de seguimiento)",
        ),
    }


def plan_de_informes_defecto() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Informe": "Informe Preoperacional", "Plazo": "Antes del inicio de las obras", "Responsable": "Promotor"},
            {"Informe": "Informes Trimestrales de Obra", "Plazo": "Cada 3 meses durante la ejecución", "Responsable": "Promotor"},
            {"Informe": "Informe de Paralización (si procede)", "Plazo": "En caso de paralización de obras", "Responsable": "Promotor"},
            {"Informe": "Informe Final de Obra", "Plazo": "Antes de la recepción provisional de la obra", "Responsable": "Promotor"},
            {"Informe": "Informes de Seguimiento Postoperatorio", "Plazo": "Anual durante 3 años tras la finalización", "Responsable": "Promotor"},
        ]
    )


def redactar_capitulo_pva(
    indicadores: List[IndicadorControl],
    plan_informes: pd.DataFrame,
    impactos_severos: List[str],
) -> str:
    texto = (
        "4. PROGRAMA DE VIGILANCIA AMBIENTAL (PVA)\n\n"
        "El Programa de Vigilancia Ambiental (PVA) tiene por objeto verificar la eficacia de las medidas "
        "correctoras y preventivas propuestas, así como detectar posibles impactos no previstos durante "
        "la fase de ejecución y explotación del proyecto. El promotor es responsable directo de la "
        "ejecución del PVA, debiendo designar un técnico ambiental competente para la supervisión "
        "y coordinación de las actuaciones de seguimiento, de conformidad con lo establecido en la "
        "legislación de evaluación de impacto ambiental y en la Declaración de Impacto Ambiental (DIA).\n\n"
        "A continuación se detallan los indicadores de control asociados a los impactos severos identificados "
        "en la matriz de evaluación, junto con los umbrales de referencia y la periodicidad de su "
        "monitorización.\n\n"
    )

    if indicadores:
        texto += "4.1 Indicadores de control\n\n"
        for i, ind in enumerate(indicadores, start=1):
            texto += (
                f"{i}. **Impacto**: {ind.impacto}\n"
                f"   - **Indicador**: {ind.indicador}\n"
                f"   - **Umbral**: {ind.umbral}\n"
            )
            if ind.metodo_medicion:
                texto += f"   - **Método de medición**: {ind.metodo_medicion}\n"
            if ind.periodicidad:
                texto += f"   - **Periodicidad**: {ind.periodicidad}\n"
            texto += "\n"

    if not plan_informes.empty:
        texto += "4.2 Plan de informes\n\n"
        texto += "El promotor deberá presentar los siguientes informes al órgano ambiental competente:\n\n"
        for _, row in plan_informes.iterrows():
            texto += f"- **{row['Informe']}**: {row['Plazo']} (Responsable: {row['Responsable']}).\n"
        texto += "\n"

    texto += (
        "4.3 Responsabilidades y seguimiento\n\n"
        "El promotor deberá:\n"
        "- Implementar el PVA antes del inicio de las obras.\n"
        "- Disponer de un registro documental de todas las mediciones y actuaciones de seguimiento.\n"
        "- Comunicar inmediatamente al órgano ambiental cualquier incidencia o superación de umbrales.\n"
        "- Facilitar el acceso a las instalaciones y a la información de seguimiento a las autoridades competentes.\n\n"
        "El incumplimiento del PVA podrá dar lugar a las medidas cautelares y sancionadoras previstas en la "
        "legislación ambiental vigente.\n"
    )

    return texto


def render_pva_panel(state_key: str = "pva") -> Tuple[pd.DataFrame, str]:
    st.subheader("Programa de Vigilancia Ambiental (PVA)")

    if "matriz_impactos" not in st.session_state:
        st.warning("Completa primero la Matriz de Impactos para detectar impactos severos.")
        return pd.DataFrame(), ""

    df_matriz = st.session_state.matriz_impactos
    impactos_severos = df_matriz[df_matriz["Importancia"].abs() >= 50]["Factor"].tolist()

    st.markdown("### Impactos Severos Detectados")
    if impactos_severos:
        st.write(", ".join(impactos_severos))
    else:
        st.info("No se han detectado impactos severos (|I| ≥ 50).")

    st.markdown("### Indicadores de Control")
    indicadores_dict = indicadores_por_defecto()
    indicadores_seleccionados = []

    for impacto in impactos_severos:
        if impacto in indicadores_dict:
            ind = indicadores_dict[impacto]
            indicadores_seleccionados.append(ind)
            st.markdown(f"**{impacto}**")
            st.write(f"- Indicador: {ind.indicador}")
            st.write(f"- Umbral: {ind.umbral}")
            if ind.metodo_medicion:
                st.write(f"- Método: {ind.metodo_medicion}")
            if ind.periodicidad:
                st.write(f"- Periodicidad: {ind.periodicidad}")
        else:
            st.warning(f"No hay un indicador predefinido para: {impacto}")

    st.markdown("### Plan de Informes")
    plan_df = plan_de_informes_defecto()
    edited_plan = st.data_editor(
        plan_df,
        use_container_width=True,
        hide_index=True,
        num_rows="dynamic",
        key=f"{state_key}_plan_editor",
    )

    texto_pva = redactar_capitulo_pva(indicadores_seleccionados, edited_plan, impactos_severos)
    st.session_state.pva_texto = texto_pva
    st.session_state.pva_indicadores_df = edited_plan

    st.markdown("### Texto técnico del capítulo PVA")
    st.markdown(texto_pva)

    return edited_plan, texto_pva
