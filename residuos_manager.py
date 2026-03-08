from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st


@dataclass(frozen=True)
class LerItem:
    codigo: str
    residuo: str
    peligroso: bool


def _norm(s: str) -> str:
    return " ".join((s or "").lower().strip().split())


def catalogo_ler_comun() -> Dict[str, LerItem]:
    items = [
        LerItem("17 01 01", "Hormigón", False),
        LerItem("17 01 02", "Ladrillos", False),
        LerItem("17 01 03", "Tejas y materiales cerámicos", False),
        LerItem("17 01 07", "Mezclas de hormigón, ladrillos, tejas y materiales cerámicos (distintas de 17 01 06*)", False),
        LerItem("17 02 01", "Madera", False),
        LerItem("17 02 02", "Vidrio", False),
        LerItem("17 02 03", "Plástico", False),
        LerItem("17 03 02", "Mezclas bituminosas distintas de 17 03 01*", False),
        LerItem("17 04 05", "Hierro y acero", False),
        LerItem("17 04 07", "Metales mezclados", False),
        LerItem("17 05 04", "Tierras y piedras distintas de las especificadas en el código 17 05 03*", False),
        LerItem("17 06 04", "Materiales de aislamiento distintos de los especificados en 17 06 01* y 17 06 03*", False),
        LerItem("17 09 04", "Residuos mezclados de construcción y demolición distintos de 17 09 01*, 17 09 02* y 17 09 03*", False),
        LerItem("15 01 01", "Envases de papel y cartón", False),
        LerItem("15 01 02", "Envases de plástico", False),
        LerItem("15 01 04", "Envases metálicos", False),
        LerItem("15 01 06", "Envases mezclados", False),
        LerItem("15 01 10*", "Envases que contienen restos de sustancias peligrosas o están contaminados por ellas", True),
        LerItem("15 02 02*", "Absorbentes, materiales filtrantes, trapos de limpieza y ropas protectoras contaminados por sustancias peligrosas", True),
        LerItem("15 02 03", "Absorbentes, materiales filtrantes, trapos de limpieza y ropas protectoras distintos de los especificados en 15 02 02*", False),
        LerItem("13 01 10*", "Aceites hidráulicos minerales no clorados", True),
        LerItem("13 02 05*", "Aceites minerales no clorados de motor, de transmisión mecánica y lubricantes", True),
        LerItem("13 02 08*", "Otros aceites de motor, de transmisión mecánica y lubricantes", True),
        LerItem("13 05 07*", "Agua aceitosa procedente de separadores de agua/aceite", True),
        LerItem("16 01 07*", "Filtros de aceite", True),
        LerItem("16 06 01*", "Baterías de plomo", True),
        LerItem("20 03 01", "Mezcla de residuos municipales", False),
        LerItem("20 01 21*", "Tubos fluorescentes y otros residuos que contienen mercurio", True),
        LerItem("20 01 36", "Aparatos eléctricos y electrónicos desechados distintos de los especificados en 20 01 21* y 20 01 23*", False),
    ]
    return {it.codigo: it for it in items}


def buscar_ler(consulta: str, limite: int = 10) -> List[LerItem]:
    q = _norm(consulta)
    if not q:
        return []

    cat = catalogo_ler_comun()
    scored: List[Tuple[int, LerItem]] = []
    for it in cat.values():
        hay = _norm(f"{it.codigo} {it.residuo}")
        score = 0
        if q in hay:
            score += 10
        for token in q.split():
            if token and token in hay:
                score += 2
        if score > 0:
            scored.append((score, it))

    scored.sort(key=lambda x: (-x[0], x[1].codigo))
    return [it for _, it in scored[:limite]]


def _destino_por_defecto(item: LerItem) -> str:
    if item.peligroso:
        return "Reciclaje"

    r = _norm(item.residuo)
    if any(k in r for k in ["hormigón", "ladrillos", "cerámicos", "tierras", "piedras", "metales", "madera", "vidrio", "plástico", "envases"]):
        return "Reciclaje"
    return "Vertedero"


def construir_tabla_gestion_residuos(items: List[Dict[str, object]]) -> pd.DataFrame:
    df = pd.DataFrame(items)
    if df.empty:
        return pd.DataFrame(columns=["Residuo", "Código LER", "Estimación (t/año)", "Destino (Reutilización/Reciclaje/Vertedero)"])

    out = pd.DataFrame(
        {
            "Residuo": df.get("Residuo", ""),
            "Código LER": df.get("Código LER", ""),
            "Estimación (t/año)": df.get("Estimación (t/año)", 0.0),
            "Destino (Reutilización/Reciclaje/Vertedero)": df.get("Destino (Reutilización/Reciclaje/Vertedero)", "Reciclaje"),
        }
    )
    return out


def hay_residuos_peligrosos(df: pd.DataFrame) -> bool:
    if df is None or df.empty:
        return False
    cods = df.get("Código LER")
    if cods is None:
        return False
    return any("*" in str(c) for c in cods.tolist())


def nota_residuos_peligrosos() -> str:
    return (
        "**Nota (Residuos Peligrosos):** Se identifican residuos peligrosos (códigos LER con asterisco). "
        "De acuerdo con la normativa aplicable y con la Ley 7/2022, su gestión deberá realizarse mediante **gestor autorizado**, "
        "manteniendo **segregación**, **etiquetado específico**, almacenamiento seguro y trazabilidad documental (contratos, DCS/DI, etc.)."
    )


def render_residuos_panel(state_key: str = "residuos") -> Tuple[pd.DataFrame, str]:
    st.subheader("Gestión de residuos (LER) - Ley 7/2022")

    if state_key not in st.session_state:
        st.session_state[state_key] = []

    st.markdown("Busca un residuo y añade filas a la tabla de gestión. Por defecto se prioriza **valorización** (Reutilización/Reciclaje) según la Ley 7/2022.")

    consulta = st.text_input("Buscador LER", placeholder="Ej: aceite, hormigón, envases, filtros...")
    sugerencias = buscar_ler(consulta)

    if sugerencias:
        df_sug = pd.DataFrame(
            [
                {
                    "Residuo": s.residuo,
                    "Código LER": s.codigo,
                    "Clasificación": "RP" if s.peligroso else "RNP",
                }
                for s in sugerencias
            ]
        )
        st.dataframe(df_sug, use_container_width=True, hide_index=True)

        codigos = [s.codigo for s in sugerencias]
        seleccionado = st.selectbox("Selecciona sugerencia", options=codigos)
        item = next((s for s in sugerencias if s.codigo == seleccionado), None)
        if item is not None:
            c1, c2, c3 = st.columns([2, 1, 2])
            with c1:
                residuo_nombre = st.text_input("Residuo", value=item.residuo)
            with c2:
                estimacion = st.number_input("Estimación (t/año)", min_value=0.0, value=0.0, step=0.1)
            with c3:
                destino = st.selectbox(
                    "Destino (prioriza valorización)",
                    options=["Reutilización", "Reciclaje", "Vertedero"],
                    index=["Reutilización", "Reciclaje", "Vertedero"].index(_destino_por_defecto(item)),
                )

            if st.button("Añadir residuo"):
                st.session_state[state_key].append(
                    {
                        "Residuo": (residuo_nombre or item.residuo).strip(),
                        "Código LER": item.codigo,
                        "Estimación (t/año)": float(estimacion),
                        "Destino (Reutilización/Reciclaje/Vertedero)": destino,
                    }
                )

    st.markdown("---")
    st.markdown("### Tabla de Gestión de Residuos")

    df_tabla = construir_tabla_gestion_residuos(st.session_state[state_key])

    edited = st.data_editor(
        df_tabla,
        use_container_width=True,
        hide_index=True,
        num_rows="dynamic",
        column_config={
            "Estimación (t/año)": st.column_config.NumberColumn(min_value=0.0, step=0.1),
            "Destino (Reutilización/Reciclaje/Vertedero)": st.column_config.SelectboxColumn(
                options=["Reutilización", "Reciclaje", "Vertedero"],
                required=True,
            ),
        },
        key=f"{state_key}_editor",
    )

    edited = pd.DataFrame(edited)
    st.session_state.residuos_df = edited

    nota = ""
    if hay_residuos_peligrosos(edited):
        nota = nota_residuos_peligrosos()
        st.warning(nota)

    st.session_state.residuos_nota = nota

    return edited, nota
