# LA MESA — biblia de producción del 3D de «Crackas With Attitude»

Documental de 13 minutos, 24 fps, 1920x1080. Ya existe entero (voz, música, 44 clips de vídeo realista y una capa
gráfica plana en HTML). **Este trabajo sustituye toda la capa gráfica por 3D de verdad**, hecho con Blender 5.2
(EEVEE) desde Python, plano a plano, con los mismos tiempos de voz. Son 114 planos («encargos», `tresd/encargos.json`)
y 479 segundos.

El dueño del vídeo pidió, literalmente: *«una mejora extremadamente sustancial en composiciones, ritmo, diseño,
texturas, realismo de las animaciones, efectos, transiciones y movimientos de cámara»*, con *«un escenario 3D con
efectos increíbles»*, al estilo del corto **ESCAPEMENT** (macro mecánico, foco finísimo, negros profundos, cada canto
cogiendo luz, cámara que vuela a ras de las cosas). **Mira sus fotogramas antes de construir nada.** Se coge el OFICIO (luz, densidad de
detalle, cámara), no sus objetos.

## 1. El mundo: una mesa de noche

Todo pasa encima de **un escritorio visto en macro**, de noche. La historia va de chavales que tumbaron a la cúpula
del espionaje de EE. UU. con un teléfono y un formulario: el mundo son teclados, móviles, cables, papeles oficiales,
fotos reveladas, discos duros. La cámara vuela a un palmo del tablero como un dron diminuto.

Una mesa, tres luces (`mesa.mesa_base(ambiente)`; `mesa.AMBIENTE_DE_CAPITULO` dice cuál toca por capítulo):

| Ambiente | Capítulos | Luz |
|---|---|---|
| `cuarto` | c01, c02, c03 | Los hackers. Contraluz frío de pantalla, farola de sodio rasante por la derecha, pilotos al fondo. |
| `despacho` | c04, c05 | Los cargos, los papeles, los tribunales. Charco cálido de flexo de latón, ventana fría al fondo. |
| `frio` | c06 | La vigilancia de hoy. Tubos fríos reflejados en el tablero, decenas de pilotos de servidor al fondo. |

Paleta (en `comun.PAL`; siempre con `hexa()`): carbón `#0b1016`, blanco frío `#e9edf1`, **amarillo de rotulador
`#ffd60a`** (lo importante, lo que se nombra, la línea que une), **rojo `#ff5340`** (solo lo que se corta: una
cuenta que se cierra, una detención, una tachadura), sodio `#ff9a3c`, pantalla `#9fc4ff`. Tipografía: IBM Plex
(`comun.F_COND` titulares, `F_MONO` etiquetas y lo que se teclea, `F_SERIF` cursiva para lo que dice un documento).
Motivo que se repite: **el círculo** (el dial, el plato del disco, el aro, el disco con un sello).

## 2. Es un documental: se tiene que LEER y va CON LA VOZ

Esto no es un corto de lucimiento: cada plano explica algo mientras un narrador habla.

- **Solo los textos del encargo.** Nada inventado: ni nombres, ni cifras, ni rótulos de relleno legibles. El relleno
  (un papel del fondo) lleva renglones ilegibles o va desenfocado. Los textos están en `e["params"]`, `e["pos"]`,
  `e["texto"]`…; se escriben tal cual, con sus tildes.
- **Cada cosa entra cuando se dice.** `e["cuando"]` da el segundo (dentro del plano) en que el narrador dice cada
  frase de entrada; `e["palabras"]`, el de cada palabra; `tachar_t`, `teclas`, `resalte_t`, `pie_t`, los suyos. Nada
  se enseña antes de su segundo; lo que ya se dijo al llegar puede estar puesto. `comun.seg(t)` pasa segundos a fotograma.
- **Legible de verdad**: lo que se nombra está EN FOCO, de frente o casi (menos de 30° de escorzo), con su material
  de letra (`mat_letra()`, `mat_letra_clave()`: tienen una pizca de luz propia) y **grande**: la altura de una
  mayúscula del texto principal, al menos el 5,5 % del alto del cuadro (60 px); la del secundario, al menos el 3 %
  (32 px). Cada texto aguanta en pantalla, quieto y nítido, **al menos 1,2 s** desde que acaba de entrar.
- **Sin caras.** Nadie se recrea con rostro; las únicas personas son las FOTOS REALES de `archivo/` (que ya vienen
  elegidas). No se pone el nombre de una persona real sobre algo que no sea su foto real.
- **Encima va otra capa.** El montaje pone DESPUÉS, en 2D, lo que hay en `e["capas"]` (`dice`: una frase grande del
  narrador; `rotulo`: lugar y fecha abajo a la izquierda; `credito`: abajo). No lo repitas en 3D y **déjale sitio**:
  si hay un `dice` con `pos` `der`, tu sujeto va en la mitad izquierda y la derecha queda oscura y limpia; `abajo`,
  deja limpio el tercio inferior; `centro`, compón para que una frase grande en medio no tape lo esencial.
- El plano **empieza ya en marcha y acaba en marcha**: entra por corte desde un vídeo real y sale por corte a otro.
  El fotograma 1 ya tiene la cámara moviéndose y algo que mirar; nunca un arranque en negro ni parado.

## 3. Normas de imagen (las de la referencia, que su cliente impuso a base de correcciones)

1. **Nunca demasiada luz.** La mayor parte del cuadro en sombra profunda y medios tonos ricos; las altas luces, solo
   en cantos, especulares pequeños y prácticos. Un área grande blanca o casi blanca es un fallo (un papel blanco se
   expone como gris claro, no como una sábana). Emisiones bajas (1-6), luces de área para iluminar.
2. **Negros profundos**: la bruma es fina y localizada, nunca una sopa que levante los negros a gris.
3. **Capas de profundidad en cada cuadro**: algo en primer término desenfocado que tapa una esquina, el sujeto en
   foco, y un fondo con discos de luz desenfocados. Profundidad de campo de macro (f/0,8-2 a esta escala).
4. **La densidad de detalle lo es todo**: bisel en cada arista viva (la luz se agarra a los cantos), variación de
   material (rugosidad con ruido, huellas, roces, polvo), piezas pequeñas (tornillos, ranuras, serigrafías, juntas).
5. **Los efectos parecen FOTOGRAFIADOS.** La idea puede ser imposible; el render, no. Nada de partículas de fantasía,
   brillos mágicos ni confeti. Un golpe levanta polvo de verdad (poco, volumétrico, iluminado por la luz que hay);
   un disco gira con inercia y se frena; una moneda cae, vibra y se asienta; lo pesado pesa. Ante la duda: menos,
   más grande, mejor iluminado y con desenfoque de movimiento.
6. **La cámara tiene motivo y oficio**: travelling a ras de mesa, cambio de foco de una pieza a otra, giro alrededor
   del sujeto, empuje lento con paralaje; arranques y frenadas suaves (curvas Bézier), una pizca de pulso
   (`camara_viaje(..., tiembla=0.003)`). Desenfoque de movimiento siempre. Nunca un zoom plano sin paralaje.
7. **Color con intención**: contraste cálido/frío en cada cuadro (sodio contra pantalla, flexo contra ventana);
   materiales con variación de tono; nada gris ni lavado.
8. Compón para 16:9 completo, con lo esencial dentro del 90 % central.

Control obligatorio de cada fotograma que des por bueno: `expo.py tresd/pruebas/<imagen>.jpg` (marca
QUEMADO, DEMASIADA LUZ, LECHOSO, APAGADO, SIN COLOR). Se arregla en la escena, no subiendo la exposición.

## 4. Técnica

- Escala: **1 unidad = 10 cm** (`cm(1.8)` es una tecla). Z arriba; el tablero es Z=0; la cámara mira hacia +Y.
- Caja de herramientas: `tresd/lib/comun.py` (léela entera: es corta). Render, compositor, `prim`/`caja`/`tubo`/
  `malla`, `clave` (animación), `visible_desde`, `entra`, `camara_viaje`, `luz`, constructor de materiales `NB` y
  `mat_*`, `texto` y `palabras` (letras con cuerpo que entran con la voz), `hoja` (papel), `pantalla` y
  `mat_pantalla` (imagen o vídeo que emite luz; `fotograma_video`), `pinta` (texturas 2D con Pillow, ver
  `tresd/pinta.py`), `encuadre_exacto`, `motas`, `bruma`.
- La mesa y su luz: `tresd/lib/mesa.py`. El atrezo: `tresd/lib/atrezo.py` (`vestir(ambiente, zona_libre, semilla)`
  viste la mesa alrededor de tu pieza; hoy es un esbozo que otro equipo está sustituyendo por modelos de verdad con
  las mismas firmas: úsalo ya).
- **Un módulo por familia**: `tresd/lib/p_<familia>.py` con `construye(e)`, que monta la escena completa para los
  fotogramas `1 … e["fotogramas"]` (mesa, atrezo, pieza, luces extra, cámara) y devuelve `None` o una función
  `por_fotograma(f)`. Opcional: `MUESTRAS = 48`, `COMPOSITOR = {...}`. Todo paramétrico: el mismo módulo sirve a
  todos los encargos de su familia, cada uno con sus textos y sus tiempos; usa `e["id"]` como semilla para que dos
  planos de la misma familia no salgan idénticos (otra cámara, otro atrezo, otro lado).
- **Nunca se lanza `Blender` a mano.** Siempre `rb.py --proyecto <P> -- --id <id> …` (hay un
  cerrojo: un render cada vez; si otro equipo está renderizando, espera su turno: es normal). Desde la carpeta del
  proyecto:
  - fotogramas sueltos: `rb.py --proyecto <P> -- --id c01p013 --stills 1,90,186 --pct 50` →
    `tresd/pruebas/c01p013_f0090.jpg` (míralos con Read; `--marca _v2` les añade un sufijo);
  - el movimiento: `… --anim --jpg --pct 35 --paso 4 --carpeta pruebas/c01p013_mov` y después
    `hoja.py tresd/pruebas/c01p013_mov --cols 5 -o tresd/pruebas/c01p013_hoja.jpg`;
  - **no lances el render final** (`--anim` a tamaño completo): lo hace el director cuando apruebe la familia.
- Presupuesto: **2,5 s por fotograma como mucho a 1920x1080** (el registro lo dice; hoy una escena sencilla tarda
  0,8 s). Polígonos con cabeza (instancias para lo repetido), nada de texturas de 8K.
- **No toques** `comun.py`, `mesa.py`, `hacer.py`, `rb.py`, `pinta.py` ni los módulos de otros equipos. Lo que te
  falte, en tu propio módulo; si crees que algo debería ir a `comun.py`, dilo en el informe.
- Cosas de Blender 5.2 que ya están resueltas en `comun.py`: motor `BLENDER_EEVEE`, compositor por
  `scene.compositing_node_group`, acciones por capas (`fcurvas()`), AgX. Si algo de la API falla, mira el registro
  en `tresd/registros/` y pruébalo en pequeño.

## 5. Cómo se trabaja

1. Lee esta biblia, `comun.py`, `mesa.py`, tus encargos en `encargos.json` y la pieza HTML que sustituyes
   (`piezas/*.html`, o el fotograma viejo en `montaje/revision/piezas/hoja-*.jpg`) para entender qué contaba.
2. Diseña la versión 3D: qué objeto físico es, cómo entra cada dato con la voz, qué hace la cámara.
3. Construye, saca fotogramas sueltos, **míralos**, pásales `expo.py`, corrige. Varias vueltas: la primera nunca vale.
4. Comprueba el movimiento con una hoja de contactos y la legibilidad a tamaño real (`--pct 100` de un fotograma).
5. Prueba **todos** los encargos de tu familia (al menos un fotograma de cada uno): textos largos, cortos, uno o seis elementos.
6. Informe final: qué has hecho, los archivos, un fotograma bueno de cada familia (ruta), segundos por fotograma, lo
   que no has podido resolver y lo que el director debería mirar.

## 6. ORDEN NUEVA DEL DUEÑO (manda sobre todo lo anterior): composiciones, no letras

Vio las primeras pruebas y dijo: *«No te limites a que sean textos en 3D y ya: que sean composiciones 3D
interesantes, variadas, con cambios de cámara "conectados" entre ellos en algunos casos, y un diseño brutal»*.

- **Cada plano es un OBJETO que cuenta la idea**, y el texto forma parte de ese objeto: impreso, grabado, estampado
  con un sello, en la pantalla de un aparato, en cinta de etiquetadora, escrito a rotulador en una nota. Unas letras
  de pie solas sobre la mesa NO son una composición. El listón son las piezas que ya van bien: el contador mecánico
  de rodillos con su engranaje, los medallones con el sello de cada agencia unidos por el cable amarillo, la hoja
  impresa pasada a rotulador.
- **Variado de verdad**: dos planos de la misma familia no pueden ser el mismo objeto con otro texto. Cambia el
  objeto, el mecanismo, la escala, el punto de vista. Si una familia tiene 20 planos, que haya al menos cuatro o
  cinco puestas en escena distintas y que no se repitan seguidas.
- **Diseño brutal**: un objeto protagonista con oficio de producto (proporción, materiales, juntas, serigrafía),
  una luz pensada para él (un canto que brilla, una sombra larga, un reflejo que se desliza), capas de profundidad y
  una mecánica creíble cuando algo se mueve. Menos cosas, mejor hechas.
- `e["idea"]` (cuando viene) es la dirección de ese plano concreto: `motivo` (el objeto) y `puesta` (cómo se compone).
  Se sigue; si algo no se puede, se hace lo más parecido y se dice en el informe.

## 7. El contrato de una pieza: `pieza(e, f0)` (obligatorio en todas las familias)

La mesa, la luz, el atrezo y la CÁMARA los pone ahora el compositor (`tresd/lib/escena.py`, léelo; el ejemplo
mínimo es `tresd/lib/p_demo.py`). Cada familia solo construye su pieza y dice cómo quiere que se la mire:

```python
def pieza(e, f0=0):
    ...
    return {"raiz": raiz, "caja": ((x0, y0), (x1, y1)), "camara": camara, "llegada": 10, "despedida": 6}
```

- **Todo cuelga de UN vacío `raiz` en el origen** (objetos y luces propias de la pieza). La pieza mira a −Y. Nada de
  `mesa_base`, `atrezo.vestir`, crear cámaras ni tocar el render: eso ya no es tuyo. (Si necesitas un objeto de
  atrezo como parte de TU pieza —el teléfono, el sello—, lo creas tú y lo cuelgas de `raiz`.)
- **El fotograma local f (de 1 a n = e["fotogramas"]) es el fotograma `f0 + f` de la escena.** Toda clave de
  animación va en `f0 + …`: usa `F = lambda t: seg(t, ini=1 + f0)` para pasar los segundos del encargo a fotograma.
- `caja`: la huella de la pieza sobre la mesa, en sus coordenadas (unidades de escena), con un par de centímetros de
  holgura. El compositor viste alrededor y deja libre el pasillo de la cámara.
- `camara`: una función `f_local → {"loc": (x, y, z), "mira": (x, y, z), "lente": mm, "foco": (x, y, z), "fstop":
  1.4}` en coordenadas de la pieza (opcional `"arriba": (x, y, z)` para los cenitales), o una lista de claves
  `[(f, loc, mira, lente, foco, fstop), …]`. Es TU dirección de cámara: travelling, giro, grúa, cambio de foco. El
  compositor la hornea fotograma a fotograma y le añade el pulso.
- `llegada`: cuántos fotogramas del principio puede pasarse la cámara LLEGANDO desde la pieza anterior (por defecto
  10; pon menos si tu primer dato entra muy pronto, más si hay tiempo). `despedida`: cuántos del final puede usar
  para IRSE hacia la siguiente (por defecto 6; solo cuando tu último texto ya lleva 1,2 s en pantalla).
- Opcionales: `por_fotograma` (función f_local), `mesa_kw` (parámetros para `mesa_base`, p. ej. `{"con_motas":
  False}`), `vestir` (False si la pieza ya llena el cuadro), `con_mesa` (función que recibe lo que devuelve
  `mesa_base`, por si quieres retocar una luz).
- El ambiente te llega en `e["ambiente"]` (uno de los cinco); la posición dentro de una racha, en `e["sec"]`
  (`pos`, `de`, `anterior`, `siguiente`) cuando la hay.
- `construye(e)` deja de hacer falta: `hacer.py` usa `pieza()` si existe. Puedes borrarla cuando tu `pieza()` funcione.

Probar: `rb.py --proyecto <P> -- --id c01p013 --stills 1,90 --pct 60` (el plano suelto, ya con
compositor) y `… --id c01p013 --sec --anim --jpg --pct 35 --paso 3 --carpeta pruebas/sec_c01p013_mov` (la racha
entera a la que pertenece, con la cámara viajando; solo funciona cuando TODAS las familias de esa racha tienen ya su
`pieza()`; las pruebas se llaman `sec-<primer id>`).

## 8. Las rachas conectadas

Cuando dos o más planos 3D van seguidos en el montaje (28 rachas, 82 planos, 319 s; están en
`tresd/secuencias.json` y cada encargo lleva la suya en `e["sec"]`), se ruedan como UNA toma: cada plano es una
estación sobre la mesa, a metro y medio de la anterior, y la cámara llega a la siguiente en un barrido de medio
segundo con desenfoque de movimiento, cambiando de luz por el camino. Para que eso salga bien:

- Tu cámara **empieza y acaba con intención**: los primeros fotogramas son una llegada (viene de lejos, frena y
  asienta) y los últimos una salida (ya está acelerando hacia donde se va). Nada de arrancar clavado.
- Tu pieza se ve bien **desde lejos y de lado**: durante el barrido se la ve llegar. Que tenga silueta y un punto
  de luz propio que la anuncie.
- Nada de fondos propios enormes (paredes, suelos) colgados de la pieza: el suelo y el fondo son del compositor.
- Dos visitas a lo mismo (el plano y contraplano de dos fotos): si tu familia puede, implementa también
  `revisita(e, f0, info_anterior)`, que no construye nada nuevo y devuelve otra cámara sobre la pieza que ya existe
  (y, si hace falta, un rótulo nuevo colgado de la misma raíz). El director dirá en qué rachas se usa.

**Los tiempos, palabra a palabra.** Cada encargo trae ahora `e["voz"]`: la lista `[[palabra, segundo], …]` de TODO lo
que el narrador dice mientras dura el plano, con su segundo dentro del plano. Si `cuando` no tiene la frase que
necesitas (el «dieciséis», el «casi mil»), búscala ahí en vez de repartir a ojo.

## 9. SEGUNDA ORDEN DEL DUEÑO: dos registros, y ninguno más (manda sobre la variedad de la sección 6)

Vio las hojas y dijo: el micrófono con su placa y las teclas «están increíbles», pero *«estáis metiendo una especie de
displays cyberpunk / steampunk que no cuadran con la estética hacker del vídeo, que debería ser más digital»*, y
propuso *«simular documentos de alguna agencia»*. Así que:

**FUERA** todo lo retro-mecánico: contadores de rodillos, engranajes, tubos Nixie, diales de aguja, candados de
combinación, contadores de mano, conmutadores de palanca, agendas giratorias, relojes de cuerda. Tampoco neones ni
hologramas ni interfaces de ciencia ficción. Nada que parezca de taller antiguo ni de película futurista.

El vídeo tiene DOS registros, y cada plano es de uno:

1. **DIGITAL — los hackers, lo que hacen y lo que roban.** Todo ocurre en PANTALLAS de aparatos reales de 2015:
   monitor, portátil, móvil, tableta, televisor, los pilotos de un router. Interfaces genéricas, sin marca, sobrias,
   con nuestra paleta (fondo oscuro, texto blanco frío, amarillo para lo que se nombra, rojo para lo que se corta) y
   nuestra letra (Plex Mono y Plex Sans): una terminal que imprime líneas, un volcado de filas que baja con su
   contador de registros, un explorador de archivos, una hoja de cálculo, una ventana de chat, un cliente de correo,
   una página de ajustes con su interruptor, el registro de llamadas de un móvil, una cartera de monedas, una barra
   de progreso, un aviso del sistema, la pantalla de bloqueo con su fecha. Animado como funciona de verdad (el texto
   se imprime, las filas cargan, el contador sube, el cursor se mueve) y FOTOGRAFIADO como macro: trama de píxeles,
   reflejo del cuarto en el cristal, el brillo de la pantalla en el teclado y en la mesa. El listón es la familia
   `texto` (la frase tecleada y tachada en un monitor) y las teclas de «No hace falta saber programar».
2. **OFICIAL — las agencias, la justicia, el Congreso.** Papel que PARECE de expediente sin ser copia de ningún
   documento real: impresos con casillas, campos mecanografiados, hojas de sentencia, resoluciones con FRANJAS
   NEGRAS DE CENSURA donde solo sobrevive lo que se dice (y se pasa a rotulador), sellos de tinta (fecha, entrada,
   «archivado»), carpetas de cartulina con pestaña, clips, grapas, taladros de archivador, hojas de ruta, etiquetas
   de prueba. Rótulos genéricos y en castellano («EXPEDIENTE», «RESOLUCIÓN», «FOLIO»), con los datos de relleno
   tachados en negro o ilegibles. SIN firmas, SIN sellos de organismos reales, SIN membretes con nombre, SIN números
   de expediente legibles: simulan el género, no falsifican un documento. Los sellos y logos reales de las agencias
   solo van donde ya iban como identificación (los medallones de la cadena). El listón es el micrófono de sala con su
   placa de latón, las citas impresas pasadas a rotulador y las fotos en su expediente.

Lo que ya estaba y se queda: teclados, móviles, cables, el cable amarillo, medallones, micrófono, placas, sellos de
caucho, recortes, notas adhesivas, etiquetas de prueba, marcadores de escena, fotos, citas, mapas en papel.

## 10. TERCERA ORDEN DEL DUEÑO: ningún recurso se usa por sistema

Sobre la hoja de la cadena dijo que los objetos «están increíbles» pero que *«las peanas conectadas por un cable se
pueden usar en varias ocasiones a lo largo del vídeo, no sistemáticamente, porque se repite mucho»*. Regla general:

- **Un mismo dispositivo (la peana con su tarjeta, el cable, la placa, el sello, la pantalla con ventanas) sale como
  mucho tres o cuatro veces en todo el vídeo y nunca dos veces seguidas.** Lo que se recicla son los OBJETOS, que están
  bien; lo que cambia es la composición: de pie o tendido, visto de frente o desde arriba, en una pantalla o en un papel.
- La cadena de peanas con cable queda solo en c01p013, c04p027 y c06p010. Nadie más pone objetos sobre peanas con
  una tarjeta de rótulo delante: si necesitas rotular algo, tira de etiquetadora, tarjeta tumbada, texto impreso en
  el propio objeto o texto de interfaz.
- Las tres puestas alternativas para una lista de cosas que se van nombrando: `cenital` (la mesa desde arriba, con
  los objetos tendidos y la cámara pasando por encima), `pantalla` (registro digital) y `documento` (registro oficial).

## 11. Un solo render a la vez, en tu gráfica

Los renders se hacen en este ordenador, de uno en uno. Con dos renders de Blender a la vez la gráfica del estudio se cayó
dos veces (una reinició el equipo; otra la dejó «perdida» hasta reiniciar), y además dos a la vez no rinden más: cada uno
va a la mitad.

- **Nunca** se lanza Blender a mano ni dos tomas a la vez: siempre por `rb.py` (pruebas) o `cola.py` (finales), que
  comparten un único cerrojo. Si otro equipo está renderizando, se espera el turno.
- Antes de cada toma se mira que la gráfica responde; si no responde, se para y se le dice al dueño (reiniciar es cosa suya).
- Lo que no usa gráfica se puede hacer mientras tanto: `expo.py`, `hoja.py`, `recortes.py`, y el ensayo
  (`ensayo.py --ids <id>`: monta la escena sin renderizar y caza errores de código, enlaces y avisos de legibilidad).
- Rutas: nada de rutas absolutas en el código. Usa `PROY`/`TRESD` de `comun`, y los archivos del encargo
  (`e["archivo"]`…) tal como vienen.
- Los renders finales los lanza el director con la cola, suelta de la sesión; los equipos no los lanzan.

## 12. Los planos reales con texto pasan a 3D (`tresd/extras.json`)

Norma del dueño: **todo lo que lleve letras, cifras o interfaces se hace con render, no con Higgsfield** (los clips
salían con teclados de cifras repetidas, pantallas de galimatías y folios de pseudotexto). Una auditoría de los 101
planos reales encontró 12 graves y 21 leves; 20 se rehacen en 3D y están en `tresd/extras.json` con lo que tiene que
contar cada uno (`que`) y lo que estaba mal (`mal`). Son encargos normales (`e["extra"]`, `e["params"]["motivo"]`), con
su duración, su voz (`e["voz"]`) y las capas que el montaje pone encima (`e["capas"]`: frases, rótulos, «Recreación»).

- Tres familias nuevas, cada una con su módulo y su contrato `pieza(e, f0)` (§7): `p_aparato.py` (teléfonos, teclados,
  libreta), `p_interfaz.py` (pantallas con interfaz) y `p_hoja.py` (documentos sobre una mesa). Reparten por
  `e["params"]["motivo"]`, como `p_frase` con sus `tm_*`.
- **Sin manos ni personas en 3D.** Lo que hacía una mano se cuenta con el objeto: la tecla baja sola, la pantalla marca
  el número, el documento se desliza. El dueño lo dijo así: «no tendría sentido una mano 3D pulsando las teclas, pero sí
  un móvil sobre una mesa de un despacho oficial recibiendo una llamada».
- **El texto que se lea tiene que ser verdad o no estar.** Vale lo que dice el narrador en ese plano, rótulos genéricos
  y ciertos («Llamada entrante», «Número desconocido», «Ajustes», «Iniciar sesión») y barras o bloques donde iría texto
  que no conocemos. Nada de números de teléfono, nombres, direcciones ni mensajes inventados. Las marcas reales
  (Verizon, AOL…) solo con su logotipo de `archivo/logos/` y donde el guion las nombra.
- Aparatos de 2015: móviles con botón, teléfonos de mesa, portátiles gruesos. Registro DIGITAL (§9).
- Siguen valiendo §6 (composición, no letras sueltas) y §10 (ningún recurso de forma sistemática): estos planos van
  mezclados con los demás en las rachas, así que cada uno necesita su encuadre y su gesto de cámara.

## 13. Los fallos que marcó el dueño al ver los dos primeros minutos (y que hay que cazar EN TODO EL VÍDEO)

Vio el vídeo a pantalla completa y marcó como «errores de renderizado» cosas que en las hojas pequeñas no se ven:

1. **c01p007** (expediente con la foto): a la derecha de la carpeta asoma un rectángulo marrón suelto (una pestaña o
   separador de pie, cortado).
2. **c01p008** (la cinta): arriba a la derecha, formas oscuras recortadas en escalón contra el fondo.
3. **c01p013** (la cadena): las «ventanas» claras del fondo, a la derecha, tienen un mordisco oscuro; se ve también
   cuando entra «El jefe».
4. **c02p001** (el «1» de capítulo): el numeral tiene una segunda capa más clara, como un canto desplazado: «clipping
   de luz».

Todos son lo mismo: **geometría que se cruza, se corta o se superpone donde no debe** (objetos de atrezo atravesados
por el borde del cuadro o por otro objeto, planos de luz del fondo con recortes, caras duplicadas a la misma altura,
piezas que flotan). Cada equipo revisa TODOS sus planos a tamaño completo (`--pct 100`, y mirando recortes del cuadro,
no la miniatura): las cuatro esquinas, el fondo desenfocado y los bordes de cada objeto, en el primer fotograma, en el
central y en el último. Lo que no se pueda arreglar bien, se quita: un fondo limpio es mejor que un fondo con un fallo.
