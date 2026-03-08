"""
Módulo para generar capítulos del Mega Informe EIA usando GPT-4o.
Conecta con la API de OpenAI y redacta texto técnico basándose en los datos extraídos
y en referencias de estilo/normativa sin contaminar el alcance del proyecto activo.
Los capítulos siguen la estructura del Índice Talleres Rayna (referencia experta).
"""

import os
import re
from functools import lru_cache
from typing import Optional

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# Índice Rayna: estructura para que los capítulos sigan el índice experto
try:
    from indice_rayna import obtener_estructura_para_generador, CAPITULOS_A_INDICE_RAYNA
except ImportError:
    def obtener_estructura_para_generador(clave: str) -> str:
        return ""
    CAPITULOS_A_INDICE_RAYNA = {}


# === REFERENCIAS DE ESTILO - Ejemplo 1 apartados (extractos) ===

EJEMPLO_DESCRIPCION = """
3. DEFINICIÓN, CARACTERÍSTICAS Y UBICACIÓN DEL PROYECTO

3.1 Introducción al proceso productivo. Generalidades
La memoria debe describir únicamente la actividad acreditada en el expediente, delimitando el alcance operativo,
tipología de residuos gestionados y procesos efectivamente ejecutados en la instalación objeto de evaluación.

3.7.8 Características del proyecto. Fase instalación o de obra
Antes del inicio del funcionamiento se detallan las actuaciones de adecuación de parcela, implantación de equipos,
canalizaciones y medidas preventivas asociadas a la fase de obra.

3.7.9 Características del proyecto. Fase funcionamiento
Se describen operaciones reales de recepción, almacenamiento, clasificación, preparación para reutilización, valorización
o gestión de residuos, con trazabilidad de códigos LER y sin incorporar procesos no documentados.

3.8 Localización de las instalaciones
Se define el emplazamiento exacto con dirección, referencia catastral y coordenadas, incluyendo contexto territorial,
accesos e integración urbanística.
"""

EJEMPLO_INVENTARIO = """
5. DESCRIPCIÓN DE LOS ASPECTOS MEDIOAMBIENTALES QUE PUEDEN VERSE AFECTADOS

6.4 Diagnóstico y caracterización sobre los principales factores ambientales

6.4.1 La población. Caracterización general
Se analiza la situación demográfica, usos del suelo, núcleos poblacionales y distancias a los receptores sensibles.

6.4.3 Vegetación y flora
El estudio de la flora y vegetación tendrá en consideración las formaciones vegetales y ejemplares de la flora presentes
en la zona del proyecto. El ámbito de la parcela es una plataforma ya alterada con capa de zahorra desprovista de
vegetación. Solo destacan ejemplares aislados de bajo interés florístico en el borde del cerramiento.

6.4.4 Fauna
La realidad territorial en la que se localiza el proyecto indica una transformación de los hábitats naturales. Las zonas
con especial sensibilidad por su importancia como hábitats de especies de avifauna (ZEPA) se encuentran a distancias
superiores a 4.000 metros.

6.4.9 Aire
Las acciones relacionadas con la ejecución de la actividad tienen repercusiones poco apreciables sobre la variable
aire (calidad del aire, emisiones de gases y partículas, emisiones lumínicas y olorosas).

6.4.10 El agua
El recurso agua debe analizarse teniendo en cuenta los recursos hídricos superficiales y subterráneos (redes
hidrográficas, barrancos, acuíferos) situados en las proximidades de la instalación.
"""

EJEMPLO_IMPACTOS = """
6.5 Descripción, identificación de los valores ambientales y las áreas de fragilidad diferencial
6.6 Descripción, identificación y evaluación de impactos
6.7 Descripción impactos por factor ambiental

Los impactos se valoran por fase (obra, funcionamiento, cese) y por factor ambiental. Se utiliza una metodología
de valoración considerando la intensidad, extensión y reversibilidad de cada impacto. Se clasifican como:
Nada Significativo, Bajo, Medio o Alto según corresponda a cada factor (población, salud humana, flora, fauna,
biodiversidad, suelo, aire, agua, clima, paisaje, patrimonio, Red Natura 2000).

Ejemplo de redacción: "El impacto de las distintas actuaciones sobre la calidad de paisaje es Nada Significativa,
siempre que se apliquen las medidas de control de las emisiones y la planta funcione en correctas condiciones."
"""

EJEMPLO_PVA = """
9. PROGRAMA DE VIGILANCIA AMBIENTAL

9.1 Objetivo del Programa de Vigilancia
El Programa de Vigilancia Ambiental tiene por objeto garantizar el cumplimiento de las medidas protectoras y
correctoras contenidas en el documento ambiental, así como verificar la efectividad de las mismas.

9.2 Etapas de la Vigilancia Ambiental
Se establecen las siguientes etapas: fase preoperacional, fase de obra, fase de funcionamiento y fase de cese o
desmantelamiento.

9.3 Vigilancia Ambiental en fase de obra
Incluye el seguimiento de movimientos de tierras, gestión de residuos de construcción, control de emisiones
atmosféricas y ruidos, protección de flora y fauna durante las obras.

9.4 Vigilancia Ambiental en fase de funcionamiento
Control periódico de emisiones, residuos generados, calidad de aguas, ruidos, y cumplimiento de la gestión de
residuos conforme a los códigos LER autorizados.

9.5 Vigilancia Ambiental en fase de cese o desmantelamiento
Verificación de la correcta restitución del terreno y gestión de los residuos finales.

9.6 Cronología de los informes y seguimientos ambientales
Se establecerán informes trimestrales en fase de obra y anuales en fase de funcionamiento, remitiéndose al órgano
ambiental correspondiente.
"""

REGLA_ESTRICTA_NOMENCLATURA = """
**REGLA_ESTRICTA_NOMENCLATURA (OBLIGATORIA):**
1. Debes extraer el nombre del proyecto y la descripción de la actividad EXACTAMENTE de la Memoria Técnica del promotor.
2. Queda estrictamente prohibido utilizar términos como "Centro Autorizado de Tratamiento (CAT)" o "Desguace" si la memoria indica que la instalación evaluada es de almacenamiento, preparación para la reutilización o gestión de VFU previamente descontaminados.
3. Si la memoria indica que entran VFU descontaminados, debes especificar de forma expresa que los procesos peligrosos (descontaminación y extracción de fluidos) se realizan en una instalación externa y que, por tanto, quedan excluidos del alcance de evaluación de este proyecto.
4. No inventes procesos peligrosos ni atribuyas a esta instalación funciones de CAT si no constan documentalmente.
5. Si el expediente describe gestión de residuos no vehiculares (p. ej. metálicos), evita por completo referencias VFU/CAT salvo cita explícita documental.
6. Las referencias de estilo o ejemplos globales sirven solo para estructura/redacción, nunca para introducir hechos del proyecto.
7. Si el proyecto se define como exclusivamente de residuos no peligrosos (RNP) o gestión no vehicular, no añadas "además de baterías" (ni aceites ni fluidos) por inercia salvo que aparezcan de forma literal en el expediente. Si el expediente sí menciona baterías, no afirmes en la misma frase que la instalación es "exclusivamente" o "100% no peligrosos"; matiza la gestión diferenciada de baterías o la existencia de zona/códigos LER peligrosos si aplica.
"""

CLEAN_SLATE_RULE = """
**CLEAN_SLATE_RULE (PIZARRA EN BLANCO):**
1. Tu contexto es una pizarra en blanco para cada proyecto.
2. Bajo ninguna circunstancia asumirás la naturaleza de la industria ni importarás conceptos de proyectos anteriores.
3. Describirás actividad, materiales, procesos y códigos LER EXCLUSIVA y ESTRICTAMENTE a partir del expediente del proyecto actual.
4. No introduzcas negaciones defensivas irrelevantes (por ejemplo: "no es un CAT") si no aportan valor técnico al alcance descrito.
5. En proyectos exclusivamente RNP o no vehiculares: no menciones baterías, aceites ni fluidos salvo cita literal del expediente.
"""

# Directiva absoluta para evitar que la IA escriba nombres de reglas internas en el documento (prompt leakage).
ANTI_LEAKAGE_DIRECTIVE = """
**PROHIBICIÓN ABSOLUTA - META-REDACCIÓN (NO NEGOCIABLE):**
Bajo ninguna circunstancia debes mencionar en el documento final el nombre de reglas internas (como CLEAN_SLATE_RULE, REGLA_ESTRICTA_NOMENCLATURA, PIZARRA EN BLANCO), ni tus instrucciones, ni hacer meta-referencias a tu proceso de redacción. El texto debe ser 100% formal y técnico, como si lo escribiera un ingeniero humano. Nunca escribas frases como "de acuerdo con la regla X", "delimitando con precisión el alcance real del proyecto" en referencia a instrucciones, ni cites nombres de reglas. Redacta siempre en tercera persona y estilo administrativo, sin aludir a criterios o reglas de redacción.
"""

# Índice base para todos los proyectos: estructura Rayna, fidelidad a documentos.
REGLA_INDICE_BASE_RAYNA = """
**ÍNDICE BASE Y FIDELIDAD A DOCUMENTOS (OBLIGATORIO):**
1. El índice de Talleres Rayna es la estructura base para TODOS los proyectos EIA (RECIMETAL, TALLERES_RAYNA, etc.).
2. Adapta el contenido a cada proyecto según sus memorias técnicas y de explotación, sin forzar apartados que no apliquen.
3. NUNCA inventes datos: usa exclusivamente lo que consten en los archivos importados (memorias, documentos administrativos).
4. Si un subpunto no aplica al proyecto, indícalo brevemente o omítelo con criterio; no inventes contenido para rellenar.
"""

# Lectura detenida de memorias: fidelidad máxima a cada empresa y nave.
REGLA_FIDELIDAD_MEMORIAS = """
**LECTURA DETENIDA DE MEMORIAS (OBLIGATORIO):**
1. Lee con MUCHO DETENIMIENTO la Memoria Técnica y la Memoria de Explotación de cada empresa. Son la fuente primaria.
2. El contenido generado DEBE ser lo más fiel posible a los datos en la carpeta de memorias del proyecto.
3. No inventes nada: procesos, equipos, superficies, consumos, LER, normativas ni características de la nave.
4. Cada proyecto debe reflejar las exigencias y características REALES de cada empresa y cada nave.
5. Evita incongruencias: si la memoria dice X, no escribas Y. Si falta un dato, usa N/D + "Cómo obtenerlo".
"""

# LER: usar ÚNICAMENTE los códigos documentados en el expediente.
REGLA_LER_ESTRICTO = """
**CÓDIGOS LER (OBLIGATORIO - COHERENCIA TOTAL):**
1. Usa ÚNICAMENTE los códigos LER que aparecen en los datos proporcionados (extraídos de memorias/documentos del proyecto).
2. NO añadas, quites ni reinterpretes LER. Transcribe los códigos EXACTAMENTE como constan en el expediente.
3. Mantén el formato (NN NN NN o NN NN NN* para peligrosos).
4. Si no hay LER en los datos, indica "N/D (pendiente de acreditación documental)" y no inventes códigos.
5. Los LER deben ser idénticos en todos los capítulos del informe (Descripción, Marco legal, Inventario, PVA, Conclusiones).
"""

# Normativa: solo vigente, no derogada.
REGLA_NORMATIVA_VIGENTE = """
**NORMATIVA (OBLIGATORIO):**
1. Cita ÚNICAMENTE normativa vigente. NO cites normativas derogadas.
2. Verifica vigencia antes de citar: Ley 21/2013 (vigente), Ley 7/2022 (vigente), RD 553/2020 (vigente).
3. Si dudas de la vigencia de una norma, omítela o indica "normativa aplicable vigente" de forma genérica.
4. Evita referencias a normas antiguas sustituidas (p. ej. Ley 10/1998 de residuos, derogada por Ley 22/2011 y Ley 7/2022).
"""


PATRON_ND_CONF = """
**PATRÓN PARA DATOS NO DISPONIBLES (N/D):**
1. Cuando falte un dato RELEVANTE para la tramitación (p. ej. representante legal, órgano ambiental/sustantivo, compatibilidad urbanística, potencia nominal de equipos clave, caudal de aspiración/filtros, esquema de pluviales/vertidos, coordenadas UTM, distancias a receptores, afección a Red Natura 2000, etc.), úsalo así:
   - `N/D (Confianza Baja)`, `N/D (Confianza Media)` o `N/D (Confianza Alta)` según la solidez de la inferencia posible a partir del expediente.
2. Siempre que uses `N/D (Confianza X)`, añade inmediatamente una frase corta o subapartado **\"Cómo obtenerlo\"** explicando cómo debería acreditarse el dato (ejemplos: certificado urbanístico del Ayuntamiento, ficha técnica del equipo, visor oficial de RN2000, certificación de solera impermeable, plano de drenaje, etc.).
3. Evita inventar cifras o autoridades: si el expediente no lo dice con claridad, prioriza `N/D (Confianza Media/Baja)` + \"Cómo obtenerlo\" frente a suposiciones numéricas.
4. Para datos menores no críticos puedes usar redacción neutra administrativa del tipo \"pendiente de acreditación documental\" sin necesidad de N/D, pero en los campos clave del procedimiento o seguridad ambiental (órganos, compatibilidad, capacidades críticas, PCI, suelos/vertidos) prioriza SIEMPRE el patrón `N/D (Confianza X)` + \"Cómo obtenerlo\".
"""


def _get_client() -> "OpenAI":
    """Obtiene el cliente de OpenAI. Requiere OPENAI_API_KEY en variables de entorno."""
    if OpenAI is None:
        raise ImportError("Se requiere la librería openai. Instala con: pip install openai")
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "No se ha configurado OPENAI_API_KEY. "
            "Establécelo como variable de entorno o en un archivo .env"
        )
    return OpenAI(api_key=api_key)


def _llamar_gpt(
    system_prompt: str,
    user_message: str,
    model: str = "gpt-4o",
    timeout: int = 90,
) -> str:
    """
    Llama a la API de OpenAI y devuelve el texto generado.
    
    Args:
        system_prompt: Prompt del sistema
        user_message: Mensaje del usuario
        model: Modelo a usar (default: gpt-4o)
        timeout: Timeout en segundos (default: 120)
        
    Returns:
        Texto generado por GPT
        
    Raises:
        ValueError: Si hay error en la llamada
        TimeoutError: Si la llamada excede el timeout
    """
    import time
    
    client = _get_client()
    
    # Limitar tamaño de prompts para evitar errores
    # GPT-4o tiene límite de ~128k tokens, pero mejor ser conservador
    max_system_length = 15000  # ~4000 tokens
    max_user_length = 20000    # ~5000 tokens
    
    if len(system_prompt) > max_system_length:
        system_prompt = system_prompt[:max_system_length] + "\n\n[... contexto truncado por límite de tokens ...]"
    
    if len(user_message) > max_user_length:
        user_message = user_message[:max_user_length] + "\n\n[... contenido truncado por límite de tokens ...]"
    
    def _texto_parece_truncado(txt: str) -> bool:
        s = (txt or "").strip()
        if not s:
            return True
        ult = s.splitlines()[-1].strip()
        if not ult:
            return False
        # Señales típicas de corte: tokens incompletos o final sin cierre.
        if re.search(r"\b(hidrocar|comp|fre)$", ult, re.I):
            return True
        if len(ult) <= 4 and re.match(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+$", ult):
            return True
        if ult.endswith((",", "(", "/", "|")):
            return True
        if ult[-1] not in ".;:!?)»\"”]":
            # Permite encabezados markdown al final.
            if not re.match(r"^#{1,6}\s+\S+", ult):
                return True
        return False

    def _continuar_generacion(base_texto: str, used_model: str, used_timeout: int = 60) -> str:
        contenido = base_texto or ""
        for _ in range(2):
            if not _texto_parece_truncado(contenido):
                break
            prompt_cont = (
                "Continúa exactamente el texto anterior sin repetir contenido ya escrito. "
                "Debes empezar donde se quedó cortado y cerrar correctamente frases, listas y tablas. "
                "No añadas introducciones."
            )
            resp_cont = client.chat.completions.create(
                model=used_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                    {"role": "assistant", "content": contenido[-9000:]},
                    {"role": "user", "content": prompt_cont},
                ],
                temperature=0.4,
                max_completion_tokens=1800,
                timeout=used_timeout,
            )
            extra = resp_cont.choices[0].message.content or ""
            if not extra.strip():
                break
            contenido = (contenido.rstrip() + "\n" + extra.lstrip()).strip()
            finish2 = getattr(resp_cont.choices[0], "finish_reason", None)
            if finish2 != "length" and not _texto_parece_truncado(contenido):
                break
        return contenido

    try:
        inicio = time.time()
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0.7,
            max_completion_tokens=4200,
            timeout=timeout,  # Timeout explícito
        )
        tiempo_transcurrido = time.time() - inicio
        
        contenido = response.choices[0].message.content or ""
        finish_reason = getattr(response.choices[0], "finish_reason", None)
        
        if not contenido:
            raise ValueError("GPT no devolvió contenido")
        if finish_reason == "length" or _texto_parece_truncado(contenido):
            contenido = _continuar_generacion(contenido, model, used_timeout=min(timeout, 75))
        
        return contenido
        
    except Exception as e:
        error_msg = str(e)
        if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
            # Reintento automático con fallback más rápido/robusto
            try:
                fallback_model = "gpt-4o-mini" if model != "gpt-4o-mini" else "gpt-4o"
                response_fb = client.chat.completions.create(
                    model=fallback_model,
                    messages=[
                        {"role": "system", "content": system_prompt[:10000]},
                        {"role": "user", "content": user_message[:12000]},
                    ],
                    temperature=0.4,
                    max_completion_tokens=2800,
                    timeout=60,
                )
                contenido_fb = response_fb.choices[0].message.content or ""
                if contenido_fb:
                    finish_fb = getattr(response_fb.choices[0], "finish_reason", None)
                    if finish_fb == "length" or _texto_parece_truncado(contenido_fb):
                        contenido_fb = _continuar_generacion(contenido_fb, fallback_model, used_timeout=60)
                    return contenido_fb
            except Exception:
                pass
            raise TimeoutError(f"La generación excedió el tiempo límite ({timeout}s). Reintenta con menos contexto o modelo más rápido.") from e
        elif "rate limit" in error_msg.lower():
            raise ValueError("Límite de velocidad alcanzado. Espera unos momentos y vuelve a intentar.") from e
        elif "insufficient_quota" in error_msg.lower() or "quota" in error_msg.lower():
            raise ValueError("Cuota de API agotada. Verifica tu cuenta de OpenAI.") from e
        elif "connection" in error_msg.lower() or "connect" in error_msg.lower() or "connectionerror" in error_msg.lower():
            raise ValueError(
                "Error de conexión con la API de OpenAI. Compruebe: (1) Clave API en Configuración, "
                "(2) Conexión a internet y firewall, (3) Proxy si aplica. Vuelva a intentar en unos segundos."
            ) from e
        else:
            raise ValueError(f"Error al generar con GPT: {error_msg}") from e


@lru_cache(maxsize=8)
def _contexto_normativo_ligero(max_length: int = 3500) -> str:
    """
    Contexto normativo ligero y estable (sin parseo pesado de PDFs en runtime).
    Evita bloqueos durante generación.
    """
    texto = (
        "Ley 21/2013, de evaluación ambiental (BOE-A-2013-12913). "
        "Aplicar contenido mínimo del Estudio de Impacto Ambiental del Anexo VI: "
        "descripción del proyecto y alternativas, inventario ambiental, identificación y valoración de impactos, "
        "medidas preventivas/correctoras/compensatorias, programa de vigilancia y seguimiento, "
        "análisis de vulnerabilidad, evaluación de repercusiones sobre Red Natura 2000, "
        "resumen no técnico y referencias/normativa aplicable. "
        "Incluir coherencia con normativa autonómica y local aplicable al emplazamiento."
    )
    return texto[:max_length]


def _formatear_datos_para_prompt(datos: dict) -> str:
    """Convierte el diccionario de datos en texto legible para el prompt."""
    if not datos:
        return "No se han proporcionado datos."
    lineas = []
    for clave, valor in datos.items():
        if valor:
            lineas.append(f"- **{clave}**: {valor}")
    return "\n".join(lineas) if lineas else "No se han proporcionado datos."


def _nota_nave_existente(datos: dict) -> str:
    """Si el proyecto es en nave existente, devuelve instrucción para usar 'acondicionamiento' en lugar de 'fase de obra'."""
    if not datos:
        return ""
    # Soporta clave interna o etiqueta con "infraestructura"
    est = (
        (datos.get("estado_infraestructura") or "").strip()
        or next(
            (str(v).strip() for k, v in (datos or {}).items() if v and "infraestructura" in (k or "").lower()),
            "",
        )
    ).lower()
    if "nave" not in est and "existente" not in est:
        return ""
    return (
        "\n\n**IMPORTANTE - Estado de la infraestructura:** El proyecto se desarrolla en una nave ya existente. "
        "Debes redactar refiriéndote a 'fase de acondicionamiento' o 'acondicionamiento de la nave existente', "
        "NO a 'fase de obra' (no hay obra nueva ni movimientos de tierras). "
        "En vigilancia y medidas, usa siempre 'fase de acondicionamiento' en lugar de 'fase de obra'. "
        "**TABLAS Y MATRICES:** En todas las tablas (matriz de impactos, PVA, medidas) la primera fase debe llamarse obligatoriamente 'Fase de Acondicionamiento', nunca 'Obras/instalación'. "
        "No incluyas en las celdas 'residuos de construcción', 'movimientos de tierra' ni 'Emisión de polvo en obra'; sustituye por 'Limpieza y adaptación de interiores' o 'Acondicionamiento de la nave'."
    )


def _adjuntar_contexto_memoria(user: str, texto_memoria: Optional[str], limite_texto_memoria: int) -> str:
    """Añade el contexto de memorias al prompt. Fuente primaria: leer con detenimiento."""
    if texto_memoria and len(texto_memoria) > 500:
        texto_memoria_limitado = texto_memoria[:limite_texto_memoria]
        header = (
            "**MEMORIA TÉCNICA Y MEMORIA DE EXPLOTACIÓN** (lectura obligatoria — base para todo el contenido):\n"
            "Lee con detenimiento. Extrae actividad, procesos, equipos, LER, superficies y características EXACTAMENTE de aquí. "
            "No inventes nada que no conste.\n\n"
        )
        if len(texto_memoria) > limite_texto_memoria:
            user += (
                f"\n\n{header}Fragmento ({limite_texto_memoria} caracteres):\n{texto_memoria_limitado}..."
            )
        else:
            user += f"\n\n{header}{texto_memoria_limitado}"
    elif texto_memoria:
        user += (
            "\n\n**MEMORIA TÉCNICA Y MEMORIA DE EXPLOTACIÓN:**\n"
            f"{texto_memoria[:limite_texto_memoria]}"
        )
    return user


def _extraer_evidencias_nomenclatura(texto_memoria: Optional[str], max_chars: int = 1400) -> str:
    """Extrae frases clave de toda la memoria para fijar alcance real CAT vs nave satélite."""
    if not texto_memoria:
        return ""

    palabras_clave = [
        r"descontaminad",
        r"centro autorizado de tratamiento",
        r"\bcat\b",
        r"calle brezo",
        r"almacenamiento",
        r"preparaci[oó]n para la reutilizaci[oó]n",
        r"residuos no peligrosos",
        r"residuos met[aá]licos|chatarra|cobre|hierro|aluminio",
        r"instalaci[oó]n externa",
    ]
    patron = re.compile("|".join(palabras_clave), flags=re.IGNORECASE)
    lineas = [ln.strip() for ln in texto_memoria.splitlines() if ln.strip()]

    candidatos = []
    vistos = set()
    for ln in lineas:
        if not patron.search(ln):
            continue
        norm = re.sub(r"\s+", " ", ln.lower())
        if norm in vistos:
            continue
        vistos.add(norm)
        candidatos.append(ln)
        if len("\n".join(candidatos)) >= max_chars:
            break

    if not candidatos:
        return ""
    evidencia = "\n".join(f"- {ln}" for ln in candidatos)
    return evidencia[:max_chars].rstrip()


def _generar_capitulo_generico(
    titulo_capitulo: str,
    instrucciones: str,
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
    clave_indice: Optional[str] = None,
) -> str:
    contexto_normativa = _contexto_normativo_ligero(3500 if usar_contexto_completo else 1200)
    estructura_rayna = obtener_estructura_para_generador(clave_indice) if clave_indice else ""
    instrucciones_con_estructura = instrucciones
    if estructura_rayna:
        instrucciones_con_estructura = (
            f"{estructura_rayna}\n\n"
            "**IMPORTANTE:** Respeta la estructura anterior. Cada apartado debe aparecer como encabezado ## o ###. "
            "No omitas apartados; si algún subpunto no aplica al proyecto, indícalo brevemente.\n\n"
            f"{instrucciones}"
        )
    system = f"""Eres un redactor técnico senior de Estudios de Impacto Ambiental en España.

Tu tarea es redactar el capítulo "{titulo_capitulo}" de un informe EIA completo y profesional.

**NORMATIVA OFICIAL APLICABLE:**
{contexto_normativa[:2000] if contexto_normativa else "Ley 21/2013, de 9 de diciembre, de evaluación ambiental. Normativa autonómica y local aplicable."}

{CLEAN_SLATE_RULE}

{REGLA_ESTRICTA_NOMENCLATURA}

{REGLA_INDICE_BASE_RAYNA}

{REGLA_FIDELIDAD_MEMORIAS}

{REGLA_LER_ESTRICTO}

{REGLA_NORMATIVA_VIGENTE}

{ANTI_LEAKAGE_DIRECTIVE}

{PATRON_ND_CONF}

**REQUISITOS DE REDACCIÓN:**
1. Redacción técnica, formal, consistente y apta para tramitación administrativa.
2. Estructura en Markdown con encabezados ## y ### siguiendo la estructura del índice cuando se indique.
3. Incluir apartados, tablas y criterios de evaluación cuando aplique.
4. Cuando falte un dato crítico del procedimiento o de seguridad ambiental, aplica el patrón N/D (Confianza X) + \"Cómo obtenerlo\" según se describe arriba; para datos menores puedes utilizar redacción neutra administrativa del tipo \"pendiente de acreditación documental\".
5. Mantener coherencia con los demás capítulos del EIA.
6. No incluir coletillas de cierre tipo "Fin del capítulo".
7. No dejar frases ni tablas incompletas; cerrar siempre el contenido.

**INSTRUCCIONES ESPECÍFICAS DEL CAPÍTULO:**
{instrucciones_con_estructura}
"""
    user = f"""Datos extraídos del cliente:

{_formatear_datos_para_prompt(datos)}
"""
    user = _adjuntar_contexto_memoria(user, texto_memoria, limite_texto_memoria)
    evidencias_nomenclatura = _extraer_evidencias_nomenclatura(texto_memoria)
    if evidencias_nomenclatura:
        user += (
            "\n\nEvidencias críticas de nomenclatura y alcance (extraídas literalmente de la Memoria Técnica):\n"
            f"{evidencias_nomenclatura}"
        )
    return _llamar_gpt(system, user, model=model)


def generar_descripcion_proyecto(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """
    Genera el capítulo 'Descripción del Proyecto' del Mega Informe EIA.

    Args:
        datos: Diccionario con los datos extraídos (nombre_promotor, ubicacion_proyecto, etc.)
        texto_memoria: Texto opcional extraído de la Memoria Técnica para contexto adicional

    Returns:
        Texto en formato Markdown
    """
    # Contexto normativo ligero (estable, sin parseo pesado en runtime)
    contexto_normativa = _contexto_normativo_ligero(3500 if usar_contexto_completo else 1200)
    estructura_rayna = obtener_estructura_para_generador("descripcion")
    
    system = f"""Eres un redactor técnico especializado en Estudios de Impacto Ambiental en España con amplia experiencia en la redacción de Documentos Ambientales para **EIA simplificada** que pasan validación administrativa estricta.

Tu tarea es redactar el capítulo "Descripción del Proyecto" de un Documento Ambiental / Mega Informe EIA siguiendo los más altos estándares profesionales y la normativa oficial vigente, en coherencia con un procedimiento de EIA simplificada salvo que el expediente indique expresamente otra cosa.

{estructura_rayna + chr(10) + chr(10) if estructura_rayna else ""}**NORMATIVA OFICIAL APLICABLE:**
{contexto_normativa[:2000] if contexto_normativa else "Ley 21/2013, de 9 de diciembre, de evaluación ambiental (BOE-A-2013-12913). Normativa autonómica y local aplicable."}

{CLEAN_SLATE_RULE}

{REGLA_ESTRICTA_NOMENCLATURA}

{REGLA_INDICE_BASE_RAYNA}

{REGLA_FIDELIDAD_MEMORIAS}

{REGLA_LER_ESTRICTO}

{REGLA_NORMATIVA_VIGENTE}

{ANTI_LEAKAGE_DIRECTIVE}

**REFERENCIA DE ESTILO Y TONO** (Ejemplo profesional aprobado):
{EJEMPLO_DESCRIPCION}

**INSTRUCCIONES CRÍTICAS:**
1. El texto DEBE ser EXTENSO, DETALLADO y PROFESIONAL. Mínimo 2000-3000 palabras.
2. Usa lenguaje técnico formal apropiado para documentos administrativos oficiales.
3. Estructura el contenido con encabezados ## y ### siguiendo OBLIGATORIAMENTE la estructura del índice Rayna indicada arriba y la referencia de estilo.
4. Incluye TODAS estas secciones obligatorias:
   - Introducción y marco legal básico del proyecto (tipo de procedimiento ambiental, referencia a EIA simplificada cuando aplique).
   - Localización precisa (coordenadas, referencia catastral, municipio, provincia)
   - Fases del proyecto (adecuación/implantación, funcionamiento y cese/desmantelamiento), usando \"Fase de Acondicionamiento\" cuando el proyecto se desarrolla en nave existente según los datos facilitados.
   - Descripción técnica detallada de procesos reales (recepción, pesaje, descarga, preclasificación, clasificación, corte/compactación, trituración/cribado/separación, aspiración/filtrado, almacenamiento temporal, expedición), sin inventar operaciones no documentadas.
   - Maquinaria y equipos principales (báscula, prensas, cizallas, molinos/cribas, líneas de trituración, sistemas de aspiración y filtros, compresores, etc.), incluyendo referencias a potencia nominal cuando consten.
   - Superficies y dimensiones (parcela, nave, superficies útiles, etc.), explicando de forma neutra las diferencias entre superficies catastrales y de proyecto cuando existan.
   - Consumos (agua, energía, materias primas) con carácter estimado cuando proceda.
   - Residuos admitidos y gestionados (utilizando **literalmente** los códigos LER disponibles en los datos, sin reinterpretarlos), explicando de forma clara las fracciones metálicas y otras fracciones no peligrosas gestionadas.
   - Operaciones de tratamiento de residuos (clasificación/separación, tratamiento mecánico, almacenamiento asociado), pudiendo referirse a códigos R de la Ley 7/2022 (por ejemplo, R1201, R1203, R13) cuando la información disponible lo justifique, pero sin inventar operaciones no acreditadas.
   - Residuos generados por la propia actividad (incluidos los peligrosos internos, como absorbentes, trapos, EPI, etc.) y su gestión.
   - Medidas preventivas y correctoras principales ligadas al diseño (nave cerrada, aspiración y filtrado, PCI, housekeeping, orden y limpieza, etc.).
5. Cuando falte algún dato crítico (por ejemplo, potencia nominal de un equipo clave, caudal de aspiración, esquema de pluviales, compatibilidad urbanística), utiliza el patrón N/D (Confianza X) + \"Cómo obtenerlo\" de forma breve en el lugar adecuado del texto.
6. El output DEBE ser exclusivamente en formato Markdown bien estructurado.
7. Cita normativa relevante cuando sea apropiado (Ley 21/2013, normativa autonómica).
8. Sé exhaustivo y detallado: este documento debe pasar validación administrativa estricta.
9. La referencia de estilo NO puede contradecir la memoria real del proyecto: prioriza siempre la actividad y alcance documentados por el promotor."""

    user = f"""Datos extraídos del cliente (Memoria Técnica):

{_formatear_datos_para_prompt(datos)}
"""
    user += _nota_nave_existente(datos)
    user = _adjuntar_contexto_memoria(user, texto_memoria, limite_texto_memoria)

    evidencias_nomenclatura = _extraer_evidencias_nomenclatura(texto_memoria)
    if evidencias_nomenclatura:
        user += (
            "\n\nEvidencias críticas de nomenclatura y alcance (extraídas literalmente de la Memoria Técnica):\n"
            f"{evidencias_nomenclatura}"
        )

    return _llamar_gpt(system, user, model=model)


def generar_inventario(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """
    Genera el capítulo 'Inventario Ambiental' del Mega Informe EIA.

    Args:
        datos: Diccionario con los datos extraídos
        texto_memoria: Texto opcional de la Memoria Técnica

    Returns:
        Texto en formato Markdown
    """
    # Contexto normativo ligero (estable, sin parseo pesado en runtime)
    contexto_normativa = _contexto_normativo_ligero(3500 if usar_contexto_completo else 1200)
    estructura_rayna = obtener_estructura_para_generador("inventario")
    
    system = f"""Eres un redactor técnico especializado en Estudios de Impacto Ambiental en España con amplia experiencia en inventarios ambientales exhaustivos.

Tu tarea es redactar el capítulo "Inventario Ambiental" (Descripción de los aspectos medioambientales que pueden verse afectados y diagnóstico de factores ambientales) de un Documento Ambiental EIA siguiendo los más altos estándares profesionales y la normativa oficial vigente.

{estructura_rayna + chr(10) + chr(10) if estructura_rayna else ""}**NORMATIVA OFICIAL APLICABLE:**
{contexto_normativa[:2000] if contexto_normativa else "Ley 21/2013, de 9 de diciembre, de evaluación ambiental (BOE-A-2013-12913). Normativa autonómica y local aplicable."}

{CLEAN_SLATE_RULE}

{REGLA_ESTRICTA_NOMENCLATURA}

{REGLA_INDICE_BASE_RAYNA}

{REGLA_FIDELIDAD_MEMORIAS}

{REGLA_LER_ESTRICTO}

{REGLA_NORMATIVA_VIGENTE}

{ANTI_LEAKAGE_DIRECTIVE}

**REFERENCIA DE ESTILO Y TONO** (Ejemplo profesional aprobado):
{EJEMPLO_INVENTARIO}

**INSTRUCCIONES CRÍTICAS:**
1. El texto DEBE ser MUY EXTENSO y DETALLADO. Mínimo 3000-4000 palabras.
2. Incluye TODOS estos apartados obligatorios (aunque algunos puedan ser breves):
   - **Población**: Demografía, núcleos poblacionales cercanos, distancias, usos del suelo, receptores sensibles
   - **Vegetación y flora**: Especies presentes, comunidades vegetales, especies protegidas, hábitats de interés comunitario
   - **Fauna**: Especies presentes, especies protegidas, corredores ecológicos, migraciones
   - **Aire y calidad atmosférica**: Condiciones meteorológicas, calidad del aire, emisiones existentes
   - **Agua**: Recursos hídricos, acuíferos, cursos de agua, calidad, usos
   - **Clima**: Características climáticas, régimen de precipitaciones, temperaturas, vientos
   - **Suelo**: Características edafológicas, usos del suelo, contaminación existente
   - **Paisaje**: Caracterización paisajística, unidades de paisaje, elementos singulares
   - **Biodiversidad**: Valores ecológicos, conectividad, corredores
   - **Red Natura 2000**: ZEC, ZEPA cercanas, distancias, afecciones potenciales
   - **Patrimonio cultural**: Bienes de interés cultural, yacimientos arqueológicos, patrimonio etnográfico
   - **Geología y geomorfología**: Características geológicas, riesgos geológicos
3. Para cada apartado, incluye: caracterización actual, metodología de estudio, resultados, conclusiones.
4. Cita fuentes oficiales cuando sea posible (AEMET, IDE, Catastro, etc.).
5. El output DEBE ser exclusivamente en formato Markdown bien estructurado.
6. Sé exhaustivo: este inventario es la base para la evaluación de impactos."""

    user = f"""Datos extraídos del cliente:

{_formatear_datos_para_prompt(datos)}
"""
    user = _adjuntar_contexto_memoria(user, texto_memoria, limite_texto_memoria)

    evidencias_nomenclatura = _extraer_evidencias_nomenclatura(texto_memoria)
    if evidencias_nomenclatura:
        user += (
            "\n\nEvidencias críticas de alcance (extraídas literalmente del expediente):\n"
            f"{evidencias_nomenclatura}"
        )

    return _llamar_gpt(system, user, model=model)


def generar_impactos(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """
    Genera el capítulo 'Identificación y Evaluación de Impactos' del Mega Informe EIA.

    Args:
        datos: Diccionario con los datos extraídos
        texto_memoria: Texto opcional de la Memoria Técnica

    Returns:
        Texto en formato Markdown
    """
    # Contexto normativo ligero (estable, sin parseo pesado en runtime)
    contexto_normativa = _contexto_normativo_ligero(3500 if usar_contexto_completo else 1200)
    estructura_rayna = obtener_estructura_para_generador("impactos")
    
    system = f"""Eres un redactor técnico especializado en Estudios de Impacto Ambiental en España con amplia experiencia en evaluación de impactos ambientales mediante metodologías reconocidas (incluyendo enfoques tipo Conesa).

Tu tarea es redactar el capítulo "Descripción, Identificación y Evaluación de Impactos" de un Documento Ambiental EIA siguiendo los más altos estándares profesionales y la normativa oficial vigente, en coherencia con un procedimiento de EIA simplificada cuando aplique.

{estructura_rayna + chr(10) + chr(10) if estructura_rayna else ""}**NORMATIVA OFICIAL APLICABLE:**
{contexto_normativa[:2000] if contexto_normativa else "Ley 21/2013, de 9 de diciembre, de evaluación ambiental (BOE-A-2013-12913). Normativa autonómica y local aplicable."}

{CLEAN_SLATE_RULE}

{REGLA_ESTRICTA_NOMENCLATURA}

{REGLA_INDICE_BASE_RAYNA}

{REGLA_FIDELIDAD_MEMORIAS}

{REGLA_LER_ESTRICTO}

{REGLA_NORMATIVA_VIGENTE}

{ANTI_LEAKAGE_DIRECTIVE}

**REFERENCIA DE ESTILO Y TONO** (Ejemplo profesional aprobado):
{EJEMPLO_IMPACTOS}

**INSTRUCCIONES CRÍTICAS:**
1. El texto DEBE ser MUY EXTENSO y DETALLADO. Mínimo 3000-4000 palabras.
2. Evalúa impactos por **FASE del proyecto** (Fase de Acondicionamiento / Implantación, Fase de Funcionamiento, Fase de Cese/Desmantelamiento) y por **FACTOR AMBIENTAL** (aire, ruido, suelo, aguas superficiales/subterráneas y pluviales, biodiversidad/ENP, paisaje, socioeconomía/salud humana, patrimonio cultural, otros factores relevantes).
3. Utiliza un enfoque metodológico explícito **tipo Conesa**, definiendo para cada impacto los atributos clave, al menos:
   - signo (positivo/negativo),
   - intensidad/magnitud,
   - extensión/área afectada,
   - momento de aparición,
   - persistencia/duración,
   - reversibilidad/recuperabilidad,
   - carácter sinérgico o acumulativo,
   - periodicidad,
   - valoración final (Compatible / Moderado / Severo / Crítico, o escala equivalente razonada),
   - justificación sintética de la valoración.
4. Para CADA impacto significativo identificado, incluye en el texto:
   - descripción clara de la acción que lo origina (por ejemplo, trituración de cable/cobre, corte/compactación, circulación de vehículos internos, almacenamiento temporal, emergencias),
   - descripción del receptor o factor afectado,
   - caracterización según los atributos indicados,
   - valoración antes de medidas, medidas relevantes asociadas y valoración tras medidas.
5. Incluye **una matriz de impactos resumida en formato tabla** (acciones × factores), que servirá como índice para las fichas detalladas del Anejo de impactos. Indica en el texto que las fichas tipo Conesa (al menos para polvo, ruido, pluviales, suelo/derrames e incendio/accidentes) se desarrollan en el Anejo técnico correspondiente.
6. Relaciona siempre los impactos con las medidas y con el Programa de Vigilancia Ambiental (PVA), de forma que los principales impactos evaluados tengan indicadores y controles asociados en el capítulo de PVA.
7. Cuando falte información importante para valorar un impacto (por ejemplo, datos de calidad de aire inicial, niveles acústicos de fondo, esquema de pluviales, distancias a receptores, afección a RN2000), utiliza el patrón N/D (Confianza X) + \"Cómo obtenerlo\" en la descripción o justificación de ese impacto.
8. Utiliza terminología normativa oficial (Ley 21/2013, normativa autonómica y local aplicable).
9. El output DEBE ser exclusivamente en formato Markdown bien estructurado."""

    user = f"""Datos extraídos del cliente:

{_formatear_datos_para_prompt(datos)}
"""
    user += _nota_nave_existente(datos)
    user = _adjuntar_contexto_memoria(user, texto_memoria, limite_texto_memoria)

    evidencias_nomenclatura = _extraer_evidencias_nomenclatura(texto_memoria)
    if evidencias_nomenclatura:
        user += (
            "\n\nEvidencias críticas de alcance (extraídas literalmente del expediente):\n"
            f"{evidencias_nomenclatura}"
        )

    return _llamar_gpt(system, user, model=model)


def generar_pva(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """
    Genera el capítulo 'Programa de Vigilancia Ambiental' (PVA) del Mega Informe EIA.

    Args:
        datos: Diccionario con los datos extraídos
        texto_memoria: Texto opcional de la Memoria Técnica

    Returns:
        Texto en formato Markdown
    """
    # Contexto normativo ligero (estable, sin parseo pesado en runtime)
    contexto_normativa = _contexto_normativo_ligero(3500 if usar_contexto_completo else 1200)
    estructura_rayna = obtener_estructura_para_generador("pva")
    
    system = f"""Eres un redactor técnico especializado en Estudios de Impacto Ambiental en España con amplia experiencia en Programas de Vigilancia Ambiental.

Tu tarea es redactar el capítulo "Programa de Vigilancia Ambiental" (PVA) de un Documento Ambiental EIA siguiendo los más altos estándares profesionales y la normativa oficial vigente, asegurando la trazabilidad entre impactos, medidas y seguimiento.

{estructura_rayna + chr(10) + chr(10) if estructura_rayna else ""}**NORMATIVA OFICIAL APLICABLE:**
{contexto_normativa[:2000] if contexto_normativa else "Ley 21/2013, de 9 de diciembre, de evaluación ambiental (BOE-A-2013-12913). Normativa autonómica y local aplicable."}

{CLEAN_SLATE_RULE}

{REGLA_ESTRICTA_NOMENCLATURA}

{REGLA_INDICE_BASE_RAYNA}

{REGLA_FIDELIDAD_MEMORIAS}

{REGLA_LER_ESTRICTO}

{REGLA_NORMATIVA_VIGENTE}

{ANTI_LEAKAGE_DIRECTIVE}

**REFERENCIA DE ESTILO Y TONO** (Ejemplo profesional aprobado):
{EJEMPLO_PVA}

**INSTRUCCIONES CRÍTICAS:**
1. El texto DEBE ser EXTENSO y DETALLADO. Mínimo 2000-3000 palabras.
2. Incluye TODOS estos elementos obligatorios:
   - Objetivos del PVA
   - Metodología de vigilancia por factor ambiental
   - Parámetros a medir/controlar para los impactos principales (polvo/partículas, ruido, suelos/derrames, aguas/pluviales, residuos, incendios/accidentes, otros que procedan)
   - Frecuencia de controles
   - Puntos de muestreo/control
   - Métodos de medición/análisis
   - Criterios de evaluación y valores límite o criterios de aceptación
   - Protocolos de actuación en caso de incumplimiento
   - Responsabilidades y personal cualificado
   - Cronograma de ejecución
   - Informes de seguimiento
3. Organiza el PVA por **ETAPAS** coherentes con el capítulo de impactos: Fase de Acondicionamiento / Implantación, Fase de Funcionamiento y Fase de Cese/Desmantelamiento (evita hablar de \"obra/instalación\" en naves existentes).
4. Organiza el PVA por **FACTORES AMBIENTALES** clave: al menos aire/polvo, ruido, suelo y derrames, aguas/pluviales, residuos, incendios/PCI, biodiversidad/ENP (cuando proceda), paisaje/socioeconomía y patrimonio cultural.
5. Incluye una tabla principal de PVA con, como mínimo, las columnas: `Etapa, Indicador, Método, Frecuencia, Umbral o criterio de aceptación, Acción correctora, Registro`, asegurando que cada indicador se vincule claramente con uno o varios impactos y medidas descritos en los capítulos anteriores.
6. Define indicadores operativos y medibles (por ejemplo, polvo visible fuera de la nave, ΔP en filtros, número de derrames gestionados, resultados de mediciones acústicas, correcta gestión de residuos peligrosos propios, simulacros de emergencia realizados, etc.) y asocia a cada uno su método de medida y frecuencia.
7. Cuando falte información clave para definir umbrales o criterios (por ejemplo, valores guía de ruido en la zona, exigencias de CAPCA, requerimientos de la autoridad ambiental), utiliza el patrón N/D (Confianza X) + \"Cómo obtenerlo\" junto al campo correspondiente, manteniendo la posibilidad de actualizar el PVA en fases posteriores.
8. El output DEBE ser exclusivamente en formato Markdown bien estructurado y debe ser **ejecutable**: un técnico externo debería poder implementar el PVA a partir de las tablas y descripciones generadas."""

    user = f"""Datos extraídos del cliente:

{_formatear_datos_para_prompt(datos)}
"""
    user += _nota_nave_existente(datos)
    user = _adjuntar_contexto_memoria(user, texto_memoria, limite_texto_memoria)

    evidencias_nomenclatura = _extraer_evidencias_nomenclatura(texto_memoria)
    if evidencias_nomenclatura:
        user += (
            "\n\nEvidencias críticas de alcance (extraídas literalmente del expediente):\n"
            f"{evidencias_nomenclatura}"
        )

    return _llamar_gpt(system, user, model=model)


def generar_resumen_ejecutivo(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    instrucciones = """
- Redactar un **Documento Ambiental – Resumen Ejecutivo** orientado a **Evaluación de Impacto Ambiental simplificada** (Ley 21/2013, arts. 45–47), no a EIA ordinaria.
- Incluir un bloque inicial de **Objeto y alcance** del Documento Ambiental (promotor, título, actividad, ubicación, tipo de residuos y operaciones principales).
- Explicar el **encaje y tramitación**: indicar expresamente que se sigue el procedimiento de EIA simplificada (art. 45: contenido del Documento Ambiental; art. 46: consultas; art. 47: Informe de Impacto Ambiental) y el encaje genérico en los anexos (por ejemplo, Anexo II grupo correspondiente para instalaciones de residuos), evitando describir trámites propios de EIA ordinaria salvo que el expediente lo indique de forma literal.
- Sintetizar los **principales impactos potenciales** (aire/polvo, ruido, suelos/derrames, aguas/pluviales, biodiversidad/ENP, paisaje/socioeconomía, patrimonio, riesgos/accidentes) y las **medidas clave** asociadas, dejando claro qué impactos quedan como residuales tras medidas.
- Incluir una **Conclusión ejecutiva para la Administración** que resuma la viabilidad ambiental condicionada del proyecto en el marco de la EIA simplificada, señalando que el detalle metodológico y las fichas de impactos se desarrollan en los capítulos específicos y anexos.
- Cuando falte algún dato crítico (p. ej. órgano ambiental, compatibilidad urbanística, potencia de equipos clave, esquema de pluviales, distancias a receptores, afección a RN2000), utiliza el patrón N/D (Confianza X) + \"Cómo obtenerlo\" de forma muy breve en el resumen.
- Extensión objetivo: 900-1500 palabras.
"""
    return _generar_capitulo_generico(
        "Resumen Ejecutivo",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="resumen_ejecutivo",
    )


def generar_marco_legal_administrativo(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    instrucciones = """
- Desarrollar el **marco legal estatal, autonómico y local** aplicable al proyecto, con especial atención a:
  - Ley 21/2013, de evaluación ambiental (incluyendo referencias a los arts. 45–47 cuando el procedimiento sea de **EIA simplificada**).
  - Anexos de la Ley 21/2013: identificar el encaje genérico del proyecto en el Anexo correspondiente (por ejemplo, Anexo II, grupo relativo a instalaciones de gestión/valorización de residuos), evitando afirmar inclusión en Anexo I salvo evidencia documental.
  - Ley 7/2022, de residuos y suelos contaminados para una economía circular (gestión de residuos, operaciones R, obligaciones del gestor).
  - Normativa sectorial relevante: residuos (RD 553/2020 traslados, reglamentos autonómicos), aguas, atmósfera/emisiones, ruido, suelos contaminados, prevención y control integrados de la contaminación (AAI/IED cuando proceda).
  - Planeamiento urbanístico y ordenanzas municipales aplicables a la nave/parcela (uso, compatibilidad, condiciones).
- Describir con claridad **órgano sustantivo** y **órgano ambiental** responsables del procedimiento de EIA simplificada, utilizando N/D (Confianza X) + \"Cómo obtenerlo\" cuando el expediente no identifique expresamente la autoridad competente o cuando haya duda razonable.
- Explicar el **procedimiento de EIA simplificada** aplicable al caso: presentación de Documento Ambiental (art. 45), fase de consultas (art. 46) e Informe de Impacto Ambiental (art. 47), indicando que sólo se hablará de EIA ordinaria (EsIA completo, información pública, etc.) si el expediente o la normativa aplicable lo determinan expresamente.
- Incluir una tabla \"Norma / Ámbito / Requisito principal / Estado de cumplimiento\" en la que:
  - Se recojan las normas más importantes (Ley 21/2013, Ley 7/2022, normativa autonómica, ordenanzas municipales, etc.).
  - El estado de cumplimiento use términos administrativos (Cumple / Pendiente / No aplica), pudiendo recurrir a N/D (Confianza X) + \"Cómo obtenerlo\" cuando falte acreditación documental concreta.
- Mantener la redacción en términos genéricos (sin citar nombres de proyectos anteriores), pero adaptando el encaje a las características reales del proyecto y al perfil operativo detectado (planta de residuos, no-CAT, nave existente, etc.).
- Extensión objetivo: 1500-2500 palabras.
"""
    return _generar_capitulo_generico(
        "Marco Legal y Administrativo",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="marco_legal_admin",
    )


def generar_alternativas(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    instrucciones = """
- Describir y comparar alternativa 0, alternativas de emplazamiento y alternativas tecnológicas/de proceso.
- Evaluar criterios ambientales, técnicos, económicos y de compatibilidad urbanística.
- Justificar la alternativa seleccionada con razonamiento multicriterio transparente.
- Incluir tabla comparativa de alternativas y una sección de incertidumbres.
- Extensión objetivo: 1400-2200 palabras.
"""
    return _generar_capitulo_generico(
        "Análisis de Alternativas",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="alternativas",
    )


def generar_medidas(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    instrucciones = """
- Definir medidas preventivas, correctoras y compensatorias por fase del proyecto, utilizando las fases:
  - **Fase de Acondicionamiento / Implantación** (especialmente cuando el proyecto se desarrolla en nave existente),
  - Fase de Explotación o Funcionamiento,
  - Fase de Cese / Desmantelamiento.
- Organizar las medidas por **factor ambiental** y ámbito crítico, como mínimo:
  - Aire / polvo y partículas (especialmente asociadas a trituración, cribado, tratamiento de cable/cobre y manipulación de fracción ligera).
  - Ruido y vibraciones (molinos, cribas, ventilación, equipos móviles), incluyendo referencia a naves cerradas, horarios y campañas acústicas.
  - Suelo y derrames (solera, contención, kits de derrames, gestión de residuos peligrosos propios).
  - Aguas y pluviales (escorrentías, posibles zonas exteriores, red de drenaje, prohibición de vertidos contaminados).
  - Incendio y emergencias (PCI, housekeeping de polvo y fracción ligera, simulacros).
  - Residuos (trazabilidad, almacenamiento temporal, compatibilidad con LER admitidos, gestión de RP internos).
- Relacionar cada medida con:
  - el **impacto objetivo** (tal y como se ha descrito en el capítulo de impactos),
  - el **indicador de eficacia** y el tipo de seguimiento previsto (que deberá aparecer en el PVA),
  - la fase del proyecto en la que aplica.
- Añadir, cuando sea posible, responsables, plazos de implantación y tipo de **verificación documental** (planos, certificados, partes de mantenimiento, informes de medición, etc.).
- Incluir al menos una tabla tipo \"Impacto / Medida / Fase / Responsable / Indicador / Frecuencia\", asegurando que los impactos principales (polvo, ruido, suelo, pluviales, incendios, residuos) tienen medidas claras y medibles.
- Cuando falte alguna justificación técnica clave (por ejemplo, certificación de solera impermeable, esquema de drenaje de pluviales, ficha del sistema de aspiración/filtros, clasificación CAPCA/AAI), utiliza el patrón N/D (Confianza X) + \"Cómo obtenerlo\" en la medida correspondiente.
- Extensión objetivo: 1500-2500 palabras.
"""
    instrucciones += _nota_nave_existente(datos)
    return _generar_capitulo_generico(
        "Medidas Preventivas, Correctoras y Compensatorias",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="medidas",
    )


def generar_conclusiones(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    instrucciones = """
- Presentar conclusiones técnicas del Documento Ambiental y un pronunciamiento claro sobre la **viabilidad ambiental condicionada** del proyecto en el marco de la **EIA simplificada** (Ley 21/2013).
- Resumir los impactos residuales tras la aplicación de medidas (por factores ambientales) y destacar los requisitos críticos para el seguimiento y el PVA.
- Incluir recomendaciones operativas para el cumplimiento durante la explotación (housekeeping, mantenimiento, control documental, actualización de PVA, etc.).
- Cerrar con un listado de **condicionantes clave** a trasladar a la resolución ambiental (por ejemplo: implementación efectiva de determinadas medidas, aportación de certificados/estudios complementarios, ejecución del PVA y campañas de medición específicas).
- Añadir una tabla de correspondencia entre los requisitos del **art. 45.1 de la Ley 21/2013** y los capítulos del Documento Ambiental, con al menos las columnas: `Requisito art. 45.1` y `Dónde se atiende en el Documento Ambiental`. Esta tabla debe ser genérica (no dependiente de un proyecto concreto) y hacer referencia a capítulos/secciones generados por la propia herramienta (Descripción, Localización, Alternativas, Inventario, Impactos, Medidas, PVA, Conclusiones, Anexos).
- Cuando algún requisito del art. 45.1 no pueda considerarse plenamente cubierto por falta de datos (por ejemplo, vulnerabilidad frente a ciertos riesgos no analizada, incompatibilidad urbanística pendiente, carencias en inventario o en afección a RN2000), indícalo de forma neutra y utiliza el patrón N/D (Confianza X) + \"Cómo obtenerlo\" en la descripción asociada.
- Extensión objetivo: 900-1600 palabras.
"""
    return _generar_capitulo_generico(
        "Conclusiones",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="conclusiones",
    )


def generar_triaje(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """Genera BLOQUE 0 — Triaje y encaje administrativo (Índice Rayna)."""
    instrucciones = """
- Desarrollar el triaje y encaje administrativo del proyecto en EIA simplificada.
- Incluir objetivo del triaje, resumen de módulos activados (procedimiento, anexos aplicables) y pendientes documentales (N/D).
- Extensión objetivo: 400-800 palabras.
"""
    return _generar_capitulo_generico(
        "BLOQUE 0 — Triaje y encaje administrativo",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="triaje",
    )


def generar_vulnerabilidad(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """Genera BLOQUE G — Vulnerabilidad (accidentes y catástrofes) (Índice Rayna)."""
    instrucciones = """
- Evaluar la vulnerabilidad del proyecto frente a accidentes y catástrofes (incendios, derrames, eventos extremos).
- Incluir escenarios considerados y matriz simple probabilidad–consecuencia.
- Extensión objetivo: 500-1000 palabras.
"""
    return _generar_capitulo_generico(
        "BLOQUE G — Vulnerabilidad del proyecto (accidentes y catástrofes)",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="vulnerabilidad",
    )


def generar_red_natura(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """Genera BLOQUE H — Evaluación específica Red Natura 2000 (Índice Rayna)."""
    instrucciones = """
- Desarrollar la evaluación específica de afección a Red Natura 2000 (RN2000, ZEPA, ZEC, LIC).
- Incluir contexto normativo, metodología, resultados preliminares, validación cartográfica y conclusiones.
- Usar N/D (Confianza X) + "Cómo obtenerlo" cuando falten distancias o datos cartográficos.
- Extensión objetivo: 600-1200 palabras.
"""
    return _generar_capitulo_generico(
        "BLOQUE H — Evaluación específica Red Natura 2000",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="red_natura",
    )


def generar_resumen_no_tecnico(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """Genera BLOQUE J — Resumen no técnico (Índice Rayna)."""
    instrucciones = """
- Redactar un resumen no técnico para público no especializado.
- Incluir descripción del proyecto, impactos potenciales, medidas de mitigación y PVA, comprobaciones pendientes y conclusión.
- Lenguaje accesible, sin jerga técnica excesiva.
- Extensión objetivo: 500-900 palabras.
"""
    return _generar_capitulo_generico(
        "BLOQUE J — Resumen no técnico",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="resumen_no_tecnico",
    )


def generar_referencias(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    """Genera Referencias Bibliográficas (Índice Rayna)."""
    instrucciones = """
- Elaborar el bloque de referencias bibliográficas: normativa citada, documentación técnica aportada y fuentes oficiales recomendadas para pendientes.
- Formato consistente (autor, año, título, fuente).
- Extensión objetivo: 300-600 palabras.
"""
    return _generar_capitulo_generico(
        "Referencias Bibliográficas",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="referencias",
    )


def generar_anexos_tecnicos(
    datos: dict,
    texto_memoria: Optional[str] = None,
    usar_contexto_completo: bool = True,
    limite_texto_memoria: int = 8000,
    model: str = "gpt-4o",
) -> str:
    instrucciones = """
- Crear un índice técnico de anexos y su contenido esperado, alineado con la estructura de un Documento Ambiental para EIA simplificada.
- Incluir, como mínimo, los siguientes anexos genéricos (adaptables a cada proyecto):
  - **Anejo 1. Impactos**: Matriz completa de impactos (acciones × factores) y fichas detalladas tipo Conesa para los impactos más relevantes (polvo, ruido, pluviales, suelos/derrames, incendios/accidentes, otros que procedan).
  - **Anejo 2. Cartografía temática**: capturas de visores oficiales (Catastro, planeamiento urbanístico, RN2000/ENP, SNCZI/inundabilidad, receptores sensibles, hidrología, etc.) con fecha de consulta, escala y fuente.
  - **Anejo 3. Justificaciones técnicas y estudios complementarios**: documentación de apoyo sobre ruido, emisiones atmosféricas, pluviales/vertidos, suelos, PCI, caracterización de residuos, etc.
  - **Anejo 4. Programa de Vigilancia Ambiental (PVA) y formatos de registro**: modelos de partes diarios/semanales/mensuales, actas de mediciones, actas de simulacro, etc.
  - **Anejo 5. Presupuesto de medidas y PVA**: estimación de costes de implementación de medidas y del propio PVA (permitiendo N/D (Confianza X) + \"Cómo obtenerlo\" cuando falten datos económicos concretos).
- Para cada anexo, describir: objetivo, contenido del anejo (tablas, planos, fichas, informes) y trazabilidad de fuentes (fuentes oficiales para cartografía, normativa y datos ambientales). Evitar frases de plantilla como "contenido mínimo obligatorio" o "formato recomendado"; redactar como expediente final.
- Incluir un bloque de \"Fuentes oficiales consultadas\" (por ejemplo, Catastro, IDE autonómica, AEMET, visores ambientales autonómicos, SNCZI, RN2000, inventarios de biodiversidad y patrimonio, etc.) y criterios de actualización (revisiones periódicas, actualización en caso de cambios normativos o de planeamiento).
- Extensión objetivo: 800-1400 palabras.
"""
    return _generar_capitulo_generico(
        "Anexos Técnicos",
        instrucciones,
        datos,
        texto_memoria,
        usar_contexto_completo,
        limite_texto_memoria,
        model,
        clave_indice="anexos_tecnicos",
    )
