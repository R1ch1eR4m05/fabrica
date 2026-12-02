"""Recursos gratuitos que no piden clave ni cuenta: imágenes reales, logos y efectos de sonido.

Complementan lo que genera Higgsfield (que sigue siendo el núcleo). Todo sale por stdout en
un JSON; lo que se baja queda apuntado en <proyecto>/archivo/creditos.json.

  python recursos.py buscar   --proyecto P --consulta "Semper Augustus tulip" [--consulta "tulipán Semper Augustus"]
                              [--fuente commons|openverse|todas] [--tipo foto|ilustracion|cualquiera]
                              [--min-ancho 1200] [--n 12]
      Busca en Wikimedia Commons y en Openverse. Deja en P/archivo/candidatas/ una hoja de
      contactos numerada (hoja-<slug>.jpg) y candidatas-<slug>.json. Solo licencias que dejan
      usar la imagen en un vídeo comercial y modificarla: dominio público, CC0, CC BY y
      CC BY-SA. --consulta se puede repetir (en inglés primero, luego en español): la siguiente
      solo se pide si la anterior no llena.

  python recursos.py bajar    --proyecto P --de <slug> --n 3 --nombre semper-augustus
  python recursos.py bajar    --proyecto P --url <página o archivo> --nombre obama [--autor … --licencia …]
      Baja la candidata a P/archivo/<nombre>.<ext> (1920 px de ancho si los tiene), la apunta
      en creditos.json (su crédito va en la descripción del vídeo, no en pantalla) y devuelve la
      línea lista para plan.txt:
      A @archivo/<nombre>.jpg | pie: <qué es lo que se ve>

  python recursos.py logo     --proyecto P --marca "Twitter" [--dominio twitter.com] [--variante 2] [--qid Q918]
      El logo de una marca en P/archivo/logos/<slug>.svg (con su vista en .png) o .png. Prueba,
      por este orden: Wikidata/Commons, Iconify, Simple Icons, icon.horse y el favicon de Google.

  python recursos.py sfx      --proyecto P --buscar "whoosh" [--n 8]
  python recursos.py sfx      --proyecto P --elegir <id> --como whoosh [--alinear] [--desde 0.4] [--dura 1.2]
      Efectos de sonido de Mixkit (catálogo en assets/mixkit-sfx-catalogo.json). --elegir lo
      baja y lo deja en P/sfx/<como>.wav: 48 kHz, estéreo, sin el silencio del principio y con
      el pico a −3 dBFS. Con el nombre de un efecto de serie (whoosh, golpe, papel…), el montaje
      usa el del proyecto en lugar del suyo; --alinear lo recorta por delante para que su golpe
      caiga en el mismo instante que el del de serie (el montaje lo dispara pensando en ese).

  python recursos.py creditos --proyecto P [--todas]
      Escribe P/archivo/creditos.md: el bloque de atribuciones para la descripción de YouTube.

Cuándo usar cada fuente, qué obliga cada licencia y las reglas (persona real → foto real):
references/recursos.md.

Peticiones: User-Agent genérico (documental-skill/1.0), sin nombre, proyecto ni contacto de
nadie. Sin identificarse, Wikimedia da 10 peticiones de API por minuto y Openverse 20 por
minuto y 200 al día: el script lleva la cuenta entre llamadas, espera solo y respeta el
Retry-After de un 429. Solo usa la biblioteca estándar de Python y ffmpeg (Pillow, si está,
solo para rotular la hoja cuando el ffmpeg del equipo no puede escribir texto).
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
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import wave
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (CACHE, SKILL_DIR, abrir_url, asegurar_utf8, correr, descargar, ejecutable,  # noqa: E402
                   escribir_json, leer_json, log)

AGENTE = "documental-skill/1.0"          # genérico a propósito: ni nombre, ni proyecto, ni contacto
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
# Los únicos anchos de miniatura que sirve Wikimedia (cualquier otro devuelve un 400).
PASOS_COMMONS = (250, 330, 500, 960, 1280, 1920, 3840)
# Peticiones por ventana (en segundos) que el script se permite, por debajo del tope de cada servicio.
RITMO = {"wikimedia": (8, 60.0), "openverse": (18, 60.0)}
ARCHIVO_RITMO = CACHE / "recursos-ritmo.json"

PD_URL = "https://creativecommons.org/publicdomain/mark/1.0/deed.es"
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/deed.es"
SFX_LICENCIA = "Mixkit Sound Effects Free License"
SFX_LICENCIA_URL = "https://mixkit.co/license/#sfxFree"

ORIGENES = {"flickr": "Flickr", "rawpixel": "rawpixel", "met": "The Metropolitan Museum of Art", "nasa": "NASA",
            "europeana": "Europeana", "wordpress": "WordPress Photo Directory", "stocksnap": "StockSnap",
            "rijksmuseum": "Rijksmuseum", "smithsonian": "Smithsonian", "geographorguk": "Geograph",
            "spacex": "SpaceX", "wikimedia": "Wikimedia Commons", "nypl": "New York Public Library",
            "brooklynmuseum": "Brooklyn Museum", "clevelandmuseum": "Cleveland Museum of Art"}


class Fallo(Exception):
    """Un error que se le cuenta al usuario tal cual."""


# ─────────────────────────────── utilidades ───────────────────────────────

def slug(texto: str, tope: int = 48) -> str:
    s = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:tope].strip("-") or "sin-nombre"


def limpio(valor) -> str:
    """Texto llano de un campo que llega con HTML (los de Commons): sin lo oculto ni las etiquetas."""
    s = str(valor or "")
    s = re.sub(r"(?is)<(span|div|p)\b[^>]*display:\s*none[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?is)<(style|script)\b[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", html.unescape(s)).strip()
    return re.sub(r"\s+([,.;:])", r"\1", s)


def corto(texto: str, tope: int) -> str:
    texto = (texto or "").strip()
    if len(texto) <= tope:
        return texto
    return texto[:tope - 1].rsplit(" ", 1)[0].rstrip(" ,;:·-") + "…"


def hoy() -> str:
    return time.strftime("%Y-%m-%d")


def relativa(ruta: Path, proy: Path) -> str:
    return Path(ruta).resolve().relative_to(proy.resolve()).as_posix()


# ──────────────────────────────────── red ────────────────────────────────────

def _turno(servicio: str) -> None:
    """Espera, si hace falta, para no pasar del ritmo del servicio. La cuenta se guarda entre llamadas."""
    tope, ventana = RITMO[servicio]
    datos = leer_json(ARCHIVO_RITMO, {}) or {}
    ahora = time.time()
    marcas = [t for t in datos.get(servicio, []) if 0 <= ahora - t < ventana]
    if len(marcas) >= tope:
        espera = ventana - (ahora - marcas[0]) + 0.5
        log(f"  {servicio}: {tope} peticiones en el último minuto; espero {espera:.0f} s para no pasar del límite")
        time.sleep(max(0.0, espera))
        ahora = time.time()
        marcas = [t for t in marcas if ahora - t < ventana]
    marcas.append(ahora)
    datos[servicio] = marcas
    try:
        escribir_json(ARCHIVO_RITMO, datos)
    except OSError:
        pass


def _espera_de(e: urllib.error.HTTPError, intento: int) -> float:
    try:
        return min(float(e.headers.get("Retry-After") or 0), 120.0) or 6.0 * (intento + 1)
    except (TypeError, ValueError):
        return 6.0 * (intento + 1)


def abrir(url: str, servicio: str | None = None, timeout: int = 60, cabeceras: dict | None = None):
    """Abre una url con el agente genérico; guarda el turno del servicio y espera ante un 429 o un 503."""
    for intento in range(4):
        if servicio:
            _turno(servicio)
        try:
            return abrir_url(url, timeout, cabeceras={"User-Agent": AGENTE, **(cabeceras or {})})
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and intento < 3:
                espera = _espera_de(e, intento)
                log(f"  {urllib.parse.urlsplit(url).netloc} pide ir más despacio ({e.code}); espero {espera:.0f} s")
                time.sleep(espera + 0.5)
                continue
            raise
    raise Fallo(f"no se pudo abrir {url}")


def pedir_json(url: str, parametros: dict | None = None, servicio: str | None = None) -> tuple[dict, dict]:
    if parametros:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(parametros)
    try:
        with abrir(url, servicio) as r:
            return json.loads(r.read().decode("utf-8", "replace")), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        cuerpo = e.read()[:300].decode("utf-8", "replace") if e.fp else ""
        raise Fallo(f"{urllib.parse.urlsplit(url).netloc} respondió {e.code}: {limpio(cuerpo)[:200]}") from e
    except (OSError, ValueError) as e:
        raise Fallo(f"no se pudo consultar {urllib.parse.urlsplit(url).netloc}: {e}") from e


def bajar_archivo(url: str, destino: Path, timeout: int = 180) -> dict | None:
    """Descarga con el agente genérico (y espera ante un 429). Devuelve las cabeceras, o None si no se pudo.
    Si el servidor rechaza el agente genérico, prueba con la descarga normal de la skill."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".parcial")
    try:
        with abrir(url, None, timeout) as r, open(tmp, "wb") as f:
            cab = {k.lower(): v for k, v in r.headers.items()}
            shutil.copyfileobj(r, f, 1 << 20)
        tmp.replace(destino)
        return cab
    except urllib.error.HTTPError as e:
        tmp.unlink(missing_ok=True)
        if e.code not in (401, 403, 406):         # no está o el servidor falla: insistir no lo arregla
            return None
    except (OSError, Fallo):
        tmp.unlink(missing_ok=True)
    return {} if descargar(url, destino, timeout, reintentos=2) else None


# ───────────────────────────── archivos y medidas ─────────────────────────────

def tipo_de(ruta: Path) -> str:
    """La extensión que le corresponde a un archivo por lo que contiene (no por su nombre)."""
    with open(ruta, "rb") as f:
        cab = f.read(1024)
    if cab[:3] == b"\xff\xd8\xff":
        return "jpg"
    if cab[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if cab[:4] == b"RIFF" and cab[8:12] == b"WEBP":
        return "webp"
    if cab[:4] == b"RIFF" and cab[8:12] == b"WAVE":
        return "wav"
    if cab[:4] in (b"GIF8",):
        return "gif"
    if cab[:4] in (b"II*\x00", b"MM\x00*"):
        return "tif"
    if cab[:4] == b"\x00\x00\x01\x00":
        return "ico"
    if cab[:3] == b"ID3" or cab[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    texto = cab.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if b"<svg" in texto and not texto.startswith((b"<!doctype html", b"<html")):
        return "svg"
    return ""


def medidas(ruta: Path) -> tuple[int, int]:
    """Ancho y alto reales de una imagen (ffprobe; en un SVG, lo que declara)."""
    ruta = Path(ruta)
    if tipo_de(ruta) == "svg":
        t = ruta.read_text(encoding="utf-8", errors="replace")[:4000]
        m = re.search(r"<svg\b[^>]*>", t, re.S)
        cab = m.group(0) if m else ""
        w = re.search(r'\bwidth="([\d.]+)(?:px)?"', cab)
        h = re.search(r'\bheight="([\d.]+)(?:px)?"', cab)
        if w and h:
            return round(float(w.group(1))), round(float(h.group(1)))
        vb = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', cab)
        return (round(float(vb.group(1))), round(float(vb.group(2)))) if vb else (0, 0)
    r = correr([ejecutable("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(ruta)], timeout=60)
    m = re.search(r"(\d+)x(\d+)", r.stdout or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def ff(args: list[str], cwd: Path | None = None, timeout: int = 300):
    return correr([ejecutable("ffmpeg") or "ffmpeg", "-hide_banner", "-nostdin", "-y", *args], cwd=cwd, timeout=timeout)


# ───────────────────────────────── licencias ─────────────────────────────────

def licencia_commons(ext: dict) -> dict | None:
    """Una de las cuatro familias admitidas (dominio público, CC0, CC BY, CC BY-SA) o None."""
    codigo = limpio((ext.get("License") or {}).get("value")).lower()
    nombre = limpio((ext.get("LicenseShortName") or {}).get("value"))
    url = limpio((ext.get("LicenseUrl") or {}).get("value"))
    bajo = nombre.lower()
    if re.search(r"(^|[-\s])(nc|nd)([-\s]|$)", codigo) or re.search(r"\b(nc|nd)\b", bajo):
        return None
    version = (re.search(r"\d\.\d", nombre) or re.search(r"\d\.\d", codigo))
    version = version.group(0) if version else "4.0"
    if codigo.startswith("cc-by-sa") or bajo.startswith("cc by-sa") or bajo.startswith("cc-by-sa"):
        return {"licencia": nombre if bajo.startswith("cc by-sa") else codigo.upper().replace("CC-BY-SA-", "CC BY-SA "),
                "licencia_url": url or f"https://creativecommons.org/licenses/by-sa/{version}/", "familia": "by-sa"}
    if codigo.startswith("cc-by") or bajo.startswith("cc by") or bajo.startswith("cc-by"):
        return {"licencia": nombre if bajo.startswith("cc by") else codigo.upper().replace("CC-BY-", "CC BY "),
                "licencia_url": url or f"https://creativecommons.org/licenses/by/{version}/", "familia": "by"}
    if codigo in ("cc0", "cc-zero") or bajo.startswith("cc0"):
        return {"licencia": "CC0", "licencia_url": url or CC0_URL, "familia": "cc0"}
    if codigo.startswith("pd") or "public domain" in bajo or bajo.startswith("pd") or "no restrictions" in bajo \
            or "dominio público" in bajo:
        return {"licencia": "Dominio público", "licencia_url": url or PD_URL, "familia": "pd"}
    return None


def licencia_openverse(r: dict) -> dict | None:
    lic, ver = (r.get("license") or "").lower(), r.get("license_version") or ""
    url = r.get("license_url") or ""
    if lic == "cc0":
        return {"licencia": "CC0", "licencia_url": url or CC0_URL, "familia": "cc0"}
    if lic == "pdm":
        return {"licencia": "Dominio público", "licencia_url": url or PD_URL, "familia": "pd"}
    if lic in ("by", "by-sa"):
        return {"licencia": f"CC {lic.upper()} {ver}".strip(), "licencia_url": url, "familia": lic}
    return None


def licencia_declarada(texto: str) -> dict | None:
    """La licencia que dice quien dirige al bajar una url suelta (--licencia)."""
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower().strip()
    t = re.sub(r"[\s_]+", " ", t.replace("-", " "))
    if t in ("pd", "pdm", "dominio publico", "public domain"):
        return {"licencia": "Dominio público", "licencia_url": PD_URL, "familia": "pd"}
    if t in ("cc0", "cc zero"):
        return {"licencia": "CC0", "licencia_url": CC0_URL, "familia": "cc0"}
    if t in ("propia", "propio", "del usuario", "cedida", "con permiso"):
        return {"licencia": "Material propio o cedido", "licencia_url": "", "familia": "propia"}
    m = re.fullmatch(r"cc by( sa)?(?: (\d(?:\.\d)?))?", t)
    if m:
        sa, ver = bool(m.group(1)), m.group(2) or "4.0"
        return {"licencia": f"CC BY{'-SA' if sa else ''} {ver}",
                "licencia_url": f"https://creativecommons.org/licenses/by{'-sa' if sa else ''}/{ver}/deed.es",
                "familia": "by-sa" if sa else "by"}
    return None


OBLIGA = {"pd": "nada (se cita por cortesía)", "cc0": "nada (se cita por cortesía)",
          "by": "atribución: autor, licencia y enlace, y decir si se ha modificado",
          "by-sa": "atribución y compartir igual: lo que derive de la imagen queda bajo la misma licencia",
          "propia": "lo acordado con quien la cede"}


# ─────────────────────────────── Wikimedia Commons ───────────────────────────────

CAMPOS_EXT = ("LicenseShortName|License|LicenseUrl|Artist|Credit|ObjectName|ImageDescription|UsageTerms|"
              "AttributionRequired|DateTimeOriginal|Restrictions|Categories")
MIMES_BITMAP = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/tiff": "tif"}
ES_OBRA = re.compile(r"paint|engrav|drawing|illustrat|woodcut|etching|lithograph|manuscript|\bmaps?\b|prints?\b|"
                     r"fresco|mosaic|watercolo|sculpt|coins?\b|books?\b|posters?\b|diagram|charts?\b|logos?\b", re.I)


def _sin_utm(url: str) -> str:
    return (url or "").split("?")[0]


def fecha_limpia(fecha: str) -> str:
    """La fecha de una obra como la da Commons, sin «Tomada el» ni la hora («6 de diciembre de 2012»)."""
    fecha = re.sub(r"(?i)^(tomada el|taken on)\s+", "", (fecha or "").strip())
    fecha = re.sub(r",?\s*\d{1,2}:\d{2}(:\d{2})?\s*$", "", fecha)
    return "" if re.fullmatch(r"(?i)\{?(unknown|desconocid[ao]|fecha desconocida|unknown date)\}?", fecha) else fecha


def _candidata_commons(pagina: dict, tipo: str) -> tuple[dict | None, str]:
    """La ficha de un archivo de Commons, o el motivo por el que no vale."""
    info = (pagina.get("imageinfo") or [None])[0]
    if not info:
        return None, "sin_datos"
    mime = info.get("mime") or ""
    if mime not in MIMES_BITMAP and not (mime == "image/svg+xml" and tipo != "foto"):
        return None, "formato"
    ext = info.get("extmetadata") or {}
    lic = licencia_commons(ext)
    if not lic:
        return None, "licencia"
    nombre_archivo = re.sub(r"^(File|Archivo):", "", pagina.get("title") or "")
    titulo = limpio((ext.get("ObjectName") or {}).get("value"))
    titulo = re.sub(r"^(neerlandés|inglés|alemán|francés|italiano|español|latín|portugués|ruso|polaco|sueco|danés|"
                    r"checo|húngaro|japonés|chino|árabe|griego|turco|catalán):\s*", "", titulo)   # «neerlandés: Flora's…»
    if not titulo or len(titulo) > 140 or "label QS:" in titulo:
        titulo = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", nombre_archivo)
    autor = limpio((ext.get("Artist") or {}).get("value"))
    autor = re.sub(r"\s*\((?:talk|discusión|d|page does not exist)[^)]*\)", "", autor)
    if re.fullmatch(r"(?i)(desconocido|unknown( author| artist)?|an[oó]nimo|anonymous|autor desconocido)?\s*", autor):
        autor = ""
    if not autor:                                 # sin autor, a quien haya que acreditar (un museo, una biblioteca)
        de_donde = re.sub(r"https?://\S+", "", limpio((ext.get("Credit") or {}).get("value"))).strip(" ,;:·-")
        if de_donde and not re.fullmatch(r"(?i)(trabajo propio|own work|obra propia|self[- ]made)", de_donde):
            autor = de_donde
    fecha = fecha_limpia(limpio((ext.get("DateTimeOriginal") or {}).get("value")))
    categorias = limpio((ext.get("Categories") or {}).get("value"))
    años = [int(a) for a in re.findall(r"\b(1[0-9]{3}|20[0-9]{2})\b", fecha)]
    obra = bool(ES_OBRA.search(categorias)) or (bool(años) and min(años) < 1850) or mime == "image/svg+xml"
    c = {
        "fuente": "commons", "origen": "Wikimedia Commons", "id": pagina.get("title"),
        "titulo": corto(titulo, 120), "autor": corto(autor, 160), **lic,
        "pagina": info.get("descriptionurl") or "", "url": _sin_utm(info.get("url")),
        "ancho": int(info.get("width") or 0), "alto": int(info.get("height") or 0), "mime": mime,
        "fecha_obra": corto(fecha, 60), "descripcion": corto(limpio((ext.get("ImageDescription") or {}).get("value")), 260),
        "miniatura": _sin_utm(info.get("thumburl")), "clase": "obra" if obra else "foto",
    }
    avisos = limpio((ext.get("Restrictions") or {}).get("value"))
    if avisos:
        c["avisos"] = avisos
    return c, ""


def buscar_commons(consulta: str, tipo: str, min_ancho: int, limite: int = 50) -> tuple[list[dict], dict]:
    filtro = "filetype:bitmap" if tipo == "foto" else "filetype:bitmap|drawing"
    if tipo == "foto" and min_ancho > 0:
        filtro += f" filew:>{min_ancho - 1}"
    datos, _ = pedir_json(COMMONS_API, {
        "action": "query", "format": "json", "formatversion": 2, "generator": "search",
        "gsrsearch": f"{consulta} {filtro}", "gsrnamespace": 6, "gsrlimit": limite,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 330,
        "iiextmetadatafilter": CAMPOS_EXT, "iiextmetadatalanguage": "es",
    }, "wikimedia")
    if datos.get("error"):
        raise Fallo("Commons: " + str(datos["error"].get("info") or datos["error"]))
    paginas = sorted((datos.get("query") or {}).get("pages") or [], key=lambda p: p.get("index", 0))
    salida, fuera = [], {}
    for p in paginas:
        c, motivo = _candidata_commons(p, tipo)
        if c and c["mime"] != "image/svg+xml" and c["ancho"] < min_ancho:
            c, motivo = None, "pequeñas"
        if c:
            salida.append(c)
        else:
            fuera[motivo] = fuera.get(motivo, 0) + 1
    return salida, fuera


def ficha_commons(titulo: str, ancho: int = 330) -> dict:
    """Los datos de un archivo de Commons por su nombre (una petición)."""
    if not re.match(r"(?i)^(file|archivo):", titulo):
        titulo = "File:" + titulo
    datos, _ = pedir_json(COMMONS_API, {
        "action": "query", "format": "json", "formatversion": 2, "titles": titulo,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": ancho,
        "iiextmetadatafilter": CAMPOS_EXT, "iiextmetadatalanguage": "es",
    }, "wikimedia")
    paginas = (datos.get("query") or {}).get("pages") or []
    if not paginas or paginas[0].get("missing") or not paginas[0].get("imageinfo"):
        raise Fallo(f"«{titulo}» no está en Wikimedia Commons (si sale en Wikipedia pero no en Commons, "
                    "suele ser una imagen con derechos: no vale)")
    return paginas[0]


def url_commons(c: dict, objetivo: int) -> tuple[str, bool]:
    """La url que conviene bajar de un archivo de Commons y si es el original (sin reescalar).
    Wikimedia solo sirve miniaturas de unos anchos fijos, y nunca más anchas que el original."""
    paso = next((p for p in PASOS_COMMONS if p >= objetivo), PASOS_COMMONS[-1])
    es_web = c.get("mime") in ("image/jpeg", "image/png", "image/webp")
    vectorial = c.get("mime") == "image/svg+xml"
    if not vectorial and c.get("ancho", 0) <= paso:
        return c["url"], True                      # el original ya es de ese tamaño o menor
    mini = c.get("miniatura") or ""
    patron = r"/((?:lossy-|lossless-)?(?:page\d+-)?)\d+px-"       # …/330px-X.jpg, …/lossy-page1-330px-X.tif.jpg
    if re.search(patron, mini):
        return re.sub(patron, rf"/\g<1>{paso}px-", mini), False
    return (c["url"], True) if es_web else ("", False)


# ───────────────────────────────── Openverse ─────────────────────────────────

def _candidata_openverse(r: dict) -> tuple[dict | None, str]:
    lic = licencia_openverse(r)
    if not lic:
        return None, "licencia"
    if not r.get("url"):
        return None, "sin_datos"
    origen = (r.get("source") or r.get("provider") or "").lower()
    etiquetas = [t.get("name") for t in (r.get("tags") or []) if t.get("name") and not t.get("accuracy")][:10]
    return {
        "fuente": "openverse", "origen": ORIGENES.get(origen) or origen.replace("_", " ").title() or "Openverse",
        "id": r.get("id"), "titulo": corto(limpio(r.get("title")) or "Sin título", 120),
        "autor": corto(limpio(r.get("creator")), 160), **lic,
        "pagina": r.get("foreign_landing_url") or "", "url": r["url"],
        "ancho": int(r.get("width") or 0), "alto": int(r.get("height") or 0), "mime": "",
        "fecha_obra": "", "descripcion": corto(", ".join(etiquetas), 200),
        "miniatura": r.get("thumbnail") or r["url"],
        "clase": "obra" if r.get("category") in ("illustration", "digitized_artwork") else "foto",
    }, ""


def buscar_openverse(consulta: str, tipo: str, min_ancho: int) -> tuple[list[dict], dict, dict]:
    # Fuera wikimedia (Commons ya se busca aparte, con mejores datos), rawpixel (lo que sirve sin cuenta es
    # una vista de 1300 px con su marca de agua, aunque anuncie 5000: comprobado el 16-11-2026) y svgsilh
    # (siluetas prediseñadas que copan las «ilustraciones» y no son imagen real de nada).
    parametros = {"q": consulta, "license": "cc0,pdm,by,by-sa", "page_size": 20, "mature": "false",
                  "excluded_source": "wikimedia,rawpixel,svgsilh"}
    if tipo == "ilustracion":
        parametros["category"] = "illustration,digitized_artwork"
    if min_ancho > 1024:
        parametros["size"] = "large"                    # lo de Flickr llega a 1024 px por esta vía: sin esto solo sale eso
    datos, cab = pedir_json(OPENVERSE_API, parametros, "openverse")
    salida, sin_medida, fuera = [], [], {}
    for r in datos.get("results") or []:
        c, motivo = _candidata_openverse(r)
        if c and not c["ancho"]:
            sin_medida.append(c)          # los museos no suelen decir el tamaño: se sabrá al bajarla
        elif c and c["ancho"] < min_ancho:
            fuera["pequeñas"] = fuera.get("pequeñas", 0) + 1
        elif c:
            salida.append(c)
        else:
            fuera[motivo] = fuera.get(motivo, 0) + 1
    salida += sin_medida
    cuota = {"por_minuto": f"{cab.get('x-ratelimit-available-anon_burst', '?')} de {cab.get('x-ratelimit-limit-anon_burst', '20/min')}",
             "por_dia": f"{cab.get('x-ratelimit-available-anon_sustained', '?')} de {cab.get('x-ratelimit-limit-anon_sustained', '200/day')}"}
    return salida, fuera, cuota


def ficha_openverse(uuid: str) -> dict:
    datos, _ = pedir_json(f"{OPENVERSE_API}{uuid}/", None, "openverse")
    c, motivo = _candidata_openverse(datos)
    if not c:
        raise Fallo("esa imagen de Openverse no tiene una licencia admitida (dominio público, CC0, CC BY o CC BY-SA)"
                    if motivo == "licencia" else "Openverse no dio los datos de esa imagen")
    return c


# ─────────────────────────────── hoja de contactos ───────────────────────────────

MINI_W, MINI_H, PIE, MARGEN = 330, 248, 46, 8
CELDA_W, CELDA_H = MINI_W + 2 * MARGEN, MINI_H + PIE + MARGEN


def fuente_rotulos() -> Path | None:
    """Una fuente con la que rotular: la del sistema o, si no hay, una de las que lleva la skill."""
    for cand in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf",
                 "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
                 "/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                 SKILL_DIR / "motor" / "fuentes" / "CourierPrime-Bold.ttf"):
        if Path(cand).exists():
            return Path(cand)
    return None


def _rotulos(c: dict) -> tuple[str, str, str]:
    medida = f"{c['ancho']}×{c['alto']}" if c.get("ancho") else "SVG" if c.get("mime") == "image/svg+xml" else "tamaño ?"
    return str(c["n"]), f"{c['licencia']} · {medida}", corto(f"{c['origen']} · {c['titulo']}", 46)


def _celdas_ffmpeg(candidatas: list[dict], minis: dict[int, Path], tmp: Path, con_texto: bool) -> bool:
    fuente = fuente_rotulos() if con_texto else None
    if con_texto and not fuente:
        return False
    if fuente:
        shutil.copy2(fuente, tmp / f"rotulos{fuente.suffix.lower()}")
        letra = f"rotulos{fuente.suffix.lower()}"
    vacia = ["-f", "lavfi", "-i", f"color=c=0x4a4e57:s={MINI_W}x{MINI_H}"]
    for i, c in enumerate(candidatas, 1):
        mini = minis.get(c["n"])
        filtro = (f"[2:v]scale={MINI_W}:{MINI_H}:force_original_aspect_ratio=decrease:flags=lanczos[m];"
                  f"[1:v][m]overlay=(W-w)/2:(H-h)/2:format=auto[z];[0:v][z]overlay={MARGEN}:{MARGEN}")
        if fuente:
            for clave, texto in zip("abc", _rotulos(c)):
                (tmp / f"{clave}{i:02d}.txt").write_text(texto if mini or clave != "c" else "sin miniatura", encoding="utf-8")
            filtro += (f",drawtext=fontfile={letra}:textfile=a{i:02d}.txt:expansion=none:x={MARGEN + 8}:y={MARGEN + 8}"
                       ":fontsize=24:fontcolor=white:box=1:boxcolor=black@0.8:boxborderw=7"
                       f",drawtext=fontfile={letra}:textfile=b{i:02d}.txt:expansion=none:x={MARGEN + 2}:y={MARGEN + MINI_H + 7}"
                       ":fontsize=15:fontcolor=white"
                       f",drawtext=fontfile={letra}:textfile=c{i:02d}.txt:expansion=none:x={MARGEN + 2}:y={MARGEN + MINI_H + 27}"
                       ":fontsize=12:fontcolor=0xa9b1bd")
        celda = tmp / f"celda-{i:02d}.png"
        # Con su miniatura y, si ffmpeg no la sabe leer, con el hueco vacío (el rótulo sigue diciendo cuál es).
        for entrada in ([["-i", mini.name], vacia] if mini else [vacia]):
            r = ff(["-f", "lavfi", "-i", f"color=c=0x15171c:s={CELDA_W}x{CELDA_H}",
                    "-f", "lavfi", "-i", f"color=c=0x4a4e57:s={MINI_W}x{MINI_H}", *entrada,
                    "-filter_complex", filtro, "-frames:v", "1", "-update", "1", celda.name], cwd=tmp, timeout=120)
            if r.returncode == 0 and celda.exists():
                break
        else:
            log("  ffmpeg no pudo hacer la celda de la hoja: " + (r.stderr or "")[-200:].strip())
            return False
    return True


def _rotular_con_pillow(candidatas: list[dict], tmp: Path) -> bool:
    """Si el ffmpeg del equipo no escribe texto (sin drawtext o sin fuente), los rótulos los pone Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:  # noqa: BLE001
        return False
    fuente = fuente_rotulos()

    def letra(cuerpo: int):
        try:
            return ImageFont.truetype(str(fuente), cuerpo) if fuente else ImageFont.load_default()
        except OSError:
            return ImageFont.load_default()
    for i, c in enumerate(candidatas, 1):
        ruta = tmp / f"celda-{i:02d}.png"
        im = Image.open(ruta).convert("RGB")
        d = ImageDraw.Draw(im)
        numero, linea1, linea2 = _rotulos(c)
        caja = d.textbbox((MARGEN + 8, MARGEN + 8), numero, font=letra(24))
        d.rectangle((caja[0] - 7, caja[1] - 7, caja[2] + 7, caja[3] + 7), fill=(0, 0, 0))
        d.text((MARGEN + 8, MARGEN + 8), numero, font=letra(24), fill="white")
        d.text((MARGEN + 2, MARGEN + MINI_H + 7), linea1, font=letra(15), fill="white")
        d.text((MARGEN + 2, MARGEN + MINI_H + 27), linea2, font=letra(12), fill=(169, 177, 189))
        im.save(ruta)
    return True


def hoja_contactos(candidatas: list[dict], destino: Path, columnas: int = 4) -> dict:
    """Baja las miniaturas y monta la hoja numerada. Devuelve cómo ha quedado rotulada."""
    tmp = Path(tempfile.mkdtemp(prefix="hoja-"))
    try:
        minis: dict[int, Path] = {}
        for c in candidatas:
            crudo = tmp / f"mini-{c['n']:02d}"
            if c.get("miniatura") and bajar_archivo(c["miniatura"], crudo, 60) is not None and tipo_de(crudo) in (
                    "jpg", "png", "webp", "gif"):
                final = crudo.with_suffix("." + tipo_de(crudo))
                crudo.replace(final)
                minis[c["n"]] = final
            else:
                log(f"  sin miniatura de la candidata {c['n']}")
            time.sleep(0.12)                 # de una en una y sin prisa: nada de ráfagas
        rotulos = "ffmpeg"
        forzar = os.environ.get("RECURSOS_HOJA", "").lower()       # solo para pruebas: pillow | sin-texto
        if forzar in ("pillow", "sin-texto") or not _celdas_ffmpeg(candidatas, minis, tmp, True):
            for viejo in tmp.glob("celda-*.png"):
                viejo.unlink()
            if not _celdas_ffmpeg(candidatas, minis, tmp, False):
                raise Fallo("ffmpeg no pudo montar la hoja de contactos")
            rotulos = "pillow" if forzar != "sin-texto" and _rotular_con_pillow(candidatas, tmp) else "sin rótulos"
        filas = math.ceil(len(candidatas) / columnas)
        destino.parent.mkdir(parents=True, exist_ok=True)
        r = ff(["-framerate", "1", "-start_number", "1", "-i", "celda-%02d.png", "-vf",
                f"tile={min(columnas, len(candidatas))}x{filas}:padding=4:margin=6:color=0x0b0c0f",
                "-frames:v", "1", "-q:v", "3", "-update", "1", str(destino.resolve())], cwd=tmp, timeout=300)
        if r.returncode != 0 or not destino.exists():
            raise Fallo("ffmpeg no pudo montar la hoja de contactos: " + (r.stderr or "")[-300:])
        return {"rotulos": rotulos, "miniaturas": len(minis), "columnas": min(columnas, len(candidatas))}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ─────────────────────────────────── créditos ───────────────────────────────────

def ruta_creditos(proy: Path) -> Path:
    return proy / "archivo" / "creditos.json"


def leer_creditos(proy: Path) -> list[dict]:
    datos = leer_json(ruta_creditos(proy), []) or []
    return datos if isinstance(datos, list) else list(datos.get("recursos") or [])


def apuntar(proy: Path, entrada: dict) -> None:
    """Añade un recurso a creditos.json; si ya había uno con ese archivo, lo sustituye. De paso quita
    los apuntes de archivos que ya no están (los que se han borrado a mano)."""
    lista = [e for e in leer_creditos(proy)
             if e.get("archivo") != entrada["archivo"] and (proy / str(e.get("archivo"))).is_file()]
    lista.append(entrada)
    escribir_json(ruta_creditos(proy), lista)


def credito_en_pantalla(c: dict, prefijo: str | None = None) -> str:
    """El crédito corto que va sobre la imagen: «Foto: autor · licencia · origen» (sin barras verticales)."""
    prefijo = prefijo or ("Imagen" if c.get("clase") == "obra" else "Foto")
    autor = corto(c.get("autor") or "autor desconocido", 60)
    return " · ".join(p.replace("|", "/").strip() for p in (f"{prefijo}: {autor}", c["licencia"], c.get("origen") or ""))


# ──────────────────────────────────── buscar ────────────────────────────────────

def cmd_buscar(args) -> dict:
    proy = Path(args.proyecto)
    consultas = [q.strip() for q in args.consulta if q.strip()]
    if not consultas:
        raise Fallo("falta --consulta")
    nombre = slug(args.slug or consultas[0])
    fuera: dict[str, int] = {}
    avisos: list[str] = []
    cuota = None
    a: list[dict] = []          # de Commons
    b: list[dict] = []          # de Openverse
    vistos: set = set()

    def suma(destino: list[dict], lista: list[dict], descartes: dict) -> None:
        for c in lista:
            if (c["fuente"], c["id"]) not in vistos:
                vistos.add((c["fuente"], c["id"]))
                destino.append(c)
        for k, v in descartes.items():
            fuera[k] = fuera.get(k, 0) + v

    # Las consultas van en orden y la siguiente solo se pide si la anterior no llena: así la segunda
    # (el mismo tema en español) completa sin ensuciar, y no se gasta cupo de más.
    for q in consultas:
        if args.fuente in ("commons", "todas") and len(a) < args.n:
            try:
                suma(a, *buscar_commons(q, args.tipo, args.min_ancho))
            except Fallo as e:
                avisos.append(f"Commons («{q}»): {e}")
        if args.fuente in ("openverse", "todas") and len(b) < args.n:
            try:
                lista, descartes, cuota = buscar_openverse(q, args.tipo, args.min_ancho)
                suma(b, lista, descartes)
            except Fallo as e:
                avisos.append(f"Openverse («{q}»): {e}")
    # De las dos fuentes: dos de Commons (mejores datos y más tamaño) por cada una de Openverse.
    candidatas: list[dict] = []
    while (a or b) and len(candidatas) < args.n:
        for _ in range(2):
            if a and len(candidatas) < args.n:
                candidatas.append(a.pop(0))
        if b and len(candidatas) < args.n:
            candidatas.append(b.pop(0))
    for i, c in enumerate(candidatas, 1):
        c["n"] = i
        c["tipo_buscado"] = args.tipo
    carpeta = proy / "archivo" / "candidatas"
    res: dict = {"ok": bool(candidatas), "slug": nombre, "consultas": consultas, "fuente": args.fuente,
                 "tipo": args.tipo, "min_ancho": args.min_ancho, "total": len(candidatas)}
    if fuera:
        res["descartadas"] = fuera
    if cuota:
        res["cuota_openverse"] = cuota
    if avisos:
        res["avisos"] = avisos
    if not candidatas:
        res["error"] = "no hay candidatas con licencia admitida y ese tamaño"
        if fuera.get("pequeñas"):
            res["pista"] = (f"{fuera['pequeñas']} se quedaron fuera por pequeñas: repite con --min-ancho 1000 "
                            "(lo de Flickr en Openverse llega a 1024 px) o busca en Commons")
        return res
    hoja = carpeta / f"hoja-{nombre}.jpg"
    res["hoja_como"] = hoja_contactos(candidatas, hoja)
    escribir_json(carpeta / f"candidatas-{nombre}.json", {"consultas": consultas, "fecha": hoy(), "candidatas": candidatas})
    res["hoja"] = str(hoja.resolve())
    res["json"] = str((carpeta / f"candidatas-{nombre}.json").resolve())
    res["candidatas"] = [{k: c.get(k) for k in ("n", "fuente", "origen", "id", "titulo", "autor", "licencia", "licencia_url",
                                                 "pagina", "url", "ancho", "alto", "fecha_obra", "descripcion")}
                         for c in candidatas]
    if fuera.get("pequeñas") and len(candidatas) < args.n:
        res["pista"] = f"{fuera['pequeñas']} se quedaron fuera por medir menos de {args.min_ancho} px de ancho"
    res["siguiente"] = (f"mira la hoja y baja la que valga: recursos.py bajar --proyecto … --de {nombre} --n <número> "
                        "--nombre <nombre-corto>")
    return res


# ───────────────────────────────────── bajar ─────────────────────────────────────

def _de_url(url: str, args) -> dict:
    """La ficha de una imagen a partir de su dirección: Commons, Openverse o una url suelta con licencia declarada."""
    partes = urllib.parse.urlsplit(url)
    host, ruta = partes.netloc.lower(), urllib.parse.unquote(partes.path)
    trozo = urllib.parse.unquote(partes.fragment)
    m = re.search(r"(?:File|Archivo|Fichier|Datei):([^/?#]+)$", ruta) or re.search(r"(?:File|Archivo):([^/?#]+)$", trozo)
    if host.endswith(("wikimedia.org", "wikipedia.org")):
        if not m and ("upload.wikimedia.org" in host or "thumb.wikimedia.org" in host):
            piezas = [p for p in ruta.split("/") if p]
            if "thumb" in piezas and len(piezas) >= 2:
                nombre = piezas[-2]
            else:
                nombre = piezas[-1] if piezas else ""
        else:
            nombre = m.group(1) if m else ""
        if not nombre:
            raise Fallo("no reconozco el archivo en esa dirección de Wikimedia; pasa la de su página (…/wiki/File:Nombre.jpg)")
        c, motivo = _candidata_commons(ficha_commons(nombre.replace("_", " ")), "cualquiera")
        if not c:
            raise Fallo("ese archivo de Commons no vale: " + {
                "licencia": "su licencia no es dominio público, CC0, CC BY ni CC BY-SA",
                "formato": "no es una imagen"}.get(motivo, motivo))
        return c
    m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", url)
    if "openverse.org" in host and m:
        return ficha_openverse(m.group(1))
    lic = licencia_declarada(args.licencia or "")
    if not lic or not args.autor:
        raise Fallo("de una dirección suelta no puedo saber la licencia: pasa la página de Commons o de Openverse, "
                    "o declara tú --autor y --licencia (pd, cc0, \"cc by 4.0\", \"cc by-sa 4.0\" o propia) "
                    "después de comprobarla en la página de origen")
    return {"fuente": "url", "origen": args.origen or host.removeprefix("www."), "id": url,
            "titulo": args.titulo or Path(ruta).stem, "autor": args.autor, **lic, "pagina": args.pagina or url,
            "url": url, "ancho": 0, "alto": 0, "mime": "", "fecha_obra": "", "descripcion": "",
            "miniatura": "", "clase": "foto", "declarada": True}


def cmd_bajar(args) -> dict:
    proy = Path(args.proyecto)
    if args.url:
        c = _de_url(args.url, args)
    else:
        if not args.de or not args.n:
            raise Fallo("pasa --de <slug> --n <número de la hoja>, o --url")
        ruta = proy / "archivo" / "candidatas" / f"candidatas-{slug(args.de)}.json"
        lista = (leer_json(ruta, {}) or {}).get("candidatas") or []
        c = next((x for x in lista if x.get("n") == args.n), None)
        if not c:
            raise Fallo(f"no hay candidata {args.n} en {ruta.name}" if lista else f"no existe {ruta}: busca antes")
    c["fecha_obra"] = fecha_limpia(c.get("fecha_obra") or "")
    nombre = slug(args.nombre or c["titulo"])
    carpeta = proy / "archivo"
    carpeta.mkdir(parents=True, exist_ok=True)
    tmp = carpeta / f".{nombre}.descarga"
    original = True
    try:
        if c["fuente"] == "commons":
            url, original = url_commons(c, args.ancho)
            cab = bajar_archivo(url, tmp) if url else None
            if cab is None:                       # la miniatura deducida no existe: se le pregunta a Commons
                paso = next((p for p in PASOS_COMMONS if p >= args.ancho), PASOS_COMMONS[-1])
                info = ficha_commons(c["id"], paso)["imageinfo"][0]
                url = _sin_utm(info.get("thumburl") or info.get("url"))
                original = "/thumb/" not in url and "thumb.wikimedia.org" not in url
                cab = bajar_archivo(url, tmp)
        else:
            url = c["url"]
            cab = bajar_archivo(url, tmp)
        if cab is None or not tmp.exists():
            raise Fallo(f"no se pudo descargar {url}")
        ext = tipo_de(tmp)
        if ext == "tif":                          # un TIFF no lo lee el montaje: a JPG
            jpg = tmp.with_name(tmp.name + ".jpg")
            r = ff(["-i", str(tmp), "-frames:v", "1", "-q:v", "2", "-update", "1", str(jpg)])
            if r.returncode != 0:
                raise Fallo("no se pudo convertir el TIFF: " + (r.stderr or "")[-200:])
            tmp.unlink()
            tmp, ext = jpg, "jpg"
        if ext not in ("jpg", "png", "webp", "gif", "svg"):
            raise Fallo(f"lo que devolvió {urllib.parse.urlsplit(url).netloc} no es una imagen")
        tope = max(args.ancho, 3840)              # un original de museo de 12.000 px ahoga el montaje: se reduce
        if ext in ("jpg", "png", "webp") and medidas(tmp)[0] > tope:
            menor = tmp.with_name(tmp.name + "." + ext)
            r = ff(["-i", str(tmp), "-vf", f"scale={tope}:-2:flags=lanczos", "-frames:v", "1", "-q:v", "2",
                    "-update", "1", str(menor)])
            if r.returncode == 0 and menor.exists():
                tmp.unlink()
                tmp, original = menor, False
        destino = carpeta / f"{nombre}.{ext}"
        for viejo in carpeta.glob(f"{nombre}.*"):
            if viejo.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg") and viejo != destino:
                viejo.unlink()                    # el mismo nombre con otra extensión confundiría a @archivo/nombre
        tmp.replace(destino)
    finally:
        for resto in carpeta.glob(f".{nombre}.descarga*"):
            resto.unlink(missing_ok=True)
    ancho, alto = medidas(destino)
    credito = credito_en_pantalla(c, args.prefijo)
    entrada = {
        "tipo": "imagen", "archivo": relativa(destino, proy), "titulo": c["titulo"], "autor": c.get("autor") or "",
        "licencia": c["licencia"], "licencia_url": c.get("licencia_url") or "", "familia": c.get("familia"),
        "fuente": c.get("origen") or c["fuente"], "via": {"commons": "Wikimedia Commons", "openverse": "Openverse"}.get(c["fuente"], ""),
        "pagina": c.get("pagina") or "", "url": url, "id": c.get("id"), "ancho": ancho, "alto": alto,
        "fecha": hoy(), "fecha_obra": c.get("fecha_obra") or "", "descripcion": c.get("descripcion") or "",
        "credito": credito,
    }
    if c.get("declarada"):
        entrada["licencia_declarada_a_mano"] = True
    if c.get("avisos"):
        entrada["avisos"] = c["avisos"]
    apuntar(proy, entrada)
    ref = f"@{entrada['archivo']}"
    res = {"ok": True, "archivo": str(destino.resolve()), "ref": ref, "ancho": ancho, "alto": alto,
           "original": original, "titulo": c["titulo"], "autor": c.get("autor") or "autor desconocido",
           "licencia": c["licencia"], "licencia_url": c.get("licencia_url"), "obliga": OBLIGA.get(c.get("familia"), ""),
           "pagina": c.get("pagina"), "fecha_obra": c.get("fecha_obra"), "descripcion": c.get("descripcion"),
           # el crédito no va en pantalla: queda en creditos.json y sale en el bloque de la descripción (`creditos`)
           "credito_para_la_descripcion": credito, "linea": f"A {ref} | pie: <qué es lo que se ve>",
           "creditos_json": str(ruta_creditos(proy).resolve())}
    avisos = []
    if ancho and ancho < 1600:
        avisos.append(f"mide {ancho} px de ancho: vale enmarcada (la línea A la pone sobre su fondo desenfocado), "
                      "no a pantalla completa")
    if c.get("ancho") and ancho and ancho < min(c["ancho"], args.ancho) * 0.9:
        avisos.append(f"la fuente anunciaba {c['ancho']} px y el archivo que sirve mide {ancho}")
    if c.get("avisos"):
        avisos.append(f"Commons avisa de: {c['avisos']}")
    if avisos:
        res["avisos"] = avisos
    res["comprueba"] = ("ábrela con Read y confirma dos cosas antes de usarla: que es quien o lo que dice ser "
                        "(título, descripción y página de origen) y de cuándo es")
    return res


# ───────────────────────────────────── logos ─────────────────────────────────────

def _año(declaracion: dict, propiedad: str) -> int | None:
    for q in (declaracion.get("qualifiers") or {}).get(propiedad, []):
        m = re.match(r"[+-](\d{4})", str(((q.get("datavalue") or {}).get("value") or {}).get("time") or ""))
        if m:
            return int(m.group(1))
    return None


def _variantes_wikidata(marca: str, qid: str | None) -> tuple[list[dict], str]:
    """Los logos (P154) de las entidades de Wikidata que casan con la marca, y la web oficial de la primera."""
    encontradas: list[dict] = []
    if qid:
        encontradas = [{"id": qid.upper()}]
    else:
        for idioma in ("es", "en"):
            datos, _ = pedir_json(WIKIDATA_API, {"action": "wbsearchentities", "search": marca, "language": idioma,
                                                 "uselang": idioma, "type": "item", "limit": 7, "format": "json"}, "wikimedia")
            encontradas = datos.get("search") or []
            if encontradas:
                break
    if not encontradas:
        return [], ""
    datos, _ = pedir_json(WIKIDATA_API, {"action": "wbgetentities", "ids": "|".join(e["id"] for e in encontradas),
                                         "props": "claims|labels|descriptions", "languages": "es|en", "format": "json"},
                          "wikimedia")
    entidades = datos.get("entities") or {}
    marca_cf = marca.casefold().strip()

    def etiqueta(ent: dict, campo: str) -> str:
        return ((ent.get(campo) or {}).get("es") or (ent.get(campo) or {}).get("en") or {}).get("value") or ""

    orden = []
    for puesto, e in enumerate(encontradas):
        ent = entidades.get(e["id"]) or {}
        nombres = {v.get("value", "").casefold() for v in (ent.get("labels") or {}).values()}
        casa = (e.get("match") or {}).get("text", "").casefold() == marca_cf
        orden.append((0 if marca_cf in nombres else 1 if casa else 2, puesto, e["id"], ent))
    if any(o[0] < 2 and (o[3].get("claims") or {}).get("P154") for o in orden):
        orden = [o for o in orden if o[0] < 2]        # con el nombre exacto a mano, fuera los parecidos (Bitcoin Cash…)
    variantes, web, vistos = [], "", {}
    for _, _, ident, ent in sorted(orden, key=lambda x: x[:2]):
        claims = ent.get("claims") or {}
        if not web:                                   # la web oficial, por si hay que tirar del icono del sitio
            webs = [str(((d.get("mainsnak") or {}).get("datavalue") or {}).get("value") or "")
                    for d in sorted(claims.get("P856", []), key=lambda d: bool(_año(d, "P582")))
                    if d.get("rank") != "deprecated"]
            web = next((w for w in webs if w and ".onion" not in w), "")
        declaraciones = [d for d in claims.get("P154", []) if d.get("rank") != "deprecated"
                         and ((d.get("mainsnak") or {}).get("datavalue") or {}).get("value")]
        declaraciones.sort(key=lambda d: (d.get("rank") != "preferred", bool(_año(d, "P582")), -(_año(d, "P580") or 0)))
        for d in declaraciones:
            archivo = d["mainsnak"]["datavalue"]["value"]
            if archivo in vistos:                     # el mismo logo en otra entidad: solo se le suman las fechas
                for clave, propiedad in (("desde", "P580"), ("hasta", "P582")):
                    vistos[archivo][clave] = vistos[archivo][clave] or _año(d, propiedad)
                continue
            vistos[archivo] = {"n": len(variantes) + 1, "archivo": archivo, "entidad": ident,
                               "nombre": etiqueta(ent, "labels"), "descripcion": etiqueta(ent, "descriptions"),
                               "desde": _año(d, "P580"), "hasta": _año(d, "P582")}
            variantes.append(vistos[archivo])
    return variantes[:8], web


WEB_DE_WIKIDATA = {"web": ""}        # lo que Wikidata sabe de la web de la marca, para los servicios que van por dominio


def _dominio(direccion: str) -> str:
    return re.sub(r"^https?://", "", (direccion or "").strip().lower()).split("/")[0].removeprefix("www.")


def _logo_wikidata(args, carpeta: Path, nombre: str) -> dict:
    variantes, web = _variantes_wikidata(args.marca, args.qid)
    WEB_DE_WIKIDATA["web"] = web
    if not variantes:
        raise Fallo("Wikidata no tiene un logo (P154) para esa marca")
    if args.variante and not 1 <= args.variante <= len(variantes):
        raise Fallo(f"no hay variante {args.variante}: hay {len(variantes)}")
    v = variantes[(args.variante or 1) - 1]
    info = ficha_commons(v["archivo"], 960)["imageinfo"][0]
    ext_meta = info.get("extmetadata") or {}
    lic = licencia_commons(ext_meta) or {"licencia": limpio((ext_meta.get("LicenseShortName") or {}).get("value")) or "ver la página",
                                         "licencia_url": limpio((ext_meta.get("LicenseUrl") or {}).get("value")), "familia": "otra"}
    vectorial = info.get("mime") == "image/svg+xml"
    url = _sin_utm(info.get("url"))
    if not vectorial and int(info.get("width") or 0) > 1920:
        url = re.sub(r"/((?:lossy-)?(?:page\d+-)?)\d+px-", r"/\g<1>1920px-", _sin_utm(info.get("thumburl")))
    tmp = carpeta / f".{nombre}.descarga"
    if bajar_archivo(url, tmp) is None:
        raise Fallo(f"no se pudo descargar {url}")
    ext = tipo_de(tmp)
    if ext not in ("svg", "png", "jpg", "webp", "gif"):
        tmp.unlink(missing_ok=True)
        raise Fallo("Commons no devolvió una imagen")
    destino = carpeta / f"{nombre}.{ext}"
    tmp.replace(destino)
    vista = None
    if vectorial and info.get("thumburl"):            # un PNG de la misma imagen, para poder mirarla
        vista = carpeta / f"{nombre}.png"
        if bajar_archivo(_sin_utm(info["thumburl"]), vista) is None or tipo_de(vista) != "png":
            vista.unlink(missing_ok=True)
            vista = None
    return {"servicio": "wikidata", "archivo": destino, "vista": vista, "fuente": "Wikimedia Commons",
            "titulo": v["archivo"], "autor": limpio((ext_meta.get("Artist") or {}).get("value")),
            "licencia": lic["licencia"], "licencia_url": lic.get("licencia_url") or "",
            "pagina": info.get("descriptionurl") or "", "url": url, "variantes": variantes, "elegida": v["n"],
            "entidad": f"{v['nombre']} — {v['descripcion']} ({v['entidad']})", "web": web}


def _logo_iconify(args, carpeta: Path, nombre: str) -> dict:
    datos, _ = pedir_json("https://api.iconify.design/search", {"query": args.marca, "prefix": "logos", "limit": 32})
    iconos = [i.split(":", 1)[1] for i in datos.get("icons") or [] if i.startswith("logos:")]
    marca = slug(args.marca)
    compacto = marca.replace("-", "")
    elegido = next((i for i in iconos if i in (marca, compacto)), None) \
        or next((i for i in iconos if i in (f"{marca}-icon", f"{compacto}-icon")), None)
    if not elegido:
        raise Fallo("Iconify (colección «logos») no tiene esa marca con ese nombre exacto"
                    + (f"; parecidos: {', '.join(iconos[:5])}" if iconos else ""))
    destino = carpeta / f"{nombre}.svg"
    url = f"https://api.iconify.design/logos/{elegido}.svg?height=512"
    if bajar_archivo(url, destino) is None or tipo_de(destino) != "svg":
        destino.unlink(missing_ok=True)
        raise Fallo("Iconify no devolvió el SVG")
    return {"servicio": "iconify", "archivo": destino, "vista": None, "fuente": "Iconify · SVG Logos (Gil Barbara)",
            "titulo": elegido, "autor": "", "licencia": "CC0 (la colección); el logo es marca de su titular",
            "licencia_url": "https://github.com/gilbarbara/logos/blob/main/LICENSE.txt",
            "pagina": f"https://icon-sets.iconify.design/logos/{elegido}/", "url": url}


def _logo_simpleicons(args, carpeta: Path, nombre: str) -> dict:
    compacto = slug(args.marca).replace("-", "")
    destino = carpeta / f"{nombre}.svg"
    url = f"https://cdn.simpleicons.org/{compacto}"
    if bajar_archivo(url, destino) is None or tipo_de(destino) != "svg":
        destino.unlink(missing_ok=True)
        raise Fallo(f"Simple Icons no tiene «{compacto}»")
    return {"servicio": "simpleicons", "archivo": destino, "vista": None, "fuente": "Simple Icons",
            "titulo": compacto, "autor": "", "licencia": "CC0 (la colección); el logo es marca de su titular",
            "licencia_url": "https://github.com/simple-icons/simple-icons/blob/develop/LICENSE.md",
            "pagina": "https://simpleicons.org/?q=" + compacto, "url": url,
            "nota": "monocromo (un solo color, el de la marca)"}


def _logo_favicon(servicio: str, args, carpeta: Path, nombre: str, dominio: str) -> dict:
    if not dominio:
        raise Fallo("hace falta --dominio (o que Wikidata sepa la web de la marca)")
    url = (f"https://icon.horse/icon/{dominio}" if servicio == "iconhorse"
           else f"https://www.google.com/s2/favicons?domain={dominio}&sz=256")
    tmp = carpeta / f".{nombre}.descarga"
    cab = bajar_archivo(url, tmp)
    try:
        if cab is None or tipo_de(tmp) not in ("png", "jpg", "webp", "svg"):
            raise Fallo(f"no devolvió una imagen para {dominio}")
        if str(cab.get("x-icon-fallback", "")).lower() == "true":
            raise Fallo(f"no tiene icono de {dominio} (devuelve uno de relleno)")
        ext = tipo_de(tmp)
        ancho, _ = medidas(tmp)
        if ext != "svg" and ancho < 128:
            raise Fallo(f"solo tiene el icono a {ancho} px: no vale para un vídeo")
        destino = carpeta / f"{nombre}.{ext}"
        tmp.replace(destino)
    finally:
        tmp.unlink(missing_ok=True)
    return {"servicio": servicio, "archivo": destino, "vista": None,
            "fuente": "icon.horse" if servicio == "iconhorse" else "Google (favicon del sitio)",
            "titulo": dominio, "autor": "", "licencia": "icono del sitio web; el logo es marca de su titular",
            "licencia_url": "", "pagina": f"https://{dominio}", "url": url,
            "nota": f"es el icono del sitio a {ancho} px, no el logo completo: último recurso"}


SERVICIOS_LOGO = ("wikidata", "iconify", "simpleicons", "iconhorse", "google")


def cmd_logo(args) -> dict:
    proy = Path(args.proyecto)
    nombre = slug(args.nombre or args.marca)
    carpeta = proy / "archivo" / "logos"
    carpeta.mkdir(parents=True, exist_ok=True)
    probados, logo = [], None
    for servicio in ([args.servicio] if args.servicio else SERVICIOS_LOGO):
        try:
            if servicio == "wikidata":
                logo = _logo_wikidata(args, carpeta, nombre)
            elif servicio == "iconify":
                logo = _logo_iconify(args, carpeta, nombre)
            elif servicio == "simpleicons":
                logo = _logo_simpleicons(args, carpeta, nombre)
            else:
                logo = _logo_favicon(servicio, args, carpeta, nombre,
                                     _dominio(args.dominio) or _dominio(WEB_DE_WIKIDATA["web"]))
            probados.append({"servicio": servicio, "ok": True})
            break
        except Fallo as e:
            probados.append({"servicio": servicio, "ok": False, "motivo": str(e)})
            for resto in carpeta.glob(f".{nombre}.descarga*"):
                resto.unlink(missing_ok=True)
    if not logo:
        return {"ok": False, "error": f"ningún servicio dio el logo de «{args.marca}»", "probados": probados}
    destino: Path = logo["archivo"]
    for viejo in carpeta.glob(f"{nombre}.*"):       # restos de una descarga anterior con otra extensión
        if viejo not in (destino, logo.get("vista")):
            viejo.unlink()
    ancho, alto = medidas(destino)
    entrada = {
        "tipo": "logo", "archivo": relativa(destino, proy), "titulo": f"Logo de {args.marca}", "marca": args.marca,
        "autor": corto(logo.get("autor") or "", 160), "licencia": logo["licencia"], "licencia_url": logo.get("licencia_url") or "",
        "fuente": logo["fuente"], "servicio": logo["servicio"], "pagina": logo.get("pagina") or "", "url": logo.get("url") or "",
        "ancho": ancho, "alto": alto, "fecha": hoy(),
        "nota": "Marca registrada de su titular: uso informativo (identificar a la marca de la que se habla).",
    }
    if logo.get("vista"):
        entrada["vista"] = relativa(logo["vista"], proy)
    apuntar(proy, entrada)
    res = {"ok": True, "marca": args.marca, "servicio": logo["servicio"], "archivo": str(destino.resolve()),
           "ref": f"@{entrada['archivo']}", "vista": str(logo["vista"].resolve()) if logo.get("vista") else None,
           "ancho": ancho, "alto": alto, "licencia": logo["licencia"], "pagina": logo.get("pagina"),
           "uso": "marca registrada: solo para identificar a la marca de la que se habla, sin deformarla ni recolorearla",
           "probados": probados, "creditos_json": str(ruta_creditos(proy).resolve())}
    for clave in ("entidad", "variantes", "elegida", "nota"):
        if logo.get(clave):
            res[clave] = logo[clave]
    if not logo.get("vista") and destino.suffix == ".svg":
        res["aviso"] = "es un SVG sin vista en PNG: no se puede mirar con Read; se ve al montarlo"
    if logo.get("variantes") and len(logo["variantes"]) > 1:
        res["pista"] = "hay más de un logo (épocas o versiones): mira «variantes» y repite con --variante N si toca otro"
    return res


# ───────────────────────────────── efectos de sonido ─────────────────────────────────

SINONIMOS = {
    "barrido": "whoosh swoosh swish sweep", "whoosh": "whoosh woosh swoosh", "golpe": "impact hit thud boom",
    "impacto": "impact hit", "grave": "bass deep boom", "clic": "click", "papel": "paper page", "pagina": "page paper",
    "tecleo": "keyboard typing type typewriter", "teclado": "keyboard typing", "maquina": "typewriter machine",
    "tic": "tick clock ticking", "reloj": "clock tick ticking", "subida": "riser rise swell", "tension": "suspense riser",
    "obturador": "shutter camera", "camara": "camera shutter", "caja": "cash coin money", "registradora": "cash coin money",
    "moneda": "coin", "dinero": "money cash coin", "multitud": "crowd", "gente": "crowd people",
    "aplausos": "applause clapping", "notificacion": "notification alert", "aviso": "notification alert",
    "campana": "bell", "puerta": "door", "lluvia": "rain", "trueno": "thunder", "viento": "wind", "fuego": "fire",
    "explosion": "explosion", "latido": "heartbeat", "pasos": "footsteps", "cristal": "glass", "espada": "sword",
    "caballo": "horse", "disparo": "gun shot", "sirena": "siren", "telefono": "phone", "estatica": "static",
    "interferencia": "static glitch", "transicion": "transition", "trazo": "pencil write marker", "escribir": "write writing",
    "rotulador": "marker", "lapiz": "pencil", "ruedas": "ticking counter spin", "error": "error wrong", "exito": "win success",
    "alarma": "alarm", "tren": "train", "barco": "ship boat", "mar": "sea waves ocean", "ciudad": "city traffic",
    "oficina": "office", "radio": "radio", "cinta": "tape", "rebobinar": "rewind", "proyector": "projector",
}


def catalogo_sfx() -> dict:
    cat = leer_json(SKILL_DIR / "assets" / "mixkit-sfx-catalogo.json", {}) or {}
    if not cat.get("efectos"):
        raise Fallo("falta assets/mixkit-sfx-catalogo.json en la skill")
    return cat


def efectos_de_serie() -> dict[str, float]:
    """Los nombres de los efectos que usa el montaje (motor/sfx/*.wav) con su duración."""
    salida = {}
    for ruta in sorted((SKILL_DIR / "motor" / "sfx").glob("*.wav")):
        try:
            with wave.open(str(ruta), "rb") as w:
                salida[ruta.stem] = round(w.getnframes() / w.getframerate(), 2)
        except (wave.Error, OSError):
            salida[ruta.stem] = 0.0
    return salida


def _palabras(texto: str) -> list[str]:
    """Las palabras de un texto, sin acentos y sin la «s» del plural (coins = coin)."""
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii").lower()
    return [p[:-1] if len(p) > 3 and p.endswith("s") else p for p in re.findall(r"[a-z0-9]+", t)]


def buscar_sfx(consulta: str, n: int, max_dura: float | None) -> list[dict]:
    """Los efectos del catálogo que casan con todas las palabras (o con las más posibles). Puntúa más la
    palabra tal cual en el título que un sinónimo, y suma si además es una de sus categorías."""
    cat = catalogo_sfx()
    grupos = [(p, set(_palabras(SINONIMOS.get(p, p))) | {p}) for p in _palabras(consulta)]
    if not grupos:
        return []
    puntuados = []
    for e in cat["efectos"]:
        if max_dura and (e.get("duracion") or 0) > max_dura:
            continue
        titulo = set(_palabras(e["titulo"]))
        cats = set(_palabras(" ".join(e.get("categorias") or [])))
        puntos, casan = 0, 0
        for palabra, g in grupos:
            p = (4 if palabra in titulo else 3 if g & titulo else 0) + (2 if palabra in cats else 1 if g & cats else 0)
            if not p and any(len(x) > 3 and x in e["titulo"].lower() for x in g):
                p = 1
            puntos += p
            casan += bool(p)
        if casan:
            puntuados.append((casan, puntos, -(e.get("puesto") or 999), e))
    puntuados.sort(key=lambda x: x[:3], reverse=True)
    previa = cat.get("previa") or ""
    return [{"id": e["id"], "titulo": e["titulo"], "categorias": e.get("categorias") or [], "duracion": e.get("duracion"),
             "previa": previa.format(id=e["id"]) if previa else None, "audio": e["audio"]}
            for _, _, _, e in puntuados[:n]]


def analizar_wav(ruta: Path) -> dict:
    """Duración, pico (dBFS) y en qué segundo cae, leyendo las muestras (PCM de 16 bits)."""
    with wave.open(str(ruta), "rb") as w:
        canales, sr, n = w.getnchannels(), w.getframerate(), w.getnframes()
        datos = array("h")
        datos.frombytes(w.readframes(min(n, sr * 120)))
    if sys.byteorder == "big":
        datos.byteswap()
    pico, donde = 0, 0
    if datos:
        alto, bajo = max(datos), min(datos)
        pico = max(alto, -bajo)
        donde = datos.index(alto if alto >= -bajo else bajo)
    return {"duracion": round(n / sr, 3), "frecuencia": sr, "canales": canales,
            "pico_dbfs": round(20 * math.log10(pico / 32768), 2) if pico else None,
            "pico_en": round(donde / canales / sr, 3)}


def convertir_sfx(origen: Path, destino: Path, desde: float, dura: float | None, recortar: bool) -> None:
    """A WAV de 48 kHz, estéreo y 16 bits, sin el silencio del principio y con el pico a −3 dBFS."""
    cadena = []
    if recortar:
        cadena.append("silenceremove=start_periods=1:start_threshold=-50dB:detection=peak")
    if desde > 0:
        cadena.append(f"atrim=start={desde:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.02")
    if dura:
        cadena.append(f"atrim=duration={dura:.3f},afade=t=out:st={max(0.0, dura - 0.08):.3f}:d=0.08")
    cadena.append("aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo")
    base = ",".join(cadena)
    r = correr([ejecutable("ffmpeg") or "ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-i", str(origen),
                "-af", base + ",volumedetect", "-f", "null", "-"], timeout=300)
    m = re.search(r"max_volume:\s*(-?[\d.]+)\s*dB", r.stderr or "")
    if r.returncode != 0 or not m:
        raise Fallo("ffmpeg no pudo medir el efecto: " + (r.stderr or "")[-300:])
    pico = float(m.group(1))
    if pico < -80:
        raise Fallo("el efecto está en silencio (¿--desde más allá del final?)")
    destino.parent.mkdir(parents=True, exist_ok=True)
    r = ff(["-i", str(origen), "-af", f"{base},volume={-3.0 - pico:.2f}dB", "-ar", "48000", "-ac", "2",
            "-c:a", "pcm_s16le", str(destino)])
    if r.returncode != 0 or not destino.exists():
        raise Fallo("ffmpeg no pudo convertir el efecto: " + (r.stderr or "")[-300:])


def cmd_sfx(args) -> dict:
    proy = Path(args.proyecto)
    serie = efectos_de_serie()
    if args.buscar:
        lista = buscar_sfx(args.buscar, args.n, args.max_dura)
        return {"ok": bool(lista), "buscado": args.buscar, "total": len(lista), "efectos": lista,
                "licencia": SFX_LICENCIA, "licencia_url": SFX_LICENCIA_URL,
                "de_serie": serie,
                "siguiente": "recursos.py sfx --proyecto … --elegir <id> --como <nombre de serie>: "
                             "con ese nombre, el montaje usa el del proyecto en lugar del suyo",
                **({} if lista else {"error": "nada en el catálogo con esas palabras (búscalo en inglés: whoosh, impact, "
                                              "click, paper, typewriter, clock, riser, glitch, camera, coin, crowd…)"})}
    if not args.elegir or not args.como:
        raise Fallo("pasa --buscar \"…\", o --elegir <id> --como <nombre>")
    cat = catalogo_sfx()
    e = next((x for x in cat["efectos"] if x["id"] == args.elegir), None)
    if not e:
        raise Fallo(f"el efecto {args.elegir} no está en el catálogo")
    como = slug(args.como)
    destino = proy / "sfx" / f"{como}.wav"
    # El de serie al que sustituye: el montaje lo dispara pensando en dónde cae SU golpe.
    patron = analizar_wav(SKILL_DIR / "motor" / "sfx" / f"{como}.wav") if como in serie else None
    desde, alineado = args.desde, None
    tmp = Path(tempfile.mkdtemp(prefix="sfx-"))
    try:
        crudo = tmp / "original"
        # El WAV; la previa en MP3 si no lo hay o si es un ambiente largo (un WAV de tres minutos pesa 50 MB).
        urls = [e["audio"], (cat.get("previa") or "").format(id=e["id"])]
        if (e.get("duracion") or 0) > 60:
            urls.reverse()
        url = next((u for u in urls if u and descargar(u, crudo) and tipo_de(crudo) in ("wav", "mp3")), None)
        if not url:
            raise Fallo(f"no se pudo descargar el efecto {e['id']} de Mixkit")
        convertir_sfx(crudo, destino, desde, args.dura, not args.sin_recortar)
        medida = analizar_wav(destino)
        if args.alinear and patron and medida["pico_en"] - patron["pico_en"] > 0.02:
            alineado = round(medida["pico_en"] - patron["pico_en"], 3)       # se le quita por delante lo que sobra
            desde += alineado
            convertir_sfx(crudo, destino, desde, args.dura, not args.sin_recortar)
            medida = analizar_wav(destino)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    categoria = (e.get("categorias") or ["transition"])[0]
    apuntar(proy, {
        "tipo": "sfx", "archivo": relativa(destino, proy), "titulo": e["titulo"], "autor": "Mixkit",
        "licencia": SFX_LICENCIA, "licencia_url": SFX_LICENCIA_URL, "fuente": "Mixkit",
        "pagina": f"https://mixkit.co/free-sound-effects/{categoria}/", "url": url, "id": e["id"],
        "duracion": medida["duracion"], "fecha": hoy(),
    })
    res = {"ok": True, "archivo": str(destino.resolve()), "como": como, "id": e["id"], "titulo": e["titulo"], **medida,
           "licencia": SFX_LICENCIA, "licencia_url": SFX_LICENCIA_URL, "sustituye_al_de_serie": como in serie,
           "creditos_json": str(ruta_creditos(proy).resolve())}
    avisos = []
    if patron:
        res["de_serie"] = {"duracion": patron["duracion"], "pico_en": patron["pico_en"]}
        if alineado:
            res["alineado"] = f"se le han quitado {alineado} s por delante para que su golpe caiga donde el del de serie"
        tarde = round(medida["pico_en"] - patron["pico_en"], 2)
        if tarde > 0.12:
            avisos.append(f"su golpe llega a los {medida['pico_en']} s y el del de serie a los {patron['pico_en']} s: el montaje "
                          f"lo dispara en el mismo instante, así que sonará {tarde} s tarde; repite con --alinear")
        elif tarde < -0.12:
            avisos.append(f"su golpe llega {-tarde} s antes que el del de serie: sonará adelantado")
        if medida["duracion"] > patron["duracion"] * 2.5 and medida["duracion"] - patron["duracion"] > 0.6:
            avisos.append(f"dura {medida['duracion']} s y el de serie {patron['duracion']} s: se pisará con lo siguiente; "
                          f"acórtalo con --dura {round(patron['duracion'] * 1.5, 2)}")
    else:
        avisos.append("el montaje no usa ningún efecto con ese nombre; solo cambia el de serie si se llama igual: "
                      + ", ".join(serie))
    if avisos:
        res["avisos"] = avisos
    return res


# ─────────────────────────────── bloque de créditos ───────────────────────────────

def _usado(entrada: dict, textos: str) -> bool:
    nombre = Path(entrada["archivo"]).stem
    return bool(re.search(rf"(?<![\w-]){re.escape(nombre)}(?![\w-])", textos))


def cmd_creditos(args) -> dict:
    proy = Path(args.proyecto)
    lista = leer_creditos(proy)
    lista = [e for e in lista if (proy / e["archivo"]).exists()]
    textos = ""
    for ruta in [proy / "plan.txt", proy / "estilo.css", *sorted((proy / "piezas").glob("*.html"))]:
        if ruta.is_file():
            textos += ruta.read_text(encoding="utf-8", errors="replace") + "\n"
    sin_usar = []
    if textos and not args.todas:               # con plan, solo lo que el plan nombra (los efectos van siempre)
        sin_usar = [e["archivo"] for e in lista if e.get("tipo") != "sfx" and not _usado(e, textos)]
        lista = [e for e in lista if e["archivo"] not in sin_usar]

    def quien(e: dict) -> str:
        return e.get("autor") or "autor desconocido"

    def origen(e: dict) -> str:
        return f"{e.get('fuente') or 'origen'}: {e.get('pagina') or e.get('url') or ''}".rstrip(": ")

    imagenes = [e for e in lista if e.get("tipo") == "imagen"]
    obligadas = [e for e in imagenes if e.get("familia") in ("by", "by-sa")]
    cortesia = [e for e in imagenes if e.get("familia") not in ("by", "by-sa")]
    logos = [e for e in lista if e.get("tipo") == "logo"]
    sonidos = [e for e in lista if e.get("tipo") == "sfx"]
    musica = leer_json(proy / "musica" / "musica.json", None)

    lineas = ["CRÉDITOS"]
    if obligadas:
        lineas += ["", "Imágenes (licencias Creative Commons; se han recortado y reencuadrado):"]
        for e in obligadas:
            lineas.append(f"· «{e['titulo']}», de {quien(e)}. {e['licencia']} ({e.get('licencia_url')}). {origen(e)}")
    if cortesia:
        lineas += ["", "Imágenes de dominio público o cedidas:"]
        for e in cortesia:
            cuando = f" ({e['fecha_obra']})" if e.get("fecha_obra") else ""
            lineas.append(f"· «{e['titulo']}»{cuando}, de {quien(e)}. {e['licencia']}. {origen(e)}")
    if logos:
        lineas += ["", "Logotipos: son marcas registradas de sus titulares y aparecen solo para identificarlas.",
                   "· " + ", ".join(sorted({e.get("marca") or e["titulo"] for e in logos}))
                   + ". Fuentes: " + ", ".join(sorted({e.get("fuente") or "" for e in logos})) + "."]
    if sonidos or (isinstance(musica, dict) and musica.get("titulo")):
        lineas += ["", "Sonido:"]
        if isinstance(musica, dict) and musica.get("titulo"):
            de = f", de {musica['artista']}" if musica.get("artista") else ""
            lineas.append(f"· Música: «{musica['titulo']}»{de}. {musica.get('licencia') or ''} {musica.get('licencia_url') or ''}".rstrip())
        if sonidos:
            lineas.append(f"· Efectos de sonido: Mixkit ({SFX_LICENCIA}, {SFX_LICENCIA_URL})")
    bloque = "\n".join(lineas).replace("<", "(").replace(">", ")")       # YouTube no admite < ni > en la descripción
    if len(lineas) == 1:
        bloque = ""
    destino = proy / "archivo" / "creditos.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    cuerpo = ["# Créditos para la descripción de YouTube", "",
              f"Hecho el {hoy()} con `recursos.py creditos` a partir de `archivo/creditos.json`. Copia el bloque tal cual "
              "(es texto llano: YouTube no entiende Markdown).", "",
              "- CC BY y CC BY-SA **obligan** a atribuir: título, autor, licencia con su enlace, origen y decir que se ha modificado.",
              "- Dominio público y CC0 no obligan; se citan por cortesía y porque dan crédito al vídeo.",
              "- Los logos son marcas registradas: se usan solo para identificar a la marca de la que se habla.",
              "- Mixkit no pide atribución ni para la música ni para los efectos.", "",
              "```text", bloque or "(no hay recursos apuntados)", "```", ""]
    if sin_usar:
        cuerpo += ["Bajados pero sin usar en `plan.txt` (no salen en el bloque; con `--todas`, sí):", ""]
        cuerpo += [f"- `{a}`" for a in sin_usar] + [""]
    destino.write_text("\n".join(cuerpo), encoding="utf-8")
    res = {"ok": True, "archivo": str(destino.resolve()), "caracteres": len(bloque),
           "con_atribucion_obligatoria": len(obligadas), "por_cortesia": len(cortesia), "logos": len(logos),
           "efectos": len(sonidos), "sin_usar": sin_usar, "bloque": bloque}
    if len(bloque) > 4500:
        res["aviso"] = "el bloque pasa de 4.500 caracteres y la descripción de YouTube admite 5.000: recórtalo"
    return res


# ────────────────────────────────────── entrada ──────────────────────────────────────

def main() -> int:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)

    p = sub.add_parser("buscar", help="candidatas de Commons y Openverse, con hoja de contactos")
    p.add_argument("--proyecto", required=True)
    p.add_argument("--consulta", action="append", default=[], required=True,
                   help="se puede repetir: en inglés primero; la siguiente solo se pide si la anterior no llena")
    p.add_argument("--fuente", choices=("commons", "openverse", "todas"), default="todas")
    p.add_argument("--tipo", choices=("foto", "ilustracion", "cualquiera"), default="cualquiera")
    p.add_argument("--min-ancho", type=int, default=1200)
    p.add_argument("--n", type=int, default=12, help="cuántas candidatas")
    p.add_argument("--slug", help="nombre de la hoja (por defecto, el de la primera consulta)")
    p.set_defaults(func=cmd_buscar)

    p = sub.add_parser("bajar", help="baja una candidata y la apunta en creditos.json")
    p.add_argument("--proyecto", required=True)
    p.add_argument("--de", help="el slug de la búsqueda")
    p.add_argument("--n", type=int, help="el número de la candidata en la hoja")
    p.add_argument("--url", help="en vez de --de/--n: la página de Commons o de Openverse, o una dirección suelta")
    p.add_argument("--nombre", help="nombre corto del archivo (sin extensión)")
    p.add_argument("--ancho", type=int, default=1920, help="ancho que se pide (1280, 1920 o 3840)")
    p.add_argument("--prefijo", help="la primera palabra del crédito (por defecto, Foto o Imagen)")
    p.add_argument("--autor", help="con una --url suelta: el autor")
    p.add_argument("--licencia", help="con una --url suelta: pd, cc0, \"cc by 4.0\", \"cc by-sa 4.0\" o propia")
    p.add_argument("--titulo", help="con una --url suelta: el título")
    p.add_argument("--pagina", help="con una --url suelta: la página donde está la imagen")
    p.add_argument("--origen", help="con una --url suelta: el nombre del sitio")
    p.set_defaults(func=cmd_bajar)

    p = sub.add_parser("logo", help="el logo de una marca")
    p.add_argument("--proyecto", required=True)
    p.add_argument("--marca", required=True)
    p.add_argument("--dominio", help="la web de la marca (para los dos últimos servicios)")
    p.add_argument("--variante", type=int, help="otro de los logos que da Wikidata (épocas, versiones)")
    p.add_argument("--qid", help="la entidad de Wikidata, si la búsqueda por nombre da con otra")
    p.add_argument("--servicio", choices=SERVICIOS_LOGO, help="solo este servicio")
    p.add_argument("--nombre", help="nombre del archivo (por defecto, el de la marca)")
    p.set_defaults(func=cmd_logo)

    p = sub.add_parser("sfx", help="efectos de sonido de Mixkit")
    p.add_argument("--proyecto", required=True)
    p.add_argument("--buscar")
    p.add_argument("--n", type=int, default=8)
    p.add_argument("--max-dura", type=float, help="al buscar: solo los que duren como mucho esto (s)")
    p.add_argument("--elegir", type=int, help="el id del efecto")
    p.add_argument("--como", help="nombre con el que queda (el de un efecto de serie para sustituirlo)")
    p.add_argument("--desde", type=float, default=0.0, help="empezar en este segundo (después de quitar el silencio)")
    p.add_argument("--dura", type=float, help="quedarse con estos segundos (con fundido al final)")
    p.add_argument("--sin-recortar", action="store_true", help="no quitar el silencio del principio")
    p.add_argument("--alinear", action="store_true",
                   help="recortarlo por delante para que su golpe caiga donde el del efecto de serie al que sustituye")
    p.set_defaults(func=cmd_sfx)

    p = sub.add_parser("creditos", help="el bloque de atribuciones para YouTube")
    p.add_argument("--proyecto", required=True)
    p.add_argument("--todas", action="store_true", help="también lo bajado que el plan no usa")
    p.set_defaults(func=cmd_creditos)

    args = ap.parse_args()
    try:
        res = args.func(args)
    except Fallo as e:
        res = {"ok": False, "error": str(e)}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
