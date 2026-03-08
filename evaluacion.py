from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

import pandas as pd
import streamlit as st


ATRIBUTOS_CONESA: List[str] = [
    "Signo",
    "Intensidad",
    "Extensión",
    "Momento",
    "Persistencia",
    "Reversibilidad",
    "Sinergia",
    "Acumulación",
    "Efecto",
    "Periodicidad",
    "Recuperabilidad",
    "Importancia",
]


VALORES_PERMITIDOS: Dict[str, List[int]] = {
    "Intensidad": [1, 2, 4, 8, 12],
    "Extensión": [1, 2, 4, 8],
    "Momento": [1, 2, 4],
    "Persistencia": [1, 2, 4],
    "Reversibilidad": [1, 2, 4],
    "Sinergia": [1, 2, 4],
    "Acumulación": [1, 2, 4],
    "Efecto": [1, 2, 4],
    "Periodicidad": [1, 2, 4],
    "Recuperabilidad": [1, 2, 4, 8],
}


FACTORES_DEFAULT: List[str] = ["Aire", "Suelo", "Agua", "Ruido"]


def calcular_importancia(
    signo: str,
    intensidad: int,
    extension: int,
    momento: int,
    persistencia: int,
    reversibilidad: int,
    sinergia: int,
    acumulacion: int,
    efecto: int,
    periodicidad: int,
    recuperabilidad: int,
) -> int:
    s = -1 if str(signo).strip() == "-" else 1
    valor = 3 * int(intensidad) + 2 * int(extension)
    valor += int(momento) + int(persistencia) + int(reversibilidad)
    valor += int(sinergia) + int(acumulacion) + int(efecto)
    valor += int(periodicidad) + int(recuperabilidad)
    return s * int(valor)


def calcular_importancia_fila(row: pd.Series) -> int:
    return calcular_importancia(
        signo=row.get("Signo", "+"),
        intensidad=int(row.get("Intensidad", 1)),
        extension=int(row.get("Extensión", 1)),
        momento=int(row.get("Momento", 1)),
        persistencia=int(row.get("Persistencia", 1)),
        reversibilidad=int(row.get("Reversibilidad", 1)),
        sinergia=int(row.get("Sinergia", 1)),
        acumulacion=int(row.get("Acumulación", 1)),
        efecto=int(row.get("Efecto", 1)),
        periodicidad=int(row.get("Periodicidad", 1)),
        recuperabilidad=int(row.get("Recuperabilidad", 1)),
    )


def construir_matriz_base(factores: Optional[Iterable[str]] = None) -> pd.DataFrame:
    factores_list = list(factores) if factores is not None else FACTORES_DEFAULT
    rows = []
    for f in factores_list:
        rows.append(
            {
                "Factor": f,
                "Signo": "-",
                "Intensidad": 1,
                "Extensión": 1,
                "Momento": 1,
                "Persistencia": 1,
                "Reversibilidad": 1,
                "Sinergia": 1,
                "Acumulación": 1,
                "Efecto": 1,
                "Periodicidad": 1,
                "Recuperabilidad": 1,
            }
        )

    df = pd.DataFrame(rows)
    df["Importancia"] = df.apply(calcular_importancia_fila, axis=1)
    return df


def _categoria_color_importancia(i: float) -> str:
    a = abs(float(i))
    if a < 25:
        return "background-color: #d4edda; color: #155724;"
    if 25 <= a < 50:
        return "background-color: #fff3cd; color: #856404;"
    if 50 <= a < 75:
        return "background-color: #ffe5b4; color: #7a3e00;"
    return "background-color: #f8d7da; color: #721c24;"


def estilizar_resultados(df: pd.DataFrame) -> "pd.io.formats.style.Styler":
    styler = df.style
    if "Importancia" in df.columns:
        styler = styler.applymap(_categoria_color_importancia, subset=["Importancia"])
    return styler


def render_matriz_impactos(key: str = "matriz_impactos") -> pd.DataFrame:
    st.subheader("Matriz de Impactos (Conesa Fernández-Vítora)")

    if key not in st.session_state:
        st.session_state[key] = construir_matriz_base()

    df = st.session_state[key].copy()
    df["Importancia"] = df.apply(calcular_importancia_fila, axis=1)

    columnas_editor = {
        "Factor": st.column_config.TextColumn("Factor", disabled=True, width="medium"),
        "Signo": st.column_config.SelectboxColumn("Signo", options=["+", "-"], required=True, width="small"),
        "Intensidad": st.column_config.SelectboxColumn("Intensidad", options=VALORES_PERMITIDOS["Intensidad"], required=True),
        "Extensión": st.column_config.SelectboxColumn("Extensión", options=VALORES_PERMITIDOS["Extensión"], required=True),
        "Momento": st.column_config.SelectboxColumn("Momento", options=VALORES_PERMITIDOS["Momento"], required=True),
        "Persistencia": st.column_config.SelectboxColumn("Persistencia", options=VALORES_PERMITIDOS["Persistencia"], required=True),
        "Reversibilidad": st.column_config.SelectboxColumn("Reversibilidad", options=VALORES_PERMITIDOS["Reversibilidad"], required=True),
        "Sinergia": st.column_config.SelectboxColumn("Sinergia", options=VALORES_PERMITIDOS["Sinergia"], required=True),
        "Acumulación": st.column_config.SelectboxColumn("Acumulación", options=VALORES_PERMITIDOS["Acumulación"], required=True),
        "Efecto": st.column_config.SelectboxColumn("Efecto", options=VALORES_PERMITIDOS["Efecto"], required=True),
        "Periodicidad": st.column_config.SelectboxColumn("Periodicidad", options=VALORES_PERMITIDOS["Periodicidad"], required=True),
        "Recuperabilidad": st.column_config.SelectboxColumn("Recuperabilidad", options=VALORES_PERMITIDOS["Recuperabilidad"], required=True),
        "Importancia": st.column_config.NumberColumn("Importancia", disabled=True, help="I = ± [3I + 2EX + MO + PE + RV + SI + AC + EF + PR + MC]"),
    }

    edited = st.data_editor(
        df,
        use_container_width=True,
        hide_index=True,
        disabled=["Importancia", "Factor"],
        column_config=columnas_editor,
        key=f"{key}_editor",
    )

    edited = pd.DataFrame(edited)
    edited["Importancia"] = edited.apply(calcular_importancia_fila, axis=1)
    st.session_state[key] = edited

    st.markdown("### Clasificación por importancia")
    st.dataframe(estilizar_resultados(edited), use_container_width=True, hide_index=True)

    return edited
