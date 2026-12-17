# Cómo se escribe un guion de "Papel y recorte"

Short vertical de 25 a 45 s para **cualquier marca**. Cada escena es **una pantalla de 1 a 2 segundos**: una idea, un sujeto recortado en blanco y negro sobre papel y una palabra enorme. La voz va de corrido (la fábrica graba todo en una toma y corta sola), así que las escenas, leídas seguidas, tienen que sonar como un solo relato.

## La historia manda
Un hecho real que suene imposible, o una verdad que la gente de la marca no espera. Estructura:
1. **Gancho** (pantalla 1, 4 a 9 palabras): algo que no cierra. El final lo contesta.
2. **Problema** (4-7 pantallas, `tramo: "problema"`): qué pasó y qué estaba en juego, con datos concretos.
3. **Secreto** (2-4 pantallas, `"secreto"`): lo que casi nadie sabe. Baja el tono.
4. **Pregunta** (1 pantalla, `"pregunta"`, con `"pausa": 0.5`): la música se corta.
5. **Revelación** (2-5 pantallas, `"revelacion"`): la respuesta. La pantalla del nombre o dato clave lleva `"tramo": "nombre"` (una sola).
6. **Cierre** (2-4 pantallas, `"cierre"`): qué tiene que ver con quien mira, en segunda persona, y una frase final fuerte. Solo se pide algo si la marca tiene un cierre autorizado.

Frases cortas, español de México, números con letra en `voz`. Nada se repite. Nunca inventes cifras ni citas: 2 fuentes por dato.

## Campos
- `titulo`, `gancho` (igual a la voz de la pantalla 1), `color` opcional (hex: un solo tono para todo el video; si no va, usa el de la marca), `palabrasFondo` opcional (2-3 palabras del tema, cortas: salen enormes y casi invisibles en el papel).
- `escenas[]` (16 a 26), todas con `"tipo": "pantalla"`:
  - `voz`: **3 a 10 palabras**. Es exactamente lo que se ve escrito.
  - `clave`: 1 o 2 palabras **copiadas tal cual de `voz`**, la que carga el significado (sustantivo, nombre, cifra o verbo fuerte; nunca «que», «muy», «para»). Lo que va antes sale chico arriba; lo que va después, abajo sobre la imagen. Lo mejor es que la clave sea lo último que se dice.
  - `modo`: `papel` (recorte sobre papel; 70-80 % de las pantallas) · `foto` (foto instantánea: lugares, hechos, escenas que no se pueden recortar) · `completa` (foto a cuadro lleno) · `oscuro` (imagen teñida y oscura: máximo 2, para el nombre o la revelación) · `muro` (mosaico con todas las pantallas del video, sin imagen propia: máximo 1, al final) · `texto` (solo palabra: máximo 1).
  - `acto`: lo que hace el sujeto justo en la palabra clave. `aparece` · `acerca` (viene hacia ti) · `cae` · `voltea` (gira y muestra la cara) · `gira` (de cabeza a derecho) · `apaga` (pierde la luz) · `llueve` (caen piezas) · `rompe` (se parte en dos). Que signifique algo: se rompe lo que fracasa, se apaga lo que termina, llueve lo que abunda. No repitas el mismo más de 2 seguidas.
  - `sonido`: `impacto-1`, `impacto-2`, `impacto-3`, `papel`, `metal`, `madera`, `monedas`, `vidrio`, `apagon`, `puerta`, `carta`, `nada`. El del material que se ve. **Nunca el mismo en dos pantallas seguidas.**
  - `piezas` (opcional, en 1 de cada 2 de `papel`): relleno alrededor del sujeto: `monedas`, `billetes`, `papeles`, `cartas`, `estrellas`, `hojas`. O `relleno`: número de otra pantalla cuyo recorte se repite alrededor.
  - `flowPrompt` (inglés): **un solo sujeto, completo, de cuerpo u objeto claro**, descrito en 10-25 palabras. No describas fondo, luz ni estilo: la fábrica los agrega. Para `foto`, `completa` y `oscuro` sí va el lugar. Si una persona sale varias veces, descríbela igual siempre. Sin texto dentro de la imagen.
  - `buscar`: 2-3 palabras en inglés (para reusar imágenes del banco).
  - `misma: true`: reusa la imagen anterior (con otro `acto`). Máximo 3 por video.
  - `animar: true` en **3 o 4** pantallas (la 1, la del nombre y otra con acción): Flow las convierte en video y la fábrica las recorta en movimiento. Con `animacion` (inglés) di qué hace: «slowly turns his head and looks straight at the camera».
  - `tam`: `grande` o `chico` si hace falta. `color: "propio"` conserva los colores reales (para el producto de la marca).
- `subir`: `titulos` (3, que pasen el QA: «Por qué…», «Lo que…», «La verdad sobre…», número), `descripcion` (2 líneas y una pregunta genuina), `hashtags` (3).
- `fuentes`: `[ { "dato", "url" } ]`.
- `ganchosPrueba`: 2 ganchos alternos.

## Qué imagen poner
Tres preguntas, en orden: ¿hay una persona o una prueba del hecho? ¿Qué objeto haría esto en la vida real? ¿Qué hace ese objeto en la palabra clave?
Riesgo → una carta que voltea. Secreto → estatua con el dedo en los labios. Tiempo → reloj de arena. Algo que termina → vela que se apaga. Dinero → monedas que llueven. Promesa rota → contrato que se parte. Oportunidad → puerta. Decisión → silla vacía. Le habla a quien mira → mano que señala.
Nunca íconos, emojis ni algo genérico. **Personas reales y famosas vivas, logos, personajes y escenas de películas: no.** Figuras históricas: como escultura, busto o grabado.

## Por marca
- **Monarca**: historias de filósofos y de la antigüedad con aterrizaje familiar; esculturas. Cierre sin pedir compartir.
- **Levania**: escenas de casa y crianza con objetos de la vida diaria (mochila, plato, reloj, zapatos chiquitos, manos de mamá e hijo); tono cálido, sin culpa. `piezas`: papeles, estrellas, hojas.
- **SRYLED**: pantallas, escenarios, obra y tecnología; el producto con `color: "propio"`.
- **Trauma**: mitos y «lo que realmente pasó», más oscuro.

Ejemplo de una pantalla:
```json
{ "tipo": "pantalla", "tramo": "problema", "voz": "Lo perdió todo en un naufragio.", "clave": "naufragio", "modo": "foto", "acto": "rompe", "sonido": "madera", "flowPrompt": "ancient wooden merchant ship breaking apart in a violent storm near a rocky coast", "buscar": "ancient ship storm" }
```
