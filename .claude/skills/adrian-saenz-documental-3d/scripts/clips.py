"""Trocea los clips de Higgsfield en sus planos y hace la hoja para verlos.

  python clips.py --carpeta <proyecto>/higgsfield/clips [--umbral 0.15]

Cada clip de 10 s trae varios planos de unos 2 s con corte seco. Este script encuentra los
cortes y deja en la misma carpeta:

  clips.json     {"k01": {"archivo": "…/k01.mp4", "duracion": 10.1, "fps": 24,
                          "planos": [{"n": 1, "entrada": 0.04, "salida": 1.92}, …]}}
  hoja-N.jpg     una fila por clip y una casilla por plano, con su nombre (k01.1, k01.2…)

En el guion técnico cada plano se nombra así: `V @k01.3`. No se corta ningún archivo: el
montaje lee del clip original el tramo que toca.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import asegurar_utf8, correr, duracion, ejecutable, escribir_json, ffmpeg, leer_json, log  # noqa: E402

EXT = {".mp4", ".mov", ".webm"}


def fps_de(video: Path) -> float:
    fp = ejecutable("ffprobe") or "ffprobe"
    r = correr([fp, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", str(video)], timeout=60)
    try:
        a, b = (r.stdout or "24/1").strip().splitlines()[0].split("/")
        return float(a) / float(b)
    except (ValueError, IndexError, ZeroDivisionError):
        return 24.0


def cortes(video: Path, umbral: float) -> list[float]:
    ff = ejecutable("ffmpeg") or "ffmpeg"
    r = correr([ff, "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{umbral})',showinfo", "-an", "-f", "null", "-"], timeout=600)
    tiempos = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr or "")]
    limpios: list[float] = []
    for t in tiempos:
        if t > 0.5 and (not limpios or t - limpios[-1] >= 0.7):
            limpios.append(t)
    return limpios


def planos_de(video: Path, umbral: float) -> dict:
    dur = duracion(video)
    fps = fps_de(video)
    cuadro = 1.0 / fps
    bordes = [0.0] + [c for c in cortes(video, umbral) if c < dur - 0.5] + [dur]
    planos = []
    for i, (a, b) in enumerate(zip(bordes, bordes[1:]), start=1):
        entrada = a + (cuadro if i > 1 else 0.0)
        salida = b - 2 * cuadro
        if salida - entrada >= 0.4:
            planos.append({"n": len(planos) + 1, "entrada": round(entrada, 3), "salida": round(salida, 3)})
    return {"archivo": str(video.resolve()), "duracion": round(dur, 3), "fps": round(fps, 3), "planos": planos}


def fuente() -> str:
    for cand in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
                 "/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(cand).exists():
            return cand.replace(":", "\\:")
    return ""


def hojas(datos: dict, carpeta: Path, por_hoja: int = 6, ancho: int = 320) -> list[str]:
    tmp = carpeta / ".hoja"
    tmp.mkdir(exist_ok=True)
    f = fuente()
    filas: list[Path] = []
    columnas = max((len(c["planos"]) for c in datos.values()), default=1)
    for nombre, c in datos.items():
        celdas = []
        for p in c["planos"]:
            t = (p["entrada"] + p["salida"]) / 2
            celda = tmp / f"{nombre}-{p['n']}.jpg"
            texto = f"{nombre}.{p['n']}  {p['salida'] - p['entrada']:.1f}s"
            dibuja = (f",drawtext=fontfile='{f}':text='{texto}':x=6:y=6:fontsize=17:fontcolor=white:box=1:boxcolor=black@0.7"
                      if f else "")
            ffmpeg("-ss", f"{t:.3f}", "-i", c["archivo"], "-frames:v", "1", "-vf",
                   f"scale={ancho}:{ancho * 9 // 16}:force_original_aspect_ratio=increase,crop={ancho}:{ancho * 9 // 16}{dibuja}",
                   "-update", "1", str(celda), timeout=120)
            celdas.append(celda)
        if not celdas:
            continue
        fila = tmp / f"fila-{nombre}.jpg"
        entradas: list[str] = []
        for cel in celdas:
            entradas += ["-i", str(cel)]
        relleno = columnas - len(celdas)
        filtro = "".join(f"[{i}:v]" for i in range(len(celdas))) + f"hstack=inputs={len(celdas)}" if len(celdas) > 1 else "[0:v]copy"
        filtro += f",pad={columnas * ancho}:ih:0:0:black" if relleno else ""
        ffmpeg(*entradas, "-filter_complex", filtro, "-frames:v", "1", "-update", "1", str(fila), timeout=120)
        filas.append(fila)
    salidas = []
    for h in range(0, len(filas), por_hoja):
        grupo = filas[h:h + por_hoja]
        destino = carpeta / f"hoja-{h // por_hoja + 1}.jpg"
        entradas = []
        for g in grupo:
            entradas += ["-i", str(g)]
        filtro = ("".join(f"[{i}:v]" for i in range(len(grupo))) + f"vstack=inputs={len(grupo)}") if len(grupo) > 1 else "[0:v]copy"
        ffmpeg(*entradas, "-filter_complex", filtro, "-frames:v", "1", "-update", "1", str(destino), timeout=120)
        salidas.append(str(destino))
    for x in tmp.glob("*"):
        x.unlink()
    tmp.rmdir()
    return salidas


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Encuentra los planos de cada clip y hace la hoja de revisión.")
    ap.add_argument("--carpeta", required=True)
    ap.add_argument("--umbral", type=float, default=0.15)
    ap.add_argument("--solo", default="", help="nombres de clip separados por comas")
    a = ap.parse_args()
    carpeta = Path(a.carpeta).resolve()
    solo = {x for x in a.solo.split(",") if x}
    previo = leer_json(carpeta / "clips.json", {}) or {}
    datos = {}
    for video in sorted(carpeta.iterdir()):
        if video.suffix.lower() not in EXT:
            continue
        nombre = video.stem
        if solo and nombre not in solo:
            if nombre in previo:
                datos[nombre] = previo[nombre]
            continue
        ant = previo.get(nombre)
        if ant and not solo and abs(ant.get("duracion", 0) - duracion(video)) < 0.01 and ant.get("umbral") == a.umbral:
            datos[nombre] = ant
            continue
        datos[nombre] = planos_de(video, a.umbral)
        datos[nombre]["umbral"] = a.umbral
        log(f"[clips] {nombre}: {len(datos[nombre]['planos'])} planos")
    escribir_json(carpeta / "clips.json", datos)
    resumen = {n: [round(p["salida"] - p["entrada"], 2) for p in c["planos"]] for n, c in datos.items()}
    print(json.dumps({"clips": len(datos), "planos": sum(len(v) for v in resumen.values()),
                      "duraciones": resumen, "hojas": hojas(datos, carpeta)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
