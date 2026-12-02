"""Prepara la carpeta 3D de un proyecto: <PROYECTO>/tresd/, con la caja de herramientas y las fichas de dirección.

    "$PY" iniciar.py --proyecto <PROYECTO>                    la primera vez
    "$PY" iniciar.py --proyecto <PROYECTO> --actualiza-caja   trae de la skill la caja genérica más reciente (comun, escena,
                                                             enlaces, transiciones); no toca nada de lo que es del vídeo

Copia la plantilla de la skill SIN pisar nada que ya exista:

  tresd/BIBLIA.md               la biblia 3D de ESTE vídeo: el mundo, las luces, los registros. Se rellena al diseñar.
  tresd/mundo.json              la paleta y las tipografías del vídeo (las leen la caja 3D y el pintor de texturas)
  tresd/lib/comun.py            la caja de herramientas (render, materiales, texto, cámara, papel, pantallas…)
  tresd/lib/escena.py           el compositor: escenario + pieza + cámara única; rachas con la cámara viajando
  tresd/lib/enlaces.py          los enlaces exactos con el vídeo real
  tresd/lib/transiciones.py     pantallas con vídeo vivo y el fundido del fotograma del corte
  tresd/lib/escenario.py        EL MUNDO: superficie, luces, fondo y atrezo. Viene uno neutro de arranque: se reescribe.
  tresd/lib/p_demo.py           la pieza mínima que cumple el contrato (para probar que todo funciona)
  tresd/pinta.py                el pintor de texturas 2D (papeles, etiquetas, interfaces) con Pillow
  tresd/pinta_demo.py           un ejemplo de pintor
  tresd/ideas.json, extras.json, ambientes.json, familias.json, enlaces_elegidos.json    la dirección, plano a plano

y crea tresd/pruebas/, renders/, registros/ y tex/. Lo que se escribe después (un módulo `p_<familia>.py` por familia de
planos, sus pintores `pinta_<modulo>.py`) va en esas mismas carpetas y es del vídeo: no se comparte con otros.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402

CAJA_GENERICA = ("lib/comun.py", "lib/escena.py", "lib/enlaces.py", "lib/transiciones.py", "lib/p_demo.py")


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Crea <PROYECTO>/tresd/ con la caja 3D y las fichas de dirección.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--actualiza-caja", action="store_true",
                    help="vuelve a copiar la caja genérica desde la skill (guarda la anterior como .anterior)")
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto, con_tresd=False)
    tresd = proy / "tresd"
    nuevos, puestos_al_dia, estaban = [], [], 0
    for origen in sorted(_base.PLANTILLA.rglob("*")):
        if origen.is_dir() or "__pycache__" in origen.parts or origen.suffix == ".pyc":
            continue
        rel = origen.relative_to(_base.PLANTILLA).as_posix()
        destino = tresd / rel
        if destino.exists():
            if a.actualiza_caja and rel in CAJA_GENERICA and destino.read_bytes() != origen.read_bytes():
                shutil.copyfile(destino, destino.with_name(destino.name + ".anterior"))
                shutil.copyfile(origen, destino)
                puestos_al_dia.append(rel)
            else:
                estaban += 1
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origen, destino)
        nuevos.append(rel)
    for carpeta in ("pruebas", "renders", "registros", "tex"):
        (tresd / carpeta).mkdir(parents=True, exist_ok=True)
    # los fotogramas por segundo del vídeo, a la vista de la caja 3D (dentro de Blender no se lee el montaje)
    ruta_mundo = tresd / "mundo.json"
    mundo = _base.lee(ruta_mundo, {}) or {}
    fps = _base.fps(proy)
    if mundo.get("fps") != fps and (proy / "montaje" / "montaje.json").exists():
        mundo["fps"] = fps
        _base.escribe(ruta_mundo, mundo)
    fuentes = sorted(p.name for p in (proy / "fuentes").glob("*.ttf")) if (proy / "fuentes").is_dir() else []
    print(f"{tresd}: {len(nuevos)} archivos nuevos, {estaban} ya estaban" + (f", {len(puestos_al_dia)} puestos al día ({', '.join(puestos_al_dia)})" if puestos_al_dia else ""))
    print(f"fps: {fps} · tipografías del proyecto en fuentes/: {', '.join(fuentes) if fuentes else 'ninguna todavía (fuentes.py las trae)'}")
    if nuevos:
        print("Ahora: 1) diseña el mundo y escríbelo en tresd/BIBLIA.md y tresd/mundo.json; 2) reescribe tresd/lib/escenario.py; "
              "3) prueba con la pieza de demostración (references/3d-render.md).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
