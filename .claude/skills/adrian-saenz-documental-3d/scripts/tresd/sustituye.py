"""Mete los planos 3D en el montaje: cada gráfico plano que ya tiene su clip 3D pasa a ser ese clip, a pantalla completa.

    "$PY" sustituye.py --proyecto <P> [--excluye c03p012,c05p020] [--solo c01] [--frase-nitida] [--seco]

Se lanza DESPUÉS de `plan.py montar` (que escribe montaje/montaje.json con los tiempos de siempre) y ANTES de `banda.py`
y `render.py`. No toca el plan ni los tiempos: en montaje.json, cada plano cuyo id tiene un clip `x-<id>` en
higgsfield/clips/clips.json se cambia por un plano de vídeo con ese clip, que dura lo mismo, fotograma a fotograma. Los
planos que aún no tienen clip se quedan como estaban (el vídeo se puede enseñar a medias: unos planos en 3D y otros no).

Se conserva: lo que el montaje pone encima (frase `dice`, rótulo, nombre, cifra, crédito; sobre un plano 3D el `dice`
pasa a `nitido` para que el 3D no se vele debajo), la transición de entrada, las marcas de música y los sonidos: los
que el montaje original ponía solo en ese tramo (tresd/original/eventos.json: el tecleo, el golpe, el trazo…) se dejan
escritos a mano en el plano, y a ellos se suman los de `tresd/sonidos.json` si existe ({id: [{nombre, t, vol}]}).

`--frase-nitida`: la frase que acompaña a la voz deja de velar TAMBIÉN el metraje real, para que todo el vídeo se vea
igual (pide moverla con CSS a un sitio donde no tape: ver references/3d-render.md).

Tres archivos opcionales afinan lo que queda encima, sin mover tiempos ni tocar ningún render:
  - `tresd/sin_dice.json` = {"quitar": [ids], "quitar_texto": {id: [texto exacto]}}: planos que pierden su frase `dice`
    (cuando hay demasiadas: fuera, sobre todo, las que caen encima de un 3D que ya lleva letras). `--lista-dice otra.json`
    usa otra lista (para sacar dos versiones del mismo montaje); `--todos-los-dice` la ignora.
  - `tresd/fuentes_esquina.json` = {texto: texto nuevo}: reescribe el segundo renglón de las capas `nombre` («a la
    revista X, 2015» → «Fuente: X, 2015») cuando el CSS del vídeo las deja en la fuente sola, pequeña y en una esquina.
  - `tresd/continuaciones.json` = {id: id del plano anterior} (lo lee también `escena.monta`): ese plano ya no es un
    plano nuevo sino el anterior, que sigue; aquí pierde el sonido con que entraba y su transición.

También admite sustituciones de metraje: `tresd/cambios.json` = {id_de_plano: "ref"} cambia el clip de un plano de vídeo
cualquiera por otro plano registrado en clips.json («k45.2»): sirve para quitar un clip que salió con letras o con una
cara inventada sin gastar créditos.

Como montaje.json queda cambiado, cada vez que se lance `plan.py montar` hay que volver a pasar por aquí. La versión sin
sustituir queda al lado, en montaje.sin3d.json.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Cambia en el montaje cada gráfico por su clip 3D, sin mover tiempos.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--excluye", default="")
    ap.add_argument("--solo", default="", help="capítulos (c01,c03)")
    ap.add_argument("--frase-nitida", action="store_true", help="la frase `dice` tampoco vela el metraje real")
    ap.add_argument("--todos-los-dice", action="store_true", help="no quita las frases de tresd/sin_dice.json")
    ap.add_argument("--lista-dice", default="", help="otra lista de frases que se quitan (por defecto, tresd/sin_dice.json si existe)")
    ap.add_argument("--seco", action="store_true", help="dice lo que haría y no escribe")
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    tresd = proy / "tresd"
    ruta = proy / "montaje" / "montaje.json"
    excluye, solo = set(_base.sin_comodines(a.excluye)), set(_base.sin_comodines(a.solo))
    m = _base.lee(ruta)
    if not m:
        raise SystemExit("Falta montaje/montaje.json: lanza antes `plan.py montar`.")
    if _base.sustituido(m):
        raise SystemExit("montaje.json ya está sustituido: lanza antes `plan.py montar`.")
    _base.montaje_original(proy)                      # pone al día la foto del original (montaje, eventos, plan)
    clips = _base.lee(proy / "higgsfield" / "clips" / "clips.json", {}) or {}
    ev_orig = _base.lee(tresd / "original" / "eventos.json", {}) or {}
    sonidos = _base.lee(tresd / "sonidos.json", {}) or {}
    cambios = {k: v for k, v in (_base.lee(tresd / "cambios.json", {}) or {}).items() if not k.startswith("_")}
    extras = _base.lee(tresd / "extras.json", {}) or {}        # planos de vídeo real que se rehacen en 3D
    # planos que ya no son un plano nuevo sino la continuación del anterior (tresd/continuaciones.json, escena.monta)
    continuaciones = {k for k in (_base.lee(tresd / "continuaciones.json", {}) or {}) if not k.startswith("_")}
    n3d, ncamb, segundos, pendientes = 0, 0, 0.0, []
    encargados = {e["id"] for e in (_base.lee(tresd / "encargos.json", []) or [])}
    for c in m["capitulos"]:
        if solo and c["id"] not in solo:
            continue
        planos = c["planos"]
        conv = [bool(f"x-{p['id']}" in clips and p["id"] not in excluye and (p["tipo"] != "V" or p["id"] in extras)) for p in planos]
        pendientes += [p["id"] for p, si in zip(planos, conv) if not si and p["id"] in encargados and p["id"] not in excluye]

        def dueño(t: float) -> int | None:
            for i, p in enumerate(planos):
                if p["t"] - 0.02 <= t < p["t"] + p["d"] - 0.02:
                    return i
            return None

        if a.frase_nitida:
            for p in planos:
                for capa in p.get("capas", []):
                    if capa.get("tipo") == "dice":
                        capa["nitido"] = True
        evs = [e for e in ev_orig.get(c["id"], []) if e.get("sfx")]
        for i, p in enumerate(planos):
            if p["tipo"] == "V" and p["id"] in cambios:
                ref = cambios[p["id"]]
                nombre, _, num = ref.rpartition(".")
                sub = next((x for x in clips.get(nombre, {}).get("planos", []) if str(x["n"]) == num), None)
                if sub is None:
                    print(f"AVISO {p['id']}: no existe el plano {ref}")
                    continue
                largo = sub["salida"] - sub["entrada"]
                p.update({"archivo": clips[nombre]["archivo"], "entrada": sub["entrada"], "ref": ref,
                          "ritmo": 1.0 if p["d"] <= largo + 0.021 else round(max(0.5, largo / p["d"]), 3), "_cambiado": True})
                ncamb += 1
                continue
            if not conv[i]:
                continue
            clip = clips[f"x-{p['id']}"]
            if abs(clip["duracion"] - p["d"]) > 0.03:
                print(f"AVISO {p['id']}: el clip 3D dura {clip['duracion']:.3f} s y el plano {p['d']:.3f} s: ha cambiado la voz o el plan; "
                      "lanza `encargos.py` y vuelve a renderizarlo")
                conv[i] = False
                pendientes.append(p["id"])
                continue
            capas = []
            for capa in p.get("capas", []):
                capa = dict(capa)
                if capa.get("tipo") == "dice":
                    capa["nitido"] = True
                capas.append(capa)
            sfx = [{"nombre": e["sfx"], "t": round(e["t"] - p["t"], 3), "vol": e.get("vol", 1.0)} for e in evs
                   if p["t"] - 0.02 <= e["t"] < p["t"] + p["d"] - 0.02]
            for s in p.get("sfx") or []:                       # los puestos a mano que suenan fuera de su plano
                j = dueño(p["t"] + s.get("t", 0.0))
                if j is None or not conv[j]:
                    if not (p["t"] - 0.02 <= p["t"] + s.get("t", 0.0) < p["t"] + p["d"] - 0.02):
                        sfx.append(s)
            if p["id"] in continuaciones:                      # sigue el plano anterior: fuera el sonido con que entraba (el papel de una foto…)
                sfx = [s for s in sfx if s.get("t", 0.0) > 0.3]
            sfx += [{k: v for k, v in s.items() if not k.startswith("_")} for s in sonidos.get(p["id"], []) if isinstance(s, dict)]
            nuevo = {"tipo": "V", "capas": capas, "_ln": p.get("_ln", 0), "archivo": clip["archivo"], "entrada": 0.0, "ref": f"x-{p['id']}.1",
                     "id": p["id"], "t": p["t"], "d": p["d"], "ritmo": 1.0, "_3d": p["tipo"]}
            if sfx:
                nuevo["sfx"] = sfx
            for k in ("trans", "musica"):
                if p.get(k) and not (k == "trans" and p["id"] in continuaciones):
                    nuevo[k] = p[k]
            planos[i] = nuevo
            n3d += 1
            segundos += p["d"]
        # un gráfico 2D que seguía «sobre el plano anterior» y cuyo plano anterior es ahora 3D: que siga sobre el 3D
        for i, p in enumerate(planos):
            if i and not p.get("_3d") and planos[i - 1].get("_3d") and (p.get("fondo_de") or p.get("fondo_video") or p.get("fondo")):
                ant = planos[i - 1]
                fin = round(ant["d"], 3)
                p["fondo_video"] = {"archivo": ant["archivo"], "entrada": 0.0, "salida": fin}
                p["fondo_de"] = {"archivo": ant["archivo"], "t": round(max(0.0, fin - 0.05), 3), "mov": "quieto", "d": ant["d"]}
                p.pop("fondo", None)
    # la capa `nombre` («quién lo cuenta / dónde»), cuando el vídeo la deja en la fuente sola: se limpia su texto
    fuentes = {k: v for k, v in (_base.lee(tresd / "fuentes_esquina.json", {}) or {}).items() if not k.startswith("_")}
    for c in m["capitulos"]:
        for p in c["planos"]:
            for k in p.get("capas") or []:
                if k.get("tipo") == "nombre" and k.get("b") in fuentes:
                    k["b"] = fuentes[k["b"]]
    # las frases `dice` que sobran: es una capa del montaje, así que quitarla no cambia ningún tiempo ni ningún render
    lista = {} if a.todos_los_dice else (_base.lee(Path(a.lista_dice) if a.lista_dice else tresd / "sin_dice.json", {}) or {})
    sin_dice = set(lista.get("quitar") or [])                  # planos que pierden TODAS sus frases
    sin_texto = lista.get("quitar_texto") or {}                # {plano: [texto exacto de la frase que se va]}
    quitados, vistos = 0, set()
    for c in m["capitulos"]:
        if solo and c["id"] not in solo:
            continue
        for p in c["planos"]:
            if p["id"] in sin_dice or p["id"] in sin_texto:
                fuera = sin_texto.get(p["id"]) or []
                antes = len(p.get("capas") or [])
                p["capas"] = [k for k in (p.get("capas") or [])
                              if not (k.get("tipo") == "dice" and (p["id"] in sin_dice or k.get("a") in fuera))]
                if len(p["capas"]) < antes:
                    vistos.add(p["id"])
                quitados += antes - len(p["capas"])
    sin_dice |= set(sin_texto)
    if sin_dice:
        faltan = sorted(sin_dice - vistos)
        print(f"{quitados} frases `dice` quitadas en {len(vistos)} planos" + (f" · ids que no existen: {faltan}" if faltan and not solo else ""))
    print(f"{n3d} planos pasan a 3D ({segundos:.1f} s) · {ncamb} planos de vídeo cambian de clip"
          + (f" · {len(pendientes)} encargos siguen sin clip 3D: {' '.join(pendientes[:40])}{' …' if len(pendientes) > 40 else ''}" if pendientes else ""))
    if not a.seco:
        shutil.copyfile(ruta, ruta.with_name("montaje.sin3d.json"))
        _base.escribe(ruta, m, sangria=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
