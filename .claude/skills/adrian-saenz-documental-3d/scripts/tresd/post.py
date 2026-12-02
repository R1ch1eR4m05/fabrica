"""Pasa un plano 3D renderizado (tresd/renders/<id>/####.png) a un clip del proyecto y lo apunta en clips.json.

    "$PY" post.py --proyecto <P> c01p013 [c01p014 …]      los que se digan
    "$PY" post.py --proyecto <P> --todos                   todos los que tengan sus fotogramas completos

El clip queda en higgsfield/clips/x-<id>.mp4 (a los fotogramas por segundo del montaje, sin sonido) y se registra como
un clip más del proyecto con un solo plano, `x-<id>.1`, que dura exactamente lo que el plano del montaje. Si faltan
fotogramas, avisa y no lo toca. `--calidad 12` es el CRF (12: casi sin pérdida, porque el montaje lo vuelve a
codificar). La cola (`cola.py`) lo llama sola al acabar cada plano.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Fotogramas de un plano 3D → clip registrado en el proyecto.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--calidad", type=int, default=12)
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    tresd = proy / "tresd"
    clips = proy / "higgsfield" / "clips"
    fps = _base.fps(proy)
    encargos = {e["id"]: e for e in (_base.lee(tresd / "encargos.json", []) or [])}
    ids = list(encargos) if a.todos else a.ids
    clips.mkdir(parents=True, exist_ok=True)
    indice = _base.lee(clips / "clips.json", {}) or {}
    hechos, faltan = [], []
    for ident in ids:
        e = encargos.get(ident)
        carpeta = tresd / "renders" / ident
        if e is None or not carpeta.is_dir():
            if not a.todos:
                faltan.append(f"{ident}: sin carpeta de render")
            continue
        n = e["fotogramas"]
        presentes = [f for f in range(1, n + 1) if (carpeta / f"{f:04d}.png").exists()]
        if len(presentes) != n:
            if not a.todos or presentes:
                faltan.append(f"{ident}: {len(presentes)}/{n} fotogramas")
            continue
        destino = clips / f"x-{ident}.mp4"
        ultimo = max((carpeta / f"{f:04d}.png").stat().st_mtime for f in (1, n // 2 or 1, n))
        if not destino.exists() or destino.stat().st_mtime < ultimo:
            r = subprocess.run([_base.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-start_number", "1",
                                "-i", str(carpeta / "%04d.png"), "-frames:v", str(n),
                                "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", *_base.codec_video(a.calidad, "slow"),
                                "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
                                "-colorspace", "bt709", "-movflags", "+faststart", "-an", str(destino)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", env=_base.entorno(proy))
            if r.returncode != 0:
                faltan.append(f"{ident}: ffmpeg falló: {(r.stderr or '')[-300:]}")
                continue
        dur = round(n / fps, 3)
        indice[f"x-{ident}"] = {"archivo": str(destino), "duracion": dur, "fps": float(fps),
                                "planos": [{"n": 1, "entrada": 0.0, "salida": dur}], "umbral": 0.15, "tresd": True}
        hechos.append(ident)
    _base.escribe(clips / "clips.json", indice)
    print(f"{len(hechos)} clips 3D al día: {' '.join(hechos)}")
    for f in faltan:
        print("FALTA", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
