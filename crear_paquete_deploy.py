#!/usr/bin/env python3
"""
Crea un paquete ZIP listo para desplegar (Streamlit Cloud, Railway, Render).
Excluye archivos innecesarios (__pycache__, .git, etc.).
"""
import zipfile
from pathlib import Path

def crear_paquete():
    root = Path(__file__).resolve().parent
    salida = root / "generador-eia-deploy.zip"
    
    excluir = {
        "__pycache__", ".git", ".gitignore", ".env", "*.pyc",
        "generador-eia-deploy.zip", "crear_paquete_deploy.py",
        ".cursor", "agent-transcripts", "terminals",
    }
    
    def deberia_excluir(p: Path) -> bool:
        rel = p.relative_to(root)
        parts = rel.parts
        for pat in excluir:
            if pat.startswith("*"):
                if p.name.endswith(pat[1:]):
                    return True
            elif pat in parts or p.name == pat:
                return True
        return False
    
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in root.rglob("*"):
            if f.is_file() and not deberia_excluir(f):
                arcname = f.relative_to(root)
                zf.write(f, arcname)
    
    print(f"OK - Paquete creado: {salida}")
    print("   Sube este ZIP a Streamlit Cloud (descomprimir en repo) o usa el repo de GitHub directamente.")

if __name__ == "__main__":
    crear_paquete()
