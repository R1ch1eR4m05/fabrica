# Variedad: que no haya dos vídeos iguales

Un modelo que diseña sin memoria acaba siempre en el mismo sitio: fondo oscuro, una serif
elegante, un acento rojo, tarjetas claras y centradas con un titular y una línea debajo, texto
que «aparece» o «sube», corte seco y un fundido al final. Cada decisión es razonable; juntas y
repetidas hacen que el quinto vídeo de un canal se parezca al primero, aunque uno vaya de Roma
y otro de un banco. No es falta de ideas: los valores por defecto pesan más que el tema, y
nadie se acuerda de lo que hizo la vez anterior. (Medido en los primeros vídeos hechos con esta
skill: los cuatro tenían el fondo oscuro y anotaban en rojo; tres, el titular en serif.)

`scripts/variedad.py` pone lo que faltaba: **memoria** (el registro de los vídeos de este
usuario, con la huella de estilo de cada uno), **medida** (cuánto se parece este vídeo a los
anteriores, eje por eje) y un **empujón** (una carta de restricciones, distinta en cada vídeo).
Es gratis, no toca el proyecto y todo sale en JSON.

| Cuándo | Orden | Para qué |
|---|---|---|
| Antes de la biblia visual (paso 5) | `carta --proyecto P --tema "…"` | Saber qué está ya visto y recibir las restricciones de este vídeo |
| Con la maqueta montada (paso 6) | `comparar --proyecto P` | Medir el parecido con los anteriores antes de gastar créditos |
| Al entregar (paso 9) | `registrar --proyecto P` | Que el siguiente vídeo se acuerde de este |

Además: `huella --proyecto P` (lo que se mide de un vídeo), `registro` (lo apuntado) y `olvidar
--proyecto P` (quita un vídeo descartado o una versión vieja).

## 1. La carta, antes de decidir nada

```bash
"$PY" "<SKILL_DIR>/scripts/variedad.py" carta --proyecto "<PROYECTO>" --tema "<de qué va>" [--titulo "…"]
```

- **`a_ya_usado`**: las **costumbres** («fondo oscuro en 3 de 3 vídeos», «anotaciones en rojo
  en 3 de 3») y, eje por eje, lo que usó cada vídeo anterior: colores con su código, familias,
  mundo y texturas, piezas y las ideas con que estaban hechas, efectos, transiciones, look. Es
  la lista de lo que este vídeo no puede volver a ser.
- **`b_restricciones`**: cuatro cartas (de tres a cinco con `--cartas`) de una baraja de 133
  (`assets/baraja-variedad.json`), una por eje: superficie y material, lógica de color,
  tipografía, comportamiento del texto, gramática de cámara, transición y ritmo, forma de las
  piezas, gesto de anotación, cómo se cuentan las cifras y cómo se tratan las pruebas reales.
  Cada una trae la costumbre contra la que va (`rompe_con`) y cuándo no sirve (`descartar_si`).
- **`c_menos_usado`**: lo que el motor sabe hacer y nadie ha tocado: efectos de entrada,
  unidades y orden del texto, piezas, cartelas, transiciones, movimientos de cámara, familias
  del catálogo de HyperFrames, efectos propios ya escritos, pruebas reales. Empieza por ahí.

La mano sale del título (mismo título y mismo registro, misma mano), no repite cartas que ya
tenga otro vídeo y pone siempre una en el eje donde los vídeos anteriores más se parecen entre
sí. Queda guardada: volver a pedirla devuelve la misma. Sin `plan.txt`, el título es
`--titulo`, el primer encabezado de `guion.md`, el tema o el nombre de la carpeta.

**Cómo se juega.** Primero el tema, como siempre (`references/direccion-de-arte.md`): dónde
vive la historia, en qué soporte viajaba la información, con qué se señala. Después, cada
carta es una pregunta a ese mundo: «el acento no es cálido» en un vídeo de Roma no prohíbe el
rojo de la toga, obliga a encontrar otro color que mande (el verde del bronce, el azul de un
fresco). Escribe en la biblia visual una línea con las cartas y cómo las cumple este vídeo.

**Son un punto de partida para pensar distinto, no una plantilla.** No deciden el estilo ni
pasan por encima de lo que no se negocia (que se lea, que el texto repita al narrador, que haya
metraje). Si una carta no encaja con el tema, o al ver la maqueta estropea el vídeo, se cambia
por otra del mismo eje y queda apuntado; al usuario se le dice en una línea qué se cambió y
por qué:

```bash
"$PY" "<SKILL_DIR>/scripts/variedad.py" carta --proyecto "<PROYECTO>" --cambiar 2 --motivo "la historia es toda nocturna"
```

Lo que no vale es soltarla en silencio y volver a lo de siempre. `--repartir` tira la mano
entera: solo si el vídeo ha cambiado de tema.

## 2. La huella y el parecido, con la maqueta

```bash
"$PY" "<SKILL_DIR>/scripts/variedad.py" comparar --proyecto "<PROYECTO>"
```

La **huella** se saca de los archivos del proyecto (`plan.txt`, `estilo.css`, `piezas/`,
`efectos.js`, `fuentes/`, `hf/`, `archivo/`), sin montar nada. `comparar` la enfrenta con cada
vídeo del registro (o con otras carpetas: `--con <carpeta>`) y da, de 0 a 1, el parecido en
siete ejes y el global, con lo que se repite dicho en llano (`se_repite`, `en_conjunto`).

| Eje (peso) | Qué compara | Si sale alto |
|---|---|---|
| Paleta (22 %) | Los colores de `@estilo` papel a papel (fondo, acento, material de las piezas, anotaciones, tintas) y los más usados en el CSS y las piezas, por distancia de color; negros, blancos y cremas cuentan un tercio | Otra lógica, no otro tono: otro esquema (claro), otro matiz para el acento, otro color para anotar |
| Tipografía (18 %) | Las familias, con lo que pesa cada una (titular, texto, etiqueta) y su clase: serif, palo seco, mono, manuscrita, de rótulo | Otra clase de letra en el titular; cambiar una serif por otra no mueve el número ni el vídeo |
| Repertorio de piezas (17 %) | Qué piezas de serie y capas se usan y en qué proporción; la forma de las propias (columna centrada, rejilla, trazo, objetos que entran uno a uno, relevo de imágenes); el reparto de material (vídeo, foto, archivo real, tablero, propias) | Rehaz la pieza que repite la idea: esa cifra, contada de otra manera |
| Superficie (15 %) | El mundo: materiales (nombre y texturas), color del suelo y cómo se monta (chinchetas, hilos, atrezo, piezas que caen, rótulo) | Otro material y otro tono, no otra textura parda |
| Movimiento y efectos (12 %) | Con qué efecto entra el texto (un efecto propio cuenta por lo que anima, no por su nombre), cómo se parte (`data-por`, `data-con`, `data-orden`, `data-desde`), los guiones, la cámara del metraje y de las fotos, el catálogo | Dos efectos propios pensados desde el material, o los de serie que nadie ha usado |
| Look de Higgsfield (10 %) | Las palabras de `@look` | Otro medio y otra luz, no solo otra época |
| Transiciones (6 %) | El reparto entre corte, viaje de cámara y transiciones con nombre, y cuáles son | Otra transición de firma, o ninguna |

**Cómo leerlo.** Hasta 0,40 es otro vídeo; de 0,40 a 0,60, aire de familia; de 0,60 para
arriba, se repite. Una copia con solo el título cambiado da 1,00. Entre los vídeos reales
medidos, los pares de vídeos distintos van de 0,15 a 0,47; el más alto (Roma y los tulipanes)
lo es por la paleta (0,75: fondo pardo oscuro, piezas crema y rojo en los dos), y se ve en
las hojas.

**Qué hacer.** Un eje alto se cambia aunque el global salga bajo: es donde el espectador
reconoce el vídeo anterior. Lee `se_repite` (dice qué papel, qué familia, qué pieza), cambia
eso en `@estilo`, `estilo.css`, la pieza o `efectos.js`, vuelve a montar y vuelve a comparar.
Con el global en aire de familia o más, la dirección de arte se rehace antes de producir. Si
el parecido es con una versión anterior del mismo vídeo, `olvidar` la vieja.

**Lo que no ve.** Mide lo escrito, no la imagen: no sabe si dos texturas con otro nombre se
parecen ni si el metraje de Higgsfield salió igual. El número no es el objetivo; bajarlo
cambiando un código de color por el de al lado es hacerse trampas. Decide el espectador: pon la
hoja de este vídeo (`montaje/hojas/c01.jpg`) al lado de la del más parecido y mira si podrían
ser del mismo.

## 3. Registrar, al entregar

```bash
"$PY" "<SKILL_DIR>/scripts/variedad.py" registrar --proyecto "<PROYECTO>"
```

Guarda la huella (con el título y la fecha) en `videos.json`, en la carpeta de la skill del
usuario: es la memoria del siguiente vídeo. Registrar otra vez el mismo proyecto la actualiza.
Hazlo con el vídeo terminado, no con la maqueta: lo que se recuerda es lo que se entregó. Un
vídeo que el usuario descarta se quita con `olvidar`.
