"""La cola de renders finales: renderiza a tamaño completo los encargos que se digan, UNA toma detrás de otra.

    "$PY" cola.py --proyecto <P> --todos                    todos los que tengan módulo
    "$PY" cola.py --proyecto <P> --familias frase,cifra     todos los encargos de esas familias
    "$PY" cola.py --proyecto <P> --ids c01p013,c01p014      esos
    "$PY" cola.py --proyecto <P> --capitulos c01,c02        los de esos capítulos (para una entrega parcial)
    "$PY" cola.py --proyecto <P> --ids c01p004 --sueltos    sin rachas: cada plano por su cuenta

UNA SOLA TOMA A LA VEZ, siempre: dos renders de Blender a la vez no rinden más (cada uno va a la mitad) y pueden
tumbar la gráfica. Por eso no hay opción de trabajadores, y cada toma pasa por rb.py, que respeta el cerrojo del
ordenador (si otra sesión está probando un plano, la cola espera su turno).

SE REANUDA SOLA. Salta los planos que ya tienen todos sus fotogramas (tresd/renders/<id>/####.png) y, en una toma que
se quedó a medias, solo renderiza los fotogramas que faltan. Se puede relanzar las veces que haga falta; `--pisa`
rehace desde cero lo que se pida. Una cola larga se lanza con `lanzar.py cola …`, que la suelta de la sesión.

SE PARA SOLA si la gráfica deja de responder (lo mira antes de cada toma y lo apunta en tresd/registros/grafica.csv) o
si existe tresd/registros/PARA (`lanzar.py parar`): no da por fallidas las tomas que quedan, las deja «paradas».

RACHAS. Los planos que van seguidos en el montaje (tresd/secuencias.json) se ruedan como UNA toma, con la cámara
viajando de pieza en pieza (`hacer.py --id <primero> --sec --anim` deja tresd/renders/sec-<primero>/) y aquí se reparten
en tresd/renders/<id>/ de cada plano. Basta pedir un plano de una racha para que se ruede la racha entera.

ENLACES. Si el render dejó junto a sus fotogramas un `transiciones.json` (lo dejan los enlaces de tresd/enlaces.json),
se funde cada extremo hacia el fotograma exacto del clip ANTES de repartir: el fotograma del corte queda idéntico.

Cada plano acabado pasa por post.py (fotogramas → clip `x-<id>` registrado). El parte queda en
tresd/registros/cola.json: {id: {"estado": "hecho" | "fallo" | "saltado" | "parado", "s_por_fotograma": …}}.
Para ENSAYAR la cola sin tocar nada: COLA_RENDERS=<otra carpeta> manda ahí fotogramas y parte y no llama a post.py;
COLA_EXTRA="--pct 25" añade argumentos a hacer.py.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import _base  # noqa: E402

ENSAYO = bool(os.environ.get("COLA_RENDERS"))
EXTRA = os.environ.get("COLA_EXTRA", "").split()


class Cola:
    def __init__(self, proy: Path):
        self.proy = proy
        self.tresd = proy / "tresd"
        self.renders = Path(os.environ["COLA_RENDERS"]).resolve() if ENSAYO else self.tresd / "renders"
        self.parte_ruta = (self.renders / "cola.json") if ENSAYO else self.tresd / "registros" / "cola.json"
        self.para = self.tresd / "registros" / "PARA"
        self.env = _base.entorno(proy)

    def completo(self, e: dict) -> bool:
        carpeta = self.renders / e["id"]
        return carpeta.is_dir() and all((carpeta / f"{f:04d}.png").exists() for f in range(1, e["fotogramas"] + 1))

    def tiene_pieza(self, familia: str) -> bool:
        ruta = self.tresd / "lib" / f"p_{familia}.py"
        return ruta.exists() and "\ndef pieza(" in ruta.read_text(encoding="utf-8", errors="replace")

    def funde(self, carpeta: Path) -> list[str]:
        """Funde los extremos de una toma hacia el fotograma exacto del clip, si la toma tiene enlaces. Devuelve cuáles."""
        lateral = carpeta / "transiciones.json"
        datos = _base.lee(lateral)
        if not datos:
            return []
        try:
            dondes = sorted({t["donde"] for t in datos["transiciones"]})
        except (KeyError, TypeError):
            return []
        hechos = []
        for donde in dondes:
            r = subprocess.run([sys.executable, str(self.tresd / "lib" / "transiciones.py"), "funde", str(carpeta), "--donde", donde],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", env=self.env)
            hechos.append(donde if r.returncode == 0 else f"{donde}:FALLO {((r.stderr or r.stdout) or '')[-200:]}")
        return hechos

    def post(self, ident: str) -> None:
        if ENSAYO:
            return
        subprocess.run([sys.executable, str(AQUI / "post.py"), "--proyecto", str(self.proy), ident], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=self.env)

    def lanza(self, args: list[str]) -> tuple[int, str, float]:
        orden = [sys.executable, str(AQUI / "rb.py"), "--proyecto", str(self.proy), "--"] + args + EXTRA
        t0 = time.time()
        r = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8", errors="replace", env=self.env)
        return r.returncode, ((r.stdout or "") + (r.stderr or ""))[-1200:], time.time() - t0

    def guardia(self, que: str) -> bool:
        """Antes de cada toma: apunta cómo está la gráfica y, si no responde, deja la marca PARA. True = se puede rodar."""
        if self.para.exists():
            return False
        g = _base.grafica()
        self.para.parent.mkdir(parents=True, exist_ok=True)
        with open(self.tresd / "registros" / "grafica.csv", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "," + que + "," + ("CAIDA: " if g["responde"] is False else "") + g.get("detalle", "") + "\n")
        if g["responde"] is False:
            self.para.write_text("la gráfica no responde (" + time.strftime("%H:%M") + "): " + g.get("detalle", "") + "\n", encoding="utf-8")
            print("[cola] LA GRÁFICA NO RESPONDE: " + g.get("detalle", "") + ". Cola parada (tresd/registros/PARA). "
                  "Díselo al usuario: suele hacer falta reiniciar el equipo, y eso lo decide él.", flush=True)
            return False
        return True

    def uno(self, e: dict, pisa: bool) -> dict:
        """Un plano suelto → {id: resultado}."""
        if self.completo(e) and not pisa:
            self.post(e["id"])
            return {e["id"]: {"estado": "saltado", "fotogramas": e["fotogramas"]}}
        if not self.guardia(e["id"]):
            return {e["id"]: {"estado": "parado"}}
        cod, salida, dt = self.lanza(["--id", e["id"], "--anim", "--carpeta", str(self.renders / e["id"])] + (["--pisa"] if pisa else []))
        if cod != 0 or not self.completo(e):
            return {e["id"]: {"estado": "fallo", "salida": salida, "segundos": round(dt)}}
        res = {"estado": "hecho", "fotogramas": e["fotogramas"], "segundos": round(dt), "s_por_fotograma": round(dt / e["fotogramas"], 2)}
        fundidos = self.funde(self.renders / e["id"])
        if fundidos:
            res["fundido"] = fundidos
        self.post(e["id"])
        return {e["id"]: res}

    def toma(self, racha: list[dict], pisa: bool) -> dict:
        """Una racha de planos seguidos, rodada como una sola toma y repartida después → {id: resultado} de cada plano."""
        nombre = racha[0]["id"]
        if all(self.completo(e) for e in racha) and not pisa:
            for e in racha:
                self.post(e["id"])
            return {e["id"]: {"estado": "saltado", "fotogramas": e["fotogramas"], "racha": nombre} for e in racha}
        if not self.guardia("sec-" + nombre):
            return {e["id"]: {"estado": "parado", "racha": nombre} for e in racha}
        total = sum(e["fotogramas"] for e in racha)
        carpeta = self.renders / f"sec-{nombre}"
        if pisa and carpeta.is_dir():
            shutil.rmtree(carpeta, ignore_errors=True)
        cod, salida, dt = self.lanza(["--id", nombre, "--sec", "--anim", "--carpeta", str(carpeta)] + (["--pisa"] if pisa else []))
        if cod != 0 or not all((carpeta / f"{f:04d}.png").exists() for f in range(1, total + 1)):
            return {e["id"]: {"estado": "fallo", "salida": salida, "segundos": round(dt), "racha": nombre} for e in racha}
        fundidos = self.funde(carpeta)
        res, f0 = {}, 0
        for e in racha:                                     # cada plano se lleva sus fotogramas, numerados desde 1
            destino = self.renders / e["id"]
            destino.mkdir(parents=True, exist_ok=True)
            for f in range(1, e["fotogramas"] + 1):
                shutil.move(str(carpeta / f"{f0 + f:04d}.png"), str(destino / f"{f:04d}.png"))
            f0 += e["fotogramas"]
            res[e["id"]] = {"estado": "hecho", "fotogramas": e["fotogramas"], "segundos": round(dt * e["fotogramas"] / total),
                            "s_por_fotograma": round(dt / total, 2), "racha": nombre}
            self.post(e["id"])
        if fundidos:
            res[racha[0]["id"]]["fundido"] = [x for x in fundidos if x.startswith("inicio")] or None
            res[racha[-1]["id"]]["fundido"] = [x for x in fundidos if x.startswith("final")] or res[racha[-1]["id"]].get("fundido")
        return res


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Cola de renders finales de los planos 3D (una toma a la vez; se reanuda).")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--familias", default="")
    ap.add_argument("--ids", default="")
    ap.add_argument("--capitulos", default="")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--pisa", action="store_true", help="rehace lo pedido aunque ya esté entero")
    ap.add_argument("--sueltos", action="store_true", help="no rodar las rachas como una toma: cada plano por su cuenta")
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    cola = Cola(proy)
    tresd = cola.tresd
    encargos = _base.lee(tresd / "encargos.json")
    if not encargos:
        raise SystemExit("Falta tresd/encargos.json: lanza antes `encargos.py`.")
    por_id = {e["id"]: e for e in encargos}
    fams, ids, caps = set(_base.sin_comodines(a.familias)), set(_base.sin_comodines(a.ids)), set(_base.sin_comodines(a.capitulos))
    if not (a.todos or fams or ids or caps):
        ap.error("di qué renderizar: --todos, --familias, --ids o --capitulos")
    desconocidos = sorted(ids - set(por_id))
    if desconocidos:
        print("[cola] no son encargos: " + " ".join(desconocidos), flush=True)
    pedidos = [e for e in encargos if a.todos or e["familia"] in fams or e["id"] in ids or e["cap"] in caps]
    sin_modulo = sorted({e["familia"] for e in pedidos if not (tresd / "lib" / f"p_{e['familia']}.py").exists()})
    if sin_modulo:
        print("[cola] familias sin módulo (sus planos no se renderizan): " + ", ".join(sin_modulo), flush=True)
    lista = [e for e in pedidos if (tresd / "lib" / f"p_{e['familia']}.py").exists()]
    rachas = []
    if not a.sueltos:
        rachas = [r for r in (_base.lee(tresd / "secuencias.json", []) or []) if len(r) > 1]
    # las unidades de trabajo: una racha entera (si todas sus familias tienen pieza()) o un plano suelto
    unidades, vistos = [], set()
    for e in lista:
        if e["id"] in vistos:
            continue
        r = next((r for r in rachas if e["id"] in r), None)
        miembros = [por_id[i] for i in r if i in por_id] if r else []
        if r and len(miembros) == len(r) and all(cola.tiene_pieza(x["familia"]) for x in miembros):
            unidades.append(miembros)
            vistos.update(r)
        else:
            if r:
                print(f"[cola] {e['id']}: su racha tiene familias sin pieza(); va plano a plano", flush=True)
            unidades.append([e])
            vistos.add(e["id"])
    cola.renders.mkdir(parents=True, exist_ok=True)
    parte = _base.lee(cola.parte_ruta, {}) or {}
    n_planos = sum(len(u) for u in unidades)
    print(f"[cola] {n_planos} encargos en {len(unidades)} tomas ({sum(1 for u in unidades if len(u) > 1)} rachas) · "
          f"{sum(e['fotogramas'] for u in unidades for e in u)} fotogramas · una toma a la vez", flush=True)
    t0, hechos, tocados = time.time(), 0, set()
    for u in unidades:
        resultado = cola.toma(u, a.pisa) if len(u) > 1 else cola.uno(u[0], a.pisa)
        for ident, res in resultado.items():
            hechos += 1
            tocados.add(ident)
            parte[ident] = dict(res, familia=por_id[ident]["familia"])
            print(f"[cola] {hechos}/{n_planos} {ident} {por_id[ident]['familia']}: {res['estado']} {res.get('s_por_fotograma', '')}"
                  f"{' · racha ' + res['racha'] if res.get('racha') else ''}{' · fundido ' + ','.join(res['fundido']) if res.get('fundido') else ''}"
                  f" · {(time.time() - t0) / 60:.1f} min", flush=True)
        _base.escribe(cola.parte_ruta, parte)
    fallos = [k for k in sorted(tocados) if parte[k]["estado"] == "fallo"]
    parados = [k for k in sorted(tocados) if parte[k]["estado"] == "parado"]
    print(f"[cola] acabado en {(time.time() - t0) / 60:.1f} min · fallos: {' '.join(fallos) or 'ninguno'}"
          + (f" · parados (relanza la cola para seguir): {len(parados)}" if parados else ""), flush=True)
    return 1 if fallos else (3 if parados else 0)


if __name__ == "__main__":
    sys.exit(main())
