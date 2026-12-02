"""Construye y renderiza UN encargo 3D (un plano del vídeo) o la racha a la que pertenece. Corre DENTRO de Blender:
se lanza siempre con rb.py, que le pasa el proyecto.

    "$PY" rb.py --proyecto <P> -- --id c01p013 --stills 1,90,186 --pct 50     fotogramas sueltos → tresd/pruebas/
    "$PY" rb.py --proyecto <P> -- --id c01p013 --anim --jpg --pct 40 --paso 3 --carpeta pruebas/c01p013_mov
    "$PY" rb.py --proyecto <P> -- --id c01p013 --sec --anim --jpg --pct 35 --paso 3 --carpeta pruebas/sec_c01p013_mov
    "$PY" rb.py --proyecto <P> -- --id c01p013 --anim                         el plano entero → tresd/renders/c01p013/
    "$PY" rb.py --proyecto <P> -- --id c01p013 [--sec]                        sin --stills ni --anim: solo MONTA (ensayo)
    "$PY" rb.py --proyecto <P> -- --demo --stills 1,40,72 --pct 100           la pieza de demostración, sin montaje ni encargos
    "$PY" rb.py --proyecto <P> -- --demo 3 --anim --jpg --pct 35 --paso 3 --carpeta pruebas/demo_mov     tres seguidas (racha)

Busca el encargo en <P>/tresd/encargos.json, carga el módulo de su familia (<P>/tresd/lib/p_<familia>.py) y llama a su
`pieza(e, f0)`; el compositor (`escena.monta`) pone el escenario, la luz, el atrezo y la cámara. Con `--sec` monta la
RACHA entera de planos seguidos a la que pertenece ese id (tresd/secuencias.json) con la cámara viajando de pieza en
pieza: los fotogramas van de 1 a la suma y las pruebas se llaman `sec-<primer id>`.

Opciones: `--amb <ambiente>` fuerza un ambiente del escenario · `--familia otra` prueba otro módulo con ese encargo ·
`--muestras N`, la calidad · `--pct 50`, el tamaño · `--marca _v2`, un sufijo para las pruebas · `--pisa` rehace los
fotogramas que ya existan (sin ella, una animación a medias se REANUDA) · `--guarda` deja el .blend en tresd/blend/.
"""
import importlib
import json
import os
import sys

_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PROY = os.environ.get("TRESD_PROYECTO") or ""
if "--proyecto" in _argv:
    PROY = _argv[_argv.index("--proyecto") + 1]
if not PROY:
    raise SystemExit("hacer.py se lanza con rb.py --proyecto <carpeta del proyecto>")
TRESD = os.path.join(os.path.abspath(PROY), "tresd")
sys.path.insert(0, os.path.join(TRESD, "lib"))
from comun import arg, compositor, mundo, reinicia, render_cfg, termina  # noqa: E402

ident = arg('--id')
DEMO = arg('--demo')
if DEMO:
    # sin montaje todavía: uno o varios encargos de mentira para la pieza de demostración (p_demo.py). Sirve para
    # comprobar que Blender, la caja y el escenario funcionan, y para medir cuánto tarda un fotograma en este ordenador.
    _n = 1 if DEMO is True else max(1, int(DEMO))
    ENCARGOS = [{"id": f"demo{k + 1}", "cap": "c00", "familia": "demo", "fotogramas": 72, "d": 3.0, "texto": ("Tu mundo", "aquí")[k % 2],
                 "clave": bool(k % 2), "lado": 1 if k % 2 == 0 else -1} for k in range(_n)]
    ident = "demo1"
else:
    with open(os.path.join(TRESD, "encargos.json"), encoding="utf-8") as fh:
        ENCARGOS = json.load(fh)
e = next((x for x in ENCARGOS if x["id"] == ident), None)
if e is None:
    raise SystemExit(f"no hay ningún encargo con id {ident}")
familia = arg('--familia', e["familia"])

import escenario  # noqa: E402

AMB = arg('--amb', None)
if AMB:
    _amb_forzado = AMB
    escenario.ambiente_de = lambda _e: _amb_forzado
AMB = AMB or escenario.ambiente_de(e)
e["ambiente"] = AMB
if familia != e["familia"]:
    e = dict(e, familia=familia)

racha = [e]
if DEMO and len(ENCARGOS) > 1:                     # `--demo 3`: tres piezas de demostración seguidas, con la cámara viajando
    racha = [e] + ENCARGOS[1:]
elif arg('--sec'):                                 # la racha de planos seguidos a la que pertenece este (tresd/secuencias.json)
    with open(os.path.join(TRESD, "secuencias.json"), encoding="utf-8") as fh:
        ids = next((r for r in json.load(fh) if ident in r), [ident])
    racha = [e if i == ident else next(x for x in ENCARGOS if x["id"] == i) for i in ids]

modulos = {x["familia"]: importlib.import_module("p_" + x["familia"]) for x in racha}
sin_pieza = sorted(f for f, m in modulos.items() if not hasattr(m, "pieza"))
if sin_pieza:
    raise SystemExit("estas familias no tienen todavía `pieza(e, f0)`: " + ", ".join(sin_pieza))
mod = modulos[e["familia"]]

reinicia()
total = sum(x["fotogramas"] for x in racha)
render_cfg(1, total, muestras=getattr(mod, "MUESTRAS", 48))
compositor(**getattr(mod, "COMPOSITOR", {}))
mundo(getattr(escenario, "CIELO", (0.002, 0.003, 0.004)), 1.0)
import escena  # noqa: E402

por_fotograma = escena.monta(racha)
nombre = e["id"] if len(racha) == 1 else "sec-" + racha[0]["id"]
print(f"[info] {nombre} · {familia} · {AMB} · {total} fotogramas")
termina(nombre, por_fotograma)
