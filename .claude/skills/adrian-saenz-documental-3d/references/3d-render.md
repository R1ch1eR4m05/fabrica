# La fase 3D, paso a paso: de la maqueta al vídeo con los gráficos en 3D

Es el recorrido completo de la fase 3D, con sus órdenes. Empieza cuando el vídeo ligero ya tiene plan y maqueta
(`references/flujo-base.md`, pasos 1-6) y acaba en la entrega. `T3` es `<SKILL_DIR>/scripts/tresd`; `PY` y
`PROYECTO`, los de siempre. Todas las herramientas llevan su ayuda en la cabecera.

**Contenido**: 0. Cuándo va cada cosa · 1. Blender y la gráfica · 2. La carpeta 3D · 3. El mundo · 4. Auditar los
clips · 5. Los encargos · 6. Construir las familias · 7. Los enlaces con el vídeo real · 8. Los sonidos · 9. El
ensayo · 10. La cola de renders · 11. Revisar lo renderizado · 12. Meterlo en el montaje · 13. La entrega parcial ·
14. La entrega final · Mensajes para el usuario

## 0. Cuándo va cada cosa

| Momento del vídeo | Qué se puede hacer del 3D |
|---|---|
| Al empezar (mientras el usuario contesta) | Comprobar Blender y la gráfica (paso 1). Preguntar si se puede bajar. |
| Con el plan y la maqueta aprobados | La carpeta 3D, el mundo, los encargos con tiempos estimados, y construir y probar familias (pasos 2-6). Va en paralelo con la producción de Higgsfield. |
| Con la voz REAL recogida y medida | `encargos.py` otra vez: ahora los tiempos son los buenos. Auditar los clips (paso 4). |
| Con todas las familias aprobadas | Enlaces, sonidos, ensayo y cola (pasos 7-10). |
| Con los planos renderizados | Revisión, sustitución, banda y render del vídeo (pasos 11-12). |

**La voz se cierra antes de lanzar la cola.** Cada plano 3D dura exactamente lo que su tramo de voz, al fotograma.
Si después se cambia una frase, los planos de ese tramo cambian de duración y hay que volver a renderizarlos
(`sustituye.py` avisa de cuáles). Probar familias con tiempos estimados no cuesta nada; renderizar finales, horas.

## 1. Blender y la gráfica

```bash
"$PY" "$T3/blender.py" --comprobar
```

Devuelve si hay Blender de la versión que usa la skill, qué gráfica tiene el ordenador y un veredicto, y el disco
libre. Con eso:

- **Si la gráfica no llega al mínimo** (NVIDIA RTX 4060 Ti o equivalente, 8 GB; `grafica.nivel`: `justa` o `no
  llega`), díselo al usuario antes de nada. Con una tarjeta justa puede funcionar más despacio; decidid con el tiempo
  real de la primera prueba. Si no llega, propón el vídeo sin 3D: todo lo demás de esta skill sigue valiendo.
- **Si falta Blender, pregunta antes de bajarlo** (mensaje al final de este documento): son unos 400 MB de
  descarga y 1,5 GB en disco, de blender.org, en la carpeta propia de la skill; no instala nada en el sistema ni toca
  un Blender que el usuario ya tenga. Con su sí:

```bash
"$PY" "$T3/blender.py" --instalar        # en segundo plano: tarda unos minutos
```

  La versión está fijada y la descarga se comprueba contra la huella publicada. No bajes otra versión ni de otro
  sitio: entre versiones de Blender cambia la interfaz de Python y la caja 3D está escrita para esta. La carpeta
  propia es la misma de la versión ligera (la que usa el preparador): si el usuario tiene las dos skills, comparten
  instalación y registro de vídeos.
- **Disco**: cada fotograma renderizado ocupa unos 2 MB. Ocho minutos de 3D son unos 25 GB mientras se trabaja.
- **El perfil de render** (dónde se renderiza), antes de la primera prueba:

```bash
"$PY" "$T3/blender.py" --perfil local-seguro     # portátil de 8 GB (Quadro RTX 4000 Max-Q y parecidas)
"$PY" "$T3/blender.py" --perfil nube-ultra       # Linux sin pantalla en una 4090/5090 rentada
```

  `local-seguro` mantiene EEVEE entre 32 y 64 muestras, baja la memoria de sombras y del volumen y codifica los clips
  con NVENC (`h264_nvenc`; esa tarjeta no hace AV1). `nube-ultra` sube muestras y sombras. **Todo el vídeo con el
  mismo perfil**: dos planos seguidos de perfiles distintos se notan. La caja 3D usa EEVEE, no Cycles: OptiX no aplica.
- **En una GPU rentada, antes de nada**: `"$PY" "$T3/blender.py" --probar-gpu`. Renderiza un fotograma EEVEE y dice
  con qué tarjeta dibuja Blender. En muchos contenedores sin pantalla EEVEE no encuentra la NVIDIA (falta EGL) y cae
  al procesador o sale negro: entonces ese pod no sirve para el 3D y se dice. `scripts/preparar_pod.sh` deja el pod
  listo (skill, Blender, perfil y esta prueba) con un comando. Encender el pod cuesta dinero: díselo antes al usuario.
- Una tarjeta profesional (Quadro RTX 4000, RTX A4000…) no se juzga por el nombre: su número no es la serie. La decide
  su memoria (8 GB: «justa») y la primera prueba.

Windows y Mac. En Mac hace falta Apple Silicon (esta versión de Blender no se publica para Intel) y la gráfica es
la integrada del chip: como orientación, un chip de gama Pro o Max; con uno básico irá más despacio. La fase 3D se
ha hecho y medido en Windows con NVIDIA; en Mac las herramientas son las mismas pero el tiempo real lo dice la
primera prueba, y como allí no se puede consultar la gráfica antes de cada toma, la regla de un solo render a la vez
pesa todavía más.

## 2. La carpeta 3D del proyecto

```bash
"$PY" "$T3/iniciar.py" --proyecto "<PROYECTO>"
```

Crea `<PROYECTO>/tresd/` con la caja de herramientas (`lib/`), un escenario neutro de arranque, el pintor de
texturas, las fichas de dirección (`ideas.json`, `extras.json`, `ambientes.json`, `familias.json`,
`enlaces_elegidos.json`, `cambios.json`), la biblia en blanco (`BIBLIA.md`) y `mundo.json`. No pisa nada que ya
exista. Lo que se escribe después va ahí y es de ese vídeo.

## 3. El mundo de este vídeo

Sigue `references/3d-mundo.md` (§1): decide la superficie, los ambientes, la paleta, el motivo y los registros, y
escríbelo en `tresd/BIBLIA.md`. Después:

1. `tresd/mundo.json`: la paleta del vídeo (la del `@estilo` del plan, por papeles) y sus tipografías. Los archivos
   están en `<PROYECTO>/fuentes/` (los trae `fuentes.py`; mira ahí cómo se llaman):
   `"fuentes": {"titular": {"400": "Archivo-400.ttf", "700": "Archivo-700.ttf"}, "mono": {…}, "texto": {…}}`.
2. `tresd/lib/escenario.py`: reescribe la superficie, la luz de cada ambiente, el fondo y el atrezo (su cabecera
   dice el contrato). Como ejemplo de un escenario terminado, de otro vídeo: `ejemplos/crackas-3d/lib/mesa.py`.
3. Pruébalo con la pieza de demostración, que no necesita montaje ni encargos, en cada ambiente:

```bash
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --demo --stills 1,40,72 --pct 100 --amb <ambiente> --marca _<ambiente>
"$PY" "$T3/expo.py" "<PROYECTO>/tresd/pruebas/demo1_<ambiente>_f0040.jpg"
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --demo 3 --anim --jpg --pct 35 --paso 3 --carpeta pruebas/demo_mov   # tres seguidas: el viaje de cámara
"$PY" "$T3/hoja.py" "<PROYECTO>/tresd/pruebas/demo_mov" --cols 6 -o "<PROYECTO>/tresd/pruebas/demo_hoja.jpg"
```

4. **Mide este ordenador**: la línea `[still] … 1.3s` de una prueba a `--pct 100` es lo que tarda un fotograma.
   Apúntalo (`"$PY" "$T3/blender.py" --medir 1.3`): `encargos.py` da los fotogramas totales y de ahí sale cuánto va a
   tardar el vídeo. Díselo al usuario antes de seguir.
5. Enseña al usuario dos o tres fotogramas del mundo. Lo que diga se apunta en la biblia.

## 4. Auditar los clips generados

En cuanto estén los clips de Higgsfield (`references/flujo-base.md`, paso 7):

```bash
"$PY" "$T3/clips_hoja.py" --proyecto "<PROYECTO>"       # → tresd/pruebas/clips_rev_N.jpg: cuatro fotogramas grandes por plano
```

Mira cada plano buscando **letras, cifras e interfaces** (teclados, pantallas, documentos, carteles) y **caras
nítidas de gente inventada**. Por cada uno:

- Lleva texto a foco → se rehace en 3D: una entrada en `tresd/extras.json` (`references/3d-mundo.md`, §7; la ficha
  trae un ejemplo y `ejemplos/crackas-3d/extras.json`, veinte reales).
- Otro fallo → se cambia por otro plano ya generado, sin gastar: `tresd/cambios.json` (`{"c02p031": "k27.3"}`), o se
  repite una vez.

## 5. Los encargos

```bash
"$PY" "$T3/encargos.py" --proyecto "<PROYECTO>"
```

Lee el montaje (`plan.py montar` tiene que haber pasado) y escribe `tresd/encargos.json`: un encargo por plano que
se rehace en 3D, con sus textos, sus tiempos de voz palabra a palabra, las capas 2D que irán encima y su racha.
También `tresd/secuencias.json` (las rachas de planos 3D seguidos). Dice cuántos planos, segundos y fotogramas son,
qué familias hay y cuáles no tienen módulo todavía. Guarda en `tresd/original/` la foto del montaje sin sustituir.

- **Qué pasa a 3D**: por defecto, toda la capa gráfica. Se ajusta en `tresd/familias.json` (otra familia para una
  plantilla o para un plano; lo que se queda en 2D). Un plano cuya familia no tenga módulo se queda en 2D sin romper
  nada: se puede ir por partes.
- **La dirección plano a plano**: `tresd/ideas.json` (el objeto y la puesta de cada frase) y `tresd/ambientes.json`
  (la luz de un plano cuando no es la de su capítulo).
- Se vuelve a lanzar cada vez que cambien el plan, la voz o una de esas fichas. No cuesta nada.

## 6. Construir las familias

Una familia, un módulo `tresd/lib/p_<familia>.py` con el contrato de `references/3d-pieza.md`, siguiendo la biblia
del vídeo y `references/3d-mundo.md`. Empieza por la que más segundos suma. Con `Agent`, un agente por familia
(`references/3d-mundo.md`, §10); todos comparten la gráfica por el cerrojo de `rb.py`.

El ciclo de cada familia: leer sus encargos y la pieza 2D que sustituye → diseñar el objeto, cómo entra cada dato
con la voz y qué hace la cámara → construir → fotogramas sueltos → **mirarlos** → `expo.py` → corregir (varias
vueltas: la primera nunca vale) → el movimiento en una hoja → a tamaño real y por recortes → todos los encargos de la
familia. Las órdenes están en `references/3d-pieza.md` («Cómo se prueba»).

Quien dirige mira las hojas de cada familia con las normas delante, las compara entre sí (¿se repite un recurso?,
¿todo es de uno de los registros?) y enseña al usuario una selección antes de renderizar nada en serio.

## 7. Los enlaces con el vídeo real

Un enlace quita el corte entre un plano de metraje y un plano 3D: el 3D empieza con el cuadro lleno por el último
fotograma del clip anterior (la cámara se retira: estaba en una pantalla o en una foto del escenario) o acaba
entrando en una pantalla que enseña el primer fotograma del clip siguiente.

```bash
"$PY" "$T3/enlaces_plan.py" --proyecto "<PROYECTO>" --candidatos    # dónde PUEDE haber enlace
#   elegir unos pocos y escribirlos en tresd/enlaces_elegidos.json
"$PY" "$T3/enlaces_plan.py" --proyecto "<PROYECTO>"                 # → tresd/enlaces.json, con el fotograma exacto
```

- Pocos y con sentido: donde la historia pasa de verdad de un sitio a otro. No en todos los cortes.
- Soportes: `pantalla` y `foto` de serie; los del mundo del vídeo se definen en `escenario.SOPORTES`.
- La familia no programa nada: el compositor pone el soporte junto a la pieza y envuelve su cámara. Si una pieza no
  deja sitio (`llegada` o `despedida` cortas), el enlace se omite con un aviso; se fuerza con `"n": 12` en la ficha.
- El fotograma del corte queda idéntico al del clip: la cola lo funde sola al acabar la toma.

## 8. Los sonidos

```bash
"$PY" "$T3/sonidos_plan.py" --proyecto "<PROYECTO>"      # → tresd/sonidos.json
```

Pone un barrido suave en cada viaje de cámara entre dos planos de una racha que no tenga ya un sonido al lado. Los
sonidos que cada gráfico plano ponía solo (el tecleo, el golpe, el trazo) no se pierden: `sustituye.py` los copia
al plano 3D. A mano se añade lo que pida una pieza (`{"c03p012": [{"nombre": "golpe", "t": 1.2, "vol": 0.6}]}`).

## 9. El ensayo (siempre antes de la cola)

```bash
"$PY" "$T3/ensayo.py" --proyecto "<PROYECTO>"            # todas las tomas que faltan; --ids para unas pocas
```

Monta cada toma entera (la racha, la cámara, los enlaces) **sin renderizar ni un fotograma** y apunta lo que diga el
registro: errores de código, enlaces omitidos porque «no caben» y avisos de legibilidad. Tarda segundos por toma.
Se arregla todo lo que salga antes de lanzar la cola: un error que el ensayo caza en dos segundos, la cola lo
encuentra a las tres horas.

## 10. La cola de renders

La cola renderiza a tamaño completo, una toma detrás de otra, y pasa cada plano acabado a clip. Una cola de varios
minutos se lanza **suelta de la sesión**, para que siga si la conversación se corta:

```bash
"$PY" "$T3/lanzar.py" cola --proyecto "<PROYECTO>" -- --todos          # o --familias a,b · --ids … · --capitulos c01,c02
"$PY" "$T3/lanzar.py" estado --proyecto "<PROYECTO>"                   # cómo va, cuánto falta, cómo está la gráfica
"$PY" "$T3/lanzar.py" parar --proyecto "<PROYECTO>" [--ya]             # deja libre la gráfica (--ya: ahora mismo)
"$PY" "$T3/lanzar.py" seguir --proyecto "<PROYECTO>"                   # sigue por donde iba
```

Las cuatro reglas de la cola, y por qué:

1. **Un solo render de Blender a la vez, siempre.** Con dos a la vez, la gráfica de quien hizo el primer vídeo se
   cayó dos veces (una reinició el equipo entero; otra dejó la tarjeta «perdida» hasta reiniciar), y además no rinde
   más: cada render va a la mitad. Por eso la cola no tiene opción de trabajadores y todo pasa por `rb.py`, que
   guarda un único cerrojo para todo el ordenador. No lances Blender a mano «para ir adelantando».
2. **La gráfica se comprueba antes de cada toma.** Si deja de responder, la cola se para sola y deja las tomas que
   quedan como «paradas», no como fallidas. Reiniciar el equipo o tocar el controlador es cosa del usuario: se le
   dice y se espera.
3. **Se reanuda sola.** Salta los planos enteros y, en una toma a medias, solo hace los fotogramas que faltan.
   Relanzarla nunca repite trabajo. `--pisa` (rehacer) solo cuando un plano ha cambiado.
4. **No se consulta en bucle.** Se lanza, se le dice al usuario cuánto va a tardar (fotogramas × segundos por
   fotograma) y se mira `estado` de vez en cuando o cuando él pregunte.

Mientras la cola trabaja, el ordenador se puede usar para lo que no pida gráfica. Si el usuario necesita la gráfica
(una videollamada, un juego), `parar --ya` y después `seguir`.

## 11. Revisar lo renderizado

```bash
"$PY" "$T3/revisa.py" --proyecto "<PROYECTO>" --todos                  # hojas de conjunto, con las marcas de exposición
"$PY" "$T3/recortes.py" --proyecto "<PROYECTO>" --ids c01p007,c01p008  # cada plano a TAMAÑO REAL, por recortes
```

- Las hojas de `revisa.py` son para ver el conjunto: color, variedad, que no se repita un recurso, las marcas de
  exposición. Se miran seguidas, como las verá el espectador.
- **Los fallos de geometría no se ven ahí.** Cada plano se mira con `recortes.py` (primer fotograma, central y
  último: esquinas, bordes y centro a escala 1:1; con `--todo`, el fotograma entero en cuatro cuartos). Qué buscar,
  en `references/3d-mundo.md`, §8. Es lento y es lo que evita que el usuario los encuentre a pantalla completa.
- Lo que falle: se arregla el módulo, `ensayo.py --ids`, y `cola.py --ids … --pisa` (la racha entera se vuelve a
  rodar: sus planos comparten toma).

Y cuando la cola ha terminado, **el repaso de los clips que van al montaje**, enteros:

```bash
"$PY" "$T3/luz_clips.py" --proyecto "<PROYECTO>"     # 3 fotogramas de cada clip a tamaño completo + la luz de todos
```

- Mide la luz de TODOS los fotogramas de cada `x-<id>.mp4`: fotogramas casi negros (un barrido que cruza vacío, un
  soporte de enlace que no está) y fogonazos de un fotograma. Lo que solo pasa en movimiento no sale en ninguna hoja.
  Dos o tres fotogramas oscuros en un barrido con corte son esperables; ocho seguidos al final de un plano, no.
- Deja `<id>_a.jpg`, `_b.jpg` y `_c.jpg` en `tresd/pruebas/final/`. Se miran TODOS, a tamaño completo. Con más de
  treinta planos, repártelos por lotes de 15 entre revisores (subagentes) que solo miran y devuelven una lista con
  plano, fotograma, zona y gravedad; dales la definición de «clipping» de `3d-mundo.md` §8 y lo que NO es fallo
  (desenfoque, penumbra, barridos, media pantalla vacía para el rótulo). Después criba tú la lista mirando cada
  «grave»: marcan mucho decorado. En un vídeo de 134 planos salieron unos 130 hallazgos y 8 arreglos de verdad.
- Los arreglos que cambian algo común (el escenario, la limpieza de atrezo) solo llegan a las tomas que se vuelven a
  rodar: rueda las afectadas y deja las demás como se revisaron.

## 12. Meterlo en el montaje (sin mover los tiempos)

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" montar --proyecto "<PROYECTO>"       # el montaje de siempre
"$PY" "$T3/sustituye.py" --proyecto "<PROYECTO>"                          # cada gráfico con clip 3D pasa a ser su clip
"$PY" "<SKILL_DIR>/scripts/banda.py" --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/render.py" --proyecto "<PROYECTO>" --calidad borrador
```

- El orden es ese y **`sustituye.py` va siempre detrás de `plan.py montar`**: montar reescribe `montaje.json` y
  deshace la sustitución. No se toca el plan ni la voz: cada plano 3D ocupa exactamente los fotogramas del gráfico
  que sustituye, con las mismas capas encima (frase, rótulo, crédito), su transición, su música y sus sonidos.
- `--seco` dice qué haría sin escribir. Avisa de los clips 3D cuya duración ya no coincide (ha cambiado la voz: se
  vuelven a renderizar) y de los encargos que siguen sin clip (se quedan en 2D hasta que lo tengan).
- **La frase sobre el 3D**. Sobre un plano 3D la capa `dice` va sin velo, para no tapar el render. Si centrada tapa
  lo esencial, muévela con CSS en `estilo.css` (al tercio inferior, por ejemplo) y, para que todo el vídeo se vea
  igual, pásala a nítida también sobre el metraje: `sustituye.py --frase-nitida`. Un ejemplo de ese CSS:
  `ejemplos/crackas-3d/estilo_v2.css`.
- **Demasiadas frases en pantalla**. Si al ver el vídeo montado la frase `dice` sale en casi todos los planos, no se
  toca el plan: `tresd/sin_dice.json` = `{"quitar": [ids], "quitar_texto": {id: ["texto exacto"]}}` y `sustituye.py`
  las quita (es una capa del montaje: no cambia ningún tiempo ni ningún render). Criterio que funcionó: fuera las que
  caen sobre un 3D que ya lleva letras y las que se amontonan con rótulos; se quedan citas literales, fechas y las que
  van sobre un plano de metraje sin más texto. Para dar a elegir, dos listas y `--lista-dice otra.json` (dos
  exportaciones del mismo montaje). Las coletillas «según él / según contó» sobran: con
  `tresd/fuentes_esquina.json` y un poco de CSS la capa `nombre` se queda en «Fuente: …», pequeña y en una esquina.
- **Dos planos que se suceden demasiado deprisa**. No se borra ninguno del plan (cambiarían los ids y los tiempos de
  todo lo que viene detrás): `tresd/continuaciones.json` = `{"c01p003": "c01p002"}` hace que el segundo sea el
  primero, que SIGUE. `escena.monta` construye la pieza del primero para durar la suma, con una sola cámara sin
  corte (diseña esa cámara para la duración entera: no se estira ni se ralentiza nada), y `sustituye.py` le quita
  al segundo su sonido de entrada. La pieza que desaparece se sigue construyendo como estación fantasma, así el
  resto de la toma no cambia ni un objeto. Se vuelve a rodar solo esa toma (`cola.py --ids <primero> --pisa`).
- Después, **toda la revisión de la skill** (`references/flujo-base.md`, paso 8): `repaso.md`, la revisión
  automática del render hasta `"limpia": true`, las hojas de piezas, las uniones. Y una más, propia del 3D: mira los
  cortes entre metraje y 3D a tamaño real, sobre todo los enlaces.
- **El acabado común** (opcional): `"$PY" "$T3/acabado.py" --prueba <fotograma>` y, si mejora, sobre el MP4 final.
  Un halo cálido apenas visible y una viñeta suave que unen el metraje y el 3D.

## 13. La entrega parcial

Un vídeo pesado tarda horas. Si el usuario quiere ver cómo queda antes de que acabe todo (o hay que enseñar algo
hoy), se terminan los primeros capítulos:

```bash
"$PY" "$T3/lanzar.py" cola --proyecto "<PROYECTO>" -- --capitulos c01,c02      # solo el 3D de esos capítulos
"$PY" "<SKILL_DIR>/scripts/plan.py" montar --proyecto "<PROYECTO>"
"$PY" "$T3/sustituye.py" --proyecto "<PROYECTO>" --solo c01,c02
"$PY" "<SKILL_DIR>/scripts/banda.py" --proyecto "<PROYECTO>"
"$PY" "$T3/parcial.py" render --proyecto "<PROYECTO>" --capitulos c01,c02 --calidad final
"$PY" "$T3/parcial.py" entrega --proyecto "<PROYECTO>" --hasta c02            # → <titulo>-parcial.mp4
```

El resultado tiene los primeros capítulos terminados, con su revisión, y el resto en negro hasta la duración total
(con `--corta`, el archivo acaba ahí). Dile al usuario qué es lo que ve: el principio, tal como va a quedar. Sus
correcciones se apuntan en la biblia y se aplican **a todo el vídeo**, también a lo que aún no ha visto.

## 14. La entrega final

Como en `references/flujo-base.md`, paso 9, y además:

- El render final del vídeo tarda; lánzalo suelto:
  `"$PY" "$T3/lanzar.py" suelta --proyecto "<PROYECTO>" --nombre final -- render.py --proyecto "<PROYECTO>" --calidad final`
- Dile lo que ocupa `tresd/renders/` (los fotogramas: se pueden borrar cuando dé el vídeo por bueno; los clips 3D
  ya están en `higgsfield/clips/`) y pregunta antes de borrar nada.
- Dile lo que no se ha podido comprobar: cómo suena, y cualquier plano que se haya quedado en 2D y por qué.
- **Lo que haya que escuchar, en archivos.** Si tiene que elegir una voz u oír un arreglo, deja los mp3 en una
  carpeta del proyecto y, si hay herramienta para enviar archivos, envíaselos: puede estar en un escritorio remoto
  o en el móvil, donde un reproductor incrustado no suena.

## Mensajes para el usuario (fase 3D)

Cortos y sin jerga, como los de `references/usuario.md`.

Antes de bajar Blender:

> Para hacer los gráficos en 3D necesito Blender, un programa gratuito de 3D. Lo bajo de su web oficial
> (blender.org): son unos 400 MB y ocupa 1,5 GB. Lo dejo en una carpeta aparte, sin instalar nada en tu sistema.
> ¿Lo bajo?

La gráfica no llega:

> Tu ordenador tiene una [gráfica]. Para esta versión con gráficos 3D hace falta como mínimo una RTX 4060 Ti o
> equivalente. Puedo [intentarlo, y te digo en unos minutos cuánto tardaría de verdad / hacer el documental sin los
> gráficos 3D, que queda bien y no la necesita]. ¿Qué prefieres?

El plazo, con la medida delante:

> Los gráficos 3D son [N] planos, unos [M] minutos de vídeo. En tu ordenador cada imagen tarda [X] segundos, así que
> el render son unas [H] horas, de una en una. Puedes seguir usando el ordenador para otras cosas; si necesitas la
> gráfica, dímelo y lo paro sin perder nada.

La gráfica ha dejado de responder:

> He parado el render: la tarjeta gráfica ha dejado de responder. No se ha perdido nada de lo hecho. Suele
> arreglarse reiniciando el ordenador; cuando lo hagas, dímelo y sigo por donde iba.

Enseñar una parte:

> Aquí tienes los [dos] primeros minutos terminados: [ruta]. El resto sale en negro porque todavía se está
> haciendo. Míralo a pantalla completa y dime lo que no te convenza: lo que corrijas lo aplico a todo el vídeo.
