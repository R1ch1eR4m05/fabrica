#!/bin/bash
# Deja un pod de Linux con GPU (RunPod, Vast.ai…) listo para la fase pesada, con un solo comando:
#
#   bash scripts/preparar_pod.sh [--con-comfy] [--sin-blender] [--volumen /workspace]
#
#   · lo de la skill (Python, Node, FFmpeg, HyperFrames) con el preparador de siempre (preparar.sh)
#   · Blender 5.2.4 portátil de blender.org (huella comprobada), perfil `nube-ultra` y la PRUEBA DE GPU: un fotograma
#     EEVEE que dice si Blender dibuja con la NVIDIA o cae al procesador. Si cae, el pod no sirve para el 3D (se dice).
#   · con --con-comfy: ComfyUI en <volumen>/ComfyUI, sus dependencias y los modelos de MiniMax H3, H3 Image y SeedVR2
#     (unos 70 GB), y la orden para arrancarlo. Después, en la máquina que mande las tandas:
#         COMFY_DESTINO=local COMFY_URL=http://127.0.0.1:8188   (o la URL del proxy del pod: https://<id>-8188.proxy.runpod.net)
#
# Todo lo que se instala va a <volumen> (de serie /workspace, el volumen de red de RunPod): al apagar el pod y volver a
# encenderlo no hay que bajar nada otra vez. No toca nada fuera de esa carpeta salvo los paquetes del sistema (apt).
#
# Lo paga quien tiene el pod encendido: este script no lo enciende ni lo apaga. Apágalo al terminar.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
VOL="/workspace"
CON_COMFY=0
CON_BLENDER=1
while [ $# -gt 0 ]; do
  case "$1" in
    --con-comfy) CON_COMFY=1 ;;
    --sin-blender) CON_BLENDER=0 ;;
    --volumen) VOL="$2"; shift ;;
    *) echo "[pod] opción desconocida: $1" >&2; exit 2 ;;
  esac
  shift
done
mkdir -p "$VOL"
export DOCUMENTAL_HOME="$VOL/documental"          # instalaciones, Blender, caché: en el volumen, no en el disco del contenedor
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1

echo "[pod] 1/5 paquetes del sistema (EGL/Vulkan para EEVEE sin pantalla, y lo que pide Blender)"
if command -v apt-get >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  SUDO=""; [ "$(id -u)" != "0" ] && SUDO="sudo"
  $SUDO apt-get update -qq
  $SUDO apt-get install -y -qq curl git xz-utils ca-certificates libegl1 libgl1 libgles2 libglvnd0 libvulkan1 \
       libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libice6 libx11-6 >/dev/null
fi
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || echo "[pod] AVISO: no hay nvidia-smi"

echo "[pod] 2/5 la skill (Python, Node, FFmpeg, HyperFrames)"
bash "$DIR/preparar.sh" >/tmp/preparar.json || { echo "[pod] el preparador falló: mira /tmp/preparar.json" >&2; exit 1; }
PY="$(python3 -c 'import json,sys; print(json.load(open("/tmp/preparar.json")).get("python_skill",""))' 2>/dev/null || true)"
[ -n "$PY" ] || PY="$DOCUMENTAL_HOME/.venv/bin/python"
echo "[pod]   Python de la skill: $PY"

if [ "$CON_BLENDER" = "1" ]; then
  echo "[pod] 3/5 Blender (blender.org, versión fijada) y perfil nube-ultra"
  "$PY" "$DIR/tresd/blender.py" --instalar >/dev/null
  "$PY" "$DIR/tresd/blender.py" --perfil nube-ultra >/dev/null
  echo "[pod] 4/5 prueba de GPU de EEVEE"
  if "$PY" "$DIR/tresd/blender.py" --probar-gpu > "$VOL/documental/prueba-gpu.json"; then
    echo "[pod]   EEVEE dibuja con la GPU: $(python3 -c 'import json; d=json.load(open("'"$VOL"'/documental/prueba-gpu.json")); b=[x for x in d["intentos"] if x["ok"]][0]; print(b["tarjeta"], "·", b["backend"], "·", b["segundos"], "s")')"
  else
    echo "[pod]   ✗ EEVEE NO consigue la GPU en este pod (detalle: $VOL/documental/prueba-gpu.json)."
    echo "[pod]     No lances la cola aquí: o una plantilla de pod con controladores gráficos (NVIDIA_DRIVER_CAPABILITIES=all),"
    echo "[pod]     o una instancia tipo VM, o el 3D en el portátil (perfil local-seguro)."
  fi
else
  echo "[pod] 3-4/5 sin Blender (--sin-blender)"
fi

if [ "$CON_COMFY" = "1" ]; then
  echo "[pod] 5/5 ComfyUI y los modelos"
  CU="$VOL/ComfyUI"
  [ -d "$CU/.git" ] || git clone -q --depth 1 https://github.com/comfyanonymous/ComfyUI.git "$CU"
  [ -x "$CU/venv/bin/python" ] || python3 -m venv "$CU/venv"
  "$CU/venv/bin/pip" install -q --upgrade pip
  "$CU/venv/bin/pip" install -q torch torchvision torchaudio
  "$CU/venv/bin/pip" install -q -r "$CU/requirements.txt"
  COMFY_DESTINO=local "$PY" "$DIR/comfy.py" modelos --comfyui "$CU" --bajar
  cat <<EOF
[pod] ComfyUI listo. Arráncalo (déjalo corriendo en otra terminal o con tmux):
        cd "$CU" && ./venv/bin/python main.py --listen 0.0.0.0 --port 8188
      y en la máquina que manda las tandas:
        export COMFY_DESTINO=local COMFY_URL=http://127.0.0.1:8188     # o la URL pública del puerto 8188 del pod
        "$PY" "$DIR/comfy.py" comprobar
EOF
else
  echo "[pod] 5/5 sin ComfyUI (la IA va por Comfy Cloud; --con-comfy para tenerla aquí)"
fi
echo "[pod] hecho. Python de la skill: $PY · carpeta: $DOCUMENTAL_HOME"
