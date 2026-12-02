"""Lanza Blender sin ventana para montar o renderizar planos 3D, DE UNO EN UNO (un cerrojo para todo el ordenador).

    "$PY" rb.py --proyecto <PROYECTO> -- --id c01p013 --stills 1,90,186 --pct 50        fotogramas sueltos
    "$PY" rb.py --proyecto <PROYECTO> -- --id c01p013 --sec --anim --jpg --pct 35 --paso 3 --carpeta pruebas/sec_mov
    "$PY" rb.py --proyecto <PROYECTO> --guion tresd/planos/prueba.py -- --stills 1,48     un guion suelto del proyecto

Lo que va detrás de `--` es para el guion que corre dentro de Blender (por defecto, `hacer.py`; sus opciones están en
su cabecera). Nunca se llama al ejecutable de Blender a mano: dos renders a la vez se pisan la memoria de la gráfica y
pueden tumbarla (pasó: el equipo se reinició solo y la tarjeta quedó «perdida» hasta reiniciar). Este envoltorio:

- espera su turno si hay otro render en marcha, sea de esta sesión, de otra o de otro proyecto;
- antes de arrancar, mira que la gráfica responde; si no responde, no lanza nada y lo dice;
- deja el registro completo en <PROYECTO>/tresd/registros/ y enseña solo las líneas útiles ([still], [anim], [info],
  [aviso], errores de Python).
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402

ESPERA_MAX = 8 * 3600


def vivo(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except OSError:
            return True
    try:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, timeout=20).stdout
        return str(pid) in out
    except Exception:  # noqa: BLE001
        return True


def coge(que: str) -> Path:
    """Coge el único hueco de la gráfica y devuelve su archivo de cerrojo. Si el dueño del cerrojo ya no existe (una
    sesión que se cortó), lo libera."""
    cerrojo = _base.cerrojo()
    cerrojo.parent.mkdir(parents=True, exist_ok=True)
    t0, avisado = time.time(), False
    while True:
        try:
            fd = os.open(str(cerrojo), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {que[:200]}".encode("utf-8"))
            os.close(fd)
            return cerrojo
        except FileExistsError:
            try:
                dueño = int(cerrojo.read_text(encoding="utf-8").split()[0])
                if not vivo(dueño):
                    cerrojo.unlink(missing_ok=True)
                    continue
            except (ValueError, IndexError):
                # un cerrojo vacío o ilegible: si lleva así más de 20 s, su dueño murió a medio escribirlo
                try:
                    if time.time() - cerrojo.stat().st_mtime > 20:
                        cerrojo.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
            except OSError:
                pass
        if not avisado:
            print("[rb] la gráfica está ocupada con otro render: espero mi turno…", flush=True)
            avisado = True
        if time.time() - t0 > ESPERA_MAX:
            raise SystemExit("[rb] demasiado tiempo esperando la gráfica")
        time.sleep(2.0)


def main() -> int:
    _base.utf8()
    argv = sys.argv[1:]
    if "--" in argv:
        corte = argv.index("--")
        mios, resto = argv[:corte], argv[corte + 1:]
    else:
        mios, resto = argv, []
    if "--proyecto" not in mios or mios.index("--proyecto") + 1 >= len(mios):
        print(__doc__)
        return 2
    proy = _base.proyecto(mios[mios.index("--proyecto") + 1])
    guion = Path(__file__).resolve().parent / "hacer.py"
    if "--guion" in mios:
        guion = Path(mios[mios.index("--guion") + 1])
        guion = guion if guion.is_absolute() else proy / guion
    if not guion.exists():
        raise SystemExit(f"[rb] no existe el guion {guion}")
    ejecutable = _base.blender()
    if not ejecutable:
        raise SystemExit(f"[rb] no encuentro Blender {_base.BLENDER_SERIE}: lanza `blender.py --comprobar` y, con el sí del usuario, `blender.py --instalar`.")
    g = _base.grafica()
    if g["responde"] is False:
        raise SystemExit("[rb] LA GRÁFICA NO RESPONDE (" + g.get("detalle", "") + "). No lanzo nada: díselo al usuario; "
                         "suele hacer falta reiniciar el equipo, y eso lo decide él.")
    registros = proy / "tresd" / "registros"
    registros.mkdir(parents=True, exist_ok=True)
    nombre = next((resto[i + 1] for i, x in enumerate(resto[:-1]) if x == "--id"), guion.stem)
    registro = registros / f"{nombre}-{int(time.time())}.log"
    mio = coge(f"{proy.name} {' '.join(resto)}")
    t0 = time.time()
    try:
        orden = [ejecutable, "-b", "--factory-startup", *_base.opciones_blender(), "--python-exit-code", "3", "--python", str(guion), "--",
                 "--proyecto", str(proy)] + resto
        with open(registro, "w", encoding="utf-8", errors="replace") as log:
            p = subprocess.Popen(orden, env=_base.entorno(proy), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                 encoding="utf-8", errors="replace")
            mostrar_traza = 0
            for linea in p.stdout:
                log.write(linea)
                l = linea.rstrip()
                if l.startswith(("[still]", "[anim]", "[aviso]", "[ok]", "[info]", "[render_cfg]", "[comp]")):
                    print(l, flush=True)
                elif "Traceback" in l or "Error" in l or mostrar_traza:
                    print(l, flush=True)
                    mostrar_traza = 12 if "Traceback" in l else max(0, mostrar_traza - 1)
            p.wait()
        print(f"[rb] {nombre} acabó con código {p.returncode} en {time.time() - t0:.0f} s · registro: {registro}")
        return p.returncode
    finally:
        for _ in range(10):                          # otro proceso puede tenerlo abierto un instante
            try:
                mio.unlink(missing_ok=True)
                break
            except PermissionError:
                time.sleep(0.3)


if __name__ == "__main__":
    sys.exit(main())
