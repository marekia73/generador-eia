"""
Persistencia de archivos con soporte multi-proyecto.
"""

import json
import shutil
from pathlib import Path
from typing import List, Optional


CARPETA_PROYECTOS = Path("archivos_proyecto")
CARPETA_REFERENCIAS = Path("docs_referencia")
PROYECTO_DEFAULT = "proyecto_default"


def _slug(nombre: str) -> str:
    limpio = "".join(c for c in (nombre or "").strip() if c.isalnum() or c in "._- ")
    limpio = limpio.replace(" ", "_")
    return limpio or PROYECTO_DEFAULT


def _raiz_proyecto(nombre_proyecto: Optional[str] = None) -> Path:
    return CARPETA_PROYECTOS / _slug(nombre_proyecto or PROYECTO_DEFAULT)


def carpetas_proyecto(nombre_proyecto: Optional[str] = None) -> dict:
    raiz = _raiz_proyecto(nombre_proyecto)
    return {
        "raiz": raiz,
        "memorias": raiz / "memorias",
        "documentos_administrativos": raiz / "documentos_administrativos",
        "imagenes": raiz / "imagenes",
        "estado": raiz / "estado_proyecto.json",
    }


def inicializar_carpetas(nombre_proyecto: Optional[str] = None):
    rutas = carpetas_proyecto(nombre_proyecto)
    rutas["memorias"].mkdir(parents=True, exist_ok=True)
    rutas["documentos_administrativos"].mkdir(parents=True, exist_ok=True)
    rutas["imagenes"].mkdir(parents=True, exist_ok=True)
    CARPETA_REFERENCIAS.mkdir(parents=True, exist_ok=True)


def listar_proyectos() -> List[str]:
    CARPETA_PROYECTOS.mkdir(parents=True, exist_ok=True)
    return sorted([p.name for p in CARPETA_PROYECTOS.iterdir() if p.is_dir()])


def crear_proyecto(nombre_proyecto: str) -> str:
    nombre = _slug(nombre_proyecto)
    inicializar_carpetas(nombre)
    return nombre


def eliminar_proyecto(nombre_proyecto: str) -> bool:
    ruta = _raiz_proyecto(nombre_proyecto)
    if ruta.exists():
        shutil.rmtree(ruta)
        return True
    return False


def guardar_archivo_subido(
    archivo,
    carpeta: Path,
    nombre_archivo: Optional[str] = None,
) -> Path:
    if nombre_archivo is None:
        nombre_archivo = getattr(archivo, "name", "archivo.bin")
    nombre_archivo = _slug(nombre_archivo)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta_destino = carpeta / nombre_archivo
    with open(ruta_destino, "wb") as f:
        archivo.seek(0)
        shutil.copyfileobj(archivo, f)
    return ruta_destino


def guardar_bytes_en_imagenes(data: bytes, nombre: str, nombre_proyecto: Optional[str] = None) -> Optional[Path]:
    if not data:
        return None
    inicializar_carpetas(nombre_proyecto)
    ruta = carpetas_proyecto(nombre_proyecto)["imagenes"] / _slug(nombre)
    with open(ruta, "wb") as f:
        f.write(data)
    return ruta


def guardar_memorias(memorias: List, nombre_proyecto: Optional[str] = None) -> List[Path]:
    inicializar_carpetas(nombre_proyecto)
    carpeta = carpetas_proyecto(nombre_proyecto)["memorias"]
    rutas = []
    for memoria in memorias:
        rutas.append(guardar_archivo_subido(memoria, carpeta))
    return rutas


def guardar_documentos_administrativos(docs: List, nombre_proyecto: Optional[str] = None) -> List[Path]:
    inicializar_carpetas(nombre_proyecto)
    carpeta = carpetas_proyecto(nombre_proyecto)["documentos_administrativos"]
    rutas = []
    for doc in docs:
        rutas.append(guardar_archivo_subido(doc, carpeta))
    return rutas


def cargar_archivos_guardados(nombre_proyecto: Optional[str] = None):
    inicializar_carpetas(nombre_proyecto)
    rutas = carpetas_proyecto(nombre_proyecto)
    raiz_proyecto = rutas["raiz"].resolve()

    def _solo_archivos_de_proyecto(carpeta: Path):
        salida = []
        for p in carpeta.glob("*"):
            try:
                rp = p.resolve()
            except Exception:
                continue
            if not p.is_file():
                continue
            # Blindaje adicional: nunca devolver rutas fuera del proyecto activo.
            if raiz_proyecto == rp or raiz_proyecto in rp.parents:
                salida.append(p)
        return sorted(salida)

    return {
        "memorias": _solo_archivos_de_proyecto(rutas["memorias"]),
        "documentos_administrativos": _solo_archivos_de_proyecto(rutas["documentos_administrativos"]),
        "imagenes": _solo_archivos_de_proyecto(rutas["imagenes"]),
    }


def guardar_estado_proyecto(payload: dict, nombre_proyecto: Optional[str] = None, estado_base: Optional[dict] = None) -> bool:
    """Guarda el estado del proyecto. Hace merge con el estado existente.
    Si estado_base se proporciona, evita recargar desde disco (más rápido)."""
    try:
        inicializar_carpetas(nombre_proyecto)
        ruta_estado = carpetas_proyecto(nombre_proyecto)["estado"]
        if estado_base is not None and isinstance(estado_base, dict):
            estado_actual = estado_base
        else:
            estado_actual = {}
            if ruta_estado.exists():
                try:
                    with open(ruta_estado, "r", encoding="utf-8") as f:
                        estado_actual = json.load(f)
                    if not isinstance(estado_actual, dict):
                        estado_actual = {}
                except Exception:
                    pass
        merged = {**estado_actual, **(payload or {})}
        with open(ruta_estado, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=1)
        return True
    except Exception:
        return False


def cargar_estado_proyecto(nombre_proyecto: Optional[str] = None) -> dict:
    try:
        ruta_estado = carpetas_proyecto(nombre_proyecto)["estado"]
        if not ruta_estado.exists():
            return {}
        with open(ruta_estado, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def eliminar_archivo(ruta: Path) -> bool:
    try:
        if ruta.exists() and ruta.is_file():
            ruta.unlink()
            return True
    except Exception:
        return False
    return False


def limpiar_archivos_proyecto(nombre_proyecto: Optional[str] = None):
    ruta = _raiz_proyecto(nombre_proyecto)
    if ruta.exists():
        shutil.rmtree(ruta)
    inicializar_carpetas(nombre_proyecto)


def obtener_lista_referencias() -> List[Path]:
    if not CARPETA_REFERENCIAS.exists():
        return []
    return [f for f in CARPETA_REFERENCIAS.iterdir() if f.is_file()]
