"""Los enlaces exactos con el vídeo real: en qué planos 3D la cámara SALE del clip anterior o ENTRA en el siguiente.

    "$PY" enlaces_plan.py --proyecto <P> --candidatos     lista dónde PUEDE haber enlace (para elegir)
    "$PY" enlaces_plan.py --proyecto <P>                  escribe tresd/enlaces.json con los elegidos

Un enlace quita el corte entre un plano de metraje y un plano 3D: el 3D empieza con el cuadro lleno por el último
fotograma que se vio del clip (y la cámara se retira: estaba en una pantalla o en una foto del escenario), o acaba
entrando en una pantalla que enseña el primer fotograma del clip que viene. Cuáles se hacen es decisión de dirección
(pocos y con sentido: no todos los cortes; ver references/3d-mundo.md, «Ningún recurso por sistema»), y se escribe en
`tresd/enlaces_elegidos.json`:

    [{"plano": "c01p013", "tipo": "sale",  "soporte": "pantalla", "nota": "de la centralita a la cadena"},
     {"plano": "c01p014", "tipo": "entra", "soporte": "foto", "n": 14, "lado": "der"}]

- `tipo`: `sale` solo tiene sentido en el PRIMER plano de una toma (suelto o racha) cuyo plano anterior es vídeo real;
  `entra`, en el ÚLTIMO cuyo plano siguiente es vídeo real. `--candidatos` los lista.
- `soporte`: `pantalla` (una pantalla de pie genérica) o `foto` (una copia en papel sobre la superficie), más los que
  defina el escenario de este vídeo en `escenario.SOPORTES` (un monitor, un móvil, una tablilla, un marco…).
- `n` (opcional): cuántos fotogramas dura; fuerza el enlace aunque la pieza diga que no le cabe. `lado`: `izq` / `der`.
  `luz` (opcional): por cuánto se multiplica la luz de viaje de ESE barrido (1 por defecto); en un tablero oscuro, 6 o más,
  si `luz_clips.py` encuentra fotogramas casi negros entre la pieza y el soporte.

El fotograma exacto se calcula aquí: para `sale`, el que seguiría al último que se vio del clip anterior; para `entra`,
el primero que se verá del clip siguiente. Se lanza después de `plan.py montar` y de `encargos.py`, y otra vez si
cambian los tiempos. El ensayo (`ensayo.py`) dice cuáles «no caben»: se arreglan con `n` o se quitan.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Calcula tresd/enlaces.json a partir de los enlaces elegidos.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--candidatos", action="store_true", help="lista los sitios donde puede haber enlace y no escribe nada")
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    tresd = proy / "tresd"
    fps = _base.fps(proy)
    m = _base.montaje_original(proy)
    clips = _base.lee(proy / "higgsfield" / "clips" / "clips.json", {}) or {}
    por_archivo = {Path(v["archivo"]).name.lower(): k for k, v in clips.items()}
    extras = {k for k in (_base.lee(tresd / "extras.json", {}) or {}) if not k.startswith("_")}
    encargos = {e["id"]: e for e in (_base.lee(tresd / "encargos.json", []) or [])}
    vecinos = {}
    for c in m["capitulos"]:
        pl = c["planos"]
        for i, p in enumerate(pl):
            vecinos[p["id"]] = (pl[i - 1] if i else None, pl[i + 1] if i + 1 < len(pl) else None, p)

    def real(v) -> bool:
        return bool(v and v["tipo"] == "V" and v.get("archivo") and v["id"] not in extras)

    if a.candidatos:
        n = 0
        for ident, e in encargos.items():
            ant, sig, _p = vecinos.get(ident, (None, None, None))
            sec = e.get("sec")
            primero = not sec or sec["pos"] == 0
            ultimo = not sec or sec["pos"] == sec["de"] - 1
            for tipo, v, vale in (("sale", ant, primero), ("entra", sig, ultimo)):
                if vale and real(v):
                    n += 1
                    print(f"{ident}  {tipo:5s}  {e['familia']:12s} {e['d']:5.2f} s  ↔  {v['id']} ({v.get('ref', '')})  "
                          f"{(e.get('linea') or '')[:70]}")
        print(f"{n} sitios posibles. Elige pocos y escríbelos en tresd/enlaces_elegidos.json.")
        return 0

    elegidos = _base.lee(tresd / "enlaces_elegidos.json", []) or []
    out, avisos = {}, []
    for x in elegidos:
        if not isinstance(x, dict) or not x.get("plano"):
            continue
        ident, tipo = x["plano"], x.get("tipo")
        if tipo not in ("sale", "entra"):
            avisos.append(f"{ident}: `tipo` tiene que ser «sale» o «entra»")
            continue
        if ident not in vecinos:
            avisos.append(f"{ident}: no existe en el montaje")
            continue
        ant, sig, _p = vecinos[ident]
        v = ant if tipo == "sale" else sig
        if not real(v):
            avisos.append(f"{ident} {tipo}: el plano de al lado no es vídeo real")
            continue
        nombre = por_archivo.get(Path(v["archivo"]).name.lower())
        if not nombre:
            avisos.append(f"{ident} {tipo}: no encuentro el clip {v['archivo']}")
            continue
        if tipo == "sale":
            t = float(v.get("entrada", 0.0)) + v["d"] * float(v.get("ritmo", 1.0))
            t = min(t, clips[nombre]["duracion"] - 2.0 / fps)
        else:
            t = float(v.get("entrada", 0.0))
        dato = {"clip": nombre, "t": round(t, 3)}
        for k in ("soporte", "n", "lado", "empuje", "luz"):
            if x.get(k) not in (None, ""):
                dato[k] = x[k]
        out.setdefault(ident, {})[tipo] = dato
    _base.escribe(tresd / "enlaces.json", out)
    print(f"{sum(len(v) for v in out.values())} enlaces en {len(out)} planos → tresd/enlaces.json")
    for av in avisos:
        print("AVISO", av)
    return 0


if __name__ == "__main__":
    sys.exit(main())
