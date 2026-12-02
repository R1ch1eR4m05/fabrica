# Dirección de arte: cada vídeo, su mundo

El motor te da la **mecánica**: una cámara que viaja sin cortar por una superficie con piezas,
planos a pantalla completa, todo anclado a la palabra y con su sonido. El **aspecto** no viene
dado: lo decides tú para cada vídeo, a partir de su tema, y lo decides antes de escribir el
guion técnico.

El tablero de corcho con chinchetas es la respuesta a **una** historia (un estafador de 1925
visto desde el expediente de quien lo investiga). No es el estilo de la casa. Un vídeo sobre
Roma no lleva corcho ni cinta de etiquetar; uno sobre un hackeo no lleva papel. Si al terminar
la maqueta el vídeo se parece a los ejemplos de esta skill, o a otro que ya hiciste para el
mismo usuario, la dirección de arte está sin hacer.

## 1. La biblia visual

**Antes de contestar nada, la carta de variedad** (`references/variedad.md`): dice qué paleta,
qué letra, qué piezas y qué efectos llevaron ya los vídeos anteriores de este usuario, y reparte
tres o cuatro restricciones para este. Lo que sale en «ya visto» no se repite; las cartas se
cumplen o se cambian diciendo por qué, no se ignoran.

Diez líneas de comentario (`//`) al principio de `plan.txt`. Contesta, en este orden:

1. **¿Dónde y cuándo vive la historia?** De ahí sale la **superficie** por la que viaja la
   cámara: un muro de piedra, una mesa de redacción, un fondo marino, una pizarra, una pantalla,
   la arena de un desierto vista desde arriba, una pared de azulejos.
2. **¿En qué soporte viajaba allí la información?** De ahí salen las **piezas**: lápidas e
   inscripciones, tablillas, pergaminos, telegramas, fichas de cartón, diapositivas, ventanas de
   terminal, mensajes de móvil, teletipos de bolsa, radiografías, sellos de correos.
3. **¿Con qué se señala algo en ese mundo?** El **gesto** que sustituye al rotulador rojo: un
   tajo de cincel, lacre, tiza, el cursor que selecciona, un tampón, un subrayado fosforito, un
   alfiler de entomólogo.
4. **La paleta**, sacada de esos materiales: un fondo, una tinta, un acento y, si hace falta,
   un color de alerta. Cuatro colores como mucho.
5. **La tipografía**: una de titular, una de etiqueta y una de texto, de la época o del medio
   (capitales romanas, una gótica de periódico, una monoespaciada, una grotesca de señalética).
   Dos familias; tres si una es la del documento.
6. **El temperamento de la cámara y del corte**: pesada y lenta, nerviosa, de vigilancia.
   Qué transición es la de este vídeo (`fundido` en lo antiguo, `glitch` en lo digital,
   `flash` en lo policial) y si las piezas ya están puestas o caen al llegar.
7. **El look de Higgsfield**: una frase en inglés para `@look` (medio, luz, paleta, lente,
   época) y las texturas que hay que generar (`@textura`).
8. **La música**: dos o tres géneros para `musica.py`.
9. **Las tres a cinco ideas del guion que piden una composición propia**: no «una cifra», sino
   *esa* cifra contada como solo se puede contar en esta historia (las 23 puñaladas como 23
   tajos que se graban uno a uno; doce publicaciones idénticas saltando a la vez).
10. **Cómo se mueve el texto y con qué efectos**: las dos o tres **voces del texto** de este
    vídeo y qué dice cada una (en el de los tulipanes: el rótulo de vitela para el lugar y la
    fecha, la versalita de imprenta para la idea de la frase y la apostilla a pluma para el
    comentario); cómo entra una palabra en este mundo (cala
    como tinta, se talla, se teclea, se revela como una foto), escrito en dos o tres efectos
    propios (`efectos.js`), y de cuatro a siete efectos del catálogo que digan algo del tema,
    la mitad al menos sin usar en vídeos anteriores (la carta los trae en `c_menos_usado`).

Cómo se razona, con temas muy distintos. Son semillas para ver el método, **no una lista de
la que elegir**: dos vídeos sobre el mismo tema tampoco comparten mundo.

| Tema | Superficie | Piezas | Gesto | Tipografía | Higgsfield |
|---|---|---|---|---|---|
| Roma, 44 a. C. | muro de piedra oscura | lápidas de mármol talladas, nichos de bronce | tajos rojos, grietas | capitales romanas | claroscuro de pintura clásica, mármol y bronce |
| Un hackeo de 2020 | rejilla de pantalla forense | ventanas, registros, lecturas de panel | texto que se teclea y se tacha | monoespaciada + grotesca | noche, luz de monitor, ruido digital |
| Una quiebra bancaria | mesa de despacho con fieltro verde | extractos, teletipos, recortes salmón | fosforito y sello «IMPAGADO» | serif de periódico económico | fotografía de prensa de los 2000, flash duro |
| Una expedición polar | lona de tienda y hielo | páginas de diario, placas de cristal, cartas náuticas | lápiz de grafito, manchas de agua | manuscrita de pluma + egipcia | placa fotográfica en blanco y negro, grano grueso |
| Un fármaco que salió mal | mesa de laboratorio de acero | prospectos, radiografías, etiquetas de frasco | rotulador de laboratorio, precinto | helvética clínica | luz fría de quirófano, macro |

## 1 bis. La gramática: dentro del plano siempre pasa algo

El estilo es libre; esto no. Es lo que tienen en común los documentales que retienen (medido
en los canales de referencia: entra algo nuevo cada 0,3-1,5 s y nunca pasan más de 4 s sin un
cambio en pantalla) y lo que más se nota cuando falta: un vídeo puede cortar a buen ritmo y
aun así parecer un pase de diapositivas si dentro de cada plano no ocurre nada.

- **El texto acompaña a la voz.** No aparece entero: entra palabra a palabra cuando se dice
  (`dice:` sobre el metraje, `data-con="voz"` en una pieza), grande y con la palabra clave
  destacada. *Cómo* entra (cala, cae, se recorta, se teclea, se descifra) es de cada vídeo.
- **Nada corta a negro para enseñar un dato.** Un rótulo, una cifra o un documento entran sobre
  lo que se estaba viendo, que sigue debajo, velado y en marcha (`fondo: sigue`).
- **Cada imagen, dentro de un objeto con vida.** Una foto fija a pantalla completa con un
  empuje es el recurso más pobre que hay. Enmárcala, ponle su pie cuando se nombra, señala en
  ella lo que importa, acompáñala del texto que se está diciendo.
- **Los gráficos se construyen con la voz.** La curva se traza, la cifra cuenta, el esquema se
  arma pieza a pieza, la ruta llega cuando se nombra el destino. Nunca aparecen terminados.
- **La prueba real se trata como prueba.** Un cuadro, una portada, un documento o una foto de
  verdad (`references/recursos.md`) valen más que su recreación: van enmarcados, con su pie
  (qué es lo que se ve; de dónde sale va en la descripción, no en pantalla) y con lo
  importante señalado.
- **Cada texto, en el formato de lo que dice.** Un vídeo en el que todos los textos entran
  igual (la misma letra, el mismo tamaño, el mismo sitio) se ve uniforme aunque cada plano
  esté bien. El lugar y la fecha van en un rótulo, abajo en una esquina (`rotulo:`); quién
  es, junto a la persona (`nombre:`); una cifra, grande (`cifra:` o una pieza); la idea de la
  frase, en grande sobre la imagen, unas veces nítida y otras oscurecida (`dice:`); la
  pregunta o el golpe, a pantalla completa (`T dice`, `T golpe`); el comentario al margen,
  con otra letra y en otro sitio (una segunda voz del texto: `dice: … #apunte`). Decide en la
  biblia visual las dos o tres voces del texto de este vídeo y qué dice cada una.
  `plan.py revisar` cuenta los formatos de todo lo que se lee en el vídeo (`formatos_de_texto`:
  capas, piezas, títulos, efectos del catálogo) y avisa si uno solo se lleva más del 40 %.
- **Capas.** Fondo (metraje velado, textura), objeto, texto y anotación. Con una sola capa, el
  plano es una diapositiva.

La revisión de cada render lo mide (`quietud`: cuánto tiempo pasa sin que cambie nada y en qué
plano). No dice cómo diseñar: es la pregunta que hay que hacerse en cada línea del guion
técnico. ¿Qué entra aquí, y cuándo?

## 2. Con qué se construye (de menos a más trabajo)

Usa siempre lo más barato que consiga el efecto.

**a) `@estilo`: colores, materiales y tipografías, sin escribir CSS.** Puedes repetir la línea.

| Clave | Qué cambia |
|---|---|
| `acento`, `fondo`, `tinta` | Color del vídeo, fondo de las cartelas y texto sobre fondo. |
| `papel`, `tinta_papel` | Material claro de las piezas con texto y su tinta. |
| `marca`, `hilo` | Color de las anotaciones (círculos, subrayados, sellos) y de los hilos y rutas. |
| `cinta`, `cinta_tinta` | Etiqueta del pie de las fotos (`transparent` la quita). |
| `foto_borde`, `foto_filtro` | Marco de las fotos y su tratamiento (`"sepia(0.3) contrast(1.06)"`, `"none"`…). |
| `tinte`, `tinte_fuerza`, `etalonaje`, `grano` | Baño de color, corrección y grano sobre todo el vídeo. |
| `f_titular`, `f_etiqueta`, `f_cuerpo`, `f_fino`, `f_doc`, `f_maquina`, `f_mano`, `f_base` | Familias: `f_titular="'Cinzel', serif"`. |

**b) `@look`: una frase tuya en inglés** en vez de `3d` o `cine`. Se antepone a todo lo que
genera Higgsfield, así que describe medio, luz, paleta, lente y época, no un plano concreto:
`@look Cinematic photograph of ancient Rome, dramatic chiaroscuro like a classical oil painting, marble, bronze and deep red cloth, dust in shafts of light`.

**c) `@textura` y `@mundo`: la superficie.** `@textura marmol | honed cream travertine slab
with fine grey veins` genera con Higgsfield (2,5 créditos) una textura sin costuras que se
llama `@textura-marmol`. El tablero la usa de fondo, con el nombre de mundo que quieras:

```
@mundo muro fondo=@textura-marmol chinchetas=no hilos=no atrezo=no
```

Un mundo sin `fondo=` es un lienzo vacío que pintas en `estilo.css` (`.mundo-muro .suelo`).
Opciones: `chinchetas=no`, `hilos=no`, `atrezo=no` (sin papeles de relleno), `piezas=caen`
(aparecen al llegar la cámara), `rotulo="…"` (etiqueta fija arriba). Los mundos `corcho`,
`mesa` y `archivo` existen de serie para cuando de verdad son la respuesta.

**d) Tipografías.** Cualquier familia abierta de Google Fonts:

```bash
"$PY" "<SKILL_DIR>/scripts/fuentes.py" --proyecto "<PROYECTO>" --familia "Cinzel:400,700,900" --familia "IM Fell English:400,400i"
```

Los pesos van separados por comas y una `i` detrás pide la cursiva (`400i`). Pide todos los
pesos y cursivas que uses: lo que no esté pedido sale con otra letra.

Quedan en `<PROYECTO>/fuentes/` y el montaje las carga solas. De serie hay Playfair Display,
Source Serif 4, Cormorant Garamond, Montserrat, JetBrains Mono, Courier Prime, Special Elite
y Caveat.

**e) `<PROYECTO>/estilo.css`: vestir las piezas de serie.** Se aplica encima de todo. Con
30-60 líneas una foto deja de ser una polaroid y un contador deja de ser un cartel. Lo que más
se toca:

| Selector | Qué es |
|---|---|
| `.mundo-<nombre> .suelo`, `.mundo-<nombre> .luz-foco` | La superficie y la luz que cae sobre ella. |
| `.pz-foto .cuerpo`, `.pz-foto .img`, `.pz-foto .pie`, `.pz-foto .apunte` | Marco, imagen, nombre y apunte de una foto. |
| `.pz-papel .papel`, `.pz-recorte .papel`, `.pz-nota .papel` | Documento, recorte y nota. Texto: `.cuerpo-txt`, `.membrete`, `.cabecera`. |
| `.pz-cifra .caja`, `.eti`, `.n`, `.u` | El contador: caja, etiqueta, número (190 px de alto) y unidad. |
| `.pz-texto .tarjeta`, `.maq`, `.maq .raya`, `.luego` | La frase que se teclea, su tachado y la corrección. |
| `.pz-ano .cartela`, `.pz-mapa .papel`, `.sello`, `.marcas path` | Año, mapa, sello y trazo de las anotaciones. |
| `.rotulo .a`, `.rotulo .b`, `.nombre .a`, `.golpe .t`, `.titulo h1`, `.capitulo h2` | Rótulos y cartelas a pantalla completa. |

Dentro valen las variables de `@estilo` (`var(--acento)`, `var(--marca)`, `var(--f-titular)`…)
y las imágenes del proyecto: `background-image: url(@textura-marmol)`.

**f) Ilustraciones: lo figurativo lo pinta Higgsfield, no tú.** El reparto es este:

- **Dibujas tú** (HTML y SVG) lo que es información: gráficos y curvas, mapas, carteles,
  rótulos, cifras, marcos, reglas, flechas, tachaduras.
- **Lo pinta Higgsfield** todo lo que es una figura: una flor, un bulbo, una moneda, un barco,
  un animal, un edificio, un retrato, una mano. Una figura dibujada a mano en SVG queda de
  manual escolar al lado del metraje; no lo hagas ni como adorno.

Cada figura es una línea en la cabecera (2,5 créditos), con el medio que pide el estilo del
vídeo dicho en la propia descripción, y sale aislada sobre un fondo liso para fundirla con la
pieza:

```
@ilustracion bulbo | seventeenth-century Dutch botanical watercolour of a single tulip bulb, fine ink outline and soft washes | forma: 1:1
@ilustracion flor | Dutch botanical watercolour of one white tulip on its stem with two leaves | forma: 3:4
@ilustracion rota | the petals are now streaked with crimson flames | forma: 3:4 | como: flor
@ilustracion oleo | a single tulip painted as a Dutch still-life oil painting, lit from the left | fondo: negro | forma: 3:4
```

- `fondo: blanco` (por defecto) para piezas claras: en la pieza, `<img class="funde-claro"
  src="@ilustracion-bulbo">` y el blanco desaparece sobre el papel, como tinta. `fondo: negro`
  para superficies oscuras, con `class="funde-oscuro"`: desaparece el negro y la figura queda
  encendida sobre el fondo.
- `como: otra` pide **el mismo motivo con un cambio** (la flor ya con llamas, ya marchita): dos
  estados que encajan uno sobre otro para pasar de uno a otro con la narración.
- `forma:` es la proporción de la imagen (`1:1`, `3:4`, `16:9`).
- La animación sigue siendo tuya: que aparezca con su palabra, que una releve a otra, que se
  repita doce veces, que una curva dibujada por ti suba hasta ella.

**g) Efectos propios: `<PROYECTO>/efectos.js`.** El movimiento también es estilo, y es donde
más se parecen entre sí los vídeos hechos sin pensar (todo «aparece» y «sube»). Un efecto es
una función con nombre que recibe las unidades que tiene que animar y el segundo de cada una:

```js
// la letra cala en la vitela como tinta fresca; la palabra clave la subraya una pluma
Doc.efecto("dice", function (c) {
  c.us.forEach(function (u, i) {
    c.tl.fromTo(u, { opacity: 0, filter: "blur(10px)", scale: 1.07 },
      { opacity: 1, filter: "blur(0px)", scale: 1, duration: 0.36, ease: "power2.out" }, c.ts[i]);
  });
});
```

`c` trae `tl` (la línea de tiempo), `us` (las unidades: el elemento, sus palabras, sus letras o
sus renglones), `ts` (el segundo absoluto de cada una: los de la voz, si el texto lleva
`data-con="voz"`), `el`, `dura`, `curva`, `desde`, `fuerza`, `gsap` y `azar`. El archivo se
carga después de los efectos de serie, así que puede **añadir** los suyos (`"tinta"`,
`"cincel"`, `"lectura-de-panel"`) y **sustituir** cualquiera: registrar `"dice"` cambia cómo
entra todo el texto que acompaña a la voz en este vídeo. Dos o tres efectos propios, pensados
desde el material del mundo (¿cómo llega una letra a una lápida, a una pantalla, a un
telegrama?), hacen más por la identidad que diez piezas. Las mismas reglas que un guion de
pieza: todo a `c.tl` con `fromTo`, sin relojes ni azar sin semilla. Y una más: **el estado de
salida de un efecto de entrada esconde el texto entero**. Con opacidad 0 no hay duda; con un
recorte (`clipPath: "inset(arriba derecha abajo izquierda)"`) tiene que cerrar: el lado que
esconde más su contrario suman 100 % o más. `inset(100% -6% -14% -6%)` no cierra: deja a la
vista la franja de debajo de la caja, y el rabo de una «j» se ve desde que empieza el plano;
`inset(120% -6% -14% -6%)` sí. `revision.py lint` lo avisa al leer el archivo («recorte que no
cierra») y la revisión de cada render lo mide en el navegador («se ve un trozo antes de que
entre»).

**Las voces del texto.** `dice: … #apunte` escribe ese texto con otra voz: lleva la clase
`dice-apunte` y entra con el efecto `"dice-apunte"`. El nombre es tuyo (`#apunte`, `#titular`,
`#consola`, `#pintada`) y la voz se define en dos sitios:

```css
/* estilo.css: la apostilla a pluma, en cursiva, abajo a la derecha */
.dice.dice-apunte, .dice.dice-apunte.corto, .dice.dice-apunte.largo { font-family: "IM Fell English", serif; font-style: italic; font-size: 92px; }
.dice.dice-apunte.pos-abajo { left: auto; right: 7.5%; bottom: 11%; transform: none; align-items: flex-end; text-align: right; }
```

```js
// efectos.js: cada palabra se escribe de izquierda a derecha cuando se dice
Doc.efecto("dice-apunte", function (c) {
  c.us.forEach(function (u, i) {
    c.tl.fromTo(u, { clipPath: "inset(-20% 112% -20% -8%)" }, { clipPath: "inset(-20% -12% -20% -8%)", duration: 0.3, ease: "power1.inOut" }, c.ts[i]);
  });
});
```

Dos o tres voces por vídeo, cada una con su papel y su sitio en la pantalla, y siempre el
mismo: la voz grande para la idea, la pequeña para el comentario. Con una sola, todos los
planos con texto se parecen.

**h) El catálogo de HyperFrames.** Más de cuatrocientos efectos y bloques ya hechos y
parametrizables (entradas de texto, subrayados, contadores, anotaciones a mano, rótulos,
fondos, transiciones) que se montan con una línea y se visten con la paleta del vídeo. Cómo
buscarlos y usarlos: `references/catalogo.md`. Úsalos como se usa una biblioteca de sonidos:
para lo que no merece escribirse de cero, y sin repetir los del vídeo anterior.

**i) Piezas propias.** Cuando ninguna pieza de serie cuenta la idea, la escribes tú: un
archivo HTML pequeño en `<PROYECTO>/piezas/`. Hay dos formas de usarlo:

```
O libre piezas/lapida.html | Sesenta | sub: conspiradores | ancho: 1300 | alto: 520
G piezas/republica.html | en: "la República"
```

`O libre` es una pieza más del tablero (la cámara viaja hasta ella); `G`, un gráfico a
pantalla completa. Las dos se anclan como cualquier plano.

## 3. Cómo se escribe una pieza propia

```html
<style>
  .lap { width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 26px; font-family: "Cinzel", serif; }
  .lap .a { font-size: 150px; font-weight: 900; white-space: nowrap; }
  .lap .b { font-size: 56px; font-weight: 700; color: var(--marca); white-space: nowrap; }
</style>
<div class="lap lapida">
  <div class="a" data-cuando="{{1}}" data-efecto="aparece">{{1}}</div>
  <div class="b" data-cuando="{{sub|}}" data-efecto="sube">{{sub|}}</div>
</div>
```

- **Es un fragmento**: su `<style>`, un elemento raíz y, si hace falta, un guion. El CSS es
  global: pon a todas tus clases un prefijo propio de la pieza.
- **Tamaño.** En `O libre`, el de `ancho:` y `alto:` (en píxeles; la pantalla mide 1920 × 1080
  y la cámara encuadra la pieza casi entera: entre 1100 y 1600 de ancho). En `G`, la pantalla
  completa: una raíz con `position: absolute; inset: 0`. Texto que se lee, de 44 px para
  arriba; el protagonista, de 90 a 250.
- **Plantillas.** `{{1}}`, `{{2}}`… son los textos sin nombre de la línea, por orden;
  `{{clave}}`, los que llevan nombre (`sub: …`, `fecha: …`; cualquier palabra que no sea de las
  de control: `en`, `peso`, `trans`, `mov`, `zoom`, `ancho`, `alto`, `inclina`, `id`, `fondo`,
  `foco`, `dur`, `sitio`, `texto_en`). `{{clave|por defecto}}` no obliga a pasarlo, y `{{clave|}}` lo deja
  vacío: un elemento con `data-cuando` que se queda vacío ni se anima ni ocupa sitio. Valen en
  cualquier parte del archivo: en el texto, en un atributo (`src="@ilustracion-{{flor}}"`), en
  el CSS o en el guion (`T("{{dicho}}")`). **Solo cuentan como texto en pantalla** (para el
  tope de lectura y para colocar el plano) los que la plantilla enseña como texto; los que solo
  hacen de ancla o de ajuste, no. Una plantilla bien hecha se usa muchas veces con una línea
  cada una: es lo que hace que un estilo propio no cueste tokens. **Los ajustes de cada uso
  (un tamaño de letra, una proporción) no van dentro del `<style>`**: el CSS es global y, si la
  plantilla se usa dos veces en un capítulo, el último valor pisa al primero. Pásalos como
  variables en el elemento raíz (`<div class="tas" style="--cuerpo: {{cuerpo|150}}px">`) y
  úsalos con `var(--cuerpo)`. `plan.py revisar` avisa cuando se cuela uno.
- **Cuándo aparece cada cosa.** `data-cuando="frase de la narración"` lo ata a esa palabra de
  la toma (si no la encuentra, entra escalonado). El texto que no lleva `data-cuando` no se
  queda a la vista antes de tiempo: entra cuando se dice el texto de la pieza; con `data-fijo`
  está desde que la pieza llega (un marco, un membrete).
- **Con la voz, palabra a palabra.** `data-con="voz"` en un texto que repite al narrador hace
  que cada palabra entre en el segundo en que se dice (el montaje casa palabra con palabra; las
  cifras, como se dicen). `data-por="palabra"`, `"letra"` o `"linea"` dice en qué unidades se
  parte el texto para animarlo (con o sin voz).
- **Cómo aparece: `data-efecto`.** Es el nombre de un efecto. Los de serie, que se combinan con
  las unidades y con sus ajustes: `aparece`, `sube`, `baja`, `izq`, `der`, `escala`, `enfoca`
  (de borroso a nítido), `recorta` (se descubre por una máscara), `gira`, `voltea`, `golpe` (cae
  de golpe), `crece` y `alza` (una raya o una barra que se extiende), `dibuja` (un trazo SVG),
  `escribe` (se teclea), `descifra` (las letras bailan hasta dar con la suya), `cuenta` (un
  número que sube hasta su valor: `5.000 florines`, `3,5 %`), `barre` (un rotulador pasa por
  detrás) y `dice` (el del texto que acompaña a la voz). Ajustes: `data-dura="1.2"` (segundos),
  `data-paso="0.06"` (entre unidad y unidad), `data-orden` (`inverso`, `centro`, `bordes`, `azar`),
  `data-desde` (de dónde: `izq`, `abajo`, `centro`; o desde qué valor: una escala, un giro, el
  número del que parte la cuenta), `data-fuerza` (cuánto: píxeles de recorrido o de desenfoque)
  y `data-curva` (una curva de GSAP: `power3.out`, `back.out(1.7)`, `elastic.out(1,0.5)`).
  Lo que tiene que irse antes de que acabe el plano: `data-sale="frase"` (o `"fin"`) y
  `data-salida="sube"`. Cuatro unidades, veinte verbos y sus ajustes dan miles de entradas
  distintas: no uses `aparece` por defecto; elige cómo se mueve *este* vídeo.
- **Efectos de este vídeo.** Si ninguno cuenta lo que quieres, escríbelo (apartado g) y úsalo
  por su nombre: `data-efecto="tinta"`.
- **Animación a medida**: un `<script type="text/x-doc">` dentro del fragmento. Recibe `tl`
  (la línea de tiempo: añade ahí tus movimientos con tiempos absolutos), `raiz` (tu fragmento),
  `t0` y `d` (cuándo entra y cuánto dura), `T("frase")` (el segundo en que se dice esa frase),
  `P("texto")` (los segundos de cada palabra de un texto que lleva `data-con="voz"`), `gsap` y
  `Doc` (`Doc.partir(el, "letra")`, `Doc.animar(el, t)`, `Doc.azar("clave")`). Puedes crear
  elementos. Nada de relojes, `Math.random()` ni red: el resultado tiene que ser el mismo cada
  vez que se renderiza; para variar, `Doc.azar("clave")` devuelve una función que da siempre
  la misma serie de números para la misma clave. Cada movimiento, con su estado de salida y
  de llegada (`tl.fromTo`), para que un fotograma no dependa de los anteriores.
- **Como objeto sobre el metraje.** `G piezas/tasa.html | … | ancho: 1500 | alto: 640 | fondo:
  sigue` pone la pieza como una tarjeta centrada (llega, no está ya ahí) sobre el plano anterior,
  que sigue debajo velado. Sin `ancho:` y `alto:`, la pieza ocupa la pantalla.
- **Vídeo en marcha dentro de la pieza** (solo en `G`): `<video src="@k02.1"></video>` pone ese
  plano de vídeo corriendo dentro de la caja en la que esté. Dale a la caja `position`, medidas y
  `overflow: hidden`: el vídeo la llena. Corre mientras dura el plano, a su ritmo si da de sí y
  más despacio si no (por debajo de la mitad se queda quieto, y `plan.py` lo avisa). Con
  `data-arranca="frase de la narración"` arranca cuando se dice esa frase (un panel que se abre
  más tarde) y con `data-hasta="frase"` se acaba ahí (para relevarlo con otro vídeo puesto
  encima, en la misma caja). Con varios se hacen las composiciones que más lucen: la pantalla
  partida con un signo entre dos cuadros, el tríptico que se abre tabla a tabla, el plano que
  se parte en dos (el mismo vídeo dos veces, cada mitad con su `clip-path`), la cifra enorme
  sobre el plano a pantalla completa. El etalonaje del vídeo: `filter: var(--etalonaje)` en el
  `<video>`. No pongas a tus clases los nombres que usa el montaje para partir el texto (`.u`,
  `.l`) ni los de las piezas de serie (`.pre`, `.sub`, `.n`, `.pie`): ponles el prefijo de la pieza.
- **Imágenes del proyecto**: `url(@textura-marmol)`, `src="@ilustracion-bulbo"`, `src="@k03.2"`,
  `src="@lugar-foro"`. Las figuras, siempre así: nunca dibujadas a mano (apartado f).
- **Antes de producir**, lo que aún no existe (texturas, ilustraciones, fondos) se ve vacío en
  la maqueta, y `revisar` lo avisa hasta que se genere. Da a cada superficie un color de
  reserva (`background-color`) para que la maqueta se pueda juzgar igual.
- Sin `<br>`; cada renglón, su elemento.
- **Trampas que ya han roto piezas** (todas pasaron en el documental largo de los tulipanes):
  - `span + span` (o cualquier selector de `span`) coge también cada palabra que el montaje
    parte para animarla: da clase a cada renglón y selecciona por clase.
  - `mix-blend-mode` no funde si entre la imagen y su fondo hay un elemento con `transform` (los
    efectos de entrada ponen uno): imagen y fondo, en el mismo grupo, sin nada movido entre ellos.
  - Un efecto con filtro (`tinta`, `enfoca`) en el **padre** de una `<img class="funde-claro">`
    rompe la fusión y sale el blanco: el efecto va en la imagen, no en su caja.
  - Rejillas, trípticos y galerías: con medidas fijas en píxeles, no con `flex`/`grid` que se
    reparten según el texto (una palabra larga descoloca toda la composición).
  - Un recorte que desvela (`clip-path: inset()`) tiene que tapar entero en su estado de
    partida, contando el texto más ancho y la sombra: si no, asoma un trozo (el rabo de una «j»)
    antes de entrar. `revision.py lint` y la revisión del render («asoma») lo avisan.
  - Lo que sale antes de que acabe el plano, con su estado de salida escondido de verdad
    (`autoAlpha: 0`, no solo opacidad a medias), o se queda un fantasma en el último fotograma.
- **Marcas y logotipos**: no se dibujan a mano ni se inventan. Si la historia nombra una marca,
  su logo real se baja con `recursos.py logo` (`references/recursos.md`; uso informativo) y se
  trata como una prueba más: `src="@archivo/logos/banesto"`. La interfaz de un producto (una
  red social, la web de un banco) se dibuja genérica, con su logo real al lado si hace falta
  decir cuál es.

Las piezas de `ejemplos/` muestran el mecanismo completo (plantilla, anclas, guion, textura).

## 4. Lo que no se negocia, sea cual sea el estilo

- **Lo que se lee repite lo que se oye** y entra con la palabra. Un texto que el narrador no
  dice no va en pantalla. `plan.py revisar` avisa de las dos cosas.
- **Una idea por pantalla** y tiempo para leerla: unas 3 palabras más 2,6 por segundo.
- **Contraste**: el texto se lee a la primera en un móvil. Pieza clara sobre superficie
  oscura o al revés; nunca crema sobre crema.
- **Un mundo por vídeo.** Puede cambiar de `@mundo` un capítulo si la historia cambia de lugar
  o de época, pero la paleta y las tipografías se mantienen.
- **El mundo acompaña al metraje, no lo sustituye.** El tablero y las piezas explican; lo que
  pasa se ve en vídeo (del 40 al 55 % del tiempo). Un estilo muy trabajado no es excusa para
  un vídeo de gráficos.
- **Nada roto.** Un diseño libre puede salir con una cifra a la que su caja le come un lado, un
  texto que no cabe en su pieza o un rótulo que la cámara deja fuera de cuadro. No hay una
  regla que lo impida, porque acotaría lo que puedes diseñar: lo que hay es una **revisión
  automática en cada render** que lo mide y te dice la línea, el texto y cuántos píxeles se
  pierden. Cuando avisa, lo arreglas (letra más pequeña, pieza más ancha con `ancho:`, texto
  más corto, otro `zoom:`) y vuelves a montar. Si algo sale de cuadro **a propósito** (una
  palabra gigante que sangra por el borde), márcalo en su HTML con `data-sangra` y deja de avisar.
- **Las figuras, de Higgsfield; la información, tuya** (apartado f). Un gráfico, un mapa o un
  cartel no se generan; una flor, una moneda o un retrato no se dibujan a mano.
- **Presupuesto**: un `estilo.css` de 30-60 líneas, de 3 a 6 plantillas de menos de 40 líneas
  y de 2 a 4 composiciones únicas para los momentos grandes. El resto del vídeo son líneas de
  `plan.txt`. Escribe cada archivo una vez; para corregir, cambia la línea que falla.

## 5. Comprobarlo antes de gastar

Todo lo anterior es gratis salvo las texturas. Antes de producir, monta en borrador el primer
capítulo con sus cartelas grises y mira la hoja (`montaje/hojas/c01.jpg`):

1. Sin leer ningún texto, ¿se sabe de qué época y de qué mundo va el vídeo?
2. ¿Podría ser la hoja de otro vídeo distinto? Si la respuesta es sí, falta carácter.
3. ¿Hay tres texturas de pieza distintas como mucho, y todas del mismo mundo?
4. ¿Se lee todo en la miniatura de la hoja?
5. ¿Se parece a un vídeo anterior? `variedad.py comparar --proyecto "<PROYECTO>"` lo mide eje
   por eje (`references/variedad.md`): un eje por encima de 0,60 se cambia antes de producir,
   y la hoja de este vídeo se pone al lado de la del más parecido.

Enséñale al usuario dos o tres fotogramas de esa maqueta junto con la escaleta: el estilo se
aprueba a la vez que el guion, antes de gastar créditos.

## Tres casos resueltos

En `ejemplos/roma/` y `ejemplos/hackeo/` están el `plan.txt`, el `estilo.css` y las piezas de
dos muestras de 20 segundos hechas con este mismo motor. Están para que veas **cómo se
escribe**, y que el mismo motor da dos mundos que no se parecen en nada.

En `ejemplos/tulipanes/` está **un documental entero**: «La fiebre de los tulipanes», 12 minutos
y medio, 8 capítulos, 71 tomas, 41 clips de vídeo, 25 pruebas reales de Commons. Es el plan
escrito por partes (`partes/`), con su biblia visual en la cabecera, la banda sonora (`@musica`:
una pista épica para la intro, que rompe en el mazo y culmina en el título, y otras cuatro por
tramos), la intro trabajada aparte (`partes/01-intro.txt`: gancho en doce segundos, golpe,
composiciones con vídeo vivo, título en la cumbre), 24 piezas propias (la cifra que sube sobre el
plano, `vivo.html`; la pantalla partida con un igual, `igual.html`; el plano que se parte en dos,
`roto.html`; la galería de cuadros reales que se tachan, `galeria.html`; el tríptico de lo que
viene, `triptico.html`; la cita, la lámina, el contrato, la curva, el calendario…), su
`estilo.css` y sus efectos de letra (`efectos.js`). Míralo para ver **el oficio a la escala de
un vídeo largo**: cuánto pasa en cada plano, cómo se alternan metraje, pruebas y gráficos, cómo
varían los formatos del texto, cómo se usa una pieza muchas veces con una línea. No se puede
montar tal cual (sus clips e imágenes son de su proyecto), y no se copia su mundo.

No reutilices las piezas, los colores ni las tipografías de ningún ejemplo: el siguiente vídeo
es otro mundo.
