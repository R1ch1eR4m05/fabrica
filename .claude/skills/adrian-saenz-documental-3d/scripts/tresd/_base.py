"""Lo común a las herramientas 3D de la skill que corren FUERA de Blender (con el Python de la skill).

Dos carpetas, y cada cosa en la suya:

  <SKILL_DIR>/scripts/tresd/      las herramientas (este archivo y sus vecinos): no se copian ni se tocan
  <PROYECTO>/tresd/               lo de ESTE vídeo: la caja 3D (lib/), su escenario, sus familias, sus texturas,
                                  sus encargos, sus pruebas y sus renders. La crea `iniciar.py`.

Todas las herramientas reciben `--proyecto <PROYECTO>`. Ninguna lleva rutas fijas: Blender se busca en la carpeta
propia de la skill (donde lo deja `blender.py --instalar`), ffmpeg es el que apuntó el preparador de la skill y los
fotogramas por segundo son los del montaje.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent          # <SKILL_DIR>/scripts/tresd
SCRIPTS = AQUI.parent                           # <SKILL_DIR>/scripts
PLANTILLA = AQUI / "plantilla"
BLENDER_VERSION = "5.2.4"                       # la caja 3D está escrita y probada con esta
BLENDER_SERIE = "5.2"


def skill():
    """El `comun.py` de la skill (carpeta propia, ffmpeg, instalación), cargado con otro nombre: dentro de Blender,
    `comun` es la caja 3D del proyecto, y no deben confundirse."""
    if "comun_skill" not in sys.modules:
        spec = importlib.util.spec_from_file_location("comun_skill", SCRIPTS / "comun.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["comun_skill"] = mod
        spec.loader.exec_module(mod)
    return sys.modules["comun_skill"]


def utf8() -> None:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass


def lee(ruta, defecto=None):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def escribe(ruta, datos, sangria: int | None = 1) -> None:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=sangria), encoding="utf-8")


def proyecto(ruta: str, con_tresd: bool = True) -> Path:
    """La carpeta del proyecto, comprobada. Con `con_tresd`, exige que `iniciar.py` ya haya pasado por ella."""
    proy = Path(ruta).expanduser().resolve()
    if not proy.is_dir():
        raise SystemExit(f"No existe la carpeta del proyecto: {proy}")
    if con_tresd and not (proy / "tresd" / "lib" / "comun.py").exists():
        raise SystemExit(f"{proy} no tiene todavía su carpeta 3D: lanza antes `iniciar.py --proyecto \"{proy}\"`.")
    return proy


def sin_comodines(texto: str) -> list[str]:
    return [x.strip() for x in str(texto or "").split(",") if x.strip()]


def fps(proy: Path) -> int:
    """Los fotogramas por segundo del vídeo: los del montaje; si aún no hay montaje, los de tresd/mundo.json; si no, 24."""
    for ruta, camino in ((proy / "tresd" / "original" / "montaje.json", ("video", "fps")),
                         (proy / "montaje" / "montaje.json", ("video", "fps")),
                         (proy / "tresd" / "mundo.json", ("fps",))):
        d = lee(ruta)
        try:
            for k in camino:
                d = d[k]
            if d:
                return int(float(d))
        except (KeyError, TypeError, ValueError):
            continue
    return 24


def sustituido(montaje: dict) -> bool:
    """¿Lleva ya este montaje.json planos cambiados por su clip 3D? (los marca `sustituye.py`)."""
    return any(p.get("_3d") or p.get("_cambiado") for c in montaje.get("capitulos", []) for p in c.get("planos", []))


def montaje_original(proy: Path) -> dict:
    """El montaje SIN sustituir. Si `montaje/montaje.json` está limpio, es ese (y se guarda su foto en tresd/original/
    junto a eventos.json y plan.txt, porque `sustituye.py` lo va a cambiar); si ya está sustituido, la foto guardada."""
    vivo = proy / "montaje" / "montaje.json"
    foto = proy / "tresd" / "original"
    m = lee(vivo)
    if m and not sustituido(m):
        foto.mkdir(parents=True, exist_ok=True)
        # eventos.json (los sonidos que cada gráfico plano ponía solo) lo escribe construir.py al montar HyperFrames: si es
        # más viejo que el montaje, es de otro montaje (quizá del ya sustituido) y se rehace antes de guardarlo
        eventos = proy / "montaje" / "eventos.json"
        if not eventos.exists() or eventos.stat().st_mtime < vivo.stat().st_mtime:
            r = subprocess.run([sys.executable, str(SCRIPTS / "construir.py"), "--montaje", str(vivo)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=skill().entorno_con_herramientas())
            if r.returncode != 0:
                print("AVISO: no he podido rehacer montaje/eventos.json (los sonidos del montaje original):",
                      (r.stderr or r.stdout or "").strip()[-300:], file=sys.stderr)
        for origen in (vivo, eventos, proy / "plan.txt"):
            if origen.exists():
                shutil.copyfile(origen, foto / origen.name)
        return m
    guardado = lee(foto / "montaje.json")
    if guardado:
        return guardado
    if m is None:
        raise SystemExit("Falta montaje/montaje.json: lanza antes `plan.py montar`.")
    raise SystemExit("montaje.json ya está sustituido y no hay foto del original en tresd/original/: "
                     "lanza `plan.py montar` y vuelve a empezar por `encargos.py`.")


def entorno(proy: Path | None = None) -> dict:
    """El entorno de los subprocesos: ffmpeg y node de la skill delante en el PATH, UTF-8, y lo que la caja 3D lee de
    variables (el Python con Pillow para pintar texturas, el ffmpeg para sacar fotogramas de los clips)."""
    env = skill().entorno_con_herramientas()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PY_SISTEMA"] = sys.executable
    env["FFMPEG"] = ffmpeg()
    env["DOCUMENTAL_PERFIL_3D"] = perfil()
    if proy is not None:
        env["TRESD_PROYECTO"] = str(proy)
    return env


def ffmpeg() -> str:
    return skill().ejecutable("ffmpeg") or "ffmpeg"


# ───────────────────────────── perfiles de render ─────────────────────────────
# Dónde se renderiza. Lo elige `blender.py --perfil …` y queda en instalacion.json. Un vídeo se renderiza ENTERO con un
# mismo perfil: cambian las muestras y las sombras, y dos planos seguidos de perfiles distintos se notarían.
PERFILES = {
    "normal": {"descripcion": "lo de siempre: la caja 3D tal cual", "codificador": "libx264"},
    "local-seguro": {"descripcion": "portátil con 8 GB (Quadro RTX 4000 Max-Q y parecidas): muestras 32-64, sombras y "
                                    "volumen con menos memoria, vídeo con NVENC",
                     "muestras_min": 32, "muestras_max": 64, "shadow_pool_size": "512", "volumetric_tile_size": "16",
                     "volumetric_samples_max": 32, "codificador": "h264_nvenc"},
    "nube-ultra": {"descripcion": "Linux sin pantalla en una GPU rentada (RTX 4090/5090): más muestras y más memoria de sombras",
                   "muestras_min": 64, "muestras_max": 128, "shadow_pool_size": "2048", "volumetric_samples_min": 64,
                   "codificador": "libx264"},
}


def perfil() -> str:
    nombre = os.environ.get("DOCUMENTAL_PERFIL_3D") or (skill().leer_instalacion() or {}).get("perfil_3d") or "normal"
    return nombre if nombre in PERFILES else "normal"


def opciones_blender() -> list[str]:
    """Lo que se añade a la línea de Blender: el backend de GPU que funcionó en `blender.py --probar-gpu`."""
    backend = (skill().leer_instalacion() or {}).get("blender_gpu_backend")
    return ["--gpu-backend", backend] if backend in ("opengl", "vulkan", "metal") else []


_NVENC: dict = {}


def hay_nvenc() -> bool:
    if "ok" not in _NVENC:
        try:
            r = subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.1",
                                "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True, text=True, timeout=60)
            _NVENC["ok"] = r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            _NVENC["ok"] = False
    return _NVENC["ok"]


def codec_video(crf: int | str, preset: str = "slow") -> list[str]:
    """Los argumentos de ffmpeg para H.264. Con el perfil local-seguro y una NVIDIA que lo admita, NVENC (la Quadro RTX 4000
    no codifica AV1: siempre H.264 o HEVC); si no, libx264 como siempre."""
    if PERFILES[perfil()].get("codificador") == "h264_nvenc" and hay_nvenc():
        return ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", str(int(crf) + 1), "-b:v", "0",
                "-profile:v", "high"]
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf)]


# ───────────────────────────── la gráfica ─────────────────────────────

def grafica() -> dict:
    """¿Responde la tarjeta gráfica? → {"responde": True | False | None, "nombre", "memoria_mb", "usada_mb", "temperatura",
    "detalle"}. `None` = no se puede saber desde aquí (no hay `nvidia-smi`: una AMD, una Intel, un Mac): se sigue.
    `False` = hay `nvidia-smi` y dice que la tarjeta no está (se ha caído): NO se lanza nada hasta que el usuario
    reinicie el equipo. Es una consulta de décimas de segundo: se hace antes de cada toma."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,temperature.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return {"responde": None, "detalle": "sin nvidia-smi"}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"responde": False, "detalle": str(e)[:160]}
    linea = ((r.stdout or "").strip().splitlines() or [""])[0]
    partes = [x.strip() for x in linea.split(",")]
    if r.returncode != 0 or len(partes) < 4 or not partes[1].replace(".", "").isdigit():
        return {"responde": False, "detalle": ((r.stdout or "") + (r.stderr or "")).strip()[:160]}

    def num(x):
        try:
            return int(float(x))
        except ValueError:
            return None
    return {"responde": True, "nombre": partes[0], "memoria_mb": num(partes[1]), "usada_mb": num(partes[2]), "temperatura": num(partes[3]),
            "detalle": linea}


def cerrojo() -> Path:
    """El cerrojo de la gráfica: UNO para todo el ordenador (todos los proyectos y todas las sesiones)."""
    return skill().HOME / "grafica.cerrojo"


# ───────────────────────────── Blender ─────────────────────────────

def _candidatos_blender() -> list[Path]:
    """Dónde puede estar Blender, de lo más fiable a lo menos: el que apuntó `blender.py --instalar`, la copia portátil
    de la carpeta propia de la skill y, al final, uno instalado en el sistema."""
    c = skill()
    cands: list[Path] = []
    apuntado = (c.leer_instalacion() or {}).get("blender")
    if apuntado:
        cands.append(Path(apuntado))
    herr = c.HOME / "herramientas"
    if herr.is_dir():
        for patron in ("blender-*/blender.exe", "blender-*/blender", "blender-*/Blender.app/Contents/MacOS/Blender"):
            cands += sorted(herr.glob(patron), reverse=True)
    en_path = shutil.which("blender")
    if en_path:
        cands.append(Path(en_path))
    if c.ES_MAC:
        cands.append(Path("/Applications/Blender.app/Contents/MacOS/Blender"))
    elif c.ES_WINDOWS:
        for raiz in (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432")):
            if raiz:
                cands += sorted((Path(raiz) / "Blender Foundation").glob("Blender */blender.exe"), reverse=True)
    return cands


def version_blender(ruta: str | Path) -> str | None:
    """«5.2.4», o None si ese ejecutable no contesta. La copia portátil lleva la versión en el nombre de su carpeta
    (blender-5.2.4-windows-x64): ahí no hace falta arrancarla para saberla."""
    m = re.search(r"blender-(\d+\.\d+(?:\.\d+)?)-", str(ruta).replace("\\", "/").lower())
    if m:
        return m.group(1)
    try:
        r = subprocess.run([str(ruta), "--version"], capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    for linea in (r.stdout or "").splitlines():
        partes = linea.strip().split()
        if len(partes) >= 2 and partes[0] == "Blender" and partes[1][:1].isdigit():
            return partes[1]
    return None


def blender(cualquiera: bool = False) -> str | None:
    """La ruta del Blender que usa la skill. `BLENDER=<ruta>` en el entorno manda sobre todo. Por defecto solo vale uno
    de la serie con la que está escrita la caja 3D; con `cualquiera`, el primero que exista."""
    forzado = os.environ.get("BLENDER")
    if forzado and Path(forzado).exists():
        return forzado
    vistos = set()
    for cand in _candidatos_blender():
        if not cand.exists() or str(cand) in vistos:
            continue
        vistos.add(str(cand))
        if cualquiera:
            return str(cand)
        # la copia portátil lleva la versión en el nombre de su carpeta: no hace falta arrancarla para saberla
        if f"blender-{BLENDER_SERIE}." in str(cand).replace("\\", "/").lower():
            return str(cand)
        v = version_blender(cand)
        if v and v.startswith(BLENDER_SERIE + "."):
            return str(cand)
    return None
