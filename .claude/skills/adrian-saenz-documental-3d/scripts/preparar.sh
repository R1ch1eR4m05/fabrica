#!/bin/sh
# Prepara la skill en Mac (y Linux).
#
#   bash preparar.sh [--comprobar]
#
# Busca un Python 3.10-3.13 (Homebrew, python.org, pyenv...). Si el ordenador no tiene ninguno,
# descarga uno propio para la skill con uv (sin permisos de administrador, sin Homebrew y sin
# las herramientas de desarrollo de Apple) dentro de su carpeta, y ejecuta instalar.py con los
# mismos argumentos. Con --comprobar no descarga nada: solo informa.

DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALAR="$DIR/instalar.py"
SISTEMA="$(uname -s)"
if [ -n "${DOCUMENTAL_HOME:-}" ]; then
  HOME_SKILL="$DOCUMENTAL_HOME"
elif [ "$SISTEMA" = "Darwin" ]; then
  HOME_SKILL="$HOME/Library/Application Support/adrian-saenz-documental"
else
  HOME_SKILL="${XDG_DATA_HOME:-$HOME/.local/share}/adrian-saenz-documental"
fi
mkdir -p "$HOME_SKILL"
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1

UV_VERSION=0.12.22   # versión probada de uv (las opciones --no-bin y --system existen en ella)
COMPROBAR=0
for a in "$@"; do [ "$a" = "--comprobar" ] && COMPROBAR=1; done

python_vale() {
  # Vale si es 3.10-3.13 y tiene venv y ensurepip.
  [ -n "$1" ] && [ -x "$1" ] || return 1
  "$1" -c 'import sys, venv, ensurepip; v = sys.version_info[:2]; sys.exit(0 if (3, 10) <= v <= (3, 13) else 1)' >/dev/null 2>&1
}

buscar_python() {
  if python_vale "$HOME_SKILL/.venv/bin/python"; then echo "$HOME_SKILL/.venv/bin/python"; return 0; fi
  if [ "${DOCUMENTAL_FORZAR_UV:-0}" != "1" ]; then
    for v in 3.13 3.12 3.11 3.10; do
      for c in "/opt/homebrew/bin/python$v" "/usr/local/bin/python$v" \
               "/Library/Frameworks/Python.framework/Versions/$v/bin/python$v" \
               "$(command -v "python$v" 2>/dev/null)"; do
        if python_vale "$c"; then echo "$c"; return 0; fi
      done
    done
    for n in python3 python; do
      c="$(command -v "$n" 2>/dev/null)"
      # En Mac, /usr/bin/python3 es el de las herramientas de Apple (3.9, y si no están instaladas
      # abre una ventana para instalarlas): no se toca.
      if [ "$SISTEMA" = "Darwin" ] && [ "${c#/usr/bin/}" != "$c" ]; then continue; fi
      if python_vale "$c"; then echo "$c"; return 0; fi
    done
  fi
  for c in "$HOME_SKILL"/python/cpython-3.12*/bin/python3.12; do
    if python_vale "$c"; then echo "$c"; return 0; fi
  done
  return 1
}

python_propio() {
  # Descarga uv (un único ejecutable) y con él un Python 3.12 para la skill.
  UV="$HOME_SKILL/bin/uv"
  if [ ! -x "$UV" ]; then
    echo "[preparar] este ordenador no tiene un Python que valga: descargo uno propio para la skill" >&2
    if [ "$SISTEMA" = "Darwin" ]; then
      # Apple Silicon aunque la terminal vaya por Rosetta; sin sysctl, lo que diga uname
      if [ "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null)" = "1" ] || [ "$(uname -m)" = "arm64" ]; then
        T=aarch64-apple-darwin
      else
        T=x86_64-apple-darwin
      fi
    else
      case "$(uname -m)" in aarch64|arm64) T=aarch64-unknown-linux-gnu ;; *) T=x86_64-unknown-linux-gnu ;; esac
    fi
    mkdir -p "$HOME_SKILL/bin" "$HOME_SKILL/cache"
    TGZ="$HOME_SKILL/cache/uv.tar.gz"
    # La versión probada; solo si esa descarga falla, la última publicada
    URL="https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$T.tar.gz"
    if ! curl -fsSL --retry 3 --connect-timeout 30 -o "$TGZ" "$URL"; then
      URL="https://github.com/astral-sh/uv/releases/latest/download/uv-$T.tar.gz"
      if ! curl -fsSL --retry 3 --connect-timeout 30 -o "$TGZ" "$URL"; then
        echo "[preparar] ERROR: no se pudo descargar uv ($URL)" >&2
        return 1
      fi
    fi
    rm -rf "$HOME_SKILL/cache/uv-$T"
    tar -xzf "$TGZ" -C "$HOME_SKILL/cache" && mv -f "$HOME_SKILL/cache/uv-$T/uv" "$UV" && chmod +x "$UV"
    rm -rf "$TGZ" "$HOME_SKILL/cache/uv-$T"
    [ -x "$UV" ] || { echo "[preparar] ERROR: el paquete de uv no trae uv" >&2; return 1; }
  fi
  export UV_PYTHON_INSTALL_DIR="$HOME_SKILL/python" UV_CACHE_DIR="$HOME_SKILL/cache/uv" UV_PYTHON_PREFERENCE=only-managed
  echo "[preparar] descargando Python 3.12 para la skill" >&2
  # --no-bin: nada fuera de la carpeta de la skill
  "$UV" python install 3.12 --no-bin >&2 || return 1
  # --system: que no devuelva el entorno virtual de un proyecto del usuario
  P="$("$UV" python find 3.12 --system 2>/dev/null | head -n 1)"
  if python_vale "$P"; then echo "$P"; return 0; fi
  echo "[preparar] ERROR: uv no pudo dejar un Python que funcione" >&2
  return 1
}

PY="$(buscar_python)"
if [ -z "$PY" ]; then
  if [ "$COMPROBAR" = "1" ]; then
    printf '{\n  "listo": false,\n  "faltan": ["python>=3.10"],\n  "home": "%s",\n  "nota": "No hay un Python 3.10-3.13 que valga. Lanza este mismo comando sin --comprobar: descarga uno propio para la skill."\n}\n' "$HOME_SKILL"
    exit 0
  fi
  PY="$(python_propio)"
  if [ -z "$PY" ]; then
    echo "[preparar] No pude conseguir Python. Instala Python 3.12 desde https://www.python.org/downloads/ y vuelve a intentarlo." >&2
    exit 2
  fi
fi

exec "$PY" "$INSTALAR" "$@"
