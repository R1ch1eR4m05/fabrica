"""Hojas para AUDITAR los clips de vídeo generados: una fila por plano con cuatro fotogramas grandes.

    "$PY" clips_hoja.py --proyecto <P>                      todos los clips generados (k01, k02…)
    "$PY" clips_hoja.py --proyecto <P> k45 k46              esos
    "$PY" clips_hoja.py --proyecto <P> --desde 45           los kNN con NN >= 45

→ <P>/tresd/pruebas/clips_rev_1.jpg, _2.jpg … Cada fila dice qué plano es (k45.2), cuánto dura, en qué plano del montaje
se usa y cómo empieza su descripción.

Para qué: la generación de vídeo falla con las letras. Un teclado sale con cifras repetidas, una pantalla con
galimatías, un folio con pseudotexto; y a veces asoma la cara nítida de alguien inventado. En miniatura no se ve.
Antes de dar por bueno el metraje se mira cada plano aquí y se apunta:

- lo que lleva LETRAS, CIFRAS o INTERFACES a foco → se rehace en 3D: una entrada en tresd/extras.json (ver
  references/3d-mundo.md, «Lo que lleva letras se hace con render»);
- lo que tiene una cara inventada y nítida, o cualquier otro fallo → se cambia por otro plano ya generado
  (tresd/cambios.json: {"c02p031": "k27.3"}), sin gastar créditos, o se repite una vez.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Hojas de auditoría de los clips generados (texto, caras).")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("clips", nargs="*")
    ap.add_argument("--desde", type=int, default=0)
    ap.add_argument("--filas", type=int, default=6)
    ap.add_argument("--ancho", type=int, default=480)
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto, con_tresd=False)
    tresd = proy / "tresd"
    indice = _base.lee(proy / "higgsfield" / "clips" / "clips.json", {}) or {}
    if not indice:
        raise SystemExit("No hay clips todavía (higgsfield/clips/clips.json).")
    tabla = _base.lee(proy / "higgsfield" / "produccion.json", {}) or {}
    m = _base.lee(tresd / "original" / "montaje.json") or _base.lee(proy / "montaje" / "montaje.json") or {"capitulos": []}
    uso: dict[str, list] = {}
    for c in m["capitulos"]:
        for p in c["planos"]:
            ref = p.get("ref") or (tabla.get(p["clave"]) if p.get("clave") in tabla else None)
            if isinstance(ref, str):
                uso.setdefault(ref, []).append((p["id"], p.get("desc", "")))
    nombres = a.clips or [k for k in indice if not indice[k].get("tresd") and (not a.desde or (k[1:].isdigit() and int(k[1:]) >= a.desde))]
    filas = [(k, pl) for k in nombres if k in indice for pl in indice[k]["planos"]]
    if not filas:
        raise SystemExit("Ningún clip cumple eso.")
    alto = round(a.ancho * 9 / 16)
    tmp = tresd / "pruebas" / "_clips_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = _base.entorno(proy)
    for h in range(0, len(filas), a.filas):
        trozo = filas[h:h + a.filas]
        hoja = Image.new("RGB", (4 * a.ancho, len(trozo) * (alto + 22)), (0, 0, 0))
        d = ImageDraw.Draw(hoja)
        for i, (k, pl) in enumerate(trozo):
            dur = pl["salida"] - pl["entrada"]
            for j, u in enumerate((0.04, 0.36, 0.68, 0.97)):
                t = pl["entrada"] + dur * u
                f = tmp / f"{k}-{pl['n']}-{j}.jpg"
                subprocess.run([_base.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", indice[k]["archivo"],
                                "-frames:v", "1", "-vf", f"scale={a.ancho}:{alto}", "-q:v", "3", str(f)], check=False, env=env)
                if f.exists():
                    hoja.paste(Image.open(f), (j * a.ancho, i * (alto + 22) + 22))
            ref = f"{k}.{pl['n']}"
            usos = uso.get(ref, [])
            donde = " ".join(u[0] for u in usos) or "(sin usar)"
            desc = (usos[0][1] if usos else "")[:150]
            d.text((6, i * (alto + 22) + 5), f"{ref}  {dur:.1f}s  {donde}  ·  {desc}", fill=(255, 214, 10))
        destino = tresd / "pruebas" / f"clips_rev_{h // a.filas + 1}.jpg"
        hoja.save(destino, quality=86)
        print(destino)
    print(len(filas), "planos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
