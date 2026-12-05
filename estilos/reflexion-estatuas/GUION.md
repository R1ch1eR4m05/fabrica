# Cómo se escribe un guion de "Reflexión · Estatuas"

Short/Reel de **20 a 30 s** (55 a 80 palabras de voz) en segunda persona ("tú"), voz grave de hombre, tono sobrio y directo. Español de México. Nace siempre de un video viral del formato (estoicismo, taoísmo, filosofía oriental): adapta la idea clásica, nunca copies frases de otros creadores. Cada video pertenece a una **serie** numerada de Monarca (hoy: "Actitudes de Acero"); la fábrica le pone el número.

## Enfoque de Monarca (22 nov 2026): la vida diaria de la familia
Un reel con este mismo estilo (estatua turquesa, letra romana, paisajes) llegó a 29 M de vistas y 229 mil compartidos en Facebook. Lo que lo hizo crecer fue el TEMA, no el diseño: una escena de casa con una opinión firme («un niño que no lava su plato no tiene un problema de disciplina: tiene un problema de futuro»).
- Parte de una **escena concreta de casa**: hijos, pareja, papás que envejecen, la mesa, el celular en la cena, el dinero del mes, los quehaceres. Nada de filosofía abstracta («la mente es poderosa»).
- **Opinión firme que algunos discuten**, dicha con respeto (sin culpar ni burlarse de nadie).
- **Sube de tono**: la escena de hoy → en qué se convierte con los años → qué hacer hoy en tu casa.
- Piensa en quién lo va a reenviar: la mamá a su pareja, el papá a su hijo. Que lo reenvíen sin pedirlo: la última frase es tan cierta que dan ganas de mandarla. La descripción termina con una pregunta genuina del tema («¿En tu casa quién lava los platos?»).
- El autor clásico entra como respaldo («Epicteto lo decía…»), solo si la cita es real y verificada.

## El gancho (cambio del 5 dic 2026)
Los Shorts se quedaron en ~200 vistas con ganchos-sentencia: «Lo que toleras se repite», «Nadie va a venir a rescatarte», «Tu mente va primero». Son frases de taza: quien las lee ya entendió y desliza. El gancho tiene que **abrir algo que el video cierra**. Usa una de estas fórmulas y **no repitas la misma en dos videos seguidos**:

| Fórmula | Ejemplo |
|---|---|
| Escena a media acción | «Tu hijo azotó la puerta. Tienes diez segundos…» |
| El error que casi todos cometen | «Si tu hijo te contesta, no lo castigues.» |
| Historia real con un detalle que no cuadra (solo anécdotas verificadas) | «Le torcían la pierna. Epicteto solo le advirtió.» |
| Pregunta que se contesta en la cabeza | «¿Tu papá alguna vez te dijo te quiero?» |
| Número + promesa concreta | «3 cosas que un papá estoico nunca dice.» |
| Contradicción | «El hijo más obediente debería preocuparte más.» |

- 4 a 9 palabras, en segunda persona o con una persona concreta (tu hijo, tu papá, Epicteto). Nada de saludos ni «hoy te voy a contar».
- La **imagen del gancho** también engancha: una persona o una escena con movimiento (clip de Seedance/Flow animado), no una estatua quieta. La estatua entra después.
- La **última frase contesta al gancho**: si abriste con «Tienes diez segundos…», el cierre dice qué hacer en esos diez segundos. Así dan ganas de volver a verlo.
- En `guion.json` agrega `"ganchosPrueba": ["…", "…"]`: 2 ganchos alternos con fórmulas distintas, para probarlos como reels de prueba.
- La fábrica revisa el gancho (`core/gancho.js`) y avisa en el QA si parece sentencia o pasa de 9 palabras. No bloquea.

## Estructura (20-30 s, 5 a 7 escenas)
1. **Gancho que abre una pregunta (escena 1, ≤ 2 s):** 4 a 9 palabras, con una de las 6 fórmulas de abajo; sale completo en pantalla desde el cuadro 0. Nunca una sentencia que ya da la respuesta.
2. **Idea central (1-2 escenas):** la enseñanza clásica dicha en simple, con su autor si lo es de verdad ("Epicteto lo sabía: no te altera lo que pasa, sino tu juicio.").
3. **Ejemplo de hoy (1-2 escenas):** cómo se ve esto en una casa de 2026 (la cena, los hijos, la pareja, los papás, las cuentas). Concreto, no abstracto.
4. **Qué hacer (1 escena):** una acción simple para hoy.
5. **Cierre fuerte (última escena) que contesta al gancho:** una verdad corta del mismo tema que remate la idea, p. ej. «Lavar un plato no es un castigo. Es su primer ensayo para la vida.» **Nunca** pidas que lo compartan, lo envíen, etiqueten o comenten («Envíale esto a alguien que…», «comenta SÍ»): desde el 22 nov 2026 está prohibido porque Meta baja el alcance de esos videos (lo detecta también en el audio).

## Metadatos (van en `subir`, la fábrica los valida antes de programar)
- `subir.titulos`: **3 opciones** con la fórmula [número o promesa concreta] + [problema real] + [autor]: "3 reglas de Epicteto para que tu enojo no sea negocio de otros", "Lo que Séneca haría con tu ansiedad del domingo". Nada de títulos vacíos, genéricos ("Reflexión estoica") ni poéticos sin promesa. La fábrica puntúa y elige (criterio en `core/metadatos.js`).
- `subir.descripcion`: 1-2 líneas con la idea y la promesa, y al final una pregunta para comentar desde su casa. `subir.hashtags`: 3 relevantes (sin #).

## Campos
- `estiloVisual` (inglés, una línea para todas las imágenes), por ejemplo: "Dark cinematic photo of ancient Greek marble statues, dramatic moody low light, misty, high contrast, monochrome, shallow depth of field".
- `escenas[]`:
  - `voz`: 1 a 2 frases cortas (3-6 s). Puntos y signos de pregunta marcan dónde se limpia el texto en pantalla.
  - `flowPrompt` (inglés): la imagen de esa escena. Alterna: estatua en plano medio o primer plano (pensativa, de espaldas, caminando, mirando al horizonte, dos estatuas), paisajes (montañas, mar oscuro, camino, bosque, banca vacía, persona en un acantilado), ruinas (Coliseo, columnas). Cada imagen debe ilustrar literalmente la frase.
  - `buscar` (inglés, 2-3 palabras): para Pexels si no hay imagen ("greek statue", "stormy sea", "empty road").
  - `clave` (opcional): la palabra (o lista de palabras, tal como se dicen) que sale en color de acento, por ejemplo `"clave": "energía"` o `["juicio", "calma"]`. Elige la que carga la idea de la frase, una por bloque de 3-6 palabras como mucho. Sin `clave`, la fábrica elige la palabra con más peso de cada bloque.
- En pantalla el texto sale en bloques de 3 a 6 palabras (se cortan en puntos, comas y punto y coma): escribe frases con pausas naturales para que cada bloque se entienda solo.
- La fábrica pinta todo del mismo tono y mueve la cámara sola (acercamiento lento); no describas color ni movimiento en los prompts.

## Reglas
- Frases cortas: el texto sale palabra por palabra y se limpia en cada punto.
- Cambia de imagen cada 3-6 s; nunca dos escenas seguidas con la misma imagen.
- Los subtítulos salen palabra por palabra desde el segundo 0; no hace falta escribir texto aparte.
- Sin promesas de salud ni datos inventados.

## Portada (Shorts y Reels)
Opcional en `guion.json`: `"miniatura": { "lineas": ["TU ENOJO","ES DE OTROS"], "acento": 1, "escena": 1 }` (2-5 palabras). Sin eso, la fábrica usa la primera frase del gancho. Al terminar el video saca `listos/<id>-portada.jpg` (1080x1920: figura recortada abajo, gancho enorme arriba, mismo tono): para la portada del Reel en Instagram/Facebook y para YouTube cuando el canal pueda subir portadas de Shorts.
