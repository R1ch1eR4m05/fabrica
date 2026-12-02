# Modo short vertical (9:16, 45-60 s): los planos 3D de un short de la fábrica

La skill entera está hecha para documentales horizontales de 10-20 minutos. Un short es otra cosa: lo arma la fábrica
(estilo Corporativo: material real, voz de ElevenLabs, subtítulos, música, QA y GHL), y la skill solo pone **los planos
3D**, renderizados en vertical. Aquí no hay `plan.txt`, ni montaje, ni `sustituye.py`: el guion es el de la fábrica
(`proyectos/<id>/guion.json`) y cada plano 3D termina como un archivo de su `material/`.

## Qué es un plano 3D en el guion

Una escena (o una toma de la ráfaga) con:

```json
{ "voz": "Cuatrocientos metros cuadrados de pantalla. Dos meses.",
  "fuente": "3D-e01.mp4",
  "tresd": { "id": "e01", "familia": "cifra", "segundos": 4.5, "texto": "400 m²", "clave": true, "idea": "…" } }
```

- `familia`: el módulo `tresd/lib/p_<familia>.py` que lo construye (el mismo contrato de siempre, `references/3d-pieza.md`).
- `segundos`: lo que dura el plano. La fábrica lo recorta a lo que dure su voz: deja medio segundo de más.
- Todo lo demás (`texto`, `clave`, `idea`, `cifra`, `datos`…) llega a `pieza(e, f0)` dentro de `e`.

## El recorrido

```bash
"$PY" "$T3/short.py" preparar --proyecto "<FABRICA>/proyectos/<id>" [--serie "<FABRICA>/proyectos/<primero>"]
#   el primero de una serie: diseña el mundo (BIBLIA.md, mundo.json, lib/escenario.py) como en references/3d-mundo.md
#   y enséñale al usuario 2-3 fotogramas con la pieza de demostración ANTES de construir familias
#   las familias que falten: tresd/lib/p_<familia>.py
"$PY" "$T3/rb.py" --proyecto "<…>/proyectos/<id>" -- --id e01 --stills 1,60,130 --pct 50     # mirarlos; enseñar una selección
"$PY" "$T3/rb.py" --proyecto "<…>/proyectos/<id>" -- --id e01 --anim                         # cada plano, de uno en uno
"$PY" "$T3/short.py" clips --proyecto "<…>/proyectos/<id>"                                    # → material/3D-e01.mp4 …
"$PY" "$T3/short.py" estado --proyecto "<…>/proyectos/<id>"
```

Después, en la fábrica, «Sacar el video» de ese proyecto. Las reglas de la cola siguen valiendo: un solo Blender a la vez
(rb.py ya lo garantiza), la gráfica se comprueba antes de cada toma, y antes de renderizar se dice cuánto va a tardar
(fotogramas × segundos por fotograma de `blender.py --medir`). A 30 fps, un short con 16 s de 3D son ~480 fotogramas.

## Lo que cambia en vertical

- `short.py preparar` pone `"formato": "9:16"` y `"fps": 30` en `tresd/mundo.json`; la caja 3D renderiza entonces a
  1080×1920 (`comun.RES`). Si el proyecto ya tenía una caja vieja, `iniciar.py --actualiza-caja` trae la que sabe de
  formatos.
- **La cámara se piensa para un cuadro alto.** Una pieza horizontal vista en vertical se corta por los lados. Apila en
  vertical (la cifra arriba, su etiqueta debajo), prefiere grúas y paneos verticales a travellings laterales, y deja lo
  que se lee en la franja central (y ≈ 25-75 % del alto): arriba y abajo los tapan la interfaz de Reels/TikTok y los
  subtítulos de la fábrica.
- **Texto grande y corto:** 1-3 palabras por objeto, que se lean en un celular. Lo que se lee, 1,2 s quieto.
- Todas las demás normas de imagen de `references/3d-mundo.md` siguen: nada de manos ni personas en 3D, el texto que se
  lee es verdad o no está, cada recurso como mucho 3-4 veces en la serie.

## Series

Una serie comparte el mundo: la superficie, la luz, la paleta, el atrezo y las familias. El primer short de la serie lo
diseña y lo apunta en `tresd/BIBLIA.md`; los siguientes se preparan con `--serie <primer short>`, que copia su carpeta 3D
sin renders, y solo escriben sus planos. Lo que el usuario corrija en un short se apunta en la BIBLIA del primero y vale
para los siguientes.

## Lo que NO va en 3D

El material real (el producto, la obra, el equipo) va con su video o su foto. Una toma de cine sin texto (un estadio
lleno, una ciudad de noche) puede ir con MiniMax H3 (`wan` en el guion, motor «comfy» en la fábrica), con el costo
enseñado y confirmado en el panel.
