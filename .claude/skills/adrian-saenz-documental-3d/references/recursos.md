# Recursos gratuitos: imágenes reales, logos y efectos de sonido

Higgsfield sigue siendo el núcleo (lo que se ve moverse, las recreaciones, las figuras). Esto
lo completa con lo que **no se puede ni se debe generar**: la cara de una persona real, un
cuadro de 1637, un documento de época, el logo de una marca, un sonido grabado de verdad. Todo
sale de servicios que no piden clave ni cuenta, con `scripts/recursos.py`. Cada orden devuelve
un JSON, y todo lo que baja queda apuntado en `<PROYECTO>/archivo/creditos.json`.

```bash
"$PY" "<SKILL_DIR>/scripts/recursos.py" buscar   --proyecto "<PROYECTO>" --consulta "Carolus Clusius portrait" --consulta "Carolus Clusius retrato"
"$PY" "<SKILL_DIR>/scripts/recursos.py" bajar    --proyecto "<PROYECTO>" --de carolus-clusius-portrait --n 1 --nombre clusius
"$PY" "<SKILL_DIR>/scripts/recursos.py" logo     --proyecto "<PROYECTO>" --marca "Twitter"
"$PY" "<SKILL_DIR>/scripts/recursos.py" sfx      --proyecto "<PROYECTO>" --buscar "whoosh"
"$PY" "<SKILL_DIR>/scripts/recursos.py" sfx      --proyecto "<PROYECTO>" --elegir 1492 --como whoosh --alinear
"$PY" "<SKILL_DIR>/scripts/recursos.py" creditos --proyecto "<PROYECTO>"
```

`creditos.json` es una lista. Cada apunte lleva `tipo` (`imagen`, `logo` o `sfx`), `archivo` (su
ruta dentro del proyecto), `titulo`, `autor`, `licencia`, `licencia_url`, `fuente`, `pagina`,
`ancho`, `alto` y `fecha` (el día que se bajó); las imágenes, además, `fecha_obra` y `credito`
(el texto que va en pantalla). Si se baja otra cosa con el mismo nombre, sustituye a la anterior;
si se borra un archivo a mano, su apunte desaparece en la siguiente descarga.

## Cuándo usar cada fuente (y cuándo no)

| Hace falta | De dónde | Por qué |
|---|---|---|
| Una **persona real** conocida (viva o histórica) | Commons, `--tipo foto` o `ilustracion` | Su foto o su retrato de época, con fuente. Nunca una cara generada. |
| Un **cuadro, grabado, mapa antiguo, portada o documento** | Commons, `--tipo ilustracion` | Está en dominio público y es la prueba de que aquello existió. |
| Un **lugar u objeto concreto** (el CERN, la sede de un banco, un superordenador con nombre) | Commons; si no hay, Openverse | La foto real pesa más que una recreación. |
| Una foto de **apoyo** en un tema de hoy (una sala de servidores, un cajero) | Commons primero; Openverse con `--min-ancho 1000` | Solo si no puede tomarse por los protagonistas (regla 3). Si puede, mejor un plano `F` o `V` de Higgsfield con `credito: Recreación`. |
| El **logo** de una marca de la que se habla | `logo` | El oficial y, si la historia es de otra época, el de esa época. |
| Un **sonido** que la síntesis de serie no da (un obturador de verdad, una máquina de escribir) | `sfx` | El montaje usa el del proyecto en lugar del suyo. |
| Gente haciendo algo, una escena, un lugar de época con vida | **Higgsfield**, no esto | No existe en ningún archivo, y el stock moderno canta. |

Dos ejemplos. Un vídeo de **Roma o de 1637** no tiene fotos de stock que encajen, pero Commons
está lleno de lo suyo: cuadros, grabados, panfletos, mapas, monedas, retratos. Úsalos como lo que
son: la tulipa pintada en 1640, la portada del panfleto, el retrato del botánico. Un vídeo de un
**hackeo de 2020** sí admite fotos reales de las personas conocidas que salen, el logo de la
empresa tal como era ese año y la foto del sitio real; lo demás (el chaval en su cuarto, la
oficina de madrugada) es recreación generada y se rotula como tal.

Son acentos, no el vídeo: una imagen real donde aporta verdad. El metraje sigue siendo de
Higgsfield.

## Las reglas

1. **Persona real, foto real con su fuente.** Nunca una cara generada ni un «parecido». Si no
   hay foto libre de esa persona, no se le pone cara: la nombra el narrador, o va en una nota
   del tablero sin imagen.
2. **Dos comprobaciones antes de usar la foto de alguien.** Que **es quien dice ser**: título,
   descripción y página de origen coinciden, la abres con Read y la miras, y lo cruzas con otra
   fuente (el artículo de Wikipedia de esa persona usa esa foto, o la publicó el organismo que
   la firma). Y **de cuándo es**: la fecha (`fecha_obra`) tiene que encajar con el momento que
   se cuenta; si es de otro año, se dice en el rótulo (`rotulo: Washington / 2012`).
3. **Nada de fotos de stock que puedan tomarse por los protagonistas.** «Un hombre con capucha
   ante un portátil» junto a la frase sobre el autor del hackeo se lee como que es él. Una foto
   real solo ilustra lo que de verdad muestra.
4. **Solo las licencias admitidas** (abajo). `buscar` ya descarta las demás. Con una dirección
   suelta (`bajar --url` de otro sitio), la licencia la compruebas tú en su página y la declaras
   con `--autor` y `--licencia`; sin eso, no la baja.
5. **El crédito, en la descripción, no en pantalla**: en el vídeo no se escribe de dónde sale
   una imagen ni su licencia (ensucia el plano y no cuenta nada). Cada imagen queda apuntada en
   `creditos.json` y `recursos.py creditos` escribe el bloque para la descripción de YouTube,
   que es donde se cumple con las licencias que piden atribución. En pantalla, si acaso, el
   `pie:` del plano `A`, que dice **qué es lo que se ve** («Carolus Clusius, 1585»), no de
   dónde sale.
6. **Una foto real no se retoca**: recortar y encuadrar, sí; cambiar una cara, un gesto o lo
   que se ve, no.
7. **Los logos son marcas registradas**: solo para identificar a la marca de la que se habla,
   sin deformarlos ni recolorearlos, y sin que parezca que la marca firma o patrocina el vídeo.
8. Si `bajar` devuelve `avisos` de Commons (derechos de imagen, marca registrada), léelos.

## Licencias admitidas y a qué obligan

| Licencia | Obliga a | En el vídeo |
|---|---|---|
| **Dominio público** | Nada | Crédito de cortesía, en la descripción. |
| **CC0** | Nada | Crédito de cortesía, en la descripción. |
| **CC BY** | Atribuir: título, autor, licencia con su enlace, origen, y decir si se ha modificado | El bloque de la descripción (que ya dice que se han recortado). Sin ese bloque, está mal usada. |
| **CC BY-SA** | Lo mismo, y que lo que derive de la imagen se comparta con la misma licencia | Igual. Hay quien entiende que el «compartir igual» alcanza al vídeo entero: si hay una equivalente en dominio público, CC0 o CC BY, coge esa. |

Fuera, siempre: **NC** (un canal que monetiza es uso comercial), **ND** (recortarla y moverla
ya es modificarla), lo que está en Wikipedia pero no en Commons (imágenes con derechos usadas
allí como cita), fotos de agencias y de prensa, capturas de pantalla de webs y programas, y
cualquier cosa sin licencia a la vista.

Dos matices: la **foto de una escultura, una moneda o un edificio** es obra del fotógrafo y
lleva su licencia, aunque el objeto tenga dos mil años; y el dominio público depende del país
(Commons lo marca según el de origen y Estados Unidos). Esto es criterio práctico, no asesoría
legal: ante la duda, otra imagen.

## Imágenes: `buscar` y `bajar`

`buscar` deja en `<PROYECTO>/archivo/candidatas/` una **hoja de contactos** numerada
(`hoja-<slug>.jpg`: miniatura, número, licencia y tamaño) y `candidatas-<slug>.json`. **Mira la
hoja con Read**, no cada imagen; en el JSON de salida están el título, el autor, la fecha y la
descripción de cada una, que es con lo que se hace la primera comprobación.

- `--consulta` se puede repetir: en inglés primero (Commons está descrito sobre todo en
  inglés) y luego en español. Van en orden, y la siguiente solo se pide si la anterior no
  llena la hoja: así la segunda completa sin ensuciar ni gastar cupo. Funciona el nombre de la
  obra o de la persona más lo que es: `portrait`, `engraving`, `painting`, `map`, `title page`,
  `official portrait`, un año.
- `--tipo foto` deja fuera los dibujos vectoriales y filtra por ancho en la propia búsqueda;
  `ilustracion` admite SVG y, en Openverse, pide ilustraciones y obras digitalizadas;
  `cualquiera` (por defecto) no distingue. Commons no sabe si un JPG es una foto o un cuadro
  escaneado: para eso está la hoja.
- `--min-ancho` (1200 por defecto), `--n` (12), `--fuente commons|openverse|todas`, `--slug`.
- `descartadas` dice cuántas se quedaron fuera por licencia o por pequeñas.

| Fuente | Qué tiene | Sin clave | A saber |
|---|---|---|---|
| **Wikimedia Commons** | Arte, documentos, retratos, fotos oficiales, lugares. La mejor para casi todo, y con los mejores datos | 10 peticiones de API por minuto sin identificarse: el script se queda en 8, lleva la cuenta entre llamadas y espera solo | Solo sirve miniaturas de anchos fijos (…960, 1280, 1920, 3840); `bajar` pide 1920 y nunca el original de 50 MB |
| **Openverse** | Fotos de Flickr y, con `--tipo ilustracion`, obras de museos (el Met, en CC0 y a gran tamaño) | 20 búsquedas por minuto y 200 al día, 20 resultados por búsqueda, 1.000 miniaturas al día | Lo de Flickr llega a **1.024 px** por esta vía: con el ancho por defecto casi no sale nada; pide `--min-ancho 1000`. Los museos no dicen el tamaño (`tamaño ?` en la hoja): se sabe al bajarla. Quedan fuera rawpixel (sin cuenta sirve una vista con marca de agua), svgsilh (siluetas prediseñadas) y lo de Wikimedia (ya se busca en Commons) |

`bajar --de <slug> --n <número> --nombre <corto>` la deja en `<PROYECTO>/archivo/<nombre>.<ext>`,
mide el archivo de verdad, la apunta en `creditos.json` (con su crédito, para la descripción) y
devuelve `linea`, lista para pegar y completar:

```
A @archivo/obama-2012.jpg | pie: <qué es lo que se ve>
```

- `--url` en lugar de `--de/--n`: la página de Commons (`…/wiki/File:…`), la de Openverse
  (`openverse.org/image/<id>`) o una dirección suelta con `--autor` y `--licencia` (`pd`, `cc0`,
  `"cc by 4.0"`, `"cc by-sa 4.0"`, `propia`) más `--pagina`, `--titulo` y `--origen`.
- `--ancho 3840` si el plano va a acercarse mucho; `--prefijo Grabado` cambia la primera palabra
  del crédito de la descripción (por defecto, `Foto` o `Imagen`). Un original de más de 3.840 px (los de los
  museos) se reduce a ese ancho: más no hace falta y ahoga el montaje.
- `avisos`: por debajo de 1.600 px vale **enmarcada**, no a pantalla completa (el plano `A` la
  pone sobre su propio fondo desenfocado, así que una vertical o una de 1.024 px entran bien).

### En el guion técnico

La imagen entra como plano `A` (`references/plan.md`) y, si es una persona o una obra, con su
cartela (`pie:`), que entra cuando el narrador la nombra:

```
A @archivo/semper-augustus.jpg | pie: Semper Augustus, antes de 1640 | lado: izq | fondo: sigue
```

También vale donde el plan admite una imagen: `img=@archivo/clusius.jpg` en un nodo del tablero,
`img: @archivo/obama-2012.jpg` en una ficha, `O foto @archivo/clusius.jpg`, un `panel:` o un
`fondo:`; y en una pieza propia, con su nombre a secas (`src="@clusius"`). En todos los casos
la atribución va en el bloque de la descripción, no en la pieza.

## Logos: `logo`

Deja el logo en `<PROYECTO>/archivo/logos/<slug>.svg` (con su vista en `<slug>.png`, para
mirarlo con Read y para las piezas de serie) o en `.png`, y lo apunta en `creditos.json`.
Prueba los servicios **por este orden** y se queda con el primero que responde (`probados`
dice qué pasó con cada uno). Comprobado en vivo el 16-11-2026:

| # | Servicio | Qué da | Por qué en ese puesto |
|---|---|---|---|
| 1 | **Wikidata** (propiedad P154) → Commons | El logo oficial, casi siempre en SVG, con su licencia y **sus versiones por época** | El único que cubre instituciones (Banco de España) y que distingue el pájaro de Twitter de la X |
| 2 | **Iconify**, colección `logos` | SVG a color de unas 2.000 marcas, sobre todo de tecnología | Buena calidad, pero solo con el nombre exacto y sin historia |
| 3 | **Simple Icons** | SVG de un solo color | Monocromo, y retira las marcas que desaparecen (Twitter ya no está; X sí) |
| 4 | **icon.horse** | El icono del sitio web en PNG, hasta 256 px | No es el logo completo; pide `--dominio` (o el que sepa Wikidata) y solo se acepta desde 128 px |
| 5 | **Favicon de Google** | El icono del sitio en PNG | Casi siempre 16-114 px: último recurso, mismo mínimo |

Descartados: Clearbit Logo (apagado, ya no resuelve), logo.dev (responde 401 sin token),
Brandfetch (pide un identificador de cliente), unavatar.io (25 peticiones al día y devuelve
iconos de 16-32 px), los iconos de DuckDuckGo (16-48 px) y vectorlogo.zone (funciona, pero no
tiene buscador ni nombres previsibles).

- `variantes` lista los logos que da Wikidata, con sus años. Si la historia pasa en otra época,
  `--variante N`. Si la búsqueda por nombre da con otra entidad, `--qid Q…`.
- `--servicio simpleicons` fuerza uno (por ejemplo, para la versión monocroma); `--nombre`
  cambia el nombre del archivo.
- En el plan, con su ruta: `img=@archivo/logos/twitter.png` en el tablero, `panel:
  @archivo/logos/bitcoin.png = …`. En una pieza propia (`G`, `O libre`), por su ruta sin
  extensión: `<img src="@archivo/logos/bitcoin">` (va tal cual, con su transparencia). Si lo
  que quieres es recolorearlo o animar sus trazos, pega el contenido del `.svg` dentro del
  HTML: es texto y queda nítido a cualquier tamaño.
- Mira siempre la vista en PNG: que sea la marca, y la versión del año que toca.

## Efectos de sonido: `sfx`

El catálogo (`assets/mixkit-sfx-catalogo.json`: 3.000 efectos de las 276 categorías de Mixkit,
con id, título, categorías, duración y la url del WAV) va con la skill; los sonidos no: se bajan
al proyecto cuando se eligen, porque la licencia de Mixkit no deja redistribuirlos dentro de una
herramienta.

- `sfx --buscar "camera shutter" [--n 8] [--max-dura 3]`: busca en títulos y categorías. En
  inglés acierta más (`whoosh`, `impact`, `hit`, `click`, `paper`, `page`, `typewriter`, `clock`,
  `riser`, `glitch`, `camera`, `coin`, `crowd`, `notification`); entiende también las palabras de
  aquí (`barrido`, `golpe`, `papel`, `tecleo`, `obturador`, `monedas`). No se pueden escuchar: se
  elige por título y duración.
- `sfx --elegir <id> --como <nombre>`: lo baja y lo deja en `<PROYECTO>/sfx/<nombre>.wav` a
  48 kHz, estéreo, sin el silencio del principio y con el pico a −3 dBFS.

**El montaje busca primero `<PROYECTO>/sfx/<nombre>.wav` y, si no está, usa el de serie.** Así
que solo cambia algo si `<nombre>` es uno de los de serie: `whoosh` y `whoosh-suave`
(transiciones, entradas de mapa), `golpe` y `golpe-grave` (títulos, cifras), `subida` (antes de
un título), `ruedas` (cifras que ruedan), `papel` y `trazo` (citas), `trazo-largo` (rutas del
mapa), `pop` (pines y nodos), `tic` (rótulos, hitos), `obturador` y `tecleo` (fotos y fichas),
`glitch`.

El montaje dispara cada efecto pensando en **dónde cae el golpe del de serie**. Uno de Mixkit
suele traer más entrada o durar más, y entonces suena tarde: la salida lo avisa (`pico_en`
frente a `de_serie.pico_en`). Con **`--alinear`** se recorta por delante para que su golpe caiga
en el mismo instante; `--dura 0.8` lo acorta con un fundido, `--desde 0.4` elige el tramo y
`--sin-recortar` deja el silencio inicial. Cambia un efecto cuando el vídeo lo pida (un
obturador de verdad en un vídeo de fotógrafos), no por sistema: los de serie ya están medidos
con la mezcla.

Licencia (leída el 16-11-2026 en https://mixkit.co/license/#sfxFree): **Mixkit Sound Effects
Free License**. Uso comercial y no comercial, también en YouTube; sin atribución obligatoria.
No se pueden redistribuir sueltos, como stock ni dentro de una herramienta o plantilla, ni
registrarlos en un gestor de derechos (Content ID).

## Créditos: `creditos`

Escribe `<PROYECTO>/archivo/creditos.md` con el bloque de atribuciones para la descripción de
YouTube, en texto llano: primero las imágenes que **obligan** a atribuir (CC BY, CC BY-SA), luego
las de dominio público y CC0 (por cortesía), los logos, y el sonido (la música de `musica.py` y
los efectos). Si ya hay `plan.txt`, solo salen las imágenes y los logos que el plan nombra; las
bajadas y no usadas se listan aparte (`--todas` las mete). Pásalo en la entrega junto con el
vídeo: sin ese bloque, una CC BY está mal usada.

## Si algo falla

| Síntoma | Qué es |
|---|---|
| `espero N s para no pasar del límite` | Normal: Wikimedia da 10 peticiones por minuto sin identificarse. Una búsqueda es una petición; un logo, tres. |
| `… respondió 429` tras esperar | Hay otra cosa gastando el cupo desde esa conexión. Espera un minuto y repite. |
| `no hay candidatas con licencia admitida y ese tamaño` | Mira `descartadas`: si son `pequeñas`, baja `--min-ancho`; si es `licencia`, no hay imagen libre con esas palabras: cambia la consulta o genera el plano. |
| En `bajar`: «la fuente anunciaba 5.000 px y el archivo mide 1.300» | El sitio de origen sirve una vista reducida. Decide si vale enmarcada. |
| `hoja_como.rotulos` es `pillow` o `sin rótulos` | El ffmpeg del equipo no pudo escribir texto. Sin rótulos, las candidatas van en orden, de izquierda a derecha y de arriba abajo. |
| `ningún servicio dio el logo` | Mira `probados`. Prueba el nombre oficial o `--qid`; si no existe en ninguno, pídeselo al usuario. |
