"""Ensayo SIN render: monta cada toma (la escena entera, con su racha, su cámara y sus enlaces) sin pedir ni un
fotograma, y apunta lo que diga el registro. Caza en segundos lo que de otro modo se descubre a las tres horas de cola:
errores de código, enlaces que «no caben» y avisos de legibilidad.

    "$PY" ensayo.py --proyecto <P> [--ids c03p012,c04p004]     (sin --ids: todas las tomas que aún no están renderizadas)

Arranca Blender (sin ventana y sin renderizar) una vez por toma, a través de rb.py: respeta el cerrojo y va de una en
una. Deja el registro de cada toma en tresd/registros/ensayo/<id>.log y el resumen en tresd/registros/ensayo/resumen.json.
Se pasa SIEMPRE antes de lanzar la cola, y se arregla todo lo que salga en «errores» y cada enlace omitido.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import _base  # noqa: E402


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Monta cada toma sin renderizar para cazar errores antes de la cola.")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--ids", default="")
    a = ap.parse_args()
    proy = _base.proyecto(a.proyecto)
    tresd = proy / "tresd"
    sal = tresd / "registros" / "ensayo"
    enc = _base.lee(tresd / "encargos.json")
    if not enc:
        raise SystemExit("Falta tresd/encargos.json: lanza antes `encargos.py`.")
    por = {e["id"]: e for e in enc}
    secs = _base.lee(tresd / "secuencias.json", []) or []
    racha_de = {i: r for r in secs for i in r}
    solo = set(_base.sin_comodines(a.ids))

    def entero(e):
        d = tresd / "renders" / e["id"]
        return d.is_dir() and all((d / f"{f:04d}.png").exists() for f in range(1, e["fotogramas"] + 1))

    unidades, vistos = [], set()
    for e in enc:
        if e["id"] in vistos:
            continue
        r = racha_de.get(e["id"], [e["id"]])
        vistos.update(r)
        if solo and not (solo & set(r)):
            continue
        if not solo and all(entero(por[i]) for i in r if i in por):
            continue
        if not (tresd / "lib" / f"p_{e['familia']}.py").exists():
            continue
        unidades.append(r)
    sal.mkdir(parents=True, exist_ok=True)
    resumen = {}
    print(f"[ensayo] {len(unidades)} tomas", flush=True)
    for k, r in enumerate(unidades, 1):
        orden = [sys.executable, str(AQUI / "rb.py"), "--proyecto", str(proy), "--", "--id", r[0]] + (["--sec"] if len(r) > 1 else [])
        t0 = time.time()
        try:
            p = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900, env=_base.entorno(proy))
            salida, cod = (p.stdout or "") + "\n" + (p.stderr or ""), p.returncode
        except subprocess.TimeoutExpired as ex:
            salida, cod = f"TIEMPO AGOTADO\n{ex.stdout or ''}", -9
        (sal / f"{r[0]}.log").write_text(salida, encoding="utf-8")
        lineas = salida.splitlines()
        avisos = [x.strip()[:300] for x in lineas if re.search(r"\[aviso\]|REVISAR|APAGADO|no cabe|se omite", x)]
        errores = [x.strip()[:300] for x in lineas if re.search(r"Traceback|Error|EXCEPTION|Exception|NO RESPONDE", x)]
        enlaces = [x.strip()[:200] for x in lineas if "[info] enlace" in x]
        escena = next((x.strip()[:400] for x in lineas if "[info] escena" in x), "")
        resumen[r[0]] = {"planos": r, "codigo": cod, "segundos": round(time.time() - t0, 1), "escena": escena,
                         "enlaces": enlaces, "avisos": avisos, "errores": errores}
        estado = "OK " if cod == 0 and not errores else "FALLO"
        print(f"[ensayo] {k}/{len(unidades)} {r[0]} ({len(r)} planos) {estado} {resumen[r[0]]['segundos']} s · "
              f"{len(enlaces)} enlaces · {len(avisos)} avisos · {len(errores)} errores", flush=True)
        _base.escribe(sal / "resumen.json", resumen)
    malos = [k for k, v in resumen.items() if v["codigo"] != 0 or v["errores"]]
    omitidos = [x for v in resumen.values() for x in v["avisos"] if "se omite" in x]
    print(f"[ensayo] acabado · fallos: {' '.join(malos) or 'ninguno'} · enlaces omitidos: {len(omitidos)}", flush=True)
    for x in omitidos:
        print("   ", x)
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
