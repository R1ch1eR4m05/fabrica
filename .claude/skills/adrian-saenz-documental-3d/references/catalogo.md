# El catálogo: 448 efectos que no hay que escribir

HyperFrames trae un registro con 238 componentes y 210 bloques: texto palabra a palabra,
rotulador que rodea, contadores, gráficas, redes de nodos, tercios inferiores, anotaciones a
mano, fondos. Aquí no hay lista: **se busca**, antes de escribir una pieza propia para el efecto.

## 1. Buscar, mirar, traer

```bash
"$PY" "<SKILL_DIR>/scripts/registro.py" buscar "rodear una palabra a mano" --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/registro.py" ver marker-highlight
"$PY" "<SKILL_DIR>/scripts/registro.py" traer marker-highlight count-up --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/registro.py" familias
```

- `buscar` entiende castellano (subrayar, contador, mapa, máquina de escribir, tachar, tercio
  inferior, flecha, círculo, gráfica…) e inglés. Describe **lo que hace el efecto**, no su
  nombre. Filtros: `--clase plantilla`, `--tipo componente|bloque`, `--etiqueta lower-third`,
  `--n 20`. La primera vez tarda unos 20 s (lee el registro). Cada resultado trae su `clase`, su
  `seguridad`, si va `sobre_metraje`, sus `variables` y, si otro vídeo ya lo usó, `ya_usado_en`.
- `ver` da las variables (valor de fábrica y opciones), la duración, lo que necesita y la línea
  de `plan.txt` ya escrita (`en_el_plan`).
- `traer` lo instala en `<PROYECTO>/hf/` con sus fuentes y bibliotecas (hace falta red) y lo
  apunta como usado por este vídeo. El montaje lo lleva a cada capítulo.

| `clase` | Qué es | Cómo se usa |
|---|---|---|
| `plantilla` (140) | Pieza con variables y colores por tokens; llena la caja que le des. | `H` o `hf:` con sus variables. |
| `composicion` (237) | Escena de 1920 × 1080 con su contenido dentro. | Con variables, igual que una plantilla; sin ellas, tal cual y cambiando sus textos (`cambia:`). |
| `recorte` (71) | Un trozo de CSS y JS, sin línea de tiempo propia. | Dentro de una pieza propia (apartado 3c). |

## 2. Que no haya dos vídeos iguales

- **De 4 a 7 efectos por vídeo**, elegidos en la biblia visual porque dicen algo del tema (un
  rotulador en un vídeo de prensa, un descifrado en uno de hackeo), no porque «queden bien».
- **Al menos la mitad, nuevos**: lo que trae `ya_usado_en` baja en la lista; cógelo solo si es
  la respuesta a este tema. `registro.py usados` enseña qué llevó cada vídeo anterior.
- **Un efecto, un papel**: dentro del vídeo, el mismo componente para lo mismo (todas las
  cifras, todos los nombres): eso es estilo. Lo que no se repite de un vídeo a otro es la
  combinación. Y el catálogo no sustituye a las piezas propias: convive con ellas.

## 3. En el guion técnico

**a) A pantalla completa: `H`**

```
H per-word-rise | text: La fiebre de los tulipanes | cues: voz | fondo: sigue
H count-up | start: 0 | end: 5000 | suffix: " florines" | en: "cinco mil"
H chart-story | type: bars | data: 40, 200, 1200, 5000 | labels: 1634, 1635, 1636, 1637 | unit: " fl." | emphasize: 3
```

Detrás de `H`, el nombre del elemento; después, sus variables tal como las da `ver` (en inglés,
con sus mayúsculas) y los campos de cualquier plano (`en:`, `peso:`, `trans:`, `texto_en:`).
`fondo: sigue` deja debajo el plano anterior, velado; `fondo: @imagen`, una imagen desenfocada;
sin `fondo:`, el color de fondo del vídeo. Las comillas guardan los espacios (`" florines"`).

**b) Sobre el metraje: `hf:`**

```
V calle/clusius | slow push-in on the botanist | hf: vox-annotate ; text: Un bulbo valía una casa ; keyword: una casa ; note: 5.000 florines ; style: circle ; caja: 160,600,1600,400
V taberna | wide of the auction | rotulo: Haarlem / 1637 | hf: chart-story ; type: bars ; data: 40, 200, 1200, 5000 ; labels: 1634, 1635, 1636, 1637 ; caja: 860,150,980,780 ; velo
```

`hf:` es **un solo campo** de un plano `V`, `F` o `A`: el nombre del elemento y, separadas por
` ; ` (punto y coma entre espacios), sus variables y sus ajustes (`en: "frase"`, `dura: 3`,
`caja:`, `cambia:`, `velo`). Otro `hf:` en la misma línea abre una segunda capa. Entra cuando se
dice su texto, como un `rotulo:` (o donde diga `en:`), y dura hasta el corte.

**c) Dentro de una pieza propia** (`G`, `O libre`): un `recorte` no se monta, se **adapta**: se
pega su `<style>` en la pieza y su guion en el `<script type="text/x-doc">`, y se anima con `tl`
(lo explica la cabecera de su archivo). Montar una plantilla dentro de una pieza todavía no
está hecho: úsala como plano `H` con `caja:` o como capa `hf:`.

**Lo que valen los campos**

| Campo | Qué hace |
|---|---|
| `cues: voz` | Cada palabra de `text` entra cuando el narrador la dice. Sin `cues`, a su ritmo de fábrica. (En los elementos de lista, como `nodes` o `items`, los `cues` se escriben a mano, en segundos desde que entra.) |
| `draw_at: "frase"` | Cualquier variable de tiempo (`draw_at`, `open_at`, `swap_at`, `sweep_at`…) admite una frase de la toma: se cambia por su segundo. También vale un número de segundos desde que entra. Si el elemento tiene palabra clave (`keyword`, `emphasis_word`) y no se le da `draw_at`, se marca cuando el narrador la dice. |
| `accent: acento` | `acento`, `resalte` o `marca`: el color del vídeo que usa (equivalen a `green`, `blue` y `violet`). |
| `exit: fade` | `none` (aguanta hasta el corte, lo normal), `fade` o `up`. |
| `caja: x,y,ancho,alto` | En píxeles sobre 1920 × 1080. Sin `caja`, toda la pantalla. La letra se ajusta a la caja. |
| `cambia: Dr. Maya Chen => Carolus Clusius` | En elementos de contenido fijo: cambia un texto de fábrica (`ver` los da en `textos_fijos`), un color (`#46e5b7 => var(--acento)`) o una tipografía. Se repite las veces que haga falta. |
| `dura: 3` · `velo` | Solo en `hf:`: segundos que se queda, y oscurecer el metraje debajo. |

- **El texto repite al narrador**, como todo: el plano se coloca donde se dice. **Y es corto**:
  las plantillas ajustan la letra al largo y, con más de unos 28 caracteres, se queda pequeña.
- **Las listas van separadas por comas** (`data`, `labels`, `nodes`): un elemento no lleva comas.
- `count-up` escribe los miles a la inglesa (`5,000`): con punto, el plano `D` o `number-wheel`.

## 4. Cómo se visten

No hay que hacer nada: cada montaje recibe la paleta y las tipografías de `@estilo`.

| Token del registro | Sale de | | Token del registro | Sale de |
|---|---|---|---|---|
| `--fg` (texto) | `tinta` | | `--font-display` | `f_titular` |
| `--bg` (fondo y texto calado) | `fondo` | | `--font-body` | `f_cuerpo` |
| `--brand` (`accent: acento`) | `acento` | | `--font-mono` | `f_etiqueta` |
| `--accent` (`accent: resalte`) | `resalte` | | `--muted`, `--border` | `tenue`, `frontera` |
| `--accent-2` (`accent: marca`) | `marca` | | `--hw-ink`, `--hw-accent`, `--hw-font-print` | `tinta`, `acento`, `f_mano` |

Para cambiar uno en este vídeo, en `estilo.css` y **con `!important`** (sin él no manda):

```css
.hf, .hf > [data-hf-inner-root] { --accent: #3fa7d6 !important; --font-display: "Cinzel", serif !important; }
```

Las `composicion` sin variables (`lt-*`, `hw-*`) llevan color y letra dentro: se visten con `cambia:`.

## 5. Tiempo

- Todo cuenta **desde que el elemento entra**: `cues`, `draw_at` y los demás son segundos desde
  su arranque, no desde el del capítulo. Con `voz` y con frases no hay que calcularlos.
- Una `plantilla` dura lo que su plano: entrada y salida fijas, y lo de en medio se estira. Si
  el plano es más corto que su entrada (de 1,5 a 3,3 s según cuál), se comprime.
- Una `composicion` dura lo que trae de fábrica (`ver` → `duracion`): si el plano dura más,
  desaparece al acabar; si dura menos, se corta a medias. Dale al plano esa duración.

## 6. Qué es seguro y qué hay que probar

| `seguridad` | Qué entra | Qué hacer |
|---|---|---|
| `segura` (73) | Plantillas de texto (`per-word-rise`, `marker-highlight`, `headline-slam`, `scramble-reveal`, `typed-prompt`, `kinetic-type-swap`), de cifras y gráficas (`count-up`, `chart-story`, `decline-chart`, `conic-progress-ring`), de nodos (`constellation-hub`, `radial-surround`, `grid-card-assemble`), cartelas y fondos de plantilla (`aurora-drift`, `grain-field`). | Usarlas. Mirar el encuadre en la hoja, como todo. |
| `probar` (280) | Contenido fijo (`lt-*`, `hw-*`, `data-chart`, los mapas de D3, que además bajan un guion de internet), bloques con variables, recortes, plantillas con decorado propio y todo lo que lleva ranuras. | Una instantánea antes de montar el vídeo entero. |
| `frágil` (95) | Sombreadores WebGPU y WebGL (casi todos los fondos de bloque, cristal líquido, 3D), `html-in-canvas`, formatos verticales. | Solo si el ordenador tiene tarjeta gráfica y la instantánea sale bien. Si no, un fondo de plantilla o una `@textura`. |

**Transiciones.** Las de sombreador (`glitch`, `light-leak`, `whip-pan`, `cinematic-zoom` y las
galerías `transitions-*`) no sirven: funcionan entre escenas de HyperFrames, y un capítulo es
una sola. Las de ranuras (`iris-reveal`, `whip-pan-cut`, `morph-swap`, `torn-paper-rip`…) llevan
las dos escenas dentro de su archivo y no se piden desde `plan.txt`: usa las del motor
(`trans:`). Los `showcase` (62) son vídeos de muestra enteros, en inglés: para mirar, no para montar.

- **La revisión mira dentro de cada montaje** (con el runtime de verdad, en dos instantes) y
  avisa si un trazo cruza un texto que no es el suyo (se lee tachado), si dos textos se pisan,
  si uno se sale de la pantalla o de su `caja:` y si a uno **le come un trozo una caja de dentro
  del propio elemento** (el rótulo que no cabe en su nodo, en su píldora o en su barra: «no cabe
  en su caja y sale recortado»). Se arregla en la línea del plan: texto o nota
  más cortos, la palabra clave en otro sitio de la frase, otro `style:`, sin nota (`note:`
  vacío), una `caja:` más ancha. En un elemento del catálogo no hay marca de «a propósito».
- **Los rótulos de nodos, etiquetas y barras son cortos**: las cajas de un elemento del catálogo
  tienen el tamaño de fábrica y no crecen con el texto. `constellation-hub` recorta el rótulo
  central a partir de unas 12 letras («Comerciantes y artesanos» salió cortado por los dos lados)
  y sus conectores acaban dentro de las etiquetas de alrededor; `beat-timeline` no llegó a
  dibujarse dentro de un capítulo. Cuando un esquema así es de este vídeo, sale mejor y más
  seguro como pieza propia (unas etiquetas de vitela y tres trazos que acaban antes de la letra).
- **`vox-annotate`**: la nota sale a la derecha de la palabra clave, así que con la clave al
  final del renglón se sale de la pantalla, y una `caja:` más estrecha la recorta: pon la clave
  en la primera mitad de la frase o deja la nota vacía. (El puente corrige de paso dos fallos de
  fábrica, en `AJUSTES` de `hf.py`: la nota se alineaba por la derecha y el conector acababa
  encima, y el círculo de `style: circle` mordía la letra de las palabras de al lado. Cuando
  veas un fallo así en otro elemento, se arregla ahí, con una línea, para todos los vídeos.)
- **Lo que la revisión no ve**: formas rellenas, bordes de cajas, `<canvas>`, y lo que solo
  ocurre a media animación. Con `--revision rapida` no entra en los montajes.
- **Un elemento sin traer** detiene el montaje con un aviso: `traer` va antes de `plan.py montar`.
- **Sin red**, `traer` no instala; lo ya traído sigue funcionando.

## 7. Mirarlo, a tamaño real

Cada render deja una foto a tamaño real de cada plano `H` y de cada capa `hf:` ya dibujados, en
`montaje/revision/hf-<plano>-h.png` (o `-kN.png`); `revision.montajes` las lista con su línea.
**Ábrelas antes de enseñar el vídeo**: en la hoja de miniaturas no se ve una nota tachada por
su conector ni un texto que roza a otro.

Y antes de renderizar, una instantánea de los segundos que interesan (de 10 a 30 s, según
cuántos pidas); en su `contact-sheet.jpg`: ¿se lee a la primera?, ¿cabe?, ¿es de este vídeo o
podría ser de cualquiera?

```bash
HYPERFRAMES_NO_TELEMETRY=1 HYPERFRAMES_SKIP_SKILLS=1 DO_NOT_TRACK=1 npx --yes hyperframes@0.9.56 snapshot \
  "<PROYECTO>/montaje/hf/c01" --at 12.9,17.5 --no-end --output "<PROYECTO>/montaje/revision/hf"
```
