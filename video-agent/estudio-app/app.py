#!/usr/bin/env python3
"""App Sundesign — Sundesign Muebles.

App local (solo en esta PC) para que un operador cargue videos crudos, guion y referencias de estilo,
y siga la edición que hace Claude en Cowork: storyboard para aprobar, video final, correcciones y caption.

Se abre con el ícono del escritorio (lo crea instalar.bat). No necesita instalar nada más que Python.
Todo se guarda en la carpeta de trabajo (por defecto: Documentos\\Reels Sundesign), que es la que se
conecta en Cowork.
"""
import json
import mimetypes
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

APP_DIR = Path(__file__).resolve().parent
WEB = APP_DIR / "web"
CONFIG = APP_DIR / "config.json"
VERSION = "2026.12.25"
PORT = 8765
HOST = "127.0.0.1"   # solo accesible desde esta PC

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".3gp"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".aac"}

# Estados de un trabajo. "quien" = de quién es el próximo paso.
ESTADOS = {
    "borrador": ("Borrador", "operador"),
    # preproducción (crear desde cero)
    "ideas_pendiente": ("Claude está pensando ideas", "claude"),
    "ideas_listas": ("Elegí una idea", "operador"),
    "guion_pendiente": ("Claude está escribiendo el guion", "claude"),
    "guion_listo": ("Guion para aprobar", "operador"),
    "plan_pendiente": ("Claude está armando el plan de rodaje", "claude"),
    "plan_listo": ("Plan de rodaje para aprobar", "operador"),
    "rodaje": ("A filmar: cargá cada toma", "operador"),
    "control_pendiente": ("Claude está revisando lo filmado", "claude"),
    "control_listo": ("Revisá el control del material", "operador"),
    # edición
    "pendiente": ("Esperando a Claude: storyboard", "claude"),
    "cambios_storyboard": ("Esperando a Claude: rehacer storyboard", "claude"),
    "storyboard_listo": ("Storyboard para aprobar", "operador"),
    "aprobado": ("Esperando a Claude: edición", "claude"),
    "editando": ("Claude está editando", "claude"),
    "listo": ("Listo para revisar", "operador"),
    "correccion": ("Esperando a Claude: corrección", "claude"),
    "bloqueado": ("Claude necesita una respuesta", "operador"),
    "publicado": ("Publicado", "nadie"),
    "archivado": ("Archivado", "nadie"),
}


# ------------------------------------------------------------------ utilidades
def load_config():
    cfg = {}
    if CONFIG.exists():
        try:
            cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        except ValueError:
            cfg = {}
    if cfg.get("carpeta") and not Path(cfg["carpeta"]).exists():
        cfg.pop("carpeta")  # la carpeta guardada ya no existe (p. ej. se movió a Google Drive)
    if not cfg.get("carpeta") and APP_DIR.parent.name.lower() == "_programa":
        # instalada dentro de MARKETING SUNDESIGN\_programa\estudio-app → la carpeta base es MARKETING SUNDESIGN
        cfg["carpeta"] = str(APP_DIR.parent.parent)
    if not cfg.get("carpeta"):
        docs = Path.home() / "Documents"
        if not docs.exists():
            docs = Path.home() / "Documentos"
        cfg["carpeta"] = str((docs if docs.exists() else Path.home()) / "Reels Sundesign")
    return cfg


def save_config(cfg):
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


CFG = load_config()
ROOT = Path(CFG["carpeta"])
LOCK = threading.Lock()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def slug(text, n=40):
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t[:n] or "video"


def safe_name(name):
    name = Path(unquote(name)).name
    stem, ext = os.path.splitext(name)
    return f"{slug(stem, 60)}{ext.lower()}"


def inside(path, base):
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def read_json(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(p, data):
    p = Path(p)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def ensure_workspace():
    for d in ("trabajos", "estilos", "musica", "productos", "sugerencias", "marca", "banco-de-material", "calendario", "referentes", "tendencias", "tendencias/observaciones", "tendencias/informes"):
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    leemes = {
        "marca": "Logos (PNG con fondo transparente), tipografías y manual de marca de Sundesign.\n"
                 "Claude usa de acá el logo para los videos.\n",
        "banco-de-material": "Tomas sueltas que se pueden reusar en cualquier video: showroom, fábrica, ambientes,\n"
                             "detalles de productos. Nombralas con lo que se ve (ej: showroom-entrada-general.mp4).\n",
        "musica": "Música libre de derechos (mp3, m4a, wav) para usar de fondo.\n",
    }
    for d, txt in leemes.items():
        f = ROOT / d / "LEEME.txt"
        if not f.exists():
            f.write_text(txt, encoding="utf-8")
    seed_style()
    seed_calendar()
    seed_research()
    write_readme()
    write_cola()


def seed_style():
    """Crea el estilo inicial "Sundesign clásico" a partir de la ficha de la skill, si no hay ninguno."""
    est = ROOT / "estilos"
    if any(p.is_dir() for p in est.iterdir()):
        return
    d = est / "sundesign-clasico"
    (d / "referencias").mkdir(parents=True, exist_ok=True)
    src = APP_DIR.parent / "sundesign-editor-reels" / "references" / "estilo_sundesign.md"
    ficha = src.read_text(encoding="utf-8") if src.exists() else "# Sundesign clásico\n"
    (d / "estilo.md").write_text(ficha, encoding="utf-8")
    write_json(d / "estilo.json", {"nombre": "Sundesign clásico", "estado": "listo", "creado": now(),
                                   "notas": "Estilo actual de la marca: presentador + demostración, títulos amarillos, "
                                            "subtítulos blancos, barridos, logo en círculo, promo gigante.",
                                   "historial": [{"fecha": now(), "evento": "Creado desde el reel de referencia"}]})
    write_json(est / "estilos.json", {"predeterminado": "sundesign-clasico"})


DEFAULT_PILARES = [
    {"id": "mesa", "nombre": "La mesa del encuentro", "color": "#F9D20A", "objetivo": 40,
     "descripcion": "Mesas y sillas: elegir, combinar y recibir gente en casa. Pilar principal (firma de la marca)."},
    {"id": "espacios", "nombre": "Espacios chicos que rinden", "color": "#7FB3D5", "objetivo": 25,
     "descripcion": "Muebles que se transforman o guardan: sofá camas, mesas extensibles, baulera. Departamentos reales."},
    {"id": "fabrica", "nombre": "Hecho en nuestra fábrica", "color": "#C39BD3", "objetivo": 15,
     "descripcion": "Proceso, materiales y calidad de los sofá camas y sillones de fábrica propia."},
    {"id": "ideas", "nombre": "Ideas para tu casa", "color": "#82E0AA", "objetivo": 10,
     "descripcion": "Combinaciones, mesas ratonas, deco, cómo armar un ambiente."},
    {"id": "showroom", "nombre": "Vení al showroom", "color": "#F5B7B1", "objetivo": 10,
     "descripcion": "Promociones reales, showroom en Caballito, envíos. Nunca más del 10–20 % del mes."},
]


DEFAULT_CAL_EXTRA = {
    "formatos_fijos": [{"dia": "martes", "formato": "Antes y después"}, {"dia": "jueves", "formato": "Pregunta y respuesta"},
                       {"dia": "sabado", "formato": "Antes y después"}],
    "carrusel": {"activo": True, "dia": "miercoles"},
    "historias": {"activo": True, "por_semana": 4, "descanso": "domingo"},
    "min_horas_entre_reels": 24,
    "produccion": {"modo": "volumen", "cuidados_por_semana": 1},
    "publico": "",
    "equipo": {"quien_filma": "", "quien_aparece": "", "horas_semana": "", "dias_rodaje_mes": 2, "edita": "Claude (app)", "notas": ""},
}


def seed_calendar():
    c = ROOT / "calendario"
    if not (c / "config.json").exists():
        write_json(c / "config.json", {
            "propuesta_inicial": True, "pilares": DEFAULT_PILARES,
            "ritmo": {"reels_por_semana": 5, "dias": ["lunes", "martes", "miercoles", "jueves", "sabado"], "hora": "19:00",
                      "canales": ["instagram", "tiktok"], "reactivo": 20},
            "series": [{"nombre": "Lo armamos en 5 segundos", "dia": "martes", "pilar": "espacios",
                        "descripcion": "Un mueble que se transforma, siempre con la misma estructura de antes/después."}],
            **DEFAULT_CAL_EXTRA})
    if not (c / "piezas.json").exists():
        write_json(c / "piezas.json", {"piezas": [], "momentos": []})
    cfg = read_json(c / "config.json", {})
    if "produccion" not in cfg:  # paso a modo volumen (pedido por el dueño, dic-2026); el operador lo puede cambiar
        cfg["produccion"] = {"modo": "volumen", "cuidados_por_semana": 1, "desde": now()}
        r = cfg.setdefault("ritmo", {})
        if int(r.get("reels_por_semana") or 0) < 5:
            r["reels_por_semana"] = 5
            r["dias"] = ["lunes", "martes", "miercoles", "jueves", "sabado"]
        cfg["min_horas_entre_reels"] = 0
        cfg["aviso_volumen"] = True
        write_json(c / "config.json", cfg)


ESTADO_PIEZA_DESDE_TRABAJO = {"listo": "listo", "publicado": "publicado"}


def calendar_data():
    c = ROOT / "calendario"
    data = read_json(c / "piezas.json", {"piezas": [], "momentos": []})
    for pz in data.get("piezas", []):
        tid = pz.get("trabajo_id")
        if tid and (ROOT / "trabajos" / tid).is_dir():
            est = read_json(ROOT / "trabajos" / tid / "estado.json", {}).get("estado", "borrador")
            if pz.get("estado") not in ("programado", "publicado") or est == "publicado":
                pz["estado"] = ESTADO_PIEZA_DESDE_TRABAJO.get(est, "en_produccion")
            pz["trabajo_estado"] = ESTADOS.get(est, (est, ""))[0]
    return {"config": read_json(c / "config.json", {}), "piezas": data.get("piezas", []),
            "momentos": data.get("momentos", []), "pedido": read_json(c / "estado.json", {})}


def pedir_reserva():
    """Si quedan menos de 2 ideas de reserva (plan B de la semana), se las pide a Claude junto con lo demás."""
    sd = ROOT / "sugerencias"
    sd.mkdir(exist_ok=True)
    est = read_json(sd / "estado.json", {})
    if est.get("estado") == "pendiente":
        return
    items = read_json(sd / "sugerencias.json", {}).get("sugerencias", [])
    if sum(1 for x in items if not x.get("usada") and not x.get("descartada") and not x.get("en_calendario")) < 2:
        write_json(sd / "estado.json", {"estado": "pendiente", "pedido": "Ideas de reserva (plan B de la semana)", "actualizado": now()})


PIEZAS = ("reel", "carrusel", "post", "historia")   # reel = video; carrusel/post/historia = placas de imagen


def new_job_from_idea(it, pf=None, flujo="completo", estado="guion_pendiente", evento="Creado", extra=None):
    jid = f"{datetime.now():%Y%m%d-%H%M}-{slug(it.get('titulo', 'video'), 30)}"
    jd = ROOT / "trabajos" / jid
    k = 2
    while jd.exists():
        jd = ROOT / "trabajos" / f"{jid}-{k}"
        k += 1
    (jd / "brutos").mkdir(parents=True)
    (jd / "salida").mkdir()
    pf = pf or {}
    default = read_json(ROOT / "estilos" / "estilos.json", {}).get("predeterminado", "")
    write_json(jd / "pedido.json", {"titulo": it.get("titulo", "Video"), "producto": it.get("producto") or pf.get("nombre", ""),
                                    "producto_id": it.get("producto_id", ""), "categoria": pf.get("categoria", ""),
                                    "objetivo": it.get("objetivo", "Que escriban por WhatsApp"), "estilo": default,
                                    "duracion": it.get("duracion", 30), "plataformas": ["instagram", "tiktok"],
                                    "formula": it.get("formula", ""), "flujo": flujo, "idea_elegida": it, "creado": now(),
                                    "pieza": it.get("formato") if it.get("formato") in PIEZAS else "reel",
                                    **(extra or {})})
    write_json(jd / "estado.json", {"estado": estado, "actualizado": now(),
                                    "historial": [{"fecha": now(), "quien": "operador", "evento": evento}]})
    return jd.name


def write_readme():
    p = ROOT / "LEEME-CLAUDE.md"
    p.write_text(
        "# Carpeta de la App Sundesign\n\n"
        "Esta carpeta la maneja la **App Sundesign** (antes \"Estudio de Reels\"). Claude: usá la skill **sundesign-editor-reels** y seguí "
        "`references/protocolo-app.md` de esa skill. La lista de lo que hay que hacer está siempre en **COLA.md**.\n\n"
        "- `trabajos/<id>/` — un video por carpeta: `pedido.json`, `guion.md`, `brutos/`, `salida/`, `estado.json`.\n"
        "- `estilos/<id>/` — fichas de estilo: `referencias/` (videos), `estilo.md`, `estilo.json`.\n"
        "- `productos/<id>/` — ficha (`producto.json`) y fotos de cada producto.\n"
        "- `sugerencias/` — sugerencias de contenido.\n"
        "- `musica/` — música libre de derechos para usar de fondo.\n"
        "- `marca/` — logos y tipografías de la marca (usá el logo de acá si existe).\n"
        "- `banco-de-material/` — tomas reutilizables (showroom, fábrica, ambientes): podés usarlas como recurso en "
        "cualquier video. Nunca las modifiques.\n"
        "- `_programa/` — la app y la skill. No lo modifiques salvo que te lo pidan.\n", encoding="utf-8")


def job_dir(jid):
    d = ROOT / "trabajos" / jid
    if not re.fullmatch(r"[a-z0-9-]+", jid) or not d.is_dir():
        raise KeyError(jid)
    return d


def style_dir(sid):
    d = ROOT / "estilos" / sid
    if not re.fullmatch(r"[a-z0-9-]+", sid) or not d.is_dir():
        raise KeyError(sid)
    return d


def list_files(d, exts=None):
    if not d.exists():
        return []
    out = []
    for f in sorted(d.iterdir()):
        if f.is_file() and not f.name.startswith(".") and (exts is None or f.suffix.lower() in exts):
            out.append({"nombre": f.name, "ruta": f.relative_to(ROOT).as_posix(), "tam": f.stat().st_size,
                        "fecha": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")})
    return out


def job_summary(d):
    pedido = read_json(d / "pedido.json", {})
    est = read_json(d / "estado.json", {"estado": "borrador"})
    code = est.get("estado", "borrador")
    label, quien = ESTADOS.get(code, (code, "claude"))
    videos = [f for f in list_files(d / "salida", VIDEO_EXT) if re.search(r"_v\d+\.mp4$", f["nombre"])]
    thumb = d / "miniatura.jpg"
    return {"id": d.name, "titulo": pedido.get("titulo") or d.name, "producto": pedido.get("producto", ""),
            "estado": code, "estado_txt": label, "quien": quien, "actualizado": est.get("actualizado", ""),
            "versiones": len(videos), "miniatura": thumb.relative_to(ROOT).as_posix() if thumb.exists() else None,
            "mensaje": est.get("mensaje", "")}


def job_full(jid):
    d = job_dir(jid)
    s = job_summary(d)
    s["pedido"] = read_json(d / "pedido.json", {})
    s["guion"] = (d / "guion.md").read_text(encoding="utf-8") if (d / "guion.md").exists() else ""
    s["estado_json"] = read_json(d / "estado.json", {})
    s["brutos"] = list_files(d / "brutos")
    sal = d / "salida"
    files = list_files(sal)
    s["salida"] = files
    s["videos"] = sorted([f for f in files if re.search(r"_v\d+\.mp4$", f["nombre"])],
                         key=lambda f: int(re.search(r"_v(\d+)\.mp4$", f["nombre"]).group(1)))
    s["storyboards"] = [f for f in files if "storyboard" in f["nombre"] and f["nombre"].endswith((".jpg", ".png"))]
    s["imagenes"] = [f for f in files if f["nombre"].endswith((".jpg", ".png")) and f not in s["storyboards"]]
    texts = {}
    for name in ("caption.md", "guion_propuesto.md", "resumen.md"):
        if (sal / name).exists():
            texts[name] = (sal / name).read_text(encoding="utf-8")
    for f in files:
        if f["nombre"].endswith("_revision.md"):
            texts[f["nombre"]] = (sal / f["nombre"]).read_text(encoding="utf-8")
    s["textos"] = texts
    s["borradores"] = read_json(d / "borradores.json", {})     # lo que el operador está escribiendo (correcciones, cambios…)
    s["viral"] = read_json(sal / "evaluacion_viral.json", None)            # control viral del storyboard o del video
    s["viral_guion"] = read_json(d / "preproduccion" / "evaluacion_viral.json", None)
    pre = d / "preproduccion"
    s["pre"] = {
        "ideas": read_json(pre / "ideas.json", {}).get("ideas", []),
        "guion": (pre / "guion_viral.md").read_text(encoding="utf-8") if (pre / "guion_viral.md").exists() else "",
        "plan": read_json(pre / "plan_rodaje.json", {}),
        "plan_html": (pre / "plan_rodaje.html").relative_to(ROOT).as_posix() if (pre / "plan_rodaje.html").exists() else None,
        "control": (pre / "control_material.md").read_text(encoding="utf-8") if (pre / "control_material.md").exists() else "",
        # hojas de rodaje extra (p. ej. plan_rodaje_correccion.html con las tomas nuevas de una corrección), la más nueva primero
        "planes_extra": [{"ruta": f.relative_to(ROOT).as_posix(), "nombre": f.stem.replace("plan_rodaje_", "").replace("_", " "),
                          "fecha": int(f.stat().st_mtime),
                          "tomas": [str(t.get("n")) for t in read_json(f.with_suffix(".json"), {}).get("tomas", []) if isinstance(t, dict)]}
                         for f in sorted(pre.glob("plan_rodaje_*.html"), key=lambda f: f.stat().st_mtime, reverse=True)]
                        if pre.is_dir() else [],
        "plan_fecha": max([int(f.stat().st_mtime) for f in [pre / "plan_rodaje.json", *pre.glob("plan_rodaje_*.html")] if f.exists()]
                          or [0]) if pre.is_dir() else 0,
    }
    s["brutos_fecha"] = max([int(f.stat().st_mtime) for f in (d / "brutos").iterdir() if f.is_file()] or [0]) \
        if (d / "brutos").is_dir() else 0
    tomas = {}
    for f in s["brutos"]:
        m = re.match(r"toma-0*(\d+)[-_.]", f["nombre"])
        if m:
            tomas.setdefault(m.group(1), []).append(f)
    s["tomas_cargadas"] = tomas
    pid = s["pedido"].get("producto_id")
    s["producto"] = product_summary(ROOT / "productos" / pid, True) if pid and (ROOT / "productos" / pid).is_dir() else None
    return s


def style_summary(d):
    meta = read_json(d / "estilo.json", {})
    default = read_json(ROOT / "estilos" / "estilos.json", {}).get("predeterminado")
    refs = list_files(d / "referencias")
    return {"id": d.name, "nombre": meta.get("nombre", d.name), "estado": meta.get("estado", "por_analizar"),
            "notas": meta.get("notas", ""), "predeterminado": d.name == default, "referencias": refs,
            "ficha": (d / "estilo.md").read_text(encoding="utf-8") if (d / "estilo.md").exists() else "",
            "muestras": [f for f in list_files(d) if f["nombre"].endswith((".jpg", ".png"))],
            "historial": meta.get("historial", [])[-8:]}


REFERENTES_INICIALES = [  # cuentas que eligió Lionel como referentes (se cargan una sola vez)
    ("@malordesign", "rubro"), ("@livingfactorysillones", "rubro"), ("@edgorhauss", "rubro"),
    ("@azul_buenos_aires", "rubro"), ("@livingcouch", "rubro"),
    ("@artesofasillones", "rubro"), ("@monaco.dh", "rubro"), ("@reina.sillones", "rubro"),
    ("Francisco Castro", "experto"), ("Álvaro Voltra", "experto"),
]
REFERENTES_EXTRA = {
    "Francisco Castro": {"link": "https://www.franciscocastro.io/", "red": "ambas",
                         "porque": "Estratega argentino de viralización (detrás de Tino Mossu y Beltrán Briones): método de "
                                   "omnipresencia y multicuentas, volumen de publicaciones, embudo TikTok → YouTube → Instagram. "
                                   "Muy importante para la estrategia de redes de Sundesign."},
}
REFERENTES_EXTRA["Álvaro Voltra"] = {"link": "", "red": "ambas",
                                     "porque": "Creador argentino de marketing: «velocidad y volumen, no perfección». "
                                               "Prefiere 20 videos rápidos a 1 perfecto; publicar mientras el tema está caliente; "
                                               "marca personal. Referencia para el modo volumen de Sundesign."}
DOC_EXT = {".txt", ".md", ".pdf", ".docx", ".srt", ".vtt"}
DEFAULT_TEND = {"frecuencia_dias": 30, "automatico": True, "plataformas": ["instagram", "tiktok"], "foco": ""}


def seed_research():
    t = ROOT / "tendencias"
    if not (t / "config.json").exists():
        write_json(t / "config.json", DEFAULT_TEND)
    if not (t / "observaciones.json").exists():
        write_json(t / "observaciones.json", {"items": []})
    marca = ROOT / "referentes" / ".iniciales"  # anota los ya cargados: si el operador borra uno, no vuelve
    ya = set(marca.read_text(encoding="utf-8").split()) if marca.exists() else set()
    if ya == {"referentes", "iniciales", "cargados"}:  # formato viejo: eran los 5 primeros
        ya = {n for n, _ in REFERENTES_INICIALES[:5]}
    existentes = {read_json(d / "referente.json", {}).get("nombre", "").lower()
                  for d in (ROOT / "referentes").glob("*") if d.is_dir()}
    for nombre, tipo in REFERENTES_INICIALES:
        if nombre in ya or nombre.lower() in existentes:
            ya.add(nombre)
            continue
        d = ROOT / "referentes" / slug(nombre.lstrip("@").replace(".", "-"), 40)
        if d.exists():
            continue
        (d / "material").mkdir(parents=True)
        write_json(d / "referente.json", {"nombre": nombre, "red": "instagram", "tipo": tipo, "estado": "borrador",
                                          "link": f"https://www.instagram.com/{nombre.lstrip('@')}/",
                                          **REFERENTES_EXTRA.get(nombre, {}),
                                          "creado": now(), "actualizado": now(),
                                          "historial": [{"fecha": now(), "evento": "Cargado como referente inicial"}]})
        ya.add(nombre)
    marca.write_text("\n".join(sorted(ya)) + "\n", encoding="utf-8")
    # "competidor" pasó a ser "rubro" (no hay una competencia puntual: son referentes de muebles y deco)
    for d in (ROOT / "referentes").glob("*/referente.json"):
        f = read_json(d, {})
        if f.get("tipo") == "competidor":
            f["tipo"] = "rubro"
            write_json(d, f)


def tend_dias(vig):
    try:
        return (datetime.now() - datetime.strptime(vig.get("fecha", "")[:10], "%Y-%m-%d")).days
    except ValueError:
        return None


def tend_check_auto():
    """Si la investigación de tendencias venció y está en automático, la pone en la cola sola."""
    t = ROOT / "tendencias"
    cfg = {**DEFAULT_TEND, **read_json(t / "config.json", {})}
    est = read_json(t / "estado.json", {})
    if not cfg.get("automatico") or est.get("estado") == "pendiente":
        return
    dias = tend_dias(read_json(t / "vigentes.json", {}))
    if dias is None or dias >= int(cfg.get("frecuencia_dias") or 30):
        write_json(t / "estado.json", {"estado": "pendiente", "motivo": "automatico", "actualizado": now(),
                                       "pedido": cfg.get("foco", "")})


def tend_data():
    t = ROOT / "tendencias"
    vig = read_json(t / "vigentes.json", {})
    informes = sorted((f.stem for f in (t / "informes").glob("*.md")), reverse=True)
    return {"config": {**DEFAULT_TEND, **read_json(t / "config.json", {})}, "estado": read_json(t / "estado.json", {}),
            "vigentes": vig, "dias": tend_dias(vig), "informes": informes,
            "observaciones": read_json(t / "observaciones.json", {"items": []}).get("items", []),
            "archivos": list_files(t / "observaciones", IMG_EXT | VIDEO_EXT)}


def ref_dir(rid):
    d = ROOT / "referentes" / rid
    if not re.fullmatch(r"[a-z0-9-]+", rid) or not d.is_dir():
        raise KeyError(rid)
    return d


def ref_summary(d, full=False):
    f = read_json(d / "referente.json", {})
    mat = list_files(d / "material", IMG_EXT | VIDEO_EXT | DOC_EXT)
    out = {"id": d.name, "nombre": f.get("nombre", d.name), "red": f.get("red", "instagram"), "tipo": f.get("tipo", ""),
           "estado": f.get("estado", "borrador"), "material": mat, "actualizado": f.get("actualizado", "")}
    if full:
        out["ficha"] = f
        out["informe"] = (d / "informe.md").read_text(encoding="utf-8") if (d / "informe.md").exists() else ""
        out["propuestas"] = read_json(d / "propuestas.json", {})
    return out


def prod_dir(pid):
    d = ROOT / "productos" / pid
    if not re.fullmatch(r"[a-z0-9-]+", pid) or not d.is_dir():
        raise KeyError(pid)
    return d


def product_summary(d, full=False):
    f = read_json(d / "producto.json", {})
    fotos = list_files(d / "fotos", IMG_EXT | VIDEO_EXT)
    usos = sum(1 for j in (ROOT / "trabajos").glob("*")
               if j.is_dir() and read_json(j / "pedido.json", {}).get("producto_id") == d.name)
    out = {"id": d.name, "nombre": f.get("nombre", d.name), "categoria": f.get("categoria", ""),
           "nuevo": bool(f.get("nuevo")), "fotos": fotos, "videos_hechos": usos,
           "actualizado": f.get("actualizado", "")}
    if full:
        out["ficha"] = f
    return out


def sugerencias_data():
    sd = ROOT / "sugerencias"
    return {"estado": read_json(sd / "estado.json", {}).get("estado", "vacio"),
            "pedido": read_json(sd / "estado.json", {}).get("pedido", ""),
            "actualizado": read_json(sd / "estado.json", {}).get("actualizado", ""),
            "items": read_json(sd / "sugerencias.json", {}).get("sugerencias", [])}


def set_job_state(d, code, evento, texto="", extra=None):
    est = read_json(d / "estado.json", {"historial": []})
    est["estado"] = code
    est["actualizado"] = now()
    est.setdefault("historial", []).append({"fecha": now(), "quien": "operador", "evento": evento, "texto": texto})
    if code != "bloqueado":
        est.pop("mensaje", None)
    if extra:
        est.update(extra)
    write_json(d / "estado.json", est)


# ------------------------------------------------------------------ cola para Claude
def piezas_sin_resumen():
    """Piezas de las próximas 3 semanas que todavía no tienen la descripción de 4–5 renglones."""
    hoy = datetime.now().strftime("%Y-%m-%d")
    hasta = (datetime.now() + timedelta(days=21)).strftime("%Y-%m-%d")
    pzs = read_json(ROOT / "calendario" / "piezas.json", {}).get("piezas", [])
    return [x for x in pzs if hoy <= (x.get("fecha") or "") <= hasta and not (x.get("resumen") or "").strip()
            and x.get("estado", "idea") in ("idea", "en_produccion")]


def write_cola():
    lines = ["# COLA — lo que Claude tiene que hacer", "",
             f"_Actualizado: {now()}. Esta lista la genera la app; no la edites a mano._", "",
             "Usá la skill **sundesign-editor-reels** y seguí `references/protocolo-app.md`. "
             "**La versión más nueva de la skill está en `_programa/sundesign-editor-reels/` de esta carpeta** (se actualiza sola): "
             "leé su `SKILL.md` y usá sus `references/` y `scripts/` en lugar de la copia instalada en Claude. "
             "Procesá los ítems en orden. **Todo guion, storyboard o video se entrega con `evaluacion_viral.json`** (gancho, retención y cierre del 1 al 10, según `references/control-viral.md`); con menos de 7 en gancho o cierre, mejoralo antes de entregar. Al terminar cada uno, actualizá su `estado.json` como dice el protocolo.", "",
             "**No modifiques los archivos de `_programa/`** (la app y la skill): se actualizan solos desde internet y tus cambios se pisarían "
             "(la app guarda una copia en `_programa/_cambios-locales/`). Si el operador te pide un cambio en la app, anotalo en "
             "`_programa/PEDIDOS-DE-CAMBIOS.md` (qué pidió y por qué) y decile que se lo pase a la conversación del programador de la app.", ""]
    n = 0
    for d in sorted((ROOT / "trabajos").glob("*")):
        if not d.is_dir():
            continue
        est = read_json(d / "estado.json", {})
        code = est.get("estado", "borrador")
        if ESTADOS.get(code, ("", "claude"))[1] != "claude" or code == "editando":
            continue
        n += 1
        ped = read_json(d / "pedido.json", {})
        accion = {
            "ideas_pendiente": "Proponer 5 ideas de reel virales (preproduccion/ideas.json + ideas.md) según "
                               "references/guionista-viral.md. Dejar en `ideas_listas`.",
            "guion_pendiente": "Escribir el guion viral (preproduccion/guion_viral.md) de la idea elegida o propuesta "
                               "(ver pedido.json → idea_elegida y el historial). Dejar en `guion_listo`.",
            "plan_pendiente": "Armar el plan de rodaje (preproduccion/plan_rodaje.json) según references/plan-de-rodaje.md "
                              "y generar plan_rodaje.html con shotlist.py. Dejar en `plan_listo`.",
            "control_pendiente": "Revisar el material filmado contra el plan de rodaje y escribir "
                                 "preproduccion/control_material.md (toma por toma: OK o repetir y por qué). Dejar en `control_listo`.",
            "pendiente": ("**%s** (no es un video): armá las placas según references/carrusel.md con scripts/carrusel.py "
                          "(fotos de `brutos/` o, si no hay, de la ficha del producto), caption.md y resumen.md. Dejar en `listo`."
                          % {"carrusel": "CARRUSEL", "post": "FOTO PARA EL FEED", "historia": "HISTORIA"}[ped.get("pieza")])
                         if ped.get("pieza") in ("carrusel", "post", "historia") else
                         ("**VIDEO RÁPIDO** (modo volumen): sin storyboard ni aprobación. Editá directo según "
                          "references/modo-volumen.md (limpieza, gancho en texto, subtítulos, cierre), sacá 2 variantes de gancho "
                          "(_v1 y _v2), verify_reel, caption.md y resumen.md. Dejar en `listo`.") if ped.get("rapido") else
                         ("Hacer guion propuesto + storyboard (y antes/después si hay color). "
                         + ("El operador pidió **editar directo**: después del storyboard, seguí con la edición sin esperar."
                            if ped.get("directo") else "Dejar en `storyboard_listo`.")),
            "cambios_storyboard": "Rehacer el storyboard con los cambios pedidos (ver último mensaje del historial).",
            "aprobado": "Editar, revisar con verify_reel hasta 0 errores, escribir caption.md y resumen.md. Dejar en `listo`.",
            "correccion": "Hacer una versión nueva aplicando la corrección (ver último mensaje del historial) "
                          "y anotarla en la ficha de estilo (Correcciones aprendidas). Dejar en `listo`. "
                          "Si la corrección necesita **filmar tomas nuevas**: agregalas a preproduccion/plan_rodaje.json "
                          "(numeración siguiente), generá la hoja con shotlist.py y dejá el trabajo en `rodaje` "
                          "(ver protocolo-app.md, «Tomas nuevas»).",
        }.get(code, "Revisar")
        ultimo = (est.get("historial") or [{}])[-1]
        lines += [f"## {n}. Trabajo `trabajos/{d.name}` — {ped.get('titulo', d.name)}",
                  f"- Estado: `{code}` → {accion}",
                  f"- Estilo: `estilos/{ped.get('estilo') or 'predeterminado'}`"]
        if ped.get("producto_id"):
            lines.append(f"- Producto: ficha en `productos/{ped['producto_id']}/producto.json` y fotos en "
                         f"`productos/{ped['producto_id']}/fotos/` (leela y mirá las fotos antes de empezar)")
        if ultimo.get("texto"):
            lines.append(f"- Último mensaje del operador ({ultimo.get('fecha')}): «{ultimo['texto']}»")
        lines.append("")
    for d in sorted((ROOT / "estilos").glob("*")):
        if d.is_dir() and read_json(d / "estilo.json", {}).get("estado") == "por_analizar":
            n += 1
            lines += [f"## {n}. Estilo `estilos/{d.name}` — analizar referencias",
                      "- Estudiar los videos de `referencias/` y escribir `estilo.md` + `muestra.jpg`. Dejar en `listo`.", ""]
    for d in sorted((ROOT / "referentes").glob("*")):
        if d.is_dir() and read_json(d / "referente.json", {}).get("estado") == "por_analizar":
            n += 1
            f = read_json(d / "referente.json", {})
            lines += [f"## {n}. Referente `referentes/{d.name}` — {f.get('nombre', d.name)}",
                      "- Analizar el material de `material/` según `references/referentes.md` y escribir `informe.md` + "
                      "`propuestas.json`. Dejar `referente.json` en `listo`.", ""]
    rc = read_json(ROOT / "referentes" / "estado.json", {})
    if rc.get("estado") == "pendiente":
        n += 1
        lines += [f"## {n}. Comparativo de referentes — `referentes/comparativo.md`",
                  "- Comparar los referentes analizados entre sí y con Sundesign según `references/referentes.md`. "
                  "Dejar `referentes/estado.json` en `listo`.", ""]
    tend_check_auto()
    te = read_json(ROOT / "tendencias" / "estado.json", {})
    if te.get("estado") == "pendiente":
        n += 1
        lines += [f"## {n}. Investigación de tendencias y competencia — `tendencias/`"
                  + (" (automática: le toca)" if te.get("motivo") == "automatico" else ""),
                  "- Investigar qué cambió en redes y en la competencia según `references/tendencias.md`: escribir "
                  "`tendencias/informes/AAAA-MM-DD.md`, `tendencias/vigentes.json` y `tendencias/vigentes.md`. "
                  "Dejar `tendencias/estado.json` en `listo`."]
        if te.get("pedido"):
            lines.append(f"- Foco pedido por el operador: «{te['pedido']}»")
        obs = [o for o in read_json(ROOT / "tendencias" / "observaciones.json", {"items": []}).get("items", []) if not o.get("procesada")]
        if obs:
            lines.append(f"- Hay {len(obs)} observación(es) nuevas del operador en `tendencias/observaciones.json` "
                         "(y archivos en `tendencias/observaciones/`): tenelas en cuenta y marcalas `procesada`.")
        lines.append("")
    vig = read_json(ROOT / "tendencias" / "vigentes.json", {})
    if any(c.get("estado") == "aprobado" for c in vig.get("cambios", [])):
        n += 1
        lines += [f"## {n}. Aplicar cambios aprobados por tendencias — `tendencias/vigentes.json`",
                  "- El operador aprobó cambios (estado `aprobado`). Aplicalos según `references/tendencias.md` "
                  "(estilo, calendario, guiones o formatos) y pasalos a `aplicado`.", ""]
    sin_res = piezas_sin_resumen()
    if sin_res:
        n += 1
        lines += [f"## {n}. Completar la descripción de {len(sin_res)} pieza(s) del calendario — `calendario/piezas.json`",
                  "- A cada pieza listada agregale `resumen`: 4 o 5 renglones en lenguaje llano (qué se ve, qué se cuenta y por qué sirve ahora), "
                  "según `references/calendario.md`. Si le falta `gancho` o (si es ⚡) `como_filmar`, completalos también. No cambies fecha ni título.",
                  "- Piezas: " + "; ".join(f"`{x.get('id')}` {x.get('fecha')} «{x.get('titulo', '')}»" for x in sin_res[:30]), ""]
    cp = read_json(ROOT / "calendario" / "estado.json", {})
    if cp.get("estado") == "pendiente":
        n += 1
        lines += [f"## {n}. Plan del calendario — `calendario/` ({cp.get('mes', '')})",
                  "- Armar el plan del mes en `calendario/piezas.json` según `references/calendario.md` "
                  "(ritmo y pilares de `calendario/config.json`). Dejar `calendario/estado.json` en `listo`."]
        if cp.get("pedido"):
            lines.append(f"- Pedido del operador: «{cp['pedido']}»")
        lines.append("")
    sg = read_json(ROOT / "sugerencias" / "estado.json", {})
    if sg.get("estado") == "pendiente":
        n += 1
        lines += [f"## {n}. Ideas de reserva (plan B de la semana) — `sugerencias/`",
                  "- Dejar 3 ideas rápidas de reserva en sugerencias.json según `references/agente-marketing.md` "
                  "(la app muestra una por vez debajo de la semana: «¿te sobra tiempo o no se pudo filmar lo de hoy?»). "
                  "Dejar `sugerencias/estado.json` en `listo`."]
        if sg.get("pedido"):
            lines.append(f"- Pedido del operador: «{sg['pedido']}»")
        lines.append("")
    if n == 0:
        lines.append("**No hay nada pendiente.**")
    (ROOT / "COLA.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return n


def cola_count():
    n = 0
    for d in (ROOT / "trabajos").glob("*"):
        code = read_json(d / "estado.json", {}).get("estado", "borrador")
        if d.is_dir() and ESTADOS.get(code, ("", "claude"))[1] == "claude":
            n += 1
    for d in (ROOT / "estilos").glob("*"):
        if d.is_dir() and read_json(d / "estilo.json", {}).get("estado") == "por_analizar":
            n += 1
    if read_json(ROOT / "sugerencias" / "estado.json", {}).get("estado") == "pendiente":
        n += 1
    if read_json(ROOT / "calendario" / "estado.json", {}).get("estado") == "pendiente":
        n += 1
    if piezas_sin_resumen():
        n += 1
    for d in (ROOT / "referentes").glob("*"):
        if d.is_dir() and read_json(d / "referente.json", {}).get("estado") == "por_analizar":
            n += 1
    if read_json(ROOT / "referentes" / "estado.json", {}).get("estado") == "pendiente":
        n += 1
    if read_json(ROOT / "tendencias" / "estado.json", {}).get("estado") == "pendiente":
        n += 1
    if any(c.get("estado") == "aprobado" for c in read_json(ROOT / "tendencias" / "vigentes.json", {}).get("cambios", [])):
        n += 1
    return n


COWORK_PROMPT = ("Usá la skill sundesign-editor-reels. Leé COLA.md de esta carpeta y procesá todo lo pendiente "
                 "siguiendo el protocolo de la app. Avisame con una línea cuando termines cada ítem.")


# ------------------------------------------------------------------ servidor
class Handler(BaseHTTPRequestHandler):
    server_version = "EstudioReels/1.0"

    def log_message(self, fmt, *args):
        pass

    # --- respuestas
    def send_json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def fail(self, msg, code=400):
        self.send_json({"error": msg}, code)

    def body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}

    def send_file(self, path):
        if not path.is_file():
            return self.fail("No existe", 404)
        size = path.stat().st_size
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix == ".md":
            ctype = "text/markdown; charset=utf-8"
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng and (m := re.match(r"bytes=(\d*)-(\d*)", rng)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = size - int(m.group(2))
            end = min(end, size - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-cache")
        if parse_qs(urlparse(self.path).query).get("descargar"):
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            try:
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (ConnectionResetError, BrokenPipeError):
                pass

    # --- GET
    def do_GET(self):
        u = urlparse(self.path)
        p = unquote(u.path)
        try:
            if p in ("/", "/index.html"):
                return self.send_file(WEB / "index.html")
            if p.startswith("/web/"):
                f = (WEB / p[5:]).resolve()
                return self.send_file(f) if inside(f, WEB) else self.fail("No", 403)
            if p.startswith("/archivo/"):
                f = (ROOT / p[9:]).resolve()
                return self.send_file(f) if inside(f, ROOT) else self.fail("No", 403)
            if p == "/api/inicio":
                trabajos = [job_summary(d) for d in sorted((ROOT / "trabajos").glob("*"), reverse=True) if d.is_dir()]
                estilos = [style_summary(d) for d in sorted((ROOT / "estilos").glob("*")) if d.is_dir()]
                musica = list_files(ROOT / "musica", AUDIO_EXT)
                productos = [product_summary(d) for d in sorted((ROOT / "productos").glob("*")) if d.is_dir()]
                return self.send_json({"version": VERSION, "carpeta": str(ROOT), "trabajos": trabajos, "estilos": estilos,
                                       "productos": productos, "sugerencias": sugerencias_data(),
                                       "musica": musica, "pendientes": cola_count(),
                                       "actualizacion": {**UPD, "version": VERSION},
                                       "tendencias": {"dias": tend_dias(read_json(ROOT / "tendencias" / "vigentes.json", {})),
                                                      "cambios": sum(1 for c in read_json(ROOT / "tendencias" / "vigentes.json", {}).get("cambios", []) if c.get("estado", "propuesto") == "propuesto")}, "cowork": COWORK_PROMPT,
                                       "estados": {k: v[0] for k, v in ESTADOS.items()}})
            if m := re.fullmatch(r"/api/trabajo/([a-z0-9-]+)", p):
                return self.send_json(job_full(m.group(1)))
            if m := re.fullmatch(r"/api/producto/([a-z0-9-]+)", p):
                return self.send_json(product_summary(prod_dir(m.group(1)), True))
            if p == "/api/referentes":
                refs = [ref_summary(d) for d in sorted((ROOT / "referentes").glob("*")) if d.is_dir()]
                comp = ROOT / "referentes" / "comparativo.md"
                return self.send_json({"referentes": refs, "estado": read_json(ROOT / "referentes" / "estado.json", {}),
                                       "comparativo": comp.read_text(encoding="utf-8") if comp.exists() else ""})
            if m := re.fullmatch(r"/api/referente/([a-z0-9-]+)", p):
                return self.send_json(ref_summary(ref_dir(m.group(1)), True))
            if p == "/api/calendario":
                return self.send_json(calendar_data())
            if p == "/api/tendencias":
                return self.send_json(tend_data())
            if m := re.fullmatch(r"/api/tendencias/informe/(\d{4}-\d{2}-\d{2}[a-z0-9-]*)", p):
                f = ROOT / "tendencias" / "informes" / f"{m.group(1)}.md"
                return self.send_json({"texto": f.read_text(encoding="utf-8") if f.exists() else ""})
            if p == "/api/cola":
                write_cola()
                return self.send_json({"texto": (ROOT / "COLA.md").read_text(encoding="utf-8")})
            return self.fail("No encontrado", 404)
        except KeyError:
            return self.fail("No existe ese trabajo o estilo", 404)

    # --- PUT: subida de archivos (el cuerpo es el archivo, sin multipart, para videos grandes)
    def do_PUT(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path != "/api/subir":
            return self.fail("No encontrado", 404)
        destino = q.get("destino", [""])[0]
        nombre = safe_name(q.get("nombre", ["archivo"])[0])
        try:
            if m := re.fullmatch(r"trabajo/([a-z0-9-]+)/toma/(\d+)", destino):
                target = job_dir(m.group(1)) / "brutos" / f"toma-{int(m.group(2)):02d}-{nombre}"
            elif m := re.fullmatch(r"trabajo/([a-z0-9-]+)/(brutos|miniatura)", destino):
                d = job_dir(m.group(1))
                target = d / "miniatura.jpg" if m.group(2) == "miniatura" else d / "brutos" / nombre
            elif m := re.fullmatch(r"estilo/([a-z0-9-]+)/referencias", destino):
                target = style_dir(m.group(1)) / "referencias" / nombre
            elif m := re.fullmatch(r"referente/([a-z0-9-]+)/material", destino):
                target = ref_dir(m.group(1)) / "material" / nombre
            elif m := re.fullmatch(r"producto/([a-z0-9-]+)/fotos", destino):
                target = prod_dir(m.group(1)) / "fotos" / nombre
            elif destino == "musica":
                target = ROOT / "musica" / nombre
            elif destino == "tendencias/observaciones":
                target = ROOT / "tendencias" / "observaciones" / nombre
            else:
                return self.fail("Destino inválido")
        except KeyError:
            return self.fail("No existe", 404)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.name != "miniatura.jpg":
            base, ext = target.stem, target.suffix
            k = 2
            while (target.parent / f"{base}-{k}{ext}").exists():
                k += 1
            target = target.parent / f"{base}-{k}{ext}"
        left = int(self.headers.get("Content-Length") or 0)
        tmp = target.with_name(target.name + ".subiendo")
        try:
            with open(tmp, "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            if left:
                tmp.unlink(missing_ok=True)
                return self.fail("La subida se cortó")
            tmp.replace(target)
        except OSError as e:
            tmp.unlink(missing_ok=True)
            return self.fail(f"No se pudo guardar: {e}", 500)
        write_cola()
        return self.send_json({"ok": True, "ruta": target.relative_to(ROOT).as_posix(), "nombre": target.name})

    # --- POST
    def do_POST(self):
        p = urlparse(self.path).path
        try:
            data = self.body_json()
        except ValueError:
            return self.fail("Datos inválidos")
        with LOCK:
            try:
                return self.route_post(p, data)
            except KeyError:
                return self.fail("No existe", 404)

    def route_post(self, p, data):
        global ROOT
        if p == "/api/trabajo":  # crear
            titulo = (data.get("titulo") or "Video nuevo").strip()
            rapido = bool(data.get("rapido"))
            jid = f"{datetime.now():%Y%m%d-%H%M}-{slug(titulo, 30)}"
            d = ROOT / "trabajos" / jid
            k = 2
            while d.exists():
                d = ROOT / "trabajos" / f"{jid}-{k}"
                k += 1
            (d / "brutos").mkdir(parents=True)
            (d / "salida").mkdir()
            default = read_json(ROOT / "estilos" / "estilos.json", {}).get("predeterminado", "")
            write_json(d / "pedido.json", {"titulo": titulo, "estilo": default, "plataformas": ["instagram", "tiktok"],
                                           "duracion": 20 if rapido else 30, "creado": now(),
                                           "pieza": data.get("pieza") if data.get("pieza") in PIEZAS else "reel",
                                           **({"rapido": True, "directo": True, "flujo": "material"} if rapido else {})})
            write_json(d / "estado.json", {"estado": "borrador", "actualizado": now(),
                                           "historial": [{"fecha": now(), "quien": "operador", "evento": "Creado"}]})
            return self.send_json({"id": d.name})

        if m := re.fullmatch(r"/api/trabajo/([a-z0-9-]+)/borrador", p):
            # se guarda mientras se escribe, para que no se pierda al subir archivos, recargar o cambiar de PC
            d = job_dir(m.group(1))
            b = read_json(d / "borradores.json", {})
            if data.get("limpiar"):
                b = {}
            elif data.get("campo"):
                campo, texto = str(data["campo"])[:40], str(data.get("texto") or "")
                if texto.strip():
                    b[campo] = {"texto": texto, "fecha": now()}
                else:
                    b.pop(campo, None)
            if b:
                write_json(d / "borradores.json", b)
            else:
                (d / "borradores.json").unlink(missing_ok=True)
            return self.send_json({"ok": True})

        if m := re.fullmatch(r"/api/trabajo/([a-z0-9-]+)/pedido", p):
            d = job_dir(m.group(1))
            ped = read_json(d / "pedido.json", {})
            guion = data.pop("guion", None)
            ped.update({k: v for k, v in data.items() if k not in ("creado",)})
            write_json(d / "pedido.json", ped)
            if guion is not None:
                (d / "guion.md").write_text(guion, encoding="utf-8")
            return self.send_json({"ok": True})

        if m := re.fullmatch(r"/api/trabajo/([a-z0-9-]+)/accion", p):
            d = job_dir(m.group(1))
            acc, texto = data.get("accion"), (data.get("texto") or "").strip()
            code = read_json(d / "estado.json", {}).get("estado", "borrador")
            pre_actions = {
                "pedir_ideas": ("ideas_pendiente", "Pidió ideas a Claude"),
                "otras_ideas": ("ideas_pendiente", "Pidió otras ideas"),
                "idea_propia": ("guion_pendiente", "Propuso su propia idea"),
                "aprobar_guion": ("plan_pendiente", "Guion aprobado"),
                "cambios_guion": ("guion_pendiente", "Cambios al guion"),
                "aprobar_plan": ("rodaje", "Plan de rodaje aprobado: a filmar"),
                "cambios_plan": ("plan_pendiente", "Cambios al plan de rodaje"),
                "control_ok": ("aprobado", "Material aprobado: a editar"),
                "refilmar": ("rodaje", "Hay que volver a filmar"),
                "tomas_nuevas": ("rodaje", "A filmar las tomas nuevas"),
            }
            if acc in ("otras_ideas", "idea_propia", "cambios_guion", "cambios_plan") and not texto:
                return self.fail("Escribí qué querés.")
            if acc == "elegir_idea":
                ped = read_json(d / "pedido.json", {})
                ped["flujo"] = "completo"
                ped["idea_elegida"] = data.get("idea") or {}
                write_json(d / "pedido.json", ped)
                t = (data.get("idea") or {}).get("titulo", "")
                set_job_state(d, "guion_pendiente", f"Eligió la idea «{t}»", texto)
            elif acc == "material_listo":
                if not list_files(d / "brutos"):
                    return self.fail("Cargá al menos una toma antes de avisar.")
                set_job_state(d, "control_pendiente", "Terminó el rodaje: material cargado", texto)
            elif acc in pre_actions:
                if acc == "pedir_ideas":
                    ped = read_json(d / "pedido.json", {})
                    ped["flujo"] = "completo"
                    write_json(d / "pedido.json", ped)
                code2, ev = pre_actions[acc]
                set_job_state(d, code2, ev, texto)
            elif acc == "enviar":
                if not list_files(d / "brutos") and read_json(d / "pedido.json", {}).get("pieza", "reel") == "reel":
                    return self.fail("Cargá al menos un video o foto antes de enviar.")
                set_job_state(d, "pendiente", "Enviado a Claude", texto)
            elif acc == "aprobar":
                set_job_state(d, "aprobado", "Storyboard aprobado", texto)
            elif acc == "cambios":
                if not texto:
                    return self.fail("Escribí qué querés cambiar.")
                set_job_state(d, "cambios_storyboard", "Cambios al storyboard", texto)
            elif acc == "correccion":
                if not texto:
                    return self.fail("Escribí qué querés corregir.")
                v = data.get("version") or ""
                set_job_state(d, "correccion", f"Corrección sobre {v}".strip(), texto)
            elif acc == "responder":
                set_job_state(d, data.get("volver_a") or "pendiente", "Respuesta del operador", texto)
            elif acc == "publicado":
                set_job_state(d, "publicado", "Marcado como publicado", texto)
            elif acc == "archivar":
                set_job_state(d, "archivado", "Archivado", texto)
            elif acc == "reabrir":
                set_job_state(d, "borrador" if code in ("archivado",) else "listo", "Reabierto", texto)
            elif acc == "cancelar":
                set_job_state(d, "borrador", "Vuelto a borrador por el operador", texto)
            else:
                return self.fail("Acción desconocida")
            write_cola()
            return self.send_json({"ok": True})

        if m := re.fullmatch(r"/api/trabajo/([a-z0-9-]+)/borrar", p):
            d = job_dir(m.group(1))
            if not inside(d, ROOT / "trabajos"):
                return self.fail("No se puede borrar esta carpeta.", 403)
            shutil.rmtree(d)
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/borrar-archivo":
            f = (ROOT / data.get("ruta", "")).resolve()
            ok = inside(f, ROOT) and f.is_file() and (f.parent.name in ("brutos", "referencias", "musica", "fotos", "material", "observaciones"))
            if not ok:
                return self.fail("Solo se pueden borrar archivos cargados por el operador.", 403)
            f.unlink()
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/producto":  # crear producto
            nombre = (data.get("nombre") or "Producto nuevo").strip()
            pid = slug(nombre, 40)
            d = ROOT / "productos" / pid
            k = 2
            while d.exists():
                d = ROOT / "productos" / f"{pid}-{k}"
                k += 1
            (d / "fotos").mkdir(parents=True)
            write_json(d / "producto.json", {"nombre": nombre, "nuevo": True, "creado": now(), "actualizado": now(),
                                             "caracteristicas": []})
            return self.send_json({"id": d.name})

        if m := re.fullmatch(r"/api/producto/([a-z0-9-]+)/guardar", p):
            d = prod_dir(m.group(1))
            f = read_json(d / "producto.json", {})
            f.update({k: v for k, v in data.items() if k not in ("creado",)})
            f["actualizado"] = now()
            write_json(d / "producto.json", f)
            return self.send_json({"ok": True})

        if m := re.fullmatch(r"/api/producto/([a-z0-9-]+)/borrar", p):
            shutil.rmtree(prod_dir(m.group(1)))
            return self.send_json({"ok": True})

        if m := re.fullmatch(r"/api/producto/([a-z0-9-]+)/video", p):  # crear un video de este producto
            d = prod_dir(m.group(1))
            f = read_json(d / "producto.json", {})
            jid = f"{datetime.now():%Y%m%d-%H%M}-{slug(f.get('nombre', 'video'), 30)}"
            jd = ROOT / "trabajos" / jid
            k = 2
            while jd.exists():
                jd = ROOT / "trabajos" / f"{jid}-{k}"
                k += 1
            (jd / "brutos").mkdir(parents=True)
            (jd / "salida").mkdir()
            default = read_json(ROOT / "estilos" / "estilos.json", {}).get("predeterminado", "")
            write_json(jd / "pedido.json", {"titulo": f.get("nombre", "Video"), "producto": f.get("nombre", ""),
                                            "producto_id": d.name, "categoria": f.get("categoria", ""),
                                            "publico": f.get("publico", ""), "estilo": default,
                                            "plataformas": ["instagram", "tiktok"], "duracion": 30, "creado": now()})
            write_json(jd / "estado.json", {"estado": "borrador", "actualizado": now(),
                                            "historial": [{"fecha": now(), "quien": "operador", "evento": "Creado desde el catálogo"}]})
            return self.send_json({"id": jd.name})

        if p == "/api/referente":
            nombre = (data.get("nombre") or "referente").strip()
            rid = slug(nombre.lstrip("@"), 40)
            d = ROOT / "referentes" / rid
            k = 2
            while d.exists():
                d = ROOT / "referentes" / f"{rid}-{k}"
                k += 1
            (d / "material").mkdir(parents=True)
            tipo = data.get("tipo") if data.get("tipo") in ("rubro", "otro", "experto") else ""
            write_json(d / "referente.json", {"nombre": nombre if nombre.startswith("@") or " " in nombre else "@" + nombre, "red": "instagram",
                                              "tipo": tipo, "estado": "borrador", "creado": now(), "actualizado": now(),
                                              "historial": [{"fecha": now(), "evento": "Creado"}]})
            return self.send_json({"id": d.name})

        if m := re.fullmatch(r"/api/referente/([a-z0-9-]+)/(guardar|analizar|borrar|crear-estilo|a-sugerencias|a-calendario)", p):
            d = ref_dir(m.group(1))
            f = read_json(d / "referente.json", {})
            acc = m.group(2)
            if acc == "guardar":
                f.update({k: v for k, v in data.items() if k not in ("estado", "historial", "creado")})
            elif acc == "analizar":
                if not list_files(d / "material") and not data.get("sin_material"):
                    return self.fail("Cargá al menos un video o una captura de esta cuenta.")
                f["estado"] = "por_analizar"
                f.setdefault("historial", []).append({"fecha": now(), "evento": "Enviado a analizar"})
            elif acc == "borrar":
                shutil.rmtree(d)
                write_cola()
                return self.send_json({"ok": True})
            elif acc == "crear-estilo":  # copia el material como referencias de un estilo nuevo
                nombre = f"Estilo de {f.get('nombre', d.name)}"
                sid = slug(nombre, 30)
                sd = ROOT / "estilos" / sid
                k = 2
                while sd.exists():
                    sd = ROOT / "estilos" / f"{sid}-{k}"
                    k += 1
                (sd / "referencias").mkdir(parents=True)
                for x in (d / "material").iterdir():
                    if x.is_file():
                        shutil.copy2(x, sd / "referencias" / x.name)
                notas = (read_json(d / "propuestas.json", {}).get("estilo") or {}).get("notas", "") or f.get("porque", "")
                write_json(sd / "estilo.json", {"nombre": nombre, "estado": "por_analizar", "creado": now(), "notas": notas,
                                                "origen_referente": d.name,
                                                "historial": [{"fecha": now(), "evento": f"Creado desde el referente {f.get('nombre', '')}"}]})
                f.setdefault("historial", []).append({"fecha": now(), "evento": f"Se creó el estilo «{nombre}»"})
                write_json(d / "referente.json", f)
                write_cola()
                return self.send_json({"ok": True, "estilo": sd.name})
            elif acc == "a-sugerencias":  # pasa ideas propuestas a Sugerencias
                props = read_json(d / "propuestas.json", {})
                idx = data.get("ideas")
                ideas = [x for i, x in enumerate(props.get("ideas", [])) if idx is None or i in idx]
                sg = read_json(ROOT / "sugerencias" / "sugerencias.json", {"sugerencias": []})
                for x in ideas:
                    sg["sugerencias"].insert(0, {**x, "por_que_ahora": x.get("por_que", x.get("por_que_ahora", "")),
                                                 "origen": f"Referente {f.get('nombre', '')}", "prioridad": x.get("prioridad", "media")})
                write_json(ROOT / "sugerencias" / "sugerencias.json", sg)
                for i, x in enumerate(props.get("ideas", [])):
                    if idx is None or i in idx:
                        x["en_sugerencias"] = True
                write_json(d / "propuestas.json", props)
                return self.send_json({"ok": True, "n": len(ideas)})
            elif acc == "a-calendario":  # usar un formato propuesto como formato fijo de un día
                c = ROOT / "calendario"
                cfg = read_json(c / "config.json", {})
                dia, formato = data.get("dia"), (data.get("formato") or "").strip()
                if not dia or not formato:
                    return self.fail("Falta el día o el formato")
                ff = [x for x in cfg.get("formatos_fijos", []) if x.get("dia") != dia] + [{"dia": dia, "formato": formato}]
                cfg["formatos_fijos"] = ff
                write_json(c / "config.json", cfg)
                return self.send_json({"ok": True})
            f["actualizado"] = now()
            write_json(d / "referente.json", f)
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/referentes/comparativo":
            write_json(ROOT / "referentes" / "estado.json", {"estado": "pendiente", "actualizado": now(),
                                                             "pedido": (data.get("texto") or "").strip()})
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/tendencias/pedir":
            write_json(ROOT / "tendencias" / "estado.json", {"estado": "pendiente", "motivo": "operador", "actualizado": now(),
                                                             "pedido": (data.get("texto") or "").strip()})
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/tendencias/config":
            t = ROOT / "tendencias"
            cfg = {**DEFAULT_TEND, **read_json(t / "config.json", {})}
            cfg.update({k: v for k, v in data.items() if k in DEFAULT_TEND})
            write_json(t / "config.json", cfg)
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/tendencias/observacion":
            texto = (data.get("texto") or "").strip()
            if not texto:
                return self.fail("Escribí qué viste.")
            t = ROOT / "tendencias"
            ob = read_json(t / "observaciones.json", {"items": []})
            ob["items"].insert(0, {"id": f"o{datetime.now():%Y%m%d%H%M%S}", "fecha": now(), "texto": texto,
                                   "archivos": data.get("archivos") or [], "procesada": False})
            write_json(t / "observaciones.json", ob)
            return self.send_json({"ok": True})

        if p == "/api/tendencias/observacion/borrar":
            t = ROOT / "tendencias"
            ob = read_json(t / "observaciones.json", {"items": []})
            ob["items"] = [x for x in ob["items"] if x.get("id") != data.get("id")]
            write_json(t / "observaciones.json", ob)
            return self.send_json({"ok": True})

        if p == "/api/tendencias/cambio":  # aprobar / rechazar un cambio propuesto
            t = ROOT / "tendencias"
            vig = read_json(t / "vigentes.json", {})
            est = data.get("estado")
            if est not in ("aprobado", "rechazado", "propuesto"):
                return self.fail("Estado inválido")
            for c in vig.get("cambios", []):
                if c.get("id") == data.get("id") and c.get("estado", "propuesto") != "aplicado":
                    c["estado"] = est
                    c["decidido"] = now()
            write_json(t / "vigentes.json", vig)
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/tendencias/a-sugerencias":
            t = ROOT / "tendencias"
            vig = read_json(t / "vigentes.json", {})
            idx = data.get("ideas")
            sg = read_json(ROOT / "sugerencias" / "sugerencias.json", {"sugerencias": []})
            k = 0
            for i, x in enumerate(vig.get("ideas", [])):
                if (idx is None or i in idx) and not x.get("en_sugerencias"):
                    sg["sugerencias"].insert(0, {**x, "por_que_ahora": x.get("por_que", x.get("por_que_ahora", "")),
                                                 "origen": "Tendencias " + vig.get("fecha", ""), "prioridad": x.get("prioridad", "media")})
                    x["en_sugerencias"] = True
                    k += 1
            write_json(ROOT / "sugerencias" / "sugerencias.json", sg)
            write_json(t / "vigentes.json", vig)
            return self.send_json({"ok": True, "n": k})

        if p == "/api/calendario/config":
            c = ROOT / "calendario"
            cfg = read_json(c / "config.json", {})
            cfg.update(data)
            cfg["propuesta_inicial"] = False
            cfg.pop("aviso_volumen", None)
            write_json(c / "config.json", cfg)
            return self.send_json({"ok": True})

        if p == "/api/calendario/pedir":
            write_json(ROOT / "calendario" / "estado.json", {"estado": "pendiente", "mes": data.get("mes", ""),
                                                             "pedido": (data.get("texto") or "").strip(), "actualizado": now()})
            pedir_reserva()
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/calendario/pieza":  # crear o editar una pieza
            c = ROOT / "calendario"
            pzs = read_json(c / "piezas.json", {"piezas": [], "momentos": []})
            pz = data.get("pieza") or {}
            if not pz.get("id"):
                pz["id"] = f"p{datetime.now():%Y%m%d%H%M%S%f}"[:20]
                pz.setdefault("estado", "idea")
                pz.setdefault("creada", now())
                pzs["piezas"].append(pz)
            else:
                for k, old in enumerate(pzs["piezas"]):
                    if old.get("id") == pz["id"]:
                        old.update(pz)
                        pz = old
                        break
            pz.pop("trabajo_estado", None)
            write_json(c / "piezas.json", pzs)
            return self.send_json({"ok": True, "id": pz["id"]})

        if m := re.fullmatch(r"/api/calendario/pieza/([a-z0-9]+)/(borrar|video)", p):
            c = ROOT / "calendario"
            pzs = read_json(c / "piezas.json", {"piezas": [], "momentos": []})
            pz = next((x for x in pzs["piezas"] if x.get("id") == m.group(1)), None)
            if not pz:
                return self.fail("No existe esa pieza", 404)
            if m.group(2) == "borrar":
                pzs["piezas"].remove(pz)
                write_json(c / "piezas.json", pzs)
                return self.send_json({"ok": True})
            pf = read_json(ROOT / "productos" / str(pz.get("producto_id", "")) / "producto.json", {}) if pz.get("producto_id") else {}
            it = {k: pz.get(k) for k in ("titulo", "resumen", "gancho", "formato", "formula", "producto_id", "producto", "objetivo", "duracion", "pilar", "produccion")}
            it["por_que_ahora"] = pz.get("notas", "")
            it["fecha_publicacion"] = pz.get("fecha", "")
            if pz.get("produccion") == "rapida" or pz.get("formato") in ("carrusel", "post", "historia"):
                it["como_filmar"] = pz.get("como_filmar", "")
                tid = new_job_from_idea(it, pf, flujo="material", estado="borrador",
                                        evento=f"Creado desde el calendario ({pz.get('fecha', 'sin fecha')})",
                                        extra={"rapido": True, "directo": True, "duracion": it.get("duracion") or 20})
            else:
                tid = new_job_from_idea(it, pf, evento=f"Creado desde el calendario ({pz.get('fecha', 'sin fecha')})")
            pz["trabajo_id"] = tid
            pz["estado"] = "en_produccion"
            write_json(c / "piezas.json", pzs)
            write_cola()
            return self.send_json({"id": tid})

        if p == "/api/calendario/desde-sugerencia":
            sg = read_json(ROOT / "sugerencias" / "sugerencias.json", {"sugerencias": []})
            i = int(data.get("i", -1))
            if not 0 <= i < len(sg.get("sugerencias", [])):
                return self.fail("No existe esa sugerencia")
            it = sg["sugerencias"][i]
            c = ROOT / "calendario"
            pzs = read_json(c / "piezas.json", {"piezas": [], "momentos": []})
            pz = {"id": f"p{datetime.now():%Y%m%d%H%M%S%f}"[:20], "fecha": data.get("fecha", ""), "estado": "idea",
                  "formato": "reel", "canales": ["instagram", "tiktok"], "creada": now(),
                  **{k: it.get(k) for k in ("titulo", "resumen", "gancho", "formula", "producto_id", "producto", "objetivo", "duracion", "produccion", "como_filmar")},
                  "notas": it.get("por_que_ahora", "")}
            pzs["piezas"].append(pz)
            it["en_calendario"] = pz["id"]
            write_json(c / "piezas.json", pzs)
            write_json(ROOT / "sugerencias" / "sugerencias.json", sg)
            return self.send_json({"ok": True, "id": pz["id"]})

        if p == "/api/sugerencias/pedir":
            sd = ROOT / "sugerencias"
            sd.mkdir(exist_ok=True)
            write_json(sd / "estado.json", {"estado": "pendiente", "pedido": (data.get("texto") or "").strip(),
                                            "actualizado": now()})
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/sugerencias/usar":  # convertir una sugerencia en un video (arranca en el guion)
            sd = ROOT / "sugerencias"
            sg = read_json(sd / "sugerencias.json", {"sugerencias": []})
            items = sg.get("sugerencias", [])
            i = int(data.get("i", -1))
            if not 0 <= i < len(items):
                return self.fail("No existe esa sugerencia")
            it = items[i]
            pf = read_json(ROOT / "productos" / str(it.get("producto_id", "")) / "producto.json", {}) if it.get("producto_id") else {}
            if it.get("produccion") == "rapida":
                tid = new_job_from_idea(it, pf, flujo="material", estado="borrador",
                                        evento=f"Video rápido desde una sugerencia: «{it.get('titulo', '')}»",
                                        extra={"rapido": True, "directo": True, "duracion": it.get("duracion") or 20})
            else:
                tid = new_job_from_idea(it, pf, evento=f"Creado desde una sugerencia: «{it.get('titulo', '')}»")
            it["usada"] = tid
            if data.get("fecha") and not it.get("en_calendario"):  # plan B: queda anotado en el día
                c = ROOT / "calendario"
                pzs = read_json(c / "piezas.json", {"piezas": [], "momentos": []})
                pz = {"id": f"p{datetime.now():%Y%m%d%H%M%S%f}"[:20], "fecha": data["fecha"], "estado": "en_produccion",
                      "formato": "reel", "canales": ["instagram", "tiktok"], "creada": now(), "trabajo_id": tid, "reserva": True,
                      **{k: it.get(k) for k in ("titulo", "resumen", "gancho", "formula", "producto_id", "producto", "objetivo", "duracion", "produccion", "como_filmar")},
                      "notas": it.get("por_que_ahora", "")}
                pzs.setdefault("piezas", []).append(pz)
                it["en_calendario"] = pz["id"]
                write_json(c / "piezas.json", pzs)
            write_json(sd / "sugerencias.json", sg)
            write_cola()
            return self.send_json({"id": tid})

        if p == "/api/sugerencias/descartar":
            sd = ROOT / "sugerencias"
            sg = read_json(sd / "sugerencias.json", {"sugerencias": []})
            i = int(data.get("i", -1))
            if 0 <= i < len(sg.get("sugerencias", [])):
                sg["sugerencias"][i]["descartada"] = True
                write_json(sd / "sugerencias.json", sg)
            return self.send_json({"ok": True})

        if p == "/api/estilo":  # crear estilo
            nombre = (data.get("nombre") or "Estilo nuevo").strip()
            sid = slug(nombre, 30)
            d = ROOT / "estilos" / sid
            k = 2
            while d.exists():
                d = ROOT / "estilos" / f"{sid}-{k}"
                k += 1
            (d / "referencias").mkdir(parents=True)
            write_json(d / "estilo.json", {"nombre": nombre, "estado": "borrador", "creado": now(),
                                           "notas": data.get("notas", ""),
                                           "historial": [{"fecha": now(), "evento": "Creado"}]})
            return self.send_json({"id": d.name})

        if m := re.fullmatch(r"/api/estilo/([a-z0-9-]+)/accion", p):
            d = style_dir(m.group(1))
            meta = read_json(d / "estilo.json", {})
            acc = data.get("accion")
            if acc == "analizar":
                if not list_files(d / "referencias"):
                    return self.fail("Cargá al menos un video de referencia.")
                meta["estado"] = "por_analizar"
                meta.setdefault("historial", []).append({"fecha": now(), "evento": "Enviado a analizar",
                                                         "texto": data.get("texto", "")})
            elif acc == "notas":
                meta["notas"] = data.get("texto", "")
                meta["nombre"] = data.get("nombre") or meta.get("nombre")
            elif acc == "predeterminado":
                write_json(ROOT / "estilos" / "estilos.json", {"predeterminado": d.name})
            elif acc == "borrar":
                if read_json(ROOT / "estilos" / "estilos.json", {}).get("predeterminado") == d.name:
                    return self.fail("No se puede borrar el estilo predeterminado.")
                shutil.rmtree(d)
                write_cola()
                return self.send_json({"ok": True})
            else:
                return self.fail("Acción desconocida")
            write_json(d / "estilo.json", meta)
            write_cola()
            return self.send_json({"ok": True})

        if p == "/api/abrir-navegador":   # abre un archivo de la app (plan de rodaje, PDF, video) en Chrome
            ruta = str(data.get("url") or "")
            if not ruta.startswith("/archivo/"):
                return self.fail("Dirección no válida")
            exe = chrome_exe() if sys.platform.startswith("win") else None
            if not exe:
                return self.send_json({"ok": False})
            subprocess.Popen([exe, f"http://{HOST}:{PORT}{ruta}"])
            return self.send_json({"ok": True})

        if p == "/api/abrir-carpeta":
            target = ROOT
            if data.get("trabajo"):
                target = job_dir(data["trabajo"]) / ("salida" if data.get("salida") else "")
            if sys.platform.startswith("win"):
                os.startfile(str(target))  # noqa
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target)])
            return self.send_json({"ok": True})

        if p == "/api/actualizacion/buscar":
            buscar_actualizacion()
            return self.send_json({**UPD, "version": VERSION})

        if p == "/api/reiniciar":
            self.send_json({"ok": True})
            threading.Thread(target=lambda: (time.sleep(0.3), reiniciar_app()), daemon=True).start()
            return

        if p == "/api/apagar":  # lo usa una versión nueva de la app para reemplazar a la vieja
            self.send_json({"ok": True})
            threading.Thread(target=lambda: (time.sleep(0.3), os._exit(0)), daemon=True).start()
            return

        if p == "/api/abrir-claude":
            return self.send_json({"abierto": open_claude()})

        if p == "/api/carpeta":
            nueva = Path(data.get("carpeta", "")).expanduser()
            if not str(nueva).strip():
                return self.fail("Carpeta inválida")
            nueva.mkdir(parents=True, exist_ok=True)
            CFG["carpeta"] = str(nueva)
            save_config(CFG)
            ROOT = nueva
            ensure_workspace()
            return self.send_json({"ok": True, "carpeta": str(ROOT)})

        return self.fail("No encontrado", 404)


def open_claude():
    """Intenta abrir (o traer al frente) la app de escritorio de Claude. Devuelve True si la encontró."""
    if not sys.platform.startswith("win"):
        return False
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    candidatos = [CFG.get("claude_exe", ""),
                  local / "AnthropicClaude" / "claude.exe",
                  local / "Programs" / "Claude" / "Claude.exe",
                  local / "Programs" / "claude" / "Claude.exe",
                  Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Claude" / "Claude.exe"]
    for c in candidatos:
        if c and Path(c).is_file():
            try:
                subprocess.Popen([str(c)], close_fds=True)
                return True
            except OSError:
                pass
    return False


def already_running():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((HOST, PORT)) == 0


def chrome_exe():
    """Ruta de Google Chrome en Windows (o None si no está instalado)."""
    for base in (os.environ.get("PROGRAMFILES", r"C:\Program Files"), os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
                 os.environ.get("LOCALAPPDATA", "")):
        if base and (Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe").exists():
            return str(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    return None


def open_window():
    url = f"http://{HOST}:{PORT}/"
    if sys.platform.startswith("win"):
        # "modo app": ventana propia, sin barra de direcciones, como un programa. Primero Chrome (lo que se abre desde la app
        # —planes de rodaje, PDF, videos— sale en Chrome); si no está, Edge.
        for exe in (chrome_exe(), r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
            if exe and Path(exe).exists():
                subprocess.Popen([exe, f"--app={url}", "--window-size=1280,860"])
                return
    webbrowser.open(url)


def running_info():
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://{HOST}:{PORT}/api/inicio", timeout=2) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


# ------------------------------------------------------------------ actualización automática
# La app se baja sola las versiones nuevas desde GitHub (repositorio público) y las copia en _programa/.
# Como _programa está en Google Drive, la otra PC recibe los archivos por Drive y solo tiene que reiniciar.
REPO_RAW = os.environ.get("SUNDESIGN_REPO_RAW") or "https://raw.githubusercontent.com/liostei-afk/expo-apk/claude/jolly-turing-4bu4t0/video-agent/"
PROG_DIR = APP_DIR.parent                     # _programa (contiene estudio-app y sundesign-editor-reels)
UPD = {"estado": "sin_revisar", "nueva": "", "error": "", "revisado": ""}


def _sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _bajar(url, timeout=30):
    import urllib.request
    req = urllib.request.Request(url + ("&" if "?" in url else "?") + f"t={int(time.time())}",
                                 headers={"User-Agent": "AppSundesign", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def buscar_actualizacion():
    """Compara con el manifiesto publicado; baja solo los archivos que cambiaron."""
    if PROG_DIR.name.lower() != "_programa" or "--sin-actualizar" in sys.argv:
        UPD.update(estado="desactivado")
        return
    import hashlib
    import urllib.parse
    UPD.update(estado="buscando", error="")
    try:
        man = json.loads(_bajar(REPO_RAW + "actualizacion.json").decode("utf-8"))
        nueva = man.get("version", "")
        UPD["revisado"] = now()
        if not nueva or nueva == VERSION:
            UPD.update(estado="al_dia", nueva="")
            return
        cambios = [(rel, h) for rel, h in man.get("archivos", {}).items()
                   if not (PROG_DIR / rel).is_file() or _sha(PROG_DIR / rel) != h]
        lock = PROG_DIR / ".actualizando"
        if cambios and lock.exists() and time.time() - lock.stat().st_mtime < 600:
            UPD.update(estado="otra_pc")   # la otra PC está actualizando; Drive trae los archivos
            return
        if cambios:
            lock.write_text(f"{now()} {VERSION} -> {nueva}\n", encoding="utf-8")
            try:
                bajados = []
                for rel, h in cambios:          # primero bajamos todo; si algo falla no se toca nada
                    data = _bajar(REPO_RAW + urllib.parse.quote(rel), 60)
                    if hashlib.sha256(data).hexdigest() != h:
                        raise ValueError(f"El archivo {rel} llegó incompleto")
                    bajados.append((rel, data))
                inst = read_json(PROG_DIR / ".instalado.json", {})
                copia = PROG_DIR / "_cambios-locales" / datetime.now().strftime("%Y-%m-%d_%H%M")
                for rel, data in bajados:
                    dest = PROG_DIR / rel
                    # si alguien cambió este archivo en la PC (por ej. Claude desde Cowork), se guarda una copia antes de pisarlo
                    if dest.is_file() and _sha(dest) != inst.get(rel):
                        (copia / rel).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(dest, copia / rel)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    tmp = dest.with_name(dest.name + ".nuevo")
                    tmp.write_bytes(data)
                    tmp.replace(dest)
            finally:
                lock.unlink(missing_ok=True)
        write_json(PROG_DIR / ".instalado.json", man.get("archivos", {}))
        UPD.update(estado="lista", nueva=nueva, cambios=len(cambios), notas=man.get("notas", ""))
    except Exception as e:  # sin internet, GitHub caído, etc.: se reintenta más tarde
        UPD.update(estado="error", error=str(e)[:200])


def actualizador():
    time.sleep(5)
    while True:
        buscar_actualizacion()
        time.sleep(3600)


def reiniciar_app():
    """Arranca la versión nueva (que cierra a esta, ver main) sin abrir otra ventana."""
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe" and exe.with_name("pythonw.exe").exists():
        exe = exe.with_name("pythonw.exe")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([str(exe), str(APP_DIR / "app.py"), "--sin-ventana"], cwd=str(APP_DIR), close_fds=True, **kw)


def crear_acceso_directo():
    """Crea/repara el ícono "App Sundesign" (Escritorio y menú Inicio) en Windows.
    Lo hace Python y no el .bat porque las rutas con emojis o acentos (p. ej. carpetas de
    Google Drive) se rompen al pasar por la consola; acá van en Unicode de punta a punta."""
    if os.name != "nt":
        return
    try:
        import base64
        exe = Path(sys.executable)
        if exe.name.lower() == "python.exe" and exe.with_name("pythonw.exe").exists():
            exe = exe.with_name("pythonw.exe")
        ico_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SundesignApp"
        ico_dir.mkdir(parents=True, exist_ok=True)
        ico = ico_dir / "icono.ico"
        if (APP_DIR / "icono.ico").exists():
            shutil.copyfile(APP_DIR / "icono.ico", ico)
        # El acceso directo de Windows (WScript.Shell) no guarda bien caracteres especiales
        # (la carpeta de Drive tiene uno), así que apunta a un lanzador en una ruta simple de la PC
        # que tiene guardada la ruta real en UTF-8.
        lanzador = ico_dir / "abrir_app_sundesign.pyw"
        lanzador.write_text(
            "# Abre la App Sundesign (lo crea la app; no editar)\n"
            "import os, sys, runpy\n"
            f"app = {str(APP_DIR / 'app.py')!r}\n"
            "os.chdir(os.path.dirname(app))\n"
            "sys.path.insert(0, os.path.dirname(app))\n"
            "sys.argv = [app]\n"
            "runpy.run_path(app, run_name='__main__')\n",
            encoding="utf-8")
        q = lambda x: "'" + str(x).replace("'", "''") + "'"
        ps = (
            "$ws = New-Object -ComObject WScript.Shell\n"
            "foreach ($f in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {\n"
            "  Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $f 'Estudio de Reels.lnk')\n"
            "  Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $f 'App Sundesign.lnk')\n"
            "  $l = $ws.CreateShortcut((Join-Path $f 'App Sundesign.lnk'))\n"
            f"  $l.TargetPath = {q(exe)}\n"
            f"  $l.Arguments = {q(chr(34) + str(lanzador) + chr(34))}\n"
            f"  $l.WorkingDirectory = {q(ico_dir)}\n"
            f"  $l.IconLocation = {q(str(ico) + ',0')}\n"
            "  $l.Description = 'App Sundesign - central de marketing'\n"
            "  $l.Save()\n"
            "}\n"
        )
        enc = base64.b64encode(ps.encode("utf-16-le")).decode()
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc],
                       timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print("No pude crear el acceso directo:", e)


def main():
    if already_running():
        info = running_info() or {}
        if info.get("version") == VERSION and info.get("carpeta") == str(ROOT):
            open_window()
            return
        # hay otra versión u otra carpeta abierta: la cerramos y arrancamos esta
        import urllib.request
        try:
            req = urllib.request.Request(f"http://{HOST}:{PORT}/api/apagar", data=b"{}", method="POST",
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=2)
        except Exception:
            pass
        for _ in range(20):
            time.sleep(0.25)
            if not already_running():
                break
        if already_running():
            open_window()  # una versión vieja que no se deja cerrar: hay que reiniciar la PC una vez
            return
    ensure_workspace()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    threading.Thread(target=crear_acceso_directo, daemon=True).start()
    threading.Thread(target=actualizador, daemon=True).start()
    if "--sin-ventana" not in sys.argv:
        threading.Timer(0.6, open_window).start()
    print(f"App Sundesign en http://{HOST}:{PORT}/  ·  carpeta: {ROOT}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def avisar_error():
    """Si la app no puede arrancar, guarda el error y lo muestra en una ventanita (en pyw no hay consola)."""
    import traceback
    txt = traceback.format_exc()
    try:
        d = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SundesignApp"
        d.mkdir(parents=True, exist_ok=True)
        (d / "error.txt").write_text(f"{datetime.now()}  version {VERSION}\n{APP_DIR}\n\n{txt}", encoding="utf-8")
    except Exception:
        pass
    print(txt)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, "La App Sundesign no pudo abrir.\n\n" + txt[-900:] +
                                             "\n\nMandale una captura de este mensaje a Claude.",
                                             "App Sundesign", 0x10)
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        avisar_error()
