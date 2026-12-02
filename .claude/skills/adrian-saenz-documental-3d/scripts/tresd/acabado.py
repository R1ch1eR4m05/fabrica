"""El acabado común de todo el vídeo (metraje real y 3D juntos): un halo cálido apenas visible en las altas luces
(halación de película) y una viñeta suave. Es OPCIONAL y se pasa UNA vez, al final, sobre el MP4 ya montado: une los dos
materiales para que no parezcan de dos vídeos distintos.

    "$PY" acabado.py <titulo>.mp4 [-o salida.mp4] [--fuerza 0.38] [--crf 15]
    "$PY" acabado.py --prueba fotograma.jpg           (deja fotograma_acab.jpg para compararlo antes de decidir)

No toca el sonido (se copia tal cual). Sin `-o`, escribe `<nombre>-acabado.mp4` al lado. Pruébalo primero en un
fotograma de metraje y en uno de 3D: si el mundo del vídeo es luminoso o de color plano, puede sobrar.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def filtro(fuerza: float) -> str:
    return ("format=gbrp,split=2[a][b];"
            "[b]lutrgb=r='clip((val-150)*2.6,0,255)':g='clip((val-165)*2.2,0,255)':b='clip((val-185)*2.0,0,255)',"
            "gblur=sigma=22,colorchannelmixer=rr=1.0:gg=0.55:bb=0.32[h];"
            f"[a][h]blend=all_mode=screen:all_opacity={fuerza:.2f},vignette=angle=PI/5.6:eval=init,format=yuv420p")


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Halación suave y viñeta sobre el vídeo ya montado.")
    ap.add_argument("video", nargs="?")
    ap.add_argument("-o", "--salida", default="")
    ap.add_argument("--fuerza", type=float, default=0.38)
    ap.add_argument("--crf", type=int, default=15)
    ap.add_argument("--prueba", default="")
    a = ap.parse_args()
    ff, env = _base.ffmpeg(), _base.entorno()
    if a.prueba:
        p = Path(a.prueba)
        destino = p.with_name(p.stem + "_acab.jpg")
        r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(p), "-filter_complex", filtro(a.fuerza), "-q:v", "2", str(destino)], env=env)
        print(destino)
        return r.returncode
    if not a.video:
        ap.error("falta el vídeo")
    v = Path(a.video)
    destino = Path(a.salida) if a.salida else v.with_name(v.stem + "-acabado.mp4")
    r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-stats", "-y", "-i", str(v), "-filter_complex", filtro(a.fuerza) + "[v]",
                        "-map", "[v]", "-map", "0:a?", *_base.codec_video(a.crf, "slow"), "-pix_fmt", "yuv420p",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-c:a", "copy", "-movflags", "+faststart", str(destino)],
                       env=env)
    print(destino)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
