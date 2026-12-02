"""Repaso de los clips 3D YA TERMINADOS: tres fotogramas a tamaño completo de cada uno y la luz de todos sus fotogramas.

    "$PY" luz_clips.py --proyecto <P>                       todos los planos de tresd/encargos.json
    "$PY" luz_clips.py --proyecto <P> --ids c03p034,c03p035 esos

→ <P>/tresd/pruebas/final/<id>_a.jpg (el primer fotograma), <id>_b.jpg (el central) y <id>_c.jpg (el último)
→ <P>/tresd/registros/luz_clips.json  {id: {"n", "esperados", "media": [...], "negros": [...], "saltos": [...]}}

Para qué. Las hojas de conjunto y los recortes miran fotogramas sueltos de una prueba; esto mira el CLIP que va a ir
al montaje, entero. Caza lo que solo pasa en movimiento:

- `negros`: fotogramas casi negros (media < 5 de 255). Dos o tres en mitad de un barrido con corte entre dos piezas son
  la ráfaga oscura de ese barrido; ocho o doce seguidos al final de un plano con enlace son un soporte que no está (la
  limpieza de atrezo se lo llevó, o el fotograma del clip no se cargó). Uno o dos en el barrido de un enlace: el
  tablero es oscuro y la luz de viaje no llega; se sube con `"luz": 6` (o más) en ese enlace de enlaces_elegidos.json.
- `saltos`: un fotograma que cambia de golpe respecto al anterior Y al siguiente (un fogonazo, un fotograma suelto).
  En un corte de barrido es normal; en mitad de un plano, no.
- `n` distinto de `esperados`: el clip no dura lo que el plano; `encargos.py` y `cola.py --ids … --pisa`.

Los tres fotogramas de cada plano se miran DESPUÉS, uno a uno y a tamaño completo (references/3d-mundo.md, §8). Con
muchos planos se reparten por lotes de 15 entre revisores (subagentes) que solo miran y devuelven una lista; quien
dirige criba esa lista mirando él mismo cada «grave»: los revisores marcan mucho decorado como fallo.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Tres fotogramas y la luz de cada clip 3D terminado.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--hilos", type=int, default=3)
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    ff = _base.ffmpeg()
    enc = _base.lee(proy / "tresd" / "encargos.json", []) or []
    solo = {x for x in a.ids.split(",") if x}
    clips = proy / "higgsfield" / "clips"
    sal = proy / "tresd" / "pruebas" / "final"
    sal.mkdir(parents=True, exist_ok=True)

    def uno(e):
        ident, n = e["id"], int(e["fotogramas"])
        mp4 = clips / f"x-{ident}.mp4"
        if not mp4.exists():
            return ident, {"falta": True}
        for letra, f in (("a", 0), ("b", n // 2), ("c", n - 1)):
            subprocess.run([ff, "-y", "-v", "error", "-i", str(mp4), "-vf", "select=eq(n" + chr(92) + "," + str(f) + ")",
                            "-frames:v", "1", "-q:v", "3", str(sal / f"{ident}_{letra}.jpg")], check=False)
        r = subprocess.run([ff, "-v", "error", "-i", str(mp4), "-vf", "scale=64:36,format=gray", "-f", "rawvideo", "-"],
                           capture_output=True, check=False)
        px = np.frombuffer(r.stdout, dtype=np.uint8)
        k = len(px) // (64 * 36)
        m = px[:k * 64 * 36].reshape(k, -1).astype(float).mean(axis=1)
        negros = [int(i + 1) for i in np.where(m < 5.0)[0]]
        saltos = [int(i + 1) for i in range(1, k - 1)
                  if abs(m[i] - m[i - 1]) > 12 and abs(m[i] - m[i + 1]) > 12 and (m[i] - m[i - 1]) * (m[i] - m[i + 1]) > 0]
        return ident, {"n": int(k), "esperados": n, "media": [round(float(x), 1) for x in m], "negros": negros, "saltos": saltos}

    with ThreadPoolExecutor(max(1, a.hilos)) as ex:
        out = dict(ex.map(uno, [e for e in enc if not solo or e["id"] in solo]))
    previo = _base.lee(proy / "tresd" / "registros" / "luz_clips.json", {}) or {}
    previo.update(out)
    _base.escribe(proy / "tresd" / "registros" / "luz_clips.json", previo, sangria=None)
    faltan = [k for k, v in out.items() if v.get("falta")]
    mal = {k: v for k, v in out.items() if not v.get("falta") and (v["negros"] or v["saltos"] or v["n"] != v["esperados"])}
    print(f"{len(out)} clips · faltan {len(faltan)} {' '.join(faltan[:12])} · con negros, saltos o duración distinta: {len(mal)}")
    for k, v in mal.items():
        print(f"  {k}: negros {v['negros'][:10]} · saltos {v['saltos'][:10]} · {v['n']} de {v['esperados']} fotogramas")
    print(f"fotogramas para mirar: {sal}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
