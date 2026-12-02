# El recorrido del vídeo: de la idea a la entrega (pasos 1 a 9)

Es el recorrido que esta skill hereda de la versión ligera (`adrian-saenz-documental`): preparar, investigar, guion,
dirección de arte, plan plano a plano y maqueta, producción con Higgsfield, montaje, revisión y entrega. En la versión
pesada se sigue igual, con estas diferencias (las notas «**Versión pesada**» de más abajo las recuerdan en su sitio):

- **La capa gráfica que aquí se monta en 2D es la MAQUETA de la que saldrá el 3D.** Sus tiempos, sus textos y sus
  anclas a la voz son los que hereda cada plano 3D, así que se escriben con el mismo cuidado. Su acabado visual, no:
  bastan las piezas de serie y unas pocas propias sencillas. Lo que sí se queda en el vídeo final son las capas que
  van ENCIMA del metraje y del 3D (la frase `dice`, los rótulos, los créditos) y los capítulos o planos que se dejen
  en 2D: eso se diseña del todo.
- **Lo que lleve letras, cifras o interfaces no se pide a Higgsfield** (paso 6): nace en 3D.
- **La fase 3D** (`references/3d-render.md`) entra en tres momentos: al empezar (comprobar la gráfica y Blender, con
  el paso 1), con la maqueta aprobada (el mundo y las familias de piezas, en paralelo con el paso 7) y antes del
  render del vídeo (paso 8).
- **La voz** (pasos 2 y 7) se cata con un párrafo largo y se cierra antes de renderizar el 3D.
- Lo que el usuario tenga que escuchar se le deja **en archivos**.

Lo que sigue es ese recorrido, tal cual lo trae la versión ligera.

Entra una idea, un artículo, un guion o un vídeo de referencia; sale un MP4 narrado de 10 a 20
minutos (también vale uno corto para probar) con el lenguaje de los documentales que más
retienen en YouTube.

Tu papel es el de **director**: decides qué se cuenta, en qué orden, qué se ve en cada
momento, dónde se corta y **qué aspecto tiene el mundo de este vídeo**. No animas plano a
plano ni montas a mano. Eso lo hacen:

- **Higgsfield** (su conector): la voz, las imágenes y los clips. Es lo único que cuesta créditos.
- **HyperFrames** (se instala solo): el montaje, a partir de un guion técnico de una línea por plano.
- **Los scripts de esta skill**: tiempos, cortes, prompts, tandas, sonido, render y comprobaciones.

## Qué hace que estos documentales funcionen (lo medido en dos vídeos de Fern de 15 min)

1. **Cambia lo que se ve cada 2-4 segundos** (15-25 cambios por minuto; al arrancar, uno por
   segundo), **y dentro de cada plano entra algo nuevo cada segundo o segundo y medio**: una
   palabra, una cifra que cuenta, un trazo, un objeto. Nunca más de 4 segundos sin que cambie
   nada. Un vídeo que corta a buen ritmo pero en el que dentro del plano no pasa nada se ve
   como un pase de diapositivas (`references/direccion-de-arte.md`, «La gramática»).
2. **Cada sustantivo concreto tiene su imagen**, y entra cuando se dice. Por eso todo va
   anclado a palabras de la narración.
3. **Dos materiales que se alternan**. El **metraje** de Higgsfield a pantalla completa, que
   es lo que da vida: **vídeo** para todo lo que tenga gente, acción o un lugar vivo (del 40 al
   55 % del tiempo, aunque cueste más créditos) y foto fija solo donde es coherente que la
   imagen esté quieta (un objeto, un documento, un detalle). Y el **tablero**: una superficie
   con piezas (fotos, documentos, mapas, cifras) por la que la cámara viaja sin cortar, con
   anotaciones que aparecen al nombrarlas; explica quién, qué, dónde y cuál es la prueba. Se
   pasa de uno a otro entrando en una foto del tablero o con corte seco. Las cartelas sueltas
   son solo puntuación.
4. **Cada vídeo tiene su mundo**, y sale del tema: de qué está hecha la superficie, qué son
   las piezas, con qué se anota, la paleta, las tipografías y el look de lo que genera
   Higgsfield. Un vídeo de Roma es piedra, bronce y capitales talladas; uno de un hackeo,
   ventanas y monoespaciada. Ningún vídeo hereda el aspecto de otro.
5. **Lo que se lee repite lo que se oye, y entra con la palabra**, nunca antes: el texto
   acompaña a la voz palabra a palabra (`dice:`), y los datos entran sobre lo que se estaba
   viendo, que sigue debajo velado (`fondo: sigue`), no sobre negro. Poco texto cada vez, que
   se entienda solo y con tiempo para leerlo: una idea por pantalla.
6. **La narración se entiende de oído**: frases enteras, dichas como se habla, con sus pausas
   donde uno pararía. Un guion de frases sueltas que parecen titulares queda bien escrito y no
   se entiende con la voz encima.
7. **El guion manda**: gancho, promesa, capítulos con su mini-gancho y un cierre que piensa.
   Y cada dato, comprobado: los errores se pagan en los comentarios.
   **La intro (hasta la primera cabecera) lleva más trabajo que cualquier otro minuto**: el
   gancho en los diez primeros segundos, música propia que rompe tras el gancho y culmina en
   el título, y composiciones con el metraje vivo dentro. Cómo, en `references/intro.md`.
8. **La prueba real, a la vista.** Cuando existe el cuadro, el retrato, la portada o el
   documento de verdad, se enseña (enmarcado y con su pie) en vez de recrearlo.
   Higgsfield pone lo que no existe: la escena, el lugar vivo, la figura.

## Cómo repartes el trabajo (y por qué gasta pocos tokens)

| Quién | Hace |
|---|---|
| Tú (el modelo principal) | Ángulo, escaleta, guion, dirección de arte, guion técnico, decisiones de montaje, revisión de las hojas |
| Un subagente barato (si tienes la herramienta `Agent`; modelo `sonnet` o `haiku`) | Leer la web y devolver la ficha de hechos; mandar las tandas a Higgsfield, esperar y recoger |
| Los scripts | Todo lo demás |

Reglas que mantienen la sesión ligera:

- **Escribe cada cosa una vez y en su archivo**: `investigacion.md`, `guion.md`, `plan.txt`. No
  pegues en el chat guiones enteros, JSON ni salidas de scripts; al usuario le enseñas resúmenes.
- **El guion técnico es una línea por plano** (unas 20-30 fichas de texto por plano). Los
  prompts enteros y el JSON de montaje salen de los scripts: no los escribas.
- **El estilo se escribe una vez**: una hoja `estilo.css` corta y unas pocas piezas-plantilla
  que luego se usan con una línea cada una. Nunca HTML plano a plano.
- **Mira hojas, no fotogramas**: `higgsfield/clips/hoja-N.jpg` (los planos de cada clip) y
  `montaje/hojas/cNN.jpg` (un fotograma por plano montado). Abre un fotograma suelto solo para
  entender un fallo concreto.
- **Trabaja por capítulos**: escribe el plan de un capítulo, `plan.py revisar`, siguiente.
- **El estado está en el disco**. Si la sesión se alarga o se retoma otro día: lee la cabecera
  de `plan.txt` y lanza `plan.py revisar`; dice qué hay, qué falta y qué cuesta lo que falta.
- **Sin `Agent`**, haces tú el trabajo del subagente, igual de mecánico: no leas de más.

## Diriges tú: criterio antes que regla

Los scripts hacen lo mecánico (medir la voz, colocar cada plano en su palabra, pedir el
material, montar). Lo que no saben es si una frase se entiende, si un texto tiene sentido
leído solo o si un plano dura lo que pide. **Eso lo decides tú, y nadie más lo va a mirar
antes que el usuario.**

- Los números de esta skill (planos por minuto, palabras por toma, porcentaje de vídeo,
  segundos por plano) son **orientación**, no objetivos. Si cumplir uno empeora el vídeo
  (una frase recortada para que sea corta, un texto partido para que quepa, un plano troceado
  porque tocaba cortar), gana el vídeo. Los avisos de `revisar` son preguntas: contéstalas
  con criterio, no haciendo desaparecer el aviso.
- Tienes con qué juzgar sin ver ni oír el vídeo: **`repaso.md`** (lo que se oye y lo que se
  lee en cada plano, con sus tiempos), las **hojas** (un fotograma por plano) y la **revisión
  automática** de cada render (lo que se ve roto). Antes de enseñar nada, pasa por las tres
  como espectador, no como autor.
- Y tienes todas las palancas: reescribir una frase, mover una pausa (`[0.8]`), cambiar
  cuándo entra un plano (`en:`) o su texto (`texto_en:`), alargar un respiro (`pausa:`),
  hacer una pieza propia cuando ninguna de serie cuenta lo que quieres. Cambiar una frase
  cuesta céntimos de crédito; un vídeo que no se entiende lo cuesta todo.

## Cómo hablar con el usuario

Casi nunca es técnico. Pide las cosas en lista y con un ejemplo, cuenta solo hitos y en una
frase ("Guion listo, te lo enseño", "Higgsfield está generando 14 clips: unos 40 minutos"), sin
jerga (nada de JSON, render, MCP, tanda…), y los enlaces siempre como hipervínculo con texto.
Si algo falla: qué ha pasado y qué tiene que hacer él, o que ya lo arreglas tú. Los mensajes
hechos están en `references/usuario.md`.

## 1. Preparar (en silencio; la primera vez tarda unos minutos)

```bash
# Windows
powershell -NoProfile -ExecutionPolicy Bypass -File "<SKILL_DIR>/scripts/preparar.ps1" --comprobar
# Mac
bash "<SKILL_DIR>/scripts/preparar.sh" --comprobar
```

Si `listo` es `false`, dile en una línea que preparas lo necesario y lanza el mismo comando sin
`--comprobar` **en segundo plano** mientras le haces las preguntas del paso 2. Instala en una
carpeta propia, sin permisos de administrador: Python, Node.js y FFmpeg portátiles si faltan, y
HyperFrames con su navegador sin ventana. Si acaba con error: `references/problemas.md`.

- `SKILL_DIR`: carpeta de este SKILL.md. `PY`: el `python_skill` que devuelve el preparador
  (ruta absoluta, entre comillas; en PowerShell, delante `&`).
- `PROYECTO`: `documentales/<slug-de-la-historia>/` dentro de la carpeta de trabajo.

**ComfyUI y ElevenLabs (de serie).** `"$PY" "<SKILL_DIR>/scripts/comfy.py" comprobar`: dice si están las llaves
(`COMFY_API_KEY`, `ELEVENLABS_API_KEY`) y si el destino tiene los nodos y modelos. Si falta algo, pídeselo al usuario
en el mensaje del paso 2 (`references/comfy.md`, «Preparar»); mientras lo resuelve, tú avanzas con el guion.

**Higgsfield (solo con `@modelos proveedor=higgsfield`).** Busca sus herramientas con ToolSearch (`generate_image_batch`,
`generate_video_batch`, `generate_audio_batch`, `jobs_wait`, `list_voices`, `balance`). Si están,
llama a `balance` y apunta créditos y plan (`free` = un trabajo de cada tipo a la vez: usarás
`--lote 1`). Si no están o no llegan los créditos, añade al mensaje del paso 2 el bloque de
Higgsfield de `references/usuario.md`; mientras lo resuelve, tú avanzas con el guion.

## 2. Lo que pides al empezar

**Lo normal es que el usuario pegue una sola cosa**: una idea en una frase, un enlace (un vídeo,
un artículo, una noticia, un hilo) o un vídeo «como este». Con eso basta. No le hagas una lista
de preguntas: decide tú lo que tiene respuesta de serie y pregunta solo lo que no puedes decidir.

- **De serie**: 12-15 minutos, castellano de España, el estilo lo diseñas tú a partir del tema
  (y lo enseñas en la maqueta, antes de gastar), la historia y el ángulo los eliges tú de la
  investigación. Si el enlace es un vídeo de otro tema y dice «como este», lo que pide es su
  forma (el ritmo, el tipo de historia, el acabado), no su tema.
- **Lo único que hay que preguntar casi siempre: la voz.** Tiene que ser nativa del idioma: las
  voces de serie de Higgsfield son inglesas y en español suenan con acento, así que en
  castellano se usa una voz clonada, la del usuario si ya la tiene en Higgsfield (sale en
  `list_voices` como `element`: entonces ni preguntes, dile cuál usas) o una que cree con una
  muestra de 30-60 segundos (`references/higgsfield.md`).
- Mientras contesta, tú ya investigas: la voz no hace falta hasta el paso 7.

Si no dice de qué va, entonces sí, un mensaje con la lista (de qué parte, duración, estilo,
idioma, voz). Los dos mensajes están en `references/usuario.md`.

## 3. Investigar

- **Vídeo de referencia** (de cualquier sitio):
  `"$PY" "<SKILL_DIR>/scripts/referencia.py" --url <enlace> --proyecto "<PROYECTO>" --mirar`
  deja su ficha, su transcripción (si no tiene subtítulos, la saca el transcriptor), su ritmo de
  montaje (cortes por minuto en la intro y en el resto) y hojas de fotogramas
  (`referencia/intro-NN.jpg`, `resto-NN.jpg`). **Mira las hojas**: es como sabes cómo engancha,
  qué enseña y con qué letra; y sus cortes por minuto son el listón que hay que igualar. Sirve
  para aprender cómo está contado y cómo se ve, **no para copiar frases ni imágenes**: el guion
  se escribe de cero y sus datos se comprueban en otras fuentes.
- **Artículo, noticia, PDF, hilo, web de una empresa, idea o tema**: búsquedas web y lectura; qué
  hacer con cada tipo de enlace, en `references/guion.md` («De qué partes»).
- Encarga la lectura a un subagente y pídele solo la **ficha de hechos**
  (`<PROYECTO>/investigacion.md`, formato en `references/guion.md`): cronología, personas,
  cifras, lugares con sus coordenadas, citas literales con su origen (si una web no deja
  leerla, se busca otra: con tres o cuatro búsquedas no suele bastar), y dos fuentes para cada
  dato que sostenga la historia.

## 4. Guion

Sigue `references/guion.md`: ángulo, escaleta por capítulos y narración en **tomas** (una
idea por toma), **escrita para el oído**: frases enteras y habladas, que al leerlas en voz
alta se entienden a la primera, con las pausas largas marcadas (`[0.6]`). Va en
`<PROYECTO>/guion.md`. Unas 150 palabras por minuto en español: 10 min ≈
1.500 palabras, 15 ≈ 2.250, 20 ≈ 3.000. **Enséñale la escaleta y el gancho** (no el guion
entero en el chat: dile dónde está el archivo), con las fuentes, y espera su OK o sus cambios.
Hasta aquí no se ha gastado nada.

## 5. Dirección de arte (gratis; es lo que hace que no se parezca a ningún otro)

Sigue `references/direccion-de-arte.md`. **Antes de nada, pide la carta de variedad**
(`references/variedad.md`): te dice qué usaron ya los vídeos anteriores de este usuario, para
no repetirlo, y te reparte unas pocas restricciones creativas que te sacan de lo de siempre.

```bash
"$PY" "<SKILL_DIR>/scripts/variedad.py" carta --proyecto "<PROYECTO>" --tema "<de qué va>"
```

Después decide el mundo de este vídeo y escríbelo en diez líneas de comentario al principio
de `plan.txt` (la **biblia visual**): superficie, piezas, gesto de anotación, paleta,
tipografías, temperamento de la cámara, look de Higgsfield, música, **cómo se mueve el texto
en este vídeo** y las tres a cinco ideas que piden una composición propia.
Después lo construyes con lo más barato que sirva: `@estilo`, `@look`, `@textura` y `@mundo`
en la cabecera; las tipografías con `fuentes.py`; una hoja `estilo.css` que viste las piezas de
serie; unas pocas piezas propias en `piezas/` para lo que no existe; **dos o tres efectos
propios en `efectos.js`** (cómo entra una letra en este mundo: tinta que cala, un cincel, una
lectura de panel); lo que convenga del **catálogo de HyperFrames** (`references/catalogo.md`:
más de cuatrocientos efectos y bloques ya hechos); y una `@ilustracion` por cada figura que
salga en las piezas (las pinta Higgsfield; tú dibujas solo gráficos, mapas y carteles).

**Y busca las pruebas reales** (`references/recursos.md`): los cuadros, grabados, retratos,
portadas y documentos de la época, las fotos de las personas reales de la historia y los logos
de las marcas que se nombran. Son gratis y dan lo que ninguna recreación da.

```bash
"$PY" "<SKILL_DIR>/scripts/recursos.py" buscar --proyecto "<PROYECTO>" --consulta "Semper Augustus tulip"
"$PY" "<SKILL_DIR>/scripts/recursos.py" bajar --proyecto "<PROYECTO>" --de <slug> --n 3 --nombre semper-augustus
"$PY" "<SKILL_DIR>/scripts/recursos.py" logo --proyecto "<PROYECTO>" --marca "Twitter"
```

Mira la hoja de candidatas antes de bajar nada: que sea quien dice ser y de la época que toca.

No partas del tablero de corcho ni de los ejemplos: son la respuesta a otras historias. Si el
usuario pasó una referencia visual, se aprende de ella el lenguaje, no se copia.

## 6. Guion técnico y maqueta (gratis)

**Un vídeo de 10-20 minutos se escribe por partes**, en `<PROYECTO>/partes/`: `00-cabecera.txt`
(biblia visual y cabecera), `01-intro.txt` (la intro, que se trabaja aparte) y una parte por cada
uno o dos capítulos; `plan.py` las une solo en `plan.txt` y sus avisos dicen en qué parte está
cada línea (`references/plan.md`, «Un vídeo largo, por partes»). Antes de escribir el primero,
**hojea `ejemplos/tulipanes/`**: es un documental entero de 12 minutos hecho con esta skill (plan
por partes, intro, banda sonora, 24 piezas propias). Enseña el oficio a esa escala: cuánto pasa
en cada plano y cómo se alternan metraje, pruebas reales y gráficos. Su mundo no se copia.

**Versión pesada.** Un plano cuyo sujeto lleva letras, cifras o una interfaz a foco (una pantalla, un teclado, un
documento, un cartel, un marcador) no se escribe como plano de vídeo `V`: la generación de vídeo falla con el texto y
habría que tirarlo. Se escribe como pieza, `G piezas/<familia>.html | lo que cuenta | motivo: … | texto: …`, con el
marcador de `assets/plano-3d.html` copiado a `piezas/<familia>.html`, y se construye en 3D (`references/3d-mundo.md`,
§7). En la maqueta sale como una cartela que dice qué se verá. Y las cantidades que se lean, en cifras («20-29 años»).

Escribe el plan siguiendo `references/plan.md`: cabecera (título, estilo, look,
personajes y lugares con su descripción en inglés, voz) y, capítulo a capítulo, su mundo
(`@mundo`) y cada toma de narración con lo que se ve debajo, una línea por parada de la
cámara (`O`) o por plano a pantalla completa (`V`, `F`, `A`, `G`). El texto de cada pieza, con
las palabras del narrador: así entra solo cuando se dice, y escrito para que se entienda
leído solo. En cada línea, la pregunta de la gramática: **¿qué entra aquí, y cuándo?** Un
plano de metraje con la idea de la frase encima (`dice:`), un dato que llega sobre el plano
anterior (`fondo: sigue`), una prueba real con su pie (`A`). Después de cada capítulo:

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" revisar --proyecto "<PROYECTO>"
```

Te devuelve duración, planos por minuto, el **reparto** del tiempo (vídeo, foto, tablero,
gráficos), en qué formato va cada texto (`formatos_de_texto`), avisos
(planos largos, poco vídeo, demasiado texto para el tiempo que está en pantalla, textos que no
repiten nada de lo que se dice, casi todos los textos en el mismo formato, anclas que no
encuentra) y **lo que
costaría producirlo**. Resuelve cada aviso: casi
siempre se arregla el plan; alguna vez el plano está bien así y sabes por qué (una toma larga
con la cámara en movimiento, un silencio a propósito). El ritmo suele quedar entre 12 y 30
planos por minuto, más alto cuanto más vídeo lleve.

Con el plan entero, **la maqueta**: el vídeo completo con todos los gráficos, mapas y rótulos
ya animados y una cartela gris donde irá cada plano que aún no existe.

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" montar --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/render.py" --proyecto "<PROYECTO>" --calidad borrador
```

Mira las hojas (`montaje/hojas/cNN.jpg`): además del ritmo, comprueba el estilo con las cinco
preguntas de `references/direccion-de-arte.md` (¿se reconoce el tema sin leer?, ¿podría ser
de otro vídeo?) y mide el parecido con los vídeos anteriores
(`variedad.py comparar --proyecto "<PROYECTO>"`): un eje alto se cambia ahora, que es gratis. Arregla lo que veas y enséñale al usuario la maqueta y **el coste** (tabla
de `references/usuario.md`). **No gastes créditos sin su OK.**
Orientación: uno de 12 minutos y medio con 41 clips costó 664 (`plan.py revisar` había dicho
665); uno de 15 minutos ronda los 800-1.100 créditos, casi todo en vídeo
(el vídeo cuesta 2 créditos por segundo; una foto, 2,5; la voz, 0,15 por cada 50 letras de cada
bloque de voz, 0,23 con Eleven v4: de 3 a 5 créditos por minuto de locución).

## 7. Producción (ComfyUI y ElevenLabs; Higgsfield con `@modelos proveedor=higgsfield`)

> De serie las tandas las manda `comfy.py producir` (`references/comfy.md`): mismo ciclo, mismas carpetas, mismas
> hojas. Lo que sigue en este apartado sobre «mandar cada tanda con su herramienta» es el camino de Higgsfield.

Sigue `references/higgsfield.md`. El ciclo es siempre el mismo, hasta que diga `terminado`:

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" produccion --proyecto "<PROYECTO>" [--lote 1]
#   → tandas listas en higgsfield/tandas/*.json (campo requests, tal cual lo pide la herramienta)
#   mandar cada tanda con su herramienta → jobs_wait → apuntar [{index, job_id, url}] en un json
"$PY" "<SKILL_DIR>/scripts/produccion.py" recoger --proyecto "<PROYECTO>" --resultados <ese json>
```

Orden natural: **la voz primero** (es barata y fija los tiempos reales de todo el vídeo; se
pide por bloques de varias tomas para que no cambie de acento de una frase a otra:
`references/voz.md`), a la vez las **texturas, las fichas de personaje y los lugares**; en la segunda vuelta, las **fotos y los clips**,
que los llevan de referencia. Cada clip (hasta 10 s) trae varios planos con corte seco, cada
uno con la duración que tiene en el montaje: el script los trocea y apunta cuál es cuál. Mira `higgsfield/clips/hoja-N.jpg` y la hoja de
imágenes: personajes como en sus fichas, nadie hablando, sin textos. Lo que falle se repite
**una vez**.

**La voz se comprueba.** Antes de un vídeo largo, o si el usuario se queja de la voz, haz la
**cata** (`voz.py cata`): el mismo capítulo con varios motores y ajustes, y él elige de oído.
Después de recoger la voz, `acento.py proyecto` mide si alguna toma suena con otro acento
(eses que no suenan, z dichas como s) y dice cuál y en qué palabra (`references/voz.md`).

**Versión pesada: la cata, con un párrafo largo, y la voz cerrada antes del 3D.** Una voz puede medir bien en una
frase suelta y perder el acento al locutar largo: la cata y la medida
de `acento.py` se hacen sobre un párrafo entero del guion, no sobre una muestra corta. Lo que el usuario tenga que oír
para elegir se le deja en archivos (los mp3 en una carpeta del proyecto, y enviados si hay herramienta para ello):
puede estar en un escritorio remoto o en el móvil, donde un reproductor incrustado no suena. Y como cada plano 3D dura
exactamente lo que su tramo de voz, la narración se da por cerrada antes de lanzar los renders finales del 3D.
Mientras Higgsfield genera, se avanza con el mundo 3D y las familias (`references/3d-render.md`, pasos 2-6); cuando
lleguen los clips, se auditan buscando letras y caras inventadas (paso 4 de esa referencia).

Si tienes `Agent`, este ciclo entero es trabajo de un subagente barato: dale la ruta del
proyecto, `references/higgsfield.md`, dos reglas (**cada tanda se manda una sola vez**, y los
`job_id` se apuntan en `higgsfield/tandas/enviado-*.json` en cuanto llegan, antes de esperar) y
la orden de devolverte solo un resumen de una línea por vuelta. Mientras, tú sigues con las
piezas y la maqueta. Con un plan de pago, 34 clips tardan unos 20 minutos.

## 8. Montaje y revisión

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" montar --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/banda.py" --proyecto "<PROYECTO>"          # la música, con los tiempos de este montaje
"$PY" "<SKILL_DIR>/scripts/render.py" --proyecto "<PROYECTO>" --calidad borrador
```

**Versión pesada.** En cuanto haya planos 3D renderizados, entre `plan.py montar` y `banda.py` va siempre
`sustituye.py` (`references/3d-render.md`, paso 12), que cambia cada gráfico por su clip 3D sin mover los tiempos:
`plan.py montar` deshace la sustitución cada vez. El primer borrador, con los gráficos planos, es la maqueta; los
siguientes ya llevan el 3D que esté hecho.

Con la voz real los tiempos cambian: vuelve a mirar los avisos de `montar` y las hojas de cada
capítulo. Cada vez que cambie la duración de un capítulo, `banda.py` otra vez antes de renderizar.

**La banda sonora.** Un vídeo largo no lleva una pista en bucle: lleva una pista épica propia
para la intro y una distinta por tramo (cuatro o cinco en doce minutos), elegidas para lo que
cuenta cada parte. Se bajan candidatas, se miden (porque no las oyes) y se montan con los
tiempos reales:

```bash
"$PY" "<SKILL_DIR>/scripts/musica.py" --proyecto "<PROYECTO>" --generos "cinematic,film-score" --cuantas 8
"$PY" "<SKILL_DIR>/scripts/compas.py" --archivo musica/opciones/543.mp3 --archivo musica/opciones/597.mp3
#   → en la cabecera: @musica intro=… y @musica pista=… desde=…; en los planos: musica: rompe / cumbre / baja
"$PY" "<SKILL_DIR>/scripts/banda.py" --proyecto "<PROYECTO>"          # → musica/musica.mp3 (la usa render.py)
```

`compas.py` dibuja la curva de energía de cada pista y dice dónde rompe, dónde tiene la cumbre y
a qué tempo va: para la intro, una que empiece baja, rompa diez decibelios o más y llegue a una
cumbre; para el resto, pistas contenidas que no peleen con la voz. `banda.py` cuadra la intro
(rompe en el golpe tras la frase gancho, culmina en el título) y encadena las demás con fundido.
Se vuelve a lanzar cada vez que cambia la duración de un capítulo (`references/intro.md`).

**La intro, aparte y la primera** (`references/intro.md`). Con la voz ya medida y la banda
cuadrada, mira el borrador del capítulo 1 solo, un fotograma por segundo, y sus composiciones a
tamaño real (`revision.py piezas --solo c01`), antes de renderizar lo demás.

**Antes de renderizar, lee `repaso.md`** (lo escribe `montar`): la locución con sus pausas y,
plano a plano, lo que se oye y lo que se lee con el segundo en que entra. Es donde se ve, sin
gastar un render, una frase que no se entiende de oído, un título pegado a la frase siguiente,
un texto que llega antes de decirse o que no da tiempo a leer. Cómo leerla, en
`references/plan.md`. Lo que falle se arregla en el plan (en sus partes) y se vuelve a montar;
si cambia una frase, `plan.py produccion` pide solo su bloque de voz, y `plan.py guion` pone al
día `guion.md`.

**Cada `render.py` trae una revisión automática** (campo `revision`): mide en el navegador si
algún texto o cifra queda **recortado**, se sale de su pieza o de la pantalla, o lo deja la
cámara **fuera de cuadro**, y recorre el vídeo buscando **fotogramas sueltos** (una imagen que
se cuela uno o dos fotogramas entre dos planos, al final de un capítulo o en la unión de dos) y
arranques en falso; cuenta además que cada capítulo tenga los fotogramas de sus planos, ni uno
más. **También escucha**: mide
si algún efecto de sonido suena tan alto como el narrador mientras habla y, si hay
transcriptor, transcribe la mezcla final y la compara con el guion (un tramo que no se
entiende es que algo tapa la voz). No son reglas de diseño:
no dicen cómo tiene que ser una composición, solo que algo se ve roto. Trae dos listas:
**`avisos`** (algo roto: un texto cortado, dos que se pisan, un trazo que tacha una palabra,
un texto del que asoma un trozo antes de entrar, un fotograma que no es de ningún plano, un
guion de pieza que falla, algo que no sale igual en dos renders) y **`observaciones`**
(datos para decidir: poco contraste, letra pequeña, **tramos quietos**, el acento de la voz).
Cuando avisa, **se arregla y se vuelve a montar** hasta que salga `"limpia": true` (cómo, en
`references/problemas.md`). Nunca enseñes al usuario un vídeo con avisos de revisión
pendientes. Las observaciones se miran una a una: o se arreglan, o sabes decir por qué están
bien así. La **quietud** se mide en el vídeo final: los documentales de referencia no pasan
de 4 s sin que cambie nada y en más del 70 % de los medios segundos entra algo; un tramo
quieto que no sea un respiro a propósito pide un `dice:`, una anotación o partir el plano.
Mientras ajustas, `--revision rapida` se salta lo lento; el render que enseñes lleva la completa.

Lo que escribes tú (piezas, `estilo.css`, `efectos.js`) se comprueba en un instante, sin montar:

```bash
"$PY" "<SKILL_DIR>/scripts/revision.py" lint --proyecto "<PROYECTO>"
```

Y la revisión no lo ve todo: una imagen que tapa un texto, un texto encima de una foto que no
se lee, dos rótulos pegados, una composición torcida. Eso se mira **a tamaño real**, no en la
hoja de miniaturas:

```bash
"$PY" "<SKILL_DIR>/scripts/revision.py" piezas --proyecto "<PROYECTO>"     # → montaje/revision/piezas/hoja-NN.jpg
```

fotografía el estado final de cada composición (piezas propias, cartelas, mapas, gráficos,
efectos del catálogo, cifras y nombres) y las junta en hojas de doce con su línea del plan.
Mira también el primer fotograma, la hoja de cada capítulo y cada efecto del catálogo
(`montaje/revision/`). Comprueba plano a plano: lo que se ve es lo que se dice, cada texto
entra con su palabra y da tiempo a leerlo, ningún plano repetido seguido, ningún gráfico
cortado, los rótulos no tapan caras. Para arreglar, **cambia líneas del plan** (otro plano,
otro ancla `en:`, más `peso:`) y vuelve a lanzar: solo se renderizan los capítulos que
cambian. Cuando esté: `--calidad final` (un vídeo de 12 minutos tarda unos 15-20 minutos con su
revisión completa; lánzalo en segundo plano).

## 9. Entrega

**Versión pesada.** Se puede entregar una parte antes que el todo (los primeros capítulos terminados:
`references/3d-render.md`, paso 13), y el render final se lanza suelto de la sesión (paso 14 de esa referencia).

Antes de entregar, la revisión del render final tiene que salir limpia, y la del final, además:
las uniones entre capítulos, las hojas de piezas a tamaño real y la escucha de la mezcla
(`oido`). Si la escucha dice que una frase «no se entiende» con la música baja, no toques la
mezcla todavía: `references/problemas.md` (puede ser una toma con el audio cambiado).

Breve (plantilla en `references/usuario.md`): dónde está el MP4 y `subtitulos.srt`, una copia
ligera para el móvil, qué ha costado (lo que diga `transactions` desde que empezaste; no restes
saldos, la cuenta puede usarla alguien más) y qué cambios son gratis (textos, orden, rótulos,
mapas, música, cortes) y cuáles cuestan (planos nuevos). Deja escrito en
`<PROYECTO>/descripcion-youtube.md` tres títulos y la descripción: un gancho de dos frases con
cifras del guion, de qué va, los capítulos con su minuto (los inicios de capítulo de
`montaje/montaje.json`), las fuentes, los créditos de las imágenes (`archivo/creditos.md`) y de la
música (`musica/musica.json`). Y dile lo que no has podido comprobar: cómo suena.

```bash
ffmpeg -i "<titulo>.mp4" -vf scale=1280:-2 -c:v libx264 -crf 25 -preset medium -c:a aac -b:a 128k -movflags +faststart "<titulo>-ligero.mp4"
ffmpeg -i "<titulo>.mp4" -vf scale=854:-2 -c:v libx264 -b:v 220k -maxrate 300k -bufsize 600k -c:a aac -b:a 64k -ac 1 -movflags +faststart "<titulo>-movil.mp4"
```

(la de 720p, para verla en el ordenador; la de 480p pesa menos de 30 MB en doce minutos y se
puede mandar por el chat).

Y apunta el vídeo en el registro, para que el siguiente no se le parezca:

```bash
"$PY" "<SKILL_DIR>/scripts/variedad.py" registrar --proyecto "<PROYECTO>"
```

## Reglas que no se saltan

- **Créditos con permiso**: coste antes de generar; como mucho una repetición por pieza.
- **Nada inventado**: cada dato con su fuente; las citas, literales y con su origen. Lo que sea
  recreación se rotula como tal (`cabecera: Reconstrucción`). Nada que difame a una persona
  real, y a las personas reales vivas no se les atribuyen actos ni frases sin fuente sólida.
- **No se copia la referencia**: ni frases, ni imágenes, ni marca. Se aprende su forma.
- **Un look, una paleta, una voz y unas fichas** en todo el vídeo.
- **Cada vídeo, su mundo**: el estilo sale del tema; no se repite el de los ejemplos ni el
  del vídeo anterior, tampoco en cómo se mueve. Se parte de la carta de variedad, se compara
  la maqueta con los vídeos anteriores (`variedad.py comparar`) y se registra al entregar.
- **La intro se trabaja aparte y más que el resto** (`references/intro.md`): gancho concreto
  en diez segundos (la cosa, el dato, la comparación; nada abstracto ni pedante), música
  épica propia medida con `compas.py` y cuadrada con `banda.py` (rompe tras el gancho, cumbre
  en el título), planos de segundo y medio a cuatro segundos (ninguno de medio segundo),
  composiciones propias con vídeo vivo, sonidos puestos a mano (`sfx:`) y más transiciones que
  en el resto.
- **Lo que no mide la revisión, se mira**: las composiciones a tamaño real (`revision.py
  piezas`), las uniones entre capítulos y el instante antes de que entre cada texto. Quien ve el
  vídeo lo pausa, y encuentra un fotograma colado o el trozo de una letra.
- **Una frase nueva en un vídeo ya locutado**, con `voz: aparte` (`references/voz.md`): no
  vuelve a pedir la voz de las demás.
- **Ninguna palabra colgada**: un texto entra entero con la frase en la que se dice; si su
  principio se dice antes, espera al resto. Lo hace el montaje (`references/plan.md`), y se
  comprueba en `repaso.md`.
- **Dentro del plano siempre pasa algo**: el texto entra con la voz, los gráficos se
  construyen, los datos llegan sobre el metraje. Los tramos quietos que señale la revisión se
  arreglan o se justifican.
- **Una voz, un acento**: la voz se pide por bloques, se mide con `acento.py` y, lo que avise,
  se le dice al usuario con la toma y el segundo para que lo escuche.
- **Las pruebas reales, sin acreditación en pantalla**: de dónde sale una imagen y su licencia
  no se escriben en el vídeo; van en `archivo/creditos.md`, para la descripción (ahí se cumple
  con las licencias que piden atribución). En pantalla, solo qué es lo que se ve (`pie:`). Una persona real se enseña con
  una foto real y comprobada, nunca con una cara generada.
- **En pantalla, las palabras del narrador**, cuando se dicen (nunca antes), pocas cada vez
  y que se entiendan solas. Las cifras, con sus símbolos: 3,5 %, no «por ciento».
- **Cada texto, en el formato de lo que dice**: el lugar y la fecha, en un rótulo en la
  esquina; la idea de la frase, en grande; la pregunta, a pantalla completa; el comentario,
  con otra letra y en otro sitio. Si todos los textos entran igual, el vídeo se ve uniforme:
  `plan.py revisar` lo cuenta y avisa.
- **La narración, para el oído**: se lee en voz alta antes de locutarla y se repasa en
  `repaso.md` antes de enseñar el vídeo.
- **Más vídeo que foto**: lo que se mueve en la historia se ve moverse. Y con cámara: planos
  largos con un movimiento que empieza y acaba, mezclados con cortos; ninguna duración es fija.
- **Las figuras las pinta Higgsfield**: tú dibujas gráficos, mapas y carteles; una flor, un
  objeto o un retrato dentro de una pieza es una `@ilustracion`, nunca un dibujo a mano.
- **Nada roto**: ni textos o cifras cortados ni fotogramas colados; la revisión de cada render
  tiene que salir limpia antes de enseñar el vídeo.
- **Los personajes no hablan** en pantalla: la voz es la del narrador.
- **Sin marcas ni personajes ajenos** en los prompts de Higgsfield. Si la historia nombra una
  marca, su logo real se baja con `recursos.py logo` y se usa como una prueba más.
- **Vídeo a vídeo**: si pide decenas de golpe, explícale que YouTube no monetiza contenido
  repetitivo hecho en serie y propón ir de uno en uno.

## Si algo falla

Al usuario, una frase y lo que tiene que hacer (`references/usuario.md`). Para arreglarlo tú:
`references/problemas.md` (instalación, plan, render, sonido) y la tabla de errores de
`references/higgsfield.md`.
