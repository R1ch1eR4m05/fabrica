"""Hoja de contactos: junta fotogramas en una sola imagen para mirarlos de un vistazo (el movimiento de un plano).

    "$PY" hoja.py <P>/tresd/pruebas/c01p013_mov --cols 5 -o <P>/tresd/pruebas/c01p013_hoja.jpg
    "$PY" hoja.py a.jpg b.jpg c.jpg --cols 3 -o hoja.jpg

Acepta carpetas (todos sus .jpg/.png, en orden) o archivos sueltos. Cada celda lleva el nombre del fotograma.
`--ancho` es el ancho de cada celda en píxeles (480 por defecto); `--max` limita cuántos coge (reparte por igual).
Sirve para ver el MOVIMIENTO y la composición. Para dar un plano por bueno no basta: los fallos de geometría no se ven
a este tamaño (para eso, `recortes.py`).
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("entradas", nargs="+")
ap.add_argument("--cols", type=int, default=4)
ap.add_argument("--ancho", type=int, default=480)
ap.add_argument("--max", type=int, default=24)
ap.add_argument("-o", "--salida", required=True)
a = ap.parse_args()

rutas: list[Path] = []
for e in a.entradas:
    p = Path(e)
    if p.is_dir():
        rutas += sorted([x for x in p.iterdir() if x.suffix.lower() in (".jpg", ".jpeg", ".png")])
    elif p.exists():
        rutas.append(p)
if len(rutas) > a.max > 1:
    paso = (len(rutas) - 1) / (a.max - 1)
    rutas = [rutas[round(i * paso)] for i in range(a.max)]
if not rutas:
    raise SystemExit("no hay imágenes")
primera = Image.open(rutas[0])
alto = round(a.ancho * primera.height / primera.width)
filas = (len(rutas) + a.cols - 1) // a.cols
hoja = Image.new("RGB", (a.cols * a.ancho, filas * alto), (0, 0, 0))
d = ImageDraw.Draw(hoja)
for i, r in enumerate(rutas):
    im = Image.open(r).convert("RGB").resize((a.ancho, alto), Image.Resampling.LANCZOS)
    x, y = (i % a.cols) * a.ancho, (i // a.cols) * alto
    hoja.paste(im, (x, y))
    d.rectangle((x, y, x + 8 + 7 * len(r.stem), y + 16), fill=(0, 0, 0))
    d.text((x + 4, y + 2), r.stem, fill=(255, 214, 10))
Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
hoja.save(a.salida, quality=88)
print(a.salida, f"{len(rutas)} fotogramas")
