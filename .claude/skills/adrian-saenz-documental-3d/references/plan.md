# El guion técnico (`plan.txt`)

Un archivo de texto: arriba, la cabecera del vídeo; después, capítulo a capítulo, cada **toma**
de narración con sus **planos** debajo, uno por línea. Es lo único que escribes para montar el
vídeo. Los comentarios empiezan por `//`. Los campos de una línea se separan con ` | ` (barra
con un espacio a cada lado).

```
@video titulo="El hombre que vendió la Torre Eiffel" idioma=es fps=24
@estilo acento=#e9a23b tinte=#e9a23b tinte_fuerza=0.10
@look 3d
@voz tipo=element id=<voice_id>
@personaje lustig "Victor Lustig" | slim man in his mid-thirties, thin moustache, black bowler hat, charcoal three-piece pinstripe suit
@lugar hotel "Hôtel de Crillon" | private salon of a grand Paris hotel in 1925, dark wood panelling, crystal chandelier, long mahogany table, warm lamp light

== La estafa

> En 1925, un hombre vendió la Torre Eiffel. No era suya, y aun así cobró por ella. Dos veces.
V calle/lustig | wide from behind: a man in a bowler hat walks toward the glowing tower | rotulo: París / 1925
V calle | low angle of the iron lattice against the night sky | en: "vendió"
V calle/lustig | close-up, a small confident smile | en: "No era suya" | trans: flash
F hotel | macro of an envelope of banknotes on the mahogany table | en: "cobró"
T golpe | *DOS* VECES | en: "Dos veces"

~ 3.4
T titulo | El hombre que vendió la Torre Eiffel | pre: Una historia real
```

## Cabecera

| Línea | Para qué |
|---|---|
| `@video titulo="…" idioma=es fps=24` | Título (nombre del MP4), idioma de la narración y fotogramas por segundo (24). Solo horizontal 16:9. |
| `@estilo acento=#rrggbb …` | La paleta, los materiales y las tipografías del vídeo, decididos en la biblia visual (`references/direccion-de-arte.md`, que trae la tabla completa). La línea se puede repetir. Colores: `acento`, `fondo`, `tinta`, `papel`, `tinta_papel`, `marca` (anotaciones), `hilo` (hilos y rutas), `cinta`, `cinta_tinta`, `foto_borde`, `resalte`; mapas: `tierra`, `tierra2`, `mar`, `frontera`. Acabado: `tinte` y `tinte_fuerza` (0-0.2), `grano` (0-0.3), `etalonaje="contrast(1.06) saturate(0.86)"`, `foto_filtro="sepia(0.3)"`. Tipografías: `f_titular="'Cinzel', serif"`, `f_etiqueta`, `f_cuerpo`, `f_fino`, `f_doc`, `f_maquina`, `f_mano`. |
| `@look …` | El aspecto de todo lo que genera Higgsfield. Lo normal es **una frase tuya en inglés** hecha para este tema (medio, luz, paleta, lente, época); `3d` (render 3D de documental) y `cine` (realista de película) son dos atajos. Una por vídeo. |
| `@ilustracion id \| motivo y medio, en inglés \| fondo: blanco \| forma: 3:4 \| como: otra` | Una **figura** para una pieza propia (una flor, un objeto, un animal), pintada por Higgsfield (2,5 créditos) y aislada sobre blanco o negro para fundirla con la pieza: `<img class="funde-claro" src="@ilustracion-id">`. Las figuras no se dibujan a mano; los gráficos, mapas y carteles, sí (`references/direccion-de-arte.md`). |
| `@textura id \| descripción en inglés` | Una superficie sin costuras generada con Higgsfield (2,5 créditos): mármol, pergamino, pizarra, fieltro… Se usa como `@textura-id` en el fondo del tablero (`@mundo … fondo=@textura-id`), en `estilo.css` y en las piezas propias (`url(@textura-id)`). |
| `@voz tipo=element id=<voice_id>` | La voz (`pausa_frase=0.45` cambia el silencio entre dos frases de una misma toma). Tiene que ser **nativa del idioma del vídeo**: las voces de serie de Higgsfield (`tipo=preset`) son inglesas y en español suenan con acento. En castellano, una voz clonada (`tipo=element`): ver `references/higgsfield.md`. Se pide **por bloques** de varias tomas para que no cambie de acento de una frase a otra; `tomas=2` pide dos versiones de cada bloque y se queda la mejor; `variante=elevenlabs_v4 estabilidad=0.8` cambia el motor (el que menos cambia de acento; 0,23 créditos por cada 50 letras en vez de 0,15); `por=frase` vuelve a una petición por frase. Ver `references/voz.md`. **Con el proveedor de serie (ComfyUI y ElevenLabs)**: `id` es el voice_id de ElevenLabs (`tipo` no hace falta); `acento=mx` (o `latam`) para una voz de México o América, que el seseo no cuente como fallo; `modelo=eleven_v3` fuerza otro modelo; `velocidad=` y `codigo_idioma=es` si hacen falta. |
| `@personaje id "Nombre" \| descripción en inglés` | Cada persona que sale en más de un plano: edad, complexión, cara, pelo, ropa pieza a pieza con colores y un rasgo que se recuerde. De aquí sale su ficha. |
| `@lugar id "Nombre" \| descripción en inglés` | Cada sitio donde pasan cosas: qué es, época, materiales, luz. De aquí sale su imagen de referencia. Planifica 1 lugar por cada 60-90 s de vídeo. |
| `@modelos imagen=… video=…` | Solo si la cuenta tiene modelos mejores que los de serie (`references/higgsfield.md`). `@modelos proveedor=higgsfield` vuelve a generar con Higgsfield; de serie es `comfy` (`references/comfy.md`). |
| `@musica intro=… sube=5` · `@musica pista=… desde=c02` · `@musica cruce=3 nivel=-18` | La banda sonora, que monta `banda.py` con los tiempos reales: una pista propia para la intro (rompe en el plano de `musica: rompe` y culmina en el de `musica: cumbre`; `rompe=`, `frase=` y `cumbre=` si no quieres que los mida) y una pista por tramo para el resto (`desde=` un capítulo, `c05+12`, un segundo o `fin`, que la hace acabar con el vídeo). Ver `references/intro.md`. |

## Un vídeo largo, por partes

Un plan de 10-20 minutos tiene 400-600 líneas: escríbelo **por partes**, en
`<PROYECTO>/partes/`: `00-cabecera.txt` (la biblia visual y la cabecera), `01-intro.txt` (el
capítulo de la intro, que se trabaja aparte) y un archivo por cada uno o dos capítulos
(`02.txt`, `03-04.txt`…). Cada orden de `plan.py` las une en `plan.txt` por orden de nombre (o
en el de `partes/orden.txt`, un nombre por línea) antes de leerlo: **los cambios se hacen en las
partes**, nunca en `plan.txt`, que se reescribe solo. Los avisos dicen dónde está cada línea:
`línea 177 (partes/05-06.txt:23)`. Escribe una parte, `plan.py revisar`, la siguiente.
`plan.py guion` vuelve a escribir la narración de `guion.md` tal como ha quedado en el plan
(conserva su cabecera y sus fuentes). El ejemplo entero: `ejemplos/tulipanes/partes/`.

## Capítulos, tomas y silencios

- `== Título` abre un capítulo. Cada capítulo se renderiza por separado: hazlos de 1 a 2,5
  minutos y, si cambias algo, solo se rehace el suyo.
- `> texto` es una **toma** de narración: **una idea**, con las frases que necesite, escritas
  para el oído (`references/guion.md`). Cada toma es un audio; su número es su orden en el
  archivo. La voz se pide por **bloques** de varias tomas seguidas (así no
  cambia de acento de una frase a otra) y al recoger se corta sola en sus tomas, en los
  silencios. `[0.8]` entre dos frases deja esa pausa exacta (`> Holanda, 1637. [0.6] Un solo
  bulbo…`): úsalo tras un título, antes de un giro, antes de la frase que remata. Sin marca se
  respeta la pausa que hizo la voz, con un mínimo de 0,45 s. Cambiar una pausa no cuesta nada
  (se vuelve a cortar); cambiar una frase regenera su bloque, unos 3 créditos: repasa el guion
  antes de locutar. Añade ` | pausa: 0.8` al final para dejar un
  respiro más largo antes de la toma siguiente (por defecto 0,28 s): es el tiempo en que se
  termina de leer lo que hay en pantalla. Con ` | voz: aparte` la toma se locuta sola, en su
  propio bloque, y no cambia los bloques de las demás: así se añade una frase (un CTA, una
  despedida) a un vídeo ya locutado sin volver a pedir su voz (ver `voz.md`).
- `~ 3.4` es un **silencio** de 3,4 segundos (solo música y efectos): para el título, una
  cifra, un mapa que necesita aire.
- Los planos escritos debajo de una toma o de un silencio **se reparten su duración**.

## Cuándo entra cada plano, y lo que se lee

Lo que se lee en pantalla **repite lo que se oye** y entra con la palabra. Es la regla que más
se nota cuando falla: un texto que el narrador no dice distrae, y uno que llega antes o
después de su palabra parece un error.

- **Los planos con texto se colocan solos**: el montaje busca en la toma las palabras de su
  titular, su pie o su cifra y hace entrar el plano cuando se dicen. Dentro del plano, lo
  mismo: el pie de una foto se escribe cuando se nombra a la persona, la marca se dibuja al
  decir lo marcado, el sello cae en su palabra, la frase tecleada sigue a la voz y la ruta del
  mapa llega al nombrar el destino.
- Para eso el texto tiene que estar **con las palabras del narrador** («Estafador», no
  «Delincuente profesional»). Las cifras pueden ir en número (`130` por «ciento treinta»).
- `en: "palabra o frase"` fija a mano cuándo entra un plano (tal como está escrito en la
  toma): para el metraje sin texto y para cuando quieras otro momento.
- **El texto de una pieza no se enseña antes de decirse.** La pieza puede llegar antes (la
  cámara tarda en viajar hasta ella), pero su titular, su cifra o su frase marcada aparecen
  cuando suenan; lo que ya se ha dicho al llegar se lee nada más entrar. Si quieres otro
  momento, `texto_en: "palabras de la toma"` lo decide; `texto_en: ya` lo deja puesto desde
  que la pieza entra (un membrete, un título que hace de marco). En una pieza propia, cada
  parte lleva su `data-cuando`; lo que no lo lleva entra con el texto de la pieza, y
  `data-fijo` lo deja desde el principio.
- **Un rótulo sobre el metraje** (`rotulo:`, `nombre:`, `cifra:`) entra igual, con su palabra.
  Si esa palabra se dice cuando el plano ya está acabando, el rótulo es del plano siguiente.
- **Cada texto se entiende solo**, como una etiqueta: quien lo lee sin oír sabe qué es. «La
  primera burbuja de la historia», no «La primera burbuja» y debajo «de la historia»; «El
  comercio del viento», no «Comercio de viento». Un texto que resume lo que viene («Para
  anular el contrato» debajo de una cifra, cuando eso se dice dos segundos después) llega
  antes que la voz: pon debajo lo que se acaba de decir.
- **Las cifras y los símbolos, escritos como se escriben**: `3,5 %`, `× 12`, `90.000 €`, `5 km`.
  El montaje sabe cómo se dicen («tres y medio por ciento») y los coloca en su palabra. En una
  cifra, `unidad: %`, nunca «por ciento».
- `peso: 2`: ese plano dura el doble que uno normal. Sin nada, los planos sin ancla se
  reparten el tiempo. El primer plano de una toma siempre empieza con ella.
- **Poco texto y tiempo para leerlo**: caben unas 3 palabras más 2,6 por segundo de plano. Un
  recorte es un titular corto y una frase marcada, no un párrafo; lo que no está marcado se
  atenúa y cuenta un tercio. Si no cabe, quita texto, parte la idea en dos tomas o alarga la
  `pausa:`. Mejor cambiar la frase del narrador que dejar una pantalla que no da tiempo a leer.

`plan.py revisar` calcula los tiempos con la voz real si ya existe (si no, los estima) y avisa
de cada plano con demasiado texto para su duración y de cada texto que no repite nada de su toma.

### La hoja de repaso (`repaso.md`)

`plan.py montar` (y `plan.py repaso`, sin montar) escribe `<PROYECTO>/repaso.md`: **el vídeo
en palabras**. Arriba, la locución toma a toma con sus pausas (`⏸0.60`); debajo, plano a plano,
lo que se oye mientras ese plano está en pantalla y lo que se lee, con el segundo en que entra
cada texto. Tú no oyes el audio ni ves el vídeo en movimiento: esta hoja es tu oído y tu
sentido del tiempo. Léela de arriba abajo como quien ve el vídeo por primera vez y pregúntate,
fila a fila: ¿la frase se entiende de oído?, ¿la pausa está donde pararías?, ¿lo que se lee
tiene sentido solo y llega cuando se dice?, ¿da tiempo a leerlo antes de que el plano se vaya
(un pie que entra 0,8 s antes del corte no se lee)?, ¿sobra algún texto? Lo que no lo supere
se arregla en `plan.txt` (otra frase, otra pausa, otro texto, otro `en:`) antes de renderizar.
Los scripts colocan; quien decide si se entiende eres tú.

## Los planos

Metraje (lo produce Higgsfield; la descripción, **en inglés** y concreta: tamaño de plano,
quién, qué hace, luz):

| Línea | Qué es | Coste |
|---|---|---|
| `V lugar/personaje1,personaje2 \| descripción` | Un plano de **vídeo**: personas haciendo algo, un lugar vivo, cualquier cosa que se mueva. **Dura lo que ocupa en el montaje, de 2 a 8 s**: corto para un detalle o un golpe de ritmo, largo para un movimiento de cámara o una acción que se desarrolla. La descripción dice también qué hace la cámara. ` \| dura: 5` pide más segundos de los que salen del montaje. | 2 créditos por segundo |
| `F lugar/personaje \| descripción \| mov: push` | Una **foto** a la que el montaje da movimiento de cámara. Para lugares, objetos, detalles, documentos, paisajes. Aguanta 2-4 s. | 2,5 créditos |
| `A @archivo/foto \| pie: Carolus Clusius, 1585 \| lado: izq \| fondo: sigue` | Una **prueba real** (un cuadro, un retrato, una portada, un documento; del usuario o bajada con `recursos.py`, ver `references/recursos.md`) como objeto: enmarcada con su proporción y con su pie, que dice qué es lo que se ve y entra cuando se nombra (de dónde sale la imagen va en la descripción del vídeo, no en pantalla). `lado: izq` o `der` la arrima para dejar sitio a un `dice:`; `fondo: sigue` la pone sobre el plano anterior en vez de sobre su propia copia desenfocada. | gratis |
| `V @k03.2` · `F @lugar-hotel` · `F @k03.2` | Un plano o una imagen **que ya existe**: `k03.2` es el plano 2 del clip k03; `lugar-hotel` y `ficha-lustig`, las imágenes de referencia. | gratis |

- El lugar y los personajes son los `id` de la cabecera. Sin personajes: `V calle | …`.
- **Lo que el script añade a tus descripciones** (no lo repitas ni lo contradigas): delante de
  todo, el `@look`; a cada `@lugar`, «sin gente en cuadro» (es el decorado vacío de referencia:
  la gente va en los planos); y a todo, «sin texto» (lo generado no lleva letras legibles: lo
  que haya que leer lo pone el montaje, así que un libro o un panfleto se describe por su
  aspecto, no por lo que dice). Si la historia pasa en dos épocas, la época no va en `@look`:
  va en cada `@lugar`.
- **Repetir una línea idéntica reutiliza el mismo plano** sin pagar otra vez. Y cualquier clip
  da fotogramas gratis para fondos, fichas, tableros y paneles (`@k03.2`).
- **La cámara de un plano de vídeo se escribe en su descripción**, y es media dirección:
  `slow push-in`, `pull-back reveal`, `lateral tracking shot`, `orbit around…`, `crane down
  onto…`, `tilt up from… to…`, `rack focus from… to…`, `handheld follow`, `top-down`,
  `low angle`, `locked-off camera` (quieta, para que se mueva lo de dentro). Puede encadenar
  dos tiempos en una toma larga: «travelling por el pasillo hasta llegar a la mesa y entrar en
  las manos». Varía de plano a plano, y deja alguno quieto: si todos se mueven, ninguno destaca.
- **Largos y cortos, según pida la escena.** No hay duración fija: un plano dura lo que tarde
  en entrar el siguiente (los colocas con `en:` y `peso:`). Una toma de 4 a 6 s con un
  movimiento de cámara que empieza y acaba respira mejor que tres planos de segundo y medio;
  una ráfaga de planos de 1,5-2 s acelera. Si bajo una toma hay tres planos de un segundo,
  pregúntate si no es un solo plano largo. Los planos de vídeo del mismo lugar se generan
  juntos, en clips de hasta 10 s, cada uno con su duración.
- `mov:` es el movimiento que el montaje da a una **foto** (`F`): `push` (acercarse), `pull`,
  `pan-izq`, `pan-der`, `tilt-arriba`, `tilt-abajo`, `push-izq`, `push-der`, `quieto`, `fijo`.
  Varíalo; no más de dos `push` seguidos.
- `punch: 0.8` da un golpe de zoom a los 0,8 s del plano (para subrayar una palabra).

Gráficos (los dibuja el montaje; gratis). Entre paréntesis, lo mínimo que necesitan para leerse:

| Línea | Qué es |
|---|---|
| `T titulo \| TEXTO \| pre: Antetítulo \| sub: Subtítulo \| fondo: @img` | Cartela de título (3 s). |
| `T capitulo \| 2 \| Título del capítulo \| de: 4 \| etiqueta: Capítulo` | Número grande y título; `de:` pinta el avance (2,5 s). |
| `T golpe \| *DOS* VECES \| sub: …` | Una o dos palabras a pantalla completa, de golpe. Lo que va entre `*` sale en el color de acento (1-2 s). |
| `T fecha \| 1925 \| París` | Un año que rueda como un contador, con su lugar (2 s). |
| `T dice \| Lo que nunca existió / fue la *ruina* \| fondo: sigue` | Una frase del narrador a pantalla completa que **entra palabra a palabra cuando se dice** (` / ` parte el renglón; `*así*`, la palabra clave). Con `fondo: sigue`, sobre el plano anterior. Es la misma capa que `dice:` (abajo), con sus mismas voces (`T dice \| Texto \| abajo \| #apunte`). |
| `C \| Texto con [[lo importante]] dentro \| cabecera: Izquierda / Derecha \| fuente: De dónde sale \| resalte: "frase de la narración"` | Una **cita o documento**: hoja de papel en perspectiva y un rotulador que subraya lo que va entre `[[ ]]`, justo cuando la narración dice la frase de `resalte:`. `variante: oscuro` la pone sin papel (2,6 s). |
| `D \| 7.300 \| unidad: toneladas \| etiqueta: de hierro \| pre: Torre Eiffel` | Una **cifra** que rueda. Con `comparar: Nombre = 120 *` (varias; el `*` marca la destacada) añade barras (2 s). |
| `M europa \| resaltar: Francia, Austria \| pin: París@48.86,2.35 \| pin: Viena@48.21,16.37 \| ruta: París>Viena km \| leyenda: La huida / Mayo de 1925` | Un **mapa** (2,6 s; mejor 4-6). Detalle abajo. |
| `B \| nodo: Victor Lustig / el estafador img=@k01.3 \| nodo: André Poisson / la víctima img=@k04.4 \| enlace: Victor Lustig > André Poisson = pagó y calló` | El **tablero**: fotos clavadas y unidas con hilo. Hasta 8 nodos; un nodo sin `img=` es una nota. Para presentar quién es quién o cómo se conecta todo (3 s; mejor 5-8). |
| `L \| hito: 1889 = Se inaugura \| hito: 1925* = Lustig la «vende» \| hito: 1935 = Lo detienen` | **Cronología**; el `*` marca dónde estamos (2,6 s). |
| `S \| panel: @k01.3 = El estafador / Victor Lustig \| panel: @k04.4 = La víctima / André Poisson` | Pantalla **partida** en 2-4 imágenes con su pie (1,6 s). |
| `R \| Victor Lustig \| rol: Estafador profesional \| img: @k01.3 \| etiqueta: Expediente 01 \| fila: Nacido = 1890, Bohemia` | La **ficha** de una persona: retrato y datos (2,2 s). |
| `G piezas/republica.html \| Texto \| clave: otro texto \| en: "frase"` | Un **gráfico propio** a pantalla completa, escrito por ti para este vídeo (`references/direccion-de-arte.md`). Para los momentos que piden una composición que no existe de serie. Con `ancho: 1500 \| alto: 640 \| fondo: sigue` la pieza va como una tarjeta sobre el plano anterior, que sigue debajo. Un parámetro propio no puede llamarse como un campo del guion (`cifra`, `rotulo`, `nombre`, `pie`…): usa otro nombre (`precio:`). |
| `H vox-annotate \| text: La ruina de todo un país \| keyword: ruina \| note: nunca existió \| style: circle \| fondo: sigue \| en: "frase"` | Un **efecto del catálogo** de HyperFrames a pantalla completa (448 hechos: texto palabra a palabra, rotulador, contadores, gráficas, nodos). Detrás de `H`, su nombre; después, sus variables tal como las da `registro.py ver`. Se busca y se trae antes de montar (`references/catalogo.md`). Mínimo 2 s. |

**El nombre de una persona real no va encima de un plano generado en el que sale alguien**: se lee como
que es ella, y no lo es. Su nombre va en una pieza del tablero o lo dice el narrador; sobre el plano, el
lugar o lo que pasa («En los archivos»). Con personajes históricos reconstruidos (un botánico de 1593) sí
vale el nombre, porque todo el mundo entiende que es una recreación.

**El fondo de un gráfico.** `fondo: sigue` deja debajo el plano de vídeo o la foto anterior,
**en marcha y velado**: el gráfico no corta a otro mundo, entra sobre lo que se estaba viendo
(el último fotograma se desenfoca y sigue moviéndose despacio). Vale en títulos, citas, cifras,
cronologías, fichas, `T dice`, piezas propias (`G`) y pruebas reales (`A`), y es lo normal
después de un plano de metraje. `fondo: @k03.2` hace lo mismo con el plano de vídeo que digas;
`fondo: @imagen` pone una imagen desenfocada. El negro liso empobrece: úsalo solo a propósito.
Cuánto se oscurece el fondo y de qué color lo decide el vídeo en `estilo.css` (`.fondo-velo`).

Texto sobre el metraje (se añade a cualquier plano V, F o A):

| Campo | Qué pone |
|---|---|
| `dice: Lo que cuesta / una buena *casa* @abajo` | **El texto que acompaña a la voz**: grande, sobre la imagen, y cada palabra entra en el segundo en que el narrador la dice (por eso va con sus palabras; las cifras, en número). ` / ` parte el renglón y `*así*` marca la palabra clave. Colocación: `@centro` (por defecto), `@arriba`, `@abajo`, `@izq`, `@der`. Mientras está, el metraje se vela y se desenfoca; con `nitido` al final, se queda como está (para un lugar y una fecha sobre un plano general). Varios `dice:` en un plano se relevan, cada uno en sus palabras. Cómo entra cada palabra y qué aspecto tiene lo decide el vídeo: el efecto `"dice"` de `efectos.js` y `.dice` en `estilo.css` (`references/direccion-de-arte.md`). **Con `#nombre` al final, el texto va con otra voz** (`dice: Nadie quiere / comprarlos @abajo nitido #apunte`): lleva la clase `dice-apunte` (otra letra, otro tamaño, otro sitio, en `estilo.css`) y entra con el efecto `"dice-apunte"` si el vídeo lo ha escrito en `efectos.js` (si no, con el de serie). Úsalo para la idea de la frase (de dos a seis palabras), no para subtitularla entera, **y no para todo**: el lugar y la fecha van en `rotulo:`; quién es, en `nombre:`; una cifra, en `cifra:`. |
| `hf: vox-annotate ; text: Fue a buscar esas ruinas ; keyword: ruinas ; note: Anne Goldgar ; velo` | Un **efecto del catálogo sobre el metraje**. Es un solo campo: el nombre y, separadas por ` ; ` (punto y coma entre espacios), sus variables y sus ajustes (`caja: x,y,ancho,alto`, `dura: 3`, `en: "frase"`, `velo` para oscurecer el plano debajo). Entra cuando se dice su texto. Detalle en `references/catalogo.md`. |
| `rotulo: París / 1925` | Lugar y fecha, abajo a la izquierda. La primera vez que se llega a un sitio o a un año. |
| `nombre: Victor Lustig / estafador @8,66` | Nombre y papel junto a una persona. `@x,y` es su posición en % de la pantalla (opcional). |
| `credito: Recreación` | Una advertencia pequeña, abajo: «Recreación» en un plano generado que podría tomarse por imagen real (una escena de hoy, un archivo, una oficina). **No es para acreditar imágenes**: el autor, la fuente y la licencia de una foto real van en la descripción del vídeo (`recursos.py creditos`), no en pantalla. |
| `cifra: 5 / chatarreros izq` | Un número grande sobre la imagen (`izq` lo arrima a la izquierda). |
| `linea: 1889, 1925*, 1935` | Regla de años en el lateral con el actual marcado. |
| `sfx: impacto` · `sfx: subida-corta -2.15 vol=0.8` · `sfx: golpe "noventa mil"` | Un **sonido puesto a mano** (vale en cualquier plano y se puede repetir). El nombre es el de un efecto de serie (`motor/sfx/`) o de `<PROYECTO>/sfx/`. Solo, suena al entrar el plano; con un número, esos segundos después (negativo: antes, para una subida que acaba en el corte); con una frase entre comillas, cuando el narrador la dice (y el número cuenta desde ahí). Es para la intro y para los dos o tres golpes del vídeo; el resto del sonido sigue saliendo solo. Un plano que lleva `sfx:` no recibe además el sonido de serie de su transición (el obturador del `flash`, el silbido del `barrido`): mandas tú. |

**Cómo se casa el texto con la voz.** Cada palabra de un `dice:` (y de cualquier texto con
`data-con="voz"`) entra en el segundo en que el narrador la dice. Dos cosas que el montaje
hace solo, para que nada se quede colgado:

- **En bloque.** Si una palabra del texto se dice varias veces en la toma («se prometió en una
  taberna, y se quedó en un papel», para `dice: Se quedó / en un *papel*`), vale la vez que
  está pegada a las siguientes, no la primera. Y si el texto empieza un par de palabras antes
  de la que ancla el plano («No fue dinero», con el plano anclado en «dinero»), las encuentra.
- **Nada colgado.** Si aun así el narrador dice otras cosas (tres palabras o más, casi un
  segundo) entre el principio del texto y el resto, ese principio no entra con su palabra para
  quedarse solo en pantalla, a medias: espera y entra con lo que sigue, escalonado. Solo si es
  poco (una o dos palabras, o menos de lo que falta). Cuando lo que llega tarde es el remate
  («Lo que cuesta una buena… *casa*»), se deja: que el remate caiga con su palabra es lo que
  se busca. Una pausa del narrador no cuenta: ahí el texto calla con él.

Aun así, escribe el texto con palabras que el narrador dice **seguidas**: un texto hecho con
trozos de dos frases distintas entra tarde o a saltos. `repaso.md` dice a qué segundo entra
cada uno.

Transiciones (`trans:` en el plano que entra). Por defecto, **corte seco**, que es lo que toca
nueve de cada diez veces:

`flash` (destello: para un golpe o un salto en el tiempo) · `zoom` (para entrar en un mapa o un
detalle) · `barrido` / `barrido-izq` (cambio de lugar) · `fundido` (paso del tiempo) · `glitch`
(pantallas, hackeos, grabaciones) · `negro` (fin de capítulo) · `entrar` (la cámara del tablero
se mete en la foto de ese mismo plano; ver «El tablero»).

## El tablero: cámara continua (`@mundo` y planos `O`)

Es la composición que más luce y la base de cada capítulo: una superficie grande con piezas
por la que **la cámara viaja sin cortar**, de pieza en pieza, con desenfoque de movimiento, lo
que no se mira fuera de foco y anotaciones que se dibujan cuando el narrador dice la palabra.
Los planos de Higgsfield a pantalla completa (`V`, `F`) se intercalan con corte seco, o
entrando en una foto del tablero.

**Qué superficie y qué piezas son, lo decide el tema** (`references/direccion-de-arte.md`): un
muro de piedra con lápidas, una pantalla con ventanas, una mesa con telegramas. Debajo de
`== Título`, una línea declara el mundo del capítulo, con el nombre que tú le pongas:

```
@mundo muro fondo=@textura-marmol chinchetas=no hilos=no atrezo=no
```

- `fondo=@textura-id` o `fondo=@imagen`: la superficie. Sin fondo, la pintas tú en
  `estilo.css` (`.mundo-muro .suelo { … }`).
- `rotulo="…"` (etiqueta fija arriba), `chinchetas=no`, `hilos=no`, `atrezo=no` (sin papeles
  sueltos de relleno), `piezas=caen` (aparecen al llegar la cámara en vez de estar ya puestas).
- De serie hay tres mundos ya vestidos, para cuando de verdad son la respuesta al tema:
  `corcho` (tablón de investigación con chinchetas e hilo), `mesa` (escritorio de madera
  oscura) y `archivo` (fondo oscuro con retícula).

Las piezas de la tabla de abajo son las de serie; su aspecto (marco de la foto, papel, sello,
contador) se viste para cada vídeo en `estilo.css`.

Cada plano `O` es **una parada de la cámara**. Las piezas se colocan solas, en el orden en
que se visitan; tú solo dices qué hay y cuándo se mira (`en:`), como en cualquier plano.

| Línea | Pieza |
|---|---|
| `O foto @k01.3 \| pie: Victor Lustig \| apunte: «el Conde»` | Una **foto** revelada (en blanco y negro) con su nombre en cinta de etiquetar y un apunte a mano. Vale cualquier imagen: `@k03.2` (fotograma de un clip), `@ficha-…`, o `O foto lugar/personaje \| descripción en inglés` para que la genere Higgsfield (2,5 créditos). Con ` \| vivo` el clip corre dentro del marco; con ` \| color`, sin blanco y negro. |
| `O recorte \| Titular \| sub: Subtítulo \| cuerpo: Texto con [[lo importante]] \| cabecera: Diario / fecha \| marca: circulo \| resalte: "frase de la narración"` | Un **recorte de prensa** con el borde rasgado. Lo que va entre `[[ ]]` recibe la marca (`circulo`, `subraya`, `tacha` o `resalta`) cuando la narración dice la frase de `resalte:`, y la cámara se acerca a ella. |
| `O papel \| Texto mecanografiado con [[lo marcado]] \| membrete: Organismo / departamento \| lineas: Lugar: …; Asunto: … \| firma: V. Lustig \| marca: subraya` | Un **documento** a máquina: carta, informe, telegrama, contrato. |
| `O nota \| Texto corto a mano` | Una **nota adhesiva** manuscrita: el comentario del investigador. |
| `O año \| 1925 \| París` | El **año** en una etiqueta de cartón (en `archivo`, números grandes flotando). |
| `O texto \| Frase a máquina. \| tachar \| luego: La corrección \| mano` | Una **ficha** en la que la frase se teclea, se tacha y debajo aparece la corrección (con `mano`, manuscrita en rojo). `tacha_en: "palabra"` fija cuándo se tacha. |
| `O cifra \| 7.300 \| unidad: toneladas \| etiqueta: de hierro` | Un **contador** que rueda. |
| `O mapa \| centro: 48.4,9.4 \| ancho: 2000 \| resaltar: Francia, Austria \| pin: París@48.86,2.35 \| pin: Viena@48.21,16.37 \| ruta: París>Viena km \| leyenda: La huida / Mayo de 1925` | Un **mapa de papel** clavado en el tablero, con su ruta punteada en rojo. |
| `O sello \| Estafado \| sobre: poisson \| sitio: esquina` | Un **sello** de tinta que golpea una pieza ya puesta (la que lleva `id: poisson`; sin `sobre:`, la última). Sobre una foto cae en el centro; sobre una pieza con texto, en la esquina de abajo, para no taparlo. `sitio: centro`, `arriba`, `abajo` o `esquina` lo cambia. |
| `O vuelve \| poisson` | La cámara **vuelve** a una pieza anterior. |
| `O vista \| todo` · `O vista \| lustig, poisson` | La cámara **se aleja** para ver el tablero entero, o varias piezas a la vez (por su `id:`): para cerrar un capítulo o enseñar cómo se relaciona todo. |
| `O libre piezas/lapida.html \| Texto \| sub: otro texto \| ancho: 1300 \| alto: 520` | Una **pieza propia**: un HTML pequeño escrito por ti para este vídeo, que recibe sus textos de la línea (`references/direccion-de-arte.md`). |

- `con: @k04.4 = A. Poisson` (repetible) rodea la pieza principal de fotos pequeñas unidas con hilo.
- `id: nombre` bautiza una pieza para volver a ella o sellarla.
- `zoom: cerca`, `medio` o `lejos` cambia el encuadre de esa parada; `inclina: 4` gira la
  cámara esos grados en esa parada (por defecto, un grado o dos al azar).
- **Entrar en una foto**: `O foto @k02.1 | pie: Hôtel de Crillon` y, a continuación,
  `V @k02.1 | trans: entrar`: la cámara se mete en la foto, que recupera el color, hasta que
  llena la pantalla y el clip arranca. Es la mejor forma de pasar del tablero al metraje.

Cómo usarlo bien:

- **Una pieza necesita 1,5-3 s**; un documento con marca, 2,5-4 s. Si la narración va rápida,
  mete la pieza en un silencio (`~ 1.5`) antes de la toma o dale `pausa:` a la toma.
- **Alterna**: dos o tres piezas del tablero, uno a tres planos a pantalla completa, y vuelta.
  El tablero explica (quién, qué, dónde, la prueba); el metraje hace sentir (la escena).
- **Todo lo que sea un dato va al tablero**, no a cartelas sueltas: el nombre en la foto, la
  cifra en el recorte, la fecha en la etiqueta, la cita en el documento.
- **Los textos, reales**: un recorte o un documento con una cita literal lleva su origen en la
  cabecera; si lo has redactado tú a partir de los hechos, la cabecera dice `Reconstrucción`.
- Las cartelas a pantalla completa (`T`, `C`, `D`, `L`, `B`…) siguen valiendo, pero úsalas
  de puntuación: el título, el número de capítulo, un golpe de dos palabras.

### El mapa

- **Vista**: un nombre (`mundo`, `europa`, `europa-oeste`, `mediterraneo`, `iberia`, `africa`,
  `oriente-medio`, `asia`, `sudeste-asiatico`, `norteamerica`, `centroamerica`, `sudamerica`,
  `oceania`) o `M | centro: 48.4,9.4 | ancho: 2000` (latitud, longitud y kilómetros que caben a lo ancho).
- `resaltar: Francia, Austria` pinta países en el color de acento (nombres en español o en
  inglés); `tenues:` los apaga.
- `pin: Nombre@latitud,longitud` clava un punto con su nombre. Extras, pegados sin espacios:
  `pos=izq|der|arriba|abajo` (dónde va el nombre), `foto=@imagen` (una foto colgada del pin).
  ` mudo` al final lo deja sin nombre.
- `ruta: Origen>Destino` dibuja el viaje entre dos pines; con ` km` al final, escribe la distancia.
- `letrero: FRANCIA@46.5,2.5` escribe un nombre grande sobre el mapa.
- `zoom: Viena x2.4` acerca la cámara a un pin durante el plano.
- `leyenda: Título / subtítulo` arriba a la izquierda.

Las coordenadas las pones tú (dos decimales bastan). Un mapa por cada cambio de sitio importante.
Los mapas valen de país para arriba (a lo ancho, 400 km o más): más cerca solo queda la línea de
costa, sin lagos ni ríos. Para una comarca o una ciudad, mejor un plano `F` del lugar.

## El ritmo (lo que revisa `plan.py revisar`)

- **De 12 a 30 planos por minuto**, según el tramo: el gancho (primeros 30 s) va a uno por
  segundo o segundo y medio; después, alterna ráfagas con tomas largas. El número no es el
  objetivo: lo que no puede haber es una imagen en la que no pase nada.
- **Una foto fija, no más de 4,5 s** sin texto encima. **Un plano de vídeo puede durar hasta
  7 s** si dentro hay un movimiento de cámara o una acción que lo llene.
- **Cada plano de vídeo se genera con su duración** (de 2 a 8 s). Si el montaje lo alarga
  después (porque cambia la voz), se ralentiza hasta un 30 %; más allá, `revisar` avisa.
- **Cada minuto, al menos tres gráficos distintos**. No repitas el mismo tipo dos veces seguidas.
- **El material se mezcla**: nunca más de cuatro planos de vídeo seguidos sin una foto, un
  gráfico o un rótulo.
- **Vídeo, del 40 al 55 % del tiempo** (por debajo del 35 %, `revisar` avisa). Todo lo que
  tenga gente, acción o un lugar vivo es un plano `V`, aunque cueste más créditos: es lo que
  hace que el documental respire. La foto (`F`), solo donde es coherente una imagen quieta: un
  objeto, un documento, un detalle, un retrato de época. El resto, tablero y gráficos, que
  explican. Una foto del tablero también puede llevar vídeo dentro: `O foto @k03.2 | vivo`.
  `revisar` devuelve el reparto en `reparto` (vídeo, foto, tablero, gráficos).

Por cada capítulo, piensa primero la lista de lo que hay que ver (personas, sitios, objetos,
cifras, fechas, documentos) y después repártelo sobre las tomas.

## El sonido

Casi nunca se escribe: cada transición y cada gráfico lleva su efecto (golpes en los títulos, papel y
rotulador en las citas, ruedas en las cifras, chasquidos en los pines). La música la pone
`musica.py` (una pista, en un vídeo corto) o `banda.py` (la banda de un vídeo largo, abajo).
**La voz manda**: la música y los efectos bajan solos mientras se habla, para que
ningún golpe se coma el principio de una frase. El ambiente de los clips entra muy bajo.
Donde hace falta un sonido concreto en un instante concreto (el golpe de la intro, la subida
antes del título), se pone con `sfx:` en la línea del plano. La intro lleva además su propia
música, cuadrada con el montaje: `references/intro.md`.

La música de un vídeo largo no es una pista: es la **banda** que monta `banda.py` (`@musica` en
la cabecera). En las líneas de los planos, sus marcas:

| Marca | Qué hace |
|---|---|
| `musica: rompe` | La música de la intro rompe al entrar este plano (el golpe tras el gancho). |
| `musica: cumbre` | Su cumbre cae aquí (el título). Sin marca, en el último plano del capítulo 1. |
| `musica: baja 0.5` | La música baja a la mitad mientras dura el plano y vuelve: un inciso, un aviso, una frase que necesita aire. |
| `musica: baja 0.32 "frase" 2.0` | Baja cuando se dice esa frase, esos segundos: la frase que lo desmiente todo, casi en seco. |

## Lo que deja en el proyecto

```
plan.txt  guion.md  investigacion.md  subtitulos.srt  <titulo>.mp4
partes/*.txt              el plan por partes (plan.txt se escribe solo a partir de ellas)
musica/musica.mp3         la banda (banda.py) · musica/musica.json qué suena en cada tramo y su licencia
referencia/               el vídeo de referencia: ficha, transcripción, cortes y hojas de fotogramas
montaje/revision/piezas/  el estado final de cada composición a tamaño real, en hojas (revision.py piezas)
estilo.css  piezas/*.html  fuentes/      el estilo de este vídeo (dirección de arte)
repaso.md                 el vídeo en palabras: lo que se oye y lo que se lee en cada plano (para repasarlo)
voz/t001.mp3 …            una toma por archivo; voz/bloques/ los bloques tal como llegaron
voz/acento.json           lo que midió la comprobación de acento · voz/cata/ la cata de voz
archivo/                  pruebas reales y logos bajados con recursos.py, con creditos.json (quién, licencia, de dónde)
efectos.js                los efectos propios de este vídeo
higgsfield/imagenes/      fichas, lugares y fotos      higgsfield/clips/kNN.mp4 + hoja-N.jpg
higgsfield/tandas/        lo que toca mandar ahora
montaje/hojas/cNN.jpg     un fotograma por plano, con la línea de plan.txt de cada uno (L37…)
montaje/revision.json     lo que encontró la revisión automática del último render (y montaje/revision/*.jpg)
montaje/audio/            las pistas sueltas (voz, efectos, ambiente) con las que se mezcla y se mide
montaje/hf/cNN/           el proyecto HyperFrames de cada capítulo (se puede abrir en su Studio)
```
