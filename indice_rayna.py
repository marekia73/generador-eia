"""
Estructura del Índice de Talleres Rayna (referencia experta).

ÍNDICE BASE PARA TODOS LOS PROYECTOS EIA:
- Este índice es la estructura de referencia para TODOS los proyectos (RECIMETAL, TALLERES_RAYNA, etc.).
- Se adapta a cada proyecto en función de sus memorias técnicas y de explotación, sin forzar a tope.
- Cumple con requisitos normativos y administrativos (Ley 21/2013, Anexo VI).
- Fidelidad obligatoria: basarse en los archivos importados de cada proyecto; no inventar datos.

Fuente: ÍNDICE DE TALLERES RAYNA.md — construcción fiel al índice aprobado por el experto.
"""

# Orden y títulos del índice maestro (para exportación y generación)
# Mapeo: clave_interna -> (título_índice, subpuntos)
# Numeración coherente: todos los capítulos y subpuntos con números (1, 1.1, 2, 2.1, etc.)
CAPITULOS_A_INDICE_RAYNA = {
    # 1. Introducción
    "resumen_ejecutivo": ("1. Introducción", [
        "1.1. Objeto del Documento Ambiental del Proyecto",
        "1.2. Datos del Promotor del Proyecto",
        "1.3. Finalidad del Documento Ambiental",
        "1.4. Antecedentes Técnicos y Objeto del Proyecto",
        "1.5. Motivación de la Aplicación del Procedimiento de Evaluación de Impacto Ambiental",
    ]),
    # 2. Marco normativo aplicable
    "marco_legal_admin": ("2. Marco normativo aplicable", [
        "2.1. Evaluación ambiental",
        "2.2. Residuos y VFU",
        "2.3. Seguridad industrial, incendios y otras",
    ]),
    # 3. Triaje y encaje administrativo
    "triaje": ("3. Triaje y encaje administrativo", [
        "3.1. Objetivo",
        "3.2. Resumen de triaje",
        "3.3. Módulos activados",
        "3.4. Pendientes (N/D)",
    ]),
    # 4. Identificación, descripción del proyecto y encaje normativo
    "descripcion": ("4. Identificación, descripción del proyecto y encaje normativo", [
        "4.1. Identificación",
        "4.2. Objeto",
        "4.3. Alcance y ciclo de vida",
        "4.4. Infraestructura",
        "4.5. Equipos principales (extracto)",
        "4.6. Encaje normativo (procedimiento)",
    ]),
    # 5. Inventario ambiental del entorno
    "inventario": ("5. Inventario ambiental del entorno", [
        "5.1. Ámbito de estudio",
        "5.2. Medio físico",
        "5.3. Medio biótico",
        "5.4. Espacios protegidos / Natura 2000",
        "5.5. Paisaje y socioeconomía",
        "5.6. Ruido y receptores",
    ]),
    # 6. Identificación y Valoración de Impactos
    "impactos": ("6. Identificación y Valoración de Impactos", [
        "6.1. Introducción",
        "6.2. Metodología de Identificación de Impactos",
        "6.3. Valoración de Impactos",
        "6.4. Descripción de Impactos Identificados",
        "6.5. Matriz de Identificación y Valoración de Impactos",
        "6.6. Conclusiones",
    ]),
    # 7. Medidas Preventivas, Correctoras y Compensatorias
    "medidas": ("7. Medidas Preventivas, Correctoras y Compensatorias", [
        "7.1. Introducción",
        "7.2. Medidas Preventivas",
        "7.3. Medidas Correctoras",
        "7.4. Medidas Compensatorias",
        "7.5. Programa de Monitoreo y Seguimiento",
        "7.6. Conclusión",
    ]),
    # 8. Programa de Vigilancia Ambiental (PVA)
    "pva": ("8. Programa de Vigilancia Ambiental (PVA)", [
        "8.1. Objetivo",
        "8.2. Tabla E1 — PVA (mínimo)",
    ]),
    # 9. Análisis de alternativas
    "alternativas": ("9. Análisis de alternativas", [
        "9.1. Alternativa 0",
        "9.2. Alternativas de emplazamiento/tecnología",
        "9.3. Justificación de la alternativa seleccionada",
    ]),
    # 10. Vulnerabilidad del proyecto (accidentes y catástrofes)
    "vulnerabilidad": ("10. Vulnerabilidad del proyecto (accidentes y catástrofes)", [
        "10.1. Escenarios considerados",
        "10.2. Matriz simple probabilidad–consecuencia",
    ]),
    # 11. Evaluación específica Red Natura 2000
    "red_natura": ("11. Evaluación específica Red Natura 2000", [
        "11.1. Introducción",
        "11.2. Contexto Normativo",
        "11.3. Metodología",
        "11.4. Resultados Preliminares",
        "11.5. Validación Cartográfica",
        "11.6. Conclusiones y Recomendaciones",
        "11.7. Estado Actual y Procedimientos Recomendados",
        "11.8. Referencias",
    ]),
    # 12. Conclusiones
    "conclusiones": ("12. Conclusiones", [
        "12.1. Síntesis de la actividad y alcance (según memoria técnica del promotor)",
        "12.2. Impactos Previsibles de Baja Magnitud",
        "12.3. Viabilidad Ambiental Favorable",
        "12.4. Pendientes Cartográficos y de Drenaje/Ruido",
    ]),
    # 13. Resumen no técnico
    "resumen_no_tecnico": ("13. Resumen no técnico", [
        "13.1. Descripción del Proyecto",
        "13.2. Impactos Ambientales Potenciales",
        "13.3. Medidas de Mitigación y Programa de Vigilancia",
        "13.4. Comprobaciones Pendientes",
        "13.5. Conclusión",
    ]),
    # 14. Referencias Bibliográficas
    "referencias": ("14. Referencias Bibliográficas", [
        "14.1. Normativa",
        "14.2. Documentación técnica aportada",
        "14.3. Fuentes oficiales recomendadas (para pendientes)",
    ]),
    # 15. Anejos
    "anexos_tecnicos": ("15. Anejos", [
        "15.1. Cartografía",
        "15.2. Impactos Conesa",
        "15.3. Cálculos",
        "15.4. PVA-Registros",
        "15.5. Económico",
        "15.6. Elementos gráficos y documentación visual",
    ]),
}

# Orden de exportación siguiendo el índice Rayna (alineado con ÍNDICE DE TALLERES RAYNA.md)
# Orden de lectura lógico: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12 → 13 → Referencias → Anejos
ORDEN_EXPORTACION_RAYNA = [
    "resumen_ejecutivo",   # 1. Introducción
    "marco_legal_admin",   # 2. Marco normativo aplicable
    "triaje",              # 3. BLOQUE 0 — Triaje
    "descripcion",         # 4. BLOQUE A
    "inventario",          # 5. BLOQUE B
    "impactos",            # 6. BLOQUE C
    "medidas",             # 7. Medidas Preventivas, Correctoras y Compensatorias
    "pva",                 # 8. BLOQUE E
    "alternativas",        # 9. BLOQUE F
    "vulnerabilidad",      # 10. BLOQUE G
    "red_natura",          # 11. BLOQUE H
    "conclusiones",        # 12. BLOQUE I
    "resumen_no_tecnico",  # 13. BLOQUE J
    "referencias",         # Referencias Bibliográficas
    "anexos_tecnicos",     # Anejos
]

# Capítulos opcionales: pueden quedar vacíos en proyectos simples (se omiten en export si vacíos)
CAPITULOS_OPCIONALES = {"triaje", "vulnerabilidad", "red_natura", "resumen_no_tecnico", "referencias"}


def obtener_titulos_para_indice():
    """Devuelve lista de (clave, título) en orden Rayna para el índice Word."""
    return [
        (clave, CAPITULOS_A_INDICE_RAYNA[clave][0])
        for clave in ORDEN_EXPORTACION_RAYNA
        if clave in CAPITULOS_A_INDICE_RAYNA
    ]


def obtener_subpuntos_para_indice(clave: str):
    """Devuelve subpuntos de un capítulo para el índice."""
    val = CAPITULOS_A_INDICE_RAYNA.get(clave)
    return val[1] if val else []


def obtener_estructura_para_generador(clave: str) -> str:
    """
    Devuelve la estructura (subpuntos) de un capítulo como texto para inyectar en prompts.
    Usado por el generador para que los capítulos sigan OBLIGATORIAMENTE el índice Rayna.
    """
    subpuntos = obtener_subpuntos_para_indice(clave)
    if not subpuntos:
        return ""
    return (
        "**ESTRUCTURA OBLIGATORIA (Índice Talleres Rayna — referencia experta):**\n"
        "El capítulo DEBE incluir estos apartados en este orden. Usa ## y ### en Markdown.\n\n"
        + "\n".join(f"- {s}" for s in subpuntos)
    )
