"""Elige la música de fondo del documental en Mixkit (gratis, sin atribución obligatoria).

  python musica.py --proyecto <carpeta> --generos "film-score,cinematic" [--duracion 480] [--cuantas 8]
                   [--elegir N] [--archivo cancion.mp3] [--ids 543,597]

Para un vídeo largo no basta una pista: se bajan candidatas (--cuantas 8, o --ids con números del catálogo), se miden
con compas.py y se montan con banda.py (una pista propia para la intro y una por tramo; `@musica` en el plan).

Usa el catálogo que lleva la skill (assets/mixkit-catalogo.json) y baja los MP3 de su CDN,
sin claves ni cuentas. Busca pistas de los géneros pedidos, prefiere las más largas (si la
pista es más corta que el vídeo, el montaje la repite con un fundido) y descarga 4
candidatas. Se queda con la primera; --elegir N cambia a otra de las descargadas.

Géneros que suelen ir bien en un documental: film-score, cinematic, ambient, underscore,
atmospheres, classical, jazz (época de los años 20-50), new-age, downtempo, chillout.

Deja en <proyecto>/musica/:
  musica.mp3     la pista elegida
  musica.json    título, artista, licencia y duración
  opciones/      las candidatas descargadas

--archivo usa un MP3 propio (con derechos) en vez de Mixkit.

Licencia Mixkit (https://mixkit.co/license/#musicFree): uso comercial, también vídeos de
YouTube y redes, sin atribución obligatoria; no vale para revender la pista tal cual.
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import SKILL_DIR, asegurar_utf8, descargar, duracion, escribir_json, leer_json, log  # noqa: E402


def candidatas(generos: list[str], segundos: float, cuantas: int, semilla: int) -> list[dict]:
    catalogo = leer_json(SKILL_DIR / "assets" / "mixkit-catalogo.json", {}) or {}
    pistas = [p for p in catalogo.get("pistas", []) if set(p.get("generos") or []) & set(generos)]
    if not pistas:
        return []
    # Las que cubren el vídeo entero primero; dentro de cada grupo, al azar (con semilla fija).
    rnd = random.Random(semilla)
    largas = [p for p in pistas if p.get("duracion", 0) >= segundos]
    cortas = sorted([p for p in pistas if p.get("duracion", 0) < segundos], key=lambda p: -p.get("duracion", 0))
    rnd.shuffle(largas)
    return (largas + cortas)[:cuantas]


def main() -> int:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--generos", default="film-score,cinematic,ambient")
    ap.add_argument("--duracion", type=float, default=120, help="segundos del vídeo")
    ap.add_argument("--elegir", type=int, help="usar la candidata N (1, 2…) de opciones.json")
    ap.add_argument("--archivo", help="un MP3 propio en vez de Mixkit")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--cuantas", type=int, default=4, help="candidatas que bajar (para comparar con compas.py: 6-10)")
    ap.add_argument("--ids", default="", help="bajar estas pistas del catálogo por su número (543,597), sin elegir ninguna")
    args = ap.parse_args()

    carpeta = Path(args.proyecto) / "musica"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / "musica.mp3"

    if args.archivo:
        shutil.copy2(args.archivo, destino)
        info = {"titulo": Path(args.archivo).stem, "artista": None, "licencia": "propia del usuario",
                "duracion": round(duracion(destino), 1), "archivo": str(destino)}
        escribir_json(carpeta / "musica.json", info)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0

    opciones_json = carpeta / "opciones.json"
    if args.ids:                                         # bajar pistas concretas para la banda (banda.py), sin elegir
        catalogo = {str(p["id"]): p for p in (leer_json(SKILL_DIR / "assets" / "mixkit-catalogo.json", {}) or {}).get("pistas", [])}
        previas = {Path(o["archivo"]).name: o for o in leer_json(opciones_json, []) or []}
        bajadas, faltan = [], []
        for i in [x.strip() for x in args.ids.split(",") if x.strip()]:
            p = catalogo.get(i)
            archivo = carpeta / "opciones" / f"{i}.mp3"
            if p and (archivo.exists() or descargar(p["mp3"], archivo)):
                previas[archivo.name] = {**p, "archivo": str(archivo)}
                bajadas.append(f"{archivo} · {p['titulo']} ({p['artista']}, {p['duracion']} s)")
            else:
                faltan.append(i)
        escribir_json(opciones_json, list(previas.values()))
        print(json.dumps({"bajadas": bajadas, "faltan": faltan}, ensure_ascii=False, indent=2))
        return 0
    if args.elegir:
        opciones = leer_json(opciones_json, []) or []
        if not 1 <= args.elegir <= len(opciones):
            print(json.dumps({"ok": False, "error": f"no hay opción {args.elegir}"}))
            return 1
        elegida = opciones[args.elegir - 1]
    else:
        generos = [g.strip().lower() for g in args.generos.split(",") if g.strip()]
        lista = candidatas(generos, args.duracion, max(1, args.cuantas), args.semilla)
        if not lista:
            print(json.dumps({"ok": False, "error": f"no hay pistas de {generos} en el catálogo"}))
            return 1
        opciones = []
        for p in lista:
            archivo = carpeta / "opciones" / f"{p['id']}.mp3"
            if archivo.exists() or descargar(p["mp3"], archivo):
                opciones.append({**p, "archivo": str(archivo)})
        if not opciones:
            print(json.dumps({"ok": False, "error": "no se pudo descargar ninguna pista de Mixkit"}))
            return 1
        escribir_json(opciones_json, opciones)
        elegida = opciones[0]
        log(f"música: {elegida['titulo']} ({elegida['artista']}), {elegida['duracion']} s")
    shutil.copy2(elegida["archivo"], destino)
    info = {"titulo": elegida["titulo"], "artista": elegida["artista"], "genero": elegida.get("genero"),
            "duracion": elegida.get("duracion"), "licencia": "Mixkit Stock Music Free License",
            "licencia_url": "https://mixkit.co/license/#musicFree", "url": elegida["mp3"], "archivo": str(destino),
            "opciones": [f"{i + 1}. {o['titulo']} ({o['artista']}, {o['duracion']} s, {', '.join(o.get('generos') or [])})"
                         for i, o in enumerate(leer_json(opciones_json, []) or [])]}
    escribir_json(carpeta / "musica.json", info)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
