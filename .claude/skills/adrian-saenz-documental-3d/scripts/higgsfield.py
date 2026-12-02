"""La parte de archivos del trabajo con Higgsfield (el resto se hace con su conector en Claude).

  python higgsfield.py subir --plan <subida.json>
      Sube archivos locales (clips grises, fotogramas, audios) a las URL firmadas que da
      media_upload. subida.json: [{"archivo": "...", "upload_url": "...", "content_type": "video/mp4"}]
      Después hay que confirmar cada media_id con media_confirm.

  python higgsfield.py bajar --lista <resultados.json> --carpeta <destino>
      resultados.json: [{"nombre": "bloque-02", "url": "https://…"}, …]
      Descarga imágenes, vídeos y audios, y hace hojas de revisión: una con todas las
      imágenes y, por cada vídeo, una tira de 5 fotogramas para ver qué pasa en cada momento.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import abrir_url, asegurar_utf8, descargar, duracion, ffmpeg, leer_json, log  # noqa: E402

EXT_VIDEO = {".mp4", ".mov", ".webm"}
EXT_AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}


def subir(plan: Path) -> dict:
    tareas = leer_json(plan, []) or []
    ok, fallos = 0, []
    for t in tareas:
        datos = Path(t["archivo"]).read_bytes()
        try:
            with abrir_url(t["upload_url"], timeout=300, datos=datos, metodo="PUT",
                           cabeceras={"Content-Type": t.get("content_type", "application/octet-stream")}) as r:
                if r.status in (200, 201, 204):
                    ok += 1
                    continue
                fallos.append(f"{Path(t['archivo']).name}: HTTP {r.status}")
        except Exception as e:  # noqa: BLE001
            fallos.append(f"{Path(t['archivo']).name}: {e}")
    for f in fallos:
        log(f"[higgsfield] no se pudo subir {f}")
    return {"subidos": ok, "total": len(tareas), "fallos": fallos}


def tira(video: Path, destino: Path) -> None:
    """5 fotogramas del clip en fila (al 5 %, 30 %, 55 %, 80 % y casi al final)."""
    d = duracion(video) or 5.0
    tiempos = [d * 0.05, d * 0.3, d * 0.55, d * 0.8, max(0.0, d - 0.15)]
    piezas = []
    for i, t in enumerate(tiempos):
        tmp = destino.with_name(f"_{destino.stem}_{i}.jpg")
        try:
            ffmpeg("-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=320:-2", str(tmp), timeout=120)
            piezas.append(tmp)
        except RuntimeError:
            continue
    if not piezas:
        return
    entradas: list[str] = []
    for p in piezas:
        entradas += ["-i", str(p)]
    filtro = "".join(f"[{i}:v]" for i in range(len(piezas))) + f"hstack=inputs={len(piezas)}" if len(piezas) > 1 else "null"
    ffmpeg(*entradas, "-filter_complex", filtro, "-q:v", "3", "-frames:v", "1", str(destino), timeout=120)
    for p in piezas:
        p.unlink(missing_ok=True)


def hoja_imagenes(imagenes: list[Path], destino: Path, columnas: int = 4) -> None:
    if not imagenes:
        return
    entradas: list[str] = []
    for p in imagenes:
        entradas += ["-i", str(p)]
    n = len(imagenes)
    cols = min(columnas, n)
    filas = (n + cols - 1) // cols
    escalas = "".join(f"[{i}:v]scale=480:270:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2[v{i}];" for i in range(n))
    if n == 1:
        filtro = escalas + "[v0]null"
    else:
        posiciones = "|".join(f"{(i % cols) * 480}_{(i // cols) * 270}" for i in range(n))
        filtro = escalas + "".join(f"[v{i}]" for i in range(n)) + f"xstack=inputs={n}:layout={posiciones}:fill=black"
    ffmpeg(*entradas, "-filter_complex", filtro, "-q:v", "3", "-frames:v", "1", str(destino), timeout=300)
    del filas


def bajar(lista: Path, carpeta: Path) -> dict:
    resultados = leer_json(lista, []) or []
    imagenes, videos, audios, fallos = [], [], [], []
    for r in resultados:
        url = r["url"]
        ext = Path(url.split("?")[0]).suffix.lower() or ".mp4"
        sub = "clips" if ext in EXT_VIDEO else ("audio" if ext in EXT_AUDIO else "imagenes")
        destino = carpeta / sub / f"{r['nombre']}{ext}"
        if not destino.exists() and not descargar(url, destino, timeout=600):
            fallos.append(r["nombre"])
            continue
        (videos if sub == "clips" else audios if sub == "audio" else imagenes).append(destino)
    salida: dict = {"imagenes": [str(p) for p in imagenes], "clips": {}, "audios": {}, "fallos": fallos}
    if imagenes:
        hoja = carpeta / "imagenes" / "hoja.jpg"
        hoja_imagenes(imagenes, hoja)
        salida["hoja_imagenes"] = str(hoja)
    for v in videos:
        revision = carpeta / "clips" / "revision"
        revision.mkdir(parents=True, exist_ok=True)
        tira(v, revision / f"{v.stem}.jpg")
        salida["clips"][v.stem] = {"ruta": str(v), "segundos": round(duracion(v), 2), "tira": str(revision / f"{v.stem}.jpg")}
    for a in audios:
        salida["audios"][a.stem] = {"ruta": str(a), "segundos": round(duracion(a), 2)}
    return salida


def main() -> int:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)
    s = sub.add_parser("subir")
    s.add_argument("--plan", required=True)
    b = sub.add_parser("bajar")
    b.add_argument("--lista", required=True)
    b.add_argument("--carpeta", required=True)
    args = ap.parse_args()
    if args.orden == "subir":
        r = subir(Path(args.plan))
    else:
        r = bajar(Path(args.lista), Path(args.carpeta))
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if not r.get("fallos") else 1


if __name__ == "__main__":
    raise SystemExit(main())
