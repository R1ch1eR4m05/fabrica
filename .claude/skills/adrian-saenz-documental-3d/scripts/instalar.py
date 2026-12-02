"""Comprueba e instala todo lo que necesita la skill, en Windows y en Mac.

Lo normal es no llamarlo a mano sino con el preparador, que antes consigue un Python 3.10+
(el del sistema o uno propio) y después ejecuta este script con los mismos argumentos:

  Windows:  powershell -NoProfile -ExecutionPolicy Bypass -File scripts/preparar.ps1 [--comprobar]
  Mac:      bash scripts/preparar.sh [--comprobar]

  --comprobar   informe JSON de lo que hay y lo que falta; no toca nada

Todo va a la carpeta propia de la skill (HOME_SKILL, ver comun.py), sin permisos de
administrador, sin Homebrew ni winget y sin tocar el sistema:

  .venv/       entorno de Python de la skill (yt-dlp para leer vídeos de referencia; numpy para medir música y voz)
  node/        Node.js portátil (solo si el ordenador no tiene Node 22 o superior)
  ffmpeg/      FFmpeg y FFprobe portátiles (solo si el ordenador no los tiene)
  cache/npm/   HyperFrames, el motor de montaje (de npm, versión fija); su Chrome sin ventana
               lo guarda HyperFrames en su propia caché
  instalacion.json   qué node y qué ffmpeg usa la skill, y si HyperFrames ya está listo

  --con-transcriptor   añade faster-whisper (unos 250 MB con su modelo): cortes exactos a la
                       palabra. Sin él la skill los calcula por los silencios (error de 0,1-0,3 s).

Es idempotente: lo que ya está y funciona no se repite, y lo que se rompió se vuelve a instalar.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import (CACHE, ES_MAC, ES_WINDOWS, HOME, VERSION_HYPERFRAMES,  # noqa: E402
                   arquitectura, asegurar_utf8, guardar_instalacion, leer_instalacion)

PAQUETES_PY: list[str] = ["yt-dlp", "numpy", "pillow"]   # numpy: compas.py y acento.py; pillow: hojas de revision.py piezas
IMPORTS_PY = "import json, ssl, sqlite3, urllib.request, yt_dlp, numpy, PIL"
VENV = HOME / ".venv"
PY_VENV = VENV / ("Scripts/python.exe" if ES_WINDOWS else "bin/python")
NPM_CACHE = CACHE / "npm"
NODE_MINIMO = 22
NODE_MINIMO_MENOR = 0           # HyperFrames pide Node 22 o superior
DIR_NODE = HOME / "node"
DIR_FFMPEG = HOME / "ffmpeg"
EXE = ".exe" if ES_WINDOWS else ""


class Fallo(Exception):
    """Un paso que no se pudo completar; el mensaje es para el usuario."""


def paso(msg: str) -> None:
    print(f"[instalar] {msg}", flush=True)


# --------------------------------------------------------------- descargas ----

def _contextos_ssl():
    """El contexto por defecto y, si falla la verificación (el Python de python.org en Mac
    viene sin certificados), los almacenes de certificados que haya a mano."""
    yield None
    rutas = []
    for modulo in ("certifi", "pip._vendor.certifi"):
        try:
            rutas.append(__import__(modulo, fromlist=["where"]).where())
        except Exception:  # noqa: BLE001
            pass
    rutas += ["/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"]
    for ruta in rutas:
        if ruta and Path(ruta).exists():
            try:
                yield ssl.create_default_context(cafile=ruta)
            except Exception:  # noqa: BLE001
                continue


def _abrir(url: str, timeout: int = 60):
    ultimo = None
    for ctx in _contextos_ssl():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (video-negocio)"})
            return urllib.request.urlopen(req, timeout=timeout, context=ctx)
        except urllib.error.URLError as e:
            ultimo = e
            if not isinstance(getattr(e, "reason", None), ssl.SSLError):
                raise
        except ssl.SSLError as e:
            ultimo = e
    raise ultimo or Fallo(f"no se pudo abrir {url}")


def leer_url(url: str, timeout: int = 60) -> bytes:
    with _abrir(url, timeout) as r:
        return r.read()


def bajar(url: str, destino: Path, sha256: str | None = None, reintentos: int = 3) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists() and sha256 and _sha256(destino) == sha256:
        return destino
    tmp = destino.with_name(destino.name + ".parcial")
    for intento in range(reintentos):
        try:
            with _abrir(url, timeout=120) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("content-length") or 0)
                if total:
                    paso(f"  descargando {destino.name} ({total / 1e6:.0f} MB)")
                while True:
                    trozo = r.read(1 << 20)
                    if not trozo:
                        break
                    f.write(trozo)
            if sha256 and _sha256(tmp) != sha256:
                raise Fallo(f"{destino.name} llegó dañado (no coincide su huella)")
            tmp.replace(destino)
            return destino
        except Exception as e:  # noqa: BLE001
            if intento == reintentos - 1:
                if tmp.exists():
                    tmp.unlink()
                raise Fallo(f"no se pudo descargar {url}: {e}") from e
            time.sleep(3 * (intento + 1))
    return destino


def _sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def _largo(ruta: Path) -> str:
    """En Windows, la ruta con el prefijo \\\\?\\ para pasar del límite de 260 caracteres."""
    s = str(ruta.resolve())
    if ES_WINDOWS and not s.startswith("\\\\?\\"):
        return "\\\\?\\" + s
    return s


def _borrar(ruta: Path) -> None:
    if ruta.exists():
        shutil.rmtree(_largo(ruta), ignore_errors=True)


def extraer(archivo: Path, destino: Path) -> None:
    _borrar(destino)
    destino.mkdir(parents=True, exist_ok=True)
    if archivo.name.lower().endswith(".zip"):
        with zipfile.ZipFile(archivo) as z:
            # La documentación de npm no hace falta y trae las rutas más largas.
            miembros = [m for m in z.namelist() if not re.search(r"/node_modules/npm/(docs|man)/", m)]
            z.extractall(_largo(destino), members=miembros)
        return
    tar = shutil.which("tar")
    if tar and not ES_WINDOWS:
        subprocess.run([tar, "-xf", str(archivo), "-C", str(destino)], check=True)   # conserva enlaces y permisos
        return
    with tarfile.open(archivo) as t:
        if hasattr(tarfile, "data_filter"):
            t.extractall(destino, filter="data")
        else:
            t.extractall(destino)


def _ejecutable(ruta: Path) -> None:
    if not ES_WINDOWS and ruta.exists():
        ruta.chmod(ruta.stat().st_mode | 0o755)


def _mover(origen: Path, destino: Path) -> None:
    _borrar(destino)
    shutil.move(_largo(origen), _largo(destino))


# ----------------------------------------------------------------- versiones ----

def _correr(cmd: list[str], timeout: int = 60) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return r.returncode == 0, (r.stdout or r.stderr or "").strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def _misma_ruta(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _primera_linea(cmd: list[str]) -> str | None:
    ok, salida = _correr(cmd)
    return salida.splitlines()[0] if ok and salida else None


# ---------------------------------------------------------------------- node ----

def _candidatos_node() -> list[str]:
    exe = "node" + EXE
    rutas = [str(DIR_NODE / exe), str(DIR_NODE / "bin" / exe)]
    rutas += [p for p in (shutil.which("node"),) if p]
    casa = Path.home()
    if ES_WINDOWS:
        local = os.environ.get("LOCALAPPDATA", "")
        rutas += [rf"C:\Program Files\nodejs\{exe}", rf"{local}\Programs\nodejs\{exe}",
                  rf"{local}\Microsoft\WinGet\Links\{exe}"]
        rutas += sorted(glob.glob(os.path.join(os.environ.get("APPDATA", ""), "nvm", "v*", exe)), reverse=True)
    else:
        rutas += ["/opt/homebrew/bin/node", "/usr/local/bin/node", str(casa / ".volta/bin/node")]
        rutas += sorted(glob.glob(str(casa / ".nvm/versions/node/v*/bin/node")), reverse=True)
        rutas += sorted(glob.glob(str(casa / ".local/share/fnm/node-versions/v*/installation/bin/node")), reverse=True)
        rutas += ["/usr/bin/node"]
    vistos, out = set(), []
    for r in rutas:
        if r and r not in vistos and Path(r).exists():
            vistos.add(r)
            out.append(r)
    return out


def _version_node(ruta: str) -> int:
    v = _primera_linea([ruta, "--version"]) or ""
    m = re.match(r"v(\d+)\.", v)
    return int(m.group(1)) if m else 0


def _npx_de(node: str) -> str | None:
    carpeta = Path(node).parent
    for nombre in (["npx.cmd", "npx.exe"] if ES_WINDOWS else ["npx"]):
        if (carpeta / nombre).exists():
            return str(carpeta / nombre)
    return None


def buscar_node() -> tuple[str | None, int]:
    """El primer Node >= 22 que funcione y tenga npx al lado; si no, (None, la mayor versión vista)."""
    mejor = 0
    for ruta in _candidatos_node():
        mayor = _version_node(ruta)
        mejor = max(mejor, mayor)
        if mayor >= NODE_MINIMO and _npx_de(ruta):
            return ruta, mayor
    return None, mejor


def instalar_node_portable() -> str:
    arq = arquitectura()
    if ES_WINDOWS:
        plataforma, extension = f"win-{arq}", ".zip"
    elif ES_MAC:
        plataforma, extension = f"darwin-{arq}", ".tar.gz"
    else:
        plataforma, extension = f"linux-{arq}", ".tar.gz"
    errores = []
    # Node 24 necesita macOS 13.5; Node 22 vale desde macOS 11: si el 24 no arranca, se prueba el 22.
    for rama in ("latest-v24.x", "latest-v22.x"):
        base = f"https://nodejs.org/dist/{rama}/"
        try:
            sumas = leer_url(base + "SHASUMS256.txt").decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            errores.append(f"{rama}: {e}")
            continue
        m = re.search(rf"^([0-9a-f]{{64}})\s+(node-v[\d.]+-{re.escape(plataforma)}{re.escape(extension)})$", sumas, re.M)
        if not m:
            errores.append(f"{rama}: no hay paquete para {plataforma}")
            continue
        sha, nombre = m.groups()
        paso(f"descargando Node.js portátil ({nombre})")
        tmp = HOME / "node.tmp"
        try:
            archivo = bajar(base + nombre, CACHE / "descargas" / nombre, sha256=sha)
            extraer(archivo, tmp)
            carpetas = [c for c in tmp.iterdir() if c.is_dir() and c.name.startswith("node-v")]
            if not carpetas:
                raise Fallo("el paquete de Node.js no tiene el formato esperado")
            _mover(carpetas[0], DIR_NODE)
            archivo.unlink(missing_ok=True)
        except Exception as e:  # noqa: BLE001
            errores.append(f"{rama}: {e}")
            continue
        finally:
            _borrar(tmp)
        node = DIR_NODE / ("node.exe" if ES_WINDOWS else "bin/node")
        _ejecutable(node)
        if _version_node(str(node)) >= NODE_MINIMO and _npx_de(str(node)):
            return str(node)
        errores.append(f"{rama}: se descargó pero no arranca en este ordenador")
        _borrar(DIR_NODE)
    raise Fallo("no se pudo dejar Node.js funcionando (" + " | ".join(errores)[-500:] + ")")


# -------------------------------------------------------------------- ffmpeg ----

def _funciona(ruta: str | Path | None) -> bool:
    return bool(ruta) and Path(ruta).exists() and _primera_linea([str(ruta), "-version"]) is not None


def _ffmpeg_completo(ruta: str | Path) -> bool:
    """HyperFrames hace el MP4 con libx264 y aac: un FFmpeg sin ellos daría un vídeo peor o ninguno."""
    ok, salida = _correr([str(ruta), "-hide_banner", "-encoders"])
    return ok and re.search(r"\blibx264\b", salida) is not None and re.search(r"\baac\b", salida) is not None


def _candidatos_ffmpeg() -> list[str]:
    exe = "ffmpeg" + EXE
    rutas = [str(DIR_FFMPEG / exe)]
    rutas += [p for p in (shutil.which("ffmpeg"),) if p]
    if ES_WINDOWS:
        local = os.environ.get("LOCALAPPDATA", "")
        rutas += [rf"{local}\Microsoft\WinGet\Links\{exe}"]
        rutas += glob.glob(rf"{local}\Microsoft\WinGet\Packages\*FFmpeg*\*\bin\{exe}")
        rutas += [r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"]
    else:
        rutas += ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"]
    vistos, out = set(), []
    for r in rutas:
        if r and r not in vistos and Path(r).exists():
            vistos.add(r)
            out.append(r)
    return out


def buscar_ffmpeg() -> tuple[str | None, str | None]:
    """ffmpeg y ffprobe que funcionen (HyperFrames necesita los dos)."""
    probe_suelto = shutil.which("ffprobe")
    for ff in _candidatos_ffmpeg():
        if not _funciona(ff):
            continue
        if not _ffmpeg_completo(ff):
            paso(f"el FFmpeg de {ff} no trae H.264 (libx264) o AAC: no lo uso")
            continue
        hermano = Path(ff).with_name("ffprobe" + EXE)
        for fp in (hermano, probe_suelto):
            if fp and _funciona(fp):
                return ff, str(fp)
    return None, None


def _fuentes_ffmpeg() -> list[list[str]]:
    """Cada fuente es una lista de zips que juntos traen ffmpeg y ffprobe."""
    zb = "https://github.com/zackees/ffmpeg_bins/raw/main/v8.0/"   # los binarios del paquete static-ffmpeg
    arq = arquitectura()
    if ES_WINDOWS:
        return [[zb + "win32.zip"], ["https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"]]
    if ES_MAC:
        # Primero los estáticos de martin-riedl.de (no dependen de Homebrew); después los de zackees.
        mr = f"https://ffmpeg.martin-riedl.de/redirect/latest/macos/{'arm64' if arq == 'arm64' else 'amd64'}/release/"
        return [[mr + "ffmpeg.zip", mr + "ffprobe.zip"], [zb + ("darwin_arm64.zip" if arq == "arm64" else "darwin.zip")]]
    return [[zb + ("linux_arm64.zip" if arq == "arm64" else "linux.zip")]]


def instalar_ffmpeg_portable() -> tuple[str, str]:
    errores = []
    for n, fuente in enumerate(_fuentes_ffmpeg(), start=1):
        tmp = HOME / "ffmpeg.tmp"
        try:
            paso("descargando FFmpeg portátil" + (" (otra fuente)" if n > 1 else ""))
            _borrar(tmp)
            for k, url in enumerate(fuente):
                archivo = bajar(url, CACHE / "descargas" / f"ffmpeg-{n}-{k}.zip")
                extraer(archivo, tmp / str(k))
                archivo.unlink(missing_ok=True)
            encontrados = {}
            for nombre in ("ffmpeg", "ffprobe"):
                hallados = [p for p in tmp.rglob(nombre + EXE) if p.is_file()]
                if hallados:
                    encontrados[nombre] = hallados[0]
            if len(encontrados) < 2:
                raise Fallo("el paquete no trae ffmpeg y ffprobe")
            _borrar(DIR_FFMPEG)
            DIR_FFMPEG.mkdir(parents=True, exist_ok=True)
            for nombre, ruta in encontrados.items():
                for hermano in ruta.parent.iterdir():          # con sus DLL, si las hubiera
                    if hermano.is_file() and not (DIR_FFMPEG / hermano.name).exists():
                        shutil.copy2(hermano, DIR_FFMPEG / hermano.name)
            ff, fp = DIR_FFMPEG / ("ffmpeg" + EXE), DIR_FFMPEG / ("ffprobe" + EXE)
            _ejecutable(ff)
            _ejecutable(fp)
            if _funciona(ff) and _funciona(fp) and _ffmpeg_completo(ff):
                return str(ff), str(fp)
            raise Fallo("FFmpeg se descargó pero no arranca en este ordenador")
        except Exception as e:  # noqa: BLE001
            errores.append(str(e))
        finally:
            _borrar(tmp)
    raise Fallo("no se pudo instalar FFmpeg: " + " | ".join(errores)[-600:])


# -------------------------------------------------------------------- python ----

def venv_sano() -> bool:
    return PY_VENV.exists() and _correr([str(PY_VENV), "-c", IMPORTS_PY], timeout=120)[0]


def _uv() -> str | None:
    propio = HOME / "bin" / ("uv.exe" if ES_WINDOWS else "uv")
    return str(propio) if propio.exists() else shutil.which("uv")


def crear_venv() -> None:
    if venv_sano():
        return
    # En Mac el python del entorno es un enlace: si su Python se borró, el enlace queda roto
    # (PY_VENV.exists() da False) y venv no lo rehace; por eso se mira la carpeta entera.
    if (VENV.exists() or PY_VENV.is_symlink()) and not _correr([str(PY_VENV), "-c", "import sys"])[0]:
        paso("el entorno de Python anterior ya no funciona (¿se actualizó Python?): lo rehago")
        _borrar(VENV)
        if PY_VENV.is_symlink():
            PY_VENV.unlink()
    if not PY_VENV.exists():
        paso(f"creando el entorno de Python de la skill en {VENV}")
        r = subprocess.run([sys.executable, "-m", "venv", str(VENV)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        # Los Python de uv (y algunos de Linux) no traen pip para el entorno: el venv queda creado
        # sin pip y los paquetes se instalan con uv o con get-pip.
        if not PY_VENV.exists():
            raise Fallo("no se pudo crear el entorno de Python: " + (r.stderr or r.stdout)[-800:])
    paso("preparando el entorno de Python de la skill")
    env = os.environ.copy()
    env["UV_CACHE_DIR"] = str(CACHE / "uv")
    if not PAQUETES_PY:
        return
    con_pip = _correr([str(PY_VENV), "-m", "pip", "--version"])[0]
    uv = _uv()
    if not con_pip and not uv:
        paso("  el entorno no trae pip: lo instalo")
        getpip = CACHE / "get-pip.py"
        getpip.parent.mkdir(parents=True, exist_ok=True)
        getpip.write_bytes(leer_url("https://bootstrap.pypa.io/get-pip.py"))
        r = subprocess.run([str(PY_VENV), str(getpip), "--no-warn-script-location"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=900)
        con_pip = r.returncode == 0
        if not con_pip:
            raise Fallo("no se pudo instalar pip en el entorno:\n" + (r.stderr or r.stdout)[-800:])
    if con_pip:
        cmd = [str(PY_VENV), "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
               "--prefer-binary", "--retries", "5", "--timeout", "60", "--upgrade", *PAQUETES_PY]
    else:
        cmd = [uv, "pip", "install", "--python", str(PY_VENV), "--upgrade", *PAQUETES_PY]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=1800, env=env)
    if r.returncode != 0 or not venv_sano():
        raise Fallo("no se pudieron instalar los paquetes de Python:\n" + (r.stderr or r.stdout)[-1500:])



# --------------------------------------------------------------- hyperframes ----

def _entorno(node: str) -> dict:
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(Path(node).parent), env.get("PATH", "")])
    env.update({"npm_config_cache": str(NPM_CACHE), "npm_config_update_notifier": "false",
                "npm_config_fund": "false", "npm_config_audit": "false",
                "HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_SKIP_SKILLS": "1", "DO_NOT_TRACK": "1"})
    return env


def hyperframes_listo() -> bool:
    inst = leer_instalacion()
    return inst.get("hyperframes") == VERSION_HYPERFRAMES and bool(inst.get("chrome")) and Path(inst["chrome"]).exists()


def preparar_hyperframes(node: str) -> str:
    """Baja HyperFrames (a la caché de npm de la skill) y su Chrome sin ventana. Devuelve la ruta de Chrome."""
    npx = _npx_de(node)
    if not npx:
        raise Fallo("Node.js está, pero no encuentro npx a su lado")
    paso(f"descargando HyperFrames {VERSION_HYPERFRAMES}, el motor de montaje, y su navegador (la primera vez tarda unos minutos)")
    base = [npx, "--yes", f"hyperframes@{VERSION_HYPERFRAMES}", "browser"]
    try:
        r = subprocess.run(base + ["ensure"], env=_entorno(node), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=2400)
        if r.returncode != 0:
            raise Fallo("no se pudo preparar HyperFrames:\n" + (r.stderr or r.stdout)[-1500:])
        r = subprocess.run(base + ["path"], env=_entorno(node), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired as e:
        raise Fallo("la descarga de HyperFrames tardó demasiado (¿conexión lenta?). Vuelve a lanzar la instalación.") from e
    rutas = [x.strip() for x in (r.stdout or "").splitlines() if x.strip() and Path(x.strip()).exists()]
    if not rutas:
        raise Fallo("HyperFrames se instaló pero no encuentro su navegador:\n" + (r.stdout or r.stderr)[-800:])
    return rutas[-1]


def transcriptor_listo() -> bool:
    return PY_VENV.exists() and _correr([str(PY_VENV), "-c", "import faster_whisper"], timeout=120)[0]


def instalar_transcriptor() -> bool:
    """faster-whisper en el entorno de la skill. Si no se puede, la skill sigue funcionando sin él."""
    if transcriptor_listo():
        return True
    paso("añadiendo el transcriptor (faster-whisper) para cortar exacto a la palabra")
    uv = _uv()
    if _correr([str(PY_VENV), "-m", "pip", "--version"])[0]:
        cmd = [str(PY_VENV), "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--prefer-binary", "faster-whisper"]
    elif uv:
        cmd = [uv, "pip", "install", "--python", str(PY_VENV), "faster-whisper"]
    else:
        return False
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    if r.returncode != 0 or not transcriptor_listo():
        paso("  no se pudo instalar el transcriptor; la skill calculará los cortes por los silencios")
        return False
    return True


# -------------------------------------------------------------- comprobación ----

def _node_vale(node: str | None) -> bool:
    if not node:
        return False
    v = _primera_linea([node, "--version"]) or ""
    m = re.match(r"v(\d+)\.(\d+)", v)
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (NODE_MINIMO, NODE_MINIMO_MENOR)


def comprobar() -> dict:
    inst = leer_instalacion()
    node, mayor = buscar_node()
    if node and not _node_vale(node):
        node = None
    ffmpeg, ffprobe = buscar_ffmpeg()
    faltan = []
    if sys.version_info < (3, 10):
        faltan.append("python>=3.10")
    if not venv_sano():
        faltan.append("entorno-python")
    if not node:
        faltan.append("node>=22")
    if not (ffmpeg and ffprobe):
        faltan.append("ffmpeg")
    if not hyperframes_listo():
        faltan.append("hyperframes")
    return {
        "listo": not faltan,
        "faltan": faltan,
        "python_skill": str(PY_VENV),
        "home": str(HOME),
        "node": node, "node_version": mayor,
        "ffmpeg": ffmpeg, "ffprobe": ffprobe,
        "hyperframes": VERSION_HYPERFRAMES if hyperframes_listo() else None,
        "chrome": inst.get("chrome"),
        "transcriptor": transcriptor_listo(),
        "sistema_operativo": "windows" if ES_WINDOWS else ("mac" if ES_MAC else "linux"),
        "arquitectura": arquitectura(),
    }


# ---------------------------------------------------------------- instalación ----

def instalar(forzar_portable: bool, con_transcriptor: bool = False) -> int:
    if sys.version_info < (3, 10):
        paso("hace falta Python 3.10 o superior: lanza la instalación con preparar.ps1 (Windows) "
             "o preparar.sh (Mac), que lo consiguen solos")
        return 2
    try:
        crear_venv()

        node, mayor = (None, 0) if forzar_portable else buscar_node()
        if node and not _node_vale(node):
            paso(f"este ordenador tiene Node.js {mayor}, pero HyperFrames pide 22 o superior: uso uno portátil")
            node = None
        if not node:
            node = instalar_node_portable()

        ffmpeg, ffprobe = (None, None) if forzar_portable else buscar_ffmpeg()
        if not (ffmpeg and ffprobe):
            ffmpeg, ffprobe = instalar_ffmpeg_portable()

        inst = leer_instalacion()
        inst.update({"node": node, "dir_node": str(Path(node).parent),
                     "ffmpeg": ffmpeg, "dir_ffmpeg": str(Path(ffmpeg).parent),
                     "ffprobe": ffprobe, "dir_ffprobe": str(Path(ffprobe).parent)})
        guardar_instalacion(inst)

        if not hyperframes_listo():
            inst["chrome"] = preparar_hyperframes(node)
            inst["hyperframes"] = VERSION_HYPERFRAMES
            guardar_instalacion(inst)
        if con_transcriptor:
            instalar_transcriptor()
    except Fallo as e:
        paso(f"ERROR: {e}")
        print(json.dumps({"listo": False, "error": str(e)[-2000:]}, ensure_ascii=False, indent=2))
        return 1
    paso("todo listo")
    print(json.dumps(comprobar(), ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--comprobar", action="store_true", help="solo informa, en JSON")
    ap.add_argument("--portable", action="store_true",
                    help="usa Node.js y FFmpeg portátiles aunque el ordenador ya tenga los suyos (pruebas)")
    ap.add_argument("--con-transcriptor", action="store_true", help="añade faster-whisper para cortes exactos a la palabra")
    args = ap.parse_args()
    if args.comprobar:
        print(json.dumps(comprobar(), ensure_ascii=False, indent=2))
        return 0
    return instalar(args.portable, args.con_transcriptor)


if __name__ == "__main__":
    raise SystemExit(main())
