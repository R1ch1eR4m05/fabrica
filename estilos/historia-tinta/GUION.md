# Cómo se escribe un guion de "Historia en tinta"

Short vertical de 45 a 75 s para Monarca. Una **historia real** de la antigüedad (Diógenes, Sócrates, Epicteto, Cincinato, Zenón, Marco Aurelio…) contada como anécdota, y su **moraleja aplicada a la vida diaria de la familia** de hoy. Nació del reel de Diógenes y Alejandro (15 dic 2026): 7,015 vistas contra 200-360 de las estatuas.

Lo que funcionó y no se negocia:
1. **El gancho es la historia, no una frase.** Personajes con nombre y un conflicto que se entiende solo: «El hombre más poderoso le ofreció cualquier cosa». Nada de sentencias («Lo que toleras se repite»).
2. **Contexto suficiente para entender la anécdota**, aunque dure más (Richie: «le falta contexto, no importa que duren un poco más»). Quién era cada uno, dónde estaban, qué estaba en juego. Sin eso, el remate no pega.
3. **La moraleja llega al final y aterriza en casa**: una escena concreta de hoy (el trabajo, los hijos, la pareja, los papás, el dinero) y una pregunta o acción para hoy. El cierre contesta el gancho.

## Estructura (9 a 12 escenas, ~130-170 palabras)
1. **Gancho** (escena 1, 4-9 palabras): el momento más intrigante de la historia, a media acción. Va también en `gancho` con la palabra clave entre asteriscos (sale grande arriba los primeros segundos).
2. **Contexto** (2-3 escenas): quiénes son, dónde, qué pasaba.
3. **La anécdota** (3-4 escenas): lo que pasó, con la frase célebre si existe (cita verificada, ver abajo).
4. **Por qué importa** (1 escena): qué entendía ese personaje que los demás no.
5. **Hoy** (2-3 escenas): la misma situación en una familia de México o EE. UU., en segunda persona («tú»).
6. **Cierre** (1 escena): una pregunta o una acción para hoy que contesta el gancho. Nunca «comparte», «envíale», «comenta X».

## Campos
- `titulo`, `gancho` («El hombre más *poderoso* le ofreció cualquier cosa»; ≤ 9 palabras; puede ser igual a la voz de la escena 1).
- `escenas[]`:
  - `voz`: 1 o 2 frases (10-18 palabras; el gancho, 4-9). Números con letra. Español de México.
  - `flowPrompt` (inglés): la ilustración literal de lo que se dice, **describiendo siempre a cada personaje igual** en todas las escenas (edad, barba, ropa, colores), porque cada imagen se genera aparte. Ejemplo: «Diogenes, a skinny old Greek man with a wild grey beard and a torn brown cloak». Alterna planos: rostro con emoción, plano medio con acción, plano general del lugar. Las escenas de hoy van en una casa u oficina de México, con los mismos colores de tinta. No describas el estilo: la fábrica lo agrega.
  - `buscar`: 2-3 palabras en inglés (respaldo del banco).
  - `camara` (opcional): `acercar`, `alejar`, `derecha`, `izquierda`, `subir`, `quieto`.
  - `misma: true` (opcional): reusa la imagen anterior con otro movimiento (máx. 2 por video).
- `subir`: `titulos` (3, que pasen el QA: «Por qué…», «Lo que… », número…), `descripcion` (cuenta la historia en 2 líneas y cierra con una pregunta genuina), `hashtags` (3).
- `fuentes`: de dónde sale la anécdota (Diógenes Laercio, Plutarco, Tito Livio…). Toda anécdota y cita con 2 fuentes. Si la historia es dudosa, dilo en la voz («cuentan que…»).
- `ganchosPrueba`: 2 ganchos alternos.

## Imagen y ritmo
- La fábrica genera una imagen por escena en Flow (Nano Banana, gratis) con el estilo de tinta y la mueve con cámara (acercar, paneos). La escena 1 entra con un empujón rápido.
- Animación: todas las imágenes cobran vida con código (el personaje en otra capa que respira y se mueve distinto al fondo, trazo que «hierve», grano). Cuando hay créditos de video de Flow, el gancho y 1 escena clave se animan en Flow (híbrido). Marca `"animar": true` en la escena clave que quieras animada (máximo 2 por video) y, si quieres, `"animacion"` con el movimiento en inglés.
- Gancho grande en mayúsculas arriba (área segura) mientras se dice la escena 1; después, subtítulos dinámicos de 1-3 palabras con la palabra que suena en amarillo (igual que Trauma).
