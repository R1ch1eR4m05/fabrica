# Investigar y escribir el guion

El guion es lo que retiene; el montaje solo lo sirve. Esta es la forma de contar de los canales
de documental que mejor funcionan (medida en vídeos de Fern de 15 minutos: unas 160 palabras por
minuto en inglés, 2.250-2.500 palabras, entre tres y cinco capítulos).

## 1. De qué partes

Casi siempre llega una sola cosa: una idea en una frase o un enlace pegado sin más. Con eso
basta para empezar; lo demás se decide con criterio (`SKILL.md`, paso 2).

| Te dan | Qué haces |
|---|---|
| Un **vídeo de referencia** (YouTube, TikTok, Instagram, X… cualquier enlace de vídeo) | `referencia.py --mirar` te da su transcripción (o la saca con el transcriptor si no tiene subtítulos), su ritmo de montaje (cortes por minuto en la intro y en el resto, plano medio) y hojas de fotogramas (la intro, uno cada 3 s; el resto, uno cada 30). **Míralas**: es la única forma de saber cómo se ve. Saca su **esqueleto**: qué promete en el primer minuto, en cuántas partes lo divide, qué pregunta deja abierta en cada una, cómo cierra; y su **listón**: el ritmo de cortes que hay que igualar o superar, cómo entra el texto, qué materiales usa. Cuenta **otra historia** con ese esqueleto, o la misma con tus palabras, tus datos comprobados y tu ángulo. No copies frases, ni el orden exacto de sus ejemplos, ni su estilo: el mundo visual sale del tema. Si el usuario dice «como este» y el vídeo es de otro tema, lo que pide es la forma (el ritmo, el tipo de historia, el acabado), no el tema. |
| Un **artículo**, una noticia, una página de Wikipedia, un PDF o un estudio | Es una fuente, no el guion. Léelo entero (si una web no deja leerla, busca otra copia u otra fuente), saca los hechos, busca una segunda fuente para los que sostienen la historia y encuentra lo que no cuenta: la historia suele estar en lo que pasó antes o después de lo que narra. |
| Un **hilo de X o de Reddit**, un post, un comentario, un tuit | Es una pista, casi nunca una fuente: lo que dice se comprueba fuera (prensa, documentos, libros). Si no se puede comprobar, no entra o entra como «se dice que…», atribuido. |
| Un **podcast** o una charla | `referencia.py --mirar` también baja el audio de los sitios de yt-dlp y lo transcribe (con el transcriptor instalado). Igual que un artículo: fuente de hechos y de ángulos, que se comprueban. |
| Un **producto, una empresa o una persona** (su web, su perfil) | La historia no es la web: busca qué le pasó (su origen, su crisis, su giro) en prensa y documentos. De una persona viva, solo hechos con fuente sólida. |
| Una **idea o un tema** | Investiga primero. Propón dos o tres **ángulos** (la pregunta que el vídeo responde) y elige el que tenga una anomalía: algo que no debería haber pasado y pasó. Si el usuario no está para elegir, elige tú el de la anomalía más fuerte y díselo en una línea. |
| Un **guion suyo** | Respétalo. Solo lo partes en tomas, señalas los datos que no has podido comprobar y propones el gancho si no lo tiene. |

## 2. La ficha de hechos (`investigacion.md`)

La escribe quien lee la web (mejor un subagente) y es lo único de la investigación que entra en
tu contexto. Corta y con enlaces:

```
# <tema> — ficha de hechos
## En una frase
## Cronología          fecha · qué pasó · fuente
## Personas            nombre · quién es · vivo o muerto · rasgos físicos conocidos
## Cifras              dato · valor · fuente (y año del dato)
## Lugares             nombre · latitud, longitud · qué pasó allí
## Citas literales     "texto exacto" · quién · dónde y cuándo se publicó
## Lo que no está claro  versiones que se contradicen, lo que no se pudo confirmar
## Fuentes             lista numerada de enlaces
```

- **Dos fuentes independientes** para cada dato del que dependa la historia. Con una sola, el
  guion lo dice ("según…").
- Las **coordenadas** de cada lugar van aquí: después son los pines de los mapas.
- Lo dudoso no se tira: "lo que no está claro" suele ser el mejor material del cierre.

## 3. La escaleta

Para 10-20 minutos (ajusta los tiempos en proporción):

| Parte | Tiempo | Qué hace |
|---|---|---|
| **Gancho en frío** | 0:00-0:30 | Entra sin saludar. O un hecho rotundo llevado al extremo con ejemplos concretos y, de golpe, la excepción; o una escena en presente que se corta en lo mejor. Acaba en la **pregunta** del vídeo. |
| **Promesa** | 0:30-1:00 | "Esta es la historia de…" y tres o cuatro ingredientes concretos y raros que van a salir (un dictador, una patata, un tigre). Después, el título. |
| **Contexto** | 1:00-3:00 | Cómo empezó y por qué importa. Fechas, cifras y el primer personaje con nombre. |
| **Capítulos** (3-5) | 2-4 min cada uno | Si la respuesta tiene partes, **numéralas** ("La respuesta tiene tres piezas. La primera…"). Cada capítulo: una escena concreta en presente → el mecanismo que explica → un giro o una consecuencia → un **puente** a lo siguiente. |
| **La objeción** | donde toque | La pregunta que se está haciendo quien mira ("Pero entonces, ¿por qué a su competidor sí le funciona?") y su respuesta. |
| **Cierre** | último minuto | Qué significa todo esto más allá del caso. Lo que sigue sin saberse. Una última frase corta. |

Cada 60-90 segundos tiene que abrirse algo: una pregunta, un "pero", un dato que no encaja.

## 4. La narración

Se escribe **para el oído**. Quien ve el vídeo no lee el guion: lo oye una vez, a la velocidad
del narrador, y no puede volver atrás. La prueba es **leer cada toma en voz alta**, como se la
contarías a alguien que tienes delante: si tropiezas, si hay que leerla dos veces o si suena a
titular de periódico, está mal escrita aunque sea correcta. Esto pesa más que cualquier número
de palabras.

- **Frases enteras, en el orden en que se habla**: quién, qué hace y después lo demás. «El más
  famoso se llamaba Semper Augustus. Un cronista de la época cuenta que solo existían doce
  bulbos», no «Del más famoso, el Semper Augustus, un cronista cuenta doce bulbos». El
  complemento por delante, el inciso antes del verbo y la frase sin verbo son de texto escrito;
  dichos en voz alta no se entienden.
- **Ni telegrama ni lista de titulares.** «La burbuja fue real. La ruina de un país, no.» queda
  bien en un papel y en la voz suena a frases sueltas. Las palabras de enlace (así que, pero,
  por eso, entonces, y) son las que hacen que una frase salga de la anterior: «Así que la
  burbuja fue real. Lo que nunca existió fue la ruina de todo un país». Corto no es mejor;
  **claro** es mejor. Una frase puede tener seis palabras o veinticinco.
- **Los dos puntos y el punto y coma no se oyen.** «Se firman en tabernas: comercio de viento»
  suena a una sola frase sin sentido. Si lo de detrás es otra idea, es otra frase con su verbo:
  «A aquello lo llamaron el comercio del viento».
- **Un rótulo dicho en voz alta es su propia frase.** «Holanda, 1637.» es un título: va solo,
  con su punto y con aire detrás, y lo que pasa empieza en la frase siguiente.
- **Las pausas se escriben.** Cada frase de una toma se locuta por separado y se une a la
  siguiente con un silencio, así que un punto siempre suena a punto. Entre dos frases hay
  0,45 s; donde tú te pararías más al contarlo (tras un título, antes de un giro, antes de la
  frase que remata) escribe la pausa entre las dos: `Holanda, 1637. [0.6] Un solo bulbo…`.
  La coma es la pausa corta que pone la voz; si necesitas más que una coma, son dos frases.
- **Tomas**: una idea por toma (lo que se ve en una o dos pantallas), con las frases que
  necesite. Cada toma será un audio y debajo irán sus planos. Si una toma mete tres datos
  seguidos, no habrá tiempo de leerlos: pártela.
- **Lo que se va a leer, dicho tal cual**: los nombres, las cifras y las frases que quieras ver
  escritas tienen que sonar en la narración con esas palabras, porque el texto en pantalla
  repite al narrador y entra cuando se dice. Y tiene que entenderse solo: «La primera burbuja
  de la historia» es una etiqueta; «Arruinó» o «comercio de viento» sueltos, no.
- Sujeto y verbo, pronto. Una subordinada como mucho; lo que no cabe en un aliento, en dos frases.
- **Presente para las escenas** ("Es 2022. En Kenia, KFC se queda sin patatas"); pasado para el
  contexto.
- **Todo concreto**: nombres, sitios, objetos, cifras. Cada sustantivo concreto es un plano; una
  frase abstracta no se puede enseñar. "Los costes de mantenimiento eran altos" no se ve; "había
  que repintar 7.300 toneladas de hierro cada siete años" sí.
- **Las cifras, como se dicen**: redondeadas ("casi cuarenta mil"), una por frase, y comparadas
  con algo ("el doble que España").
- **Ritmo de tres**: las enumeraciones de tres elementos se montan solas, un plano por elemento.
- **Humor seco**, poco y sin subrayarlo. Nada de moralejas.
- **Honestidad**: "no hemos podido confirmar", "según su propia versión". Da credibilidad y
  protege de errores.
- **Fuera**: saludos, "en este vídeo vamos a ver", "como ya sabéis", adjetivos de relleno
  (increíble, impactante), preguntas retóricas en cadena, y resúmenes de lo que se acaba de decir.
- **Recreaciones**: lo que no consta (un diálogo, un gesto) se cuenta como reconstrucción o no se
  cuenta. Nunca comillas en algo que nadie dijo.

Longitud: en español, unas 150 palabras por minuto. 10 min ≈ 1.500 palabras; 15 ≈ 2.250; 20 ≈
3.000. Con las primeras tomas de voz generadas, mide el ritmo real (`plan.py revisar`) y ajusta.

## 5. `guion.md`

```
# <Título>
Ángulo: <la pregunta que responde>
Duración: <minutos> · Palabras: <n>

## Gancho
<toma>

<toma>

## 1. <Capítulo>
…
## Fuentes
1. <enlace> — qué dato sale de aquí
```

Una línea en blanco entre tomas. Al usuario le enseñas la **escaleta** (título de cada parte y
una línea de lo que cuenta), el **gancho** escrito entero y las fuentes; el guion completo está
en el archivo para que lo lea y lo cambie.

## 6. Antes de pasar al guion técnico

- ¿Lo has leído entero **en voz alta**, de corrido? Cada frase se entiende sola y sale de la
  anterior; ninguna suena a titular ni a apunte. Las pausas largas están donde tú pararías.
- ¿El primer medio minuto se entiende sin contexto y deja una pregunta?
- ¿Cada capítulo acaba abriendo el siguiente?
- ¿Hay alguna frase que no se pueda enseñar con una imagen, un mapa, una cifra o un documento?
  Reescríbela.
- ¿Todos los datos de la ficha que aparecen llevan fuente? ¿Alguna persona real viva sale
  acusada de algo sin una fuente sólida? Quítalo o atribúyelo.
