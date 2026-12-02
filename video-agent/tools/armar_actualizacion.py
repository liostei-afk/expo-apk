"""Arma video-agent/actualizacion.json: el manifiesto que la App Sundesign lee para actualizarse sola.

Uso (después de cada cambio, antes del commit):  python3 tools/armar_actualizacion.py "Qué cambió, en una línea"
"""
import hashlib
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CARPETAS = ["estudio-app", "sundesign-editor-reels"]
EXCLUIR = {"config.json", ".gitignore"}

version = re.search(r'^VERSION = "([^"]+)"', (BASE / "estudio-app" / "app.py").read_text(encoding="utf-8"), re.M).group(1)
archivos = {}
for c in CARPETAS:
    for f in sorted((BASE / c).rglob("*")):
        if f.is_file() and f.name not in EXCLUIR and "__pycache__" not in f.parts and not f.name.endswith((".pyc", ".nuevo")):
            archivos[f.relative_to(BASE).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
man = {"version": version, "notas": sys.argv[1] if len(sys.argv) > 1 else "", "archivos": archivos}
(BASE / "actualizacion.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"actualizacion.json: versión {version}, {len(archivos)} archivos")
