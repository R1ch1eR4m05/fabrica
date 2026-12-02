"""Saca del montaje la lista de planos que se rehacen en 3D, con todo lo que necesita quien los construye.

    "$PY" encargos.py --proyecto <PROYECTO>        → <PROYECTO>/tresd/encargos.json, secuencias.json y un resumen

Se lanza después de `plan.py montar` (y de un `render.py` de borrador, que es la maqueta que se va a sustituir) y cada
vez que cambien el plan, la voz, `ideas.json`, `extras.json` o `familias.json`. Lee SIEMPRE el montaje sin sustituir
(guarda su foto en tresd/original/ la primera vez; si montaje.json ya lleva planos 3D, usa esa foto).

Cada encargo: id (c03p013), tipo de plano del guion (G, C, O, M, A, T, V), familia 3D (el módulo tresd/lib/p_<familia>.py
que lo construye), t (segundo del vídeo en que entra), d (duración), fotogramas, params (los campos de su línea del
plan), cuando (segundo, dentro del plano, en que se dice cada frase de entrada), voz (TODO lo que se oye durante el
plano, palabra a palabra, con su segundo), los tiempos sueltos que ya midió el montaje (tachar_t, teclas, pie_t,
resalte_t, texto_t), las capas de texto que el montaje pone ENCIMA (dice, rótulo, crédito: no se repiten en 3D y hay que
dejarles sitio), la dirección de ese plano si la hay (idea), su racha (sec) y el plano anterior y el siguiente.

QUÉ PLANOS PASAN A 3D. Por defecto, toda la capa gráfica: las piezas propias (G: una familia por plantilla, con el
nombre de la plantilla), las paradas del tablero (O → el nombre de su pieza), las citas (C → cita), los mapas (M →
mapa), las pruebas reales (A → foto), las cifras (D → cifra), el tablero de nodos (B → tablero), la cronología (L →
cronologia), la pantalla partida (S → partida), la ficha (R → ficha) y los títulos (T: capitulo, titulo, fecha; dice y
golpe → frase). Y los planos de VÍDEO REAL apuntados en `tresd/extras.json` (los que llevaban letras, cifras o
interfaces mal generadas). Un plano cuya familia no tiene todavía módulo se queda en 2D sin romper nada. Se ajusta en
`tresd/familias.json`:

    {"G": {"anillos.html": "cifra"},          otra familia para una plantilla (varias plantillas pueden compartir familia)
     "plano": {"c03p012": "sello"},           otra familia para un plano concreto
     "fuera": ["M", "T.fecha", "c02p004"]}    lo que se queda en 2D: un tipo, tipo.variante, una familia o un id
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def campos(linea: str) -> tuple[str, list[str], dict]:
    """'G piezas/nodos.html | t1: Verizon | …' → ('G piezas/nodos.html', [posicionales], {clave: valor | [valores]})."""
    partes = [x.strip() for x in linea.split(" | ")]
    cab, pos, kv = partes[0], [], {}
    for x in partes[1:]:
        m = re.match(r"^([a-zA-Z_][\w]*):\s*(.*)$", x)
        if m and not x.startswith(("http:", "https:")):
            k, v = m.group(1), m.group(2).strip().strip('"')
            if k in kv:
                kv[k] = (kv[k] if isinstance(kv[k], list) else [kv[k]]) + [v]
            else:
                kv[k] = v
        else:
            pos.append(x)
    return cab, pos, kv


def resumen(p: dict | None, c: dict) -> dict | None:
    if not p:
        return None
    r = {"id": p.get("id"), "tipo": p["tipo"], "t": round(c["inicio"] + p.get("t", 0), 4), "d": p.get("d")}
    for k in ("ref", "archivo", "entrada", "ritmo", "pieza", "variante", "_plantilla", "trans"):
        if p.get(k) is not None:
            r[k] = p[k]
    return r


def _nombre_familia(texto: str) -> str:
    """'piezas/Mi-gráfico.html' → 'mi_grafico' (vale como nombre de módulo: p_mi_grafico.py)."""
    import unicodedata
    s = unicodedata.normalize("NFKD", Path(str(texto)).stem).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_") or "pieza"


# la familia de serie de cada tipo de gráfico del guion técnico (references/plan.md)
DE_SERIE = {"C": "cita", "M": "mapa", "A": "foto", "D": "cifra", "B": "tablero", "L": "cronologia", "S": "partida", "R": "ficha"}


def familia_de(p: dict, extras: dict, cfg: dict) -> str | None:
    """La familia 3D de un plano del montaje, o None si ese plano no se rehace."""
    tipo, var, ident = p["tipo"], p.get("variante"), p.get("id")
    fam = None
    if tipo == "G":
        plantilla = Path(str(p.get("_plantilla") or "")).name
        fam = (cfg.get("G") or {}).get(plantilla) or (_nombre_familia(plantilla) if plantilla else "pieza")
    elif tipo == "O":                                   # una parada del tablero: su pieza (las que solo mueven la cámara, no)
        plantilla = Path(str(p.get("_plantilla") or "")).name
        if plantilla:
            fam = (cfg.get("G") or {}).get(plantilla) or _nombre_familia(plantilla)
        elif p.get("pieza") not in (None, "", "vuelve", "vista", "libre"):
            fam = _nombre_familia(p["pieza"])
    elif tipo in DE_SERIE:
        fam = DE_SERIE[tipo]
    elif tipo == "T" and var in ("capitulo", "titulo", "fecha"):
        fam = var
    elif tipo == "T" and var in ("dice", "golpe"):
        fam = "frase"
    elif tipo == "V" and ident in extras:
        fam = extras[ident].get("familia")
    fam = (cfg.get("plano") or {}).get(ident) or fam
    if not fam:
        return None
    fuera = set(cfg.get("fuera") or [])
    if tipo != "V" and (ident in fuera or tipo in fuera or fam in fuera or f"{tipo}.{var}" in fuera):
        return None
    return fam


def main() -> None:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Saca del montaje los planos que se rehacen en 3D.")
    ap.add_argument("--proyecto", required=True)
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    tresd = proy / "tresd"
    m = _base.montaje_original(proy)
    fps = _base.fps(proy)
    plan_o = tresd / "original" / "plan.txt"
    lineas = (plan_o if plan_o.exists() else proy / "plan.txt").read_text(encoding="utf-8").splitlines()
    cfg = _base.lee(tresd / "familias.json", {}) or {}
    # planos de VÍDEO REAL que se rehacen en 3D (los que llevaban texto mal generado): tresd/extras.json
    extras = {k: v for k, v in (_base.lee(tresd / "extras.json", {}) or {}).items() if not k.startswith("_")}
    out = []
    for c in m["capitulos"]:
        pl = c["planos"]
        for i, p in enumerate(pl):
            tipo = p["tipo"]
            fam = familia_de(p, extras, cfg)
            if not fam:
                continue
            linea = lineas[p["_ln"] - 1] if 0 < p.get("_ln", 0) <= len(lineas) else ""
            _cab, pos, kv = campos(linea)
            e = {"id": p["id"], "cap": c["id"], "n": i, "tipo": tipo, "familia": fam, "ln": p.get("_ln", 0),
                 "t": round(c["inicio"] + p["t"], 4), "d": p["d"], "fotogramas": int(round(p["d"] * fps)),
                 "linea": linea, "pos": pos, "params": kv, "cuando": p.get("cuando") or {}}
            for k in ("tachar_t", "teclas", "pie_t", "resalte_t", "texto_t", "texto", "luego", "tachar", "pie", "lado", "sub", "pre",
                      "numero", "de", "etiqueta", "cabecera", "fuente", "centro", "ancho_km", "pines", "rutas", "etiquetas",
                      "resaltar", "leyenda", "archivo", "palabras", "fondo_de", "trans", "variante", "pos", "sfx", "musica"):
                if p.get(k) not in (None, "", [], {}):
                    e[k] = p[k]
            if p["id"] in extras:                    # lo que tiene que contar el plano y su motivo (la línea del plan es del clip)
                x = extras[p["id"]]
                e["extra"] = x
                e["params"] = dict(x.get("params") or {}, motivo=x.get("motivo"))
                e["clip_original"] = {k: p.get(k) for k in ("archivo", "entrada", "ref") if p.get(k) is not None}
            e["capas"] = [{k: v for k, v in capa.items() if k in ("tipo", "a", "b", "texto", "pos", "voz", "x", "y", "lado")} for capa in p.get("capas", [])]
            e["fondo_sigue"] = bool(p.get("fondo_sigue") or p.get("fondo_video"))
            e["anterior"] = resumen(pl[i - 1] if i else None, c)
            e["siguiente"] = resumen(pl[i + 1] if i + 1 < len(pl) else None, c)
            out.append(e)

    # lo que se oye durante cada plano, palabra a palabra: e["voz"] = [[palabra, segundo dentro del plano], …]
    # (con el reloj de la propia skill, el mismo que coloca los textos en el montaje)
    try:
        sys.path.insert(0, str(_base.SCRIPTS))
        from voz import reloj  # noqa: PLC0415
        medidas = _base.lee(proy / "voz" / "medidas.json", {}) or {}
        voces = _base.lee(proy / "montaje" / "voces.json", []) or []
        idioma = (m.get("video") or {}).get("idioma", "es")
        dichas = []
        for v in voces:
            med = medidas.get(f"t{v['toma']:03d}")
            _habla, car_a_t = reloj(v["texto"], med, idioma)
            for mm in re.finditer(r"\[[0-9.,]+\]|[^\s]+", v["texto"]):
                pal = mm.group(0)
                if pal.startswith("["):
                    continue
                dichas.append((round(v["t"] + car_a_t(mm.start()), 3), pal))
        for e in out:
            e["voz"] = [[pal, round(t - e["t"], 3)] for t, pal in dichas if e["t"] - 0.05 <= t < e["t"] + e["d"]]
    except Exception as err:  # noqa: BLE001
        print("AVISO: no he podido sacar las palabras de la voz (los encargos salen sin `voz`):", err)

    # la dirección plano a plano (tresd/ideas.json) y las rachas de planos 3D seguidos (tresd/secuencias.json, que se
    # escribe aquí: cada racha es la lista de ids que van seguidos en el montaje, dentro de un capítulo)
    ideas = _base.lee(tresd / "ideas.json", {}) or {}
    mios = {e["id"] for e in out}
    rachas = []
    for c in m["capitulos"]:
        act = []
        for p in c["planos"]:
            if p["id"] in mios:
                act.append(p["id"])
            else:
                if len(act) > 1:
                    rachas.append(act)
                act = []
        if len(act) > 1:
            rachas.append(act)
    _base.escribe(tresd / "secuencias.json", rachas)
    por_id = {e["id"]: e for e in out}
    for e in out:
        if e["id"] in ideas and not e["id"].startswith("_"):
            e["idea"] = ideas[e["id"]]
    for r in rachas:
        for k, ident in enumerate(r):
            por_id[ident]["sec"] = {"pos": k, "de": len(r), "ids": r,
                                    "anterior": por_id[r[k - 1]]["familia"] if k else None,
                                    "siguiente": por_id[r[k + 1]]["familia"] if k + 1 < len(r) else None}
    _base.escribe(tresd / "encargos.json", out)

    por: dict[str, list] = {}
    for e in out:
        por.setdefault(e["familia"], [0, 0.0])
        por[e["familia"]][0] += 1
        por[e["familia"]][1] += e["d"]
    total_f = sum(e["fotogramas"] for e in out)
    print(f"{len(out)} encargos · {sum(e['d'] for e in out):.1f} s · {total_f} fotogramas · {fps} fps · "
          f"{len(rachas)} rachas ({sum(len(r) for r in rachas)} planos)")
    sin_modulo = []
    for k, (n, d) in sorted(por.items(), key=lambda x: -x[1][1]):
        hay = (tresd / "lib" / f"p_{k}.py").exists()
        if not hay:
            sin_modulo.append(k)
        print(f"  {k:14s} {n:3d} planos  {d:6.1f} s  {'' if hay else '← falta tresd/lib/p_' + k + '.py'}")
    if sin_modulo:
        print("Familias sin módulo todavía: " + ", ".join(sin_modulo))
    print(f"A 1 s por fotograma son unos {total_f / 60:.0f} minutos de render; a 2,5 s, {total_f * 2.5 / 3600:.1f} horas. "
          "Mide los tuyos con una prueba antes de prometer plazos.")


if __name__ == "__main__":
    main()
