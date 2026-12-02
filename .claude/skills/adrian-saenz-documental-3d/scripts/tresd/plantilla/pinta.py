"""Pinta texturas 2D (papeles impresos, etiquetas, interfaces de pantalla, sellos) con Pillow, fuera de Blender.

Blender no trae Pillow, así que las texturas se piden desde una pieza con `comun.pinta("papel.cita", **datos)`, que
lanza este archivo con el Python de la skill y devuelve la ruta del PNG (se guarda en tresd/tex/ con la huella de los
datos: si ya existe, no se repinta).

    "$PY" <PROYECTO>/tresd/pinta.py papel.cita '{"texto": "…", "ancho": 1600}'   →  imprime la ruta del PNG

"modulo.funcion" busca `tresd/pinta_<modulo>.py` y llama a `funcion(**datos)`, que devuelve una imagen PIL (RGB o RGBA)
o (imagen, datos): los datos (dónde ha caído cada renglón, medidas…) van a un .json al lado y la pieza los lee con
`comun.pinta_datos(ruta)` para colocar encima lo que entra con la voz. Cada familia escribe su `pinta_<modulo>.py`;
aquí solo están las utilidades comunes. Ejemplo mínimo: `pinta_demo.py`.

La paleta y las tipografías son las del vídeo (tresd/mundo.json), las mismas que usa la caja 3D: así lo pintado y lo
modelado son del mismo mundo.

TODO LO QUE SE LEA EN UNA TEXTURA ES VERDAD O NO ESTÁ: el texto del encargo, tal cual; rótulos genéricos y ciertos; y,
donde iría texto que no se conoce, barras o renglones ilegibles. Nunca nombres, cifras ni frases inventadas.
"""
import hashlib
import importlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

TRESD = Path(__file__).resolve().parent
PROY = TRESD.parent
FUENTES = PROY / "fuentes"
TEX = TRESD / "tex"

try:
    MUNDO = json.loads((TRESD / "mundo.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    MUNDO = {}

# la paleta del vídeo, en hexadecimal (los mismos papeles que comun.PAL: fondo, texto, acento, corte, calida, fria, papel)
PALETA = {"fondo": "#0b1016", "fondo2": "#141b24", "texto": "#e9edf1", "acento": "#ffd60a", "corte": "#ff5340",
          "calida": "#ff9a3c", "fria": "#9fc4ff", "papel": "#dfe5ea", "tinta": "#10161e"}
PALETA.update({k: v for k, v in (MUNDO.get("paleta") or {}).items() if isinstance(v, str) and v.startswith("#")})
FUENTES_DE = {n: {(int(k) if str(k).isdigit() else k): v for k, v in pesos.items() if isinstance(v, str)}
              for n, pesos in (MUNDO.get("fuentes") or {}).items() if isinstance(pesos, dict)}


def letra(familia: str = "titular", peso=700):
    """El archivo de la tipografía `familia` del vídeo más cercano a ese peso (o 'cursiva'); None si no la tiene."""
    d = FUENTES_DE.get(familia) or {}
    if peso in d:
        return d[peso]
    nums = [k for k in d if isinstance(k, int)]
    if nums and isinstance(peso, int):
        return d[min(nums, key=lambda k: abs(k - peso))]
    return next(iter(d.values()), None)


def fuente(archivo, tam: int):
    """Una tipografía de <PROYECTO>/fuentes/ a ese tamaño. `archivo` es un nombre de archivo o una familia del vídeo
    («titular», «mono», «texto»). Si no está, la de serie de Pillow (vale para probar, no para entregar)."""
    if archivo in FUENTES_DE:
        archivo = letra(archivo, 700 if archivo == "titular" else 400)
    ruta = FUENTES / str(archivo or "")
    if archivo and ruta.exists():
        return ImageFont.truetype(str(ruta), tam)
    print(f"[aviso] pinta: falta la tipografía {archivo} en fuentes/", file=sys.stderr)
    try:
        return ImageFont.load_default(size=tam)
    except TypeError:
        return ImageFont.load_default()


def parte_lineas(d: ImageDraw.ImageDraw, texto: str, f, ancho: int) -> list[str]:
    """Parte un texto en renglones que caben en `ancho` píxeles."""
    lineas, actual = [], ""
    for pal in texto.split():
        prueba = (actual + " " + pal).strip()
        if d.textlength(prueba, font=f) <= ancho or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = pal
    if actual:
        lineas.append(actual)
    return lineas


def lienzo(ancho: int, alto: int, color=None) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    im = Image.new("RGB", (ancho, alto), color or PALETA["papel"])
    return im, ImageDraw.Draw(im)


def barras(d: ImageDraw.ImageDraw, caja: tuple[int, int, int, int], alto: int = 14, hueco: int = 12, color=None, semilla: int = 1) -> None:
    """Renglones de «texto que no conocemos»: barras de largo desigual dentro de `caja` (x0, y0, x1, y1). Es lo que se
    pone donde iría texto de relleno: se entiende que hay letra y no se inventa ninguna."""
    import random
    rnd = random.Random(semilla)
    x0, y0, x1, y1 = caja
    y = y0
    while y + alto <= y1:
        x = x0
        fin = x0 + (x1 - x0) * rnd.uniform(0.55, 1.0)
        while x < fin - 20:
            w = min(fin - x, rnd.uniform(30, 150))
            d.rectangle((x, y, x + w, y + alto), fill=color or PALETA["tinta"])
            x += w + rnd.uniform(8, 16)
        y += alto + hueco


def pinta(nombre: str, datos: dict) -> Path:
    TEX.mkdir(exist_ok=True)
    huella = hashlib.sha1((nombre + json.dumps(datos, sort_keys=True, ensure_ascii=False)).encode("utf-8")).hexdigest()[:14]
    destino = TEX / f"{nombre.replace('.', '-')}-{huella}.png"
    lateral = destino.with_suffix(".json")
    if not destino.exists() or datos.get("_repinta"):
        modulo, _, funcion = nombre.partition(".")
        sys.path.insert(0, str(TRESD))
        mod = importlib.import_module("pinta_" + modulo)
        res = getattr(mod, funcion)(**{k: v for k, v in datos.items() if not k.startswith("_")})
        extra = None
        if isinstance(res, tuple):          # (imagen, datos) → los datos (cajas de texto, medidas…) van a un .json al lado
            res, extra = res
        res.save(destino)
        if extra is not None:
            lateral.write_text(json.dumps(extra, ensure_ascii=False), encoding="utf-8")
    return destino


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(2)
    arg = sys.argv[2]
    datos = json.loads(Path(arg[1:]).read_text(encoding="utf-8")) if arg.startswith("@") else json.loads(arg)
    print(str(pinta(sys.argv[1], datos)))
