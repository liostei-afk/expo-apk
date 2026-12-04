#!/usr/bin/env python3
"""Arma las placas de un carrusel, una foto o una historia con el estilo de Sundesign.

Uso:
    python carrusel.py plan.json carpeta_salida [--prefijo carrusel_v1]

plan.json:
{
  "formato": "carrusel",          # carrusel / post: 1080x1350 · historia: 1080x1920
  "base": "ruta/donde/están/las/fotos",   # opcional: las rutas de "foto" son relativas a esta carpeta
  "placas": [
    {"tipo": "portada", "foto": "brutos/sofa.jpg", "titulo": "3 errores al elegir un sofá cama", "texto": "Deslizá →"},
    {"tipo": "punto", "numero": 1, "foto": "brutos/medir.jpg", "titulo": "No medir el living", "texto": "Medí el espacio abierto, no cerrado."},
    {"tipo": "texto", "titulo": "¿Y el colchón?", "texto": "Preguntá qué hay debajo: espuma, resortes, densidad."},
    {"tipo": "cierre", "titulo": "¿Dudas con tu sofá cama?", "texto": "Escribinos por WhatsApp\nShowroom en Caballito"}
  ]
}

- "portada": foto de fondo a pantalla completa, título grande amarillo abajo.
- "punto": foto arriba, franja oscura abajo con número, título y texto.
- "texto": placa sin foto (fondo oscuro), título amarillo y texto blanco.
- "cierre": fondo blanco, logo, título y llamado a la acción.
Si una placa con foto no tiene foto, se arma como "texto".
Salida: <prefijo>_01.png, <prefijo>_02.png, … (PNG listos para subir).
"""
import argparse
import json
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:
    sys.exit("Falta Pillow: pip install pillow")

HERE = Path(__file__).resolve().parent
FONTS = HERE.parent / "assets" / "fonts"
LOGO = HERE.parent / "assets" / "logo_circulo.png"
BRAND = json.loads((HERE.parent / "references" / "marca.json").read_text(encoding="utf-8"))
AMARILLO = BRAND.get("color_acento", "#F9D20A")
OSCURO = BRAND.get("color_caja", "#1E1E1C")
M = 80  # margen


def font(name, size):
    try:
        return ImageFont.truetype(str(FONTS / name), size)
    except OSError:
        return ImageFont.load_default()


def wrap(draw, text, fnt, width):
    text = str(text or "").replace("→", "»").replace("←", "«")  # las fuentes de la marca no traen flechas
    lines = []
    for par in str(text or "").split("\n"):
        cur = ""
        for w in par.split():
            t = (cur + " " + w).strip()
            if draw.textlength(t, font=fnt) <= width or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return [x for x in lines]


def fit(draw, text, name, size, width, max_lines):
    """Achica la letra hasta que el texto entre en max_lines renglones."""
    while size > 28:
        f = font(name, size)
        lines = wrap(draw, text, f, width)
        if len(lines) <= max_lines:
            return f, lines
        size -= 6
    f = font(name, size)
    return f, wrap(draw, text, f, width)


def block(draw, lines, fnt, x, y, fill, gap=1.15):
    h = int(fnt.size * gap)
    for ln in lines:
        draw.text((x, y), ln, font=fnt, fill=fill)
        y += h
    return y


def block_h(lines, fnt, gap=1.15):
    return int(fnt.size * gap) * len(lines)


def cover(path, w, h):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(0.5, 0.45))


def gradient(w, h, top=0, bottom=220):
    g = Image.new("L", (1, h))
    for yy in range(h):
        g.putpixel((0, yy), int(top + (bottom - top) * (yy / max(1, h - 1)) ** 1.6))
    return Image.merge("RGBA", [Image.new("L", (w, h), 0)] * 3 + [g.resize((w, h))])


def logo(im, size, x, y):
    if LOGO.exists():
        lg = Image.open(LOGO).convert("RGBA").resize((size, size), Image.LANCZOS)
        im.paste(lg, (x, y), lg)


def placa(p, W, H, base, n, total):
    tipo = p.get("tipo", "punto")
    foto = (base / p["foto"]) if p.get("foto") else None
    if tipo in ("portada", "punto") and not (foto and foto.exists()):
        if foto:
            print(f"  ! no encontré la foto {foto}: la placa {n} va sin foto", file=sys.stderr)
        tipo = "texto"
    im = Image.new("RGB", (W, H), OSCURO)
    d = ImageDraw.Draw(im)
    tw = W - 2 * M

    if tipo == "portada":
        im.paste(cover(foto, W, H), (0, 0))
        im.paste(Image.new("RGB", (W, H)), (0, 0), gradient(W, H, 0, 235).split()[3])
        d = ImageDraw.Draw(im)
        ft, tl = fit(d, (p.get("titulo") or "").upper(), "Anton-Regular.ttf", 120, tw, 4)
        fs, sl = fit(d, p.get("texto", ""), "Oswald-Variable.ttf", 46, tw, 2)
        y = H - M - block_h(tl, ft) - (block_h(sl, fs) + 24 if p.get("texto") else 0)
        y = block(d, tl, ft, M, y, AMARILLO)
        if p.get("texto"):
            block(d, sl, fs, M, y + 24, "#FFFFFF")
        logo(im, 120, W - M - 120, M)

    elif tipo == "punto":
        fh = int(H * 0.58)
        im.paste(cover(foto, W, fh), (0, 0))
        y = fh + 50
        if p.get("numero") is not None:
            fn = font("Anton-Regular.ttf", 90)
            d.text((M, y - 10), str(p["numero"]), font=fn, fill=AMARILLO)
            x0 = M + int(d.textlength(str(p["numero"]), font=fn)) + 30
        else:
            x0 = M
        ft, tl = fit(d, p.get("titulo", ""), "Anton-Regular.ttf", 70, W - M - x0, 2)
        y = block(d, tl, ft, x0, y, AMARILLO) + 18
        fs, sl = fit(d, p.get("texto", ""), "Oswald-Variable.ttf", 44, tw, max(2, (H - y - M - 40) // 52))
        block(d, sl, fs, M, y, "#FFFFFF", 1.25)

    elif tipo == "cierre":
        im = Image.new("RGB", (W, H), BRAND.get("color_fondo_cierre", "#FFFFFF"))
        d = ImageDraw.Draw(im)
        ls = 260
        logo(im, ls, (W - ls) // 2, int(H * 0.16))
        ft, tl = fit(d, p.get("titulo", ""), "Anton-Regular.ttf", 84, tw, 3)
        y = int(H * 0.16) + ls + 70
        for ln in tl:
            d.text(((W - d.textlength(ln, font=ft)) / 2, y), ln, font=ft, fill=BRAND.get("color_texto_cierre", OSCURO))
            y += int(ft.size * 1.15)
        fs, sl = fit(d, p.get("texto", ""), "Oswald-Variable.ttf", 50, tw - 80, 4)
        y += 40
        for ln in sl:
            wln = d.textlength(ln, font=fs)
            d.rounded_rectangle(((W - wln) / 2 - 24, y - 8, (W + wln) / 2 + 24, y + fs.size + 14), 14, fill=AMARILLO)
            d.text(((W - wln) / 2, y), ln, font=fs, fill=OSCURO)
            y += int(fs.size * 1.7)

    else:  # texto
        ft, tl = fit(d, p.get("titulo", ""), "Anton-Regular.ttf", 96, tw, 4)
        fs, sl = fit(d, p.get("texto", ""), "Oswald-Variable.ttf", 50, tw, 8)
        hh = block_h(tl, ft) + (40 + block_h(sl, fs, 1.3) if p.get("texto") else 0)
        y = (H - hh) // 2
        y = block(d, tl, ft, M, y, AMARILLO) + 40
        if p.get("texto"):
            block(d, sl, fs, M, y, "#FFFFFF", 1.3)
        logo(im, 90, W - M - 90, H - M - 90)

    if total > 1 and tipo != "cierre":  # contador 2/5 arriba a la derecha (no en la portada)
        if n > 1:
            fc = font("Oswald-Variable.ttf", 34)
            t = f"{n}/{total}"
            d = ImageDraw.Draw(im)
            wt = d.textlength(t, font=fc)
            d.rounded_rectangle((W - M - wt - 20, M - 10, W - M + 4, M + 40), 22, fill=OSCURO)
            d.text((W - M - wt - 8, M - 4), t, font=fc, fill="#FFFFFF")
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("salida")
    ap.add_argument("--prefijo", default="carrusel_v1")
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    W, H = (1080, 1920) if plan.get("formato") == "historia" else (1080, 1350)
    base = Path(plan.get("base") or Path(a.plan).parent)
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    placas = plan.get("placas", [])
    if not placas:
        sys.exit("El plan no tiene placas")
    for n, p in enumerate(placas, 1):
        f = out / f"{a.prefijo}_{n:02d}.png"
        placa(p, W, H, base, n, len(placas)).save(f, optimize=True)
        print(f)


if __name__ == "__main__":
    main()
