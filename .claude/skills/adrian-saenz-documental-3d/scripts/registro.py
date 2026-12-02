"""El registro de HyperFrames, a mano: buscar un efecto, ver qué acepta y traerlo al proyecto.

  python registro.py buscar "subrayar una palabra a mano" [--tipo componente|bloque] [--etiqueta x]
                            [--clase plantilla|composicion|recorte] [--n 12] [--proyecto P] [--rapido]
  python registro.py ver <nombre> [--proyecto P]
  python registro.py traer <nombre> [<nombre> …] --proyecto P
  python registro.py familias [--min 8]
  python registro.py usados

El registro trae unos 450 elementos (componentes y bloques). Aquí no se copian: se buscan. La consulta puede ir en
castellano (un diccionario pequeño la pasa al inglés del catálogo) o en inglés. Cómo se usan en el guion técnico
(`H nombre | …`, `hf: nombre | …`) está en references/catalogo.md.

Guarda en la carpeta de la skill (registro/): el catálogo (se refresca a los 7 días), una ficha de cada elemento
leída de su archivo (clase, variables, duración, si puede ir sobre el metraje, qué necesita) y qué elementos ha
traído ya cada proyecto, para que el siguiente vídeo no repita los mismos. Salida: JSON por stdout.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (HOME, VERSION_HYPERFRAMES, abrir_url, asegurar_utf8, correr, entorno_con_herramientas,  # noqa: E402
                   escribir_json, leer_json, log)

REGISTRO = "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry"
AGENTE = {"User-Agent": "Mozilla/5.0"}                  # genérico: a un servicio externo no se le dice quién pregunta
CARPETA = HOME / "registro"
CATALOGO = CARPETA / "catalogo.json"
INDICE = CARPETA / "indice.json"
ARCHIVOS = CARPETA / "html"
USADOS = CARPETA / "usados.json"
CADUCA = 7 * 86400
TIPOS = {"componente": "component", "component": "component", "bloque": "block", "block": "block"}
TIPO_ES = {"component": "componente", "block": "bloque"}
PESADO = {"webgpu", "webgl", "html-in-canvas", "lottie"}

# Castellano → palabras del catálogo (que está en inglés). Las frases de varias palabras se miran primero.
SINONIMOS = {
    "maquina de escribir": "typewriter typing typed", "tercio inferior": "lower-third lower third", "linea de tiempo": "timeline",
    "antes y despues": "before after compare", "cuenta atras": "countdown", "a mano": "handwritten hand-drawn marker",
    "pantalla partida": "split compare", "palabra a palabra": "per-word word stagger", "letra a letra": "char character typing",
    "subrayar": "underline marker highlight", "resaltar": "highlight marker emphasis", "rotulador": "marker highlight",
    "fosforito": "highlight marker", "tachar": "strikethrough strike", "rodear": "circle callout", "circulo": "circle callout ring",
    "flecha": "arrow pointer", "anotacion": "annotation handwritten callout", "anotar": "annotate annotation callout",
    "manuscrito": "handwritten", "garabato": "scribble", "teclear": "typing typewriter typed", "escribir": "typing typewriter write",
    "palabra": "word", "letra": "character char letter", "titular": "headline title", "titulo": "title headline title-card",
    "texto": "text typography", "tipografia": "typography kinetic-type", "cinetica": "kinetic", "subtitulo": "caption captions",
    "cita": "quote testimonial", "contador": "counter count number", "cifra": "number counter stat count",
    "numero": "number counter digit", "rueda": "wheel", "porcentaje": "progress percent", "estadistica": "stat stats data",
    "grafica": "chart graph data", "grafico": "chart graph data", "barras": "bars bar chart", "tarta": "donut pie",
    "progreso": "progress", "datos": "data chart", "clasificacion": "ranking race", "mapa": "map geography",
    "mundo": "world globe", "espana": "spain", "ruta": "route flow path flight", "vuelo": "flight", "pais": "country choropleth",
    "rotulo": "lower-third label title", "nombre": "name lower-third", "transicion": "transition", "fundido": "dissolve crossfade fade",
    "barrido": "wipe sweep push", "cortinilla": "wipe", "corte": "cut", "destello": "flash flare light-leak", "desenfoque": "blur",
    "latigazo": "whip", "fondo": "background", "textura": "texture grain", "grano": "grain film", "degradado": "gradient",
    "gradiente": "gradient", "particulas": "particles", "humo": "smoke noise", "estrellas": "stars galaxy", "luz": "light glow flare",
    "ruido": "noise", "papel": "paper", "rasgado": "torn rip paper", "periodico": "news editorial", "noticia": "news ticker headline",
    "recorte": "collage paper", "foto": "image photo gallery", "imagen": "image", "galeria": "gallery carousel",
    "carrusel": "carousel", "revelar": "reveal", "aparecer": "reveal entrance", "mascara": "mask", "cortina": "curtain",
    "cronologia": "timeline", "red": "network hub nodes constellation", "nodos": "nodes hub network", "conexiones": "connector nodes",
    "diagrama": "diagram flowchart", "esquema": "diagram flowchart", "comparar": "compare comparison before after split",
    "pantalla": "screen ui device", "movil": "phone mobile device", "ordenador": "laptop macbook desktop device",
    "navegador": "browser", "codigo": "code terminal", "mensaje": "message chat notification", "notificacion": "notification",
    "raton": "cursor pointer", "cierre": "outro end-card close", "apertura": "intro title-card", "camara": "camera",
    "paralaje": "parallax", "profundidad": "depth 3d", "orbita": "orbit", "sello": "stamp", "tinta": "ink", "pincel": "brush stroke",
    "trazo": "stroke draw path svg", "dibujar": "draw stroke path", "pulso": "pulse beat", "ritmo": "beat", "golpe": "slam impact",
    "temblor": "shake", "brillo": "shimmer gloss glow", "cristal": "glass", "liquido": "liquid", "seguir": "follow subscribe",
    "dinero": "money", "moneda": "money coin", "precio": "price number", "reloj": "countdown clock time", "retro": "retro vhs crt",
    "pelicula": "film grain cinematic", "cine": "cinematic film", "lista": "list checklist", "tarjeta": "card cards",
    "enfasis": "emphasis emphasize highlight", "ambiente": "ambient background", "bucle": "loop", "mano": "handwritten hand-drawn",
}
VACIAS = set("de la el un una unos unas que con en y a los las del por para se al lo como su sus o e es the of to and in with "
             "for on an it is at by".split())
GUIA = {
    "motion-primitive": "piezas con variables y paleta por tokens: lo más fácil de montar", "typography": "texto que entra, se marca o cambia",
    "transition": "pasos de una escena a otra (las de sombreador no sirven aquí; las de ranuras llevan las dos escenas dentro)",
    "overlay": "capas sobre el metraje", "background": "fondos (casi todos WebGPU: probar antes)",
    "lower-third": "tercios inferiores (contenido fijo: cambia sus textos)", "handwritten": "anotaciones a mano (contenido fijo)",
    "data": "cifras y gráficas", "map": "mapas ya hechos (EE. UU., España, mundo) con D3", "captions": "estilos de subtítulo",
    "showcase": "escenas completas de muestra: sirven de referencia, no de pieza", "code": "ventanas de código y terminal",
    "social": "tarjetas de redes sociales", "webgpu": "sombreadores WebGPU: dependen de la tarjeta gráfica",
}


# ───────────────────────────── texto ─────────────────────────────

def norm(s: str) -> str:
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii").lower()


def palabras(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", norm(s))


def raiz(w: str) -> str:
    """Raíz tosca de una palabra inglesa: bars → bar, typing → typ, highlighted → highlight."""
    for cola in ("ing", "ed", "es", "s"):
        if len(w) > len(cola) + 3 and w.endswith(cola):
            return w[:-len(cola)]
    return w


def _sinonimos(w: str) -> list[str]:
    """Las palabras del catálogo para una palabra castellana (exacta, en plural o con otra terminación)."""
    if w in SINONIMOS:
        return SINONIMOS[w].split()
    mejor, largo = None, 0
    for k in SINONIMOS:
        if " " in k:
            continue
        n = 0
        while n < min(len(k), len(w)) and k[n] == w[n]:
            n += 1
        if n >= max(4, min(len(k), len(w)) - 1) and max(len(k), len(w)) - n <= 4 and n > largo:
            mejor, largo = k, n
    return SINONIMOS[mejor].split() if mejor else []


def grupos_de(consulta: str) -> list[list[str]]:
    """La consulta, en grupos de alternativas: cada palabra y sus equivalentes en el catálogo."""
    q = " " + " ".join(palabras(consulta)) + " "
    grupos: list[list[str]] = []
    for frase in sorted((k for k in SINONIMOS if " " in k), key=len, reverse=True):
        if f" {frase} " in q:
            grupos.append(SINONIMOS[frase].split())
            q = q.replace(f" {frase} ", " ")
    for w in q.split():
        if w in VACIAS or len(w) < 2:
            continue
        grupos.append([w] + [x for x in _sinonimos(w) if x != w])
    return grupos


# ───────────────────────────── catálogo ─────────────────────────────

def _npx() -> str:
    return shutil.which("npx", path=entorno_con_herramientas().get("PATH")) or "npx"


def _fresco(ruta: Path) -> bool:
    return ruta.exists() and time.time() - ruta.stat().st_mtime < CADUCA


def catalogo(refrescar: bool = False) -> list[dict]:
    """Los elementos del registro (nombre, tipo, título, descripción, etiquetas; los bloques, con duración y medidas)."""
    previo = leer_json(CATALOGO, {}) or {}
    if not refrescar and _fresco(CATALOGO) and previo.get("version") == VERSION_HYPERFRAMES and previo.get("items"):
        return previo["items"]
    log("[registro] leyendo el catálogo de HyperFrames…")
    try:
        r = correr([_npx(), "--yes", f"hyperframes@{VERSION_HYPERFRAMES}", "catalog", "--json"], timeout=420)
        salida = r.stdout or ""
        datos = json.loads(salida[salida.index("["):salida.rindex("]") + 1])
        items = [x for x in datos if isinstance(x, dict) and x.get("name")]
        if not items:
            raise ValueError("catálogo vacío")
    except Exception as e:  # noqa: BLE001
        if previo.get("items"):
            log(f"[registro] no pude refrescar el catálogo ({e}); uso el guardado")
            return previo["items"]
        raise SystemExit(f"No pude leer el catálogo de HyperFrames (hace falta red la primera vez): {e}")
    for x in items:
        x.pop("preview", None)
    escribir_json(CATALOGO, {"version": VERSION_HYPERFRAMES, "fecha": time.strftime("%Y-%m-%d"), "items": items})
    return items


def _url(item: dict, archivo: str) -> str:
    carpeta = "blocks" if item["type"] == "block" else "components"
    return f"{REGISTRO}/{carpeta}/{item['name']}/{archivo}"


def _bajar(item: dict) -> str:
    """El archivo principal de un elemento (de la caché; si no está, del registro). '' si no se puede."""
    destino = ARCHIVOS / f"{item['name']}.html"
    if _fresco(destino):
        return destino.read_text(encoding="utf-8", errors="replace")
    for intento in range(3):
        try:
            with abrir_url(_url(item, f"{item['name']}.html"), timeout=40, cabeceras=AGENTE) as r:
                texto = r.read().decode("utf-8", errors="replace")
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(texto, encoding="utf-8")
            return texto
        except Exception:  # noqa: BLE001
            time.sleep(0.8 * (intento + 1))
    return destino.read_text(encoding="utf-8", errors="replace") if destino.exists() else ""


# ───────────────────────────── ficha de un elemento ─────────────────────────────

def _variables(texto: str) -> list[dict]:
    m = re.search(r"data-composition-variables='([^']*)'", texto) or re.search(r'data-composition-variables="([^"]*)"', texto)
    if not m:
        return []
    try:
        datos = json.loads(html.unescape(m.group(1)))
    except (ValueError, TypeError):
        return []
    salida = []
    for v in datos if isinstance(datos, list) else []:
        if not isinstance(v, dict) or not v.get("id"):
            continue
        una = {"id": v["id"], "tipo": v.get("type", ""), "por_defecto": v.get("default")}
        if v.get("options"):
            una["opciones"] = [o.get("value") if isinstance(o, dict) else o for o in v["options"]]
        for k, es in (("role", "papel"), ("description", "descripcion"), ("min", "min"), ("max", "max"), ("unit", "unidad")):
            if v.get(k) not in (None, ""):
                una[es] = v[k]
        salida.append(una)
    return salida


def _fondo(texto: str, plantilla: bool) -> str:
    """Dónde pinta su fondo: 'raiz' o 'clip' (se le quita para ir sobre el metraje), 'otro' (lo lleva dentro del diseño),
    'transparente', 'opaco' o '' (no pinta)."""
    css = re.sub(r"/\*.*?\*/", "", "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", texto, re.S)), flags=re.S)
    if plantilla:
        sitio = ""
        for sel, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if re.search(r"background(?:-color)?\s*:\s*var\(--bg\b", cuerpo):
                sel = " ".join(sel.split())
                donde = "raiz" if sel == "#root" else ("clip" if re.search(r"clip\b", sel) else "otro")
                sitio = donde if sitio in ("", donde) or donde != "otro" else sitio
                if donde in ("raiz", "clip"):
                    return donde
        return sitio
    m = re.search(r"(?:html\s*,\s*)?body\s*\{([^{}]*)\}", css)
    cuerpo = m.group(1) if m else ""
    f = re.search(r"background(?:-color)?\s*:\s*([^;]+);", cuerpo)
    raiz_el = re.search(r'<[a-z]+\b[^>]*data-composition-id="[^"]+"[^>]*>', texto, re.S)
    if raiz_el and re.search(r"background(?:-color)?\s*:\s*(?!transparent)", raiz_el.group(0)):
        return "opaco"                                        # lo pinta en su propia raíz
    if f and "transparent" in f.group(1):
        # las anotaciones a mano traen una escena de ejemplo debajo (#…-scene): hay que quitarla de la copia
        return "escena" if re.search(r"#[\w-]*scene[\w-]*\s*\{[^{}]*background", css) else "transparente"
    return "opaco" if f else ""


def analizar(item: dict, texto: str) -> dict:
    """Lo que hay que saber de un elemento para usarlo, leído de su archivo."""
    plantilla = "<template" in texto
    variables = _variables(texto)
    con_id = re.search(r'data-composition-id="([^"]+)"', texto)
    clase = "plantilla" if plantilla and con_id else ("composicion" if con_id else "recorte")
    dur = re.search(r'<html\b[^>]*data-composition-duration="([0-9.]+)"', texto, re.S)
    dur_raiz = re.search(r'data-composition-id="[^"]+"[^>]*\bdata-duration="([0-9.]+)"', texto, re.S)
    duracion = float(dur.group(1)) if dur else (float(dur_raiz.group(1)) if dur_raiz else item.get("duration"))
    requiere = []
    for nombre, patron in (("webgpu", r"data-requires-webgpu|navigator\.gpu|typegpu"),
                           ("webgl", r"getContext\([\"']webgl|THREE\.|three@|WebGLRenderer|hyper-?shader"),
                           ("html-in-canvas", r"drawElementImage|layoutsubtree|html-in-canvas"),
                           ("d3", r"d3@|d3\.geo|topojson"), ("lottie", r"lottie"),
                           ("fuentes-de-google", r"fonts\.googleapis"),
                           ("guion-externo", r"<script[^>]+src=\"https?://(?!cdn\.jsdelivr\.net/npm/gsap)"),
                           ("azar-o-reloj", r"Math\.random\(|Date\.now\(|performance\.now\(|requestAnimationFrame")):
        if re.search(patron, texto, re.I if nombre in ("webgpu", "html-in-canvas", "lottie") else 0):
            requiere.append(nombre)
    ranuras = sorted({x for x in re.findall(r'data-slot="([^"\'+ ]+)"', texto)})
    dims = item.get("dimensions") or {}
    fondo = _fondo(texto, plantilla)
    ficha: dict = {
        "clase": clase, "id_composicion": con_id.group(1) if con_id else "", "duracion": duracion,
        "duracion_elastica": bool(plantilla and re.search(r"dataset\.duration\s*\|\|\s*\"", texto)),
        "variables": variables, "fondo": fondo, "ranuras": ranuras, "requiere": requiere,
        "tokens": sorted(set(re.findall(r"var\(\s*(--(?:fg|bg|brand|accent(?:-2)?|muted|surface|border|font-(?:display|body|mono)|hw-[a-z-]+))\b", texto))),
    }
    if dims:
        ficha["dimensiones"] = dims
    if clase != "recorte" and not variables:                 # contenido fijo: lo que habrá que cambiar
        cuerpo = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", " ", texto[texto.find("<body"):] if "<body" in texto else texto, flags=re.S)
        vistos = [" ".join(x.split()) for x in re.findall(r">([^<>]{2,90})<", cuerpo)]
        ficha["textos_fijos"] = [x for x in dict.fromkeys(vistos) if re.search(r"[A-Za-z0-9]", x)][:10]
        ficha["fuentes_fijas"] = list(dict.fromkeys(re.findall(r"font-family:\s*[\"']([^\"']+)[\"']", texto)))[:4]
        colores = re.findall(r"#[0-9a-fA-F]{6}\b", texto)
        ficha["colores_fijos"] = [c for c, _ in sorted({c: colores.count(c) for c in set(colores)}.items(), key=lambda kv: -kv[1])][:6]
    # qué se puede hacer con él
    motivos = []
    if PESADO & set(requiere):
        motivos.append("usa " + ", ".join(sorted(PESADO & set(requiere))) + ": depende de la tarjeta gráfica del ordenador")
    if dims and (dims.get("width"), dims.get("height")) != (1920, 1080):
        motivos.append(f"mide {dims.get('width')}×{dims.get('height')}, no 1920×1080")
    fragil = bool(motivos)
    if ranuras:
        motivos.append("lleva ranuras (" + ", ".join(ranuras[:4]) + "): su contenido va dentro de la copia")
    if clase == "recorte":
        motivos.append("es un recorte: se pega dentro de una pieza propia")
    if clase == "composicion" and not variables:
        motivos.append("contenido fijo: hay que cambiar sus textos de ejemplo (cambia:)")
    if clase == "composicion" and variables:
        motivos.append("bloque con variables: duración y fondo de fábrica")
    if clase == "plantilla" and not ficha["duracion_elastica"]:
        motivos.append("no estira su animación: pasado su tiempo se queda en el último fotograma")
    if "d3" in requiere or "guion-externo" in requiere:
        motivos.append("carga un guion de fuera al renderizar (hace falta red)")
    if clase == "plantilla" and fondo == "otro":
        motivos.append("lleva su propio decorado: mejor a pantalla completa")
    ficha["seguridad"] = "frágil" if fragil else ("segura" if clase == "plantilla" and not ranuras and fondo != "otro"
                                                  and ficha["duracion_elastica"] and "guion-externo" not in requiere else "probar")
    if motivos:
        ficha["ojo"] = motivos
    if clase == "plantilla":
        ficha["sobre_metraje"] = "sí" if fondo in ("", "raiz", "clip") else "mejor a pantalla completa"
    elif clase == "composicion":
        ficha["sobre_metraje"] = {"transparente": "sí", "escena": "sí, quitando su escena de ejemplo (cambia:)",
                                  "opaco": "no: pinta su propio fondo"}.get(fondo, "probar: no declara su fondo")
    else:
        ficha["sobre_metraje"] = "dentro de una pieza propia"
    return ficha


def indice(items: list[dict], solo: list[str] | None = None, construir: bool = True) -> dict:
    """La ficha corta de cada elemento. La primera vez baja sus archivos (unos 450, de 10 a 20 s); después, de la caché."""
    guardado = leer_json(INDICE, {}) or {}
    fichas = guardado.get("items", {}) if guardado.get("version") == VERSION_HYPERFRAMES else {}
    al_dia = _fresco(INDICE)
    faltan = [x for x in items if (solo is None or x["name"] in solo) and (x["name"] not in fichas or not al_dia)]
    if not faltan or not construir:
        return fichas
    if len(faltan) > 20:
        log(f"[registro] leyendo {len(faltan)} elementos del registro (solo la primera vez y cada 7 días)…")

    def una(x: dict):
        texto = _bajar(x)
        return x["name"], (analizar(x, texto) if texto else None)
    with ThreadPoolExecutor(12) as grupo:
        for nombre, ficha in grupo.map(una, faltan):
            if ficha:
                fichas[nombre] = ficha
    if solo is None or not INDICE.exists():
        escribir_json(INDICE, {"version": VERSION_HYPERFRAMES, "fecha": time.strftime("%Y-%m-%d"), "items": fichas})
    else:                                               # fichas sueltas: se añaden sin renovar la fecha del índice
        hora = INDICE.stat().st_mtime
        escribir_json(INDICE, {"version": VERSION_HYPERFRAMES, "fecha": guardado.get("fecha", ""), "items": fichas})
        os.utime(INDICE, (hora, hora))
    return fichas


def _corta(ficha: dict | None) -> dict:
    if not ficha:
        return {}
    r = {"clase": ficha["clase"], "seguridad": ficha["seguridad"], "sobre_metraje": ficha.get("sobre_metraje", "")}
    if ficha.get("variables"):
        r["variables"] = [v["id"] for v in ficha["variables"]]
    if ficha.get("duracion"):
        r["duracion"] = ficha["duracion"]
    for k in ("ranuras", "requiere"):
        if ficha.get(k):
            r[k] = ficha[k]
    return r


# ───────────────────────────── lo ya usado ─────────────────────────────

def _proyecto(ruta: str | None) -> Path | None:
    return Path(ruta).resolve() if ruta else None


def usados(menos: Path | None = None) -> dict[str, list[str]]:
    """elemento → vídeos anteriores que ya lo trajeron (sin contar el proyecto actual)."""
    salida: dict[str, list[str]] = {}
    for ruta, datos in (leer_json(USADOS, {}) or {}).items():
        if menos and Path(ruta) == menos:
            continue
        for nombre in datos.get("items", {}):
            salida.setdefault(nombre, []).append(datos.get("nombre") or Path(ruta).name)
    return salida


def apuntar(proy: Path, nombres: list[str]) -> None:
    todo = leer_json(USADOS, {}) or {}
    mio = todo.setdefault(str(proy), {"nombre": proy.name, "items": {}})
    for n in nombres:
        mio["items"].setdefault(n, time.strftime("%Y-%m-%d"))
    escribir_json(USADOS, todo)


# ───────────────────────────── órdenes ─────────────────────────────

def orden_buscar(a) -> dict:
    items = catalogo()
    if a.tipo:
        items = [x for x in items if x["type"] == TIPOS[a.tipo]]
    if a.etiqueta:
        eti = norm(a.etiqueta).replace(" ", "-")
        items = [x for x in items if eti in [norm(t) for t in x.get("tags", [])]]
    fichas = indice(catalogo(), construir=not a.rapido)
    if a.clase:
        items = [x for x in items if (fichas.get(x["name"]) or {}).get("clase") == a.clase]
    ya = usados(_proyecto(a.proyecto))
    grupos = grupos_de(a.consulta or "")
    total = max(len(items), 1)
    campos = []
    for x in items:
        nombre = {raiz(w) for w in palabras(x["name"])}
        tags = {norm(t) for t in x.get("tags", [])}
        tags_r = {raiz(w) for t in tags for w in palabras(t)}
        titulo = {raiz(w) for w in palabras(x.get("title", ""))}
        desc = {raiz(w) for w in palabras(x.get("description", ""))}
        campos.append((x, nombre, tags, tags_r, titulo, desc))
    frec: dict[str, int] = {}
    for _, nombre, _, tags_r, titulo, desc in campos:
        for w in nombre | tags_r | titulo | desc:
            frec[w] = frec.get(w, 0) + 1

    def peso(alt: str, c) -> float:
        _, nombre, tags, tags_r, titulo, desc = c
        if "-" in alt:
            return 8.0 if alt in tags else (7.0 if alt in norm(c[0]["name"]) else 0.0)
        r = raiz(alt)
        rareza = 1.0 + math.log(total / (1 + frec.get(r, 0)) + 1) / math.log(total + 1)
        if r in nombre:
            return 8.0 * rareza
        if r in tags_r:
            return 7.0 * rareza
        if r in titulo:
            return 5.0 * rareza
        if r in desc:
            return 2.0 * rareza
        if len(r) >= 4 and any(w.startswith(r) or (len(w) >= 4 and r.startswith(w)) for w in nombre | tags_r):
            return 3.5
        if len(r) >= 5 and any(w.startswith(r) for w in titulo | desc):
            return 1.2
        return 0.0
    puntuados = []
    for c in campos:
        if not grupos:
            puntuados.append((1.0, c[0]))
            continue
        suma, cubiertos = 0.0, 0
        for g in grupos:
            mejor = max((peso(alt, c) * (1.15 if i == 0 else 1.0) for i, alt in enumerate(g)), default=0.0)
            suma += mejor
            cubiertos += mejor > 0
        if not cubiertos:
            continue
        puntos = suma * (0.35 + 0.65 * cubiertos / len(grupos))
        if c[0]["name"] in ya:
            puntos *= 0.8                                  # lo que ya salió en otro vídeo, detrás de lo nuevo
        puntuados.append((puntos, c[0]))
    puntuados.sort(key=lambda par: (-par[0], par[1]["name"]))
    resultados = []
    for puntos, x in puntuados[:a.n]:
        r = {"nombre": x["name"], "tipo": TIPO_ES[x["type"]], "titulo": x.get("title", ""), "descripcion": x.get("description", ""),
             "etiquetas": x.get("tags", []), "puntos": round(puntos, 1)}
        if x.get("dimensions"):
            r["dimensiones"] = x["dimensions"]
        r.update(_corta(fichas.get(x["name"])))
        if x.get("duration") and "duracion" not in r:
            r["duracion"] = x["duration"]
        if x["name"] in ya:
            r["ya_usado_en"] = ya[x["name"]]
        resultados.append(r)
    return {"consulta": a.consulta, "terminos": [g[:6] for g in grupos], "encontrados": len(puntuados), "resultados": resultados,
            "siguiente": "registro.py ver <nombre> para sus variables; registro.py traer <nombre> --proyecto P para usarlo"}


def _ejemplo(nombre: str, ficha: dict) -> dict:
    """Cómo se escribe en plan.txt (references/catalogo.md)."""
    if ficha["clase"] == "recorte":
        return {"pieza_propia": f"pega el <style> y el <script> de {nombre}.html en tu pieza (G u O libre) y anímalo desde su guion "
                                "text/x-doc; las instrucciones están en el comentario de cabecera del archivo"}
    if ficha.get("ranuras") and ficha["clase"] == "plantilla":
        return {"con_ranuras": f"las escenas o imágenes van DENTRO de la copia de {nombre}.html, en sus ranuras "
                               f"({', '.join(ficha['ranuras'][:4])}); ver «Transiciones» en references/catalogo.md"}
    if ficha.get("variables"):
        campos = []
        for v in ficha["variables"]:
            if v["id"] == "cues":
                campos.append("cues: voz")
            elif v.get("papel") == "content" or (v["tipo"] == "string" and v.get("papel") in (None, "content")):
                campos.append(f"{v['id']}: {v.get('por_defecto', '')}")
        cola = "".join(" | " + c for c in campos[:5])
        r = {"pantalla_completa": f"H {nombre}{cola}" + (" | fondo: sigue" if ficha.get("sobre_metraje") == "sí" else "")}
        if str(ficha.get("sobre_metraje", "")).startswith("sí"):
            r["sobre_el_metraje"] = f"V lugar | shot description | hf: {nombre}{cola}"
        return r
    cambios = " | ".join(f'cambia: {t} => …' for t in (ficha.get("textos_fijos") or [])[:2])
    encima = ficha.get("fondo") in ("transparente", "escena")
    return {"sobre_el_metraje" if encima else "pantalla_completa":
            (f"V lugar | shot description | hf: {nombre}" if encima else f"H {nombre}") + (f" | {cambios}" if cambios else "")}


def _ficha_completa(item: dict, texto: str) -> dict:
    ficha = analizar(item, texto)
    r = {"nombre": item["name"], "tipo": TIPO_ES[item["type"]], "titulo": item.get("title", ""),
         "descripcion": item.get("description", ""), "etiquetas": item.get("tags", [])}
    r.update(ficha)
    r["en_el_plan"] = _ejemplo(item["name"], ficha)
    return r


def _item(nombre: str) -> dict:
    items = catalogo()
    x = next((i for i in items if i["name"] == nombre), None)
    if not x:
        cerca = [i["name"] for i in items if nombre in i["name"] or i["name"] in nombre][:8]
        raise SystemExit(f"No hay ningún elemento «{nombre}» en el registro." + (f" ¿Será {', '.join(cerca)}?" if cerca else
                                                                                " Búscalo con: registro.py buscar \"…\""))
    return x


def orden_ver(a) -> dict:
    x = _item(a.nombre)
    proy = _proyecto(a.proyecto)
    texto, origen = "", "registro"
    if proy:
        for sub in ("compositions", "compositions/components"):
            f = proy / "hf" / sub / f"{x['name']}.html"
            if f.exists():
                texto, origen = f.read_text(encoding="utf-8", errors="replace"), str(f)
    texto = texto or _bajar(x)
    if not texto:
        raise SystemExit(f"No pude leer el archivo de «{x['name']}» (hace falta red la primera vez).")
    r = _ficha_completa(x, texto)
    r["leido_de"] = origen
    try:                                                   # sus archivos (fuentes, bibliotecas): del manifiesto
        with abrir_url(_url(x, "registry-item.json"), timeout=30, cabeceras=AGENTE) as resp:
            man = json.loads(resp.read().decode("utf-8"))
        r["archivos"] = [f.get("target") for f in man.get("files", [])]
        if man.get("registryDependencies"):
            r["depende_de"] = man["registryDependencies"]
    except Exception:  # noqa: BLE001
        pass
    ya = usados(proy).get(x["name"])
    if ya:
        r["ya_usado_en"] = ya
    return r


def orden_traer(a) -> dict:
    proy = _proyecto(a.proyecto)
    if not proy or not proy.is_dir():
        raise SystemExit(f"No existe la carpeta del proyecto: {a.proyecto}")
    elegidos = [_item(n) for n in dict.fromkeys(a.nombres)]       # nombres exactos: un nombre de etiqueta instalaría decenas
    hf = proy / "hf"
    hf.mkdir(parents=True, exist_ok=True)
    cfg = hf / "hyperframes.json"
    if not cfg.exists():
        escribir_json(cfg, {"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json", "registry": REGISTRO,
                            "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"}})
    antes = {f: f.stat().st_mtime for f in hf.rglob("*") if f.is_file()}
    r = correr([_npx(), "--yes", f"hyperframes@{VERSION_HYPERFRAMES}", "add", *[x["name"] for x in elegidos], "--dir", str(hf),
                "--no-clipboard", "--json"], timeout=600)
    salida = r.stdout or ""
    try:
        info = json.loads(salida[salida.index("{"):salida.rindex("}") + 1])
    except ValueError:
        info = {}
    if r.returncode != 0 or not info.get("ok", False):
        raise SystemExit("HyperFrames no pudo instalar (hace falta red): " + (salida + (r.stderr or ""))[-900:])
    nuevos = sorted(f.relative_to(hf).as_posix() for f in hf.rglob("*")
                    if f.is_file() and f.name not in ("hyperframes.json", "hyperframes.lock.json") and antes.get(f) != f.stat().st_mtime)
    destinos = {i.get("name"): i.get("target") for i in (leer_json(cfg, {}) or {}).get("registryItems", [])}
    traidos = []
    for x in elegidos:
        ruta = destinos.get(x["name"]) or (("compositions/" if x["type"] == "block" else "compositions/components/") + f"{x['name']}.html")
        archivo = hf / ruta
        if not archivo.exists():
            traidos.append({"nombre": x["name"], "error": f"no aparece {ruta}"})
            continue
        ficha = _ficha_completa(x, archivo.read_text(encoding="utf-8", errors="replace"))
        ficha["archivo"] = ruta
        traidos.append(ficha)
    apuntar(proy, [t["nombre"] for t in traidos if "error" not in t])
    return {"proyecto": str(proy), "carpeta": str(hf), "traidos": traidos, "archivos_nuevos": nuevos,
            "avisos": (info.get("warnings") or []) + (info.get("errors") or []),
            "nota": "construir.py lleva estos archivos a cada capítulo y hace de cada uso una copia con su duración y sus textos"}


def orden_familias(a) -> dict:
    items = catalogo()
    fichas = indice(items, construir=not a.rapido)
    por: dict[str, list[dict]] = {}
    for x in items:
        for t in x.get("tags", []):
            por.setdefault(t, []).append(x)
    familias = []
    for t, xs in sorted(por.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(xs) < a.min:
            continue
        f = {"etiqueta": t, "n": len(xs), "componentes": sum(x["type"] == "component" for x in xs),
             "bloques": sum(x["type"] == "block" for x in xs), "ejemplos": [x["name"] for x in xs[:3]]}
        if fichas:
            f["seguras"] = sum((fichas.get(x["name"]) or {}).get("seguridad") == "segura" for x in xs)
        if t in GUIA:
            f["que_es"] = GUIA[t]
        familias.append(f)
    r: dict = {"total": len(items), "componentes": sum(x["type"] == "component" for x in items),
               "bloques": sum(x["type"] == "block" for x in items), "etiquetas": len(por), "familias": familias}
    if fichas:
        for clave in ("clase", "seguridad"):
            cuenta: dict[str, int] = {}
            for x in items:
                v = (fichas.get(x["name"]) or {}).get(clave, "sin leer")
                cuenta[v] = cuenta.get(v, 0) + 1
            r["por_" + clave] = cuenta
        ids: dict[str, int] = {}
        for x in items:
            for v in (fichas.get(x["name"]) or {}).get("variables", []):
                ids[v["id"]] = ids.get(v["id"], 0) + 1
        r["variables_frecuentes"] = dict(sorted(((k, n) for k, n in ids.items() if n >= 5 and not re.match(r"image\d+$", k)),
                                                key=lambda kv: -kv[1]))
    r["siguiente"] = 'registro.py buscar "" --etiqueta <etiqueta> lista una familia; buscar "lo que quiero" busca en todas'
    return r


def orden_usados(a) -> dict:
    todo = leer_json(USADOS, {}) or {}
    return {"videos": [{"proyecto": ruta, "nombre": d.get("nombre"), "elementos": d.get("items", {})} for ruta, d in todo.items()]}


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Busca, mira y trae elementos del registro de HyperFrames.")
    sub = ap.add_subparsers(dest="orden", required=True)
    b = sub.add_parser("buscar", help="busca por lo que hace (castellano o inglés)")
    b.add_argument("consulta", nargs="?", default="")
    b.add_argument("--tipo", choices=sorted(TIPOS))
    b.add_argument("--etiqueta", default="")
    b.add_argument("--clase", choices=["plantilla", "composicion", "recorte"], help="plantilla: se monta con variables")
    b.add_argument("--n", type=int, default=12)
    b.add_argument("--proyecto", default="", help="el vídeo en curso (para no contar lo suyo como «ya usado»)")
    b.add_argument("--rapido", action="store_true", help="sin leer los archivos del registro (solo nombre, descripción y etiquetas)")
    v = sub.add_parser("ver", help="variables, duración y cómo se usa un elemento")
    v.add_argument("nombre")
    v.add_argument("--proyecto", default="")
    t = sub.add_parser("traer", help="instala elementos en <proyecto>/hf/")
    t.add_argument("nombres", nargs="+")
    t.add_argument("--proyecto", required=True)
    f = sub.add_parser("familias", help="recuento por etiqueta")
    f.add_argument("--min", type=int, default=8, help="solo las etiquetas con al menos tantos elementos")
    f.add_argument("--rapido", action="store_true")
    sub.add_parser("usados", help="lo que ha traído ya cada vídeo")
    a = ap.parse_args()
    orden = {"buscar": orden_buscar, "ver": orden_ver, "traer": orden_traer, "familias": orden_familias, "usados": orden_usados}[a.orden]
    print(json.dumps(orden(a), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
