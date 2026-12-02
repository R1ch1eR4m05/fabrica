# La biblia 3D: el mundo de cada vídeo y las normas de imagen

Léela entera antes de diseñar el mundo 3D de un vídeo y antes de construir la primera pieza. Lo que es de ESTE
vídeo (su superficie, sus luces, sus registros) se escribe después en `<PROYECTO>/tresd/BIBLIA.md`; lo de aquí vale
para todos.

Casi todo lo que hay en este documento salió de correcciones de un cliente real al ver sus planos a pantalla
completa. Por eso cada norma lleva su porqué: sirve para aplicar el criterio a un caso que aquí no esté.

**Contenido**: 1. Qué es el mundo y cómo se decide · 2. Es un documental: se lee y va con la voz · 3. Normas de
imagen · 4. Composiciones, no letras · 5. Los registros visuales · 6. Ningún recurso por sistema · 7. Lo que lleva
letras se hace con render · 8. Los fallos de geometría · 9. Técnica y presupuesto · 10. Repartir el trabajo

## 1. Qué es el mundo 3D de un vídeo y cómo se decide

En la versión ligera cada vídeo tiene su mundo: una superficie con piezas por la que viaja la cámara. Aquí ese
mundo es **un escenario de verdad**: una superficie física vista en macro, con su luz, su fondo y sus objetos, y la
cámara vuela a un palmo de ella como un dron diminuto. Cada gráfico del vídeo (una cifra, una cita, un mapa, una
foto real, un título) es **un objeto sobre esa superficie** que cuenta una idea.

El mundo sale del tema, igual que el estilo. Se decide contestando, con la investigación delante:

| Pregunta | Qué decide | Un ejemplo ya hecho (un hackeo de 2015) |
|---|---|---|
| ¿Quiénes son y qué tocan con las manos? | Los objetos del mundo | Teclados, móviles, cables, papeles oficiales, fotos reveladas, discos duros |
| ¿Sobre qué trabajan? | La superficie | Un escritorio laminado oscuro, de noche, visto en macro |
| ¿Cuántos bandos o momentos hay? | Los **ambientes**: la misma superficie con otra luz | `cuarto` (los hackers: contraluz frío de pantalla y farola de sodio rasante), `despacho` (los cargos: charco cálido de flexo y ventana fría), `sumario` (los tribunales: luz gris de amanecer), `frio` (la vigilancia: tubos fríos y pilotos de servidor) |
| ¿Qué dos luces se enfrentan? | El contraste cálido/frío de cada cuadro | Sodio contra pantalla; flexo contra ventana |
| ¿Qué color nombra y cuál corta? | `acento` y `corte` de la paleta | Amarillo de rotulador para lo que se nombra; rojo solo para lo que se cierra, se detiene o se tacha |
| ¿Qué forma vuelve una y otra vez? | El motivo | El círculo: el dial, el plato del disco, el sello |
| ¿A qué se parece el oficio? | La referencia (luz, detalle, cámara; nunca sus objetos) | Un corto de macro mecánico: foco finísimo, negros profundos, cada canto cogiendo luz |

Ese ejemplo es la respuesta a UNA historia. Otra historia da otro mundo, y hay que llegar a él igual: la fiebre de
los tulipanes podría ocurrir sobre la mesa de roble de un mercader, a la luz de una vela contra una ventana de
invierno, con libros de cuentas, bulbos, florines y lacre; la caída de una república, sobre una losa de mármol con
bronce, cera y pergamino bajo una antorcha; una estafa financiera, sobre el cristal de una mesa de juntas con
extractos, sellos de caucho y pantallas de cotizaciones. No copies ninguno: son la forma de pensar, no una carta.

Lo que se escribe al decidirlo, y dónde:

1. `tresd/BIBLIA.md`: el mundo en dos o tres frases, la tabla de ambientes, la paleta, las tipografías, el motivo, la
   referencia, los registros (§5) y los recursos que no se repiten (§6).
2. `tresd/mundo.json`: la paleta (la misma del `@estilo` del plan, por papeles: `fondo`, `texto`, `acento`, `corte`,
   `calida`, `fria`, `papel`, más los colores propios) y las tipografías del vídeo (las de `<PROYECTO>/fuentes/`).
3. `tresd/lib/escenario.py`: la superficie, la luz de cada ambiente, el fondo y el atrezo. La plantilla trae uno
   neutro que funciona; se reescribe. Su contrato está en su cabecera.

**La escala**. La caja de herramientas está pensada para una superficie con objetos vista en macro: una unidad son
10 cm, el compositor separa las estaciones de una racha unos 70-100 cm y la profundidad de campo es de macro.
Vale para una mesa, un banco de trabajo, una losa, una vitrina, una maqueta, un tablero de juego, un mapa
extendido. Si la historia pide un espacio grande (una plaza, una nave), móntalo **como maqueta sobre la superficie**
(a escala de sobremesa) en vez de cambiar la escala de todo: el lenguaje de cámara y de foco sigue funcionando.

**Comprueba el mundo antes de construir piezas**: tres fotogramas de la pieza de demostración en cada ambiente
(`references/3d-render.md`, paso 3), pasados por `expo.py`, y las cinco preguntas de la dirección de arte de la base
(¿se reconoce el tema sin leer?, ¿podría ser de otro vídeo?). Enséñaselos al usuario: es más barato cambiar el
mundo ahora que después de cien planos.

## 2. Es un documental: se tiene que LEER y va CON LA VOZ

Esto no es un corto de lucimiento: cada plano explica algo mientras un narrador habla.

- **Solo los textos del encargo.** Nada inventado: ni nombres, ni cifras, ni rótulos de relleno legibles. El
  relleno (un papel del fondo) lleva renglones ilegibles, barras o va desenfocado. Los textos llegan en
  `e["params"]`, `e["pos"]`, `e["texto"]`…; se escriben tal cual, con sus tildes.
- **Las cantidades, en cifras**: «20-29 años», no «veintitantos años»; «3,5 %», no «por ciento». Una cifra se lee
  de un golpe de vista; una cantidad escrita con letras hay que leerla entera y llega tarde.
- **Cada cosa entra cuando se dice.** `e["cuando"]` da el segundo (dentro del plano) en que el narrador dice cada
  frase de entrada; `e["voz"]`, el de cada palabra de todo lo que se oye durante el plano. Nada se enseña antes de
  su segundo; lo que ya se dijo al llegar puede estar puesto.
- **Legible de verdad**: lo que se nombra está EN FOCO, de frente o casi (menos de 30° de escorzo), con un material
  que se lea (`mat_letra()`, `mat_letra_clave()`: llevan una pizca de luz propia) y **grande**: la altura de una
  mayúscula del texto principal, al menos el 5,5 % del alto del cuadro (60 px a 1080); la del secundario, al menos el
  3 % (32 px). Cada texto aguanta en pantalla, quieto y nítido, **al menos 1,2 s** desde que acaba de entrar.
- **Sin caras recreadas.** Las únicas personas son las FOTOS REALES de `archivo/`, ya elegidas y comprobadas. No se
  pone el nombre de una persona real sobre algo que no sea su foto real.
- **Sin manos ni personas en 3D** (§7).
- **Encima va otra capa.** El montaje pone DESPUÉS, en 2D, lo que hay en `e["capas"]` (`dice`: una frase grande del
  narrador; `rotulo`: lugar y fecha abajo a la izquierda; `credito`: abajo). No lo repitas en 3D y **déjale sitio**:
  con un `dice` con `pos` `der`, el sujeto va en la mitad izquierda y la derecha queda oscura y limpia; `abajo`, deja
  limpio el tercio inferior; `centro`, compón para que una frase grande en medio no tape lo esencial.
- El plano **empieza ya en marcha y acaba en marcha**: entra por corte desde un vídeo real y sale por corte a otro.
  El fotograma 1 ya tiene la cámara moviéndose y algo que mirar; nunca un arranque en negro ni parado.

## 3. Normas de imagen

1. **Nunca demasiada luz.** La mayor parte del cuadro, en sombra profunda y medios tonos ricos; las altas luces,
   solo en cantos, especulares pequeños y prácticos. Un área grande blanca o casi blanca es un fallo (un papel
   blanco se expone como gris claro, no como una sábana). Emisiones bajas (1-6), luces de área para iluminar.
2. **Negros profundos**: la bruma es fina y localizada, nunca una sopa que levante los negros a gris.
3. **Capas de profundidad en cada cuadro**: algo en primer término desenfocado que tapa una esquina, el sujeto en
   foco y un fondo con discos de luz desenfocados. Profundidad de campo de macro (f/0,8-2 a esta escala).
4. **La densidad de detalle lo es todo**: bisel en cada arista viva (la luz se agarra a los cantos), variación de
   material (rugosidad con ruido, huellas, roces, polvo), piezas pequeñas (tornillos, ranuras, serigrafías, juntas).
5. **Los efectos parecen FOTOGRAFIADOS.** La idea puede ser imposible; el render, no. Nada de partículas de
   fantasía, brillos mágicos ni confeti. Un golpe levanta polvo de verdad (poco, iluminado por la luz que hay); un
   disco gira con inercia y se frena; una moneda cae, vibra y se asienta; lo pesado pesa. Ante la duda: menos, más
   grande, mejor iluminado y con desenfoque de movimiento.
6. **La cámara tiene motivo y oficio**: travelling a ras de la superficie, cambio de foco de una pieza a otra, giro
   alrededor del sujeto, empuje lento con paralaje; arranques y frenadas suaves, una pizca de pulso. Desenfoque de
   movimiento siempre. Nunca un zoom plano sin paralaje.
7. **Color con intención**: contraste cálido/frío en cada cuadro; materiales con variación de tono; nada gris ni
   lavado.
8. Compón para 16:9 completo, con lo esencial dentro del 90 % central.

Control de cada fotograma que se dé por bueno: `expo.py` (marca QUEMADO, DEMASIADA LUZ, LECHOSO, APAGADO, SIN
COLOR). Se arregla en la escena, no subiendo la exposición. Si el mundo de este vídeo es luminoso a propósito, se
dice en su biblia y esas marcas se juzgan a ojo; lo demás sigue valiendo.

## 4. Composiciones, no letras

Lo dijo el cliente al ver las primeras pruebas: *«No te limites a que sean textos en 3D y ya: que sean composiciones
3D interesantes, variadas, con cambios de cámara conectados entre ellos en algunos casos»*.

- **Cada plano es un OBJETO que cuenta la idea**, y el texto forma parte de ese objeto: impreso, grabado, estampado
  con un sello, en la pantalla de un aparato, en una cinta de etiquetadora, escrito a rotulador en una nota. Unas
  letras de pie solas sobre la superficie NO son una composición.
- **Variado de verdad**: dos planos de la misma familia no pueden ser el mismo objeto con otro texto. Cambia el
  objeto, el mecanismo, la escala, el punto de vista. Si una familia tiene 20 planos, que haya al menos cuatro o cinco
  puestas en escena distintas y que no se repitan seguidas. Usa `e["id"]` como semilla.
- **Oficio de producto**: un objeto protagonista con proporción, materiales, juntas y serigrafía; una luz pensada
  para él (un canto que brilla, una sombra larga, un reflejo que se desliza); una mecánica creíble cuando algo se
  mueve. Menos cosas, mejor hechas.
- La dirección de un plano concreto se escribe en `tresd/ideas.json` y llega en `e["idea"]`: `motivo` (el objeto) y
  `puesta` (cómo se compone y qué hace la cámara). Se sigue; si algo no se puede, se hace lo más parecido y se dice.

## 5. Los registros visuales: dos o tres, y ninguno más

Sin esta regla, la variedad de §4 se convierte en un cajón de sastre. En el vídeo del hackeo, el cliente vio las
hojas y dijo que algunas piezas «están increíbles», pero que se estaba metiendo «una especie de displays cyberpunk /
steampunk que no cuadran con la estética del vídeo»: contadores de rodillos, tubos de vacío, diales de aguja. Eran
objetos bonitos de otro mundo. Se tiraron todos.

**Cada vídeo define dos o tres registros, cada plano es de uno, y lo que no cabe en ninguno no entra.** Un registro
es una manera de enseñar las cosas atada a un bando o a un tipo de contenido de la historia. En aquel vídeo:

1. **Digital: los hackers, lo que hacen y lo que roban.** Todo ocurre en PANTALLAS de aparatos reales de la época
   (monitor, portátil, móvil, televisor). Interfaces genéricas, sin marca, sobrias, con la paleta y la letra del
   vídeo: una terminal que imprime, un volcado de filas con su contador, una hoja de cálculo, un chat, una página de
   ajustes con su interruptor. Animado como funciona de verdad (el texto se imprime, el cursor se mueve) y
   FOTOGRAFIADO como macro: trama de píxeles, reflejo del cuarto en el cristal, el brillo de la pantalla en el teclado.
2. **Oficial: las agencias, la justicia.** Papel que PARECE de expediente sin copiar ningún documento real: impresos
   con casillas, hojas con FRANJAS NEGRAS DE CENSURA donde solo sobrevive lo que se dice, sellos de tinta, carpetas
   con pestaña, clips, etiquetas de prueba. Rótulos genéricos («EXPEDIENTE», «FOLIO»), datos de relleno tachados o
   ilegibles. Sin firmas, sin sellos de organismos reales, sin membretes con nombre, sin números de expediente
   legibles: se simula el género, no se falsifica un documento.

Para tu vídeo: escribe los registros en la biblia con su lista de objetos y su «listón» (la pieza que mejor lo
representa), y escribe también la lista de **lo que queda fuera** aunque apetezca. Y los aparatos, los papeles y
las herramientas, **de la época de la historia**.

## 6. Ningún recurso se usa por sistema

Sobre la pieza que más le gustó (objetos sobre peanas unidos por un cable), el cliente dijo: *«se pueden usar en
varias ocasiones a lo largo del vídeo, no sistemáticamente, porque se repite mucho»*.

- **Un mismo dispositivo sale como mucho tres o cuatro veces en todo el vídeo y nunca dos veces seguidas.** Lo que
  se recicla son los OBJETOS, que están bien; lo que cambia es la composición: de pie o tendido, de frente o desde
  arriba, en una pantalla o en un papel.
- Para lo que sale muchas veces (una lista de cosas que se van nombrando, una cifra, una cita) ten preparadas **tres
  puestas alternativas** y ve alternándolas: por ejemplo, cenital (los objetos tendidos y la cámara pasando por
  encima), en un aparato (un registro) y en un documento (el otro).
- Lo mismo con los enlaces con el vídeo real (`references/3d-render.md`): son un gesto de cámara, no una costumbre.
  Unos pocos, donde la historia pasa de verdad de un sitio a otro.
- Cómo se vigila: las hojas de `revisa.py --todos` se miran seguidas, como las ve el espectador, buscando lo que se
  repite.

## 7. Lo que lleva letras, cifras o interfaces se hace con render

La generación de vídeo falla con el texto: los clips salen con teclados de cifras repetidas, pantallas de
galimatías y folios de pseudotexto. Una auditoría de 101 planos generados encontró 12 graves y 21 leves. La norma:
**todo lo que lleve letras, cifras o interfaces a foco se hace con render, no con Higgsfield.**

- **Desde el plan**: un plano cuyo sujeto es una pantalla, un teclado, un documento, un cartel o un marcador no se
  escribe como `V`; se escribe como pieza (`G piezas/<familia>.html | lo que cuenta | motivo: …`, con el marcador de
  `assets/plano-3d.html` como plantilla) y nace en 3D. Así no se paga un clip que se va a tirar.
- **Después de generar**: se auditan los clips con `clips_hoja.py` (fotogramas grandes de cada plano). Los que
  lleven texto se apuntan en `tresd/extras.json` con lo que tiene que contar el plano (`que`), lo que estaba mal
  (`mal`), su familia y su motivo; `encargos.py` los convierte en encargos normales, con su duración, su voz y las
  capas que el montaje pone encima.
- **Sin manos ni personas en 3D.** Lo que hacía una mano se cuenta con el objeto: la tecla baja sola, la pantalla
  marca el número, el documento se desliza. En palabras del cliente: «no tendría sentido una mano 3D pulsando las
  teclas, pero sí un móvil sobre una mesa de un despacho oficial recibiendo una llamada».
- **El texto que se lea tiene que ser verdad o no estar.** Vale lo que dice el narrador en ese plano, rótulos
  genéricos y ciertos («Llamada entrante», «Número desconocido», «Ajustes», «Iniciar sesión») y barras o bloques
  donde iría texto que no conocemos. Nada de números de teléfono, nombres, direcciones ni mensajes inventados. Las
  marcas reales, solo con su logotipo de `archivo/logos/` (lo baja `recursos.py logo`) y donde el guion las nombra.
- Estos planos van mezclados con los demás en las rachas: cada uno necesita su encuadre y su gesto de cámara, y
  siguen valiendo §4 y §6.

## 8. Los fallos de geometría («clipping») y cómo se cazan

El cliente vio los dos primeros minutos a pantalla completa y marcó como «errores de renderizado» cuatro cosas que
en las hojas pequeñas no se veían: junto a una carpeta asomaba un rectángulo suelto (una pestaña de pie, cortada);
arriba a la derecha de otro plano, formas oscuras recortadas en escalón contra el fondo; las «ventanas» claras de un
fondo tenían un mordisco oscuro; un numeral tenía una segunda capa más clara, como un canto desplazado.

Todos son lo mismo: **geometría que se cruza, se corta o se superpone donde no debe** (atrezo atravesado por el
borde del cuadro o por otro objeto, planos de luz del fondo con recortes, caras duplicadas a la misma altura, piezas
que flotan). Y él los quiere cazados **en todo el vídeo**, no solo donde señaló.

- Cada plano se revisa **a tamaño completo y por recortes**, nunca en miniatura: `recortes.py --ids <id>` saca, del
  primer fotograma, del central y del último, las cuatro esquinas, los bordes y el centro a escala 1:1.
- Qué mirar: las esquinas, el fondo desenfocado, los bordes de cada objeto y lo que asoma detrás del sujeto.
- **Lo que no se pueda arreglar bien, se quita**: un fondo limpio es mejor que un fondo con un fallo.
- Cada fallo encontrado se apunta en la biblia del vídeo (qué era, cómo se arregló): suele repetirse en otra familia.

## 9. Técnica y presupuesto

- Escala: **1 unidad = 10 cm** (`cm(1.8)` es una tecla). Z arriba; la superficie es Z=0; la cámara mira hacia +Y.
- **Un módulo por familia**: `tresd/lib/p_<familia>.py` con `pieza(e, f0)` (`references/3d-pieza.md`). Todo
  paramétrico: el mismo módulo sirve a todos los encargos de su familia, cada uno con sus textos y sus tiempos.
- **Presupuesto: 2,5 s por fotograma como mucho a 1920x1080** en el ordenador del usuario (una escena sencilla ronda
  1 s en una gráfica del mínimo). Mídelo con la primera prueba y apúntalo (`blender.py --medir`): de ahí sale cuánto
  tarda el vídeo. Polígonos con cabeza (instancias para lo repetido), nada de texturas de 8K.
- Nada de rutas absolutas en el código: `PROY`/`TRESD` de `comun`, y los archivos del encargo tal como vienen.
- La caja está escrita para Blender 5.2: motor `BLENDER_EEVEE`, compositor por `scene.compositing_node_group`,
  curvas de animación por capas (`fcurvas()`), vista AgX. Eso ya está resuelto en `comun.py`: úsalo en vez de la
  interfaz de Blender que recuerdes de versiones anteriores, y si algo falla mira el registro y pruébalo en pequeño.
- **Nunca se lanza Blender a mano**: siempre con `rb.py` (pruebas) o `cola.py` (finales). Un render cada vez.

## 10. Repartir el trabajo

Con la herramienta `Agent`, lo que funcionó fue **un agente por familia de piezas**, con este encargo: la biblia
del vídeo (`tresd/BIBLIA.md`), esta referencia, `references/3d-pieza.md`, sus encargos de `encargos.json`, la pieza
2D que sustituye y las reglas de convivencia:

- Todos comparten la gráfica por el cerrojo de `rb.py`: si otro está renderizando, se espera el turno (es normal).
  Nadie lanza renders finales: los lanza quien dirige, con la cola, cuando aprueba la familia.
- Nadie toca `comun.py`, `escena.py`, `escenario.py`, `pinta.py` ni los módulos de otros. Lo que falte, en el módulo
  propio; si algo debería ir a la caja común, se dice en el informe.
- Se prueban **todos** los encargos de la familia (al menos un fotograma de cada uno): textos largos, cortos, uno o
  seis elementos.
- Informe final: qué se ha hecho, los archivos, un fotograma bueno de cada puesta en escena (ruta), segundos por
  fotograma, lo que no se ha podido resolver y lo que hay que mirar.

Sin `Agent`, es el mismo trabajo en serie, familia a familia, empezando por la que más segundos suma
(`encargos.py` las lista ordenadas).

Quien dirige mira cada hoja con las órdenes del usuario delante y decide. Lo que diga el usuario al ver las pruebas
se apunta en la biblia con sus palabras: cada corrección suya vale para todo el vídeo.
