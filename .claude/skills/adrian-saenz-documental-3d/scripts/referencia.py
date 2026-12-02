"""Lee un vídeo de referencia (YouTube, TikTok, Instagram, X y demás sitios de yt-dlp): su ficha, lo que dice y,
con --mirar, cómo se ve.

  python referencia.py --url <enlace> --proyecto <carpeta> [--idioma es] [--mirar]

Deja en <carpeta>/referencia/:
  datos.json   título, canal, duración, fecha, visitas, capítulos y descripción
  texto.txt    la transcripción limpia, en párrafos de 30 s con su minuto
  ritmo.json   palabras por minuto y reparto del texto por capítulos

Con --mirar baja una copia pequeña (480p como mucho) y añade:
  cortes.json       cada cambio de plano, cortes por minuto en la intro (primer minuto y medio) y en el resto,
                    el plano medio y el más largo: el ritmo de montaje que hay que igualar o superar
  intro-NN.jpg      la intro, un fotograma cada 3 s (15 por hoja): cómo engancha, qué enseña y cuándo
  resto-NN.jpg      el resto, un fotograma cada 30 s: los materiales, la letra, el color, las composiciones
Y si el vídeo no tiene subtítulos, lo transcribe con el transcriptor local (si está instalado).

Sirve para estudiar cómo está contado y cómo se ve (estructura, ritmo, gancho, lenguaje visual), nunca para copiar
frases ni imágenes: el guion se escribe de cero, sus datos se comprueban en otras fuentes y el estilo del vídeo sale
de su propio tema.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import asegurar_utf8, ejecutable, entorno_con_herramientas, escribir_json, log  # noqa: E402

CAMBIO_ESCENA = 0.30           # umbral de ffmpeg para dar un cambio de plano (0-1); los fundidos largos se escapan
INTRO_S = 90.0                 # lo que se toma por intro al medir y al sacar fotogramas


def ytdlp(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "yt_dlp", "--no-warnings", "--no-playlist", *args],
                          env=entorno_con_herramientas(), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def parrafos(eventos: list[dict], paso: int = 30) -> list[tuple[float, str]]:
    trozos: list[tuple[float, str]] = []
    for ev in eventos:
        txt = "".join(s.get("utf8", "") for s in ev.get("segs") or [])
        txt = " ".join(txt.replace("\n", " ").split())
        if txt:
            trozos.append((ev.get("tStartMs", 0) / 1000.0, txt))
    # los subtítulos automáticos repiten la línea anterior: se quita el solape
    limpios: list[tuple[float, str]] = []
    previo: list[str] = []
    for t, txt in trozos:
        palabras = txt.split()
        k = 0
        for n in range(min(len(previo), len(palabras)), 0, -1):
            if previo[-n:] == palabras[:n]:
                k = n
                break
        nuevo = palabras[k:]
        previo = (previo + nuevo)[-40:]
        if nuevo:
            limpios.append((t, " ".join(nuevo)))
    salida: list[tuple[float, str]] = []
    inicio, buf = 0.0, []
    for t, txt in limpios:
        if buf and t - inicio >= paso:
            salida.append((inicio, " ".join(buf)))
            buf = []
        if not buf:
            inicio = t
        buf.append(txt)
    if buf:
        salida.append((inicio, " ".join(buf)))
    return salida


def bajar_copia(url: str, destino: Path) -> Path | None:
    """Una copia pequeña del vídeo (480p como mucho), para mirar sus planos. None si no se puede."""
    for viejo in destino.glob("video.*"):
        viejo.unlink()
    ff = ejecutable("ffmpeg")
    extra = ["--ffmpeg-location", str(Path(ff).parent)] if ff else []
    r = ytdlp("-f", "18/b[height<=480]/bv*[height<=480]+ba/worst", "--merge-output-format", "mp4", *extra,
              "-o", str(destino / "video.%(ext)s"), url, timeout=1800)
    copia = next((f for f in destino.glob("video.*") if f.suffix.lower() in (".mp4", ".webm", ".mkv", ".mov")), None)
    if r.returncode != 0 or copia is None:
        log("[referencia] no pude bajar una copia para mirarla: " + (r.stderr or "")[-300:])
        return None
    return copia


def medir_cortes(video: Path, duracion: float) -> dict:
    """Los cambios de plano (ffmpeg, detección de escena) y el ritmo de montaje que dan."""
    ff = ejecutable("ffmpeg") or "ffmpeg"
    r = subprocess.run([ff, "-hide_banner", "-i", str(video), "-an", "-vf", f"select='gt(scene,{CAMBIO_ESCENA})',showinfo",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    cortes = [round(float(x), 2) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr or "")]
    bordes = [0.0] + cortes + [duracion]
    planos = [round(b - a, 2) for a, b in zip(bordes, bordes[1:]) if b > a]
    en_intro = [c for c in cortes if c < INTRO_S]
    resto_min = max((duracion - INTRO_S) / 60, 0.1)
    largos = sorted(((round(b - a, 1), round(a, 1)) for a, b in zip(bordes, bordes[1:])), reverse=True)[:5]
    return {"cortes": cortes, "cortes_por_minuto": round(len(cortes) / max(duracion / 60, 0.1), 1),
            "cortes_por_minuto_intro": round(len(en_intro) / (min(duracion, INTRO_S) / 60), 1),
            "cortes_por_minuto_resto": round((len(cortes) - len(en_intro)) / resto_min, 1) if duracion > INTRO_S else None,
            "plano_medio_s": round(sum(planos) / len(planos), 2) if planos else None,
            "planos_mas_largos": [{"dura": d, "en": t} for d, t in largos],
            "nota": "un fundido o un movimiento de cámara continuo no cuentan como corte: es una cota baja del ritmo"}


def hojas(video: Path, destino: Path, duracion: float) -> list[str]:
    """Hojas de fotogramas: la intro, uno cada 3 s; el resto, uno cada 30 s (15 por hoja)."""
    ff = ejecutable("ffmpeg") or "ffmpeg"
    for viejo in list(destino.glob("intro-*.jpg")) + list(destino.glob("resto-*.jpg")):
        viejo.unlink()
    tramos = [("intro", 0.0, min(duracion, INTRO_S), "1/3")]
    if duracion > INTRO_S + 10:
        tramos.append(("resto", INTRO_S, duracion - INTRO_S, "1/30"))
    for nombre, desde, dura, ritmo in tramos:
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{desde:.2f}", "-t", f"{dura:.2f}", "-i", str(video),
                        "-vf", f"fps={ritmo},scale=384:-2,tile=5x3:padding=4:color=black", "-q:v", "4",
                        str(destino / f"{nombre}-%02d.jpg")], capture_output=True, timeout=1800)
    return [str(f) for f in sorted(destino.glob("intro-*.jpg")) + sorted(destino.glob("resto-*.jpg"))]


def transcribir(video: Path, destino: Path, idioma: str) -> list[tuple[float, str]]:
    """Sin subtítulos: lo que dice el vídeo, con el transcriptor local, en párrafos de 30 s."""
    import voz as vz  # noqa: PLC0415
    ff = ejecutable("ffmpeg") or "ffmpeg"
    audio = destino / "audio.mp3"
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
                    "-b:a", "48k", str(audio)], capture_output=True, timeout=1800)
    palabras = vz.palabras_de(audio, idioma) if audio.exists() else None
    audio.unlink(missing_ok=True)
    salida: list[tuple[float, str]] = []
    for w in palabras or []:
        if not salida or w["start"] - salida[-1][0] >= 30:
            salida.append((w["start"], w["word"].strip()))
        else:
            salida[-1] = (salida[-1][0], salida[-1][1] + " " + w["word"].strip())
    return salida


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Ficha y transcripción de un vídeo de referencia.")
    ap.add_argument("--url", required=True)
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--idioma", default="", help="idioma preferido de los subtítulos (por defecto, el del vídeo)")
    ap.add_argument("--mirar", action="store_true", help="bajar una copia pequeña: cortes por minuto y hojas de fotogramas")
    a = ap.parse_args()
    destino = Path(a.proyecto).resolve() / "referencia"
    destino.mkdir(parents=True, exist_ok=True)

    r = ytdlp("--dump-single-json", "--skip-download", a.url)
    if r.returncode != 0:
        print(json.dumps({"error": "no se pudo leer el vídeo: " + (r.stderr or "")[-400:]}, ensure_ascii=False))
        sys.exit(1)
    info = json.loads(r.stdout)
    idioma = (a.idioma or info.get("language") or "en").split("-")[0]
    datos = {"titulo": info.get("title"), "canal": info.get("channel") or info.get("uploader"), "duracion_s": info.get("duration"),
             "fecha": info.get("upload_date"), "visitas": info.get("view_count"), "idioma": idioma,
             "capitulos": [{"t": c.get("start_time"), "titulo": c.get("title")} for c in info.get("chapters") or []],
             "descripcion": (info.get("description") or "")[:1500], "url": info.get("webpage_url") or a.url}
    escribir_json(destino / "datos.json", datos)

    vista: dict = {}
    copia = None
    if a.mirar:
        copia = bajar_copia(a.url, destino)
        if copia:
            dur = float(datos["duracion_s"] or 0) or 60.0
            cortes = medir_cortes(copia, dur)
            escribir_json(destino / "cortes.json", cortes)
            vista = {"cortes_por_minuto": cortes["cortes_por_minuto"], "cortes_por_minuto_intro": cortes["cortes_por_minuto_intro"],
                     "cortes_por_minuto_resto": cortes["cortes_por_minuto_resto"], "plano_medio_s": cortes["plano_medio_s"],
                     "hojas": hojas(copia, destino, dur), "cortes": str(destino / "cortes.json")}
        else:
            vista = {"aviso_mirar": "no pude bajar una copia: mira el vídeo por su enlace"}

    for viejo in destino.glob("subs*.json3"):
        viejo.unlink()
    ytdlp("--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", f"{idioma}.*,{idioma},en.*,en",
          "--sub-format", "json3", "-o", str(destino / "subs.%(ext)s"), a.url)
    candidatos = sorted(destino.glob("subs*.json3"), key=lambda f: (0 if f".{idioma}" in f.name else 1, "orig" not in f.name, len(f.name)))
    if candidatos:
        eventos = json.loads(candidatos[0].read_text(encoding="utf-8")).get("events") or []
        pars = parrafos(eventos)
        for f in candidatos:
            f.unlink()
    elif copia:
        pars = transcribir(copia, destino, idioma)
    else:
        pars = []
    if not pars:
        aviso = ("el vídeo no tiene subtítulos y no hay transcriptor: solo tengo su ficha" + (" y su vista" if vista else "")
                 + ("" if a.mirar else " (prueba con --mirar si hay transcriptor)"))
        print(json.dumps({**datos, **vista, "aviso": aviso}, ensure_ascii=False))
        return
    texto = "\n".join(f"[{int(t // 60)}:{int(t % 60):02d}] {txt}" for t, txt in pars)
    (destino / "texto.txt").write_text(texto, encoding="utf-8")
    palabras = sum(len(txt.split()) for _, txt in pars)
    minutos = max((datos["duracion_s"] or 60) / 60, 0.1)
    por_cap = []
    caps = datos["capitulos"]
    for i, c in enumerate(caps):
        fin = caps[i + 1]["t"] if i + 1 < len(caps) else datos["duracion_s"]
        n = sum(len(txt.split()) for t, txt in pars if c["t"] <= t < fin)
        por_cap.append({"titulo": c["titulo"], "minuto": round(c["t"] / 60, 1), "dura_min": round((fin - c["t"]) / 60, 1), "palabras": n})
    ritmo = {"palabras": palabras, "palabras_por_minuto": round(palabras / minutos), "capitulos": por_cap}
    escribir_json(destino / "ritmo.json", ritmo)
    log(f"[referencia] {datos['titulo']}: {palabras} palabras en {minutos:.1f} min")
    print(json.dumps({"titulo": datos["titulo"], "canal": datos["canal"], "minutos": round(minutos, 1), **ritmo, **vista,
                      "texto": str(destino / "texto.txt"), "datos": str(destino / "datos.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
