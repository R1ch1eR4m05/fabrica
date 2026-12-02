"""Utilidades compartidas por los scripts de la skill adrian-saenz-documental.

Todo lo que la skill instala o guarda vive en una carpeta propia del usuario
(HOME_SKILL), nunca dentro de la skill ni del proyecto:

  Windows: %LOCALAPPDATA%/adrian-saenz-documental
  macOS:   ~/Library/Application Support/adrian-saenz-documental
  Linux:   ~/.local/share/adrian-saenz-documental

Ahí van el entorno de Python (.venv), Node.js y FFmpeg portátiles si el ordenador no los
tenía, la caché de npm (HyperFrames se baja ahí la primera vez) e instalacion.json (qué node
y qué ffmpeg usa la skill).

Solo usa la biblioteca estándar de Python.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

NOMBRE = "adrian-saenz-documental"
VERSION_HYPERFRAMES = "0.9.56"
FPS = 24

SKILL_DIR = Path(__file__).resolve().parent.parent
ES_WINDOWS = platform.system() == "Windows"
ES_MAC = platform.system() == "Darwin"
EXE = ".exe" if ES_WINDOWS else ""


def home_skill() -> Path:
    override = os.environ.get("DOCUMENTAL_HOME")
    if override:
        base = Path(override)
    elif ES_WINDOWS:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / NOMBRE
    elif ES_MAC:
        base = Path.home() / "Library" / "Application Support" / NOMBRE
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / NOMBRE
    base.mkdir(parents=True, exist_ok=True)
    return base


HOME = home_skill()
ARCHIVO_INSTALACION = HOME / "instalacion.json"
CACHE = HOME / "cache"


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def asegurar_utf8() -> None:
    for flujo in (sys.stdout, sys.stderr):
        reconfigurar = getattr(flujo, "reconfigure", None)
        if reconfigurar:
            try:
                reconfigurar(encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass


# ------------------------------------------------------------ instalación ----

def leer_json(ruta: Path, defecto=None):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return defecto


def escribir_json(ruta: Path, datos) -> None:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def leer_instalacion() -> dict:
    return leer_json(ARCHIVO_INSTALACION, {}) or {}


def guardar_instalacion(datos: dict) -> None:
    escribir_json(ARCHIVO_INSTALACION, datos)


def entorno_con_herramientas() -> dict:
    """Entorno para subprocesos con el node y el ffmpeg de la skill delante en el PATH."""
    env = os.environ.copy()
    inst = leer_instalacion()
    extra = []
    for k in ("dir_node", "dir_ffmpeg", "dir_ffprobe"):
        if inst.get(k) and str(inst[k]) not in extra:
            extra.append(str(inst[k]))
    if extra:
        env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    env.setdefault("PYTHONIOENCODING", "utf-8")
    # Caché de npm propia: no toca la del usuario ni sus permisos.
    env.setdefault("npm_config_cache", str(CACHE / "npm"))
    env.setdefault("npm_config_update_notifier", "false")
    env.setdefault("npm_config_fund", "false")
    env.setdefault("npm_config_audit", "false")
    # HyperFrames: sin estadísticas de uso ni comprobación de skills.
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["HYPERFRAMES_SKIP_SKILLS"] = "1"
    env["DO_NOT_TRACK"] = "1"
    return env


def ejecutable(nombre: str) -> str | None:
    """La ruta de una herramienta: la que apuntó el instalador o la del PATH."""
    inst = leer_instalacion()
    if nombre in ("node", "ffmpeg", "ffprobe") and inst.get(nombre) and Path(inst[nombre]).exists():
        return inst[nombre]
    return shutil.which(nombre, path=entorno_con_herramientas().get("PATH"))


def correr(cmd: list[str], cwd: Path | None = None, timeout: int | None = None,
           entrada: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=str(cwd) if cwd else None, env=entorno_con_herramientas(),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, input=entrada,
    )


def arquitectura() -> str:
    """x64 o arm64 de verdad (en un Mac con Apple Silicon, aunque Python vaya por Rosetta)."""
    if ES_WINDOWS:
        a = (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE") or "").upper()
        return "arm64" if a == "ARM64" else "x64"
    if ES_MAC:
        try:
            r = subprocess.run(["/usr/sbin/sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True, timeout=10)
            if r.stdout.strip() == "1":
                return "arm64"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"


# -------------------------------------------------------------------- red ----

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


def abrir_url(url: str, timeout: int = 60, datos: bytes | None = None, metodo: str | None = None,
              cabeceras: dict | None = None):
    ultimo = None
    for ctx in _contextos_ssl():
        try:
            req = urllib.request.Request(url, data=datos, method=metodo,
                                         headers={"User-Agent": "Mozilla/5.0 (documental)", **(cabeceras or {})})
            return urllib.request.urlopen(req, timeout=timeout, context=ctx)
        except urllib.error.URLError as e:
            ultimo = e
            if not isinstance(getattr(e, "reason", None), ssl.SSLError):
                raise
        except ssl.SSLError as e:
            ultimo = e
    raise ultimo or OSError(f"no se pudo abrir {url}")


def descargar(url: str, destino: Path, timeout: int = 120, reintentos: int = 3) -> bool:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".parcial")
    for intento in range(reintentos):
        try:
            with abrir_url(url, timeout) as r, open(tmp, "wb") as f:
                while True:
                    trozo = r.read(1 << 20)
                    if not trozo:
                        break
                    f.write(trozo)
            tmp.replace(destino)
            return True
        except Exception as e:  # noqa: BLE001
            if intento == reintentos - 1:
                log(f"  no se pudo descargar {url[:90]}…: {e}")
            time.sleep(1.5 * (intento + 1))
    if tmp.exists():
        tmp.unlink()
    return False


# ------------------------------------------------------------------ vídeo ----

def duracion(ruta: Path) -> float:
    """Duración en segundos de un audio o vídeo (ffprobe)."""
    fp = ejecutable("ffprobe") or "ffprobe"
    r = correr([fp, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ruta)], timeout=60)
    try:
        return float((r.stdout or "0").strip().splitlines()[0])
    except (ValueError, IndexError):
        return 0.0


def ffmpeg(*args: str, timeout: int = 1800) -> None:
    ff = ejecutable("ffmpeg") or "ffmpeg"
    r = correr([ff, "-hide_banner", "-loglevel", "error", "-y", *args], timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falló: " + (r.stderr or r.stdout or "")[-1500:])
