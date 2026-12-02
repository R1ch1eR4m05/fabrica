"""Piezas 3D para un SHORT vertical (9:16) de la fábrica: del guion de la fábrica a encargos, y de los renders a clips.

En un short no hay montaje de la skill (no hay plan.txt ni montaje.json): el video lo arma la fábrica (estilo Corporativo,
modo ráfaga o normal). Lo que pone la skill es el 3D: cada escena o toma con un campo `tresd` en
`proyectos/<id>/guion.json` es un plano 3D, y su clip termina en `proyectos/<id>/material/3D-<id>.mp4`, que el guion usa
como cualquier otra `fuente`.

    "$PY" short.py preparar --proyecto proyectos/<id>     crea tresd/ (si falta), pone mundo.json a 9:16 y escribe encargos.json
    "$PY" rb.py --proyecto proyectos/<id> -- --id e03 --stills 1,40,90 --pct 50       probar un plano (como siempre)
    "$PY" rb.py --proyecto proyectos/<id> -- --id e03 --anim                         el plano entero → tresd/renders/e03/
    "$PY" short.py clips --proyecto proyectos/<id>        renders completos → material/3D-e03.mp4 (y la `fuente` en el guion)
    "$PY" short.py estado --proyecto proyectos/<id>       qué planos 3D hay, cuáles están renderizados y cuáles tienen clip

El campo `tresd` (en una escena o dentro de una toma de la ráfaga):
    {"id": "e03", "familia": "pantalla", "segundos": 4.0, "texto": "4.000 m²", "idea": "…", …}
`id` (opcional: si falta, e01, e02… en orden), `familia` (el módulo tresd/lib/p_<familia>.py que lo construye),
`segundos` (lo que dura el plano: en la ráfaga, lo que le toca a esa toma; deja medio segundo de más) y lo que la pieza
necesite (`texto`, `clave`, `cifra`, `datos`…): todo llega a `pieza(e, f0)` dentro de `e`.

Una SERIE comparte el mundo: el primer short de la serie diseña tresd/BIBLIA.md, mundo.json, lib/escenario.py y las
familias; los siguientes se crean con `--serie proyectos/<primero>`, que copia esa carpeta 3D (sin renders) y así
cada short nuevo solo escribe sus encargos.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402

FPS_SHORT = 30          # los de la fábrica (estilo Corporativo)


def _guion(proy: Path) -> dict:
    g = _base.lee(proy / "guion.json", None)
    if not g:
        raise SystemExit(f"No hay {proy / 'guion.json'}: el short se escribe primero en la fábrica.")
    return g


def planos_3d(g: dict) -> list[tuple[dict, dict]]:
    """[(dueño, tresd)]: el dueño es la escena o la toma que lleva el campo (para ponerle la `fuente`)."""
    out = []
    for e in g.get("escenas") or []:
        if isinstance(e.get("tresd"), dict):
            out.append((e, e["tresd"]))
        for t in e.get("tomas") or []:
            if isinstance(t, dict) and isinstance(t.get("tresd"), dict):
                out.append((t, t["tresd"]))
    for k, (_, td) in enumerate(out, start=1):
        td.setdefault("id", f"e{k:02d}")
    return out


def preparar(proy: Path, serie: Path | None) -> dict:
    tresd = proy / "tresd"
    if serie and not (tresd / "lib" / "comun.py").exists():
        origen = serie / "tresd"
        if not (origen / "lib" / "comun.py").exists():
            raise SystemExit(f"{serie} no tiene carpeta 3D: la serie empieza por un short que ya la tenga.")
        shutil.copytree(origen, tresd, ignore=shutil.ignore_patterns("renders", "pruebas", "registros", "blend", "encargos.json",
                                                                     "*.anterior", "__pycache__"))
    if not (tresd / "lib" / "comun.py").exists():
        r = subprocess.run([sys.executable, str(Path(__file__).with_name("iniciar.py")), "--proyecto", str(proy)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise SystemExit("iniciar.py falló: " + (r.stderr or r.stdout)[-800:])
    for c in ("pruebas", "renders", "registros", "tex"):
        (tresd / c).mkdir(parents=True, exist_ok=True)
    mundo = _base.lee(tresd / "mundo.json", {}) or {}
    mundo.update({"formato": "9:16", "fps": FPS_SHORT})
    _base.escribe(tresd / "mundo.json", mundo)
    g = _guion(proy)
    encargos, t = [], 0.0
    for i, (_, td) in enumerate(planos_3d(g), start=1):
        seg = float(td.get("segundos") or 0)
        if seg <= 0:
            raise SystemExit(f"El plano 3D {td['id']} no dice cuántos segundos dura (`segundos`).")
        e = {k: v for k, v in td.items() if k not in ("segundos",)}
        e.update({"cap": "c01", "n": i, "tipo": "short", "familia": td.get("familia") or "demo", "t": round(t, 3),
                  "d": round(seg, 3), "fotogramas": int(round(seg * FPS_SHORT))})
        encargos.append(e)
        t += seg
    # piezas FIJAS de la marca (el cierre…): tresd/fijas.json → [{id, familia, segundos, salida: "CIERRE.mp4", sello: false}]
    for td in _base.lee(tresd / "fijas.json", []) or []:
        seg = float(td.get("segundos") or 5)
        e = {k: v for k, v in td.items() if k != "segundos"}
        e.update({"cap": "c01", "n": len(encargos) + 1, "tipo": "short", "t": 0.0, "d": round(seg, 3),
                  "fotogramas": int(round(seg * FPS_SHORT))})
        encargos.append(e)
    _base.escribe(tresd / "encargos.json", encargos)
    _base.escribe(proy / "guion.json", g)              # los id que faltaban quedan escritos
    faltan = sorted({e["familia"] for e in encargos if not (tresd / "lib" / f"p_{e['familia']}.py").exists()})
    return {"proyecto": str(proy), "formato": "9:16 (1080x1920)", "fps": FPS_SHORT, "planos_3d": len(encargos),
            "segundos_3d": round(t, 1), "familias_sin_modulo": faltan,
            "siguiente": "escribe tresd/lib/p_<familia>.py de las que falten (references/3d-pieza.md, encuadre VERTICAL) y "
                         "prueba cada plano con rb.py --stills antes de --anim"}


def clips(proy: Path) -> dict:
    tresd = proy / "tresd"
    encargos = _base.lee(tresd / "encargos.json", []) or []
    g = _guion(proy)
    duenos = {td["id"]: d for d, td in planos_3d(g)}
    (proy / "material").mkdir(parents=True, exist_ok=True)
    hechos, faltan = [], []
    for e in encargos:
        carpeta = tresd / "renders" / e["id"]
        n = int(e["fotogramas"])
        presentes = [f for f in range(1, n + 1) if (carpeta / f"{f:04d}.png").exists()]
        if len(presentes) != n:
            faltan.append(f"{e['id']}: {len(presentes)}/{n} fotogramas")
            continue
        destino = proy / "material" / (e.get("salida") or f"3D-{e['id']}.mp4")
        logo = proy / "material" / "logo.png"
        sello = e.get("sello", True) and logo.exists()
        ultimo = max((carpeta / f"{f:04d}.png").stat().st_mtime for f in (1, n))
        if not destino.exists() or destino.stat().st_mtime < ultimo:
            # el sello de la marca: el logo tal cual, chico, arriba a la IZQUIERDA dentro de la zona segura
            # (arriba 250 px, izquierda 90; a la derecha van los botones de la app), con una sombra suave para leerse
            if sello:
                filtro = ["-i", str(logo), "-filter_complex",
                          "[0:v]scale=1080:1920:flags=lanczos[v];[1:v]scale=200:-1:flags=lanczos,format=rgba,split[a][b];"
                          "[b]colorchannelmixer=rr=0:gg=0:bb=0:aa=0.55,boxblur=4:1[s];[v][s]overlay=98:274[v2];"
                          "[v2][a]overlay=96:270,format=yuv420p"]
            else:
                filtro = ["-vf", "scale=1080:1920:flags=lanczos,format=yuv420p"]
            r = subprocess.run([_base.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(FPS_SHORT),
                                "-start_number", "1", "-i", str(carpeta / "%04d.png"), *filtro, "-frames:v", str(n),
                                *_base.codec_video(16, "slow"),
                                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(destino)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", env=_base.entorno(proy))
            if r.returncode != 0:
                faltan.append(f"{e['id']}: ffmpeg falló ({r.stderr[-300:]})")
                continue
        if e["id"] in duenos:
            duenos[e["id"]]["fuente"] = destino.name    # el guion ya lo usa como cualquier otro material
        hechos.append(destino.name)
    _base.escribe(proy / "guion.json", g)
    return {"clips": hechos, "faltan": faltan,
            "siguiente": "en la fábrica, «Hacer el video» de ese proyecto (el 3D ya es material/)" if hechos and not faltan else None}


def estado(proy: Path) -> dict:
    tresd = proy / "tresd"
    encargos = _base.lee(tresd / "encargos.json", []) or []
    filas = []
    for e in encargos:
        n = int(e["fotogramas"])
        hechos = sum(1 for f in range(1, n + 1) if (tresd / "renders" / e["id"] / f"{f:04d}.png").exists())
        filas.append({"id": e["id"], "familia": e["familia"], "segundos": e["d"], "fotogramas": f"{hechos}/{n}",
                      "modulo": (tresd / "lib" / f"p_{e['familia']}.py").exists(),
                      "clip": (proy / "material" / f"3D-{e['id']}.mp4").exists()})
    return {"planos": filas, "con_mundo": (tresd / "BIBLIA.md").exists() and (tresd / "BIBLIA.md").stat().st_size > 400}


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Piezas 3D verticales para un short de la fábrica.")
    ap.add_argument("orden", choices=["preparar", "clips", "estado"])
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--serie", default="", help="con preparar: copia la carpeta 3D (mundo, escenario, familias) de este short")
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto, con_tresd=False)
    if a.orden == "preparar":
        r = preparar(proy, _base.proyecto(a.serie, con_tresd=False) if a.serie else None)
    elif a.orden == "clips":
        r = clips(proy)
    else:
        r = estado(proy)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
