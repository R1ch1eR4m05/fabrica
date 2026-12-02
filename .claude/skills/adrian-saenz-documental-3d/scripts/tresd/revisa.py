"""Hojas de revisión de los planos 3D ya renderizados: una fila por plano con varios fotogramas y su exposición.

    "$PY" revisa.py --proyecto <P> --familia nodos            → <P>/tresd/pruebas/rev_nodos_1.jpg, _2.jpg …
    "$PY" revisa.py --proyecto <P> --ids c01p013,c01p014 [--cols 4]
    "$PY" revisa.py --proyecto <P> --todos

Cada fila lleva el id, la familia, la duración y, en rojo, lo que marque el control de exposición en alguno de sus
fotogramas (QUEMADO, DEMASIADA LUZ, LECHOSO, APAGADO, SIN COLOR). Imprime también la lista de planos con marcas.
Es la vista de conjunto: sirve para comparar planos entre sí (variedad, color, que no se repita un recurso). Los fallos
de geometría NO se ven aquí: cada plano se mira además a tamaño completo y por recortes (`recortes.py`).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402
from expo import mide  # noqa: E402


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Hojas de revisión de los planos 3D renderizados.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--familia", default="")
    ap.add_argument("--ids", default="")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--ancho", type=int, default=480)
    ap.add_argument("--filas", type=int, default=6)
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    tresd = proy / "tresd"
    encargos = _base.lee(tresd / "encargos.json", []) or []
    ids = set(_base.sin_comodines(a.ids))
    lista = [e for e in encargos if (a.todos or e["familia"] == a.familia or e["id"] in ids) and (tresd / "renders" / e["id"]).is_dir()]
    if not lista:
        print("no hay planos renderizados que cumplan eso")
        return 1
    primero = next((tresd / "renders" / e["id"] / "0001.png" for e in lista if (tresd / "renders" / e["id"] / "0001.png").exists()), None)
    proporcion = 9 / 16
    if primero:
        with Image.open(primero) as im:
            proporcion = im.height / im.width
    alto = round(a.ancho * proporcion)
    cols = max(2, a.cols)
    nombre = "todos" if a.todos else (a.familia or "ids")
    (tresd / "pruebas").mkdir(parents=True, exist_ok=True)
    hoja_n, marcados = 0, []
    for i in range(0, len(lista), a.filas):
        trozo = lista[i:i + a.filas]
        hoja = Image.new("RGB", (cols * a.ancho, len(trozo) * (alto + 22)), (0, 0, 0))
        d = ImageDraw.Draw(hoja)
        for fila, e in enumerate(trozo):
            n = e["fotogramas"]
            fs = [max(1, min(n, round(1 + (n - 1) * k / (cols - 1)))) for k in range(cols)]
            fs[0], fs[-1] = min(n, 3), max(1, n - 2)
            marcas = set()
            for col, f in enumerate(fs):
                ruta = tresd / "renders" / e["id"] / f"{f:04d}.png"
                if not ruta.exists():
                    continue
                _, m = mide(str(ruta))
                marcas |= set(m)
                im = Image.open(ruta).convert("RGB").resize((a.ancho, alto), Image.Resampling.LANCZOS)
                hoja.paste(im, (col * a.ancho, fila * (alto + 22) + 22))
                d.text((col * a.ancho + 4, fila * (alto + 22) + 24), f"f{f}", fill=(255, 214, 10))
            titulo = f"{e['id']}  {e['familia']}  {e['d']:.2f}s  L{e.get('ln', 0)}  " + " · ".join(str(x)[:38] for x in (e.get('pos') or [e.get('texto', '')])[:2])
            d.text((6, fila * (alto + 22) + 4), titulo, fill=(233, 237, 241))
            if marcas:
                d.text((cols * a.ancho - 360, fila * (alto + 22) + 4), "  ".join(sorted(marcas)), fill=(255, 83, 64))
                marcados.append((e["id"], sorted(marcas)))
        hoja_n += 1
        destino = tresd / "pruebas" / f"rev_{nombre}_{hoja_n}.jpg"
        hoja.save(destino, quality=86)
        print(destino)
    print(f"{len(lista)} planos · con marcas de exposición: {len(marcados)}")
    for ident, m in marcados:
        print("  ", ident, ", ".join(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
