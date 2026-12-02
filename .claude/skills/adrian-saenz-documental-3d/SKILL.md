---
name: adrian-saenz-documental-3d
description: >-
  Crea documentales de 10 a 20 minutos para YouTube con toda la capa gráfica en 3D de verdad. Hace lo
  mismo que adrian-saenz-documental (investiga, escribe el guion, genera las imágenes y los clips con
  ComfyUI y la voz con ElevenLabs, monta con HyperFrames) y, además, rehace cada gráfico (cifras, citas, mapas, documentos,
  pantallas, títulos) como una escena 3D en Blender: un escenario diseñado para ese tema, cámara que
  viaja de pieza en pieza y enlaces exactos con el metraje, sin mover los tiempos de la voz. Es la
  versión para vídeos pesados: pide un ordenador con gráfica dedicada, como mínimo una NVIDIA RTX
  4060 Ti o equivalente (8 GB), y horas de render en ese ordenador. Windows y Mac con Apple Silicon.
  Úsala cuando el usuario pida un documental «en 3D», «con Blender», «pesado», «con gráficos 3D» o
  «con calidad de cine», o quiera pasar a 3D los gráficos de un documental ya hecho. Si no pide 3D,
  tiene prisa o su gráfica no llega, usa la ligera, adrian-saenz-documental.
---

# Documental pesado: el mismo recorrido, con los gráficos en 3D

Entra una idea, un artículo, un guion, un vídeo de referencia o un documental ya montado; sale un MP4 narrado de
10 a 20 minutos en el que el metraje es de MiniMax H3 (ComfyUI) y **cada gráfico es una escena 3D** renderizada en el
ordenador del usuario (o en una GPU rentada): un objeto sobre un escenario, fotografiado en macro, que cuenta una idea mientras el
narrador la dice.

Es la skill de vídeos ligeros (`adrian-saenz-documental`) entera, más una fase 3D. No depende de ella: aquí está
todo. Si el usuario no quiere o no puede hacer el 3D, los pasos 1 a 9 de `references/flujo-base.md` dan el
documental ligero completo.

## Qué pide (dilo antes de empezar)

| | |
|---|---|
| Gráfica | Dedicada, como mínimo **NVIDIA RTX 4060 Ti o equivalente (8 GB)**. Lo comprueba `blender.py --comprobar` |
| Tiempo | Horas de render en ese ordenador, de un plano en uno: unos 8 minutos de 3D son 3-8 horas según la gráfica |
| Disco | Unos 2 MB por fotograma mientras se trabaja: 25 GB para 8 minutos de 3D |
| Programas | Blender (se baja de su web oficial, **con permiso**, a una carpeta propia) y lo de la versión ligera (Python, Node, FFmpeg, HyperFrames: se instalan solos) |
| Sistema | Windows o Mac con Apple Silicon. Medido en Windows con NVIDIA; en Mac, el tiempo lo dice la primera prueba |
| Generación | **Comfy Cloud** (plan Standard o superior, con su llave de API) o un ComfyUI propio en una GPU rentada, y la **API de ElevenLabs** para la voz. Lo que lleva letras o pantallas no se genera, se renderiza. `references/comfy.md` |

El render 3D se hace en el ordenador del usuario con el perfil `local-seguro` si su gráfica es de 8 GB, o en una GPU
rentada con `nube-ultra` si `blender.py --probar-gpu` confirma allí que EEVEE dibuja con la NVIDIA
(`references/3d-render.md` §1). Si no hay dónde, se le dice y se le ofrece el vídeo sin 3D: no se improvisa otra cosa.

## Quién hace qué

| Quién | Hace |
|---|---|
| Tú (el modelo principal) | Lo de la versión ligera (ángulo, guion, dirección de arte, plan, montaje, revisión) y, en el 3D: **el mundo**, la dirección plano a plano, mirar cada hoja y decidir |
| Subagentes (si tienes `Agent`) | La lectura de fuentes y la vigilancia de `comfy.py producir` (baratos); en el 3D, **uno por familia de piezas**, con la biblia del vídeo como encargo |
| ComfyUI (`scripts/comfy.py`) | Las imágenes (MiniMax H3 Image) y los clips de lo que no lleva texto (MiniMax H3, escalados a 1080p con SeedVR2) |
| ElevenLabs (por API, desde `comfy.py`) | La voz |
| Blender, sin ventana y manejado desde Python | Cada plano gráfico, uno a uno |
| HyperFrames | El montaje, las capas de texto que van encima y los planos que se queden en 2D |
| Los scripts | Tiempos, encargos, cola de renders, sustitución en el montaje, comprobaciones |

- `SKILL_DIR`: la carpeta de este SKILL.md. `PY`: el `python_skill` que devuelve el preparador (entre comillas; en
  PowerShell, delante `&`). `PROYECTO`: `documentales/<slug>/` en la carpeta de trabajo.
- `T3`: `<SKILL_DIR>/scripts/tresd`, las herramientas de la fase 3D. Todas reciben `--proyecto "<PROYECTO>"` y
  llevan su ayuda en la cabecera.
- Lo que es de cada vídeo vive en `<PROYECTO>/tresd/`: su biblia 3D, su escenario, sus familias, sus renders.

## El recorrido

| # | Paso | Lee antes |
|---|---|---|
| 1 | **Preparar**: instalar lo de la skill y comprobar gráfica y Blender. Pedir permiso para bajarlo | `references/flujo-base.md` §1 · `references/3d-render.md` §1 |
| 2 | **Lo que pides al empezar** (casi solo la voz) y **3 investigar**, **4 guion** | `references/flujo-base.md` §2-4 · `references/guion.md` |
| 5 | **Dirección de arte**: el mundo del vídeo (paleta, tipografías, look, pruebas reales) | `references/direccion-de-arte.md` · `variedad.md` · `recursos.md` |
| 6 | **Guion técnico y maqueta**. Lo que lleva letras o pantallas se planifica como pieza, no como clip. Enseñar maqueta y coste; **OK del usuario** | `references/plan.md` · `intro.md` |
| 7 | **Producción con ComfyUI y ElevenLabs** (`comfy.py producir`, con el coste enseñado y el sí del usuario): la voz primero | `references/comfy.md` · `voz.md` (Higgsfield, solo con `@modelos proveedor=higgsfield`: `higgsfield.md`) |
| 7b | **A la vez: el mundo 3D** y las familias de piezas, probadas plano a plano | `references/3d-mundo.md` · `3d-pieza.md` · `3d-render.md` §2-6 |
| 8 | Con la voz real: **auditar los clips**, encargos definitivos, enlaces, sonidos y **ensayo** | `references/3d-render.md` §4-9 |
| 9 | **La cola de renders**, suelta de la sesión, y su **revisión a tamaño real** | `references/3d-render.md` §10-11 |
| 10 | **Montaje con el 3D** (sin mover tiempos), banda sonora, render y revisión del vídeo | `references/3d-render.md` §12 · `flujo-base.md` §8 |
| 11 | **Entrega**, parcial o final | `references/3d-render.md` §13-14 · `flujo-base.md` §9 · `usuario.md` |

Si llega un **documental ligero ya montado** para pasar a 3D, se entra por el paso 7b: su plan, su voz y sus
tiempos no se tocan.

Si lo que llega es **un short vertical de la fábrica** (estilo Corporativo, 9:16, 45-60 s, escenas con `tresd`), no se
sigue este recorrido: la fábrica arma el video y aquí solo se hacen sus planos 3D en vertical, con `tresd/short.py`
(`references/short.md`).

Lee cada referencia cuando toque su paso, no todas al principio. `references/flujo-base.md` es el recorrido de la
versión ligera con sus órdenes y sus reglas; `references/3d-render.md`, el de la fase 3D.

## La fase 3D, de un vistazo

```bash
"$PY" "$T3/blender.py" --comprobar                         # gráfica, Blender, disco. Sin Blender: preguntar → --instalar
"$PY" "$T3/blender.py" --perfil local-seguro               # portátil de 8 GB (o nube-ultra en una GPU rentada, tras --probar-gpu)
"$PY" "$T3/iniciar.py" --proyecto "<PROYECTO>"             # crea <PROYECTO>/tresd/ (caja 3D, escenario de arranque, fichas)
#   diseñar el mundo → tresd/BIBLIA.md, tresd/mundo.json, tresd/lib/escenario.py
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --demo --stills 1,40,72 --pct 100      # probar el mundo y medir el ordenador
"$PY" "$T3/clips_hoja.py" --proyecto "<PROYECTO>"          # auditar los clips: lo que lleve texto → tresd/extras.json
"$PY" "$T3/encargos.py" --proyecto "<PROYECTO>"            # los planos que se rehacen, con sus tiempos de voz
#   una familia, un módulo tresd/lib/p_<familia>.py con pieza(e, f0); probar cada plano:
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --id c01p013 --stills 1,90,186 --pct 50
"$PY" "$T3/enlaces_plan.py" --proyecto "<PROYECTO>"        # los enlaces elegidos con el vídeo real
"$PY" "$T3/sonidos_plan.py" --proyecto "<PROYECTO>"
"$PY" "$T3/ensayo.py" --proyecto "<PROYECTO>"              # monta todo SIN renderizar: errores y enlaces que no caben
"$PY" "$T3/lanzar.py" cola --proyecto "<PROYECTO>" -- --todos       # renders finales, sueltos de la sesión; estado · parar · seguir
"$PY" "$T3/revisa.py" --proyecto "<PROYECTO>" --todos      # hojas de conjunto
"$PY" "$T3/recortes.py" --proyecto "<PROYECTO>" --ids …    # cada plano a tamaño real, por recortes
"$PY" "$T3/luz_clips.py" --proyecto "<PROYECTO>"          # al acabar la cola: 3 fotogramas y la luz de cada clip
"$PY" "<SKILL_DIR>/scripts/plan.py" montar --proyecto "<PROYECTO>"
"$PY" "$T3/sustituye.py" --proyecto "<PROYECTO>"           # cada gráfico pasa a ser su clip 3D; siempre detrás de montar
"$PY" "<SKILL_DIR>/scripts/banda.py" --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/render.py" --proyecto "<PROYECTO>" --calidad borrador
```

## Las reglas de la fase 3D

Salen de lo que falló haciendo el primer vídeo y de lo que corrigió su cliente al verlo a pantalla completa. Cada
una lleva su porqué para que la apliques también donde aquí no llega.

- **Un solo render de Blender a la vez.** Con dos a la vez, la gráfica se cayó dos veces (una reinició el equipo,
  otra quedó «perdida» hasta reiniciar) y no rindió más. Nunca se lanza Blender a mano: siempre `rb.py` o la cola,
  que comparten un único cerrojo para todo el ordenador. Si está ocupada, se espera.
- **La gráfica se comprueba antes de cada toma.** Si no responde, la cola se para sola: no se relanza nada, se le
  dice al usuario (reiniciar el equipo lo decide él) y después se sigue por donde iba.
- **La cola se lanza suelta y se reanuda.** Dura horas y una sesión se corta. `lanzar.py` la deja como proceso
  independiente con su registro; la cola salta lo hecho y continúa las tomas a medias. No se consulta en bucle.
- **Ensayo antes de renderizar.** `ensayo.py` monta cada toma sin pedir un fotograma: caza en segundos los errores
  de código y los enlaces que «no caben», que de otro modo aparecen a las tres horas.
- **Se revisa a tamaño completo y por recortes.** Los fallos de geometría (un objeto cortado por el cuadro, dos que
  se cruzan, un canto duplicado, algo que flota) no se ven en miniatura; el espectador sí los ve. `recortes.py`
  sobre el primer fotograma, el central y el último de cada plano. Lo que no se arregle bien, se quita.
- **Lo que lleva letras, cifras o interfaces se hace con render, no con la IA de vídeo.** La generación de vídeo
  escribe galimatías. Se planifica así desde el plan, y los clips generados se auditan uno a uno; los que lleven
  texto pasan a 3D.
- **Sin manos ni personas en 3D.** Lo que hacía una mano lo cuenta el objeto: la tecla baja sola, el móvil recibe
  la llamada, el documento se desliza. Las personas reales, solo en sus fotos reales.
- **El texto que se lea es verdad o no está.** Lo que dice el narrador, rótulos genéricos y ciertos, y barras donde
  iría texto que no se conoce. Ni nombres, ni números, ni mensajes inventados; ni documentos reales falsificados.
- **Las cantidades, en cifras**: «20-29 años», «3,5 %». Se leen de un golpe de vista.
- **Cada vídeo, su mundo 3D.** El escenario sale del tema, como el estilo; el de los ejemplos es de otra historia y
  no se copia. Dos o tres registros visuales y nada fuera de ellos. Ningún recurso más de tres o cuatro veces, ni
  dos seguidas.
- **Cada plano es un objeto que cuenta la idea**, no unas letras en 3D; el texto forma parte del objeto, entra
  cuando se dice y se lee (grande, en foco, de frente, 1,2 s quieto).
- **Los tiempos no se mueven.** El 3D ocupa exactamente los fotogramas del gráfico que sustituye. Por eso la voz se
  cierra antes de la cola, y `sustituye.py` va siempre detrás de `plan.py montar`.
- **La voz se comprueba con un párrafo largo**, midiendo el acento (`acento.py`), no con una frase suelta: hay
  voces que solo se van al locutar largo. Y **lo que haya que escuchar se entrega en archivos**.
- **Blender se baja con permiso**, de su web oficial, en la versión fijada y comprobando su huella.
- **Nada se genera sin enseñar antes el coste.** `comfy.py producir` sin `--confirmo` da los dólares y las horas de GPU;
  `--confirmo` solo con el sí del usuario. Lo mismo para encender una GPU en la nube: se dice cuánto cuesta la hora.
- **Un vídeo, un perfil de render.** `local-seguro` y `nube-ultra` cambian muestras y sombras: no se mezclan planos de
  los dos en el mismo vídeo.
- **24 fps.** El montaje, el 3D y los clips de H3 van a 24: no se cambia a otra cadencia a mitad de un proyecto.
- **Se puede entregar una parte**: los primeros capítulos terminados, para que el usuario vea cómo queda antes de
  las horas que faltan. Lo que corrija ahí vale para todo el vídeo: se apunta en `tresd/BIBLIA.md`.
- Y **todas las de la versión ligera** (`references/flujo-base.md`, «Reglas que no se saltan»): créditos con
  permiso, nada inventado, no copiar la referencia, la intro aparte, nada roto.

## Cómo hablar con el usuario

Como en la versión ligera: hitos en una frase, sin jerga, pidiendo las cosas con un ejemplo (`references/usuario.md`).
En el 3D hay cuatro momentos en que **hay que decirle algo antes de seguir**: bajar Blender, una gráfica que no
llega, el plazo real una vez medido su ordenador, y una gráfica que ha dejado de responder. Los mensajes hechos
están al final de `references/3d-render.md`. Enséñale el mundo (dos o tres fotogramas) antes de construir cien
planos, y una selección de cada familia antes de renderizarla en serio.

## Si algo falla

`references/3d-problemas.md` para el 3D (Blender, gráfica, piezas, enlaces, cola, sustitución) y
`references/problemas.md` para lo demás. Al usuario, una frase y lo que tiene que hacer, o que ya lo arreglas tú.

## Qué hay en la skill

- `references/`: `flujo-base.md` (pasos 1-9) y lo que usa: `guion`, `direccion-de-arte`, `variedad`, `recursos`,
  `plan`, `intro`, `comfy` (el proveedor de serie), `higgsfield` (el anterior), `voz`, `catalogo`, `usuario`, `problemas`. Del 3D: `3d-mundo` (la biblia: cómo se
  decide el mundo y las normas de imagen), `3d-pieza` (el contrato `pieza(e, f0)` con su ejemplo mínimo),
  `3d-render` (el paso a paso) y `3d-problemas`.
- `scripts/`: los de la versión ligera, `comfy.py` (la producción con ComfyUI y ElevenLabs), `preparar_pod.sh` (un pod
  de Linux con GPU listo con un comando) y `scripts/tresd/` (la fase 3D). `scripts/tresd/plantilla/` es lo que
  `iniciar.py` copia a cada proyecto: la caja de herramientas, un escenario de arranque y las fichas.
- `ejemplos/`: tres vídeos ligeros (`tulipanes`, `roma`, `hackeo`) y `crackas-3d/`, una selección del primer vídeo
  hecho con esta fase 3D: su biblia, su escenario y varios módulos. Son para aprender el oficio; su mundo no se copia.
- `motor/` y `assets/`: el montaje de HyperFrames, las tipografías, los sonidos, los catálogos, el marcador
  `assets/plano-3d.html` y los workflows de ComfyUI en formato API (`assets/comfy/`).
