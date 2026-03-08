"""
Módulo de análisis inteligente de documentos usando modelos OpenAI.
Incluye modo profundo por bloques y fallback automático de modelo.
"""

import json
import os
from typing import List, Optional

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

from analista import DatosEIA, extraer_texto_documento


def _get_openai_client() -> Optional["OpenAI"]:
    """Obtiene el cliente de OpenAI."""
    if OpenAI is None:
        return None
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key)


def analizar_documento_con_ia(
    archivo,
    usar_ia: bool = True,
    model: str = "gpt-4o",
    deep_mode: bool = False,
    fallback_models: Optional[List[str]] = None,
) -> DatosEIA:
    """
    Analiza un documento (PDF/Word) y extrae datos del EIA usando IA si está disponible.
    
    Args:
        archivo: Archivo PDF o Word a analizar
        usar_ia: Si True, usa IA para análisis inteligente. Si False, usa método básico.
        model: Modelo principal para extracción.
        deep_mode: Si True, analiza por bloques y consolida resultados.
        fallback_models: Modelos alternativos si falla el principal.
        
    Returns:
        DatosEIA con los datos extraídos
    """
    # Extraer texto del documento
    texto = extraer_texto_documento(archivo)
    
    if not texto or len(texto.strip()) < 100:
        # Si no hay texto suficiente, devolver datos vacíos
        return DatosEIA()
    
    # Si IA está disponible y se solicita, usar análisis inteligente
    if usar_ia:
        try:
            return _extraer_datos_con_fallback(
                texto=texto,
                primary_model=model,
                deep_mode=deep_mode,
                fallback_models=fallback_models or ["gpt-4o-mini"],
            )
        except Exception as e:
            # Si falla IA, caer back a método básico
            print(f"Error en análisis IA, usando método básico: {e}")
            from analista import buscar_datos_eia
            return buscar_datos_eia(texto)
    else:
        # Usar método básico (regex)
        from analista import buscar_datos_eia
        return buscar_datos_eia(texto)


def _chunk_text(texto: str, chunk_size: int = 7000, overlap: int = 500) -> List[str]:
    """Divide texto largo en bloques solapados para análisis profundo."""
    if len(texto) <= chunk_size:
        return [texto]
    chunks = []
    start = 0
    while start < len(texto):
        end = min(start + chunk_size, len(texto))
        chunks.append(texto[start:end])
        if end == len(texto):
            break
        start = max(0, end - overlap)
    return chunks


def _build_prompts(texto_limitado: str) -> tuple[str, str]:
    """Construye prompts de extracción estructurada."""
    system_prompt = """Eres un experto en análisis de documentos técnicos de Estudios de Impacto Ambiental en España.

Tu tarea es extraer información específica de memorias técnicas y documentos de proyectos.

Debes ser PRECISO y EXTRAER SOLO la información que encuentres explícitamente en el texto.
Si no encuentras un dato, deja el campo vacío (no inventes nada).

Para los apartados de residuos, maquinaria y proceso DEBES hacer un VOLCADO FIEL (sin resumir ni agrupar):
- Lista COMPLETA de códigos LER mencionados.
- Lista COMPLETA de máquinas y equipos (denominación, tipo).
- Descripción exhaustiva del proceso / diagrama de explotación.

Si el texto menciona baterías de plomo o baterías usadas, indica explícitamente el código LER asociado
según la memoria (típicamente 16 06 01* para baterías de plomo). No inventes códigos LER (no pongas 16 08 07
para baterías si el documento no lo dice)."""

    user_prompt = f"""Analiza el siguiente texto de una memoria técnica y extrae los datos solicitados.

**TEXTO DEL DOCUMENTO:**
{texto_limitado}

**DATOS A EXTRAER (SIN RESUMIR):**

1. **Nombre del Promotor / Razón Social**: Nombre completo de la empresa o persona promotora del proyecto.
2. **Ubicación del Proyecto**: Dirección completa o descripción del emplazamiento.
3. **Coordenadas UTM**: Coordenadas UTM (X e Y) del proyecto.
4. **Referencia Catastral**: Referencia catastral de la parcela.
5. **Clasificación LER de residuos**: RELACIÓN COMPLETA de códigos LER de los residuos que se gestionan en la instalación,
   copiados literalmente (no agrupar ni resumir). Si aparecen varios códigos, listarlos todos separados por punto y coma.
6. **Consumos de agua/luz**: Información sobre consumos de agua, energía eléctrica, potencias.
7. **Listado de Maquinaria y Equipos**: Lista exhaustiva de todas las máquinas y equipos descritos en la memoria
   (denominación, tipo, capacidad si aparece). No resumir a categorías genéricas.
8. **Descripción / Diagrama del Proceso de explotación**: Descripción detallada (en varias frases) de las etapas del proceso
   de explotación según la memoria (recepción, almacenamiento, clasificación, tratamiento, expedición, etc.).
9. **Estado de la infraestructura (obra_nueva / nave_existente / indeterminado)**:
   - \"obra_nueva\": si la memoria indica que se va a construir la instalación/edificio.
   - \"nave_existente\": si la memoria indica que la nave ya está construida y solo se acondiciona/implanta una actividad.
   - \"indeterminado\": si no se puede saber con claridad.
10. **Evidencias estado_infraestructura**: Lista corta de frases literales que justifiquen si la infraestructura es nueva o existente.
11. **Perfil operativo del proyecto**: Uno de estos valores:
   - \"cat\" (incluye descontaminación/operaciones CAT),
   - \"no_cat_vfu_descontaminados\" (VFU llegan ya descontaminados y procesos peligrosos se hacen fuera),
   - \"gestion_residuos_no_vehiculos\" (actividad de residuos sin relación con vehículos),
   - \"indeterminado\" (si no hay evidencia textual suficiente).
12. **Evidencias perfil operativo**: Lista corta de frases literales del documento que justifiquen el perfil.

**IMPORTANTE:**
- Extrae SOLO información explícita.
- Si no está presente, responde "NO_ENCONTRADO".
- Para coordenadas UTM incluye ambos valores X/Y.
- Para residuos, maquinaria y proceso NO RESUMAS: copia literalmente el contenido relevante.

Responde en JSON:
{{
  \"nombre_promotor\": \"valor o NO_ENCONTRADO\",
  \"ubicacion_proyecto\": \"valor o NO_ENCONTRADO\",
  \"coordenadas_utm\": \"valor o NO_ENCONTRADO\",
  \"referencia_catastral\": \"valor o NO_ENCONTRADO\",
  \"clasificacion_ler\": \"valor o NO_ENCONTRADO\",
  \"consumos_agua_luz\": \"valor o NO_ENCONTRADO\",
  \"maquinaria_equipos\": \"valor o NO_ENCONTRADO\",
  \"proceso_explotacion\": \"valor o NO_ENCONTRADO\",
  \"estado_infraestructura\": \"obra_nueva|nave_existente|indeterminado\",
  \"evidencias_estado\": [\"frase literal 1\", \"frase literal 2\"],
  \"perfil_operativo\": \"cat|no_cat_vfu_descontaminados|gestion_residuos_no_vehiculos|indeterminado\",
  \"evidencias_perfil\": [\"frase literal 1\", \"frase literal 2\"]
}}"""
    return system_prompt, user_prompt


def _clean_value(value: str) -> str:
    v = (value or "").replace("NO_ENCONTRADO", "").strip()
    return v


def _merge_datos(base: DatosEIA, nuevo: DatosEIA) -> DatosEIA:
    """Consolida resultados de varios bloques priorizando campos vacíos."""
    if nuevo.nombre_promotor and not base.nombre_promotor:
        base.nombre_promotor = nuevo.nombre_promotor
    if nuevo.ubicacion_proyecto and not base.ubicacion_proyecto:
        base.ubicacion_proyecto = nuevo.ubicacion_proyecto
    if nuevo.coordenadas_utm and not base.coordenadas_utm:
        base.coordenadas_utm = nuevo.coordenadas_utm
    if nuevo.referencia_catastral and not base.referencia_catastral:
        base.referencia_catastral = nuevo.referencia_catastral
    if nuevo.clasificacion_ler:
        if not base.clasificacion_ler:
            base.clasificacion_ler = nuevo.clasificacion_ler
        elif nuevo.clasificacion_ler not in base.clasificacion_ler:
            base.clasificacion_ler = f"{base.clasificacion_ler}; {nuevo.clasificacion_ler}"
    if nuevo.consumos_agua_luz and not base.consumos_agua_luz:
        base.consumos_agua_luz = nuevo.consumos_agua_luz
    if nuevo.maquinaria_equipos:
        if not base.maquinaria_equipos:
            base.maquinaria_equipos = nuevo.maquinaria_equipos
        elif nuevo.maquinaria_equipos not in base.maquinaria_equipos:
            base.maquinaria_equipos = f"{base.maquinaria_equipos}\n{nuevo.maquinaria_equipos}"
    if nuevo.proceso_explotacion:
        if not base.proceso_explotacion:
            base.proceso_explotacion = nuevo.proceso_explotacion
        elif nuevo.proceso_explotacion not in base.proceso_explotacion:
            base.proceso_explotacion = f"{base.proceso_explotacion}\n{nuevo.proceso_explotacion}"
    if nuevo.estado_infraestructura and not base.estado_infraestructura:
        base.estado_infraestructura = nuevo.estado_infraestructura
    if nuevo.evidencias_estado_infraestructura:
        if not base.evidencias_estado_infraestructura:
            base.evidencias_estado_infraestructura = nuevo.evidencias_estado_infraestructura
        elif nuevo.evidencias_estado_infraestructura not in base.evidencias_estado_infraestructura:
            base.evidencias_estado_infraestructura = (
                f"{base.evidencias_estado_infraestructura}; {nuevo.evidencias_estado_infraestructura}"
            )
    return base


def _extraer_datos_con_gpt(texto: str, model: str = "gpt-4o", timeout: int = 90) -> DatosEIA:
    """
    Extrae datos del EIA usando GPT-4o con análisis inteligente del texto completo.
    """
    client = _get_openai_client()
    if not client:
        raise ValueError("OpenAI API no disponible. Configura OPENAI_API_KEY.")
    
    # Enviar más texto para no perder secciones de maquinaria, proceso y estado de infraestructura
    # (suelen estar en páginas centrales/finales de memoria y proyecto de explotación)
    max_chars = 38000
    texto_limitado = texto[:max_chars] if len(texto) > max_chars else texto
    system_prompt, user_prompt = _build_prompts(texto_limitado)

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,  # Baja temperatura para precisión
            response_format={"type": "json_object"},  # Forzar respuesta JSON
            timeout=timeout,
        )
        
        contenido = response.choices[0].message.content
        datos_dict = json.loads(contenido)
        
        # Convertir a DatosEIA
        datos = DatosEIA()
        datos.nombre_promotor = _clean_value(datos_dict.get("nombre_promotor", ""))
        datos.ubicacion_proyecto = _clean_value(datos_dict.get("ubicacion_proyecto", ""))
        datos.coordenadas_utm = _clean_value(datos_dict.get("coordenadas_utm", ""))
        datos.referencia_catastral = _clean_value(datos_dict.get("referencia_catastral", ""))
        datos.clasificacion_ler = _clean_value(datos_dict.get("clasificacion_ler", ""))
        datos.consumos_agua_luz = _clean_value(datos_dict.get("consumos_agua_luz", ""))
        datos.maquinaria_equipos = _clean_value(datos_dict.get("maquinaria_equipos", ""))
        datos.proceso_explotacion = _clean_value(datos_dict.get("proceso_explotacion", ""))
        datos.estado_infraestructura = _clean_value(datos_dict.get("estado_infraestructura", ""))

        evid_estado = datos_dict.get("evidencias_estado") or datos_dict.get("evidencias_estado_infraestructura")
        if isinstance(evid_estado, list):
            datos.evidencias_estado_infraestructura = "; ".join([_clean_value(x) for x in evid_estado if x])
        elif evid_estado:
            datos.evidencias_estado_infraestructura = _clean_value(str(evid_estado))
        else:
            datos.evidencias_estado_infraestructura = ""

        return datos
        
    except Exception as e:
        raise ValueError(f"Error en análisis con GPT: {e}") from e


def _extraer_datos_modo_profundo(texto: str, model: str) -> DatosEIA:
    """Analiza por bloques y consolida para mayor precisión en documentos largos."""
    chunks = _chunk_text(texto, chunk_size=7000, overlap=700)
    combinado = DatosEIA()
    for chunk in chunks:
        parcial = _extraer_datos_con_gpt(chunk, model=model, timeout=90)
        combinado = _merge_datos(combinado, parcial)
    return combinado


def _extraer_datos_con_fallback(
    texto: str,
    primary_model: str,
    deep_mode: bool,
    fallback_models: Optional[List[str]] = None,
) -> DatosEIA:
    """Prueba modelo principal y alternativos hasta obtener resultado."""
    modelos = [primary_model] + [m for m in (fallback_models or []) if m != primary_model]
    ultimo_error = None
    for model in modelos:
        try:
            # Usar modo profundo si el usuario lo activa o si el documento es largo, para no perder
            # maquinaria, proceso o estado de infraestructura que suelen ir más adelante en el texto
            if deep_mode or len(texto) > 12000:
                return _extraer_datos_modo_profundo(texto, model=model)
            return _extraer_datos_con_gpt(texto, model=model, timeout=90)
        except Exception as e:
            ultimo_error = e
            continue
    raise ValueError(f"No fue posible extraer datos con IA. Último error: {ultimo_error}")
