# Si algo falla (para arreglarlo tú)

## Instalación

| Síntoma | Qué hacer |
|---|---|
| `preparar` acaba con `"listo": false` y un `error` | Lee el `error`: casi siempre es la conexión (reintenta) o un antivirus que bloquea la descarga. Vuelve a lanzar: lo ya hecho no se repite. |
| Falta `hyperframes` tras instalar | Vuelve a lanzar `preparar`. Si insiste: desde una terminal, `npx --yes hyperframes@0.9.56 browser ensure` y mira qué dice. |
| En Mac, "no se puede abrir porque proviene de un desarrollador no identificado" | Es el FFmpeg portátil. `xattr -dr com.apple.quarantine "<home de la skill>/ffmpeg"`. |
| Probar los scripts sin tocar la instalación del usuario | Variable `DOCUMENTAL_HOME=<carpeta de pruebas>` antes de cada comando. |
| `No module named 'numpy'` (en `compas.py`, `acento.py` o `banda.py`) o `'PIL'` (en `revision.py piezas`) | La instalación es de antes de que se añadieran: vuelve a lanzar `preparar` (sin `--comprobar`); solo añade lo que falta. |
| `referencia.py --mirar` no baja la copia | Ese sitio no deja (o yt-dlp está viejo: `preparar` lo actualiza). Lo que da sin la copia (ficha y subtítulos) sigue valiendo; para ver cómo es, ábrelo en el navegador y haz capturas de la intro. |

## Plan (`plan.py`)

| Mensaje | Qué es |
|---|---|
| `plan.txt, línea N: …` | Error de escritura en esa línea; el mensaje dice qué espera. Los campos van separados por ` \| ` con espacios. Si el plan va por partes, el mensaje dice también la parte y su línea (`línea 177 (partes/05-06.txt:23)`): se arregla ahí. |
| Cambié `plan.txt` y el cambio desaparece | El plan va por partes: `plan.txt` se reescribe con `partes/*.txt` cada vez. Los cambios, en la parte. |
| `partes/orden.txt nombra partes que no existen` | Ese archivo dice en qué orden se unen las partes: corrige el nombre, o bórralo y nombra las partes para que su orden alfabético sea el bueno (`00-cabecera`, `01-intro`, `02`, `03-04`…). |
| `no entiendo «musica: …»` | Las marcas de música son `rompe`, `cumbre`, `baja [nivel]` y `baja nivel "frase" [segundos]`. |
| `el lugar «x» no está declarado` | Falta su `@lugar x "Nombre" \| …` en la cabecera, o el id está mal escrito. |
| `«…» no está en el texto de la toma` | El `en:` tiene que copiar las palabras tal como están en la toma (da igual mayúsculas y tildes). |
| `cámara lenta al 60 %` | Ese plano de vídeo tiene que cubrir más de lo que dura: pon otro plano después, o cambia el ancla del siguiente. |
| `la pieza lleva dentro @k02.1 (1,9 s) y tiene que cubrir 5,0 s` | Un vídeo puesto dentro de una pieza propia (`<video src="@k02.1">`) no da para lo que dura el plano: irá despacio y, por debajo de la mitad, se quedará quieto. Usa un plano más largo, haz que arranque cuando se nombra lo suyo (`data-arranca="frase"`), relévalo con otro en la misma caja (`data-hasta="frase"` en el primero y `data-arranca` con la misma frase en el segundo) o acorta el plano. En una naturaleza muerta (una flor, un objeto) puede dejarse. |
| `el vídeo en marcha dentro de una pieza propia solo vale en un plano G` | En el tablero, una foto con vídeo dentro es `O foto @k02.1 \| vivo`. |
| Una palabra de un texto entra sola, mucho antes que el resto | Ya no debería pasar: el texto se casa en bloque con la frase en la que se dice entero, y si su principio se dice antes espera al resto (`references/plan.md`, «Cómo se casa el texto con la voz»). Si aún pasa, el texto está hecho con palabras de dos frases distintas: escríbelo con palabras que el narrador diga seguidas. `repaso.md` dice a qué segundo entra cada texto. |
| `necesita al menos N s para leerse` | Un gráfico con poco tiempo: `peso: 2`, quítale el `en:` al plano siguiente, o mételo en un silencio (`~ 3`). |
| `N palabras en pantalla en X s; da tiempo a leer M` | Demasiado texto: deja el titular y la frase marcada, parte la idea en dos tomas o alarga la `pausa:`. |
| `lo que se lee no repite nada de lo que se dice` | El texto de esa pieza no está en su toma: escríbelo con las palabras del narrador, o cambia la frase del narrador. |
| `la pieza libre espera {{clave}}` | A esa línea le falta ese texto (`clave: …`), o la plantilla debería llevar `{{clave\|por defecto}}`. |
| `la pieza libre usa @nombre y esa imagen todavía no existe` | Esa textura o imagen aún no se ha generado: saldrá en la siguiente vuelta de producción. |
| Los cortes no caen en la palabra | Sin transcriptor el error es de 0,1-0,3 s. Para clavarlos: `preparar … --con-transcriptor` (añade faster-whisper), borra `voz/medidas.json` y vuelve a montar. Con transcriptor, la primera palabra tras una pausa ya se ajusta sola al final del silencio. |
| Un texto aparece antes de que el narrador lo diga | Mira en `repaso.md` qué se oye en ese plano. Si el texto no está dicho en su toma, cámbialo por palabras que sí suenen (o cambia la frase). Si quieres otro momento: `texto_en: "palabras"`. En una pieza propia, ponle `data-cuando` a esa parte. |
| Dos frases suenan pegadas, o un título se oye como principio de la frase siguiente | Tienen que ser dos frases (punto, no coma ni dos puntos) y, si hace falta más aire, `[0.8]` entre las dos. No hay que volver a locutar: se vuelven a unir. |
| Una frase se oye rara o cortada | Reescríbela en `plan.txt` (para el oído) y `plan.py produccion`: se regenera solo esa frase. |

## Render (`render.py`)

| Síntoma | Qué hacer |
|---|---|
| `HyperFrames no pudo renderizar cNN` | El mensaje trae la cola del error. Si es de un archivo que falta, vuelve a lanzar `plan.py montar`. Si es del navegador, relanza una vez. |
| Un capítulo tarda mucho | Va a un segundo de render por segundo de vídeo, más o menos. Para ir más rápido mientras ajustas, `--calidad borrador` y capítulos de 1-2 minutos. |
| Cambié `plan.txt` y el vídeo sale igual | Falta `plan.py montar` antes de `render.py`. |
| Quiero rehacer un capítulo a la fuerza | `--solo c03`. |
| Un gráfico se ve cortado o un texto se sale | Textos más cortos: título ≤ 45 letras, golpe ≤ 16, cita ≤ 220, rótulo ≤ 28 por línea, nodo del tablero ≤ 24. En una pieza propia: `white-space: nowrap` y un tamaño de letra que quepa en su `ancho:`. |
| Una tipografía del estilo sale como una serif cualquiera | No está en el proyecto: `fuentes.py --familia "Nombre:400,700"` (el nombre exacto de Google Fonts) y vuelve a montar. Los pesos que uses tienen que estar pedidos. |
| Un trazo (una curva, una raya) aparece de golpe en vez de dibujarse | Lleva `data-efecto="dibuja"` y un `data-dura` que se vea (1-2 s), y el plano tiene que durar más que eso: dale `pausa:` a la toma. |
| Una pieza propia sale vacía o sin animar | Mira que sus `data-cuando` copian palabras de su toma y que el guion (`<script type="text/x-doc">`) no falla: abre `montaje/hf/cNN/` con `npx hyperframes snapshot . --at <segundo>`. |
| El estilo no cambia tras tocar `estilo.css` | Falta `plan.py montar` antes de `render.py`. |
| El usuario quiere retocar a mano | Cada capítulo es un proyecto HyperFrames (`montaje/hf/cNN/`): `npx hyperframes preview` dentro lo abre en su Studio. Lo que cambie ahí se pierde al volver a montar; mejor llévalo a `plan.txt`. |

## Revisión automática (el campo `revision` de `render.py`)

La revisión no dice cómo tiene que ser un diseño; dice qué está roto o no va a salir como se ve. Trae dos listas:

- **`avisos`**: algo roto. Se arregla y se vuelve a montar hasta que salga `"limpia": true`.
- **`observaciones`**: datos para decidir (poco contraste, letra muy pequeña, un texto más ancho que su caja, tramos
  quietos). No cambian `limpia`: míralas y decide tú si son a propósito.

`segundos` dice lo que ha tardado cada comprobación. Cada capítulo se revisa una vez por render; si no cambia, vale
la revisión apuntada. Para ir deprisa mientras ajustas: `render.py … --revision rapida` (sin la comprobación de
HyperFrames ni la quietud). Con `--calidad final` la comprobación de HyperFrames añade su repaso de oficio (textos
que no da tiempo a leer): tarda más o menos lo que dura el vídeo.

| Aviso | Qué es y cómo se arregla |
|---|---|
| `«…» recortado (N px por …)` | Una caja con el desborde oculto le come un trozo a ese texto o a esa cifra. Dale sitio: letra más pequeña o caja más grande en `estilo.css` o en la pieza; en una pieza de serie, menos texto. |
| `«…» se sale de su pieza` / `de la pantalla` | El texto es más ancho o más alto que su pieza: `ancho:` / `alto:` mayores en la línea, letra más pequeña, texto más corto o `white-space: normal` para que parta en dos renglones. |
| `«…» queda fuera de cuadro` | La cámara, parada sobre esa pieza, no lo enseña entero: quita `zoom: cerca`, usa `zoom: medio`, o haz la pieza menos ancha. |
| `«…» se ve partido por el encuadre` | En un documento, un renglón que sí se ve queda cortado por un lado cuando la cámara se acerca a lo marcado: `zoom: medio` en esa línea, o menos texto en el documento. |
| Un texto que sangra a propósito sigue avisando | Ponle `data-sangra` a ese elemento en el HTML de la pieza. |
| `hay una imagen que dura 1 fotograma` | Algo se cuela entre dos planos. Mira la tira que indica (`montaje/revision/…jpg`). Si es un plano de Higgsfield con un fotograma raro dentro, usa otro plano del clip o recórtalo con otro ancla; si es del montaje, vuelve a lanzar `plan.py montar` y `render.py`; si sigue, es un fallo de la skill: dilo. |
| `el capítulo cambia de imagen de golpe a los N fotogramas de empezar` | Lo primero que se ve no es lo que tiene que verse. Suele ser una pieza propia que aparece tarde: en el primer plano del vídeo, lo que deba estar desde el principio no lleva `data-cuando`. |
| `lo último que se ve del capítulo es otra imagen, que dura N fotogramas` / `unión de cNN con cMM: entre los dos capítulos se cuela una imagen` | Al acabar un capítulo (o al empezar el siguiente) se ve durante uno, dos o tres fotogramas lo que hay debajo del plano: el tablero o el fondo. Mira la tira (`montaje/revision/union-cNN-cMM.jpg`). Si el mismo render avisa de la cuenta de fotogramas, es eso (la fila de abajo); si no, el último plano de ese capítulo no llega a su final o el primero del siguiente aparece tarde: mira sus líneas, vuelve a lanzar `plan.py montar` y `render.py`. |
| `el capítulo se va a renderizar con N fotogramas de más` / `el render tiene N fotogramas y el capítulo dura M` / `N fotogramas sin ningún plano` / `el plano no cubre N fotogramas de los suyos` | La cuenta de fotogramas del capítulo no casa con la de sus planos. En los que sobran o quedan sin plano se ve un instante lo que hay debajo, y la imagen se descuadra del sonido en lo que queda de vídeo. Se cuenta dos veces: antes de renderizar, en el HTML del capítulo, y después, en el render. No es de tu plan sino del montador: vuelve a lanzar `plan.py montar` y `render.py`; si sigue, cuéntalo como fallo de la skill con el aviso entero. |
| `de «…» se ve un trozo de A×B px antes de que entre` | El efecto de entrada de ese texto no lo esconde entero en su estado de salida, y ese trozo está en pantalla desde que empieza el plano. Casi siempre es un recorte (`clip-path: inset(…)`) con márgenes negativos: deja libre una franja por fuera de la caja y ahí cae el rabo de una «j», una «g» o una «p», o el vuelo de una cursiva. En `efectos.js` (o en el guion de la pieza), que el recorte de salida cierre: el lado que esconde más su contrario suman 100 % o más (`inset(120% -6% -14% -6%)`, no `inset(100% -6% -14% -6%)`). Si asoma a propósito, `data-asoma` en ese elemento. |
| `efectos.js, línea N: recorte que no cierra` | Lo mismo, visto al leer el archivo, antes de montar nada: ese `inset(…)` esconde un lado entero y deja una franja a la vista por el contrario. Súbelo hasta que cierre. |
| `un efecto de sonido suena tan alto como la voz o más` | En ese segundo un golpe, un chasquido o un barrido cae encima de una frase. Mira en `repaso.md` qué plano entra ahí: mueve su ancla (`en:`) para que el efecto caiga en una pausa, o baja todos los efectos con `--vol-efectos 0.3`. |
| `en la mezcla no se entiende «…»` | El transcriptor no reconoce esas palabras en el vídeo final: la música o un efecto las tapan (`--vol-musica 0.14`, `--vol-efectos 0.3`), o esa frase está mal locutada (bórrala de `voz/` y `plan.py produccion`). Un nombre propio suelto no avisa. |
| `oido: sin transcriptor…` | No es un fallo: sin transcriptor no se puede comprobar si la mezcla se entiende. La medida de niveles sí se hace siempre. |
| `sin_medir: …` | La medición no pudo abrir el capítulo (sin conexión, o una pieza propia con un error en su guion). El render sirve, pero revisa tú la hoja con más cuidado y arregla el error de la pieza. |
| `No se renderiza cNN: saldría congelado` + `el guion de la pieza falla (…)` | El `<script type="text/x-doc">` de la pieza de esa línea (o un efecto de `efectos.js`) da ese error al montar. Sin arreglarlo la animación del capítulo entero no arranca, así que no se gasta el render. Corrige el guion (el error dice qué nombre o qué línea), `plan.py montar` y otra vez `render.py`. |
| `«A» se pisa con «B»` | Dos textos de la misma pieza ocupan el mismo sitio en el momento en que el plano ya está entero. Dale a cada uno su zona (otra posición, menos letra, que uno se vaya con `data-sale` antes de entrar el otro). Si se pisan a propósito, `data-layout-allow-overlap` en uno de los dos. |
| `«…» queda tapado (N %) por …` | Algo opaco de la misma pieza está pintado encima de ese texto (va después en el HTML o tiene más `z-index`). Sube el texto (`position: relative; z-index: 2`) o mueve lo que tapa. Si la capa de encima es translúcida o va fundida a propósito, márcala con `data-layout-allow-occlusion`. |
| `«A» y «B» se pisan (N px de alto a lo largo de M px): son dos capas del mismo plano` / `«A» se mete en la cartela de «B»` | Dos textos de capas distintas del mismo plano se ven a la vez y se enciman: un `rotulo:`, un `nombre:`, una `cifra:`, un `dice:` (o su variante, `#apunte`), un `credito:` o el pie de una foto de archivo; o la letra de uno entra en la cartela (la caja pintada) del otro. Se mide con la tinta que se ve cuando el plano ya está entero: dos `dice:` que se relevan o un texto que ya se ha ido no cuentan. Quita una de las dos capas o cámbiala de sitio: `dice: … @arriba` / `@abajo` / `@izq` / `@der`, el otro lado en `cifra:`, `x:`/`y:` en `nombre:`, o la posición de esa clase en `estilo.css` (`.dice-apunte`, `.credito`, `.archivo-pie`). Si van encimados adrede, `data-layout-allow-overlap` en uno (en una pieza propia). |
| `un trazo cruza «…» (el N % de su ancho): se lee tachado` | En una pieza o un efecto tuyo, una línea (un trazo de SVG, una raya) pasa por encima de las letras de un texto que no es el suyo: el conector que acaba dentro de la nota, la curva de una gráfica sobre su rótulo. Mueve el texto o acorta el trazo. El círculo, el subrayado o la tachadura de una palabra (un trazo que vive alrededor de ese texto) no avisan; si un trazo tiene que cruzar un texto adrede, pon `data-tacha` en el trazo o en el texto. |
| `en el montaje «…», un trazo cruza «…»` / `«A» se pisa con «B»` / `«…» se sale de la pantalla` (o `de la caja del montaje`) / `«…» no cabe en su caja y sale recortado` | Lo mismo, dentro de un elemento del catálogo de HyperFrames (plano `H` o capa `hf:`), mirado ya dibujado con el runtime real. Ahí no hay marca que valga: se arregla desde la línea de `plan.txt`. Texto o nota más cortos, la palabra clave en otro sitio de la frase (el conector y la nota salen de ella: si la palabra clave va al final del renglón, la nota se va fuera por la derecha), otro `style:`, sin `note:`, o una `caja:` más ancha. «No cabe en su caja» es un rótulo más largo que el nodo, la píldora o la barra que lo lleva dentro del elemento (esas cajas no crecen): acórtalo a una o dos palabras o haz el esquema como pieza propia. Abre la foto que dice el aviso (`montaje/revision/hf-<plano>.png`): es el montaje a tamaño real. |
| `… es opaco, ocupa toda la pantalla y tapa todo lo demás del plano` | Un fondo de la pieza está por encima de su contenido: ponlo el primero en el HTML o dale `z-index: 0` y al contenido `z-index: 1`. |
| `«…» se sale de su caja` / `de la pantalla` (con `px por …`) | Lo mismo que los textos recortados de arriba, medido por HyperFrames en la caja que contiene al texto: más sitio, menos letra o menos texto. A propósito: `data-sangra`. |
| `al abrir el capítulo en el navegador: no se encuentra el archivo …` / `no se pudo cargar …` | La pieza nombra una imagen que no está en el montaje. Las imágenes del vídeo se nombran con `@` (`src="@ilustracion-flor"`, `url(@textura-marmol)`), no con rutas ni direcciones de internet. |
| `al abrir el capítulo en el navegador: …` (otro mensaje) | Un error de JavaScript al cargar el capítulo: casi siempre un guion de pieza. El mensaje trae el nombre que falla; corrígelo y vuelve a montar. |
| `HyperFrames no acepta algo en la composición: …` | Su comprobación estática ha visto algo que rompe el render (azar sin semilla, un archivo que no existe, una dirección de internet). Suele repetir un aviso de `piezas/…`: arregla ese. |
| `… depende del orden en que se visitan los fotogramas` | Ese elemento vale una cosa si la línea de tiempo llega desde el principio y otra si vuelve desde el final: tiene dos movimientos sobre la misma propiedad que se pisan, o un `tl.to`/`tl.from` que parte «de lo que haya». En el guion de la pieza usa siempre `tl.fromTo(el, {estado de salida}, {estado de llegada}, segundo)`, no animes la misma propiedad del mismo elemento desde dos sitios (anima un envoltorio) y, si encadenas dos sobre la misma, que el segundo lleve `immediateRender: false` y empiece donde acaba el primero. Si dice «es del motor de la skill», no es de tu vídeo: no bloquea, pero avisa de ello. |
| `… cambia con el vídeo parado: depende del reloj` | Algo se mueve solo, sin que avance la línea de tiempo: una `transition` de CSS sobre algo que se anima, un `setInterval`/`setTimeout`, un `requestAnimationFrame` o un `gsap.to` suelto. El render salta de fotograma en fotograma y lo pilla a medias. Quita la transición y lleva el movimiento a la línea de tiempo (`data-cuando`/`data-efecto` o `tl.fromTo` en el guion). |
| `piezas/x.html, línea N: azar sin semilla` / `reloj` / `red` / `fuera de la línea de tiempo` / `mueve la línea de tiempo` | Lo que hace que un render no salga igual dos veces. Azar: `Doc.azar("clave")` (en un efecto, `c.azar("clave")`) devuelve siempre la misma serie. Relojes y temporizadores: todo movimiento va a `tl` con su segundo. Red: nada de `fetch` ni direcciones de internet. `gsap.to(...)` suelto: `tl.fromTo(...)`. `tl.play()`, `tl.seek()`…: la línea de tiempo la lleva el render. |
| `piezas/x.html, línea N: transición de CSS` | Igual que «depende del reloj»: fuera la `transition`; anímalo con `data-cuando`/`data-efecto` o en el guion. Una `animation` con `@keyframes` sí vale (HyperFrames la lleva fotograma a fotograma), pero corre desde que empieza el capítulo, no desde su palabra: solo para bucles de adorno. |
| `piezas/x.html, línea N: ruta suelta` / `dirección de internet` / `guion en otro archivo` / `<iframe>`, `<link>`… | Eso no llega al montaje: cada capítulo solo lleva lo que se nombra con `@` y lo que va escrito dentro de la pieza. Imágenes: `@ilustracion-…`, `@textura-…`, `@k01.3`. Tipografías: `fuentes.py`. Estilo común: `estilo.css`. |
| `piezas/x.html, línea N: clase repetida entre piezas` | Dos piezas abren reglas con la misma clase (`.caja { … }` en las dos): el CSS de una pieza vale para todo el vídeo, así que se visten una a otra. Pon delante de cada regla la clase propia de la pieza (`.lam .caja`, `.prc .caja`) o lleva lo común a `estilo.css`. |
| `plan.txt, línea N: marcador sin resolver («{{clave}}»)` / `marcador sin cerrar` | A esa línea le falta ese texto (`clave: …`) o la plantilla tiene un `{{` a medias: saldría escrito tal cual en pantalla. |
| `piezas/x.html, línea N: id del motor` | Ese `id` lo usa el montaje (o tiene forma de id de plano): cámbialo o usa una clase. |

| Observación (no bloquea) | Qué es |
|---|---|
| `«…» tiene poco contraste con su fondo (N:1; para leerse bien, 3:1)` | Medido sobre la imagen real. Si es letra tallada, una marca de agua o un fondo con textura puede ser a propósito; si es texto que hay que leer, usa el color que sugiere u oscurece el fondo debajo. |
| `«…» se ve a N px de letra: en un móvil no se lee` | Con la cámara puesta, ese texto queda por debajo de unos 28 px. Para un crédito puede valer; para algo que cuenta la historia, más letra o `zoom: cerca`. |
| `«…» está en pantalla N s: no da tiempo a leerlo` (solo con `--calidad final`) | Ese texto entra y se va demasiado pronto: `peso:` al plano, otro ancla, o menos texto. |
| `«…» es más ancho que la caja que lo contiene` | La caja del texto (no su tinta) sobresale de su contenedor. Mira la hoja: si no se ve salirse, déjalo. |
| `quietud: línea N (hacia m:ss): N s sin que cambie nada en pantalla` / `en el N % de los medios segundos entra algo nuevo` | Medido en el vídeo final (`revision.quietud`): los documentales de referencia no pasan de 4 s sin un cambio y en más del 70 % de los medios segundos entra algo. Un tramo quieto puede ser un respiro a propósito; si no lo es, dale algo a ese plano: una anotación con `data-cuando`, un `dice:`, partirlo en dos, o vídeo en lugar de foto. La deriva lenta de la cámara y el grano no cuentan como cambio. |
| `piezas/x.html, línea N: marcador dentro de <style>` | Un `{{valor}}` dentro del CSS de la plantilla: como el CSS es global, si la plantilla se usa dos veces con valores distintos gana el último. Pásalo al elemento: `style="--alto: {{alto}}"` y `var(--alto)` en la regla. |
| `piezas/x.html, línea N: regla sobre una clase del motor` / `regla sin la clase de la pieza` | Esa regla viste más de lo que parece (todas las piezas de serie con esa clase, o todos los `div` del vídeo). Si es lo que quieres, va en `estilo.css`; si no, ponle delante la clase de la pieza. |
| `piezas/x.html, línea N: tipografía que no está en el proyecto` | Saldrá con una letra cualquiera, distinta en cada ordenador: `fuentes.py --familia "Nombre:400,700"`. |
| `piezas/x.html, línea N: animación de CSS` / `guion fuera de la línea de tiempo` / `ratón o teclado` | Avisos de cosas que no harán lo que parece en un render (corre desde el principio del capítulo, se ejecuta al cargar, no hay ratón). |
| `efectos de sonido que no existen y no suenan: …` | Ese nombre no está ni en `<PROYECTO>/sfx/` ni entre los de serie. |
| `acento` | Informativo: lo que mide `acento.py` de la locución. |

**Mira los montajes del catálogo.** Cada plano `H` y cada capa `hf:` deja una foto a tamaño real, ya dibujado, en
`montaje/revision/hf-<plano>-h.png` (o `-kN.png` para la capa); `revision.montajes` las lista con su línea de
`plan.txt` y sus textos. La revisión mide lo que puede (trazos sobre textos, textos que se pisan o se salen), pero un
elemento del catálogo viene hecho y no lo has visto nunca con tus textos: abre la foto antes de enseñar el vídeo.

Marcas para lo que es a propósito, en el HTML de la pieza: `data-tacha` (un trazo que cruza un texto adrede),
`data-sangra` (un texto que se sale o se recorta adrede), `data-asoma` (un texto del que se ve un trozo antes de entrar, adrede),
`data-layout-allow-overlap` (dos textos encimados adrede), `data-layout-allow-occlusion` (una capa que cubre texto
adrede) y `data-layout-ignore` (un adorno que no hay que mirar).

Los efectos de sonido del proyecto mandan sobre los de serie: si existe `<PROYECTO>/sfx/<nombre>.wav` (por ejemplo
`sfx/tic.wav`), la mezcla usa ese; `efectos_del_proyecto` en el resultado dice cuáles.

Para repetir la revisión sin renderizar: `"$PY" "<SKILL_DIR>/scripts/revision.py" --proyecto "<PROYECTO>"` (con
`--calidad final` si el render es el final; `--rapida` se salta la comprobación de HyperFrames y la quietud). Solo lo
que has escrito tú (piezas, `estilo.css`, `efectos.js`), en un instante y sin montar:
`"$PY" "<SKILL_DIR>/scripts/revision.py" lint --proyecto "<PROYECTO>"`. Solo la quietud de un vídeo:
`"$PY" "<SKILL_DIR>/scripts/revision.py" quietud --proyecto "<PROYECTO>" [--video X.mp4]`. Lo que la
revisión no ve (una imagen que tapa un texto, dos rótulos pegados, un texto sobre una foto que no
se lee): `"$PY" "<SKILL_DIR>/scripts/revision.py" piezas --proyecto "<PROYECTO>" [--solo c01]` fotografía
el estado final de cada composición a tamaño real y las junta en hojas con su línea del plan.

## Sonido

| Síntoma | Qué hacer |
|---|---|
| Sin música | Falta `musica/musica.mp3`: lanza `musica.py`, o pásale un archivo con `--musica`. |
| La intro suena igual de contenida que el resto | Lleva música propia: elige una pista que rompa y tenga cumbre midiéndola con `compas.py`, y cuádrala con el montaje (`@musica intro=…` y `banda.py`; `references/intro.md`). |
| `banda.py`: «entre el golpe y el título hay X s y la pista da Y s: añade/quita Z s de pausa» | La pista no cuadra ni repitiendo frases ni cambiando el tempo un 3 %: cambia la `pausa:` de una toma de la intro (o un `[0.6]`) en esos segundos, `plan.py montar` y otra vez `banda.py`. Si son muchos segundos, elige otra pista. |
| `banda.py`: «no sé dónde rompe la intro» | Marca el plano del golpe con `musica: rompe` (o ponle `trans: flash`). |
| `banda.py`: «no se cuadra repitiendo o quitando frases» | La pista y la intro tienen tamaños muy distintos (una intro de 90 s con una pista de 30 s hasta la cumbre): otra pista, o `rompe=` y `cumbre=` a mano en `@musica` si la medida se equivocó (compruébalo con `compas.py --json`). |
| La música de un tramo entra fuera de su sitio, o se acaba antes del final | Si la montaste tú con FFmpeg: un `adelay` detrás de `acrossfade` o de `loudnorm` pone el silencio al final y deja la pista donde estaba (ffmpeg 8). `banda.py` retrasa con `concat` y un silencio delante; haz lo mismo. |
| La última frase del vídeo suena sin música | La pista de `desde=fin` se apaga sola y acaba con segundos mudos (las de Mixkit, 5-10 s). `banda.py` mide ese silencio (`cola_muda_fin` en su salida) y hace que lo que suena acabe con el vídeo. Si se monta a mano, mide la cola con `silencedetect` y no cuentes esos segundos. Pasa sobre todo cuando se quita algo del final (un paréntesis de patrocinio, una despedida): antes lo tapaba. |
| Falta un golpe o una subida en un momento concreto | `sfx: impacto` · `sfx: subida-corta -2.15` en la línea del plano (`references/plan.md`); los sonidos de cine se bajan con `recursos.py sfx`. |
| La música tapa la voz, o apenas se oye | `--vol-musica 0.14` (más baja) o `0.28` (más alta). Por defecto 0.2; ya baja sola al hablar. |
| Los efectos cansan o pisan la voz | Ya bajan solos mientras se habla. Más bajos: `--vol-efectos 0.3` (por defecto 0.42). A 0 se quitan. |
| Se oye el sonido raro de un clip | `--ambiente 0`. |
| Los efectos o el sonido de los clips suenan antes de tiempo desde un capítulo en adelante | Una pista de capítulo (`montaje/audio/sfx-cNN.flac` o `amb-cNN.flac`) salió más corta que el capítulo y, al unirlas, adelantó todo lo de detrás. Lo hacía ffmpeg 8 una vez de cada seis (`amix` + `apad`); `render.py` ya fija la duración con un silencio de base, mide cada pista y avisa si la unida no dura lo que el vídeo. |
| Una toma suena distinta a las demás | Borra su archivo de `voz/` y vuelve a `plan.py produccion`: se regenera sola. |
| La escucha dice «en la mezcla no se entiende» y la música está baja | Antes de tocar la mezcla, transcribe ese trozo de `montaje/audio/voz.flac` (la voz sola): si ahí se oye **otra frase**, el archivo de esa toma no es el suyo. Pasó al añadir tomas con `voz: aparte` en un vídeo ya locutado (los números se corren y la marca de corte no llevaba el texto: la toma 19 salió con el audio de la 20). Ya no pasa, y `plan.py montar` vuelve a cortar sola cualquier pareja de tomas con el archivo idéntico; si vuelve a verse, borra ese `voz/tNNN.mp3` y `plan.py montar`: se corta otra vez de su bloque, gratis. |
