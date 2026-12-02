# Producción con ComfyUI y ElevenLabs (el proveedor de serie)

Las imágenes y los clips salen de **ComfyUI** (Comfy Cloud o un ComfyUI propio en una GPU rentada) y la voz de la
**API de ElevenLabs**. Lo manda todo `scripts/comfy.py`. El resto del recorrido no cambia: `plan.py produccion` escribe
las mismas tandas (`higgsfield/tandas/`), `produccion.py recoger` deja cada archivo en su sitio, y se sacan las mismas
hojas de revisión. La carpeta se sigue llamando `higgsfield/` para no romper ningún script ni ningún proyecto anterior.

Para volver a Higgsfield en un proyecto: `@modelos proveedor=higgsfield` en `plan.txt` y `references/higgsfield.md`.

## Qué modelo hace qué

| Qué | Modelo (ComfyUI) | Notas |
|---|---|---|
| Fichas, lugares, texturas, ilustraciones, fotos | **MiniMax H3 Image** (6 pasos, ~4 MP: 2560×1440 en 16:9) | Con referencias (lugar, personajes) cada una es `<Picture n>`; `comfy.py` traduce solo el «reference image n» de los prompts |
| Clips (metraje con varios planos, `HARD CUT`) | **MiniMax H3**: R2V si el clip lleva lugar o personajes, T2V si no. Con sonido ambiente | Es el mismo modelo para el que están escritos los prompts. 24 fps nativos, de 5 a 15 s. Se genera a 1024×576 |
| Escalado del clip a 1920×1080 | **SeedVR2 3B INT8** (`escalado: seedvr2`) | `lanczos` es más rápido y más blando; `no` lo deja a 1024×576 |
| Voz | **ElevenLabs** `eleven_v4_turbo` (mitad de precio que v4; el mismo que usa la fábrica) | `@voz variante=elevenlabs_v4` → `eleven_v4`; `variante=elevenlabs_v2` → `eleven_multilingual_v2` (el más estable en locución larga, por si v4 Turbo cambia de tono entre bloques); `@voz modelo=<model_id>` fuerza otro |

Los workflows (formato API, validados contra ComfyUI 0.30+) están en `assets/comfy/` y salen de los templates oficiales
de Comfy-Org (`video_minimax_h3_r2v`, `video_minimax_h3_t2v`, `image_minimax_h3_image_edit`,
`utility_seedvr2_3b_int8_upscale_video`) sin el ampliador de prompts ni los interruptores de la interfaz. `comfy.py`
los construye en cada petición; los archivos son para verlos o abrirlos en ComfyUI.

**Licencia**: MiniMax H3 abierto no se puede usar en Estados Unidos, la UE, Reino Unido ni Corea del Sur. En Comfy Cloud
las generaciones incluyen derechos comerciales. En una GPU propia rige la licencia comunitaria de MiniMax: léela antes
de entregar a un cliente (y si el cliente es de un país excluido, no sirve).

## Preparar (una vez)

```bash
# Comfy Cloud: plan Standard o superior (el gratuito no tiene API). La llave, en platform.comfy.org
export COMFY_API_KEY=…            # Windows PowerShell: $env:COMFY_API_KEY="…"
export ELEVENLABS_API_KEY=…
"$PY" "<SKILL_DIR>/scripts/comfy.py" comprobar --proyecto "<PROYECTO>"   # nodos y modelos en el destino, llaves, voz del plan
```

En `plan.txt`, la voz de ElevenLabs y su acento:

```
@voz id=<voice_id de ElevenLabs> acento=mx
```

`acento=mx` (o `latam`) le dice a `acento.py` que el seseo es lo correcto: deja de contarlo como fallo y sigue midiendo
las eses caídas y las vocales estiradas. Sin él, la vara es el castellano de España.

Las llaves también pueden ir en `<HOME de la skill>/comfy.json` (`api_key`, `elevenlabs_api_key`), junto con lo demás
que se puede ajustar: `destino`, `url`, `concurrencia`, `escalado`, `pasos_video`, `modelos{…}` y las tarifas de la
estimación. Las variables de entorno mandan sobre el archivo.

## El ciclo

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" produccion --proyecto "<PROYECTO>"      # las tandas y su coste estimado
"$PY" "<SKILL_DIR>/scripts/comfy.py" producir --proyecto "<PROYECTO>"       # SIN mandar: dólares y horas de GPU
#   enseñar el coste al usuario; con su sí:
"$PY" "<SKILL_DIR>/scripts/comfy.py" producir --proyecto "<PROYECTO>" --confirmo
```

`producir --confirmo` manda todas las tandas (la voz de una en una a ElevenLabs; imágenes y clips a ComfyUI, hasta
`concurrencia` a la vez), espera, baja, llama a `produccion.py recoger` y rehace las hojas:
`higgsfield/imagenes/hoja.jpg` (contacto) y `higgsfield/clips/revision/kNN.jpg` (5 fotogramas por clip), además de las
`hoja-N.jpg` de planos de siempre. Después, otra vez `plan.py produccion`, hasta `"terminado": true`. Primera vuelta:
voz, texturas, fichas y lugares; segunda: fotos y clips (llevan de referencia las fichas y lugares de la primera).

Mientras tanto, `comfy.py estado --proyecto …` dice cómo va sin mandar nada. `--solo voz` (o `imagenes`, `video`)
limita una vuelta a un tipo.

### Las reglas

- **Nada se manda sin `--confirmo`**, y `--confirmo` solo después de enseñar el coste al usuario y tener su sí.
- **Cada petición se manda una vez.** El `job_id` se apunta en `higgsfield/comfy/trabajos.json` nada más mandarla. Si
  la sesión se corta, `producir --confirmo` otra vez espera a lo que ya estaba en marcha y baja lo que quedó sin bajar;
  no lo vuelve a pagar. Solo se repite lo que acabó en error.
- Un trabajo que pasa de `tope_min` (45 min) se da por **perdido** y no se reenvía solo: míralo en la cola de ComfyUI
  antes de pedirlo otra vez (puede haber terminado).
- Las imágenes que aporta el usuario como referencia: cópialas a `higgsfield/imagenes/lugar-<id>.png` (o `ficha-…`).
  No hace falta subirlas a mano ni apuntar ningún `job_id`: `comfy.py` las sube cuando un clip o una foto las usa.

### La cata de voz

```bash
"$PY" "<SKILL_DIR>/scripts/voz.py" cata --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/comfy.py" enviar --tanda "<PROYECTO>/voz/cata/tandas/cata-01.json" [--tanda …] \
      --resultados "<PROYECTO>/voz/cata/r.json" [--confirmo]
"$PY" "<SKILL_DIR>/scripts/voz.py" cata-recoger --proyecto "<PROYECTO>" --resultados "<PROYECTO>/voz/cata/r.json"
```

## Comfy Cloud o un ComfyUI propio

| | Comfy Cloud (`COMFY_DESTINO=cloud`, de serie) | ComfyUI propio (`COMFY_DESTINO=local`) |
|---|---|---|
| Dónde | cloud.comfy.org, RTX PRO 6000 (96 GB) | un pod de RunPod/Vast.ai con 4090/5090, o cualquier ComfyUI |
| Coste | créditos del plan: ~4,5 $ por hora de GPU | lo que cueste la hora del pod (encendido todo el rato) |
| Preparar | nada: los modelos ya están | `scripts/preparar_pod.sh --con-comfy` (ComfyUI y ~70 GB de modelos) |
| Licencia de H3 | comercial incluida | la comunitaria de MiniMax |
| Codificador de texto de H3 | NVFP4 (Blackwell) | INT8 en GPU anteriores (`texto_int8`, automático en `local`) |

El conector es el mismo: cambian `COMFY_DESTINO`, `COMFY_URL` y la llave. En un pod, `COMFY_URL` es
`http://127.0.0.1:8188` si las tandas se mandan desde el propio pod, o la URL pública de su puerto 8188.

## La estimación

`producir` sin `--confirmo` y `plan.py revisar` (`coste_estimado_comfy`) calculan con `s_gpu_por_s_video` (21 s de GPU
por segundo de clip, medido por terceros en una 5090 con escalado), `s_gpu_por_imagen` (25) y `usd_hora_gpu` (4,54).
**Tras la primera vuelta real, corrígelos en `comfy.json`** con lo que diga el uso de Comfy Cloud: la estimación es
eso, una estimación. Orientación para 15 minutos (unos 450 s de clips y 50 imágenes): unas 3-4 h de GPU y la voz
(~13 000 letras, dentro del plan Creator de ElevenLabs).

## Errores frecuentes

| Qué dice | Qué es | Qué hacer |
|---|---|---|
| `faltan llaves` | No hay `COMFY_API_KEY` o `ELEVENLABS_API_KEY` | Ponerlas (arriba) |
| `ComfyUI no acepta el workflow` con `node_errors` | Falta un nodo o un modelo en el destino | `comfy.py comprobar`; en un pod, `comfy.py modelos --comfyui … --bajar` |
| `ElevenLabs HTTP 401/403` | Llave mala o plan sin API | Revisar la llave y el plan |
| `ElevenLabs HTTP 400` con `language_code` | Ese modelo no admite fijar el idioma | Quitar `codigo_idioma=` de `@voz` |
| Clip en `error` por memoria con `escalado: seedvr2` | Clip largo en una GPU de 24 GB | `escalado: lanczos` en comfy.json para ese destino |
| `perdido` | Más de 45 min sin terminar | Mirar la cola de ComfyUI; no reenviar a ciegas |
