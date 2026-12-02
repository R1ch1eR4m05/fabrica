"""Escribe tresd/sonidos.json: un barrido suave en cada viaje de cámara entre dos planos 3D de una racha que no tenga
ya un efecto de sonido al lado (los del montaje original se conservan tal cual: los copia sustituye.py).

    "$PY" sonidos_plan.py --proyecto <P> [--sonido whoosh-suave] [--vol 0.45]

El barrido es con corte en el cambio de plano: el sonido se pone 0,12 s antes del final del plano que se deja, para que
su ataque caiga sobre el corte. No se añade si a menos de 0,3 s ya suena algo (un golpe, un pop, otro barrido).
`--sonido` es el nombre de un efecto de la skill (motor/sfx/) o del proyecto (sfx/). Se lanza después de `encargos.py`.
A mano se puede añadir lo que haga falta en el mismo archivo: {id: [{"nombre": "golpe", "t": 1.2, "vol": 0.6}]}.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402

ANTES = 0.12
CERCA = 0.30


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Un sonido de barrido en cada viaje de cámara entre planos 3D seguidos.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--sonido", default="whoosh")
    ap.add_argument("--vol", type=float, default=0.45)
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    tresd = proy / "tresd"
    m = _base.montaje_original(proy)
    ev = _base.lee(tresd / "original" / "eventos.json", {}) or {}
    secs = _base.lee(tresd / "secuencias.json", []) or []
    donde = {}                                   # id → (capítulo, t dentro del capítulo, duración)
    for c in m["capitulos"]:
        t = 0.0
        for p in c["planos"]:
            donde[p["id"]] = (c["id"], p.get("t", t), p["d"])
            t = p.get("t", t) + p["d"]
    previo = _base.lee(tresd / "sonidos.json", {}) or {}
    a_mano = {k: [s for s in v if not s.get("_barrido")] for k, v in previo.items()}
    out = {k: v for k, v in a_mano.items() if v}
    puestos, saltados = 0, 0
    for r in secs:
        for x, _y in zip(r, r[1:]):
            if x not in donde:
                continue
            cap, ta, da = donde[x]
            corte = ta + da
            cerca = [e for e in ev.get(cap, []) if e.get("sfx") and abs(e["t"] - corte) <= CERCA]
            if cerca:
                saltados += 1
                continue
            out.setdefault(x, []).append({"nombre": a.sonido, "t": round(max(0.0, da - ANTES), 3), "vol": a.vol, "_barrido": True})
            puestos += 1
    _base.escribe(tresd / "sonidos.json", out)
    print(f"{puestos} barridos nuevos en {len(out)} planos · {saltados} viajes ya tenían un sonido al lado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
