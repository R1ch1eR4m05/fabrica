"""Producción con ComfyUI (Comfy Cloud o un ComfyUI propio en una GPU rentada) y la voz con ElevenLabs.

Sustituye al conector de Higgsfield sin cambiar nada de lo que hay alrededor: lee las mismas tandas que escribe
`plan.py produccion` (higgsfield/tandas/*.json), deja los archivos en los mismos sitios (higgsfield/imagenes/,
higgsfield/clips/, voz/) a través del mismo `produccion.py recoger`, y hace las mismas hojas de revisión (la hoja de
contacto de las imágenes y una tira de 5 fotogramas por clip).

    "$PY" comfy.py comprobar [--proyecto P]
        Configuración, llaves y, en el ComfyUI de destino, que existan los nodos y los modelos que usan los workflows.
        No genera nada ni gasta.

    "$PY" comfy.py producir --proyecto P [--confirmo] [--solo voz,imagenes,video]
        Manda TODAS las tandas que hay en higgsfield/tandas/, espera, baja lo generado y llama a `produccion.py recoger`.
        Sin --confirmo solo enseña lo que costaría (dólares y horas de GPU estimadas) y no manda nada.

    "$PY" comfy.py enviar --tanda a.json [--tanda b.json …] --resultados r.json [--confirmo]
        Lo mismo para tandas sueltas (la cata de voz: voz/cata/tandas/*.json) sin recoger: deja [{index, job_id, url}]
        en r.json para `voz.py cata-recoger`.

    "$PY" comfy.py estado --proyecto P        los trabajos mandados y cómo van (sin mandar nada)
    "$PY" comfy.py workflows --carpeta DIR    escribe los workflows en formato API (para verlos o abrirlos en ComfyUI)
    "$PY" comfy.py modelos --comfyui DIR [--bajar]   en un ComfyUI propio: los modelos que hacen falta (y los baja)

Reglas que vienen de Higgsfield y siguen valiendo:
  · Cada petición se manda UNA vez. El job_id se apunta en higgsfield/comfy/trabajos.json en cuanto llega, antes de
    esperar; si la sesión se corta, `producir` otra vez recoge lo que ya estaba en marcha en vez de volver a pagarlo.
  · Nada se manda sin --confirmo: el coste se enseña antes.

Configuración (variables de entorno o <HOME de la skill>/comfy.json; las variables mandan):
  COMFY_DESTINO      cloud (Comfy Cloud, de serie) | local (un ComfyUI propio: el de un pod de RunPod/Vast.ai)
  COMFY_URL          https://cloud.comfy.org | http://127.0.0.1:8188 | https://<pod>-8188.proxy.runpod.net
  COMFY_API_KEY      la llave de platform.comfy.org (también vale COMFY_CLOUD_API_KEY). En local, opcional.
  ELEVENLABS_API_KEY la llave de ElevenLabs para la voz.
  comfy.json admite además: concurrencia, escalado (seedvr2 | lanczos | no), pasos_video, modelos{…}, y las tarifas
  de la estimación (usd_hora_gpu, s_gpu_por_s_video, s_gpu_por_imagen, usd_1k_letras).

Solo usa la biblioteca estándar de Python.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import mimetypes
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import HOME, _contextos_ssl, asegurar_utf8, escribir_json, leer_json, log  # noqa: E402

FPS_H3 = 24

# Los archivos de modelo, tal como los nombran los templates oficiales de ComfyUI (Comfy-Org/MiniMax-H3,
# Comfy-Org/MiniMax-H3-Image, Comfy-Org/SeedVR2). Se cambian en comfy.json → "modelos".
MODELOS_COMFY = {
    "h3_r2v": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",            # clip con imágenes de referencia
    "h3_t2v": "minimax_h3_fl2va_pruned_int8_convrot.safetensors",             # clip solo con texto
    "h3_texto": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",                # NVFP4: rinde en Blackwell (Comfy Cloud, 5090)
    "h3_texto_int8": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors",        # para GPU anteriores (4090, 3090…)
    "h3_vae": "minimax_h3_video_vae_int8_convrot.safetensors",
    "h3_vae_audio": "minimax_h3_audio_vae_fp32.safetensors",
    "h3i": "minimax_h3_image_pruned_int8_convrot.safetensors",                 # MiniMax H3 Image (fichas, lugares, fotos…)
    "h3i_texto": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
    "h3i_vae": "minimax_h3_image_vae_fp16.safetensors",
    "seedvr2": "seedvr2_3b_int8_convrot.safetensors",                         # escalado del clip a 1080p
    "seedvr2_vae": "seedvr2_ema_vae_fp16.safetensors",
}

DEFECTO = {
    "destino": "cloud",
    "url": "",
    "concurrencia": 2,             # trabajos a la vez en Comfy Cloud (el límite depende del plan); en un pod, 1
    "espera_s": 10,                # cada cuánto se pregunta por los trabajos en marcha
    "tope_min": 45,                # un trabajo que lleva más que esto sin terminar se da por perdido (no se reenvía solo)
    "escalado": "seedvr2",         # seedvr2 (lo mejor) | lanczos (rápido, más blando) | no (se queda a la resolución generada)
    "pasos_video": 20,
    "pasos_imagen": 6,
    "texto_int8": None,            # None: NVFP4 en cloud e INT8 en local; True/False lo fuerza
    "modelos": {},
    # La estimación (se corrige con lo que se mida en la primera prueba real)
    "usd_hora_gpu": 4.54,          # Comfy Cloud: 0,266 créditos/s ≈ 4,54 $/h de RTX PRO 6000. Un pod: lo que cueste su hora
    "s_gpu_por_s_video": 21.0,     # H3 + escalado en una GPU Blackwell: ~314 s para 15 s de vídeo (medido por terceros)
    "s_gpu_por_imagen": 25.0,
    "usd_1k_letras": 0.09,         # ElevenLabs v4 Turbo por encima de lo que traiga el plan (v4: ~0,17)
}

VOZ_MODELOS = {                     # la variante que dice plan.txt (@voz variante=) → el modelo de ElevenLabs
    "elevenlabs": "eleven_v4_turbo",             # el de serie: v4 Turbo, mitad de precio que v4
    "elevenlabs_v4_turbo": "eleven_v4_turbo",
    "elevenlabs_v4": "eleven_v4",
    "elevenlabs_v3": "eleven_v3",
    "elevenlabs_v2": "eleven_multilingual_v2",
}
ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voz}?output_format=mp3_44100_192"


# ───────────────────────────── configuración ─────────────────────────────

def config() -> dict:
    cfg = dict(DEFECTO)
    archivo = leer_json(HOME / "comfy.json", {}) or {}
    cfg.update({k: v for k, v in archivo.items() if k != "modelos"})
    cfg["modelos"] = {**MODELOS_COMFY, **(archivo.get("modelos") or {})}
    env = os.environ
    if env.get("COMFY_DESTINO"):
        cfg["destino"] = env["COMFY_DESTINO"].strip().lower()
    if env.get("COMFY_URL"):
        cfg["url"] = env["COMFY_URL"].strip()
    cfg["api_key"] = env.get("COMFY_API_KEY") or env.get("COMFY_CLOUD_API_KEY") or archivo.get("api_key") or ""
    cfg["eleven_key"] = env.get("ELEVENLABS_API_KEY") or archivo.get("elevenlabs_api_key") or ""
    if not cfg["url"]:
        cfg["url"] = "https://cloud.comfy.org" if cfg["destino"] == "cloud" else "http://127.0.0.1:8188"
    cfg["url"] = cfg["url"].rstrip("/")
    if cfg.get("texto_int8") is None:
        cfg["texto_int8"] = cfg["destino"] != "cloud"
    return cfg


# ───────────────────────────── HTTP ─────────────────────────────

class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


def _abrir(url: str, metodo: str = "GET", datos: bytes | None = None, cabeceras: dict | None = None,
           timeout: int = 120, seguir: bool = True):
    """Abre una URL probando los contextos SSL de la skill. Con seguir=False devuelve la respuesta 3xx sin seguirla."""
    ultimo: Exception | None = None
    for ctx in _contextos_ssl():
        manejadores = [urllib.request.HTTPSHandler(context=ctx)]
        if not seguir:
            manejadores.append(_SinRedireccion())
        abridor = urllib.request.build_opener(*manejadores)
        req = urllib.request.Request(url, data=datos, method=metodo,
                                     headers={"User-Agent": "documental-comfy/1.0", **(cabeceras or {})})
        try:
            return abridor.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if not seguir and 300 <= e.code < 400:
                return e
            raise
        except urllib.error.URLError as e:
            ultimo = e
            if "SSL" not in str(getattr(e, "reason", "")):
                raise
    raise ultimo or OSError(f"no se pudo abrir {url}")


def _json(url: str, metodo: str = "GET", cuerpo=None, cabeceras: dict | None = None, timeout: int = 120):
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    cab = {**(cabeceras or {}), **({"Content-Type": "application/json"} if datos is not None else {})}
    try:
        with _abrir(url, metodo, datos, cab, timeout) as r:
            texto = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {e.code} en {url.split('?')[0]}: {texto[:1500]}") from None
    return json.loads(texto) if texto.strip() else {}


def _multipart(campos: dict, archivo_campo: str, archivo: Path) -> tuple[bytes, str]:
    frontera = "----documental" + uuid.uuid4().hex
    partes = []
    for k, v in campos.items():
        partes.append(f"--{frontera}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
    tipo = mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
    partes.append(f"--{frontera}\r\nContent-Disposition: form-data; name=\"{archivo_campo}\"; filename=\"{archivo.name}\"\r\n"
                  f"Content-Type: {tipo}\r\n\r\n".encode("utf-8") + archivo.read_bytes() + b"\r\n")
    partes.append(f"--{frontera}--\r\n".encode("utf-8"))
    return b"".join(partes), f"multipart/form-data; boundary={frontera}"


class Comfy:
    """Un ComfyUI al que se le mandan workflows: Comfy Cloud o uno propio. La API es la misma salvo el estado y la
    descarga (en Cloud, /api/view redirige a una URL firmada que se baja sin la llave)."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.base = cfg["url"]
        self.cloud = cfg["destino"] == "cloud"
        self.cab = {}
        if cfg.get("api_key"):
            self.cab = {"X-API-Key": cfg["api_key"]} if self.cloud else {"Authorization": f"Bearer {cfg['api_key']}"}
        self.cliente = uuid.uuid4().hex

    def info_nodos(self) -> dict:
        return _json(f"{self.base}/api/object_info", cabeceras=self.cab, timeout=180)

    def subir_imagen(self, archivo: Path) -> str:
        cuerpo, tipo = _multipart({"type": "input", "overwrite": "true"}, "image", archivo)
        try:
            with _abrir(f"{self.base}/api/upload/image", "POST", cuerpo, {**self.cab, "Content-Type": tipo}, 300) as r:
                res = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"no se pudo subir {archivo.name}: HTTP {e.code} {e.read()[:500]!r}") from None
        nombre = res.get("name") or archivo.name
        return f"{res['subfolder']}/{nombre}" if res.get("subfolder") else nombre

    def enviar(self, workflow: dict) -> str:
        res = _json(f"{self.base}/api/prompt", "POST", {"prompt": workflow, "client_id": self.cliente}, self.cab)
        if res.get("error") or res.get("node_errors"):
            raise RuntimeError("ComfyUI no acepta el workflow: " + json.dumps({k: res.get(k) for k in ("error", "node_errors")},
                                                                               ensure_ascii=False)[:2000])
        pid = res.get("prompt_id")
        if not pid:
            raise RuntimeError(f"ComfyUI no devolvió prompt_id: {str(res)[:400]}")
        return pid

    def _historia(self, pid: str) -> dict | None:
        rutas = [f"/api/history_v2/{pid}", f"/api/jobs/{pid}", f"/api/history/{pid}"] if self.cloud else [f"/api/history/{pid}"]
        for ruta in rutas:
            try:
                h = _json(self.base + ruta, cabeceras=self.cab)
            except RuntimeError:
                continue
            if isinstance(h, dict) and pid in h:
                return h[pid]
            if isinstance(h, dict) and ("outputs" in h or "status" in h):
                return h
        return None

    def estado(self, pid: str) -> tuple[str, str]:
        """('en_marcha' | 'hecho' | 'error', detalle)."""
        if self.cloud:
            try:
                e = _json(f"{self.base}/api/job/{pid}/status", cabeceras=self.cab)
            except RuntimeError as err:
                return "en_marcha", str(err)[:200]
            s = str(e.get("status", "")).lower()
            if s in ("success", "completed"):
                return "hecho", ""
            if s in ("error", "non_retryable_error", "lost", "cancelled"):
                return "error", str(e.get("error_message") or s)
            return "en_marcha", s
        h = self._historia(pid)
        if not h:
            return "en_marcha", "en cola"
        st = h.get("status") or {}
        if st.get("status_str") == "error":
            msgs = [m[1].get("exception_message", "") for m in st.get("messages", []) if m and m[0] == "execution_error"]
            return "error", (msgs[0] if msgs else "error")[:500]
        if st.get("completed") or h.get("outputs"):
            return "hecho", ""
        return "en_marcha", ""

    def salidas(self, pid: str) -> list[dict]:
        h = self._historia(pid) or {}
        archivos = []
        for salida in (h.get("outputs") or {}).values():
            for lista in salida.values():
                if isinstance(lista, list):
                    archivos += [x for x in lista if isinstance(x, dict) and x.get("filename") and x.get("type", "output") == "output"]
        return archivos

    def bajar(self, f: dict, destino: Path) -> None:
        q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
        url = f"{self.base}/api/view?{q}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        if self.cloud:
            # Cloud redirige a una URL firmada: se lee la dirección sin seguirla (si no, la llave viajaría al almacén)
            r = _abrir(url, cabeceras=self.cab, seguir=False, timeout=120)
            firmada = r.headers.get("Location")
            r.close()
            if not firmada:
                raise RuntimeError(f"/api/view no redirigió para {f['filename']}")
            fuente = _abrir(firmada, timeout=600)
        else:
            fuente = _abrir(url, cabeceras=self.cab, timeout=600)
        tmp = destino.with_name(destino.name + ".parcial")
        with fuente as r, open(tmp, "wb") as out:
            while True:
                trozo = r.read(1 << 20)
                if not trozo:
                    break
                out.write(trozo)
        tmp.replace(destino)


# ───────────────────────────── workflows (formato API) ─────────────────────────────

def frames_h3(segundos: float) -> int:
    """Fotogramas a 24 fps en la rejilla del modelo (17k + 5), como el template oficial."""
    n = max(5, round(float(segundos) * FPS_H3))
    return n + (5 - n % 17) % 17


def _medidas(aspecto: str, area: int, multiplo: int = 32) -> tuple[int, int]:
    try:
        a, b = (float(x) for x in str(aspecto).split(":"))
    except ValueError:
        a, b = 16.0, 9.0
    ancho = math.sqrt(area * a / b)
    alto = ancho * b / a
    return max(multiplo, round(ancho / multiplo) * multiplo), max(multiplo, round(alto / multiplo) * multiplo)


def medidas_clip(aspecto: str) -> tuple[tuple[int, int], tuple[int, int]]:
    """(lo que genera H3, lo que sale tras el escalado). 16:9: 1024×576 → 1920×1080."""
    fijas = {"16:9": ((1024, 576), (1920, 1080)), "9:16": ((576, 1024), (1080, 1920)), "1:1": ((768, 768), (1080, 1080)),
             "4:3": ((896, 672), (1440, 1080)), "3:4": ((672, 896), (1080, 1440)), "21:9": ((1344, 576), (2520, 1080))}
    if aspecto in fijas:
        return fijas[aspecto]
    gen = _medidas(aspecto, 1024 * 576)
    k = 1080 / min(gen)
    return gen, (round(gen[0] * k / 2) * 2, round(gen[1] * k / 2) * 2)


def medidas_imagen(aspecto: str) -> tuple[int, int]:
    """H3 Image rinde mejor hacia 4 MP: 16:9 → 2560×1440 (las fichas de Higgsfield eran de 1,5k)."""
    return _medidas(aspecto, 2560 * 1440)


def _ref(nodo: str, salida: int = 0) -> list:
    return [nodo, salida]


def wf_imagen(prompt: str, ancho: int, alto: int, refs: list[str], semilla: int, cfg: dict) -> dict:
    """MiniMax H3 Image: sin referencias, texto a imagen; con ellas, cada una es <Picture n> en el prompt."""
    m = cfg["modelos"]
    wf: dict = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["h3i"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["h3i_texto"], "type": "minimax", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["h3i_vae"]}},
        "10": {"class_type": "MiniMaxH3ImageConditioning",
               "inputs": {"clip": _ref("2"), "vae": _ref("3"), "prompt": prompt, "width": ancho, "height": alto}},
        "11": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": _ref("10")}},
        "12": {"class_type": "KSampler", "inputs": {"model": _ref("1"), "positive": _ref("10"), "negative": _ref("11"),
                                                    "latent_image": _ref("10", 1), "seed": semilla, "steps": int(cfg["pasos_imagen"]),
                                                    "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "13": {"class_type": "VAEDecode", "inputs": {"samples": _ref("12"), "vae": _ref("3")}},
        "20": {"class_type": "SaveImage", "inputs": {"images": _ref("13"), "filename_prefix": "documental/img"}},
    }
    for i, nombre in enumerate(refs, start=1):
        wf[f"3{i:02d}"] = {"class_type": "LoadImage", "inputs": {"image": nombre}}
        wf["10"]["inputs"][f"images.image_{i}"] = _ref(f"3{i:02d}")
    return wf


def wf_clip(prompt: str, segundos: float, aspecto: str, refs: list[str], semilla: int, cfg: dict) -> dict:
    """MiniMax H3 con sonido: R2V si hay referencias (lugar, personajes), T2V si no. Después, el escalado a 1080p."""
    m = cfg["modelos"]
    (ancho, alto), (fx, fy) = medidas_clip(aspecto)
    texto = m["h3_texto_int8"] if cfg.get("texto_int8") else m["h3_texto"]
    wf: dict = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["h3_r2v"] if refs else m["h3_t2v"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": texto, "type": "minimax", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["h3_vae"]}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": m["h3_vae_audio"]}},
        "11": {"class_type": "RandomNoise", "inputs": {"noise_seed": semilla}},
        "12": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "13": {"class_type": "BasicScheduler", "inputs": {"model": _ref("1"), "scheduler": "simple",
                                                          "steps": int(cfg["pasos_video"]), "denoise": 1.0}},
        "14": {"class_type": "BasicGuider", "inputs": {"model": _ref("1"), "conditioning": _ref("10")}},
        "15": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": _ref("11"), "guider": _ref("14"), "sampler": _ref("12"),
                                                                 "sigmas": _ref("13"), "latent_image": _ref("10", 1)}},
        "16": {"class_type": "VAEDecode", "inputs": {"samples": _ref("15"), "vae": _ref("3")}},
        "17": {"class_type": "VAEDecodeAudio", "inputs": {"samples": _ref("15"), "vae": _ref("4")}},
    }
    comunes = {"clip": _ref("2"), "vae": _ref("3"), "prompt": prompt, "width": ancho, "height": alto, "length": frames_h3(segundos)}
    if refs:
        wf["10"] = {"class_type": "MiniMaxH3ReferenceToVideo",
                    "inputs": {**comunes, "audio_vae": _ref("4"), "ref_image_size": "match"}}
        for i, nombre in enumerate(refs):
            wf[f"3{i:02d}"] = {"class_type": "LoadImage", "inputs": {"image": nombre}}
            wf["10"]["inputs"][f"ref_images.ref_image_{i}"] = _ref(f"3{i:02d}")
    else:
        wf["10"] = {"class_type": "MiniMaxH3ImageToVideo", "inputs": comunes}
    imagenes = _ref("16")
    escalado = str(cfg.get("escalado", "seedvr2")).lower()
    if escalado == "seedvr2":
        # El template oficial «Upscale Video (SeedVR2 3B Int8)», desplegado: lleva el clip de 1024×576 a 1920×1080
        wf.update({
            "40": {"class_type": "ResizeImageMaskNode", "inputs": {"input": imagenes, "resize_type": "scale dimensions",
                                                                   "resize_type.width": fx, "resize_type.height": fy,
                                                                   "resize_type.crop": "center", "scale_method": "lanczos"}},
            "41": {"class_type": "SeedVR2Preprocess", "inputs": {"resized_images": _ref("40")}},
            "42": {"class_type": "VAELoader", "inputs": {"vae_name": m["seedvr2_vae"]}},
            "43": {"class_type": "UNETLoader", "inputs": {"unet_name": m["seedvr2"], "weight_dtype": "default"}},
            "44": {"class_type": "VAEEncode", "inputs": {"pixels": _ref("41"), "vae": _ref("42")}},
            "45": {"class_type": "SeedVR2Conditioning", "inputs": {"model": _ref("43"), "vae_conditioning": _ref("44")}},
            "46": {"class_type": "KSampler", "inputs": {"model": _ref("43"), "positive": _ref("45"), "negative": _ref("45", 1),
                                                        "latent_image": _ref("44"), "seed": semilla, "steps": 1, "cfg": 1.0,
                                                        "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
            "47": {"class_type": "VAEDecode", "inputs": {"samples": _ref("46"), "vae": _ref("42")}},
            "48": {"class_type": "SeedVR2PostProcessing", "inputs": {"images": _ref("47"), "original_resized_images": _ref("40"),
                                                                     "color_correction_method": "lab"}},
        })
        imagenes = _ref("48")
    elif escalado == "lanczos":
        wf["40"] = {"class_type": "ResizeImageMaskNode", "inputs": {"input": imagenes, "resize_type": "scale dimensions",
                                                                    "resize_type.width": fx, "resize_type.height": fy,
                                                                    "resize_type.crop": "center", "scale_method": "lanczos"}}
        imagenes = _ref("40")
    wf["18"] = {"class_type": "CreateVideo", "inputs": {"images": imagenes, "audio": _ref("17"), "fps": float(FPS_H3)}}
    wf["19"] = {"class_type": "SaveVideo", "inputs": {"video": _ref("18"), "filename_prefix": "documental/clip",
                                                      "format": "mp4", "format.codec": "h264"}}
    return wf


def prompt_comfy(prompt: str) -> str:
    """Los prompts de plan.py dicen «reference image 2»; H3 llama a sus referencias <Picture 2>."""
    return re.sub(r"\b[Rr]eference image (\d+)", r"<Picture \1>", prompt)


# ───────────────────────────── voz (ElevenLabs) ─────────────────────────────

def params_eleven(p: dict) -> dict:
    """Unifica una petición de voz: las de voz.py en modo comfy ya vienen así; las de Higgsfield se traducen."""
    if p.get("proveedor") == "elevenlabs":
        return p
    texto = "\n\n".join(t.get("text", "") for t in p["dialogue"]) if p.get("dialogue") else p.get("prompt", "")
    var = p.get("variant") or p.get("model") or "elevenlabs"
    q = {"proveedor": "elevenlabs", "voice_id": p.get("voice_id") or (p.get("dialogue") or [{}])[0].get("voice_id"),
         "model_id": VOZ_MODELOS.get(var, "eleven_v4_turbo"), "prompt": texto}
    for k in ("stability", "similarity_boost"):
        if p.get(k) is not None:
            q[k] = p[k]
    return q


def voz_eleven(p: dict, destino: Path, cfg: dict) -> str:
    """Locuta una petición y la deja en destino (mp3). Devuelve el request-id de ElevenLabs como job_id."""
    if not cfg.get("eleven_key"):
        raise RuntimeError("falta ELEVENLABS_API_KEY")
    p = params_eleven(p)
    cuerpo: dict = {"text": p["prompt"], "model_id": p.get("model_id", "eleven_v4_turbo")}
    ajustes = {k: float(p[k]) for k in ("stability", "similarity_boost", "style", "speed") if p.get(k) is not None}
    if ajustes:
        cuerpo["voice_settings"] = ajustes
    if p.get("language_code"):
        cuerpo["language_code"] = p["language_code"]
    url = ELEVEN_URL.format(voz=urllib.parse.quote(p["voice_id"], safe=""))
    cab = {"xi-api-key": cfg["eleven_key"], "Content-Type": "application/json", "Accept": "audio/mpeg"}
    for intento in range(3):
        try:
            with _abrir(url, "POST", json.dumps(cuerpo).encode("utf-8"), cab, timeout=300) as r:
                datos = r.read()
                rid = r.headers.get("request-id") or r.headers.get("x-request-id") or ""
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(datos)
            return rid or "el-" + hashlib.sha1(datos[:65536]).hexdigest()[:16]
        except urllib.error.HTTPError as e:
            detalle = e.read().decode("utf-8", "replace")[:600]
            if e.code in (429, 500, 502, 503) and intento < 2:
                time.sleep(5 * (intento + 1))
                continue
            raise RuntimeError(f"ElevenLabs HTTP {e.code}: {detalle}") from None
    raise RuntimeError("ElevenLabs no respondió")


# ───────────────────────────── estimación ─────────────────────────────

def clase_de(p: dict) -> str:
    if p.get("proveedor") == "elevenlabs" or p.get("voice_id") or p.get("dialogue") or str(p.get("model", "")).startswith("text2speech"):
        return "voz"
    return "video" if p.get("duration") else "imagen"


def estimar(peticiones: list[dict], cfg: dict | None = None) -> dict:
    n_img = sum(1 for r in peticiones if clase_de(r["params"]) == "imagen")
    seg_video = sum(float(r["params"].get("duration", 0)) for r in peticiones if clase_de(r["params"]) == "video")
    letras = sum(len(params_eleven(r["params"])["prompt"]) for r in peticiones if clase_de(r["params"]) == "voz")
    return estimar_cantidades(n_img, seg_video, letras, cfg)


def estimar_cantidades(n_img: int, seg_video: float, letras: int, cfg: dict | None = None) -> dict:
    cfg = cfg or config()
    s_gpu = n_img * cfg["s_gpu_por_imagen"] + seg_video * cfg["s_gpu_por_s_video"]
    usd_gpu = s_gpu / 3600 * cfg["usd_hora_gpu"]
    usd_voz = letras / 1000 * cfg["usd_1k_letras"]
    return {"imagenes": n_img, "segundos_de_video": round(seg_video, 1), "letras_de_voz": letras,
            "horas_gpu": round(s_gpu / 3600, 2), "usd_gpu": round(usd_gpu, 2), "usd_voz_si_no_entra_en_el_plan": round(usd_voz, 2),
            "usd_total_max": round(usd_gpu + usd_voz, 2), "destino": cfg["destino"],
            "nota": "estimación: el tiempo real de GPU lo dice la primera prueba (comfy.json → s_gpu_por_s_video)"}


# ───────────────────────────── el ciclo ─────────────────────────────

def _registro_inverso(proy: Path | None) -> dict:
    if not proy:
        return {}
    reg = leer_json(proy / "higgsfield" / "registro.json", {}) or {}
    return {v.get("job_id"): v.get("archivo") for v in reg.values() if v.get("job_id") and v.get("archivo")}


def _archivo_ref(valor: str, proy: Path | None, inverso: dict) -> Path:
    """Una referencia de las tandas: en modo comfy es la ruta de la imagen; en tandas viejas, un job_id de Higgsfield."""
    cand = [Path(valor)]
    if proy:
        cand.append(proy / valor)
    if inverso.get(valor):
        cand.append(Path(inverso[valor]))
    for c in cand:
        if c.is_file():
            return c
    raise RuntimeError(f"no encuentro la imagen de referencia «{valor}»")


class Trabajos:
    """higgsfield/comfy/trabajos.json: cada petición mandada, con su job_id, apuntada ANTES de esperar."""

    def __init__(self, carpeta: Path):
        self.carpeta = carpeta
        self.ruta = carpeta / "trabajos.json"
        self.datos: dict = leer_json(self.ruta, {}) or {}

    def guardar(self) -> None:
        escribir_json(self.ruta, self.datos)

    def clave(self, origen: str, index) -> str:
        # Por número de petición: plan.py produccion rehace las tandas en cada vuelta y una petición puede cambiar de
        # archivo, pero su número (higgsfield/pedidos.json) se mantiene hasta que se recoge
        del origen
        return str(index)


def _subir_refs(comfy: Comfy, medias: list[dict], proy: Path | None, carpeta: Path, inverso: dict) -> list[str]:
    subidos = leer_json(carpeta / "subidos.json", {}) or {}
    nombres = []
    for med in medias or []:
        archivo = _archivo_ref(str(med.get("value", "")), proy, inverso)
        huella = hashlib.sha256(archivo.read_bytes()).hexdigest()[:24] + "@" + comfy.base
        if huella not in subidos:
            subidos[huella] = comfy.subir_imagen(archivo)
            escribir_json(carpeta / "subidos.json", subidos)
        nombres.append(subidos[huella])
    return nombres


def correr(tandas: list[Path], carpeta: Path, proy: Path | None, solo: set[str] | None, cfg: dict) -> dict:
    """Manda lo que falte de las tandas, espera y baja. Devuelve los resultados NUEVOS ([{index, job_id, url}])."""
    trabajos = Trabajos(carpeta)
    descargas = carpeta / "descargas"
    comfy = Comfy(cfg)
    inverso = _registro_inverso(proy)
    pendientes: list[tuple[str, dict]] = []
    for t in tandas:
        datos = leer_json(t, {}) or {}
        origen = t.parent.name + "/" + t.stem
        for r in datos.get("requests") or []:
            if solo and clase_de(r["params"]) not in solo:
                continue
            pendientes.append((origen, r))
    nuevos: list[dict] = []
    fallos: list[str] = []

    def apunta_hecho(k: str, url: str) -> None:
        trabajos.datos[k].update({"estado": "hecho", "url": url})
        trabajos.guardar()
        nuevos.append({"index": trabajos.datos[k]["index"], "job_id": trabajos.datos[k]["job_id"], "url": url})

    # 1) la voz: ElevenLabs responde en el acto, de una en una
    for origen, r in pendientes:
        if clase_de(r["params"]) != "voz":
            continue
        k = trabajos.clave(origen, r["index"])
        previo = trabajos.datos.get(k)
        if previo and previo.get("estado") == "hecho":
            continue
        destino = descargas / f"voz-{r['index']}.mp3"
        try:
            jid = voz_eleven(r["params"], destino, cfg)
        except RuntimeError as e:
            fallos.append(f"voz {r['index']}: {e}")
            trabajos.datos[k] = {"index": r["index"], "clase": "voz", "estado": "error", "detalle": str(e)[:400]}
            trabajos.guardar()
            continue
        trabajos.datos[k] = {"index": r["index"], "clase": "voz", "job_id": jid, "estado": "mandado"}
        apunta_hecho(k, destino.resolve().as_uri())
        log(f"[comfy] voz {r['index']}: lista ({destino.stat().st_size // 1024} KB)")

    # 2) imágenes y clips: a ComfyUI, hasta `concurrencia` a la vez
    cola = [(o, r) for o, r in pendientes if clase_de(r["params"]) != "voz"]
    en_marcha: dict[str, float] = {}
    for origen, r in cola:                                   # lo que ya estaba mandado (una sesión cortada) se espera
        k = trabajos.clave(origen, r["index"])
        if (trabajos.datos.get(k) or {}).get("estado") == "mandado":
            en_marcha[k] = time.time()
    por_mandar = [(o, r) for o, r in cola if (trabajos.datos.get(trabajos.clave(o, r["index"])) or {}).get("estado")
                  not in ("mandado", "hecho", "perdido")]
    tope = float(cfg["tope_min"]) * 60
    while por_mandar or en_marcha:
        while por_mandar and len(en_marcha) < max(1, int(cfg["concurrencia"])):
            origen, r = por_mandar.pop(0)
            k = trabajos.clave(origen, r["index"])
            p = r["params"]
            semilla = int(p.get("seed") or random.randint(1, 2**48))
            try:
                refs = _subir_refs(comfy, p.get("medias") or [], proy, carpeta, inverso)
                if clase_de(p) == "video":
                    wf = wf_clip(prompt_comfy(p["prompt"]), float(p["duration"]), p.get("aspect_ratio", "16:9"), refs, semilla, cfg)
                else:
                    ancho, alto = medidas_imagen(p.get("aspect_ratio", "16:9"))
                    wf = wf_imagen(prompt_comfy(p["prompt"]), ancho, alto, refs, semilla, cfg)
                pid = comfy.enviar(wf)
            except RuntimeError as e:
                fallos.append(f"{clase_de(p)} {r['index']}: {e}")
                trabajos.datos[k] = {"index": r["index"], "clase": clase_de(p), "estado": "error", "detalle": str(e)[:600]}
                trabajos.guardar()
                continue
            trabajos.datos[k] = {"index": r["index"], "clase": clase_de(p), "job_id": pid, "estado": "mandado",
                                 "semilla": semilla, "mandado": time.strftime("%Y-%m-%d %H:%M:%S")}
            trabajos.guardar()                               # apuntado ANTES de esperar
            en_marcha[k] = time.time()
            log(f"[comfy] {clase_de(p)} {r['index']} mandado ({pid})")
        if not en_marcha:
            break
        time.sleep(float(cfg["espera_s"]))
        for k in list(en_marcha):
            t = trabajos.datos[k]
            estado, detalle = comfy.estado(t["job_id"])
            if estado == "en_marcha":
                if time.time() - en_marcha[k] > tope:
                    t.update({"estado": "perdido", "detalle": f"más de {cfg['tope_min']} min sin terminar"})
                    trabajos.guardar()
                    fallos.append(f"{t['clase']} {t['index']}: perdido (job {t['job_id']}); míralo en ComfyUI antes de pedirlo otra vez")
                    del en_marcha[k]
                continue
            del en_marcha[k]
            if estado == "error":
                t.update({"estado": "error", "detalle": detalle})
                trabajos.guardar()
                fallos.append(f"{t['clase']} {t['index']}: {detalle}")
                continue
            archivos = [f for f in comfy.salidas(t["job_id"])
                        if f["filename"].lower().endswith((".mp4", ".webm", ".mov") if t["clase"] == "video" else (".png", ".jpg", ".jpeg", ".webp"))]
            if not archivos:
                t.update({"estado": "error", "detalle": "terminó sin archivo de salida"})
                trabajos.guardar()
                fallos.append(f"{t['clase']} {t['index']}: terminó sin archivo de salida")
                continue
            f = archivos[-1]
            destino = descargas / f"{t['clase']}-{t['index']}{Path(f['filename']).suffix.lower()}"
            try:
                comfy.bajar(f, destino)
            except (RuntimeError, OSError, urllib.error.URLError) as e:
                t.update({"estado": "hecho_sin_bajar", "salida": f, "detalle": str(e)[:300]})
                trabajos.guardar()
                fallos.append(f"{t['clase']} {t['index']}: generado pero no se pudo bajar ({e}); `producir` otra vez lo reintenta")
                continue
            apunta_hecho(k, destino.resolve().as_uri())
            log(f"[comfy] {t['clase']} {t['index']}: listo")
    # lo generado que no se pudo bajar en otra vuelta
    for k, t in trabajos.datos.items():
        if t.get("estado") == "hecho_sin_bajar" and t.get("salida"):
            destino = descargas / f"{t['clase']}-{t['index']}{Path(t['salida']['filename']).suffix.lower()}"
            try:
                comfy.bajar(t["salida"], destino)
                apunta_hecho(k, destino.resolve().as_uri())
            except (RuntimeError, OSError, urllib.error.URLError):
                pass
    return {"resultados": nuevos, "fallos": fallos}


def _hojas(proy: Path, res_recoger: dict, nuevos: list[dict]) -> dict:
    """Las mismas hojas que hacía higgsfield.py bajar: contacto de imágenes y tira de 5 fotogramas por clip."""
    import higgsfield as hf  # noqa: PLC0415
    base = proy / "higgsfield"
    salida: dict = {}
    imagenes = sorted(p for p in (base / "imagenes").glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
                      and p.name != "hoja.jpg")
    if imagenes:
        try:
            hf.hoja_imagenes(imagenes[-48:], base / "imagenes" / "hoja.jpg")
            salida["hoja_imagenes"] = str(base / "imagenes" / "hoja.jpg")
        except RuntimeError as e:
            log(f"[comfy] no pude hacer la hoja de imágenes: {e}")
    if any(str(r.get("url", "")).endswith(".mp4") for r in nuevos):
        tiras = []
        revision = base / "clips" / "revision"
        revision.mkdir(parents=True, exist_ok=True)
        for clip in sorted((base / "clips").glob("k*.mp4")):
            tira = revision / f"{clip.stem}.jpg"
            if not tira.exists():
                try:
                    hf.tira(clip, tira)
                    tiras.append(str(tira))
                except RuntimeError as e:
                    log(f"[comfy] no pude hacer la tira de {clip.name}: {e}")
        salida["tiras_nuevas"] = tiras
    return salida


# ───────────────────────────── órdenes ─────────────────────────────

def _tandas_proyecto(proy: Path) -> list[Path]:
    return sorted((proy / "higgsfield" / "tandas").glob("*.json"))


def orden_producir(proy: Path, confirmo: bool, solo: set[str] | None) -> dict:
    cfg = config()
    tandas = _tandas_proyecto(proy)
    peticiones = [r for t in tandas for r in (leer_json(t, {}) or {}).get("requests") or []
                  if not solo or clase_de(r["params"]) in solo]
    carpeta = proy / "higgsfield" / "comfy"
    trabajos = Trabajos(carpeta)
    ya = {(v.get("index")) for v in trabajos.datos.values() if v.get("estado") in ("mandado", "hecho", "hecho_sin_bajar")}
    nuevas = [r for r in peticiones if r["index"] not in ya]
    est = estimar(nuevas, cfg)
    if not peticiones and not any(v.get("estado") in ("mandado", "hecho_sin_bajar") for v in trabajos.datos.values()):
        return {"nada_que_mandar": True, "nota": "no hay tandas: lanza antes `plan.py produccion`"}
    if not confirmo:
        return {"sin_mandar": True, "peticiones_nuevas": len(nuevas), "en_marcha_de_antes": len(peticiones) - len(nuevas),
                "estimacion": est, "siguiente": "enséñale el coste al usuario y, con su sí, repite con --confirmo"}
    faltan = []
    if any(clase_de(r["params"]) != "voz" for r in nuevas) and cfg["destino"] == "cloud" and not cfg.get("api_key"):
        faltan.append("COMFY_API_KEY (platform.comfy.org)")
    if any(clase_de(r["params"]) == "voz" for r in nuevas) and not cfg.get("eleven_key"):
        faltan.append("ELEVENLABS_API_KEY")
    if faltan:
        return {"error": "faltan llaves: " + ", ".join(faltan)}
    res = correr(tandas, carpeta, proy, solo, cfg)
    salida: dict = {"estimacion_de_lo_mandado": est, "nuevos": len(res["resultados"]), "fallos": res["fallos"]}
    if res["resultados"]:
        ruta = carpeta / f"resultados-{time.strftime('%Y%m%d-%H%M%S')}.json"
        escribir_json(ruta, res["resultados"])
        from produccion import recoger  # noqa: PLC0415
        rec = recoger(proy, ruta)
        salida["recoger"] = rec
        salida.update(_hojas(proy, rec, res["resultados"]))
    salida["siguiente"] = "otra vez `plan.py produccion` hasta que diga terminado"
    return salida


def orden_enviar(tandas: list[Path], resultados: Path, confirmo: bool, proy: Path | None) -> dict:
    cfg = config()
    peticiones = [r for t in tandas for r in (leer_json(t, {}) or {}).get("requests") or []]
    est = estimar(peticiones, cfg)
    if not confirmo:
        return {"sin_mandar": True, "peticiones": len(peticiones), "estimacion": est}
    carpeta = (tandas[0].parent.parent / "comfy") if tandas else Path.cwd() / "comfy"
    res = correr(tandas, carpeta, proy, None, cfg)
    previos = leer_json(resultados, []) or []
    escribir_json(resultados, previos + res["resultados"])
    return {"resultados": str(resultados), "nuevos": len(res["resultados"]), "fallos": res["fallos"]}


def _workflows_de_muestra(cfg: dict) -> dict:
    return {
        "imagen_t2i.json": wf_imagen("<PROMPT>", *medidas_imagen("16:9"), [], 1, cfg),
        "imagen_refs.json": wf_imagen("<PROMPT con <Picture 1> y <Picture 2>>", *medidas_imagen("16:9"), ["<REF_1>", "<REF_2>"], 1, cfg),
        "clip_r2v.json": wf_clip("<PROMPT>", 10, "16:9", ["<REF_1>", "<REF_2>"], 1, cfg),
        "clip_t2v.json": wf_clip("<PROMPT>", 10, "16:9", [], 1, cfg),
    }


def orden_comprobar(proy: Path | None) -> dict:
    cfg = config()
    res: dict = {"destino": cfg["destino"], "url": cfg["url"], "llave_comfy": bool(cfg.get("api_key")),
                 "llave_elevenlabs": bool(cfg.get("eleven_key")), "escalado": cfg["escalado"],
                 "encoder": "int8" if cfg["texto_int8"] else "nvfp4"}
    if cfg["destino"] == "cloud" and not cfg.get("api_key"):
        res["aviso"] = "Sin COMFY_API_KEY no se puede usar Comfy Cloud por API (hace falta plan Standard o superior)."
    try:
        info = Comfy(cfg).info_nodos()
    except (RuntimeError, OSError, urllib.error.URLError) as e:
        res["comfy"] = f"no responde: {e}"
        return res
    faltan_nodos, faltan_modelos = set(), set()
    for wf in _workflows_de_muestra(cfg).values():
        for nodo in wf.values():
            ct = nodo["class_type"]
            if ct not in info:
                faltan_nodos.add(ct)
                continue
            req = {**(info[ct].get("input", {}).get("required") or {}), **(info[ct].get("input", {}).get("optional") or {})}
            for campo in ("unet_name", "clip_name", "vae_name"):
                if campo in nodo["inputs"] and campo in req:
                    opciones = req[campo][0] if isinstance(req[campo], list) and req[campo] else []
                    if isinstance(opciones, list) and opciones and nodo["inputs"][campo] not in opciones:
                        faltan_modelos.add(nodo["inputs"][campo])
    res["comfy"] = "responde"
    res["nodos_que_faltan"] = sorted(faltan_nodos)
    res["modelos_que_faltan"] = sorted(faltan_modelos)
    res["listo"] = not faltan_nodos and not faltan_modelos
    if proy:
        voz = {}
        try:
            import plan as pl  # noqa: PLC0415
            voz = pl.leer(proy / "plan.txt").get("voz") or {}
        except Exception:  # noqa: BLE001
            pass
        res["voz_del_plan"] = voz.get("id") or "sin @voz en plan.txt"
    return res


REPOS_HF = ["Comfy-Org/MiniMax-H3", "Comfy-Org/MiniMax-H3-Image", "Comfy-Org/SeedVR2"]
# Las direcciones que traen los templates oficiales (workflow_templates de Comfy-Org, diciembre de 2026)
URL_HF = {
    "minimax_h3_ref2va_pruned_int8_convrot.safetensors": "Comfy-Org/MiniMax-H3/resolve/main/diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
    "minimax_h3_fl2va_pruned_int8_convrot.safetensors": "Comfy-Org/MiniMax-H3/resolve/main/diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors",
    "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors": "Comfy-Org/MiniMax-H3/resolve/main/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
    "qwen3vl_32b_minimax_h3_int8_convrot.safetensors": "Comfy-Org/MiniMax-H3/resolve/main/text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
    "minimax_h3_video_vae_int8_convrot.safetensors": "Comfy-Org/MiniMax-H3/resolve/main/vae/minimax_h3_video_vae_int8_convrot.safetensors",
    "minimax_h3_audio_vae_fp32.safetensors": "Comfy-Org/MiniMax-H3/resolve/main/vae/minimax_h3_audio_vae_fp32.safetensors",
    "minimax_h3_image_pruned_int8_convrot.safetensors": "Comfy-Org/MiniMax-H3-Image/resolve/main/diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors",
    "minimax_h3_image_vae_fp16.safetensors": "Comfy-Org/MiniMax-H3-Image/resolve/main/vae/minimax_h3_image_vae_fp16.safetensors",
    "seedvr2_3b_int8_convrot.safetensors": "Comfy-Org/SeedVR2/resolve/main/diffusion_models/seedvr2_3b_int8_convrot.safetensors",
    "seedvr2_ema_vae_fp16.safetensors": "Comfy-Org/SeedVR2/resolve/main/vae/seedvr2_ema_vae_fp16.safetensors",
}
CARPETA_DE = {"h3_r2v": "diffusion_models", "h3_t2v": "diffusion_models", "h3i": "diffusion_models", "seedvr2": "diffusion_models",
              "h3_texto": "text_encoders", "h3_texto_int8": "text_encoders", "h3i_texto": "text_encoders",
              "h3_vae": "vae", "h3_vae_audio": "vae", "h3i_vae": "vae", "seedvr2_vae": "vae"}


def orden_modelos(comfyui: Path, bajar: bool) -> dict:
    """Para un ComfyUI propio (un pod): qué modelos hacen falta, dónde están en Hugging Face y, con --bajar, los baja a
    su carpeta. Busca cada archivo por su nombre en los repositorios oficiales de Comfy-Org."""
    cfg = config()
    m = cfg["modelos"]
    claves = [k for k in m if k in CARPETA_DE and not (k == "h3_texto" and cfg["texto_int8"]) and not (k == "h3_texto_int8" and not cfg["texto_int8"])]
    if str(cfg.get("escalado")) != "seedvr2":
        claves = [k for k in claves if not k.startswith("seedvr2")]
    arbol: dict[str, str] = dict(URL_HF)
    for repo in (REPOS_HF if any(m[k] not in URL_HF for k in claves) else []):     # solo si se cambió algún modelo
        try:
            for f in _json(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=1", timeout=120):
                if f.get("type") == "file":
                    arbol.setdefault(Path(f["path"]).name, f"{repo}/resolve/main/{f['path']}")
        except (RuntimeError, OSError, urllib.error.URLError) as e:
            log(f"[comfy] no pude listar {repo}: {e}")
    plan, faltan = [], []
    for k in dict.fromkeys(claves):
        nombre = m[k]
        destino = comfyui / "models" / CARPETA_DE[k] / nombre
        url = arbol.get(nombre)
        plan.append({"modelo": k, "archivo": nombre, "carpeta": CARPETA_DE[k], "esta": destino.is_file() and destino.stat().st_size > 0,
                     "url": f"https://huggingface.co/{url}" if url else None})
        if not url and not destino.is_file():
            faltan.append(nombre)
    if bajar:
        for x in plan:
            if x["esta"] or not x["url"]:
                continue
            destino = comfyui / "models" / x["carpeta"] / x["archivo"]
            log(f"[comfy] bajando {x['archivo']}…")
            fuente = _abrir(x["url"], timeout=3600)
            tmp = destino.with_name(destino.name + ".parcial")
            destino.parent.mkdir(parents=True, exist_ok=True)
            with fuente as r, open(tmp, "wb") as out:
                while True:
                    trozo = r.read(8 << 20)
                    if not trozo:
                        break
                    out.write(trozo)
            tmp.replace(destino)
            x["esta"] = True
    return {"comfyui": str(comfyui), "modelos": plan, "sin_encontrar_en_hf": faltan}


def orden_estado(proy: Path) -> dict:
    t = Trabajos(proy / "higgsfield" / "comfy")
    cuenta: dict = {}
    for v in t.datos.values():
        cuenta[v.get("estado", "?")] = cuenta.get(v.get("estado", "?"), 0) + 1
    return {"trabajos": cuenta, "con_error": [f"{v.get('clase')} {v.get('index')}: {v.get('detalle', '')[:160]}"
                                              for v in t.datos.values() if v.get("estado") in ("error", "perdido")]}


def main() -> int:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("comprobar")
    c.add_argument("--proyecto", default="")
    p = sub.add_parser("producir")
    p.add_argument("--proyecto", required=True)
    p.add_argument("--confirmo", action="store_true", help="manda de verdad (gasta)")
    p.add_argument("--solo", default="", help="voz,imagenes,video")
    e = sub.add_parser("enviar")
    e.add_argument("--tanda", action="append", required=True)
    e.add_argument("--resultados", required=True)
    e.add_argument("--proyecto", default="")
    e.add_argument("--confirmo", action="store_true")
    s = sub.add_parser("estado")
    s.add_argument("--proyecto", required=True)
    w = sub.add_parser("workflows")
    w.add_argument("--carpeta", required=True)
    mo = sub.add_parser("modelos")
    mo.add_argument("--comfyui", required=True, help="la carpeta de ComfyUI (la de main.py)")
    mo.add_argument("--bajar", action="store_true")
    a = ap.parse_args()
    if a.orden == "comprobar":
        res = orden_comprobar(Path(a.proyecto).resolve() if a.proyecto else None)
    elif a.orden == "producir":
        mapa = {"voz": "voz", "imagenes": "imagen", "imagen": "imagen", "video": "video", "clips": "video"}
        solo = {mapa[x.strip()] for x in a.solo.split(",") if x.strip() in mapa} or None
        res = orden_producir(Path(a.proyecto).resolve(), a.confirmo, solo)
    elif a.orden == "enviar":
        res = orden_enviar([Path(x).resolve() for x in a.tanda], Path(a.resultados).resolve(), a.confirmo,
                           Path(a.proyecto).resolve() if a.proyecto else None)
    elif a.orden == "estado":
        res = orden_estado(Path(a.proyecto).resolve())
    elif a.orden == "modelos":
        res = orden_modelos(Path(a.comfyui).resolve(), a.bajar)
    else:
        carpeta = Path(a.carpeta)
        cfg = config()
        for nombre, wf in _workflows_de_muestra(cfg).items():
            escribir_json(carpeta / nombre, wf)
        res = {"escritos": sorted(_workflows_de_muestra(cfg)), "carpeta": str(carpeta)}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 1 if res.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
