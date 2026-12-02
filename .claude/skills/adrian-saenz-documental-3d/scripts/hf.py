"""Puente con el catálogo de HyperFrames: efectos y bloques ya hechos, montados dentro de un capítulo.

Un elemento del catálogo (`registro.py traer`) es una composición con variables. Aquí se resuelve una línea del
guion técnico (`H nombre | text: … | cues: voz`, o la capa `hf: nombre ; name: … ; role: …` de un plano de metraje)
en lo que hace falta para montarlo, y se escribe el `<div>` anfitrión con una copia del elemento hecha para ese
hueco. Cómo se comporta cada cosa está medido en un render real (references/catalogo.md).
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

# los tokens que leen los elementos del catálogo, vestidos con la paleta y las tipografías del vídeo. Van en una regla
# de hoja de estilo con !important sobre la raíz que el compilador mete dentro del anfitrión: el runtime escribe ahí
# cada variable como propiedad CSS y, en el style del anfitrión, no bastan
TOKENS = {
    "--fg": "var(--tinta)", "--bg": "var(--fondo)", "--brand": "var(--acento)", "--accent": "var(--resalte)",
    "--accent-2": "var(--marca)", "--muted": "var(--tenue)", "--surface": "var(--tierra-2)", "--border": "var(--frontera)",
    "--font-display": "var(--f-titular)", "--font-body": "var(--f-cuerpo)", "--font-mono": "var(--f-etiqueta)",
    "--hw-ink": "var(--tinta)", "--hw-accent": "var(--acento)", "--hw-font-print": "var(--f-mano)",
}
CSS_PUENTE = """
/* puente con el catálogo de HyperFrames: el anfitrión y la raíz que el compilador mete dentro */
.hf { position: absolute; inset: 0; pointer-events: none; }
.hf, .hf > [data-hf-inner-root], .hf > #root { %s }
.hf.sobre, .hf.sobre > [data-hf-inner-root], .hf.sobre > [data-hf-inner-root] > .clip,
.hf.sobre > #root, .hf.sobre > #root > .clip { background: transparent !important; }
.grafico.hf-g { display: block; }
""" % " ".join(f"{k}: {v} !important;" for k, v in TOKENS.items())

# el acento de un elemento se pide con los nombres de la paleta del vídeo; el catálogo los llama green, blue y violet
ACENTOS = {"acento": "green", "resalte": "blue", "marca": "violet"}
CONTROL = {"en", "peso", "trans", "fondo", "texto_en", "id", "caja", "cambia", "dura", "velo", "tipo", "arg"}
TEXTOS = ("text", "title", "headline", "name", "role", "label", "subtitle", "quote", "caption", "kicker", "value")


# Arreglos de elementos concretos del catálogo, vistos en un render real. Se aplican a la copia de uso (si el archivo
# de fábrica ya no trae ese texto, no se toca: habrá cambiado y hay que volver a mirarlo).
AJUSTES = {
    # la nota se alineaba por su borde derecho: con más de una palabra corta, el conector acababa dentro del texto y
    # lo tachaba. Ahora empieza donde termina el conector (su trazo acaba en el 90,8 % del ancho y el 14 % del alto)
    "vox-annotate": [(r"(\.va-note\s*\{\s*position:\s*absolute;\s*)top:\s*-1\.2cqh;\s*right:\s*-2cqw;",
                      r"\g<1>top: calc(14% - 2.7cqh); left: calc(90.8% + 0.9cqw);"),
                     # el círculo sobresale un 13 % del ancho de la palabra por cada lado: más que el espacio entre dos
                     # palabras, así que mordía la letra de al lado. La palabra rodeada lleva ahora aire a los lados
                     (r"(\n\s*)(\.va-em-text\s*\{)",
                      r'\g<1>.va-em[data-marker-style="circle"] { margin: 0 0.15em; }\g<1>\g<2>')],
}


class ErrorHf(Exception):
    pass


def n3(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") if "." in f"{x:.3f}" else f"{x:.3f}"


def archivo_de(proy: Path, nombre: str) -> Path | None:
    for p in (proy / "hf" / "compositions" / "components" / f"{nombre}.html", proy / "hf" / "compositions" / f"{nombre}.html"):
        if p.is_file():
            return p
    return None


def variables_de(texto: str) -> list[dict]:
    """Las variables que declara un elemento en su <html data-composition-variables='[…]'>."""
    m = re.search(r"data-composition-variables='(\[.*?\])'", texto, flags=re.S)
    if not m:
        return []
    try:
        return [v for v in json.loads(html.unescape(m.group(1))) if isinstance(v, dict) and v.get("id")]
    except (ValueError, TypeError):
        return []


def campos(trozos: list[str]) -> dict:
    """`clave: valor` de una lista de campos sueltos (admite ids con mayúsculas y cifras, como flashColor o image1)."""
    datos: dict = {}
    for t in trozos:
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", t.strip())
        if m and m.group(1) == "cambia":                    # se puede repetir: cada uno, un cambio
            datos.setdefault("cambia", []).append(m.group(2).strip())
        elif m:
            datos[m.group(1)] = m.group(2).strip().strip('"')
        elif t.strip().lower() == "velo":
            datos["velo"] = True
    return datos


def de_capa(txt: str) -> tuple[str, dict]:
    """`hf: lt-neon-border ; name: Semper Augustus ; role: El más caro` → (nombre, sus campos)."""
    trozos = [x.strip() for x in txt.split(" ; ")]
    return trozos[0].strip(), campos(trozos[1:])


def resolver(nombre: str, datos: dict, proy: Path, avisos: list[str], ln: int) -> dict:
    """De una línea del plan a lo que hace falta para montar el elemento (sin tiempos)."""
    origen = archivo_de(proy, nombre)
    if origen is None:
        raise ErrorHf(f"el efecto «{nombre}» del catálogo no está en el proyecto: tráelo con "
                      f"`registro.py traer {nombre} --proyecto <PROYECTO>`")
    texto = origen.read_text(encoding="utf-8")
    declaradas = {v["id"]: v for v in variables_de(texto)}
    valores: dict = {}
    for k, v in datos.items():
        if k in CONTROL or k.startswith("_"):
            continue
        if k not in declaradas:
            avisos.append(f"línea {ln}: «{nombre}» no tiene la variable «{k}» (tiene: {', '.join(declaradas) or 'ninguna'}); "
                          f"si es un bloque de texto fijo, cámbialo con `cambia: viejo => nuevo`")
            continue
        tipo = str(declaradas[k].get("type", "string"))
        if isinstance(v, str) and k == "accent" and v.lower() in ACENTOS:
            opciones = {str(o.get("value")) for o in declaradas[k].get("options") or [] if isinstance(o, dict)}
            v = ACENTOS[v.lower()] if not opciones or ACENTOS[v.lower()] in opciones else v
        if tipo == "number" and isinstance(v, str):
            try:
                v = float(v.replace(",", "."))
                v = int(v) if v == int(v) else v
            except ValueError:
                pass
        elif tipo == "boolean" and isinstance(v, str):
            v = v.lower() in ("si", "sí", "true", "1", "yes")
        valores[k] = v
    cambios = []
    for c in datos.get("cambia") or []:
        a, _, b = str(c).partition(" => ")
        if a.strip():
            cambios.append([a.strip(), b.strip()])
    caja = None
    if datos.get("caja"):
        try:
            x, y, w, h = [int(float(n)) for n in re.split(r"[,\s]+", str(datos["caja"]).strip())[:4]]
            caja = [x, y, w, h]
        except ValueError:
            avisos.append(f"línea {ln}: caja: se espera x, y, ancho, alto en píxeles («{datos['caja']}»)")
    fabrica = re.search(r'<html\b[^>]*data-composition-duration="([0-9.]+)"', texto, flags=re.S)
    principal = next((str(valores[k]) for k in TEXTOS if valores.get(k)), "")
    r = {"nombre": nombre, "archivo": str(origen.resolve()), "vars": valores, "cambia": cambios, "caja": caja,
         "texto": principal, "fabrica": float(fabrica.group(1)) if fabrica else None,
         "plantilla": "<template" in texto, "velo": bool(datos.get("velo"))}
    if str(valores.get("cues", "")).strip().lower() == "voz":
        r["cues_voz"] = True
        valores.pop("cues")
    return r


def textos_visibles(h: dict) -> list[str]:
    """Lo que el elemento enseña como texto (para colocarlo en su palabra y para el tope de lectura)."""
    salida = []
    for k, v in (h.get("vars") or {}).items():
        if k in TEXTOS and isinstance(v, str) and v.strip():
            salida.append(v)
        elif k in ("items", "nodes", "labels", "options", "chips", "titles") and isinstance(v, str):
            salida += [x.strip() for x in v.split(",") if x.strip()]
    return salida


def copia_de_uso(h: dict, d: float, capitulo: Path, proy: Path) -> tuple[str, str]:
    """Una copia del elemento hecha para un hueco de `d` segundos, dentro del capítulo. Devuelve (id, ruta relativa).

    Con el archivo de fábrica, el elemento desaparece a su duración de fábrica aunque el hueco sea más largo: a las
    plantillas se les escribe la duración del hueco en los sitios donde la llevan. Los bloques de texto fijo se
    visten cambiando sus textos y colores (`cambia:`). La copia va junto a donde iría el original, para que sus
    rutas relativas sigan valiendo, y lleva en el nombre la huella de su contenido.
    """
    origen = Path(h["archivo"])
    t = origen.read_text(encoding="utf-8")
    cid = re.search(r'data-composition-id="([^"]+)"', t)
    if not cid:
        raise ErrorHf(f"{origen.name} no es una composición de HyperFrames")
    propia = re.search(r'<html\b[^>]*data-composition-duration="([0-9.]+)"', t, flags=re.S)
    if propia and "<template" in t:
        vieja, nueva = propia.group(1), n3(d)
        t = t.replace(f'data-composition-duration="{vieja}"', f'data-composition-duration="{nueva}"')
        t = re.sub(r'data-duration="' + re.escape(vieja) + '"', f'data-duration="{nueva}"', t)
        t = re.sub(r'(dataset\.duration\s*\|\|\s*")' + re.escape(vieja) + '"', r"\g<1>" + nueva + '"', t)
    for patron, cambio in AJUSTES.get(h["nombre"], []):
        t = re.sub(patron, cambio, t, count=1)
    for a, b in h.get("cambia") or []:
        if a not in t:
            raise ErrorHf(f"{origen.name}: `cambia:` no encuentra «{a}» (mira el archivo en <PROYECTO>/hf/)")
        t = t.replace(a, b)
    base = proy / "hf"
    marca = hashlib.sha1(t.encode("utf-8")).hexdigest()[:8]
    destino = capitulo / origen.relative_to(base).with_name(f"{h['nombre']}--{marca}.html")
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not destino.exists():
        destino.write_text(t, encoding="utf-8")
    # lo que el elemento carga por ruta relativa (bibliotecas y recursos del catálogo)
    for carpeta in (base / "compositions" / "lib", base / "assets"):
        if carpeta.is_dir():
            for f in carpeta.rglob("*"):
                if f.is_file():
                    copia = capitulo / f.relative_to(base)
                    if not copia.exists():
                        copia.parent.mkdir(parents=True, exist_ok=True)
                        copia.write_bytes(f.read_bytes())
    return cid.group(1), destino.relative_to(capitulo).as_posix()


def anfitrion(h: dict, uid: str, ini: str, dur: str, d: float, pista: int, capitulo: Path, proy: Path, sobre: bool = True) -> str:
    """El <div> que monta el elemento: vacío, con su copia de uso, sus tiempos y sus variables."""
    cid, src = copia_de_uso(h, d, capitulo, proy)
    x, y, w, hh = h.get("caja") or (0, 0, 1920, 1080)
    sitio = f' style="left:{x}px;top:{y}px;width:{w}px;height:{hh}px"' if h.get("caja") else ""
    vv = ""
    if h.get("vars"):
        vv = " data-variable-values='" + html.escape(json.dumps(h["vars"], ensure_ascii=False), quote=False).replace("'", "&#39;") + "'"
    return (f'<div class="hf{" sobre" if sobre else ""}" id="{uid}" data-composition-id="{cid}" data-composition-src="{src}" '
            f'data-start="{ini}" data-duration="{dur}" data-track-index="{pista}" data-width="{w}" data-height="{hh}"{vv}{sitio}></div>')
