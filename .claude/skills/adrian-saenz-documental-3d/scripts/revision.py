"""Revisión del montaje: lo que se puede comprobar solo, antes de enseñar nada.

  python revision.py --proyecto <carpeta> [--calidad borrador|final] [--a-fondo] [--rapida]
  python revision.py lint --proyecto <carpeta>          solo lo que ha escrito el director (piezas, estilo.css, efectos.js)
  python revision.py quietud --proyecto <carpeta> [--video X.mp4]

Es la red que lanza `render.py` en cada pasada; aquí se puede repetir suelta. No son reglas de diseño: no dicen
cómo tiene que ser una composición, solo que algo está roto o no va a salir como se ve. Dos clases de resultado:

- **avisos**: algo roto. Se arregla y se vuelve a montar hasta que salga `"limpia": true`.
- **observaciones**: datos para decidir (poco contraste, letra muy pequeña, tramos quietos). No bloquean.

Qué se comprueba:

1. **Lo que escribe el director** (`lint`, antes de nada): en `piezas/*.html`, `estilo.css` y `efectos.js`, lo que
   rompe el render o hace que no salga igual dos veces (azar sin semilla, relojes, red, transiciones de CSS, rutas
   que no existen, animaciones fuera de la línea de tiempo), clases que chocan entre piezas y marcadores sin resolver.
2. **Textos y cifras cortados** (en el navegador sin ventana, modo `?revisar`): lo que queda recortado dentro de
   su pieza, se sale de ella o de la pantalla, o la cámara deja fuera de cuadro.
3. **Verificación** (`motor/verificar.js`, en esa misma visita): guiones de pieza que fallan, lo que depende del
   orden en que se visitan los fotogramas (doble visita), lo que depende del reloj y la letra demasiado pequeña.
4. **La comprobación de HyperFrames** (`hyperframes check`): errores de ejecución y recursos que faltan, textos que
   se pisan o quedan tapados, cajas desbordadas y contraste, en el instante en que cada plano está entero. Cada
   hallazgo se traduce a su línea de plan.txt.
5. **Fotogramas sueltos** (sobre el render): imágenes de uno o dos fotogramas y arranques en falso.
6. **Quietud** (sobre el vídeo final): cuánto tiempo pasa sin que cambie nada en pantalla.
7. **Sonido** (lo llama `render.py`): efectos tan altos como la voz y la mezcla transcrita.

Lo que un diseño saca de cuadro a propósito se marca en su HTML con `data-sangra` y deja de avisar.
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (SKILL_DIR, asegurar_utf8, duracion, ejecutable, entorno_con_herramientas, escribir_json,  # noqa: E402
                   guardar_instalacion, leer_instalacion, leer_json, log)

VERSION_HF = "0.9.56"
VERSION = 5             # forma del resultado de un capítulo: si cambia, render.py vuelve a revisar los que tenía apuntados
SALTO = 0.022           # diferencia media entre dos fotogramas seguidos (0-1) a partir de la cual la imagen ha cambiado
SUAVES = {"flash", "glitch", "zoom", "barrido", "barrido-izq", "fundido", "fundido-corto", "negro", "entrar"}
MOTOR = SKILL_DIR / "motor"
VERIFICAR = MOTOR / "verificar.js"
LADOS = (("arriba", "arriba"), ("abajo", "abajo"), ("izquierda", "la izquierda"), ("derecha", "la derecha"))


def _npx() -> tuple[str, dict]:
    env = entorno_con_herramientas()
    env.update({"HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_SKIP_SKILLS": "1", "DO_NOT_TRACK": "1"})
    return shutil.which("npx", path=env.get("PATH")) or "npx", env


def _mmss(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


# ───────────────────────── 1. textos y cifras cortados, y la verificación ─────────────────────────

def navegador() -> str | None:
    """El Chrome sin ventana que usa HyperFrames para renderizar (se apunta la ruta para no preguntarla cada vez)."""
    inst = leer_instalacion() or {}
    ruta = inst.get("navegador")
    if ruta and Path(ruta).exists():
        return ruta
    npx, env = _npx()
    for orden in ("path", "ensure"):
        try:
            r = subprocess.run([npx, "--yes", f"hyperframes@{VERSION_HF}", "browser", orden], env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=600)
        except Exception:  # noqa: BLE001
            continue
        for linea in reversed((r.stdout or "").splitlines()):
            cand = linea.strip().strip('"')
            if cand and Path(cand).exists() and Path(cand).is_file():
                inst["navegador"] = cand
                try:
                    guardar_instalacion(inst)
                except Exception:  # noqa: BLE001
                    pass
                return cand
    return None


def _con_verificacion(indice: Path) -> Path:
    """El archivo que se abre para revisar. `construir.py` mete `motor/verificar.js` en cada capítulo; uno construido
    antes de que existiera se abre en una copia que lo lleva (junto al original, para que encuentre sus archivos)."""
    if not VERIFICAR.exists():
        return indice
    texto = indice.read_text(encoding="utf-8")
    nuevo = _con_guion_actual(texto, False)
    if nuevo is None or nuevo == texto:
        return indice
    copia = indice.with_name("index.revisar.html")
    copia.write_text(nuevo, encoding="utf-8")
    return copia


# las guardas de entrada de las versiones anteriores de verificar.js: un capítulo construido con una de ellas la lleva
# dentro; se apaga para que solo actúe la de ahora
_GUARDAS_VIEJAS = (
    ('if (!/[?&]revisar/.test(location.search) || !window.Doc || typeof window.Doc.revisar !== "function") return;', "return;"),
    ("var REVISAR = /[?&]revisar/.test(location.search), AUDITAR = window.__docAuditar === true;", "var REVISAR = false, AUDITAR = false;"),
)
_SENAL = "AUDITAR = window.__docAuditar === true"


def _con_guion_actual(texto: str, auditar: bool) -> str | None:
    """El index.html de un capítulo con el `motor/verificar.js` de ahora dentro: tal cual si ya lo lleva; si lleva uno
    anterior (o ninguno), con ese apagado y el de ahora añadido. Con `auditar`, además despierta la auditoría de los
    montajes del catálogo (la que corre dentro de `hyperframes check`). None si no sabe dónde ponerlo."""
    guion = VERIFICAR.read_text(encoding="utf-8")
    if guion not in texto:
        for vieja, apagada in _GUARDAS_VIEJAS:
            texto = texto.replace(vieja, apagada)
        corte = texto.rfind("<script>", 0, texto.find("Doc.inicio(tl)"))
        if corte < 0:
            return None
        texto = texto[:corte] + "<script>\n" + guion + "\n    </script>\n    " + texto[corte:]
    if auditar:
        if _SENAL not in texto:
            return None
        texto = texto.replace(_SENAL, "AUDITAR = true", 1)
    return texto


def _json_de(pagina: str, ident: str):
    for trozo in reversed(re.findall(rf'<script type="application/json" id="{ident}">(.*?)</script>', pagina, re.S)):
        try:
            return json.loads(trozo)
        except ValueError:
            continue
    return None


def textos_cortados(carpeta: Path) -> dict:
    """Mide un capítulo ya construido (montaje/hf/cNN) en el navegador sin ventana.

    Devuelve {"hallazgos": […textos cortados…], "verificacion": {…} | None} o {"error": …, "verificacion": …}.
    """
    indice = carpeta / "index.html"
    if not indice.exists():
        return {"error": f"no existe {indice}"}
    chrome = navegador()
    if not chrome:
        return {"error": "no encuentro el navegador de HyperFrames (lanza preparar otra vez)"}
    perfil = carpeta / ".revision"
    abrir = _con_verificacion(indice)
    cmd = [chrome, "--headless", "--disable-gpu", "--hide-scrollbars", "--mute-audio", "--no-first-run",
           "--window-size=1920,1080", "--allow-file-access-from-files", "--autoplay-policy=no-user-gesture-required",
           f"--user-data-dir={perfil}", "--virtual-time-budget=45000", "--dump-dom",
           abrir.resolve().as_uri() + "?revisar=1"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except Exception as e:  # noqa: BLE001
        return {"error": f"el navegador no respondió: {e}"}
    finally:
        shutil.rmtree(perfil, ignore_errors=True)
        if abrir != indice:
            abrir.unlink(missing_ok=True)
    pagina = r.stdout or ""
    verif = _json_de(pagina, "verificacion")
    hallazgos = _json_de(pagina, "revision")
    if hallazgos is None:
        motivo = "la composición no llegó a medirse (¿sin conexión para cargar la animación, o un error en una pieza propia?)"
        if verif and verif.get("roto"):
            motivo = f"la composición no llega a montarse: {verif['roto']}"
            verif["sin_montar"] = True
        return {"error": motivo, "verificacion": verif}
    return {"hallazgos": hallazgos, "verificacion": verif}


def frases_textos(cid: str, hallazgos: list[dict]) -> list[str]:
    salida = []
    for h in hallazgos:
        lados = [f"{h[k]} px por {nombre}" for k, nombre in LADOS if h.get(k, 0) > 0]
        salida.append(f"línea {h['ln']} ({cid}, {h['t']:.1f} s): «{h['texto']}» {h['clase']}" + (f" ({', '.join(lados)})" if lados else ""))
    return salida


def _puntos(carpeta: Path) -> list[dict]:
    """Los planos que se miden en un capítulo, tal como los apunta construir.py en su index.html: línea de plan.txt,
    id del plano, el elemento que lo contiene (`sel`) y el instante en que ya está entero."""
    try:
        texto = (carpeta / "index.html").read_text(encoding="utf-8")
    except OSError:
        return []
    m = re.search(r"Doc\.revisar\(tl, (\[.*?\])\);\s*return;", texto, re.S)
    if not m:
        return []
    try:
        return json.loads(m.group(1))
    except ValueError:
        return []


def _linea_de(sel: str, t: float | None, puntos: list[dict], cap: dict) -> int:
    """La línea de plan.txt de un elemento (por el plano que lo contiene) o, si no se sabe, del plano que suena en t."""
    for p in puntos:
        if sel and (sel == p["sel"] or sel.startswith(p["sel"] + "-")):
            return int(p.get("ln", 0))
    m = re.match(r"#(c\d+p\d+)", sel or "")
    for p in cap.get("planos") or []:
        if m and p.get("id") == m.group(1):
            return int(p.get("_ln", 0))
    if t is not None:
        for p in cap.get("planos") or []:
            if p["t"] - 0.02 <= t < p["t"] + p["d"]:
                return int(p.get("_ln", 0))
    return 0


def frases_verificacion(cid: str, verif: dict | None, puntos: list[dict], cap: dict) -> tuple[list[str], list[str], list[str]]:
    """Lo que encontró motor/verificar.js, en frases: (lo que impide renderizar, avisos, observaciones)."""
    if not verif:
        return [], [], []
    fatales, avisos, obs = [], [], []
    for g in verif.get("guiones") or []:
        ln = _linea_de(g.get("sel", ""), None, puntos, cap)
        que = {"libre": "el guion de la pieza", "dice": "el efecto del texto que acompaña a la voz", "animar": "un efecto de la pieza"}.get(g.get("donde"), "un guion")
        fatales.append(f"línea {ln} ({cid}): {que} falla ({g.get('error', '?')}): sin arreglarlo, el capítulo sale congelado")
    if verif.get("roto") and not fatales:
        if verif.get("sin_montar"):
            fatales.append(f"{cid}: la composición no llega a montarse ({verif['roto']}): el capítulo saldría congelado")
        else:
            avisos.append(f"{cid}: un guion de la página da un error ({verif['roto']}): lo que animase no saldrá")
    # lo que está dentro de un plano o de una pieza es de este vídeo y se arregla en él (aviso); lo que es del decorado
    # común (la cámara del tablero, el grano, las cortinas) es del motor de la skill: se dice, pero no bloquea
    for h in verif.get("determinismo") or []:
        ln = _linea_de(h.get("sel", ""), h.get("t"), puntos, cap)
        frase = (f"línea {ln} ({cid}, {h.get('t', 0):.1f} s): {h.get('que', 'el estado')} de {h.get('el', '?')} depende del orden en que se "
                 f"visitan los fotogramas (llegando desde el principio vale «{h.get('a', '')}»; volviendo desde el final, «{h.get('b', '')}»): "
                 f"en el render puede salir distinto")
        if h.get("sel"):
            avisos.append(frase)
        else:
            obs.append(frase + ". Es del motor de la skill, no de este vídeo")
    for h in verif.get("reloj") or []:
        ln = _linea_de(h.get("sel", ""), h.get("t"), puntos, cap)
        frase = (f"línea {ln} ({cid}, {h.get('t', 0):.1f} s): {h.get('que', 'el estado')} de {h.get('el', '?')} cambia con el vídeo parado: "
                 f"depende del reloj (una transición de CSS, un setInterval, un requestAnimationFrame) y el render lo pillará a medias")
        if h.get("sel"):
            avisos.append(frase)
        else:
            obs.append(frase + ". Es del motor de la skill, no de este vídeo")
    for h in verif.get("trazos") or []:
        avisos.append(f"línea {h.get('ln', 0)} ({cid}, {h.get('t', 0):.1f} s): un trazo cruza «{h.get('texto', '')}» "
                      f"(el {round(100 * float(h.get('parte') or 0))} % de su ancho): se lee tachado")
    for h in verif.get("pisados") or []:
        como = (f"«{h.get('a', '')}» se mete en la cartela de «{h.get('b', '')}»" if h.get("que") == "cartela"
                else f"«{h.get('a', '')}» y «{h.get('b', '')}» se pisan")
        avisos.append(f"línea {h.get('ln', 0)} ({cid}, {h.get('t', 0):.1f} s): {como} ({h.get('alto', 0)} px de alto a lo largo de "
                      f"{h.get('ancho', 0)} px): son dos capas del mismo plano y se ven encimadas")
    for h in verif.get("asoma") or []:
        efecto = f", efecto «{h['efecto']}»" if h.get("efecto") else ""
        avisos.append(f"línea {h.get('ln', 0)} ({cid}, {h.get('t', 0):.1f} s): de «{h.get('texto', '')}» se ve un trozo de "
                      f"{h.get('ancho', 0)}×{h.get('alto', 0)} px antes de que entre (entra a los {h.get('entra', 0):.1f} s{efecto}): el estado "
                      f"de salida de su efecto no lo esconde entero. Si es un recorte (clip-path), tiene que cerrar: el lado que "
                      f"esconde más su contrario suman 100 % o más (inset(120% -6% -14% -6%), no inset(100% -6% -14% -6%), que deja "
                      f"libre la franja de debajo, donde cae el rabo de una «j»). Si asoma a propósito, márcalo con data-asoma")
    for h in verif.get("letra") or []:
        obs.append(f"línea {h.get('ln', 0)} ({cid}, {h.get('t', 0):.1f} s): «{h.get('texto', '')}» se ve a {h.get('px', 0):.0f} px de letra: "
                   f"en un móvil no se lee (por debajo de unos 28 px)")
    if verif.get("error"):
        obs.append(f"{cid}: la verificación no pudo terminar ({verif['error']})")
    return fatales, avisos, obs


# ───────────────────────── 2. fotogramas sueltos ─────────────────────────

def diferencias(video: Path, desde: float | None = None, dura: float | None = None) -> list[float]:
    """Cuánto cambia cada fotograma respecto al anterior (0-1): la media de la diferencia de imagen, en pequeño.
    Con `desde` y `dura` (segundos), solo de ese tramo.

    D[i] es el salto del fotograma i-1 al i (D[0] = 0). No vale el medidor de cortes de FFmpeg (`scene`):
    está hecho para ignorar los destellos y no ve el segundo salto de una imagen que dura un fotograma.
    """
    ff = ejecutable("ffmpeg") or "ffmpeg"
    tramo = ([] if desde is None else ["-ss", f"{max(0.0, desde):.4f}"]) + ([] if dura is None else ["-t", f"{dura:.4f}"])
    r = subprocess.run([ff, "-hide_banner", "-nostats", *tramo, "-i", str(video), "-an", "-vf",
                        "scale=160:-2,format=gray,tblend=all_mode=difference,signalstats,"
                        "metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600,
                       env=entorno_con_herramientas())
    return [0.0] + [float(x) / 255 for x in re.findall(r"YAVG=([0-9.]+)", r.stdout or "")]


def fotogramas_sueltos(video: Path, fps: int, cap: dict, carpeta_avisos: Path | None = None) -> list[dict]:
    """Imágenes de uno o dos fotogramas y arranques en falso en el vídeo de un capítulo.

    Una imagen suelta se reconoce por dos saltos casi seguidos con calma antes y después (un movimiento rápido
    de cámara o un texto que cae de golpe también saltan, pero durante varios fotogramas seguidos).
    """
    d = diferencias(video)
    n = len(d)
    if n < 12:
        return []
    planos = cap.get("planos") or []
    # los planos que entran con transición (destello, glitch, barrido…) saltan varias veces a propósito
    suaves = [round(p["t"] * fps) for p in planos if (p.get("trans") or "corte") in SUAVES]

    def a_proposito(i: int) -> bool:
        return any(-3 <= i - f <= 14 for f in suaves)

    def linea_de(i: int) -> int:
        t = i / fps
        cerca = min(planos, key=lambda p: min(abs(p["t"] - t), abs(p["t"] + p["d"] - t)), default=None)
        return int(cerca.get("_ln", 0)) if cerca else 0

    def salto(i: int) -> bool:
        return 0 < i < n and d[i] >= SALTO

    def calma(i: int, ref: float) -> bool:
        return not (0 < i < n) or d[i] <= max(0.006, ref * 0.25)

    hallazgos, vistos = [], set()
    for k in range(1, n - 2):
        if not salto(k) or k in vistos or a_proposito(k):
            continue
        for dura in (1, 2):
            if not salto(k + dura):
                continue
            ref = min(d[k], d[k + dura])
            if ref < 0.3 * max(d[k], d[k + dura]):
                continue          # un salto grande y otro pequeño: un texto que cae de golpe sobre el plano nuevo, no una imagen suelta
            dentro = all(calma(j, ref) for j in range(k + 1, k + dura))
            if dentro and calma(k - 1, ref) and calma(k + dura + 1, ref):
                vistos.update(range(k, k + dura + 1))
                hallazgos.append({"clase": "fotograma suelto", "fotograma": k, "t": round(k / fps, 3), "dura": dura, "ln": linea_de(k)})
                break
    # arranque en falso: lo primero que se ve dura unos fotogramas y salta de golpe a otra cosa
    tope = max(3, round(fps * 0.5))
    primero = next((i for i in range(1, min(n, tope + 1)) if salto(i)), None)
    if (primero is not None and primero not in vistos and not a_proposito(0) and not a_proposito(primero)
            and all(calma(j, d[primero]) for j in range(1, primero)) and calma(primero + 1, d[primero]) and calma(primero + 2, d[primero])):
        hallazgos.append({"clase": "arranque en falso", "fotograma": primero, "t": round(primero / fps, 3), "dura": primero,
                          "ln": linea_de(primero)})
    # final en falso, el espejo del arranque: lo último que se ve es otra imagen que dura uno, dos o tres fotogramas.
    # Dentro del capítulo solo da un salto (el de salida está ya en el capítulo siguiente), así que el bucle de arriba
    # no lo ve: es lo que pasa cuando el último plano se acaba antes que el capítulo y asoma lo que hay debajo
    cola = next((i for i in range(n - 1, max(0, n - 4), -1) if salto(i)), None)
    if (cola is not None and cola not in vistos and not a_proposito(cola) and all(calma(j, d[cola]) for j in range(cola + 1, n))
            and calma(cola - 1, d[cola]) and calma(cola - 2, d[cola])):
        hallazgos.append({"clase": "final en falso", "fotograma": cola, "t": round(cola / fps, 3), "dura": n - cola, "ln": linea_de(cola)})
    # y la cuenta: el render tiene que tener los fotogramas que dura el capítulo, ni uno más ni uno menos
    esperados = round(float(cap.get("duracion") or 0) * fps)
    if esperados and n != esperados:
        hallazgos.append({"clase": "cuenta", "fotogramas": n, "esperados": esperados, "ln": int((planos[-1] if planos else {}).get("_ln", 0))})
    if carpeta_avisos and hallazgos:
        carpeta_avisos.mkdir(parents=True, exist_ok=True)
        ff = ejecutable("ffmpeg") or "ffmpeg"
        for h in hallazgos:
            if "fotograma" not in h:
                continue
            desde = max(0, h["fotograma"] - 2)
            destino = carpeta_avisos / f"{cap['id']}-{h['fotograma']:05d}.jpg"
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vf",
                            f"select='between(n,{desde},{desde + 5})',scale=384:-2,tile=6x1:padding=4:color=red", "-frames:v", "1",
                            "-update", "1", str(destino)], capture_output=True, timeout=300, env=entorno_con_herramientas())
            h["tira"] = str(destino)
    return hallazgos


def frases_sueltos(cid: str, hallazgos: list[dict]) -> list[str]:
    salida = []
    for h in hallazgos:
        if h["clase"] == "final en falso":
            salida.append(f"{cid}: lo último que se ve del capítulo es otra imagen, que dura {h['dura']} fotograma{'s' if h['dura'] > 1 else ''} "
                          f"(junto a la línea {h['ln']}): el último plano se acaba antes que el capítulo y asoma lo que hay debajo"
                          + (f". Míralo en {h['tira']}" if h.get("tira") else ""))
        elif h["clase"] == "cuenta":
            sobra = h["fotogramas"] - h["esperados"]
            salida.append(f"{cid}: el render tiene {h['fotogramas']} fotogramas y el capítulo dura {h['esperados']} "
                          f"({'sobran' if sobra > 0 else 'faltan'} {abs(sobra)}): "
                          + ("los que sobran no son de ningún plano" if sobra > 0 else "al último plano le falta el final")
                          + ", y la imagen se descuadra del sonido en los capítulos siguientes")
        elif h["clase"] == "arranque en falso":
            salida.append(f"{cid}: el capítulo cambia de imagen de golpe a los {h['dura']} fotogramas de empezar (junto a la línea {h['ln']}): "
                          f"lo primero que se ve no es lo que tiene que verse")
        else:
            salida.append(f"{cid}, {h['t']:.2f} s: hay una imagen que dura {h['dura']} fotograma{'s' if h['dura'] > 1 else ''} "
                          f"(junto a la línea {h['ln']}): algo se cuela entre dos planos" + (f". Míralo en {h['tira']}" if h.get("tira") else ""))
    return salida

# ───────────────────────── 2 bis. fotogramas sin dueño y uniones entre capítulos ─────────────────────────

_ETIQUETA_CLIP = re.compile(r'<(?:div|section|video|img)\b[^>]*\bclass="clip(?:\s[^"]*)?"[^>]*>')


def fotogramas_sin_dueno(carpeta: Path, cap: dict, fps: int) -> list[dict]:
    """Los fotogramas del capítulo que no son de ningún plano, contados en el HTML que se va a renderizar.

    El render saca un fotograma cada 1/fps hasta la duración escrita en la raíz. Cada uno tiene que caer dentro de
    un plano y, si el plano va a pantalla completa (todos menos las piezas del tablero, que está siempre debajo),
    dentro de la ventana de su clip. El que no, enseña durante un fotograma lo que haya debajo (el tablero, el
    fondo): entre dos planos, o al final del capítulo si la raíz dura más que su último plano.
    """
    try:
        texto = (carpeta / "index.html").read_text(encoding="utf-8")
    except OSError:
        return []
    raiz = re.search(r'<div\b[^>]*\bid="root"[^>]*>', texto)
    dur = re.search(r'\bdata-duration="([0-9.]+)"', raiz.group(0)) if raiz else None
    if not dur:
        return []
    cuadros = math.ceil(float(dur.group(1)) * fps - 1e-6)          # los que saca el render
    ventanas: dict[str, list[tuple[int, int]]] = {}
    for m in _ETIQUETA_CLIP.finditer(texto):
        atr = dict(re.findall(r'\b([\w-]+)="([^"]*)"', m.group(0)))
        if atr.get("data-track-index") not in ("0", "1") or "data-start" not in atr or "data-duration" not in atr:
            continue
        ini = float(atr["data-start"])
        fin = ini + float(atr["data-duration"])
        # un clip se ve en los fotogramas cuyo instante cae dentro de él
        ventanas.setdefault(atr.get("id", "").rsplit("-", 1)[0], []).append((math.ceil(ini * fps - 1e-6), math.ceil(fin * fps - 1e-6) - 1))
    hallazgos: list[dict] = []

    def tramos(lista: list[int]) -> list[tuple[int, int]]:
        salida: list[tuple[int, int]] = []
        for k in lista:
            if salida and k == salida[-1][1] + 1:
                salida[-1] = (salida[-1][0], k)
            else:
                salida.append((k, k))
        return salida

    hasta = 0
    planos = sorted(cap.get("planos") or [], key=lambda p: p["t"])
    for p in planos:
        a, b = round(p["t"] * fps), round((p["t"] + p["d"]) * fps) - 1
        if a > hasta:
            hallazgos.append({"clase": "hueco", "desde": hasta, "hasta": a - 1, "ln": int(p.get("_ln", 0))})
        hasta = max(hasta, b + 1)
        if p["tipo"] == "O" or b < a:
            continue
        cubiertos: set[int] = set()
        for x, y in ventanas.get(p.get("id", ""), []):
            cubiertos.update(range(max(a, x), min(b, y) + 1))
        for x, y in tramos([k for k in range(a, b + 1) if k not in cubiertos]):
            hallazgos.append({"clase": "sin clip", "desde": x, "hasta": y, "ln": int(p.get("_ln", 0))})
    ultimo = int(planos[-1].get("_ln", 0)) if planos else 0
    if cuadros > hasta:
        hallazgos.append({"clase": "de más", "desde": hasta, "hasta": cuadros - 1, "ln": ultimo})
    elif cuadros < hasta:
        hallazgos.append({"clase": "de menos", "desde": cuadros, "hasta": hasta - 1, "ln": ultimo})
    return hallazgos


def frases_sin_dueno(cid: str, hallazgos: list[dict], fps: int) -> list[str]:
    salida = []
    for h in hallazgos:
        n, t = h["hasta"] - h["desde"] + 1, h["desde"] / fps
        cuantos = f"{n} fotograma{'s' if n > 1 else ''}"
        if h["clase"] == "de más":
            salida.append(f"{cid}: el capítulo se va a renderizar con {cuantos} de más: al final ({t:.2f} s) ya no hay ningún plano y "
                          f"se verá lo que haya debajo (el tablero o el fondo) justo antes del capítulo siguiente. La duración de la raíz "
                          f"pasa de su último plano: es del montador de la skill (construir.py), no de este vídeo")
        elif h["clase"] == "de menos":
            salida.append(f"{cid}: el render se va a quedar {cuantos} corto: el último plano (línea {h['ln']}) pierde su final y la "
                          f"imagen se adelanta al sonido en lo que queda de vídeo")
        elif h["clase"] == "hueco":
            salida.append(f"{cid}, {t:.2f} s: {cuantos} sin ningún plano (antes de la línea {h['ln']}): entre dos planos se verá lo que "
                          f"haya debajo (el tablero o el fondo)")
        else:
            salida.append(f"línea {h['ln']} ({cid}, {t:.2f} s): el plano no cubre {cuantos} de los suyos: en ellos se verá lo que haya "
                          f"debajo (el tablero o el fondo)")
    return salida


def _cuadros(video: Path) -> int:
    """Cuántos fotogramas tiene un vídeo, según su cabecera (sin descodificarlo)."""
    fp = ejecutable("ffprobe") or "ffprobe"
    r = subprocess.run([fp, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, env=entorno_con_herramientas())
    try:
        return int((r.stdout or "").strip().split(",")[0])
    except ValueError:
        return 0


def uniones(video: Path, partes: list[tuple[dict, Path]], fps: int, carpeta_avisos: Path | None = None) -> list[dict]:
    """Imágenes de uno a tres fotogramas en la costura entre dos capítulos, miradas en el vídeo ya unido.

    Dentro de su capítulo, lo que se ve de más al final (o al principio) solo da un salto: el otro está en el capítulo
    de al lado. Aquí se mira donde se ve de verdad, con los dos capítulos a los lados: en una costura limpia hay un
    salto (el cambio de capítulo) o ninguno; dos saltos a uno, dos o tres fotogramas de distancia, con calma antes y
    después, son una imagen que no es de ninguno de los dos. `partes`: [(capítulo, su render)], en orden.
    """
    hallazgos: list[dict] = []
    ff = ejecutable("ffmpeg") or "ffmpeg"
    costura = 0
    for i, (cap, parte) in enumerate(partes[:-1]):
        n = _cuadros(Path(parte))
        if n <= 0:
            break                                   # sin saber dónde cae cada costura no se puede mirar
        costura += n
        sig = partes[i + 1][0]
        w0 = max(0, costura - 12)
        d = diferencias(video, (w0 - 0.5) / fps if w0 else None, 24.0 / fps)
        j = costura - w0
        if len(d) < j + 5:
            continue

        def calma(x: int, ref: float) -> bool:
            return not (0 < x < len(d)) or d[x] <= max(0.006, ref * 0.25)

        entra_suave = bool(sig.get("abre_negro")) or ((sig.get("planos") or [{}])[0].get("trans") or "corte") in SUAVES
        hallado = None
        for dura in (1, 2, 3):
            for k, lado in ((j - dura, "final"), (j, "principio")):
                if hallado or k < 1 or k + dura >= len(d) or (lado == "principio" and entra_suave):
                    continue
                if d[k] < SALTO or d[k + dura] < SALTO:
                    continue
                ref = min(d[k], d[k + dura])
                if ref < 0.3 * max(d[k], d[k + dura]):
                    continue
                if all(calma(x, ref) for x in range(k + 1, k + dura)) and calma(k - 1, ref) and calma(k + dura + 1, ref):
                    hallado = {"clase": "en la unión", "entre": [cap["id"], sig["id"]], "lado": lado, "fotograma": w0 + k,
                               "t": round((w0 + k) / fps, 3), "dura": dura}
        if not hallado:
            continue
        if carpeta_avisos:
            carpeta_avisos.mkdir(parents=True, exist_ok=True)
            destino = carpeta_avisos / f"union-{cap['id']}-{sig['id']}.jpg"
            desde = max(0, hallado["fotograma"] - 2)
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{max(0.0, (desde - 0.5) / fps):.4f}", "-i", str(video),
                            "-vf", "scale=384:-2,tile=6x1:padding=4:color=red", "-frames:v", "1", "-update", "1", str(destino)],
                           capture_output=True, timeout=300, env=entorno_con_herramientas())
            hallado["tira"] = str(destino)
        hallazgos.append(hallado)
    return hallazgos


def frases_uniones(hallazgos: list[dict]) -> list[str]:
    salida = []
    for h in hallazgos:
        a, b = h["entre"]
        donde = f"al final de {a}" if h["lado"] == "final" else f"al principio de {b}"
        salida.append(f"unión de {a} con {b} ({h['t']:.2f} s del vídeo): entre los dos capítulos se cuela una imagen de {h['dura']} "
                      f"fotograma{'s' if h['dura'] > 1 else ''}, {donde}: asoma lo que hay debajo del plano (el tablero, el fondo) o el "
                      f"capítulo arranca en falso" + (f". Míralo en {h['tira']}" if h.get("tira") else ""))
    return salida


# ───────────────────────── 3. la comprobación de HyperFrames ─────────────────────────
#
# `hyperframes check` abre el capítulo en su navegador y audita, en los instantes que se le piden, errores de
# ejecución, maquetación y contraste. Está pensada para composiciones hechas a mano, de una escena cada vez; aquí un
# capítulo es un tablero enorme con una cámara encima y planos a pantalla completa que lo tapan, así que la mitad de
# lo que ve es a propósito. Por eso no se toma su veredicto: se le pide un instante por plano (cuando ya está
# entero), se mira de quién es cada elemento y solo cuenta lo que pasa DENTRO del plano que se está viendo.

MUESTRAS = 40                     # como mucho, instantes por capítulo (cada uno cuesta un segundo largo)
CAPAS_DEL_MOTOR = {"luz-foco", "vineta", "grano", "cortina", "tinte", "sombra-inferior", "sombra-lateral", "velo", "destello",
                   "acabado", "fondo-img", "fondo-vid", "fondo-nitido", "archivo-fondo", "funde-claro", "funde-oscuro"}
CAPA_DEL_MOTOR = re.compile(r"^(?:velo|sombra|fondo|luz|tinte|vineta|grano|cortina|destello|funde|acabado|archivo-fondo)(?:-|$)")
RUEDAS = {"tira", "rd", "rueda"}                       # contadores: las cifras que no tocan están escondidas a propósito
SIN_MIRAR = {"sello", "apunte", "falso", "hud"}        # lo mismo que no mira Doc.revisar
LINT_DE_ARQUITECTURA = {"composition_file_too_large", "timeline_track_too_dense", "nested_structure_needs_subcomposition",
                        "composition_heavy_overlay_count_high", "duplicate_media_discovery_risk"}
VACIOS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class _Nodo:
    __slots__ = ("tag", "attrs", "padre", "hijos", "texto")

    def __init__(self, tag: str, attrs: dict, padre):
        self.tag, self.attrs, self.padre, self.hijos, self.texto = tag, attrs, padre, [], ""

    def clases(self) -> list[str]:
        return (self.attrs.get("class") or "").split()

    def cadena(self):
        n = self
        while n is not None and n.tag != "#doc":
            yield n
            n = n.padre

    def todo_el_texto(self) -> str:
        return re.sub(r"\s+", " ", self.texto + " ".join(h.todo_el_texto() for h in self.hijos)).strip()


class _Arbol(HTMLParser):
    """El index.html de un capítulo como árbol, lo justo para saber de qué plano es el elemento que nombra un selector."""

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.raiz = _Nodo("#doc", {}, None)
        self.pila = [self.raiz]
        self.ids: dict[str, _Nodo] = {}
        self.todos: list[_Nodo] = []
        try:
            self.feed(html)
        except Exception:  # noqa: BLE001
            pass

    def handle_starttag(self, tag, attrs):
        n = _Nodo(tag, {k: (v if v is not None else "") for k, v in attrs}, self.pila[-1])
        self.pila[-1].hijos.append(n)
        self.todos.append(n)
        if n.attrs.get("id"):
            self.ids.setdefault(n.attrs["id"], n)
        if tag not in VACIOS:
            self.pila.append(n)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VACIOS:
            self.pila.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.pila) - 1, 0, -1):
            if self.pila[i].tag == tag:
                del self.pila[i:]
                break

    def handle_data(self, data):
        if self.pila[-1].tag not in ("script", "style"):
            self.pila[-1].texto += data

    _PASO = re.compile(r'^([a-zA-Z][\w-]*)?((?:\.(?:[^.\s>:#\[\\]|\\.)+)*)(?:\[([\w:-]+)="((?:[^"\\]|\\.)*)"\])?(?::nth-of-type\((\d+)\))?$')

    def _casa(self, n: _Nodo, paso: str) -> bool:
        if paso.startswith("#"):
            return n.attrs.get("id") == re.sub(r"\\(.)", r"\1", paso[1:])
        m = self._PASO.match(paso)
        if not m:
            return False
        tag, clases, atr, valor, orden = m.groups()
        if tag and n.tag != tag.lower():
            return False
        if clases:
            mias = n.clases()
            if any(re.sub(r"\\(.)", r"\1", c) not in mias for c in clases.split(".")[1:]):
                return False
        if atr and n.attrs.get(atr) != re.sub(r"\\(.)", r"\1", valor or ""):
            return False
        if orden and n.padre is not None:
            hermanos = [h for h in n.padre.hijos if h.tag == n.tag]
            if hermanos.index(n) + 1 != int(orden):
                return False
        return True

    def resolver(self, selector: str, prefiere=None) -> _Nodo | None:
        """El elemento que nombra un selector de `check` (#id, tag.clase, [data-x="…"], «a > b:nth-of-type(n)»).
        Si el final no existe en el HTML (lo crea la animación: letras, palabras), vale el tramo que sí está.
        Con varios candidatos, gana el que cumple `prefiere` (ser del plano que se está mirando)."""
        pasos = [p.strip() for p in (selector or "").split(" > ") if p.strip()]
        if not pasos:
            return None
        if pasos[0].startswith("#"):
            n = self.ids.get(re.sub(r"\\(.)", r"\1", pasos[0][1:]))
            cabezas = [n] if n else []
        else:
            cabezas = [n for n in self.todos if self._casa(n, pasos[0])]
        mejores: list[tuple[int, _Nodo]] = []
        for cabeza in cabezas[:400]:
            n, hechos = cabeza, 1
            for paso in pasos[1:]:
                sig = next((h for h in n.hijos if self._casa(h, paso)), None)
                if sig is None:
                    break
                n, hechos = sig, hechos + 1
            mejores.append((hechos, n))
        if not mejores:
            return None
        tope = max(h for h, _ in mejores)
        finalistas = [n for h, n in mejores if h == tope]
        if prefiere:
            for n in finalistas:
                if prefiere(n):
                    return n
        return finalistas[0]


def _montajes(carpeta: Path, cap: dict, puntos: list[dict]) -> list[dict]:
    """Los montajes del catálogo de HyperFrames de un capítulo (<div class="hf" …>, plano `H` o capa `hf:`), con la
    línea de plan.txt de su plano y los dos instantes en que se miran: ya dibujados y un poco después."""
    try:
        texto = (carpeta / "index.html").read_text(encoding="utf-8")
    except OSError:
        return []
    salida = []
    for m in re.finditer(r'<div class="hf\b[^"]*"([^>]*)>', texto):
        atr = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(1)))
        uid = atr.get("id", "")
        try:
            ini, dur = float(atr.get("data-start", "")), float(atr.get("data-duration", ""))
        except ValueError:
            continue
        if not uid or dur <= 0:
            continue
        valores = {}
        crudo = re.search(r"data-variable-values='([^']*)'", m.group(1))
        if crudo:
            try:
                valores = json.loads(html_mod.unescape(crudo.group(1)))
            except ValueError:
                valores = {}
        caja = re.search(r'style="left:(-?[\d.]+)px;top:(-?[\d.]+)px;width:([\d.]+)px;height:([\d.]+)px', m.group(1))
        # ya dibujado: pasado el gesto (si el elemento dice cuándo dibuja) y antes de que empiece a irse
        hecho = max(dur * 0.62, float(valores.get("draw_at") or 0) + 1.15) if isinstance(valores.get("draw_at"), (int, float)) else dur * 0.62
        ta = min(max(0.1, dur - 0.35), hecho)
        tb = min(max(0.1, dur - 0.25), max(ta + 0.25, dur * 0.8))
        plano = uid.rsplit("-", 1)[0]
        salida.append({"id": uid, "plano": plano, "montaje": atr.get("data-composition-id", ""), "ln": _linea_de("#" + uid, ini + ta, puntos, cap),
                       "t": round(ini + ta, 3), "t2": round(ini + tb, 3), "caja": [float(x) for x in caja.groups()] if caja else None,
                       "textos": [str(v) for k, v in valores.items() if isinstance(v, str) and k in ("text", "title", "headline", "note", "name", "label", "quote")][:3]})
    return salida


def _enlaza_carpeta(origen: Path, destino: Path) -> None:
    """Una carpeta que es la misma que otra (enlace; si el sistema no deja, copia con enlaces duros o copia de verdad)."""
    try:
        if os.name == "nt":
            import _winapi  # noqa: PLC0415
            _winapi.CreateJunction(str(origen), str(destino))
        else:
            os.symlink(origen, destino, target_is_directory=True)
        return
    except Exception:  # noqa: BLE001
        pass

    def enlace(a, b):
        try:
            os.link(a, b)
        except OSError:
            shutil.copy2(a, b)
    shutil.copytree(origen, destino, copy_function=enlace)


def _quita_copia(tmp: Path) -> None:
    for sub in (tmp.iterdir() if tmp.is_dir() else []):
        try:
            if sub.is_symlink():
                sub.unlink()
            elif sub.is_dir() and getattr(os.path, "isjunction", lambda _p: False)(sub):
                os.rmdir(sub)                                   # quita el enlace, no lo enlazado
        except OSError:
            pass
    shutil.rmtree(tmp, ignore_errors=True)


def _copia_para_auditar(carpeta: Path) -> Path | None:
    """El mismo capítulo en una carpeta de paso, con la señal que despierta la auditoría de `motor/verificar.js`.

    Los montajes del catálogo solo existen por dentro cuando el runtime de HyperFrames los monta, y eso pasa en el
    navegador de `check`, no en el nuestro. La copia es el index.html con una línea más y enlaces a sus carpetas.
    """
    indice = carpeta / "index.html"
    texto = indice.read_text(encoding="utf-8")
    if 'class="hf' not in texto or not VERIFICAR.exists():
        return None
    texto = _con_guion_actual(texto, True)                 # la señal va dentro del propio guion: no depende del orden de carga
    if texto is None:
        return None
    tmp = carpeta.with_name(carpeta.name + ".auditar")
    _quita_copia(tmp)
    try:
        tmp.mkdir(parents=True)
        (tmp / "index.html").write_text(texto, encoding="utf-8")
        for sub in carpeta.iterdir():
            if sub.name in ("index.html", "index.revisar.html") or sub.name.startswith("."):
                continue
            if sub.is_dir():
                _enlaza_carpeta(sub, tmp / sub.name)
            else:
                shutil.copy2(sub, tmp / sub.name)
    except OSError:
        _quita_copia(tmp)
        return None
    return tmp


def fotos_piezas(proy: Path, solo: list[str] | None = None) -> dict:
    """El estado final de cada composición, a tamaño real: piezas propias, cartelas, mapas, gráficos, efectos del
    catálogo y textos especiales (cifras, nombres, lemas). Es lo que la revisión automática no ve: una imagen que tapa
    un texto, un texto sobre una foto que no se lee, dos rótulos pegados, una composición desequilibrada. Las junta en
    hojas de 12 con su capítulo, su línea del plan y su pieza: montaje/revision/piezas/hoja-NN.jpg."""
    m = leer_json(proy / "montaje" / "montaje.json")
    if not m:
        raise SystemExit("Falta montaje/montaje.json: lanza antes `plan.py montar` y `render.py` (o `render.py --sin-render`).")
    destino = proy / "montaje" / "revision" / "piezas"
    shutil.rmtree(destino, ignore_errors=True)
    destino.mkdir(parents=True, exist_ok=True)
    npx, env = _npx()
    fotos: list[tuple[Path, str]] = []
    faltan: list[str] = []
    for cap in m["capitulos"]:
        if solo and cap["id"] not in solo:
            continue
        puntos = []
        for p in cap["planos"]:
            capas = p.get("capas") or []
            especial = any(c.get("tipo") in ("hf", "cifra", "nombre") or c.get("como") == "lema" for c in capas)
            if p["tipo"] in ("G", "O", "H", "C", "M", "T") or especial or (p["tipo"] == "A" and capas):
                pieza = p.get("_plantilla") or p.get("pieza") or ""
                puntos.append((round(float(p["t"]) + max(0.4, float(p["d"]) - 0.3), 3),
                               f"{cap['id']} · línea {p.get('_ln', '?')} · {p['tipo']} {pieza}".strip()))
        if not puntos:
            continue
        carpeta = proy / "montaje" / "hf" / cap["id"]
        if not (carpeta / "index.html").exists():
            faltan.append(f"{cap['id']}: sin construir (render.py --sin-render)")
            continue
        paso = destino / cap["id"]
        try:
            r = subprocess.run([npx, "--yes", f"hyperframes@{VERSION_HF}", "snapshot", str(carpeta), "--at",
                                ",".join(f"{t:.3f}" for t, _ in puntos), "--no-end", "--output", str(paso), "--json"],
                               env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
            d = json.loads((r.stdout or "")[(r.stdout or "").index("{"):])
            cuadros = [(float(x.get("time", -1)), Path(x["path"])) for x in d.get("frames") or [] if x.get("path")]
        except Exception as e:  # noqa: BLE001
            faltan.append(f"{cap['id']}: no pude fotografiarlo ({e})")
            continue
        for t, etiqueta in puntos:
            cerca = min(cuadros, key=lambda c: abs(c[0] - t), default=None)
            if cerca and abs(cerca[0] - t) <= 0.2 and cerca[1].exists():
                fotos.append((cerca[1], etiqueta))
            else:
                faltan.append(etiqueta)
    hojas: list[str] = []
    try:
        from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415
        try:
            letra = ImageFont.truetype(str(SKILL_DIR / "motor" / "fuentes" / "Montserrat.ttf"), 15)
        except OSError:
            letra = ImageFont.load_default()
        ancho, alto, cols, filas, banda = 480, 270, 4, 3, 24
        for i in range(0, len(fotos), cols * filas):
            hoja = Image.new("RGB", (cols * ancho, filas * (alto + banda)), (16, 16, 16))
            dib = ImageDraw.Draw(hoja)
            for k, (f, etiqueta) in enumerate(fotos[i:i + cols * filas]):
                x, y = (k % cols) * ancho, (k // cols) * (alto + banda)
                hoja.paste(Image.open(f).convert("RGB").resize((ancho - 4, alto - 4)), (x + 2, y + 2))
                dib.text((x + 6, y + alto + 3), etiqueta, fill=(235, 235, 235), font=letra)
            salida = destino / f"hoja-{i // (cols * filas) + 1:02d}.jpg"
            hoja.save(salida, quality=86)
            hojas.append(str(salida))
    except ImportError:
        hojas = [str(f) for f, _ in fotos]                  # sin Pillow: las fotos sueltas, con su nombre de cuadro
    return {"fotos": len(fotos), "hojas": hojas, "faltan": faltan,
            "mira": "cada foto a tamaño real si algo no se ve claro en la hoja (la ruta está en montaje/revision/piezas/cNN/)"}


def fotos_de_montajes(carpeta: Path, montajes: list[dict], destino: Path) -> None:
    """Una foto a tamaño real de cada montaje del catálogo ya dibujado (`hyperframes snapshot`), para mirarla:
    <destino>/hf-<id>.png. Apunta la ruta en cada montaje (`imagen`)."""
    if not montajes:
        return
    npx, env = _npx()
    paso = carpeta / ".fotos"
    shutil.rmtree(paso, ignore_errors=True)
    try:
        r = subprocess.run([npx, "--yes", f"hyperframes@{VERSION_HF}", "snapshot", str(carpeta), "--at",
                            ",".join(f"{m['t']:.3f}" for m in montajes), "--no-end", "--output", str(paso), "--json"],
                           env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        d = json.loads((r.stdout or "")[(r.stdout or "").index("{"):])
        cuadros = [(float(x.get("time", -1)), Path(x["path"])) for x in d.get("frames") or [] if x.get("path")]
        destino.mkdir(parents=True, exist_ok=True)
        ff = ejecutable("ffmpeg") or "ffmpeg"
        for m in montajes:
            cerca = min(cuadros, key=lambda c: abs(c[0] - m["t"]), default=None)
            if not cerca or abs(cerca[0] - m["t"]) > 0.2 or not cerca[1].exists():
                continue
            salida = destino / f"hf-{m['id']}.png"
            if m.get("caja"):
                x, y, w, h = (int(round(v)) for v in m["caja"])
                subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(cerca[1]), "-vf",
                                f"crop={max(2, min(w, 1920 - max(0, x)))}:{max(2, min(h, 1080 - max(0, y)))}:{max(0, x)}:{max(0, y)}",
                                "-update", "1", str(salida)], capture_output=True, timeout=120, env=entorno_con_herramientas())
            else:
                shutil.copy2(cerca[1], salida)
            if salida.exists():
                m["imagen"] = str(salida)
    except Exception as e:  # noqa: BLE001
        log(f"[revision] no pude fotografiar los montajes de {carpeta.name}: {e}")
    finally:
        shutil.rmtree(paso, ignore_errors=True)


def _auditoria_de(hallazgo: dict) -> list[dict]:
    """Lo que la auditoría de verificar.js dijo por la consola, tal como lo recoge `check` entre sus errores de ejecución."""
    salida = []
    for v in hallazgo.values():
        if isinstance(v, str) and "[doc-auditoria] " in v:
            for trozo in v.split("[doc-auditoria] ")[1:]:
                try:
                    salida.append(json.JSONDecoder().raw_decode(trozo.lstrip())[0])
                except ValueError:
                    continue
    return salida


def _instantes_hf(cap: dict, puntos: list[dict]) -> list[tuple[float, dict, dict]]:
    """Un instante por plano con algo que auditar: (segundo, punto, plano). Los planos de solo metraje no se miran."""
    por_id = {p["id"]: p for p in cap.get("planos") or []}
    salida = []
    for pt in puntos:
        plano = por_id.get(pt.get("id"))
        if not plano:
            continue
        if plano["tipo"] in ("V", "F") and not plano.get("capas"):
            continue
        t, d = plano["t"], plano["d"]
        if plano["tipo"] == "O":             # antes de que la cámara se vaya a la pieza siguiente (el mismo momento que la hoja)
            t = t + min(max(d * 0.8, 0.5), max(0.5, d - 0.85))
        else:
            t = float(pt.get("t", t + d * 0.8))
        salida.append((round(min(max(t, 0.0), max(0.0, float(cap.get("duracion", t)) - 0.05)), 3), pt, plano))
    if len(salida) > MUESTRAS:
        salida = [salida[round(i * (len(salida) - 1) / (MUESTRAS - 1))] for i in range(MUESTRAS)]
    return salida


def _en_llano(msj: str) -> str:
    """Los avisos más corrientes de HyperFrames, en castellano (los demás se dejan como vienen)."""
    reglas = [
        (r"Math\.random", "un guion usa Math.random (azar sin semilla): cada pasada saldría distinta"),
        (r"Date\.now|performance\.now", "un guion usa la hora del ordenador: cada pasada saldría distinta"),
        (r"setTimeout|setInterval|requestAnimationFrame", "un guion usa un temporizador: corre con el reloj, no con el vídeo"),
        (r"placeholder URL|will 404", "una imagen apunta a una dirección de internet que no existe"),
        (r"local file\(s\) not found[^:]*:\s*(\S+?)\.?(?:\s|$)", "se nombra un archivo que no está en el capítulo ({0}): saldría un hueco"),
        (r"runs on the browser clock", "una transición o una animación de CSS corre con el reloj del navegador, no con el vídeo"),
        (r"^404 loading (\S+)", "no se encuentra el archivo {0}"),
        (r"^Failed to load ([^:]+):", "no se pudo cargar {0}"),
    ]
    for patron, frase in reglas:
        m = re.search(patron, msj)
        if m:
            return frase.format(*m.groups())
    return msj


def _clave(texto) -> str:
    """Un texto reducido a lo que permite reconocerlo aunque venga cortado o con otros espacios."""
    return re.sub(r"[^a-z0-9]+", "", str(texto or "").lower())[:18]


def _desborde(over: dict | None) -> tuple[float, str]:
    over = over or {}
    nombres = {"top": "arriba", "bottom": "abajo", "left": "la izquierda", "right": "la derecha"}
    partes = [f"{round(v)} px por {nombres[k]}" for k, v in over.items() if k in nombres and v and v > 0]
    return max([float(v) for v in over.values() if isinstance(v, (int, float))] or [0.0]), ", ".join(partes)


def comprobar_hf(carpeta: Path, cap: dict, a_fondo: bool = False, ya_dichos: list[dict] | None = None,
                 letras: list[dict] | None = None, pisados: list[dict] | None = None) -> dict:
    """Pasa `hyperframes check` a un capítulo y traduce lo que encuentra.

    Devuelve {"avisos": […], "observaciones": […], "hallazgos": […], "muestras": n, "descartados": {motivo: n}}
    o {"error": …} si no pudo correr. `ya_dichos`: los textos cortados que ya midió Doc.revisar (no se repiten).
    """
    puntos = _puntos(carpeta)
    muestras = _instantes_hf(cap, puntos)
    cid = cap["id"]
    # los montajes del catálogo: se miran por dentro en una copia con señal, en sus dos instantes
    montajes = _montajes(carpeta, cap, puntos)
    copia = _copia_para_auditar(carpeta) if montajes else None
    por_plano = {p["id"]: p for p in cap.get("planos") or []}
    for mo in (montajes if copia else []):
        pt = next((x for x in puntos if x.get("id") == mo["plano"]), None) or {"sel": "#" + mo["plano"], "ln": mo["ln"], "id": mo["plano"], "pieza": ""}
        for tt in (mo["t"], mo["t2"]):
            if all(abs(tt - x[0]) > 0.02 for x in muestras):
                muestras.append((tt, pt, por_plano.get(mo["plano"]) or {}))
    muestras.sort(key=lambda x: x[0])
    donde = copia or carpeta
    npx, env = _npx()
    dur = float(cap.get("duracion", 60))
    cmd = [npx, "--yes", f"hyperframes@{VERSION_HF}", "check", str(donde), "--json", "--max-issues", "2000", "--tolerance", "6",
           "--timeout", "60000", "--budget", f"{int(max(90, 40 + 2.2 * len(muestras) + (1.2 * dur if a_fondo else 0)))}s"]
    if muestras:
        cmd += ["--at", ",".join(f"{t:.3f}".rstrip("0").rstrip(".") for t, _, _ in muestras)]
    else:
        cmd += ["--samples", "3"]
    if not a_fondo:
        cmd.append("--no-craft")
    try:
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=600 + int(3 * dur))
    except Exception as e:  # noqa: BLE001
        if copia:
            _quita_copia(copia)
        return {"error": f"la comprobación de HyperFrames no respondió: {e}"}
    finally:
        shutil.rmtree(carpeta / ".hyperframes" / "artifacts" / "checks", ignore_errors=True)   # un informe por pasada: no se acumulan
    crudo = r.stdout or ""
    try:
        d = json.loads(crudo[crudo.index("{"):])
    except ValueError:
        if copia:
            _quita_copia(copia)
        return {"error": "la comprobación de HyperFrames no devolvió un informe: " + ((r.stderr or crudo)[-300:].strip() or "sin salida")}
    if copia:
        fotos_de_montajes(copia, montajes, carpeta.parent.parent / "revision")
        _quita_copia(copia)

    try:
        arbol = _Arbol((carpeta / "index.html").read_text(encoding="utf-8"))
    except OSError:
        arbol = _Arbol("")
    sel_de = {pt["sel"].lstrip("#"): pt for pt in puntos}
    planos = cap.get("planos") or []

    def dueno(n: _Nodo | None) -> str:
        """El id del plano o de la pieza del tablero que contiene a un elemento; «mundo» o «» si no es de ninguno."""
        if n is None:
            return ""
        en_mundo = False
        for a in n.cadena():
            ident = a.attrs.get("id", "")
            if ident in sel_de:
                return ident
            if re.fullmatch(r"c\d+w", ident):
                en_mundo = True
        return "mundo" if en_mundo else ""

    def punto_en(t: float) -> dict | None:
        """El plano que se está mirando en el instante t (el de la muestra más cercana)."""
        if not muestras:
            return None
        cerca = min(muestras, key=lambda m: abs(m[0] - t))
        if abs(cerca[0] - t) <= 0.6:
            return cerca[1]
        for p in planos:
            if p["t"] - 0.02 <= t < p["t"] + p["d"]:
                return next((pt for pt in puntos if pt.get("id") == p.get("id")), None)
        return None

    def marcas(n: _Nodo | None) -> tuple[set, bool]:
        clases, sangra = set(), False
        for a in (n.cadena() if n else []):
            clases.update(a.clases())
            sangra = sangra or "data-sangra" in a.attrs or "data-layout-allow-overflow" in a.attrs
        return clases, sangra

    def nombra(n: _Nodo | None, sel: str) -> str:
        if n is None:
            return sel or "otro elemento"
        if n.tag in ("img", "video", "canvas", "svg"):
            return {"img": "una imagen", "video": "un vídeo", "canvas": "un dibujo", "svg": "un dibujo"}[n.tag]
        txt = n.todo_el_texto()
        etiqueta = n.tag + ("." + ".".join(n.clases()[:2]) if n.clases() else "")
        return f"«{txt[:40]}»" if 0 < len(txt) <= 60 else f"el elemento {etiqueta}"

    dichos = {(int(h.get("ln", 0)), re.sub(r"\W+", "", str(h.get("texto", "")).lower())[:18]) for h in (ya_dichos or [])}
    ya_pisados = {(int(h.get("ln", 0)), _clave(h.get(k))) for h in (pisados or []) for k in ("a", "b")}
    letras_vistas = {re.sub(r"\W+", "", str(h.get("texto", "")).lower())[:18] for h in (letras or [])}
    avisos, obs, hallazgos, vistos = [], [], [], set()
    descartados: dict[str, int] = {}

    def fuera(motivo: str) -> None:
        descartados[motivo] = descartados.get(motivo, 0) + 1

    def apunta(grave: bool, ln: int, t: float | None, codigo: str, frase: str, texto: str = "") -> None:
        clave = (ln, codigo, re.sub(r"\W+", "", texto.lower())[:24] or frase[:60])
        if clave in vistos:
            return
        vistos.add(clave)
        donde = f"línea {ln} ({cid}, {t:.1f} s)" if ln and t is not None else (f"línea {ln} ({cid})" if ln else cid)
        (avisos if grave else obs).append(f"{donde}: {frase}")
        hallazgos.append({"ln": ln, "t": t, "codigo": codigo, "grave": grave, "texto": texto[:60]})

    # ── lint: lo que HyperFrames no acepta sin abrir el navegador
    for f in (d.get("lint") or {}).get("findings") or []:
        if f.get("code") in LINT_DE_ARQUITECTURA:
            fuera("consejos de arquitectura")
            continue
        sel = f.get("selector") or ""
        ln = _linea_de(sel, None, puntos, cap) if sel.startswith("#") else 0
        apunta(f.get("severity") == "error", ln, None, f.get("code", "lint"),
               f"HyperFrames {'no acepta' if f.get('severity') == 'error' else 'avisa de'} algo en la composición: "
               f"{_en_llano(str(f.get('message', '')))}" + (f" ({sel})" if sel and not ln and not sel.startswith("[") else ""))
    if d.get("browserSkipped"):
        if not avisos:
            avisos.append(f"{cid}: la comprobación de HyperFrames no pudo abrir el capítulo en el navegador")
        return {"avisos": avisos, "observaciones": obs, "hallazgos": hallazgos, "muestras": 0, "descartados": descartados}

    # ── dentro de los montajes del catálogo: lo que dice la auditoría de verificar.js por la consola del navegador
    por_id = {mo["id"]: mo for mo in montajes}
    oidos, en_montajes = set(), set()
    for f in (d.get("runtime") or {}).get("findings") or []:
        for h in _auditoria_de(f):
            mo = por_id.get(h.get("h"))
            if not mo or min(abs(float(h.get("t", -9)) - mo["t"]), abs(float(h.get("t", -9)) - mo["t2"])) > 0.12:
                continue                                         # a medio entrar o a medio irse: no es el montaje ya dibujado
            clave = (h.get("h"), h.get("c"), h.get("x"), h.get("y"))
            if clave in oidos:
                continue
            oidos.add(clave)
            nombre, texto = mo["montaje"] or "del catálogo", str(h.get("x", ""))
            if h.get("c") == "cruza":
                frase = (f"en el montaje «{nombre}», un trazo cruza «{texto}» (el {round(100 * float(h.get('p') or 0))} % de su ancho, "
                         f"{h.get('px', 0)} px): se lee tachado")
            elif h.get("c") == "pisa":
                frase = f"en el montaje «{nombre}», «{texto}» se pisa con «{h.get('y', '')}»: no se lee ninguno de los dos"
            elif h.get("c") in ("pantalla", "caja"):
                frase = (f"en el montaje «{nombre}», «{texto}» se sale de {'la pantalla' if h.get('c') == 'pantalla' else 'la caja del montaje'} "
                         f"({h.get('px', 0)} px)")
            elif h.get("c") == "recorta":
                frase = (f"en el montaje «{nombre}», «{texto}» no cabe en su caja y sale recortado ({h.get('px', 0)} px sin ver): "
                         f"acorta ese texto o usa otro elemento")
            else:
                continue
            apunta(True, int(mo["ln"]), float(h.get("t", mo["t"])), "montaje-" + str(h.get("c")),
                   frase + (f". Míralo en {mo['imagen']}" if mo.get("imagen") else ""), str(h.get("c")) + texto)
            if h.get("c") != "cruza":
                en_montajes.add((int(mo["ln"]), re.sub(r"\W+", "", texto.lower())[:18]))

    # ── ejecución: errores de los guiones y archivos que no se encuentran
    for f in (d.get("runtime") or {}).get("findings") or []:
        if "[doc-auditoria]" in json.dumps(f, ensure_ascii=False):
            continue
        t = f.get("time")
        ln = _linea_de(f.get("selector") or "", t if isinstance(t, (int, float)) else None, puntos, cap) if (f.get("selector") or t) else 0
        msj = re.sub(r"\s+", " ", str(f.get("message") or f.get("text") or f.get("code") or "")).strip()
        url = f.get("url") or f.get("src") or ""
        if url and url not in msj:
            msj += f" ({url})"
        if f.get("severity") == "info" or "Invalid property autoRound" in msj:
            fuera("notas de ejecución")          # (autoRound: un aviso de GSAP por el ajuste del motor, sin efecto)
            continue
        apunta(f.get("severity") != "warning", ln, None, f.get("code", "runtime"),
               f"al abrir el capítulo en el navegador: {_en_llano(msj)[:260]}")

    # ── maquetación: solo lo que pasa dentro del plano que se está mirando
    de_pantalla = {re.sub(r"\W+", "", str(f.get("text") or "").lower())[:24]
                   for f in (d.get("layout") or {}).get("findings") or [] if f.get("code") == "canvas_overflow"}
    for f in (d.get("layout") or {}).get("findings") or []:
        codigo, sel = f.get("code", ""), f.get("selector") or ""
        t = float(f.get("time") or 0.0)
        pt = punto_en(t)
        if pt is None:
            fuera("fuera de los planos medidos")
            continue
        mio = pt["sel"].lstrip("#")
        n = arbol.resolver(sel, lambda x: dueno(x) == mio)
        clases, sangra = marcas(n)
        ln, texto = int(pt.get("ln", 0)), re.sub(r"\s+", " ", str(f.get("text") or "")).strip()
        if codigo == "canvas_covered":
            ident = n.attrs.get("id", "") if n is not None else sel.lstrip("#")
            if n is None or re.fullmatch(r"c\d+(w|p\d+(-[a-z]\d*)?)", ident) or dueno(n) in ("", "mundo") or n.tag in ("video", "img"):
                fuera("el tablero o un plano a pantalla completa, que tapan lo de debajo a propósito")
                continue
            apunta(True, ln, t, codigo, f"{nombra(n, sel)} es opaco, ocupa toda la pantalla y tapa todo lo demás del plano", sel)
            continue
        if dueno(n) != mio:
            fuera("de otro plano o del tablero que hay debajo")
            continue
        if clases & RUEDAS:
            fuera("cifras de un contador (las que no tocan van escondidas)")
            continue
        if clases & SIN_MIRAR or sangra:
            fuera("marcado para sangrar o adorno")
            continue
        cuanto, lados = _desborde(f.get("overflow"))
        if (ln, re.sub(r"\W+", "", texto.lower())[:18]) in dichos and codigo in ("text_box_overflow", "canvas_overflow", "container_overflow"):
            fuera("ya dicho por la medición de textos")
            continue
        if codigo in ("text_box_overflow", "canvas_overflow", "container_overflow", "content_overlap") and \
                (ln, re.sub(r"\W+", "", texto.lower())[:18]) in en_montajes:
            fuera("ya dicho al mirar dentro del montaje")
            continue
        if codigo == "text_box_overflow":
            if cuanto < 10:
                fuera("desborde de menos de 10 px")
                continue
            if not pt.get("pieza") and re.sub(r"\W+", "", texto.lower())[:24] in de_pantalla:
                fuera("ya dicho como fuera de la pantalla")
                continue
            apunta(True, ln, t, codigo, f"«{texto[:48]}» se sale de su caja ({lados})", texto)
        elif codigo == "container_overflow":
            if "Nowrap" not in str(f.get("message", "")):
                fuera("un elemento recortado por su caja (para eso recorta)")
                continue
            if cuanto < 16:
                fuera("desborde de menos de 16 px")
                continue
            apunta(False, ln, t, codigo, f"«{(texto or (n.todo_el_texto() if n else ''))[:48]}» es más ancho que la caja que lo contiene "
                   f"({lados}): mira en la hoja si se sale", texto or sel)
        elif codigo == "canvas_overflow":
            if pt.get("pieza"):
                fuera("pieza del tablero: el encuadre ya lo mide la revisión de textos")
                continue
            rect = f.get("rect") or {}
            if rect and (rect.get("right", 1) <= 0 or rect.get("left", 0) >= 1920 or rect.get("bottom", 1) <= 0 or rect.get("top", 0) >= 1080):
                fuera("fuera de la pantalla del todo (esperando a entrar)")
                continue
            if cuanto < 10:
                fuera("desborde de menos de 10 px")
                continue
            apunta(True, ln, t, codigo, f"«{texto[:48]}» se sale de la pantalla ({lados})", texto)
        elif codigo == "content_overlap":
            otro = arbol.resolver(f.get("containerSelector") or "", lambda x: dueno(x) == mio)
            if dueno(otro) != mio:
                fuera("de otro plano o del tablero que hay debajo")
                continue
            if marcas(otro)[0] & (RUEDAS | SIN_MIRAR):
                fuera("marcado para sangrar o adorno")
                continue
            if (ln, _clave(texto)) in ya_pisados:
                fuera("ya dicho al mirar las capas del plano")
                continue
            if len(texto) < 3 or otro is n or (n is not None and otro is not None and (n in otro.cadena() or otro in n.cadena())):
                fuera("letras o palabras de un mismo texto")
                continue
            apunta(True, ln, t, codigo, f"«{texto[:48]}» se pisa con {nombra(otro, f.get('containerSelector') or '')}: no se lee ninguno de los dos", texto)
        elif codigo == "text_occluded":
            tapa = arbol.resolver(f.get("containerSelector") or "", lambda x: dueno(x) == mio)
            if (tapa is None or marcas(tapa)[0] & CAPAS_DEL_MOTOR or any(CAPA_DEL_MOTOR.match(c) for c in marcas(tapa)[0])
                    or dueno(tapa) in ("", "mundo")):
                fuera("capas de luz, viñeta y fondo del motor")
                continue
            if any("data-tacha" in a.attrs for a in tapa.cadena()):
                fuera("una tachadura hecha a propósito (data-tacha)")
                continue
            parte = float(f.get("coveredFraction") or 0.0)
            if parte < 0.3:
                fuera("tapado en menos de un tercio")
                continue
            apunta(True, ln, t, codigo, f"«{texto[:48]}» queda tapado ({round(parte * 100)} %) por {nombra(tapa, f.get('containerSelector') or '')}", texto)
        elif codigo in ("escaped_container", "panel_out_of_canvas", "connector_detached", "canvas_content_at_edge"):
            fuera("geometría que el diseño puede querer así")
        elif f.get("severity") == "error":
            apunta(True, ln, t, codigo, f"{nombra(n, sel)}: {f.get('message', codigo)}", texto or sel)
        else:
            fuera(f"otros ({codigo})")

    # ── contraste: dato para decidir, no bloquea
    for f in (d.get("contrast") or {}).get("findings") or []:
        t = float(f.get("time") or 0.0)
        pt = punto_en(t)
        if pt is None:
            continue
        mio = pt["sel"].lstrip("#")
        n = arbol.resolver(f.get("selector") or "", lambda x: dueno(x) == mio)
        clases, _ = marcas(n)
        if dueno(n) != mio or clases & (RUEDAS | SIN_MIRAR):
            fuera("contraste de algo que no es del plano que se mira")
            continue
        texto = re.sub(r"\s+", " ", str(f.get("text") or "")).strip()
        ratio, pide = float(f.get("ratio") or 0), float(f.get("requiredRatio") or 0)
        apunta(False, int(pt.get("ln", 0)), t, "contraste",
               f"«{texto[:48]}» tiene poco contraste con su fondo ({str(round(ratio, 1)).replace('.', ',')}:1; para leerse bien, "
               f"{str(round(pide, 1)).replace('.', ',')}:1)" + (f"; un color como {f['suggestedColor']} lo cumple" if f.get("suggestedColor") else ""), texto)

    # ── oficio (solo a fondo): letra pequeña y textos que no da tiempo a leer
    for f in (d.get("craft") or {}).get("findings") or []:
        codigo = f.get("code", "")
        texto = re.sub(r"\s+", " ", str(f.get("text") or "")).strip()
        t = float(f.get("time") or 0.0)
        n = arbol.resolver(f.get("selector") or "")
        clases, _ = marcas(n)
        ln = _linea_de("#" + dueno(n) if dueno(n) not in ("", "mundo") else "", t, puntos, cap)
        if codigo == "line_unread":
            if len(texto) < 3 or clases & (RUEDAS | SIN_MIRAR) or {"l", "u"} & set(n.clases() if n else []):
                fuera("cifras de un contador o letras de un texto tecleado")
                continue
            esta, pide = float(f.get("seconds") or 0), 0.5 + 0.3 * int(f.get("words") or 1)
            if pide <= esta + 0.05:
                fuera("texto que sí da tiempo a leer (está más de lo que pide su número de palabras)")
                continue
            apunta(False, ln, t, codigo, f"«{texto[:48]}» está en pantalla {str(round(esta, 1)).replace('.', ',')} s: "
                   f"no da tiempo a leerlo (unos {str(round(pide, 1)).replace('.', ',')} s)", texto)
        elif codigo == "text_below_floor":
            if re.sub(r"\W+", "", texto.lower())[:18] in letras_vistas:
                fuera("letra pequeña ya dicha por la verificación")
                continue
            apunta(False, ln, t, "letra", f"«{texto[:48]}» se ve con letra muy pequeña: en un móvil no se lee (por debajo de unos 28 px)", texto)
        elif codigo == "first_frame_empty":
            fuera("primer fotograma: lo mira el arranque en falso")
        else:
            apunta(False, ln, t, codigo, str(f.get("message") or codigo)[:220], texto or codigo)

    for f in (d.get("motion") or {}).get("findings") or []:
        apunta(f.get("severity") == "error", 0, f.get("time"), f.get("code", "motion"), str(f.get("message") or "")[:220], f.get("selector") or "")

    return {"avisos": avisos, "observaciones": obs, "hallazgos": hallazgos, "muestras": len(muestras), "descartados": descartados,
            "montajes": [{k: mo.get(k) for k in ("ln", "plano", "id", "montaje", "t", "textos", "imagen")} for mo in montajes]}


# ───────────────────────── 4. quietud ─────────────────────────
#
# Lo que retiene es que en pantalla pase algo: los documentales de referencia no dejan más de 4 s sin un cambio y
# en siete de cada diez medios segundos entra algo nuevo. `hyperframes measure events` lee el vídeo ya renderizado
# y da los cortes, lo que aparece, lo que desaparece y lo que cambia, por celdas. No cuenta la deriva lenta de la
# cámara ni el grano (cambios de magnitud menor que 3): una cartela quieta con un zoom suave está quieta.

QUIETO = 4.0            # segundos sin un cambio a partir de los cuales se señala el hueco
MINIMO_CAMBIO = 70.0    # % de medios segundos con algo nuevo que tienen los vídeos de referencia
MAGNITUD = 3.0          # por debajo, un «cambio» es deriva de cámara o grano


def quietud(video: Path, montaje: dict | None = None, carpeta: Path | None = None) -> dict:
    """Cuánto tiempo pasa sin que cambie nada en pantalla, en el vídeo ya renderizado.

    Devuelve {"con_cambio": %, "hueco_mas_largo": s, "huecos": [{t, dur, ln, plano, tipo}], "avisos": […]} o {"error": …}.
    Es un dato para decidir, no un fallo: quien dirige sabe si ese silencio visual es a propósito.
    """
    video = Path(video)
    total = duracion(video)
    if total <= 0:
        return {"error": f"no puedo leer {video.name}"}
    npx, env = _npx()
    fps = float(((montaje or {}).get("video") or {}).get("fps", 24) or 24)
    trozo = max(20.0, 2400 / max(1.0, fps))                # de una vez, un vídeo largo desborda la salida del medidor
    tiras = (carpeta or video.parent) / ".quietud"
    ocupados: list[tuple[float, float]] = []
    a = 0.0
    try:
        while a < total - 0.05:
            b = min(total, a + trozo)
            r = subprocess.run([npx, "--yes", f"hyperframes@{VERSION_HF}", "measure", "events", str(video), "--grid", "8x6",
                                "--start", f"{a:.3f}", "--end", f"{b:.3f}", "--out", str(tiras)], env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=900)
            try:
                d = json.loads((r.stdout or "")[(r.stdout or "").index("{"):])
            except ValueError:
                return {"error": "el medidor de HyperFrames no respondió: " + (r.stderr or "")[-200:].strip()}
            if not d.get("ok"):
                if trozo > 25 and "ENOBUFS" in str(d.get("error")):      # demasiados fotogramas de una vez: trozos más cortos
                    trozo /= 2
                    continue
                return {"error": f"el medidor de HyperFrames falló: {d.get('error')}"}
            f = float(d.get("fps") or fps)
            for e in d.get("events") or []:
                if e.get("type") == "hold" or (e.get("type") == "change" and float(e.get("magnitude") or 0) < MAGNITUD):
                    continue
                ocupados.append((float(e["t"]), float(e["t"]) + max(1, int(e.get("frames") or 1)) / f))
            a = b
    finally:
        shutil.rmtree(tiras, ignore_errors=True)
    ocupados.sort()
    huecos, cursor = [], 0.0
    for x, y in ocupados:
        if x > cursor:
            huecos.append((cursor, x))
        cursor = max(cursor, y)
    if cursor < total:
        huecos.append((cursor, total))
    n = max(1, int(total / 0.5))
    con = [False] * n
    for x, y in ocupados:
        for k in range(int(x / 0.5), min(n, int(y / 0.5) + 1)):
            con[k] = True

    def plano_en(x: float, y: float) -> dict:
        """El plano en el que cae (casi todo) un hueco."""
        mejor, cuanto = {}, 0.0
        for cap in (montaje or {}).get("capitulos") or []:
            for p in cap.get("planos") or []:
                ini = float(cap.get("inicio", 0)) + p["t"]
                solape = min(y, ini + p["d"]) - max(x, ini)
                if solape > cuanto:
                    mejor, cuanto = {"ln": int(p.get("_ln", 0)), "plano": p.get("id", ""), "tipo": p.get("tipo", ""),
                                     "pieza": p.get("pieza") or p.get("variante") or ""}, solape
        return mejor

    largos = [{"t": round(x, 2), "dur": round(y - x, 2), **plano_en(x, y)} for x, y in huecos if y - x > QUIETO]
    res = {"con_cambio": round(100 * sum(con) / n, 1), "hueco_mas_largo": round(max((y - x for x, y in huecos), default=0.0), 2),
           "huecos": largos, "huecos_de_3_a_4_s": sum(1 for x, y in huecos if 3.0 < y - x <= QUIETO),
           "referencia": f"los vídeos de referencia: al menos {MINIMO_CAMBIO:.0f} % y ningún hueco de más de {QUIETO:.0f} s"}
    avisos = []
    nombres = {"V": "vídeo", "F": "foto", "O": "pieza del tablero", "G": "gráfico propio", "T": "título", "C": "cita", "D": "dato",
               "M": "mapa", "X": "cartela de «falta»"}
    for h in largos:
        que = nombres.get(h.get("tipo", ""), "plano")
        avisos.append(f"línea {h.get('ln', 0)} (hacia {_mmss(h['t'])}): {str(h['dur']).replace('.', ',')} s sin que cambie nada en pantalla "
                      f"({que}{' ' + h['pieza'] if h.get('pieza') else ''})")
    if res["con_cambio"] < MINIMO_CAMBIO:
        avisos.append(f"en el {str(res['con_cambio']).replace('.', ',')} % de los medios segundos entra algo nuevo; "
                      f"los vídeos de referencia pasan del {MINIMO_CAMBIO:.0f} %")
    res["avisos"] = avisos
    return res


# ───────────────────────── 5. lo que escribe el director ─────────────────────────

IDS_DEL_MOTOR = {"root", "grano", "acabado", "voz", "cortina-negra", "cortina-blanca", "revision", "verificacion"}
GENERICAS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif", "ui-sans-serif", "ui-monospace",
             "ui-rounded", "math", "emoji", "fangsong", "inherit", "initial", "unset", "revert"}
REGLAS_JS = [
    (r"\bMath\.random\s*\(", "azar sin semilla", True,
     "Math.random da un resultado distinto en cada pasada: usa Doc.azar(\"clave\") (c.azar en un efecto), que repite siempre la misma serie"),
    (r"\bDate\.now\s*\(|\bnew\s+Date\s*\(\s*\)|\bperformance\s*\.\s*(?:now|timing|timeOrigin)\b", "reloj", True,
     "la hora del ordenador no es la del vídeo: todo lo que se mueva va a la línea de tiempo (tl) con su segundo"),
    (r"\b(?:setTimeout|setInterval|requestAnimationFrame|requestIdleCallback)\s*\(", "reloj", True,
     "los temporizadores corren con el reloj, no con el vídeo, y el render salta de fotograma en fotograma: usa tl.fromTo(…, segundo)"),
    (r"\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\b|\bEventSource\b|\bsendBeacon\b|(?<![\w.])import\s*\(", "red", True,
     "el render no puede esperar a la red: lo que haga falta va dentro de la pieza o del proyecto"),
    (r"\bgsap\s*\.\s*(?:to|from|fromTo|delayedCall)\s*\(|\bgsap\s*\.\s*ticker\b", "fuera de la línea de tiempo", True,
     "esa animación corre sola, con el reloj: añádela a la línea de tiempo (tl.fromTo(elemento, {…}, {…}, segundo))"),
    (r"\btl\s*\.\s*(?:play|pause|resume|reverse|restart|seek|time|progress|totalProgress|timeScale|clear|kill|invalidate)\s*\(", "mueve la línea de tiempo", True,
     "la línea de tiempo la lleva el render: en una pieza solo se le añaden movimientos (tl.fromTo, tl.set, tl.add)"),
    (r"\b(?:localStorage|sessionStorage|indexedDB)\b|\bdocument\s*\.\s*cookie\b", "estado de fuera", True,
     "lo guardado en el navegador cambia de una pasada a otra: el vídeo solo puede depender de su instante"),
    (r"\bgsap\s*\.\s*timeline\s*\(", "línea de tiempo propia", False,
     "una línea de tiempo propia solo sale en el render si se añade a la del vídeo: gsap.timeline({paused: true}) y tl.add(la_mía, segundo)"),
    (r"\baddEventListener\s*\(\s*[\"'](?:click|dblclick|mouse\w*|pointer\w*|key\w*|scroll|wheel|touch\w*|focus|blur|resize)", "ratón o teclado", False,
     "en el render no hay ratón, teclado ni desplazamiento: eso no pasará nunca"),
]


def _recorte_abierto(valores: str) -> str:
    """Un inset() que quiere esconder (un lado al 100 % o más) y no cierra: la franja que deja a la vista ("" si cierra)."""
    v = valores.split("round")[0].split()
    if not 1 <= len(v) <= 4 or not all(re.fullmatch(r"-?\d+(?:\.\d+)?%", x) for x in v):
        return ""
    n = [float(x[:-1]) for x in v]
    arriba, der, abajo, izq = {1: (n[0],) * 4, 2: (n[0], n[1], n[0], n[1]), 3: (n[0], n[1], n[2], n[1])}.get(len(n), tuple(n))
    if max(arriba, der, abajo, izq) < 100 or arriba + abajo >= 100 or der + izq >= 100:
        return ""
    if arriba >= 100 or abajo >= 100:
        return f"una franja del {100 - arriba - abajo:.0f} % del alto por {'debajo' if arriba >= 100 else 'encima'} de la caja"
    return f"una franja del {100 - der - izq:.0f} % del ancho a la {'izquierda' if der >= 100 else 'derecha'} de la caja"


def _sin_comentarios(codigo: str, js: bool) -> str:
    """El mismo texto con los comentarios en blanco (sin mover las líneas), respetando lo que va entre comillas."""
    salida, i, n = [], 0, len(codigo)
    while i < n:
        c = codigo[i]
        if c in "\"'`" :
            j = i + 1
            while j < n and codigo[j] != c:
                j += 2 if codigo[j] == "\\" else 1
                if not js and j < n and codigo[j] == "\n":
                    break
            salida.append(codigo[i:j + 1])
            i = j + 1
        elif codigo.startswith("/*", i):
            j = codigo.find("*/", i + 2)
            j = n if j < 0 else j + 2
            salida.append(re.sub(r"[^\n]", " ", codigo[i:j]))
            i = j
        elif js and codigo.startswith("//", i) and (i == 0 or codigo[i - 1] != ":"):
            j = codigo.find("\n", i)
            j = n if j < 0 else j
            salida.append(" " * (j - i))
            i = j
        else:
            salida.append(c)
            i += 1
    return "".join(salida)


def _clases_del_motor() -> set[str]:
    clases: set[str] = set()
    for nombre in ("doc.css", "mundo.css", "vivo.css"):
        try:
            css = _sin_comentarios((MOTOR / nombre).read_text(encoding="utf-8"), False)
        except OSError:
            continue
        for cab in re.findall(r"([^{}]+)\{", css):
            clases.update(re.findall(r"\.([A-Za-z_][\w-]*)", cab))
    return clases


def _familias(*hojas: Path) -> set[str]:
    fams: set[str] = set()
    for hoja in hojas:
        try:
            css = hoja.read_text(encoding="utf-8")
        except OSError:
            continue
        for bloque in re.findall(r"@font-face\s*{([^}]*)}", css):
            m = re.search(r"font-family:\s*[\"']?([^\"';}]+)", bloque)
            if m:
                fams.add(m.group(1).strip().lower())
    return fams


def lint_proyecto(proy: Path) -> dict:
    """Lo que ha escrito el director para este vídeo, antes de montar nada.

    Devuelve {"hallazgos": [{archivo, linea, regla, grave, frase}], "avisos": […], "observaciones": […], "archivos": n}.
    """
    proy = Path(proy)
    piezas = sorted((proy / "piezas").glob("*.html")) if (proy / "piezas").is_dir() else []
    hojas = [f for f in (proy / "estilo.css",) if f.exists()]
    guiones = [f for f in (proy / "efectos.js",) if f.exists()]
    hallazgos: list[dict] = []
    motor = _clases_del_motor()
    familias = _familias(MOTOR / "doc.css", MOTOR / "mundo.css", MOTOR / "vivo.css", proy / "fuentes" / "fuentes.css")
    for f in (MOTOR / "fuentes").glob("*.ttf") if (MOTOR / "fuentes").is_dir() else []:
        familias.add(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", f.stem.split("-")[0]).lower())
        familias.add(f.stem.split("-")[0].lower())

    def apunta(archivo: Path, texto: str, pos: int, regla: str, grave: bool, frase: str) -> None:
        linea = texto.count("\n", 0, max(0, pos)) + 1
        trozo = texto[pos:pos + 70].split("\n")[0].strip()
        hallazgos.append({"archivo": str(archivo.relative_to(proy)).replace("\\", "/"), "linea": linea, "regla": regla, "grave": grave,
                          "frase": f"{regla} («{trozo}»): {frase}" if trozo else f"{regla}: {frase}"})

    def mira_js(archivo: Path, entero: str, codigo: str, base: int) -> None:
        limpio = _sin_comentarios(codigo, True)
        for patron, regla, grave, frase in REGLAS_JS:
            for m in re.finditer(patron, limpio):
                apunta(archivo, entero, base + m.start(), regla, grave, frase)
        for m in re.finditer(r"inset\(\s*([^()]*?)\s*\)", limpio):
            franja = _recorte_abierto(m.group(1))
            if franja:
                apunta(archivo, entero, base + m.start(), "recorte que no cierra", True,
                       f"ese estado esconde un lado entero pero deja a la vista {franja}: ahí cae el rabo de una «j», una «g» o una "
                       f"«p» (y la sombra del texto), y se verá antes de que el texto entre. Para que cierre, el lado que esconde "
                       f"más su contrario tienen que sumar 100 % o más (inset(120% -6% -14% -6%) en vez de inset(100% -6% -14% -6%))")
        for m in re.finditer(r"[\"'`](?:https?:)?//[^\"'`\s]+", limpio):
            if "www.w3.org/" in m.group(0):                     # un espacio de nombres (SVG, XLink), no una descarga
                continue
            apunta(archivo, entero, base + m.start() + 1, "dirección de internet", True,
                   "el render no puede depender de la red: baja ese archivo al proyecto")

    def mira_css(archivo: Path, entero: str, css: str, base: int, de_pieza: bool) -> None:
        limpio = _sin_comentarios(css, False)
        for m in re.finditer(r"(?<![\w-])transition(?:-(?:property|duration|delay|timing-function|behavior))?\s*:\s*([^;}]+)", limpio):
            valor = m.group(1).strip().lower()
            if valor in ("none", "initial", "unset", "inherit", "0s", "all 0s", "none 0s") or (m.group(0).startswith("transition-") and "duration" not in m.group(0).split(":")[0]):
                continue
            apunta(archivo, entero, base + m.start(), "transición de CSS", True,
                   "una transición corre con el reloj y el render salta de fotograma en fotograma: saldrá a medias. Anímalo con "
                   "data-cuando/data-efecto o en el guion de la pieza (tl.fromTo)")
        for m in re.finditer(r"(?<![\w-])animation(?:-name)?\s*:\s*([^;}]+)", limpio):
            if m.group(1).strip().lower() in ("none", "initial", "unset", "inherit"):
                continue
            apunta(archivo, entero, base + m.start(), "animación de CSS", False,
                   "HyperFrames la lleva fotograma a fotograma, pero corre desde que empieza el capítulo, no desde su palabra: vale "
                   "para un bucle de adorno; para que algo entre con la voz, data-cuando/data-efecto o el guion de la pieza")
        for m in re.finditer(r"@import\b", limpio):
            apunta(archivo, entero, base + m.start(), "@import", True, "otra hoja no llega al montaje: pega aquí sus reglas (las tipografías, con fuentes.py)")
        for m in re.finditer(r"url\(\s*([\"']?)([^\"')]*)\1\s*\)", limpio):
            ruta = m.group(2).strip()
            if re.match(r"(?:https?:)?//", ruta):
                apunta(archivo, entero, base + m.start(), "dirección de internet", True,
                       "el render no puede depender de la red: genera la imagen (@textura, @ilustracion) o baja la tipografía con fuentes.py")
            elif ruta and not ruta.startswith(("@", "data:", "#", "{{", "assets/")):      # assets/ sí existe en cada capítulo (fuentes, grano)
                apunta(archivo, entero, base + m.start(), "ruta suelta", True,
                       "esa ruta no existe dentro del montaje: las imágenes del vídeo se nombran con @ (url(@textura-marmol), url(@ilustracion-flor))")
        for m in re.finditer(r"(?<![\w-])font-family\s*:\s*([^;}]+)", limpio):
            primera = m.group(1).split(",")[0].strip().strip("\"'").strip()
            nombre = primera.lower()
            if not nombre or nombre in GENERICAS or nombre in familias or nombre.startswith(("var(", "-", "{{")):
                continue
            apunta(archivo, entero, base + m.start(), "tipografía que no está en el proyecto", False,
                   f"«{primera}» no está en fuentes/ ni viene con la skill: saldrá con una letra cualquiera, distinta en cada "
                   f"ordenador. Bájala con fuentes.py --familia \"{primera}:400,700\"")

    cabezas: dict[str, dict[str, int]] = {}            # clase con la que empieza una regla → {pieza: posición}
    ids: dict[str, list[tuple[Path, int, str]]] = {}
    for pieza in piezas:
        try:
            html = pieza.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            hallazgos.append({"archivo": f"piezas/{pieza.name}", "linea": 0, "regla": "no se puede leer", "grave": True, "frase": f"no se puede leer: {e}"})
            continue
        marcado = html
        for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", html, re.S | re.I):
            mira_css(pieza, html, m.group(1), m.start(1), True)
            marcado = marcado[:m.start()] + re.sub(r"[^\n]", " ", m.group(0)) + marcado[m.end():]
            css = _sin_comentarios(m.group(1), False)
            marcador = re.search(r"\{\{[^{}]*\}\}", css)
            if marcador:
                # (plan.py ya avisa cuando una plantilla se usa dos veces en un capítulo con ajustes distintos; esto es el caso general)
                apunta(pieza, html, m.start(1) + marcador.start(), "marcador dentro de <style>", False,
                       "el CSS de una pieza vale para todo el vídeo: si la plantilla se usa dos veces con valores distintos, gana el "
                       "último. Pásalo al elemento (style=\"--alto: {{alto}}\") y usa var(--alto) en la regla")
            # con qué clase empieza cada regla: si no es una clase propia de esta pieza, la regla viste más de lo que parece
            css, nivel, ini = re.sub(r"\{\{[^{}]*\}\}", lambda x: "x" * len(x.group(0)), css), 0, 0
            en_fotogramas = -1
            for k, ch in enumerate(css):
                if ch == "{":
                    cab = css[ini:k].strip()
                    if nivel == 0 and cab.startswith("@"):
                        en_fotogramas = nivel if re.match(r"@(?:-webkit-)?keyframes|@font-face|@page", cab) else en_fotogramas
                    elif en_fotogramas < 0 and cab:
                        for sel in cab.split(","):
                            primero = re.split(r"[\s>+~]", sel.strip(), 1)[0]
                            clases = re.findall(r"\.([A-Za-z_][\w-]*)", primero)
                            pos = m.start(1) + ini + (len(css[ini:k]) - len(css[ini:k].lstrip()))
                            if not clases and not primero.startswith(("#", ":root", "&")) and primero:
                                apunta(pieza, html, pos, "regla sin la clase de la pieza", False,
                                       f"«{sel.strip()[:40]}» se aplica a todo el vídeo, no solo a esta pieza: ponle delante la clase de la pieza")
                            elif clases and all(c in motor for c in clases):
                                apunta(pieza, html, pos, "regla sobre una clase del motor", False,
                                       f"«.{clases[0]}» es una clase de las piezas de serie: desde aquí cambia todas las del vídeo. "
                                       f"Si es lo que quieres, va en estilo.css; si no, ponle delante la clase de esta pieza")
                            for c in clases:
                                if c not in motor:
                                    cabezas.setdefault(c, {}).setdefault(pieza.name, pos)
                    nivel += 1
                    ini = k + 1
                elif ch == "}":
                    nivel = max(0, nivel - 1)
                    if en_fotogramas >= nivel:
                        en_fotogramas = -1
                    ini = k + 1
        for m in re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", html, re.S | re.I):
            atrs = m.group(1)
            marcado = marcado[:m.start()] + re.sub(r"[^\n]", " ", m.group(0)) + marcado[m.end():]
            if re.search(r"\bsrc\s*=", atrs, re.I):
                apunta(pieza, html, m.start(), "guion en otro archivo", True, "no llega al montaje: el guion va dentro de la pieza, en <script type=\"text/x-doc\">")
            elif not re.search(r"type\s*=\s*[\"']text/x-doc[\"']", atrs, re.I):
                apunta(pieza, html, m.start(), "guion fuera de la línea de tiempo", False,
                       "un <script> normal se ejecuta al cargar la página, no con el vídeo: si mueve algo, no saldrá. El de una pieza es "
                       "<script type=\"text/x-doc\"> y recibe tl, raiz, t0, d y T")
            mira_js(pieza, html, m.group(2), m.start(2))
        marcado = re.sub(r"<!--.*?-->", lambda x: re.sub(r"[^\n]", " ", x.group(0)), marcado, flags=re.S)
        if marcado.count("{{") != marcado.count("}}"):
            pos = next((x.start() for x in re.finditer(r"\{\{(?![^{}]*\}\})", marcado)), marcado.find("}}"))
            apunta(pieza, html, max(0, pos), "marcador sin cerrar", True, "un {{…}} está a medias: saldrá escrito tal cual en pantalla")
        for m in re.finditer(r"<(video|audio)\b[^>]*\b(autoplay|loop)\b", marcado, re.I):
            apunta(pieza, html, m.start(), f"<{m.group(1).lower()} {m.group(2).lower()}>", True,
                   "el render lleva el vídeo fotograma a fotograma: uno que se reproduce solo sale parado o en otro punto cada vez. "
                   "El metraje va en un plano V o como pieza «O foto … | video:»")
        for m in re.finditer(r"<(iframe|object|embed|link|base)\b", marcado, re.I):
            apunta(pieza, html, m.start(), f"<{m.group(1).lower()}>", True,
                   "no llega al montaje: una pieza es HTML suelto, con su <style> y su guion dentro (las hojas comunes, en estilo.css)")
        for m in re.finditer(r"(?<![\w:-])(src|href|poster|xlink:href|data|srcset)\s*=\s*([\"'])(.*?)\2", marcado, re.I | re.S):
            ruta = m.group(3).strip()
            if re.match(r"(?:https?:)?//", ruta):
                apunta(pieza, html, m.start(), "dirección de internet", True,
                       "el render no puede depender de la red: genera la imagen (@ilustracion, @textura) o tráela al proyecto")
            elif ruta and m.group(1).lower() in ("src", "poster", "srcset", "data") and not ruta.startswith(("@", "data:", "#", "{{", "assets/")):
                apunta(pieza, html, m.start(), "ruta suelta", True,
                       "esa ruta no existe dentro del montaje: las imágenes del vídeo se nombran con @ (src=\"@ilustracion-flor\", src=\"@k01.3\")")
        for m in re.finditer(r"\bstyle\s*=\s*([\"'])(.*?)\1", marcado, re.I | re.S):
            mira_css(pieza, html, m.group(2), m.start(2), True)
        for m in re.finditer(r"\son(?:click|dblclick|load|error|mouse\w+|pointer\w+|key\w+|scroll|wheel|touch\w+|focus|blur)\s*=", marcado, re.I):
            apunta(pieza, html, m.start() + 1, "ratón o teclado", False, "en el render no hay ratón, teclado ni desplazamiento: eso no pasará nunca")
        for m in re.finditer(r"\bid\s*=\s*([\"'])([^\"'{}]+)\1", marcado, re.I):
            ident = m.group(2).strip()
            ids.setdefault(ident, []).append((pieza, m.start(), html))
            if ident in IDS_DEL_MOTOR or re.fullmatch(r"c\d+[a-z]\d+.*", ident):
                apunta(pieza, html, m.start(), "id del motor", True, f"«{ident}» es un id que usa el montaje: cámbialo o usa una clase")
    for clase, donde in cabezas.items():
        if len(donde) > 1:
            nombres = sorted(donde)
            for nombre in nombres:
                pieza = proy / "piezas" / nombre
                apunta(pieza, pieza.read_text(encoding="utf-8"), donde[nombre], "clase repetida entre piezas", True,
                       f"«.{clase}» abre reglas también en {', '.join(x for x in nombres if x != nombre)}: las dos piezas se visten una a otra. "
                       f"Dale a cada pieza su propia clase delante (si es estilo común, va en estilo.css)")
    for ident, usos in ids.items():
        archivos = sorted({u[0].name for u in usos})
        if len(archivos) > 1:
            pieza, pos, html = usos[0]
            apunta(pieza, html, pos, "id repetido entre piezas", False,
                   f"«{ident}» está también en {', '.join(a for a in archivos if a != pieza.name)}: en la página solo vale el primero "
                   f"(un degradado o una máscara de SVG apuntaría al de la otra pieza). Dale un nombre propio de la pieza")
    for hoja in hojas:
        texto = hoja.read_text(encoding="utf-8")
        mira_css(hoja, texto, texto, 0, False)
    for guion in guiones:
        texto = guion.read_text(encoding="utf-8")
        mira_js(guion, texto, texto, 0)
    # marcadores que han llegado sin resolver al montaje (a esa línea le falta un texto)
    montaje = leer_json(proy / "montaje" / "montaje.json") or {}
    for cap in montaje.get("capitulos") or []:
        for p in cap.get("planos") or []:
            for m in re.finditer(r"\{\{[^{}]*\}\}", str(p.get("html") or "")):
                hallazgos.append({"archivo": "plan.txt", "linea": int(p.get("_ln", 0)), "regla": "marcador sin resolver", "grave": True,
                                  "frase": f"marcador sin resolver («{m.group(0)}»): a esa línea le falta ese texto; saldrá escrito tal cual en pantalla"})
    hallazgos.sort(key=lambda h: (not h["grave"], h["archivo"], h["linea"]))
    frases = [(h["grave"], f"{h['archivo']}, línea {h['linea']}: {h['frase']}") for h in hallazgos]
    return {"hallazgos": hallazgos, "avisos": [f for g, f in frases if g], "observaciones": [f for g, f in frases if not g],
            "archivos": len(piezas) + len(hojas) + len(guiones)}


# ───────────────────────── 6. sonido ─────────────────────────

def niveles(entradas: list[str], filtro: str, salida: str) -> list[float]:
    """Nivel (dB) de una pista ya tratada, en ventanas de 50 ms. Lo calcula ffmpeg (astats), sin cargar el audio."""
    ff = ejecutable("ffmpeg") or "ffmpeg"
    medir = (f"{filtro};{salida}aresample=16000,aformat=channel_layouts=mono,asetnsamples=n=800:p=0,"
             "astats=metadata=1:reset=1,ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-[o]")
    r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", *entradas, "-filter_complex", medir, "-map", "[o]",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=1800)
    valores = []
    for x in re.findall(r"RMS_level=(\S+)", r.stdout or ""):
        try:
            valores.append(max(-120.0, float(x)))
        except ValueError:
            valores.append(-120.0)
    return valores


def efectos_sobre_voz(carpeta: Path, filtro_voz: str, filtro_efectos: str) -> dict | None:
    """Dónde un efecto de sonido suena casi tan alto como el narrador mientras habla.

    `filtro_voz` deja la voz tratada en [v]; `filtro_efectos`, los efectos como van a la mezcla en [fx] (con su
    volumen y agachados bajo la voz). Un efecto a menos de 6 dB de la voz durante 0,2 s seguidos se come sílabas.
    """
    voz_f, sfx_f = carpeta / "voz.flac", carpeta / "sfx.flac"
    if not voz_f.exists() or not sfx_f.exists():
        return None
    v = niveles(["-i", str(voz_f)], filtro_voz, "[v]")
    fx = niveles(["-i", str(voz_f), "-i", str(sfx_f)], filtro_efectos, "[fx]")
    n = min(len(v), len(fx))
    if n < 20:
        return None
    hallazgos, i = [], 0
    while i < n:
        if v[i] > -38 and fx[i] > v[i] - 6:
            j = i
            while j < n and v[j] > -38 and fx[j] > v[j] - 6:
                j += 1
            pico = max(fx[k] - v[k] for k in range(i, j))
            if j - i >= 4 or pico >= 3:                 # 0,2 s a la altura de la voz, o un golpe claramente por encima
                hallazgos.append({"t": round(i * 0.05, 2), "dur": round((j - i) * 0.05, 2), "db": round(pico, 1)})
            i = j
        else:
            i += 1
    avisos = [f"hacia {int(h['t'] // 60)}:{h['t'] % 60:04.1f}, un efecto de sonido suena tan alto como la voz o más durante {h['dur']} s "
              f"({h['db']:+.0f} dB respecto a ella): se come lo que se dice" for h in hallazgos]
    habla = [k for k in range(n) if v[k] > -38]
    return {"avisos": avisos, "hallazgos": hallazgos,
            "efecto_mas_alto_al_hablar_db": round(max((fx[k] - v[k] for k in habla), default=-120.0), 1)}


_CIFRAS_ES = set("""cero uno una un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince
dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintiuna veintidos veintitres veinticuatro veinticinco
veintiseis veintisiete veintiocho veintinueve treinta cuarenta cincuenta sesenta setenta ochenta noventa cien ciento
doscientos doscientas trescientos trescientas cuatrocientos cuatrocientas quinientos quinientas seiscientos seiscientas
setecientos setecientas ochocientos ochocientas novecientos novecientas mil millon millones y""".split())


def oido(video: Path, voces: list[dict], idioma: str, carpeta: Path) -> dict | None:
    """Escucha la mezcla final: la transcribe y la compara con lo que dice el guion.

    Si la voz se entiende, el transcriptor devuelve las mismas palabras (salvo cifras, que escribe con números, y
    algún nombre propio). Tres o más palabras seguidas que no reconoce son un tramo donde algo tapa la voz: un
    efecto justo antes de la frase, la música demasiado alta. Devuelve None si no hay transcriptor.
    """
    import difflib  # noqa: PLC0415
    import voz as vz  # noqa: PLC0415
    carpeta.mkdir(parents=True, exist_ok=True)
    audio = carpeta / "oido.mp3"
    ff = ejecutable("ffmpeg") or "ffmpeg"
    r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
                        "-b:a", "64k", str(audio)], capture_output=True, text=True, timeout=1800)
    if r.returncode != 0 or not audio.exists():
        return None
    oidas = vz.palabras_de(audio, idioma)
    if not oidas:
        return None
    guion: list[tuple[str, dict]] = []
    for v in voces:
        guion += [(vz.sin_tildes(w), v) for w in re.findall(r"[^\W_]+", v["texto"], flags=re.UNICODE)]
    dichas = [g for g, _ in guion]
    escuchadas = [x for x in (re.sub(r"[^a-z0-9]", "", vz.sin_tildes(o["word"])) for o in oidas) if x]
    sm = difflib.SequenceMatcher(a=dichas, b=escuchadas, autojunk=False)
    iguales = sum(b.size for b in sm.get_matching_blocks())
    avisos, cifras = [], 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or i2 == i1:
            continue
        if any(ch.isdigit() for x in escuchadas[j1:j2] for ch in x):      # una cifra, que el transcriptor escribe con números
            cifras += i2 - i1
            continue
        if i2 - i1 >= 3:
            v = guion[i1][1]
            # segunda opinión: el transcriptor trabaja por bloques de 30 s y a veces se le cae una frase que pilla
            # el corte entre dos. Antes de avisar se transcribe solo ese tramo; si ahí se entiende, la voz está bien
            try:
                trozo = carpeta / "oido-tramo.mp3"
                desde = max(0.0, float(v["t"]) - 3.0)
                r2 = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{desde:.2f}", "-t",
                                     f"{float(v.get('dur') or 16.0) + 7.0:.2f}", "-i", str(audio), str(trozo)],
                                    capture_output=True, text=True, timeout=300)
                otra = [x for x in (re.sub(r"[^a-z0-9]", "", vz.sin_tildes(o["word"])) for o in (vz.palabras_de(trozo, idioma) or [])) if x]                     if r2.returncode == 0 and trozo.exists() else []
                # las cifras no cuentan: el guion dice «mil quinientos» y el transcriptor escribe «1.500» (o «1 .500»)
                letra = [x for x in dichas[i1:i2] if x not in _CIFRAS_ES]
                otra = [x for x in otra if not any(ch.isdigit() for ch in x)]
                sm2 = difflib.SequenceMatcher(a=letra, b=otra, autojunk=False)
                if otra and letra and sum(b.size for b in sm2.get_matching_blocks()) >= 0.8 * len(letra):
                    iguales += i2 - i1
                    continue
            except Exception:  # noqa: BLE001
                pass
            original = re.findall(r"[^\W_]+", " ".join(x["texto"] for x in voces), flags=re.UNICODE)[i1:i2]
            avisos.append(f"toma {v['toma']} (hacia {int(v['t'] // 60)}:{int(v['t'] % 60):02d}): en la mezcla no se entiende "
                          f"«{' '.join(original)}» (se oye «{' '.join(escuchadas[j1:j2]) or '…'}»): algo tapa la voz ahí")
    return {"palabras": len(dichas), "entendidas": round((iguales + cifras) / max(1, len(dichas)), 3), "avisos": avisos}


# ───────────────────────── todo junto ─────────────────────────

def revisar_antes(base: Path, cap: dict, a_fondo: bool = False, rapida: bool = False, fps: int = 24) -> dict:
    """Lo que se puede saber de un capítulo antes de renderizarlo: textos cortados, verificación y la comprobación
    de HyperFrames. `fatales` trae lo que impide renderizar (un guion de pieza que falla)."""
    cid = cap["id"]
    carpeta = base / "hf" / cid
    res: dict = {"v": VERSION, "id": cid, "avisos": [], "observaciones": [], "fatales": [], "segundos": {}}
    puntos = _puntos(carpeta)
    t0 = time.time()
    tx = textos_cortados(carpeta)
    res["segundos"]["textos y verificación"] = round(time.time() - t0, 1)
    fatales, avisos, obs = frases_verificacion(cid, tx.get("verificacion"), puntos, cap)
    res["fatales"] = fatales
    if tx.get("verificacion"):
        v = tx["verificacion"]
        res["verificacion"] = {k: v[k] for k in ("guiones", "determinismo", "reloj", "letra", "trazos", "pisados", "asoma", "instantes", "animados", "roto", "error", "pendiente") if v.get(k)}
    if tx.get("error"):
        res["sin_medir"] = tx["error"]
    else:
        res["textos"] = tx["hallazgos"]
        res["avisos"] += frases_textos(cid, tx["hallazgos"])
    res["avisos"] += fatales + avisos
    res["observaciones"] += obs
    res["sin_dueno"] = fotogramas_sin_dueno(carpeta, cap, fps)
    res["avisos"] += frases_sin_dueno(cid, res["sin_dueno"], fps)
    if not rapida and not fatales:
        t0 = time.time()
        hf = comprobar_hf(carpeta, cap, a_fondo, tx.get("hallazgos"), (tx.get("verificacion") or {}).get("letra"),
                          (tx.get("verificacion") or {}).get("pisados"))
        res["segundos"]["comprobación de HyperFrames"] = round(time.time() - t0, 1)
        if hf.get("error"):
            res["sin_medir"] = (res["sin_medir"] + "; " if res.get("sin_medir") else "") + hf["error"]
        else:
            res["hf"] = {k: hf[k] for k in ("hallazgos", "muestras", "descartados")}
            if hf.get("montajes"):
                res["montajes"] = hf["montajes"]
            res["avisos"] += hf["avisos"]
            res["observaciones"] += hf["observaciones"]
    return res


def revisar_despues(base: Path, cap: dict, fps: int, video: Path | None, res: dict) -> dict:
    """Lo que solo se ve en el render: fotogramas sueltos y arranques en falso. Completa el resultado de `revisar_antes`."""
    if video and Path(video).exists():
        t0 = time.time()
        res["sueltos"] = fotogramas_sueltos(Path(video), fps, cap, base / "revision")
        res["avisos"] += frases_sueltos(cap["id"], res["sueltos"])
        res.setdefault("segundos", {})["fotogramas sueltos"] = round(time.time() - t0, 1)
    return res


def revisar_capitulo(base: Path, cap: dict, fps: int, video: Path | None, a_fondo: bool = False, rapida: bool = False) -> dict:
    """Todas las comprobaciones de un capítulo. `video` es su render (None si aún no existe)."""
    return revisar_despues(base, cap, fps, video, revisar_antes(base, cap, a_fondo, rapida, fps))


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Revisa el montaje: lo roto (avisos) y lo que conviene saber (observaciones).")
    ap.add_argument("orden", nargs="?", default="todo", choices=["todo", "lint", "quietud", "piezas"],
                    help="todo (por defecto), lint (solo piezas, estilo.css y efectos.js), quietud (solo el vídeo final) "
                         "o piezas (fotos a tamaño real del estado final de cada composición, en hojas de 12)")
    ap.add_argument("--solo", default="", help="para `piezas`: solo estos capítulos (c01,c03)")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--calidad", choices=["borrador", "final"], default="borrador")
    ap.add_argument("--a-fondo", action="store_true", help="añade el repaso de oficio de HyperFrames (lento; con --calidad final va solo)")
    ap.add_argument("--rapida", action="store_true", help="sin la comprobación de HyperFrames ni la quietud")
    ap.add_argument("--video", default="", help="para `quietud`: el vídeo a medir (por defecto, el del proyecto)")
    a = ap.parse_args()
    proy = Path(a.proyecto).resolve()
    base = proy / "montaje"
    if a.orden == "lint":
        li = lint_proyecto(proy)
        print(json.dumps({"limpio": not li["avisos"], "avisos": li["avisos"], "observaciones": li["observaciones"],
                          "archivos": li["archivos"]}, ensure_ascii=False))
        return
    if a.orden == "piezas":
        print(json.dumps(fotos_piezas(proy, [x.strip() for x in a.solo.split(",") if x.strip()] or None), ensure_ascii=False))
        return
    m = leer_json(base / "montaje.json")
    if not m:
        raise SystemExit("Falta montaje/montaje.json: lanza antes `plan.py montar` y `render.py`.")

    def video_final() -> Path | None:
        if a.video:
            return Path(a.video)
        cands = sorted((p for p in proy.glob("*.mp4") if not p.stem.endswith("-ligero")
                        and p.stem.endswith("-borrador") == (a.calidad == "borrador")), key=lambda p: p.stat().st_mtime)
        return cands[-1] if cands else None

    if a.orden == "quietud":
        v = video_final()
        if not v or not v.exists():
            raise SystemExit("No encuentro el vídeo: pásalo con --video.")
        print(json.dumps(quietud(v, m, base), ensure_ascii=False))
        return
    fps = int(m["video"].get("fps", 24))
    li = lint_proyecto(proy)
    capitulos, avisos, obs = [], list(li["avisos"]), list(li["observaciones"])
    for cap in m["capitulos"]:
        log(f"[revision] {cap['id']}…")
        r = revisar_capitulo(base, cap, fps, base / "render" / f"{cap['id']}-{a.calidad}.mp4", a.a_fondo or a.calidad == "final", a.rapida)
        capitulos.append(r)
        avisos += r["avisos"]
        obs += r["observaciones"]
    salida = {"limpio": not avisos, "avisos": avisos, "observaciones": obs,
              "sin_medir": [f"{c['id']}: {c['sin_medir']}" for c in capitulos if c.get("sin_medir")]}
    unido = base / "render" / f"video-{a.calidad}.mp4"
    partes = [(cap, base / "render" / f"{cap['id']}-{a.calidad}.mp4") for cap in m["capitulos"]]
    if unido.exists() and all(p.exists() for _, p in partes):
        log("[revision] uniones entre capítulos…")
        salida["uniones"] = uniones(unido, partes, fps, base / "revision")
        salida["avisos"] += frases_uniones(salida["uniones"])
        salida["limpio"] = not salida["avisos"]
    montajes = [mo for c in capitulos for mo in c.get("montajes") or []]
    if montajes:
        salida["montajes"] = montajes
    segundos: dict[str, float] = {}
    for c in capitulos:
        for k, x in (c.get("segundos") or {}).items():
            segundos[k] = round(segundos.get(k, 0.0) + float(x), 1)
    v = video_final()
    if v and v.exists() and not a.rapida:
        log("[revision] quietud…")
        t0 = time.time()
        salida["quietud"] = quietud(v, m, base)
        segundos["quietud"] = round(time.time() - t0, 1)
        salida["observaciones"] += [f"quietud: {x}" for x in salida["quietud"].get("avisos") or []]
    salida["segundos"] = segundos
    escribir_json(base / "revision.json", {"capitulos": capitulos, "lint": li["hallazgos"], "quietud": salida.get("quietud")})
    salida["detalle"] = str(base / "revision.json")
    print(json.dumps(salida, ensure_ascii=False))


if __name__ == "__main__":
    main()
