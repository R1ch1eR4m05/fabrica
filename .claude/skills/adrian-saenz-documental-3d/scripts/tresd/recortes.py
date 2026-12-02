"""Recortes a TAMAÑO REAL de un plano 3D: lo que no se ve en una miniatura.

    "$PY" recortes.py --proyecto <P> --ids c01p007,c01p008              → <P>/tresd/pruebas/rec_c01p007_f0001.jpg …
    "$PY" recortes.py --proyecto <P> --ids c01p007 --todo               el fotograma entero, en cuatro cuartos
    "$PY" recortes.py --proyecto <P> --ids c01p007 --fotogramas 1,40,medio,ultimo
    "$PY" recortes.py <P>/tresd/pruebas/c01p007_f0090.jpg [más.jpg …]   cualquier imagen suelta (una prueba a --pct 100)

Los fallos de geometría («clipping»: un objeto atravesado por otro o cortado por el borde del cuadro, una pestaña que
flota, un plano de luz del fondo con un mordisco, una cara duplicada que deja un canto desplazado) NO se ven en una
hoja de miniaturas ni en un fotograma reducido: quien ve el vídeo a pantalla completa sí los ve. Por eso cada plano se
mira aquí antes de darlo por bueno, en el primer fotograma, el central y el último:

- por defecto, una hoja de «bordes» por fotograma: las cuatro esquinas, los cuatro centros de borde y el centro, cada
  trozo a escala 1:1 (nueve trozos de un cuarto de ancho: 1440×810 px para un 1920×1080, que se lee sin reducir);
- con `--todo`, además, el fotograma entero partido en cuatro cuartos que se solapan (cuatro imágenes a escala 1:1).

Qué mirar: las esquinas (atrezo cortado por el cuadro), el fondo desenfocado (planos de luz recortados en escalón),
los bordes de cada objeto (dobles cantos, cosas que se atraviesan), lo que flota y lo que asoma detrás del sujeto.
Lo que no se pueda arreglar bien, se quita: un fondo limpio es mejor que un fondo con un fallo.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402

NOMBRES = ("arriba izq", "arriba", "arriba der", "izq", "centro", "der", "abajo izq", "abajo", "abajo der")


def bordes(im: Image.Image) -> Image.Image:
    """Nueve trozos a escala 1:1 (esquinas, centros de borde y centro), cada uno de un cuarto del ancho y del alto."""
    w, h = im.size
    tw, th = w // 4, h // 4
    xs, ys = (0, (w - tw) // 2, w - tw), (0, (h - th) // 2, h - th)
    hoja = Image.new("RGB", (3 * tw + 8, 3 * th + 8), (40, 0, 60))
    d = ImageDraw.Draw(hoja)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            hoja.paste(im.crop((x, y, x + tw, y + th)), (i * (tw + 4), j * (th + 4)))
            d.text((i * (tw + 4) + 5, j * (th + 4) + 4), NOMBRES[j * 3 + i], fill=(255, 214, 10))
    return hoja


def cuartos(im: Image.Image) -> list[tuple[str, Image.Image]]:
    """El fotograma entero en cuatro cuartos que se solapan un 10 %, a escala 1:1."""
    w, h = im.size
    tw, th = int(w * 0.55), int(h * 0.55)
    return [(n, im.crop((x, y, x + tw, y + th))) for n, x, y in
            (("q1-arriba-izq", 0, 0), ("q2-arriba-der", w - tw, 0), ("q3-abajo-izq", 0, h - th), ("q4-abajo-der", w - tw, h - th))]


def saca(origen: Path, destino_base: Path, todo: bool) -> list[Path]:
    im = Image.open(origen).convert("RGB")
    hechos = []
    ruta = destino_base.with_name(destino_base.name + ".jpg")
    bordes(im).save(ruta, quality=93)
    hechos.append(ruta)
    if todo:
        for n, trozo in cuartos(im):
            r = destino_base.with_name(f"{destino_base.name}_{n}.jpg")
            trozo.save(r, quality=93)
            hechos.append(r)
    return hechos


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Recortes a tamaño real para cazar fallos de geometría.")
    ap.add_argument("imagenes", nargs="*")
    ap.add_argument("--proyecto", default="")
    ap.add_argument("--ids", default="")
    ap.add_argument("--fotogramas", default="1,medio,ultimo")
    ap.add_argument("--todo", action="store_true", help="además, el fotograma entero en cuatro cuartos a escala 1:1")
    a = ap.parse_args()
    hechos: list[Path] = []
    for x in a.imagenes:
        p = Path(x)
        if not p.exists():
            print("no existe", p)
            continue
        hechos += saca(p, p.with_name("rec_" + p.stem), a.todo)
    if a.ids:
        if not a.proyecto:
            ap.error("--ids necesita --proyecto")
        proy = _base.proyecto(a.proyecto)
        tresd = proy / "tresd"
        encargos = {e["id"]: e for e in (_base.lee(tresd / "encargos.json", []) or [])}
        (tresd / "pruebas").mkdir(parents=True, exist_ok=True)
        for ident in _base.sin_comodines(a.ids):
            e = encargos.get(ident)
            carpeta = tresd / "renders" / ident
            if e is None or not carpeta.is_dir():
                print(f"{ident}: sin render")
                continue
            n = e["fotogramas"]
            for marca in _base.sin_comodines(a.fotogramas):
                f = {"medio": (n + 1) // 2, "ultimo": n, "último": n, "primero": 1}.get(marca) or (int(marca) if marca.isdigit() else 0)
                ruta = carpeta / f"{max(1, min(n, f)):04d}.png"
                if not f or not ruta.exists():
                    print(f"{ident}: no tengo el fotograma {marca}")
                    continue
                hechos += saca(ruta, tresd / "pruebas" / f"rec_{ident}_f{max(1, min(n, f)):04d}", a.todo)
    for r in hechos:
        print(r)
    if not hechos:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
