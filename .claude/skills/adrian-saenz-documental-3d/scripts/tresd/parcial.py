"""Entrega parcial: los primeros minutos del vídeo TERMINADOS (con su 3D, su revisión y su sonido) sin esperar al resto.

Un vídeo pesado tarda horas en renderizarse. El usuario puede querer ver cómo queda antes de que acabe todo: se
terminan uno o dos capítulos y se le enseña eso, tal como va a quedar.

    "$PY" parcial.py render --proyecto <P> --capitulos c01,c02 [--calidad final]
        Lanza el render de la skill, pero SOLO esos capítulos: de los demás se deja el mp4 que hubiera (el de la
        maqueta o el de una versión anterior) y no se les pasa revisión. Sus marcas se restauran al acabar, para que
        el render completo de más adelante sí los rehaga. Antes: cola.py --capitulos c01,c02 → plan.py montar →
        sustituye.py --solo c01,c02 → banda.py.

    "$PY" parcial.py entrega --proyecto <P> --hasta c02 [--calidad final] [--corta]
        Del vídeo que dejó el paso anterior, se queda con el principio hasta el final de ese capítulo (o hasta un
        segundo: --hasta 135.08), con un fundido corto a negro y a silencio. Por defecto el resto queda en negro hasta
        la duración total (se ve cuánto falta); con --corta, el archivo acaba ahí.
        → <P>/<titulo>-parcial[-borrador].mp4

El borrador es para mirar el montaje (no pasa la escucha de la mezcla); lo que se enseña como «así queda», en final.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def render(proy: Path, solo: list[str], calidad: str) -> None:
    sys.path.insert(0, str(_base.SCRIPTS))
    import render as R  # noqa: PLC0415  (el render.py de la skill)

    carpeta_r = proy / "montaje" / "render"
    carpeta_r.mkdir(parents=True, exist_ok=True)
    marcas = {p: p.read_bytes() for p in carpeta_r.glob(f"c*-{calidad}.json") if p.name.split("-")[0] not in solo}
    de_serie, antes_serie, despues_serie = R.renderizar, R.rv.revisar_antes, R.rv.revisar_despues

    def renderizar(carpeta, destino, fps, cal):
        if carpeta.name in solo or not destino.exists():
            return de_serie(carpeta, destino, fps, cal)
        R.log(f"[parcial] {carpeta.name}: en espera, se deja el render que había")
        return {"segundos": 0}

    def revisar_antes(base, cap, *a, **k):
        return antes_serie(base, cap, *a, **k) if cap["id"] in solo else {"fatales": []}

    def revisar_despues(base, cap, fps, video, res):
        if cap["id"] in solo:
            return despues_serie(base, cap, fps, video, res)
        return {"id": cap["id"], "v": R.rv.VERSION, "avisos": [], "observaciones": [], "segundos": {}}

    R.renderizar, R.rv.revisar_antes, R.rv.revisar_despues = renderizar, revisar_antes, revisar_despues
    if calidad == "borrador":                # el borrador es para mirar el montaje: no se pasa la revisión de oído
        R.rv.oido = lambda *a, **k: None
        R.rv.efectos_sobre_voz = lambda *a, **k: None
    sys.argv = ["render.py", "--proyecto", str(proy), "--calidad", calidad, "--solo", ",".join(solo), "--revision", "rapida"]
    try:
        R.main()
    finally:
        for p in carpeta_r.glob(f"c*-{calidad}.json"):       # los que quedan en espera vuelven a como estaban
            if p.name.split("-")[0] in solo:
                continue
            if p in marcas:
                p.write_bytes(marcas[p])
            else:
                p.unlink(missing_ok=True)


def entrega(proy: Path, hasta_txt: str, calidad: str, corta: bool) -> int:
    sys.path.insert(0, str(_base.SCRIPTS))
    import render as R  # noqa: PLC0415

    m = _base.lee(proy / "montaje" / "montaje.json")
    if not m:
        raise SystemExit("Falta montaje/montaje.json.")
    total = float(m["duracion"])
    cap = next((c for c in m["capitulos"] if c["id"] == hasta_txt), None)
    if cap is not None:
        hasta = float(cap["inicio"]) + float(cap["duracion"])
    else:
        try:
            hasta = float(hasta_txt.replace(",", "."))
        except ValueError:
            raise SystemExit(f"--hasta tiene que ser un capítulo ({', '.join(c['id'] for c in m['capitulos'])}) o un segundo") from None
    hasta = max(1.0, min(hasta, total))
    sufijo = "-borrador" if calidad == "borrador" else ""
    nombre = R.slug(m["video"].get("titulo", proy.name))
    origen = proy / f"{nombre}{sufijo}.mp4"
    destino = proy / f"{nombre}-parcial{sufijo}.mp4"
    if not origen.exists():
        raise SystemExit(f"No está {origen.name}: lanza antes `parcial.py render`.")
    orden = [_base.ffmpeg(), "-y", "-v", "error", "-i", str(origen),
             "-vf", f"fade=t=out:st={hasta - 0.5:.3f}:d=0.5",
             "-af", f"afade=t=out:st={hasta - 0.27:.3f}:d=0.26",      # en silencio antes de que empiece la frase siguiente
             *_base.codec_video(20 if calidad == "borrador" else 15, "medium"), "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{(hasta if corta else total):.3f}", str(destino)]
    r = subprocess.run(orden, env=_base.entorno(proy))
    if r.returncode == 0:
        print(f"{destino}: {destino.stat().st_size / 1e6:.1f} MB, {(hasta if corta else total):.2f} s, terminado hasta {hasta:.2f} s")
    return r.returncode


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Entrega parcial: los primeros capítulos terminados.")
    sub = ap.add_subparsers(dest="orden", required=True)
    r = sub.add_parser("render")
    r.add_argument("--proyecto", required=True)
    r.add_argument("--capitulos", required=True)
    r.add_argument("--calidad", choices=["borrador", "final"], default="final")
    e = sub.add_parser("entrega")
    e.add_argument("--proyecto", required=True)
    e.add_argument("--hasta", required=True, help="un capítulo (c02: hasta su final) o un segundo")
    e.add_argument("--calidad", choices=["borrador", "final"], default="final")
    e.add_argument("--corta", action="store_true", help="el archivo acaba ahí (sin el resto en negro)")
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto, con_tresd=False)
    if a.orden == "render":
        render(proy, _base.sin_comodines(a.capitulos), a.calidad)
        return 0
    return entrega(proy, a.hasta, a.calidad, a.corta)


if __name__ == "__main__":
    sys.exit(main())
