"""El guion técnico (plan.txt): lo lee, lo comprueba, le pone tiempos y saca lo que hay que producir.

  python plan.py revisar    --proyecto <carpeta>     ritmo, avisos y coste, sin tocar nada
  python plan.py voz        --proyecto <carpeta>     tomas de voz que faltan → voz/tanda.json
  python plan.py produccion --proyecto <carpeta>     fichas, fotos y clips que faltan → higgsfield/tandas/
  python plan.py montar     --proyecto <carpeta>     plan + voz + material → montaje/montaje.json
  python plan.py repaso     --proyecto <carpeta>     lo que se oye y se lee en cada plano → repaso.md
  python plan.py guion      --proyecto <carpeta>     la narración tal como se locuta → guion.md

Un plan largo se escribe por partes (<carpeta>/partes/*.txt, una por capítulo o por dos): cada orden las une en
plan.txt antes de leerlo, y los avisos dicen en qué parte y en qué línea («línea 177 (partes/05-06.txt:23)»).

El formato de plan.txt está en references/plan.md. En corto:

  @video titulo="…" idioma=es          == Título de capítulo
  @estilo acento=#e8a33d               > Una toma de narración (1-3 frases).
  @look <frase de look, en inglés>     V lugar/personaje | shot description in English | rotulo: PARÍS / 1925
  @personaje id "Nombre" | <inglés>    F lugar | still description | mov: push | en: "palabra"
  @lugar id "Nombre" | <inglés>        ~ 2.5        (silencio de 2,5 s; sus planos van debajo)
                                       T titulo | EL TÍTULO
Los planos escritos bajo una toma se reparten su duración (peso: 2 = el doble; en: "palabra" =
entra cuando se dice esa palabra).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import textwrap
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import asegurar_utf8, escribir_json, ffmpeg, leer_json  # noqa: E402
import vivo  # noqa: E402
import hf  # noqa: E402
from voz import archivo_toma, donde, medir_todo, reloj  # noqa: E402

TIPOS = {"V": "vídeo", "F": "foto", "A": "archivo", "T": "título", "C": "cita", "D": "dato", "M": "mapa",
         "B": "tablero", "L": "cronología", "S": "partido", "R": "ficha", "O": "pieza del tablero", "G": "gráfico libre",
         "H": "efecto del catálogo"}
CAPAS = ("rotulo", "nombre", "cifra", "linea", "credito", "dice", "hf")
LISTAS = {"con", "pin", "ruta", "letrero", "nodo", "enlace", "hito", "panel", "fila", "comparar", "punch", "cambia", "sfx"} | set(CAPAS)
TRANSICIONES = {"corte", "flash", "zoom", "barrido", "barrido-izq", "fundido", "glitch", "negro", "entrar"}
MOVIMIENTOS = {"push", "pull", "pan-izq", "pan-der", "tilt-arriba", "tilt-abajo", "push-izq", "push-der", "quieto", "fijo"}
VISTAS = {  # centro (lat, lon) y ancho en km
    "mundo": (18, 10, 40000), "europa": (50, 12, 4600), "europa-oeste": (47, 4, 2800), "africa": (2, 20, 9500),
    "asia": (35, 95, 9800), "norteamerica": (45, -98, 8200), "sudamerica": (-18, -60, 8200),
    "oriente-medio": (30, 45, 4600), "mediterraneo": (38, 15, 4200), "iberia": (40, -4, 1500),
    "centroamerica": (17, -85, 4200), "sudeste-asiatico": (10, 110, 5600), "oceania": (-25, 140, 7200),
}
SOLAPE = 0.4               # lo que un fundido adelanta la entrada del plano
PAUSA = 0.28               # silencio entre tomas
RITMO_MIN = 0.7            # por debajo, la cámara lenta se nota a saltos
ADELANTO_TABLERO = 0.3     # la cámara llega a una pieza del tablero un poco antes de que se nombre
PAUSA_FRASE = 0.45         # silencio entre dos frases de una misma toma: el mínimo por bloques, el fijo frase a frase
VIDEO_MIN = 0.35           # por debajo de esta parte del tiempo en vídeo, el plan avisa: el metraje es lo que da vida
CLIP_S = 10.0              # segundos de un clip de vídeo como mucho (se llena con los planos que quepan)
PLANO_MIN, PLANO_MAX = 2.0, 8.0     # lo que dura un plano de vídeo al generarlo: lo que ocupe en el montaje, entre estos topes
LECTURA_BASE, LECTURA_POR_S = 3.0, 2.6     # palabras que da tiempo a leer mientras se escucha: 3 + 2,6 por segundo
VACIAS = {"para", "como", "pero", "este", "esta", "esto", "estos", "estas", "esos", "esas", "unos", "unas", "desde", "hasta",
          "entre", "sobre", "cuando", "donde", "porque", "aunque", "tambien", "todo", "toda", "todos", "todas", "otro", "otra",
          "otros", "otras", "solo", "cada", "casi", "tras", "ante", "bajo", "segun", "hacia", "durante", "mientras", "ellos",
          "ellas", "aqui", "alli", "algo", "nada", "quien", "cual", "poco", "mucho", "tanto", "tiene", "tenia", "habia", "sido",
          "eran", "fue", "esta", "estaba", "with", "that", "this", "from", "they", "their", "have", "were"}
MINIMO = {"O": 1.2, "M": 2.6, "B": 3.0, "C": 2.6, "L": 2.6, "D": 2.0, "R": 2.2, "S": 1.6, "H": 2.0}   # segundos para que un gráfico se lea
COSTE = {"imagen": 2.5, "video_s": 2.0, "voz_tramo": 0.15, "voz_tramo_v4": 0.23, "voz_letras": 50}


def coste_voz(textos, voz: dict | None = None) -> float:
    """Lo que cobra Higgsfield por la voz: por cada 50 letras empezadas de cada petición, 0,15 créditos con el motor
    de serie y 0,23 con Eleven v4 (`@voz variante=elevenlabs_v4`).

    Una petición es un bloque de varias tomas (lo normal) o una frase (`@voz por=frase`)."""
    from voz import MODELOS_DIALOGO  # noqa: PLC0415
    tramo = COSTE["voz_tramo_v4"] if (voz or {}).get("variante") in MODELOS_DIALOGO else COSTE["voz_tramo"]
    return round(sum(math.ceil(max(1, len(t)) / COSTE["voz_letras"]) * tramo for t in textos), 2)


def coste_voz_de(plan: dict, proy: Path, tomas: set[int]) -> float:
    """Lo que costaría locutar esas tomas: por bloques, los bloques enteros que las contienen (por cada versión pedida)."""
    from voz import bloques_de, intentos, por_bloques  # noqa: PLC0415
    if por_bloques(plan["voz"]):
        return round(intentos(plan["voz"]) * coste_voz([b["texto"] for b in bloques_de(plan, proy)
                                                        if any(s["n"] in tomas for s in b["tomas"])], plan["voz"]), 2)
    return coste_voz([f["texto"] for c in plan["capitulos"] for s in c["segmentos"]
                      if s["tipo"] == "toma" and s["n"] in tomas for f in (s.get("frases") or [{"texto": s["texto"]}])],
                     plan["voz"])


def normal(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def clave(*partes: str) -> str:
    return hashlib.sha1("|".join(normal(p) for p in partes).encode()).hexdigest()[:8]


class ErrorPlan(Exception):
    pass


# ───────────────────────────── eco: lo que se lee, con lo que se dice ─────────────────────────────

def _aplanar(texto: str) -> tuple[str, list[int]]:
    """Texto sin tildes ni mayúsculas, y de qué carácter original sale cada letra."""
    letras, indices = [], []
    for i, c in enumerate(texto):
        for ch in unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode("ascii").lower():
            letras.append(ch)
            indices.append(i)
    return "".join(letras), indices


def _limpio(frase: str) -> str:
    frase = re.sub(r"(?<=\d)[.,](?=\d)", "", frase)                  # 7.300 → 7300
    return re.sub(r"\[\[|\]\]|[*«»\"“”]", "", frase).strip()


IDIOMA = "es"              # idioma de la narración (lo fija poner_tiempos); decide cómo se leen las cifras
_UNI = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece", "catorce",
        "quince", "dieciseis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidos", "veintitres",
        "veinticuatro", "veinticinco", "veintiseis", "veintisiete", "veintiocho", "veintinueve"]
_DEC = ["", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]
_CEN = ["", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos", "setecientos", "ochocientos",
        "novecientos"]


def en_letras(n: int) -> str:
    """Un entero como lo dice el narrador en castellano, sin tildes: 1637 → mil seiscientos treinta y siete."""
    if n < 30:
        return _UNI[n]
    if n < 100:
        d, u = divmod(n, 10)
        return _DEC[d] + (" y " + _UNI[u] if u else "")
    if n == 100:
        return "cien"
    if n < 1000:
        c, r = divmod(n, 100)
        return _CEN[c] + (" " + en_letras(r) if r else "")
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        cab = "mil" if m == 1 else re.sub(r"uno$", "un", en_letras(m)) + " mil"
        return cab + (" " + en_letras(r) if r else "")
    m, r = divmod(n, 1_000_000)
    cab = "un millon" if m == 1 else re.sub(r"uno$", "un", en_letras(m)) + " millones"
    return cab + (" " + en_letras(r) if r else "")


def dicho(frase: str) -> str | None:
    """La frase con sus cifras en palabras («5.000 florines» → «cinco mil florines»), o None si no lleva cifras."""
    if IDIOMA[:2] != "es" or not re.search(r"\d", frase or ""):
        return None
    # los símbolos, como se leen: 3,5 % → tres y medio por ciento; × 12 → por doce; 90 € → noventa euros
    for signo, palabra in (("%", " por ciento"), ("×", " por "), ("€", " euros"), ("$", " dolares"), ("£", " libras")):
        frase = frase.replace(signo, palabra)
    frase = re.sub(r"(?<=\d)\s*km\b", " kilometros", frase)

    def cambia(m: re.Match) -> str:
        entero, _, dec = m.group(0).partition(",")
        n = int(entero.replace(".", ""))
        if n > 999_999_999:
            return m.group(0)
        letras = en_letras(n)
        if dec:
            letras += " y medio" if dec == "5" else " coma " + en_letras(int(dec))
        return letras
    return re.sub(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?", cambia, frase)


def raices(frase: str) -> set[str]:
    """Raíces (5 letras) de las palabras con contenido de una frase (las cifras, también como se dicen)."""
    hablada = dicho(frase)
    plano, _ = _aplanar(_limpio(frase) + (" " + hablada if hablada else ""))
    return {w[:5] for w in re.findall(r"[a-z0-9]+", plano) if len(w) >= 4 and w not in VACIAS}


def localizar(frase: str, toma: str, desde: int = 0) -> int | None:
    """Dónde (carácter de la toma) se dice una frase: primero literal; si no, la primera palabra
    de la toma, a partir de `desde`, que comparte raíz con alguna palabra de la frase.
    Una cifra escrita en número («130», «5.000», «3,5») se busca como la dice el narrador."""
    hablada = dicho(re.sub(r"\[\[|\]\]|[*«»\"“”]", "", frase or ""))
    frase = _limpio(frase).rstrip(".,;:!?…")
    if not frase:
        return None
    t, idx = _aplanar(re.sub(r"(?<=\d)[.,](?=\d)", "\u2060", toma))   # mantiene posiciones; 7.300 se lee junto
    f = " ".join(_aplanar(frase)[0].split())
    k0 = next((k for k, i in enumerate(idx) if i >= desde), len(idx))
    k = t.find(f, k0) if f else -1
    if k >= 0:
        return idx[k]
    if hablada:
        f2 = " ".join(_aplanar(hablada.rstrip(".,;:!?…"))[0].split())
        k = t.find(f2, k0) if f2 else -1
        if k >= 0:
            return idx[k]
    objetivo = raices(frase) | (raices(hablada) if hablada else set())
    for m in re.finditer(r"[a-z0-9]+", t):
        w = m.group(0)
        if m.start() >= k0 and len(w) >= 4 and w not in VACIAS and w[:5] in objetivo:
            return idx[m.start()]
    return None


def _pieza(p: dict) -> str:
    base = normal(p["arg"].split(" ")[0]) if p.get("arg") else ""
    return {"ano": "año", "anio": "año", "documento": "papel", "periodico": "recorte"}.get(base, base)


def _marcadas(*textos: str) -> list[str]:
    return [m for t in textos for m in re.findall(r"\[\[(.+?)\]\]", t or "")]


CONTROL_LIBRE = {"tipo", "arg", "en", "peso", "trans", "mov", "musica", "zoom", "ancho", "alto", "inclina", "id", "dur", "fondo",
                 "foco", "sitio", "texto_en"}
_PROY: Path | None = None        # carpeta del proyecto (la fija leer): para abrir las plantillas de las piezas libres


def visibles(p: dict) -> list[str]:
    """De los textos que una pieza libre recibe en su línea, los que su plantilla enseña en pantalla. Los que
    solo usa de ancla (`data-cuando="{{dicho}}"`) o en su guion no cuentan como texto que haya que leer."""
    datos = parametros(p)
    arg = (p.get("arg") or "").strip()
    ruta = arg.split(None, 1)[1].strip() if p["tipo"] == "O" and " " in arg else arg
    try:
        plantilla = (_PROY / ruta).read_text(encoding="utf-8") if _PROY and ruta else ""
    except OSError:
        plantilla = ""
    if not plantilla:
        return list(datos.values())
    texto = re.sub(r"<(script|style)\b.*?</\1>", " ", plantilla, flags=re.S | re.I)
    texto = re.sub(r"<[^>]*>", " ", texto)
    claves = dict.fromkeys(re.findall(r"\{\{\s*([a-z_0-9]+)\s*(?:\|[^}]*)?\}\}", texto))
    return [datos[k] for k in claves if k in datos]


def parametros(p: dict) -> dict:
    """Los textos que una pieza libre recibe desde su línea: {{1}}, {{2}}… y {{clave}}."""
    datos: dict = {}
    n = 0
    for t in p["pos"]:
        m = re.match(r"^([a-z_][a-z_0-9]*):\s*(.*)$", t)
        if m:
            datos[m.group(1)] = m.group(2).strip()
        else:
            n += 1
            datos[str(n)] = t
    for k, v in p.items():
        if isinstance(v, str) and k not in CONTROL_LIBRE and not k.startswith("_"):
            datos.setdefault(k, v)
    return datos


def rellenar(html_txt: str, datos: dict, avisos: list[str], ln: int) -> str:
    """Pone en la plantilla de una pieza libre los textos de su línea (escapados)."""
    from html import escape  # noqa: PLC0415

    def cambio(m: re.Match) -> str:
        k = m.group(1)
        if k not in datos:
            if m.group(2) is None:                        # {{clave|valor por defecto}} no avisa
                avisos.append(f"línea {ln}: la pieza libre espera {{{{{k}}}}} y la línea no lo trae")
            return escape(m.group(2) or "", quote=True)
        return escape(re.sub(r"\[\[|\]\]|\*", "", datos[k]).strip(), quote=True)     # tal cual: 2.1 sigue siendo 2.1
    return re.sub(r"\{\{\s*([a-z_0-9]+)\s*(?:\|([^}]*))?\}\}", cambio, html_txt)


def _datos_hf(p: dict) -> dict:
    """Los campos de un plano `H nombre | variable: valor | …`: sus variables y sus ajustes (caja, cambia, en…)."""
    datos = hf.campos(p["pos"])
    for k, v in p.items():
        if k not in ("tipo", "arg", "pos") and not k.startswith("_") and isinstance(v, (str, list)):
            datos.setdefault(k, v)
    return datos


def textos_clave(p: dict) -> list[str]:
    """Lo primero que se lee de un plano, por orden: con eso se busca su sitio en la narración."""
    tipo, pos = p["tipo"], p["pos"]
    capas = [x for k in ("rotulo", "nombre", "cifra") for x in p.get(k, [])]
    capas += [vivo.capa_dice(x)["a"] for x in p.get("dice", [])]
    capas += [v for x in p.get("hf", []) for k, v in hf.de_capa(x)[1].items() if k in hf.TEXTOS and isinstance(v, str)]
    if tipo == "H":
        return [v for k, v in _datos_hf(p).items() if k in hf.TEXTOS and isinstance(v, str)]
    if tipo == "G":
        return visibles(p)
    if tipo == "O":
        pieza = _pieza(p)
        if pieza == "libre":
            return visibles(p)
        if pieza == "foto":
            return [p.get("pie", ""), p.get("apunte", "")]
        if pieza == "recorte":
            return [pos[0] if pos else ""] + _marcadas(p.get("cuerpo", ""), *pos[1:]) + [p.get("sub", "")]
        if pieza == "papel":
            return _marcadas(*pos) + [p.get("membrete", "")] + pos[:1]
        if pieza == "cifra":
            return pos[:1] + [p.get("etiqueta", ""), p.get("unidad", "")]
        if pieza == "mapa":
            return [x.split("@")[0] for x in p.get("pin", [])][::-1] + [p.get("leyenda", "")]
        return pos[:1]
    if tipo == "T":
        return pos[-1:] + pos[:-1]
    if tipo == "C":
        return _marcadas(*pos) + pos[:1]
    if tipo == "D":
        return pos[:1] + [p.get("etiqueta", ""), p.get("pre", "")]
    if tipo in ("V", "F", "A"):
        return capas + ([p.get("pie", "")] if tipo == "A" else [])
    return []


def palabras_en_pantalla(p: dict) -> float:
    """Cuántas palabras hay que leer en un plano (lo atenuado de un documento cuenta un tercio)."""
    def n(*textos) -> int:
        return sum(len(re.findall(r"[^\W_]+", re.sub(r"\[\[|\]\]|\*", "", str(t or "")))) for t in textos)
    tipo, pos = p["tipo"], p["pos"]
    total = float(n(*p.get("rotulo", []), *p.get("nombre", []), *p.get("cifra", [])))
    # el texto que entra palabra a palabra con la voz se lee mientras se oye: cuenta la mitad
    total += n(*[vivo.capa_dice(x)["a"].replace(" / ", " ") for x in p.get("dice", [])]) * 0.5
    for datos_hf in [hf.de_capa(x)[1] for x in p.get("hf", [])] + ([_datos_hf(p)] if tipo == "H" else []):
        con_voz = str(datos_hf.get("cues", "")).lower() == "voz"
        total += n(*[v for k, v in datos_hf.items() if k in hf.TEXTOS and isinstance(v, str)]) * (0.5 if con_voz else 1.0)
    if tipo == "A":
        total += n(p.get("pie")) * 0.34                  # el pie de una prueba real se mira, no se lee entero
    if tipo == "O":
        pieza = _pieza(p)
        if pieza == "foto":
            total += n(p.get("pie"), p.get("apunte")) + n(*[x.partition("=")[2] for x in p.get("con", [])])
        elif pieza == "recorte":
            cuerpo = p.get("cuerpo", "") or (pos[1] if len(pos) > 1 else "")
            marcas = n(*_marcadas(cuerpo))
            total += n(pos[:1], p.get("sub")) + marcas + (n(cuerpo) - marcas) * 0.34
        elif pieza == "papel":
            marcas = n(*_marcadas(*pos))
            total += marcas + (n(pos[:1]) - marcas) * 0.34 + n(p.get("membrete")) * 0.5 + n(p.get("lineas"), p.get("firma")) * 0.34
        elif pieza == "cifra":
            total += 1 + n(p.get("unidad"), p.get("etiqueta"))
        elif pieza == "mapa":
            total += n(*[x.split("@")[0] for x in p.get("pin", [])], p.get("leyenda"))
        elif pieza == "libre":
            total += n(*visibles(p))
        else:
            total += n(pos[:1], p.get("luego"), p.get("sub"))
    elif tipo == "G":
        total += n(*visibles(p))
    elif tipo == "T":
        total += n(*pos, p.get("pre"), p.get("sub"))
    elif tipo == "C":
        marcas = n(*_marcadas(*pos))
        total += marcas + (n(pos[:1]) - marcas) * 0.5 + n(p.get("fuente")) * 0.34
    elif tipo == "D":
        total += 1 + n(p.get("unidad"), p.get("etiqueta"), p.get("pre"))
    elif tipo == "R":
        total += n(*pos, p.get("rol"), *p.get("fila", []))
    elif tipo in ("B", "L", "S"):
        total += n(*p.get("nodo", []), *p.get("hito", []), *p.get("panel", [])) * 0.7
    return total


def sincronizar(r: dict, p: dict, toma: str, car_a_t, T: float, ini: float, fin: float, desde: int) -> None:
    """Pone en su palabra lo que se anima dentro del plano: marcas, sello, tecleo, rótulos y llegada de la ruta."""
    d = fin - ini

    def cuando(frase: str, margen: float = 0.0) -> float | None:
        pos_c = localizar(frase, toma, desde)
        if pos_c is None:
            pos_c = localizar(frase, toma, 0)
        return None if pos_c is None else T + car_a_t(pos_c) - ini - margen

    if r.get("html"):
        r["cuando"] = {}
        for frase in dict.fromkeys(re.findall(r'data-(?:cuando|sale|arranca|hasta)="([^"]+)"', r["html"]) + re.findall(r'\bT\("([^"]+)"\)', r["html"])):
            if frase == "fin":
                continue
            t_f = cuando(frase, 0.06)
            if t_f is not None and -0.6 <= t_f < d:      # la primera palabra de la toma cae en 0 (o un pelo antes)
                r["cuando"][frase] = round(max(0.0, t_f), 3)
        # textos que entran palabra a palabra con la voz (data-con="voz"): el segundo de cada palabra
        r["voz"] = {}
        for texto in vivo.textos_con_voz(r["html"]):
            ts = vivo.tiempos_palabras(texto, toma, car_a_t, T, ini, d, dicho, desde)
            if ts:
                r["voz"][texto] = ts
    for s in r.get("sfx") or []:                         # un sonido puesto a mano, cuando se dice su frase
        if s.get("en"):
            t_s = cuando(s.pop("en"))
            if t_s is not None:
                s["t"] = round(t_s + float(s.get("t", 0.0)), 3)
    mus = r.get("musica")
    if mus and mus.get("en"):                            # la música baja cuando se dice esa frase (banda.py)
        t_m = cuando(mus["en"])
        if t_m is not None:
            mus["t"] = round(t_m, 3)
    if r["tipo"] in ("O", "G") and r.get("pieza") not in ("foto", "sello", "vuelve", "vista", "mapa", "año", "texto"):
        # el texto de la pieza no se enseña antes de que se diga: entra con la primera de sus palabras que suena
        # `texto_en: "palabras"` lo decide quien dirige (p. ej. cuando el texto resume y no repite); `texto_en: ya`
        # lo deja puesto desde que la pieza entra
        a_mano = (p.get("texto_en") or "").strip()
        if a_mano.lower() in ("ya", "principio", "0"):
            r["texto_t"] = 0.0
        for c in ([a_mano] if a_mano else [x for x in textos_clave(p) if x]):
            if "texto_t" in r:
                break
            t_x = cuando(c, 0.05)
            if t_x is None:
                continue
            if t_x < d:                                   # dicho antes de que la pieza entre: se lee nada más llegar
                r["texto_t"] = round(max(0.0, t_x), 3)
                break
    if r["tipo"] == "T" and r.get("variante") == "dice":
        ts = vivo.tiempos_palabras(r.get("texto", ""), toma, car_a_t, T, ini, d, dicho, desde)
        if ts:
            r["palabras"] = ts
    def tiempos_hf(h: dict, base: float) -> None:
        """Las variables de tiempo de un efecto del catálogo, en segundos desde que se monta (`base`: cuándo, dentro del plano)."""
        valores = h["vars"]
        if h.get("cues_voz") and h.get("texto"):
            ts_h = vivo.tiempos_palabras(h["texto"], toma, car_a_t, T, ini, d, dicho, desde)
            if ts_h:                                        # cada palabra aterriza cuando se dice
                valores["cues"] = ",".join(f"{max(0.05, x - base):.2f}" for x in ts_h)
        for k, v in list(valores.items()):
            if k.endswith("_at") and isinstance(v, str):    # draw_at: "frase de la narración"
                t_v = cuando(v, 0.08)
                if t_v is None:
                    valores.pop(k)
                else:
                    valores[k] = round(max(0.3, t_v - base), 2)
        clave_hf = next((valores[k] for k in ("keyword", "emphasis_word") if isinstance(valores.get(k), str) and valores[k].strip()), None)
        if clave_hf and "draw_at" not in valores:           # la palabra clave se marca cuando se dice
            t_v = cuando(clave_hf, 0.08)
            if t_v is not None:
                valores["draw_at"] = round(max(0.6, t_v - base), 2)

    if r["tipo"] == "H":
        tiempos_hf(r["hf"], 0.0)
    for capa in r.get("capas") or []:
        if capa["tipo"] == "hf":
            ts = (vivo.tiempos_palabras(capa["texto"], toma, car_a_t, T, ini, d, dicho, desde) if capa.get("texto") else None)
            t_c = cuando(capa["en"], 0.1) if capa.get("en") else (ts[0] - 0.25 if ts else None)
            if t_c is not None and 0.0 < t_c < d - 0.5:
                capa["t"] = round(t_c, 3)
            tiempos_hf(capa, float(capa.get("t", 0.0)))
            continue
        if capa["tipo"] == "dice":
            # cada palabra, cuando se dice; la capa entra con la primera
            ts = vivo.tiempos_palabras(capa["a"], toma, car_a_t, T, ini, d, dicho, desde)
            if ts:
                capa["t"] = max(0.0, round(ts[0] - 0.04, 3))
                capa["palabras"] = [round(x - capa["t"], 3) for x in ts]
            continue
        t_c = cuando(" ".join(x for x in (capa.get("a"), capa.get("b")) if x), 0.12)
        if t_c is not None and 0.0 < t_c < d - 0.6:
            capa["t"] = round(t_c, 3)
        elif t_c is not None and d - 0.6 <= t_c < d + 0.4 and d > 1.4:
            capa["t"] = round(d - 1.0, 3)      # se dice al final del plano: entra justo antes, no desde el principio
    if r["tipo"] == "A" and r.get("pie"):
        t_p = cuando(r["pie"], 0.1)
        if t_p is not None and 0.2 < t_p < d - 0.3:
            r["pie_t"] = round(t_p, 3)
    if r["tipo"] == "O":
        pieza = r.get("pieza")
        if "resalte_t" not in r and "[[" in str(r.get("texto", "")):
            for frase in _marcadas(r["texto"]):
                t_m = cuando(frase, 0.1)
                if t_m is not None:
                    r["resalte_t"] = round(min(max(0.25, t_m), max(0.25, d - 0.5)), 3)
                    break
        if pieza == "foto" and r.get("pie"):
            t_p = cuando(r["pie"], 0.1)
            if t_p is not None and 0.2 < t_p < d - 0.3:
                r["pie_t"] = round(t_p, 3)
        if pieza == "sello":
            t_s = cuando(r["texto"])
            if t_s is not None and t_s < d - 0.2:
                r["golpe_t"] = round(max(0.2, t_s), 3)
        elif pieza == "texto":
            teclas, k = [], desde
            for m in re.finditer(r"\S+", r["texto"]):
                pos_c = localizar(m.group(0), toma, k)
                if pos_c is None:
                    continue
                t_p = T + car_a_t(pos_c) - ini
                if 0.05 <= t_p <= d and (not teclas or t_p > teclas[-1][1]):
                    teclas.append([m.start(), round(t_p, 3)])
                    k = pos_c + 1
            if len(teclas) >= max(1, len(r["texto"].split()) * 0.6):
                teclas[0][0] = 0
                r["teclas"] = teclas
            if r.get("luego") and "tachar_t" not in r:
                t_l = cuando(r["luego"], 0.05)
                if t_l is not None and 0.5 < t_l < d:
                    r["tachar_t"] = round(max(0.4, t_l - 0.3), 3)
        elif pieza == "mapa":
            for ruta in r.get("rutas") or []:
                t_r = cuando(ruta["a"])
                if t_r is not None and 0.6 < t_r < d:
                    ruta["llegada"] = round(t_r, 3)
    elif r["tipo"] == "C" and "resalte_t" not in r:
        for frase in _marcadas(r.get("texto", "")):
            t_m = cuando(frase, 0.1)
            if t_m is not None:
                r["resalte_t"] = round(min(max(0.3, t_m), max(0.3, d - 0.6)), 3)
                break


# ───────────────────────────── lectura ─────────────────────────────

def _atributos(texto: str) -> tuple[str, dict]:
    """'París@48,2 pos=izq mudo' → ('París@48,2', {'pos': 'izq', 'mudo': True})"""
    attrs: dict = {}

    def quita(m):
        v = m.group(2)
        attrs[m.group(1)] = v[1:-1] if v.startswith('"') else v
        return ""
    resto = re.sub(r'\b([a-z_][a-z0-9_]*)=("[^"]*"|\S+)', quita, texto)
    return " ".join(resto.split()), attrs


def _marca_musica(valor: str, ln: int) -> dict:
    """`musica: rompe` (la música de la intro rompe al entrar este plano), `musica: cumbre` (su cumbre cae aquí: el
    título), `musica: baja [0.5]` (baja mientras dura el plano y vuelve) o `musica: baja 0.32 "frase" [2.0]` (baja
    cuando se dice la frase, esos segundos)."""
    m = re.fullmatch(r'\s*(rompe|cumbre|baja)(?:\s+([0-9.,]+))?(?:\s+"([^"]+)")?(?:\s+([0-9.,]+))?\s*', valor or "")
    if not m:
        raise ErrorPlan(f'línea {ln}: no entiendo «musica: {valor}» (valen rompe, cumbre, baja [nivel] y baja nivel "frase" [segundos])')
    marca: dict = {"que": m.group(1)}
    if m.group(2):
        marca["nivel"] = float(m.group(2).replace(",", "."))
    if m.group(3):
        marca["en"] = m.group(3)
    if m.group(4):
        marca["dura"] = float(m.group(4).replace(",", "."))
    return marca


def _num(valor: str, clave: str, ln: int) -> float | str:
    """Un ajuste de `@musica`: número si lo es (con coma o punto), texto si no."""
    try:
        return float(str(valor).replace(",", "."))
    except ValueError:
        if clave in ("rompe", "frase", "cumbre", "sube", "cruce"):
            raise ErrorPlan(f"línea {ln}: @musica {clave}= espera segundos o decibelios, no «{valor}»") from None
        return valor


def unir_partes(proy: Path) -> list[tuple[int, str]] | None:
    """Un plan largo se escribe por partes (`<PROYECTO>/partes/*.txt`, en orden de nombre; o en el de `partes/orden.txt`,
    un nombre por línea, si existe): aquí se unen en `plan.txt` antes de leerlo, con una línea de comentario delante de
    cada parte. Devuelve dónde empieza cada parte en `plan.txt`, para que los avisos digan «partes/03-04.txt:12»; None
    si el plan no va por partes."""
    carpeta = proy / "partes"
    if not carpeta.is_dir():
        return None
    orden = carpeta / "orden.txt"
    if orden.exists():
        nombres = [x.strip() for x in orden.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("//")]
        partes = [carpeta / n for n in nombres]
        faltan = [n for n, f in zip(nombres, partes) if not f.exists()]
        if faltan:
            raise ErrorPlan(f"partes/orden.txt nombra partes que no existen: {', '.join(faltan)}")
    else:
        partes = sorted(f for f in carpeta.glob("*.txt") if f.name != "orden.txt")
    if not partes:
        return None
    lineas = ["// plan.txt se escribe solo con partes/*.txt: los cambios se hacen en las partes (plan.py las une cada vez)"]
    mapa: list[tuple[int, str]] = []
    for f in partes:
        lineas.append(f"// ── partes/{f.name} ──")
        mapa.append((len(lineas) + 1, f.name))
        lineas += f.read_text(encoding="utf-8").splitlines()
    texto = "\n".join(lineas) + "\n"
    ruta = proy / "plan.txt"
    if not ruta.exists() or ruta.read_text(encoding="utf-8") != texto:
        ruta.write_text(texto, encoding="utf-8", newline="\n")
    return mapa


def en_partes(texto: str, mapa: list[tuple[int, str]] | None) -> str:
    """«línea 177» → «línea 177 (partes/05-06.txt:23)» cuando el plan va por partes."""
    if not mapa:
        return texto

    def cambia(m):
        n = int(m.group(1))
        inicio, nombre = max(((a, b) for a, b in mapa if a <= n), default=(None, None))
        return m.group(0) if inicio is None else f"{m.group(0)} (partes/{nombre}:{n - inicio + 1})"
    return re.sub(r"línea (\d+)(?! \(partes/)", cambia, texto)


def _ab(texto: str) -> tuple[str, str]:
    a, _, b = texto.partition(" / ")
    return a.strip(), b.strip()


def partir_frases(texto: str) -> tuple[str, list[dict]]:
    """Las frases de una toma y la pausa que sigue a cada una.

    La voz se pide por bloques de varias tomas (así no cambia de acento de una frase a otra) y después se corta en
    los silencios: entre dos frases, `[0.8]` deja esa pausa exacta; sin nada, se respeta la que hizo la voz con un
    mínimo, el de `@voz pausa_frase=` (0,45 s). Con `@voz por=frase` cada frase se locuta por separado, como antes,
    y esa pausa es fija.
    """
    trozos = re.split(r"\s*\[(\d+(?:[.,]\d+)?)\]\s*", texto)             # texto, pausa, texto, pausa…
    frases: list[dict] = []
    for i in range(0, len(trozos), 2):
        bloque = trozos[i].strip()
        pausa = float(trozos[i + 1].replace(",", ".")) if i + 1 < len(trozos) else None
        partes = [x.strip() for x in re.split(r"(?<=[.!?…])\s+(?=[\"«“¿¡A-ZÁÉÍÓÚÑ0-9])", bloque) if x.strip()]
        for j, x in enumerate(partes):
            frases.append({"texto": x, "pausa": pausa if j == len(partes) - 1 else None})
    return " ".join(f["texto"] for f in frases), frases


def nombres_de_frases(seg: dict) -> list[str]:
    """t007 si la toma es una sola frase; t007a, t007b… si son varias."""
    k = f"t{seg['n']:03d}"
    n = len(seg.get("frases") or [])
    return [k] if n <= 1 else [k + chr(97 + i) for i in range(n)]


def juntar_voces(proy: Path, plan: dict) -> list[str]:
    """Deja cada toma en su archivo (voz/tNNN.mp3) con sus pausas: cortándola de su bloque o uniendo sus frases.

    Por bloques (lo normal), cada bloque que ya ha llegado se trocea en sus tomas. Las tomas cuyo bloque aún no está
    (un proyecto locutado frase a frase, o `@voz por=frase`) se unen con sus frases sueltas, como antes.
    """
    from comun import log  # noqa: PLC0415
    from voz import juntar_toma, montar_bloques, por_bloques  # noqa: PLC0415
    carpeta = proy / "voz"
    pausa_frase = float(plan["voz"].get("pausa_frase", PAUSA_FRASE))
    de_bloque: set[int] = set()
    unidas: list[str] = []
    if por_bloques(plan["voz"]):
        try:
            r = montar_bloques(proy, plan, pausa_frase)
            de_bloque, unidas = r["tomas"], list(r["cortadas"])
        except (OSError, RuntimeError) as e:
            log(f"[voz] no pude trocear los bloques de voz: {e}")
    hechas = leer_json(carpeta / "huellas.json", {}) or {}
    uniones = leer_json(carpeta / "uniones.json", {}) or {}
    cambio = False
    for cap in plan["capitulos"]:
        for seg in cap["segmentos"]:
            frases = seg.get("frases") or []
            if seg["tipo"] != "toma" or len(frases) < 2 or seg["n"] in de_bloque:
                continue
            k = f"t{seg['n']:03d}"
            partes = []
            for nombre, fr in zip(nombres_de_frases(seg), frases):
                archivo = next((carpeta / f"{nombre}{ext}" for ext in (".mp3", ".wav", ".m4a", ".flac") if (carpeta / f"{nombre}{ext}").exists()), None)
                if archivo is None or hechas.get(nombre) != huella(fr["texto"], plan["voz"]):
                    partes = []
                    break
                partes.append((archivo, fr["pausa"] if fr["pausa"] is not None else pausa_frase))
            if not partes:
                continue
            firma = "|".join(f"{a.name}:{a.stat().st_size}:{p:.2f}" for a, p in partes)
            destino = carpeta / f"{k}.mp3"
            if uniones.get(k) == firma and destino.exists():
                continue
            for viejo in carpeta.glob(f"{k}.*"):
                if viejo.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac"):
                    viejo.unlink()
            juntar_toma(destino, partes)
            uniones[k] = firma
            unidas.append(k)
            cambio = True
    if cambio:
        escribir_json(carpeta / "uniones.json", uniones)
    return unidas


_MAPA_PARTES: list[tuple[int, str]] | None = None      # dónde empieza cada parte en plan.txt (unir_partes)


def leer(ruta: Path) -> dict:
    globals()["_PROY"] = ruta.parent
    globals()["_MAPA_PARTES"] = unir_partes(ruta.parent)
    plan = {"video": {"titulo": ruta.parent.name, "idioma": "es", "fps": 24}, "estilo": {}, "look": "",
            "personajes": {}, "lugares": {}, "texturas": {}, "ilustraciones": {}, "voz": {}, "modelos": {}, "capitulos": []}
    cap = None
    seg = None
    n_toma = 0
    for n, cruda in enumerate(ruta.read_text(encoding="utf-8").splitlines(), start=1):
        linea = cruda.strip()
        if not linea or linea.startswith("//"):
            continue
        try:
            if linea.startswith("@"):
                orden, _, resto = linea[1:].partition(" ")
                resto = resto.strip()
                if orden == "mundo":
                    if cap is None:
                        cap = {"titulo": "", "segmentos": []}
                        plan["capitulos"].append(cap)
                    tipo_m, attrs = _atributos(resto)
                    cap["mundo"] = {"tipo": (tipo_m or "corcho").strip(), **attrs}
                elif orden in ("video", "estilo", "voz", "modelos"):
                    _, attrs = _atributos(resto)
                    plan[orden].update(attrs)
                elif orden in ("musica", "música"):             # la banda sonora: banda.py la monta con los tiempos reales
                    _, attrs = _atributos(resto)
                    mus = plan.setdefault("musica", {"pistas": []})
                    if attrs.get("intro"):
                        mus["intro"] = {k: (v if k == "intro" else _num(v, k, n)) for k, v in attrs.items()}
                        mus["intro"]["archivo"] = mus["intro"].pop("intro")
                    elif attrs.get("pista"):
                        mus["pistas"].append({"archivo": attrs["pista"], "desde": attrs.get("desde", "")})
                    else:
                        for k, v in attrs.items():
                            mus[k] = _num(v, k, n)
                elif orden == "look":
                    plan["look"] = resto
                elif orden == "textura":
                    tid, _, desc = resto.partition("|")
                    if not tid.strip() or not desc.strip():
                        raise ErrorPlan("se espera: @textura id | surface description in English")
                    plan["texturas"][tid.strip()] = desc.strip()
                elif orden in ("ilustracion", "ilustración"):
                    trozos = [t.strip() for t in resto.split(" | ")]
                    if len(trozos) < 2 or not trozos[0] or not trozos[1]:
                        raise ErrorPlan("se espera: @ilustracion id | subject and medium in English | fondo: blanco")
                    il = {"desc": trozos[1], "fondo": "blanco", "forma": "1:1", "como": ""}
                    for t in trozos[2:]:
                        k, _, v = t.partition(":")
                        k, v = normal(k), v.strip()
                        if k == "forma" and re.fullmatch(r"\d+:\d+", v):
                            il["forma"] = v
                        elif k == "fondo" and normal(v) in ("blanco", "negro"):
                            il["fondo"] = normal(v)
                        elif k == "como" and v:
                            il["como"] = v.lstrip("@").removeprefix("ilustracion-")
                        else:
                            raise ErrorPlan(f"no entiendo «{t}» en @ilustracion (valen fondo: blanco|negro, forma: 3:4, como: otra)")
                    plan["ilustraciones"][trozos[0]] = il
                elif orden in ("personaje", "lugar"):
                    m = re.match(r'(\S+)\s+"([^"]*)"\s*\|\s*(.+)$', resto)
                    if not m:
                        raise ErrorPlan(f'se espera: @{orden} id "Nombre" | description in English')
                    plan["personajes" if orden == "personaje" else "lugares"][m.group(1)] = {
                        "nombre": m.group(2), "desc": m.group(3).strip()}
                else:
                    raise ErrorPlan(f"orden desconocida @{orden}")
            elif linea.startswith("=="):
                cap = {"titulo": linea.lstrip("=").strip(), "segmentos": []}
                plan["capitulos"].append(cap)
                seg = None
            elif linea.startswith(">") or linea.startswith("~"):
                if cap is None:
                    cap = {"titulo": "", "segmentos": []}
                    plan["capitulos"].append(cap)
                if linea.startswith(">"):
                    texto, attrs = linea[1:].strip(), {}
                    if " | " in texto:
                        texto, _, cola = texto.partition(" | ")
                        for trozo in cola.split(" | "):
                            k, _, v = trozo.partition(":")
                            attrs[k.strip()] = v.strip()
                    n_toma += 1
                    limpio, frases = partir_frases(texto.strip())
                    seg = {"tipo": "toma", "n": n_toma, "texto": limpio, "frases": frases,
                           "pausa": float(attrs.get("pausa", PAUSA)), "planos": [], "linea": n}
                    if normal(attrs.get("voz", "")) == "aparte":
                        seg["aparte"] = True          # su propio bloque de voz (voz.bloques_de): no toca los demás
                else:
                    seg = {"tipo": "silencio", "dur": float(linea[1:].strip().replace(",", ".") or 2), "planos": [], "linea": n}
                cap["segmentos"].append(seg)
            else:
                if seg is None:
                    raise ErrorPlan("un plano tiene que ir debajo de una toma (>) o de un silencio (~)")
                seg["planos"].append(_plano(linea, n))
        except ErrorPlan as err:
            raise ErrorPlan(f"plan.txt, línea {n}: {err}\n    {linea}") from None
    return plan


def _plano(linea: str, n: int) -> dict:
    trozos = [t.strip() for t in linea.split(" | ")]
    cabeza = trozos[0].split(None, 1)
    tipo = cabeza[0].upper()
    if tipo not in TIPOS:
        raise ErrorPlan(f"tipo de plano desconocido «{cabeza[0]}» (valen {', '.join(TIPOS)})")
    p: dict = {"tipo": tipo, "arg": cabeza[1].strip() if len(cabeza) > 1 else "", "pos": [], "_ln": n}
    for t in trozos[1:]:
        t = re.sub(r"^música:", "musica:", t)
        m = re.match(r"^([a-z_]+):\s*(.*)$", t)
        if m and (m.group(1) in LISTAS or m.group(1) in (
                "peso", "en", "trans", "mov", "musica", "fondo", "sub", "pre", "de", "etiqueta", "fuente", "cabecera", "variante",
                "unidad", "centro", "ancho", "resaltar", "tenues", "zoom", "leyenda", "rol", "img", "foco", "dur",
                "resalte", "vista", "pie", "apunte", "membrete", "firma", "marca", "sobre", "luego", "id", "lineas",
                "cuerpo", "tacha_en", "alto", "inclina", "sitio", "dura", "texto_en", "lado", "caja")):
            k, v = m.group(1), m.group(2).strip()
            if k in LISTAS:
                p.setdefault(k, []).append(v)
            else:
                p[k] = v
        else:
            p["pos"].append(t)
    if p.get("trans") and p["trans"] not in TRANSICIONES:
        raise ErrorPlan(f"transición desconocida «{p['trans']}» (valen {', '.join(sorted(TRANSICIONES))})")
    if p.get("mov") and p["mov"] not in MOVIMIENTOS:
        raise ErrorPlan(f"movimiento desconocido «{p['mov']}» (valen {', '.join(sorted(MOVIMIENTOS))})")
    return p


# ───────────────────────────── voz ─────────────────────────────

def huella(texto: str, voz: dict) -> str:
    """Lo que identifica una frase ya locutada (`@voz por=frase`). Los bloques llevan la suya: `voz.huella_bloque`."""
    variante = str(voz.get("variante", "") or "")
    cola = "|" + variante if variante and variante != "elevenlabs" else ""      # las huellas de antes siguen valiendo
    return hashlib.sha1((texto.strip() + "|" + str(voz.get("id", "")) + cola).encode()).hexdigest()[:10]


def medir_voz(proy: Path, plan: dict) -> dict:
    """Duración, pausas y (si hay transcriptor) palabras de cada toma; se guarda en voz/medidas.json."""
    tomas = [{"n": s["n"], "texto": s["texto"]} for c in plan["capitulos"] for s in c["segmentos"] if s["tipo"] == "toma"]
    return medir_todo(proy, tomas, plan["video"].get("idioma", "es"))


# ───────────────────────────── material ─────────────────────────────

class Material:
    """Lo que ya existe en el proyecto: clips troceados, imágenes y la tabla de producción."""

    def __init__(self, proy: Path):
        self.proy = proy
        self.clips = leer_json(proy / "higgsfield" / "clips" / "clips.json", {}) or {}
        self.tabla = leer_json(proy / "higgsfield" / "produccion.json", {}) or {}
        self.fotogramas = proy / "higgsfield" / "fotogramas"

    def subplano(self, ref: str) -> dict | None:
        m = re.match(r"^([\w-]+)\.(\d+)$", ref)
        if not m or m.group(1) not in self.clips:
            return None
        c = self.clips[m.group(1)]
        for p in c["planos"]:
            if p["n"] == int(m.group(2)):
                return {"archivo": c["archivo"], "entrada": p["entrada"], "salida": p["salida"]}
        return None

    def imagen(self, ref: str) -> str | None:
        """@k01.3 (un fotograma del plano), @nombre (higgsfield/imagenes o archivo/) o una ruta."""
        ref = ref.lstrip("@").strip()
        sub = self.subplano(ref)
        if sub:
            self.fotogramas.mkdir(parents=True, exist_ok=True)
            destino = self.fotogramas / f"{ref.replace('.', '-')}.jpg"
            if not destino.exists():
                t = sub["entrada"] + (sub["salida"] - sub["entrada"]) * 0.55
                ffmpeg("-ss", f"{t:.3f}", "-i", sub["archivo"], "-frames:v", "1", "-q:v", "2", "-update", "1", str(destino), timeout=120)
            return str(destino)
        cand = [self.proy / ref, Path(ref)]
        cand += [self.proy / f"{ref}{ext}" for ext in (".png", ".jpg", ".jpeg", ".webp")]      # @archivo/foto, sin extensión
        for carpeta in ("higgsfield/imagenes", "archivo", "imagenes"):
            for ext in ("", ".png", ".jpg", ".jpeg", ".webp"):
                cand.append(self.proy / carpeta / f"{ref}{ext}")
        for c in cand:
            if c.is_file():
                return str(c.resolve())
        return None


# ───────────────────────────── resolver ─────────────────────────────

def _capas(p: dict) -> list[dict]:
    capas = []
    for txt in p.get("rotulo", []):
        a, b = _ab(txt)
        capas.append({"tipo": "rotulo", "a": a, "b": b})
    for txt in p.get("nombre", []):
        m = re.search(r"@\s*(\d+)\s*,\s*(\d+)\s*$", txt)
        x, y = (int(m.group(1)), int(m.group(2))) if m else (6, 70)
        a, b = _ab(txt[:m.start()] if m else txt)
        capas.append({"tipo": "nombre", "a": a, "b": b, "x": x, "y": y})
    for txt in p.get("cifra", []):
        resto, attrs = _atributos(txt)
        lado = "izq" if resto.endswith(" izq") else ""
        a, b = _ab(resto[:-4] if lado else resto)
        capas.append({"tipo": "cifra", "a": a, "b": b, "lado": lado or attrs.get("lado", "")})
    for txt in p.get("linea", []):
        años = [x.strip() for x in txt.split(",") if x.strip()]
        actual = next((i for i, a in enumerate(años) if a.endswith("*")), len(años) - 1)
        capas.append({"tipo": "linea", "años": [a.rstrip("*") for a in años], "actual": actual})
    for txt in p.get("credito", []):
        capas.append({"tipo": "credito", "a": txt})
    for txt in p.get("dice", []):
        capas.append(vivo.capa_dice(txt))
    for txt in p.get("hf", []):
        nombre, datos = hf.de_capa(txt)
        capas.append({"tipo": "hf", "nombre": nombre, "_datos": datos})
    return capas


def _coord(txt: str) -> tuple[str, float, float]:
    m = re.match(r"^(.*?)@\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*$", txt)
    if not m:
        raise ErrorPlan(f"se espera Nombre@latitud,longitud y pone «{txt}»")
    return m.group(1).strip(), float(m.group(2)), float(m.group(3))


def _sfx(txt: str) -> dict:
    """`sfx: golpe-grave` · `sfx: subida -1.2` · `sfx: golpe "noventa mil" vol=0.7` → un sonido puesto a mano.

    El nombre es el de un efecto de serie o de <PROYECTO>/sfx/. Sin más, suena al entrar el plano; con un número,
    esos segundos después (negativo: antes); con una frase entre comillas, cuando el narrador la dice (y el número,
    si lo hay, cuenta desde ahí)."""
    resto = txt.strip()
    s: dict = {"nombre": "", "t": 0.0, "vol": 1.0}
    m = re.search(r'"([^"]+)"', resto)
    if m:
        s["en"] = m.group(1)
        resto = resto[:m.start()] + resto[m.end():]
    m = re.search(r"\bvol=([0-9.,]+)", resto)
    if m:
        s["vol"] = float(m.group(1).replace(",", "."))
        resto = resto[:m.start()] + resto[m.end():]
    trozos = resto.split()
    if not trozos:
        raise ErrorPlan('falta el nombre del sonido: sfx: golpe-grave · sfx: subida -1.2 · sfx: golpe "frase"')
    s["nombre"] = trozos[0]
    if len(trozos) > 1:
        try:
            s["t"] = float(trozos[1].replace(",", "."))
        except ValueError:
            raise ErrorPlan(f"sfx: no entiendo «{trozos[1]}» (se espera un número de segundos)") from None
    return s


def _videos_html(html: str, mat: Material, avisos: list[str], ln: int) -> tuple[str, list[dict]]:
    """Los planos de vídeo que una pieza propia lleva dentro, en marcha: `<video src="@k02.1"></video>`.

    Cada uno llena la caja en la que está (dale a esa caja `position`, medidas y `overflow: hidden`) y corre mientras
    dura el plano; con `data-arranca="frase de la narración"` arranca cuando se dice esa frase (para un panel que se
    abre más tarde) y con `data-hasta="frase"` se acaba ahí (para poner otro vídeo encima, en la misma caja, cuando
    el primero no da para todo el plano). Devuelve el HTML con cada vídeo numerado y la lista de lo que hay que montar."""
    videos: list[dict] = []

    def cambia(m: re.Match) -> str:
        sub = mat.subplano(m.group(2))
        if not sub:
            avisos.append(f"línea {ln}: la pieza lleva dentro el vídeo @{m.group(2)} y ese plano no existe (se nombra como en "
                          f"una línea V: @k02.1)")
            return m.group(0)
        arranca = re.search(r'\bdata-arranca="([^"]*)"', m.group(0))
        hasta = re.search(r'\bdata-hasta="([^"]*)"', m.group(0))
        videos.append({"ref": m.group(2), "archivo": sub["archivo"], "entrada": sub["entrada"], "salida": sub["salida"],
                       "arranca": arranca.group(1) if arranca else "", "hasta": hasta.group(1) if hasta else ""})
        return f'{m.group(1)}data-vivo="{len(videos) - 1}"{m.group(3)}'

    return re.sub(r'(<video\b[^>]*?)\bsrc="@([\w-]+\.\d+)"([^>]*>)', cambia, html), videos


def _recursos_html(html: str, mat: Material, avisos: list[str], ln: int) -> dict:
    """Las imágenes del proyecto que usa una pieza libre: url(@textura-marmol), src="@k01.3"…"""
    recursos = {}
    for marca in dict.fromkeys(re.findall(r"(?<=[(\"'])@\w[\w.\-/]*(?=[)\"'])", html)):
        ruta = mat.imagen(marca)
        recursos[marca] = ruta or ""
        if not ruta:
            avisos.append(f"línea {ln}: la pieza libre usa {marca} y esa imagen todavía no existe")
    return recursos


def resolver_plano(p: dict, mat: Material, plan: dict, avisos: list[str]) -> dict:
    """Pasa un plano del guion técnico a la forma que entiende construir.py (sin tiempos)."""
    tipo, arg, pos = p["tipo"], p["arg"], p["pos"]
    r: dict = {"tipo": tipo, "capas": _capas(p), "_ln": p["_ln"]}
    try:
        for capa in r["capas"]:
            if capa["tipo"] == "hf":                       # un efecto del catálogo encima del metraje
                datos = capa.pop("_datos")
                capa.update(hf.resolver(capa["nombre"], datos, mat.proy, avisos, p["_ln"]))
                capa["a"] = capa["texto"]
                for k in ("en", "dura"):
                    if datos.get(k):
                        capa[k] = datos[k]
        if tipo == "H":                                    # un efecto del catálogo como plano
            if not arg.strip():
                raise ErrorPlan("falta el nombre del efecto: H per-word-rise | text: … (búscalo con registro.py buscar)")
            r["hf"] = hf.resolver(arg.strip(), _datos_hf(p), mat.proy, avisos, p["_ln"])
            r["texto"] = r["hf"]["texto"]
    except hf.ErrorHf as err:
        raise ErrorPlan(str(err)) from None
    for k in ("trans", "mov"):
        if p.get(k):
            r[k] = p[k]
    if p.get("musica"):                                  # una marca para la banda sonora (banda.py): rompe, cumbre, baja
        r["musica"] = _marca_musica(p["musica"], p["_ln"])
    if p.get("sfx"):                                     # sonidos puestos a mano: valen en cualquier plano
        r["sfx"] = [_sfx(x) for x in p["sfx"]]
    if p.get("fondo") and p["fondo"].strip().lower() in ("sigue", "vivo", "anterior"):
        r["fondo_sigue"] = True                          # el metraje anterior sigue debajo, desenfocado (poner_tiempos)
    elif p.get("fondo"):
        f = mat.imagen(p["fondo"])
        if f:
            r["fondo"] = f
            sub = mat.subplano(p["fondo"].lstrip("@").strip())
            if sub:                                       # un plano de vídeo como fondo: sigue moviéndose, velado
                r["fondo_video"] = sub
        else:
            avisos.append(f"línea {p['_ln']}: no encuentro el fondo {p['fondo']}")
    if tipo in ("V", "F", "A"):
        desc = pos[0] if pos else ""
        if tipo == "A":                                   # foto o documento real: su pie y a qué lado va
            for k in ("pie", "lado"):
                if p.get(k):
                    r[k] = p[k]
        if tipo == "V" and p.get("dura"):                 # segundos de vídeo que se piden para este plano
            r["dura"] = float(str(p["dura"]).replace(",", "."))
        if p.get("punch"):
            r["punch"] = [float(str(x).replace(",", ".")) for x in p["punch"]]
        if arg.startswith("@"):
            ref = arg[1:]
            if tipo == "V":
                sub = mat.subplano(ref)
                if not sub:
                    raise ErrorPlan(f"no existe el plano de vídeo {arg} (mira higgsfield/clips/clips.json)")
                r.update(sub)
                r["ref"] = ref
            else:
                img = mat.imagen(ref)
                if not img:
                    raise ErrorPlan(f"no encuentro la imagen {arg}")
                r["archivo"] = img
        else:
            lugar, _, pjs = arg.partition("/")
            pjs_l = [x.strip() for x in pjs.split(",") if x.strip()]
            if lugar and lugar not in plan["lugares"]:
                raise ErrorPlan(f"el lugar «{lugar}» no está declarado con @lugar")
            for pj in pjs_l:
                if pj not in plan["personajes"]:
                    raise ErrorPlan(f"el personaje «{pj}» no está declarado con @personaje")
            if not desc:
                raise ErrorPlan("falta la descripción del plano (en inglés) después de la barra |")
            k = clave(tipo, lugar, ",".join(sorted(pjs_l)), desc)
            r.update({"clave": k, "lugar": lugar, "personajes": pjs_l, "desc": desc})
            hecho = mat.tabla.get(k)
            if hecho and tipo == "V":
                sub = mat.subplano(hecho)
                if sub:
                    r.update(sub)
            elif tipo != "V":
                img = mat.imagen(k)
                if img:
                    r["archivo"] = img
            if "archivo" not in r:
                r["falta"] = True
    elif tipo == "O":
        pieza, _, resto_arg = arg.partition(" ")
        pieza = {"ano": "año", "anio": "año", "documento": "papel", "periodico": "recorte"}.get(normal(pieza), pieza.lower())
        banderas = {x.lower() for x in pos if x.lower() in ("tachar", "vivo", "color", "mano")}
        pos = [x for x in pos if x.lower() not in banderas]
        r["pieza"] = pieza
        if p.get("id"):
            r["idp"] = p["id"]
        if p.get("zoom"):
            r["zoom"] = p["zoom"]
        if p.get("resalte"):
            r["resalte_en"] = p["resalte"]

        def una_foto(ref: str, descripcion: str) -> dict:
            f: dict = {}
            ref = ref.strip()
            if ref.startswith("@"):
                sub = mat.subplano(ref[1:])
                img = mat.imagen(ref[1:])
                if not img:
                    raise ErrorPlan(f"no encuentro la imagen {ref}")
                f.update({"img": img, "ref": ref[1:]})
                if sub and "vivo" in banderas:
                    f["video"] = sub
            else:
                lugar, _, pjs = ref.partition("/")
                pjs_l = [x.strip() for x in pjs.split(",") if x.strip()]
                if lugar and lugar not in plan["lugares"]:
                    raise ErrorPlan(f"el lugar «{lugar}» no está declarado con @lugar")
                for pj in pjs_l:
                    if pj not in plan["personajes"]:
                        raise ErrorPlan(f"el personaje «{pj}» no está declarado con @personaje")
                if not descripcion:
                    raise ErrorPlan("falta la descripción de la foto (en inglés) después de la barra |")
                k = clave("F", lugar, ",".join(sorted(pjs_l)), descripcion)
                f.update({"clave": k, "lugar": lugar, "personajes": pjs_l, "desc": descripcion, "ref": k})
                img = mat.imagen(k)
                if img:
                    f["img"] = img
                else:
                    f["falta"] = True
            return f

        if pieza == "foto":
            r.update(una_foto(resto_arg, pos[0] if pos else ""))
            r.update({"pie": p.get("pie", ""), "apunte": p.get("apunte", ""), "color": "color" in banderas})
        elif pieza == "papel":
            if not pos:
                raise ErrorPlan("falta el texto: O papel | Texto mecanografiado con [[lo marcado]] | membrete: … | firma: …")
            r.update({"texto": pos[0], "membrete": p.get("membrete", ""), "firma": p.get("firma", ""), "marca": p.get("marca", ""),
                      "lineas": [x.strip() for x in p.get("lineas", "").split(";") if x.strip()]})
        elif pieza == "recorte":
            if not pos:
                raise ErrorPlan("falta el titular: O recorte | TITULAR | cuerpo: texto con [[lo marcado]] | cabecera: Diario / fecha")
            r.update({"titulo": pos[0], "sub": p.get("sub", ""), "texto": p.get("cuerpo", "") or (pos[1] if len(pos) > 1 else ""),
                      "cabecera": p.get("cabecera", ""), "marca": p.get("marca", "")})
        elif pieza in ("nota", "año", "texto", "sello"):
            if not pos:
                raise ErrorPlan(f"falta el texto: O {pieza} | TEXTO")
            r["texto"] = pos[0]
            if pieza == "año":
                r["sub"] = p.get("sub", "") or (pos[1] if len(pos) > 1 else "")
            if pieza == "texto":
                r.update({"tachar": "tachar" in banderas, "luego": p.get("luego", ""), "mano": "mano" in banderas})
                if p.get("tacha_en"):
                    r["tacha_en"] = p["tacha_en"]
            if pieza == "sello":
                r["sobre"] = p.get("sobre", "")
                r["sitio"] = normal(p.get("sitio", ""))
        elif pieza == "cifra":
            if not pos:
                raise ErrorPlan("falta la cifra: O cifra | 7.300 | unidad: toneladas | etiqueta: …")
            r.update({"valor": pos[0], "unidad": p.get("unidad", ""), "etiqueta": p.get("etiqueta", "")})
        elif pieza == "vuelve":
            r["sobre"] = p.get("sobre", "") or (pos[0] if pos else "")
        elif pieza == "vista":
            r["ids"] = [] if not pos or normal(pos[0]) == "todo" else [x.strip() for x in pos[0].split(",") if x.strip()]
        elif pieza == "libre":
            archivo = mat.proy / resto_arg.strip()
            if not resto_arg.strip() or not archivo.is_file():
                raise ErrorPlan(f"no encuentro la pieza libre «{resto_arg.strip()}» (un .html dentro del proyecto)")
            r.update({"_plantilla": archivo.name,
                      "html": rellenar(archivo.read_text(encoding="utf-8"), parametros(p), avisos, p["_ln"]),
                      "w": int(float(p.get("ancho", 1100))), "h": int(float(p.get("alto", 760)))})
            if re.search(r'<video\b[^>]*\bsrc="@', r["html"]):
                avisos.append(f"línea {p['_ln']}: el vídeo en marcha dentro de una pieza propia solo vale en un plano G (a pantalla "
                              f"completa); en el tablero, una foto con vídeo es `O foto @k02.1 | vivo`")
            r["recursos"] = _recursos_html(r["html"], mat, avisos, p["_ln"])
        elif pieza == "mapa":
            vista = (p.get("vista") or resto_arg or "").lower()
            if p.get("centro"):
                lat, lon = [float(x) for x in p["centro"].replace(" ", "").split(",")[:2]]
                ancho = float(p.get("ancho", 2600))
            elif vista in VISTAS:
                lat, lon, ancho = VISTAS[vista]
                ancho = float(p.get("ancho", ancho))
            else:
                raise ErrorPlan(f"el mapa necesita una vista ({', '.join(VISTAS)}) o centro: lat,lon | ancho: km")
            pines = []
            for txt in p.get("pin", []):
                n_pin, la, lo = _coord(_atributos(txt)[0])
                pines.append({"n": n_pin, "lat": la, "lon": lo})
            rutas = []
            for txt in p.get("ruta", []):
                con_km = txt.strip().endswith(" km")
                a, _, b = (txt.strip()[:-3] if con_km else txt).partition(">")
                rutas.append({"de": a.strip(), "a": b.strip(), "km": con_km})
            r.update({"centro": [lat, lon], "ancho_km": ancho, "pines": pines, "rutas": rutas,
                      "resaltar": [x.strip() for x in p.get("resaltar", "").split(",") if x.strip()]})
            if p.get("leyenda"):
                a, b = _ab(p["leyenda"])
                r["leyenda"] = {"a": a, "b": b}
        else:
            raise ErrorPlan(f"pieza desconocida «{pieza}» (valen foto, papel, recorte, nota, año, texto, cifra, mapa, sello, vuelve, vista, libre)")
        if p.get("inclina"):
            r["inclina"] = float(str(p["inclina"]).replace(",", "."))
        satelites = []
        for txt in p.get("con", []):
            ref, _, pie = txt.partition("=")
            sat = una_foto(ref, "")
            sat["pie"] = pie.strip()
            satelites.append(sat)
        if satelites:
            r["con"] = satelites
    elif tipo == "G":
        archivo = mat.proy / arg.strip()
        if not arg.strip() or not archivo.is_file():
            raise ErrorPlan(f"no encuentro el gráfico libre «{arg.strip()}» (un .html dentro del proyecto)")
        r["html"] = rellenar(archivo.read_text(encoding="utf-8"), parametros(p), avisos, p["_ln"])
        r["_plantilla"] = archivo.name
        r["html"], r["videos"] = _videos_html(r["html"], mat, avisos, p["_ln"])      # planos de vídeo en marcha, dentro de la pieza
        r["recursos"] = _recursos_html(r["html"], mat, avisos, p["_ln"])
        if p.get("ancho") and p.get("alto"):               # la pieza va como un objeto, centrada sobre el fondo del plano
            r["w"], r["h"] = int(float(p["ancho"])), int(float(p["alto"]))
    elif tipo == "T":
        var = (arg or "titulo").lower()
        r["variante"] = var
        if var == "capitulo":
            if len(pos) < 2:
                raise ErrorPlan("se espera: T capitulo | 1 | Título del capítulo")
            r.update({"numero": pos[0], "texto": pos[1], "de": int(p.get("de", 0) or 0), "etiqueta": p.get("etiqueta", "")})
        else:
            if not pos:
                raise ErrorPlan(f"falta el texto: T {var} | TEXTO")
            r["texto"] = pos[0]
            if var == "dice":                              # T dice | Texto con *clave* | pos: abajo
                r["pos"] = next((x for x in vivo.POSICIONES if x in [y.strip().lstrip("@") for y in pos[1:]]), "centro")
                voz_txt = next((y.strip()[1:] for y in pos[1:] if re.fullmatch(r"#[a-z][a-z0-9-]*", y.strip())), "")
                if voz_txt:                                # T dice | Texto | #apunte: la voz con la que se escribe
                    r["como"] = voz_txt
            elif len(pos) > 1 and not p.get("sub"):
                r["sub"] = pos[1]
        for k in ("sub", "pre"):
            if p.get(k):
                r[k] = p[k]
    elif tipo == "C":
        if not pos:
            raise ErrorPlan("falta el texto de la cita: C | texto con [[lo resaltado]] | fuente: …")
        r.update({"texto": pos[0], "fuente": p.get("fuente", ""), "cabecera": p.get("cabecera", "").replace(" / ", " | "),
                  "variante": p.get("variante", "")})
        if p.get("resalte"):
            r["resalte_en"] = p["resalte"]
    elif tipo == "D":
        if not pos:
            raise ErrorPlan("falta la cifra: D | 7.300 | unidad: toneladas | etiqueta: …")
        r.update({"valor": pos[0], "unidad": p.get("unidad", ""), "etiqueta": p.get("etiqueta", ""), "pre": p.get("pre", "")})
        comp = []
        for txt in p.get("comparar", []):
            on = txt.rstrip().endswith("*")
            n, _, v = txt.rstrip("* ").partition("=")
            num = re.sub(r"[^0-9,.-]", "", v).replace(".", "").replace(",", ".")
            comp.append({"n": n.strip(), "v": float(num or 0), "txt": v.strip(), "on": on})
        if comp:
            r["comparar"] = comp
    elif tipo == "M":
        vista = (p.get("vista") or arg or "").lower()
        if p.get("centro"):
            lat, lon = [float(x) for x in p["centro"].replace(" ", "").split(",")[:2]]
            ancho = float(p.get("ancho", 3000))
        elif vista in VISTAS:
            lat, lon, ancho = VISTAS[vista]
            ancho = float(p.get("ancho", ancho))
        else:
            raise ErrorPlan(f"el mapa necesita una vista ({', '.join(VISTAS)}) o centro: lat,lon | ancho: km")
        r.update({"centro": [lat, lon], "ancho_km": ancho,
                  "resaltar": [x.strip() for x in p.get("resaltar", "").split(",") if x.strip()],
                  "tenues": [x.strip() for x in p.get("tenues", "").split(",") if x.strip()]})
        pines = []
        for txt in p.get("pin", []):
            resto, attrs = _atributos(txt)
            mudo = resto.endswith(" mudo")
            n, lat_p, lon_p = _coord(resto[:-5] if mudo else resto)
            pin = {"n": n, "lat": lat_p, "lon": lon_p}
            if mudo:
                pin["mudo"] = True
            if attrs.get("pos"):
                pin["pos"] = attrs["pos"]
            if attrs.get("t"):
                pin["t"] = float(attrs["t"])
            if attrs.get("foto"):
                img = mat.imagen(attrs["foto"])
                if img:
                    pin["foto"] = img
            pines.append(pin)
        r["pines"] = pines
        etiquetas = []
        for txt in p.get("letrero", []):
            n, la, lo = _coord(txt)
            etiquetas.append({"n": n, "lat": la, "lon": lo})
        r["etiquetas"] = etiquetas
        rutas = []
        for txt in p.get("ruta", []):
            resto, attrs = _atributos(txt)
            con_km = resto.endswith(" km")
            a, _, b = (resto[:-3] if con_km else resto).partition(">")
            ruta = {"de": a.strip(), "a": b.strip(), "km": con_km}
            if attrs.get("curva"):
                ruta["curva"] = float(attrs["curva"])
            rutas.append(ruta)
        r["rutas"] = rutas
        if p.get("zoom"):
            m = re.match(r"^(.*?)(?:\s+x([0-9.]+))?$", p["zoom"].strip())
            r["zoom"] = {"a": m.group(1).strip(), "escala": float(m.group(2) or 2.2)}
        if p.get("leyenda"):
            a, b = _ab(p["leyenda"])
            r["leyenda"] = {"a": a, "b": b}
    elif tipo == "B":
        nodos = []
        for txt in p.get("nodo", []):
            resto, attrs = _atributos(txt)
            a, b = _ab(resto)
            nodo = {"n": a, "rol": b, "id": attrs.get("id", a)}
            if attrs.get("img"):
                img = mat.imagen(attrs["img"])
                if img:
                    nodo["img"] = img
                else:
                    avisos.append(f"línea {p['_ln']}: no encuentro la imagen {attrs['img']} del tablero")
            if attrs.get("foco"):
                nodo["foco"] = attrs["foco"].replace("_", " ")
            if attrs.get("zoom"):
                nodo["zoom"] = float(attrs["zoom"])
            nodos.append(nodo)
        enlaces = []
        for txt in p.get("enlace", []):
            par, _, n = txt.partition("=")
            a, _, b = par.partition(">")
            enlaces.append({"de": a.strip(), "a": b.strip(), "n": n.strip()})
        if not nodos:
            raise ErrorPlan("el tablero necesita al menos un nodo: B | nodo: Nombre / rol img=@k01.3")
        r.update({"nodos": nodos, "enlaces": enlaces})
    elif tipo == "L":
        hitos = []
        for txt in p.get("hito", []):
            año, _, t = txt.partition("=")
            on = año.strip().endswith("*")
            hitos.append({"año": año.strip().rstrip("*"), "txt": t.strip(), "on": on})
        if not hitos:
            raise ErrorPlan("la cronología necesita hitos: L | hito: 1889 = Se inaugura | hito: 1925* = La estafa")
        r["hitos"] = hitos
    elif tipo == "S":
        paneles = []
        for txt in p.get("panel", []):
            resto, attrs = _atributos(txt)
            ref, _, t = resto.partition("=")
            img = mat.imagen(ref.strip())
            if not img:
                raise ErrorPlan(f"no encuentro la imagen del panel «{ref.strip()}»")
            a, b = _ab(t.strip())
            panel = {"img": img, "n": a, "sub": b}
            if attrs.get("foco"):
                panel["foco"] = attrs["foco"].replace("_", " ")
            paneles.append(panel)
        if len(paneles) < 2:
            raise ErrorPlan("el partido necesita dos o más paneles: S | panel: @img = Etiqueta | panel: …")
        r["paneles"] = paneles
    elif tipo == "R":
        if not pos:
            raise ErrorPlan("falta el nombre: R | Nombre | rol: … | img: @k01.3")
        img = mat.imagen(p.get("img", ""))
        if not img:
            raise ErrorPlan(f"la ficha necesita una imagen que exista (img: {p.get('img', '')})")
        filas = []
        for txt in p.get("fila", []):
            k, _, v = txt.partition("=")
            filas.append({"k": k.strip(), "v": v.strip()})
        r.update({"nombre": pos[0], "rol": p.get("rol", ""), "img": img, "etiqueta": p.get("etiqueta", ""), "filas": filas})
        if p.get("foco"):
            r["foco"] = p["foco"].replace("_", " ")
        if p.get("zoom"):
            r["zoom"] = float(p["zoom"])
    return r


def poner_tiempos(plan: dict, proy: Path, medidas: dict, mat: Material) -> tuple[dict, list[str], list[dict]]:
    """Recorre el plan, pone cada toma y cada plano en su segundo y devuelve (montaje, avisos, voces)."""
    avisos: list[str] = []
    idioma = plan["video"].get("idioma", "es")
    globals()["IDIOMA"] = idioma
    fps = int(plan["video"].get("fps", 24))
    cuadro = 1.0 / fps

    def aj(x: float) -> float:          # todo cae en fotograma exacto
        return round(round(x / cuadro) * cuadro, 4)

    capitulos, voces = [], []
    T = 0.0
    for ci, cap in enumerate(plan["capitulos"], start=1):
        cid = f"c{ci:02d}"
        ini_cap = T
        planos_cap: list[dict] = []
        for seg in cap["segmentos"]:
            if seg["tipo"] == "toma":
                med = medidas.get(f"t{seg['n']:03d}")
                habla, car_a_t = reloj(seg["texto"], med, idioma)
                dur_seg = habla + seg["pausa"]
                f = archivo_toma(proy, seg["n"])
                voces.append({"toma": seg["n"], "t": round(T, 3), "dur": round(habla, 3), "archivo": str(f) if f else None,
                              "ini": med["ini"] if med else 0.0, "texto": seg["texto"], "capitulo": cid,
                              "estimada": med is None})
            else:
                habla, car_a_t = seg["dur"], (lambda i: 0.0)
                dur_seg = seg["dur"]
            ps = seg["planos"]
            if not ps:
                avisos.append(f"línea {seg['linea']}: sin planos; se alarga el plano anterior")
                if planos_cap:
                    planos_cap[-1]["_fin"] = T + dur_seg
                T += dur_seg
                continue
            # inicio de cada plano: donde se dice su palabra, la de `en:` o, si no lleva, la primera de la
            # toma que repite lo que el plano enseña; los que no tienen eco, repartidos por peso
            es_toma = seg["tipo"] == "toma"
            inicios: list[float | None] = [None] * len(ps)
            inicios[0] = 0.0
            pos_ancla = [0] * len(ps)
            tiene_eco: list[bool | None] = [None] * len(ps)
            cursor = 0
            for i, p in enumerate(ps):
                if not es_toma:
                    break
                claves = [c for c in textos_clave(p) if c]
                pos_c = None
                if p.get("en") and p["en"].strip().lower() not in ("libre", "-"):
                    pos_c = localizar(p["en"], seg["texto"], 0)
                    if pos_c is None:
                        avisos.append(f"línea {p['_ln']}: «{p['en']}» no está en el texto de la toma; reparto normal")
                elif not p.get("en"):
                    for c in claves:
                        pos_c = localizar(c, seg["texto"], cursor)
                        if pos_c is not None:
                            break
                if claves:
                    tiene_eco[i] = any(localizar(c, seg["texto"], 0) is not None for c in claves)
                if pos_c is None:
                    continue
                pos_ancla[i] = pos_c
                cursor = pos_c + 1
                if i > 0:
                    t_a = car_a_t(pos_c) - (ADELANTO_TABLERO if p["tipo"] == "O" else 0.06)
                    previo = max((x for x in inicios[:i] if x is not None), default=0.0)
                    if t_a >= previo + 0.45:
                        inicios[i] = t_a
            i = 0
            while i < len(ps):
                j = i + 1
                while j < len(ps) and inicios[j] is None:
                    j += 1
                fin_tramo = inicios[j] if j < len(ps) else dur_seg
                pesos = [float(ps[k].get("peso", 1) or 1) for k in range(i, j)]
                t = inicios[i]
                for k in range(i, j):
                    inicios[k] = t
                    t += (fin_tramo - inicios[i]) * pesos[k - i] / sum(pesos)
                i = j
            for i, p in enumerate(ps):
                ini = aj(T + inicios[i])
                fin = aj(T + (inicios[i + 1] if i + 1 < len(ps) else dur_seg))
                try:
                    r = resolver_plano(p, mat, plan, avisos)
                except ErrorPlan as err:
                    raise ErrorPlan(f"plan.txt, línea {p['_ln']}: {err}") from None
                r["_ini"], r["_fin"] = ini, fin
                if p.get("resalte") or r.get("resalte_en"):
                    pos_c = localizar(r.pop("resalte_en", ""), seg.get("texto", "")) if es_toma else None
                    if pos_c is not None:
                        r["resalte_t"] = max(0.3, round(T + car_a_t(pos_c) - ini - 0.1, 3))
                if r.get("tacha_en"):
                    pos_c = localizar(r.pop("tacha_en"), seg.get("texto", "")) if es_toma else None
                    if pos_c is not None:
                        r["tachar_t"] = max(0.4, round(T + car_a_t(pos_c) - ini - 0.05, 3))
                if es_toma:
                    sincronizar(r, p, seg["texto"], car_a_t, T, ini, fin, pos_ancla[i])
                r["_palabras"] = palabras_en_pantalla(p)
                r["_eco"] = tiene_eco[i]
                planos_cap.append(r)
            T += dur_seg
        T = aj(T)
        # cerrar tiempos del capítulo
        salida = []
        for i, r in enumerate(planos_cap):
            ini, fin = r.pop("_ini") - ini_cap, r.pop("_fin") - ini_cap
            if r.get("trans") == "fundido" and i > 0:
                ini = max(0.0, ini - SOLAPE)
            d = aj(fin - ini)
            ini = aj(ini)
            if d < 0.5:
                avisos.append(f"línea {r['_ln']}: plano de {d:.2f} s, demasiado corto para leerse")
            elif d < MINIMO.get(r["tipo"], 0):
                avisos.append(f"línea {r['_ln']}: {TIPOS[r['tipo']]} de {d:.1f} s; necesita al menos {MINIMO[r['tipo']]} s "
                              f"para leerse (dale más peso o ánclalo antes)")
            palabras, con_eco = r.pop("_palabras", 0.0), r.pop("_eco", None)
            # de una pieza del tablero seguida de otra se descuenta el viaje de la cámara hacia la siguiente
            seguida = r["tipo"] == "O" and i + 1 < len(planos_cap) and planos_cap[i + 1]["tipo"] == "O"
            tope = LECTURA_BASE + LECTURA_POR_S * (max(0.5, d - 0.5) if seguida else d)
            if palabras > tope + 0.5:
                avisos.append(f"línea {r['_ln']}: {palabras:.0f} palabras en pantalla en {d:.1f} s; da tiempo a leer {tope:.0f}. "
                              f"Deja lo esencial (un titular corto y la frase marcada) o dale más tiempo")
            if con_eco is False:
                avisos.append(f"línea {r['_ln']}: lo que se lee no repite nada de lo que se dice en esa toma: "
                              f"escribe en pantalla las mismas palabras del narrador (o cambia la frase)")
            r["id"] = f"{cid}p{i + 1:03d}"
            r["t"], r["d"] = ini, d
            if r.pop("fondo_sigue", False):
                # el fondo de este gráfico es lo último que se vio a pantalla completa: sigue ahí, velado y en marcha
                ant = next((x for x in reversed(salida) if x["tipo"] in ("V", "F", "A") and x.get("archivo")
                            or x.get("fondo")), None)
                if ant is None:
                    avisos.append(f"línea {r['_ln']}: «fondo: sigue» y antes no hay ningún plano de vídeo o foto en el capítulo")
                elif ant["tipo"] == "V":
                    ini_v = float(ant.get("entrada", 0.0))
                    fin_v = round(ini_v + ant["d"] * float(ant.get("ritmo", 1.0)), 3)
                    r["fondo_video"] = {"archivo": ant["archivo"], "entrada": ini_v, "salida": fin_v}
                    r["fondo_de"] = {"archivo": ant["archivo"], "t": round(max(0.0, fin_v - 0.05), 3), "mov": ant.get("mov") or "quieto",
                                     "d": ant["d"]}
                elif ant["tipo"] == "F":
                    r["fondo"] = ant["archivo"]
                    r["fondo_de"] = {"imagen": ant["archivo"], "mov": ant.get("mov") or "push", "d": ant["d"]}
                elif ant["tipo"] == "A":
                    # detrás de una prueba enmarcada sigue lo que ella tenía detrás (no la imagen a pantalla completa)
                    if ant.get("fondo_video"):
                        r["fondo_video"] = ant["fondo_video"]
                    else:
                        r["fondo"] = ant.get("fondo") or ant["archivo"]
                else:
                    r["fondo"] = ant.get("fondo")
                    if ant.get("fondo_video"):
                        r["fondo_video"] = ant["fondo_video"]
            if r["tipo"] == "V" and not r.get("falta"):
                largo = r["salida"] - r["entrada"]
                if d <= largo:
                    r["entrada"] = round(r["entrada"] + (largo - d) * 0.3, 3)
                    r["ritmo"] = 1.0
                else:
                    r["ritmo"] = round(max(0.5, largo / d), 3)
                    if largo / d < RITMO_MIN:
                        avisos.append(f"línea {r['_ln']}: el plano de vídeo dura {largo:.1f} s y tiene que cubrir {d:.1f} s "
                                      f"(cámara lenta al {largo / d:.0%}): parte ese tramo en dos planos")
                r.pop("salida", None)
            for v in r.get("videos") or []:                 # un vídeo dentro de una pieza propia: ¿da de sí?
                largo = float(v["salida"]) - float(v["entrada"])
                cuando_v = r.get("cuando") or {}
                cubre = (float(cuando_v[v["hasta"]]) if v.get("hasta") and v["hasta"] in cuando_v else d) \
                    - max(0.0, float(cuando_v.get(v.get("arranca") or "", 0.0)) - 0.1)
                if largo / max(cubre, 0.1) < RITMO_MIN:
                    avisos.append(f"línea {r['_ln']}: la pieza lleva dentro @{v['ref']} ({largo:.1f} s) y tiene que cubrir {cubre:.1f} s "
                                  f"(cámara lenta al {largo / max(cubre, 0.1):.0%}; por debajo de la mitad se queda quieto): usa un plano "
                                  f"más largo, que arranque más tarde (data-arranca=\"frase\") o acorta el plano")
            if r.get("falta"):
                r["_falta"] = {"tipo": r["tipo"], "desc": r.get("desc", "")}
            salida.append(r)
        # el CSS de las piezas es global: si una plantilla se usa varias veces en el capítulo con ajustes distintos
        # dentro de su <style>, manda el último para todas
        estilos: dict[str, dict[str, int]] = {}
        for r in salida:
            if r.get("html") and r.get("_plantilla"):
                css_pieza = " ".join(" ".join(re.findall(r"<style\b[^>]*>(.*?)</style>", r["html"], flags=re.S)).split())
                estilos.setdefault(r["_plantilla"], {}).setdefault(css_pieza, r["_ln"])
        for plantilla, variantes in estilos.items():
            if len(variantes) > 1:
                lineas = ", ".join(str(x) for x in sorted(variantes.values()))
                avisos.append(f"líneas {lineas}: la pieza {plantilla} se usa en este capítulo con ajustes distintos dentro de su "
                              f"<style>; el CSS es global y vale el último para todas. Pasa esos ajustes como variables en el "
                              f"elemento raíz (style=\"--cuerpo: {{{{cuerpo|150}}}}px\") y úsalos con var(--cuerpo)")
        hecho = {"id": cid, "titulo": cap["titulo"], "inicio": round(ini_cap, 3),
                 "duracion": round(T - ini_cap, 3), "planos": salida}
        if cap.get("mundo"):
            mundo = dict(cap["mundo"])
            if mundo.get("fondo"):
                img = mat.imagen(mundo["fondo"])
                if img:
                    mundo["fondo"] = img
                else:
                    avisos.append(f"capítulo «{cap['titulo']}»: no encuentro el fondo del mundo {mundo['fondo']}")
                    mundo.pop("fondo")
            hecho["mundo"] = mundo
        capitulos.append(hecho)
    montaje = {"video": plan["video"], "estilo": plan["estilo"], "capitulos": capitulos, "duracion": round(T, 3)}
    if plan.get("musica"):
        montaje["musica"] = plan["musica"]                 # la banda sonora (`@musica`): la monta banda.py
    return montaje, avisos, voces


def marcadores(montaje: dict) -> int:
    """Los planos de vídeo o foto que aún no existen pasan a ser una cartela gris con su descripción."""
    n = 0
    for cap in montaje["capitulos"]:
        for p in cap["planos"]:
            if p["tipo"] == "O":
                for sat in list(p.get("con") or []):
                    if sat.pop("falta", None):
                        p["con"].remove(sat)
                if p.pop("falta", None):
                    p.pop("_falta", None)
                    p.update({"pieza": "nota", "hueco": True,
                              "texto": "FALTA LA FOTO: " + textwrap.shorten(p.get("desc", ""), 58, placeholder="…")})
                    n += 1
                continue
            if p.pop("falta", None):
                f = p.pop("_falta")
                p.update({"tipo": "X", "clase": TIPOS[f["tipo"]],
                          "texto": (f["desc"][:150] + "…") if len(f["desc"]) > 150 else f["desc"]})
                n += 1
            else:
                p.pop("_falta", None)
    return n


def subtitulos(voces: list[dict], medidas: dict, idioma: str, destino: Path) -> int:
    """SRT de la narración: frases cortas, cada una en el segundo en que se dice."""
    def marca(t: float) -> str:
        ms = int(round(max(0.0, t) * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    bloques: list[str] = []
    for v in voces:
        texto = v["texto"]
        d, car_a_t = reloj(texto, medidas.get(f"t{v['toma']:03d}"), idioma)
        palabras = list(re.finditer(r"\S+", texto))
        trozo: list = []
        for i, m in enumerate(palabras):
            trozo.append(m)
            largo = sum(len(x.group(0)) + 1 for x in trozo)
            pausa = re.search(r"[.!?…:;,]$", m.group(0)) is not None
            if (pausa and largo >= 16) or largo >= 40 or i == len(palabras) - 1:
                ini = v["t"] + car_a_t(trozo[0].start())
                fin = v["t"] + (car_a_t(palabras[i + 1].start()) if i + 1 < len(palabras) else d)
                bloques.append(f"{len(bloques) + 1}\n{marca(ini)} --> {marca(max(fin, ini + 0.4))}\n"
                               + " ".join(x.group(0) for x in trozo) + "\n")
                trozo = []
    destino.write_text("\n".join(bloques), encoding="utf-8")
    return len(bloques)


def resumen(montaje: dict, avisos: list[str], voces: list[dict]) -> dict:
    caps = []
    for cap in montaje["capitulos"]:
        tipos: dict[str, int] = {}
        largos = []
        for p in cap["planos"]:
            tipos[p["tipo"]] = tipos.get(p["tipo"], 0) + 1
            # una imagen quieta cansa antes que un vídeo: una foto, 4,5 s; un plano de vídeo puede llegar a 7
            if p["tipo"] in ("V", "F", "A") and p["d"] > (7.0 if p["tipo"] == "V" else 4.5) and not p.get("capas"):
                largos.append(p["id"])
        seguidos_v, previo = 0, None
        for p in cap["planos"]:
            if p["tipo"] == "V" and not p.get("capas"):
                seguidos_v += 1
                if seguidos_v == 5:
                    avisos.append(f"línea {p.get('_ln', '?')}: cinco planos de vídeo seguidos sin foto, gráfico ni rótulo: intercala algo")
            else:
                seguidos_v = 0
            if p["tipo"] not in ("V", "F", "A", "O") and previo == (p["tipo"], p.get("variante") or p.get("_plantilla")):
                avisos.append(f"línea {p.get('_ln', '?')}: dos gráficos del mismo tipo seguidos ({TIPOS[p['tipo']]}): cambia uno")
            previo = (p["tipo"], p.get("variante") or p.get("_plantilla"))          # dos piezas propias distintas son dos gráficos distintos
        for pid in largos:
            p = next(x for x in cap["planos"] if x["id"] == pid)
            avisos.append(f"línea {p.get('_ln', '?')}: plano de {p['d']:.1f} s sin nada encima: pártelo o ponle un rótulo")
        minutos = max(cap["duracion"] / 60, 0.01)
        caps.append({"id": cap["id"], "titulo": cap["titulo"], "duracion": cap["duracion"], "planos": len(cap["planos"]),
                     "planos_min": round(len(cap["planos"]) / minutos, 1), "tipos": tipos, "largos": largos})
    # el reparto del tiempo: cuánto es vídeo, cuánto foto fija, cuánto tablero y cuánto gráfico
    total = max(0.01, float(montaje["duracion"]))
    seg = {"video": 0.0, "foto": 0.0, "tablero": 0.0, "graficos": 0.0}
    for cap in montaje["capitulos"]:
        for p in cap["planos"]:
            tipo = (p.get("_falta") or {}).get("tipo") or p["tipo"]            # una cartela de «falta» cuenta como lo que será
            if tipo == "V" or (tipo == "O" and p.get("pieza") == "foto" and p.get("video")):
                seg["video"] += p["d"]
            elif tipo in ("F", "A"):
                seg["foto"] += p["d"]
            elif tipo == "O":
                seg["tablero"] += p["d"]
            else:
                seg["graficos"] += p["d"]
    reparto = {k: round(v / total, 2) for k, v in seg.items()}
    # los formatos de texto: si casi todo lo que se lee va en el mismo, el vídeo se ve uniforme aunque cada plano esté bien.
    # `formatos` son las capas sobre el metraje; `todos`, además, las piezas, los títulos y los efectos del catálogo
    formatos: dict[str, int] = {}
    todos: dict[str, int] = {}

    def cuenta(donde: dict[str, int], nombre: str) -> None:
        donde[nombre] = donde.get(nombre, 0) + 1

    for cap in montaje["capitulos"]:
        for p in cap["planos"]:
            if p.get("_falta"):
                continue
            if p["tipo"] in ("V", "F", "A"):
                for c in p.get("capas") or []:
                    if c["tipo"] == "credito":
                        continue
                    nombre = ("dice" + (f" #{c['como']}" if c.get("como") else "")) if c["tipo"] == "dice" else \
                        (f"hf: {c.get('nombre', '')}" if c["tipo"] == "hf" else c["tipo"])
                    cuenta(formatos, nombre)
                    cuenta(todos, nombre)
                if p["tipo"] == "A" and p.get("pie"):
                    cuenta(todos, "pie de una prueba real")
            elif p["tipo"] == "T" and p.get("variante") == "dice":
                cuenta(todos, "dice" + (f" #{p['como']}" if p.get("como") else ""))
            elif p["tipo"] == "H":
                cuenta(todos, f"hf: {(p.get('hf') or {}).get('nombre', '')}")
            elif p.get("_plantilla"):
                cuenta(todos, f"pieza {p['_plantilla']}")
            elif p["tipo"] == "O":
                if p.get("pieza") not in ("vuelve", "vista", "sello"):
                    cuenta(todos, f"O {p.get('pieza', '')}")
            else:
                cuenta(todos, f"{p['tipo']} {p.get('variante') or ''}".strip())
    n_textos = sum(todos.values())
    if n_textos >= 10:
        mas, veces = max(todos.items(), key=lambda kv: kv[1])
        if veces / n_textos > 0.4:
            avisos.append(f"{veces} de los {n_textos} textos del vídeo van en el mismo formato (`{mas}`): se ve uniforme. "
                          f"Cada texto, en el formato de lo que dice: lugar y fecha en `rotulo:`, quién es en `nombre:`, una cifra en "
                          f"`cifra:`, la idea fuerte a pantalla completa sobre fondo oscuro (`T dice`, `T golpe`), un apunte con otra "
                          f"voz (`dice: … #apunte`), un efecto del catálogo (`hf:`) o una pieza propia")
    if total >= 45 and reparto["video"] < VIDEO_MIN:
        avisos.append(f"solo el {reparto['video']:.0%} del tiempo es vídeo (lo normal es del 40 al 55 %): pasa a `V` lo que tenga gente, "
                      f"acción o un lugar vivo; la foto, para objetos, documentos y detalles; el tablero, para explicar")
    return {"duracion": montaje["duracion"], "minutos": round(montaje["duracion"] / 60, 2), "capitulos": caps, "reparto": reparto,
            "textos_sobre_metraje": dict(sorted(formatos.items(), key=lambda kv: -kv[1])),
            "formatos_de_texto": dict(sorted(todos.items(), key=lambda kv: -kv[1])), "tomas": len(voces), "tomas_sin_audio": [v["toma"] for v in voces if v["estimada"]], "avisos": avisos}


# ───────────────────────────── producción ─────────────────────────────

def necesidades(plan: dict, mat: Material, proy: Path) -> dict:
    """Qué fichas, lugares, fotos y clips pide el plan y cuáles faltan."""
    avisos: list[str] = []
    fotos, videos = [], []
    for cap in plan["capitulos"]:
        for seg in cap["segmentos"]:
            for p in seg["planos"]:
                if p["tipo"] in ("V", "F") and not p["arg"].startswith("@"):
                    r = resolver_plano(p, mat, plan, avisos)
                    (videos if p["tipo"] == "V" else fotos).append(r)
                elif p["tipo"] == "O":
                    r = resolver_plano(p, mat, plan, avisos)
                    fotos += [x for x in [r] + (r.get("con") or []) if x.get("clave")]
    activos = []
    for pid, pj in plan["personajes"].items():
        activos.append({"id": f"ficha-{pid}", "clase": "personaje", "nombre": pj["nombre"], "desc": pj["desc"],
                        "hecho": mat.imagen(f"ficha-{pid}") is not None})
    for lid, lg in plan["lugares"].items():
        activos.append({"id": f"lugar-{lid}", "clase": "lugar", "nombre": lg["nombre"], "desc": lg["desc"],
                        "hecho": mat.imagen(f"lugar-{lid}") is not None})
    for tid, desc in plan.get("texturas", {}).items():
        activos.append({"id": f"textura-{tid}", "clase": "textura", "nombre": tid, "desc": desc,
                        "hecho": mat.imagen(f"textura-{tid}") is not None})
    for iid, il in plan.get("ilustraciones", {}).items():
        if il["como"] and il["como"] not in plan["ilustraciones"]:
            avisos.append(f"@ilustracion {iid}: `como: {il['como']}` no es otra ilustración del plan")
        activos.append({"id": f"ilustracion-{iid}", "clase": "ilustracion", "nombre": iid, "desc": il["desc"], "fondo": il["fondo"],
                        "forma": il["forma"], "como": il["como"], "hecho": mat.imagen(f"ilustracion-{iid}") is not None})
    # clips: cada plano de vídeo que falta se pide con lo que dura en el montaje (de 2 a 8 s: uno corto para un
    # detalle, uno largo para un movimiento de cámara o una acción que se desarrolla) y los clips se llenan por
    # segundos, lugar a lugar. El clip lleva de referencia el lugar y a los personajes de sus planos
    pide: dict[str, float] = {}
    try:
        montaje, _, _ = poner_tiempos(plan, proy, medir_voz(proy, plan), mat)
        for cap in montaje["capitulos"]:
            for q in cap["planos"]:
                if q["tipo"] == "V" and q.get("clave"):
                    pide[q["clave"]] = max(pide.get(q["clave"], 0.0), float(q["d"]))
    except (ErrorPlan, KeyError, ValueError):
        pass
    tope = float((plan.get("modelos") or {}).get("clip_s", CLIP_S))

    def segundos(v: dict) -> float:
        if v.get("dura"):
            return min(tope, max(PLANO_MIN, float(v["dura"])))
        d = pide.get(v["clave"], PLANO_MIN)
        return min(PLANO_MAX, max(PLANO_MIN, math.ceil(d * 2 - 0.2) / 2))        # al medio segundo de arriba

    grupos: dict[str, list[dict]] = {}
    vistos = set()
    for v in videos:
        if v["clave"] in vistos or not v.get("falta"):
            continue
        vistos.add(v["clave"])
        grupos.setdefault(v["lugar"], []).append(v)
    clips = []

    def cierra(lugar: str, trozo: list[tuple[dict, float]]) -> None:
        suma = sum(s for _, s in trozo)
        # minimax_h3 admite de 4 a 15 s, pero las peticiones de 4 s justos fallan («Something went wrong»; tres de tres en
        # dos planos distintos, 17-11-2026): el clip más corto que se pide es de 5
        duracion = max(5, math.ceil(suma - 0.01))
        trozo[-1] = (trozo[-1][0], round(trozo[-1][1] + duracion - suma, 2))      # el último plano se queda el pico
        reparto: list[str] = []
        for x, _ in trozo:
            for pj in x["personajes"]:
                if pj not in reparto:
                    reparto.append(pj)
        clips.append({"lugar": lugar, "personajes": reparto[:6], "duracion": duracion,
                      "planos": [{"clave": x["clave"], "desc": x["desc"], "personajes": x["personajes"], "seg": s} for x, s in trozo]})

    for lugar, lista in grupos.items():
        trozo: list[tuple[dict, float]] = []
        for v in lista:
            s = segundos(v)
            if trozo and (sum(x for _, x in trozo) + s > tope + 0.01 or len(trozo) >= 6):
                cierra(lugar, trozo)
                trozo = []
            trozo.append((v, s))
        if trozo:
            cierra(lugar, trozo)
    fotos_faltan, vistas_f = [], set()
    for f in fotos:
        if f.get("falta") and f["clave"] not in vistas_f:
            vistas_f.add(f["clave"])
            fotos_faltan.append({"clave": f["clave"], "lugar": f["lugar"], "personajes": f["personajes"], "desc": f["desc"]})
    falta_activos = [a for a in activos if not a["hecho"]]
    coste = (len(falta_activos) + len(fotos_faltan)) * COSTE["imagen"] + sum(c["duracion"] for c in clips) * COSTE["video_s"]
    return {"activos": activos, "fotos": fotos_faltan, "clips": clips, "avisos": avisos,
            "coste": {"imagenes": (len(falta_activos) + len(fotos_faltan)) * COSTE["imagen"],
                      "video": sum(c["duracion"] for c in clips) * COSTE["video_s"], "total": coste}}


# ───────────────────────────── órdenes ─────────────────────────────

def cargar(proy: Path):
    ruta = proy / "plan.txt"
    unir_partes(proy)                                    # un plan por partes aún no tiene plan.txt la primera vez
    if not ruta.exists():
        raise SystemExit(f"No existe {ruta} (ni partes/*.txt)")
    plan = leer(ruta)
    mat = Material(proy)
    juntar_voces(proy, plan)
    medidas = medir_voz(proy, plan)
    return plan, mat, medidas


def orden_revisar(proy: Path) -> dict:
    plan, mat, medidas = cargar(proy)
    montaje, avisos, voces = poner_tiempos(plan, proy, medidas, mat)
    faltan = sum(1 for c in montaje["capitulos"] for p in c["planos"] if p.get("falta"))
    res = resumen(montaje, avisos, voces)
    nec = necesidades(plan, mat, proy)
    tomas_faltan = len(res["tomas_sin_audio"])
    sin_voz = {v["toma"] for v in voces if v["estimada"]}
    c_voz = coste_voz_de(plan, proy, sin_voz)
    res["por_producir"] = {"fichas_y_lugares": sum(1 for a in nec["activos"] if not a["hecho"]), "fotos": len(nec["fotos"]),
                           "clips": len(nec["clips"]), "segundos_de_video": sum(c["duracion"] for c in nec["clips"]),
                           "tomas_de_voz": tomas_faltan, "planos_sin_material": faltan}
    res["coste_creditos"] = {**nec["coste"], "voz": c_voz, "total": round(nec["coste"]["total"] + c_voz, 1)}
    if str((plan.get("modelos") or {}).get("proveedor", "comfy")).lower() != "higgsfield":
        import comfy as cf  # noqa: PLC0415
        letras = round(c_voz / COSTE["voz_tramo"] * COSTE["voz_letras"])          # aproximado, a partir de los tramos
        res["coste_estimado_comfy"] = cf.estimar_cantidades(res["por_producir"]["fichas_y_lugares"] + res["por_producir"]["fotos"],
                                                            res["por_producir"]["segundos_de_video"], letras)
    return res


def _lo_que_se_lee(r: dict) -> list[tuple[str, float]]:
    """Los textos que enseña un plano y a los cuántos segundos de empezar entra cada uno."""
    salida: list[tuple[str, float]] = []
    for capa in r.get("capas") or []:
        txt = " / ".join(str(capa[k]) for k in ("a", "b") if capa.get(k))
        if txt:
            salida.append((txt, float(capa.get("t", 0.0))))
    entra = float(r.get("texto_t") or 0.0)
    if r.get("html"):
        visible = re.sub(r"<(script|style)\b.*?</\1>", " ", r["html"], flags=re.S | re.I)
        visible = " ".join(re.sub(r"<[^>]*>", " ", visible).split())
        if visible:
            salida.append((visible, entra))
    else:
        for k in ("titulo", "texto", "valor", "unidad", "etiqueta", "pre", "sub", "luego", "apunte"):
            v = r.get(k)
            if isinstance(v, str) and v.strip():
                salida.append((re.sub(r"\[\[|\]\]|\*", "", v), entra))
        if r.get("pie"):
            salida.append((r["pie"], float(r.get("pie_t") or 0.0)))
    return salida


def orden_repaso(proy: Path) -> dict:
    """Escribe repaso.md: el vídeo en palabras, para leerlo como lo oiría y lo leería un espectador."""
    plan, mat, medidas = cargar(proy)
    montaje, _, voces = poner_tiempos(plan, proy, medidas, mat)
    idioma = plan["video"].get("idioma", "es")
    pausa_frase = float(plan["voz"].get("pausa_frase", PAUSA_FRASE))
    oido: list[tuple[float, str]] = []
    for v in voces:
        _, car_a_t = reloj(v["texto"], medidas.get(f"t{v['toma']:03d}"), idioma)
        oido += [(v["t"] + car_a_t(m.start()), m.group(0)) for m in re.finditer(r"\S+", v["texto"])]
    out = ["# Repaso: lo que se oye y lo que se lee", "",
           "Léelo de arriba abajo como si fueras quien ve el vídeo por primera vez, sin acordarte del guion.", "",
           "1. **La locución**: léela en voz alta. ¿Cada frase es una frase entera, que se entiende sola y en el orden en que "
           "se habla? ¿Las pausas están donde uno pararía al contarlo? Una frase partida por dos puntos, un inciso antes del "
           "sujeto o un titular sin verbo pegado a la frase siguiente no se entienden de oído.",
           "2. **La columna «se lee»**: cada texto, ¿tiene sentido leído solo, como etiqueta? ¿Entra cuando se dice (el "
           "número de la derecha y lo que se está oyendo en ese plano)? ¿Sobra alguno?",
           "3. **Las cifras y los símbolos**: escritos como se escriben (3,5 %, 90.000 €), no como se dicen.", "",
           "Lo que no supere este repaso se arregla en plan.txt (otra frase, otra pausa, otro texto) antes de enseñar nada.", "",
           "## La locución, con sus pausas", ""]
    from voz import por_bloques  # noqa: PLC0415
    if por_bloques(plan["voz"]):
        out += ["*La voz se pide por bloques: la pausa entre dos frases de una misma toma (⏸) es la mínima que pide el "
                "guion; la de verdad la pone el locutor y es la que usa el montaje. La del final de cada toma es exacta.*", ""]
    for cap in plan["capitulos"]:
        for seg in cap["segmentos"]:
            if seg["tipo"] != "toma":
                out.append(f"- *(silencio de {seg['dur']:.1f} s)*")
                continue
            frases = seg.get("frases") or [{"texto": seg["texto"], "pausa": None}]
            partes = []
            for i, fr in enumerate(frases):
                partes.append(fr["texto"])
                if i < len(frases) - 1:
                    partes.append(f"⏸{(fr['pausa'] if fr['pausa'] is not None else pausa_frase):.2f}")
            out.append(f"- **{seg['n']}** (línea {seg['linea']}): " + " ".join(partes) + f" ⏸{seg['pausa']:.2f}")
    for cap in montaje["capitulos"]:
        out += ["", f"## {cap['id']} · {cap['titulo']}", "",
                "| seg. | línea | plano | se oye mientras está en pantalla | se lee (a los cuántos segundos entra) |", "|---|---|---|---|---|"]
        for r in cap["planos"]:
            ini = cap["inicio"] + r["t"]
            fin = ini + r["d"]
            dicho_ = " ".join(w for t, w in oido if ini - 0.08 <= t < fin - 0.08) or "*(nada)*"
            leido = " · ".join(f"«{txt}» (+{t:.1f})" for txt, t in _lo_que_se_lee(r)) or "—"
            clase = r["tipo"] + (" " + r["pieza"] if r.get("pieza") else "")
            out.append(f"| {ini:.1f} | {r.get('_ln', '')} | {clase} | {dicho_} | {leido.replace('|', '/')} |")
    destino = proy / "repaso.md"
    destino.write_text("\n".join(out) + "\n", encoding="utf-8")
    return {"repaso": str(destino), "planos": sum(len(c["planos"]) for c in montaje["capitulos"])}


def orden_montar(proy: Path) -> dict:
    plan, mat, medidas = cargar(proy)
    montaje, avisos, voces = poner_tiempos(plan, proy, medidas, mat)
    res = resumen(montaje, avisos, voces)
    n_marc = marcadores(montaje)
    (proy / "montaje").mkdir(exist_ok=True)
    escribir_json(proy / "montaje" / "montaje.json", montaje)
    escribir_json(proy / "montaje" / "voces.json", voces)
    res["subtitulos"] = str(proy / "subtitulos.srt")
    subtitulos(voces, medidas, plan["video"].get("idioma", "es"), proy / "subtitulos.srt")
    res["cartelas_de_falta"] = n_marc
    try:
        res["repaso"] = orden_repaso(proy)["repaso"]        # el vídeo en palabras: hay que leerlo antes de enseñar nada
    except (KeyError, ValueError, OSError):
        pass
    res["montaje"] = str(proy / "montaje" / "montaje.json")
    return res


def orden_voz(proy: Path) -> dict:
    """Lo que falta por locutar (voz/tanda.json) y lo que cuesta. Por bloques, una petición por bloque de tomas."""
    from voz import bloques_de, intentos, pedir_bloques, por_bloques  # noqa: PLC0415
    plan, _, _ = cargar(proy)
    hechas = leer_json(proy / "voz" / "huellas.json", {}) or {}
    pedir, extra = [], {}
    if por_bloques(plan["voz"]):
        # una petición por bloque: la voz ve el párrafo entero y no cambia de acento de una frase a otra
        pedir = pedir_bloques(proy, plan)
        estado = (leer_json(proy / "voz" / "bloques.json", {}) or {}).get("bloques", {})
        bloques = bloques_de(plan, proy)
        extra = {"por": "bloque", "bloques": len(bloques), "versiones_por_bloque": intentos(plan["voz"]),
                 "avisos": [a for b in bloques for a in (estado.get(b["h"], {}).get("avisos") or [])]}
    else:
        for cap in plan["capitulos"]:
            for seg in cap["segmentos"]:
                if seg["tipo"] != "toma":
                    continue
                # una petición por frase: cada una con su entonación de principio y de final
                frases = seg.get("frases") or [{"texto": seg["texto"], "pausa": None}]
                for nombre, fr in zip(nombres_de_frases(seg), frases):
                    h = huella(fr["texto"], plan["voz"])
                    existe = any((proy / "voz" / f"{nombre}{ext}").exists() for ext in (".mp3", ".wav", ".m4a", ".flac"))
                    if hechas.get(nombre) != h or not existe:
                        pedir.append({"index": seg["n"], "nombre": nombre, "texto": fr["texto"], "huella": h})
        extra = {"por": "frase"}
    (proy / "voz").mkdir(exist_ok=True)
    escribir_json(proy / "voz" / "tanda.json", pedir)
    acento = leer_json(proy / "voz" / "acento.json", {}) or {}
    if acento.get("lectura"):
        extra["acento"] = acento["lectura"]           # lo que midió `acento.py proyecto` la última vez
    return {"tomas": sum(1 for c in plan["capitulos"] for s in c["segmentos"] if s["tipo"] == "toma"),
            "por_generar": len(pedir), "coste_creditos": coste_voz([x["texto"] for x in pedir], plan["voz"]),
            "tanda": str(proy / "voz" / "tanda.json"), "voz": plan["voz"], **extra}


def orden_guion(proy: Path) -> dict:
    """Vuelve a escribir la narración de `guion.md` tal como se locuta en `plan.txt` (las frases cambian al repasar el
    plan, y el guion se queda viejo). Conserva lo de antes del primer capítulo (título, ángulo, gancho a mano) y la
    sección de fuentes; en medio, capítulo a capítulo, las tomas sin pausas ni planos."""
    plan = leer(proy / "plan.txt")
    ruta = proy / "guion.md"
    viejo = ruta.read_text(encoding="utf-8").splitlines() if ruta.exists() else []
    caps_md = [i for i, x in enumerate(viejo) if re.match(r"^## \d+\.", x)]
    fuentes = next((i for i, x in enumerate(viejo) if re.match(r"^## (Fuentes|Hechos y fuentes)", x)), None)
    cabeza = viejo[:caps_md[0]] if caps_md else (viejo[:fuentes] if fuentes is not None else viejo)
    if not cabeza:
        cabeza = [f"# {plan['video'].get('titulo') or proy.name}", ""]
    cola = viejo[fuentes:] if fuentes is not None else []
    cuerpo, palabras = [], 0
    for i, cap in enumerate(plan["capitulos"], start=1):
        cuerpo += [f"## {i}. {cap['titulo'] or 'Sin título'}", ""]
        for s in cap["segmentos"]:
            if s["tipo"] == "toma":
                cuerpo += [s["texto"], ""]
                palabras += len(s["texto"].split())
        cuerpo.append("")
    montaje = leer_json(proy / "montaje" / "montaje.json", {}) or {}
    dura = f"{int(montaje['duracion'] // 60)} min {int(montaje['duracion'] % 60)} s" if montaje.get("duracion") else \
        f"unos {palabras / 150:.1f} min (a 150 palabras por minuto)"
    linea = f"_Narración tal como se locuta: {palabras} palabras, {dura}. La escribe `plan.py guion` desde plan.txt._"
    cabeza = [x for x in cabeza if not x.startswith("_Narración tal como se locuta")]
    while cabeza and not cabeza[-1].strip():
        cabeza.pop()
    texto = "\n".join(cabeza + ["", linea, ""] + cuerpo + cola).rstrip() + "\n"
    ruta.write_text(texto, encoding="utf-8", newline="\n")
    return {"guion": str(ruta), "capitulos": len(plan["capitulos"]), "palabras": palabras}


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Guion técnico del documental: revisar, voz, producción, montaje y guion.")
    ap.add_argument("orden", choices=["revisar", "voz", "produccion", "montar", "repaso", "guion"])
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--lote", type=int, default=12, help="peticiones por tanda (1 si la cuenta solo admite un trabajo a la vez)")
    a = ap.parse_args()
    proy = Path(a.proyecto).resolve()
    try:
        if a.orden == "revisar":
            res = orden_revisar(proy)
        elif a.orden == "montar":
            res = orden_montar(proy)
        elif a.orden == "voz":
            res = orden_voz(proy)
        elif a.orden == "repaso":
            res = orden_repaso(proy)
        elif a.orden == "guion":
            res = orden_guion(proy)
        else:
            from produccion import orden_produccion  # noqa: PLC0415
            res = orden_produccion(proy, a.lote)
    except ErrorPlan as err:
        print(en_partes(json.dumps({"error": str(err)}, ensure_ascii=False), _MAPA_PARTES))
        sys.exit(2)
    print(en_partes(json.dumps(res, ensure_ascii=False), _MAPA_PARTES))


if __name__ == "__main__":
    main()
