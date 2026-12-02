"""Lanza los trabajos largos SUELTOS de la sesión, para que sobrevivan si la conversación se corta, y los vigila.

    "$PY" lanzar.py cola   --proyecto <P> -- --todos                  la cola de renders 3D (los argumentos de cola.py)
    "$PY" lanzar.py suelta --proyecto <P> --nombre final -- render.py --proyecto <P> --calidad final
    "$PY" lanzar.py estado --proyecto <P>                             ¿sigue en marcha?, cuánto lleva, qué falta
    "$PY" lanzar.py parar  --proyecto <P> [--ya]                      la cola no empieza más tomas (--ya: corta la que está en curso)
    "$PY" lanzar.py seguir --proyecto <P>                             quita la parada y relanza la cola como la última vez

Por qué: una cola de renders dura horas. Un proceso lanzado desde la sesión muere con ella (se cierra la aplicación, se
agota el contexto, se reinicia el equipo) y el progreso a medias se queda sin nadie que lo siga. Aquí el trabajo se
lanza como proceso independiente: su salida va a <P>/tresd/registros/<nombre>-<fecha>.log y al acabar deja al lado un
`.fin` con el código de salida. Como la cola salta lo hecho y reanuda lo que quedó a medias, `seguir` (o volver a
lanzarla) nunca repite trabajo.

`suelta` vale para cualquier script de la skill que tarde (el render final, una entrega parcial): solo acepta scripts
de la propia skill. `parar` sirve para dejar libre la gráfica un rato (una videollamada, un juego): no se pierde nada.

No se consulta en bucle: se lanza, se le dice al usuario cuánto va a tardar y se mira `estado` de vez en cuando.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import _base  # noqa: E402
from rb import vivo  # noqa: E402


def _suelta(orden: list[str], cwd: Path) -> tuple[int | None, str]:
    """Arranca `orden` como proceso independiente de este. Devuelve (pid, cómo). En Windows, un hijo normal vive dentro
    del «trabajo» de la sesión y muere con ella: se crea con el servicio de instrumentación del sistema, que lo deja
    fuera; si no se puede, como proceso desligado."""
    if os.name == "nt":
        env = dict(os.environ, TRESD_LANZA_ORDEN=subprocess.list2cmdline(orden), TRESD_LANZA_CWD=str(cwd))
        ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
              "-Arguments @{CommandLine=$env:TRESD_LANZA_ORDEN; CurrentDirectory=$env:TRESD_LANZA_CWD}; "
              "if ($r.ReturnValue -ne 0) { exit 1 }; Write-Output $r.ProcessId")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                               timeout=60, env=env)
            pid = (r.stdout or "").strip().splitlines()[-1] if r.returncode == 0 and (r.stdout or "").strip() else ""
            if pid.isdigit():
                return int(pid), "independiente"
        except (OSError, subprocess.TimeoutExpired):
            pass
        banderas = 0x00000008 | 0x00000200            # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        for extra in (0x01000000, 0):                 # CREATE_BREAKAWAY_FROM_JOB, si el sistema lo permite
            try:
                p = subprocess.Popen(orden, cwd=str(cwd), creationflags=banderas | extra, close_fds=True,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return p.pid, "independiente" if extra else "desligado (puede morir si se cierra la aplicación)"
            except OSError:
                continue
        return None, "no se pudo lanzar"
    p = subprocess.Popen(orden, cwd=str(cwd), start_new_session=True, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return p.pid, "independiente"


def lanza(proy: Path, nombre: str, script: str, args: list[str]) -> int:
    ruta = Path(script)
    ruta = ruta if ruta.is_absolute() else next((c for c in (AQUI / script, _base.SCRIPTS / script) if c.exists()), AQUI / script)
    ruta = ruta.resolve()
    if not ruta.exists() or _base.SCRIPTS.resolve() not in ruta.parents:
        raise SystemExit(f"`{script}` no es un script de la skill.")
    registros = proy / "tresd" / "registros"
    registros.mkdir(parents=True, exist_ok=True)
    marca = registros / f"{nombre}.lanzado.json"
    previo = _base.lee(marca, {}) or {}
    if previo.get("pid") and vivo(int(previo["pid"])) and not Path(previo.get("registro", "") + ".fin").exists():
        print(f"Ya hay un «{nombre}» en marcha (proceso {previo['pid']}, desde {previo.get('cuando')}). Mira `lanzar.py estado`.")
        return 1
    registro = registros / f"{nombre}-{time.strftime('%Y%m%d-%H%M%S')}.log"
    orden = [sys.executable, str(Path(__file__).resolve()), "_corre", "--registro", str(registro), "--proyecto", str(proy),
             "--home", str(_base.skill().HOME)]
    if os.environ.get("BLENDER"):
        orden += ["--blender", os.environ["BLENDER"]]
    orden += ["--", str(ruta)] + args
    pid, como = _suelta(orden, proy)
    if pid is None:
        print("No he podido lanzarlo suelto: " + como)
        return 1
    _base.escribe(marca, {"pid": pid, "cuando": time.strftime("%Y-%m-%d %H:%M:%S"), "script": ruta.name, "args": args,
                          "registro": str(registro), "como": como})
    print(f"«{nombre}» lanzado ({como}), proceso {pid}.\n  registro: {registro}\n  al acabar deja: {registro}.fin\n"
          f"  para ver cómo va: lanzar.py estado --proyecto \"{proy}\"")
    return 0


def corre(registro: Path, proy: Path, blender: str, home: str, orden: list[str]) -> int:
    """El proceso suelto: corre el script con el entorno de la skill, con la salida al registro, y deja el `.fin`."""
    if home:                                  # un proceso independiente no hereda el entorno de la sesión
        os.environ.setdefault("DOCUMENTAL_HOME", home)
    env = _base.entorno(proy)
    if blender:
        env["BLENDER"] = blender
    registro.parent.mkdir(parents=True, exist_ok=True)
    cod = 1
    try:
        with open(registro, "a", encoding="utf-8", errors="replace") as log:
            log.write(f"[lanzar] {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(orden)}\n")
            log.flush()
            cod = subprocess.run([sys.executable, "-u"] + orden, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 env=env, cwd=str(proy)).returncode
    finally:
        Path(str(registro) + ".fin").write_text(f"{time.strftime('%Y-%m-%d %H:%M:%S')} codigo {cod}\n", encoding="utf-8")
    return cod


def estado(proy: Path) -> int:
    registros = proy / "tresd" / "registros"
    marcas = sorted(registros.glob("*.lanzado.json"))
    if not marcas:
        print("No se ha lanzado nada suelto en este proyecto.")
    for marca in marcas:
        d = _base.lee(marca, {}) or {}
        nombre = marca.name.replace(".lanzado.json", "")
        registro = Path(d.get("registro", ""))
        fin = Path(str(registro) + ".fin")
        if fin.exists():
            est = "ACABADO · " + fin.read_text(encoding="utf-8").strip()
        elif d.get("pid") and vivo(int(d["pid"])):
            est = f"EN MARCHA (proceso {d['pid']}, desde {d.get('cuando')})"
        else:
            est = "CORTADO sin acabar (se apagó o se cerró): relánzalo, sigue por donde iba"
        print(f"«{nombre}» · {d.get('script')} {' '.join(d.get('args') or [])}\n  {est}")
        if registro.exists():
            cola = registro.read_text(encoding="utf-8", errors="replace").splitlines()[-6:]
            for linea in cola:
                print("    " + linea[:200])
    if (registros / "PARA").exists():
        print("PARADA pedida: " + (registros / "PARA").read_text(encoding="utf-8", errors="replace").strip() + "  (`lanzar.py seguir` la quita)")
    parte = _base.lee(registros / "cola.json", {}) or {}
    encargos = _base.lee(proy / "tresd" / "encargos.json", []) or []
    if encargos:
        def entero(e):
            d = proy / "tresd" / "renders" / e["id"]
            return d.is_dir() and (d / f"{e['fotogramas']:04d}.png").exists() and (d / "0001.png").exists()
        hechos = [e for e in encargos if entero(e)]
        fallos = sorted(k for k, v in parte.items() if v.get("estado") == "fallo" and not entero(next((e for e in encargos if e["id"] == k), {"id": k, "fotogramas": 0})))
        medidas = [v["s_por_fotograma"] for v in parte.values() if v.get("s_por_fotograma")]
        faltan = sum(e["fotogramas"] for e in encargos) - sum(e["fotogramas"] for e in hechos)
        ritmo = sum(medidas) / len(medidas) if medidas else None
        print(f"Planos 3D renderizados: {len(hechos)} de {len(encargos)} · faltan {faltan} fotogramas"
              + (f" (a {ritmo:.2f} s por fotograma, unas {faltan * ritmo / 3600:.1f} h)" if ritmo and faltan else "")
              + (f" · con fallo: {' '.join(fallos)}" if fallos else ""))
    g = _base.grafica()
    if g["responde"] is False:
        print("LA GRÁFICA NO RESPONDE: " + g.get("detalle", "") + " (díselo al usuario; suele hacer falta reiniciar el equipo)")
    elif g["responde"]:
        print(f"Gráfica: {g.get('nombre')} · {g.get('usada_mb')} de {g.get('memoria_mb')} MB en uso · {g.get('temperatura')} °C")
    return 0


def parar(proy: Path, ya: bool) -> int:
    marca = proy / "tresd" / "registros" / "PARA"
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text("parada pedida a las " + time.strftime("%H:%M") + "\n", encoding="utf-8")
    print("La cola no empezará más tomas." + ("" if ya else " La toma en curso acaba (con --ya se corta ahora)."))
    if ya:
        cerrojo = _base.cerrojo()
        try:
            pid = int(cerrojo.read_text(encoding="utf-8").split()[0])
        except (OSError, ValueError, IndexError):
            pid = 0
        if pid and vivo(pid):
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            else:
                import signal
                try:
                    os.killpg(os.getpgid(pid), signal.SIGTERM)
                except OSError:
                    os.kill(pid, signal.SIGTERM)
            cerrojo.unlink(missing_ok=True)
            print("Render en curso cortado: la gráfica queda libre. Lo renderizado se conserva.")
        else:
            print("No había ningún render en curso.")
    print("Para seguir: lanzar.py seguir --proyecto \"" + str(proy) + "\"")
    return 0


def seguir(proy: Path) -> int:
    registros = proy / "tresd" / "registros"
    (registros / "PARA").unlink(missing_ok=True)
    d = _base.lee(registros / "cola.lanzado.json", {}) or {}
    if not d.get("args"):
        print("Parada quitada. No hay una cola anterior que relanzar: lanza `lanzar.py cola --proyecto … -- --todos`.")
        return 0
    args = [x for x in d["args"] if x != "--pisa"]            # al reanudar nunca se pisa lo hecho
    return lanza(proy, "cola", "cola.py", args)


def main() -> int:
    _base.utf8()
    argv = sys.argv[1:]
    resto: list[str] = []
    if "--" in argv:
        corte = argv.index("--")
        argv, resto = argv[:corte], argv[corte + 1:]
    ap = argparse.ArgumentParser(description="Lanza trabajos largos sueltos de la sesión y los vigila.")
    ap.add_argument("orden", choices=["cola", "suelta", "estado", "parar", "seguir", "_corre"])
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--nombre", default="")
    ap.add_argument("--ya", action="store_true")
    ap.add_argument("--registro", default="")
    ap.add_argument("--blender", default="")
    ap.add_argument("--home", default="")
    a = ap.parse_args(argv)
    if a.orden == "_corre":
        return corre(Path(a.registro), Path(a.proyecto), a.blender, a.home, resto)
    proy = _base.proyecto(a.proyecto, con_tresd=a.orden in ("cola", "seguir"))
    if a.orden == "cola":
        if "--proyecto" in resto:                 # el proyecto de la cola es siempre este
            i = resto.index("--proyecto")
            del resto[i:i + 2]
        if not resto:
            ap.error("di qué renderizar detrás de `--` (por ejemplo: -- --todos)")
        return lanza(proy, "cola", "cola.py", ["--proyecto", str(proy)] + resto)
    if a.orden == "suelta":
        if not resto:
            ap.error("di qué script detrás de `--` (por ejemplo: -- render.py --proyecto … --calidad final)")
        return lanza(proy, a.nombre or Path(resto[0]).stem, resto[0], resto[1:])
    if a.orden == "estado":
        return estado(proy)
    if a.orden == "parar":
        return parar(proy, a.ya)
    return seguir(proy)


if __name__ == "__main__":
    sys.exit(main())
