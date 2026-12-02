"""Convierte el montaje ya resuelto (montaje.json) en un proyecto HyperFrames.

  python construir.py --montaje <proyecto>/montaje/montaje.json

Cada capítulo es una composición propia (<proyecto>/montaje/hf/c01.html, c02.html…): así se
renderizan por separado y, si cambias un plano, solo se vuelve a renderizar su capítulo.
También deja montaje/eventos.json con los efectos de sonido de cada capítulo (los usa mezcla.py).

montaje.json lo escribe plan.py a partir del guion técnico; su forma está en references/plan.md.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (SKILL_DIR, asegurar_utf8, ejecutable, entorno_con_herramientas, escribir_json, ffmpeg,  # noqa: E402
                   leer_json, log)
import mapa as mp  # noqa: E402
import vivo  # noqa: E402
import hf  # noqa: E402
from mundo import Mundo, ventana  # noqa: E402

MOTOR = SKILL_DIR / "motor"
GSAP = "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"
VERSION_HF = "0.9.56"

ESTILO = {
    "fondo": "#0a0c0f", "tinta": "#f1ede4", "acento": "#e8a33d", "tenue": "#8b96a3",
    "tierra": "#27303a", "tierra2": "#1a2028", "mar": "#0c1016", "frontera": "#54606d",
    "papel": "#efe9dc", "resalte": "#f5d547", "hilo": "#c8372d",
    "etalonaje": "contrast(1.06) saturate(0.86) brightness(0.97)",
    "tinte": "", "tinte_fuerza": 0.0, "grano": 0.16, "vineta": 1.0,
    # materiales y tipografías del tablero y de los rótulos: cada vídeo pone los suyos (@estilo o estilo.css)
    "tinta_papel": "#1b1a17", "marca": "#c2281f", "cinta": "#0e0e0e", "cinta_tinta": "#f4f1e8", "foto_borde": "#f1ede2",
    "foto_filtro": "grayscale(1) contrast(1.12) sepia(0.16) brightness(1.02)",
    "f_titular": '"Playfair Display", serif', "f_etiqueta": '"JetBrains Mono", monospace',
    "f_doc": '"Special Elite", "Courier Prime", monospace', "f_maquina": '"Courier Prime", monospace',
    "f_mano": '"Caveat", cursive', "f_cuerpo": '"Source Serif 4", serif', "f_fino": '"Cormorant Garamond", serif',
    "f_base": '"Montserrat", sans-serif',
}


def e(s) -> str:
    return html.escape(str(s), quote=True)


def enfasis(s: str) -> str:
    """*palabra* → en color de acento."""
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", e(s))


def n3(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") if "." in f"{x:.3f}" else f"{x:.3f}"


def enlazar(origen: Path, destino: Path) -> None:
    """Enlace duro (no ocupa el doble); si el disco no deja, copia."""
    if destino.exists():
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(origen, destino)
    except OSError:
        shutil.copy2(origen, destino)


class Recursos:
    """Lleva a la carpeta del capítulo los archivos que usa (cada uno se prepara una sola vez)."""

    def __init__(self, comun: Path, proyecto: Path):
        self.comun = comun / "media"
        self.proyecto = proyecto                           # la carpeta del capítulo (su proyecto HyperFrames)
        self.media = proyecto / "assets" / "media"
        self.comun.mkdir(parents=True, exist_ok=True)
        self.media.mkdir(parents=True, exist_ok=True)
        self.hechos: dict[str, str] = {}

    def _nombre(self, origen: Path, ext: str, extra: str = "") -> str:
        st = origen.stat()
        if origen.suffix.lower() in (".flac", ".wav", ".mp3", ".m4a") and st.st_size < 300e6:
            # las pistas de audio se vuelven a escribir en cada render: cuenta lo que llevan dentro, no la hora.
            # Con la hora, el capítulo cambiaba de nombre de archivo en cada pasada y se renderizaba entero otra vez
            marca = hashlib.sha1(origen.read_bytes()).hexdigest()
        else:
            marca = f"{st.st_size}|{int(st.st_mtime)}"
        clave = hashlib.sha1(f"{origen.resolve()}|{marca}|{extra}".encode()).hexdigest()[:10]
        base = re.sub(r"[^a-zA-Z0-9]+", "-", origen.stem).strip("-").lower()[:40] or "archivo"
        return f"{base}-{clave}{ext}"

    def imagen(self, ruta: str, ancho_max: int = 2880) -> str:
        origen = Path(ruta)
        if not origen.exists():
            raise FileNotFoundError(f"No encuentro la imagen: {ruta}")
        clave = f"img|{origen.resolve()}|{ancho_max}"
        if clave in self.hechos:
            return self.hechos[clave]
        nombre = self._nombre(origen, ".jpg", str(ancho_max))
        if not (self.comun / nombre).exists():
            ffmpeg("-i", str(origen), "-vf", f"scale='min({ancho_max},iw)':-2", "-q:v", "2", "-frames:v", "1",
                   "-update", "1", str(self.comun / nombre), timeout=120)
        enlazar(self.comun / nombre, self.media / nombre)
        self.hechos[clave] = f"assets/media/{nombre}"
        return self.hechos[clave]

    def fotograma(self, video: str, t: float) -> str:
        """Saca un fotograma de un vídeo (para la foto fija de una pieza viva). Devuelve su ruta."""
        origen = Path(video)
        destino = self.comun / f"{self._nombre(origen, '', f'{t:.3f}')}-f.jpg"
        if not destino.exists():
            ffmpeg("-ss", f"{max(0.0, t):.3f}", "-i", str(origen), "-frames:v", "1", "-q:v", "2", "-update", "1", str(destino), timeout=120)
        return str(destino)

    def velado(self, video: str, entrada: float, salida: float) -> str:
        """Un trozo de vídeo ya desenfocado y pequeño, para ponerlo de fondo vivo debajo de un gráfico.

        Se hornea con ffmpeg (desenfocar un vídeo en el navegador, fotograma a fotograma, es lo más caro que hay)."""
        origen = Path(video)
        clave = f"vel|{origen.resolve()}|{entrada:.3f}|{salida:.3f}"
        if clave in self.hechos:
            return self.hechos[clave]
        nombre = self._nombre(origen, ".mp4", f"velado{entrada:.3f}-{salida:.3f}")
        if not (self.comun / nombre).exists():
            ffmpeg("-ss", f"{max(0.0, entrada):.3f}", "-t", f"{max(0.5, salida - entrada):.3f}", "-i", str(origen), "-an", "-vf",
                   "scale=640:-2,gblur=sigma=9,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                   "-g", "12", "-movflags", "+faststart", str(self.comun / nombre), timeout=300)
        enlazar(self.comun / nombre, self.media / nombre)
        self.hechos[clave] = f"assets/media/{nombre}"
        return self.hechos[clave]

    def medidas(self, ruta: str) -> tuple[int, int]:
        """Ancho y alto de una imagen (para enmarcarla con su proporción, sin recortarla)."""
        try:
            r = subprocess.run([ejecutable("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=width,height", "-of", "csv=p=0:s=x", str(ruta)], capture_output=True, text=True,
                               timeout=60, env=entorno_con_herramientas())
            w, h = (r.stdout or "").strip().split("\n")[0].split("x")[:2]
            return int(w), int(h)
        except (OSError, ValueError, subprocess.SubprocessError):
            return 16, 9

    def mosaico(self, ruta: str, lado: int = 2600) -> str:
        """Textura sin costuras: la imagen y sus tres espejos en un cuadrado de 2×2."""
        origen = Path(ruta)
        clave = f"mos|{origen.resolve()}"
        if clave in self.hechos:
            return self.hechos[clave]
        nombre = self._nombre(origen, ".jpg", f"mosaico{lado}")
        if not (self.comun / nombre).exists():
            ffmpeg("-i", str(origen), "-filter_complex",
                   f"[0:v]split=2[a][b];[b]hflip[bh];[a][bh]hstack[t];[t]split=2[t1][t2];[t2]vflip[bot];[t1][bot]vstack,scale={lado}:{lado}",
                   "-q:v", "3", "-frames:v", "1", "-update", "1", str(self.comun / nombre), timeout=180)
        enlazar(self.comun / nombre, self.media / nombre)
        self.hechos[clave] = f"assets/media/{nombre}"
        return self.hechos[clave]

    def archivo(self, ruta: str) -> str:
        origen = Path(ruta)
        if not origen.exists():
            raise FileNotFoundError(f"No encuentro el archivo: {ruta}")
        clave = f"f|{origen.resolve()}"
        if clave in self.hechos:
            return self.hechos[clave]
        nombre = self._nombre(origen, origen.suffix.lower())
        enlazar(origen, self.media / nombre)
        self.hechos[clave] = f"assets/media/{nombre}"
        return self.hechos[clave]

    def dibujo(self, ruta: str, lado_max: int = 1600) -> str:
        """Una ilustración para fundir con una pieza: en PNG, para no perder el borde ni la transparencia si la trae."""
        origen = Path(ruta)
        clave = f"dib|{origen.resolve()}"
        if clave in self.hechos:
            return self.hechos[clave]
        nombre = self._nombre(origen, ".png", f"dibujo{lado_max}b")
        if not (self.comun / nombre).exists():
            # el fondo liso se lleva a negro o a blanco puros: el «negro» de un óleo generado es un gris muy oscuro
            # y, fundido en modo pantalla, dejaría ver el rectángulo de la imagen
            niveles = ""
            try:
                r = subprocess.run([ejecutable("ffmpeg") or "ffmpeg", "-hide_banner", "-nostats", "-i", str(origen), "-vf",
                                    "crop=iw/12:ih/12:iw/40:ih/40,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
                                    "-frames:v", "1", "-f", "null", "-"], capture_output=True, text=True, timeout=120,
                                   env=entorno_con_herramientas())
                m = re.search(r"YAVG=([0-9.]+)", r.stdout or "")
                esquina = float(m.group(1)) if m else 128.0
                if esquina < 70:
                    x = min(0.3, (esquina + 16) / 255)
                    niveles = f",colorlevels=rimin={x:.3f}:gimin={x:.3f}:bimin={x:.3f}"
                elif esquina > 185:
                    x = max(0.7, (esquina - 12) / 255)
                    niveles = f",colorlevels=rimax={x:.3f}:gimax={x:.3f}:bimax={x:.3f}"
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
            ffmpeg("-i", str(origen), "-vf",
                   f"scale='min({lado_max},iw)':'min({lado_max},ih)':force_original_aspect_ratio=decrease{niveles}",
                   "-frames:v", "1", "-update", "1", str(self.comun / nombre), timeout=180)
        enlazar(self.comun / nombre, self.media / nombre)
        self.hechos[clave] = f"assets/media/{nombre}"
        return self.hechos[clave]

    def incrustar(self, html: str, recursos: dict | None) -> str:
        """Cambia las referencias @nombre de una pieza libre (url(@textura-x), src="@k01.3") por su archivo ya preparado."""
        vacio = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
        for marca, ruta in sorted((recursos or {}).items(), key=lambda kv: -len(kv[0])):
            if not ruta:
                url = vacio
            elif Path(ruta).stem.startswith("textura-"):
                url = self.mosaico(ruta)
            elif Path(ruta).stem.startswith("ilustracion-"):
                url = self.dibujo(ruta)
            elif Path(ruta).parent.name == "logos" or Path(ruta).suffix.lower() == ".svg":
                url = self.archivo(ruta)                  # un logo va tal cual: con su transparencia y sin recomprimir
            else:
                url = self.imagen(ruta)
            html = re.sub(r"(?<=[(\"'])" + re.escape(marca) + r"(?=[)\"'])", url, html)
        return html


class Capitulo:
    """Acumula el HTML, las llamadas de animación y los sonidos de un capítulo."""

    def __init__(self, cap: dict, estilo: dict, rec: Recursos, fps: int, proy: Path | None = None):
        self.cap, self.estilo, self.rec, self.fps = cap, estilo, rec, fps
        self.proy = proy or Path(".")
        self.html: list[str] = []
        self.js: list[str] = []
        self.sonidos: list[dict] = []
        self.defs: dict[str, str] = {}        # vista de mapa → id del <g> base
        self.defs_html: list[str] = []
        self.rnd = random.Random(cap["id"])

    def sonido(self, t: float, nombre: str, vol: float = 1.0) -> None:
        if t >= 0:
            self.sonidos.append({"t": round(t, 3), "sfx": nombre, "vol": vol})

    def llama(self, texto: str) -> None:
        self.js.append(texto)

    # ───────────────────────── capas sobre el metraje ─────────────────────────
    def capas(self, p: dict) -> str:
        pid, t, d = p["id"], p["t"], p["d"]
        partes: list[str] = []
        capas = p.get("capas") or []
        tipos = {c["tipo"] for c in capas}
        if self.estilo.get("tinte") and p["tipo"] in ("V", "F"):
            partes.append('<div class="tinte"></div>')
        if tipos & {"rotulo", "nombre", "credito"}:
            partes.append('<div class="sombra-inferior"></div>')
        if "linea" in tipos:
            partes.append('<div class="sombra-lateral"></div>')
        if "cifra" in tipos:
            partes.append('<div class="velo"></div>')
        dichos = [c for c in capas if c["tipo"] == "dice"]
        montajes: list[str] = []
        for i, c in enumerate(capas):
            cid = f"{pid}-k{i}"
            tc = t + float(c.get("t", 0.0))
            dc = max(0.4, d - float(c.get("t", 0.0)))
            if c["tipo"] == "hf":
                # un efecto del catálogo de HyperFrames encima del metraje: va fuera de la capa de rótulos, como
                # hijo directo del marco (la cámara del plano no lo mueve; sus transiciones, sí)
                if c.get("dura"):
                    dc = max(0.6, min(dc, float(str(c["dura"]).replace(",", "."))))
                ini_c, dur_c, _ = ventana(tc, dc, self.fps)
                if c.get("velo"):
                    partes.append('<div class="velo"></div>')
                montajes.append(hf.anfitrion(c, cid, ini_c, dur_c, dc, 3, self.rec.proyecto, self.proy))
                self.sonido(tc + 0.05, "tic", 0.4)
                continue
            if c["tipo"] == "dice":
                # el texto que acompaña a la voz: cada palabra entra cuando se dice; el siguiente texto releva a este
                orden = dichos.index(c)
                sig = dichos[orden + 1] if orden + 1 < len(dichos) else None
                hasta = max(0.5, float(sig.get("t", 0.0)) - float(c.get("t", 0.0))) if sig else None
                largo = len(re.sub(r"[*/]", "", c["a"]))
                tam = " corto" if largo <= 12 else (" largo" if largo > 44 else "")
                velo = "" if c.get("nitido") or p["tipo"] not in ("V", "F") else f'<div class="velo-dice" id="{cid}-v"></div>'
                como = f'-{c["como"]}' if c.get("como") else ""
                partes.append(f'{velo}<div class="dice{" dice" + como if como else ""} pos-{c.get("pos", "centro")}{tam}" id="{cid}" data-efecto="dice{como}">'
                              f'{vivo.html_dice(c["a"], e)}</div>')
                op = {"marco": f"#{pid}" if velo else "", "nitido": not velo, "primera": orden == 0,
                      "quedan": round((d - float(c.get("t", 0.0)) - hasta) if hasta else 0.0, 3)}
                if hasta is not None:
                    op["hasta"] = round(hasta, 3)
                self.llama(f'Doc.dice("#{cid}", {n3(tc)}, {n3(dc)}, {json.dumps(c.get("palabras") or [])}, '
                           f'{json.dumps(op, separators=(",", ":"))});')
                continue
            if c["tipo"] == "rotulo":
                b = f'<span class="caja"><span class="b">{e(c["b"])}</span></span>' if c.get("b") else ""
                partes.append(f'<div class="rotulo" id="{cid}"><div class="raya"></div>'
                              f'<span class="caja"><span class="a">{e(c["a"])}</span></span>{b}</div>')
                self.llama(f'Doc.rotulo("#{cid}", {n3(tc)}, {n3(dc)});')
                self.sonido(tc + 0.14, "tic", 0.5)
            elif c["tipo"] == "nombre":
                x, y = c.get("x", 6), c.get("y", 70)
                b = f'<span class="caja"><span class="b">{e(c["b"])}</span></span>' if c.get("b") else ""
                partes.append(f'<div class="nombre" id="{cid}" style="left:{x}%;top:{y}%"><div class="punto"></div>'
                              f'<div class="textos"><span class="caja"><span class="a">{e(c["a"])}</span></span>{b}</div></div>')
                self.llama(f'Doc.nombre("#{cid}", {n3(tc)}, {n3(dc)});')
                self.sonido(tc + 0.18, "tic", 0.5)
            elif c["tipo"] == "cifra":
                lado = " izq" if c.get("lado") == "izq" else ""
                eti = f'<div class="e">{e(c["b"])}</div>' if c.get("b") else ""
                partes.append(f'<div class="cifra{lado}" id="{cid}"><div class="n">{enfasis(c["a"])}</div>{eti}</div>')
                self.llama(f'Doc.cifra("#{cid}", {n3(tc)}, {n3(dc)});')
                self.sonido(tc + 0.08, "golpe", 0.7)
            elif c["tipo"] == "linea":
                años = c["años"]
                actual = c.get("actual", len(años) - 1)
                paso = 86
                filas = "".join(
                    f'<div class="año{" actual" if k == actual else ""}" style="top:{k * paso}px"><i></i>{e(a)}</div>'
                    for k, a in enumerate(años))
                y1 = 540 - 30 - actual * paso
                y0 = y1 + paso * (1 if actual > 0 else -1)
                partes.append(f'<div class="linea-v" id="{cid}"><div class="eje"></div>'
                              f'<div class="carril">{filas}</div></div>')
                self.llama(f'Doc.lineaV("#{cid}", {n3(tc)}, {n3(dc)}, {y0}, {y1});')
                self.sonido(tc + 0.5, "tic", 0.45)
            elif c["tipo"] == "credito":
                # en una prueba real arrimada a la izquierda, el crédito va a la derecha: debajo del objeto está su pie
                lado_a = p.get("lado") or ("izq" if dichos else "") if p["tipo"] == "A" else ""
                partes.append(f'<div class="credito{" der" if lado_a == "izq" else ""}" id="{cid}">{e(c["a"])}</div>')
                self.llama(f'Doc.aparece("#{cid}", {n3(tc)}, {n3(dc)}, 0.25);')
        if not partes:
            return "".join(montajes)
        ini, dur, _ = ventana(t, d, self.fps)
        return (f'<div class="clip sobre" id="{pid}-s" data-start="{ini}" data-duration="{dur}" '
                f'data-track-index="2">{"".join(partes)}</div>{"".join(montajes)}')

    # ───────────────────────── metraje ─────────────────────────
    def metraje(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        ini, dur, _ = ventana(t, d, self.fps)
        if p["tipo"] == "V":
            src = self.rec.archivo(p["archivo"])
            ritmo = float(p.get("ritmo", 1.0))
            extra = f' data-playback-rate="{n3(ritmo)}"' if abs(ritmo - 1.0) > 0.005 else ""
            origen = ventana(t, d, self.fps, float(p.get("entrada", 0.0)), ritmo)[2]
            medio = (f'<video class="clip" id="{pid}-m" src="{src}" data-start="{ini}" data-duration="{dur}" '
                     f'data-media-start="{origen}"{extra} data-track-index="0" muted playsinline></video>')
            cuerpo = f'<div class="inner"><div class="golpeo etalonaje">{medio}</div></div>'
        elif p["tipo"] == "F":
            src = self.rec.imagen(p["archivo"])
            medio = (f'<img class="clip foto" id="{pid}-m" src="{src}" alt="" data-start="{ini}" '
                     f'data-duration="{dur}" data-track-index="0" />')
            cuerpo = f'<div class="inner"><div class="golpeo etalonaje">{medio}</div></div>'
        else:  # A: foto o documento real, como objeto: enmarcado con su proporción sobre un fondo desenfocado
            src = self.rec.imagen(p["archivo"])
            w, h = self.rec.medidas(p["archivo"])
            lado = p.get("lado") or ("izq" if any(c["tipo"] == "dice" for c in p.get("capas") or []) else "")
            tope_w, tope_h = (820, 800) if lado else (1320, 800)
            if p.get("pie"):
                tope_h -= 110                                  # sitio para el pie, debajo
            k = min(tope_w / max(w, 1), tope_h / max(h, 1))
            tw, th = round(w * k), round(h * k)
            cx = {"izq": 27, "der": 73}.get(lado, 50)
            sube = 44 if p.get("pie") else 0                   # marco y pie, centrados como un bloque: el pie no baja a la franja del crédito
            pie = (f'<div class="archivo-pie" style="left:{cx}%;top:calc(50% + {th // 2 + 26 - sube}px)">{e(p["pie"])}</div>'
                   if p.get("pie") else "")
            vivo_html, pista = self._fondo_vivo(p)
            fondo = vivo_html or f'<img class="archivo-fondo" src="{src}" alt="" />'
            cuerpo = (f'<div class="clip{" con-fondo-vivo" if vivo_html else ""}" id="{pid}-m" data-start="{ini}" data-duration="{dur}" '
                      f'data-track-index="{pista}" style="position:absolute;inset:0">{fondo}'
                      f'<div class="inner"><div class="archivo-tarjeta" style="width:{tw}px;height:{th}px;left:{cx}%;'
                      f'margin:-{th // 2 + sube}px 0 0 -{tw // 2}px"><img src="{src}" alt="" /></div>{pie}</div></div>')
            cuerpo = self._video_de_fondo(p) + cuerpo
            self.llama(f'Doc.archivo("#{pid}-m", {n3(t)}, {n3(d)}{", " + n3(float(p["pie_t"])) if p.get("pie_t") is not None else ""});')
            if vivo_html:
                self._anima_fondo(p, f"#{pid}")
            self.sonido(t + 0.02, "papel", 0.6)
        self.html.append(f'<div class="marco" id="{pid}">{cuerpo}{self.capas(p)}</div>')
        mov = p.get("mov") or ("quieto" if p["tipo"] in ("V", "A") else "push")
        if mov != "fijo":
            self.llama(f'Doc.camara("#{pid}", {n3(t)}, {n3(d)}, "{mov}");')
        for g in p.get("punch") or []:
            self.llama(f'Doc.punch("#{pid}", {n3(t + float(g))});')
            self.sonido(t + float(g), "golpe", 0.5)

    # ───────────────────────── gráficos ─────────────────────────
    # El fondo de un gráfico puede ser una imagen desenfocada (fondo: @imagen) o el metraje anterior, que sigue
    # debajo en marcha y velado (fondo: sigue, o fondo: @k03.2): así un rótulo, una cifra o un documento no cortan
    # a negro, entran sobre lo que se estaba viendo.
    def _fondo_vivo(self, p: dict) -> tuple[str, int]:
        """Lo que va al fondo de un plano con fondo vivo (velo de color y, si viene de un plano concreto, su último
        fotograma nítido, que se funde) y la pista del plano (el vídeo de fondo ocupa la 0)."""
        if not (p.get("fondo_video") or p.get("fondo_de")):
            return "", 0
        partes = ""
        de = p.get("fondo_de") or {}
        if not p.get("fondo_video") and p.get("fondo"):
            partes += f'<img class="fondo-img" src="{self.rec.imagen(p["fondo"], 1280)}" alt="" />'
        partes += '<div class="fondo-velo"></div>'
        if de.get("archivo"):
            partes += f'<img class="fondo-nitido" src="{self.rec.imagen(self.rec.fotograma(de["archivo"], float(de.get("t", 0.0))))}" alt="" />'
        elif de.get("imagen"):
            partes += f'<img class="fondo-nitido" src="{self.rec.imagen(de["imagen"])}" alt="" />'
        return partes, 1

    def _video_de_fondo(self, p: dict) -> str:
        fv = p.get("fondo_video")
        if not fv:
            return ""
        ini, dur, _ = ventana(p["t"], p["d"], self.fps)
        largo = max(0.5, float(fv["salida"]) - float(fv["entrada"]))
        ritmo = 0.5 if largo / 0.5 >= p["d"] else max(0.2, min(1.0, largo / p["d"]))      # despacio: da para más y pesa menos
        return (f'<video class="clip fondo-vid" id="{p["id"]}-fv" src="{self.rec.velado(fv["archivo"], float(fv["entrada"]), float(fv["salida"]))}" '
                f'data-start="{ini}" data-duration="{dur}" data-media-start="0" data-playback-rate="{n3(ritmo)}" '
                f'data-track-index="0" muted playsinline></video>')

    def _anima_fondo(self, p: dict, sel: str) -> None:
        de = p.get("fondo_de") or {}
        cfg = {"mov": de.get("mov", ""), "dMov": de.get("d", p["d"])}
        self.llama(f'Doc.fondoVivo("{sel}", {n3(p["t"])}, {n3(p["d"])}, {json.dumps(cfg, separators=(",", ":"))});')

    def _fondo(self, p: dict) -> str:
        vivo_html, _ = self._fondo_vivo(p)
        if vivo_html:
            return vivo_html
        if p.get("fondo"):
            return f'<img class="fondo-img" src="{self.rec.imagen(p["fondo"], 1280)}" alt="" />'
        return ""

    def _grafico(self, p: dict, clase: str, interior: str, pista: int = 1) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        ini, dur, _ = ventana(t, d, self.fps)
        con_vivo = bool(p.get("fondo_video") or p.get("fondo_de"))
        if con_vivo:
            clase += " con-fondo-vivo"
            self._anima_fondo(p, f"#{pid}")
        if p.get("videos"):
            # La pieza lleva vídeos en marcha dentro, y cada uno es un clip con su segundo. HyperFrames no resuelve bien
            # un clip con reloj metido dentro de otro (saca los fotogramas con un reloj y lo enseña con el otro), así que
            # este gráfico va SIN reloj: su entrada y su salida las lleva la línea de tiempo, en los mismos instantes.
            # A su lado queda un clip vacío con su ventana, que es lo que mira la revisión para contar fotogramas.
            fin = n3(float(ini) + float(dur))
            self.html.append(
                f'<div class="marco" id="{pid}"><div class="inner">{self._video_de_fondo(p)}'
                f'<div class="clip" id="{pid}-c" data-start="{ini}" data-duration="{dur}" data-track-index="{pista}"></div>'
                f'<section class="grafico {clase}" id="{pid}-g" style="visibility:hidden">{interior}</section></div>'
                f'{self.capas(p)}</div>')
            self.llama(f'tl.fromTo("#{pid}-g", {{autoAlpha: 0}}, {{autoAlpha: 1, duration: 0.001, ease: "none"}}, {ini});')
            self.llama(f'tl.fromTo("#{pid}-g", {{autoAlpha: 1}}, {{autoAlpha: 0, duration: 0.001, ease: "none", immediateRender: false}}, {fin});')
            return
        self.html.append(
            f'<div class="marco" id="{pid}"><div class="inner">{self._video_de_fondo(p)}'
            f'<section class="clip grafico {clase}" id="{pid}-g" data-start="{ini}" data-duration="{dur}" '
            f'data-track-index="{pista}">{interior}</section></div>{self.capas(p)}</div>')

    def titulo(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        var = p.get("variante", "titulo")
        if var == "capitulo":
            total, n = int(p.get("de", 0)), p.get("numero", "")
            pasos = ""
            if total and str(n).isdigit():
                pasos = '<div class="pasos">' + "".join(
                    f'<i class="{"on" if k < int(n) else ""}"></i>' for k in range(total)) + "</div>"
            eti = e(p.get("etiqueta", ""))
            interior = (f'{self._fondo(p)}<div class="bloque" style="display:flex;align-items:center;gap:70px">'
                        f'<div class="num">{e(n)}</div><div class="lado">'
                        f'{f"<div class=eti>{eti}</div>" if eti else ""}'
                        f'<div class="caja"><h2>{e(p["texto"])}</h2></div>{pasos}</div></div>')
            self._grafico(p, "capitulo", interior)
            self.llama(f'Doc.capitulo("#{pid}-g", {n3(t)}, {n3(d)});')
            self.sonido(t - 0.9, "subida", 0.6)
            self.sonido(t + 0.08, "golpe-grave", 0.9)
        elif var == "golpe":
            txt = p["texto"]
            largo = len(re.sub(r"[*]", "", txt))
            tam = "" if largo <= 9 else (" medio" if largo <= 16 else " largo")
            sub = f'<div class="s">{e(p["sub"])}</div>' if p.get("sub") else ""
            interior = (f'{self._fondo(p)}<div class="bloque" style="position:relative;display:flex;flex-direction:column;'
                        f'align-items:center;gap:18px"><div class="t{tam}">{enfasis(txt)}</div>{sub}</div>'
                        f'<div class="destello"></div>')
            self._grafico(p, "golpe", interior)
            self.llama(f'Doc.golpe("#{pid}-g", {n3(t)}, {n3(d)});')
            self.sonido(t, "golpe", 1.0)
        elif var == "fecha":
            año = str(p["texto"])
            ruedas = ""
            for i, ch in enumerate(año):
                if ch.isdigit():
                    dig = int(ch)
                    serie = [(dig - k) % 10 for k in range(min(3 + i, 6), -1, -1)]
                    ruedas += '<div class="rueda"><div class="tira">' + "".join(f"<span>{x}</span>" for x in serie) + "</div></div>"
                else:
                    ruedas += f'<div class="rueda" style="width:90px"><div class="tira"><span>{e(ch)}</span></div></div>'
            lugar = f'<div class="lugar">{e(p["sub"])}</div>' if p.get("sub") else ""
            interior = (f'{self._fondo(p)}<div class="bloque" style="position:relative;display:flex;flex-direction:column;'
                        f'align-items:center;gap:26px"><div class="ruedas">{ruedas}</div>{lugar}</div>')
            self._grafico(p, "fecha", interior)
            self.llama(f'Doc.fecha("#{pid}-g", {n3(t)}, {n3(d)});')
            self.sonido(t + 0.1, "ruedas", 0.8)
            self.sonido(t + 0.9, "golpe-grave", 0.6)
        elif var == "dice":
            # una frase a pantalla completa que entra palabra a palabra con la voz (sobre el fondo que se le dé)
            largo = len(re.sub(r"[*/]", "", str(p["texto"])))
            tam = " corto" if largo <= 12 else (" largo" if largo > 44 else "")
            como = f'-{p["como"]}' if p.get("como") else ""
            interior = (f'{self._fondo(p)}<div class="dice{" dice" + como if como else ""} pos-{p.get("pos", "centro")}{tam}" id="{pid}-d" data-efecto="dice{como}">'
                        f'{vivo.html_dice(str(p["texto"]), e)}</div>')
            self._grafico(p, "dice-g", interior)
            self.llama(f'Doc.dice("#{pid}-d", {n3(t)}, {n3(d)}, {json.dumps(p.get("palabras") or [])}, {{}});')
        else:
            palabras = "".join(f'<span class="pal"><b>{e(w)}</b></span> ' for w in str(p["texto"]).split())
            pre = f'<div class="pre">{e(p["pre"])}</div>' if p.get("pre") else ""
            sub = f'<div class="sub">{e(p["sub"])}</div>' if p.get("sub") else ""
            interior = (f'{self._fondo(p)}<div class="bloque" style="position:relative;display:flex;flex-direction:column;'
                        f'align-items:center;gap:34px">{pre}<h1>{palabras}</h1><div class="raya"></div>{sub}</div>')
            self._grafico(p, "titulo", interior)
            self.llama(f'Doc.titulo("#{pid}-g", {n3(t)}, {n3(d)});')
            self.sonido(t - 1.1, "subida", 0.7)
            self.sonido(t + 0.1, "golpe-grave", 1.0)

    def cita(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        texto = e(p["texto"])
        texto = re.sub(r"\[\[(.+?)\]\]", r"<mark><i></i><b>\1</b></mark>", texto)
        largo = " largo" if len(p["texto"]) > 190 else ""
        cab = ""
        if p.get("cabecera"):
            partes = [x.strip() for x in str(p["cabecera"]).split("|")]
            cab = f'<div class="cab"><span>{e(partes[0])}</span><span>{e(partes[1]) if len(partes) > 1 else ""}</span></div>'
        pie = f'<div class="pie">{e(p["fuente"])}</div>' if p.get("fuente") else ""
        clase = "cita oscuro" if p.get("variante") == "oscuro" else "cita"
        interior = f'{self._fondo(p)}<div class="hoja">{cab}<div class="texto{largo}">{texto}</div>{pie}</div>'
        self._grafico(p, clase, interior)
        tres = p.get("resalte_t")
        self.llama(f'Doc.cita("#{pid}-g", {n3(t)}, {n3(d)}{", " + n3(float(tres)) if tres is not None else ""});')
        self.sonido(t + 0.02, "papel", 0.8)
        if "[[" in p["texto"]:
            self.sonido(t + (float(tres) if tres is not None else min(1.0, d * 0.35)), "trazo", 0.8)

    def dato(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        valor = str(p["valor"])
        medio = len(valor) > 6
        alto = 220 if medio else 300
        cols, k = "", 0
        for ch in valor:
            if ch.isdigit():
                dig = int(ch)
                vueltas = min(k, 2)
                serie = list(range(10)) * vueltas + list(range(dig + 1))
                cols += (f'<span class="rd" style="height:{alto}px"><span class="tira">'
                         + "".join(f'<span style="height:{alto}px;line-height:{alto}px">{x}</span>' for x in serie)
                         + "</span></span>")
                k += 1
            else:
                cols += f'<span class="sep" style="height:{alto}px;line-height:{alto}px">{e(ch)}</span>'
        pre = f'<div class="pre">{e(p["pre"])}</div>' if p.get("pre") else ""
        uni = f'<div class="u">{e(p["unidad"])}</div>' if p.get("unidad") else ""
        eti = f'<div class="eti">{e(p["etiqueta"])}</div>' if p.get("etiqueta") else ""
        comp = ""
        if p.get("comparar"):
            maximo = max(float(c["v"]) for c in p["comparar"]) or 1.0
            comp = '<div class="comparar">' + "".join(
                f'<div class="f{" on" if c.get("on") else ""}" data-r="{float(c["v"]) / maximo:.4f}">'
                f'<span>{e(c["n"])}</span><span class="pista"><i></i></span><span class="v">{e(c.get("txt", c["v"]))}</span></div>'
                for c in p["comparar"]) + "</div>"
        barra = "" if comp else '<div class="barra"><i></i></div>'
        interior = (f'{self._fondo(p)}<div class="bloque" style="position:relative;display:flex;flex-direction:column;'
                    f'align-items:center;gap:22px">{pre}<div class="fila"><div class="n{" medio" if medio else ""}" '
                    f'style="height:{alto}px">{cols}</div>{uni}</div>{eti}{barra}{comp}</div>')
        self._grafico(p, "dato", interior)
        self.llama(f'Doc.dato("#{pid}-g", {n3(t)}, {n3(d)}, {alto});')
        self.sonido(t + 0.2, "ruedas", 0.8)
        self.sonido(t + 1.0, "golpe-grave", 0.5)

    def _base_mapa(self, v: mp.Vista) -> str:
        if v.clave not in self.defs:
            gid = f"mb{len(self.defs)}"
            self.defs[v.clave] = gid
            caminos = "".join(f'<path class="pais" d="{d}"/>' for _, _, d in v.base())
            self.defs_html.append(f'<g id="{gid}"><path class="reticula" d="{v.reticula()}"/>{caminos}</g>')
        return self.defs[v.clave]

    def mapa(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        est = self.estilo
        lat, lon = p["centro"]
        v = mp.Vista(float(lat), float(lon), float(p.get("ancho_km", 3000)))
        gid = self._base_mapa(v)
        cfg: dict = {"v0": [0, 0, 1], "pins": [], "rutas": [], "paises": []}
        encima, marcas, svg_rutas = "", "", ""
        for nombre in p.get("tenues") or []:
            pais = mp.buscar_pais(nombre, v.detalle)
            if pais:
                encima += f'<path class="pais tenue" d="{v.trazado(pais["anillos"])}"/>'
        for i, nombre in enumerate(p.get("resaltar") or []):
            pais = mp.buscar_pais(nombre, v.detalle)
            if not pais:
                log(f"[mapa] no encuentro el país «{nombre}»")
                continue
            cid = f"{pid}-p{i}"
            encima += f'<path class="pais" id="{cid}" d="{v.trazado(pais["anillos"])}"/>'
            cfg["paises"].append({"id": cid, "t": round(0.1 + i * 0.18, 3), "de": est["tierra"], "a": est["acento"]})
        pines = p.get("pines") or []
        rutas = p.get("rutas") or []
        sitios = {}
        for pin in pines:
            xy = v.punto(float(pin["lat"]), float(pin["lon"]))
            if xy:
                sitios[mp.normal(pin["n"])] = xy
        # tiempos: los orígenes de ruta entran pronto, la ruta ocupa casi media duración
        # y el destino aparece cuando la ruta llega; el resto de pines, escalonados
        dr = max(0.6, min(1.8, d * 0.45))
        t_pin: dict[str, float] = {}
        lado: dict[str, str] = {}
        t_ruta: list[float] = []
        for k, r in enumerate(rutas):
            a, b = mp.normal(r["de"]), mp.normal(r["a"])
            if a not in sitios or b not in sitios:
                log(f"[mapa] la ruta {r['de']} > {r['a']} no tiene sus dos pines")
                t_ruta.append(-1)
                continue
            t_pin.setdefault(a, 0.15 + k * (dr + 0.2))
            tr = float(r.get("t", t_pin[a] + 0.2))
            t_ruta.append(tr)
            t_pin.setdefault(b, tr + dr - 0.12)
            a_la_derecha = sitios[b][0] >= sitios[a][0]
            lado.setdefault(a, "izq" if a_la_derecha else "der")
            lado.setdefault(b, "der" if a_la_derecha else "izq")
        sueltos = [mp.normal(x["n"]) for x in pines if mp.normal(x["n"]) not in t_pin]
        paso = min(0.5, max(0.18, d * 0.4 / max(len(sueltos), 1)))
        for k, n in enumerate(sueltos):
            t_pin[n] = 0.2 + k * paso
        for i, pin in enumerate(pines):
            n = mp.normal(pin["n"])
            if n not in sitios:
                continue
            xy = sitios[n]
            cid = f"{pid}-n{i}"
            tp = float(pin.get("t", t_pin[n]))
            pos = pin.get("pos") or lado.get(n) or ("izq" if xy[0] > 1350 else "der")
            foto = f'<div class="foto"><img src="{self.rec.imagen(pin["foto"], 900)}" alt="" /></div>' if pin.get("foto") else ""
            nom = "" if pin.get("mudo") else f'<div class="nom">{e(pin["n"])}</div>'
            marcas += f'<div class="pin {pos}" id="{cid}"><div class="anillo"></div><div class="punto"></div>{nom}{foto}</div>'
            cfg["pins"].append({"id": cid, "x": round(xy[0], 1), "y": round(xy[1], 1), "t": round(tp, 3)})
            self.sonido(t + tp, "pop", 0.7)
        for i, et in enumerate(p.get("etiquetas") or []):
            xy = v.punto(float(et["lat"]), float(et["lon"]))
            if not xy:
                continue
            cid = f"{pid}-e{i}"
            marcas += f'<div class="pin" id="{cid}"><div class="etiqueta rot">{e(et["n"])}</div></div>'
            cfg["pins"].append({"id": cid, "x": round(xy[0], 1), "y": round(xy[1], 1), "t": round(0.1 + i * 0.15, 3)})
        for i, r in enumerate(rutas):
            if t_ruta[i] < 0:
                continue
            a, b = sitios[mp.normal(r["de"])], sitios[mp.normal(r["a"])]
            rid = f"{pid}-r{i}"
            dd, pts = mp.arco(a, b, float(r.get("curva", 0.18)))
            tr = t_ruta[i]
            svg_rutas += (f'<g id="{rid}"><path class="ruta sombra" d="{dd}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>'
                          f'<path class="ruta" d="{dd}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></g>')
            movil = r.get("movil", True)
            if movil:
                svg_rutas += (f'<g id="{rid}-m" opacity="0"><circle r="9" fill="{est["tinta"]}"/>'
                              f'<circle r="17" fill="none" stroke="{est["tinta"]}" stroke-opacity=".35" stroke-width="3"/></g>')
            cfg["rutas"].append({"id": rid, "t": round(tr, 3), "d": round(dr, 3), "pts": pts if movil else None})
            if r.get("km"):
                medio = pts[len(pts) // 2]
                texto = r["km"] if isinstance(r["km"], str) else None
                if not texto:
                    pa = next(x for x in pines if mp.normal(x["n"]) == mp.normal(r["de"]))
                    pb = next(x for x in pines if mp.normal(x["n"]) == mp.normal(r["a"]))
                    dist = mp.km(float(pa["lat"]), float(pa["lon"]), float(pb["lat"]), float(pb["lon"]))
                    texto = f"{round(dist / 10) * 10:,.0f} km".replace(",", ".")
                marcas += f'<div class="pin" id="{rid}-d"><div class="distancia">{e(texto)}</div></div>'
                cfg["pins"].append({"id": f"{rid}-d", "x": medio[0], "y": medio[1] - 36, "t": round(tr + dr * 0.55, 3)})
            self.sonido(t + tr, "trazo-largo", 0.7)
        z = p.get("zoom")
        if z:
            objetivo = z.get("a")
            xy = sitios.get(mp.normal(objetivo)) if isinstance(objetivo, str) else v.punto(float(objetivo[0]), float(objetivo[1]))
            s = float(z.get("escala", 2.2))
            if xy:
                tx = min(0.0, max(1920 - 1920 * s, 960 - s * xy[0]))
                ty = min(0.0, max(1080 - 1080 * s, 540 - s * xy[1]))
                cfg["v1"] = [round(tx, 1), round(ty, 1), s]
                cfg["tZoom"] = round(float(z.get("t", d * 0.3)), 3)
                cfg["dZoom"] = round(float(z.get("d", d - cfg["tZoom"])), 3)
                self.sonido(t + cfg["tZoom"], "whoosh-suave", 0.6)
        else:
            s = 1.0 + min(0.1, 0.02 * d)
            cfg["v1"] = [round(960 - 960 * s, 1), round(540 - 540 * s, 1), round(s, 4)]
        ley = ""
        if p.get("leyenda"):
            le = p["leyenda"]
            ley = (f'<div class="leyenda"><div class="raya"></div><div class="a">{e(le["a"])}</div>'
                   f'{"<div class=b>" + e(le["b"]) + "</div>" if le.get("b") else ""}</div>')
            self.sonido(t + 0.1, "tic", 0.5)
        interior = (f'<svg viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice"><g class="lienzo">'
                    f'<use href="#{gid}"/>{encima}{svg_rutas}</g></svg>'
                    f'<div class="luz"></div><div class="viñeta"></div><div class="marcas">{marcas}</div>{ley}')
        self._grafico(p, "mapa", interior)
        self.llama(f'Doc.mapa("#{pid}-g", {n3(t)}, {n3(d)}, {json.dumps(cfg, ensure_ascii=False, separators=(",", ":"))});')

    def tablero(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        nodos = p.get("nodos") or []
        n = min(max(len(nodos), 1), 8)
        filas = {1: [[960]], 2: [[700, 1220]], 3: [[520, 960, 1400]], 4: [[360, 760, 1160, 1560]],
                 5: [[400, 960, 1520], [680, 1240]], 6: [[400, 960, 1520], [400, 960, 1520]],
                 7: [[330, 750, 1170, 1590], [540, 960, 1380]], 8: [[330, 750, 1170, 1590], [330, 750, 1170, 1590]]}[n]
        tam = {1: 1.6, 2: 1.5, 3: 1.42, 4: 1.14}.get(n, 1.0)      # con pocas tarjetas, más grandes
        ys = [345] if len(filas) == 1 else [90, 590]
        pos: dict[str, tuple[float, float]] = {}
        cfg = {"nodos": [], "hilos": []}
        cuerpo, k = "", 0
        paso = min(0.6, max(0.22, d * 0.45 / n))
        tiempos: dict[str, float] = {}
        for fi, xs in enumerate(filas):
            for x in xs:
                if k >= len(nodos):
                    break
                nd = nodos[k]
                y = ys[fi] + self.rnd.randint(-18, 18) + (26 if (k % 2 and len(filas) == 1) else 0)
                rot = round(self.rnd.uniform(-3.0, 3.0), 2)
                nid = f"{pid}-n{k}"
                clave = mp.normal(nd.get("id") or nd["n"])
                pos[clave] = (x, y)
                tiempos[clave] = 0.06 + k * paso
                if nd.get("img"):
                    foco = nd.get("foco", "50% 30%")
                    zoom = float(nd.get("zoom", 1.0))
                    img = (f'<div class="img"><div style="width:100%;height:100%;transform:scale({zoom});transform-origin:{foco}">'
                           f'<img src="{self.rec.imagen(nd["img"], 1400)}" style="object-position:{foco}" alt="" /></div></div>')
                    rol = f'<div class="rol">{e(nd["rol"])}</div>' if nd.get("rol") else ""
                    cuerpo += (f'<div class="nodo" id="{nid}" style="left:{x}px;top:{y}px"><div class="chincheta"></div>{img}'
                               f'<div class="nom">{e(nd["n"])}</div>{rol}</div>')
                else:
                    cuerpo += (f'<div class="nodo nota" id="{nid}" style="left:{x}px;top:{y + 60}px"><div class="chincheta"></div>'
                               f'<div class="nom">{e(nd["n"])}</div></div>')
                    pos[clave] = (x, y + 60)
                cfg["nodos"].append({"id": nid, "t": round(tiempos[clave], 3), "rot": rot})
                self.sonido(t + tiempos[clave], "pop", 0.7)
                k += 1
        hilos, rotulos = "", ""
        for i, h in enumerate(p.get("enlaces") or []):
            a, b = pos.get(mp.normal(h["de"])), pos.get(mp.normal(h["a"]))
            if not a or not b:
                log(f"[tablero] el enlace {h['de']} > {h['a']} no encuentra sus dos nodos")
                continue
            hid = f"{pid}-h{i}"
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            comba = 46 + math.hypot(b[0] - a[0], b[1] - a[1]) * 0.07
            hilos += (f'<path class="hilo" id="{hid}" d="M{a[0]},{a[1]}Q{mx:.0f},{my + comba:.0f} {b[0]},{b[1]}" '
                      f'pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>')
            th = max(tiempos[mp.normal(h["de"])], tiempos[mp.normal(h["a"])]) + 0.26
            cfg["hilos"].append({"id": hid, "t": round(th, 3)})
            if h.get("n"):
                rotulos += f'<div class="rotulo-hilo" id="{hid}-r" style="left:{mx:.0f}px;top:{my - 34:.0f}px">{e(h["n"])}</div>'
            self.sonido(t + th, "trazo", 0.6)
        primero = next(iter(pos.values()), (960, 540))
        s0 = tam * 1.16

        def tope(valor: float, medio: float, s: float) -> float:
            return round(max(-(s - 1) * medio, min((s - 1) * medio, valor)), 1)
        cy = 540 - 525 if len(filas) == 1 else 0          # una sola fila: centrada en vertical
        cfg["cam0"] = [tope(-s0 * (primero[0] - 960), 960, s0), tope(-s0 * (primero[1] + 185 - 540), 540, s0), round(s0, 3)]
        cfg["cam1"] = [0, tope(cy * tam, 540, tam), tam]
        interior = f'<div class="mesa"><svg viewBox="0 0 1920 1080">{hilos}</svg>{cuerpo}{rotulos}</div>'
        self._grafico(p, "tablero", interior)
        self.llama(f'Doc.tablero("#{pid}-g", {n3(t)}, {n3(d)}, {json.dumps(cfg, separators=(",", ":"))});')

    def cronologia(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        hitos = p.get("hitos") or []
        actual = next((i for i, h in enumerate(hitos) if h.get("on")), len(hitos) - 1)
        paso = 620
        cuerpo, cfg_h = "", []
        for i, h in enumerate(hitos):
            hid = f"{pid}-h{i}"
            cuerpo += (f'<div class="hito{" on" if i == actual else ""}" id="{hid}" style="left:{400 + i * paso}px">'
                       f'<div class="año">{e(h["año"])}</div><div class="marca"></div><div class="txt">{e(h.get("txt", ""))}</div></div>')
            cfg_h.append({"id": hid, "t": round(0.15 + i * min(0.45, d * 0.5 / max(len(hitos), 1)), 3)})
            self.sonido(t + cfg_h[-1]["t"], "tic", 0.5)
        ancho = 800 + (len(hitos) - 1) * paso
        x1 = 960 - (400 + actual * paso)
        x0 = 960 - (400 + max(0, actual - 1) * paso) if actual > 0 else x1 + 160
        interior = (f'{self._fondo(p)}<div class="pista" style="width:{ancho}px">'
                    f'<div class="eje" style="width:{ancho}px"></div>{cuerpo}</div>')
        self._grafico(p, "cronologia", interior)
        cfg = {"x0": x0, "x1": x1, "hitos": cfg_h}
        self.llama(f'Doc.cronologia("#{pid}-g", {n3(t)}, {n3(d)}, {json.dumps(cfg, separators=(",", ":"))});')

    def partido(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        paneles = ""
        for pa in p.get("paneles") or []:
            sub = f'<small>{e(pa["sub"])}</small>' if pa.get("sub") else ""
            pie = f'<div class="pie">{e(pa["n"])}{sub}</div>' if pa.get("n") else ""
            foco = pa.get("foco", "50% 50%")
            paneles += (f'<div class="panel"><img src="{self.rec.imagen(pa["img"], 1920)}" style="object-position:{foco}" alt="" />'
                        f'{pie}</div>')
        self._grafico(p, "partido", paneles)
        self.llama(f'Doc.partido("#{pid}-g", {n3(t)}, {n3(d)});')
        self.sonido(t, "whoosh-suave", 0.6)

    def ficha(self, p: dict) -> None:
        pid, t, d = p["id"], p["t"], p["d"]
        foco = p.get("foco", "50% 25%")
        zoom = float(p.get("zoom", 1.0))
        filas = "".join(f'<div class="f"><span>{e(f["k"])}</span><span>{e(f["v"])}</span></div>' for f in p.get("filas") or [])
        interior = (f'{self._fondo(p)}<div class="retrato"><div class="caja-img">'
                    f'<div style="width:100%;height:100%;transform:scale({zoom});transform-origin:{foco}">'
                    f'<img src="{self.rec.imagen(p["img"], 1600)}" style="object-position:{foco}" alt="" /></div></div>'
                    f'<i class="esq a"></i><i class="esq b"></i><i class="esq c"></i><i class="esq d"></i></div>'
                    f'<div class="datos">{"<div class=eti>" + e(p["etiqueta"]) + "</div>" if p.get("etiqueta") else ""}'
                    f'<div class="caja"><h2>{e(p["nombre"])}</h2></div>'
                    f'{"<div class=rol>" + e(p["rol"]) + "</div>" if p.get("rol") else ""}'
                    f'{"<div class=filas>" + filas + "</div>" if filas else ""}</div>')
        self._grafico(p, "ficha", interior)
        self.llama(f'Doc.ficha("#{pid}-g", {n3(t)}, {n3(d)});')
        self.sonido(t + 0.08, "obturador", 0.7)
        self.sonido(t + 0.65, "tecleo", 0.6)

    def _imagenes_de(self, texto: str) -> dict:
        """Las imágenes del proyecto que nombra la hoja de estilo: url(@textura-marmol)."""
        recursos = {}
        for marca in dict.fromkeys(re.findall(r"(?<=[(\"'])@\w[\w.\-/]*(?=[)\"'])", texto)):
            cand = [self.proy / carpeta / f"{marca[1:]}{ext}" for carpeta in ("", "higgsfield/imagenes", "archivo", "imagenes")
                    for ext in ("", ".png", ".jpg", ".jpeg", ".webp")]
            recursos[marca] = next((str(c.resolve()) for c in cand if c.is_file()), "")
        return recursos

    def _videos_de_pieza(self, p: dict, html: str) -> str:
        """Los `<video src="@k02.1">` de una pieza propia, como clips del capítulo: cada uno llena su caja y corre
        mientras dura el plano (o desde la frase de `data-arranca`), a su ritmo si da de sí y más despacio si no."""
        videos = p.get("videos") or []
        if not videos:
            return html

        def cambia(m: re.Match) -> str:
            n = int(m.group(2))
            if n >= len(videos):
                return m.group(0)
            v = videos[n]
            atr = (m.group(1) + " " + m.group(3)).replace("/", " ").strip()
            cuando = p.get("cuando") or {}
            desfase = max(0.0, float(cuando.get(v.get("arranca") or "", 0.0)) - 0.1) if v.get("arranca") else 0.0
            acaba = float(cuando[v["hasta"]]) + 0.15 if v.get("hasta") and v["hasta"] in cuando else p["d"]
            atr = re.sub(r'\s*\bdata-(?:arranca|hasta)="[^"]*"', "", atr)
            clase = re.search(r'\bclass="([^"]*)"', atr)
            atr = re.sub(r'\s*\bclass="[^"]*"', "", atr).strip()
            t0, d0 = p["t"] + desfase, max(0.3, min(p["d"], acaba) - desfase)
            largo = max(0.2, float(v["salida"]) - float(v["entrada"]))
            if d0 <= largo:
                entrada, ritmo = float(v["entrada"]) + (largo - d0) * 0.3, 1.0
            else:
                entrada, ritmo = float(v["entrada"]), max(0.5, largo / d0)
            ini, dur, origen = ventana(t0, d0, self.fps, entrada, ritmo)
            extra = f' data-playback-rate="{n3(ritmo)}"' if abs(ritmo - 1.0) > 0.005 else ""
            return (f'<video class="clip{" " + clase.group(1) if clase else ""}" id="{p["id"]}-v{n}" '
                    f'src="{self.rec.archivo(v["archivo"])}" data-start="{ini}" data-duration="{dur}" data-media-start="{origen}"'
                    f'{extra} data-track-index="0" muted playsinline{" " + atr if atr else ""}>')

        return re.sub(r'<video\b([^>]*?)\bdata-vivo="(\d+)"([^>]*)>', cambia, html)

    def libre(self, p: dict) -> None:
        """Un gráfico a pantalla completa escrito por el director para este vídeo (HTML propio)."""
        pid, t, d = p["id"], p["t"], p["d"]
        caja = f' caja" style="width:{int(p["w"])}px;height:{int(p["h"])}px' if p.get("w") and p.get("h") else ""
        self._grafico(p, "libre-g con-caja" if caja else "libre-g",
                      f'{self._fondo(p)}<div class="libre{caja}">'
                      f'{self._videos_de_pieza(p, self.rec.incrustar(p["html"], p.get("recursos")))}</div>')
        tiempos = {k: round(t + v, 3) for k, v in (p.get("cuando") or {}).items()}
        for v in sorted(tiempos.values()):
            self.sonido(v, "tic", 0.5)
        tiempos["__texto"] = round(t + float(p.get("texto_t") or 0.0), 3)
        if p.get("voz"):                      # textos con data-con="voz": el segundo de cada palabra
            tiempos["__voz"] = {k: [round(t + x, 3) for x in v] for k, v in p["voz"].items()}
        self.llama(f'Doc.libre("#{pid}-g", {n3(t)}, {n3(d)}, {json.dumps(tiempos, ensure_ascii=False, separators=(",", ":"))});')

    def catalogo(self, p: dict) -> None:
        """Un efecto o un bloque del catálogo de HyperFrames como plano (con el fondo que se le dé)."""
        pid, t, d = p["id"], p["t"], p["d"]
        ini, dur, _ = ventana(t, d, self.fps)
        montaje = hf.anfitrion(p["hf"], f"{pid}-h", ini, dur, d, 2, self.rec.proyecto, self.proy)
        self._grafico(p, "hf-g", self._fondo(p) + montaje)
        self.sonido(t + 0.05, "tic", 0.4)

    def cartela(self, p: dict) -> None:
        """Maqueta: lo que irá aquí cuando exista (un plano de vídeo o una foto que falta)."""
        interior = (f'<div class="k">Falta · {e(p.get("clase", "plano"))}</div>'
                    f'<div class="d">{e(p.get("texto", ""))}</div>')
        self._grafico(p, "cartela", interior, 0)

    # ───────────────────────── capítulo entero ─────────────────────────
    def construir(self) -> str:
        planos = self.cap["planos"]
        hacer = {"V": self.metraje, "F": self.metraje, "A": self.metraje, "T": self.titulo, "C": self.cita,
                 "D": self.dato, "M": self.mapa, "B": self.tablero, "L": self.cronologia, "S": self.partido,
                 "R": self.ficha, "X": self.cartela, "G": self.libre, "H": self.catalogo}
        # el mundo del capítulo: un tablero por el que la cámara viaja sin cortar; va debajo de todo
        mundo = Mundo(self.cap, self.estilo, self.rec, self.sonido) if any(p["tipo"] == "O" for p in planos) else None
        if mundo:
            mundo.fps = self.fps
        puntos: list[dict] = []
        for i, p in enumerate(planos):
            for s in p.get("sfx") or []:                    # sonidos puestos a mano en la línea (sfx: golpe-grave -0.2)
                self.sonido(p["t"] + float(s.get("t", 0.0)), s["nombre"], float(s.get("vol", 1.0)))
            if p["tipo"] == "O":
                mundo.parada(p, corte=i > 0 and planos[i - 1]["tipo"] != "O")
                continue
            if mundo and p.get("trans") == "entrar":
                # la cámara se mete en la foto del tablero y el plano arranca a pantalla completa
                ref = p.get("ref") or p.get("archivo")
                if mundo.entrar(ref, p["t"]):
                    p["trans"] = "fundido-corto"
                else:
                    p["trans"] = "corte"
            if p["tipo"] not in hacer:
                raise ValueError(f"Tipo de plano desconocido: {p['tipo']} ({p['id']})")
            hacer[p["tipo"]](p)
            if p["tipo"] != "X":          # para la revisión de textos cortados (las cartelas de «falta» no cuentan)
                puntos.append({"ln": p.get("_ln", 0), "id": p["id"], "sel": f'#{p["id"]}', "pieza": "",
                               "t": round(p["t"] + min(max(p["d"] * 0.8, 0.5), max(0.1, p["d"] - 0.25)), 3),
                               "t0": round(p["t"], 3), "t1": round(p["t"] + p["d"], 3)})
            tr = p.get("trans") or "corte"
            if tr == "fundido-corto":
                self.llama(f'tl.fromTo("#{p["id"]}", {{opacity: 0}}, {{opacity: 1, duration: 0.14, ease: "none"}}, {n3(p["t"])});')
            elif tr in ("zoom", "barrido", "barrido-izq", "fundido", "glitch"):
                self.llama(f'Doc.entrada("#{p["id"]}", {n3(p["t"])}, "{tr}");')
                if tr in ("zoom", "barrido", "barrido-izq") and i > 0:
                    ant = planos[i - 1]
                    self.llama(f'Doc.salida("#{ant["id"]}", {n3(ant["t"] + ant["d"])}, "{tr}");')
                    if mundo and ant["tipo"] != "O":
                        # entre dos planos a pantalla completa, mientras uno se va y el otro llega queda un hueco, y por
                        # él se vería el tablero del capítulo (una pieza que no viene a cuento): se oculta ese instante
                        self.llama(f'tl.fromTo("#{self.cap["id"]}w", {{autoAlpha: 1}}, {{autoAlpha: 0, duration: 0.01, ease: "none", '
                                   f'immediateRender: false}}, {n3(max(0.0, p["t"] - 0.3))});')
                        self.llama(f'tl.fromTo("#{self.cap["id"]}w", {{autoAlpha: 0}}, {{autoAlpha: 1, duration: 0.01, ease: "none", '
                                   f'immediateRender: false}}, {n3(p["t"] + 0.5)});')
                if not p.get("sfx"):                        # con sonidos puestos a mano en la línea, no se añade el de serie
                    self.sonido(p["t"] - 0.12, {"glitch": "glitch", "fundido": ""}.get(tr, "whoosh"), 0.8)
            elif tr == "flash":
                self.llama(f'Doc.flash({n3(p["t"])});')
                if not p.get("sfx"):
                    self.sonido(p["t"] - 0.02, "obturador", 0.8)
            elif tr == "negro":
                self.llama(f'Doc.negro({n3(p["t"])});')
        total = float(self.cap["duracion"])
        # el final del capítulo va, como el borde de cada plano (`ventana`), medio fotograma antes de su corte. Escrita
        # con tres decimales, una duración de 76,5417 s es «76.542»: pasa del fotograma 1837 por una milésima, el render
        # saca un fotograma más y ese ya no es de ningún plano (se ve lo que haya debajo: el tablero, el fondo)
        fin = n3((max(1, round(total * self.fps)) - 0.5) / self.fps)
        self.llama(f'Doc.grano({n3(total)}, {self.fps});')
        if self.cap.get("abre_negro"):
            self.llama('Doc.negro(0, 0, 0.5);')
        if self.cap.get("cierra_negro"):
            self.llama(f'tl.fromTo("#cortina-negra", {{opacity: 0}}, {{opacity: 1, duration: 0.6, ease: "power1.in", immediateRender: false}}, {n3(total - 0.6)});')
        est = self.estilo
        variables = "".join(f"--{k.replace('_', '-')}:{v};" for k, v in (
            ("fondo", est["fondo"]), ("tinta", est["tinta"]), ("acento", est["acento"]), ("tenue", est["tenue"]),
            ("tierra", est["tierra"]), ("tierra-2", est["tierra2"]), ("mar", est["mar"]), ("frontera", est["frontera"]),
            ("papel", est["papel"]), ("resalte", est["resalte"]), ("hilo", est["hilo"]),
            ("acento-pin", est.get("acento_pin") or est["tinta"]), ("etalonaje", est["etalonaje"]),
            ("tinte", est.get("tinte") or "transparent"), ("tinte-fuerza", est.get("tinte_fuerza", 0)),
            ("grano", est.get("grano", 0.16)), ("vineta", est.get("vineta", 1)),
            ("tinta-papel", est["tinta_papel"]), ("marca", est["marca"]), ("cinta", est["cinta"]), ("cinta-tinta", est["cinta_tinta"]),
            ("foto-borde", est["foto_borde"]), ("foto-filtro", est["foto_filtro"]),
            ("f-titular", est["f_titular"]), ("f-etiqueta", est["f_etiqueta"]), ("f-doc", est["f_doc"]),
            ("f-maquina", est["f_maquina"]), ("f-mano", est["f_mano"]), ("f-cuerpo", est["f_cuerpo"]),
            ("f-fino", est["f_fino"]), ("f-base", est["f_base"])))
        audio = ""
        if self.cap.get("audio"):
            audio = (f'<audio id="voz" src="{self.rec.archivo(self.cap["audio"])}" data-start="0" '
                     f'data-duration="{fin}" data-track-index="5" data-volume="1"></audio>')
        css = (MOTOR / "doc.css").read_text(encoding="utf-8") + "\n" + (MOTOR / "vivo.css").read_text(encoding="utf-8")
        css += hf.CSS_PUENTE
        js = (MOTOR / "doc.js").read_text(encoding="utf-8") + "\n" + (MOTOR / "vivo.js").read_text(encoding="utf-8")
        if (MOTOR / "verificar.js").exists():                 # solo actúa en la revisión (?revisar): no toca el render
            js += "\n" + (MOTOR / "verificar.js").read_text(encoding="utf-8")
        dom_mundo = ""
        if mundo:
            dom_mundo, js_mundo = mundo.html(total)
            if dom_mundo:
                css += "\n" + (MOTOR / "mundo.css").read_text(encoding="utf-8")
                js += "\n" + (MOTOR / "mundo.js").read_text(encoding="utf-8")
                self.js.insert(0, js_mundo)
        # lo propio de este vídeo: sus fuentes y su hoja de estilo, encima de todo lo de serie
        familias = ""
        for extra in (self.proy / "fuentes" / "fuentes.css", self.proy / "estilo.css"):
            if extra.exists():
                texto_extra = extra.read_text(encoding="utf-8")
                if extra.name == "estilo.css":                       # url(@textura-marmol) → su archivo
                    texto_extra = self.rec.incrustar(texto_extra, self._imagenes_de(texto_extra))
                css += "\n/* " + extra.name + " */\n" + texto_extra
                for bloque in re.findall(r"@font-face\s*{([^}]*)}", texto_extra):       # cada cara, con su peso
                    fam = re.search(r'font-family:\s*"([^"]+)"', bloque)
                    if not fam:
                        continue
                    peso = (re.search(r"font-weight:\s*(\d+)", bloque) or [None, "400"])[1]
                    cursiva = "italic " if re.search(r"font-style:\s*italic", bloque) else ""
                    familias += f', \'{cursiva}{peso} 40px "{fam.group(1)}"\''
        # los efectos propios de este vídeo (Doc.efecto("nombre", fn)): se cargan después de los de serie, así que
        # pueden añadir los suyos o sustituir cualquiera, también «dice»
        propios = self.proy / "efectos.js"
        if propios.exists():
            js += "\n/* efectos.js del proyecto */\n" + propios.read_text(encoding="utf-8")
        cid = self.cap["id"]
        puntos = sorted(puntos + (getattr(mundo, "puntos", []) if mundo else []), key=lambda x: x["t"])
        puntos_json = json.dumps(puntos, ensure_ascii=False, separators=(",", ":"))
        defs = (f'<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{"".join(self.defs_html)}</defs></svg>'
                if self.defs_html else "")
        return f"""<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <title>{e(self.cap.get("titulo", cid))}</title>
    <script src="{GSAP}"></script>
    <style>
{css}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="{cid}" data-start="0" data-duration="{fin}" data-width="1920" data-height="1080" style="{variables}">
      {defs}
      {dom_mundo}
      {chr(10).join("      " + h for h in self.html).strip()}
      <div class="clip acabado" id="acabado" data-start="0" data-duration="{fin}" data-track-index="9">
        <div class="grano" id="grano"></div><div class="vineta"></div>
        <div class="cortina" id="cortina-negra"></div><div class="cortina blanca" id="cortina-blanca"></div>
      </div>
      {audio}
    </div>
    <script>
{js}
    </script>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      Doc.inicio(tl);
      const fuentes = ["Montserrat", "Source Serif 4", "JetBrains Mono", "Courier Prime", "Special Elite", "Playfair Display", "Cormorant Garamond", "Caveat"{familias}];
      const listas = document.fonts && document.fonts.load
        ? Promise.all(fuentes.map((f) => document.fonts.load(f.indexOf("px ") > 0 ? f : '40px "' + f + '"').catch(() => null))).then(() => document.fonts.ready)
        : Promise.resolve();
      listas.then(function () {{
        {chr(10).join("        " + j for j in self.js).strip()}
        if (/[?&]revisar/.test(location.search)) {{ Doc.revisar(tl, {puntos_json}); return; }}
        window.__timelines["{cid}"] = tl;
        if (window.__hfForceTimelineRebind) window.__hfForceTimelineRebind();
      }});
    </script>
  </body>
</html>
"""


def grano_png(destino: Path) -> None:
    if destino.exists():
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=512x512,format=gray", "-vf",
           "noise=alls=46:allf=u,gblur=sigma=0.55,eq=contrast=1.5", "-frames:v", "1", "-update", "1", str(destino), timeout=60)


def construir(ruta_montaje: Path, solo: list[str] | None = None) -> dict:
    m = leer_json(ruta_montaje)
    if not m:
        raise SystemExit(f"No puedo leer {ruta_montaje}")
    base = ruta_montaje.parent
    comun = base / "hf" / "_comun"
    grano_png(comun / "grano.png")
    estilo = dict(ESTILO)
    estilo.update({k: v for k, v in (m.get("estilo") or {}).items() if v not in (None, "")})
    for k in ("tinte_fuerza", "grano", "vineta"):
        estilo[k] = float(estilo[k])
    fps = int((m.get("video") or {}).get("fps", 24))
    eventos, hechos = {}, []
    for cap in m["capitulos"]:
        if solo and cap["id"] not in solo:
            continue
        proyecto = base / "hf" / cap["id"]
        for f in (MOTOR / "fuentes").glob("*.ttf"):
            enlazar(f, proyecto / "assets" / "fuentes" / f.name)
        enlazar(comun / "grano.png", proyecto / "assets" / "motor" / "grano.png")
        for f in (base.parent / "fuentes").glob("*.*") if (base.parent / "fuentes").is_dir() else []:
            if f.suffix.lower() in (".ttf", ".otf", ".woff2", ".woff"):
                destino = proyecto / "assets" / "fuentes" / f.name
                if destino.exists() and (destino.stat().st_size != f.stat().st_size or destino.stat().st_mtime < f.stat().st_mtime):
                    destino.unlink()                                  # la fuente del proyecto ha cambiado
                enlazar(f, destino)
        c = Capitulo(cap, estilo, Recursos(comun, proyecto), fps, base.parent)
        (proyecto / "index.html").write_text(c.construir(), encoding="utf-8")
        escribir_json(proyecto / "hyperframes.json", {
            "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
            "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
            "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
            "media": {"autoProxy": True}})
        escribir_json(proyecto / "package.json", {
            "name": f"documental-{cap['id']}", "private": True, "type": "module",
            "scripts": {"dev": f"npx --yes hyperframes@{VERSION_HF} preview", "check": f"npx --yes hyperframes@{VERSION_HF} check",
                        "render": f"npx --yes hyperframes@{VERSION_HF} render"}})
        eventos[cap["id"]] = sorted(c.sonidos, key=lambda x: x["t"])
        hechos.append({"id": cap["id"], "carpeta": str(proyecto), "planos": len(cap["planos"]), "duracion": cap["duracion"]})
    previos = leer_json(base / "eventos.json", {}) or {}
    previos.update(eventos)
    escribir_json(base / "eventos.json", previos)
    return {"capitulos": hechos}


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Genera el proyecto HyperFrames del documental.")
    ap.add_argument("--montaje", required=True)
    ap.add_argument("--solo", default="", help="ids de capítulo separados por comas (por defecto, todos)")
    a = ap.parse_args()
    res = construir(Path(a.montaje).resolve(), [x for x in a.solo.split(",") if x] or None)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
