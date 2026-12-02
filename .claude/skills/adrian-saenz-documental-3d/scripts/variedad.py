"""Variedad: que no haya dos vídeos iguales en composición, efectos y recursos.

Un modelo, dejado a su aire, acaba siempre en lo mismo (fondo oscuro, serif elegante, un acento
rojo, fundidos y «aparece»). Este script mide el estilo de cada vídeo, lo recuerda de un vídeo
al siguiente y reparte restricciones para pensar distinto. Cómo se usa: references/variedad.md.

  python variedad.py carta     --proyecto <carpeta> [--titulo "…"] [--tema "…"] [--cartas 4]
                               [--cambiar N [--motivo "…"]] [--repartir]
        antes de la dirección de arte: lo ya usado en los vídeos anteriores, de tres a cinco
        restricciones de la baraja (assets/baraja-variedad.json) y lo menos usado hasta ahora
  python variedad.py huella    --proyecto <carpeta>
        la huella de estilo del vídeo, sacada de plan.txt, estilo.css, piezas/, efectos.js, fuentes/, hf/ y archivo/
  python variedad.py comparar  --proyecto <carpeta> [--con <otra carpeta> …]
        parecido con cada vídeo del registro (o con las carpetas de --con), eje por eje y global, de 0 a 1
  python variedad.py registrar --proyecto <carpeta>
        guarda la huella en el registro del usuario: la memoria entre vídeos
  python variedad.py registro                          lo que hay apuntado
  python variedad.py olvidar   --proyecto <carpeta>    quita un vídeo del registro (uno descartado)

El registro es <carpeta de la skill del usuario>/videos.json (la de comun.home_skill(); con
DOCUMENTAL_HOME se cambia de sitio, para pruebas). Todo sale en JSON por la salida estándar.
No lee el plan con plan.py: le bastan expresiones regulares, así que funciona con un plan a
medias y no se rompe si el formato crece. Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import argparse
import colorsys
import hashlib
import json
import math
import os
import random
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import SKILL_DIR, asegurar_utf8, escribir_json, home_skill, leer_json  # noqa: E402

VERSION = 1
BARAJA = SKILL_DIR / "assets" / "baraja-variedad.json"

# Los ejes de la comparación y lo que pesa cada uno en el parecido global.
EJES = {"paleta": 0.22, "tipografia": 0.18, "piezas": 0.17, "superficie": 0.15, "movimiento": 0.12, "look": 0.10,
        "transiciones": 0.06}
NOMBRE_EJE = {"paleta": "paleta", "tipografia": "tipografía", "piezas": "repertorio de piezas", "superficie": "superficie",
              "movimiento": "movimiento y efectos", "look": "look de Higgsfield", "transiciones": "transiciones"}
ALTO, MEDIO = 0.60, 0.40      # un eje (o el global) por encima de ALTO se repite; entre MEDIO y ALTO, aire de familia

# Papeles de color y de letra de @estilo, con lo que pesa cada uno al comparar.
ROLES_COLOR = {"fondo": 2.0, "acento": 3.0, "papel": 2.0, "marca": 2.0, "tinta": 1.0, "tinta_papel": 0.5, "hilo": 0.5}
ROLES_LETRA = {"titular": 3.0, "cuerpo": 2.0, "etiqueta": 2.0, "fino": 1.0, "doc": 1.0, "maquina": 1.0, "mano": 1.0, "base": 1.0}

PIEZAS_O = ("foto", "recorte", "papel", "nota", "año", "texto", "cifra", "mapa", "sello", "vuelve", "vista")
CARTELAS = ("T titulo", "T capitulo", "T golpe", "T fecha", "T dice", "C", "D", "M", "B", "L", "S", "R")
CLAVES_PLANO = {"trans", "mov", "zoom", "inclina", "punch", "hf", "marca", "pie", "con", "fondo", "en", "peso", "texto_en",
                "dura", "dur", "id", "sobre", "ancho", "alto", "sub", "pre", "sitio", "lado"}      # más las capas de texto

# ───────────────────────── lo que pone el motor cuando el plan calla ─────────────────────────
# Se lee de los scripts hermanos y del motor (para no quedarse atrás si cambian); esto es la copia de reserva.

_ESTILO = {"fondo": "#0a0c0f", "tinta": "#f1ede4", "acento": "#e8a33d", "papel": "#efe9dc", "hilo": "#c8372d",
           "tinta_papel": "#1b1a17", "marca": "#c2281f",
           "f_titular": '"Playfair Display", serif', "f_etiqueta": '"JetBrains Mono", monospace',
           "f_doc": '"Special Elite", "Courier Prime", monospace', "f_maquina": '"Courier Prime", monospace',
           "f_mano": '"Caveat", cursive', "f_cuerpo": '"Source Serif 4", serif', "f_fino": '"Cormorant Garamond", serif',
           "f_base": '"Montserrat", sans-serif'}
_LOOKS = {"3d": "High-end 3D animated documentary still, stylized realistic CGI render with physically based materials, "
                "slightly simplified faces, cinematic low-key lighting with one motivated light source, volumetric haze, "
                "shallow depth of field, 35mm lens, muted desaturated palette",
          "cine": "Photoreal cinematic film still, anamorphic 35mm film look with natural grain, low-key motivated lighting, "
                  "shallow depth of field"}
_TRANSICIONES = ("corte", "flash", "zoom", "barrido", "barrido-izq", "fundido", "glitch", "negro", "entrar")
_MOVIMIENTOS = ("push", "pull", "pan-izq", "pan-der", "tilt-arriba", "tilt-abajo", "push-izq", "push-der", "quieto", "fijo")
_EFECTOS = ("aparece", "sube", "baja", "izq", "der", "escala", "enfoca", "gira", "voltea", "recorta", "golpe", "crece", "alza",
            "dibuja", "escribe", "descifra", "cuenta", "barre", "dice")
_CAPAS = ("rotulo", "nombre", "cifra", "linea", "credito", "dice")
_POR, _CON, _ORDEN = ("palabra", "letra", "linea"), ("voz",), ("inverso", "centro", "bordes", "azar")
_DESDE = ("izq", "der", "arriba", "abajo", "centro", "un valor")
_MUNDOS = {"corcho": "#94683d", "mesa": "#1d1712", "archivo": "#0f1d22"}
_MATERIA_MUNDO = {"corcho": ["corcho", "tablon", "chincheta", "hilo"], "mesa": ["mesa", "madera", "escritorio"],
                  "archivo": ["archivo", "reticula", "oscuro"]}
_CACHE: dict = {}


def _lee(ruta: Path) -> str:
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _serie() -> dict:
    """Paleta, letras, looks, transiciones, movimientos, efectos y mundos de serie del motor."""
    if _CACHE:
        return _CACHE
    aqui = Path(__file__).resolve().parent
    estilo = dict(_ESTILO)
    m = re.search(r"^ESTILO\s*=\s*\{(.*?)^\}", _lee(aqui / "construir.py"), re.M | re.S)
    if m:
        for k, a, b in re.findall(r'"(\w+)":\s*(?:\'([^\'\n]*)\'|"([^"\n]*)")', m.group(1)):
            if a or b:
                estilo[k] = a or b
    looks = dict(_LOOKS)
    m = re.search(r"^LOOKS\s*=\s*\{(.*?)^\}", _lee(aqui / "produccion.py"), re.M | re.S)
    if m:
        for k, cuerpo in re.findall(r'"(\w+)":\s*\(?((?:\s*"(?:[^"\\\n]|\\.)*"\s*)+)', m.group(1)):
            looks[k] = "".join(re.findall(r'"((?:[^"\\\n]|\\.)*)"', cuerpo))
    plan_py = _lee(aqui / "plan.py")

    def conjunto(nombre: str, reserva: tuple) -> tuple:
        mm = re.search(rf"^{nombre}\s*=\s*\{{([^}}]*)\}}", plan_py, re.M)
        vistos = re.findall(r'"([^"]+)"', mm.group(1)) if mm else []
        return tuple(dict.fromkeys(list(reserva) + vistos)) if vistos else reserva

    # los efectos de serie: los que registra el motor (motor/vivo.js) y los que aún resuelva motor/doc.js
    vistos = (re.findall(r'\befecto\(\s*"([\w-]+)"', _lee(SKILL_DIR / "motor" / "vivo.js"))
              + re.findall(r'\bef\s*===?\s*"([\w-]+)"', _lee(SKILL_DIR / "motor" / "doc.js")))
    efectos = list(dict.fromkeys((["aparece"] + vistos) if vistos else _EFECTOS))
    m = re.search(r"^CAPAS\s*=\s*\(([^)]*)\)", plan_py, re.M)
    capas = tuple(re.findall(r'"([^"]+)"', m.group(1))) if m else ()
    mundos = dict(_MUNDOS)
    for nombre, color in re.findall(r"\.mundo-([\w-]+)\s+\.suelo\s*\{\s*background-color:\s*(#[0-9a-fA-F]{3,8})",
                                    _lee(SKILL_DIR / "motor" / "mundo.css")):
        mundos[nombre] = _hex(color) or color
    _CACHE.update(estilo=estilo, looks=looks, transiciones=conjunto("TRANSICIONES", _TRANSICIONES),
                  movimientos=conjunto("MOVIMIENTOS", _MOVIMIENTOS), efectos=tuple(efectos), mundos=mundos,
                  capas=capas or _CAPAS)
    return _CACHE


# ───────────────────────────── utilidades de texto ─────────────────────────────

def _normal(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _slug(s: str) -> str:
    return _normal(s).replace(" ", "-")


def _q(s: str) -> str:
    return f"«{s}»"


def _pc(x: float) -> str:
    return f"{round(x * 100)} %"


def _n(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def _lista(cosas: list[str], tope: int = 4) -> str:
    cosas = list(cosas)[:tope]
    if len(cosas) <= 1:
        return "".join(cosas)
    return ", ".join(cosas[:-1]) + " y " + cosas[-1]


_VACIAS = set("with and the for from its their this that into onto over under very some any are was were has have not but all one "
              "two a an of in on at to by as is it no nor or like only out up off evenly slightly fine soft flat faint sheet "
              "objects seamless texture surface background still".split())


def _palabras(texto: str) -> list[str]:
    """Palabras con contenido de una descripción en inglés (plurales simples al singular)."""
    fuera = []
    for w in re.findall(r"[a-záéíóúüñ]+", (texto or "").lower()):
        if len(w) < 3 or w in _VACIAS:
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        fuera.append(w)
    return fuera


# ───────────────────────────── color ─────────────────────────────

def _hex(c: str) -> str | None:
    m = re.fullmatch(r"#([0-9a-f]{3,8})", (c or "").strip().lower())
    if not m:
        return None
    h = m.group(1)
    if len(h) in (3, 4):
        h = "".join(x * 2 for x in h[:3])
    elif len(h) in (6, 8):
        h = h[:6]
    else:
        return None
    return "#" + h


def _rgb(c: str) -> tuple:
    return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _hsl(c: str) -> tuple:
    h, l, s = colorsys.rgb_to_hls(*_rgb(c))
    return round(h * 360), round(s, 2), round(l, 2)


def _oklab(c: str) -> tuple:
    r, g, b = [(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in _rgb(c)]
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _cerca(a: str | None, b: str | None) -> float | None:
    """Parecido de dos colores, de 0 a 1: distancia en OKLab (lo que el ojo ve), con tope en 0,20."""
    if not a or not b:
        return None
    return max(0.0, 1.0 - math.dist(_oklab(a), _oklab(b)) / 0.20)


def _viveza(c: str) -> float:
    """Lo que cuenta un color en la identidad de una paleta: los neutros (negros, blancos, cremas) están en
    casi todas, así que pesan un tercio de lo que pesa un color con croma."""
    _, a, b = _oklab(c)
    return 0.35 + min(1.0, math.hypot(a, b) / 0.12)


def _nombre_color(c: str | None) -> str:
    if not c:
        return "sin color"
    h, s, l = _hsl(c)
    if l < 0.13:
        return "negro"
    if l > 0.90:
        return "blanco"
    if s < 0.10:
        return "gris oscuro" if l < 0.35 else ("gris claro" if l > 0.7 else "gris")
    if 20 <= h <= 65 and l > 0.74 and s < 0.75:
        return "crema"
    if 10 <= h < 50 and l < 0.36:
        return "marrón"
    for tope, nombre in ((15, "rojo"), (30, "naranja"), (50, "ámbar"), (70, "amarillo"), (165, "verde"), (200, "cian"),
                         (255, "azul"), (290, "violeta"), (345, "magenta"), (361, "rojo")):
        if h < tope:
            return nombre + (" oscuro" if l < 0.3 else "")
    return "rojo"


def _matiz(c: str | None) -> str:
    """La familia del color, sin «oscuro»: para decir «el acento vuelve a ser rojo»."""
    return _nombre_color(c).replace(" oscuro", "").replace(" claro", "")


def _colores(texto: str) -> Counter:
    """Colores escritos en un CSS o en una pieza (los transparentes de sombras y brillos no cuentan)."""
    texto = re.sub(r"""url\(\s*(?:"data:[^"]*"|'data:[^']*'|data:[^)]*)\s*\)""", "", texto)
    texto = re.sub(r"(?:box|text)-shadow\s*:[^;}]*", "", texto)
    c: Counter = Counter()
    for m in re.finditer(r"(?<![&\w])#([0-9a-fA-F]{3,8})\b", texto):
        h = _hex("#" + m.group(1))
        if h:
            c[h] += 1
    for m in re.finditer(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([\d.]+)\s*)?\)", texto):
        try:
            alfa = float(m.group(4)) if m.group(4) else 1.0
        except ValueError:
            alfa = 1.0
        if alfa >= 0.85:
            c["#%02x%02x%02x" % tuple(min(255, int(m.group(i))) for i in (1, 2, 3))] += 1
    return c


# ───────────────────────────── tipografía ─────────────────────────────

_GENERICAS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-monospace", "ui-serif", "ui-sans-serif"}
_CLASES = {
    "serif": "playfair display|source serif 4|source serif pro|cormorant garamond|cormorant|cormorant sc|cormorant infant|"
             "eb garamond|im fell english|im fell dw pica|im fell double pica|im fell french canon|im fell great primer|cinzel|"
             "cinzel decorative|libre baskerville|baskervville|libre caslon text|libre caslon display|crimson text|crimson pro|"
             "lora|merriweather|pt serif|noto serif|spectral|old standard tt|dm serif display|dm serif text|abril fatface|"
             "bodoni moda|libre bodoni|cardo|gfs didot|fraunces|newsreader|literata|alegreya|vollkorn|bitter|roboto slab|"
             "zilla slab|arvo|rokkitt|alfa slab one|josefin slab|domine|gelasio|marcellus|forum|instrument serif|young serif|"
             "times new roman|georgia|garamond|caslon|baskerville|bodoni|didot",
    "palo seco": "montserrat|space grotesk|inter|roboto|open sans|lato|poppins|oswald|bebas neue|anton|archivo|archivo black|"
                 "archivo narrow|barlow|barlow condensed|work sans|dm sans|ibm plex sans|manrope|rubik|karla|nunito|raleway|"
                 "league gothic|fjalla one|staatliches|big shoulders display|saira|saira condensed|chivo|helvetica|arial|"
                 "public sans|sora|outfit|syne|unbounded|familjen grotesk|hanken grotesk|schibsted grotesk|bricolage grotesque|"
                 "alumni sans|pathway gothic one|six caps|teko|rajdhani|exo 2|orbitron|michroma|jost|figtree|urbanist|"
                 "plus jakarta sans|red hat display|encode sans|titillium web",
    "mono": "jetbrains mono|courier prime|special elite|ibm plex mono|space mono|roboto mono|fira code|fira mono|"
            "source code pro|inconsolata|share tech mono|vt323|major mono display|cutive mono|anonymous pro|overpass mono|"
            "dm mono|courier new|courier|b612 mono|ubuntu mono|red hat mono|xanh mono|syne mono|nova mono|kode mono|"
            "martian mono|geist mono|azeret mono|chivo mono|sometype mono|american typewriter",
    "manuscrita": "caveat|caveat brush|kalam|patrick hand|shadows into light|permanent marker|rock salt|homemade apple|"
                  "reenie beanie|nanum pen script|gloria hallelujah|indie flower|dancing script|great vibes|pinyon script|"
                  "tangerine|sacramento|parisienne|allura|alex brush|la belle aurore|cedarville cursive|zeyada|"
                  "covered by your grace|architects daughter|amatic sc|gochi hand|handlee|just another hand|kristi|"
                  "marck script|petit formal script|italianno|yellowtail|satisfy|pacifico|lobster|kaushan script|mr dafoe|"
                  "sedgwick ave|nothing you could do|schoolbell|cabin sketch|fredericka the great|londrina sketch",
    "rótulo": "unifrakturmaguntia|unifrakturcook|pirata one|new rocker|metal mania|rye|sancreek|ewert|smokum|monoton|bungee|"
              "bungee shade|bungee inline|press start 2p|silkscreen|pixelify sans|black ops one|stardos stencil|"
              "allerta stencil|saira stencil one|creepster|nosifer|butcherman|faster one|fascinate|limelight|poiret one|"
              "megrim|rubik mono one|rubik glitch|bangers|luckiest guy|chewy|shrikhand|ultra|graduate|wallpoet|vast shadow|"
              "codystar|londrina solid|londrina outline|uncial antiqua|medievalsharp|almendra|jacquard 12|texturina|"
              "grenze gotisch|caesar dressing|diplomata",
}
_CLASE_DE = {f: clase for clase, lista in _CLASES.items() for f in lista.split("|")}
_CLASE_GENERICA = {"serif": "serif", "sans-serif": "palo seco", "monospace": "mono", "cursive": "manuscrita", "fantasy": "rótulo"}


def _pila(valor: str) -> tuple[str, str]:
    """De «'Cinzel', "Otra", serif» saca la primera familia y la genérica del final."""
    partes = [p.strip().strip("'\"").strip() for p in re.sub(r"!important", "", valor or "").split(",")]
    partes = [p for p in partes if p and "(" not in p and "{" not in p and p.lower() not in ("inherit", "initial", "unset")]
    if not partes:
        return "", ""
    generica = partes[-1].lower() if partes[-1].lower() in _GENERICAS else ""
    return next((p for p in partes if p.lower() not in _GENERICAS), ""), generica


def _raiz(familia: str) -> str:
    """La familia sin sus variantes de versalitas: «IM Fell English SC» es la misma letra que «IM Fell English»."""
    return re.sub(r"\s+(SC|Small Caps)$", "", familia.strip(), flags=re.I)


def _clase_letra(familia: str, generica: str = "") -> str:
    n = _raiz(familia).lower()
    if n in _CLASE_DE:
        return _CLASE_DE[n]
    if re.search(r"mono|code|courier|typewriter|terminal", n):
        return "mono"
    if re.search(r"script|hand|brush|marker|cursive", n):
        return "manuscrita"
    if re.search(r"fraktur|stencil|pixel|blackletter", n):
        return "rótulo"
    if re.search(r"sans|grotesk|grotesque|gothic|condensed|narrow", n):
        return "palo seco"
    if re.search(r"serif|slab|garamond|caslon|baskerville|bodoni|didot|times|roman", n):
        return "serif"
    return _CLASE_GENERICA.get(generica.lower(), "sin clasificar")


def _letras_css(texto: str) -> tuple[Counter, dict]:
    texto = re.sub(r"@font-face\s*\{[^}]*\}", "", texto)
    veces: Counter = Counter()
    genericas: dict = {}
    for m in re.finditer(r"font-family\s*:\s*([^;}{]+)", texto):
        fam, gen = _pila(m.group(1))
        if fam:
            veces[fam] += 1
            if gen:
                genericas.setdefault(_raiz(fam), gen)
    return veces, genericas


# ───────────────────────────── plan.txt, con expresiones regulares ─────────────────────────────

_RE_ATTR = re.compile(r'(\w+)=("([^"]*)"|\S+)')


def _attrs(resto: str) -> tuple[str, dict]:
    d = {k: (q if v.startswith('"') else v) for k, v, q in _RE_ATTR.findall(resto)}
    return _RE_ATTR.sub("", resto).strip(), d


def _plano(linea: str) -> dict | None:
    trozos = [t.strip() for t in linea.split(" | ")]
    cabeza = trozos[0].split(None, 1)
    if not cabeza or not re.fullmatch(r"[A-Za-z]", cabeza[0]):
        return None
    tipo, arg = cabeza[0].upper(), (cabeza[1].strip() if len(cabeza) > 1 else "")
    campos: dict = {}
    pos: list[str] = []
    claves = CLAVES_PLANO | set(_serie()["capas"])
    for t in trozos[1:]:
        m = re.match(r"^([a-z_]+):\s*(.*)$", t)
        if m and m.group(1) in claves:
            campos.setdefault(m.group(1), []).append(m.group(2).strip())
        else:
            pos.append(t)
    sub = pieza = ""
    primera = arg.split()[0] if arg else ""
    if tipo == "O":
        sub = "año" if _normal(primera) == "ano" else _normal(primera)
    elif tipo == "T":
        sub = _normal(primera)
    elif tipo == "H":
        sub = Path(primera).stem if primera else ""
    if tipo == "G" or (tipo == "O" and sub == "libre"):
        m = re.search(r"([\w.-]+)\.html", arg)
        pieza = m.group(1) if m else ""
    return {"tipo": tipo, "sub": sub, "arg": arg, "pieza": pieza, "campos": campos, "pos": pos}


def _leer_plan(ruta: Path) -> dict:
    plan = {"existe": ruta.is_file(), "titulo": "", "estilo": {}, "look": "", "texturas": {}, "ilustraciones": [],
            "personajes": 0, "lugares": 0, "mundos": [], "planos": [], "capitulos": 0, "transiciones": Counter()}
    previo = None
    for cruda in _lee(ruta).splitlines():
        l = cruda.strip()
        if not l or l.startswith("//"):
            continue
        if l.startswith("@"):
            orden, _, resto = l[1:].partition(" ")
            orden, resto = _normal(orden), resto.strip()
            if orden == "video":
                plan["titulo"] = _attrs(resto)[1].get("titulo", plan["titulo"])
            elif orden == "estilo":
                plan["estilo"].update(_attrs(resto)[1])
            elif orden == "look":
                plan["look"] = resto
            elif orden == "textura":
                tid, _, desc = resto.partition("|")
                plan["texturas"][tid.strip()] = desc.strip()
            elif orden == "ilustracion":
                plan["ilustraciones"].append(resto.split("|")[0].strip())
            elif orden == "personaje":
                plan["personajes"] += 1
            elif orden == "lugar":
                plan["lugares"] += 1
            elif orden == "mundo":
                nombre, at = _attrs(resto)
                plan["mundos"].append(((nombre.split() or ["corcho"])[0], at))
            continue
        if l.startswith("=="):
            plan["capitulos"] += 1
            previo = None
            continue
        if l[0] in ">~":
            continue
        p = _plano(l)
        if not p:
            continue
        # cómo se llega a este plano: su transición, el viaje de la cámara del tablero o un corte
        trans = (p["campos"].get("trans") or [""])[0]
        if p["tipo"] == "O" and p["sub"] == "sello":
            pass                                           # un sello cae sobre una pieza ya puesta: no hay cambio de plano
        elif trans:
            plan["transiciones"][trans] += 1
        elif previo is not None:
            plan["transiciones"]["viaje" if p["tipo"] == "O" and previo == "O" else "corte"] += 1
        previo = p["tipo"]
        plan["planos"].append(p)
    return plan


# ───────────────────────────── piezas propias ─────────────────────────────

_PESO_RASGO = {"conteo": 3.0, "relevo": 3.0, "trazo": 2.0, "rejilla": 2.0, "columna centrada": 2.0, "libre": 2.0, "fila": 2.0,
               "columna": 1.5, "plantilla": 0.5, "textura": 0.5}
_IDEA = {"conteo": "objetos que entran uno a uno", "relevo": "una imagen que releva a otra", "trazo": "un trazo que se dibuja",
         "rejilla": "una rejilla de elementos repetidos", "tarjeta": "una tarjeta centrada con su titular y una línea debajo"}
_PROPS = (r"opacity|autoAlpha|scale[XY]?|[xy]Percent|x|y|rotation[XYZ]?|rotate|skew[XY]|clipPath|filter|strokeDashoffset|width|"
          r"height|top|left|letterSpacing|fontSize|backgroundPosition|backgroundSize|backgroundColor|color|borderRadius|"
          r"textShadow|boxShadow|innerText|textContent|morphSVG|drawSVG")


def _valor_plantilla(v: str) -> str:
    """El valor de un atributo que puede venir de la línea del plan: {{efecto|sube}} → sube."""
    m = re.fullmatch(r"\{\{[^|}]*(?:\|([^}]*))?\}\}", v.strip())
    if not m:
        return v.strip()
    return "de la línea" if m.group(1) is None else m.group(1).strip()


def _pieza(texto: str) -> dict:
    """Lo que hace una pieza propia: con qué primitivas entra cada cosa, si lleva guion y qué forma tiene."""
    estilo = " ".join(re.findall(r"<style[^>]*>(.*?)</style>", texto, re.S | re.I))
    guion = "\n".join(re.findall(r"<script[^>]*>(.*?)</script>", texto, re.S | re.I))
    cuerpo = re.sub(r"<(style|script)[^>]*>.*?</\1>", "", texto, flags=re.S | re.I)
    cuerpo = re.sub(r"<!--.*?-->", "", cuerpo, flags=re.S)
    efectos, por, con, orden, salida, desde = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    for etiqueta in re.findall(r"<[a-zA-Z][^<>]*\bdata-(?:cuando|efecto|por|con|orden|sale|salida)\b[^<>]*>", cuerpo):
        at = dict(re.findall(r"\b(data-[\w-]+)\s*=\s*\"([^\"]*)\"", etiqueta))
        if {"data-efecto", "data-cuando", "data-con", "data-por"} & set(at):
            for e in (_valor_plantilla(at.get("data-efecto", "")) or "aparece").split():
                efectos[e] += 1
        if "data-sale" in at or "data-salida" in at:
            salida[_valor_plantilla(at.get("data-salida", "")) or "se va"] += 1
        for clave, cuenta in (("data-por", por), ("data-con", con), ("data-orden", orden), ("data-desde", desde)):
            valor = _valor_plantilla(at.get(clave, ""))
            for v in ([valor] if valor == "de la línea" else re.split(r"[\s,]+", valor)):
                if v:      # data-desde es un lado (izq, abajo, centro) o un valor de partida (una escala, un giro, un número)
                    cuenta["un valor" if clave == "data-desde" and (v == "de la línea" or re.fullmatch(r"-?[\d.,]+", v)) else v] += 1
    rasgos = set()
    centrada = bool(re.search(r"align-items:\s*center", estilo) and re.search(r"justify-content:\s*center", estilo))
    if "grid" in estilo and re.search(r"display:\s*grid", estilo):
        rasgos.add("rejilla")
    if re.search(r"flex-direction:\s*column", estilo):
        rasgos.add("columna centrada" if centrada else "columna")
    elif re.search(r"display:\s*flex", estilo):
        rasgos.add("fila")
    if len(re.findall(r"position:\s*absolute", estilo)) >= 4:
        rasgos.add("libre")
    if "<svg" in cuerpo:
        rasgos.add("svg")
    if efectos.get("dibuja") or "strokeDashoffset" in guion:
        rasgos.add("trazo")
    if "<img" in cuerpo or re.search(r"@(?:k\d|lugar-|ficha-|ilustracion-)", texto):
        rasgos.add("imagen")
    if "@ilustracion-" in texto:
        rasgos.add("ilustración")
    if "@textura-" in texto:
        rasgos.add("textura")
    if "{{" in texto:
        rasgos.add("plantilla")
    props, curvas = set(), set()
    if guion.strip():
        rasgos.add("guion")
        bucle = bool(re.search(r"\bfor\s*\(|\.forEach\(|\bwhile\s*\(", guion))
        if bucle and re.search(r"createElement|cloneNode|appendChild", guion):
            rasgos.add("conteo")
        elif (re.search(r"opacity:\s*0\s*\}\s*,\s*\{\s*opacity:\s*1", guion)
              and re.search(r"opacity:\s*1\s*\}\s*,\s*\{\s*opacity:\s*0", guion)):
            rasgos.add("relevo")
        props = set(re.findall(rf"\b({_PROPS})\s*:", guion))
        curvas = {c.split(".")[0].split("(")[0] for c in re.findall(r"ease:\s*[\"']([\w.()]+)", guion)}
        if "stagger" in guion:
            props.add("stagger")
    textos = len(re.findall(r">\s*(?:[^<>\s][^<>]*)?(?:\{\{|[A-Za-zÁÉÍÓÚÑáéíóúñ0-9]{2})[^<>]*<", cuerpo))
    rasgos.add("textos:" + ("3+" if textos >= 3 else str(max(1, textos))))
    rasgos |= {"efecto:" + e for e in efectos}
    ideas = [k for k in ("conteo", "relevo", "trazo", "rejilla") if k in rasgos]
    if not ideas and "columna centrada" in rasgos and not ({"svg", "imagen", "guion"} & rasgos):
        ideas = ["tarjeta"]
    d = {"rasgos": sorted(rasgos), "ideas": ideas, "efectos": dict(efectos), "lineas": texto.count("\n") + 1}
    for clave, cuenta in (("por", por), ("con", con), ("orden", orden), ("salida", salida), ("desde", desde)):
        if cuenta:
            d[clave] = dict(cuenta)
    if props or curvas:
        d["guion"] = {"anima": sorted(props), "curvas": sorted(curvas)}
    return d


def _efectos_js(texto: str) -> dict:
    """Los efectos que registra efectos.js (Doc.efecto("nombre", …)): nombre → qué propiedades anima. Esa lista
    es su firma: dos vídeos pueden llamar «dice» a su efecto y que uno cale como tinta y el otro se seleccione."""
    texto = re.sub(r"/\*.*?\*/|(?<![:\"'])//[^\n]*", "", texto, flags=re.S)
    cortes = list(re.finditer(r"""\b(?:efecto\(|efectos\[)\s*["']([\w-]+)["']""", texto))
    fuera: dict = {}
    for i, m in enumerate(cortes):
        cuerpo = texto[m.end(): cortes[i + 1].start() if i + 1 < len(cortes) else len(texto)]
        fuera[m.group(1)] = sorted(set(re.findall(rf"\b({_PROPS})\s*:", cuerpo)) | ({"desenfoque"} if "blur(" in cuerpo else set()))
    for nombre in re.findall(r"\befectos\.([A-Za-z_]\w*)\s*=", texto):
        fuera.setdefault(nombre, [])
    return fuera


# ───────────────────────────── catálogo de HyperFrames ─────────────────────────────

_FAMILIAS_HF = [   # familia, cómo se reconoce por el nombre y un par de ejemplos (la lista de reserva si la skill no trae índice)
    ("anotaciones a mano", r"^hw-|annotate|marker|underline|callout|scribble|highlight", "hw-underline, hw-callout-circle, vox-annotate"),
    ("contadores y cifras", r"count|number|wheel|odometer|ticker|\bstat", "count-up, number-wheel"),
    ("rótulos", r"^lt-|lower-third", "lt-side-rule, lt-clean-bar"),
    ("transiciones", r"^transitions?-|dissolve|warp|vortex|lens|light-leak|burn|iris|whip-pan|ripple|radial-split|cinematic-zoom|"
                     r"flash-through|thermal|wipe|parallax-(?:un)?zoom|shutter|^glitch$", "iris-reveal, sdf-iris, grid-pixelate-wipe"),
    ("gráficos y mapas", r"map|chart|flowchart|graph|^data-", "data-chart, chart-story, world-map"),
    ("fondos", r"aurora|background|^bg-|gradient|drift|particles|liquid-background", "aurora, aurora-drift"),
    ("entradas de texto", r"text|word|caption|title|headline|kinetic|typewriter|shimmer|morph|rise", "per-word-rise, typewriter, morph-text"),
    ("código e interfaces", r"^code-|terminal|follow|post|notification|spotify|instagram|tiktok|reddit|^ui-|-card$", "code-typing, x-post"),
    ("vidrio y efectos 3D", r"^vfx-|liquid-glass|shatter|portal|magnetic|3d", "vfx-shatter, vfx-portal"),
    ("texturas y acabados", r"grain|overlay|scanline|crt|vhs|glitch|noise|vignette|chromatic|halftone|dust", "grain-overlay"),
    ("marca y cierre", r"logo|outro|intro", "logo-outro"),
]


def _catalogo() -> tuple[dict, str]:
    """Las familias del catálogo de HyperFrames: {familia: [elementos]} y de dónde salen. Manda el catálogo que
    guarda scripts/registro.py en la carpeta del usuario (registro/catalogo.json: sus familias son las etiquetas con
    ocho elementos o más, como en `registro.py familias`); si aún no se ha bajado, un índice que traiga la skill en
    assets/ y, si tampoco, una lista corta de reserva."""
    familias: dict = {}
    items = (leer_json(home_skill() / "registro" / "catalogo.json", {}) or {}).get("items") or []
    for x in items:
        if isinstance(x, dict) and x.get("name"):
            for etiqueta in x.get("tags") or []:
                familias.setdefault(str(etiqueta), []).append(str(x["name"]))
    familias = dict(sorted(((f, xs) for f, xs in familias.items() if len(xs) >= 8), key=lambda kv: (-len(kv[1]), kv[0])))
    if familias:
        return familias, "registro de HyperFrames (scripts/registro.py)"
    for ruta in sorted((SKILL_DIR / "assets").glob("*.json")):
        n = ruta.name.lower()
        if "catalogo" not in n or not ("hf" in n or "hyperframes" in n or "componentes" in n):
            continue
        datos = leer_json(ruta, None)
        if isinstance(datos, dict) and isinstance(datos.get("familias"), dict):
            for fam, cosas in datos["familias"].items():
                nombres = cosas if isinstance(cosas, list) else (cosas.get("componentes") or cosas.get("items") or [])
                familias[fam] = [x if isinstance(x, str) else str(x.get("nombre") or x.get("name") or x.get("id") or "")
                                 for x in nombres]
        else:
            listas = [datos] if isinstance(datos, list) else [v for v in (datos or {}).values() if isinstance(v, list)]
            for item in (i for lista in listas for i in lista if isinstance(i, dict)):
                nombre = item.get("nombre") or item.get("name") or item.get("id")
                fam = (item.get("familia") or item.get("family") or item.get("categoria") or item.get("category")
                       or item.get("grupo") or (item.get("tags") or item.get("etiquetas") or [None])[0])
                if nombre and fam:
                    familias.setdefault(str(fam), []).append(str(nombre))
        if familias:
            return familias, f"assets/{ruta.name}"
    return {fam: [e.strip() for e in ejemplos.split(",")] for fam, _, ejemplos in _FAMILIAS_HF}, "lista interna de variedad.py"


def _familias_hf(nombre: str, familias: dict) -> list[str]:
    """Las familias de un elemento del catálogo: las del catálogo si lo conoce; si no, la que diga su nombre."""
    suyas = [fam for fam, cosas in familias.items() if nombre in cosas]
    if suyas:
        return suyas
    return [next((fam for fam, patron, _ in _FAMILIAS_HF if re.search(patron, nombre.lower())), "otros")]


# ───────────────────────────── la huella ─────────────────────────────

_CAMARA = [("acercamiento", r"push(?:es|ing)?[- ]in|pushing in|dolly[- ]in|zoom(?:s|ing)?[- ]in"),
           ("retroceso", r"pull(?:s|ing)?[- ]?(?:back|out)|dolly[- ]out"),
           ("travelling", r"tracking|travell?ing|lateral|slid(?:e|es|ing)\b|glid(?:e|es|ing)\b"),
           ("órbita", r"\borbit"), ("grúa", r"\bcrane|descending|ascending"), ("tilt", r"\btilt"), ("paneo", r"\bpan(?:s|ning)?\b"),
           ("cambio de foco", r"rack focus"), ("cámara en mano", r"handheld"),
           ("cenital", r"top[- ]down|overhead|bird'?s[- ]eye|from above"), ("contrapicado", r"low angle"),
           ("picado", r"high angle|high view"), ("fija", r"locked[- ]off|static (?:camera|shot)|fixed camera")]
_TAMANOS = [("general", r"\bwide\b|establishing|panoram"), ("medio", r"\bmedium\b"), ("primer plano", r"close[- ]up"),
            ("macro", r"\bmacro\b")]


def _orden(c: Counter | dict, tope: int | None = None) -> dict:
    return dict(sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:tope])


def huella(proy: Path) -> tuple[dict, list[str]]:
    """La huella de estilo de un proyecto y los avisos de lo que no se pudo leer."""
    serie = _serie()
    avisos: list[str] = []
    plan = _leer_plan(proy / "plan.txt")
    if not plan["existe"]:
        avisos.append("no hay plan.txt: la huella sale solo de estilo.css, piezas/ y fuentes/")
    css = _lee(proy / "estilo.css")
    piezas_txt = {p.stem: _lee(p) for p in sorted((proy / "piezas").glob("*.html"))} if (proy / "piezas").is_dir() else {}
    planos = plan["planos"]

    # ── paleta
    est = plan["estilo"]
    roles, heredados = {}, []
    for rol in ROLES_COLOR:
        c = _hex(est.get(rol, ""))
        if rol in est and not c:
            continue                                        # «transparent»: ese material no existe en este vídeo
        if not c:
            heredados.append(rol)
        roles[rol] = c or _hex(serie["estilo"].get(rol, ""))
    cuenta = _colores(css)
    for t in piezas_txt.values():
        cuenta.update(_colores(t))
    lab_b = [_oklab(roles[r])[2] for r in ("fondo", "tinta", "papel") if roles.get(r) and r not in heredados] or \
            [_oklab(roles[r])[2] for r in ("fondo", "tinta") if roles.get(r)]
    media_b = sum(lab_b) / len(lab_b) if lab_b else 0.0
    luz = _oklab(roles["fondo"])[0] if roles.get("fondo") else 0.0
    paleta = {"roles": roles, "heredados": heredados, "css": [[c, n, _nombre_color(c), *_hsl(c)] for c, n in _orden(cuenta, 8).items()],
              "esquema": "oscuro" if luz < 0.45 else ("claro" if luz > 0.70 else "medio"),
              "temperatura": "cálida" if media_b > 0.012 else ("fría" if media_b < -0.004 else "neutra"),
              "acento": _nombre_color(roles.get("acento")),
              "colores": {r: [_nombre_color(c), *_hsl(c)] for r, c in roles.items() if c}}
    acabado = {k: est[k] for k in ("tinte", "tinte_fuerza", "grano", "foto_filtro", "etalonaje") if k in est}
    if acabado:
        paleta["acabado"] = acabado

    # ── tipografía
    veces_css, genericas = _letras_css(css)
    for t in piezas_txt.values():
        v, g = _letras_css(" ".join(re.findall(r"<style[^>]*>(.*?)</style>", t, re.S | re.I)))
        veces_css.update(v)
        for k, val in g.items():
            genericas.setdefault(k, val)
    pesos: Counter = Counter()
    papeles, letra_heredada, efectiva = {}, [], {}
    for rol, w in ROLES_LETRA.items():
        clave = "f_" + rol
        fam, gen = _pila(est.get(clave) or serie["estilo"].get(clave, ""))
        if not fam:
            continue
        efectiva[rol] = fam
        if clave in est:
            papeles[rol] = fam
        else:
            letra_heredada.append(rol)
        pesos[_raiz(fam)] += w * (1.0 if clave in est else 0.3)
        if gen:
            genericas.setdefault(_raiz(fam), gen)
    for fam, n in veces_css.items():
        pesos[_raiz(fam)] += min(3.0, 0.4 * n)
    total = sum(pesos.values()) or 1.0
    familias = {f: {"clase": _clase_letra(f, genericas.get(f, "")), "peso": round(w / total, 3)} for f, w in _orden(pesos).items()}
    clases: Counter = Counter()
    for f, d in familias.items():
        clases[d["clase"]] += d["peso"]
    descargadas = sorted({c.get("familia", "") for c in (leer_json(proy / "fuentes" / "fuentes.json", []) or [])
                          if isinstance(c, dict)} - {""})
    tipografia = {"papeles": papeles, "heredados": letra_heredada, "familias": familias,
                  "clases": {k: round(v, 3) for k, v in _orden(clases).items()},
                  "pareja": [efectiva.get("titular", ""), efectiva.get("cuerpo", "")], "descargadas": descargadas}

    # ── superficie
    hay_tablero = any(p["tipo"] == "O" for p in planos)
    mundos_plan = plan["mundos"] or ([("corcho", {})] if hay_tablero else [])
    mundos: dict = {}
    materia: list[str] = []
    for nombre, at in mundos_plan:
        regla = re.search(r"\.mundo-" + re.escape(nombre) + r"\b[^{}]*\.suelo[^{}]*\{([^}]*)\}", css)
        cuerpo_regla = regla.group(1) if regla else ""
        fondo = at.get("fondo", "")
        if fondo.startswith("@textura-") or "@textura-" in cuerpo_regla:
            base = "textura generada"
        elif fondo:
            base = "imagen"
        elif regla:
            base = "pintada en CSS"
        elif nombre in serie["mundos"]:
            base = "de serie"
        else:
            base = "sin vestir"
        color = next(iter(_colores(cuerpo_regla)), None) if regla else None
        if not color and base == "de serie":
            color = serie["mundos"].get(nombre)
        m = mundos.setdefault(nombre, {"capitulos": 0, "base": base, "color": color, "opciones": []})
        m["capitulos"] += 1
        opciones = [f"{k}={at[k]}" for k in ("chinchetas", "hilos", "atrezo", "piezas") if k in at] + (["rotulo"] if at.get("rotulo") else [])
        m["opciones"] = sorted(set(m["opciones"]) | set(opciones))
        materia += _MATERIA_MUNDO[nombre] if base == "de serie" and nombre in _MATERIA_MUNDO else [_normal(nombre)]
    for tid, desc in plan["texturas"].items():
        materia += [_normal(tid)] + _palabras(desc)
    principal = max(mundos, key=lambda k: mundos[k]["capitulos"]) if mundos else ""
    color_sup = mundos[principal]["color"] if principal else None
    luz_sup = _oklab(color_sup)[0] if color_sup else None
    superficie = {"mundos": mundos, "principal": principal, "color": color_sup,
                  "tono": "" if luz_sup is None else ("oscura" if luz_sup < 0.45 else ("clara" if luz_sup > 0.70 else "media")),
                  "texturas": plan["texturas"], "materia": sorted(set(materia))}

    # ── look de Higgsfield
    atajo = plan["look"].strip().lower() if plan["look"].strip().lower() in serie["looks"] else ("" if plan["look"].strip() else "3d")
    look = {"propio": not atajo, "atajo": atajo, "texto": serie["looks"][atajo] if atajo else plan["look"].strip()}

    # ── planos, piezas, movimiento, recursos
    tipos: Counter = Counter(p["tipo"] for p in planos)
    de_serie, capas, usos = Counter(), Counter(), Counter()
    comp_h, capas_hf = Counter(), Counter()
    mov_foto, zoom, tamanos, camara = Counter(), Counter(), Counter(), Counter()
    inclina = punch = sobre_metraje = 0
    generados: dict = {"vídeo": set(), "foto": set()}
    reutilizados = archivo = 0
    for p in planos:
        t, sub, campos = p["tipo"], p["sub"], p["campos"]
        if p["pieza"]:
            usos[p["pieza"]] += 1
        elif t == "O":
            de_serie["O " + (sub or "?")] += 1
        elif t == "T":
            de_serie["T " + (sub or "?")] += 1
        elif t == "H":
            comp_h[sub or "?"] += 1
        elif t not in ("V", "F", "A", "G"):
            de_serie[t] += 1
        for capa in serie["capas"]:
            capas[capa] += len(campos.get(capa, []))
        sobre_metraje += any(f.strip().lower() in ("sigue", "vivo", "anterior") for f in campos.get("fondo", []))
        for v in campos.get("hf", []):
            capas_hf[Path(v.split()[0]).stem if v.split() else "?"] += 1
        for v in campos.get("mov", []):
            mov_foto[v] += 1
        for v in campos.get("zoom", []):
            zoom[v.split()[0] if t == "O" and v.split() else "mapa"] += 1
        inclina += len(campos.get("inclina", []))
        punch += len(campos.get("punch", []))
        # de dónde sale la imagen
        resto = p["arg"].split(None, 1)[1] if t == "O" and " " in p["arg"] else ("" if t == "O" else p["arg"])
        if t == "A":
            archivo += 1
        elif t in ("V", "F") or (t == "O" and sub == "foto"):
            if resto.startswith("@archivo/"):
                archivo += 1
            elif resto.startswith("@"):
                reutilizados += 1
            else:
                desc = p["pos"][0] if p["pos"] else ""
                generados["vídeo" if t == "V" else "foto"].add((resto, desc))
                if t in ("V", "F"):
                    bajo = desc.lower()
                    for nombre, patron in _CAMARA:
                        camara[nombre] += bool(re.search(patron, bajo))
                    for nombre, patron in _TAMANOS:
                        tamanos[nombre] += bool(re.search(patron, bajo))
    camara, tamanos = +camara, +tamanos
    propias: dict = {}
    cuentas = {k: Counter() for k in ("efectos", "por", "con", "orden", "salida", "desde")}
    entradas = cuentas["efectos"]
    anima, curvas = set(), set()
    ideas: Counter = Counter()
    for nombre in sorted(set(usos) | set(piezas_txt)):
        if nombre not in piezas_txt:
            avisos.append(f"el plan usa piezas/{nombre}.html y no está en el proyecto")
            continue
        d = _pieza(piezas_txt[nombre])
        d["usos"] = usos.get(nombre, 0)
        d["modo"] = sorted({"pantalla" if p["tipo"] == "G" else "tablero" for p in planos if p["pieza"] == nombre}) or ["sin usar"]
        propias[nombre] = d
        if not d["usos"]:
            continue
        for clave, cuenta in cuentas.items():
            for e, n in d.get(clave, {}).items():
                cuenta[e] += n * d["usos"]
        anima |= set(d.get("guion", {}).get("anima", []))
        curvas |= set(d.get("guion", {}).get("curvas", []))
        for i in d["ideas"]:
            ideas[i] += 1
    # el texto que acompaña a la voz sobre el metraje (dice:, T dice) entra con el efecto «dice», palabra a palabra
    n_dice = capas.get("dice", 0) + de_serie.get("T dice", 0)
    if n_dice:
        entradas["dice"] += n_dice
        cuentas["por"]["palabra"] += n_dice
        cuentas["con"]["voz"] += n_dice
    n_serie_texto = (sum(n for k, n in de_serie.items() if k not in ("O vuelve", "O vista", "T dice"))
                     + sum(n for k, n in capas.items() if k not in ("credito", "dice")))
    if n_serie_texto:
        entradas["de serie"] = n_serie_texto
    # los efectos de este vídeo (efectos.js): sus nombres, qué anima cada uno y cuáles sustituyen a uno de serie
    efectos_txt = _lee(proy / "efectos.js")
    firmas = _efectos_js(efectos_txt)
    efectos_propios = sorted(set(firmas) | {e for e in entradas if e not in serie["efectos"] and e not in ("de serie", "de la línea")})
    # lo que no genera Higgsfield: imágenes reales, logos y sonidos bajados al proyecto (scripts/recursos.py)
    todo = _lee(proy / "plan.txt") + css + " ".join(piezas_txt.values())
    imagen = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".tif", ".tiff", ".avif"}

    def nombres_en(carpeta: Path) -> list[str]:
        return sorted({p.stem for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() in imagen}) if carpeta.is_dir() else []
    reales = [n for n in nombres_en(proy / "archivo") if re.search(rf"@(?:archivo/)?{re.escape(n)}\b", todo)]
    logos = [n for n in nombres_en(proy / "archivo" / "logos") if re.search(rf"logos?\s*[/:]\s*{re.escape(n)}\b", todo)]
    sonidos = sorted(p.stem for p in (proy / "sfx").glob("*.wav")) if (proy / "sfx").is_dir() else []
    fuentes_reales: dict = {"imágenes": Counter(), "logos": Counter()}       # de dónde salen (archivo/creditos.json), solo lo usado
    for c in leer_json(proy / "archivo" / "creditos.json", []) or []:
        if not isinstance(c, dict):
            continue
        nombre, es_logo = Path(str(c.get("archivo", ""))).stem, c.get("tipo") == "logo"
        if nombre in (logos if es_logo else reales):
            fuentes_reales["logos" if es_logo else "imágenes"][str(c.get("fuente") or c.get("servicio") or "sin apuntar")] += 1
    hf_dir = proy / "hf"
    instalados = sorted({p.stem for p in hf_dir.rglob("*.html") if p.stem.lower() != "index"}) if hf_dir.is_dir() else []
    if hf_dir.is_dir() and not instalados:
        instalados = sorted(p.name for p in hf_dir.iterdir() if p.is_dir())
    familias_hf, _ = _catalogo()
    componentes = sorted(set(instalados) | set(comp_h) | set(capas_hf))
    total_planos = len(planos) or 1
    grupos = {"vídeo": tipos["V"], "foto": tipos["F"], "archivo real": tipos["A"],
              "tablero": sum(1 for p in planos if p["tipo"] == "O" and not p["pieza"]),
              "gráficos": sum(n for t, n in tipos.items() if t not in ("V", "F", "A", "O", "G", "H")),
              "propias": sum(usos.values()), "catálogo": tipos["H"]}
    musica = leer_json(proy / "musica" / "musica.json", None)
    h = {
        "v": VERSION,
        "titulo": plan["titulo"] or proy.name,
        "planos": {"total": len(planos), "capitulos": plan["capitulos"], "tipos": _orden(tipos),
                   "reparto": {k: round(n / total_planos, 2) for k, n in grupos.items() if n}},
        "paleta": paleta,
        "tipografia": tipografia,
        "superficie": superficie,
        "look": look,
        "piezas": {"serie": _orden(de_serie), "capas": _orden(+capas), "propias": propias, "ideas": _orden(ideas),
                   "ilustraciones": len(plan["ilustraciones"]), "sobre_el_metraje": sobre_metraje},
        "movimiento": {"entradas": _orden(entradas), "por": _orden(cuentas["por"]), "con": _orden(cuentas["con"]),
                       "orden": _orden(cuentas["orden"]), "salida": _orden(cuentas["salida"]), "desde": _orden(cuentas["desde"]),
                       "guiones": {"n": sum(1 for d in propias.values() if "guion" in d["rasgos"] and d["usos"]),
                                   "anima": sorted(anima), "curvas": sorted(curvas)},
                       "camara": {"metraje": _orden(camara), "tamaños": _orden(tamanos), "foto": _orden(mov_foto),
                                  "tablero": {"zoom": _orden(zoom), "inclina": inclina, "punch": punch,
                                              "piezas": "caen" if any(at.get("piezas") == "caen" for _, at in mundos_plan) else "puestas"}}},
        "transiciones": _orden(plan["transiciones"]),
        "catalogo": {"componentes": componentes, "familias": _orden(Counter(f for c in componentes for f in _familias_hf(c, familias_hf))),
                     "planos_H": _orden(comp_h), "capas_hf": _orden(capas_hf)},
        "efectos_propios": {"archivo": bool(efectos_txt.strip()), "nombres": efectos_propios, "anima": firmas,
                            "sustituye": sorted(e for e in firmas if e in serie["efectos"]),
                            "sin_usar": sorted(e for e in firmas if e not in entradas),
                            "lineas": efectos_txt.count("\n") + 1 if efectos_txt.strip() else 0},
        "recursos": {"higgsfield": {"vídeo": len(generados["vídeo"]), "foto": len(generados["foto"]),
                                    "ilustraciones": len(plan["ilustraciones"]), "texturas": len(plan["texturas"]),
                                    "personajes": plan["personajes"], "lugares": plan["lugares"]},
                     "reutilizados": reutilizados, "archivo_real": {"planos": archivo, "imagenes": reales},
                     "logos": logos, "fuentes_reales": {k: _orden(v) for k, v in fuentes_reales.items() if v},
                     "sonidos_propios": sonidos},
        "musica": ({k: musica.get(k) for k in ("titulo", "artista", "genero") if musica.get(k)} if isinstance(musica, dict)
                   else ({"archivo": "musica.mp3"} if (proy / "musica" / "musica.mp3").exists() else {})),
    }
    return h, avisos


# ───────────────────────────── el parecido, eje por eje ─────────────────────────────

def _inter(a: dict, b: dict) -> float | None:
    """Parecido de dos repartos (cuánto se solapan sus porcentajes). None si los dos están vacíos."""
    sa, sb = sum(a.values()), sum(b.values())
    if not sa and not sb:
        return None
    if not sa or not sb:
        return 0.0
    return sum(min(a.get(k, 0) / sa, b.get(k, 0) / sb) for k in set(a) | set(b))


def _jac(a, b, peso=None) -> float | None:
    """Parte común de dos conjuntos (con «peso», cada elemento cuenta lo que diga). None si los dos están vacíos."""
    a, b = set(a), set(b)
    if not a and not b:
        return None
    w = peso or (lambda k: 1.0)
    return sum(w(k) for k in a & b) / sum(w(k) for k in a | b)


def _media(partes: list) -> float | None:
    partes = [(w, v) for w, v in partes if v is not None]
    den = sum(w for w, _ in partes)
    return sum(w * v for w, v in partes) / den if den else None


def _nube(p: dict) -> dict:
    nube: Counter = Counter()
    for rol, c in p["roles"].items():
        if c and rol not in p.get("heredados", []):
            nube[c] += ROLES_COLOR[rol] * _viveza(c)
    total = sum(x[1] for x in p.get("css", [])) or 1
    for c, n, *_ in p.get("css", []):
        nube[c] += 4.0 * n / total * _viveza(c)
    return nube


def _sim_paleta(a: dict, b: dict, tb: str) -> tuple:
    pa, pb = a["paleta"], b["paleta"]
    num = den = 0.0
    detalle = {}
    for rol, w in ROLES_COLOR.items():
        ca, cb = pa["roles"].get(rol), pb["roles"].get(rol)
        heredan = (rol in pa["heredados"]) + (rol in pb["heredados"])
        if not ca or not cb:
            continue
        detalle[rol] = _cerca(ca, cb)
        if heredan == 2:
            continue                                        # ninguno lo ha decidido: no dice nada del estilo
        w *= (0.5 if heredan else 1.0) * (_viveza(ca) + _viveza(cb)) / 2
        num += w * detalle[rol]
        den += w
    na, nb = _nube(pa), _nube(pb)
    nube = None
    if na and nb:
        ida = sum(w * max(_cerca(c, d) for d in nb) for c, w in na.items()) / sum(na.values())
        vuelta = sum(w * max(_cerca(c, d) for d in na) for c, w in nb.items()) / sum(nb.values())
        nube = (ida + vuelta) / 2
    total = _media([(0.6, num / den if den else None), (0.4, nube)])
    fr = []
    ra, rb = pa["roles"], pb["roles"]
    if detalle.get("acento", 0) >= 0.6:
        fr.append(f"el acento ({_nombre_color(ra['acento'])} {ra['acento']}) es "
                  + (f"el mismo de {_q(tb)}" if ra["acento"] == rb["acento"] else f"casi el de {_q(tb)} ({rb['acento']})"))
    elif ra.get("acento") and _matiz(ra["acento"]) == _matiz(rb.get("acento")):
        fr.append(f"el acento vuelve a ser {_matiz(ra['acento'])}, como en {_q(tb)}")
    if pa["esquema"] == pb["esquema"] and detalle.get("fondo", 0) >= 0.7:
        fr.append(f"fondo {pa['esquema']} ({_nombre_color(ra['fondo'])} {ra['fondo']}), como en {_q(tb)}")
    if "papel" not in pa["heredados"] + pb["heredados"] and detalle.get("papel", 0) >= 0.7:
        fr.append(f"el mismo material claro para las piezas ({_nombre_color(ra['papel'])} {ra['papel']} / {rb['papel']}) que {_q(tb)}")
    if detalle.get("marca", 0) >= 0.4 and _matiz(ra.get("marca")) == _matiz(rb.get("marca")) and not (
            "marca" in pa["heredados"] and "marca" in pb["heredados"]):
        fr.append(f"las anotaciones vuelven a ser en {_matiz(ra['marca'])}, como en {_q(tb)}")
    return total, fr


def _sim_tipografia(a: dict, b: dict, tb: str) -> tuple:
    ta, tb_ = a["tipografia"], b["tipografia"]
    fa = {f: d["peso"] for f, d in ta["familias"].items()}
    fb = {f: d["peso"] for f, d in tb_["familias"].items()}
    den = sum(max(fa.get(k, 0), fb.get(k, 0)) for k in set(fa) | set(fb))
    familias = sum(min(fa.get(k, 0), fb.get(k, 0)) for k in set(fa) | set(fb)) / den if den else None
    clases = _inter(ta["clases"], tb_["clases"])
    total = _media([(0.65, familias), (0.35, clases)])
    fr = []
    pa, pb = [_raiz(x) for x in ta["pareja"]], [_raiz(x) for x in tb_["pareja"]]
    comunes = [f for f in fa if f in fb and min(fa[f], fb[f]) >= 0.08]
    if pa == pb and all(pa):
        fr.append(f"misma pareja tipográfica que {_q(tb)} ({' + '.join(dict.fromkeys(ta['pareja']))})")
    elif pa[0] and pa[0] == pb[0]:
        fr.append(f"el mismo titular que {_q(tb)} ({ta['pareja'][0]})")
    elif comunes:
        fr.append(f"comparte letra con {_q(tb)}: {_lista(comunes, 3)}")
    ca = next(iter(ta["clases"]), "")
    if ca and ca == next(iter(tb_["clases"]), "") and min(ta["clases"][ca], tb_["clases"][ca]) >= 0.6:
        fr.append(f"casi todo en {ca}, como en {_q(tb)}")
    return total, fr


def _banderas(s: dict) -> dict:
    m = s["mundos"].get(s["principal"], {})
    op = dict(o.split("=", 1) if "=" in o else (o, "sí") for o in m.get("opciones", []))
    return {"chinchetas": op.get("chinchetas", "sí"), "hilos": op.get("hilos", "sí"), "atrezo": op.get("atrezo", "sí"),
            "piezas": op.get("piezas", "puestas"), "rotulo": op.get("rotulo", "no"), "base": m.get("base", "")}


def _sim_superficie(a: dict, b: dict, tb: str) -> tuple:
    sa, sb = a["superficie"], b["superficie"]
    if not sa["mundos"] and not sb["mundos"]:
        return None, []
    if not sa["mundos"] or not sb["mundos"]:
        return 0.0, []
    ba, bb = _banderas(sa), _banderas(sb)
    montaje = sum(ba[k] == bb[k] for k in ba) / len(ba)
    materia = _jac(sa["materia"], sb["materia"])
    color = _cerca(sa["color"], sb["color"])
    total = _media([(0.5, materia), (0.3, color), (0.2, montaje)])
    fr = []
    if ba["base"] == "de serie" and bb["base"] == "de serie" and sa["principal"] == sb["principal"]:
        fr.append(f"el mismo mundo de serie ({_q(sa['principal'])}) que {_q(tb)}")
    elif materia == 1.0 and montaje == 1.0 and sa["color"] == sb["color"]:
        fr.append(f"la misma superficie que {_q(tb)}: mundo {_q(sa['principal'])}"
                  + (f", texturas {_lista(list(sa['texturas']), 4)}" if sa["texturas"] else ""))
    else:
        comunes = sorted(set(sa["materia"]) & set(sb["materia"]))
        if len(comunes) >= 3:
            fr.append(f"materiales en común con {_q(tb)}: {_lista(comunes, 5)}")
        if color is not None and color >= 0.5 and sa["tono"] == sb["tono"]:
            fr.append(f"superficie {sa['tono']} y del mismo color ({_nombre_color(sa['color'])} {sa['color']} / {sb['color']}) que {_q(tb)}")
        if montaje == 1.0:
            limpio = ba["chinchetas"] == ba["hilos"] == ba["atrezo"] == "no"
            fr.append(f"el tablero se monta igual que en {_q(tb)} ({ba['base']}; " + ("sin chinchetas, hilos ni atrezo" if limpio else "con las mismas opciones") + ")")
    return total, fr


def _rasgos(d: dict) -> set:
    return set(d["rasgos"]) | {"modo:" + m for m in d.get("modo", [])}


def _peso_rasgo(k: str) -> float:
    return _PESO_RASGO.get(k, 1.0)


def _sim_piezas(a: dict, b: dict, tb: str) -> tuple:
    pa, pb = a["piezas"], b["piezas"]
    fr = []
    # las de serie (con las capas sobre el metraje): qué reparto hace cada vídeo de las mismas piezas
    def de_serie(h: dict) -> tuple[Counter, int]:
        planos = Counter(h["piezas"]["serie"]) + Counter({"H " + k: n for k, n in h["catalogo"]["planos_H"].items()})
        return planos + Counter({"capa " + k: n for k, n in h["piezas"]["capas"].items()}), sum(planos.values())
    (sa, na), (sb, nb) = de_serie(a), de_serie(b)
    serie = _inter(sa, sb)
    # las propias: cada pieza busca en el otro vídeo la que más se le parece por su forma
    ua = {n: d for n, d in pa["propias"].items() if d.get("usos")}
    ub = {n: d for n, d in pb["propias"].items() if d.get("usos")}
    propias = None
    if ua or ub:
        if not ua or not ub:
            propias = 0.0
        else:
            def lado(x: dict, y: dict) -> float:
                return (sum(d["usos"] * max((_jac(_rasgos(d), _rasgos(e), _peso_rasgo) or 0.0) for e in y.values()) for d in x.values())
                        / sum(d["usos"] for d in x.values()))
            propias = (lado(ua, ub) + lado(ub, ua)) / 2
    # las ideas que vuelven: una pieza de aquí y otra de allí hechas con el mismo recurso
    parejas = sorted(((_jac(_rasgos(d), _rasgos(e), _peso_rasgo) or 0.0, _peso_rasgo(idea), idea, n, m)
                      for n, d in ua.items() for m, e in ub.items() for idea in d["ideas"] if idea in e["ideas"]), reverse=True)
    # cuánto del vídeo son piezas propias: si casi todo lo es, las de serie cuentan poco, y al revés
    qa = sum(d["usos"] for d in ua.values()) / max(1, na + sum(d["usos"] for d in ua.values()))
    qb = sum(d["usos"] for d in ub.values()) / max(1, nb + sum(d["usos"] for d in ub.values()))
    q = (qa + qb) / 2
    piezas = _media([(1 - q, serie), (q, propias)])
    reparto = _inter(a["planos"]["reparto"], b["planos"]["reparto"])
    total = _media([(0.75, piezas), (0.25, reparto)])
    dichas: set = set()
    for cerca, _, idea, n, cual in parejas:
        if cerca >= 0.3 and idea not in dichas and n not in dichas and len(dichas) < 6:
            dichas |= {idea, n}
            fr.append(f"la pieza {_q(n)} repite una idea de {_q(cual)} ({_q(tb)}): {_IDEA[idea]}")
    if not ua and not ub and serie is not None:
        fr.append(f"ninguno de los dos tiene piezas propias: todo sale de las de serie, como en {_q(tb)}")
    if serie is not None and serie >= 0.6 and q < 0.6:
        comunes = [k for k, _ in sa.most_common() if k in sb and not k.startswith("capa ")][:4]
        if comunes:
            fr.append(f"el mismo reparto de piezas de serie que {_q(tb)} ({_lista(comunes)})")
    return total, fr


def _firmado(h: dict, nombre: str) -> str:
    """Un efecto propio, con lo que anima: el «dice» de un vídeo (tinta que cala) no es el «dice» de otro (una
    selección que se retira), aunque se llamen igual."""
    firmas = h["efectos_propios"].get("anima", {})
    return f"{nombre} [{'+'.join(firmas[nombre]) or 'propio'}]" if nombre in firmas else nombre


def _firmadas(h: dict) -> dict:
    return {_firmado(h, k): n for k, n in h["movimiento"]["entradas"].items()}


def _dominante(h: dict) -> tuple[str, str, float]:
    """El efecto con el que más texto entra (sin contar las animaciones de serie de las piezas): su clave (con
    firma si es propio), su nombre y qué parte de las entradas se lleva."""
    propios = {k: n for k, n in _firmadas(h).items() if k != "de serie"}
    if not propios:
        return "", "", 0.0
    k = max(propios, key=lambda x: (propios[x], x))
    return k, k.split(" [")[0], propios[k] / sum(propios.values())


def _sim_movimiento(a: dict, b: dict, tb: str) -> tuple:
    ma, mb = a["movimiento"], b["movimiento"]
    entradas = _inter(_firmadas(a), _firmadas(b))
    ga = {"anima:" + x for x in ma["guiones"]["anima"]} | {"curva:" + x for x in ma["guiones"]["curvas"]}
    gb = {"anima:" + x for x in mb["guiones"]["anima"]} | {"curva:" + x for x in mb["guiones"]["curvas"]}
    guiones = _jac(ga, gb)
    ca, cb = ma["camara"], mb["camara"]
    ta = {"piezas " + ca["tablero"]["piezas"]} | {"zoom " + z for z in ca["tablero"]["zoom"]} | ({"inclina"} if ca["tablero"]["inclina"] else set()) | ({"punch"} if ca["tablero"]["punch"] else set())
    tb2 = {"piezas " + cb["tablero"]["piezas"]} | {"zoom " + z for z in cb["tablero"]["zoom"]} | ({"inclina"} if cb["tablero"]["inclina"] else set()) | ({"punch"} if cb["tablero"]["punch"] else set())
    hay_tablero = a["planos"]["tipos"].get("O") and b["planos"]["tipos"].get("O")
    camara = _media([(0.5, _inter(ca["metraje"], cb["metraje"])), (0.2, _inter(ca["tamaños"], cb["tamaños"])),
                     (0.15, _inter(ca["foto"], cb["foto"])), (0.15, _jac(ta, tb2) if hay_tablero else None)])
    def extras(h: dict) -> set:      # lo que no es de serie: efectos propios, catálogo y las formas de repartir el texto
        m = h["movimiento"]
        return ({_firmado(h, n) for n in h["efectos_propios"]["nombres"]} | set(h["catalogo"]["componentes"])
                | {f"{clave}:{k}" for clave in ("por", "con", "orden", "salida", "desde") for k in m.get(clave, {})})
    total = _media([(0.45, entradas), (0.15, guiones), (0.25, camara), (0.15, _jac(extras(a), extras(b)))])
    fr = []
    ka, da, xa = _dominante(a)
    kb, _, xb = _dominante(b)
    if ka and ka == kb:
        fr.append(f"el efecto con el que más texto entra vuelve a ser {_q(da)} ({_pc(xa)} aquí, {_pc(xb)} en {_q(tb)})")
    gemelos = [(n, m) for n, pa in a["efectos_propios"].get("anima", {}).items()
               for m, pb in b["efectos_propios"].get("anima", {}).items() if pa and pa == pb]
    if gemelos:
        n, m = gemelos[0]
        fr.append(f"el efecto propio {_q(n)} anima lo mismo que {_q(m)} de {_q(tb)} ({_lista(a['efectos_propios']['anima'][n], 5)})")
    sa, sb = sum(ma["entradas"].values()), sum(mb["entradas"].values())
    if sa and sb and min(ma["entradas"].get("de serie", 0) / sa, mb["entradas"].get("de serie", 0) / sb) >= 0.6:
        fr.append(f"casi todo el texto entra con la animación de serie ({_pc(ma['entradas']['de serie'] / sa)} aquí, {_pc(mb['entradas']['de serie'] / sb)} en {_q(tb)})")
    comunes = [k for k in list(ca["metraje"])[:2] if k in list(cb["metraje"])[:2]]
    if comunes:
        fr.append(f"la cámara del metraje repite lo más usado en {_q(tb)}: {_lista(comunes)}")
    if ga and ga == gb:
        fr.append(f"los guiones de las piezas animan lo mismo que en {_q(tb)} ({_lista(sorted(ma['guiones']['anima']))})")
    return total, fr


def _firma(t: dict) -> dict:
    return {k: n for k, n in t.items() if k not in ("corte", "viaje")}


def _sim_transiciones(a: dict, b: dict, tb: str) -> tuple:
    ta, tb_ = a["transiciones"], b["transiciones"]
    if not ta and not tb_:
        return None, []
    fa, fb = _firma(ta), _firma(tb_)
    firma = 1.0 if not fa and not fb else (_inter(fa, fb) or 0.0)
    total = _media([(0.35, _inter(ta, tb_)), (0.65, firma)])
    fr = []
    if fa and set(fa) == set(fb):
        fr.append(f"las mismas transiciones con nombre que {_q(tb)} ({_lista(sorted(fa))})")
    elif not fa and not fb:
        fr.append(f"ninguna transición con nombre, como en {_q(tb)}: todo es corte seco y viaje de cámara")
    elif set(fa) & set(fb):
        fr.append(f"repite transición con {_q(tb)}: {_lista(sorted(set(fa) & set(fb)))}")
    return total, fr


def _sim_look(a: dict, b: dict, tb: str) -> tuple:
    la, lb = a["look"], b["look"]
    if la["atajo"] and la["atajo"] == lb["atajo"]:
        return 1.0, [f"el mismo look de serie ({_q(la['atajo'])}) que {_q(tb)}"]
    wa, wb = set(_palabras(la["texto"])), set(_palabras(lb["texto"]))
    if not wa or not wb:
        return None, []
    comunes = wa & wb
    total = 0.5 * len(comunes) / len(wa | wb) + 0.5 * len(comunes) / min(len(wa), len(wb))
    orden = list(dict.fromkeys(w for w in _palabras(la["texto"]) if w in comunes))
    if wa == wb:
        fr = [f"el mismo look que {_q(tb)}, palabra por palabra"]
    else:
        fr = [f"el look comparte palabras con el de {_q(tb)}: {', '.join(orden[:10])}" + ("…" if len(orden) > 10 else "")] if len(comunes) >= 4 else []
    return total, fr


_SIM = {"paleta": _sim_paleta, "tipografia": _sim_tipografia, "piezas": _sim_piezas, "superficie": _sim_superficie,
        "movimiento": _sim_movimiento, "look": _sim_look, "transiciones": _sim_transiciones}


def parecido(a: dict, b: dict, titulo_b: str = "") -> dict:
    """Parecido entre dos huellas: cada eje y el global, de 0 (nada que ver) a 1 (el mismo vídeo), y qué se repite."""
    ejes, frases = {}, {}
    for eje, f in _SIM.items():
        valor, fr = f(a, b, titulo_b or b.get("titulo", ""))
        ejes[eje] = None if valor is None else round(valor, 2)
        if fr:
            frases[eje] = fr
    con_dato = [(EJES[e], v) for e, v in ejes.items() if v is not None]
    total = sum(w * v for w, v in con_dato) / (sum(w for w, _ in con_dato) or 1.0)
    return {"global": round(total, 2), "ejes": ejes, "se_repite": frases}


def _nivel(x: float | None) -> str:
    return "" if x is None else ("alto" if x >= ALTO else ("medio" if x >= MEDIO else "bajo"))


def _costumbres(huellas: list[tuple[str, dict]], propia: dict | None = None) -> list[str]:
    """Lo que se repite en el conjunto de vídeos: las costumbres. Con «propia», solo las que este vídeo repite."""
    n = len(huellas)
    if not n:
        return []
    fuera = []

    def cuantos(valor_de, etiqueta, minimo=2):
        cuenta = Counter(v for v in (valor_de(h) for _, h in huellas) if v)
        mio = valor_de(propia) if propia else None
        for valor, k in cuenta.most_common():
            if k < max(minimo, math.ceil(0.6 * n)) and not (propia and valor == mio and k >= 1 and n == 1):
                continue
            if propia and valor != mio:
                continue
            donde = "los " + str(n) + " anteriores" if k == n and n > 1 else (f"{k} de los {n} anteriores" if n > 1 else _q(huellas[0][0]))
            fuera.append(etiqueta(valor) + (f", como en {donde}" if propia else f" en {k} de {n} vídeos"))

    cuantos(lambda h: h["paleta"]["esquema"], lambda v: f"fondo {v}")
    cuantos(lambda h: _matiz(h["paleta"]["roles"].get("acento")), lambda v: f"acento {v}")
    cuantos(lambda h: _matiz(h["paleta"]["roles"].get("marca")), lambda v: f"anotaciones en {v}")
    cuantos(lambda h: h["tipografia"]["familias"].get(_raiz(h["tipografia"]["pareja"][0]), {}).get("clase"), lambda v: f"titular en {v}")
    cuantos(lambda h: _dominante(h)[0], lambda v: f"{_q(v.split(' [')[0])} como efecto con el que más texto entra")
    cuantos(lambda h: "/".join(sorted(_firma(h["transiciones"]))) or "ninguna", lambda v: f"transición con nombre: {v}")
    cuantos(lambda h: h["superficie"]["tono"] and "superficie " + h["superficie"]["tono"], lambda v: v)
    ideas = Counter(i for _, h in huellas for i in h["piezas"]["ideas"])
    for idea, k in ideas.most_common():
        if k >= 2 and (not propia or idea in propia["piezas"]["ideas"]):
            fuera.append(f"una pieza con {_IDEA[idea]}" + ((f", como en los {n} anteriores" if k == n else f", como en {k} de los {n} anteriores")
                                                         if propia else f" en {k} de {n} vídeos"))
    if propia:
        clave, dom, parte = _dominante(propia)
        iguales = sum(1 for _, h in huellas if _dominante(h)[0] == clave) if clave else 0
        if clave and iguales:
            fuera = [f for f in fuera if "más texto entra" not in f]
            fuera.append(f"el {_pc(parte)} de las entradas de texto animadas son {_q(dom)}, el efecto más usado también en "
                         + (f"los {n} anteriores" if iguales == n and n > 1 else (f"{iguales} de los {n} anteriores" if n > 1 else _q(huellas[0][0]))))
    sin_usar = [nombre for nombre, clave in (("componentes del catálogo", "catalogo"), ("efectos propios", "efectos_propios"))
                if not any(h[clave]["componentes" if clave == "catalogo" else "nombres"] for h in [h for _, h in huellas] + ([propia] if propia else []))]
    if sin_usar:
        fuera.append(f"ningún vídeo ha usado todavía {' ni '.join(sin_usar)}" + (", y este tampoco" if propia else ""))
    return fuera


# ───────────────────────────── el registro: la memoria entre vídeos ─────────────────────────────

def _ruta_registro() -> Path:
    return home_skill() / "videos.json"


def _leer_registro() -> dict:
    r = leer_json(_ruta_registro(), None)
    if not isinstance(r, dict) or not isinstance(r.get("videos"), list):
        r = {"version": VERSION, "videos": []}
    return r


def _clave(proy) -> str:
    return os.path.normcase(str(Path(proy).resolve()))


def _entrada(reg: dict, proy: Path, crear: bool = False) -> dict | None:
    for v in reg["videos"]:
        if v.get("proyecto") and _clave(v["proyecto"]) == _clave(proy):
            return v
    if not crear:
        return None
    ids = {v.get("id") for v in reg["videos"]}
    base = _slug(proy.name) or "video"
    vid, i = base, 2
    while vid in ids:
        vid, i = f"{base}-{i}", i + 1
    v = {"id": vid, "titulo": "", "proyecto": str(proy.resolve()), "fecha": time.strftime("%Y-%m-%d")}
    reg["videos"].append(v)
    return v


def _titulo(proy: Path, dado: str = "", tema: str = "") -> str:
    """El título del vídeo: el que se pasa, el de plan.txt, el primer encabezado de guion.md, el tema o la carpeta."""
    if dado and dado.strip():
        return dado.strip()
    m = re.search(r'^@video\b.*?\btitulo="([^"]+)"', _lee(proy / "plan.txt"), re.M)
    if m:
        return m.group(1).strip()
    m = re.search(r"^#\s+(.+)$", _lee(proy / "guion.md"), re.M)
    if m:
        return m.group(1).strip()
    return (tema or "").strip() or proy.name


def _anteriores(reg: dict, proy: Path) -> list[tuple[str, dict]]:
    return [(v.get("titulo") or v.get("id", ""), v["huella"]) for v in reg["videos"]
            if isinstance(v.get("huella"), dict) and _clave(v.get("proyecto", "")) != _clave(proy)]


# ───────────────────────────── la carta ─────────────────────────────

def _efectos_dichos(h: dict) -> str:
    """Los efectos propios de un vídeo, en una frase: «dice» (sustituye al de serie; anima filter, opacity y scale), «tinta»…"""
    e = h["efectos_propios"]
    fuera = []
    for nombre in e["nombres"]:
        notas = (["sustituye al de serie"] if nombre in e.get("sustituye", []) else []) + \
                ([f"anima {_lista(e['anima'][nombre], 5)}"] if e.get("anima", {}).get(nombre) else [])
        fuera.append(_q(nombre) + (f" ({'; '.join(notas)})" if notas else ""))
    return ", ".join(fuera)


def _resumen(h: dict) -> dict:
    """Una línea por eje de lo que usó un vídeo: lo que se le enseña a quien dirige para que no lo repita."""
    p, t, s, pz, mv = h["paleta"], h["tipografia"], h["superficie"], h["piezas"], h["movimiento"]
    r = p["roles"]
    colores = [f"fondo {_nombre_color(r.get('fondo'))} {r.get('fondo')}"]
    if "papel" not in p["heredados"] and r.get("papel"):
        colores.append(f"piezas en {_nombre_color(r['papel'])} {r['papel']}")
    colores.append(f"acento {_nombre_color(r.get('acento'))} {r.get('acento')}")
    if r.get("marca"):
        colores.append(f"anotaciones en {_nombre_color(r['marca'])}" + (" (el rotulador de serie)" if "marca" in p["heredados"] else ""))
    letras = [f"{f} ({d['clase']}, {_pc(d['peso'])})" for f, d in list(t["familias"].items())[:3]]
    m = s["mundos"].get(s["principal"], {})
    sup = (f"mundo {_q(s['principal'])}, {m.get('base', '')}" + (f", {s['tono']}" if s["tono"] else "")
           + (f"; texturas: {_lista(list(s['texturas']), 4)}" if s["texturas"] else "")
           + (f"; {', '.join(m.get('opciones', []))}" if m.get("opciones") else "")) if s["principal"] else "sin tablero"
    serie = [f"{k} ×{n}" for k, n in list(pz["serie"].items())[:6]]
    propias = [f"{n} ×{d['usos']}" for n, d in pz["propias"].items() if d.get("usos")]
    total = sum(mv["entradas"].values()) or 1
    entradas = [f"{k} {_pc(n / total)}" for k, n in list(mv["entradas"].items())[:4]]
    tr_total = sum(h["transiciones"].values()) or 1
    trans = [f"{k} {_pc(n / tr_total)}" if k in ("corte", "viaje") else f"{k} ×{n}" for k, n in h["transiciones"].items()]
    palabras = h["look"]["texto"].split()
    rec = h["recursos"]
    reales = ([f"{len(rec['archivo_real']['imagenes'])} imágenes reales"] if rec["archivo_real"]["imagenes"] else []) + \
             ([f"logos de {_lista(rec['logos'], 4)}"] if rec["logos"] else [])
    fuentes = sorted({f for grupo in rec.get("fuentes_reales", {}).values() for f in grupo})
    return {
        "paleta": f"{p['esquema']} y {p['temperatura']}: " + "; ".join(colores),
        "tipografia": "; ".join(letras) + f" — titular {t['pareja'][0]}, texto {t['pareja'][1]}",
        "superficie": sup,
        "piezas": ("de serie: " + (", ".join(serie) or "ninguna") + "; propias: " + (", ".join(propias) or "ninguna")
                   + (f"; ideas: {'; '.join(_IDEA[i] for i in pz['ideas'])}" if pz["ideas"] else "")
                   + (f"; sobre el metraje (fondo: sigue) ×{pz['sobre_el_metraje']}" if pz.get("sobre_el_metraje") else "")
                   + (f"; pruebas reales: {' y '.join(reales)}" + (f" ({', '.join(fuentes)})" if fuentes else "") if reales else "")),
        "movimiento": ("entradas de texto: " + (", ".join(entradas) or "ninguna")
                       + (f"; efectos propios: {_efectos_dichos(h)}" if h["efectos_propios"]["nombres"] else "")
                       + (f"; texto partido por {_lista(list(mv['por']), 3)}" if mv["por"] else "")
                       + ("; con la voz" if mv["con"] else "")
                       + (f"; cámara del metraje: {_lista(list(mv['camara']['metraje']), 4)}" if mv["camara"]["metraje"] else "")
                       + (f"; cámara de las fotos: {_lista(list(mv['camara']['foto']), 3)}" if mv["camara"]["foto"] else "")
                       + f"; piezas {mv['camara']['tablero']['piezas']}"),
        "transiciones": ", ".join(trans) or "sin planos",
        "look": (f"de serie ({h['look']['atajo']})" if h["look"]["atajo"] else " ".join(palabras[:16]) + ("…" if len(palabras) > 16 else "")),
    }


def _menos_usado(huellas: list[tuple[str, dict]], proy: Path | None = None) -> dict:
    """Las primitivas del motor y las familias del catálogo que los vídeos anteriores han tocado menos."""
    serie = _serie()
    n = len(huellas)
    grupos = {
        "efectos de entrada (data-efecto)": (list(serie["efectos"]), lambda h: [k for k in h["movimiento"]["entradas"] if k != "de serie"]),
        "unidades del texto (data-por)": (list(_POR), lambda h: list(h["movimiento"]["por"])),
        "con la voz, en orden y desde dónde (data-con, data-orden, data-desde, data-sale)": (
            ["con:" + x for x in _CON] + ["orden:" + x for x in _ORDEN] + ["desde:" + x for x in _DESDE] + ["salida"],
            lambda h: ["con:" + x for x in h["movimiento"]["con"]] + ["orden:" + x for x in h["movimiento"].get("orden", {})]
            + ["desde:" + x for x in h["movimiento"].get("desde", {})] + (["salida"] if h["movimiento"].get("salida") else [])),
        "piezas del tablero (O)": (["O " + x for x in PIEZAS_O], lambda h: list(h["piezas"]["serie"])),
        "cartelas y gráficos": (list(CARTELAS), lambda h: list(h["piezas"]["serie"])),
        "texto sobre el metraje": (list(serie["capas"]) + ["fondo: sigue"],
                                   lambda h: list(h["piezas"]["capas"]) + (["fondo: sigue"] if h["piezas"].get("sobre_el_metraje") else [])),
        "transiciones (trans:)": ([t for t in serie["transiciones"] if t != "corte"], lambda h: list(h["transiciones"])),
        "movimiento de las fotos (mov:)": (list(serie["movimientos"]), lambda h: list(h["movimiento"]["camara"]["foto"])),
        "cámara del metraje": ([c for c, _ in _CAMARA], lambda h: list(h["movimiento"]["camara"]["metraje"])),
        "formas de pieza propia": (["guion", "pantalla completa (G)", "en el tablero (O libre)", "ilustración", "trazo", "conteo", "relevo", "rejilla"],
                                   lambda h: sorted({("pantalla completa (G)" if m == "pantalla" else "en el tablero (O libre)")
                                                     for d in h["piezas"]["propias"].values() if d.get("usos") for m in d.get("modo", [])}
                                                    | {r for d in h["piezas"]["propias"].values() if d.get("usos") for r in d["rasgos"]})),
        "opciones del mundo": (["piezas=caen", "rotulo", "fondo con textura generada", "mundo pintado en CSS", "mundo de serie"],
                               lambda h: sorted({o for m in h["superficie"]["mundos"].values() for o in m["opciones"]}
                                                | {{"textura generada": "fondo con textura generada", "pintada en CSS": "mundo pintado en CSS",
                                                    "de serie": "mundo de serie"}.get(m["base"], "") for m in h["superficie"]["mundos"].values()})),
    }
    fuera: dict = {}
    for nombre, (universo, usados) in grupos.items():
        cuenta = Counter(k for _, h in huellas for k in set(usados(h)))
        nunca = [k for k in universo if not cuenta.get(k)]
        poco = [f"{k} ({cuenta[k]} de {n})" for k in universo if 0 < cuenta.get(k, 0) <= max(1, n // 3) and n >= 3]
        siempre = [k for k in universo if n >= 2 and cuenta.get(k, 0) >= math.ceil(0.75 * n)]
        fuera[nombre] = {k: v for k, v in (("nunca", nunca), ("poco", poco), ("en casi todos", siempre)) if v}
    familias, origen = _catalogo()
    # lo que ya se ha usado del catálogo: lo de las huellas y lo que registro.py apuntó al traerlo a cada proyecto
    ya = {c for _, h in huellas for c in h["catalogo"]["componentes"]}
    for ruta, datos in (leer_json(home_skill() / "registro" / "usados.json", {}) or {}).items():
        if not (proy and _clave(ruta) == _clave(proy)) and isinstance(datos, dict):
            ya |= set(datos.get("items") or {})
    usadas = Counter(f for c in ya for f in _familias_hf(c, familias))
    fuera["catálogo de HyperFrames"] = {
        "fuente": origen,
        "familias sin usar": [f + (f" (p. ej. {_lista(cosas[:3], 3)})" if cosas else "") for f, cosas in familias.items() if not usadas.get(f)],
        "familias usadas": _orden(usadas),
        "elementos ya usados": sorted(ya),
        "como": "se buscan con registro.py buscar \"lo que quiero\" y se traen con registro.py traer (references/catalogo.md)",
    }
    fuera["efectos propios ya escritos (efectos.js)"] = [f"{_q(t)}: {_efectos_dichos(h)}" for t, h in huellas
                                                         if h["efectos_propios"]["nombres"]] or "ninguno todavía"
    reales = Counter(f for _, h in huellas for grupo in h["recursos"].get("fuentes_reales", {}).values() for f in grupo)
    fuera["pruebas reales (recursos.py)"] = ({"vídeos que las usan": sum(1 for _, h in huellas if h["recursos"]["archivo_real"]["imagenes"] or h["recursos"]["logos"]),
                                             "de": len(huellas), "fuentes": dict(reales)} if reales else "ningún vídeo ha usado todavía imágenes reales ni logos")
    return fuera


def _semilla(titulo: str) -> str:
    return hashlib.sha256(_normal(titulo).encode("utf-8")).hexdigest()[:12]


def _leer_baraja() -> dict:
    b = leer_json(BARAJA, None)
    if not isinstance(b, dict) or not b.get("cartas") or not b.get("ejes"):
        raise SystemExit(json.dumps({"ok": False, "error": f"no se puede leer la baraja: {BARAJA}"}, ensure_ascii=False))
    return b


def _choca(carta: dict, mano: list[str]) -> bool:
    return bool(set(carta.get("choca", [])) & set(mano))


def _presion(huellas: list[tuple[str, dict]]) -> dict:
    """Cuánto se parecen entre sí los vídeos del registro en cada eje: donde más se repiten, más cartas caen."""
    sumas, n = Counter(), 0
    for i in range(len(huellas)):
        for j in range(i + 1, len(huellas)):
            p = parecido(huellas[i][1], huellas[j][1])["ejes"]
            n += 1
            for eje, v in p.items():
                sumas[eje] += v or 0.0
    return {eje: (sumas[eje] / n if n else 0.0) for eje in EJES}


def _repartir(baraja: dict, reg: dict, proy: Path, titulo: str, cuantas: int, vetadas: set) -> list[str]:
    """La mano de un vídeo: sale del título (mismo título y mismo registro, misma mano), con una carta por eje,
    más probable en los ejes donde los vídeos anteriores se repiten, y sin las que ya tienen otros vídeos."""
    rng = random.Random(int(_semilla(titulo), 16))
    ajenas = [v for v in reg["videos"] if _clave(v.get("proyecto", "")) != _clave(proy) and (v.get("carta") or {}).get("mano")]
    ultimo_uso: dict = {}
    for i, v in enumerate(ajenas):
        for cid in v["carta"]["mano"]:
            ultimo_uso[cid] = i
    reciente = {c["eje"] for c in baraja["cartas"] if ajenas and c["id"] in ajenas[-1]["carta"]["mano"]}
    presion = _presion(_anteriores(reg, proy))
    claves = []
    for eje in baraja["ejes"]:
        peso = (1.0 + 2.0 * presion.get(eje.get("compara") or "", 0.0)) * (0.6 if eje["id"] in reciente else 1.0)
        claves.append((rng.random() ** (1.0 / peso), eje["id"]))
    claves.sort(reverse=True)
    elegidos = [e for _, e in claves[:cuantas]]
    # donde más se parecen entre sí los vídeos anteriores cae siempre una carta
    peor = max(presion, key=lambda e: presion[e]) if presion else ""
    if peor and presion[peor] >= MEDIO:
        suyos = [e for _, e in claves if next(x for x in baraja["ejes"] if x["id"] == e).get("compara") == peor]
        if suyos and not set(suyos) & set(elegidos):
            elegidos[-1] = suyos[0]
    mano: list[str] = []
    for eje in (e["id"] for e in baraja["ejes"] if e["id"] in elegidos):
        cartas = [c for c in baraja["cartas"] if c["eje"] == eje and c["id"] not in vetadas]
        libres = [c for c in cartas if c["id"] not in ultimo_uso and not _choca(c, mano)]
        if not libres:                      # se acabó el eje: vuelven las que hace más tiempo que salieron
            resto = [c for c in cartas if not _choca(c, mano)] or cartas
            if not resto:
                continue
            mas_vieja = min(ultimo_uso.get(c["id"], -1) for c in resto)
            libres = [c for c in resto if ultimo_uso.get(c["id"], -1) == mas_vieja]
        mano.append(rng.choice(libres)["id"])
    return mano


def _mano_legible(baraja: dict, mano: list[str]) -> list[dict]:
    cartas = {c["id"]: c for c in baraja["cartas"]}
    ejes = {e["id"]: e for e in baraja["ejes"]}
    fuera = []
    for i, cid in enumerate(mano, start=1):
        c = cartas.get(cid)
        if not c:
            fuera.append({"n": i, "id": cid, "carta": "(esta carta ya no está en la baraja: cámbiala con --cambiar " + str(i) + ")"})
            continue
        fuera.append({"n": i, "id": cid, "eje": ejes[c["eje"]]["nombre"], "carta": c["carta"],
                      "rompe_con": ejes[c["eje"]]["defecto"], "descartar_si": c["descartar"]})
    return fuera


def _json(o, sangria: int = 0, ancho: int = 118) -> str:
    """JSON legible y compacto: lo que cabe en una línea va en una línea."""
    plano = json.dumps(o, ensure_ascii=False)
    if not isinstance(o, (dict, list)) or not o or len(plano) + sangria <= ancho:
        return plano
    esp = " " * (sangria + 1)
    if isinstance(o, dict):
        dentro = [f"{esp}{json.dumps(str(k), ensure_ascii=False)}: {_json(v, sangria + 1, ancho)}" for k, v in o.items()]
        return "{\n" + ",\n".join(dentro) + "\n" + " " * sangria + "}"
    return "[\n" + ",\n".join(esp + _json(v, sangria + 1, ancho) for v in o) + "\n" + " " * sangria + "]"


# ───────────────────────────── órdenes ─────────────────────────────

def orden_huella(a) -> dict:
    proy = Path(a.proyecto).resolve()
    h, avisos = huella(proy)
    return {"ok": True, "proyecto": str(proy), "huella": h, "avisos": avisos}


def orden_registrar(a) -> dict:
    proy = Path(a.proyecto).resolve()
    if not (proy / "plan.txt").is_file():
        return {"ok": False, "error": f"no hay plan.txt en {proy}: no hay vídeo que registrar"}
    h, avisos = huella(proy)
    reg = _leer_registro()
    v = _entrada(reg, proy, crear=True)
    v.update(titulo=h["titulo"], fecha=time.strftime("%Y-%m-%d"), huella=h)
    escribir_json(_ruta_registro(), reg)
    return {"ok": True, "registrado": {"id": v["id"], "titulo": v["titulo"], "fecha": v["fecha"], "proyecto": v["proyecto"]},
            "videos_en_registro": sum(1 for x in reg["videos"] if x.get("huella")), "registro": str(_ruta_registro()), "avisos": avisos}


def orden_comparar(a) -> dict:
    proy = Path(a.proyecto).resolve()
    h, avisos = huella(proy)
    reg = _leer_registro()
    if a.con:
        otros = []
        for c in a.con:
            hc, _ = huella(Path(c).resolve())
            otros.append((hc["titulo"], hc, {"proyecto": str(Path(c).resolve())}))
    else:
        otros = [(v.get("titulo") or v.get("id", ""), v["huella"], {"id": v.get("id"), "fecha": v.get("fecha")})
                 for v in reg["videos"] if isinstance(v.get("huella"), dict) and _clave(v.get("proyecto", "")) != _clave(proy)]
    parecidos = []
    for titulo, ho, datos in otros:
        p = parecido(h, ho, titulo)
        parecidos.append({"con": titulo, **datos, "global": p["global"], "nivel": _nivel(p["global"]), "ejes": p["ejes"],
                          "ejes_altos": [NOMBRE_EJE[e] for e, v in p["ejes"].items() if v is not None and v >= ALTO],
                          "se_repite": [f for e in EJES for f in p["se_repite"].get(e, [])]})
    parecidos.sort(key=lambda x: -x["global"])
    res = {"ok": True, "proyecto": str(proy), "titulo": h["titulo"], "comparado_con": len(parecidos),
           "ejes": {e: NOMBRE_EJE[e] + f" (pesa {_pc(w)})" for e, w in EJES.items()},
           "lectura": f"de 0 (nada que ver) a 1 (el mismo vídeo): hasta {_n(MEDIO)} es otro vídeo; de {_n(MEDIO)} a {_n(ALTO)}, aire de familia; "
                      f"de {_n(ALTO)} para arriba, se repite. Un eje alto se cambia aunque el global salga bajo.",
           "parecidos": parecidos, "avisos": avisos}
    if not parecidos:
        res["veredicto"] = "No hay vídeos anteriores en el registro con los que comparar."
        return res
    res["en_conjunto"] = _costumbres([(t, ho) for t, ho, _ in otros], h)
    mas = parecidos[0]
    altos = sorted({(e, x["con"]) for x in parecidos for e in x["ejes_altos"]})
    if mas["global"] >= ALTO:
        otra_version = _normal(mas["con"]) == _normal(h["titulo"])
        res["veredicto"] = (f"Se parece demasiado a {_q(mas['con'])} ({_n(mas['global'])})"
                            + (", que tiene el mismo título: si es una versión anterior de este mismo vídeo, quítala del registro "
                               "(olvidar) antes de registrar esta; si es otro vídeo, la dirección de arte está sin hacer. "
                               if otra_version else ": la dirección de arte está sin hacer. ")
                            + f"Ejes que se repiten: {_lista(mas['ejes_altos'], 7) or 'todos un poco'}.")
    elif mas["global"] >= MEDIO:
        res["veredicto"] = (f"Aire de familia con {_q(mas['con'])} ({_n(mas['global'])}). "
                            + (f"Cambia lo que se repite: {_lista([f'{e} (como {_q(c)})' for e, c in altos], 6)}." if altos else "Ningún eje llega a alto: revisa los medios."))
    else:
        res["veredicto"] = (f"Es otro vídeo: el más parecido es {_q(mas['con'])} ({_n(mas['global'])})."
                            + (f" Aun así, se repite: {_lista([f'{e} (como {_q(c)})' for e, c in altos], 6)}." if altos else ""))
    return res


def orden_carta(a) -> dict:
    proy = Path(a.proyecto).resolve()
    baraja = _leer_baraja()
    reg = _leer_registro()
    propia = _entrada(reg, proy)
    carta = (propia or {}).get("carta") or {}
    titulo = _titulo(proy, a.titulo or "", a.tema or "") if (a.titulo or not carta.get("titulo")) else carta["titulo"]
    cuantas = max(3, min(5, a.cartas))
    cambio = None
    if a.cambiar is not None:
        if not carta.get("mano"):
            return {"ok": False, "error": "este vídeo todavía no tiene cartas: pide primero la carta sin --cambiar"}
        if not 1 <= a.cambiar <= len(carta["mano"]):
            return {"ok": False, "error": f"--cambiar va de 1 a {len(carta['mano'])}"}
        cartas = {c["id"]: c for c in baraja["cartas"]}
        vieja = carta["mano"][a.cambiar - 1]
        eje = cartas[vieja]["eje"] if vieja in cartas else None
        resto = [c for i, c in enumerate(carta["mano"]) if i != a.cambiar - 1]
        ajenas = {cid for v in reg["videos"] if v is not propia for cid in (v.get("carta") or {}).get("mano", [])}
        vistas = set(carta["mano"]) | {c["de"] for c in carta.get("cambios", [])}
        del_eje = [c for c in baraja["cartas"] if (c["eje"] == eje or eje is None) and c["id"] not in vistas]
        libres = [c for c in del_eje if c["id"] not in ajenas and not _choca(c, resto)] or [c for c in del_eje if not _choca(c, resto)] or del_eje
        if not libres:
            return {"ok": False, "error": "no quedan cartas de ese eje que este vídeo no haya visto ya"}
        rng = random.Random(int(hashlib.sha256(f"{carta['semilla']}|cambio|{len(carta.get('cambios', []))}".encode()).hexdigest()[:12], 16))
        nueva = rng.choice(libres)["id"]
        carta["mano"][a.cambiar - 1] = nueva
        cambio = {"n": a.cambiar, "de": vieja, "a": nueva, "motivo": (a.motivo or "").strip(), "fecha": time.strftime("%Y-%m-%d")}
        carta.setdefault("cambios", []).append(cambio)
    elif not carta.get("mano") or a.repartir:
        vetadas = {c["de"] for c in carta.get("cambios", [])} | (set(carta.get("mano", [])) if a.repartir else set())
        if a.repartir and carta.get("mano"):
            titulo = _titulo(proy, a.titulo or "", a.tema or "")
        carta = {"titulo": titulo, "semilla": _semilla(titulo), "tema": (a.tema or carta.get("tema") or "").strip(),
                 "fecha": time.strftime("%Y-%m-%d"), "mano": _repartir(baraja, reg, proy, titulo, cuantas, vetadas),
                 "cambios": carta.get("cambios", [])}
    if a.tema and a.tema.strip():
        carta["tema"] = a.tema.strip()
    if propia is None:
        propia = _entrada(reg, proy, crear=True)
    propia["carta"] = carta
    propia["titulo"] = propia.get("titulo") or titulo
    escribir_json(_ruta_registro(), reg)

    anteriores = _anteriores(reg, proy)
    resumenes = [(t, _resumen(h)) for t, h in anteriores]
    cartas_ajenas = {cid for v in reg["videos"] if v is not propia for cid in (v.get("carta") or {}).get("mano", [])}
    res = {
        "ok": True, "titulo": carta["titulo"], "tema": carta.get("tema", ""), "semilla": carta["semilla"],
        "como_usarla": "Lee esto antes de escribir la biblia visual. (a) es lo que ya está visto: no lo repitas. (b) son restricciones "
                       "de partida, no una plantilla: el estilo sigue saliendo del tema, pero tiene que cumplirlas. Si una estropea "
                       "el vídeo, cámbiala con --cambiar N --motivo \"…\" y dilo. (c) es lo que el motor sabe hacer y casi nadie ha usado.",
        "a_ya_usado": {
            "videos": [t for t, _ in anteriores],
            "costumbres": _costumbres(anteriores),
            "por_eje": {NOMBRE_EJE[e]: [f"{_q(t)}: {r[e]}" for t, r in resumenes] for e in EJES},
        } if anteriores else {"videos": [], "nota": "No hay vídeos anteriores en el registro: todo está por estrenar."},
        "b_restricciones": _mano_legible(baraja, carta["mano"]),
        "cambios": carta.get("cambios", []),
        "c_menos_usado": _menos_usado(anteriores, proy),
        "baraja": {"cartas": len(baraja["cartas"]), "repartidas_a_otros_videos": len(cartas_ajenas)},
        "registro": str(_ruta_registro()),
    }
    if cambio:
        res["cambio"] = cambio
    return res


def orden_registro(a) -> dict:  # noqa: ARG001
    reg = _leer_registro()
    return {"ok": True, "registro": str(_ruta_registro()),
            "videos": [{"id": v.get("id"), "titulo": v.get("titulo"), "fecha": v.get("fecha"), "proyecto": v.get("proyecto"),
                        "con_huella": isinstance(v.get("huella"), dict), "cartas": (v.get("carta") or {}).get("mano", []),
                        "cambios": len((v.get("carta") or {}).get("cambios", []))} for v in reg["videos"]]}


def orden_olvidar(a) -> dict:
    proy = Path(a.proyecto).resolve()
    reg = _leer_registro()
    antes = len(reg["videos"])
    reg["videos"] = [v for v in reg["videos"] if _clave(v.get("proyecto", "")) != _clave(proy)]
    if len(reg["videos"]) != antes:
        escribir_json(_ruta_registro(), reg)
    return {"ok": True, "olvidado": antes != len(reg["videos"]), "videos_en_registro": len(reg["videos"])}


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Huella de estilo, memoria entre vídeos y restricciones creativas.")
    sub = ap.add_subparsers(dest="orden", required=True)
    for nombre in ("huella", "registrar", "comparar", "carta", "olvidar"):
        p = sub.add_parser(nombre)
        p.add_argument("--proyecto", required=True)
        if nombre == "comparar":
            p.add_argument("--con", action="append", help="comparar con esta carpeta de proyecto en vez de con el registro (repetible)")
        if nombre == "carta":
            p.add_argument("--titulo", help="título del vídeo (si aún no hay plan.txt)")
            p.add_argument("--tema", help="de qué va, en una frase")
            p.add_argument("--cartas", type=int, default=4, help="cuántas restricciones (de 3 a 5)")
            p.add_argument("--cambiar", type=int, help="cambia la carta N por otra del mismo eje")
            p.add_argument("--motivo", help="por qué se cambia (queda apuntado)")
            p.add_argument("--repartir", action="store_true", help="tira la mano y reparte otra")
    sub.add_parser("registro")
    a = ap.parse_args()
    res = {"huella": orden_huella, "registrar": orden_registrar, "comparar": orden_comparar, "carta": orden_carta,
           "registro": orden_registro, "olvidar": orden_olvidar}[a.orden](a)
    print(_json(res))
    if not res.get("ok"):
        sys.exit(1)


if __name__ == "__main__":
    main()
