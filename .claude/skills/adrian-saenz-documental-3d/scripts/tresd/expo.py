"""Control de exposición y color de un fotograma (nada quemado, negros profundos, color con intención).

    "$PY" expo.py <P>/tresd/pruebas/c01p013_f0090.jpg [más.jpg …]

Para cada imagen dice: % quemado (>= 250), % casi blanco (>= 235), luminancia media, percentil 5 (negros), percentil 99
(el brillo más alto que de verdad se ve) y saturación media, y marca lo que no pasa:
  QUEMADO       más del 0,5 % de píxeles a 250 o más
  DEMASIADA LUZ más del 2,5 % casi blanco, o media por encima de 0,30
  LECHOSO       percentil 5 por encima de 0,06 (la bruma o un relleno están levantando los negros)
  APAGADO       percentil 99 por debajo de 0,45 (no hay nada que brille: falta un acento) o media por debajo de 0,035
  SIN COLOR     saturación media por debajo de 0,10
Son los umbrales de un mundo de luz baja y contrastada. Si el mundo de este vídeo es luminoso a propósito (un día de
verano, una mesa de luz), una marca puede ser una decisión y no un fallo: se dice en la biblia del vídeo y se mira a ojo.
Un fotograma de transición (un fundido, un fogonazo) puede saltarse una marca. Se arregla en la escena, no subiendo la
exposición.
"""
import sys

import numpy as np
from PIL import Image


def mide(ruta: str) -> tuple[dict, list[str]]:
    a = np.asarray(Image.open(ruta).convert("RGB"), dtype=np.float32) / 255.0
    lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    mx, mn = a.max(axis=2), a.min(axis=2)
    sat = np.where(mx > 0.04, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    visibles = mx > 0.08
    r = {"quemado": float((mx >= 250 / 255).mean() * 100), "casi_blanco": float((lum >= 235 / 255).mean() * 100),
         "media": float(lum.mean()), "p5": float(np.percentile(lum, 5)), "p99": float(np.percentile(lum, 99)),
         "sat": float(sat[visibles].mean()) if visibles.any() else 0.0}
    m = []
    if r["quemado"] > 0.5:
        m.append("QUEMADO")
    if r["casi_blanco"] > 2.5 or r["media"] > 0.30:
        m.append("DEMASIADA LUZ")
    if r["p5"] > 0.06:
        m.append("LECHOSO")
    if r["p99"] < 0.45 or r["media"] < 0.035:
        m.append("APAGADO")
    if r["sat"] < 0.10:
        m.append("SIN COLOR")
    return r, m


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    for ruta in sys.argv[1:]:
        r, m = mide(ruta)
        print(f"{ruta.replace(chr(92), '/').split('/')[-1]:38s} quemado {r['quemado']:.2f}%  casi blanco {r['casi_blanco']:.2f}%  media {r['media']:.3f}  "
              f"p5 {r['p5']:.3f}  p99 {r['p99']:.2f}  sat {r['sat']:.2f}  =>  {'  '.join(m) if m else 'bien'}")
