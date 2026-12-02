"""Trae al proyecto las tipografías que pide el estilo de este vídeo (Google Fonts, licencia abierta).

  python fuentes.py --proyecto <carpeta> --familia "Cinzel:400,700" --familia "IM Fell English:400,400i"

Los pesos van separados por comas; una `i` detrás del peso pide la cursiva (`400i`, `700i`).

Deja en <carpeta>/fuentes/ los .ttf y un fuentes.css con sus @font-face. El montaje los incluye
solos: basta con usar la familia en estilo.css o en @estilo (f_titular="Cinzel, serif").
A Google solo se le manda el nombre de la familia.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import abrir_url, asegurar_utf8, descargar  # noqa: E402


def traer(familia: str, pesos: list[str], carpeta: Path) -> list[dict]:
    rectas = sorted({p for p in pesos if p.isdigit()}, key=int)
    cursivas = sorted({p[:-1] for p in pesos if p[-1:] in "iI" and p[:-1].isdigit()}, key=int)
    if cursivas:
        ejes = ":ital,wght@" + ";".join([f"0,{p}" for p in rectas] + [f"1,{p}" for p in cursivas])
    else:
        ejes = ":wght@" + ";".join(rectas) if rectas else ""
    consulta = urllib.parse.quote_plus(familia) + ejes
    url = f"https://fonts.googleapis.com/css2?family={consulta}&display=block"
    # a un cliente que no es un navegador, Google le sirve .ttf (que es lo que entiende el render);
    # a un Internet Explorer viejo le daría .eot, que el render no sabe leer
    with abrir_url(url, timeout=60, cabeceras={"User-Agent": "curl/8.4.0"}) as r:
        css = r.read().decode("utf-8", "replace")
    caras = []
    for bloque in re.findall(r"@font-face\s*{([^}]*)}", css):
        m_url = re.search(r"url\((https://[^)]+)\)", bloque)
        if not m_url:
            continue
        peso = (re.search(r"font-weight:\s*(\d+)", bloque) or [None, "400"])[1]
        estilo = (re.search(r"font-style:\s*(\w+)", bloque) or [None, "normal"])[1]
        ext = m_url.group(1).rsplit(".", 1)[-1].split("?")[0].lower()
        nombre = f"{re.sub(r'[^A-Za-z0-9]+', '', familia)}-{peso}{'-italic' if estilo == 'italic' else ''}.{ext if ext in ('ttf', 'otf', 'woff2', 'woff') else 'ttf'}"
        if not descargar(m_url.group(1), carpeta / nombre):
            continue
        firma = (carpeta / nombre).read_bytes()[:4]
        if firma not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"wOFF", b"wOF2"):   # no es una fuente que el render sepa leer
            (carpeta / nombre).unlink()
            continue
        caras.append({"familia": familia, "peso": peso, "estilo": estilo, "archivo": nombre})
    return caras


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Descarga tipografías abiertas para el estilo del vídeo.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--familia", action="append", required=True, help='"Nombre" o "Nombre:400,700"')
    a = ap.parse_args()
    carpeta = Path(a.proyecto).resolve() / "fuentes"
    carpeta.mkdir(parents=True, exist_ok=True)
    indice = carpeta / "fuentes.json"
    todas = json.loads(indice.read_text(encoding="utf-8")) if indice.exists() else []
    fallos = []
    for pedido in a.familia:
        nombre, _, pesos = pedido.partition(":")
        try:
            caras = traer(nombre.strip(), [x.strip() for x in pesos.split(",") if x.strip()], carpeta)
        except Exception as e:  # noqa: BLE001
            caras = []
            fallos.append(f"{nombre}: {e}")
        if not caras and not any(f.startswith(nombre) for f in fallos):
            fallos.append(f"{nombre}: no está en Google Fonts con ese nombre")
        todas = [c for c in todas if c["familia"] != nombre.strip()] + caras
    indice.write_text(json.dumps(todas, ensure_ascii=False, indent=1), encoding="utf-8")
    formato = {"ttf": "truetype", "otf": "opentype", "woff2": "woff2", "woff": "woff"}
    (carpeta / "fuentes.css").write_text("".join(
        f'@font-face {{ font-family: "{c["familia"]}"; src: url("assets/fuentes/{c["archivo"]}") format("{formato[c["archivo"].rsplit(".", 1)[-1]]}"); '
        f'font-weight: {c["peso"]}; font-style: {c["estilo"]}; }}\n' for c in todas), encoding="utf-8")
    print(json.dumps({"familias": sorted({c["familia"] for c in todas}), "archivos": len(todas), "fallos": fallos,
                      "uso": 'en plan.txt: @estilo f_titular="\'Nombre\', serif"   ·   o en estilo.css: font-family: "Nombre"'}, ensure_ascii=False))


if __name__ == "__main__":
    main()
