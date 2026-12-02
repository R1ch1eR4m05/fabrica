# Ejemplo: el 3D de «Crackas With Attitude»

Una selección del primer documental hecho con la fase 3D: 13 minutos sobre unos adolescentes que entraron en los
correos de la cúpula del espionaje de Estados Unidos. Se rehicieron en 3D 134 planos (unos 9 minutos) sobre un
escritorio de noche visto en macro.

**Es para LEER, no para ejecutar ni para copiar.** Es la respuesta a UNA historia: su mundo (teclados, pantallas,
expedientes) no vale para otra. Y es una selección: faltan la mayoría de los módulos y casi todo el atrezo, así que
estos archivos no funcionan sueltos. Lo que enseñan es el oficio.

| Archivo | Qué enseña |
|---|---|
| `BIBLIA.md` | Una biblia 3D terminada: el mundo, los ambientes, las normas y, sobre todo, las tres órdenes del cliente tal como llegaron (§6, §9, §10) y los fallos que marcó a pantalla completa (§13). La plantilla de `tresd/BIBLIA.md` es esto en blanco |
| `lib/mesa.py` | Un escenario terminado: una superficie y cinco ambientes (`cuarto`, `guarida`, `despacho`, `sumario`, `frio`), cada uno con su luz cálida contra su luz fría y sus puntos de fondo. En la skill ese archivo se llama `escenario.py` y sus funciones `base` y `ambiente_de` |
| `lib/atrezo_extracto.py` | Un extracto del atrezo: cómo se documenta, cómo es un objeto (`movil`: devuelve la raíz y el cristal donde va una imagen) y cómo se viste un plano por capas de profundidad sin pisar la pieza ni el pasillo de la cámara (`vestir`) |
| `lib/p_frase.py` | Una familia que reparte: cada frase del narrador tiene su objeto (`e["idea"]["motivo"]`) y un constructor por motivo. Es como se consigue variedad sin un módulo gigante |
| `lib/tm_pantalla.py` | Un motivo del registro DIGITAL: la frase en la pantalla de un aparato, con su interfaz pintada y la luz que echa |
| `lib/tm_sello.py` | Un motivo del registro OFICIAL: un sello de caucho que cae sobre una hoja y deja la palabra estampada; varias puestas con el mismo objeto |
| `lib/p_cita.py` | Una cita: papel pintado con Pillow, censura y rotulador que entra con la voz |
| `lib/p_capitulo.py` | Un título de capítulo como objeto |
| `lib/p_hoja.py` | Planos de vídeo real pasados a 3D (documentos sobre una mesa), repartidos por `e["params"]["motivo"]` |
| `lib/tipo_rotulo.py` | Texto pintado que entra con la voz, común a varios motivos |
| `ideas.json` | La dirección plano a plano de las frases: el objeto y la puesta de cada una |
| `extras.json` | Veinte planos de vídeo real rehechos en 3D tras la auditoría: qué tenía que contar cada uno y qué estaba mal en el clip |
| `ambientes.json` | La luz de cada plano cuando no es la de su capítulo |
| `enlaces_elegidos.json` | Los 29 enlaces con el vídeo real que se eligieron, con su porqué (`nota`). Sus soportes (`monitor`, `movil`, `portatil`) eran objetos de aquel escenario |
| `estilo_v2.css` | El CSS que movió la frase del narrador al tercio inferior para que no tapara el 3D |

Diferencias con la caja de la skill, para no perderse al leer: aquí los módulos importan `mesa` y `atrezo` (en la
skill, las dos cosas son `escenario`), la paleta se llama por colores (`PAL["amarillo"]`; en la skill, por papeles:
`PAL["acento"]`) y las tipografías son `F_COND`, `F_MONO`, `F_SERIF` (en la skill, `letra("titular", 700)`). Su
biblia habla de `construye(e)`, la forma antigua de una familia: la que vale es `pieza(e, f0)` (su §7).
