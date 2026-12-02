# La intro: lo que decide si se quedan

La intro es todo lo que va desde el segundo cero hasta la primera cabecera de capítulo: entre
cuarenta y cinco segundos y minuto y cuarto. **Lleva más trabajo que cualquier otro minuto del
vídeo**: se escribe, se compone y se sonoriza aparte, y se mira fotograma a fotograma antes de
tocar nada más. Si la intro no engancha, el resto no se ve.

Lo que sigue es cómo se hace. No es una plantilla: el orden y el oficio son fijos; el aspecto
sale del mundo de cada vídeo, como todo lo demás.

## 1. El orden

1. **El gancho, en los primeros diez o doce segundos.** Lo más asombroso que tenga la
   historia, enseñado y dicho con algo que cualquiera entiende: un objeto, una cifra y una
   comparación («esto es un bulbo de tulipán; por uno como este se llegan a pagar más de cinco
   mil florines: lo que cuesta una buena casa»). Primero la cosa, luego el dato, luego la
   comparación. El lugar y la fecha no abren: entran dentro de la frase o en un rótulo.
2. **La escena**: dónde pasa, en presente y con detalle, a ritmo rápido.
3. **El giro**: lo que nadie sabe allí y el espectador sí va a saber.
4. **Lo que se cuenta y lo que es verdad** (o la pregunta que el vídeo responde).
5. **La promesa**: tres cosas concretas que va a ver, nombradas una a una.
6. **El título.**

**Concreto, nunca pedante.** Cada frase de la intro nombra algo que se puede ver. Fuera las
frases que suenan profundas y no dicen nada («esta es una historia sobre la naturaleza del
valor»), las preguntas retóricas en cadena y los adjetivos de tráiler. Épica es la cifra, el
contraste y el ritmo, no el vocabulario.

Si el vídeo ya está hecho y solo se rehace la intro, se cambia la locución **de ese capítulo y
nada más**, y mejor con el mismo número de tomas que tenía: si cambia, las tomas del resto del
vídeo se renumeran y la siguiente revisión las vuelve a medir (unos minutos; su audio no cambia).
El ejemplo completo de una intro hecha así: `ejemplos/tulipanes/partes/01-intro.txt`.

## 2. La música de la intro es otra

No vale la pista contenida del resto del vídeo. La intro lleva **una pista propia, que arranca
contenida, rompe y tiene una cumbre**, y el montaje se cuadra con ella:

- **Mídela, porque no la oyes.** `compas.py --archivo a.mp3 --archivo b.mp3 …` dibuja la curva
  de energía de cada candidata y da dónde rompe (`rompe`), dónde está su cumbre, sus golpes y
  su tempo. Busca una que empiece baja, suba de golpe diez decibelios o más y sostenga la
  energía hasta una cumbre; `cuerpo` por debajo de 0,3 es casi solo percusión. Con `--json`,
  el detalle segundo a segundo y todos los golpes: de ahí salen las frases de la pista (los
  golpes fuertes van cada cuatro compases).
- **El golpe, justo después de la frase gancho.** Los primeros segundos van casi en silencio
  (la voz, la imagen y una subida de tensión); cuando se acaba de decir la comparación, rompe
  la música y **en pantalla algo golpea**: un mazo, una puerta, un disparo de cámara. Ese plano
  lleva `trans: flash` y sus sonidos (`sfx: mazo | sfx: impacto | sfx: subida-corta -2.15`).
- **La cumbre, en el título.** Entre el golpe y la cumbre la pista tiene un número fijo de
  segundos. El montaje se cuadra con las pausas de la locución (`pausa:` de cada toma) hasta
  que entre el plano del golpe y el del título haya justo eso; si la pista se queda corta o
  larga, se repite o se quita una frase entera de cuatro compases, empalmando en el compás
  (`atrim` + `acrossfade` de 40 ms, un pelo antes del golpe del compás).
- **Se agacha donde se desmiente.** En la frase que da la vuelta a todo («casi nada de eso es
  verdad») la música baja diez decibelios durante dos segundos y vuelve (`musica: baja 0.32
  "la frase" 2.0` en ese plano).
- **Va más alta que el resto**: unos cinco decibelios por encima de la música del vídeo. La
  voz manda igual: la mezcla la agacha sola mientras se habla.
- Al acabar el título la pista se apaga y entra, en fundido, la música del resto.

Todo eso lo hace `banda.py`, con lo que diga el plan:

```
@musica intro=musica/opciones/543.mp3 sube=5           (la pista de la intro; rompe=, frase= y cumbre= si no
                                                        quieres que los mida él)
@musica pista=musica/opciones/597.mp3 desde=c02        (y una por tramo para el resto: desde c02, c05+12, fin; con fin, lo que suena acaba con el vídeo)
V @k02.5 | trans: flash | musica: rompe | sfx: mazo    (rompe al entrar este plano)
T titulo | … | musica: cumbre                          (culmina aquí; sin marca, en el último plano del capítulo 1)
G piezas/galeria.html | … | musica: baja 0.32 "Casi nada de eso es verdad" 2.0
```

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" montar --proyecto "<PROYECTO>"
"$PY" "<SKILL_DIR>/scripts/banda.py" --proyecto "<PROYECTO>" --medir     # cómo la cuadraría, sin escribir nada
"$PY" "<SKILL_DIR>/scripts/banda.py" --proyecto "<PROYECTO>"             # → musica/musica.mp3 y musica.json
```

`banda.py` mide la pista (dónde rompe, cuánto dura una frase, dónde está la cumbre), repite o quita
medias frases y, si queda una diferencia pequeña (hasta un 3 %), la absorbe con el tempo. Si no
cuadra, dice cuántos segundos de pausa poner o quitar en la locución de la intro: se cambia la
`pausa:` de una toma, se vuelve a montar y se vuelve a lanzar. Hay que lanzarlo otra vez cada
vez que cambie la duración de un capítulo. Después del render, `compas.py` sobre el vídeo final
comprueba que rompe y culmina donde debe. Las pistas candidatas se bajan con
`musica.py --generos "cinematic,film-score" --cuantas 8` (o `--ids 543,597`) y se comparan con
`compas.py` antes de elegir.

## 3. La composición

- **Planos de segundo y medio a cuatro segundos**, y dentro de cada uno algo que se mueve.
  **Ninguno de medio segundo**: una ráfaga de planos que no da tiempo a ver marea y no cuenta
  nada. Dinámico es que siempre esté pasando algo, no que se corte más deprisa.
- **Composiciones propias, cada una distinta de la anterior**, con el metraje **en marcha
  dentro** (`<video src="@k02.1">` en una pieza `G`; ver `direccion-de-arte.md`):
  la cifra enorme que sube sobre el plano; la pantalla partida con un signo entre dos cuadros
  (una cosa = otra); la curva que trepa sobre la escena; el plano que se parte en dos cuando
  se dice que algo se rompe; la galería de pruebas reales que la cámara recorre sin cortar y
  al final enseña juntas para tacharlas; el tríptico de lo que viene, que se abre tabla a
  tabla cuando se nombra cada cosa.
- **Que una imagen vuelva.** La cifra que se enseñó subiendo vuelve, sobre el mismo plano,
  para tacharse: el espectador entiende sin que nadie se lo explique.
- **Pruebas reales también aquí**: los cuadros, grabados y documentos de verdad dan peso desde
  el primer minuto.
- **Transiciones, más que en el resto y con motivo**: `flash` en el golpe y en el título,
  `zoom` al mapa, `barrido` al cambiar de bloque. Lo demás, corte seco.
- **El título**, grande y entero en medio segundo: cae con la cumbre, no se va construyendo
  durante tres.

## 4. El sonido

Los sonidos de la intro se ponen a mano en la línea del plano:

```
V @k02.5 | trans: flash | sfx: mazo | sfx: impacto | sfx: subida-corta -2.15 vol=0.8
G piezas/roto.html | … | sfx: impacto-sordo "roto" -0.1
```

`sfx: nombre` suena al entrar el plano; con un número, esos segundos después (negativo: antes);
con una frase entre comillas, cuando el narrador la dice. Los de serie están en `motor/sfx/`;
impactos, subidas y golpes de cine se bajan de Mixkit con `recursos.py sfx --buscar "impact"` y
`--elegir <id> --como impacto` (quedan en `<PROYECTO>/sfx/`). Lo mínimo: una subida que acaba en
el golpe y otra en el título, un impacto en cada uno y un golpe sordo en el giro.

## 5. Comprobarla

1. `plan.py montar` y leer `repaso.md` de la intro: cada texto entra con su palabra y entero
   (ninguna palabra colgada).
2. Un borrador **solo del capítulo 1** (`render.py --sin-render --revision rapida` y
   `npx hyperframes render montaje/hf/c01 --quality draft`), y mirarlo **un fotograma por
   segundo**, y a tamaño real cada composición ya entera (`revision.py piezas --solo c01`: una
   hoja con todas, con su línea del plan) y a medio entrar.
3. La revisión, limpia. Y decirle al usuario lo que no se ha podido comprobar: cómo suena.
