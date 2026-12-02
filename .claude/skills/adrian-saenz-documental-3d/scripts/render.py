"""Del montaje resuelto al MP4: genera el proyecto HyperFrames, renderiza cada capítulo, mezcla
voz, música, efectos y ambiente, y deja el vídeo final con sus hojas de revisión.

  python render.py --proyecto <carpeta> [--calidad borrador|final] [--solo c02,c05]
                   [--musica <archivo>] [--vol-musica 0.2] [--vol-efectos 0.42] [--ambiente 0.12]
                   [--revision completa|rapida]   (rapida: sin la comprobación de HyperFrames ni la quietud)
                   [--sin-render]   (solo proyecto HyperFrames y audio, para abrirlo en el Studio)

Antes hay que haber lanzado `plan.py montar` (deja montaje/montaje.json y voces.json).
Un capítulo que no ha cambiado no se vuelve a renderizar. Deja:

  <carpeta>/<titulo>.mp4            el vídeo (borrador: <titulo>-borrador.mp4)
  <carpeta>/montaje/hojas/cNN.jpg   un fotograma por plano, con su nombre, para revisarlo
  <carpeta>/montaje/hf/cNN/         el proyecto HyperFrames de cada capítulo

Cada pasada trae su revisión (campo `revision`; scripts/revision.py): `avisos` es lo roto (`limpia` es false
mientras quede alguno) y `observaciones`, datos para decidir que no bloquean. Un capítulo con una pieza cuyo guion
falla no se renderiza: saldría congelado.

Los efectos de sonido son los de serie (motor/sfx); si el proyecto trae el suyo con el mismo nombre
(<carpeta>/sfx/<nombre>.wav), suena ese.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (SKILL_DIR, asegurar_utf8, correr, duracion, ejecutable, entorno_con_herramientas, escribir_json,  # noqa: E402
                   ffmpeg, leer_json, log)
import construir as cs
import revision as rv  # noqa: E402

SFX = SKILL_DIR / "motor" / "sfx"
LOTE = 36                     # entradas de audio por llamada a ffmpeg


def slug(texto: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:70] or "documental"


def efecto(proy: Path, nombre: str) -> Path:
    """El archivo de un efecto de sonido: el del proyecto (<PROYECTO>/sfx/<nombre>.wav) manda sobre el de serie."""
    for ext in (".wav", ".flac", ".mp3", ".ogg", ".m4a"):
        propio = proy / "sfx" / f"{nombre}{ext}"
        if propio.exists() and propio.stat().st_size > 200:
            return propio
    return SFX / f"{nombre}.wav"


def silencio(destino: Path, dur: float) -> None:
    ffmpeg("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{max(dur, 0.05):.3f}", "-c:a", "flac", str(destino), timeout=120)


def pista(eventos: list[dict], dur: float, destino: Path) -> None:
    """Coloca cada sonido en su segundo y deja una pista de `dur` segundos.
    eventos: [{"archivo", "t", "vol", "ini" (recorte inicial), "dur" (opcional), "fundido" (opcional)}]

    La duración la fija un silencio de `dur` segundos que entra el primero en la mezcla (`amix … duration=first`), no
    `apad`: con ffmpeg 8, `amix` seguido de `apad=whole_dur` a veces (una de cada seis, medido) no rellena y la pista
    acaba en el último sonido. Como las pistas de los capítulos se unen una detrás de otra, una corta adelanta los
    efectos y el ambiente de todos los capítulos siguientes (así salió el capítulo 2 con 8,4 s de menos). Al final se
    mide lo que dura y, si no cuadra, se rellena o se para."""
    eventos = [e for e in eventos if e["t"] < dur - 0.02 and Path(e["archivo"]).exists()]
    if not eventos:
        silencio(destino, dur)
        _cuadrar(destino, dur)
        return
    base = ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    partes: list[Path] = []
    for n in range(0, len(eventos), LOTE):
        lote = eventos[n:n + LOTE]
        parcial = destino.with_name(f"{destino.stem}.p{n // LOTE}.flac") if len(eventos) > LOTE else destino
        args: list[str] = list(base)
        filtros: list[str] = []
        for i, e in enumerate(lote):
            args += ["-i", str(e["archivo"])]
            f = f"[{i + 1}:a]"
            recorte = []
            if e.get("ini"):
                recorte.append(f"start={float(e['ini']):.3f}")
            if e.get("dur"):
                recorte.append(f"duration={float(e['dur']):.3f}")
            f += (f"atrim={':'.join(recorte)}," if recorte else "") + "asetpts=PTS-STARTPTS,"
            f += "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            if e.get("fundido") and e.get("dur"):
                fu = min(float(e["fundido"]), float(e["dur"]) / 3)
                f += f"afade=t=in:d={fu:.3f},afade=t=out:st={float(e['dur']) - fu:.3f}:d={fu:.3f},"
            f += f"volume={float(e.get('vol', 1.0)):.3f},adelay={int(round(max(0.0, e['t']) * 1000))}:all=1[a{i}]"
            filtros.append(f)
        mezcla = "[0:a]" + "".join(f"[a{i}]" for i in range(len(lote)))
        mezcla += f"amix=inputs={len(lote) + 1}:duration=first:normalize=0:dropout_transition=0,"
        mezcla += f"apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[s]"
        guion = destino.with_suffix(".filtro.txt")
        guion.write_text(";\n".join(filtros + [mezcla]), encoding="utf-8")
        ffmpeg(*args, "-filter_complex_script", str(guion), "-map", "[s]", "-c:a", "flac", str(parcial), timeout=900)
        guion.unlink(missing_ok=True)
        partes.append(parcial)
    if len(partes) > 1:
        args = []
        for p in partes:
            args += ["-i", str(p)]
        ffmpeg(*args, "-filter_complex", f"amix=inputs={len(partes)}:duration=longest:normalize=0:dropout_transition=0,"
               f"apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}", "-c:a", "flac", str(destino), timeout=900)
        for p in partes:
            p.unlink(missing_ok=True)
    _cuadrar(destino, dur)


def _cuadrar(destino: Path, dur: float) -> None:
    """Que una pista dure lo que su capítulo (con medio milisegundo de holgura por fotograma de audio). Si se queda
    corta, se rellena de silencio en otra pasada; si aun así no cuadra, se para: unida a las demás, desfasaría todo."""
    d = duracion(destino)
    if abs(d - dur) <= 0.03:
        return
    tmp = destino.with_name(destino.stem + ".cuadra.flac")
    ffmpeg("-i", str(destino), "-af", f"apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}", "-c:a", "flac", str(tmp), timeout=300)
    tmp.replace(destino)
    d2 = duracion(destino)
    if abs(d2 - dur) > 0.03:
        raise RuntimeError(f"la pista {destino.name} dura {d2:.3f} s y su capítulo {dur:.3f} s: no se puede unir así")
    log(f"[render] {destino.name} salía de {d:.3f} s; rellenada hasta {dur:.3f} s")


_con_audio: dict[str, bool] = {}


TRATO_VOZ = "highpass=f=70,acompressor=threshold=-21dB:ratio=3:attack=8:release=180:makeup=2"


def cadena_efectos(voz: str, efectos: str, volumen: float) -> str:
    """Los efectos, por debajo de la voz: `voz` es una copia de la voz ya tratada y `efectos` la pista de efectos.

    Se agachan con la voz y también 0,15 s antes de que empiece cada frase (la orden de agacharse sale de la voz
    sumada a ella misma adelantada): un golpe que cae justo antes de una frase se come su primera sílaba.
    Deja el resultado en [fx].
    """
    return (f"{voz}asplit=2[sc1][sc2];[sc2]atrim=start=0.15,asetpts=PTS-STARTPTS[sc3];"
            "[sc1][sc3]amix=inputs=2:normalize=0:dropout_transition=0[sc];"
            f"{efectos}volume={volumen:.3f}[fx0];[fx0][sc]sidechaincompress=threshold=0.012:ratio=12:attack=4:release=300[fx]")


def tiene_audio(video: str) -> bool:
    if video not in _con_audio:
        fp = ejecutable("ffprobe") or "ffprobe"
        r = correr([fp, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video], timeout=60)
        _con_audio[video] = bool((r.stdout or "").strip())
    return _con_audio[video]


def unir(archivos: list[Path], destino: Path, video: bool) -> None:
    lista = destino.with_suffix(".lista.txt")
    lista.write_text("".join(f"file '{str(a).replace(chr(92), '/')}'\n" for a in archivos), encoding="utf-8")
    if video:
        ffmpeg("-f", "concat", "-safe", "0", "-i", str(lista), "-an", "-c:v", "copy", str(destino), timeout=1800)
    else:
        ffmpeg("-f", "concat", "-safe", "0", "-i", str(lista), "-c:a", "flac", str(destino), timeout=1800)
    lista.unlink(missing_ok=True)


def huella_capitulo(carpeta: Path, calidad: str) -> str:
    h = hashlib.sha1(calidad.encode())
    h.update((carpeta / "index.html").read_bytes())
    for sub in ("media", "fuentes"):
        for f in sorted((carpeta / "assets" / sub).glob("*")):
            h.update(f"{f.name}|{f.stat().st_size}".encode())
    return h.hexdigest()


def renderizar(carpeta: Path, destino: Path, fps: int, calidad: str) -> dict:
    npx = shutil.which("npx", path=entorno_con_herramientas().get("PATH")) or "npx"
    env = entorno_con_herramientas()
    env.update({"HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_SKIP_SKILLS": "1", "DO_NOT_TRACK": "1"})
    cmd = [npx, "--yes", f"hyperframes@{cs.VERSION_HF}", "render", str(carpeta), "--fps", str(fps),
           "--quality", "draft" if calidad == "borrador" else "high", "--output", str(destino), "--quiet"]
    if calidad != "borrador":
        cmd += ["--crf", "19"]            # nítido y con un peso razonable para subirlo
    t0 = time.time()
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=7200)
    if r.returncode != 0 or not destino.exists() or destino.stat().st_size < 1000:
        cola = ((r.stdout or "") + (r.stderr or ""))[-1800:]
        raise RuntimeError(f"HyperFrames no pudo renderizar {carpeta.name}:\n{cola}")
    return {"segundos": round(time.time() - t0, 1)}


def fuente_hoja() -> str:
    for cand in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
                 "/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(cand).exists():
            return cand.replace(":", "\\:")
    return ""


def hoja(video: Path, cap: dict, destino: Path, columnas: int = 6, ancho: int = 320) -> None:
    """Un fotograma por plano (cuando ya ha entrado todo lo suyo), con su número de línea del plan y su tipo."""
    tmp = destino.with_suffix("")
    tmp.mkdir(parents=True, exist_ok=True)
    f = fuente_hoja()
    for i, p in enumerate(cap["planos"]):
        t = p["t"] + min(max(p["d"] * 0.8, 0.5), max(0.1, p["d"] - 0.25))      # el mismo momento que mide la revisión
        if p["tipo"] == "O":                                                       # …y antes de que la cámara se vaya
            t = p["t"] + min(max(p["d"] * 0.8, 0.5), max(0.5, p["d"] - 0.85))
        texto = f"L{p.get('_ln', '?')} {p['tipo']} {p['d']:.1f}s"
        dibuja = f",drawtext=fontfile='{f}':text='{texto}':x=5:y=h-th-6:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.7" if f else ""
        ffmpeg("-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf", f"scale={ancho}:-2{dibuja}", "-update", "1",
               str(tmp / f"{i:04d}.jpg"), timeout=120)
    filas = (len(cap["planos"]) + columnas - 1) // columnas
    ffmpeg("-i", str(tmp / "%04d.jpg"), "-frames:v", "1", "-vf", f"tile={columnas}x{filas}:padding=3:color=black",
           "-update", "1", str(destino), timeout=300)
    shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Renderiza el documental y mezcla su sonido.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--calidad", choices=["borrador", "final"], default="borrador")
    ap.add_argument("--solo", default="", help="capítulos a rehacer (c01,c03); el resto se reutiliza")
    ap.add_argument("--musica", default="")
    ap.add_argument("--vol-musica", type=float, default=0.2)
    ap.add_argument("--vol-efectos", type=float, default=0.42)
    ap.add_argument("--ambiente", type=float, default=0.12)
    ap.add_argument("--sin-render", action="store_true")
    ap.add_argument("--revision", choices=["completa", "rapida"], default="completa",
                    help="rapida: sin la comprobación de HyperFrames ni la quietud (para ir deprisa mientras se ajusta)")
    a = ap.parse_args()
    rapida, a_fondo = a.revision == "rapida", a.calidad == "final"
    modo = "rapida" if rapida else ("a fondo" if a_fondo else "normal")
    fuerza = {"rapida": 0, "normal": 1, "a fondo": 2}

    proy = Path(a.proyecto).resolve()
    base = proy / "montaje"
    m = leer_json(base / "montaje.json")
    if not m:
        raise SystemExit("Falta montaje/montaje.json: lanza antes `plan.py montar`.")
    voces = leer_json(base / "voces.json", []) or []
    fps = int(m["video"].get("fps", 24))
    solo = [x for x in a.solo.split(",") if x]
    audio = base / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    (base / "render").mkdir(exist_ok=True)
    (base / "hojas").mkdir(exist_ok=True)

    # 1. voz de cada capítulo (también suena en la vista previa del Studio)
    audios = {}
    for cap in m["capitulos"]:
        evs = [{"archivo": v["archivo"], "t": v["t"] - cap["inicio"], "vol": 1.0, "ini": v.get("ini", 0.0), "dur": v["dur"] + 0.1}
               for v in voces if v["capitulo"] == cap["id"] and v.get("archivo")]
        destino = audio / f"voz-{cap['id']}.flac"
        pista(evs, cap["duracion"], destino)
        audios[cap["id"]] = str(destino)
        cap["audio"] = str(destino)
    escribir_json(base / "montaje.json", m)

    # 2. proyecto HyperFrames
    hechos = cs.construir(base / "montaje.json", None)
    eventos = leer_json(base / "eventos.json", {}) or {}

    # 3. efectos y ambiente de cada capítulo
    propios, sin_archivo = set(), set()
    for cap in m["capitulos"]:
        evs = []
        for e in eventos.get(cap["id"], []):
            if not e.get("sfx"):
                continue
            archivo = efecto(proy, e["sfx"])
            if not archivo.exists():
                sin_archivo.add(e["sfx"])
                continue
            if archivo.parent != SFX:
                propios.add(e["sfx"])
            evs.append({"archivo": str(archivo), "t": e["t"], "vol": e.get("vol", 1.0)})
        pista(evs, cap["duracion"], audio / f"sfx-{cap['id']}.flac")
        amb = []
        if a.ambiente > 0:
            for p in cap["planos"]:
                if p["tipo"] == "V" and abs(float(p.get("ritmo", 1.0)) - 1.0) < 0.01 and tiene_audio(p["archivo"]):
                    amb.append({"archivo": p["archivo"], "t": p["t"], "vol": 1.0, "ini": p.get("entrada", 0.0),
                                "dur": p["d"], "fundido": 0.06})
        pista(amb, cap["duracion"], audio / f"amb-{cap['id']}.flac")

    resultado: dict = {"capitulos": [], "calidad": a.calidad}
    if propios:
        resultado["efectos_del_proyecto"] = sorted(propios)
    avisos_rev: list[str] = []
    observaciones: list[str] = []
    sin_medir: list[str] = []
    detalle_rev: list[dict] = []
    segundos: dict[str, float] = {}

    # lo que ha escrito el director para este vídeo (piezas, estilo.css, efectos.js): se mira antes de nada
    lint: dict = {"hallazgos": []}
    try:
        t0 = time.time()
        lint = rv.lint_proyecto(proy)
        avisos_rev.extend(lint["avisos"])
        observaciones.extend(lint["observaciones"])
        segundos["piezas y estilo"] = round(time.time() - t0, 1)
    except Exception as e:  # noqa: BLE001
        log(f"[render] no pude repasar las piezas: {e}")
    if sin_archivo:
        observaciones.append("efectos de sonido que no existen y no suenan: " + ", ".join(sorted(sin_archivo))
                             + " (ni en sfx/ del proyecto ni entre los de serie)")

    montajes_rev: list[dict] = []

    def apunta_revision(rev: dict) -> None:
        detalle_rev.append(rev)
        montajes_rev.extend(rev.get("montajes") or [])
        avisos_rev.extend(rev.get("avisos") or [])
        observaciones.extend(rev.get("observaciones") or [])
        for k, v in (rev.get("segundos") or {}).items():
            segundos[k] = round(segundos.get(k, 0.0) + float(v), 1)
        if rev.get("sin_medir"):
            sin_medir.append(f"{rev['id']}: {rev['sin_medir']}")

    def cierra_revision() -> None:
        # avisos: lo roto (hay que arreglarlo); observaciones: datos para decidir, que no bloquean
        previa = resultado.get("revision") or {}
        escribir_json(base / "revision.json", {"capitulos": detalle_rev, "lint": lint.get("hallazgos") or [],
                                               "quietud": previa.get("quietud")})
        resultado["revision"] = {"limpia": not avisos_rev, "avisos": avisos_rev, "observaciones": observaciones, **previa}
        if sin_medir:
            resultado["revision"]["sin_medir"] = sin_medir
        if montajes_rev:        # los montajes del catálogo de HyperFrames, con su foto a tamaño real para mirarlos
            resultado["revision"]["montajes"] = montajes_rev
        resultado["revision"]["segundos"] = segundos

    if a.sin_render:
        resultado["hyperframes"] = [h["carpeta"] for h in hechos["capitulos"]]
        for cap in m["capitulos"]:
            apunta_revision(rv.revisar_capitulo(base, cap, fps, None, a_fondo, rapida))
        cierra_revision()
        print(json.dumps(resultado, ensure_ascii=False))
        return

    # 4. render de cada capítulo (solo los que han cambiado)
    videos = []
    for cap in m["capitulos"]:
        carpeta = base / "hf" / cap["id"]
        destino = base / "render" / f"{cap['id']}-{a.calidad}.mp4"
        marca = base / "render" / f"{cap['id']}-{a.calidad}.json"
        h = huella_capitulo(carpeta, a.calidad)
        previo = leer_json(marca, {}) or {}
        info = {"id": cap["id"], "duracion": cap["duracion"], "render": "reutilizado"}
        toca = (solo and cap["id"] in solo) or previo.get("huella") != h or not destino.exists()
        # se revisa una vez por render; si el capítulo no cambia, vale la revisión apuntada (salvo que sea de una
        # versión anterior de la revisión, o más ligera que la que se pide ahora)
        hecha = None if toca else previo.get("revision")
        if hecha and (hecha.get("v") != rv.VERSION or fuerza.get(hecha.get("modo"), 0) < fuerza[modo]):
            hecha = None
        antes = None
        if hecha is None:
            # antes de gastar el render: textos cortados, guiones que fallan, orden de visita y la comprobación de HyperFrames
            log(f"[render] {cap['id']}: revisión previa…")
            antes = rv.revisar_antes(base, cap, a_fondo, rapida, fps)
            if antes.get("fatales"):
                raise SystemExit(f"No se renderiza {cap['id']}: saldría congelado.\n" + "\n".join(f" - {x}" for x in antes["fatales"])
                                 + "\nArréglalo en la pieza (o en efectos.js), lanza `plan.py montar` y vuelve a renderizar.")
        if toca:
            log(f"[render] {cap['id']} ({cap['duracion']:.0f} s, {len(cap['planos'])} planos)…")
            r = renderizar(carpeta, destino, fps, a.calidad)
            previo = {"huella": h}
            escribir_json(marca, previo)
            info["render"] = f"{r['segundos']} s"
            hoja(destino, cap, base / "hojas" / f"{cap['id']}.jpg")
        elif not (base / "hojas" / f"{cap['id']}.jpg").exists():
            hoja(destino, cap, base / "hojas" / f"{cap['id']}.jpg")
        if hecha is None:
            hecha = rv.revisar_despues(base, cap, fps, destino, antes)
            hecha["modo"] = modo
            previo["revision"] = hecha
            escribir_json(marca, previo)
        else:
            hecha = {**hecha, "segundos": {}}          # ya se pagó en la pasada que la hizo
        apunta_revision(hecha)
        info["hoja"] = str(base / "hojas" / f"{cap['id']}.jpg")
        d_real = duracion(destino)
        if abs(d_real - cap["duracion"]) > 0.12:
            info["aviso"] = f"el render dura {d_real:.2f} s y el capítulo {cap['duracion']:.2f} s"
        videos.append(destino)
        resultado["capitulos"].append(info)

    # 5. unir capítulos y mezclar el sonido
    total = float(m["duracion"])
    video = base / "render" / f"video-{a.calidad}.mp4"
    unir(videos, video, True)
    # las costuras: una imagen de uno a tres fotogramas entre dos capítulos solo se ve con los dos a los lados
    try:
        t0 = time.time()
        avisos_rev.extend(rv.frases_uniones(rv.uniones(video, list(zip(m["capitulos"], videos)), fps, base / "revision")))
        segundos["uniones"] = round(time.time() - t0, 1)
    except Exception as e:  # noqa: BLE001
        log(f"[render] no pude mirar las uniones entre capítulos: {e}")
    for nombre in ("voz", "sfx", "amb"):
        unir([audio / f"{nombre}-{c['id']}.flac" for c in m["capitulos"]], audio / f"{nombre}.flac", False)
        largo, debe = duracion(audio / f"{nombre}.flac"), float(m["duracion"])
        if abs(largo - debe) > 0.1:                   # una pista de capítulo corta desfasa todo lo que viene detrás
            avisos_rev.append(f"la pista de {nombre} dura {largo:.2f} s y el vídeo {debe:.2f} s: desde algún capítulo, "
                              f"{'la voz' if nombre == 'voz' else 'los efectos' if nombre == 'sfx' else 'el sonido de los clips'} "
                              "va desfasado (mira las duraciones de montaje/audio/" + nombre + "-cNN.flac)")
    musica = Path(a.musica) if a.musica else proy / "musica" / "musica.mp3"
    entradas = ["-i", str(video), "-i", str(audio / "voz.flac"), "-i", str(audio / "sfx.flac"), "-i", str(audio / "amb.flac")]
    # la voz manda: la música y también los efectos se agachan mientras se habla (un efecto fuerte justo antes de
    # una frase, o encima de ella, se come las primeras sílabas)
    filtro = (f"[1:a]{TRATO_VOZ},asplit=3[v1][v2][v3];" + cadena_efectos("[v3]", "[2:a]", a.vol_efectos) +
              f";[3:a]volume={a.ambiente:.3f}[am];")
    if musica.exists():
        entradas += ["-stream_loop", "-1", "-i", str(musica)]
        filtro += (f"[4:a]atrim=0:{total:.3f},aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                   f"afade=t=in:d=1.2,afade=t=out:st={max(0.0, total - 2.4):.3f}:d=2.4,volume={a.vol_musica:.3f}[m0];"
                   "[m0][v2]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=450[m1];"
                   "[v1][m1][fx][am]amix=inputs=4:normalize=0:dropout_transition=0,")
    else:
        filtro += "[v2]anullsink;[v1][fx][am]amix=inputs=3:normalize=0:dropout_transition=0,"
        resultado["aviso_musica"] = "sin música: no existe musica/musica.mp3"
    filtro += f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,atrim=0:{total:.3f}[mix]"
    final = proy / f"{slug(m['video'].get('titulo', proy.name))}{'-borrador' if a.calidad == 'borrador' else ''}.mp4"
    guion = audio / "mezcla.filtro.txt"
    guion.write_text(filtro, encoding="utf-8")
    ffmpeg(*entradas, "-filter_complex_script", str(guion), "-map", "0:v", "-map", "[mix]", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total:.3f}", str(final), timeout=3600)
    resultado.update({"video": str(final), "duracion": round(duracion(final), 2), "mb": round(final.stat().st_size / 1e6, 1)})
    # la revisión de oído: si la mezcla no se entiende en algún tramo, la música o un efecto tapan la voz
    escucha = None
    try:
        escucha = rv.oido(final, voces, m["video"].get("idioma", "es"), audio)
    except Exception as e:  # noqa: BLE001
        log(f"[render] no pude escuchar la mezcla: {e}")
    if escucha:
        avisos_rev.extend(escucha["avisos"])
    # y la de niveles: un efecto que suena tan alto como el narrador mientras habla
    pisa = None
    try:
        pisa = rv.efectos_sobre_voz(audio, f"[0:a]{TRATO_VOZ}[v]",
                                    f"[0:a]{TRATO_VOZ}[v3];" + cadena_efectos("[v3]", "[1:a]", a.vol_efectos))
    except Exception as e:  # noqa: BLE001
        log(f"[render] no pude medir los efectos frente a la voz: {e}")
    if pisa:
        avisos_rev.extend(pisa["avisos"])
    # quietud: cuánto tiempo pasa sin que cambie nada en pantalla. Un dato para decidir, no un fallo
    resultado["revision"] = {}
    if not rapida:
        try:
            t0 = time.time()
            q = rv.quietud(final, m, base)
            segundos["quietud"] = round(time.time() - t0, 1)
            if q.get("error"):
                sin_medir.append(f"quietud: {q['error']}")
            else:
                observaciones.extend(f"quietud: {x}" for x in q.get("avisos") or [])
                resultado["revision"]["quietud"] = {k: q[k] for k in ("con_cambio", "hueco_mas_largo", "huecos", "huecos_de_3_a_4_s", "referencia")}
        except Exception as e:  # noqa: BLE001
            log(f"[render] no pude medir la quietud: {e}")
    # el acento de la locución (informativo): no cuenta para `limpia`
    try:
        import acento  # noqa: PLC0415
        import plan as pl  # noqa: PLC0415
        ac = acento.resumen_proyecto(proy, pl.leer(proy / "plan.txt"))
        if ac.get("ok"):
            resultado["revision"]["acento"] = {k: ac[k] for k in ("lectura", "seseo", "eses_caidas", "estiradas", "reparto")}
    except Exception as e:  # noqa: BLE001
        log(f"[render] no pude medir el acento: {e}")
    cierra_revision()
    if pisa:
        resultado["revision"]["efecto_mas_alto_al_hablar_db"] = pisa["efecto_mas_alto_al_hablar_db"]
    if escucha:
        resultado["revision"]["oido"] = {"palabras": escucha["palabras"], "entendidas": escucha["entendidas"]}
    else:
        resultado["revision"]["oido"] = "sin transcriptor: la voz sobre la música y los efectos no se ha podido comprobar"
    print(json.dumps(resultado, ensure_ascii=False))


if __name__ == "__main__":
    main()
